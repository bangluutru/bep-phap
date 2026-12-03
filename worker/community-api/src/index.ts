import {
  constantTimeEqual,
  generateRecoveryCode,
  normalizeRecoveryCode,
  randomId,
  sha256Hex,
  signToken,
  verifyToken,
} from "./auth";
import { GlobeEnv, KitchenGlobeRoom, PresenceSnapshot } from "./globe_room";
import { COUNTRY_META, getLocationById, LOCATIONS } from "./locations";
import {
  computeClientHashes,
  DEFAULT_WATERMARK_CONFIG,
  getClientMeta,
  isBlockedBotUa,
  issueChallenge,
  logSecurityEvent,
  sanitizeWatermarkConfig,
  signReaderToken,
  verifyChallenge,
  verifyReaderToken,
  verifyTurnstile,
  WatermarkConfig,
} from "./security";
import { detectLang, LangCode, translateText, TranslatorEnv } from "./translator";

export { KitchenGlobeRoom };

export interface Env extends TranslatorEnv, GlobeEnv {
  GLOBE_ROOM: DurableObjectNamespace;
  CONTENT_VAULT: R2Bucket;
  TOKEN_HMAC_SECRET: string;
  ADMIN_SECRET: string;
  EDGE_GUARD_SECRET?: string;
  ALLOWED_ORIGINS?: string;
  TURNSTILE_SITE_KEY?: string;
  TURNSTILE_SECRET_KEY?: string;
  TURNSTILE_HOSTNAMES?: string;
}

const VALID_CHANNELS = new Set(["lobby", "pantry", "sos", "regional", "recipe"]);
const VALID_AVATARS = new Set([
  "linh",
  "nonna_giulia_emilia",
  "chef_lorenzo_toscana",
  "zia_rosa_roma",
  "maestro_enzo_napoli",
  "signora_elena_sicilia",
]);
const VALID_REACTIONS = new Set(["yummy", "fire", "home", "clap"]);
const USER_TOKEN_TTL = 60 * 60 * 24 * 90; // 90 days
const ADMIN_TOKEN_TTL = 60 * 60 * 8; // 8 hours

interface DbProfile {
  id: string;
  recovery_hash: string;
  display_name: string;
  region_id: string;
  country_code: string;
  region_label_vi: string;
  region_label_it: string;
  region_label_en: string;
  lat: number;
  lng: number;
  age_group: string;
  gender: string;
  avatar_id: string;
  ui_lang: string;
  is_muted: number;
  cooked_count: number;
  message_count: number;
  created_at: string;
  last_seen_at: string;
}

interface DbMessage {
  id: string;
  channel: string;
  recipe_id: string | null;
  profile_id: string;
  author_name: string;
  author_avatar: string;
  author_meta_json: string;
  region_id: string;
  country_code: string;
  region_label_vi: string;
  region_label_it: string;
  region_label_en: string;
  lat: number;
  lng: number;
  topic_tag: string;
  source_lang: string;
  original_text: string;
  translations_json: string;
  reactions_json: string;
  is_deleted: number;
  deleted_reason: string | null;
  created_at: string;
}

const DAILY_PROMPTS = [
  {
    id: "p1",
    vi: "Hôm nay gian bếp nhà bạn đang thơm mùi bơ nấu Roux, nồi hầm rượu vang hay bánh Croissant vừa ra lò?",
    fr: "Quel parfum embaume votre cuisine aujourd'hui : beurre noisette, cocotte au vin ou viennoiserie dorée ?",
    en: "What aroma fills your kitchen today: nutty brown butter, a wine-braised cocotte, or freshly baked pastries?",
  },
  {
    id: "p2",
    vi: "Bạn thường mua bơ lên men, mù tạt Dijon, phô mai Comté hay rượu vang nấu ăn ở đâu tại Việt Nam, hoặc thay thế thế nào?",
    fr: "Où achetez-vous beurre de baratte, moutarde de Dijon ou Comté au Vietnam, et quelles sont vos astuces de remplacement ?",
    en: "Where do you source cultured butter, Dijon mustard, or Comté in Vietnam — and what are your favorite local swaps?",
  },
  {
    id: "p3",
    vi: "Trong 5 Xốt Mẹ Escoffier (Béchamel, Velouté, Espagnole, Hollandaise, Tomate), bạn thích nấu xốt nào nhất?",
    fr: "Parmi les 5 Sauces Mères d'Escoffier (Béchamel, Velouté, Espagnole, Hollandaise, Tomate), laquelle préférez-vous réussir ?",
    en: "Among Escoffier's 5 Mother Sauces (Béchamel, Velouté, Espagnole, Hollandaise, Tomate), which one do you love making most?",
  },
  {
    id: "p4",
    vi: "Bạn từng thử nấu Pot-au-Feu hay Bœuf Bourguignon rồi so sánh điểm giống thú vị với Phở và Bò Sốt Vang Việt Nam chưa?",
    fr: "Avez-vous déjà comparé un Pot-au-Feu ou un Bœuf Bourguignon avec le Phở et le Bò Sốt Vang vietnamiens ?",
    en: "Have you cooked Pot-au-Feu or Beef Bourguignon and noticed their fascinating kinship with Vietnamese Phở and Bò Sốt Vang?",
  },
  {
    id: "p5",
    vi: "Chia sẻ một bí quyết nhỏ bạn tâm đắc khi khò mặt đường Crème Brûlée, làm vỏ Quiche giòn hay áp chảo vịt Confit nhé!",
    fr: "Partagez votre petit secret pour caraméliser une Crème Brûlée, foncer une Quiche ou dorer un Confit de Canard !",
    en: "Share your favorite trick for crackling Crème Brûlée, crisp Quiche crust, or golden Duck Confit skin!",
  },
];

function isAllowedOrigin(origin: string | null, env: Env): boolean {
  if (!origin) return true;
  if (origin === "https://bepphap.chottoday.com") return true;
  if (origin === "https://bep-phap.pages.dev") return true;
  if (/^https:\/\/[a-z0-9-]+\.bep-phap\.pages\.dev$/i.test(origin)) return true;
  if (/^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(origin)) return true;
  const custom = (env.ALLOWED_ORIGINS || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  return custom.some((a) => origin === a || origin.startsWith(a + ":"));
}

function corsHeaders(request: Request, env: Env): Record<string, string> {
  const origin = request.headers.get("Origin");
  const allowOrigin = origin && isAllowedOrigin(origin, env) ? origin : "https://bepphap.chottoday.com";
  return {
    "Access-Control-Allow-Origin": allowOrigin,
    "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Admin-Token, X-Reader-Token",
    "Access-Control-Max-Age": "86400",
    Vary: "Origin",
  };
}

function jsonResp(request: Request, env: Env, data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      ...corsHeaders(request, env),
    },
  });
}

function getRoomStub(env: Env): DurableObjectStub {
  const id = env.GLOBE_ROOM.idFromName("global-kitchen-v1");
  return env.GLOBE_ROOM.get(id);
}

async function getWatermarkConfig(db: D1Database): Promise<WatermarkConfig> {
  try {
    const row = await db
      .prepare("SELECT value_json FROM site_settings WHERE key = 'watermark_config'")
      .first<{ value_json: string }>();
    if (row && row.value_json) {
      return sanitizeWatermarkConfig(JSON.parse(row.value_json));
    }
  } catch {
    // fallback to default
  }
  return { ...DEFAULT_WATERMARK_CONFIG };
}

interface GuardCheckResult {
  allowed: boolean;
  code?: string;
  reason?: string;
  retryAfterSec?: number;
  remainingHourly?: number;
  strikeCount?: number;
}

type GuardKind =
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

