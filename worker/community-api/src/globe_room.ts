import { DurableObject } from "cloudflare:workers";
import { COUNTRY_META } from "./locations";

export interface SocketAttachment {
  connId: string;
  profileId: string | null;
  displayName: string | null;
  avatarId: string;
  regionId: string | null;
  countryCode: string | null;
  regionLabelVi: string | null;
  regionLabelIt: string | null;
  regionLabelEn: string | null;
  lat: number | null;
  lng: number | null;
  uiLang: "vi" | "fr" | "en";
  connectedAt: string;
  msgTimestamps: number[];
}

export interface LiveLight {
  regionId: string;
  countryCode: string;
  labelVi: string;
  labelIt: string;
  labelEn: string;
  lat: number;
  lng: number;
  onlineCount: number;
}

export interface PresenceSnapshot {
  totalOnline: number;
  countries: Array<{
    code: string;
    flag: string;
    vi: string;
    fr: string;
    en: string;
    lat: number;
    lng: number;
    onlineCount: number;
  }>;
  liveLights: LiveLight[];
  activeLangs: Array<"vi" | "fr" | "en">;
}

export interface GlobeEnv {
  DB: D1Database;
}

interface GuardBanRecord {
  until: number;
  reason: string;
  detail: string;
  createdAt: string;
  edgeHash?: string;
}

interface GuardOffenseRecord {
  count: number;
  lastAt: number;
}

interface GuardCounters {
  blockedBotUa: number;
  rateLimited: number;
  scraperDetected: number;
  honeypotHits: number;
  challengeIssued: number;
  spreadsServed: number;
  autoBansTotal: number;
  edgeBlocked: number;
  authAbuse: number;
  sequentialSweep: number;
  volumeSweep: number;
}

export class KitchenGlobeRoom extends DurableObject<GlobeEnv> {
  private guardBans = new Map<string, GuardBanRecord>();
  private guardOffenses = new Map<string, GuardOffenseRecord>();
  private guardBansLoaded = false;
  private guardBurst = new Map<string, number[]>();
  private guardHourly = new Map<string, number[]>();
  private guardAux = new Map<string, number[]>();
  private guardStrikes = new Map<string, number[]>();
  private guardSeq = new Map<string, Array<{ volId: string; spIdx: number; ts: number }>>();
  private guardVols = new Map<string, Map<string, number>>();
  private guardUsedNonces = new Map<string, number>();
  private guardMultiLang = new Map<string, Map<string, { langs: Set<string>; lastTs: number }>>();
  private guardCounters: GuardCounters = {
    blockedBotUa: 0,
    rateLimited: 0,
    scraperDetected: 0,
    honeypotHits: 0,
    challengeIssued: 0,
    spreadsServed: 0,
    autoBansTotal: 0,
    edgeBlocked: 0,
    authAbuse: 0,
    sequentialSweep: 0,
    volumeSweep: 0,
  };

  private async ensureGuardLoaded(): Promise<void> {
    if (this.guardBansLoaded) return;
    this.guardBansLoaded = true;
    try {
      const [savedBans, savedOffenses] = await Promise.all([
        this.ctx.storage.get<Record<string, GuardBanRecord>>("guard:bans"),
        this.ctx.storage.get<Record<string, GuardOffenseRecord>>("guard:offenses"),
      ]);
      const now = Date.now();
      if (savedBans && typeof savedBans === "object") {
        for (const [k, v] of Object.entries(savedBans)) {
          if (v && v.until > now) this.guardBans.set(k, v);
        }
      }
      if (savedOffenses && typeof savedOffenses === "object") {
        const cutoff = now - 30 * 86_400_000;
        for (const [k, v] of Object.entries(savedOffenses)) {
          if (v && v.lastAt > cutoff) this.guardOffenses.set(k, v);
        }
      }
    } catch {
      // ignore storage load errors
    }
  }

  private async persistGuardBans(): Promise<void> {
    const now = Date.now();
    const bansObj: Record<string, GuardBanRecord> = {};
    for (const [k, v] of this.guardBans.entries()) {
      if (v.until > now) bansObj[k] = v;
      else this.guardBans.delete(k);
    }
    const offCutoff = now - 30 * 86_400_000;
    const offObj: Record<string, GuardOffenseRecord> = {};
    for (const [k, v] of this.guardOffenses.entries()) {
      if (v.lastAt > offCutoff) offObj[k] = v;
      else this.guardOffenses.delete(k);
    }
    try {
      await Promise.all([
        this.ctx.storage.put("guard:bans", bansObj),
        this.ctx.storage.put("guard:offenses", offObj),
      ]);
    } catch {
      // ignore storage write errors
    }
  }

