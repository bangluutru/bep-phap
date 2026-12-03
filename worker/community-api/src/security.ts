import { randomId, sha256Hex } from "./auth";

const enc = new TextEncoder();
const dec = new TextDecoder();

export interface WatermarkConfig {
  enabled: boolean;
  text: string;
  subtext: string;
  opacity: number;
  color: string;
}

export const DEFAULT_WATERMARK_CONFIG: WatermarkConfig = {
  enabled: true,
  text: "Bếp Pháp",
  subtext: "BẢN QUYỀN",
  opacity: 0.16,
  color: "#7F2232",
};

export interface ClientMeta {
  ip: string;
  ua: string;
  country: string;
  asn: string;
  origin: string;
  secFetchSite: string;
  secFetchMode: string;
}

export interface ReaderTokenPayload {
  sid: string;
  role: "reader";
  iph: string;
  uah: string;
  iat: number;
  exp: number;
}

const BLOCKED_BOT_UA_RE =
  /(^$|\b(curl|wget|python-requests|python-urllib|python\/|aiohttp|httpx|scrapy|go-http-client|java\/|okhttp|axios\/|node-fetch|undici|libwww-perl|lwp-trivial|php\/|guzzlehttp|ruby|mechanize|gptbot|chatgpt-user|oai-searchbot|claudebot|claude-web|anthropic-ai|ccbot|bytespider|amazonbot|meta-externalagent|facebookbot|petalbot|semrushbot|ahrefsbot|mj12bot|dotbot|diffbot|perplexitybot|applebot-extended|google-extended|phantomjs|slimerjs|headlesschrome|playwright|puppeteer|selenium|webdriver|httrack|webcopier|teleport|offline explorer|sitegrabber|archive\.org_bot|heritrix|nutch|colly)\b)/i;

function b64urlEncode(bytes: Uint8Array): string {
  let bin = "";
  for (let i = 0; i < bytes.length; i++) {
    bin += String.fromCharCode(bytes[i]);
  }
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function b64urlDecode(str: string): Uint8Array {
  const padded = str.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((str.length + 3) % 4);
  const bin = atob(padded);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) {
    out[i] = bin.charCodeAt(i);
  }
  return out;
}

async function getHmacKey(secret: string): Promise<CryptoKey> {
  return crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign", "verify"]
  );
}

export function getClientMeta(request: Request): ClientMeta {
  const cf = (request as Request & { cf?: { country?: string; asn?: number | string } }).cf;
  const ip =
    request.headers.get("CF-Connecting-IP") ||
    (request.headers.get("X-Forwarded-For") || "").split(",")[0].trim() ||
    "0.0.0.0";
  return {
    ip,
    ua: (request.headers.get("User-Agent") || "").trim(),
    country: String(cf?.country || ""),
    asn: cf?.asn ? String(cf.asn) : "",
    origin: request.headers.get("Origin") || "",
    secFetchSite: request.headers.get("Sec-Fetch-Site") || "",
    secFetchMode: request.headers.get("Sec-Fetch-Mode") || "",
  };
}

export function isBlockedBotUa(ua: string): boolean {
  const clean = (ua || "").trim();
  if (!clean || clean.length < 10) return true;
  return BLOCKED_BOT_UA_RE.test(clean);
}

export async function computeClientHashes(
  meta: ClientMeta,
  secret: string,
  edgeSecret?: string
): Promise<{ ipHash: string; uaHash: string; edgeHash: string }> {
  const salt = (secret || "bp-default").slice(0, 16);
  const tasks: [Promise<string>, Promise<string>, Promise<string>] = [
    sha256Hex(`ip:${salt}:${meta.ip}`),
    sha256Hex(`ua:${salt}:${meta.ua.slice(0, 180)}`),
    edgeSecret ? sha256Hex(`edge:${edgeSecret}:${meta.ip}`) : Promise.resolve(""),
  ];
  const [ipFull, uaFull, edgeFull] = await Promise.all(tasks);
  return {
    ipHash: ipFull.slice(0, 20),
    uaHash: uaFull.slice(0, 16),
    edgeHash: edgeFull ? edgeFull.slice(0, 20) : "",
  };
}