async function callGuardCheck(
  env: Env,
  payload: {
    ipHash: string;
    edgeHash?: string;
    kind: GuardKind;
    volId?: string;
    lang?: string;
    spIdx?: number;
    detail?: string;
  }
): Promise<GuardCheckResult> {
  const resp = await getRoomStub(env).fetch("https://do.internal/internal/guard/check", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return (await resp.json()) as GuardCheckResult;
}

async function callGuardBan(
  env: Env,
  payload: { ipHash: string; edgeHash?: string; durationSec: number; reason: string; detail: string }
): Promise<void> {
  await getRoomStub(env).fetch("https://do.internal/internal/guard/ban", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

async function callConsumeNonce(
  env: Env,
  payload: { nonce: string; expSec: number; ipHash: string; edgeHash?: string }
): Promise<{ ok: boolean; replayed: boolean }> {
  const resp = await getRoomStub(env).fetch("https://do.internal/internal/guard/consume-nonce", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return (await resp.json()) as { ok: boolean; replayed: boolean };
}

function isStrictAllowedBrowserOrigin(origin: string | null, env: Env): boolean {
  if (!origin) return false;
  return isAllowedOrigin(origin, env);
}

function requireEdgeSecret(request: Request, env: Env): boolean {
  const expected = (env.EDGE_GUARD_SECRET || "").trim();
  if (!expected) return false;
  const got = (request.headers.get("X-Edge-Secret") || "").trim();
  if (!got) return false;
  return constantTimeEqual(got, expected);
}

function guardRejectResp(request: Request, env: Env, gate: GuardCheckResult): Response {
  const status = gate.code === "ip_banned" ? 403 : 429;
  return new Response(
    JSON.stringify({
      error: gate.code || "rate_limited",
      reason: gate.reason || undefined,
      retryAfterSec: gate.retryAfterSec || 60,
    }),
    {
      status,
      headers: {
        "Content-Type": "application/json; charset=utf-8",
        "Retry-After": String(gate.retryAfterSec || 60),
        ...corsHeaders(request, env),
      },
    }
  );
}

function r2JsonResp(
  request: Request,
  env: Env,
  body: ReadableStream | ArrayBuffer | string,
  extraHeaders: Record<string, string> = {}
): Response {
  return new Response(body, {
    status: 200,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "private, no-store, no-cache, must-revalidate",
      "X-Robots-Tag": "noindex, nofollow, noai, noimageai",
      ...corsHeaders(request, env),
      ...extraHeaders,
    },
  });
}

function computeBadges(cookedCount: number, messageCount: number, countryCode: string): string[] {
  const badges: string[] = [];
  if (messageCount >= 1) badges.push("first_fire");
  if (cookedCount >= 1) badges.push("home_chef");
  if (cookedCount >= 5) badges.push("master_hearth");
  if (countryCode && countryCode !== "VN") badges.push("spice_scout");
  return badges;
}

function serializeProfile(p: DbProfile) {
  return {
    id: p.id,
    displayName: p.display_name,
    regionId: p.region_id,
    countryCode: p.country_code,
    regionLabel: { vi: p.region_label_vi, ja: p.region_label_it, en: p.region_label_en },
    lat: p.lat,
    lng: p.lng,
    ageGroup: p.age_group || "",
    gender: p.gender || "",
    avatarId: p.avatar_id || "linh",
    uiLang: (p.ui_lang as LangCode) || "vi",
    isMuted: Boolean(p.is_muted),
    cookedCount: Number(p.cooked_count || 0),
    messageCount: Number(p.message_count || 0),
    badges: computeBadges(Number(p.cooked_count || 0), Number(p.message_count || 0), p.country_code),
    createdAt: p.created_at,
  };
}

function formatReactions(rawJson: string, viewerProfileId: string | null) {
  let map: Record<string, string[]> = {};
  try {
    map = JSON.parse(rawJson || "{}");
  } catch {
    map = {};
  }
  const counts: Record<string, number> = { yummy: 0, fire: 0, home: 0, clap: 0 };
  const myReactions: string[] = [];
  for (const key of VALID_REACTIONS) {
    const arr = Array.isArray(map[key]) ? map[key] : [];
    counts[key] = arr.length;
    if (viewerProfileId && arr.includes(viewerProfileId)) myReactions.push(key);
  }
  return { counts, myReactions };
}

function serializeMessage(m: DbMessage, viewerProfileId: string | null) {
  let translations: Record<string, string> = {};
  try {
    translations = JSON.parse(m.translations_json || "{}");
  } catch {
    translations = {};
  }
  let authorMeta: Record<string, unknown> = {};
  try {
    authorMeta = JSON.parse(m.author_meta_json || "{}");
  } catch {
    authorMeta = {};
  }
  return {
    id: m.id,
    channel: m.channel,
    recipeId: m.recipe_id || null,
    profileId: m.profile_id,
    authorName: m.author_name,
    authorAvatar: m.author_avatar,
    authorMeta,
    regionId: m.region_id,
    countryCode: m.country_code,
    regionLabel: { vi: m.region_label_vi, ja: m.region_label_it, en: m.region_label_en },
    lat: m.lat,
    lng: m.lng,
    topicTag: m.topic_tag || "",
    sourceLang: (m.source_lang as LangCode) || "vi",
    originalText: m.original_text,
    translations,
    reactions: formatReactions(m.reactions_json, viewerProfileId),
    isDeleted: Boolean(m.is_deleted),
    createdAt: m.created_at,
  };
}

async function getAuthenticatedProfile(request: Request, env: Env): Promise<DbProfile | null> {
  const auth = request.headers.get("Authorization") || "";
  const match = auth.match(/^Bearer\s+(.+)$/i);
  if (!match) return null;
  const payload = await verifyToken(match[1].trim(), env.TOKEN_HMAC_SECRET);
  if (!payload || payload.role !== "user") return null;
  const row = await env.DB.prepare("SELECT * FROM profiles WHERE id = ?").bind(payload.sub).first<DbProfile>();
  return row || null;
}

async function requireAdmin(request: Request, env: Env): Promise<boolean> {
  const hdr = request.headers.get("X-Admin-Token") || "";
  const bearer = (request.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
  const token = hdr.trim() || bearer.trim();
  if (!token) return false;
  const payload = await verifyToken(token, env.TOKEN_HMAC_SECRET);
  return Boolean(payload && payload.role === "admin");
}

async function getPresence(env: Env): Promise<PresenceSnapshot> {
  const stub = getRoomStub(env);
  const resp = await stub.fetch("https://do.internal/internal/presence");
  return (await resp.json()) as PresenceSnapshot;
}

async function getRecentLights30d(db: D1Database) {
  const rows = await db
    .prepare(
      `SELECT region_id, country_code,
              MAX(region_label_vi) AS label_vi,
              MAX(region_label_it) AS label_it,
              MAX(region_label_en) AS label_en,
              AVG(lat) AS lat, AVG(lng) AS lng,
              COUNT(*) AS activity_count
       FROM profiles
       WHERE last_seen_at >= datetime('now', '-30 days')
       GROUP BY region_id, country_code
       ORDER BY activity_count DESC
       LIMIT 160`
    )
    .all<{
      region_id: string;
      country_code: string;
      label_vi: string;
      label_it: string;
      label_en: string;
      lat: number;
      lng: number;
      activity_count: number;
    }>();
  return (rows.results || []).map((r) => ({
    regionId: r.region_id,
    countryCode: r.country_code,
    labelVi: r.label_vi,
    labelIt: r.label_it,
    labelEn: r.label_en,
    lat: Number(r.lat),
    lng: Number(r.lng),
    activityCount: Number(r.activity_count),
  }));
}

async function getRecipeStats(db: D1Database, viewerProfileId: string | null) {
  const cookedRows = await db
    .prepare("SELECT recipe_id, COUNT(*) AS cnt FROM cooked_checkins GROUP BY recipe_id")
    .all<{ recipe_id: string; cnt: number }>();
  const msgRows = await db
    .prepare("SELECT recipe_id, COUNT(*) AS cnt FROM messages WHERE recipe_id IS NOT NULL AND is_deleted = 0 GROUP BY recipe_id")
    .all<{ recipe_id: string; cnt: number }>();

  const cookedCounts: Record<string, number> = {};
  for (const r of cookedRows.results || []) cookedCounts[r.recipe_id] = Number(r.cnt);
  const commentCounts: Record<string, number> = {};
  for (const r of msgRows.results || []) commentCounts[r.recipe_id] = Number(r.cnt);

  const myCookedIds: string[] = [];
  if (viewerProfileId) {
    const mine = await db
      .prepare("SELECT recipe_id FROM cooked_checkins WHERE profile_id = ?")
      .bind(viewerProfileId)
      .all<{ recipe_id: string }>();
    for (const r of mine.results || []) myCookedIds.push(r.recipe_id);
  }
  return { cookedCounts, commentCounts, myCookedIds };
}

function getTodayPrompt() {
  const dayNum = Math.floor(Date.now() / 86_400_000);
  return DAILY_PROMPTS[dayNum % DAILY_PROMPTS.length];
}

function sanitizeDisplayName(name: string, fallbackVi: string): string {
  const cleaned = (name || "").replace(/\s+/g, " ").trim().slice(0, 32);
  if (cleaned.length >= 2) return cleaned;
  const suffix = String(Math.floor(10 + Math.random() * 90));
  return `${fallbackVi} #${suffix}`.slice(0, 32);
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders(request, env) });
    }

    const url = new URL(request.url);
    const path = url.pathname;

    // 0. Internal Edge Guard Sync endpoints (authenticated via X-Edge-Secret, never public)
    if (path === "/api/internal/edge/bans" && request.method === "GET") {
      if (!requireEdgeSecret(request, env)) {
        return new Response("Forbidden", { status: 403 });
      }
      const resp = await getRoomStub(env).fetch("https://do.internal/internal/guard/edge-bans");
      return new Response(resp.body, {
        status: 200,
        headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
      });
    }

    if (path === "/api/internal/edge/report" && request.method === "POST") {
      if (!requireEdgeSecret(request, env)) {
        return new Response("Forbidden", { status: 403 });
      }
      const body = (await request.json().catch(() => ({}))) as {
        ip?: string;
        edgeHash?: string;
        reason?: string;
        path?: string;
        ua?: string;
        country?: string;
        asn?: string;
        durationSec?: number;
        detail?: string;
      };
      const ip = String(body.ip || "").trim();
      if (!ip) return Response.json({ ok: false }, { status: 400 });
      const pseudoMeta = {
        ip,
        ua: String(body.ua || ""),
        country: String(body.country || ""),
        asn: String(body.asn || ""),
        origin: "",
        secFetchSite: "",
        secFetchMode: "",
      };
      const hashes = await computeClientHashes(pseudoMeta, env.TOKEN_HMAC_SECRET, env.EDGE_GUARD_SECRET);
      const reason = String(body.reason || "edge_bot_blocked").slice(0, 48);
      const detail = String(body.detail || body.path || "").slice(0, 160);
      await Promise.all([
        callGuardBan(env, {
          ipHash: hashes.ipHash,
          edgeHash: body.edgeHash || hashes.edgeHash,
          durationSec: Number(body.durationSec || 86400),
          reason,
          detail,
        }),
        logSecurityEvent(env.DB, {
          eventType: reason,
          ipHash: hashes.ipHash,
          country: pseudoMeta.country,
          asn: pseudoMeta.asn,
          uaSnippet: pseudoMeta.ua,
          path: String(body.path || ""),
          detail: detail || "Blocked & auto-banned at Pages edge",
        }),
      ]);
      return Response.json({ ok: true, ipHash: hashes.ipHash, edgeHash: body.edgeHash || hashes.edgeHash });
    }

    // WebSocket upgrade (enforce global IP-ban + bot UA gate)
    if (path === "/ws" && request.headers.get("Upgrade") === "websocket") {
      const wsMeta = getClientMeta(request);
      const wsHashes = await computeClientHashes(wsMeta, env.TOKEN_HMAC_SECRET, env.EDGE_GUARD_SECRET);
      if (isBlockedBotUa(wsMeta.ua)) {
        await callGuardCheck(env, { ipHash: wsHashes.ipHash, edgeHash: wsHashes.edgeHash, kind: "bot_ua", detail: "ws_bot_ua" });
        return new Response("Forbidden", { status: 403 });
      }
      const wsGate = await callGuardCheck(env, { ipHash: wsHashes.ipHash, edgeHash: wsHashes.edgeHash, kind: "global_check" });
      if (!wsGate.allowed) {
        return new Response("Forbidden", { status: 403 });
      }
      const token = url.searchParams.get("token") || "";
      const uiLangParam = (url.searchParams.get("lang") || "vi") as LangCode;
      const stub = getRoomStub(env);
      const doUrl = new URL("https://do.internal/ws");
      doUrl.searchParams.set("uiLang", uiLangParam);

      if (token) {
        const payload = await verifyToken(token, env.TOKEN_HMAC_SECRET);
        if (payload && payload.role === "user") {
          const prof = await env.DB.prepare("SELECT * FROM profiles WHERE id = ?").bind(payload.sub).first<DbProfile>();
          if (prof) {
            await env.DB.prepare("UPDATE profiles SET last_seen_at = ? WHERE id = ?")
              .bind(new Date().toISOString(), prof.id)
              .run();
            doUrl.searchParams.set("profileId", prof.id);
            doUrl.searchParams.set("displayName", prof.display_name);
            doUrl.searchParams.set("avatarId", prof.avatar_id || "linh");
            doUrl.searchParams.set("regionId", prof.region_id);
            doUrl.searchParams.set("countryCode", prof.country_code);
            doUrl.searchParams.set("labelVi", prof.region_label_vi);
            doUrl.searchParams.set("labelIt", prof.region_label_it);
            doUrl.searchParams.set("labelEn", prof.region_label_en);
            doUrl.searchParams.set("lat", String(prof.lat));
            doUrl.searchParams.set("lng", String(prof.lng));
          }
        }
      }
      return stub.fetch(new Request(doUrl.toString(), request));
    }

    try {
      // 1. Health check
      if (path === "/api/health" && request.method === "GET") {
        return jsonResp(request, env, {
          ok: true,
          service: "bep-phap-community-api",
          primaryModel: env.PRIMARY_AI_MODEL || "@cf/google/gemma-4-26b-a4b-it",
          localModelHookConfigured: Boolean((env.LOCAL_TRANSLATE_URL || "").trim()),
          vaultEnabled: Boolean(env.CONTENT_VAULT),
          edgeGuardSynced: Boolean((env.EDGE_GUARD_SECRET || "").trim()),
          time: new Date().toISOString(),
        });
      }

      // 1b. Honeypot anti-bot trap routes (never clicked by human readers)
      if (
        path === "/api/export-all-recipes.json" ||
        path === "/api/dump" ||
        path === "/volumes/full-dump.js" ||
        path === "/sitemap-all-recipes.xml" ||
        path === "/export.json" ||
        path.startsWith("/pdf/")
      ) {
        const isAdm = await requireAdmin(request, env);
        if (!isAdm) {
          const meta = getClientMeta(request);
          const { ipHash, edgeHash } = await computeClientHashes(meta, env.TOKEN_HMAC_SECRET, env.EDGE_GUARD_SECRET);
          await Promise.all([
            callGuardBan(env, { ipHash, edgeHash, durationSec: 86400, reason: "honeypot", detail: path }),
            logSecurityEvent(env.DB, {
              eventType: "honeypot_ban",
              ipHash,
              country: meta.country,
              asn: meta.asn,
              uaSnippet: meta.ua,
              path,
              detail: "Automated honeypot trap triggered; IP banned 24h+",
            }),
          ]);
        }
        return jsonResp(request, env, { error: "forbidden" }, 403);
      }

      // 1b-global. Global IP-Ban Gate across ALL non-admin endpoints
      const isPublicAdminRoute = path === "/api/admin/login" || path.startsWith("/api/admin/");
      const reqMeta = getClientMeta(request);
      const reqHashes = await computeClientHashes(reqMeta, env.TOKEN_HMAC_SECRET, env.EDGE_GUARD_SECRET);
      if (!isPublicAdminRoute) {
        const isAdmBypass = await requireAdmin(request, env);
        if (!isAdmBypass) {
          const gCheck = await callGuardCheck(env, {
            ipHash: reqHashes.ipHash,
            edgeHash: reqHashes.edgeHash,
            kind: "global_check",
          });
          if (!gCheck.allowed) {
            return guardRejectResp(request, env, gCheck);
          }
        }
      }

      // 1c. Public content protection config (dynamic non-destructive watermark + optional Turnstile)
      if (path === "/api/content/config" && request.method === "GET") {
        const watermark = await getWatermarkConfig(env.DB);
        const tsSite = (env.TURNSTILE_SITE_KEY || "").trim();
        const tsSec = (env.TURNSTILE_SECRET_KEY || "").trim();
        const turnstileEnabled = Boolean(tsSite && tsSec);
        return jsonResp(request, env, {
          watermark,
          turnstileEnabled,
          turnstileSiteKey: turnstileEnabled ? tsSite : "",
          protectionMode: turnstileEnabled ? "turnstile+pow" : "pow",
        });
      }

      // 1d. Anti-bot challenge issuance
      if (path === "/api/content/challenge" && request.method === "POST") {
        const meta = reqMeta;
        const { ipHash, uaHash, edgeHash } = reqHashes;
        if (isBlockedBotUa(meta.ua)) {
          const gate = await callGuardCheck(env, { ipHash, edgeHash, kind: "bot_ua", detail: meta.ua.slice(0, 80) });
          await logSecurityEvent(env.DB, {
            eventType: "bot_ua_banned",
            ipHash,
            country: meta.country,
            asn: meta.asn,
            uaSnippet: meta.ua,
            path,
            detail: "Blocked & auto-banned automated HTTP/scraper User-Agent",
          });
          return guardRejectResp(request, env, gate);
        }
        if (!isStrictAllowedBrowserOrigin(meta.origin || null, env)) {
          const gate = await callGuardCheck(env, { ipHash, edgeHash, kind: "origin_fail", detail: `origin=${meta.origin || "empty"}` });
          await logSecurityEvent(env.DB, {
            eventType: gate.code === "ip_banned" ? "origin_spoof_ban" : "origin_rejected",
            ipHash,
            country: meta.country,
            asn: meta.asn,
            uaSnippet: meta.ua,
            path,
            detail: `Missing/disallowed Origin: ${meta.origin || "(none)"}`,
          });
          return jsonResp(request, env, { error: gate.code || "origin_forbidden" }, 403);
        }
        const gate = await callGuardCheck(env, { ipHash, edgeHash, kind: "challenge" });
        if (!gate.allowed) {
          return guardRejectResp(request, env, gate);
        }
        const strikes = Number(gate.strikeCount || 0);
        const difficulty = strikes >= 2 ? 16 : strikes >= 1 ? 15 : 13;
        const ch = await issueChallenge(ipHash, uaHash, env.TOKEN_HMAC_SECRET, difficulty);
        const tsSite = (env.TURNSTILE_SITE_KEY || "").trim();
        const tsSec = (env.TURNSTILE_SECRET_KEY || "").trim();
        return jsonResp(request, env, {
          ...ch,
          turnstileRequired: Boolean(tsSite && tsSec),
          turnstileSiteKey: tsSite && tsSec ? tsSite : "",
        });
      }

      // 1e. Verify challenge (+ single-use nonce + Turnstile if configured) and mint short-lived Reader Session Token
      if (path === "/api/content/session" && request.method === "POST") {
        const meta = reqMeta;
        const { ipHash, uaHash, edgeHash } = reqHashes;
        if (isBlockedBotUa(meta.ua)) {
          const gate = await callGuardCheck(env, { ipHash, edgeHash, kind: "bot_ua", detail: meta.ua.slice(0, 80) });
          return guardRejectResp(request, env, gate);
        }
        if (!isStrictAllowedBrowserOrigin(meta.origin || null, env)) {
          await callGuardCheck(env, { ipHash, edgeHash, kind: "origin_fail", detail: `session_origin=${meta.origin || "empty"}` });
          return jsonResp(request, env, { error: "origin_forbidden" }, 403);
        }
        const body = (await request.json().catch(() => ({}))) as {
          nonce?: string;
          exp?: number;
          difficulty?: number;
          sig?: string;
          solution?: string;
          cfTurnstileToken?: string;
        };
        const powOk = await verifyChallenge(
          {
            nonce: String(body.nonce || ""),
            exp: Number(body.exp || 0),
            difficulty: Number(body.difficulty || 0),
            sig: String(body.sig || ""),
            solution: String(body.solution || ""),
          },
          ipHash,
          uaHash,
          env.TOKEN_HMAC_SECRET
        );
        if (!powOk) {
          const st = await callGuardCheck(env, { ipHash, edgeHash, kind: "auth_fail", detail: "invalid_pow" });
          await logSecurityEvent(env.DB, {
            eventType: st.code === "ip_banned" ? "auth_abuse_ban" : "challenge_failed",
            ipHash,
            country: meta.country,
            asn: meta.asn,
            uaSnippet: meta.ua,
            path,
            detail: "Invalid or expired reader challenge proof",
          });
          return jsonResp(request, env, { error: st.code === "ip_banned" ? "ip_banned" : "invalid_challenge" }, 403);
        }
        // Single-use nonce enforcement (prevents solving 1 PoW and replaying it)
        const nonceCheck = await callConsumeNonce(env, {
          nonce: String(body.nonce || ""),
          expSec: Number(body.exp || 0),
          ipHash,
          edgeHash,
        });
        if (!nonceCheck.ok) {
          await logSecurityEvent(env.DB, {
            eventType: "nonce_replay",
            ipHash,
            country: meta.country,
            asn: meta.asn,
            uaSnippet: meta.ua,
            path,
            detail: "Replayed single-use PoW challenge nonce",
          });
          return jsonResp(request, env, { error: "challenge_replayed" }, 403);
        }
        const tsSec = (env.TURNSTILE_SECRET_KEY || "").trim();
        if (tsSec) {
          const expectedHosts = (env.TURNSTILE_HOSTNAMES || "bepphap.chottoday.com,bep-phap.pages.dev")
            .split(",")
            .map((h) => h.trim())
            .filter(Boolean);
          const tsRes = await verifyTurnstile(
            String(body.cfTurnstileToken || ""),
            meta.ip,
            tsSec,
            "reader_session",
            expectedHosts
          );
          if (!tsRes.ok) {
            await callGuardCheck(env, { ipHash, edgeHash, kind: "auth_fail", detail: tsRes.reason || "turnstile_failed" });
            await logSecurityEvent(env.DB, {
              eventType: "turnstile_failed",
              ipHash,
              country: meta.country,
              asn: meta.asn,
              uaSnippet: meta.ua,
              path,
              detail: `Turnstile rejected: ${tsRes.reason || "unknown"}`,
            });
            return jsonResp(request, env, { error: "turnstile_failed" }, 403);
          }
        }
        const session = await signReaderToken(ipHash, uaHash, env.TOKEN_HMAC_SECRET, 900);
        return jsonResp(request, env, session);
      }

      // 1f. Private R2 Content Vault endpoints (Volume Meta, Per-Spread Payload, Pantry Swaps)
      if (path.startsWith("/api/content/") && request.method === "GET") {
        const isAdm = await requireAdmin(request, env);
        const meta = reqMeta;
        const { ipHash, uaHash, edgeHash } = reqHashes;

        if (!isAdm) {
          if (isBlockedBotUa(meta.ua)) {
            const gate = await callGuardCheck(env, { ipHash, edgeHash, kind: "bot_ua", detail: meta.ua.slice(0, 80) });
            await logSecurityEvent(env.DB, {
              eventType: "bot_ua_banned",
              ipHash,
              country: meta.country,
              asn: meta.asn,
              uaSnippet: meta.ua,
              path,
              detail: "Blocked & auto-banned bot UA on vault endpoint",
            });
            return guardRejectResp(request, env, gate);
          }
          if (!isStrictAllowedBrowserOrigin(meta.origin || null, env)) {
            const gate = await callGuardCheck(env, { ipHash, edgeHash, kind: "origin_fail", detail: `vault_origin=${meta.origin || "empty"}` });
            await logSecurityEvent(env.DB, {
              eventType: gate.code === "ip_banned" ? "origin_spoof_ban" : "origin_rejected",
              ipHash,
              country: meta.country,
              asn: meta.asn,
              uaSnippet: meta.ua,
              path,
              detail: `Direct vault probe without allowed browser Origin`,
            });
            return jsonResp(request, env, { error: gate.code || "origin_forbidden" }, 403);
          }
          const rawAuth = request.headers.get("X-Reader-Token") || (request.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
          const verified = await verifyReaderToken(rawAuth.trim(), ipHash, uaHash, env.TOKEN_HMAC_SECRET);
          if (!verified) {
            const st = await callGuardCheck(env, { ipHash, edgeHash, kind: "auth_fail", detail: "missing_or_invalid_reader_token" });
            if (st.code === "ip_banned") {
              await logSecurityEvent(env.DB, {
                eventType: "auth_abuse_ban",
                ipHash,
                country: meta.country,
                asn: meta.asn,
                uaSnippet: meta.ua,
                path,
                detail: "Repeated unauthorized vault probes; IP banned",
              });
              return guardRejectResp(request, env, st);
            }
            return jsonResp(request, env, { error: "reader_session_required" }, 401);
          }
        }

        const volMetaMatch = path.match(/^\/api\/content\/volume\/(vol-\d{2})\/meta$/);
        if (volMetaMatch) {
          if (!isAdm) {
            const gate = await callGuardCheck(env, { ipHash, edgeHash, kind: "meta", volId: volMetaMatch[1] });
            if (!gate.allowed) {
              await logSecurityEvent(env.DB, {
                eventType: gate.reason || gate.code || "rate_limited",
                ipHash,
                country: meta.country,
                asn: meta.asn,
                uaSnippet: meta.ua,
                path,
                detail: `code=${gate.code} retryAfter=${gate.retryAfterSec || 60}s`,
              });
              return guardRejectResp(request, env, gate);
            }
          }
          const obj = await env.CONTENT_VAULT.get(`v1/volumes/${volMetaMatch[1]}/meta.json`);
          if (!obj) return jsonResp(request, env, { error: "not_found" }, 404);
          return r2JsonResp(request, env, obj.body);
        }

        const spreadMatch = path.match(/^\/api\/content\/spread\/(vol-\d{2})\/(vi|fr|en)\/(\d{1,2})$/);
        if (spreadMatch) {
          const [, volId, langCode, spStr] = spreadMatch;
          const spIdx = Number(spStr);
          if (!isAdm) {
            const gate = await callGuardCheck(env, { ipHash, edgeHash, kind: "spread", volId, lang: langCode, spIdx });
            if (!gate.allowed) {
              await logSecurityEvent(env.DB, {
                eventType: gate.reason || gate.code || "rate_limited",
                ipHash,
                country: meta.country,
                asn: meta.asn,
                uaSnippet: meta.ua,
                path,
                detail: `code=${gate.code} vol=${volId} lang=${langCode} sp=${spIdx} retry=${gate.retryAfterSec || 60}s`,
              });
              return guardRejectResp(request, env, gate);
            }
          }
          const obj = await env.CONTENT_VAULT.get(`v1/spreads/${volId}/${langCode}/${spIdx}.json`);
          if (!obj) return jsonResp(request, env, { error: "not_found" }, 404);
          return r2JsonResp(request, env, obj.body);
        }

        if (path === "/api/content/pantry-swaps") {
          if (!isAdm) {
            const gate = await callGuardCheck(env, { ipHash, edgeHash, kind: "pantry" });
            if (!gate.allowed) {
              await logSecurityEvent(env.DB, {
                eventType: gate.reason || gate.code || "rate_limited",
                ipHash,
                country: meta.country,
                asn: meta.asn,
                uaSnippet: meta.ua,
                path,
                detail: `pantry retry=${gate.retryAfterSec || 60}s`,
              });
              return guardRejectResp(request, env, gate);
            }
          }
          const obj = await env.CONTENT_VAULT.get("v1/pantry_swaps.json");
          if (!obj) return jsonResp(request, env, { error: "not_found" }, 404);
          return r2JsonResp(request, env, obj.body);
        }
      }

      // 2. Locations catalog
      if (path === "/api/locations" && request.method === "GET") {
        return jsonResp(request, env, { countries: COUNTRY_META, locations: LOCATIONS });
      }

      // 3. Bootstrap community stage
      if (path === "/api/bootstrap" && request.method === "GET") {
        if (isBlockedBotUa(reqMeta.ua)) {
          const g = await callGuardCheck(env, { ipHash: reqHashes.ipHash, edgeHash: reqHashes.edgeHash, kind: "bot_ua", detail: "bootstrap_bot_ua" });
          return guardRejectResp(request, env, g);
        }
        const readGate = await callGuardCheck(env, { ipHash: reqHashes.ipHash, edgeHash: reqHashes.edgeHash, kind: "community_read" });
        if (!readGate.allowed) return guardRejectResp(request, env, readGate);
        const channel = VALID_CHANNELS.has(url.searchParams.get("channel") || "")
          ? (url.searchParams.get("channel") as string)
          : "lobby";
        const viewer = await getAuthenticatedProfile(request, env);

        const [presence, recentLights30d, recipeStats, annRow, chCountsRows, msgRows] = await Promise.all([
          getPresence(env),
          getRecentLights30d(env.DB),
          getRecipeStats(env.DB, viewer?.id || null),
          env.DB.prepare("SELECT value_json FROM site_settings WHERE key = 'pinned_announcement'").first<{
            value_json: string;
          }>(),
          env.DB.prepare(
            "SELECT channel, COUNT(*) AS cnt FROM messages WHERE is_deleted = 0 GROUP BY channel"
          ).all<{ channel: string; cnt: number }>(),
          env.DB.prepare(
            "SELECT * FROM messages WHERE channel = ? AND is_deleted = 0 ORDER BY created_at DESC LIMIT 40"
          )
            .bind(channel)
            .all<DbMessage>(),
        ]);

        let pinnedAnnouncement = null;
        if (annRow) {
          try {
            const parsed = JSON.parse(annRow.value_json);
            if (parsed && parsed.originalText) pinnedAnnouncement = parsed;
          } catch {
            pinnedAnnouncement = null;
          }
        }

        const channelCounts: Record<string, number> = { lobby: 0, pantry: 0, sos: 0, regional: 0, recipe: 0 };
        for (const row of chCountsRows.results || []) channelCounts[row.channel] = Number(row.cnt);

        return jsonResp(request, env, {
          presence,
          recentLights30d,
          pinnedAnnouncement,
          dailyPrompt: getTodayPrompt(),
          channelCounts,
          messages: (msgRows.results || []).reverse().map((m) => serializeMessage(m, viewer?.id || null)),
          recipeStats,
          me: viewer ? serializeProfile(viewer) : null,
        });
      }

      // 4. Create Kitchen Passport ("Thẻ Bếp")
      if (path === "/api/passport" && request.method === "POST") {
        const passGate = await callGuardCheck(env, { ipHash: reqHashes.ipHash, edgeHash: reqHashes.edgeHash, kind: "passport_create" });
        if (!passGate.allowed) return guardRejectResp(request, env, passGate);
        const body = (await request.json()) as Record<string, unknown>;
        const regionId = String(body.regionId || "").trim();
        const loc = getLocationById(regionId);
        if (!loc) {
          return jsonResp(request, env, { error: "invalid_region", message: "Vui lòng chọn khu vực sinh sống hợp lệ." }, 400);
        }
        const uiLang = (body.uiLang === "fr" || body.uiLang === "en" ? body.uiLang : "vi") as LangCode;
        const avatarId = VALID_AVATARS.has(String(body.avatarId || "")) ? String(body.avatarId) : "hana";
        const ageGroup = ["", "u20", "20s", "30s", "40s", "50p"].includes(String(body.ageGroup || ""))
          ? String(body.ageGroup || "")
          : "";
        const gender = ["", "female", "male", "other", "private"].includes(String(body.gender || ""))
          ? String(body.gender || "")
          : "";
        const displayName = sanitizeDisplayName(String(body.displayName || ""), `Bếp ${loc.vi}`);

        const id = randomId("u");
        const recoveryCode = generateRecoveryCode();
        const recoveryHash = await sha256Hex(normalizeRecoveryCode(recoveryCode));
        const now = new Date().toISOString();

        await env.DB.prepare(
          `INSERT INTO profiles (
            id, recovery_hash, display_name, region_id, country_code,
            region_label_vi, region_label_it, region_label_en,
            lat, lng, age_group, gender, avatar_id, ui_lang,
            created_at, last_seen_at
          ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
        )
          .bind(
            id,
            recoveryHash,
            displayName,
            loc.id,
            loc.countryCode,
            loc.vi,
            loc.fr,
            loc.en,
            loc.lat,
            loc.lng,
            ageGroup,
            gender,
            avatarId,
            uiLang,
            now,
            now
          )
          .run();

        const prof = await env.DB.prepare("SELECT * FROM profiles WHERE id = ?").bind(id).first<DbProfile>();
        const token = await signToken(id, "user", env.TOKEN_HMAC_SECRET, USER_TOKEN_TTL);
        return jsonResp(request, env, { token, recoveryCode, profile: serializeProfile(prof!) }, 201);
      }

      // 5. Recover Kitchen Passport
      if (path === "/api/passport/recover" && request.method === "POST") {
        const body = (await request.json()) as { recoveryCode?: string };
        const norm = normalizeRecoveryCode(String(body.recoveryCode || ""));
        if (norm.length < 8) {
          return jsonResp(request, env, { error: "invalid_code", message: "Mã khôi phục không hợp lệ." }, 400);
        }
        const hash = await sha256Hex(norm);
        const prof = await env.DB.prepare("SELECT * FROM profiles WHERE recovery_hash = ?").bind(hash).first<DbProfile>();
        if (!prof) {
          return jsonResp(request, env, { error: "not_found", message: "Không tìm thấy Thẻ Bếp với mã này." }, 404);
        }
        await env.DB.prepare("UPDATE profiles SET last_seen_at = ? WHERE id = ?")
          .bind(new Date().toISOString(), prof.id)
          .run();
        const token = await signToken(prof.id, "user", env.TOKEN_HMAC_SECRET, USER_TOKEN_TTL);
        return jsonResp(request, env, { token, profile: serializeProfile(prof) });
      }

      // 6. Get / Update / Logout current Kitchen Passport
      if (path === "/api/passport/me" && request.method === "GET") {
        const prof = await getAuthenticatedProfile(request, env);
        if (!prof) return jsonResp(request, env, { error: "unauthorized" }, 401);
        return jsonResp(request, env, { profile: serializeProfile(prof) });
      }

      if (path === "/api/passport" && request.method === "PATCH") {
        const prof = await getAuthenticatedProfile(request, env);
        if (!prof) return jsonResp(request, env, { error: "unauthorized" }, 401);
        const body = (await request.json()) as Record<string, unknown>;
        const regionId = body.regionId ? String(body.regionId).trim() : prof.region_id;
        const loc = getLocationById(regionId);
        if (!loc) return jsonResp(request, env, { error: "invalid_region" }, 400);

        const displayName =
          body.displayName !== undefined
            ? sanitizeDisplayName(String(body.displayName || ""), `Bếp ${loc.vi}`)
            : prof.display_name;
        const avatarId =
          body.avatarId && VALID_AVATARS.has(String(body.avatarId)) ? String(body.avatarId) : prof.avatar_id;
        const ageGroup =
          body.ageGroup !== undefined && ["", "u20", "20s", "30s", "40s", "50p"].includes(String(body.ageGroup))
            ? String(body.ageGroup)
            : prof.age_group;
        const gender =
          body.gender !== undefined && ["", "female", "male", "other", "private"].includes(String(body.gender))
            ? String(body.gender)
            : prof.gender;
        const uiLang =
          body.uiLang === "vi" || body.uiLang === "fr" || body.uiLang === "en" ? body.uiLang : prof.ui_lang;
        const now = new Date().toISOString();

        await env.DB.prepare(
          `UPDATE profiles SET
            display_name = ?, region_id = ?, country_code = ?,
            region_label_vi = ?, region_label_it = ?, region_label_en = ?,
            lat = ?, lng = ?, age_group = ?, gender = ?, avatar_id = ?, ui_lang = ?, last_seen_at = ?
           WHERE id = ?`
        )
          .bind(
            displayName,
            loc.id,
            loc.countryCode,
            loc.vi,
            loc.fr,
            loc.en,
            loc.lat,
            loc.lng,
            ageGroup,
            gender,
            avatarId,
            uiLang,
            now,
            prof.id
          )
          .run();

        const updated = (await env.DB.prepare("SELECT * FROM profiles WHERE id = ?").bind(prof.id).first<DbProfile>())!;
        await getRoomStub(env).fetch("https://do.internal/internal/profile-updated", {
          method: "POST",
          body: JSON.stringify({
            profileId: updated.id,
            displayName: updated.display_name,
            avatarId: updated.avatar_id,
            regionId: updated.region_id,
            countryCode: updated.country_code,
            regionLabelVi: updated.region_label_vi,
            regionLabelIt: updated.region_label_it,
            regionLabelEn: updated.region_label_en,
            lat: updated.lat,
            lng: updated.lng,
            uiLang: updated.ui_lang,
          }),
        });
        return jsonResp(request, env, { profile: serializeProfile(updated) });
      }

      if (path === "/api/passport/logout" && request.method === "POST") {
        const prof = await getAuthenticatedProfile(request, env);
        if (prof) {
          await getRoomStub(env).fetch("https://do.internal/internal/profile-logout", {
            method: "POST",
            body: JSON.stringify({ profileId: prof.id }),
          });
        }
        return jsonResp(request, env, { ok: true });
      }

      // 7. Messages feed & post
      if (path === "/api/messages" && request.method === "GET") {
        const readGate = await callGuardCheck(env, { ipHash: reqHashes.ipHash, edgeHash: reqHashes.edgeHash, kind: "community_read" });
        if (!readGate.allowed) return guardRejectResp(request, env, readGate);
        const viewer = await getAuthenticatedProfile(request, env);
        const channel = url.searchParams.get("channel") || "";
        const recipeId = url.searchParams.get("recipeId") || "";
        const regionId = url.searchParams.get("regionId") || "";
        const limit = Math.min(80, Math.max(1, Number(url.searchParams.get("limit") || 40)));

        let sql = "SELECT * FROM messages WHERE is_deleted = 0";
        const binds: unknown[] = [];
        if (recipeId) {
          sql += " AND recipe_id = ?";
          binds.push(recipeId);
        } else if (channel && VALID_CHANNELS.has(channel)) {
          sql += " AND channel = ?";
          binds.push(channel);
        }
        if (regionId) {
          sql += " AND region_id = ?";
          binds.push(regionId);
        }
        sql += " ORDER BY created_at DESC LIMIT ?";
        binds.push(limit);

        const rows = await env.DB.prepare(sql).bind(...binds).all<DbMessage>();
        return jsonResp(request, env, {
          messages: (rows.results || []).reverse().map((m) => serializeMessage(m, viewer?.id || null)),
        });
      }

      if (path === "/api/messages" && request.method === "POST") {
        const prof = await getAuthenticatedProfile(request, env);
        if (!prof) return jsonResp(request, env, { error: "unauthorized" }, 401);
        if (prof.is_muted) {
          return jsonResp(request, env, { error: "muted", message: "Tài khoản đang tạm khóa gửi tin nhắn." }, 403);
        }

        const body = (await request.json()) as {
          text?: string;
          channel?: string;
          recipeId?: string | null;
          topicTag?: string;
          uiLang?: LangCode;
        };
        const text = (body.text || "").trim();
        if (text.length < 1 || text.length > 800) {
          return jsonResp(request, env, { error: "invalid_length", message: "Nội dung từ 1 đến 800 ký tự." }, 400);
        }
        const urlMatches = text.match(/https?:\/\//gi) || [];
        if (urlMatches.length > 2) {
          return jsonResp(request, env, { error: "too_many_links", message: "Vui lòng không gắn quá 2 liên kết." }, 400);
        }

        const rateResp = await getRoomStub(env).fetch("https://do.internal/internal/rate-check", {
          method: "POST",
          body: JSON.stringify({ profileId: prof.id, maxPerMinute: 6 }),
        });
        const rate = (await rateResp.json()) as { allowed: boolean; retryAfterSec?: number };
        if (!rate.allowed) {
          return jsonResp(
            request,
            env,
            { error: "rate_limited", message: `Vui lòng đợi ${rate.retryAfterSec || 10}s trước khi gửi tiếp.` },
            429
          );
        }

        const channel = VALID_CHANNELS.has(body.channel || "") ? (body.channel as string) : "lobby";
        const recipeId = body.recipeId ? String(body.recipeId).slice(0, 80) : null;
        const topicTag = body.topicTag ? String(body.topicTag).slice(0, 40) : "";
        const hintLang: LangCode =
          body.uiLang === "fr" || body.uiLang === "en" ? body.uiLang : (prof.ui_lang as LangCode) || "vi";
        const sourceLang = detectLang(text, hintLang);
        const allLangs: LangCode[] = ["vi", "fr", "en"];
        const targetLangs = allLangs.filter((l) => l !== sourceLang);

        const tr = await translateText(env, text, sourceLang, targetLangs);

        const msgId = randomId("m");
        const now = new Date().toISOString();
        const authorMeta = {
          ageGroup: prof.age_group || "",
          gender: prof.gender || "",
          badges: computeBadges(prof.cooked_count, prof.message_count + 1, prof.country_code),
        };

        await env.DB.batch([
          env.DB.prepare(
            `INSERT INTO messages (
              id, channel, recipe_id, profile_id, author_name, author_avatar, author_meta_json,
              region_id, country_code, region_label_vi, region_label_it, region_label_en,
              lat, lng, topic_tag, source_lang, original_text, translations_json, reactions_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', ?)`
          ).bind(
            msgId,
            channel,
            recipeId,
            prof.id,
            prof.display_name,
            prof.avatar_id || "linh",
            JSON.stringify(authorMeta),
            prof.region_id,
            prof.country_code,
            prof.region_label_vi,
            prof.region_label_it,
            prof.region_label_en,
            prof.lat,
            prof.lng,
            topicTag,
            sourceLang,
            text,
            JSON.stringify(tr.translations),
            now
          ),
          env.DB.prepare("UPDATE profiles SET message_count = message_count + 1, last_seen_at = ? WHERE id = ?").bind(
            now,
            prof.id
          ),
        ]);

        const saved = (await env.DB.prepare("SELECT * FROM messages WHERE id = ?").bind(msgId).first<DbMessage>())!;
        const serialized = serializeMessage(saved, prof.id);

        await getRoomStub(env).fetch("https://do.internal/internal/broadcast", {
          method: "POST",
          body: JSON.stringify({
            type: "new_message",
            data: { message: serialized, translationProvider: tr.provider },
          }),
        });

        return jsonResp(
          request,
          env,
          { message: serialized, translationProvider: tr.provider, capReached: tr.capReached },
          201
        );
      }

      // 8. Translate on-demand
      const trMatch = path.match(/^\/api\/messages\/([^/]+)\/translate$/);
      if (trMatch && request.method === "POST") {
        const trGate = await callGuardCheck(env, { ipHash: reqHashes.ipHash, edgeHash: reqHashes.edgeHash, kind: "translate" });
        if (!trGate.allowed) return guardRejectResp(request, env, trGate);
        const msgId = trMatch[1];
        const body = (await request.json()) as { targetLang?: LangCode };
        const row = await env.DB.prepare("SELECT * FROM messages WHERE id = ? AND is_deleted = 0")
          .bind(msgId)
          .first<DbMessage>();
        if (!row) return jsonResp(request, env, { error: "not_found" }, 404);

        let translations: Partial<Record<LangCode, string>> = {};
        try {
          translations = JSON.parse(row.translations_json || "{}");
        } catch {
          translations = {};
        }
        const sourceLang = (row.source_lang as LangCode) || "vi";
        translations[sourceLang] = row.original_text;
        const targets: LangCode[] =
          body.targetLang && ["vi", "fr", "en"].includes(body.targetLang)
            ? [body.targetLang]
            : (["vi", "fr", "en"] as LangCode[]).filter((l) => !translations[l]);

        const missing = targets.filter((l) => !translations[l]);
        if (missing.length > 0) {
          const tr = await translateText(env, row.original_text, sourceLang, missing);
          Object.assign(translations, tr.translations);
          await env.DB.prepare("UPDATE messages SET translations_json = ? WHERE id = ?")
            .bind(JSON.stringify(translations), msgId)
            .run();
          await getRoomStub(env).fetch("https://do.internal/internal/broadcast", {
            method: "POST",
            body: JSON.stringify({ type: "message_translated", data: { id: msgId, translations } }),
          });
        }
        return jsonResp(request, env, { id: msgId, translations });
      }

      // 9. Reactions
      const reactMatch = path.match(/^\/api\/messages\/([^/]+)\/react$/);
      if (reactMatch && request.method === "POST") {
        const prof = await getAuthenticatedProfile(request, env);
        if (!prof) return jsonResp(request, env, { error: "unauthorized" }, 401);
        const msgId = reactMatch[1];
        const body = (await request.json()) as { reaction?: string };
        const key = String(body.reaction || "");
        if (!VALID_REACTIONS.has(key)) return jsonResp(request, env, { error: "invalid_reaction" }, 400);

        const row = await env.DB.prepare("SELECT reactions_json FROM messages WHERE id = ? AND is_deleted = 0")
          .bind(msgId)
          .first<{ reactions_json: string }>();
        if (!row) return jsonResp(request, env, { error: "not_found" }, 404);

        let map: Record<string, string[]> = {};
        try {
          map = JSON.parse(row.reactions_json || "{}");
        } catch {
          map = {};
        }
        const arr = new Set<string>(Array.isArray(map[key]) ? map[key] : []);
        if (arr.has(prof.id)) arr.delete(prof.id);
        else arr.add(prof.id);
        map[key] = Array.from(arr);

        await env.DB.prepare("UPDATE messages SET reactions_json = ? WHERE id = ?")
          .bind(JSON.stringify(map), msgId)
          .run();

        const summary = formatReactions(JSON.stringify(map), null);
        await getRoomStub(env).fetch("https://do.internal/internal/broadcast", {
          method: "POST",
          body: JSON.stringify({ type: "reaction_update", data: { id: msgId, counts: summary.counts } }),
        });
        return jsonResp(request, env, { id: msgId, reactions: formatReactions(JSON.stringify(map), prof.id) });
      }

      // 10. Report message
      const reportMatch = path.match(/^\/api\/messages\/([^/]+)\/report$/);
      if (reportMatch && request.method === "POST") {
        const msgId = reportMatch[1];
        const viewer = await getAuthenticatedProfile(request, env);
        const body = (await request.json()) as { reason?: string };
        const reason = String(body.reason || "Inappropriate content").trim().slice(0, 200);
        const repId = randomId("rep");
        await env.DB.prepare(
          "INSERT INTO reports (id, message_id, reporter_profile_id, reason, status, created_at) VALUES (?, ?, ?, ?, 'open', ?)"
        )
          .bind(repId, msgId, viewer?.id || null, reason, new Date().toISOString())
          .run();
        return jsonResp(request, env, { ok: true, id: repId }, 201);
      }

      // 11. Recipe check-ins
      if (path === "/api/recipes/stats" && request.method === "GET") {
        const viewer = await getAuthenticatedProfile(request, env);
        return jsonResp(request, env, await getRecipeStats(env.DB, viewer?.id || null));
      }

      const cookedMatch = path.match(/^\/api\/recipes\/([^/]+)\/cooked$/);
      if (cookedMatch && request.method === "POST") {
        const prof = await getAuthenticatedProfile(request, env);
        if (!prof) return jsonResp(request, env, { error: "unauthorized" }, 401);
        const recipeId = cookedMatch[1].slice(0, 80);
        const existing = await env.DB.prepare(
          "SELECT id FROM cooked_checkins WHERE recipe_id = ? AND profile_id = ?"
        )
          .bind(recipeId, prof.id)
          .first<{ id: string }>();

        const now = new Date().toISOString();
        let cooked = false;
        if (existing) {
          await env.DB.batch([
            env.DB.prepare("DELETE FROM cooked_checkins WHERE id = ?").bind(existing.id),
            env.DB.prepare("UPDATE profiles SET cooked_count = MAX(0, cooked_count - 1), last_seen_at = ? WHERE id = ?").bind(
              now,
              prof.id
            ),
          ]);
          cooked = false;
        } else {
          await env.DB.batch([
            env.DB.prepare(
              "INSERT INTO cooked_checkins (id, recipe_id, profile_id, created_at) VALUES (?, ?, ?, ?)"
            ).bind(randomId("ck"), recipeId, prof.id, now),
            env.DB.prepare("UPDATE profiles SET cooked_count = cooked_count + 1, last_seen_at = ? WHERE id = ?").bind(
              now,
              prof.id
            ),
          ]);
          cooked = true;
        }

        const cntRow = await env.DB.prepare("SELECT COUNT(*) AS cnt FROM cooked_checkins WHERE recipe_id = ?")
          .bind(recipeId)
          .first<{ cnt: number }>();
        const cookedCount = Number(cntRow?.cnt || 0);

        await getRoomStub(env).fetch("https://do.internal/internal/broadcast", {
          method: "POST",
          body: JSON.stringify({ type: "cooked_update", data: { recipeId, cookedCount } }),
        });

        const updatedProf = await env.DB.prepare("SELECT * FROM profiles WHERE id = ?").bind(prof.id).first<DbProfile>();
        return jsonResp(request, env, {
          recipeId,
          cooked,
          cookedCount,
          profile: updatedProf ? serializeProfile(updatedProf) : null,
        });
      }

      // 12. Admin Authentication & RBAC Moderation
      if (path === "/api/admin/login" && request.method === "POST") {
        const body = (await request.json()) as { secret?: string };
        if (!env.ADMIN_SECRET || !constantTimeEqual(String(body.secret || ""), env.ADMIN_SECRET)) {
          return jsonResp(request, env, { error: "forbidden", message: "Mã quản trị không chính xác." }, 403);
        }
        const token = await signToken("admin", "admin", env.TOKEN_HMAC_SECRET, ADMIN_TOKEN_TTL);
        return jsonResp(request, env, { token, expiresIn: ADMIN_TOKEN_TTL });
      }

      if (path.startsWith("/api/admin/")) {
        if (!(await requireAdmin(request, env))) {
          return jsonResp(request, env, { error: "forbidden" }, 403);
        }

        if (path === "/api/admin/overview" && request.method === "GET") {
          const dayKey = `ai_usage_${new Date().toISOString().slice(0, 10)}`;
          const [reportsRes, recentRes, statsRow, annRow, usageRow, logsRes] = await Promise.all([
            env.DB.prepare(
              `SELECT r.*, m.author_name, m.original_text, m.channel, m.profile_id, m.is_deleted
               FROM reports r LEFT JOIN messages m ON r.message_id = m.id
               ORDER BY CASE WHEN r.status = 'open' THEN 0 ELSE 1 END, r.created_at DESC LIMIT 50`
            ).all(),
            env.DB.prepare("SELECT * FROM messages ORDER BY created_at DESC LIMIT 40").all<DbMessage>(),
            env.DB.prepare(
              "SELECT (SELECT COUNT(*) FROM profiles) AS profiles_count, (SELECT COUNT(*) FROM messages WHERE is_deleted = 0) AS messages_count, (SELECT COUNT(*) FROM cooked_checkins) AS cooked_total"
            ).first(),
            env.DB.prepare("SELECT value_json FROM site_settings WHERE key = 'pinned_announcement'").first<{
              value_json: string;
            }>(),
            env.DB.prepare("SELECT value_json FROM site_settings WHERE key = ?").bind(dayKey).first<{
              value_json: string;
            }>(),
            env.DB.prepare("SELECT * FROM admin_audit_logs ORDER BY created_at DESC LIMIT 30").all(),
          ]);

          return jsonResp(request, env, {
            reports: reportsRes.results || [],
            recentMessages: (recentRes.results || []).map((m) => serializeMessage(m, null)),
            stats: statsRow || { profiles_count: 0, messages_count: 0, cooked_total: 0 },
            announcement: annRow ? JSON.parse(annRow.value_json) : null,
            aiUsageToday: usageRow ? JSON.parse(usageRow.value_json) : { neurons: 0, calls: 0, byModel: {} },
            auditLogs: logsRes.results || [],
          });
        }

        const modMatch = path.match(/^\/api\/admin\/messages\/([^/]+)\/moderate$/);
        if (modMatch && request.method === "POST") {
          const msgId = modMatch[1];
          const body = (await request.json()) as { action?: "delete" | "restore"; reason?: string };
          const action = body.action === "restore" ? "restore" : "delete";
          const reason = String(body.reason || "Moderator action").slice(0, 160);
          const now = new Date().toISOString();

          await env.DB.batch([
            env.DB.prepare("UPDATE messages SET is_deleted = ?, deleted_reason = ? WHERE id = ?").bind(
              action === "delete" ? 1 : 0,
              action === "delete" ? reason : null,
              msgId
            ),
            env.DB.prepare("UPDATE reports SET status = 'resolved', resolved_at = ? WHERE message_id = ?").bind(now, msgId),
            env.DB.prepare(
              "INSERT INTO admin_audit_logs (id, action, target_type, target_id, detail, created_at) VALUES (?, ?, 'message', ?, ?, ?)"
            ).bind(randomId("log"), action, msgId, reason, now),
          ]);

          await getRoomStub(env).fetch("https://do.internal/internal/broadcast", {
            method: "POST",
            body: JSON.stringify({
              type: action === "delete" ? "message_deleted" : "message_restored",
              data: { id: msgId },
            }),
          });
          return jsonResp(request, env, { ok: true, id: msgId, action });
        }

        const muteMatch = path.match(/^\/api\/admin\/profiles\/([^/]+)\/mute$/);
        if (muteMatch && request.method === "POST") {
          const pid = muteMatch[1];
          const body = (await request.json()) as { muted?: boolean; reason?: string };
          const muted = Boolean(body.muted);
          const now = new Date().toISOString();
          await env.DB.batch([
            env.DB.prepare("UPDATE profiles SET is_muted = ? WHERE id = ?").bind(muted ? 1 : 0, pid),
            env.DB.prepare(
              "INSERT INTO admin_audit_logs (id, action, target_type, target_id, detail, created_at) VALUES (?, ?, 'profile', ?, ?, ?)"
            ).bind(randomId("log"), muted ? "mute" : "unmute", pid, String(body.reason || ""), now),
          ]);
          return jsonResp(request, env, { ok: true, profileId: pid, muted });
        }

        const repResMatch = path.match(/^\/api\/admin\/reports\/([^/]+)\/resolve$/);
        if (repResMatch && request.method === "POST") {
          const repId = repResMatch[1];
          const now = new Date().toISOString();
          await env.DB.batch([
            env.DB.prepare("UPDATE reports SET status = 'resolved', resolved_at = ? WHERE id = ?").bind(now, repId),
            env.DB.prepare(
              "INSERT INTO admin_audit_logs (id, action, target_type, target_id, detail, created_at) VALUES (?, 'resolve_report', 'report', ?, '', ?)"
            ).bind(randomId("log"), repId, now),
          ]);
          return jsonResp(request, env, { ok: true, id: repId });
        }

        if (path === "/api/admin/announcement" && request.method === "POST") {
          const body = (await request.json()) as { text?: string; sourceLang?: LangCode };
          const text = String(body.text || "").trim().slice(0, 400);
          const now = new Date().toISOString();
          if (!text) {
            await env.DB.batch([
              env.DB.prepare("DELETE FROM site_settings WHERE key = 'pinned_announcement'"),
              env.DB.prepare(
                "INSERT INTO admin_audit_logs (id, action, target_type, target_id, detail, created_at) VALUES (?, 'clear_announcement', 'site', 'pinned_announcement', '', ?)"
              ).bind(randomId("log"), now),
            ]);
            await getRoomStub(env).fetch("https://do.internal/internal/broadcast", {
              method: "POST",
              body: JSON.stringify({ type: "announcement_update", data: { announcement: null } }),
            });
            return jsonResp(request, env, { ok: true, announcement: null });
          }

          const sourceLang = detectLang(text, body.sourceLang || "vi");
          const targets = (["vi", "fr", "en"] as LangCode[]).filter((l) => l !== sourceLang);
          const tr = await translateText(env, text, sourceLang, targets);
          const announcement = {
            originalText: text,
            sourceLang,
            translations: tr.translations,
            updatedAt: now,
          };
          await env.DB.batch([
            env.DB.prepare(
              "INSERT INTO site_settings (key, value_json, updated_at) VALUES ('pinned_announcement', ?, ?) ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at"
            ).bind(JSON.stringify(announcement), now),
            env.DB.prepare(
              "INSERT INTO admin_audit_logs (id, action, target_type, target_id, detail, created_at) VALUES (?, 'set_announcement', 'site', 'pinned_announcement', ?, ?)"
            ).bind(randomId("log"), text.slice(0, 120), now),
          ]);
          await getRoomStub(env).fetch("https://do.internal/internal/broadcast", {
            method: "POST",
            body: JSON.stringify({ type: "announcement_update", data: { announcement } }),
          });
          return jsonResp(request, env, { ok: true, announcement });
        }

        if (path === "/api/admin/security" && request.method === "GET") {
          const [guardResp, eventsRes, watermark] = await Promise.all([
            getRoomStub(env).fetch("https://do.internal/internal/guard/stats"),
            env.DB.prepare("SELECT * FROM security_events ORDER BY created_at DESC LIMIT 60").all(),
            getWatermarkConfig(env.DB),
          ]);
          const guardStats = await guardResp.json();
          const turnstileConfigured = Boolean((env.TURNSTILE_SITE_KEY || "").trim() && (env.TURNSTILE_SECRET_KEY || "").trim());
          return jsonResp(request, env, {
            guardStats,
            recentEvents: eventsRes.results || [],
            watermark,
            turnstileConfigured,
          });
        }

        if (path === "/api/admin/security/unban" && request.method === "POST") {
          const body = (await request.json()) as { ipHash?: string };
          const ipHash = String(body.ipHash || "").trim();
          if (!ipHash) return jsonResp(request, env, { error: "missing_ip_hash" }, 400);
          const now = new Date().toISOString();
          await Promise.all([
            getRoomStub(env).fetch("https://do.internal/internal/guard/unban", {
              method: "POST",
              body: JSON.stringify({ ipHash }),
            }),
            env.DB.prepare(
              "INSERT INTO admin_audit_logs (id, action, target_type, target_id, detail, created_at) VALUES (?, 'unban_ip', 'security', ?, '', ?)"
            ).bind(randomId("log"), ipHash, now).run(),
          ]);
          return jsonResp(request, env, { ok: true, ipHash });
        }

        if (path === "/api/admin/watermark" && request.method === "POST") {
          const body = (await request.json()) as Partial<WatermarkConfig>;
          const watermark = sanitizeWatermarkConfig(body);
          const now = new Date().toISOString();
          await env.DB.batch([
            env.DB.prepare(
              "INSERT INTO site_settings (key, value_json, updated_at) VALUES ('watermark_config', ?, ?) ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at"
            ).bind(JSON.stringify(watermark), now),
            env.DB.prepare(
              "INSERT INTO admin_audit_logs (id, action, target_type, target_id, detail, created_at) VALUES (?, 'update_watermark', 'site', 'watermark_config', ?, ?)"
            ).bind(randomId("log"), `${watermark.enabled ? "ON" : "OFF"}:${watermark.text}:${watermark.opacity}`, now),
          ]);
          return jsonResp(request, env, { ok: true, watermark });
        }

        if (path === "/api/admin/vault/batch" && request.method === "POST") {
          const body = (await request.json()) as {
            items?: Array<{ key: string; body: string; contentType?: string }>;
          };
          const items = Array.isArray(body.items) ? body.items : [];
          if (!items.length || items.length > 40) {
            return jsonResp(request, env, { error: "invalid_batch_size" }, 400);
          }
          let uploaded = 0;
          await Promise.all(
            items.map(async (it) => {
              const key = String(it.key || "").trim();
              if (!key || !/^v1\/[a-z0-9/_-]+\.json$/i.test(key)) {
                throw new Error(`Invalid vault key: ${key}`);
              }
              await env.CONTENT_VAULT.put(key, String(it.body || ""), {
                httpMetadata: {
                  contentType: it.contentType || "application/json; charset=utf-8",
                  cacheControl: "private, no-store",
                },
              });
              uploaded += 1;
            })
          );
          return jsonResp(request, env, { ok: true, uploaded });
        }
      }

      return jsonResp(request, env, { error: "not_found" }, 404);
    } catch (err) {
      console.error("Unhandled API error:", err);
      return jsonResp(request, env, { error: "internal_error", message: String(err) }, 500);
    }
  },
};