  private async applyEscalatingBan(
    ipHash: string,
    edgeHash: string | undefined,
    baseDurationSec: number,
    reason: string,
    detail: string,
    now: number
  ): Promise<{ durationSec: number; offenseCount: number }> {
    const prev = this.guardOffenses.get(ipHash);
    const offenseCount = (prev && prev.lastAt > now - 30 * 86_400_000 ? prev.count : 0) + 1;
    this.guardOffenses.set(ipHash, { count: offenseCount, lastAt: now });

    let durationSec = baseDurationSec;
    if (offenseCount === 2) {
      durationSec = Math.max(baseDurationSec, reason.includes("honeypot") || reason.includes("bot") ? 86400 * 3 : 86400);
    } else if (offenseCount >= 3) {
      durationSec = 86400 * 7;
    }
    durationSec = Math.max(60, Math.min(86400 * 7, durationSec));

    const existing = this.guardBans.get(ipHash);
    const resolvedEdgeHash = edgeHash || existing?.edgeHash || "";
    this.guardBans.set(ipHash, {
      until: now + durationSec * 1000,
      reason: reason.slice(0, 48),
      detail: `${detail} (offense #${offenseCount})`.slice(0, 160),
      createdAt: new Date(now).toISOString(),
      edgeHash: resolvedEdgeHash || undefined,
    });
    this.guardCounters.autoBansTotal += 1;
    await this.persistGuardBans();
    return { durationSec, offenseCount };
  }

  private async recordStrikeAndMaybeBan(
    ipHash: string,
    edgeHash: string | undefined,
    now: number,
    windowMs: number,
    threshold: number,
    baseDurationSec: number,
    reason: string,
    detail: string
  ): Promise<{ banned: boolean; strikes: number; durationSec?: number }> {
    const key = `${reason}:${ipHash}`;
    const arr = (this.guardStrikes.get(key) || []).filter((t) => t > now - windowMs);
    arr.push(now);
    this.guardStrikes.set(key, arr);
    if (arr.length >= threshold) {
      this.guardStrikes.delete(key);
      const { durationSec } = await this.applyEscalatingBan(ipHash, edgeHash, baseDurationSec, reason, detail, now);
      return { banned: true, strikes: arr.length, durationSec };
    }
    return { banned: false, strikes: arr.length };
  }

  private getActiveStrikeCount(ipHash: string, now: number): number {
    let total = 0;
    const cutoff = now - 900_000;
    for (const [k, arr] of this.guardStrikes.entries()) {
      if (k.endsWith(`:${ipHash}`)) {
        total += arr.filter((t) => t > cutoff).length;
      }
    }
    return total;
  }