export async function computeEdgeIpHash(ip: string, edgeSecret: string): Promise<string> {
  if (!edgeSecret) return "";
  const full = await sha256Hex(`edge:${edgeSecret}:${ip}`);
  return full.slice(0, 20);
}

export function hasLeadingZeroBits(bytes: Uint8Array, bits: number): boolean {
  const fullBytes = Math.floor(bits / 8);
  const remBits = bits % 8;
  for (let i = 0; i < fullBytes; i++) {
    if (bytes[i] !== 0) return false;
  }
  if (remBits > 0) {
    const mask = 0xff << (8 - remBits);
    if ((bytes[fullBytes] & mask) !== 0) return false;
  }
  return true;
}

export async function issueChallenge(
  ipHash: string,
  uaHash: string,
  secret: string,
  difficulty = 11
): Promise<{ nonce: string; exp: number; difficulty: number; sig: string }> {
  const nonce = randomId("ch");
  const exp = Math.floor(Date.now() / 1000) + 90;
  const msg = `${nonce}.${exp}.${difficulty}.${ipHash}.${uaHash}`;
  const key = await getHmacKey(secret);
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode(msg));
  return { nonce, exp, difficulty, sig: b64urlEncode(new Uint8Array(sig)) };
}

export async function verifyChallenge(
  params: { nonce: string; exp: number; difficulty: number; sig: string; solution: string },
  ipHash: string,
  uaHash: string,
  secret: string
): Promise<boolean> {
  if (!params.nonce || !params.sig || !params.solution) return false;
  const now = Math.floor(Date.now() / 1000);
  if (!Number.isFinite(params.exp) || params.exp < now || params.exp > now + 180) return false;
  const diff = Number(params.difficulty || 0);
  if (diff < 8 || diff > 20) return false;

  const msg = `${params.nonce}.${params.exp}.${diff}.${ipHash}.${uaHash}`;
  try {
    const key = await getHmacKey(secret);
    const sigOk = await crypto.subtle.verify("HMAC", key, b64urlDecode(params.sig), enc.encode(msg));
    if (!sigOk) return false;
    const digest = await crypto.subtle.digest("SHA-256", enc.encode(`${params.nonce}:${params.solution}`));
    return hasLeadingZeroBits(new Uint8Array(digest), diff);
  } catch {
    return false;
  }
}

export interface TurnstileVerifyResult {
  ok: boolean;
  reason?: string;
  hostname?: string;
  action?: string;
}

export async function verifyTurnstile(
  token: string,
  ip: string,
  secretKey: string,
  expectedAction = "reader_session",
  expectedHostnames: string[] = ["bepphap.chottoday.com", "bep-phap.pages.dev"]
): Promise<TurnstileVerifyResult> {
  if (!secretKey) return { ok: true };
  if (typeof token !== "string" || token.length === 0 || token.length > 2048) {
    return { ok: false, reason: "missing_or_invalid_token_length" };
  }
  const allowedHosts = new Set(expectedHostnames.map((h) => h.trim().toLowerCase()).filter(Boolean));
  if (allowedHosts.size === 0) {
    return { ok: false, reason: "no_expected_hostnames_configured" };
  }
  try {
    const form = new URLSearchParams();
    form.set("secret", secretKey);
    form.set("response", token);
    if (ip && ip !== "0.0.0.0") form.set("remoteip", ip);
    const resp = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      signal: AbortSignal.timeout(10_000),
      body: form,
    });
    if (!resp.ok) return { ok: false, reason: `siteverify_http_${resp.status}` };
    const data = (await resp.json()) as {
      success?: boolean;
      action?: string;
      hostname?: string;
      "error-codes"?: string[];
    };
    const host = String(data.hostname || "").toLowerCase();
    const act = String(data.action || "");
    if (!data.success) {
      return {
        ok: false,
        reason: `siteverify_failed:${(data["error-codes"] || []).join(",") || "unknown"}`,
        hostname: host,
        action: act,
      };
    }
    if (expectedAction && act !== expectedAction) {
      return { ok: false, reason: `action_mismatch:${act}`, hostname: host, action: act };
    }
    const hostAllowed = allowedHosts.has(host) || /^[a-z0-9-]+\.bep-phap\.pages\.dev$/i.test(host);
    if (!hostAllowed) {
      return { ok: false, reason: `hostname_mismatch:${host}`, hostname: host, action: act };
    }
    return { ok: true, hostname: host, action: act };
  } catch {
    return { ok: false, reason: "siteverify_network_error" };
  }
}