  private pruneGuardMemory(now: number): void {
    if (this.guardBurst.size > 2000) {
      for (const [k, arr] of this.guardBurst.entries()) {
        const kept = arr.filter((t) => t > now - 120_000);
        if (kept.length) this.guardBurst.set(k, kept);
        else this.guardBurst.delete(k);
      }
    }
    if (this.guardHourly.size > 2000) {
      for (const [k, arr] of this.guardHourly.entries()) {
        const kept = arr.filter((t) => t > now - 3_600_000);
        if (kept.length) this.guardHourly.set(k, kept);
        else this.guardHourly.delete(k);
      }
    }
    if (this.guardMultiLang.size > 1500) {
      for (const [ip, m] of this.guardMultiLang.entries()) {
        for (const [sk, rec] of m.entries()) {
          if (rec.lastTs < now - 600_000) m.delete(sk);
        }
        if (m.size === 0) this.guardMultiLang.delete(ip);
      }
    }
    if (this.guardSeq.size > 1500) {
      for (const [ip, arr] of this.guardSeq.entries()) {
        const kept = arr.filter((e) => e.ts > now - 600_000);
        if (kept.length) this.guardSeq.set(ip, kept);
        else this.guardSeq.delete(ip);
      }
    }
    if (this.guardVols.size > 1500) {
      for (const [ip, m] of this.guardVols.entries()) {
        for (const [v, ts] of m.entries()) {
          if (ts < now - 600_000) m.delete(v);
        }
        if (m.size === 0) this.guardVols.delete(ip);
      }
    }
    if (this.guardStrikes.size > 2500) {
      for (const [k, arr] of this.guardStrikes.entries()) {
        const kept = arr.filter((t) => t > now - 900_000);
        if (kept.length) this.guardStrikes.set(k, kept);
        else this.guardStrikes.delete(k);
      }
    }
    if (this.guardUsedNonces.size > 1000) {
      for (const [nonce, expMs] of this.guardUsedNonces.entries()) {
        if (expMs < now) this.guardUsedNonces.delete(nonce);
      }
    }
  }
  private buildPresence(): PresenceSnapshot {
    const sockets = this.ctx.getWebSockets();
    const seenProfiles = new Map<string, SocketAttachment>();
    let guestCount = 0;
    const langSet = new Set<"vi" | "fr" | "en">();

    for (const ws of sockets) {
      let att: SocketAttachment | null = null;
      try {
        att = ws.deserializeAttachment() as SocketAttachment | null;
      } catch {
        att = null;
      }
      if (!att) continue;
      if (att.uiLang === "vi" || att.uiLang === "fr" || att.uiLang === "en") {
        langSet.add(att.uiLang);
      }
      if (att.profileId && att.regionId && typeof att.lat === "number" && typeof att.lng === "number") {
        seenProfiles.set(att.profileId, att);
      } else {
        guestCount++;
      }
    }

    const countryCounts = new Map<string, number>();
    const lightMap = new Map<string, LiveLight>();

    for (const att of seenProfiles.values()) {
      const cc = att.countryCode || "GL";
      countryCounts.set(cc, (countryCounts.get(cc) || 0) + 1);
      const rid = att.regionId!;
      const existing = lightMap.get(rid);
      if (existing) {
        existing.onlineCount += 1;
      } else {
        lightMap.set(rid, {
          regionId: rid,
          countryCode: cc,
          labelVi: att.regionLabelVi || rid,
          labelIt: att.regionLabelIt || rid,
          labelEn: att.regionLabelEn || rid,
          lat: att.lat!,
          lng: att.lng!,
          onlineCount: 1,
        });
      }
    }

    const countries = Array.from(countryCounts.entries())
      .map(([code, onlineCount]) => {
        const meta = COUNTRY_META[code] || COUNTRY_META.GL;
        return {
          code,
          flag: meta.flag,
          vi: meta.vi,
          fr: meta.fr,
          en: meta.en,
          lat: meta.lat,
          lng: meta.lng,
          onlineCount,
        };
      })
      .sort((a, b) => {
        const prio = (c: string) => (c === "VN" ? 0 : c === "JP" ? 1 : 2);
        const pa = prio(a.code);
        const pb = prio(b.code);
        if (pa !== pb) return pa - pb;
        return b.onlineCount - a.onlineCount;
      });

    const liveLights = Array.from(lightMap.values()).sort((a, b) => b.onlineCount - a.onlineCount);

    return {
      totalOnline: seenProfiles.size + guestCount,
      countries,
      liveLights,
      activeLangs: Array.from(langSet),
    };
  }

  private broadcastPayload(payload: unknown): void {
    const raw = JSON.stringify(payload);
    for (const ws of this.ctx.getWebSockets()) {
      try {
        ws.send(raw);
      } catch {
        try {
          ws.close(1011, "Send failed");
        } catch {
          // ignore
        }
      }
    }
  }

  private broadcastPresence(): void {
    this.broadcastPayload({ type: "presence_update", data: this.buildPresence() });
  }

  async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);

    if (request.headers.get("Upgrade") === "websocket") {
      const pair = new WebSocketPair();
      const [client, server] = Object.values(pair);

      const attachment: SocketAttachment = {
        connId: crypto.randomUUID(),
        profileId: url.searchParams.get("profileId") || null,
        displayName: url.searchParams.get("displayName") || null,
        avatarId: url.searchParams.get("avatarId") || "linh",
        regionId: url.searchParams.get("regionId") || null,
        countryCode: url.searchParams.get("countryCode") || null,
        regionLabelVi: url.searchParams.get("labelVi") || null,
        regionLabelIt: url.searchParams.get("labelIt") || null,
        regionLabelEn: url.searchParams.get("labelEn") || null,
        lat: url.searchParams.get("lat") ? Number(url.searchParams.get("lat")) : null,
        lng: url.searchParams.get("lng") ? Number(url.searchParams.get("lng")) : null,
        uiLang: (url.searchParams.get("uiLang") as "vi" | "fr" | "en") || "vi",
        connectedAt: new Date().toISOString(),
        msgTimestamps: [],
      };

      this.ctx.acceptWebSocket(server);
      server.serializeAttachment(attachment);

      const presence = this.buildPresence();
      try {
        server.send(JSON.stringify({ type: "hello", data: { connId: attachment.connId, presence } }));
      } catch {
        // ignore
      }
      this.broadcastPresence();
      return new Response(null, { status: 101, webSocket: client });
    }

    if (url.pathname === "/internal/presence" && request.method === "GET") {
      return Response.json(this.buildPresence());
    }

    if (url.pathname === "/internal/broadcast" && request.method === "POST") {
      const body = await request.json();
      this.broadcastPayload(body);
      return Response.json({ ok: true });
    }

    if (url.pathname === "/internal/profile-updated" && request.method === "POST") {
      const data = (await request.json()) as {
        profileId: string;
        displayName: string;
        avatarId: string;
        regionId: string;
        countryCode: string;
        regionLabelVi: string;
        regionLabelIt: string;
        regionLabelEn: string;
        lat: number;
        lng: number;
        uiLang: "vi" | "fr" | "en";
      };
      for (const ws of this.ctx.getWebSockets()) {
        try {
          const att = ws.deserializeAttachment() as SocketAttachment | null;
          if (att && att.profileId === data.profileId) {
            ws.serializeAttachment({
              ...att,
              displayName: data.displayName,
              avatarId: data.avatarId,
              regionId: data.regionId,
              countryCode: data.countryCode,
              regionLabelVi: data.regionLabelVi,
              regionLabelIt: data.regionLabelIt,
              regionLabelEn: data.regionLabelEn,
              lat: data.lat,
              lng: data.lng,
              uiLang: data.uiLang,
            });
          }
        } catch {
          // ignore
        }
      }
      this.broadcastPresence();
      return Response.json({ ok: true, presence: this.buildPresence() });
    }

    if (url.pathname === "/internal/profile-logout" && request.method === "POST") {
      const { profileId } = (await request.json()) as { profileId: string };
      for (const ws of this.ctx.getWebSockets()) {
        try {
          const att = ws.deserializeAttachment() as SocketAttachment | null;
          if (att && att.profileId === profileId) {
            ws.serializeAttachment({
              ...att,
              profileId: null,
              displayName: null,
              regionId: null,
              countryCode: null,
              lat: null,
              lng: null,
            });
          }
        } catch {
          // ignore
        }
      }
      this.broadcastPresence();
      return Response.json({ ok: true, presence: this.buildPresence() });
    }

    if (url.pathname === "/internal/rate-check" && request.method === "POST") {
      const { profileId, maxPerMinute } = (await request.json()) as { profileId: string; maxPerMinute: number };
      const now = Date.now();
      const cutoff = now - 60_000;
      const key = `rate:${profileId}`;
      const existing = ((await this.ctx.storage.get<number[]>(key)) || []).filter((t) => t > cutoff);
      if (existing.length >= (maxPerMinute || 6)) {
        return Response.json({ allowed: false, retryAfterSec: Math.ceil((existing[0] + 60_000 - now) / 1000) });
      }
      existing.push(now);
      await this.ctx.storage.put(key, existing);
      return Response.json({ allowed: true });
    }

    if (url.pathname === "/internal/guard/consume-nonce" && request.method === "POST") {
      await this.ensureGuardLoaded();
      const body = (await request.json()) as { nonce: string; expSec?: number; ipHash?: string; edgeHash?: string };
      const nonce = String(body.nonce || "").trim();
      const now = Date.now();
      this.pruneGuardMemory(now);
      if (!nonce) return Response.json({ ok: false, replayed: false });
      const prevExp = this.guardUsedNonces.get(nonce);
      if (prevExp && prevExp > now) {
        this.guardCounters.authAbuse += 1;
        if (body.ipHash) {
          await this.recordStrikeAndMaybeBan(
            body.ipHash,
            body.edgeHash,
            now,
            300_000,
            4,
            21600,
            "auth_abuse",
            "nonce_replay"
          );
        }
        return Response.json({ ok: false, replayed: true });
      }
      const ttlMs = Math.max(120_000, Math.min(300_000, ((body.expSec || 0) * 1000 - now) + 60_000));
      this.guardUsedNonces.set(nonce, now + ttlMs);
      return Response.json({ ok: true, replayed: false });
    }

    if (url.pathname === "/internal/guard/check" && request.method === "POST") {
      await this.ensureGuardLoaded();
      const body = (await request.json()) as {
        ipHash: string;
        edgeHash?: string;
        kind:
          | "global_check"
          | "challenge"
          | "meta"
          | "spread"
          | "pantry"
          | "bot_ua"
          | "auth_fail"
          | "origin_fail"
          | "community_read"
          | "passport_create"
          | "translate";
        volId?: string;
        lang?: string;
        spIdx?: number;
        detail?: string;
      };
      const now = Date.now();
      this.pruneGuardMemory(now);
      const ipHash = String(body.ipHash || "anon");
      const edgeHash = body.edgeHash || undefined;

      const ban = this.guardBans.get(ipHash);
      if (ban) {
        if (ban.until > now) {
          if (edgeHash && !ban.edgeHash) {
            ban.edgeHash = edgeHash;
            await this.persistGuardBans();
          }
          return Response.json({
            allowed: false,
            code: "ip_banned",
            reason: ban.reason,
            retryAfterSec: Math.max(1, Math.ceil((ban.until - now) / 1000)),
          });
        }
        this.guardBans.delete(ipHash);
        await this.persistGuardBans();
      }

      if (body.kind === "global_check") {
        return Response.json({ allowed: true, strikeCount: this.getActiveStrikeCount(ipHash, now) });
      }

      if (body.kind === "bot_ua") {
        this.guardCounters.blockedBotUa += 1;
        const { durationSec } = await this.applyEscalatingBan(
          ipHash,
          edgeHash,
          86400,
          "bot_ua_ban",
          body.detail || "automated_bot_ua",
          now
        );
        return Response.json({ allowed: false, code: "ip_banned", reason: "bot_ua_ban", retryAfterSec: durationSec });
      }

      if (body.kind === "auth_fail") {
        this.guardCounters.authAbuse += 1;
        const st = await this.recordStrikeAndMaybeBan(
          ipHash,
          edgeHash,
          now,
          300_000,
          6,
          21600,
          "auth_abuse",
          body.detail || "invalid_token_or_pow"
        );
        if (st.banned) {
          return Response.json({
            allowed: false,
            code: "ip_banned",
            reason: "auth_abuse",
            retryAfterSec: st.durationSec || 21600,
          });
        }
        return Response.json({ allowed: false, code: "auth_fail", strikeCount: st.strikes });
      }

      if (body.kind === "origin_fail") {
        this.guardCounters.authAbuse += 1;
        const st = await this.recordStrikeAndMaybeBan(
          ipHash,
          edgeHash,
          now,
          600_000,
          3,
          43200,
          "origin_spoof",
          body.detail || "missing_or_foreign_origin"
        );
        if (st.banned) {
          return Response.json({
            allowed: false,
            code: "ip_banned",
            reason: "origin_spoof",
            retryAfterSec: st.durationSec || 43200,
          });
        }
        return Response.json({ allowed: false, code: "origin_forbidden", strikeCount: st.strikes });
      }

      if (body.kind === "challenge") {
        const key = `ch:${ipHash}`;
        const arr = (this.guardAux.get(key) || []).filter((t) => t > now - 300_000);
        if (arr.length >= 20) {
          this.guardCounters.rateLimited += 1;
          const st = await this.recordStrikeAndMaybeBan(
            ipHash,
            edgeHash,
            now,
            900_000,
            3,
            7200,
            "rate_abuse",
            "challenge_flood"
          );
          if (st.banned) {
            return Response.json({
              allowed: false,
              code: "ip_banned",
              reason: "rate_abuse",
              retryAfterSec: st.durationSec || 7200,
            });
          }
          return Response.json({
            allowed: false,
            code: "rate_limited",
            retryAfterSec: Math.max(1, Math.ceil((arr[0] + 300_000 - now) / 1000)),
          });
        }
        arr.push(now);
        this.guardAux.set(key, arr);
        this.guardCounters.challengeIssued += 1;
        return Response.json({ allowed: true, strikeCount: this.getActiveStrikeCount(ipHash, now) });
      }

      if (body.kind === "passport_create" || body.kind === "translate" || body.kind === "community_read") {
        const cfg =
          body.kind === "passport_create"
            ? { limit: 6, winMs: 3_600_000 }
            : body.kind === "translate"
            ? { limit: 25, winMs: 600_000 }
            : { limit: 60, winMs: 60_000 };
        const key = `${body.kind}:${ipHash}`;
        const arr = (this.guardAux.get(key) || []).filter((t) => t > now - cfg.winMs);
        if (arr.length >= cfg.limit) {
          this.guardCounters.rateLimited += 1;
          const st = await this.recordStrikeAndMaybeBan(
            ipHash,
            edgeHash,
            now,
            900_000,
            3,
            21600,
            "api_abuse",
            `${body.kind}_flood`
          );
          if (st.banned) {
            return Response.json({
              allowed: false,
              code: "ip_banned",
              reason: "api_abuse",
              retryAfterSec: st.durationSec || 21600,
            });
          }
          return Response.json({
            allowed: false,
            code: "rate_limited",
            retryAfterSec: Math.max(1, Math.ceil((arr[0] + cfg.winMs - now) / 1000)),
          });
        }
        arr.push(now);
        this.guardAux.set(key, arr);
        return Response.json({ allowed: true });
      }

      if (body.kind === "meta" || body.kind === "pantry") {
        // Track multi-volume crawling across distinct volumes in 10 min
        if (body.kind === "meta" && body.volId) {
          let vMap = this.guardVols.get(ipHash);
          if (!vMap) {
            vMap = new Map();
            this.guardVols.set(ipHash, vMap);
          }
          for (const [v, ts] of vMap.entries()) {
            if (ts < now - 600_000) vMap.delete(v);
          }
          vMap.set(body.volId, now);
          if (vMap.size >= 8) {
            this.guardCounters.volumeSweep += 1;
            this.guardCounters.scraperDetected += 1;
            const { durationSec } = await this.applyEscalatingBan(
              ipHash,
              edgeHash,
              21600,
              "volume_sweep",
              `distinct_volumes_10m=${vMap.size}`,
              now
            );
            return Response.json({
              allowed: false,
              code: "ip_banned",
              reason: "volume_sweep",
              retryAfterSec: durationSec,
            });
          }
        }

        const limit = body.kind === "meta" ? 12 : 6;
        const key = `${body.kind}:${ipHash}`;
        const arr = (this.guardAux.get(key) || []).filter((t) => t > now - 300_000);
        if (arr.length >= limit) {
          this.guardCounters.rateLimited += 1;
          const st = await this.recordStrikeAndMaybeBan(
            ipHash,
            edgeHash,
            now,
            900_000,
            3,
            21600,
            "rate_abuse",
            `${body.kind}_rate_exceeded`
          );
          if (st.banned) {
            return Response.json({
              allowed: false,
              code: "ip_banned",
              reason: "rate_abuse",
              retryAfterSec: st.durationSec || 21600,
            });
          }
          return Response.json({
            allowed: false,
            code: "rate_limited",
            retryAfterSec: Math.max(1, Math.ceil((arr[0] + 300_000 - now) / 1000)),
          });
        }
        arr.push(now);
        this.guardAux.set(key, arr);
        return Response.json({ allowed: true });
      }

      if (body.kind === "spread") {
        // 1. Burst sliding window: max 25 spreads / 2 min (escalates to IP ban after 3 strikes)
        const burst = (this.guardBurst.get(ipHash) || []).filter((t) => t > now - 120_000);
        if (burst.length >= 25) {
          this.guardCounters.rateLimited += 1;
          const st = await this.recordStrikeAndMaybeBan(
            ipHash,
            edgeHash,
            now,
            900_000,
            3,
            7200,
            "rate_abuse",
            "spread_burst_ignored_429"
          );
          if (st.banned) {
            return Response.json({
              allowed: false,
              code: "ip_banned",
              reason: "rate_abuse",
              retryAfterSec: st.durationSec || 7200,
            });
          }
          return Response.json({
            allowed: false,
            code: "rate_limited",
            retryAfterSec: Math.max(1, Math.ceil((burst[0] + 120_000 - now) / 1000)),
          });
        }

        // 2. Hourly page budget: max 75 spreads / 60 min (escalates to IP ban after 3 strikes)
        const hourly = (this.guardHourly.get(ipHash) || []).filter((t) => t > now - 3_600_000);
        if (hourly.length >= 75) {
          this.guardCounters.rateLimited += 1;
          const st = await this.recordStrikeAndMaybeBan(
            ipHash,
            edgeHash,
            now,
            900_000,
            3,
            21600,
            "budget_abuse",
            "hourly_budget_hammered"
          );
          if (st.banned) {
            return Response.json({
              allowed: false,
              code: "ip_banned",
              reason: "budget_abuse",
              retryAfterSec: st.durationSec || 21600,
            });
          }
          return Response.json({
            allowed: false,
            code: "budget_exceeded",
            retryAfterSec: Math.max(1, Math.ceil((hourly[0] + 3_600_000 - now) / 1000)),
          });
        }

        // 3. Automated sequential & multi-volume single-language sweep detector
        if (body.volId && typeof body.spIdx === "number") {
          let vMap = this.guardVols.get(ipHash);
          if (!vMap) {
            vMap = new Map();
            this.guardVols.set(ipHash, vMap);
          }
          for (const [v, ts] of vMap.entries()) {
            if (ts < now - 600_000) vMap.delete(v);
          }
          vMap.set(body.volId, now);
          if (vMap.size >= 8) {
            this.guardCounters.volumeSweep += 1;
            this.guardCounters.scraperDetected += 1;
            const { durationSec } = await this.applyEscalatingBan(
              ipHash,
              edgeHash,
              21600,
              "volume_sweep",
              `spread_volumes_10m=${vMap.size}`,
              now
            );
            return Response.json({
              allowed: false,
              code: "ip_banned",
              reason: "volume_sweep",
              retryAfterSec: durationSec,
            });
          }

          const seq = (this.guardSeq.get(ipHash) || []).filter((e) => e.ts > now - 600_000);
          seq.push({ volId: body.volId, spIdx: body.spIdx, ts: now });
          if (seq.length > 30) seq.splice(0, seq.length - 30);
          this.guardSeq.set(ipHash, seq);

          const distinctSpreads = new Set(seq.map((e) => `${e.volId}:${e.spIdx}`));
          if (distinctSpreads.size >= 12) {
            const deltas: number[] = [];
            let crawlTransitions = 0;
            for (let i = 1; i < seq.length; i++) {
              const dt = seq[i].ts - seq[i - 1].ts;
              deltas.push(dt);
              const sameVolStep = seq[i].volId === seq[i - 1].volId && Math.abs(seq[i].spIdx - seq[i - 1].spIdx) === 1;
              const volHop = seq[i].volId !== seq[i - 1].volId;
              if ((sameVolStep || volHop) && dt < 2200) crawlTransitions += 1;
            }
            deltas.sort((a, b) => a - b);
            const medianDt = deltas[Math.floor(deltas.length / 2)] || 9999;
            if (medianDt < 2200 && crawlTransitions >= 8) {
              this.guardCounters.sequentialSweep += 1;
              this.guardCounters.scraperDetected += 1;
              const { durationSec } = await this.applyEscalatingBan(
                ipHash,
                edgeHash,
                21600,
                "sequential_sweep",
                `distinct=${distinctSpreads.size},medianMs=${medianDt},fastSteps=${crawlTransitions}`,
                now
              );
              return Response.json({
                allowed: false,
                code: "ip_banned",
                reason: "sequential_sweep",
                retryAfterSec: durationSec,
              });
            }
          }
        }

        // 4. Automated multilingual scraper detector (all 3 langs on > 5 spreads in 10 min)
        if (body.volId && body.lang && typeof body.spIdx === "number") {
          let ipMap = this.guardMultiLang.get(ipHash);
          if (!ipMap) {
            ipMap = new Map();
            this.guardMultiLang.set(ipHash, ipMap);
          }
          for (const [k, rec] of ipMap.entries()) {
            if (rec.lastTs < now - 600_000) ipMap.delete(k);
          }
          const sk = `${body.volId}:${body.spIdx}`;
          let rec = ipMap.get(sk);
          if (!rec) {
            rec = { langs: new Set(), lastTs: now };
            ipMap.set(sk, rec);
          }
          rec.langs.add(body.lang);
          rec.lastTs = now;

          let trilingualCount = 0;
          for (const r of ipMap.values()) {
            if (r.langs.size >= 3) trilingualCount += 1;
          }
          if (trilingualCount > 5) {
            this.guardCounters.scraperDetected += 1;
            const { durationSec } = await this.applyEscalatingBan(
              ipHash,
              edgeHash,
              21600,
              "scraper_detected",
              `trilingual_sweep=${trilingualCount}`,
              now
            );
            return Response.json({
              allowed: false,
              code: "ip_banned",
              reason: "scraper_detected",
              retryAfterSec: durationSec,
            });
          }
        }

        burst.push(now);
        hourly.push(now);
        this.guardBurst.set(ipHash, burst);
        this.guardHourly.set(ipHash, hourly);
        this.guardCounters.spreadsServed += 1;
        return Response.json({ allowed: true, remainingHourly: Math.max(0, 75 - hourly.length) });
      }

      return Response.json({ allowed: true });
    }

    if (url.pathname === "/internal/guard/ban" && request.method === "POST") {
      await this.ensureGuardLoaded();
      const body = (await request.json()) as {
        ipHash: string;
        edgeHash?: string;
        durationSec?: number;
        reason?: string;
        detail?: string;
      };
      const ipHash = String(body.ipHash || "");
      if (!ipHash) return Response.json({ ok: false }, { status: 400 });
      const now = Date.now();
      const reason = String(body.reason || "manual_ban").slice(0, 48);
      if (reason.includes("honeypot")) this.guardCounters.honeypotHits += 1;
      if (reason.startsWith("edge_")) this.guardCounters.edgeBlocked += 1;
      if (reason === "bot_ua_ban" || reason === "edge_bot_ua") this.guardCounters.blockedBotUa += 1;
      const { durationSec } = await this.applyEscalatingBan(
        ipHash,
        body.edgeHash,
        Number(body.durationSec || 86400),
        reason,
        String(body.detail || ""),
        now
      );
      return Response.json({ ok: true, ipHash, until: new Date(now + durationSec * 1000).toISOString() });
    }

    if (url.pathname === "/internal/guard/edge-bans" && request.method === "GET") {
      await this.ensureGuardLoaded();
      const now = Date.now();
      const bans: Array<{ edgeHash: string; until: number; reason: string }> = [];
      let expired = false;
      for (const [ipHash, rec] of this.guardBans.entries()) {
        if (rec.until <= now) {
          this.guardBans.delete(ipHash);
          expired = true;
          continue;
        }
        if (rec.edgeHash) {
          bans.push({ edgeHash: rec.edgeHash, until: rec.until, reason: rec.reason });
        }
      }
      if (expired) await this.persistGuardBans();
      return Response.json({ bans });
    }

    if (url.pathname === "/internal/guard/unban" && request.method === "POST") {
      await this.ensureGuardLoaded();
      const body = (await request.json()) as { ipHash: string };
      const ipHash = String(body.ipHash || "");
      const existed = this.guardBans.delete(ipHash);
      this.guardOffenses.delete(ipHash);
      this.guardBurst.delete(ipHash);
      this.guardHourly.delete(ipHash);
      this.guardMultiLang.delete(ipHash);
      this.guardSeq.delete(ipHash);
      this.guardVols.delete(ipHash);
      for (const k of Array.from(this.guardStrikes.keys())) {
        if (k.endsWith(`:${ipHash}`)) this.guardStrikes.delete(k);
      }
      if (existed) await this.persistGuardBans();
      return Response.json({ ok: true, existed });
    }

    if (url.pathname === "/internal/guard/stats" && request.method === "GET") {
      await this.ensureGuardLoaded();
      const now = Date.now();
      const activeBans: Array<{ ipHash: string; reason: string; detail: string; until: string; createdAt: string }> = [];
      for (const [ipHash, rec] of this.guardBans.entries()) {
        if (rec.until > now) {
          activeBans.push({
            ipHash,
            reason: rec.reason,
            detail: rec.detail,
            until: new Date(rec.until).toISOString(),
            createdAt: rec.createdAt,
          });
        }
      }
      return Response.json({ counters: this.guardCounters, activeBans });
    }

    return new Response("Not Found", { status: 404 });
  }

  async webSocketMessage(ws: WebSocket, message: string | ArrayBuffer): Promise<void> {
    if (typeof message !== "string") return;
    try {
      const pkt = JSON.parse(message) as { type?: string; uiLang?: string };
      if (pkt.type === "ping") {
        ws.send(JSON.stringify({ type: "pong", ts: Date.now() }));
        return;
      }
      if (pkt.type === "set_lang" && (pkt.uiLang === "vi" || pkt.uiLang === "fr" || pkt.uiLang === "en")) {
        const att = ws.deserializeAttachment() as SocketAttachment | null;
        if (att) {
          ws.serializeAttachment({ ...att, uiLang: pkt.uiLang });
          this.broadcastPresence();
        }
      }
    } catch {
      // Ignore malformed client message
    }
  }

  async webSocketClose(ws: WebSocket): Promise<void> {
    try {
      ws.close();
    } catch {
      // already closed
    }
    this.broadcastPresence();
  }

  async webSocketError(ws: WebSocket): Promise<void> {
    try {
      ws.close();
    } catch {
      // already closed
    }
    this.broadcastPresence();
  }
}