export async function signReaderToken(
  ipHash: string,
  uaHash: string,
  secret: string,
  ttlSeconds = 900
): Promise<{ token: string; expiresIn: number }> {
  const now = Math.floor(Date.now() / 1000);
  const payload: ReaderTokenPayload = {
    sid: randomId("rs"),
    role: "reader",
    iph: ipHash,
    uah: uaHash,
    iat: now,
    exp: now + ttlSeconds,
  };
  const payloadB64 = b64urlEncode(enc.encode(JSON.stringify(payload)));
  const key = await getHmacKey(secret);
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode(payloadB64));
  return {
    token: `${payloadB64}.${b64urlEncode(new Uint8Array(sig))}`,
    expiresIn: ttlSeconds,
  };
}

export async function verifyReaderToken(
  token: string,
  ipHash: string,
  uaHash: string,
  secret: string
): Promise<ReaderTokenPayload | null> {
  if (!token || !secret) return null;
  const parts = token.split(".");
  if (parts.length !== 2) return null;
  const [payloadB64, sigB64] = parts;
  try {
    const key = await getHmacKey(secret);
    const ok = await crypto.subtle.verify("HMAC", key, b64urlDecode(sigB64), enc.encode(payloadB64));
    if (!ok) return null;
    const payload = JSON.parse(dec.decode(b64urlDecode(payloadB64))) as ReaderTokenPayload;
    if (payload.role !== "reader" || !payload.sid || !payload.exp) return null;
    if (payload.exp < Math.floor(Date.now() / 1000)) return null;
    if (payload.iph !== ipHash || payload.uah !== uaHash) return null;
    return payload;
  } catch {
    return null;
  }
}

export function sanitizeWatermarkConfig(raw: Partial<WatermarkConfig> | null | undefined): WatermarkConfig {
  const src = raw || {};
  const enabled = typeof src.enabled === "boolean" ? src.enabled : DEFAULT_WATERMARK_CONFIG.enabled;
  const text = String(src.text ?? DEFAULT_WATERMARK_CONFIG.text).trim().slice(0, 28) || DEFAULT_WATERMARK_CONFIG.text;
  const subtext = String(src.subtext ?? DEFAULT_WATERMARK_CONFIG.subtext).trim().slice(0, 28);
  const rawOp = Number(src.opacity);
  const opacity = Number.isFinite(rawOp) ? Math.max(0.05, Math.min(0.4, Math.round(rawOp * 100) / 100)) : DEFAULT_WATERMARK_CONFIG.opacity;
  const colorRaw = String(src.color ?? DEFAULT_WATERMARK_CONFIG.color).trim();
  const color = /^#[0-9a-fA-F]{6}$/.test(colorRaw) ? colorRaw : DEFAULT_WATERMARK_CONFIG.color;
  return { enabled, text, subtext, opacity, color };
}

export async function logSecurityEvent(
  db: D1Database,
  ev: {
    eventType: string;
    ipHash: string;
    country?: string;
    asn?: string;
    uaSnippet?: string;
    path?: string;
    detail?: string;
  }
): Promise<void> {
  try {
    await db
      .prepare(
        `INSERT INTO security_events (id, event_type, ip_hash, country, asn, ua_snippet, path, detail, created_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`
      )
      .bind(
        randomId("sec"),
        ev.eventType.slice(0, 48),
        ev.ipHash.slice(0, 32),
        (ev.country || "").slice(0, 12),
        (ev.asn || "").slice(0, 20),
        (ev.uaSnippet || "").slice(0, 140),
        (ev.path || "").slice(0, 140),
        (ev.detail || "").slice(0, 200),
        new Date().toISOString()
      )
      .run();
  } catch {
    // Non-blocking audit logging
  }
}
