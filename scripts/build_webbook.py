#!/usr/bin/env python3
"""
build_webbook.py — Compiles the Multi-Volume Trilingual French Culinary
Handbook (Sổ Tay Ẩm Thực Pháp — Bếp Pháp) at output/webbook/ with:
  - Interactive Series Bookshelf Hub (14-Volume Roadmap & Cross-Volume Search)
  - Interactive 5-Cluster · 13-Régions (+ Corse inset) Seamless Vector Atlas
  - 2 French Heritage Hubs: 5 Xốt Mẹ & Kỹ Pháp Nền + Patisserie, Bánh Mì & Phô Mai
  - Interactive French Pantry & Vietnam Swaps Dictionary (with Alcohol-Free Guide)
  - Private R2 Vault shards (v1/volumes/<vol>/meta.json & v1/spreads/<vol>/<lang>/<idx>.json)
  - Apple-Books Realistic 3D Spread Curl, 1-Page Curl & Large-Print Kitchen Reader
"""

import base64
import concurrent.futures
import io
import json
import re
import shutil
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.build_book import collect_canvases, compute_book_pagination, resolve_volume_paths  # noqa: E402
from templates.components.balance_svg import (  # noqa: E402
    render_five_flavors_radar,
    render_french_table_bar,
)

SKIP_ASSETS = {
    "mentors_sheet.png",
    "minh_accent_sheet.png",
    "pantry_sheet.png",
    "seasons_produce_sheet.png",
    "book_cover_hero.png",
    "hero.png",
    "steps_sheet.png",
}

ASSET_SRC_RE = re.compile(r'(assets/[a-zA-Z0-9_./-]+\.webp)')
RECIPE_IMG_SRC_RE = re.compile(r'src="(assets(?:/volumes/vol-\d{2})?/recipes/[a-zA-Z0-9_./-]+\.webp)"')
_INLINE_DATA_URI_CACHE: dict[tuple[str, int, int], str] = {}

_DRAFT_MODE = False


def _encode_inline_webp_data_uri(src_png: Path, max_dim: int, quality: int = 84) -> str:
    """Encode a recipe PNG into a web-sized WebP data URI in memory without mutating source PNGs."""
    key = (str(src_png), max_dim, quality)
    cached = _INLINE_DATA_URI_CACHE.get(key)
    if cached is not None:
        return cached
    if not src_png.exists():
        if _DRAFT_MODE:
            return ""
        raise FileNotFoundError(f"Missing recipe source PNG for vault inline: {src_png}")
    with Image.open(src_png) as im:
        use_mode = "RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"
        img = im.convert(use_mode)
        if max_dim > 0 and max(img.width, img.height) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=quality, method=4)
        uri = "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    _INLINE_DATA_URI_CACHE[key] = uri
    return uri


def _inline_recipe_images_in_html(html: str) -> tuple[str, dict[str, str], dict[str, str]]:
    """Replace public recipe WebP paths in spread HTML with compact media keys (`__BVM_m0__`)
    and return a deduplicated media map `{ key: data_uri }`."""
    media_map: dict[str, str] = {}
    path_to_key: dict[str, str] = {}

    def _repl(match: re.Match) -> str:
        rel_webp = match.group(1)
        if rel_webp in path_to_key:
            return f'src="__BVM_{path_to_key[rel_webp]}__"'
        rel_png = rel_webp[:-5] + ".png" if rel_webp.endswith(".webp") else rel_webp
        src_png = ROOT / rel_png
        max_dim = 320 if "/steps/" in rel_webp else 680
        uri = _encode_inline_webp_data_uri(src_png, max_dim=max_dim, quality=78)
        mkey = f"m{len(media_map)}"
        media_map[mkey] = uri
        path_to_key[rel_webp] = mkey
        return f'src="__BVM_{mkey}__"'

    out_html = RECIPE_IMG_SRC_RE.sub(_repl, html)
    return out_html, media_map, path_to_key


def _compact_search_keywords(ingredients: list[dict]) -> str:
    """Build compact deduplicated keyword tokens for Spotlight search without leaking full ingredient formulas."""
    seen: list[str] = []
    seen_low: set[str] = set()
    for ing in ingredients:
        for k in ("vi", "fr", "en"):
            txt = re.sub(r"\([^)]*\)", " ", str(ing.get(k, "")))
            txt = re.sub(r"[0-9.,/]+", " ", txt).strip()
            for part in re.split(r"[,;/·+&]+", txt):
                tok = " ".join(part.split()).strip()
                if len(tok) < 2:
                    continue
                low = tok.lower()
                if low not in seen_low:
                    seen_low.add(low)
                    seen.append(tok)
    return " ".join(seen)[:260]


def _webp_rel(rel: str) -> str:
    clean = rel.lstrip("/")
    if clean.endswith(".png"):
        return clean[:-4] + ".webp"
    return clean


def _classify_dish_category(vol_id: str, ch_id: str, rec_id: str, rec: dict | None = None) -> str:
    """Classify dish into primary showcase groups for Bếp Pháp: 'sauces' (5 Mother Sauces & Technique) vs 'patisserie' (Patisserie, Bread & Cheese)."""
    tags = set((rec or {}).get("heritage_tags") or [])
    if tags & {"patisserie", "boulangerie", "cheese_wine", "viennoiserie"}:
        return "patisserie"
    if tags & {"mother_sauce", "braise_cocotte", "confit_roast", "bistro_classic", "seafood_soup", "viet_bridge"}:
        return "sauces"
    if any(k in (ch_id + " " + rec_id) for k in ("tarte", "creme", "croissant", "baguette", "brioche", "quiche", "macaron", "eclair", "canele", "souffle", "mousse", "clafoutis", "galette", "crepe", "fondue", "raclette", "patisserie")):
        return "patisserie"
    return "sauces"


def _rewrite_exts(obj):
    if isinstance(obj, dict):
        return {k: _rewrite_exts(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_rewrite_exts(v) for v in obj]
    if isinstance(obj, str) and obj.endswith(".png"):
        return _webp_rel(obj)
    return obj


def _prepare_webbook_fonts(web_dir: Path):
    """Copy local font binaries and write relative fonts.css cleanly for offline & CF Pages."""
    src_fonts = ROOT / "assets" / "fonts"
    dst_fonts = web_dir / "fonts"
    dst_fonts.mkdir(parents=True, exist_ok=True)
    font_specs = [
        ("BeVietnamPro-Regular.ttf", "Be Vietnam Pro", 400, "normal"),
        ("BeVietnamPro-Italic.ttf", "Be Vietnam Pro", 400, "italic"),
        ("BeVietnamPro-SemiBold.ttf", "Be Vietnam Pro", 600, "normal"),
        ("BeVietnamPro-Bold.ttf", "Be Vietnam Pro", 700, "normal"),
        ("PlayfairDisplay-Variable.ttf", "Playfair Display", "500 800", "normal"),
        ("PlayfairDisplay-Italic-Variable.ttf", "Playfair Display", "500 800", "italic"),
        ("Spectral-SemiBold.ttf", "Spectral", 600, "normal"),
        ("Spectral-Bold.ttf", "Spectral", 700, "normal"),
        ("Spectral-Italic.ttf", "Spectral", 600, "italic"),
        ("Mali-Medium.ttf", "Mali", 500, "normal"),
        ("Mali-Bold.ttf", "Mali", 700, "normal"),
    ]
    css_rules = []
    for fname, family, weight, style in font_specs:
        sfile = src_fonts / fname
        if sfile.exists():
            shutil.copy2(sfile, dst_fonts / fname)
            css_rules.append(
                f'@font-face {{\n'
                f'  font-family: "{family}";\n'
                f'  src: url("{fname}") format("truetype");\n'
                f'  font-weight: {weight};\n'
                f'  font-style: {style};\n'
                f'  font-display: swap;\n'
                f'}}'
            )
    (dst_fonts / "fonts.css").write_text("\n".join(css_rules) + "\n", encoding="utf-8")


def _collect_cutout_jobs(src_assets: Path, dst_assets: Path, subdirs: tuple[str, ...]) -> list[tuple[Path, Path, str, int]]:
    jobs = []
    for sub in subdirs:
        base = src_assets / sub
        if not base.exists():
            continue
        for png in sorted(base.rglob("*.png")):
            if "packs" in png.parts or png.name.endswith("_sheet.png") or png.name.endswith("_showcase.png") or png.name in SKIP_ASSETS:
                continue
            rel = png.relative_to(src_assets)
            out_webp = (dst_assets / rel).with_suffix(".webp")
            jobs.append((png, out_webp, "RGBA", 92))
    return jobs


def _encode_one_webp(job: tuple[Path, Path, str, int, int]) -> bool:
    src, dst, mode, quality, max_dim = job
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        use_mode = "RGBA" if (mode == "RGBA" or im.mode in ("RGBA", "LA", "P")) else "RGB"
        img = im.convert(use_mode)
        if max_dim > 0 and max(img.width, img.height) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        img.save(dst, "WEBP", quality=quality, method=4)
    return True


def _convert_all_webps(web_dir: Path, ready_volumes: list[dict], all_volumes: list[dict] | None = None) -> int:
    """Convert ONLY public shelf/UI/landmark/cover assets + tiny 220px recipe thumbs to WebP.
    Full-resolution recipe heroes & step illustrations are kept strictly private inside R2 vault shards."""
    src_assets = ROOT / "assets"
    dst_assets = web_dir / "assets"
    dst_assets.mkdir(parents=True, exist_ok=True)

    jobs: list[tuple[Path, Path, str, int, int]] = []
    for p, out_webp, mode, q in _collect_cutout_jobs(src_assets, dst_assets, ("shared", "cover", "chapters")):
        max_dim = 1200 if p.name == "og_bepphap.png" else (640 if "cover" in p.parts else 0)
        use_mode = "RGB" if p.name == "og_bepphap.png" else mode
        jobs.append((p, out_webp, use_mode, q, max_dim))

    lm_dir = src_assets / "landmarks"
    if lm_dir.exists():
        dst_lm = dst_assets / "landmarks"
        for p in sorted(lm_dir.iterdir()):
            if p.suffix.lower() not in (".png", ".jpg", ".jpeg"):
                continue
            out_webp = (dst_lm / p.stem).with_suffix(".webp")
            jobs.append((p, out_webp, "RGB", 86, 800))

    ready_ids = {vm["id"] for vm in ready_volumes}
    for vm in ready_volumes:
        vol_id = vm["id"]
        vp = resolve_volume_paths(vol_id)
        v_src = ROOT / vm["assets_root"]
        v_dst = web_dir / vm["assets_root"]
        if v_src.exists():
            for p, out_webp, mode, q in _collect_cutout_jobs(v_src, v_dst, ("cover", "chapters")):
                max_dim = 640 if "cover" in p.parts else 0
                jobs.append((p, out_webp, mode, q, max_dim))
        # Generate tiny 220x220 low-res search/library thumbnails (not usable for republishing/print)
        cat_path = vp["data_root"] / "catalog.json"
        if cat_path.exists():
            vol_cat = json.loads(cat_path.read_text(encoding="utf-8"))
            for entry in vol_cat.get("recipes", []):
                rid = entry["id"] if isinstance(entry, dict) else entry
                r_path = vp["data_root"] / "recipes" / f"{rid}.json"
                if not r_path.exists():
                    continue
                rec = json.loads(r_path.read_text(encoding="utf-8"))
                hero_rel = rec["assets"]["hero"]
                hero_png = vp["assets_root"] / "recipes" / rid / hero_rel
                if hero_png.exists():
                    thumb_dst = dst_assets / "thumbs" / vol_id / f"{rid}.webp"
                    jobs.append((hero_png, thumb_dst, "RGBA", 75, 220))

    for vm in (all_volumes or []):
        if vm["id"] in ready_ids or not vm.get("assets_root"):
            continue
        cov_png = ROOT / vm["assets_root"] / "cover" / "cover_hero_cutout.png"
        if cov_png.exists():
            cov_webp = web_dir / vm["assets_root"] / "cover" / "cover_hero_cutout.webp"
            jobs.append((cov_png, cov_webp, "RGBA", 90, 640))

    expected = {dst.resolve() for _, dst, _, _, _ in jobs}
    for existing in list(dst_assets.rglob("*.webp")):
        if existing.resolve() not in expected:
            existing.unlink()
    for d in sorted(dst_assets.rglob("*"), reverse=True):
        if d.is_dir():
            try:
                d.rmdir()
            except OSError:
                pass

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(_encode_one_webp, jobs))

    return len(jobs)


def _clean_legacy_files(web_dir: Path):
    """Remove obsolete raster page-flip, public PDFs, and monolithic public bundle.js files."""
    for rel in ("pages", "volumes", "pdf"):
        p = web_dir / rel
        if p.exists():
            shutil.rmtree(p)
    for frel in ("bep_phap_prototype_spread.pdf", "book_bundle.js"):
        f = web_dir / frel
        if f.exists():
            f.unlink()


def _write_security_files(web_dir: Path):
    """Emit robots.txt (blocking AI/bulk scrapers), _headers, 404.html, and Fortress Pages Edge _worker.js."""
    robots_txt = """User-agent: GPTBot
Disallow: /

User-agent: ChatGPT-User
Disallow: /

User-agent: OAI-SearchBot
Disallow: /

User-agent: ClaudeBot
Disallow: /

User-agent: Claude-Web
Disallow: /

User-agent: anthropic-ai
Disallow: /

User-agent: CCBot
Disallow: /

User-agent: Bytespider
Disallow: /

User-agent: Google-Extended
Disallow: /

User-agent: Amazonbot
Disallow: /

User-agent: meta-externalagent
Disallow: /

User-agent: FacebookBot
Disallow: /

User-agent: PerplexityBot
Disallow: /

User-agent: Applebot-Extended
Disallow: /

User-agent: Diffbot
Disallow: /

User-agent: Scrapy
Disallow: /

User-agent: *
Allow: /
Disallow: /pdf/
Disallow: /volumes/
Disallow: /api/
Disallow: /api/export-all-recipes.json
"""
    (web_dir / "robots.txt").write_text(robots_txt, encoding="utf-8")

    headers_txt = """/*
  X-Frame-Options: DENY
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  X-Robots-Tag: noai, noimageai
  Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' https://challenges.cloudflare.com; worker-src 'self' blob:; child-src 'self' blob:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: blob: https:; connect-src 'self' https://bep-phap-community-api.bangluutru.workers.dev wss://bep-phap-community-api.bangluutru.workers.dev https://challenges.cloudflare.com https://tiles.openfreemap.org; frame-src https://challenges.cloudflare.com; frame-ancestors 'none'; base-uri 'self'

/library_index.js
  Cache-Control: public, max-age=0, must-revalidate

/assets/*
  X-Robots-Tag: noimageindex, noai, noimageai
  Cache-Control: public, max-age=604800
"""
    (web_dir / "_headers").write_text(headers_txt, encoding="utf-8")

    not_found_html = """<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>404 — Bếp Pháp</title></head>
<body style="font-family:Georgia,serif;background:#F6F1E7;color:#1F1B1A;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;">
  <div style="text-align:center;padding:24px;">
    <h1 style="margin:0 0 8px;">404</h1>
    <p style="margin:0 0 16px;">Trang hoặc tài nguyên bạn tìm không tồn tại công khai.</p>
    <a href="/" style="color:#7F2232;font-weight:700;">Quay về Kệ Sách Bếp Pháp →</a>
  </div>
</body>
</html>
"""
    (web_dir / "404.html").write_text(not_found_html, encoding="utf-8")

    pages_worker_js = """const API_BASE = "https://bep-phap-community-api.bangluutru.workers.dev";
const SOCIAL_PREVIEW_BOT_RE = /(facebookexternalhit|twitterbot|telegrambot|discordbot|slackbot|linkedinbot|whatsapp|zalo|line-poker|line\\/)/i;
const SOCIAL_PREVIEW_PATHS = new Set(["/", "/index.html", "/assets/shared/og_bepphap.webp", "/assets/volumes/vol-01/cover/cover_hero_cutout.webp", "/favicon.svg", "/favicon-32.png", "/apple-touch-icon.png"]);
const BLOCKED_EDGE_BOT_RE = /(^$|\\b(curl|wget|python-requests|python-urllib|python\\/|aiohttp|httpx|scrapy|go-http-client|java\\/|okhttp|axios\\/|node-fetch|undici|libwww-perl|lwp-trivial|php\\/|guzzlehttp|ruby|mechanize|gptbot|chatgpt-user|oai-searchbot|claudebot|claude-web|anthropic-ai|ccbot|bytespider|amazonbot|meta-externalagent|facebookbot|perplexitybot|google-extended|applebot-extended|diffbot|semrushbot|ahrefsbot|petalbot|mj12bot|dotbot|httrack|webcopier|teleport|offline explorer|sitegrabber|archive\\.org_bot|heritrix|nutch|colly|phantomjs|slimerjs|headlesschrome|playwright|puppeteer|selenium|webdriver)\\b)/i;
const EDGE_HONEYPOT_PATHS = new Set([
  "/api/export-all-recipes.json",
  "/api/dump",
  "/api/recipes.json",
  "/volumes/full-dump.js",
  "/sitemap-all-recipes.xml",
  "/export.json",
  "/wp-login.php",
  "/.env",
]);

const CSP_HEADER = "default-src 'self'; script-src 'self' 'unsafe-inline' https://challenges.cloudflare.com; worker-src 'self' blob:; child-src 'self' blob:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: blob: https:; connect-src 'self' https://bep-phap-community-api.bangluutru.workers.dev wss://bep-phap-community-api.bangluutru.workers.dev https://challenges.cloudflare.com https://tiles.openfreemap.org; frame-src https://challenges.cloudflare.com; frame-ancestors 'none'; base-uri 'self'";

const _enc = new TextEncoder();
let _edgeBans = new Map();
const _localInstantBans = new Map();
let _lastBanSyncMs = 0;
let _banSyncPromise = null;
const _ipAssetBurst = new Map();
const _ipIndexBurst = new Map();

async function _edgeHashIp(ip, secret) {
  if (!secret || !ip) return "";
  const digest = await crypto.subtle.digest("SHA-256", _enc.encode(`edge:${secret}:${ip}`));
  const bytes = new Uint8Array(digest);
  let hex = "";
  for (let i = 0; i < 10; i++) hex += bytes[i].toString(16).padStart(2, "0");
  return hex;
}

async function _syncEdgeBans(env) {
  const secret = (env && env.EDGE_GUARD_SECRET) ? String(env.EDGE_GUARD_SECRET).trim() : "";
  if (!secret) return;
  const now = Date.now();
  if (now - _lastBanSyncMs < 15000) return;
  if (_banSyncPromise) return _banSyncPromise;
  _banSyncPromise = (async () => {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 1800);
    try {
      const resp = await fetch(`${API_BASE}/api/internal/edge/bans`, {
        headers: { "X-Edge-Secret": secret },
        signal: ctrl.signal,
      });
      if (resp.ok) {
        const data = await resp.json();
        const nextMap = new Map();
        const tsNow = Date.now();
        for (const b of (data && data.bans) || []) {
          if (b && b.edgeHash && b.until > tsNow) {
            nextMap.set(b.edgeHash, { until: b.until, reason: b.reason || "ip_banned" });
          }
        }
        for (const [eh, rec] of _localInstantBans.entries()) {
          if (rec.createdAt > tsNow - 20000 && rec.until > tsNow) {
            nextMap.set(eh, { until: rec.until, reason: rec.reason });
          } else if (rec.createdAt <= tsNow - 20000) {
            _localInstantBans.delete(eh);
          }
        }
        _edgeBans = nextMap;
        _lastBanSyncMs = tsNow;
      }
    } catch (_) {
    } finally {
      clearTimeout(timer);
      _banSyncPromise = null;
    }
  })();
  return _banSyncPromise;
}

function _recordLocalBan(eHash, durationSec, reason) {
  if (!eHash) return;
  const now = Date.now();
  const until = now + durationSec * 1000;
  _edgeBans.set(eHash, { until, reason });
  _localInstantBans.set(eHash, { until, reason, createdAt: now });
}

async function _reportEdgeBan(env, payload) {
  const secret = (env && env.EDGE_GUARD_SECRET) ? String(env.EDGE_GUARD_SECRET).trim() : "";
  if (!secret) return;
  try {
    await fetch(`${API_BASE}/api/internal/edge/report`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Edge-Secret": secret,
      },
      body: JSON.stringify(payload),
    });
  } catch (_) {}
}

function _bannedResponse(p, retryAfterSec) {
  const sec = Math.max(60, Number(retryAfterSec || 3600));
  const isDoc = p === "/" || p.endsWith(".html");
  const baseHeaders = {
    "Cache-Control": "no-store, max-age=0",
    "Retry-After": String(sec),
    "X-Robots-Tag": "noindex, nofollow, noai, noimageai",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
  };
  if (isDoc) {
    return new Response(
      `<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>403 — Bếp Pháp</title></head><body style="font-family:Georgia,serif;background:#F6F1E7;color:#1F1B1A;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:24px;"><div style="max-width:520px;background:#FBF9F4;border:1.5px solid #D8CFC2;border-radius:14px;padding:28px;text-align:center;"><h1 style="margin:0 0 10px;color:#7F2232;font-size:24px;">Truy cập tạm thời bị hạn chế</h1><p style="margin:0 0 12px;line-height:1.6;">Hệ thống bảo vệ bản quyền Bếp Pháp phát hiện dấu hiệu thu thập dữ liệu tự động từ địa chỉ IP của bạn.</p><p style="margin:0;font-size:13px;color:#3B3432;">Access temporarily restricted due to automated scraping detection. Please retry later.</p></div></body></html>`,
      { status: 403, headers: { ...baseHeaders, "Content-Type": "text/html; charset=utf-8" } }
    );
  }
  return new Response(JSON.stringify({ error: "ip_banned", retryAfterSec: sec }), {
    status: 403,
    headers: { ...baseHeaders, "Content-Type": "application/json; charset=utf-8" },
  });
}

function _bumpWindow(map, key, now, winMs) {
  if (map.size > 2000) {
    for (const [k, arr] of map.entries()) {
      const kept = arr.filter((t) => t > now - winMs);
      if (kept.length) map.set(k, kept);
      else map.delete(k);
    }
  }
  const arr = (map.get(key) || []).filter((t) => t > now - winMs);
  arr.push(now);
  map.set(key, arr);
  return arr.length;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const p = url.pathname;
    const ua = (request.headers.get("User-Agent") || "").trim();
    const ip = request.headers.get("CF-Connecting-IP") || (request.headers.get("X-Forwarded-For") || "").split(",")[0].trim() || "";
    const cf = request.cf || {};
    const country = String(cf.country || "");
    const asn = cf.asn ? String(cf.asn) : "";
    const edgeSecret = (env && env.EDGE_GUARD_SECRET) ? String(env.EDGE_GUARD_SECRET).trim() : "";

    if (p === "/robots.txt") {
      const rResp = await env.ASSETS.fetch(request);
      const rh = new Headers(rResp.headers);
      rh.set("X-Content-Type-Options", "nosniff");
      return new Response(rResp.body, { status: rResp.status, statusText: rResp.statusText, headers: rh });
    }

    const eHash = edgeSecret ? await _edgeHashIp(ip, edgeSecret) : "";

    if (EDGE_HONEYPOT_PATHS.has(p)) {
      _recordLocalBan(eHash, 86400, "edge_honeypot");
      const job = _reportEdgeBan(env, {
        ip,
        edgeHash: eHash,
        reason: "edge_honeypot",
        path: p,
        ua,
        country,
        asn,
        durationSec: 86400,
        detail: `Edge honeypot triggered: ${p}`,
      });
      if (ctx && ctx.waitUntil) ctx.waitUntil(job);
      return _bannedResponse(p, 86400);
    }

    if (
      p.startsWith("/pdf/") ||
      p.startsWith("/volumes/") ||
      p.startsWith("/assets/recipes/") ||
      /^\\/assets\\/volumes\\/[^/]+\\/recipes\\//.test(p) ||
      p.toLowerCase().endsWith(".pdf")
    ) {
      return new Response("Gone", {
        status: 410,
        headers: {
          "Content-Type": "text/plain; charset=utf-8",
          "Cache-Control": "no-store, max-age=0",
          "X-Robots-Tag": "noindex, nofollow, noai, noimageai",
        },
      });
    }

    const isSocialPreview = SOCIAL_PREVIEW_BOT_RE.test(ua) && SOCIAL_PREVIEW_PATHS.has(p);

    if (!isSocialPreview && (ua.length < 10 || BLOCKED_EDGE_BOT_RE.test(ua))) {
      _recordLocalBan(eHash, 86400, "edge_bot_ua");
      const job = _reportEdgeBan(env, {
        ip,
        edgeHash: eHash,
        reason: "edge_bot_ua",
        path: p,
        ua,
        country,
        asn,
        durationSec: 86400,
        detail: `Blocked automated UA at Pages edge`,
      });
      if (ctx && ctx.waitUntil) ctx.waitUntil(job);
      return _bannedResponse(p, 86400);
    }

    if (edgeSecret && eHash) {
      await _syncEdgeBans(env);
      const ban = _edgeBans.get(eHash);
      if (ban && ban.until > Date.now()) {
        return _bannedResponse(p, Math.ceil((ban.until - Date.now()) / 1000));
      }
    }

    const secFetchSite = (request.headers.get("Sec-Fetch-Site") || "").toLowerCase();
    const secFetchDest = (request.headers.get("Sec-Fetch-Dest") || "").toLowerCase();
    const referer = request.headers.get("Referer") || "";
    const now = Date.now();
    if (p === "/library_index.js") {
      if (secFetchSite === "cross-site" || (secFetchDest === "document" && !referer.startsWith(url.origin))) {
        return new Response("Forbidden", {
          status: 403,
          headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
        });
      }
      const idxHits = _bumpWindow(_ipIndexBurst, eHash || ip || "anon", now, 60000);
      if (idxHits > 12) {
        _recordLocalBan(eHash, 43200, "edge_index_flood");
        const job = _reportEdgeBan(env, {
          ip,
          edgeHash: eHash,
          reason: "edge_index_flood",
          path: p,
          ua,
          country,
          asn,
          durationSec: 43200,
          detail: `library_index_hits_60s=${idxHits}`,
        });
        if (ctx && ctx.waitUntil) ctx.waitUntil(job);
        return _bannedResponse(p, 43200);
      }
    }

    if (!p.startsWith("/fonts/")) {
      const hits = _bumpWindow(_ipAssetBurst, eHash || ip || "anon", now, 60000);
      if (hits > 280) {
        _recordLocalBan(eHash, 43200, "edge_asset_flood");
        const job = _reportEdgeBan(env, {
          ip,
          edgeHash: eHash,
          reason: "edge_asset_flood",
          path: p,
          ua,
          country,
          asn,
          durationSec: 43200,
          detail: `edge_requests_60s=${hits}`,
        });
        if (ctx && ctx.waitUntil) ctx.waitUntil(job);
        return _bannedResponse(p, 43200);
      }
    }

    const assetResp = await env.ASSETS.fetch(request);
    const headers = new Headers(assetResp.headers);
    headers.set("X-Frame-Options", "DENY");
    headers.set("X-Content-Type-Options", "nosniff");
    headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
    headers.set("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
    headers.set("Content-Security-Policy", CSP_HEADER);
    headers.set("X-Robots-Tag", p.startsWith("/assets/") ? "noimageindex, noai, noimageai" : "noai, noimageai");
    return new Response(assetResp.body, {
      status: assetResp.status,
      statusText: assetResp.statusText,
      headers,
    });
  },
};
"""
    (web_dir / "_worker.js").write_text(pages_worker_js, encoding="utf-8")


def _build_vol1_reader_content() -> dict:
    """French Terroir & Savoir-Faire, 4-season Terroir Calendar & pantry metadata for Reader."""
    return {
        "intro": {
            "vi": {
                "heading": "Vì sao ẩm thực Pháp trở thành chuẩn mực kinh điển suốt hàng thế kỷ?",
                "story": "Bí mật nằm ở hai chữ Terroir (Thổ Nhưỡng) và Savoir-Faire (Kỹ Pháp): từ bơ lên men Normandie, nồi nước hầm Fond, 5 Xốt Mẹ Escoffier đến sự kiên nhẫn nhỏ lửa trong nồi gang Cocotte.",
                "mentors_title": "Cố Vấn Bếp Pháp",
                "mentors": [
                    ("chef_henri_paris", "Đầu bếp Henri · Paris", "Bậc thầy 5 Xốt Mẹ Escoffier, súp hành tây Bistro và bánh tart bơ giòn Paris."),
                    ("madame_claire_normandie", "Bà Claire · Normandie", "Tỉ mỉ với bơ lên men Isigny, kem Crème fraîche, rượu táo Cidre và bánh Galette Bretagne."),
                    ("monsieur_paul_lyon", "Ông Paul · Lyon & Bourgogne", "Nồi gang Cocotte hầm rượu vang đỏ, ẩm thực Bouchon Lyon và phô mai núi Alps."),
                ],
                "rules_title": "3 Nguyên tắc vàng trong Bếp Pháp",
                "rules": [
                    ("Mirepoix 2:1:1 & Fond chuẩn", "2 phần hành tây · 1 cà rốt · 1 cần tây xào dịu lửa cùng bó thảo mộc Bouquet Garni"),
                    ("Déglacer giữ tinh túy đáy chảo", "Rưới rượu vang khô hoặc nước hầm/nước táo lên lớp cháy vàng Fond để tạo xốt đậm sâu"),
                    ("Lửa nhỏ kiên nhẫn & Monter au Beurre", "Hầm nồi gang Cocotte lửa liu riu và đánh bơ lạnh tắt bếp cho xốt óng mượt"),
                ],
            },
            "fr": {
                "heading": "Pourquoi la cuisine française reste-t-elle une référence vivante ?",
                "story": "Tout repose sur le Terroir et le Savoir-Faire : un fond maison patient, les 5 Sauces Mères d'Escoffier, le beurre de baratte et la cuisson douce en cocotte.",
                "mentors_title": "Les Mentors de Bếp Pháp",
                "mentors": [
                    ("chef_henri_paris", "Chef Henri · Paris", "Maître des 5 Sauces Mères, des bistrots parisiens et des pâtes feuilletées."),
                    ("madame_claire_normandie", "Madame Claire · Normandie", "Spécialiste du beurre d'Isigny, de la crème fraîche, du cidre et des galettes bretonnes."),
                    ("monsieur_paul_lyon", "Monsieur Paul · Lyon & Bourgogne", "Art des mijotés au vin en cocotte, des bouchons lyonnais et des fromages alpins."),
                ],
                "rules_title": "3 Règles d'Or du Savoir-Faire",
                "rules": [
                    ("Mirepoix 2:1:1 & Bouquet Garni", "Deux parts d'oignon, une de carotte, une de céleri suées doucement avec thym et laurier"),
                    ("Déglacer les Sucs", "Dissoudre les sucs caramélisés au vin sec, cidre ou fond maison pour bâtir la sauce"),
                    ("Mijotage Doux & Monter au Beurre", "Cuisson frémissante en cocotte puis finition au beurre froid hors du feu"),
                ],
            },
            "en": {
                "heading": "Why has French cooking endured as a global culinary foundation?",
                "story": "Its secret pairs Terroir (sense of place) with Savoir-Faire (disciplined technique): homemade stocks, Escoffier's 5 Mother Sauces, cultured butter, and patient cast-iron braising.",
                "mentors_title": "Meet Our French Mentors",
                "mentors": [
                    ("chef_henri_paris", "Chef Henri · Paris", "Master of Escoffier's 5 Mother Sauces, classic Paris bistros, and crisp pastry."),
                    ("madame_claire_normandie", "Madame Claire · Normandy", "Expert in cultured butter, crème fraîche, dry cider, and Brittany buckwheat galettes."),
                    ("monsieur_paul_lyon", "Monsieur Paul · Lyon & Burgundy", "Cast-iron wine braises, Lyon bouchon craft, and Alpine cheese classics."),
                ],
                "rules_title": "Three Pillars of French Savoir-Faire",
                "rules": [
                    ("2:1:1 Mirepoix & Bouquet Garni", "Sweat 2 parts onion, 1 carrot, 1 celery slowly with thyme, parsley stems, and bay"),
                    ("Deglaze Every Golden Fond", "Lift caramelized pan bits with dry wine, cider, or stock for deep glossy sauces"),
                    ("Gentle Simmer & Cold Butter Finish", "Never boil a cocotte braise; whisk in cold cubed butter off-heat to gloss sauces"),
                ],
            },
        },
        "seasons": [
            {"id": "spring", "img": "assets/shared/season_spring.webp", "months": [3, 4, 5], "label": {"vi": "Xuân (T3–T5)", "fr": "Printemps (Mars–Mai)", "en": "Spring (Mar–May)"}, "produce": {"vi": "Măng tây trắng, Đậu Hà Lan, Dâu tây", "fr": "Asperges blanches, Petits pois, Fraises", "en": "White Asparagus, Sweet Peas & Strawberries"}},
            {"id": "summer", "img": "assets/shared/season_summer.webp", "months": [6, 7, 8], "label": {"vi": "Hạ (T6–T8)", "fr": "Été (Juin–Août)", "en": "Summer (Jun–Aug)"}, "produce": {"vi": "Cà chua, Bí ngòi, Cà tím, Thảo mộc Provence", "fr": "Tomates, Courgettes, Aubergines, Herbes", "en": "Tomatoes, Zucchini, Eggplant & Provence Herbs"}},
            {"id": "autumn", "img": "assets/shared/season_autumn.webp", "months": [9, 10, 11], "label": {"vi": "Thu (T9–T11)", "fr": "Automne (Sept–Nov)", "en": "Autumn (Sep–Nov)"}, "produce": {"vi": "Nấm Cèpes, Táo Normandie, Hạt dẻ, Nho vang", "fr": "Cèpes, Pommes, Châtaignes, Vendanges", "en": "Porcini, Normandy Apples, Chestnuts & Harvest Wine"}},
            {"id": "winter", "img": "assets/shared/season_winter.webp", "months": [12, 1, 2], "label": {"vi": "Đông (T12–T2)", "fr": "Hiver (Déc–Fév)", "en": "Winter (Dec–Feb)"}, "produce": {"vi": "Tỏi tây, Khoai tây hầm, Nồi Cocotte, Phô mai Alps", "fr": "Poireaux, Pommes de terre, Cocottes, Alpages", "en": "Leeks, Cocotte Braises, Truffles & Alpine Cheese"}},
        ],
        "pantry": [
            {"img": "assets/shared/pantry_butter_dairy.webp", "vi": ("Bơ Lên Men & Crème Fraîche", "Linh hồn béo mượt của xốt & bánh."), "fr": ("Beurre & Crème Fraîche", "Âme veloutée des sauces et pâtes."), "en": ("Cultured Butter & Cream", "Silky soul of sauces and pastry.")},
            {"img": "assets/shared/pantry_herbs_bouquet.webp", "vi": ("Bouquet Garni & Herbes", "Bó thảo mộc định hương nồi hầm."), "fr": ("Bouquet Garni & Herbes", "Signature aromatique des mijotés."), "en": ("Bouquet Garni & Herbs", "Aromatic backbone of French pots.")},
            {"img": "assets/shared/pantry_aromatics_spices.webp", "vi": ("Hành Hẹ Échalote & Gia Vị", "Hành tím nhỏ, Mù tạt Dijon, Nhục đậu khấu."), "fr": ("Échalotes & Épices", "Échalotes, Moutarde de Dijon, Muscade."), "en": ("Shallots & Spices", "Shallots, Dijon mustard & nutmeg.")},
            {"img": "assets/shared/pantry_wines_vinegars.webp", "vi": ("Vang Nấu Ăn & Thay Không Cồn", "Vang đỏ, vang trắng, Cidre & bản thay 0% cồn."), "fr": ("Vins, Cidre & Alternatives", "Vins secs, cidre et options sans alcool."), "en": ("Cooking Wines & 0% Swaps", "Dry wine, cider & alcohol-free swaps.")},
            {"img": "assets/shared/pantry_condiments_fats.webp", "vi": ("Nước Hầm Fond & Chất Béo", "Nước hầm xương, Dầu Olive & Mỡ vịt."), "fr": ("Fonds, Huile d'Olive & Canard", "Profondeur umami et dorure."), "en": ("Stocks, Olive Oil & Duck Fat", "Deep umami and crisp golden sear.")},
            {"img": "assets/shared/pantry_flours_patisserie.webp", "vi": ("Bột T55/T45 & Vani Bourbon", "Nền Baguette, Croissant, Crème Brûlée."), "fr": ("Farines T55/T45 & Vanille", "Base de boulangerie et pâtisserie."), "en": ("T55/T45 Flours & Vanilla", "Bakery and patisserie essentials.")},
        ],
        "herbs": [
            {"img": "assets/shared/bouquet_garni_accent.webp", "vi": ("Bouquet Garni", "Cỏ xạ hương, nguyệt quế & cuống mùi tây"), "fr": ("Bouquet Garni", "Thym, laurier et tiges de persil"), "en": ("Bouquet Garni", "Thyme, bay leaf & parsley stems")},
            {"img": "assets/shared/pantry_herbs_bouquet.webp", "vi": ("Fines Herbes", "Ngải giấm, hành tăm, mùi tây chốt tươi"), "fr": ("Fines Herbes", "Estragon, ciboulette, persil plat"), "en": ("Fines Herbes", "Tarragon, chives & flat-leaf parsley")},
        ],
    }


def _build_dynamic_reader_content(vol_config: dict) -> dict:
    """Build mobile reader metadata dynamically from volume book.config.json."""
    base = _build_vol1_reader_content()
    base_seasons = base["seasons"]
    intro_ov = vol_config.get("intro_override") or {}
    mentor_ids = intro_ov.get("mentor_ids", ["chef_henri_paris", "madame_claire_normandie", "monsieur_paul_lyon"])
    mentor_cols = intro_ov.get("mentor_colors", ["#233D5E", "#4A6B54", "#7F2232"])
    intro = {}
    for lang in ("vi", "fr", "en"):
        ov = intro_ov.get(lang, {})
        m_triples = []
        for idx, (m_name, m_desc) in enumerate(ov.get("mentors", [])):
            mid = mentor_ids[idx] if idx < len(mentor_ids) else "minh"
            m_triples.append((mid, m_name, m_desc))
        rules = [
            ov.get("w_r1", ("", "")),
            ov.get("w_r2", ("", "")),
            ov.get("w_r3", ("", "")),
        ]
        intro[lang] = {
            "heading": ov.get("q", vol_config["title"][lang]),
            "story": re.sub(r"<[^>]+>", "", ov.get("story", "")),
            "mentors_title": ov.get("mentors_head", ""),
            "mentors": m_triples,
            "mentor_colors": mentor_cols,
            "rules_title": ov.get("w_rules_title", ""),
            "rules": rules,
        }
    return {
        "intro": intro,
        "seasons": base_seasons,
        "pantry": base["pantry"],
        "herbs": base["herbs"],
        "atlas": _rewrite_exts(vol_config.get("atlas_spread") or {}),
    }


def _strip_html_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "")


def _render_index_html() -> str:
    from urllib.parse import quote
    fav_path = ROOT / "templates" / "shared" / "favicon.svg"
    if fav_path.exists():
        fav_svg = " ".join(fav_path.read_text(encoding="utf-8").split())
        favicon_uri = "data:image/svg+xml," + quote(fav_svg, safe="!#$&'()*+,/:;=?@[]~")
    else:
        favicon_uri = "favicon.svg"

    html_doc = r'''<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <meta name="text-scale" content="scale">
  <title>Sổ Tay Ẩm Thực Pháp — Bếp Pháp</title>
  <meta name="description" content="Sổ tay ẩm thực Pháp tam ngữ Việt – Pháp – Anh kèm phiên âm IPA: 5 Xốt Mẹ Escoffier, Patisserie & Phô Mai, Giao thoa Bếp Việt và Tinh Hoa 5 Cụm · 13 Vùng Pháp (Régions + Corse).">
  <meta property="og:title" content="Sổ Tay Ẩm Thực Pháp — Bếp Pháp">
  <meta property="og:description" content="Trilingual (VI · Français · EN) Handbook of French Cuisine · 5 Mother Sauces, Patisserie & Cheese, Terroir & Savoir-Faire Across All 13 French Regions.">
  <meta property="og:url" content="https://bepphap.chottoday.com/">
  <meta property="og:image" content="https://bepphap.chottoday.com/assets/shared/og_bepphap.webp">
  <link rel="canonical" href="https://bepphap.chottoday.com/">
  <link rel="icon" type="image/svg+xml" href="favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="favicon-32.png">
  <link rel="apple-touch-icon" sizes="180x180" href="apple-touch-icon.png">
  <link rel="alternate icon" href="__FAVICON_URI__">
  <link rel="stylesheet" href="fonts/fonts.css">
  <link rel="stylesheet" href="book.css">
  <link rel="stylesheet" href="community/community.css">
  <style>
    :root {
      --desk-dark: #1E1C22;
      --desk-glow: #312C33;
      --sage: #233D5E;
      --royal: #7F2232;
      --gold: #C99936;
      --amber: #C99936;
      --matcha: #4A6B54;
      --lavender: #64587A;
      --paper-ground: #F6F1E7;
      --paper-cream: #EDE4D4;
      --ink-dark: #1F1B1A;
      --ink-soft: #3B3432;
      --ink-light: #F6F1E7;
      --ink-muted: #BEB5A8;
      --page-w: 420px;
      --page-h: 596px;
      --single-w: 520px;
      --single-h: 738px;
      --s: 0.75;
      --s1: 0.92;
      --rs: 1;
      --radius-card: 14px;
      --radius-control: 10px;
      --radius-control-sm: 7px;
      --radius-micro: 4px;
      --tb-h: 33px;
      --tb-radius: var(--radius-control);
      --tb-radius-inner: var(--radius-control-sm);
      --tb-bg: rgba(255, 255, 255, 0.08);
      --tb-border: rgba(255, 255, 255, 0.18);
    }
    * { box-sizing: border-box; }
    html, body {
      width: 100%;
      height: 100%;
      margin: 0;
      padding: 0;
      background: radial-gradient(ellipse at 50% 40%, var(--desk-glow) 0%, var(--desk-dark) 78%);
      color: var(--ink-light);
      font-family: "Be Vietnam Pro", system-ui, sans-serif;
      font-size-adjust: from-font;
      overflow: hidden;
      -webkit-font-smoothing: antialiased;
    }
    body.lang-fr .brand-title,
    body.lang-fr .hub-h1,
    body.lang-fr .vol-title,
    body.lang-fr .dish-card-title,
    body.lang-fr .heritage-hub-title,
    body.lang-fr .r-h1,
    body.lang-fr .r-h2 {
      font-family: "Playfair Display", "Spectral", Georgia, serif;
    }
    body.mode-reader,
    body.mode-library,
    body.mode-atlas,
    body.mode-pantry,
    body.mode-community {
      background-color: var(--paper-ground);
      background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='48' height='24' viewBox='0 0 48 24'%3E%3Cpath d='M0 24 A24 24 0 0 1 48 24 M-24 24 A24 24 0 0 1 24 24 M24 24 A24 24 0 0 1 72 24 M6 24 A18 18 0 0 1 42 24 M12 24 A12 12 0 0 1 36 24' fill='none' stroke='%23233D5E' stroke-opacity='0.032' stroke-width='1'/%3E%3C/svg%3E");
      color: var(--ink-dark);
    }

    .app-shell {
      display: flex;
      flex-direction: column;
      width: 100%;
      height: 100dvh;
      overflow: hidden;
    }

    /* Top Bar */
    .topbar {
      flex-shrink: 0;
      min-height: 48px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 6px 14px;
      background: rgba(30, 28, 34, 0.95);
      border-bottom: 1px solid rgba(255, 255, 255, 0.12);
      backdrop-filter: blur(12px);
      z-index: 90;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
      flex: 1 1 auto;
    }
    .brand-home-btn {
      border: none;
      background: transparent;
      color: inherit;
      padding: 0;
      text-align: left;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 9px;
      min-width: 0;
    }
    .brand-emblem {
      display: block;
      inline-size: 22px;
      block-size: 22px;
      flex: none;
      border-radius: 5px;
    }
    .brand-home-btn:hover .brand-title { color: #F2D79A; }
    .brand-title {
      font-family: "Playfair Display", "Spectral", Georgia, serif;
      font-size: 17px;
      font-weight: 700;
      color: #FFFFFF;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      flex: 0 1 auto;
      min-width: 0;
    }
    .brand-sub {
      font-size: 12px;
      color: var(--ink-muted);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      min-width: 0;
      flex: 0 1 auto;
    }
    .vol-select {
      border: 1px solid var(--tb-border);
      background: var(--tb-bg);
      color: #FFF7E4;
      border-radius: var(--tb-radius);
      padding: 0 8px;
      height: var(--tb-h);
      min-block-size: var(--tb-h);
      max-block-size: var(--tb-h);
      line-height: calc(var(--tb-h) - 2px);
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      max-width: 140px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      flex: 0 1 auto;
      display: none;
    }
    body.in-book-view .vol-select { display: inline-block; max-width: 132px; }
    body.in-book-view .brand-sub { display: none; }
    @media (max-width: 1380px) {
      body.in-book-view .seg-btn { padding: 4px 7px; font-size: 11.5px; }
      body.in-book-view #lbl-global-search,
      body.in-book-view .kbd-hint { display: none; }
    }

    .top-controls {
      display: flex;
      align-items: center;
      gap: 7px;
      flex-wrap: wrap;
      justify-content: flex-end;
      flex-shrink: 0;
    }
    .seg-group {
      display: inline-flex;
      align-items: center;
      background: var(--tb-bg);
      border: 1px solid var(--tb-border);
      border-radius: var(--tb-radius);
      min-block-size: var(--tb-h);
      padding: 2px;
      gap: 2px;
      max-width: 100%;
    }
    .seg-btn {
      border: none;
      background: transparent;
      color: #E3DBD0;
      padding: 4px 9.5px;
      min-block-size: calc(var(--tb-h) - 6px);
      border-radius: var(--tb-radius-inner);
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: background 0.18s, color 0.18s;
    }
    .seg-btn:hover:not(.active) { color: #FFFFFF; background: rgba(255,255,255,0.10); }
    .seg-btn:focus-visible,
    .icon-btn:focus-visible,
    .text-size-step:focus-visible,
    .text-size-a:focus-visible {
      outline: 2px solid #F2D79A;
      outline-offset: 2px;
    }
    .seg-btn.active { background: var(--sage); color: #FFFFFF; }
    .mode-switch .seg-btn.active,
    .mode-switch .seg-btn[aria-current="page"] {
      background: var(--gold);
      color: #1E1816;
      font-weight: 700;
    }
    @media (forced-colors: active) {
      .mode-switch .seg-btn[aria-current="page"] {
        outline: 2px solid ButtonText;
        text-decoration: underline;
      }
    }

    .icon-btn {
      border: 1px solid var(--tb-border);
      background: var(--tb-bg);
      color: #FFFFFF;
      border-radius: var(--tb-radius);
      padding: 4px 10px;
      min-block-size: var(--tb-h);
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      text-decoration: none;
      white-space: nowrap;
      transition: background 0.18s;
    }
    .icon-btn:hover { background: rgba(255, 255, 255, 0.18); }
    .icon-btn.active { background: var(--sage); border-color: var(--sage); }

    .text-size-ctrl {
      display: inline-flex;
      align-items: stretch;
      border: 1px solid var(--tb-border);
      background: var(--tb-bg);
      border-radius: var(--tb-radius);
      min-block-size: var(--tb-h);
      overflow: hidden;
      flex: none;
    }
    .text-size-step,
    .text-size-a {
      border: none;
      background: transparent;
      color: #FFFFFF;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-family: inherit;
      transition: background 0.16s ease, color 0.16s ease, opacity 0.16s ease;
    }
    .text-size-step {
      inline-size: 26px;
      font-size: 14px;
      font-weight: 700;
      line-height: 1;
      padding: 0;
    }
    .text-size-a {
      padding-inline: 8px;
      border-inline: 1px solid rgba(255, 255, 255, 0.14);
      gap: 3px;
    }
    .text-size-a .bv-ico { flex: none; }
    .text-size-step:hover:not(:disabled),
    .text-size-a:hover { background: rgba(255, 255, 255, 0.18); }
    .text-size-step:disabled { opacity: 0.34; cursor: default; }
    .text-size-a.is-scaled { background: var(--gold); color: #1E1816; }
    .text-size-a.is-scaled:hover { background: #DCB050; }

    .book-only { display: none !important; }
    body.in-book-view .book-only { display: inline-flex !important; }
    .curl-only { display: none !important; }
    body.mode-spread .curl-only,
    body.mode-single .curl-only { display: inline-flex !important; }
    .reader-only { display: none !important; }
    body.mode-reader .reader-only { display: inline-flex !important; }

    .stage-wrap {
      position: relative;
      flex: 1 1 auto;
      min-height: 0;
      overflow: hidden;
      display: flex;
    }

    .scroll-stage {
      flex: 1 1 0%;
      min-width: 0;
      height: 100%;
      overflow-y: auto;
      overflow-x: hidden;
      background: var(--paper-ground);
      color: var(--ink-dark);
      padding: 20px 18px 44px;
      -webkit-overflow-scrolling: touch;
      user-select: text;
    }
    .scroll-stage.hidden { display: none; }
    .hub-shell {
      max-width: 1180px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 22px;
    }
    #library-shell.hub-shell { max-width: 1460px; }

    .home-layout {
      display: grid;
      grid-template-columns: 274px minmax(0, 1fr);
      gap: 20px;
      align-items: start;
    }
    .home-layout.rail-collapsed { grid-template-columns: minmax(0, 1fr); }
    .home-layout.rail-collapsed .prov-rail { display: none; }
    .home-main { min-width: 0; display: flex; flex-direction: column; gap: 22px; }
    .prov-rail-reopen-bar { display: none; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
    .home-layout.rail-collapsed .prov-rail-reopen-bar { display: flex; }
    .prov-rail-reopen-btn {
      display: inline-flex; align-items: center; gap: 7px; padding: 8px 14px;
      border-radius: var(--radius-control); border: 1.5px solid #D5CEBE; background: #FAF8F3; color: #1F1B1A;
      font-size: 13px; font-weight: 700; cursor: pointer; box-shadow: 0 3px 10px rgba(31, 27, 26, 0.06);
      transition: background 0.15s, border-color 0.15s;
    }
    .prov-rail-reopen-btn:hover { background: #F5ECE0; border-color: #C99936; }
    .prov-rail {
      position: sticky; top: 6px; max-height: calc(100vh - 88px);
      background: #FBF9F4; border: 1.5px solid #D8CFC2; border-radius: var(--radius-card);
      box-shadow: 0 8px 24px rgba(31, 27, 26, 0.06); display: flex; flex-direction: column; overflow: hidden;
    }
    .prov-rail-head {
      background: linear-gradient(180deg, #F5EEE2 0%, #FBF9F4 100%);
      border-bottom: 1px solid #E4D8C7; padding: 14px 13px 11px;
      display: flex; flex-direction: column; gap: 8px; flex-shrink: 0;
    }
    .prov-rail-title-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .prov-rail-title {
      display: inline-flex; align-items: center; gap: 7px;
      font-family: "Playfair Display", "Spectral", serif; font-size: 17.5px; font-weight: 700; color: #1F1B1A; line-height: 1.2; margin: 0;
    }
    .prov-rail-title .bv-ico { color: #7F2232; }
    .prov-rail-icon-btn {
      width: 28px; height: 28px; border-radius: 999px; border: 1px solid #D8CFC2; background: #FBF9F4; color: #3B3432;
      display: inline-flex; align-items: center; justify-content: center; cursor: pointer; font-size: 13px; font-weight: 800; flex-shrink: 0;
      transition: background 0.14s, border-color 0.14s;
    }
    .prov-rail-icon-btn:hover { background: #EFE4D4; border-color: #C99936; color: #1F1B1A; }
    .prov-rail-sub { font-size: 11.5px; font-weight: 600; color: #4C5361; line-height: 1.3; }
    .prov-rail-search-wrap { position: relative; display: flex; align-items: center; }
    .prov-rail-search-ico { position: absolute; left: 10px; color: #7F6D5D; pointer-events: none; display: inline-flex; align-items: center; }
    .prov-rail-search {
      width: 100%; box-sizing: border-box; border: 1.5px solid #D8CFC2; background: #FFFFFF;
      border-radius: var(--radius-control); padding: 7px 10px 7px 30px; font-size: 12.5px; font-family: inherit; color: #1F1B1A;
    }
    .prov-rail-search:focus { outline: none; border-color: #7F2232; }
    .prov-rail-list {
      flex: 1 1 auto; overflow-y: auto; padding: 8px 8px 14px; display: flex; flex-direction: column; gap: 6px;
      scrollbar-width: thin; scrollbar-color: #D8CFC2 transparent;
    }
    .prov-rail-toolbar {
      display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 0 2px;
      font-size: 11px; font-weight: 600; color: #6F6258; flex-shrink: 0;
    }
    .prov-rail-toggle-all {
      border: 0; background: transparent; color: #7F2232; font-size: 11px; font-weight: 700; cursor: pointer;
      padding: 2px 4px; border-radius: var(--radius-control-sm); font-family: inherit;
    }
    .prov-rail-toggle-all:hover { background: #F4E8DF; color: #621724; }
    .prov-rail-acc {
      flex-shrink: 0; border: 1px solid #E7DDD0; border-radius: var(--radius-control); background: #FFFEFB; overflow: hidden;
      transition: border-color 0.16s, box-shadow 0.16s;
    }
    .prov-rail-acc.is-open { border-color: #D5C4AE; box-shadow: 0 4px 12px rgba(31, 27, 26, 0.04); }
    .prov-rail-acc.has-selected { border-color: #D9B4BA; }
    .prov-rail-acc-btn {
      width: 100%; display: flex; flex-direction: column; gap: 3px; padding: 10px 11px; border: 0;
      background: linear-gradient(180deg, #FBF6EE 0%, #F5EDE0 100%); color: #1F1B1A; cursor: pointer; text-align: left; font-family: inherit;
      transition: background 0.15s;
    }
    .prov-rail-acc-btn:hover { background: linear-gradient(180deg, #F6ECDC 0%, #EFE2CC 100%); }
    .prov-rail-acc.is-open .prov-rail-acc-btn { border-bottom: 1px solid #EAE0D0; }
    .prov-rail-acc-top { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .prov-rail-acc-label {
      display: inline-flex; align-items: center; gap: 7px; font-family: "Playfair Display", "Spectral", serif;
      font-size: 15px; font-weight: 700; color: #1F1B1A; line-height: 1.2;
    }
    .prov-rail-acc-dot {
      width: 8px; height: 8px; border-radius: 50%; background: var(--mc, #233D5E); flex-shrink: 0;
      box-shadow: 0 0 0 2px rgba(255, 253, 248, 0.9);
    }
    .prov-rail-acc-right { display: inline-flex; align-items: center; gap: 6px; flex-shrink: 0; }
    .prov-rail-acc-cnt {
      font-size: 11px; font-weight: 700; color: #5F544C; background: #FBF9F4; border: 1px solid #E1D5C5;
      border-radius: 999px; padding: 1px 7px; line-height: 1.45;
    }
    .prov-rail-acc.has-selected .prov-rail-acc-cnt { background: #FBF0F2; border-color: #DEB9C0; color: #7F2232; }
    .prov-rail-chev { display: inline-flex; align-items: center; justify-content: center; color: #705D50; transition: transform 0.2s ease; }
    .prov-rail-acc.is-open .prov-rail-chev { transform: rotate(180deg); color: #7F2232; }
    .prov-rail-acc-prev {
      font-size: 11px; font-weight: 500; color: #6F6258; line-height: 1.32; padding-left: 15px;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .prov-rail-acc.is-open .prov-rail-acc-prev { display: none; }
    .prov-rail-acc-panel {
      display: flex; flex-direction: column; gap: 2px; padding: 5px 5px 6px 8px; margin-left: 9px; border-left: 1.5px solid #EAE0D0;
    }
    .prov-rail-item {
      width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 7px 9px 7px 10px;
      border: 1px solid transparent; border-left: 3px solid transparent; border-radius: var(--radius-control-sm);
      background: transparent; color: #1F1B1A; cursor: pointer; text-align: left; font-family: inherit;
      transition: background 0.14s, border-color 0.14s;
    }
      background: #FAF3E6;
      border-color: #E7D8C0;
      border-left-color: #C9973B;
    }
    .prov-rail-item.active {
      background: #FDF1ED;
      border-color: #E3B8AC;
      border-left-color: #7F2232;
    }
    .prov-rail-item.is-all {
      flex-shrink: 0;
      background: #F7EFE2;
      border-color: #E2D2B8;
      margin-bottom: 2px;
    }
    .prov-rail-item.is-all.active {
      background: #EEF6F2;
      border-color: #8FC0AA;
      border-left-color: #233D5E;
    }
    .prov-rail-txt {
      min-width: 0;
      display: flex;
      flex-direction: column;
      gap: 1px;
    }
    .prov-rail-name {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 14.5px;
      font-weight: 700;
      line-height: 1.22;
      color: #1F1B1A;
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }
    .prov-rail-item.active .prov-rail-name {
      color: #841F20;
    }
    .prov-rail-item.is-all.active .prov-rail-name {
      color: #215743;
    }
    .prov-rail-meta {
      font-size: 11px;
      font-weight: 600;
      color: #756354;
      line-height: 1.24;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .prov-rail-cnt {
      flex-shrink: 0;
      min-width: 24px;
      height: 20px;
      padding: 0 6px;
      border-radius: 999px;
      background: #F2E9DB;
      color: #3B3432;
      font-size: 11px;
      font-weight: 700;
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }
    .prov-rail-item.active .prov-rail-cnt {
      background: #7F2232;
      color: #FAF8F3;
    }
    .prov-rail-item.is-all.active .prov-rail-cnt {
      background: #233D5E;
      color: #FAF8F3;
    }
    .prov-rail-empty {
      padding: 16px 10px;
      font-size: 12.5px;
      color: #4E5766;
      text-align: center;
      line-height: 1.45;
    }

    /* Mobile Province Ribbon & Slide-Over Drawer (<1080px) */
    .home-mobile-prov-bar {
      display: none;
      align-items: center;
      gap: 8px;
      background: #FAF8F3;
      border: 1.5px solid #D5CEBE;
      border-radius: var(--radius-card);
      padding: 8px 10px;
      box-shadow: 0 4px 14px rgba(43, 33, 26, 0.05);
    }
    .home-mobile-rail-trigger {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 7px 12px;
      border-radius: 999px;
      border: 1.5px solid #7F2232;
      background: #7F2232;
      color: #FAF8F3;
      font-size: 12.5px;
      font-weight: 700;
      white-space: nowrap;
      cursor: pointer;
      flex-shrink: 0;
    }
    .home-mobile-quick-scroll {
      display: flex;
      align-items: center;
      gap: 6px;
      overflow-x: auto;
      scrollbar-width: none;
      min-width: 0;
      flex: 1 1 auto;
      padding: 1px 0;
    }
    .home-mobile-quick-scroll::-webkit-scrollbar { display: none; }
    .home-mobile-chip {
      border: 1px solid #D5CEBE;
      background: #FAF3E6;
      color: #1F1B1A;
      border-radius: 999px;
      padding: 6px 11px;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
      cursor: pointer;
      flex-shrink: 0;
    }
    .home-mobile-chip.active {
      background: #233D5E;
      border-color: #233D5E;
      color: #FAF8F3;
    }
    .prov-rail-backdrop {
      display: none;
      position: fixed;
      inset: 0;
      background: rgba(24, 17, 12, 0.52);
      backdrop-filter: blur(2px);
      z-index: 940;
    }
    .prov-rail-backdrop.open { display: block; }

    /* Home Right-Column Province Spotlight Card (Method A) */
    .home-prov-spotlight {
      background: linear-gradient(135deg, #FAF8F3 0%, #FAF3E6 100%);
      border: 1.5px solid #D5CEBE;
      border-top: 5px solid var(--pc, #7F2232);
      border-radius: var(--radius-card);
      padding: 22px 24px;
      box-shadow: 0 10px 28px rgba(43, 33, 26, 0.07);
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .home-prov-head {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
    }
    .home-prov-kicker-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 7px;
      margin-bottom: 6px;
    }
    .home-prov-region-pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 10px;
      border-radius: 999px;
      background: var(--pc, #7F2232);
      color: #FAF8F3;
      font-size: 11.5px;
      font-weight: 700;
    }
    .home-prov-admin-pill {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 4px 10px;
      border-radius: 999px;
      background: #FFFFFF;
      border: 1px solid #D5CEBE;
      color: #3B3432;
      font-size: 11.5px;
      font-weight: 700;
    }
    .home-prov-title {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: clamp(24px, 2.8vw, 33px);
      line-height: 1.15;
      color: #1F1B1A;
      margin: 0;
    }
    .home-prov-formal {
      font-size: 13.5px;
      font-weight: 600;
      color: #4E5766;
      margin-top: 3px;
    }
    .home-prov-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    .home-prov-btn-back {
      border: 1.5px solid #D5CEBE;
      background: #FFFFFF;
      color: #1F1B1A;
      border-radius: var(--radius-control);
      padding: 8px 14px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .home-prov-btn-back:hover { background: #F5E9D6; border-color: #C99936; }
    .home-prov-btn-map {
      border: none;
      background: #233D5E;
      color: #FAF8F3;
      border-radius: var(--radius-control);
      padding: 8px 15px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .home-prov-btn-map:hover { background: #235542; }
    .home-prov-dish-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      padding-top: 2px;
    }
    .home-prov-dish-head h3 {
      margin: 0;
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 19px;
      color: #1F1B1A;
    }
    .prov-tier-section {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .prov-tier-section.is-regional {
      margin-top: 18px;
      padding-top: 16px;
      border-top: 1.5px dashed #D5CEBE;
    }
    .prov-tier-head {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: 6px 12px;
    }
    .prov-tier-title {
      margin: 0;
      display: inline-flex;
      align-items: center;
      gap: 7px;
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 18.5px;
      font-weight: 700;
      color: #1F1B1A;
    }
    .prov-tier-section.is-primary .prov-tier-title .bv-ico { color: #C99936; }
    .prov-tier-section.is-regional .prov-tier-title { color: #245845; }
    .prov-tier-section.is-regional .prov-tier-title .bv-ico { color: #233D5E; }
    .prov-tier-sub {
      font-size: 12.5px;
      color: #4E5766;
      font-weight: 500;
    }

    .hub-hero {
      background-color: #FAF8F3;
      background-image:
        url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='56' height='28' viewBox='0 0 56 28'%3E%3Cpath d='M0 28 A28 28 0 0 1 56 28 M-28 28 A28 28 0 0 1 28 28 M28 28 A28 28 0 0 1 84 28 M7 28 A21 21 0 0 1 49 28 M14 28 A14 14 0 0 1 42 28' fill='none' stroke='%2326466D' stroke-opacity='0.045' stroke-width='1'/%3E%3C/svg%3E"),
        linear-gradient(135deg, #FAF8F3 0%, #F6F1E7 62%, #E8E1D3 100%);
      border: 1.5px solid #D5CEBE;
      border-radius: var(--radius-card);
      padding: 26px 28px;
      box-shadow: 0 10px 28px rgba(27, 32, 40, 0.08);
      display: grid;
      grid-template-columns: minmax(0, 1.28fr) minmax(0, 1fr);
      gap: 24px;
      align-items: center;
    }
    .hub-hero-copy {
      min-inline-size: 0;
    }
    .hub-kicker {
      display: inline-block;
      background: var(--royal);
      color: #FFFFFF;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.05em;
      padding: 5px 12px;
      border-radius: 999px;
      margin-bottom: 10px;
    }
    .hub-h1 {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: clamp(1.5rem, 1.05rem + 1.5vw, 2.15rem);
      line-height: 1.16;
      text-wrap: balance;
      color: #1F1B1A;
      margin: 0 0 10px;
    }
    .hub-lead {
      font-size: 16px;
      line-height: 1.54;
      color: #362B22;
      margin: 0 0 14px;
      text-wrap: pretty;
    }
    .hub-stats {
      display: flex;
      flex-wrap: wrap;
      flex-wrap: balance;
      gap: 8px;
      margin-bottom: 18px;
    }
    .hub-stat-pill {
      background: #FFFFFF;
      border: 1px solid #DFD2C0;
      color: #1F1B1A;
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 13.5px;
      font-weight: 700;
    }
    .hub-cta-wrap {
      container: hub-cta / inline-size;
    }
    .hub-cta-grid {
      display: grid;
      grid-template-columns: 1fr;
      gap: 10px;
    }
    @container hub-cta (inline-size >= 450px) {
      .hub-cta-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
    }
    .hub-btn-primary,
    .hub-btn-secondary {
      inline-size: 100%;
      min-inline-size: 0;
      min-block-size: 46px;
      border-radius: var(--radius-control);
      padding: 10px 15px;
      font-size: 14px;
      line-height: 1.28;
      font-weight: 700;
      text-align: left;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      transition: background 0.16s ease, border-color 0.16s ease, transform 0.16s ease, box-shadow 0.16s ease;
    }
    .hub-btn-primary .bv-ico,
    .hub-btn-secondary .bv-ico {
      flex: none;
    }
    .hub-btn-label {
      min-inline-size: 0;
    }
    .hub-btn-arrow {
      margin-inline-start: auto;
      flex: none;
      opacity: 0.72;
      transition: transform 0.16s ease, opacity 0.16s ease;
    }
    .hub-btn-primary:hover .hub-btn-arrow,
    .hub-btn-secondary:hover .hub-btn-arrow {
      transform: translateX(2px);
      opacity: 1;
    }
    .hub-btn-primary {
      grid-column: 1 / -1;
      border: 1.5px solid #671926;
      background: linear-gradient(180deg, #8E2839 0%, #6B1B29 100%);
      color: #FFFFFF;
      padding: 12px 16px;
      font-size: 14.75px;
      box-shadow: 0 4px 12px rgba(127, 34, 50, 0.24);
    }
    .hub-btn-primary:hover {
      background: linear-gradient(180deg, #792030 0%, #621724 100%);
      transform: translateY(-1px);
      box-shadow: 0 6px 16px rgba(127, 34, 50, 0.30);
    }
    .hub-btn-primary .hub-btn-arrow {
      opacity: 0.9;
    }
    .hub-btn-secondary {
      border: 1.5px solid #C9A978;
      background: #FAF8F3;
      color: #1F1B1A;
    }
    .hub-btn-secondary:hover {
      background: #F8EFE0;
      border-color: #B48A4D;
      transform: translateY(-1px);
    }
    .hub-btn-ferment {
      border-color: #233D5E;
      background: #EEF3F8;
      color: #1D3756;
    }
    .hub-btn-ferment:hover {
      background: #E2EBF4;
      border-color: #1D3756;
    }
    .hub-btn-dried {
      border-color: #64587A;
      background: #FBF4EE;
      color: #6B331F;
    }
    .hub-btn-dried:hover {
      background: #F5E7DC;
      border-color: #6B331F;
    }
    .hub-btn-pantry {
      border-color: #4A6B54;
      background: #F1F6F2;
      color: #2E4F38;
    }
    .hub-btn-pantry:hover {
      background: #E4EFE6;
      border-color: #3B5F45;
    }
    .hub-btn-community {
      border-color: #C99936;
      background: #FAF8F3;
      color: #1F1B1A;
    }
    .hub-btn-community:hover {
      background: #F4EFE3;
      border-color: #9E7524;
    }
    @container hub-cta (inline-size >= 450px) and (inline-size < 545px) {
      .hub-btn-secondary {
        padding: 10px 11px;
        gap: 6px;
        --cta-fs: 12.75px;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .hub-btn-primary,
      .hub-btn-secondary,
      .hub-btn-arrow {
        transition: none;
      }
      .hub-btn-primary:hover,
      .hub-btn-secondary:hover,
      .hub-btn-primary:hover .hub-btn-arrow,
      .hub-btn-secondary:hover .hub-btn-arrow {
        transform: none;
      }
    }
    .hub-btn-primary:focus-visible,
    .hub-btn-secondary:focus-visible,
    .search-cat-pill:focus-visible {
      outline: 3px solid #9A482A;
      outline-offset: 2px;
    }

    /* Shared Bếp Pháp SVG Icon & Country Badge Geometry */
    .bn-ico,
    .bv-ico,
    .bn-flag-svg,
    .bv-flag-svg {
      display: inline-block;
      vertical-align: -0.18em;
      flex-shrink: 0;
    }
    .bn-flag-svg,
    .bv-flag-svg {
      border-radius: 3px;
    }
    .bn-iso-badge,
    .bv-iso-badge {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 1px 5px;
      border-radius: var(--radius-micro);
      background: #F6ECD9;
      border: 1px solid #D4B88C;
      color: #4D3D33;
      font-size: 10px;
      font-weight: 800;
      letter-spacing: 0.04em;
      line-height: 1.25;
      flex-shrink: 0;
    }
    .kbd-hint {
      font-family: inherit;
      font-size: 10.5px;
      font-weight: 700;
      padding: 1px 6px;
      border-radius: var(--radius-micro);
      background: rgba(255, 255, 255, 0.14);
      border: 1px solid rgba(255, 255, 255, 0.2);
      color: #F6E6CA;
      line-height: 1.3;
    }

    .hub-hero-visual {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .hub-lm-preview {
      border-radius: var(--radius-card);
      overflow: hidden;
      border: 1.5px solid #DFD2C0;
      background: #FFFFFF;
      box-shadow: 0 4px 12px rgba(35, 24, 14, 0.08);
      cursor: pointer;
      transition: transform 0.16s;
    }
    .hub-lm-preview:hover { transform: translateY(-2px); }
    .hub-lm-preview img {
      width: 100%;
      aspect-ratio: 16 / 10;
      object-fit: cover;
      display: block;
    }
    .hub-lm-preview span {
      display: block;
      padding: 6px 8px;
      font-size: 12px;
      font-weight: 700;
      color: #1F1B1A;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .section-head {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 12px;
    }
    .section-head h2 {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 24px;
      color: #1F1B1A;
      margin: 0;
    }
    .section-head p {
      font-size: 14.5px;
      color: #3B3432;
      margin: 0;
    }

    /* 6-Volume Bookshelf Grid */
    .vol-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
      gap: 16px;
    }
    .vol-card {
      background: #FFFFFF;
      border: 1px solid #DDD2C3;
      border-top: 6px solid var(--vc, #233D5E);
      border-radius: var(--radius-card);
      padding: 18px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      box-shadow: 0 5px 18px rgba(43, 33, 26, 0.05);
      min-width: 0;
    }
    .vol-card.is-planned {
      background: #FAF6EE;
    }
    .vol-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .vol-badge {
      font-size: 11.5px;
      font-weight: 700;
      color: var(--vc, #233D5E);
      letter-spacing: 0.04em;
    }
    .vol-status-pill {
      font-size: 11.5px;
      font-weight: 700;
      padding: 4px 10px;
      border-radius: 999px;
      background: #EEF6F2;
      color: #245F4C;
    }
    .vol-status-pill.planned {
      background: #EFE7DA;
      color: #4E5766;
    }
    .vol-body-row {
      display: flex;
      gap: 14px;
      align-items: center;
    }
    .vol-thumb {
      width: 96px;
      height: 96px;
      object-fit: contain;
      flex-shrink: 0;
      background: #F6F2EA;
      border-radius: var(--radius-control);
      border: 1px solid #EAE0D2;
      padding: 6px;
    }
    .vol-title {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 19px;
      font-weight: 700;
      line-height: 1.24;
      color: #1F1B1A;
      margin: 0 0 6px;
    }
    .vol-sub {
      font-size: 14px;
      line-height: 1.46;
      color: #3A2F26;
      margin: 0;
    }
    .vol-meta-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .vol-chip {
      background: #F5EFE6;
      border-radius: 999px;
      padding: 4px 10px;
      font-size: 12px;
      font-weight: 600;
      color: #3A2F26;
    }
    .vol-planned-list {
      margin: 2px 0 0;
      padding-left: 18px;
      font-size: 13.5px;
      line-height: 1.5;
      color: #4D4137;
    }
    .vol-actions {
      margin-top: auto;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      padding-top: 6px;
    }
    .vol-btn {
      border: none;
      border-radius: var(--radius-control);
      padding: 9px 14px;
      min-height: 40px;
      font-size: 13.5px;
      font-weight: 700;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
    }
    .vol-btn.primary {
      background: var(--vc, #233D5E);
      color: #FFFFFF;
      flex: 1 1 auto;
    }
    .vol-btn.secondary {
      background: #F7F1E7;
      color: #1F1B1A;
      border: 1px solid #D7CBB8;
    }

    /* Cross-Volume Search & Filter Bar */
    .search-box-card {
      background: linear-gradient(135deg, #FFFDF9 0%, #FAF3E6 100%);
      border: 1.5px solid #D5CEBE;
      border-radius: var(--radius-card);
      padding: 18px 20px;
      box-shadow: 0 6px 20px rgba(43, 33, 26, 0.06);
    }
    .search-controls {
      display: grid;
      grid-template-columns: 1.6fr 1fr 1fr 1fr;
      gap: 10px;
      margin-bottom: 10px;
    }
    .search-input-wrap {
      position: relative;
      display: flex;
      align-items: center;
    }
    .search-input-ico {
      position: absolute;
      left: 12px;
      color: #8C735B;
      pointer-events: none;
      display: inline-flex;
      align-items: center;
    }
    .search-input-wrap .search-input {
      padding-left: 36px;
    }
    .search-cat-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 7px;
      margin-bottom: 14px;
    }
    .search-cat-pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      border: 1px solid #D5CEBE;
      background: #FFFFFF;
      color: #3A2D25;
      border-radius: 999px;
      padding: 5px 12px;
      min-height: 34px;
      font-size: 12.5px;
      font-weight: 700;
      cursor: pointer;
      transition: background 0.15s, color 0.15s, border-color 0.15s;
    }
    .search-cat-pill:hover {
      border-color: #7F2232;
      background: #FFF6ED;
    }
    .search-cat-pill.active {
      background: #7F2232;
      color: #FFFFFF;
      border-color: #7F2232;
    }
    .search-tray-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-top: 14px;
      padding-top: 12px;
      border-top: 1px dashed #D5CEBE;
      font-size: 13px;
      color: #3B3432;
    }
    .search-toggle-btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border: 1.5px solid #C99936;
      background: #FAF8F3;
      color: #1F1B1A;
      border-radius: var(--radius-control);
      padding: 6px 14px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
    }
    .search-toggle-btn:hover {
      background: #FCEFD9;
    }
    /* Global Spotlight Search Modal (native <dialog closedby="any"> + scroll lock) */
    dialog.bv-search-dialog {
      position: fixed;
      inset: 0;
      margin: 0;
      padding: clamp(20px, 7vh, 72px) 14px 20px;
      width: 100%;
      max-width: 100vw;
      height: 100%;
      max-height: 100dvh;
      border: none;
      background: transparent;
      overscroll-behavior: contain;
      display: flex;
      align-items: flex-start;
      justify-content: center;
      z-index: 980;
    }
    dialog.bv-search-dialog:not([open]) { display: none; }
    dialog.bv-search-dialog::backdrop {
      background: rgba(18, 20, 28, 0.60);
      backdrop-filter: blur(4px);
      overflow: hidden;
      overscroll-behavior: contain;
    }
    .bv-search-backdrop {
      position: fixed;
      inset: 0;
      z-index: 980;
      background: rgba(18, 20, 28, 0.60);
      backdrop-filter: blur(4px);
      overscroll-behavior: contain;
      display: flex;
      align-items: flex-start;
      justify-content: center;
      padding: clamp(20px, 7vh, 72px) 14px 20px;
    }
    .bv-search-backdrop.hidden { display: none; }
    .bv-search-modal {
      width: 100%;
      max-width: 680px;
      max-height: min(80vh, 660px);
      overscroll-behavior: contain;
      background: #FAF8F3;
      border: 2px solid #233D5E;
      border-radius: var(--radius-card);
      box-shadow: 0 24px 60px rgba(15, 19, 25, 0.42);
      display: flex;
      flex-direction: column;
      overflow: hidden;
      color: #1F1B1A;
    }
    .sp-head {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 13px 16px;
      background: #F6ECD9;
      border-bottom: 1px solid #D5CEBE;
    }
    .sp-input {
      flex: 1 1 auto;
      min-width: 0;
      border: none;
      background: transparent;
      font-size: 16px;
      font-weight: 600;
      color: #1F1B1A;
      font-family: inherit;
      outline: none;
    }
    .sp-clear-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      height: 28px;
      padding: 0 10px;
      border-radius: 999px;
      border: 1px solid #D5CEBE;
      background: #FAF8F3;
      color: #3B3432;
      font-size: 11.5px;
      font-weight: 700;
      cursor: pointer;
      flex-shrink: 0;
    }
    .sp-clear-btn.hidden { display: none; }
    .sp-close-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 32px;
      height: 32px;
      border-radius: 50%;
      border: 1px solid #D5CEBE;
      background: #FAF8F3;
      color: #3A2D25;
      cursor: pointer;
      flex-shrink: 0;
    }
    .sp-clear-btn:hover,
    .sp-close-btn:hover { background: #F5E6CB; border-color: #C99936; }
    .sp-chip-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      padding: 9px 16px;
      background: #FAF3E6;
      border-bottom: 1px solid #E5D6BE;
    }
    .sp-cat-chip {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      border: 1px solid #D5CEBE;
      background: #FAF8F3;
      color: #3A2D25;
      border-radius: 999px;
      padding: 4px 10px;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
    }
    .sp-cat-chip.active {
      background: #233D5E;
      color: #FFFFFF;
      border-color: #233D5E;
    }
    .sp-results {
      overscroll-behavior: contain;
      flex: 1 1 auto;
      overflow-y: auto;
      padding: 12px 14px 16px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .sp-section-lbl {
      font-size: 11px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: #4E5766;
      padding: 6px 4px 2px;
    }
    .sp-item {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 8px 11px;
      border-radius: var(--radius-control);
      border: 1px solid #E8DCCB;
      background: #FFFFFF;
      cursor: pointer;
      text-align: left;
      width: 100%;
    }
    .sp-item:hover,
    .sp-item.active {
      background: #FFF7E4;
      border-color: #C99936;
    }
    .sp-thumb {
      width: 46px;
      height: 46px;
      border-radius: var(--radius-control-sm);
      object-fit: contain;
      background: #F6F2EA;
      border: 1px solid #EAE0D2;
      flex-shrink: 0;
      padding: 2px;
    }
    .sp-info { flex: 1 1 auto; min-width: 0; }
    .sp-title {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 15.5px;
      font-weight: 700;
      color: #1F1B1A;
      line-height: 1.25;
    }
    .sp-meta {
      font-size: 12px;
      color: #3B3432;
      margin-top: 2px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .sp-badge {
      padding: 3px 8px;
      border-radius: 999px;
      background: #EFE7DA;
      color: #4D3D33;
      font-size: 11px;
      font-weight: 700;
      white-space: nowrap;
      flex-shrink: 0;
    }
    .sp-suggest-wrap {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
      padding: 6px 2px 10px;
    }
    .sp-suggest-btn {
      border: 1px solid #D5CEBE;
      background: #FAF3E6;
      color: #1F1B1A;
      border-radius: 999px;
      padding: 5px 12px;
      font-size: 12.5px;
      font-weight: 700;
      cursor: pointer;
    }
    .sp-suggest-btn:hover { background: #F5E6CB; border-color: #C99936; }
    .search-input,
    .filter-select {
      width: 100%;
      min-height: 44px;
      border: 1.5px solid #D7CBB8;
      border-radius: var(--radius-control);
      padding: 8px 12px;
      font-size: 15px;
      color: #1F1B1A;
      background: #FFFDF9;
    }
    .search-results-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(235px, 1fr));
      gap: 12px;
    }
    .dish-card {
      border: 1px solid #E4D8C7;
      border-radius: var(--radius-card);
      background: #FFFDF9;
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      cursor: pointer;
      text-align: left;
      transition: transform 0.15s, box-shadow 0.15s, border-color 0.15s;
    }
    .dish-card:hover {
      transform: translateY(-2px);
      box-shadow: 0 8px 20px rgba(35, 24, 14, 0.10);
      border-color: var(--dc, #233D5E);
    }
    .dish-card-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      font-size: 11.5px;
      font-weight: 700;
    }
    .dish-tier-pill {
      padding: 3px 8px;
      border-radius: 999px;
      background: #EEF6F2;
      color: #245F4C;
    }
    .dish-tier-pill.imperial {
      background: #FCF0D6;
      color: #8A4B08;
      border: 1px solid #DFB567;
    }
    .dish-card img {
      width: 100%;
      height: 118px;
      object-fit: contain;
    }
    .dish-card-title {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 17px;
      font-weight: 700;
      line-height: 1.24;
      color: #1F1B1A;
    }
    .dish-card-meta {
      font-size: 13px;
      color: #3B3432;
      line-height: 1.38;
    }

    /* Interactive 8-Region Vietnam Scenic Atlas */
    .atlas-layout {
      display: grid;
      grid-template-columns: 360px 1fr;
      gap: 18px;
      align-items: start;
    }
    .atlas-map-card {
      background: #FFFFFF;
      border: 1px solid #DDD2C3;
      border-radius: var(--radius-card);
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .atlas-map-stage {
      position: relative;
      width: 100%;
      max-width: 340px;
      margin: 0 auto;
      border-radius: 16px;
      overflow: hidden;
      user-select: none;
      -webkit-user-select: none;
      touch-action: pan-y;
    }
    .atlas-map-stage.is-zoomed {
      cursor: grab;
      touch-action: none;
    }
    .atlas-map-stage.is-dragging {
      cursor: grabbing;
    }
    .vn-map-svg {
      width: 100%;
      max-width: 340px;
      height: auto;
      display: block;
      margin: 0 auto;
    }
    .vn-region-group {
      cursor: pointer;
      transition: filter 0.16s ease, opacity 0.16s ease;
    }
    .vn-region-group:hover .vn-prov-path {
      filter: brightness(0.96);
    }
    .vn-prov-path {
      stroke-linejoin: round;
      stroke-linecap: round;
      vector-effect: non-scaling-stroke;
      transition: fill 0.14s ease, filter 0.14s ease, stroke-width 0.14s ease;
      outline: none;
    }
    .vn-prov-path:hover,
    .vn-prov-path:focus-visible,
    .vn-prov-path.is-hovered {
      filter: brightness(0.87) !important;
      stroke: #1F1B1A !important;
      stroke-width: 1.45 !important;
    }
    .atlas-zoom-bar {
      position: absolute;
      top: 10px;
      right: 10px;
      z-index: 6;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .atlas-zoom-btn {
      width: 30px;
      height: 30px;
      border-radius: 8px;
      border: 1px solid rgba(38, 70, 109, 0.24);
      background: rgba(255, 255, 255, 0.92);
      backdrop-filter: blur(6px);
      -webkit-backdrop-filter: blur(6px);
      color: #1F1B1A;
      font-size: 13px;
      font-weight: 800;
      line-height: 1;
      padding: 0;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      box-shadow: 0 2px 6px rgba(27, 32, 40, 0.12);
      transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease, transform 0.12s ease;
    }
    .atlas-zoom-btn:hover,
    .atlas-zoom-btn:focus-visible {
      background: #FAF6EE;
      border-color: #233D5E;
      color: #233D5E;
      outline: none;
    }
    .atlas-zoom-btn:active {
      transform: scale(0.95);
    }
    .atlas-zoom-btn.is-active {
      background: #233D5E;
      color: #FFFFFF;
      border-color: #233D5E;
    }
    .atlas-zoom-badge {
      position: absolute;
      bottom: 10px;
      left: 10px;
      z-index: 5;
      font-size: 10.5px;
      font-weight: 800;
      color: #233D5E;
      background: rgba(255, 255, 255, 0.9);
      backdrop-filter: blur(4px);
      -webkit-backdrop-filter: blur(4px);
      border: 1px solid rgba(38, 70, 109, 0.2);
      border-radius: 999px;
      padding: 2px 8px;
      pointer-events: none;
      opacity: 0;
      transition: opacity 0.15s ease;
    }
    .atlas-zoom-badge.visible {
      opacity: 1;
    }
    .atlas-map-tooltip {
      position: absolute;
      left: 0;
      top: 0;
      z-index: 9;
      pointer-events: auto;
      background: rgba(30, 28, 34, 0.95);
      color: #FAF8F3;
      border-radius: 9px;
      padding: 6px 10px;
      font-size: 12px;
      line-height: 1.32;
      box-shadow: 0 6px 18px rgba(15, 23, 42, 0.26);
      border: 1px solid rgba(255, 255, 255, 0.14);
      max-width: 270px;
      opacity: 0;
      visibility: hidden;
      transform: translate3d(0, 0, 0);
      transition: opacity 0.1s ease;
      will-change: transform, opacity;
    }
    .atlas-map-tooltip.visible {
      opacity: 1;
      visibility: visible;
    }
    .atlas-tt-name {
      font-weight: 800;
      font-size: 12.5px;
      color: #FFFFFF;
      display: flex;
      align-items: center;
      gap: 6px;
      white-space: normal;
      overflow-wrap: break-word;
    }
    .atlas-tt-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      flex-shrink: 0;
      border: 1px solid rgba(255, 255, 255, 0.72);
    }
    .atlas-tt-sub {
      font-size: 10.5px;
      color: #D7E2EE;
      margin-top: 2px;
      white-space: normal;
      overflow-wrap: break-word;
    }
    .atlas-map-hint {
      font-size: 11px;
      color: #5C6675;
      text-align: center;
      line-height: 1.35;
      margin-top: -4px;
    }
    .vn-sea-box {
      fill: rgba(255, 255, 255, 0.28);
      stroke: #7FA7BE;
      stroke-width: 0.75;
      stroke-dasharray: 3 2;
    }
    .vn-sea-label {
      font-size: 7.4px;
      font-weight: 700;
      fill: #244F66;
    }
    .vn-map-caption {
      font-size: 11.5px;
      font-weight: 600;
      color: #6B5D51;
      text-align: center;
      line-height: 1.35;
    }
    .map-pin-btn {
      cursor: pointer;
    }
    .region-pill-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 6px;
    }
    .reg-pill-btn {
      border: 1.5px solid #DED3C3;
      background: #FAF6EE;
      color: #1F1B1A;
      border-radius: var(--radius-control);
      padding: 8px 9px;
      min-height: 40px;
      font-size: 12.5px;
      font-weight: 700;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 6px;
      text-align: left;
    }
    .reg-pill-btn.active {
      background: var(--rc, #233D5E);
      color: #FFFFFF;
      border-color: var(--rc, #233D5E);
    }
    .reg-dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      background: var(--rc, #233D5E);
      flex-shrink: 0;
      border: 1.5px solid #FFFFFF;
    }

    .atlas-detail-card {
      background: #FFFFFF;
      border: 1px solid #DDD2C3;
      border-radius: var(--radius-card);
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .landmark-banner {
      position: relative;
      border-radius: var(--radius-card);
      overflow: hidden;
      border: 1px solid #DDD2C3;
      background: #EFE7DA;
    }
    .landmark-banner img {
      width: 100%;
      max-height: 330px;
      object-fit: cover;
      display: block;
    }
    .landmark-overlay {
      padding: 14px 16px;
      background: linear-gradient(to top, rgba(22, 16, 11, 0.90) 0%, rgba(22, 16, 11, 0.65) 100%);
      color: #FFFFFF;
    }
    .landmark-overlay h3 {
      margin: 0 0 4px;
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 21px;
    }
    .landmark-overlay p {
      margin: 0;
      font-size: 14px;
      line-height: 1.48;
      color: #F4E9D8;
    }
    .atlas-yy-box {
      background: #F2ECE1;
      border-left: 5px solid var(--rc, #7F2232);
      border-radius: var(--radius-control);
      padding: 14px 16px;
      font-size: 15.5px;
      line-height: 1.55;
      color: #1F1B1A;
    }
    .atlas-mode-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .atlas-seg {
      display: inline-flex;
      background: #F4ECDF;
      border: 1px solid #D5CEBE;
      border-radius: var(--radius-control);
      padding: 3px;
      gap: 3px;
    }
    .atlas-seg-btn {
      border: 0;
      background: transparent;
      color: #4E3E31;
      font-size: 13px;
      font-weight: 700;
      padding: 6px 13px;
      border-radius: var(--radius-control-sm);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: background 0.16s ease, color 0.16s ease;
    }
    .atlas-seg-btn.active {
      background: #7F2232;
      color: #FAF8F3;
    }
    .atlas-seg.admin .atlas-seg-btn.active {
      background: #233D5E;
      color: #FAF8F3;
    }
    .vn-prov-clickable {
      cursor: pointer;
      transition: fill 0.15s ease, filter 0.15s ease;
    }
    .vn-prov-clickable:hover {
      filter: brightness(0.91);
    }
    .vn-sea-click {
      cursor: pointer;
    }
    .vn-sea-click:hover .vn-sea-box {
      stroke: #233D5E;
      fill: rgba(47, 109, 86, 0.12);
    }
    .prov-legend-row {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 10px;
      font-size: 11px;
      font-weight: 600;
      color: #3B3432;
    }
    .prov-legend-item {
      display: inline-flex;
      align-items: center;
      gap: 4px;
    }
    .prov-legend-swatch {
      width: 10px;
      height: 10px;
      border-radius: var(--radius-micro);
      border: 1px solid rgba(70, 60, 50, 0.35);
      display: inline-block;
    }
    .prov-cov-bar {
      background: #FBF6EC;
      border: 1px solid #D5CEBE;
      border-radius: var(--radius-control);
      padding: 8px 11px;
      display: flex;
      flex-direction: column;
      gap: 5px;
      font-size: 12px;
      font-weight: 700;
      color: #1F1B1A;
    }
    .prov-cov-track {
      height: 7px;
      background: #E8DEC9;
      border-radius: 999px;
      overflow: hidden;
    }
    .prov-cov-fill {
      height: 100%;
      background: linear-gradient(90deg, #233D5E, #233D5E);
      border-radius: 999px;
    }
    .prov-search-input {
      width: 100%;
      box-sizing: border-box;
      border: 1.5px solid #D5CEBE;
      background: #FAF8F3;
      border-radius: var(--radius-control);
      padding: 8px 11px;
      font-size: 13px;
      font-family: inherit;
      color: #1F1B1A;
    }
    .prov-search-input:focus {
      outline: none;
      border-color: #233D5E;
    }
    .prov-pill-list {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 5px;
      max-height: 240px;
      overflow-y: auto;
      padding-right: 2px;
    }
    .prov-pill-btn {
      border: 1px solid #D5CEBE;
      background: #FBF6EC;
      color: #1F1B1A;
      border-radius: var(--radius-control);
      padding: 6px 8px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 4px;
      text-align: left;
    }
    .prov-pill-btn:hover {
      border-color: #233D5E;
      background: #F2F7F4;
    }
    .prov-pill-btn.active {
      background: #7F2232;
      border-color: #7F2232;
      color: #FAF8F3;
    }
    .prov-pill-btn.is-empty {
      color: #7A695A;
      background: #F7F2E8;
    }
    .prov-pill-btn.is-empty.active {
      background: #7F2232;
      color: #FAF8F3;
    }
    .prov-pill-cnt {
      font-size: 11px;
      font-weight: 700;
      padding: 1px 6px;
      border-radius: 999px;
      background: rgba(47, 109, 86, 0.13);
      color: #235A46;
      flex-shrink: 0;
    }
    .prov-pill-btn.is-empty .prov-pill-cnt {
      background: rgba(122, 105, 90, 0.12);
      color: #7A695A;
    }
    .prov-pill-btn.active .prov-pill-cnt {
      background: rgba(255, 253, 248, 0.24);
      color: #FAF8F3;
    }
    .prov-meta-row {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
      align-items: center;
    }
    .prov-chip-link {
      border: 1px solid #D5CEBE;
      background: #FBF6EC;
      color: #1F1B1A;
      border-radius: 999px;
      padding: 5px 11px;
      font-size: 12.5px;
      font-weight: 700;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }
    .prov-chip-link:hover {
      border-color: #7F2232;
      color: #7F2232;
    }
    .prov-identity-box {
      background: #FBF6EC;
      border: 1px solid #D5CEBE;
      border-left: 4px solid #233D5E;
      border-radius: var(--radius-card);
      padding: 14px 16px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .prov-identity-tag {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 17px;
      font-weight: 700;
      color: #1F1B1A;
      line-height: 1.4;
    }
    .prov-identity-ing {
      font-size: 13.5px;
      color: #3B3432;
      display: flex;
      align-items: flex-start;
      gap: 6px;
      line-height: 1.45;
    }
    .prov-planned-box {
      background: linear-gradient(135deg, #FAF8F3 0%, #F7EFE0 100%);
      border: 1.5px dashed #C9973B;
      border-radius: var(--radius-card);
      padding: 14px 16px;
      color: #4D3B2B;
      font-size: 14px;
      line-height: 1.55;
      display: flex;
      flex-direction: column;
      gap: 5px;
    }

    /* ===== VIEW: PANTRY & OVERSEAS SWAPS DICTIONARY ===== */
    .pantry-header-card {
      background: linear-gradient(135deg, #FAF8F3 0%, #F7EFE2 100%);
      border: 1px solid #DDD2C3;
      border-radius: var(--radius-card);
      padding: 20px 22px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .pantry-submode-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      justify-content: space-between;
    }
    .pantry-submode-group {
      display: inline-flex;
      flex-wrap: wrap;
      gap: 6px;
      background: #F0E7D8;
      padding: 4px;
      border-radius: var(--radius-card);
    }
    .pantry-submode-btn {
      border: none;
      background: transparent;
      color: #3A2F26;
      border-radius: var(--radius-control);
      padding: 8px 14px;
      min-height: 40px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
      transition: background 0.16s, color 0.16s;
    }
    .pantry-submode-btn.active {
      background: #7F2232;
      color: #FFFFFF;
      box-shadow: 0 2px 8px rgba(127, 34, 50, 0.24);
    }
    .pantry-count {
      font-size: 13.5px;
      font-weight: 700;
      color: #3B3432;
      background: #EFE7DA;
      border-radius: 999px;
      padding: 5px 12px;
    }
    .pantry-toolbar {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .pantry-cat-pills {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .pantry-cat-pill {
      border: 1px solid #D7CBB8;
      background: #FFFDF9;
      color: #3A2F26;
      border-radius: 999px;
      padding: 6px 13px;
      min-height: 36px;
      font-size: 13.5px;
      font-weight: 600;
      cursor: pointer;
      transition: background 0.16s, color 0.16s, border-color 0.16s;
    }
    .pantry-cat-pill:focus-visible,
    .pantry-submode-btn:focus-visible {
      outline: 3px solid #9A482A;
      outline-offset: 2px;
    }
    .pantry-heritage-strip {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
      margin: 2px 0 4px;
    }
    @media (max-width: 900px) {
      .pantry-heritage-strip {
        grid-template-columns: 1fr;
      }
    }
    .pantry-heritage-pillar {
      background: #FBF6EC;
      border: 1px solid #E3D3BA;
      border-radius: var(--radius-card);
      padding: 12px 14px;
    }
    .pantry-heritage-pillar h3 {
      margin: 0 0 4px;
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 15px;
      font-weight: 700;
      color: #7A2E17;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .pantry-heritage-pillar p {
      margin: 0;
      font-size: 13px;
      line-height: 1.5;
      color: #4A3D33;
    }
    .pantry-tags-row {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      align-items: center;
    }
    .pantry-origin-tag {
      display: inline-block;
      background: #FDEFE5;
      color: #8A3A1E;
      border: 1px solid #ECCBB6;
      border-radius: 999px;
      padding: 2px 9px;
      font-size: 11.5px;
      font-weight: 700;
    }
    .pantry-role-bar {
      font-size: 12.5px;
      font-weight: 600;
      color: #2B5644;
      background: #EEF6F2;
      border: 1px solid #CFE3D9;
      border-radius: var(--radius-control);
      padding: 6px 10px;
      line-height: 1.4;
    }
    .pantry-swap-box.heritage {
      background: #FDF8F0;
      border-left: 4px solid #9A482A;
    }
    .pantry-cat-pill.active {
      background: #2F4E6F;
      color: #FFFFFF;
      border-color: #2F4E6F;
    }
    .pantry-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
      gap: 16px;
    }
    .pantry-card {
      background: #FFFFFF;
      border: 1px solid #DDD2C3;
      border-radius: var(--radius-card);
      padding: 18px;
      display: flex;
      flex-direction: column;
      gap: 11px;
      box-shadow: 0 5px 16px rgba(43, 33, 26, 0.05);
    }
    .pantry-card-head {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .pantry-card-head img {
      width: 52px;
      height: 52px;
      object-fit: contain;
      flex-shrink: 0;
      background: #F6F2EA;
      border: 1px solid #EAE0D2;
      border-radius: var(--radius-control);
      padding: 4px;
    }
    .pantry-card-title {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 18px;
      font-weight: 700;
      line-height: 1.25;
      color: #1F1B1A;
      margin: 0 0 4px;
    }
    .pantry-cat-tag {
      display: inline-block;
      background: #EFE7DA;
      color: #3B3432;
      border-radius: 999px;
      padding: 2px 9px;
      font-size: 11.5px;
      font-weight: 700;
    }
    .pantry-swap-box {
      border-radius: var(--radius-control);
      padding: 10px 12px;
      font-size: 14px;
      line-height: 1.5;
      color: #2B211A;
    }
    .pantry-swap-box.jp {
      background: #F4F7FA;
      border-left: 4px solid #2F4E6F;
    }
    .pantry-swap-box.intl {
      background: #FBF6EE;
      border-left: 4px solid #B8864B;
    }
    .pantry-swap-box.tip {
      background: #F1F7F4;
      border-left: 4px solid #4A8268;
    }
    .pantry-swap-lbl {
      display: block;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.02em;
      color: #4D4137;
      margin-bottom: 3px;
    }
    .pantry-dish-row {
      display: flex;
      flex-direction: column;
      gap: 6px;
      margin-top: auto;
      padding-top: 4px;
    }
    .pantry-dish-lbl {
      font-size: 12px;
      font-weight: 700;
      color: #4E5766;
    }
    .pantry-dish-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .pantry-dish-chip {
      border: 1px solid #DFD3C1;
      background: #F6F2EA;
      color: #4D4137;
      border-radius: 999px;
      padding: 4px 10px;
      font-size: 12px;
      font-weight: 600;
    }
    .pantry-dish-chip.is-ready {
      background: #EEF6F2;
      color: #1F5B48;
      border-color: #9BC4B4;
      cursor: pointer;
    }
    .pantry-dish-chip.is-ready:hover {
      background: #DCEFE7;
      border-color: #233D5E;
    }
    .pantry-dish-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
      gap: 14px;
    }
    .pantry-dish-card {
      background: #FFFFFF;
      border: 1px solid #DDD2C3;
      border-radius: var(--radius-card);
      padding: 16px 18px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      box-shadow: 0 4px 14px rgba(43, 33, 26, 0.04);
    }
    .pantry-dish-head {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 10px;
    }
    .pantry-dish-title {
      font-family: "Playfair Display", "Spectral", serif;
      font-size: 17.5px;
      font-weight: 700;
      line-height: 1.25;
      color: #1F1B1A;
      margin: 0;
    }
    .pantry-dish-actions {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-shrink: 0;
    }
    .pantry-swap-list {
      margin: 0;
      padding-left: 18px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      font-size: 14px;
      line-height: 1.5;
      color: #2B211A;
    }

    /* ===== VIEW: APPLE BOOKS 3D CURL SPREAD ===== */
    .spread-stage {
      flex: 1 1 0%;
      min-width: 0;
      height: 100%;
      position: relative;
      display: flex;
      overflow: auto;
      padding: 6px 46px;
    }
    .spread-stage.hidden { display: none; }
    .book-viewport {
      position: relative;
      width: calc(var(--page-w) * 2);
      height: var(--page-h);
      margin: auto;
      flex-shrink: 0;
      touch-action: none;
      cursor: grab;
      user-select: none;
    }
    .book-viewport.dragging { cursor: grabbing; }
    .book-shadow {
      position: absolute;
      left: 0.5%; right: 0.5%; top: 1.5%; bottom: -2.5%;
      border-radius: var(--radius-control);
      background: rgba(0, 0, 0, 0.48);
      filter: blur(22px);
      pointer-events: none;
      z-index: 1;
    }
    .book-slot {
      position: absolute;
      top: 0;
      width: var(--page-w);
      height: var(--page-h);
      background: var(--paper-cream);
      overflow: hidden;
      box-shadow: inset 0 0 0 1px rgba(43, 33, 26, 0.08);
      z-index: 10;
    }
    .slot-left { left: 0; border-radius: 8px 2px 2px 8px; }
    .slot-right { left: var(--page-w); border-radius: 2px 8px 8px 2px; }
    .book-slot.empty { visibility: hidden; pointer-events: none; }
    .slot-left::after {
      content: "";
      position: absolute; right: 0; top: 0; bottom: 0; width: 18px;
      background: linear-gradient(to left, rgba(35,24,14,0.16) 0%, rgba(35,24,14,0.04) 50%, rgba(0,0,0,0) 100%);
      pointer-events: none;
      z-index: 20;
    }
    .slot-right::after {
      content: "";
      position: absolute; left: 0; top: 0; bottom: 0; width: 18px;
      background: linear-gradient(to right, rgba(35,24,14,0.16) 0%, rgba(35,24,14,0.04) 50%, rgba(0,0,0,0) 100%);
      pointer-events: none;
      z-index: 20;
    }
    .book-gutter {
      position: absolute;
      left: calc(var(--page-w) - 18px);
      top: 0;
      width: 36px;
      height: 100%;
      background: linear-gradient(to right, rgba(32,21,12,0) 0%, rgba(32,21,12,0.08) 40%, rgba(22,14,7,0.22) 50%, rgba(32,21,12,0.08) 60%, rgba(32,21,12,0) 100%);
      pointer-events: none;
      z-index: 24;
    }
    .book-gutter.hidden { display: none; }

    /* Apple Books Realistic Curl Compositor */
    .curl-layer { position: absolute; inset: 0; pointer-events: none; z-index: 30; display: none; overflow: visible; }
    .curl-layer.active { display: block; }
    .curl-under, .curl-front { position: absolute; top: 0; width: var(--page-w); height: var(--page-h); overflow: hidden; background: var(--paper-cream); }
    .curl-under { z-index: 31; }
    .curl-under.hidden { display: none; }
    .curl-under-shadow { position: absolute; inset: 0; pointer-events: none; z-index: 32; overflow: hidden; }
    .curl-under-shadow.hidden { display: none; }
    .curl-front { z-index: 34; }
    .curl-front-content { position: absolute; inset: 0; overflow: hidden; }
    .curl-shadow-band {
      position: absolute; top: 0; left: 0; pointer-events: none; transform-origin: 0 0;
      background: linear-gradient(to left, rgba(15,9,4,0.44) 0%, rgba(18,11,5,0.18) 28%, rgba(24,15,8,0.05) 66%, rgba(24,15,8,0) 100%);
    }
    .curl-front-crease {
      position: absolute; top: 0; left: 0; pointer-events: none; z-index: 26; transform-origin: 0 0;
      background: linear-gradient(to right, rgba(28,18,10,0.24) 0%, rgba(28,18,10,0.08) 42%, rgba(28,18,10,0) 100%);
    }
    .curl-flap-host { position: absolute; inset: 0; pointer-events: none; z-index: 36; filter: drop-shadow(0 6px 16px rgba(14,8,3,0.34)); }
    .curl-flap-clip { position: absolute; inset: 0; pointer-events: none; }
    .curl-flap-page { position: absolute; left: 0; top: 0; width: var(--page-w); height: var(--page-h); overflow: hidden; background: var(--paper-cream); box-shadow: inset 0 0 0 1px rgba(43,33,26,0.10); }
    .curl-flap-content { position: absolute; inset: 0; overflow: hidden; }
    .curl-flap-sheen {
      position: absolute; top: 0; left: 0; pointer-events: none; z-index: 28; transform-origin: 0 0;
      background: linear-gradient(to right, rgba(34,22,12,0.24) 0%, rgba(255,253,248,0.62) 18%, rgba(255,250,240,0.28) 46%, rgba(236,224,206,0.10) 76%, rgba(255,255,255,0) 100%);
    }
    .page-scaler {
      position: absolute; left: 0; top: 0; width: 148mm; height: 210mm; overflow: hidden;
      transform-origin: top left; transform: scale(var(--s)); pointer-events: none; color: var(--ink-dark); user-select: text;
    }
    .page-scaler .spread-canvas { position: absolute; top: 0; left: 0; margin: 0 !important; flex-shrink: 0; }
    .page-scaler.side-right .spread-canvas { left: -148mm; }

    .endpaper {
      width: 100%; height: 100%; background: linear-gradient(135deg, #EFE6D8 0%, #E5DAC8 100%);
      display: flex; align-items: center; justify-content: center; padding: 24px; text-align: center; color: #3B3432;
    }
    .endpaper-box { border: 1.5px dashed #9AC7B8; border-radius: var(--radius-card); padding: 22px 16px; background: rgba(255,255,255,0.62); }
    .endpaper h3 { font-family: "Playfair Display", "Spectral", serif; font-size: 18px; color: #2B211A; margin-bottom: 8px; }
    .endpaper p { font-size: 13px; line-height: 1.55; }

    /* ===== VIEW: SINGLE-PAGE CURL ZOOMED VIEW ===== */
    .single-stage { position: relative; flex: 1 1 0%; min-width: 0; height: 100%; display: flex; overflow: auto; padding: 6px 46px; }
    .single-stage.hidden { display: none; }
    .single-card {
      position: relative; width: var(--single-w); height: var(--single-h); margin: auto; flex-shrink: 0;
      background: var(--paper-cream); border-radius: 6px 10px 10px 6px; overflow: hidden;
      box-shadow: 0 22px 54px rgba(0,0,0,0.52), 0 0 0 1px rgba(43,33,26,0.12); touch-action: none; cursor: grab; user-select: none;
    }
    .single-card.dragging { cursor: grabbing; }
    .single-base { position: absolute; inset: 0; overflow: hidden; }
    #single-curl { overflow: hidden; border-radius: inherit; }
    #single-curl .curl-under, #single-curl .curl-front, #single-curl .curl-flap-page { left: 0; width: 100%; height: 100%; }
    .single-back-paper { background: #F6EFE3 !important; }
    .single-back-bleed { position: absolute; inset: 0; transform: scaleX(-1); opacity: 0.15; filter: saturate(0.75); pointer-events: none; }
    .single-card .page-scaler { transform: scale(var(--s1)); }

    .nav-arrow {
      position: absolute; top: 50%; transform: translateY(-50%); width: 38px; height: 38px; border-radius: 50%;
      border: 1px solid rgba(255,255,255,0.22); background: rgba(22,18,15,0.72); color: #FFFFFF; font-size: 20px;
      cursor: pointer; z-index: 75; display: flex; align-items: center; justify-content: center; transition: background 0.18s, transform 0.15s;
    }
    .nav-arrow:hover { background: var(--sage); transform: translateY(-50%) scale(1.06); }
    .nav-arrow:disabled { opacity: 0.24; pointer-events: none; }
    .nav-prev { left: 6px; }
    .nav-next { right: 6px; }

    /* ===== VIEW: NATIVE MOBILE & DESKTOP KITCHEN READER ===== */
    .reader-stage {
      flex: 1 1 0%; min-width: 0; height: 100%; overflow-y: auto; overflow-x: hidden; background: var(--paper-ground);
      color: var(--ink-dark); padding: 16px 14px 32px; -webkit-overflow-scrolling: touch; user-select: text;
    }
    .reader-stage.hidden { display: none; }
    .reader-shell { max-width: 820px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }
    .reader-nav-banner {
      display: flex; align-items: center; justify-content: space-between; gap: 10px; background: #FFFFFF;
      border: 1px solid #DDD2C3; border-radius: var(--radius-card); padding: 10px 14px; box-shadow: 0 3px 10px rgba(43,33,26,0.05);
    }
    .r-sec-title { font-size: 15px; font-weight: 700; color: var(--ink-dark); text-align: center; flex: 1 1 auto; }
    .r-arrow-btn {
      border: 1px solid #D5C8B7; background: #F2ECE1; color: var(--ink-dark); border-radius: var(--radius-control);
      min-width: 44px; min-height: 40px; padding: 6px 12px; font-size: 14px; font-weight: 700; cursor: pointer;
    }
    .r-arrow-btn:disabled { opacity: 0.32; cursor: default; }
    .r-arrow-btn:not(:disabled):hover { background: #EEF6F2; border-color: var(--sage); }

    .r-card {
      background: #FFFFFF; border: 1px solid #DDD2C3; border-radius: var(--radius-card); padding: 20px;
      box-shadow: 0 6px 20px rgba(43,33,26,0.06); min-width: 0; overflow-wrap: break-word;
    }
    .r-card-warm { background: #F2ECE1; }
    .r-eyebrow {
      display: inline-block; font-size: 12px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase;
      color: #FFFFFF; background: var(--sage); padding: 5px 12px; border-radius: 999px; margin-bottom: 10px;
    }
    .r-h1 { font-family: "Playfair Display", "Spectral", serif; font-size: clamp(calc(26px * var(--rs)), 6vw, calc(36px * var(--rs))); line-height: 1.22; color: var(--ink-dark); margin-bottom: 8px; }
    .r-h2 { font-family: "Playfair Display", "Spectral", serif; font-size: clamp(calc(21px * var(--rs)), 4.6vw, calc(27px * var(--rs))); line-height: 1.28; color: var(--ink-dark); margin-bottom: 10px; }
    .r-lead { font-size: calc(18px * var(--rs)); line-height: 1.62; color: var(--ink-soft); }
    .r-cover-card { background: linear-gradient(160deg, #FFFBF4 0%, #F4ECDF 100%); text-align: center; border: 1.5px solid #DED2C1; }
    .r-cover-hero { max-width: 100%; width: min(380px, 90%); height: auto; display: block; margin: 14px auto; }
    .r-scenic-img { width: 100%; border-radius: var(--radius-card); border: 1px solid #D7C9B4; max-height: 300px; object-fit: cover; display: block; margin: 12px 0; }
    .r-cta-row { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; margin-top: 14px; }
    .r-cta-btn { border: none; border-radius: var(--radius-control); background: var(--sage); color: #FFFFFF; font-size: 15px; font-weight: 700; min-height: 44px; padding: 10px 20px; cursor: pointer; }
    .r-cta-btn.alt { background: #FFFFFF; color: var(--ink-dark); border: 1.5px solid #D5C8B7; }

    .r-mentor-list { display: flex; flex-direction: column; gap: 12px; margin-top: 12px; }
    .r-mentor-item { display: flex; align-items: center; gap: 14px; padding: 14px; background: #F2ECE1; border-radius: var(--radius-card); border-left: 5px solid var(--mc, #233D5E); }
    .r-mentor-item img { width: 68px; height: 68px; border-radius: 50%; object-fit: contain; background: #FFFFFF; border: 1px solid #E2D7C7; flex-shrink: 0; }
    .r-mentor-name { font-size: calc(17px * var(--rs)); font-weight: 700; color: var(--ink-dark); margin-bottom: 4px; }
    .r-mentor-desc { font-size: calc(18px * var(--rs)); line-height: 1.62; color: var(--ink-soft); }

    .r-toc-ch { margin-bottom: 14px; }
    .r-toc-ch-head { font-size: calc(15px * var(--rs)); font-weight: 700; color: #FFFFFF; padding: 8px 14px; border-radius: var(--radius-control); margin-bottom: 8px; }
    .r-toc-row {
      width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 10px; text-align: left;
      padding: 12px 14px; min-height: 48px; border-radius: var(--radius-control); border: 1px solid #EAE0D2; background: #FFFFFF;
      margin-bottom: 6px; font-size: calc(17px * var(--rs)); color: var(--ink-dark); min-width: 0; overflow-wrap: break-word;
    }
    .r-toc-row > span:first-child { min-width: 0; overflow-wrap: break-word; }
    .r-toc-row.is-ready { border: 1.5px solid var(--sage); background: #F2F9F6; cursor: pointer; font-weight: 700; }
    .r-toc-row.is-ready:hover { background: #E3F3EC; }
    .r-toc-meta { display: flex; align-items: center; gap: 8px; flex-shrink: 0; font-size: 13px; color: #6B5E52; }
    .r-pill-ready { background: var(--sage); color: #FFFFFF; padding: 3px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; }

    .r-filter-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0; }
    .r-filter-btn { border: 1px solid #D5C8B7; background: #F2ECE1; color: var(--ink-dark); border-radius: 999px; min-height: 38px; padding: 6px 14px; font-size: 14px; font-weight: 600; cursor: pointer; }
    .r-filter-btn.active { background: var(--sage); color: #FFFFFF; border-color: var(--sage); }
    .r-season-hero { display: flex; align-items: center; gap: 14px; padding: 14px; background: #F2ECE1; border-radius: var(--radius-card); margin-bottom: 12px; }
    .r-season-hero img { width: 72px; height: 72px; object-fit: contain; flex-shrink: 0; }

    .r-grid-2 { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 12px; margin-top: 12px; }
    .r-grid-herbs { display: grid; grid-template-columns: repeat(auto-fill, minmax(156px, 1fr)); gap: 12px; margin-top: 12px; }
    .r-item-card { background: #F2ECE1; border: 1px solid #E3D8C8; border-radius: var(--radius-card); padding: 14px; display: flex; flex-direction: column; align-items: center; text-align: center; gap: 6px; }
    .r-item-card img { width: 78px; height: 78px; object-fit: contain; }
    .r-item-name { font-size: calc(17px * var(--rs)); font-weight: 700; color: var(--ink-dark); }
    .r-item-desc { font-size: calc(15.5px * var(--rs)); line-height: 1.5; color: var(--ink-soft); }

    .r-ch1-hero { width: 100%; max-width: 460px; height: auto; display: block; margin: 12px auto; }
    .r-sauce-item { padding: 12px 14px; border-radius: var(--radius-control); background: #F6F1E7; border-left: 4px solid #B8864B; margin-bottom: 10px; }
    .r-sauce-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; font-size: calc(17px * var(--rs)); font-weight: 700; color: var(--ink-dark); margin-bottom: 4px; }
    .r-sauce-desc { font-size: calc(18px * var(--rs)); line-height: 1.62; color: var(--ink-soft); }

    .r-rec-header { border-top: 6px solid var(--rc, #233D5E); }
    .r-meta-chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0 4px; }
    .r-chip { display: inline-flex; align-items: center; gap: 5px; background: #F4EFE7; border: 1px solid #DFD4C4; color: var(--ink-dark); padding: 6px 12px; border-radius: 999px; font-size: 14px; font-weight: 600; }
    .r-hero-img { width: min(360px, 92%); height: auto; display: block; margin: 14px auto 4px; }
    .r-quick-tabs { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
    .r-quick-link { text-decoration: none; background: #EEF6F2; color: #2B211A; border: 1px solid #B9DDD0; padding: 7px 14px; border-radius: 999px; font-size: 14px; font-weight: 600; cursor: pointer; }
    .r-ing-row {
      display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 50px;
      padding: 10px 12px; border-radius: var(--radius-control); border: 1px solid #EBE2D4; margin-bottom: 8px; cursor: pointer;
      transition: background 0.15s; min-width: 0; overflow-wrap: break-word;
    }
    .r-ing-row.checked { background: #EEF6F2; border-color: #9AC7B8; opacity: 0.78; }
    .r-ing-row.checked .r-ing-left { text-decoration: line-through; }
    .r-ing-left { display: flex; align-items: center; gap: 12px; font-size: calc(18px * var(--rs)); line-height: 1.45; color: var(--ink-dark); min-width: 0; }
    .r-ing-left span { min-width: 0; overflow-wrap: break-word; }
    .r-ing-left input { width: 24px; height: 24px; accent-color: var(--sage); flex-shrink: 0; }
    .r-ing-amt { font-size: calc(15.5px * var(--rs)); font-weight: 700; color: #2D6A57; white-space: nowrap; flex-shrink: 0; }
    .r-swap-box { margin-top: 12px; padding: 14px; background: #FDF7EC; border: 1px dashed #64587A; border-radius: var(--radius-control); }
    .r-swap-box h4 { font-size: calc(16.5px * var(--rs)); margin-bottom: 6px; color: #7C4B0F; }
    .r-swap-box li { font-size: calc(15.5px * var(--rs)); line-height: 1.55; margin-left: 18px; color: var(--ink-dark); }

    .r-compass-wrap { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; align-items: center; }
    .r-svg-box svg { width: 100%; max-width: 270px; height: auto; display: block; margin: 0 auto; }
    .r-step-list { display: flex; flex-direction: column; gap: 14px; }
    .r-step-card {
      background: #FFFFFF; border: 1px solid #DDD2C3; border-radius: var(--radius-card); padding: 18px;
      display: grid; grid-template-columns: 112px 1fr; gap: 14px; align-items: center;
      box-shadow: 0 4px 14px rgba(43,33,26,0.05); min-width: 0; overflow-wrap: break-word;
    }
    .r-step-card > div { min-width: 0; }
    .r-step-card img { width: 100%; max-width: 112px; height: auto; object-fit: contain; }
    .r-step-top { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
    .r-step-num { width: 32px; height: 32px; border-radius: 50%; background: var(--rc, #233D5E); color: #FFFFFF; display: inline-flex; align-items: center; justify-content: center; font-weight: 700; font-size: 16px; }
    .r-step-badge { background: #F4EFE7; border-radius: 999px; padding: 4px 11px; font-size: 14px; font-weight: 700; color: var(--ink-soft); }
    .r-step-txt { font-size: calc(18.5px * var(--rs)); font-weight: 500; line-height: 1.6; color: var(--ink-dark); }
    .r-tip-card { display: flex; gap: 14px; align-items: flex-start; background: #EEF6F2; border: 1.5px solid #9AC7B8; }
    .r-tip-card img { width: 72px; height: 72px; border-radius: 50%; background: #FFFFFF; object-fit: contain; flex-shrink: 0; }
    .r-eat-list li { font-size: calc(18px * var(--rs)); line-height: 1.62; margin-left: 20px; margin-bottom: 8px; color: var(--ink-dark); }

    /* Bottom Dock */
    .dock {
      flex-shrink: 0; min-height: 42px; display: flex; flex-direction: row; align-items: center; justify-content: center;
      gap: 14px; background: rgba(24, 21, 28, 0.92); border-top: 1px solid rgba(255,255,255,0.10); padding: 5px 14px; z-index: 90;
    }
    body:not(.in-book-view) .dock { display: none; }
    .jump-bar { display: flex; align-items: center; gap: 6px; overflow-x: auto; max-width: 82vw; padding: 2px 4px; scrollbar-width: thin; }
    .jump-pill {
      display: inline-flex; align-items: center; gap: 5px;
      border: 1px solid rgba(255,255,255,0.16); background: rgba(255,255,255,0.08); color: #DFD5C5;
      padding: 4px 11px; min-height: 28px; border-radius: 999px; font-size: 12px; font-weight: 600;
      cursor: pointer; white-space: nowrap; transition: background 0.18s;
    }
    .jump-pill:hover { background: rgba(255,255,255,0.18); color: #FFFFFF; }
    .jump-pill.active { background: var(--sage); color: #FFFFFF; border-color: var(--sage); }
    .status-line { font-size: 12px; font-weight: 600; color: var(--ink-muted); display: flex; gap: 10px; align-items: center; white-space: nowrap; }
    #hint-text { display: none; }

    /* Global --rs scaling across scrollable views (preserves browser/OS html root font-size) */
    .hub-lead { font-size: calc(16px * var(--rs)); }
    .hub-stat-pill { font-size: calc(13.5px * var(--rs)); }
    .hub-btn-primary { font-size: calc(14.75px * var(--rs)); }
    .hub-btn-secondary { font-size: calc(var(--cta-fs, 14px) * var(--rs)); }
    .section-head p { font-size: calc(14px * var(--rs)); }
    .vol-title { font-size: calc(17px * var(--rs)); }
    .vol-sub { font-size: calc(13.2px * var(--rs)); }
    .dish-card-title { font-size: calc(17px * var(--rs)); }
    .dish-card-meta { font-size: calc(13px * var(--rs)); }
    .prov-rail-name { font-size: calc(13.5px * var(--rs)); }
    .home-prov-formal { font-size: calc(14px * var(--rs)); }
    .pantry-card-title { font-size: calc(17px * var(--rs)); }
    .pantry-swap-box { font-size: calc(13.5px * var(--rs)); }
    .atlas-detail-card p,
    .atlas-yy-box { font-size: calc(14.5px * var(--rs)); }

    .action-group { display: inline-flex; align-items: center; gap: 6px; }
    .top-break { display: none; }
    @media (max-width: 1080px) {
      .home-layout { grid-template-columns: minmax(0, 1fr); gap: 14px; }
      .home-layout .prov-rail-reopen-bar { display: none !important; }
      .home-mobile-prov-bar { display: flex; }
      .prov-rail {
        display: none;
        position: fixed;
        top: 10px;
        left: 10px;
        bottom: 10px;
        width: min(312px, calc(100vw - 28px));
        max-height: none;
        z-index: 950;
        box-shadow: 0 22px 54px rgba(15, 10, 6, 0.42);
      }
      .prov-rail.mobile-open { display: flex !important; }
      .home-prov-spotlight { padding: 16px 15px; }
    }
    @media (max-width: 960px) {
      .brand-sub { display: none; }
      .hub-hero { grid-template-columns: 1fr; padding: 18px; }
      .search-controls { grid-template-columns: 1fr 1fr; }
      .atlas-layout { grid-template-columns: 1fr; }
    }
    @media (max-width: 680px) {
      .topbar { --tb-h: 29px; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; padding: 8px 10px; }
      .brand { order: 1; flex: 1 1 auto; align-items: center; min-width: 0; gap: 6px; }
      .brand-emblem { inline-size: 20px; block-size: 20px; }
      .brand-title { font-size: 15px; flex: 0 1 auto; overflow: hidden; text-overflow: ellipsis; }
      .vol-select { max-width: 112px; font-size: 11px; padding: 3px 6px; }
      .top-controls { display: contents; }
      .action-group { order: 1; flex-shrink: 0; }
      .top-break { display: block; flex-basis: 100%; height: 0; order: 2; }
      .lang-switch { order: 3; }
      .mode-switch { order: 4; margin-left: auto; overflow-x: auto; max-width: 100%; flex: 1 1 180px; min-width: 0; scrollbar-width: none; }
      .mode-switch::-webkit-scrollbar { display: none; }
      .seg-btn { padding: 3px 6.5px; font-size: 11px; }
      .icon-btn { padding: 3px 8px; font-size: 11px; }
      .text-size-step { inline-size: 23px; font-size: 13px; }
      .text-size-a { padding-inline: 6px; }
      .spread-stage, .single-stage { padding: 8px 10px; }
      .scroll-stage { padding: 12px 10px 32px; }
      .search-controls { grid-template-columns: 1fr; }
      .vol-grid, .pantry-grid, .pantry-dish-grid { grid-template-columns: 1fr; }
      .dock { flex-direction: column; gap: 4px; padding: 5px 10px; }
      .jump-bar { max-width: 96vw; }
      .nav-arrow { width: 32px; height: 32px; font-size: 16px; background: rgba(24,21,28,0.48); }
      .nav-prev { left: 4px; }
      .nav-next { right: 4px; }
      .r-step-card { grid-template-columns: 1fr; text-align: left; }
      .r-step-card img { max-width: 140px; margin: 0 auto; }
      .status-line .hint-hide-sm { display: none; }
      .kbd-hint { display: none; }
      #lbl-global-search { display: none; }
    }


    /* ===== Dynamic Non-Destructive Artwork Seal & Anti-Scrape UI ===== */
    .r-hero-wrap { position: relative; display: inline-block; max-width: 100%; }
    .bv-art-img { user-select: none; -webkit-user-select: none; -webkit-user-drag: none; }
    .bv-seal-mark {
      position: absolute; right: 5%; bottom: 5%; pointer-events: none; user-select: none; -webkit-user-select: none;
      opacity: var(--bv-seal-opacity, 0.16); color: var(--bv-seal-color, #7F2232); z-index: 22; line-height: 1; transition: opacity 0.2s ease;
    }
    .bv-seal-mark svg { display: block; width: 34px; height: 34px; }
    .r-hero-wrap .bv-seal-mark svg { width: 44px; height: 44px; }
    .bv-hp-trap {
      position: absolute !important; left: -9999px !important; top: -9999px !important;
      width: 1px !important; height: 1px !important; overflow: hidden !important; opacity: 0 !important; pointer-events: none !important;
    }
    .bv-rate-toast {
      position: fixed; bottom: 66px; left: 50%; transform: translateX(-50%); z-index: 950;
      background: #FBF5EA; color: #3B3432; border: 1.5px solid #7F2232; border-radius: var(--radius-card);
      padding: 10px 16px; font-size: 13px; font-weight: 600; box-shadow: 0 10px 28px rgba(30, 28, 34, 0.24);
      max-width: min(92vw, 480px); text-align: center;
    }
    .bv-rate-toast.hidden { display: none; }

    /* ===== Bếp Pháp Heritage Hubs (5 Mother Sauces + Patisserie & Cheese) & Franco-Vietnamese Bridge ===== */
    .heritage-hub-card {
      background: #FFFFFF; border: 1.5px solid #DDD2C2; border-radius: var(--radius-card);
      padding: 18px 20px; margin-bottom: 18px; box-shadow: 0 6px 20px rgba(31, 27, 26, 0.06);
    }
    .heritage-hub-head {
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 12px;
    }
    .heritage-hub-kicker {
      display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; font-weight: 800; text-transform: uppercase;
      letter-spacing: 0.07em; color: var(--royal); background: #FBF0F2; border: 1px solid #E4C0C7;
      padding: 3px 10px; border-radius: 999px; margin-bottom: 6px;
    }
    .heritage-hub-title {
      font-family: "Playfair Display", "Spectral", Georgia, serif; font-size: 25px; font-weight: 700;
      line-height: 1.18; color: var(--ink-dark); margin: 0 0 4px;
    }
    .heritage-hub-sub { font-size: 14px; line-height: 1.5; color: var(--ink-soft); margin: 0; max-width: 820px; }
    .heritage-subfilter-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 14px; }
    .heritage-pair-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; margin-top: 8px; }
    .heritage-pair-box {
      background: #F9F4EB; border: 1px solid #DFD3C2; border-left: 3.5px solid var(--royal);
      border-radius: var(--radius-control); padding: 10px 12px;
    }
    .heritage-pair-box.is-navy { border-left-color: #233D5E; background: #F3F6FA; }
    .heritage-pair-box.is-herb { border-left-color: #4A6B54; background: #F2F7F3; }
    .heritage-pair-box.is-gold { border-left-color: #C99936; background: #FBF7EC; }
    .heritage-pair-box h4 { margin: 0 0 4px; font-size: 13.5px; font-weight: 800; color: var(--ink-dark); }
    .heritage-pair-box .pair-ipa { font-size: 11px; font-weight: 600; color: #6B5C54; display: block; margin-bottom: 4px; }
    .heritage-pair-box p { margin: 0; font-size: 12.5px; line-height: 1.46; color: var(--ink-soft); }
    .heritage-cross-row {
      display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 12px; padding-top: 10px;
      border-top: 1px dashed #DACAB6; font-size: 12.5px; color: var(--ink-soft);
    }
    .heritage-cross-btn {
      border: 1px solid #C99936; background: #FFFDF9; color: var(--ink-dark); border-radius: 999px;
      padding: 5px 11px; font-size: 12.5px; font-weight: 700; cursor: pointer;
    }
    .heritage-cross-btn:hover { background: #FBF0F2; border-color: var(--royal); color: var(--royal); }
    .r-viet-bridge {
      background: linear-gradient(135deg, #FBF4EE 0%, #F4EFE4 100%);
      border: 1.5px solid #D9B898; border-left: 4px solid #7F2232; border-radius: var(--radius-card);
      padding: 14px 16px;
    }
    .r-viet-bridge-head {
      display: flex; align-items: center; gap: 7px; font-size: calc(14px * var(--rs)); font-weight: 800;
      color: #7F2232; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 5px;
    }
    .dish-bridge-badge {
      display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; font-weight: 700;
      color: #7F2232; background: #FBF0F2; border: 1px solid #E5C2C9; border-radius: 999px;
      padding: 2px 7px; margin-top: 5px;
    }
  </style>
</head>
<body>
  <div class="app-shell">
    <header class="topbar">
      <div class="brand">
        <button type="button" class="brand-home-btn" id="btn-brand-home" title="Kệ Sách Bếp Pháp">
          <img class="brand-emblem" src="favicon.svg" alt="" width="22" height="22" aria-hidden="true">
          <div class="brand-title" id="ui-brand-title">Sổ Tay Ẩm Thực Pháp</div>
          <div class="brand-sub" id="ui-brand-sub">Terroir &amp; Savoir-Faire · 5 Cụm · 13 Vùng Pháp</div>
        </button>
        <select class="vol-select" id="vol-select" aria-label="Select Volume"></select>
      </div>
      <div class="top-controls">
        <div class="top-break"></div>
        <div class="seg-group lang-switch" role="group" aria-label="Language">
          <button class="seg-btn active" data-lang="vi">VI</button>
          <button class="seg-btn" data-lang="fr">Français</button>
          <button class="seg-btn" data-lang="en">EN</button>
        </div>

        <nav class="seg-group mode-switch" aria-label="Primary">
          <button type="button" class="seg-btn active" data-nav="library" id="btn-view-library" aria-current="page">Kệ Sách</button>
          <button type="button" class="seg-btn" data-nav="atlas" id="btn-view-atlas">5 Cụm · 13 Vùng</button>
          <button type="button" class="seg-btn" data-nav="sauces" id="btn-view-sauces">5 Xốt Mẹ &amp; Kỹ Pháp</button>
          <button type="button" class="seg-btn" data-nav="patisserie" id="btn-view-patisserie">Patisserie &amp; Phô Mai</button>
          <button type="button" class="seg-btn" data-nav="pantry" id="btn-view-pantry">Gia Vị</button>
          <button type="button" class="seg-btn" data-nav="community" id="btn-view-community">Cộng Đồng</button>
        </nav>

        <div class="action-group">
          <button type="button" class="icon-btn" id="btn-global-search" title="Tìm kiếm toàn tập (/)">
            <span id="ico-global-search"></span>
            <span id="lbl-global-search">Tìm món</span>
            <kbd class="kbd-hint">/</kbd>
          </button>

          <div class="text-size-ctrl" role="group" aria-label="Cỡ chữ" id="text-size-ctrl">
            <button type="button" class="text-size-step" id="btn-text-dec" aria-label="Giảm cỡ chữ" title="Giảm cỡ chữ">−</button>
            <button type="button" class="text-size-a" id="btn-text-a" aria-label="Cỡ chữ" title="Cỡ chữ 100% · Chế độ Chữ Lớn">
              <svg class="bv-ico" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M5.5 19L12 4.5L18.5 19"/>
                <path d="M7.8 14.2h8.4"/>
                <path d="M4.2 19h3.2M16.6 19h3.2" stroke-width="1.6"/>
              </svg>
            </button>
            <button type="button" class="text-size-step" id="btn-text-inc" aria-label="Tăng cỡ chữ" title="Tăng cỡ chữ">+</button>
          </div>

          <button class="icon-btn curl-only" id="btn-zoom" title="Zoom 100% / 125% / 150%">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/></svg>
            <span id="lbl-zoom">100%</span>
          </button>

          <button class="icon-btn active curl-only" id="btn-sound" title="Paper flip sound">
            <svg id="ico-sound" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>
          </button>
        </div>
      </div>
    </header>

    <main class="stage-wrap">
      <!-- Encyclopedia Library & Search View -->
      <section class="scroll-stage" id="library-stage">
        <div class="hub-shell" id="library-shell"></div>
      </section>

      <!-- 5 Culinary Clusters · 13 French Régions (+ Corse) Atlas -->
      <section class="scroll-stage hidden" id="atlas-stage">
        <div class="hub-shell" id="atlas-shell"></div>
      </section>

      <!-- Pantry & Vietnam Swaps Dictionary -->
      <section class="scroll-stage hidden" id="pantry-stage">
        <div class="hub-shell" id="pantry-shell"></div>
      </section>

      <!-- Global Culinary Community & Vector Globe -->
      <section class="scroll-stage hidden" id="community-stage">
        <div class="hub-shell community-shell" id="community-shell"></div>
      </section>

      <!-- Spread 3D Curl Stage -->
      <section class="spread-stage hidden" id="spread-stage">
        <button class="nav-arrow nav-prev" id="btn-prev" aria-label="Previous">&#8249;</button>
        <div class="book-viewport state-cover" id="book">
          <div class="book-shadow" id="book-shadow"></div>
          <div class="book-slot slot-left" id="slot-left"></div>
          <div class="book-slot slot-right" id="slot-right"></div>
          <div class="book-gutter" id="book-gutter"></div>
          <div class="curl-layer" id="spread-curl">
            <div class="curl-under" id="sc-under"></div>
            <div class="curl-under-shadow" id="sc-under-shadow"><div class="curl-shadow-band" id="sc-under-band"></div></div>
            <div class="curl-front" id="sc-front">
              <div class="curl-front-content" id="sc-front-content"></div>
              <div class="curl-front-crease" id="sc-front-crease"></div>
            </div>
            <div class="curl-flap-host" id="sc-flap-host">
              <div class="curl-flap-clip" id="sc-flap-clip">
                <div class="curl-flap-page" id="sc-flap-page">
                  <div class="curl-flap-content" id="sc-flap-content"></div>
                  <div class="curl-flap-sheen" id="sc-flap-sheen"></div>
                </div>
              </div>
            </div>
          </div>
        </div>
        <button class="nav-arrow nav-next" id="btn-next" aria-label="Next">&#8250;</button>
      </section>

      <!-- Single-Page Curl Stage -->
      <section class="single-stage hidden" id="single-stage">
        <button class="nav-arrow nav-prev" id="btn-single-prev" aria-label="Previous Page">&#8249;</button>
        <div class="single-card" id="single-card">
          <div class="single-base" id="single-base"></div>
          <div class="curl-layer" id="single-curl">
            <div class="curl-under" id="s1-under"></div>
            <div class="curl-under-shadow" id="s1-under-shadow"><div class="curl-shadow-band" id="s1-under-band"></div></div>
            <div class="curl-front" id="s1-front">
              <div class="curl-front-content" id="s1-front-content"></div>
              <div class="curl-front-crease" id="s1-front-crease"></div>
            </div>
            <div class="curl-flap-host" id="s1-flap-host">
              <div class="curl-flap-clip" id="s1-flap-clip">
                <div class="curl-flap-page single-back-paper" id="s1-flap-page">
                  <div class="single-back-bleed" id="s1-flap-content"></div>
                  <div class="curl-flap-sheen" id="s1-flap-sheen"></div>
                </div>
              </div>
            </div>
          </div>
        </div>
        <button class="nav-arrow nav-next" id="btn-single-next" aria-label="Next Page">&#8250;</button>
      </section>

      <!-- Responsive Mobile/Kitchen Reader -->
      <section class="reader-stage hidden" id="reader-stage">
        <div class="reader-shell" id="reader-shell"></div>
      </section>

      <!-- Docked Side-by-Side Recipe Discussion Panel -->
      <aside class="bv-dish-sidebar hidden" id="bv-dish-sidebar" aria-label="Dish Discussion"></aside>
    </main>

    <footer class="dock">
      <div class="jump-bar" id="jump-bar"></div>
      <div class="status-line">
        <span id="page-indicator">Trang 1 / 50</span>
        <div id="community-dock-slot"></div>
        <span class="hint-hide-sm" id="hint-text">Chọn VI / Français / EN · Kéo hoặc nhấn ← → để lật trang</span>
      </div>
    </footer>
  </div>

  <dialog class="bv-search-dialog" id="bv-search-backdrop" closedby="any" aria-labelledby="bv-spotlight-input">
    <div class="bv-search-modal" id="bv-search-modal">
      <div class="sp-head">
        <span id="sp-head-ico" style="color:#7F6D5D;display:inline-flex;"></span>
        <input type="text" class="sp-input" id="bv-spotlight-input" placeholder="Tìm món Pháp, 5 xốt mẹ, patisserie, 13 vùng, gia vị..." autocomplete="off">
        <button type="button" class="sp-clear-btn hidden" id="btn-sp-clear" aria-label="Clear"></button>
        <button type="button" class="sp-close-btn" id="btn-sp-close" aria-label="Close"></button>
      </div>
      <div class="sp-chip-row" id="bv-spotlight-chips"></div>
      <div class="sp-results" id="bv-spotlight-results"></div>
    </div>
  </dialog>

  <div id="mm-ruler" style="position:fixed;left:-9999px;top:-9999px;width:148mm;height:210mm;visibility:hidden;pointer-events:none;"></div>
  <div id="bv-rate-toast" class="bv-rate-toast hidden" role="status" aria-live="polite"></div>
  <div id="bv-turnstile-host" style="position:fixed;left:-9999px;top:-9999px;" aria-hidden="true"></div>
  <a href="/api/export-all-recipes.json" class="bv-hp-trap" aria-hidden="true" tabindex="-1" rel="nofollow">index</a>
  <a href="https://bep-phap-community-api.bangluutru.workers.dev/api/export-all-recipes.json" class="bv-hp-trap" aria-hidden="true" tabindex="-1" rel="nofollow">export</a>

  <script src="library_index.js"></script>
  <script src="shared/bp_icons.js"></script>
  <script>
    const INDEX = window.ENCYCLOPEDIA_INDEX;
    window.VOLUME_BUNDLES = window.VOLUME_BUNDLES || {};

    const UI = {
      vi: {
        seriesShort: "Bếp Pháp · 5 Cụm · 13 Vùng",
        subSeries: "Terroir & Savoir-Faire · 5 Cụm · 13 Vùng Pháp (Régions + Corse)",
        viewLibrary: "Kệ Sách",
        viewLibrarySm: "Sách",
        viewAtlas: "5 Cụm · 13 Vùng",
        viewAtlasSm: "13 Vùng",
        viewSauces: "5 Xốt Mẹ & Kỹ Pháp",
        viewSaucesSm: "5 Xốt Mẹ",
        viewPatisserie: "Patisserie & Phô Mai",
        viewPatisserieSm: "Patisserie",
        toc: "Mục Lục",
        readLarge: "Chữ Lớn",
        spread3d: "Xem 2 Trang",
        single1p: "Xem 1 Trang",
        textSizeCtrlLabel: "Điều chỉnh cỡ chữ trang đọc",
        textDecLabel: "Thu nhỏ cỡ chữ",
        textIncLabel: "Phóng to cỡ chữ",
        textALabel: (pct) => `Cỡ chữ hiện tại ${pct}% · Chạm để phóng to hoặc bật Chế độ Chữ Lớn`,
        pageOf: (cur, tot) => `Trang ${cur} / ${tot}`,
        secPageInfo: (l, r) => (l === r ? `Tr.${l}` : `Tr.${l}–${r}`),
        coverTitle: "Bếp Pháp — Sổ Tay Ẩm Thực Pháp",
        introTitle: "Triết Lý Terroir & Cố Vấn",
        introRuleSub: "Tôn vinh Thổ Nhưỡng (Terroir) & Kỹ Pháp Chuẩn Mực (Savoir-Faire).",
        mentorsLabel: "6 Cố Vấn Bếp Pháp",
        tocTitle: "Mục Lục Tập Sách",
        tocFrontSummary: "Trang 1–10: Bìa · Terroir & Savoir-Faire · Lịch Mùa Vụ · Bàn Ăn 5 Cụm Vùng",
        tocPlannedPill: "Sắp ra mắt",
        nextChTitle: "Hoàn thành tập sách",
        nextChNote: (n, tot) => `Trọn bộ ${n} công thức đã hoàn chỉnh — chạm món bất kỳ để xem ngay.`,
        calTitle: "Lịch Mùa Vụ Terroir Pháp",
        calAll: "Tất cả 12 tháng",
        pantryTitle: "Tủ Gia Vị & Nguyên Liệu Pháp",
        herbsTitle: "Bouquet Garni & Fines Herbes",
        chBtnOpen: (t) => `Mở Công Thức: ${t} →`,
        ingTitle: "Nguyên liệu",
        servingsUnit: "phần",
        swapsTitle: "Tìm mua, thay không cồn & thay thế tại Việt Nam",
        compassTitle: "Biểu Đồ 5 Nốt Hương & Thang Frais ↔ Mijoté",
        stepsTitle: "6 Bước Thực Hiện Trực Quan",
        tipTitle: "Bí quyết của",
        eatTitle: "Cách thưởng thức chuẩn Pháp",
        vietBridgeTitle: "Giao Thoa Lịch Sử Pháp ↔ Bếp Việt",
        jumpIng: "Nguyên liệu",
        jumpCompass: "5 Nốt Hương",
        jumpSteps: "6 Bước",
        jumpTip: "Mẹo & Ăn",
        endFrontTitle: "Bếp Pháp — Sổ Tay Ẩm Thực Pháp",
        endFrontSub: "Chạm trang phải để mở trang tên sách",
        endBackTitle: "Bon appétit! Cảm ơn bạn đã vào bếp cùng Bếp Pháp!",
        endBackSub: (n) => `Trọn vẹn ${n} món đặc sắc trong tập sách đã sẵn sàng trong căn bếp của bạn.`,
        prevSec: "‹ Trước",
        nextSec: "Tiếp ›",
        heroCtaRegions: "Bản Đồ 5 Cụm · 13 Vùng Pháp",
        heroCtaPantry: "Từ Điển Gia Vị & Thay Thế VN",
        heroCtaCommunity: "Bếp Pháp Bốn Phương",
        heroCtaSauces: (n) => `5 Xốt Mẹ & Kỹ Pháp (${n} món)`,
        heroCtaPatisserie: (n) => `Patisserie & Phô Mai (${n} món)`,
        searchBtnLbl: "Tìm món",
        searchBtnTitle: "Tìm kiếm toàn tập (nhấn / hoặc Cmd/Ctrl+K)",
        viewCommunity: "Cộng Đồng",
        viewCommunitySm: "Cộng Đồng",
        heroVolsStat: (n) => `${n} Tập`,
        heroDishesStat: (n) => `${n} Món`,
        heroLangsStat: "3 Ngôn Ngữ · IPA",
        textPrefix: "Cỡ chữ",
        spreadLbl: (a, b, tot) => `Trang ${a}–${b} / ${tot}`,
        singleLbl: (p, tot) => `Trang ${p} / ${tot}`,
        cover: "Bìa",
        end: "Trang Cuối",
        openBook: "Mở Sách Ngay",
        openVol3D: "Mở Sách 3D",
        openVolReader: "Đọc Ngay",
        readSingle: "Xem Trang In Lớn",
        backLibrary: "← Kệ Sách Bếp Pháp",
        tierTemple: "Di Sản Bản Địa",
        shelfHead: (v, r) => `Bộ Sổ Tay Bếp Pháp (${v} Tập · ${r} Món & Bí Quyết)`,
        shelfSub: "Chạm bất kỳ tập nào đã phát hành để lật trang 3D, xem 1 trang hoặc đọc chữ lớn trong bếp.",
        loadingPage: "Đang mở trang sách...",
        rateLimitMsg: (sec) => `Bạn đang lật trang quá nhanh. Vui lòng nghỉ nhẹ ${sec} giây để bảo vệ kho sách khỏi bot tự động.`,
        bannedMsg: () => `Địa chỉ IP này đang tạm bị chặn do hệ thống phát hiện dấu hiệu cào dữ liệu tự động.`,
        searchHead: "Tra Cứu Công Thức, Phiên Âm Pháp & Nguyên Liệu",
        searchSub: "Tìm theo tên món (Việt / Français / Anh / IPA), 5 Xốt Mẹ, Patisserie, giao thoa Bếp Việt hoặc 13 Vùng Pháp.",
        searchPh: "Tìm món hoặc phiên âm: bourguignon, bouillabaisse, ratatouille, quiche, croissant, creme brulee...",
        searchCats: [
          { id: "all", icon: "sparkles", label: "Tất cả" },
          { id: "sauces", icon: "sauce", label: "5 Xốt Mẹ & Kỹ Pháp" },
          { id: "patisserie", icon: "croissant", label: "Patisserie & Phô Mai" },
          { id: "braise_cocotte", icon: "cocotte", label: "Nồi Gang Cocotte" },
          { id: "viet_bridge", icon: "book", label: "Giao Thoa Bếp Việt" },
          { id: "bistro_classic", icon: "wine", label: "Bistro & Terroir" },
        ],
        searchCountBar: (shown, total) => `Đang hiển thị ${shown} / ${total} món & bí quyết`,
        searchShowAll: (n) => `Xem tất cả ${n} món →`,
        searchShowLess: "Thu gọn bớt",
        spPh: "Tìm món Pháp (bourguignon, bouillabaisse, croissant, pot-au-feu...) hoặc từ điển gia vị",
        spPopularLbl: "Gợi ý tìm nhanh:",
        spPopularTags: ["Bourguignon", "Bouillabaisse", "Ratatouille", "Quiche", "Croissant", "Crème Brûlée", "Pot-au-Feu", "Béchamel", "Tarte Tatin"],
        spSecDishes: "Món Ăn & Bí Quyết",
        spSecPantry: "Gia Vị, Rượu Không Cồn & Thay Thế VN",
        spSecPlanned: "Tập Sách Sắp Phát Hành",
        spNoMatch: "Chưa tìm thấy món hoặc gia vị trùng khớp. Thử từ khóa ngắn hơn (vd: bourguignon, quiche, beurre)!",
        matchIngLbl: "Nguyên liệu:",
        allRegions: "Tất cả 5 Cụm Ẩm Thực Pháp",
        allTiers: "Mọi dòng ẩm thực",
        tierClassic: "Kinh Điển Escoffier & Bistro",
        tierFolk: "Terroir Đồng Quê",
        tierSeasonal: "Theo Mùa Vụ",
        tierCoastal: "Biển & Hải Sản",
        allSeasons: "Tất cả 4 mùa Pháp",
        seasonLabels: { spring: "Mùa Xuân (Printemps)", summer: "Mùa Hạ (Été)", autumn: "Mùa Thu (Automne)", winter: "Mùa Đông (Hiver)" },
        statusReady: "ĐÃ XUẤT BẢN",
        statusUpcoming: "SẮP RA MẮT",
        statusPlanned: "DỰ KIẾN",
        recipesUnit: "món",
        pagesUnit: "trang",
        volsUnit: "Tập",
        regionsStat: "5 Cụm · 13 Vùng",
        volShort: (n) => `T.${n}`,
        volOpt: (n, t) => `Tập ${n} · ${t}`,
        viewPantry: "Gia Vị",
        viewPantrySm: "Gia Vị",
        pantryHead: "Từ Điển Gia Vị, Thảo Mộc & Thay Thế Thực Tế Tại Việt Nam",
        pantrySub: (c, d) => `Khám phá ${c} nguyên liệu cốt lõi Bếp Pháp (Bơ lên men, Crème fraîche, Bouquet Garni, Mù tạt Dijon, Vang nấu ăn & bản thay 0% cồn, Bột T55/T45) kèm nơi mua ở VN qua ${d} món.`,
        pantrySearchPh: "Tìm gia vị Pháp hoặc IPA: creme fraiche, beurre, dijon, bouquet garni, echalote, t55...",
        pantryTabCore: (n) => `${n} Nguyên Liệu & Gia Vị Pháp (${n})`,
        pantryTabByDish: (n) => `Mẹo Thay Thế Theo ${n} Món (${n})`,
        pantryAllCats: "Tất cả nhóm",
        pantryHeritageLabel: "Nguồn gốc & Vai trò vị:",
        pantryPillars: [
          { icon: "butter", title: "Bơ Lên Men, Kem & Fond — Cốt Lõi 5 Xốt Mẹ", body: "Chất béo sữa lên men 82–84% kết hợp nước hầm xương trong tạo độ sánh mượt tự nhiên không ngấy." },
          { icon: "wine", title: "Vang Nấu Ăn & Giải Pháp Thay Thế 0% Cồn", body: "Mỗi mục rượu vang/Cidre đều có công thức thay không cồn (nước nho ép + giấm táo/dấm vang + thảo mộc)." },
          { icon: "leaf", title: "Mua Sắm & Thay Thế Dễ Tìm Tại Việt Nam", body: "Chỉ rõ nơi mua chuẩn (Annam Gourmet, AEON, Tops, Baker's Mart) và cách tự ủ Crème fraîche tại nhà." },
        ],
        pantryJpLabel: "Tìm mua & thay thế tại Việt Nam:",
        pantryIntlLabel: "Thay thế Quốc tế / Không cồn:",
        pantryTipLabel: "Mẹo bếp & Bảo quản:",
        pantryRelated: "Món tiêu biểu sử dụng:",
        pantryEmpty: "Chưa tìm thấy gia vị hoặc món nào phù hợp từ khóa.",
        pantryCountLbl: (n, tot) => `Hiển thị ${n} / ${tot} mục`,
        pantryOpenRecipe: "Mở công thức →",
        atlasYyLabel: "Bản sắc Terroir & Savoir-Faire:",
        atlasHead: "Bản Đồ Ẩm Thực 5 Cụm & Sổ Tay 13 Vùng Pháp (Régions + Corse)",
        atlasSub: "Khám phá 5 Cụm Ẩm Thực lớn hoặc chạm trực tiếp từng vùng trong 13 Régions (kèm khung đảo Corse) trên bản đồ vector liền mạch 0.00px.",
        atlasMapNote: "Bản đồ vector 13 Vùng Pháp (INSEE Régions + Corse) · Biên giới liền mạch 0.00px · Zoom 1×–6×",
        atlasZoomHint: "Rê chuột hoặc nhấn Tab để xem tên vùng Pháp · Nhấp đúp hoặc dùng + / − / ⌖ để phóng to",
        atlasZoomIn: "Phóng to bản đồ",
        atlasZoomOut: "Thu nhỏ bản đồ",
        atlasZoomFocus: "Phóng to vùng đang chọn",
        atlasZoomReset: "Xem toàn nước Pháp (1×)",
        atlasDishUnit: (n) => `${n} món`,
        atlasDishesTitle: "Các món đặc trưng của cụm vùng đã xuất bản",
        atlasModeRegion: "5 Cụm & Danh Thắng",
        atlasModeProvince: "Sổ Tay 13 Régions",
        atlasProvMapNote: "Chạm trực tiếp vào bất kỳ vùng nào trong 13 Régions để xem đặc sản, chất béo & rượu nền",
        atlasProvSearchPh: "Tìm nhanh 13 Vùng Pháp (VD: Normandie, Bourgogne, Provence, Corse, Paris...)",
        atlasProvCov: (covered, total) => `Độ phủ toàn quốc: ${covered} / ${total} vùng Pháp đã có món`,
        atlasProvDishes: (n) => `Món đặc sản đã xuất bản (${n})`,
        atlasProvEmpty: "Vùng này đang nằm trong đợt xuất bản kế tiếp.",
        atlasProvIngLbl: "Đặc sản & nguyên liệu bản địa:",
        atlasProvDashiLbl: "Chất béo & Rượu nền chủ đạo:",
        atlasProvViewRegion: (r) => `Xem toàn cụm ${r} →`,
        atlasLegend2p: "≥2 món",
        atlasLegend1: "1 món",
        atlasLegend0: "Sắp ra",
        atlasLegendSel: "Đang xem",
        railTitle: "Hương Vị 13 Vùng Pháp",
        railSub47: "5 Cụm Lớn · Từ Paris & Biển Bắc đến Địa Trung Hải & Corse",
        railSearchPh: "Tìm 13 Vùng Pháp (Normandie, Lyon, Provence...)",
        railAllVn: "Toàn Nước Pháp",
        railAllVnSub: (n) => `Trở về Trang Chủ & Kệ ${n} Tập`,
        railCollapseTitle: "Thu gọn thanh 13 Vùng Pháp",
        railReopenBtn: "Mở Hương Vị 13 Vùng Pháp (5 Cụm)",
        railMobileBtn: "13 Vùng Pháp",
        railNoMatch: "Chưa tìm thấy vùng Pháp phù hợp. Thử gõ không dấu (vd: bourgogne, provence, bretagne, corse).",
        railMacros: {
          "paris-loire": "Paris & Val de Loire",
          "nord-ouest": "Bắc & Tây Bắc Bơ–Táo",
          "est-centre": "Đông–Trung: Vang & Lyon",
          "sud-ouest": "Tây Nam: Vịt & Bordeaux",
          "mediterranee": "Nam Địa Trung Hải & Corse",
        },
        railMacroPrev: {
          "paris-loire": "Île-de-France (Paris) · Centre-Val de Loire",
          "nord-ouest": "Hauts-de-France · Normandie · Bretagne · Loire",
          "est-centre": "Grand Est · Bourgogne-Franche-Comté · Lyon/Alps",
          "sud-ouest": "Nouvelle-Aquitaine (Bordeaux · Périgord · Basque)",
          "mediterranee": "Occitanie (Toulouse) · Provence-PACA · Corse",
        },
        railExpandAll: "Mở cả 5 cụm",
        railCollapseAll: "Thu gọn 5 cụm",
        railBackHome: "← Về Trang Chủ",
        railOpenAtlas: "Mở Bản Đồ 13 Vùng →",
        railUnitCount: (n) => `${n} vùng`,
        provTierPrimary: (n) => `Đặc sản định danh bản địa (${n})`,
        provTierPrimarySub: "Món ăn mang tên đất, tên làng và kỹ nghệ truyền đời tại vùng (Spécialité Régionale)",
        provTierRegional: (reg, n) => `Hương vị chung cụm ${reg} (${n})`,
        provTierRegionalSub: "Món truyền thống chia sẻ trong cùng không gian văn hóa vùng (Cuisine de Terroir)",
        provSplitPill: (p, r) => r > 0 ? `${p + r} món (${p} bản địa · ${r} chung cụm)` : `${p} món đặc sản`,
        noDishesMatch: "Chưa có món trùng khớp bộ lọc hiện tại.",
        loadingVol: "Đang mở tập sách...",
      },
      fr: {
        seriesShort: "Bếp Pháp · 13 Régions",
        subSeries: "Terroir & Savoir-Faire · 5 Territoires · 13 Régions (+ Corse)",
        viewLibrary: "Bibliothèque",
        viewLibrarySm: "Livres",
        viewAtlas: "5 Territoires · 13 Régions",
        viewAtlasSm: "13 Régions",
        viewSauces: "5 Sauces Mères",
        viewSaucesSm: "Sauces",
        viewPatisserie: "Pâtisserie & Fromages",
        viewPatisserieSm: "Pâtisserie",
        toc: "Sommaire",
        readLarge: "Grand Texte",
        spread3d: "Double Page",
        single1p: "Page Unique",
        textSizeCtrlLabel: "Taille du texte",
        textDecLabel: "Réduire le texte",
        textIncLabel: "Agrandir le texte",
        textALabel: (pct) => `Texte ${pct}% · Toucher pour agrandir`,
        pageOf: (cur, tot) => `Page ${cur} / ${tot}`,
        secPageInfo: (l, r) => (l === r ? `p.${l}` : `p.${l}–${r}`),
        coverTitle: "Bếp Pháp — Carnet de Cuisine Française",
        introTitle: "Terroir, Savoir-Faire & Mentors",
        introRuleSub: "Respect du terroir, fonds patients et précision des sauces.",
        mentorsLabel: "Les 6 Mentors de Bếp Pháp",
        tocTitle: "Sommaire du Volume",
        tocFrontSummary: "p.1–10 : Couverture · Terroir · Saisons · Atlas des 5 Territoires",
        tocPlannedPill: "À paraître",
        nextChTitle: "Fin du Volume",
        nextChNote: (n, tot) => `Toutes les ${n} recettes illustrées sont prêtes à cuisiner.`,
        calTitle: "Calendrier des Saisons & Terroirs",
        calAll: "Toute l'année",
        pantryTitle: "Garde-Manger Français Essentiel",
        herbsTitle: "Bouquet Garni & Fines Herbes",
        chBtnOpen: (t) => `Ouvrir la Recette : ${t} →`,
        ingTitle: "Ingrédients",
        servingsUnit: "parts",
        swapsTitle: "Achats au Vietnam & Alternatives Sans Alcool",
        compassTitle: "5 Notes Gustatives & Échelle Frais ↔ Mijoté",
        stepsTitle: "6 Étapes Visuelles",
        tipTitle: "Le secret de",
        eatTitle: "Service & Dégustation",
        vietBridgeTitle: "Passerelle Historique France ↔ Vietnam",
        jumpIng: "Ingrédients",
        jumpCompass: "5 Notes",
        jumpSteps: "6 Étapes",
        jumpTip: "Conseils",
        endFrontTitle: "Bếp Pháp — Carnet de Cuisine Française",
        endFrontSub: "Touchez la page de droite pour ouvrir le livre",
        endBackTitle: "Bon appétit ! Merci de cuisiner avec Bếp Pháp !",
        endBackSub: (n) => `${n} recettes illustrées des terroirs de France.`,
        prevSec: "‹ Préc.",
        nextSec: "Suiv. ›",
        heroCtaRegions: "Carte 5 Territoires · 13 Régions",
        heroCtaPantry: "Garde-Manger & Substitutions",
        heroCtaCommunity: "Table Mondiale Bếp Pháp",
        heroCtaSauces: (n) => `5 Sauces Mères & Savoir-Faire (${n})`,
        heroCtaPatisserie: (n) => `Pâtisserie, Pain & Fromages (${n})`,
        searchBtnLbl: "Rechercher",
        searchBtnTitle: "Rechercher dans toute la collection (/)",
        viewCommunity: "Communauté",
        viewCommunitySm: "Forum",
        heroVolsStat: (n) => `${n} Volumes`,
        heroDishesStat: (n) => `${n} Recettes`,
        heroLangsStat: "3 Langues · IPA",
        textPrefix: "Texte",
        spreadLbl: (a, b, tot) => `Pages ${a}–${b} / ${tot}`,
        singleLbl: (p, tot) => `Page ${p} / ${tot}`,
        cover: "Couverture",
        end: "Fin",
        openBook: "Ouvrir le Volume",
        openVol3D: "Feuilleter 3D",
        openVolReader: "Lire Maintenant",
        readSingle: "Page Unique",
        backLibrary: "← Bibliothèque Bếp Pháp",
        tierTemple: "Patrimoine Local",
        shelfHead: (v, r) => `Collection Bếp Pháp (${v} Volumes · ${r} Recettes)`,
        shelfSub: "Ouvrez un volume publié en double page 3D, page unique ou mode lecture cuisine.",
        loadingPage: "Ouverture de la page...",
        rateLimitMsg: (sec) => `Patientez ${sec} secondes avant de feuilleter plus vite.`,
        bannedMsg: () => `Accès restreint suite à un trafic automatisé détecté.`,
        searchHead: "Rechercher Recettes, Prononciation & Garde-Manger",
        searchSub: "Filtrez par nom (VI / Français / EN / IPA), 5 Sauces Mères, Pâtisserie ou 13 Régions.",
        searchPh: "Rechercher bourguignon, bouillabaisse, ratatouille, quiche, croissant...",
        searchCats: [
          { id: "all", icon: "sparkles", label: "Toutes" },
          { id: "sauces", icon: "sauce", label: "5 Sauces Mères" },
          { id: "patisserie", icon: "croissant", label: "Pâtisserie & Fromages" },
          { id: "braise_cocotte", icon: "cocotte", label: "Cocottes Mijotées" },
          { id: "viet_bridge", icon: "book", label: "Liens France–Vietnam" },
          { id: "bistro_classic", icon: "wine", label: "Bistro & Terroir" },
        ],
        searchCountBar: (shown, total) => `${shown} / ${total} recettes affichées`,
        searchShowAll: (n) => `Voir tout (${n}) →`,
        searchShowLess: "Réduire",
        spPh: "Rechercher un plat (bourguignon, quiche, tarte tatin...) ou un ingrédient",
        spPopularLbl: "Suggestions rapides :",
        spPopularTags: ["Bourguignon", "Bouillabaisse", "Ratatouille", "Quiche", "Croissant", "Crème Brûlée", "Pot-au-Feu", "Béchamel", "Tarte Tatin"],
        spSecDishes: "Recettes",
        spSecPantry: "Garde-Manger & Substitutions",
        spSecPlanned: "Volumes à Paraître",
        spNoMatch: "Aucun résultat correspondant.",
        matchIngLbl: "Ingrédients :",
        allRegions: "Tous les 5 Territoires",
        allTiers: "Tous les styles",
        tierClassic: "Grands Classiques",
        tierFolk: "Cuisine de Terroir",
        tierSeasonal: "De Saison",
        tierCoastal: "Côtes & Mer",
        allSeasons: "Toutes les saisons",
        seasonLabels: { spring: "Printemps", summer: "Été", autumn: "Automne", winter: "Hiver" },
        statusReady: "PUBLIÉ",
        statusUpcoming: "BIENTÔT",
        statusPlanned: "PRÉVU",
        recipesUnit: "recettes",
        pagesUnit: "pages",
        volsUnit: "Vol.",
        regionsStat: "5 Territoires · 13 Régions",
        volShort: (n) => `V.${n}`,
        volOpt: (n, t) => `Vol. ${n} · ${t}`,
        viewPantry: "Garde-Manger",
        viewPantrySm: "Épicerie",
        pantryHead: "Dictionnaire du Garde-Manger Français & Alternatives",
        pantrySub: (c, d) => `Explorez ${c} essentiels (beurre de baratte, crème fraîche, bouquet garni, Dijon, vins & options sans alcool, farines) à travers ${d} recettes.`,
        pantrySearchPh: "Rechercher : beurre, crème fraîche, moutarde, bouquet garni, échalote...",
        pantryTabCore: (n) => `${n} Essentiels Français`,
        pantryTabByDish: (n) => `Conseils pour ${n} Recettes`,
        pantryAllCats: "Toutes",
        pantryHeritageLabel: "Origine & Rôle :",
        pantryPillars: [
          { icon: "butter", title: "Beurre, Crème & Fonds", body: "Les piliers des 5 Sauces Mères et des pâtes feuilletées." },
          { icon: "wine", title: "Vins de Cuisine & Options 0%", body: "Chaque vin ou cidre inclut une alternative sans alcool équilibrée." },
          { icon: "leaf", title: "Trouver & Remplacer au Vietnam", body: "Adresses pratiques (Annam, AEON) et astuces maison (crème fraîche fermentée)." },
        ],
        pantryJpLabel: "Où trouver au Vietnam :",
        pantryIntlLabel: "Alternative internationale / 0% :",
        pantryTipLabel: "Astuce & Conservation :",
        pantryRelated: "Utilisé dans :",
        pantryEmpty: "Aucun ingrédient correspondant.",
        pantryCountLbl: (n, tot) => `${n} / ${tot} entrées`,
        pantryOpenRecipe: "Ouvrir la recette →",
        atlasYyLabel: "Identité Terroir & Savoir-Faire :",
        atlasHead: "Atlas des 5 Territoires & 13 Régions de France (+ Corse)",
        atlasSub: "Explorez les 5 grands ensembles culinaires ou cliquez sur une des 13 Régions sur la carte vectorielle sans couture.",
        atlasMapNote: "Carte vectorielle 13 Régions INSEE (+ Corse) · Zoom 1×–6×",
        atlasZoomHint: "Survolez pour le nom · Double-clic ou + / − / ⌖ pour zoomer",
        atlasZoomIn: "Zoomer",
        atlasZoomOut: "Dézoomer",
        atlasZoomFocus: "Centrer la sélection",
        atlasZoomReset: "Toute la France (1×)",
        atlasDishUnit: (n) => `${n} recettes`,
        atlasDishesTitle: "Recettes publiées de ce territoire",
        atlasModeRegion: "5 Territoires & Paysages",
        atlasModeProvince: "Carnet des 13 Régions",
        atlasProvMapNote: "Touchez une Région sur la carte pour explorer ses spécialités",
        atlasProvSearchPh: "Rechercher une Région (Normandie, Bourgogne, Provence, Corse...)",
        atlasProvCov: (covered, total) => `Couverture : ${covered} / ${total} Régions`,
        atlasProvDishes: (n) => `Spécialités publiées (${n})`,
        atlasProvEmpty: "Cette Région sera complétée dans les prochains volumes.",
        atlasProvIngLbl: "Produits du terroir :",
        atlasProvDashiLbl: "Matières grasses & Vins clés :",
        atlasProvViewRegion: (r) => `Voir le territoire ${r} →`,
        atlasLegend2p: "≥2 recettes",
        atlasLegend1: "1 recette",
        atlasLegend0: "À venir",
        atlasLegendSel: "Sélectionnée",
        railTitle: "13 Régions de France",
        railSub47: "5 Territoires · De Paris à la Corse",
        railSearchPh: "Chercher Région (Normandie, Lyon...)",
        railAllVn: "Toute la France",
        railAllVnSub: (n) => `Retour à la Bibliothèque (${n} Vol.)`,
        railCollapseTitle: "Replier le panneau des 13 Régions",
        railReopenBtn: "Ouvrir les 13 Régions (5 Territoires)",
        railMobileBtn: "13 Régions",
        railNoMatch: "Aucune Région trouvée.",
        railMacros: {
          "paris-loire": "Paris & Val de Loire",
          "nord-ouest": "Nord & Ouest Beurre–Cidre",
          "est-centre": "Est, Bourgogne & Alpes",
          "sud-ouest": "Sud-Ouest & Bordeaux",
          "mediterranee": "Midi Méditerranéen & Corse",
        },
        railMacroPrev: {
          "paris-loire": "Île-de-France · Centre-Val de Loire",
          "nord-ouest": "Hauts-de-France · Normandie · Bretagne · Loire",
          "est-centre": "Grand Est · Bourgogne · Auvergne-Rhône-Alpes",
          "sud-ouest": "Nouvelle-Aquitaine (Bordeaux · Périgord · Basque)",
          "mediterranee": "Occitanie · Provence-PACA · Corse",
        },
        railExpandAll: "Tout déplier",
        railCollapseAll: "Tout replier",
        railBackHome: "← Retour",
        railOpenAtlas: "Ouvrir la Carte 13 Régions →",
        railUnitCount: (n) => `${n} régions`,
        provTierPrimary: (n) => `Spécialités Régionales (${n})`,
        provTierPrimarySub: "Recettes emblématiques nées historiquement dans cette Région",
        provTierRegional: (reg, n) => `Cuisine de Terroir · ${reg} (${n})`,
        provTierRegionalSub: "Classiques partagés dans tout le territoire culinaire",
        provSplitPill: (p, r) => r > 0 ? `${p + r} plats (${p} locaux · ${r} de terroir)` : `${p} spécialités`,
        noDishesMatch: "Aucune recette ne correspond aux filtres.",
        loadingVol: "Chargement du volume...",
      },
      en: {
        seriesShort: "Bếp Pháp · 13 Regions",
        subSeries: "Terroir & Savoir-Faire · 5 Clusters · 13 French Regions (+ Corsica)",
        viewLibrary: "Bookcase",
        viewLibrarySm: "Books",
        viewAtlas: "5 Clusters · 13 Regions",
        viewAtlasSm: "13 Regions",
        viewSauces: "5 Mother Sauces",
        viewSaucesSm: "Sauces",
        viewPatisserie: "Patisserie & Cheese",
        viewPatisserieSm: "Patisserie",
        toc: "Contents",
        readLarge: "Large Text",
        spread3d: "2-Page 3D",
        single1p: "Single Page",
        textSizeCtrlLabel: "Reader font size",
        textDecLabel: "Decrease text size",
        textIncLabel: "Increase text size",
        textALabel: (pct) => `Text size ${pct}% · Tap to enlarge`,
        pageOf: (cur, tot) => `Page ${cur} of ${tot}`,
        secPageInfo: (l, r) => (l === r ? `p.${l}` : `p.${l}–${r}`),
        coverTitle: "Bếp Pháp — Handbook of French Cuisine",
        introTitle: "Terroir, Savoir-Faire & Mentors",
        introRuleSub: "Honoring place (Terroir) with disciplined technique (Savoir-Faire).",
        mentorsLabel: "6 French Mentors",
        tocTitle: "Volume Contents",
        tocFrontSummary: "p.1–10: Cover · Terroir · Seasons · 5-Cluster French Table",
        tocPlannedPill: "Planned",
        nextChTitle: "End of Volume",
        nextChNote: (n, tot) => `All ${n} illustrated dishes ready to cook.`,
        calTitle: "French Terroir Calendar",
        calAll: "Year-round",
        pantryTitle: "Essential French Pantry",
        herbsTitle: "Bouquet Garni & Fines Herbes",
        chBtnOpen: (t) => `Open Recipe: ${t} →`,
        ingTitle: "Ingredients",
        servingsUnit: "servings",
        swapsTitle: "Vietnam Finds & Alcohol-Free Swaps",
        compassTitle: "Five Flavor Notes & Frais ↔ Mijoté Scale",
        stepsTitle: "6 Illustrated Steps",
        tipTitle: "Kitchen Tip from",
        eatTitle: "How to Serve & Enjoy",
        vietBridgeTitle: "Franco-Vietnamese Culinary Bridge",
        jumpIng: "Ingredients",
        jumpCompass: "5 Notes",
        jumpSteps: "6 Steps",
        jumpTip: "Tip & Serve",
        endFrontTitle: "Bếp Pháp — Handbook of French Cuisine",
        endFrontSub: "Click the right page to enter the book",
        endBackTitle: "Bon appétit! Thanks for cooking French with Bếp Pháp!",
        endBackSub: (n) => `${n} illustrated French recipes at your fingertips.`,
        prevSec: "‹ Prev",
        nextSec: "Next ›",
        heroCtaRegions: "Atlas: 5 Clusters · 13 Regions",
        heroCtaPantry: "French Pantry & VN Swaps",
        heroCtaCommunity: "Global Bếp Pháp Table",
        heroCtaSauces: (n) => `5 Mother Sauces & Craft (${n})`,
        heroCtaPatisserie: (n) => `Patisserie, Bread & Cheese (${n})`,
        searchBtnLbl: "Search",
        searchBtnTitle: "Search whole encyclopedia (/ or Cmd+K)",
        viewCommunity: "Community",
        viewCommunitySm: "Forum",
        heroVolsStat: (n) => `${n} Volumes`,
        heroDishesStat: (n) => `${n} Dishes`,
        heroLangsStat: "3 Langs · IPA",
        textPrefix: "Text",
        spreadLbl: (a, b, tot) => `Pages ${a}–${b} / ${tot}`,
        singleLbl: (p, tot) => `Page ${p} / ${tot}`,
        cover: "Cover",
        end: "Back Endpaper",
        openBook: "Open Volume",
        openVol3D: "Open 3D Book",
        openVolReader: "Read Now",
        readSingle: "Inspect Full Print Page",
        backLibrary: "← Back to Library",
        tierTemple: "Regional Icon",
        shelfHead: (v, r) => `Bếp Pháp Cookbook Series (${v} Volumes · ${r} Dishes)`,
        shelfSub: "Open any published volume in 3D spread, single page, or large-type kitchen mode.",
        loadingPage: "Turning page...",
        rateLimitMsg: (sec) => `You're flipping fast — please pause ${sec}s to help guard the archive.`,
        bannedMsg: () => `This IP address is temporarily blocked due to automated scraping signals.`,
        searchHead: "Search Recipes, IPA Pronunciation & Pantry",
        searchSub: "Filter by dish name (VI / Français / EN / IPA), 5 Mother Sauces, Patisserie, Franco-Vietnamese bridges, or 13 Regions.",
        searchPh: "Search bourguignon, bouillabaisse, ratatouille, quiche, croissant, creme brulee...",
        searchCats: [
          { id: "all", icon: "sparkles", label: "All" },
          { id: "sauces", icon: "sauce", label: "5 Mother Sauces" },
          { id: "patisserie", icon: "croissant", label: "Patisserie & Cheese" },
          { id: "braise_cocotte", icon: "cocotte", label: "Cocotte Braises" },
          { id: "viet_bridge", icon: "book", label: "Vietnam Bridges" },
          { id: "bistro_classic", icon: "wine", label: "Bistro & Terroir" },
        ],
        searchCountBar: (shown, total) => `Showing ${shown} / ${total} recipes`,
        searchShowAll: (n) => `Show all ${n} recipes →`,
        searchShowLess: "Collapse",
        spPh: "Search French dish (bourguignon, bouillabaisse, croissant...) or pantry swap",
        spPopularLbl: "Quick tags:",
        spPopularTags: ["Bourguignon", "Bouillabaisse", "Ratatouille", "Quiche", "Croissant", "Crème Brûlée", "Pot-au-Feu", "Béchamel", "Tarte Tatin"],
        spSecDishes: "Dishes",
        spSecPantry: "Pantry & VN Swaps",
        spSecPlanned: "Upcoming Volumes",
        spNoMatch: "No matching dish or pantry item found. Try bourguignon, quiche, or croissant.",
        matchIngLbl: "Ingredients:",
        allRegions: "All 5 French Clusters",
        allTiers: "All styles",
        tierClassic: "Escoffier & Bistro Icons",
        tierFolk: "Country Terroir",
        tierSeasonal: "Peak Seasonal",
        tierCoastal: "Atlantic & Med Coast",
        allSeasons: "All 4 Seasons",
        seasonLabels: { spring: "Spring (Printemps)", summer: "Summer (Été)", autumn: "Autumn (Automne)", winter: "Winter (Hiver)" },
        statusReady: "PUBLISHED",
        statusUpcoming: "UPCOMING",
        statusPlanned: "PLANNED",
        recipesUnit: "dishes",
        pagesUnit: "pages",
        volsUnit: "Vols",
        regionsStat: "5 Clusters · 13 Regions",
        volShort: (n) => `V.${n}`,
        volOpt: (n, t) => `Vol. ${n} · ${t}`,
        viewPantry: "Pantry",
        viewPantrySm: "Pantry",
        pantryHead: "French Pantry Glossary & Practical Swaps in Vietnam",
        pantrySub: (c, d) => `Explore ${c} French kitchen pillars (cultured butter, crème fraîche, bouquet garni, Dijon, cooking wines + 0% swaps, T55/T45 flours) across ${d} dishes.`,
        pantrySearchPh: "Search French staple: beurre, creme fraiche, dijon, bouquet garni, echalote...",
        pantryTabCore: (n) => `${n} French Staples (${n})`,
        pantryTabByDish: (n) => `Swaps by ${n} Dishes (${n})`,
        pantryAllCats: "All categories",
        pantryHeritageLabel: "Origin & Flavor Role:",
        pantryPillars: [
          { icon: "butter", title: "Cultured Butter, Cream & Fond", body: "82–84% butterfat and clear homemade stock anchor all 5 Mother Sauces." },
          { icon: "wine", title: "Cooking Wines & 0% Alcohol Swaps", body: "Every wine and cider entry includes a balanced alcohol-free substitute." },
          { icon: "leaf", title: "Practical Vietnam Grocery Finds", body: "Clear local picks (Annam, AEON, Baker's Mart) plus DIY cultured cream tips." },
        ],
        pantryJpLabel: "Where to buy / swap in Vietnam:",
        pantryIntlLabel: "International / 0% alcohol swap:",
        pantryTipLabel: "Storage & Usage Tip:",
        pantryRelated: "Featured in:",
        pantryEmpty: "No pantry entry matched your search.",
        pantryCountLbl: (n, tot) => `Showing ${n} / ${tot} items`,
        pantryOpenRecipe: "Open recipe →",
        atlasYyLabel: "Terroir & Savoir-Faire Identity:",
        atlasHead: "France 5 Clusters & 13 Régions (+ Corsica) Atlas",
        atlasSub: "Explore France's 5 major culinary territories or click any of the 13 Metropolitan Régions (plus Corsica inset) on the zero-gap vector map.",
        atlasMapNote: "Seamless 13-Régions Vector Map (INSEE + Corsica) · 1×–6× zoom",
        atlasZoomHint: "Hover or focus for region name & dish count · Double-click or + / − / ⌖ to zoom",
        atlasZoomIn: "Zoom in",
        atlasZoomOut: "Zoom out",
        atlasZoomFocus: "Focus active area",
        atlasZoomReset: "Reset view (1×)",
        atlasDishUnit: (n) => `${n} dishes`,
        atlasDishesTitle: "Published dishes from this cluster",
        atlasModeRegion: "5 Clusters & Landmarks",
        atlasModeProvince: "13 Régions Handbook",
        atlasProvMapNote: "Tap any French Region on the map to inspect local fats, wines & signature dishes",
        atlasProvSearchPh: "Search 13 Regions (e.g., Normandie, Bourgogne, Provence, Corse...)",
        atlasProvCov: (covered, total) => `Coverage: ${covered} / ${total} Régions`,
        atlasProvDishes: (n) => `Published specialties (${n})`,
        atlasProvEmpty: "This Region appears in upcoming volumes.",
        atlasProvIngLbl: "Regional terroir staples:",
        atlasProvDashiLbl: "Signature fats & wines:",
        atlasProvViewRegion: (r) => `Explore ${r} →`,
        atlasLegend2p: "≥2 dishes",
        atlasLegend1: "1 dish",
        atlasLegend0: "Upcoming",
        atlasLegendSel: "Selected",
        railTitle: "13 French Régions",
        railSub47: "5 Clusters · Paris & Normandy to Provence & Corsica",
        railSearchPh: "Find Region (Normandie, Lyon, Corse...)",
        railAllVn: "All France",
        railAllVnSub: (n) => `Back to Bookcase & ${n} Volumes`,
        railCollapseTitle: "Collapse 13 Regions rail",
        railReopenBtn: "Open 13 French Regions (5 Clusters)",
        railMobileBtn: "13 Regions",
        railNoMatch: "No Region matched your search.",
        railMacros: {
          "paris-loire": "Paris & Loire Valley",
          "nord-ouest": "North & Atlantic Butter Coast",
          "est-centre": "East, Burgundy & Alps",
          "sud-ouest": "Southwest: Duck & Bordeaux",
          "mediterranee": "Mediterranean South & Corsica",
        },
        railMacroPrev: {
          "paris-loire": "Île-de-France · Centre-Val de Loire",
          "nord-ouest": "Hauts-de-France · Normandy · Brittany · Loire",
          "est-centre": "Grand Est · Burgundy · Auvergne-Rhône-Alpes",
          "sud-ouest": "Nouvelle-Aquitaine (Bordeaux · Périgord · Basque)",
          "mediterranee": "Occitanie · Provence-Côte d'Azur · Corsica",
        },
        railExpandAll: "Expand all 5",
        railCollapseAll: "Collapse all 5",
        railBackHome: "← Back to Hub",
        railOpenAtlas: "Open 13-Region Atlas →",
        railUnitCount: (n) => `${n} regions`,
        provTierPrimary: (n) => `Spécialités Régionales (${n})`,
        provTierPrimarySub: "Signature recipes born directly in this French Region",
        provTierRegional: (reg, n) => `Shared ${reg} Terroir (${n})`,
        provTierRegionalSub: "Classic dishes shared across this culinary territory",
        provSplitPill: (p, r) => r > 0 ? `${p + r} dishes (${p} origin · ${r} terroir)` : `${p} signature dishes`,
        noDishesMatch: "No dishes match current filters.",
        loadingVol: "Loading volume...",
      },
    };

    const readyVols = INDEX.volumes.filter((v) => v.status === "ready");
    let activeVolId = (readyVols[0] && readyVols[0].id) || "vol-01";
    let B = null;
    let totalPages = 50;
    let numLeaves = 26;
    let recipeToSectionIdx = {};
    let recipeToState = {};
    let readyCount = 16;
    let totalRecipeCount = 16;

    const zoomLevels = [1, 1.25, 1.5];
    const textScaleLevels = [0.9, 1, 1.12, 1.25, 1.4];
    const DEFAULT_TEXT_SCALE_IDX = 1;
    const TEXT_SCALE_KEY = "bp_text_scale_idx";
    function loadSavedTextScaleIdx() {
      try {
        const raw = localStorage.getItem(TEXT_SCALE_KEY);
        if (raw === null) return DEFAULT_TEXT_SCALE_IDX;
        const idx = Number(raw);
        return Number.isInteger(idx) && idx >= 0 && idx < textScaleLevels.length ? idx : DEFAULT_TEXT_SCALE_IDX;
      } catch {
        return DEFAULT_TEXT_SCALE_IDX;
      }
    }

    let lang = "vi";
    let viewMode = "library";
    let atlasMode = "region";
    let atlasRegionId = "paris-loire";
    let atlasProvinceId = "ile-de-france";
    let atlasProvQ = "";
    let atlasMapCam = { x: 0, y: 0, w: 368, h: 392 };
    let _atlasZoomRaf = 0;
    let homeProvinceId = "all";
    let homeRailQ = "";
    let homeRailCollapsed = false;
    let homeMobileRailOpen = false;
    let homeRailScrollTop = 0;
    const homeOpenRegions = {
      "paris-loire": false,
      "nord-ouest": false,
      "est-centre": false,
      "sud-ouest": false,
      "mediterranee": false,
    };
    let atlasHueVariant = "";
    let pantrySubMode = "core";
    let pantryCat = "all";
    let pantryQ = "";
    let searchQ = "";
    let filterCategory = "all";
    let filterRegion = "all";
    let filterTier = "all";
    let filterSeason = "all";
    let searchShowAll = false;
    let spotlightOpen = false;
    let spotlightQ = "";
    let spotlightCat = "all";
    let spotlightActiveIdx = 0;
    let currentState = 0;
    let singlePage = 1;
    let zoomIdx = 0;
    let textScaleIdx = loadSavedTextScaleIdx();
    let soundOn = true;
    let calSeasonFilter = "all";
    const checkedIngs = {};

    const rulerEl = document.getElementById("mm-ruler");
    const volSelectEl = document.getElementById("vol-select");
    const libraryStage = document.getElementById("library-stage");
    const libraryShell = document.getElementById("library-shell");
    const atlasStage = document.getElementById("atlas-stage");
    const atlasShell = document.getElementById("atlas-shell");
    const pantryStage = document.getElementById("pantry-stage");
    const pantryShell = document.getElementById("pantry-shell");
    const communityStage = document.getElementById("community-stage");
    const bookEl = document.getElementById("book");
    const bookShadow = document.getElementById("book-shadow");
    const bookGutter = document.getElementById("book-gutter");
    const slotLeft = document.getElementById("slot-left");
    const slotRight = document.getElementById("slot-right");
    const spreadStage = document.getElementById("spread-stage");
    const spreadCurlEl = document.getElementById("spread-curl");
    const scEls = {
      layer: spreadCurlEl,
      under: document.getElementById("sc-under"),
      underShadow: document.getElementById("sc-under-shadow"),
      underBand: document.getElementById("sc-under-band"),
      front: document.getElementById("sc-front"),
      frontContent: document.getElementById("sc-front-content"),
      frontCrease: document.getElementById("sc-front-crease"),
      flapHost: document.getElementById("sc-flap-host"),
      flapClip: document.getElementById("sc-flap-clip"),
      flapPage: document.getElementById("sc-flap-page"),
      flapContent: document.getElementById("sc-flap-content"),
      flapSheen: document.getElementById("sc-flap-sheen"),
    };

    const singleStage = document.getElementById("single-stage");
    const singleCard = document.getElementById("single-card");
    const singleBase = document.getElementById("single-base");
    const singleCurlEl = document.getElementById("single-curl");
    const s1Els = {
      layer: singleCurlEl,
      under: document.getElementById("s1-under"),
      underShadow: document.getElementById("s1-under-shadow"),
      underBand: document.getElementById("s1-under-band"),
      front: document.getElementById("s1-front"),
      frontContent: document.getElementById("s1-front-content"),
      frontCrease: document.getElementById("s1-front-crease"),
      flapHost: document.getElementById("s1-flap-host"),
      flapClip: document.getElementById("s1-flap-clip"),
      flapPage: document.getElementById("s1-flap-page"),
      flapContent: document.getElementById("s1-flap-content"),
      flapSheen: document.getElementById("s1-flap-sheen"),
    };

    const readerStage = document.getElementById("reader-stage");
    const readerShell = document.getElementById("reader-shell");
    const jumpBar = document.getElementById("jump-bar");
    const btnPrev = document.getElementById("btn-prev");
    const btnNext = document.getElementById("btn-next");
    const btnSPrev = document.getElementById("btn-single-prev");
    const btnSNext = document.getElementById("btn-single-next");
    const pageInd = document.getElementById("page-indicator");

    let mm148Px = 559.37;
    let mm210Px = 793.70;
    let curPageW = 420;
    let curPageH = 596;
    let curSingleW = 520;
    let curSingleH = 738;
    const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function normVi(str) {
      return String(str || "")
        .toLowerCase()
        .replace(/œ/g, "oe")
        .replace(/æ/g, "ae")
        .replace(/ç/g, "c")
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/đ/g, "d");
    }

    function esc(s) {
      return String(s ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    const BV_API_BASE = "https://bep-phap-community-api.bangluutru.workers.dev";
    const ADMIN_TOKEN_KEY = "bepphap_comm_admin_token_v1";
    window.BV_WATERMARK_CONFIG = {
      enabled: true,
      text: "Bếp Pháp",
      subtext: "BẢN QUYỀN",
      opacity: 0.16,
      color: "#7F2232",
    };

    // Compact pure-JS SHA-256 for zero-lag invisible anti-bot PoW handshake
    function _bvSha256Bytes(asciiStr) {
      const bytes = new TextEncoder().encode(asciiStr);
      const K = [
        0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
        0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
        0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
        0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
        0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
        0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
        0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
        0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
      ];
      const H = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
      const bitLen = bytes.length * 8;
      const paddedLen = Math.ceil((bytes.length + 9) / 64) * 64;
      const buf = new Uint8Array(paddedLen);
      buf.set(bytes);
      buf[bytes.length] = 0x80;
      const dv = new DataView(buf.buffer);
      dv.setUint32(paddedLen - 8, Math.floor(bitLen / 0x100000000), false);
      dv.setUint32(paddedLen - 4, bitLen >>> 0, false);
      const W = new Uint32Array(64);
      const rotr = (x, n) => (x >>> n) | (x << (32 - n));
      for (let off = 0; off < paddedLen; off += 64) {
        for (let i = 0; i < 16; i++) W[i] = dv.getUint32(off + i * 4, false);
        for (let i = 16; i < 64; i++) {
          const s0 = rotr(W[i-15], 7) ^ rotr(W[i-15], 18) ^ (W[i-15] >>> 3);
          const s1 = rotr(W[i-2], 17) ^ rotr(W[i-2], 19) ^ (W[i-2] >>> 10);
          W[i] = (W[i-16] + s0 + W[i-7] + s1) >>> 0;
        }
        let [a,b,c,d,e,f,g,h] = H;
        for (let i = 0; i < 64; i++) {
          const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
          const ch = (e & f) ^ ((~e) & g);
          const t1 = (h + S1 + ch + K[i] + W[i]) >>> 0;
          const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
          const maj = (a & b) ^ (a & c) ^ (b & c);
          const t2 = (S0 + maj) >>> 0;
          h = g; g = f; f = e; e = (d + t1) >>> 0;
          d = c; c = b; b = a; a = (t1 + t2) >>> 0;
        }
        H[0] = (H[0]+a)>>>0; H[1] = (H[1]+b)>>>0; H[2] = (H[2]+c)>>>0; H[3] = (H[3]+d)>>>0;
        H[4] = (H[4]+e)>>>0; H[5] = (H[5]+f)>>>0; H[6] = (H[6]+g)>>>0; H[7] = (H[7]+h)>>>0;
      }
      const out = new Uint8Array(32);
      const ov = new DataView(out.buffer);
      for (let i = 0; i < 8; i++) ov.setUint32(i * 4, H[i], false);
      return out;
    }

    function _bvHasZeroBits(bytes, bits) {
      const full = Math.floor(bits / 8);
      const rem = bits % 8;
      for (let i = 0; i < full; i++) if (bytes[i] !== 0) return false;
      if (rem > 0) {
        const mask = (0xff << (8 - rem)) & 0xff;
        if ((bytes[full] & mask) !== 0) return false;
      }
      return true;
    }

    function _bvSolvePow(nonce, difficulty) {
      const diff = Math.max(8, Math.min(18, Number(difficulty) || 13));
      for (let i = 0; i < 2000000; i++) {
        const sol = i.toString(36);
        if (_bvHasZeroBits(_bvSha256Bytes(`${nonce}:${sol}`), diff)) return sol;
      }
      return "0";
    }

    let _readerToken = "";
    let _readerTokenExp = 0;
    let _readerAuthPromise = null;
    let _turnstileSiteKey = "";
    let _turnstileScriptLoaded = false;
    let _rateToastTimer = null;

    function showRateToast(msg) {
      const el = document.getElementById("bv-rate-toast");
      if (!el) return;
      el.textContent = msg;
      el.classList.remove("hidden");
      clearTimeout(_rateToastTimer);
      _rateToastTimer = setTimeout(() => el.classList.add("hidden"), 6000);
    }

    let _turnstileWidgetId = null;
    function _ensureTurnstileScript(onReady) {
      if (window.turnstile) {
        if (onReady) onReady();
        return;
      }
      if (!_turnstileScriptLoaded) {
        _turnstileScriptLoaded = true;
        const sc = document.createElement("script");
        sc.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
        sc.async = true;
        sc.defer = true;
        sc.onload = () => { if (onReady) onReady(); };
        sc.onerror = () => { if (onReady) onReady(); };
        document.head.appendChild(sc);
      } else if (onReady) {
        setTimeout(() => _ensureTurnstileScript(onReady), 200);
      }
    }

    function _getTurnstileToken(siteKey) {
      return new Promise((resolve) => {
        if (!siteKey) return resolve("");
        let settled = false;
        const done = (tok) => {
          if (settled) return;
          settled = true;
          clearTimeout(timeoutId);
          resolve(tok || "");
        };
        const timeoutId = setTimeout(() => done(""), 12000);
        const runWidget = () => {
          if (!window.turnstile) return done("");
          const host = document.getElementById("bv-turnstile-host");
          if (!host) return done("");
          try {
            if (_turnstileWidgetId !== null) {
              try { window.turnstile.remove(_turnstileWidgetId); } catch (_) {}
              _turnstileWidgetId = null;
            }
            host.innerHTML = "";
            _turnstileWidgetId = window.turnstile.render(host, {
              sitekey: siteKey,
              action: "reader_session",
              size: "invisible",
              callback: (tok) => done(tok),
              "error-callback": () => done(""),
              "expired-callback": () => done(""),
            });
          } catch (_) {
            done("");
          }
        };
        _ensureTurnstileScript(runWidget);
      });
    }

    async function ensureReaderSession(forceNew = false) {
      const adm = sessionStorage.getItem(ADMIN_TOKEN_KEY) || "";
      if (adm && !forceNew) return { adminToken: adm, readerToken: _readerToken };
      const now = Math.floor(Date.now() / 1000);
      if (!forceNew && _readerToken && _readerTokenExp - now > 90) {
        return { adminToken: adm, readerToken: _readerToken };
      }
      if (_readerAuthPromise) return _readerAuthPromise;
      _readerAuthPromise = (async () => {
        try {
          const chResp = await fetch(`${BV_API_BASE}/api/content/challenge`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: "{}",
          });
          if (!chResp.ok) {
            const errData = await chResp.json().catch(() => ({}));
            if (chResp.status === 429 || chResp.status === 403) {
              const msg = errData.error === "ip_banned" ? UI[lang].bannedMsg() : UI[lang].rateLimitMsg(errData.retryAfterSec || 60);
              showRateToast(msg);
            }
            throw new Error(`Challenge failed (${chResp.status})`);
          }
          const ch = await chResp.json();
          const solution = _bvSolvePow(ch.nonce, ch.difficulty);
          let cfTurnstileToken = "";
          if (ch.turnstileRequired && ch.turnstileSiteKey) {
            _turnstileSiteKey = ch.turnstileSiteKey;
            cfTurnstileToken = await _getTurnstileToken(ch.turnstileSiteKey);
          }
          const sessResp = await fetch(`${BV_API_BASE}/api/content/session`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              nonce: ch.nonce,
              exp: ch.exp,
              difficulty: ch.difficulty,
              sig: ch.sig,
              solution,
              cfTurnstileToken,
            }),
          });
          if (!sessResp.ok) throw new Error(`Session handshake failed (${sessResp.status})`);
          const sess = await sessResp.json();
          _readerToken = sess.token || "";
          _readerTokenExp = Math.floor(Date.now() / 1000) + Number(sess.expiresIn || 900);
          return { adminToken: adm, readerToken: _readerToken };
        } finally {
          _readerAuthPromise = null;
        }
      })();
      return _readerAuthPromise;
    }

    async function vaultFetch(path, retryAuth = true) {
      const auth = await ensureReaderSession(false);
      const headers = {};
      if (auth.adminToken) headers["X-Admin-Token"] = auth.adminToken;
      if (auth.readerToken) headers["X-Reader-Token"] = auth.readerToken;
      const resp = await fetch(`${BV_API_BASE}${path}`, { headers });
      if (resp.status === 401 && retryAuth) {
        await ensureReaderSession(true);
        return vaultFetch(path, false);
      }
      if (resp.status === 429 || resp.status === 403) {
        const errData = await resp.json().catch(() => ({}));
        const msg = errData.error === "ip_banned" ? UI[lang].bannedMsg() : UI[lang].rateLimitMsg(errData.retryAfterSec || 60);
        showRateToast(msg);
        throw new Error(`Vault rate-limited (${resp.status})`);
      }
      if (!resp.ok) throw new Error(`Vault fetch ${path} failed (${resp.status})`);
      return resp.json();
    }

    function _buildSealSvg(cfg) {
      const txt = esc((cfg.text || "Bếp Pháp").slice(0, 14));
      const sub = esc((cfg.subtext || "").slice(0, 14));
      return `<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <rect x="3" y="3" width="58" height="58" rx="9" stroke="currentColor" stroke-width="2.4"/>
        <rect x="7" y="7" width="50" height="50" rx="6" stroke="currentColor" stroke-width="1" stroke-dasharray="2.5 2"/>
        <text x="32" y="${sub ? "31" : "36"}" text-anchor="middle" fill="currentColor" font-family="Playfair Display, Spectral, Georgia, serif" font-weight="700" font-size="11.5">${txt}</text>
        ${sub ? `<text x="32" y="45" text-anchor="middle" fill="currentColor" font-family="Be Vietnam Pro, sans-serif" font-weight="600" font-size="6.4" letter-spacing="0.6">${sub}</text>` : ""}
      </svg>`;
    }

    function applyArtworkProtection(rootEl) {
      if (!rootEl) return;
      const cfg = window.BV_WATERMARK_CONFIG || { enabled: false };
      document.documentElement.style.setProperty("--bv-seal-opacity", String(cfg.opacity ?? 0.16));
      document.documentElement.style.setProperty("--bv-seal-color", cfg.color || "#7F2232");

      rootEl.querySelectorAll(".hero-wrap img, .step-visual img, .r-hero-img, .r-step-card img").forEach((img) => {
        img.setAttribute("draggable", "false");
        img.classList.add("bv-art-img");
        if (!img.dataset.bvGuard) {
          img.dataset.bvGuard = "1";
          img.addEventListener("contextmenu", (ev) => ev.preventDefault());
          img.addEventListener("dragstart", (ev) => ev.preventDefault());
        }
      });

      rootEl.querySelectorAll(".bv-seal-mark").forEach((n) => n.remove());
      if (!cfg.enabled) return;
      const sealMarkup = _buildSealSvg(cfg);
      rootEl.querySelectorAll(".hero-wrap, .r-hero-wrap").forEach((box) => {
        const badge = document.createElement("span");
        badge.className = "bv-seal-mark";
        badge.setAttribute("aria-hidden", "true");
        badge.innerHTML = sealMarkup;
        box.appendChild(badge);
      });
    }

    function applyWatermarkConfigLive(cfg) {
      if (!cfg || typeof cfg !== "object") return;
      window.BV_WATERMARK_CONFIG = { ...window.BV_WATERMARK_CONFIG, ...cfg };
      applyArtworkProtection(slotLeft);
      applyArtworkProtection(slotRight);
      applyArtworkProtection(singleBase);
      applyArtworkProtection(readerShell);
    }

    async function loadContentConfig() {
      try {
        const resp = await fetch(`${BV_API_BASE}/api/content/config`);
        if (!resp.ok) return;
        const data = await resp.json();
        if (data && data.watermark) applyWatermarkConfigLive(data.watermark);
        if (data && data.turnstileSiteKey) {
          _turnstileSiteKey = data.turnstileSiteKey;
          _ensureTurnstileScript();
        }
      } catch (_) {}
    }

    function stateToSpreadIdx(st, volObj = B) {
      const cnt = (volObj && volObj.spreadCount) || 1;
      if (st <= 1) return 0;
      return Math.max(0, Math.min(cnt - 1, st - 1));
    }

    const _volLoadPromises = {};
    const _spreadPromises = {};
    let _pantrySwapsCache = null;
    let _pantrySwapsPromise = null;

    function ensurePantrySwapsLoaded() {
      if (_pantrySwapsCache) return Promise.resolve(_pantrySwapsCache);
      if (_pantrySwapsPromise) return _pantrySwapsPromise;
      _pantrySwapsPromise = vaultFetch("/api/content/pantry-swaps")
        .then((arr) => {
          _pantrySwapsCache = Array.isArray(arr) ? arr : [];
          return _pantrySwapsCache;
        })
        .catch(() => [])
        .finally(() => { _pantrySwapsPromise = null; });
      return _pantrySwapsPromise;
    }

    function ensureVolumeLoaded(volId) {
      const targetId = INDEX.volumes.some((v) => v.id === volId && v.status === "ready")
        ? volId
        : ((readyVols[0] && readyVols[0].id) || "vol-01");
      if (window.VOLUME_BUNDLES[targetId]) {
        return Promise.resolve(window.VOLUME_BUNDLES[targetId]);
      }
      if (_volLoadPromises[targetId]) return _volLoadPromises[targetId];
      _volLoadPromises[targetId] = vaultFetch(`/api/content/volume/${encodeURIComponent(targetId)}/meta`)
        .then((meta) => {
          meta.spreads = { vi: {}, fr: {}, en: {} };
          meta.recipesByLang = { vi: {}, fr: {}, en: {} };
          meta.balanceSvgsByLang = { vi: {}, fr: {}, en: {} };
          meta.readyIdsSet = new Set((meta.pagination && meta.pagination.readyIds) || []);
          window.VOLUME_BUNDLES[targetId] = meta;
          return meta;
        })
        .finally(() => { delete _volLoadPromises[targetId]; });
      return _volLoadPromises[targetId];
    }

    function ensureSpreadLoaded(volId, langCode, spIdx) {
      const vol = window.VOLUME_BUNDLES[volId];
      if (!vol) return Promise.resolve(null);
      const maxSp = Math.max(0, (vol.spreadCount || 1) - 1);
      const clamped = Math.max(0, Math.min(maxSp, Number(spIdx) || 0));
      if (vol.spreads[langCode] && vol.spreads[langCode][clamped] !== undefined) {
        return Promise.resolve(vol.spreads[langCode][clamped]);
      }
      const key = `${volId}:${langCode}:${clamped}`;
      if (_spreadPromises[key]) return _spreadPromises[key];
      _spreadPromises[key] = vaultFetch(`/api/content/spread/${encodeURIComponent(volId)}/${langCode}/${clamped}`)
        .then((data) => {
          const media = data.media || {};
          const rawHtml = data.html || "";
          const hydratedHtml = rawHtml.replace(/__BVM_(m\d+)__/g, (_, mk) => media[mk] || "");
          vol.spreads[langCode][clamped] = hydratedHtml;
          if (data.recipeId && data.recipe) {
            const rec = data.recipe;
            if (rec.heroKey && media[rec.heroKey]) rec.heroDataUri = media[rec.heroKey];
            if (Array.isArray(rec.steps)) {
              rec.steps.forEach((st) => {
                if (st.imgKey && media[st.imgKey]) st.imageDataUri = media[st.imgKey];
              });
            }
            vol.recipesByLang[langCode][data.recipeId] = rec;
            if (data.balanceSvgs) vol.balanceSvgsByLang[langCode][data.recipeId] = data.balanceSvgs;
          }
          return vol.spreads[langCode][clamped];
        })
        .catch(() => null)
        .finally(() => { delete _spreadPromises[key]; });
      return _spreadPromises[key];
    }

    function prefetchAdjacentSpreads() {
      if (!B) return;
      const curSp = viewMode === "single" ? Math.floor((singlePage - 1) / 2) : stateToSpreadIdx(currentState);
      const maxSp = Math.max(0, (B.spreadCount || 1) - 1);
      if (curSp + 1 <= maxSp) ensureSpreadLoaded(B.id, lang, curSp + 1);
      if (curSp - 1 >= 0) ensureSpreadLoaded(B.id, lang, curSp - 1);
    }

    function bindActiveVolume(bundle) {
      B = bundle;
      activeVolId = bundle.id;
      const spCnt = bundle.spreadCount || 1;
      totalPages = spCnt * 2;
      numLeaves = spCnt + 1;
      recipeToSectionIdx = {};
      recipeToState = {};
      bundle.sections.forEach((sec, idx) => {
        if (sec.recipeId) {
          recipeToSectionIdx[sec.recipeId] = idx;
          recipeToState[sec.recipeId] = sec.state;
        }
      });
      readyCount = bundle.pagination ? bundle.pagination.readyIds.length : 0;
      totalRecipeCount = bundle.catalog.recipes.length;
    }

    function populateVolumeSelect() {
      const u = UI[lang];
      volSelectEl.innerHTML = readyVols.map((v) => {
        const shortT = (v.subtitle?.[lang] || v.title[lang] || "").split(/[—:·]/)[0].trim();
        return `<option value="${esc(v.id)}" ${v.id === activeVolId ? "selected" : ""}>${esc(u.volOpt(v.number, shortT || v.title[lang]))}</option>`;
      }).join("");
    }

    async function openVolumeAndJump(volId, opts = {}) {
      cancelActiveCurl(false);
      const bundle = await ensureVolumeLoaded(volId);
      bindActiveVolume(bundle);
      const preferredView = opts.view || ((viewMode === "library" || viewMode === "atlas" || viewMode === "pantry" || viewMode === "community")
        ? (window.innerWidth < 860 ? "reader" : "spread")
        : viewMode);
      viewMode = preferredView;
      if (opts.recipeId && recipeToSectionIdx[opts.recipeId] !== undefined) {
        currentState = B.sections[recipeToSectionIdx[opts.recipeId]].state;
      } else if (opts.spread !== undefined) {
        currentState = Math.max(0, Math.min(numLeaves, Number(opts.spread)));
      } else {
        currentState = 0;
      }
      singlePage = spreadStateToPage(currentState);
      const targetSp = viewMode === "single" ? Math.floor((singlePage - 1) / 2) : stateToSpreadIdx(currentState);
      await ensureSpreadLoaded(B.id, lang, targetSp);
      if (viewMode === "spread") renderRestingSpread();
      else if (viewMode === "single") renderSinglePage();
      else if (viewMode === "reader") {
        renderReader();
        readerStage.scrollTop = 0;
      }
      renderUI();
    }

    function icoSvg(name, size = 15) {
      const api = window.BP_ICONS || window.BPIcons;
      return api ? api.svg(name, { size }) : "";
    }

    const _provMap = Object.fromEntries(((INDEX.provinces) || []).map((p) => [p.id, p]));
    const _provDishMap = (() => {
      const m = {};
      (INDEX.provinces || []).forEach((p) => { m[p.id] = []; });
      (INDEX.allRecipes || []).forEach((r) => {
        (r.provinceIds || []).forEach((pid) => {
          if (m[pid]) m[pid].push(r);
        });
      });
      return m;
    })();
    const _provRegDishMap = (() => {
      const m = {};
      (INDEX.provinces || []).forEach((p) => { m[p.id] = []; });
      (INDEX.allRecipes || []).forEach((r) => {
        (r.regionalProvinceIds || []).forEach((pid) => {
          if (m[pid]) m[pid].push(r);
        });
      });
      return m;
    })();

    function getTieredDishesForProvinceUnit(unitId) {
      const primary = (_provDishMap[unitId] || []).slice();
      const seenPrim = new Set(primary.map((r) => r.id));
      const regional = [];
      (_provRegDishMap[unitId] || []).forEach((r) => {
        if (!seenPrim.has(r.id)) {
          seenPrim.add(r.id);
          regional.push(r);
        }
      });
      return { primary, regional, total: primary.length + regional.length };
    }

    function getDishesForProvinceUnit(unitId) {
      const t = getTieredDishesForProvinceUnit(unitId);
      return t.primary.concat(t.regional);
    }

    function renderTieredProvinceDishesHtml(tiered, regionName) {
      const u = UI[lang];
      if (!tiered || tiered.total === 0) {
        return `<div style="padding:14px 16px;background:#FBF9F4;border-radius:var(--radius-control);border:1px solid #D8CFC2;color:#3B3432;font-size:14.5px;">${esc(u.atlasProvEmpty)}</div>`;
      }
      let out = "";
      if (tiered.primary.length) {
        out += `
          <div class="prov-tier-section is-primary">
            <div class="prov-tier-head">
              <h3 class="prov-tier-title">${icoSvg("star-filled", 15)}<span>${esc(u.provTierPrimary(tiered.primary.length))}</span></h3>
              <span class="prov-tier-sub">${esc(u.provTierPrimarySub)}</span>
            </div>
            <div class="search-results-grid">${renderDishCardsHtml(tiered.primary, true)}</div>
          </div>`;
      }
      if (tiered.regional.length) {
        out += `
          <div class="prov-tier-section is-regional">
            <div class="prov-tier-head">
              <h3 class="prov-tier-title">${icoSvg("home", 15)}<span>${esc(u.provTierRegional(regionName, tiered.regional.length))}</span></h3>
              <span class="prov-tier-sub">${esc(u.provTierRegionalSub)}</span>
            </div>
            <div class="search-results-grid">${renderDishCardsHtml(tiered.regional, true)}</div>
          </div>`;
      }
      return out;
    }

    function getEditorialLabel(item, curLang) {
      if (!item) return "";
      if (item.editorial_label && (item.editorial_label[curLang] || item.editorial_label.vi)) {
        return item.editorial_label[curLang] || item.editorial_label.vi;
      }
      return (item.name && (item.name[curLang] || item.name.vi)) || item.id || "";
    }

    function getEditorialSub(item, curLang) {
      if (!item || !item.editorial_sub) return "";
      return item.editorial_sub[curLang] || "";
    }

    function recipeMatchesCategory(r, cat) {
      if (!cat || cat === "all") return true;
      const tags = r.heritageTags || [];
      if (cat === "sauces") {
        return r.category === "sauces" || tags.some((t) => ["mother_sauce", "braise_cocotte", "confit_roast", "bistro_classic", "seafood_soup"].includes(t));
      }
      if (cat === "patisserie") {
        return r.category === "patisserie" || tags.some((t) => ["patisserie", "boulangerie", "cheese_wine", "viennoiserie"].includes(t));
      }
      if (cat === "viet_bridge") {
        return Boolean(r.vietBridge) || tags.includes("viet_bridge");
      }
      return tags.includes(cat) || r.category === cat;
    }

    function recipeSearchHay(r) {
      const pTxt = (r.provinceIds || []).concat(r.regionalProvinceIds || []).map((pid) => {
        const p = _provMap[pid];
        if (!p) return pid;
        const ed = p.editorial_label ? `${p.editorial_label.vi || ""} ${p.editorial_label.fr || ""} ${p.editorial_label.en || ""}` : "";
        const sub = p.editorial_sub ? `${p.editorial_sub.vi || ""} ${p.editorial_sub.en || ""}` : "";
        const ph = p.phonetic ? `${p.phonetic.ipa || ""} ${p.phonetic.vi_read || ""} ${p.phonetic.search_ascii || ""}` : "";
        return `${p.name.vi} ${p.name.fr} ${p.name.en} ${ed} ${sub} ${ph}`;
      }).join(" ");
      const phRec = r.phonetic ? `${r.phonetic.ipa || ""} ${r.phonetic.vi_read || ""} ${r.phonetic.search_ascii || ""}` : "";
      const bridgeTxt = r.vietBridge ? `${r.vietBridge.vi || ""} ${r.vietBridge.fr || ""} ${r.vietBridge.en || ""}` : "";
      const tagsTxt = (r.heritageTags || []).join(" ");
      return normVi(
        `${r.title.vi} ${r.title.fr} ${r.title.en} ${phRec} ` +
        `${r.originPlace ? `${r.originPlace.vi || ""} ${r.originPlace.fr || ""} ${r.originPlace.en || ""}` : ""} ` +
        `${pTxt} ${tagsTxt} ${bridgeTxt} ${r.ingredientsText || ""}`
      );
    }

    function filterRecipes() {
      const nq = normVi(searchQ.trim());
      return (INDEX.allRecipes || []).filter((r) => {
        if (!recipeMatchesCategory(r, filterCategory)) return false;
        if (filterRegion !== "all" && r.region !== filterRegion) return false;
        if (filterTier !== "all" && r.heritageTier !== filterTier) return false;
        if (filterSeason !== "all" && !(r.seasonCode || "").includes(filterSeason)) return false;
        if (nq && !recipeSearchHay(r).includes(nq)) return false;
        return true;
      });
    }

    function hasActiveLibraryFilter() {
      return Boolean(
        searchQ.trim() ||
        filterCategory !== "all" ||
        filterRegion !== "all" ||
        filterTier !== "all" ||
        filterSeason !== "all"
      );
    }

    function renderDishCardsHtml(list, showAllOverride = false) {
      const u = UI[lang];
      if (!list.length) {
        return `<div style="padding:18px;color:#3B3432;font-size:15px;">${esc(u.noDishesMatch)}</div>`;
      }
      const regMap = Object.fromEntries(INDEX.regions.map((rg) => [rg.id, rg]));
      const volMap = Object.fromEntries(INDEX.volumes.map((v) => [v.id, v]));
      const showLimit = (!showAllOverride && !hasActiveLibraryFilter() && !searchShowAll) ? 8 : list.length;
      return list.slice(0, showLimit).map((r) => {
        const rg = regMap[r.region] || { color: "#233D5E", name: { vi: r.region, fr: r.region, en: r.region } };
        const vm = volMap[r.volumeId] || { number: 1 };
        const isSpec = r.heritageTier === "classic";
        const tierLabel = rg.name[lang] || rg.name.vi;
        const ipaTxt = r.phonetic && r.phonetic.ipa ? ` · ${r.phonetic.ipa}` : "";
        const bridgePill = r.vietBridge && (r.vietBridge[lang] || r.vietBridge.vi)
          ? `<div class="dish-bridge-badge">${icoSvg("book", 11)}<span>${esc(lang === "fr" ? "Lien France–VN" : (lang === "en" ? "France ↔ VN Bridge" : "Giao thoa Bếp Việt"))}</span></div>`
          : "";
        return `
          <button type="button" class="dish-card" style="--dc:${esc(rg.color)};" data-open-vol="${esc(r.volumeId)}" data-open-recipe="${esc(r.id)}">
            <div class="dish-card-top">
              <span class="dish-tier-pill ${isSpec ? "imperial" : ""}">${esc(tierLabel)}</span>
              <span style="color:#4C5361;">${esc(u.volShort(vm.number))}</span>
            </div>
            <img src="${esc(r.thumbImg)}" alt="${esc(r.title[lang] || r.title.vi)}" loading="${showAllOverride ? "eager" : "lazy"}">
            <div class="dish-card-title">${esc(r.title[lang] || r.title.vi)}</div>
            <div class="dish-card-meta">${esc(r.season[lang])}${esc(ipaTxt)}${r.originPlace ? ` · ${esc(r.originPlace[lang] || r.originPlace.vi)}` : ""}</div>
            ${bridgePill}
          </button>`;
      }).join("");
    }

    function renderSearchTrayBarHtml(list) {
      const u = UI[lang];
      const total = list.length;
      if (!total) return "";
      const activeF = hasActiveLibraryFilter();
      const shown = (!activeF && !searchShowAll) ? Math.min(8, total) : total;
      const showBtn = !activeF && total > 8
        ? `<button type="button" class="search-toggle-btn" id="btn-toggle-all-dishes">${esc(searchShowAll ? u.searchShowLess : u.searchShowAll(total))}</button>`
        : "";
      return `<span>${esc(u.searchCountBar(shown, total))}</span>${showBtn}`;
    }

    function buildHomeRailListHtml() {
      const u = UI[lang];
      const allRecsCount = (INDEX.allRecipes || []).length;
      const sourceList = (INDEX.provinces || [])
        .slice()
        .sort((a, b) => (a.north_south_order || 999) - (b.north_south_order || 999));
      const nq = normVi(homeRailQ.trim());
      const macroOrder = ["paris-loire", "nord-ouest", "est-centre", "sud-ouest", "mediterranee"];
      const macroColor = {
        "paris-loire": "#233D5E",
        "nord-ouest": "#3B6282",
        "est-centre": "#7F2232",
        "sud-ouest": "#9C4A2D",
        "mediterranee": "#4A6B54",
      };
      const grouped = { "paris-loire": [], "nord-ouest": [], "est-centre": [], "sud-ouest": [], "mediterranee": [] };

      sourceList.forEach((item) => {
        const edLabel = getEditorialLabel(item, lang);
        const edSub = getEditorialSub(item, lang);
        const ph = item.phonetic ? `${item.phonetic.ipa || ""} ${item.phonetic.search_ascii || ""}` : "";
        const hay = normVi(`${edLabel} ${edSub} ${(item.name && item.name.vi) || ""} ${(item.name && item.name.fr) || ""} ${(item.name && item.name.en) || ""} ${ph} ${item.insee_code || ""}`);
        if (nq && !hay.includes(nq)) return;
        const mg = grouped[item.macro_region] ? item.macro_region : "paris-loire";
        grouped[mg].push({
          id: item.id,
          label: `${item.insee_code ? `${item.insee_code} · ` : ""}${edLabel}`,
          sub: edSub,
          count: getDishesForProvinceUnit(item.id).length,
        });
      });

      const anyOpen = macroOrder.some((mg) => homeOpenRegions[mg]);
      let html = !nq
        ? `<button type="button" class="prov-rail-item is-all ${homeProvinceId === "all" ? "active" : ""}" data-home-prov="all">
             <span class="prov-rail-txt">
               <span class="prov-rail-name">${icoSvg("sparkles", 13)}<span>${esc(u.railAllVn)}</span></span>
               <span class="prov-rail-meta">${esc(u.railAllVnSub(INDEX.volumes.length))}</span>
             </span>
             <span class="prov-rail-cnt">${allRecsCount}</span>
           </button>
           <div class="prov-rail-toolbar">
             <span>13 Régions · ${lang === "fr" ? "5 Territoires" : (lang === "en" ? "5 Clusters" : "5 Cụm Vùng")}</span>
             <button type="button" class="prov-rail-toggle-all" id="btn-rail-toggle-all">${esc(anyOpen ? u.railCollapseAll : u.railExpandAll)}</button>
           </div>`
        : "";

      let totalMatched = 0;
      macroOrder.forEach((mg) => {
        const rows = grouped[mg];
        if (!rows.length) return;
        totalMatched += rows.length;
        const isOpen = Boolean(nq || homeOpenRegions[mg]);
        const hasSelected = rows.some((it) => it.id === homeProvinceId);
        const itemsHtml = isOpen
          ? `<div class="prov-rail-acc-panel">${rows.map((it) => `
              <button type="button" class="prov-rail-item ${homeProvinceId === it.id ? "active" : ""}" data-home-prov="${esc(it.id)}">
                <span class="prov-rail-txt">
                  <span class="prov-rail-name">${esc(it.label)}</span>
                  ${it.sub ? `<span class="prov-rail-meta">${esc(it.sub)}</span>` : ""}
                </span>
                <span class="prov-rail-cnt">${it.count}</span>
              </button>`).join("")}</div>`
          : "";
        html += `
          <div class="prov-rail-acc ${isOpen ? "is-open" : ""} ${hasSelected ? "has-selected" : ""}" style="--mc:${macroColor[mg]};">
            <button type="button" class="prov-rail-acc-btn" data-rail-toggle-macro="${mg}" aria-expanded="${isOpen ? "true" : "false"}">
              <span class="prov-rail-acc-top">
                <span class="prov-rail-acc-label">
                  <span class="prov-rail-acc-dot"></span>
                  <span>${esc(u.railMacros[mg])}</span>
                </span>
                <span class="prov-rail-acc-right">
                  <span class="prov-rail-acc-cnt">${esc(u.railUnitCount(rows.length))}</span>
                  <span class="prov-rail-chev">${icoSvg("chevron-down", 14)}</span>
                </span>
              </span>
              <span class="prov-rail-acc-prev">${esc((u.railMacroPrev && u.railMacroPrev[mg]) || "")}</span>
            </button>
            ${itemsHtml}
          </div>`;
      });

      if (!totalMatched && nq) {
        html += `<div class="prov-rail-empty">${esc(u.railNoMatch)}</div>`;
      }
      return html;
    }

    function renderHomeProvinceSpotlightHtml() {
      const u = UI[lang];
      const allProvs = INDEX.provinces || [];
      if (!allProvs.length || homeProvinceId === "all") return "";
      const selPref = _provMap[homeProvinceId] || allProvs[0];
      if (!selPref) return "";

      const tiered = getTieredDishesForProvinceUnit(selPref.id);
      const primaryReg = INDEX.regions.find((r) => r.id === selPref.region_id) || INDEX.regions[0];
      const editorialTitle = getEditorialLabel(selPref, lang);
      const editorialSub = getEditorialSub(selPref, lang);
      const formalName = (selPref.name && (selPref.name[lang] || selPref.name.vi)) || "";
      const ipaTxt = selPref.phonetic && selPref.phonetic.ipa ? `${selPref.phonetic.ipa}${selPref.phonetic.vi_read && lang === "vi" ? ` · ${selPref.phonetic.vi_read}` : ""}` : "";
      const fatWineTxt = selPref.fat_wine_profile ? (selPref.fat_wine_profile[lang] || selPref.fat_wine_profile.vi || "") : "";

      const identityCardHtml = `
        <div class="prov-identity-box">
          <div class="prov-identity-tag">${esc((selPref.tagline && (selPref.tagline[lang] || selPref.tagline.vi)) || "")}</div>
          <div class="prov-identity-ing">${icoSvg("leaf", 15)}<span><strong>${esc(u.atlasProvIngLbl)}</strong> ${esc((selPref.ingredients && (selPref.ingredients[lang] || selPref.ingredients.vi)) || "")}</span></div>
          ${fatWineTxt ? `<div class="prov-identity-ing" style="margin-top:4px;">${icoSvg("wine", 15)}<span><strong>${esc(u.atlasProvDashiLbl)}</strong> ${esc(fatWineTxt)}</span></div>` : ""}
        </div>`;

      const dishesHtml = renderTieredProvinceDishesHtml(tiered, primaryReg.name[lang] || primaryReg.name.vi);

      return `
        <section class="home-prov-spotlight" style="--pc:${esc(primaryReg.color)};">
          <div class="home-prov-head">
            <div>
              <div class="home-prov-kicker-row">
                <span class="home-prov-region-pill">${icoSvg("pin", 12)}<span>${esc(primaryReg.name[lang])}</span></span>
                ${selPref.insee_code ? `<span class="home-prov-admin-pill">INSEE ${esc(selPref.insee_code)}</span>` : ""}
                <span class="home-prov-admin-pill">${esc(u.provSplitPill(tiered.primary.length, tiered.regional.length))}</span>
              </div>
              <h1 class="home-prov-title">${esc(editorialTitle)}</h1>
              <div class="home-prov-formal">${esc(formalName)}${ipaTxt ? ` · ${esc(ipaTxt)}` : ""}${editorialSub ? ` — ${esc(editorialSub)}` : ""}</div>
            </div>
            <div class="home-prov-actions">
              <button type="button" class="home-prov-btn-back" id="home-prov-reset">${esc(u.railBackHome)}</button>
              <button type="button" class="home-prov-btn-map" id="home-prov-open-atlas" data-target-prov="${esc(selPref.id)}">${icoSvg("map", 14)}<span>${esc(u.railOpenAtlas)}</span></button>
            </div>
          </div>
          ${identityCardHtml}
          ${dishesHtml}
        </section>`;
    }

    function renderLibrary() {
      const u = UI[lang];
      const totalReadyDishes = (INDEX.allRecipes || []).length;
      const totalSaucesDishes = (INDEX.allRecipes || []).filter((r) => recipeMatchesCategory(r, "sauces")).length;
      const totalPatisserieDishes = (INDEX.allRecipes || []).filter((r) => recipeMatchesCategory(r, "patisserie")).length;
      const totalSeriesDishes = INDEX.volumes.reduce((sum, v) => sum + (v.recipe_count || 0), 0);
      const lmOrder = ["paris-loire", "nord-ouest", "est-centre", "mediterranee"];
      const lmPreviews = lmOrder.map((lid) => {
        const lm = INDEX.landmarks[lid];
        if (!lm) return "";
        return `
          <div class="hub-lm-preview" data-atlas-jump="${esc(lm.region_id)}" data-landmark-jump="${esc(lid)}">
            <img src="${esc(lm.image)}" alt="${esc(lm.name[lang])}">
            <span>${esc(lm.name[lang])}</span>
          </div>`;
      }).join("");

      const volCards = INDEX.volumes.map((v) => {
        const isReady = v.status === "ready";
        const statusText = isReady ? u.statusReady : (v.status === "upcoming" ? u.statusUpcoming : u.statusPlanned);
        const chipHtml = (v.regions_covered || []).slice(0, 3).map((rid) => {
          const rg = INDEX.regions.find((x) => x.id === rid);
          return rg ? `<span class="vol-chip">${esc(rg.name[lang])}</span>` : "";
        }).join("");
        const plannedHtml = (!isReady && v.planned_highlights && v.planned_highlights[lang])
          ? `<ul class="vol-planned-list">${v.planned_highlights[lang].slice(0, 4).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`
          : "";
        const actions = isReady
          ? `<div class="vol-actions">
               <button type="button" class="vol-btn primary" data-open-vol="${esc(v.id)}" data-open-view="spread">${esc(u.openVol3D)}</button>
               <button type="button" class="vol-btn secondary" data-open-vol="${esc(v.id)}" data-open-view="reader">${esc(u.openVolReader)}</button>
             </div>`
          : `<div class="vol-actions"><span class="vol-chip">${v.recipe_count} ${esc(u.recipesUnit)} · ${esc(statusText)}</span></div>`;

        return `
          <article class="vol-card ${isReady ? "" : "is-planned"}" style="--vc:${esc(v.accent)};">
            <div class="vol-top">
              <span class="vol-badge">${esc(v.badge[lang])}</span>
              <span class="vol-status-pill ${isReady ? "" : "planned"}">${esc(statusText)}</span>
            </div>
            <div class="vol-body-row">
              <img class="vol-thumb" src="${esc(v.cover_img)}" alt="${esc(v.title[lang])}">
              <div>
                <h3 class="vol-title">${esc(v.title[lang])}</h3>
                <p class="vol-sub">${esc(v.subtitle[lang])}</p>
              </div>
            </div>
            <div class="vol-meta-chips">
              <span class="vol-chip">${v.recipe_count} ${esc(u.recipesUnit)}</span>
              <span class="vol-chip">${v.pages_count} ${esc(u.pagesUnit)}</span>
              ${chipHtml}
            </div>
            ${plannedHtml}
            ${actions}
          </article>`;
      }).join("");

      const regOpts = [`<option value="all">${esc(u.allRegions)}</option>`]
        .concat(INDEX.regions.map((rg) => `<option value="${esc(rg.id)}" ${filterRegion === rg.id ? "selected" : ""}>${esc(rg.name[lang])}</option>`)).join("");

      const catChipsHtml = (u.searchCats || []).map((c) => `
        <button type="button" class="search-cat-pill ${filterCategory === c.id ? "active" : ""}" data-search-cat="${esc(c.id)}" aria-pressed="${filterCategory === c.id ? "true" : "false"}">
          ${icoSvg(c.icon, 13)} <span>${esc(c.label)}</span>
        </button>`).join("");

      const filtered = filterRecipes();
      const quickMobileIds = ["ile-de-france", "normandie", "bretagne", "bourgogne-franche-comte", "auvergne-rhone-alpes", "grand-est", "nouvelle-aquitaine", "provence-alpes-cote-d-azur", "occitanie", "corse"];
      const mobileQuickChips = [
        `<button type="button" class="home-mobile-chip ${homeProvinceId === "all" ? "active" : ""}" data-home-prov="all">${esc(u.railAllVn)}</button>`
      ].concat(quickMobileIds.map((pid) => {
        const it = _provMap[pid];
        if (!it) return "";
        return `<button type="button" class="home-mobile-chip ${homeProvinceId === pid ? "active" : ""}" data-home-prov="${esc(pid)}">${esc(getEditorialLabel(it, lang))}</button>`;
      })).join("");

      const isSaucesHub = ["sauces", "mother_sauce", "braise_cocotte", "confit_roast", "bistro_classic", "seafood_soup", "viet_bridge"].includes(filterCategory);
      const isPatisserieHub = ["patisserie", "boulangerie", "viennoiserie", "cheese_wine"].includes(filterCategory);
      let heritageHubHtml = "";

      if (isSaucesHub) {
        const subFilters = [
          { id: "sauces", vi: "Tất cả Xốt & Kỹ Pháp", fr: "Toutes Sauces & Techniques", en: "All Sauces & Craft" },
          { id: "mother_sauce", vi: "5 Xốt Mẹ & Phái Sinh", fr: "5 Sauces Mères", en: "5 Mother Sauces" },
          { id: "braise_cocotte", vi: "Hầm Nồi Gang Cocotte", fr: "Cocottes Mijotées", en: "Cocotte Braises" },
          { id: "confit_roast", vi: "Confit & Áp Chảo", fr: "Confit & Rôtis", en: "Confit & Roasts" },
          { id: "viet_bridge", vi: "Giao Thoa Bếp Việt", fr: "Passerelle Vietnam", en: "France ↔ VN Bridge" },
        ];
        const saucesCards = {
          vi: [
            ["Béchamel", "/be.ʃa.mɛl/ · Roux trắng + Sữa + Nhục đậu khấu", "Xốt kem trắng nền của Croque-Monsieur, Gratin và nhánh phái sinh Mornay (phô mai) · Soubise (hành tây).", "is-navy"],
            ["Velouté", "/və.lu.te/ · Roux vàng nhẹ + Nước hầm Fond trắng", "Xốt nhung thanh tao từ nước hầm gà/cá, sinh ra xốt Suprême (gà kem) & Bercy (vang trắng hải sản).", "is-herb"],
            ["Espagnole", "/ɛs.pa.ɲɔl/ · Roux nâu + Fond bò + Mirepoix", "Nền xốt nâu đậm sâu cho Demi-Glace, Bordelaise (vang đỏ) & Chasseur ăn kèm bít-tết và thịt hầm.", ""],
            ["Hollandaise", "/ɔ.lɑ̃.dɛz/ · Lòng đỏ trứng + Bơ trong + Chanh", "Nhũ hóa ấm mượt cho trứng Benedict, măng tây xuân và nhánh Béarnaise (ngải giấm) cho Steak-Frites.", "is-gold"],
            ["Sauce Tomate", "/sos tɔ.mat/ · Cà chua chín + Mirepoix + Thảo mộc", "Xốt cà chua Pháp nấu chậm dịu ngọt, biến tấu thành Provençale (tỏi, olive) & Ratatouille miền Nam.", ""],
            ["4 Kỹ Pháp Nền Savoir-Faire", "Fond · Roux (Trắng/Vàng/Nâu) · Déglacer · Confit", "Nước hầm xương không nêm muối trước · Mirepoix 2:1:1 · Hầm nhỏ lửa nồi Cocotte · Tráng bơ lạnh Monter au Beurre.", "is-navy"],
          ],
          fr: [
            ["Béchamel", "/be.ʃa.mɛl/ · Roux blanc + Lait + Muscade", "Base soyeuse du Croque-Monsieur et des gratins ; dérivées : Mornay (fromage) et Soubise (oignons).", "is-navy"],
            ["Velouté", "/və.lu.te/ · Roux blond + Fond blanc", "Velours délicat de volaille ou poisson ; dérivées : sauce Suprême (crème) et sauce Bercy.", "is-herb"],
            ["Espagnole", "/ɛs.pa.ɲɔl/ · Roux brun + Fond brun + Mirepoix", "Pilier des sauces brunes : Demi-Glace, Bordelaise au vin rouge et sauce Chasseur.", ""],
            ["Hollandaise", "/ɔ.lɑ̃.dɛz/ · Jaunes d'œufs + Beurre clarifié + Citron", "Émulsion tiède pour asperges et œufs Bénédicte ; dérivée : Béarnaise à l'estragon.", "is-gold"],
            ["Sauce Tomate", "/sos tɔ.mat/ · Tomates + Mirepoix + Bouquet Garni", "Compotée douce à la française, porte d'entrée vers la Provençale aux olives et herbes.", ""],
            ["4 Piliers du Savoir-Faire", "Fonds · Roux · Déglacer · Confit & Cocotte", "Mirepoix 2:1:1, déglaçage des sucs, mijotage doux sans bouillir et finition au beurre froid.", "is-navy"],
          ],
          en: [
            ["Béchamel", "/be.ʃa.mɛl/ · White Roux + Milk + Nutmeg", "Velvet white base for Croque-Monsieur and gratins; spawns Mornay (cheese) & Soubise (onion).", "is-navy"],
            ["Velouté", "/və.lu.te/ · Blond Roux + White Stock", "Silky poultry or fish stock sauce leading to Suprême (cream) and Bercy (white wine).", "is-herb"],
            ["Espagnole", "/ɛs.pa.ɲɔl/ · Brown Roux + Veal/Beef Stock", "Deep savory foundation for Demi-Glace, Bordelaise red wine sauce, and Chasseur.", ""],
            ["Hollandaise", "/ɔ.lɑ̃.dɛz/ · Egg Yolks + Clarified Butter + Lemon", "Warm emulsion for spring asparagus and eggs; spawns tarragon-rich Béarnaise for steak.", "is-gold"],
            ["Sauce Tomate", "/sos tɔ.mat/ · Ripe Tomatoes + Mirepoix + Herbs", "Gentle French tomato base evolving into garlic-olive Provençale sauces.", ""],
            ["4 Savoir-Faire Pillars", "Fond · Roux (3 stages) · Deglazing · Confit", "2:1:1 Mirepoix, Bouquet Garni, gentle cocotte braising, and off-heat cold butter glossing.", "is-navy"],
          ],
        }[lang];
        const subBtns = subFilters.map((sf) => `<button type="button" class="search-cat-pill ${filterCategory === sf.id ? "active" : ""}" data-search-cat="${esc(sf.id)}">${esc(sf[lang])}</button>`).join("");
        const cardsHtml = saucesCards.map((pr) => `<div class="heritage-pair-box ${pr[3]}"><h4>${esc(pr[0])}</h4><span class="pair-ipa">${esc(pr[1])}</span><p>${esc(pr[2])}</p></div>`).join("");
        const hTitle = lang === "fr" ? "Les 5 Sauces Mères d'Escoffier & Techniques de Base" : (lang === "en" ? "Escoffier's 5 Mother Sauces & Foundational Techniques" : "Chuyên Mục Di Sản: 5 Xốt Mẹ Escoffier & Kỹ Pháp Nền");
        const hSub = lang === "fr" ? "Comprendre les 5 mères, le Roux, le Fond et le mijotage en cocotte pour maîtriser toute la carte française." : (lang === "en" ? "Master the five classical mother sauces, stocks, mirepoix, deglazing, and cast-iron braising — plus Franco-Vietnamese culinary bridges." : "Nắm trọn 5 Xốt Mẹ kinh điển (Béchamel · Velouté · Espagnole · Hollandaise · Tomate), kỹ thuật Roux – Fond – Cocotte và giao thoa lịch sử với Bếp Việt.");
        heritageHubHtml = `
          <section class="heritage-hub-card">
            <div class="heritage-hub-head">
              <div>
                <div class="heritage-hub-kicker">${icoSvg("sauce", 13)}<span>Escoffier · Savoir-Faire</span></div>
                <h2 class="heritage-hub-title">${esc(hTitle)}</h2>
                <p class="heritage-hub-sub">${esc(hSub)}</p>
              </div>
            </div>
            <div class="heritage-subfilter-row">${subBtns}</div>
            <div class="heritage-pair-grid">${cardsHtml}</div>
          </section>`;
      } else if (isPatisserieHub) {
        const subFilters = [
          { id: "patisserie", vi: "Tất cả Patisserie & Phô Mai", fr: "Toute Pâtisserie & Fromages", en: "All Patisserie & Cheese" },
          { id: "boulangerie", vi: "Bánh Mì & Viennoiserie", fr: "Boulangerie & Viennoiserie", en: "Bread & Viennoiserie" },
          { id: "cheese_wine", vi: "Phô Mai & Rượu Vang", fr: "Fromages & Accords", en: "Cheese & Wine" },
        ];
        const patCards = {
          vi: [
            ["Boulangerie & Viennoiserie", "Baguette · Croissant · Brioche", "Bột T55/T45 lên men chậm, cán lớp bơ lạnh 84% tạo tầng xốp giòn tan đúng chất tiệm bánh Paris.", "is-gold"],
            ["Pâtisserie Kinh Điển", "Crème Brûlée · Tarte Tatin · Macaron · Canelé", "Cân bằng caramel đắng nhẹ, kem trứng vani Bourbon và kỹ thuật đánh lòng trắng Meringue chuẩn nhiệt.", ""],
            ["8 Họ Phô Mai Pháp (Plateau)", "Brie · Camembert · Comté · Roquefort · Chèvre", "Sắp xếp bàn phô mai từ tươi dịu (Chèvre/Brie) → cứng béo (Comté/Gruyère) → mốc xanh đậm (Roquefort).", "is-navy"],
            ["Rượu Vang Nấu Ăn & Thay 0% Cồn", "Bourgogne Đỏ · Vang Trắng Khô · Cidre Táo", "Không dùng vang ngọt; phiên bản không cồn dùng nước nho ép không đường + 1 thìa giấm táo/chanh + thảo mộc.", "is-herb"],
          ],
          fr: [
            ["Boulangerie & Viennoiserie", "Baguette · Croissant · Brioche", "Farines T55/T45, fermentation lente et beurre de tourage 84% pour un feuilletage croustillant.", "is-gold"],
            ["Grands Classiques Pâtissiers", "Crème Brûlée · Tarte Tatin · Macaron · Canelé", "Justesse du caramel, vanille Bourbon, pâte brisée et meringues maîtrisées au degré près.", ""],
            ["Les 8 Familles de Fromages", "Brie · Camembert · Comté · Roquefort · Chèvre", "Dégustation du plus doux au plus corsé : pâtes fraîches, croûtes fleuries, pressées cuites et persillées.", "is-navy"],
            ["Vins de Cuisine & Options 0%", "Bourgogne · Blanc Sec · Cidre Brut", "Toujours cuisiner au vin sec ; sans alcool : jus de raisin/pomme pur + pointe de vinaigre de cidre.", "is-herb"],
          ],
          en: [
            ["Boulangerie & Viennoiserie", "Baguette · Croissant · Brioche", "T55/T45 flours, cold fermentation, and 84% butter lamination for flaky Parisian layers.", "is-gold"],
            ["Iconic Pâtisserie", "Crème Brûlée · Tarte Tatin · Macaron · Canelé", "Amber caramel balance, Bourbon vanilla custards, and precise French meringue technique.", ""],
            ["8 French Cheese Families", "Brie · Camembert · Comté · Roquefort · Chèvre", "Build a classic cheese board from delicate fresh chèvre & bloomy Brie to aged Comté and blue Roquefort.", "is-navy"],
            ["Cooking Wine & 0% Alcohol Swaps", "Burgundy Red · Dry White · Normandy Cider", "Cook with dry wines; alcohol-free swaps pair unsweetened grape/apple juice with cider vinegar & thyme.", "is-herb"],
          ],
        }[lang];
        const subBtns = subFilters.map((sf) => `<button type="button" class="search-cat-pill ${filterCategory === sf.id ? "active" : ""}" data-search-cat="${esc(sf.id)}">${esc(sf[lang])}</button>`).join("");
        const cardsHtml = patCards.map((pr) => `<div class="heritage-pair-box ${pr[3]}"><h4>${esc(pr[0])}</h4><span class="pair-ipa">${esc(pr[1])}</span><p>${esc(pr[2])}</p></div>`).join("");
        const hTitle = lang === "fr" ? "Pâtisserie, Boulangerie, Fromages & Accords" : (lang === "en" ? "Patisserie, Artisanal Bread, Cheese Board & Wine Swaps" : "Chuyên Mục Di Sản: Patisserie, Bánh Mì, Phô Mai & Rượu Vang");
        const hSub = lang === "fr" ? "Du croissant matinal au plateau de fromages AOP, avec équivalences pratiques au Vietnam." : (lang === "en" ? "From morning croissants and caramelized Tarte Tatin to France's 8 cheese families and practical Vietnam swaps." : "Từ tiệm bánh Baguette – Croissant – Crème Brûlée – Tarte Tatin đến 8 họ phô mai Pháp & hướng dẫn chọn vang nấu ăn (có bản thay không cồn).");
        const crossLbl = lang === "fr" ? "Voir dans le Garde-Manger :" : (lang === "en" ? "Jump to Pantry Category:" : "Xem nguyên liệu liên quan trong Từ Điển Gia Vị:");
        const crossBtns = [
          { cat: "butter_dairy", vi: "Bơ & Crème Fraîche", fr: "Beurre & Crème", en: "Butter & Dairy" },
          { cat: "flours_patisserie", vi: "Bột T55/T45 & Vani", fr: "Farines & Vanille", en: "Flours & Pastry" },
          { cat: "wines_vinegars", vi: "Vang & Thay 0% Cồn", fr: "Vins & 0% Alcool", en: "Wines & 0% Swaps" },
          { cat: "herbs_bouquet", vi: "Thảo Mộc Pháp", fr: "Herbes & Bouquet", en: "French Herbs" },
        ].map((cb) => `<button type="button" class="heritage-cross-btn" data-jump-pantry-cat="${esc(cb.cat)}">${esc(cb[lang])}</button>`).join("");
        heritageHubHtml = `
          <section class="heritage-hub-card">
            <div class="heritage-hub-head">
              <div>
                <div class="heritage-hub-kicker">${icoSvg("croissant", 13)}<span>Boulangerie · Pâtisserie · Fromages</span></div>
                <h2 class="heritage-hub-title">${esc(hTitle)}</h2>
                <p class="heritage-hub-sub">${esc(hSub)}</p>
              </div>
            </div>
            <div class="heritage-subfilter-row">${subBtns}</div>
            <div class="heritage-pair-grid">${cardsHtml}</div>
            <div class="heritage-cross-row"><span>${esc(crossLbl)}</span>${crossBtns}</div>
          </section>`;
      }

      const topRightSectionHtml = (isSaucesHub || isPatisserieHub) ? "" : (homeProvinceId !== "all"
        ? renderHomeProvinceSpotlightHtml()
        : `
        <section class="hub-hero">
          <div class="hub-hero-copy">
            <span class="hub-kicker">${esc(u.seriesShort)}</span>
            <h1 class="hub-h1">${esc(INDEX.series.title[lang])}</h1>
            <p class="hub-lead">${esc(INDEX.series.subtitle[lang])}</p>
            <div class="hub-stats">
              <span class="hub-stat-pill">${esc(u.heroVolsStat(readyVols.length))}</span>
              <span class="hub-stat-pill">${esc(u.heroDishesStat(totalReadyDishes))}</span>
              <span class="hub-stat-pill">${esc(u.regionsStat)}</span>
              <span class="hub-stat-pill">${esc(u.heroLangsStat)}</span>
            </div>
            <div class="hub-cta-wrap">
              <div class="hub-cta-grid">
                <button type="button" class="hub-btn-primary" id="hero-open-atlas">${icoSvg("map", 16)}<span class="hub-btn-label">${esc(u.heroCtaRegions)}</span><span class="hub-btn-arrow" aria-hidden="true">→</span></button>
                <button type="button" class="hub-btn-secondary hub-btn-ferment" id="hero-open-sauces">${icoSvg("sauce", 15)}<span class="hub-btn-label">${esc(u.heroCtaSauces(totalSaucesDishes))}</span><span class="hub-btn-arrow" aria-hidden="true">→</span></button>
                <button type="button" class="hub-btn-secondary hub-btn-dried" id="hero-open-patisserie">${icoSvg("croissant", 15)}<span class="hub-btn-label">${esc(u.heroCtaPatisserie(totalPatisserieDishes))}</span><span class="hub-btn-arrow" aria-hidden="true">→</span></button>
                <button type="button" class="hub-btn-secondary hub-btn-pantry" id="hero-open-pantry">${icoSvg("leaf", 15)}<span class="hub-btn-label">${esc(u.heroCtaPantry)}</span><span class="hub-btn-arrow" aria-hidden="true">→</span></button>
                <button type="button" class="hub-btn-secondary hub-btn-community" id="hero-open-community">${icoSvg("globe", 15)}<span class="hub-btn-label">${esc(u.heroCtaCommunity)}</span><span class="hub-btn-arrow" aria-hidden="true">→</span></button>
              </div>
            </div>
          </div>
          <div class="hub-hero-visual">${lmPreviews}</div>
        </section>`);

      libraryShell.innerHTML = `
        <div class="prov-rail-backdrop ${homeMobileRailOpen ? "open" : ""}" id="home-rail-backdrop"></div>
        <div class="home-layout ${homeRailCollapsed ? "rail-collapsed" : ""}" id="home-layout">
          <aside class="prov-rail ${homeMobileRailOpen ? "mobile-open" : ""}" id="home-prov-rail" aria-label="${esc(u.railTitle)}">
            <div class="prov-rail-head">
              <div class="prov-rail-title-row">
                <h2 class="prov-rail-title">${icoSvg("pin", 15)}<span>${esc(u.railTitle)}</span></h2>
                <button type="button" class="prov-rail-icon-btn" id="btn-home-rail-collapse" title="${esc(u.railCollapseTitle)}" aria-label="${esc(u.railCollapseTitle)}">&laquo;</button>
              </div>
              <div class="prov-rail-sub">${esc(u.railSub47)}</div>
              <div class="prov-rail-search-wrap">
                <span class="prov-rail-search-ico">${icoSvg("search", 13)}</span>
                <input type="search" class="prov-rail-search" id="home-rail-search" placeholder="${esc(u.railSearchPh)}" value="${esc(homeRailQ)}">
              </div>
            </div>
            <div class="prov-rail-list" id="home-rail-list">${buildHomeRailListHtml()}</div>
          </aside>

          <div class="home-main">
            <div class="prov-rail-reopen-bar">
              <button type="button" class="prov-rail-reopen-btn" id="btn-home-rail-reopen">
                ${icoSvg("pin", 14)}<span>${esc(u.railReopenBtn)}</span>
              </button>
            </div>
            <div class="home-mobile-prov-bar">
              <button type="button" class="home-mobile-rail-trigger" id="btn-home-mobile-rail">
                ${icoSvg("pin", 13)}<span>${esc(u.railMobileBtn)}</span>
              </button>
              <div class="home-mobile-quick-scroll">${mobileQuickChips}</div>
            </div>

            ${heritageHubHtml}
            ${topRightSectionHtml}

            <section class="search-box-card" id="library-quick-search-card">
              <div class="section-head">
                <h2>${esc(u.searchHead)}</h2>
                <p>${esc(u.searchSub)}</p>
              </div>
              <div class="search-controls">
                <div class="search-input-wrap">
                  <span class="search-input-ico">${icoSvg("search", 15)}</span>
                  <input type="search" class="search-input" id="enc-search" placeholder="${esc(u.searchPh)}" value="${esc(searchQ)}">
                </div>
                <select class="filter-select" id="enc-filter-reg">${regOpts}</select>
                <select class="filter-select" id="enc-filter-tier">
                  <option value="all" ${filterTier === "all" ? "selected" : ""}>${esc(u.allTiers)}</option>
                  <option value="classic" ${filterTier === "classic" ? "selected" : ""}>${esc(u.tierClassic)}</option>
                  <option value="folk" ${filterTier === "folk" ? "selected" : ""}>${esc(u.tierFolk)}</option>
                  <option value="seasonal" ${filterTier === "seasonal" ? "selected" : ""}>${esc(u.tierSeasonal)}</option>
                  <option value="coastal" ${filterTier === "coastal" ? "selected" : ""}>${esc(u.tierCoastal)}</option>
                </select>
                <select class="filter-select" id="enc-filter-season">
                  <option value="all" ${filterSeason === "all" ? "selected" : ""}>${esc(u.allSeasons)}</option>
                  <option value="spring" ${filterSeason === "spring" ? "selected" : ""}>${esc(u.seasonLabels.spring)}</option>
                  <option value="summer" ${filterSeason === "summer" ? "selected" : ""}>${esc(u.seasonLabels.summer)}</option>
                  <option value="autumn" ${filterSeason === "autumn" ? "selected" : ""}>${esc(u.seasonLabels.autumn)}</option>
                  <option value="winter" ${filterSeason === "winter" ? "selected" : ""}>${esc(u.seasonLabels.winter)}</option>
                </select>
              </div>
              <div class="search-cat-row" id="enc-cat-pills">${catChipsHtml}</div>
              <div class="search-results-grid" id="search-results-grid">${renderDishCardsHtml(filtered)}</div>
              <div class="search-tray-bar" id="search-tray-bar">${renderSearchTrayBarHtml(filtered)}</div>
            </section>

            <section>
              <div class="section-head">
                <h2>${esc(u.shelfHead(INDEX.volumes.length, totalSeriesDishes))}</h2>
                <p>${esc(u.shelfSub)}</p>
              </div>
              <div class="vol-grid">${volCards}</div>
            </section>
          </div>
        </div>
      `;

      const railListEl = document.getElementById("home-rail-list");
      if (railListEl && homeRailScrollTop > 0) railListEl.scrollTop = homeRailScrollTop;

      const bindHomeRailInteractions = (scopeEl) => {
        if (!scopeEl) return;
        scopeEl.querySelectorAll("[data-home-prov]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const curList = document.getElementById("home-rail-list");
            if (curList) homeRailScrollTop = curList.scrollTop;
            const nextId = btn.dataset.homeProv || "all";
            homeProvinceId = nextId;
            if (nextId !== "all") {
              const targetMeta = _provMap[nextId];
              if (targetMeta && targetMeta.macro_region && Object.prototype.hasOwnProperty.call(homeOpenRegions, targetMeta.macro_region)) {
                homeOpenRegions[targetMeta.macro_region] = true;
              }
            }
            homeMobileRailOpen = false;
            renderLibrary();
            if (libraryStage) libraryStage.scrollTo({ top: 0, behavior: "smooth" });
          });
        });
        scopeEl.querySelectorAll("[data-rail-toggle-macro]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const mg = btn.dataset.railToggleMacro;
            if (!mg || !Object.prototype.hasOwnProperty.call(homeOpenRegions, mg)) return;
            const curList = document.getElementById("home-rail-list");
            const prevTop = curList ? curList.scrollTop : 0;
            homeOpenRegions[mg] = !homeOpenRegions[mg];
            if (curList) {
              curList.innerHTML = buildHomeRailListHtml();
              curList.scrollTop = prevTop;
              bindHomeRailInteractions(curList);
            }
          });
        });
        const tglAllBtn = scopeEl.querySelector("#btn-rail-toggle-all");
        if (tglAllBtn) {
          tglAllBtn.addEventListener("click", () => {
            const curList = document.getElementById("home-rail-list");
            const nextVal = !Object.values(homeOpenRegions).some(Boolean);
            Object.keys(homeOpenRegions).forEach((k) => { homeOpenRegions[k] = nextVal; });
            if (curList) {
              curList.innerHTML = buildHomeRailListHtml();
              curList.scrollTop = 0;
              bindHomeRailInteractions(curList);
            }
          });
        }
      };
      bindHomeRailInteractions(libraryShell);

      const railSearchEl = document.getElementById("home-rail-search");
      if (railSearchEl) {
        railSearchEl.addEventListener("input", (e) => {
          homeRailQ = e.target.value;
          const listEl = document.getElementById("home-rail-list");
          if (listEl) {
            listEl.innerHTML = buildHomeRailListHtml();
            listEl.scrollTop = 0;
            bindHomeRailInteractions(listEl);
          }
        });
      }

      const collapseBtn = document.getElementById("btn-home-rail-collapse");
      if (collapseBtn) {
        collapseBtn.addEventListener("click", () => {
          if (window.innerWidth <= 1080) homeMobileRailOpen = false;
          else homeRailCollapsed = true;
          renderLibrary();
        });
      }
      const reopenBtn = document.getElementById("btn-home-rail-reopen");
      if (reopenBtn) reopenBtn.addEventListener("click", () => { homeRailCollapsed = false; renderLibrary(); });
      const mobOpenBtn = document.getElementById("btn-home-mobile-rail");
      if (mobOpenBtn) mobOpenBtn.addEventListener("click", () => { homeMobileRailOpen = true; renderLibrary(); });
      const mobBackdrop = document.getElementById("home-rail-backdrop");
      if (mobBackdrop) mobBackdrop.addEventListener("click", () => { homeMobileRailOpen = false; renderLibrary(); });

      const provResetBtn = document.getElementById("home-prov-reset");
      if (provResetBtn) provResetBtn.addEventListener("click", () => { homeProvinceId = "all"; renderLibrary(); });
      const provAtlasBtn = document.getElementById("home-prov-open-atlas");
      if (provAtlasBtn) {
        provAtlasBtn.addEventListener("click", () => {
          atlasMode = "province";
          atlasProvinceId = provAtlasBtn.dataset.targetProv || "ile-de-france";
          setViewMode("atlas");
        });
      }

      const heroOpenSauces = document.getElementById("hero-open-sauces");
      if (heroOpenSauces) heroOpenSauces.addEventListener("click", () => openTopCategory("sauces"));
      const heroOpenPatisserie = document.getElementById("hero-open-patisserie");
      if (heroOpenPatisserie) heroOpenPatisserie.addEventListener("click", () => openTopCategory("patisserie"));
      libraryShell.querySelectorAll("[data-jump-pantry-cat]").forEach((btn) => {
        btn.addEventListener("click", () => {
          pantryCat = btn.dataset.jumpPantryCat || "all";
          pantrySubMode = "core";
          setViewMode("pantry");
        });
      });
      const heroOpenAtlas = document.getElementById("hero-open-atlas");
      if (heroOpenAtlas) heroOpenAtlas.addEventListener("click", () => { atlasMode = "region"; setViewMode("atlas"); });
      const heroOpenPantry = document.getElementById("hero-open-pantry");
      if (heroOpenPantry) heroOpenPantry.addEventListener("click", () => setViewMode("pantry"));
      const heroOpenCommunity = document.getElementById("hero-open-community");
      if (heroOpenCommunity) heroOpenCommunity.addEventListener("click", () => setViewMode("community"));
      libraryShell.querySelectorAll("[data-atlas-jump]").forEach((el) => {
        el.addEventListener("click", () => {
          atlasRegionId = el.dataset.atlasJump;
          if (el.dataset.landmarkJump) atlasHueVariant = el.dataset.landmarkJump;
          setViewMode("atlas");
        });
      });

      const searchInput = document.getElementById("enc-search");
      const updateSearchGrid = () => {
        const list = filterRecipes();
        const gridEl = document.getElementById("search-results-grid");
        const barEl = document.getElementById("search-tray-bar");
        if (gridEl) gridEl.innerHTML = renderDishCardsHtml(list);
        if (barEl) {
          barEl.innerHTML = renderSearchTrayBarHtml(list);
          const tgl = document.getElementById("btn-toggle-all-dishes");
          if (tgl) tgl.addEventListener("click", () => { searchShowAll = !searchShowAll; updateSearchGrid(); });
        }
        bindDishCardClicks(libraryShell);
      };
      searchInput.addEventListener("input", (e) => { searchQ = e.target.value; updateSearchGrid(); });
      libraryShell.querySelectorAll("[data-search-cat]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const nextCat = btn.dataset.searchCat;
          const wasHub = isSaucesHub || isPatisserieHub;
          const nextHub = ["sauces", "mother_sauce", "braise_cocotte", "confit_roast", "bistro_classic", "seafood_soup", "viet_bridge", "patisserie", "boulangerie", "viennoiserie", "cheese_wine"].includes(nextCat);
          filterCategory = nextCat;
          if (wasHub || nextHub) {
            renderLibrary();
            syncTopNavActive();
          } else {
            libraryShell.querySelectorAll("[data-search-cat]").forEach((b) => {
              const isAct = b.dataset.searchCat === filterCategory;
              b.classList.toggle("active", isAct);
              b.setAttribute("aria-pressed", isAct ? "true" : "false");
            });
            updateSearchGrid();
            syncTopNavActive();
          }
        });
      });
      const initTgl = document.getElementById("btn-toggle-all-dishes");
      if (initTgl) initTgl.addEventListener("click", () => { searchShowAll = !searchShowAll; updateSearchGrid(); });
      document.getElementById("enc-filter-reg").addEventListener("change", (e) => { filterRegion = e.target.value; updateSearchGrid(); });
      document.getElementById("enc-filter-tier").addEventListener("change", (e) => { filterTier = e.target.value; updateSearchGrid(); });
      document.getElementById("enc-filter-season").addEventListener("change", (e) => { filterSeason = e.target.value; updateSearchGrid(); });

      libraryShell.querySelectorAll("[data-open-vol]").forEach((btn) => {
        if (btn.dataset.openRecipe) return;
        btn.addEventListener("click", () => {
          openVolumeAndJump(btn.dataset.openVol, { view: btn.dataset.openView || "spread" });
        });
      });
      bindDishCardClicks(libraryShell);
    }

    function bindDishCardClicks(container) {
      container.querySelectorAll("[data-open-recipe]").forEach((btn) => {
        btn.addEventListener("click", () => {
          openVolumeAndJump(btn.dataset.openVol, {
            view: window.innerWidth < 860 ? "reader" : "spread",
            recipeId: btn.dataset.openRecipe,
          });
        });
      });
    }

    function renderAtlas() {
      const u = UI[lang];
      const fm = INDEX.franceMap || {};
      const allProvs = INDEX.provinces || [];
      const allRecs = INDEX.allRecipes || [];

      function getDishesForUnit(unitId) {
        return getDishesForProvinceUnit(unitId);
      }

      const modeBarHtml = `
        <div class="atlas-mode-bar">
          <div class="atlas-seg" role="tablist">
            <button type="button" class="atlas-seg-btn ${atlasMode === "region" ? "active" : ""}" data-atlas-mode="region">${icoSvg("map", 14)}<span>${esc(u.atlasModeRegion)}</span></button>
            <button type="button" class="atlas-seg-btn ${atlasMode === "province" ? "active" : ""}" data-atlas-mode="province">${icoSvg("book", 14)}<span>${esc(u.atlasModeProvince)}</span></button>
          </div>
        </div>`;

      function renderCorseInsetFrame() {
        const ci = fm.corse_inset;
        if (!ci) return "";
        const lbl = (ci.label && (ci.label[lang] || ci.label.vi)) || "Corse";
        return `
          <g class="corse-inset-frame" pointer-events="none">
            <rect x="${ci.x}" y="${ci.y}" width="${ci.width}" height="${ci.height}" rx="7" fill="rgba(255,255,255,0.42)" stroke="#233D5E" stroke-width="0.9" stroke-dasharray="3 2.5"/>
            <text x="${ci.x + ci.width / 2}" y="${ci.y + 11.5}" text-anchor="middle" font-size="7.2" font-weight="700" fill="#233D5E" font-family="Be Vietnam Pro, sans-serif">${esc(lbl)}</text>
          </g>`;
      }

      const MAP_BASE_W = 368;
      const MAP_BASE_H = 392;
      const MAP_MAX_ZOOM = 6;
      const _regById = Object.fromEntries((INDEX.regions || []).map((r) => [r.id, r]));
      const _fmProvById = Object.fromEntries((fm.provinces || []).map((p) => [p.id, p]));

      function renderZoomControlsHtml() {
        const curScale = MAP_BASE_W / Math.max(1, atlasMapCam.w);
        const isZoomed = curScale > 1.03;
        return `
          <div class="atlas-zoom-bar" role="toolbar" aria-label="Điều khiển phóng to bản đồ">
            <button type="button" class="atlas-zoom-btn" data-map-zoom="in" title="${esc(u.atlasZoomIn)}" aria-label="${esc(u.atlasZoomIn)}">+</button>
            <button type="button" class="atlas-zoom-btn" data-map-zoom="out" title="${esc(u.atlasZoomOut)}" aria-label="${esc(u.atlasZoomOut)}">−</button>
            <button type="button" class="atlas-zoom-btn ${isZoomed ? "is-active" : ""}" data-map-zoom="focus" title="${esc(u.atlasZoomFocus)}" aria-label="${esc(u.atlasZoomFocus)}">⌖</button>
            <button type="button" class="atlas-zoom-btn" data-map-zoom="reset" title="${esc(u.atlasZoomReset)}" aria-label="${esc(u.atlasZoomReset)}" style="font-size:10.5px;">1×</button>
          </div>
          <div class="atlas-zoom-badge ${isZoomed ? "visible" : ""}" id="atlas-zoom-badge">${curScale.toFixed(1)}×</div>
          <div class="atlas-map-tooltip" id="atlas-map-tooltip" role="tooltip" aria-hidden="true"></div>`;
      }

      function clampMapCam(cam) {
        const minW = MAP_BASE_W / MAP_MAX_ZOOM;
        const w = Math.max(minW, Math.min(MAP_BASE_W, Number(cam.w) || MAP_BASE_W));
        const h = w * (MAP_BASE_H / MAP_BASE_W);
        const x = Math.max(0, Math.min(MAP_BASE_W - w, Number(cam.x) || 0));
        const y = Math.max(0, Math.min(MAP_BASE_H - h, Number(cam.y) || 0));
        return { x, y, w, h };
      }

      function bindAtlasMapInteractive(opts) {
        const stageEl = document.getElementById("atlas-map-stage");
        const svgEl = document.getElementById("atlas-map-svg");
        const ttEl = document.getElementById("atlas-map-tooltip");
        const badgeEl = document.getElementById("atlas-zoom-badge");
        if (!stageEl || !svgEl) return { zoomToFocus: () => {}, isSuppressingClick: () => false };

        let suppressClickUntil = 0;
        let activeHoverEl = null;
        let tooltipHideTimer = 0;

        function applyCam(nextCam) {
          atlasMapCam = clampMapCam(nextCam);
          svgEl.setAttribute(
            "viewBox",
            `${atlasMapCam.x.toFixed(2)} ${atlasMapCam.y.toFixed(2)} ${atlasMapCam.w.toFixed(2)} ${atlasMapCam.h.toFixed(2)}`
          );
          const scale = MAP_BASE_W / atlasMapCam.w;
          const zoomed = scale > 1.03;
          stageEl.classList.toggle("is-zoomed", zoomed);
          if (badgeEl) {
            badgeEl.textContent = `${scale.toFixed(1)}×`;
            badgeEl.classList.toggle("visible", zoomed);
          }
          const focusBtn = stageEl.querySelector('[data-map-zoom="focus"]');
          if (focusBtn) focusBtn.classList.toggle("is-active", zoomed);
        }

        function animateCamTo(target) {
          const dst = clampMapCam(target);
          if (_atlasZoomRaf) cancelAnimationFrame(_atlasZoomRaf);
          const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
          if (reduced) { applyCam(dst); return; }
          const src = { ...atlasMapCam };
          const t0 = performance.now();
          const dur = 220;
          const step = (now) => {
            const p = Math.min(1, (now - t0) / dur);
            const ease = 1 - Math.pow(1 - p, 3);
            applyCam({
              x: src.x + (dst.x - src.x) * ease,
              y: src.y + (dst.y - src.y) * ease,
              w: src.w + (dst.w - src.w) * ease,
              h: src.h + (dst.h - src.h) * ease,
            });
            if (p < 1) _atlasZoomRaf = requestAnimationFrame(step);
            else _atlasZoomRaf = 0;
          };
          _atlasZoomRaf = requestAnimationFrame(step);
        }

        function zoomAround(factor, clientX, clientY) {
          const rect = svgEl.getBoundingClientRect();
          const rx = rect.width ? Math.max(0, Math.min(1, (clientX - rect.left) / rect.width)) : 0.5;
          const ry = rect.height ? Math.max(0, Math.min(1, (clientY - rect.top) / rect.height)) : 0.5;
          const nextW = Math.max(MAP_BASE_W / MAP_MAX_ZOOM, Math.min(MAP_BASE_W, atlasMapCam.w / factor));
          const nextH = nextW * (MAP_BASE_H / MAP_BASE_W);
          const svgX = atlasMapCam.x + rx * atlasMapCam.w;
          const svgY = atlasMapCam.y + ry * atlasMapCam.h;
          return clampMapCam({ x: svgX - rx * nextW, y: svgY - ry * nextH, w: nextW, h: nextH });
        }

        function computeTargetBox(modeOverride, idOverride) {
          const targetMode = modeOverride || opts.mode;
          const targetId = idOverride || opts.focusId;
          let nodes = [];
          if (targetMode === "province") {
            nodes = Array.from(svgEl.querySelectorAll(`path[data-prov-id="${CSS.escape(targetId)}"]`));
          } else {
            nodes = Array.from(svgEl.querySelectorAll(`path[data-prov-region="${CSS.escape(targetId)}"]`));
          }
          if (!nodes.length) return null;
          let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
          nodes.forEach((n) => {
            try {
              const b = n.getBBox();
              if (b && b.width > 0 && b.height > 0) {
                if (b.x < minX) minX = b.x;
                if (b.y < minY) minY = b.y;
                if (b.x + b.width > maxX) maxX = b.x + b.width;
                if (b.y + b.height > maxY) maxY = b.y + b.height;
              }
            } catch {}
          });
          if (!Number.isFinite(minX)) return null;
          return { x: minX, y: minY, width: maxX - minX, height: maxY - minY };
        }

        function zoomToFocus(modeOverride, idOverride) {
          const box = computeTargetBox(modeOverride, idOverride);
          if (!box) return;
          const pad = Math.max(12, Math.max(box.width, box.height) * 0.24);
          let w = Math.max(76, box.width + pad * 2);
          let h = Math.max(76 * (MAP_BASE_H / MAP_BASE_W), box.height + pad * 2);
          const aspect = MAP_BASE_W / MAP_BASE_H;
          if (w / h > aspect) h = w / aspect;
          else w = h * aspect;
          const cx = box.x + box.width / 2;
          const cy = box.y + box.height / 2;
          animateCamTo({ x: cx - w / 2, y: cy - h / 2, w, h });
        }

        function hideTooltipImmediate() {
          clearTimeout(tooltipHideTimer);
          if (activeHoverEl) {
            activeHoverEl.classList.remove("is-hovered");
            activeHoverEl = null;
          }
          if (ttEl) {
            ttEl.classList.remove("visible");
            ttEl.setAttribute("aria-hidden", "true");
          }
        }

        function scheduleHideTooltip() {
          clearTimeout(tooltipHideTimer);
          tooltipHideTimer = setTimeout(hideTooltipImmediate, 140);
        }

        function positionTooltip(stageX, stageY) {
          if (!ttEl) return;
          const stageW = stageEl.clientWidth || 368;
          const stageH = stageEl.clientHeight || 392;
          const tw = ttEl.offsetWidth || 164;
          const th = ttEl.offsetHeight || 44;
          let tx = stageX + 12;
          let ty = stageY - th - 10;
          // Avoid overlapping the top-right zoom toolbar (width ~44px, height ~142px)
          const safeRight = (ty < 148) ? (stageW - 56) : (stageW - 8);
          if (tx + tw > safeRight) tx = stageX - tw - 12;
          if (tx < 8) tx = Math.max(8, Math.min(safeRight - tw, stageX - tw / 2));
          if (ty < 8) ty = stageY + 14;
          if (ty < 148 && tx + tw > stageW - 56) tx = Math.max(8, stageW - 56 - tw);
          if (ty + th > stageH - 8) ty = Math.max(8, stageH - th - 8);
          ttEl.style.transform = `translate3d(${Math.round(tx)}px, ${Math.round(ty)}px, 0)`;
        }

        function showTooltipFor(provId, stageX, stageY, hoveredEl) {
          if (!ttEl || !provId) return;
          clearTimeout(tooltipHideTimer);
          if (activeHoverEl && activeHoverEl !== hoveredEl) {
            activeHoverEl.classList.remove("is-hovered");
          }
          activeHoverEl = hoveredEl && hoveredEl.tagName && hoveredEl.tagName.toLowerCase() === "path" ? hoveredEl : null;
          if (activeHoverEl) activeHoverEl.classList.add("is-hovered");

          const pMeta = _provMap[provId];
          const fmProv = _fmProvById[provId];
          const regId = (pMeta && pMeta.region_id) || (fmProv && fmProv.region) || "";
          const regObj = _regById[regId];
          const pName = pMeta ? (pMeta.name[lang] || pMeta.name.vi) : provId;
          const ipaNote = pMeta && pMeta.phonetic && pMeta.phonetic.ipa ? ` · ${pMeta.phonetic.ipa}` : "";
          const regName = regObj ? (regObj.name[lang] || regObj.name.vi) : "";
          const regCol = (regObj && regObj.color) || "#7F2232";
          const cnt = getDishesForUnit(provId).length;
          ttEl.innerHTML = `
            <div class="atlas-tt-name"><span class="atlas-tt-dot" style="background:${esc(regCol)};"></span><span>${esc(pName)}</span></div>
            <div class="atlas-tt-sub">${esc(regName)}${regName ? " · " : ""}${esc(u.atlasDishUnit(cnt))}${esc(ipaNote)}</div>`;
          ttEl.classList.add("visible");
          ttEl.setAttribute("aria-hidden", "false");
          positionTooltip(stageX, stageY);
        }

        if (ttEl) {
          ttEl.addEventListener("pointerenter", () => clearTimeout(tooltipHideTimer));
          ttEl.addEventListener("pointerleave", scheduleHideTooltip);
        }

        applyCam(atlasMapCam);

        stageEl.querySelectorAll("[data-map-zoom]").forEach((btn) => {
          btn.addEventListener("click", (e) => {
            e.stopPropagation();
            const act = btn.dataset.mapZoom;
            const rect = svgEl.getBoundingClientRect();
            const cx = rect.left + rect.width / 2;
            const cy = rect.top + rect.height / 2;
            if (act === "in") animateCamTo(zoomAround(1.48, cx, cy));
            else if (act === "out") animateCamTo(zoomAround(1 / 1.48, cx, cy));
            else if (act === "focus") zoomToFocus();
            else if (act === "reset") animateCamTo({ x: 0, y: 0, w: MAP_BASE_W, h: MAP_BASE_H });
          });
        });

        svgEl.addEventListener("pointermove", (e) => {
          if (stageEl.classList.contains("is-dragging")) { hideTooltipImmediate(); return; }
          const hit = e.target && e.target.closest ? e.target.closest("[data-prov-id]") : null;
          if (!hit) { scheduleHideTooltip(); return; }
          const rect = stageEl.getBoundingClientRect();
          showTooltipFor(hit.dataset.provId, e.clientX - rect.left, e.clientY - rect.top, hit);
        });

        svgEl.addEventListener("pointerleave", scheduleHideTooltip);

        svgEl.addEventListener("focusin", (e) => {
          const hit = e.target && e.target.closest ? e.target.closest("[data-prov-id]") : null;
          if (!hit) return;
          const fmProv = _fmProvById[hit.dataset.provId];
          const rect = svgEl.getBoundingClientRect();
          let sx = rect.width / 2, sy = rect.height / 2;
          if (fmProv && Array.isArray(fmProv.pin)) {
            sx = ((fmProv.pin[0] - atlasMapCam.x) / atlasMapCam.w) * rect.width;
            sy = ((fmProv.pin[1] - atlasMapCam.y) / atlasMapCam.h) * rect.height;
          }
          showTooltipFor(hit.dataset.provId, sx, sy, hit);
        });

        svgEl.addEventListener("focusout", (e) => {
          if (!svgEl.contains(e.relatedTarget)) hideTooltipImmediate();
        });

        svgEl.addEventListener("keydown", (e) => {
          if (e.key === "Escape") { hideTooltipImmediate(); return; }
          if (e.key === "Enter" || e.key === " ") {
            const hit = e.target && e.target.closest ? e.target.closest("[data-prov-id]") : null;
            if (hit) {
              e.preventDefault();
              hit.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
            }
          }
        });

        svgEl.addEventListener("dblclick", (e) => {
          const hit = e.target && e.target.closest ? e.target.closest("[data-prov-id]") : null;
          e.preventDefault();
          if (hit) {
            if (opts.mode === "province") zoomToFocus("province", hit.dataset.provId);
            else zoomToFocus("region", hit.dataset.provRegion || opts.focusId);
          } else {
            animateCamTo(zoomAround(1.6, e.clientX, e.clientY));
          }
        });

        svgEl.addEventListener("wheel", (e) => {
          const scale = MAP_BASE_W / atlasMapCam.w;
          if (!e.ctrlKey && !e.metaKey && scale <= 1.03) return;
          e.preventDefault();
          const factor = e.deltaY < 0 ? 1.18 : 1 / 1.18;
          applyCam(zoomAround(factor, e.clientX, e.clientY));
        }, { passive: false });

        let dragState = null;
        svgEl.addEventListener("pointerdown", (e) => {
          if (e.button !== 0 && e.pointerType === "mouse") return;
          const scale = MAP_BASE_W / atlasMapCam.w;
          if (scale <= 1.03) return;
          dragState = {
            pointerId: e.pointerId, startX: e.clientX, startY: e.clientY,
            camX: atlasMapCam.x, camY: atlasMapCam.y, moved: false,
          };
        });

        svgEl.addEventListener("pointermove", (e) => {
          if (!dragState || e.pointerId !== dragState.pointerId) return;
          const dx = e.clientX - dragState.startX;
          const dy = e.clientY - dragState.startY;
          if (!dragState.moved && Math.hypot(dx, dy) > 5) {
            dragState.moved = true;
            stageEl.classList.add("is-dragging");
            hideTooltipImmediate();
            try { svgEl.setPointerCapture(e.pointerId); } catch {}
          }
          if (dragState.moved) {
            const rect = svgEl.getBoundingClientRect();
            const scaleX = atlasMapCam.w / Math.max(1, rect.width);
            const scaleY = atlasMapCam.h / Math.max(1, rect.height);
            applyCam({
              x: dragState.camX - dx * scaleX,
              y: dragState.camY - dy * scaleY,
              w: atlasMapCam.w,
              h: atlasMapCam.h,
            });
          }
        });

        const endDrag = (e) => {
          if (!dragState || e.pointerId !== dragState.pointerId) return;
          if (dragState.moved) {
            suppressClickUntil = performance.now() + 180;
            stageEl.classList.remove("is-dragging");
            try { svgEl.releasePointerCapture(e.pointerId); } catch {}
          }
          dragState = null;
        };
        svgEl.addEventListener("pointerup", endDrag);
        svgEl.addEventListener("pointercancel", endDrag);

        return {
          zoomToFocus,
          isSuppressingClick: () => performance.now() < suppressClickUntil,
        };
      }

      function bindAtlasCommonHandlers() {
        atlasShell.querySelectorAll("[data-atlas-mode]").forEach((el) => {
          el.addEventListener("click", () => {
            atlasMode = el.dataset.atlasMode;
            renderAtlas();
            updateHash();
          });
        });
      }

      if (atlasMode === "province" && allProvs.length) {
        const selPref = _provMap[atlasProvinceId] || allProvs[0];
        const activeTiered = getTieredDishesForProvinceUnit(selPref.id);
        const coveredUnits = allProvs.filter((item) => getDishesForUnit(item.id).length > 0).length;
        const covPct = Math.round((coveredUnits / Math.max(1, allProvs.length)) * 100);

        const provSvgShapes = (fm.provinces || []).map((pm) => {
          const pMeta = _provMap[pm.id];
          const cnt = getDishesForUnit(pm.id).length;
          const isSel = selPref.id === pm.id;
          let fillCol = "#EDE4D4";
          let strokeCol = "rgba(35, 61, 94, 0.44)";
          let sw = 0.65;
          if (isSel) {
            fillCol = "#7F2232";
            strokeCol = "#FBF9F4";
            sw = 1.3;
          } else if (cnt >= 2) {
            fillCol = "#6B9279";
            strokeCol = "rgba(35, 61, 94, 0.55)";
          } else if (cnt === 1) {
            fillCol = "#BBD4C4";
            strokeCol = "rgba(35, 61, 94, 0.45)";
          }
          const tipName = pMeta ? (pMeta.name[lang] || pMeta.name.vi) : pm.id;
          return `<path class="vn-prov-path vn-prov-clickable" data-select-province="${esc(pm.id)}" data-prov-id="${esc(pm.id)}" data-prov-region="${esc(pm.region || "")}" tabindex="0" role="button" aria-label="${esc(tipName)} (${cnt})" d="${pm.d}" fill="${fillCol}" stroke="${strokeCol}" stroke-width="${sw}" fill-rule="evenodd"/>`;
        }).join("");

        const selPinsSvg = (fm.provinces || [])
          .filter((pm) => pm.id === selPref.id && Array.isArray(pm.pin))
          .map((pm) => `<circle cx="${pm.pin[0]}" cy="${pm.pin[1]}" r="4.2" fill="#C99936" stroke="#FBF9F4" stroke-width="1.5" pointer-events="none"/>`)
          .join("");

        const nq = normVi(atlasProvQ.trim());
        const filteredUnits = allProvs
          .map((item) => ({
            id: item.id,
            code: item.insee_code || "",
            name: item.name[lang] || item.name.vi,
            hay: normVi(`${item.name.vi} ${item.name.fr} ${item.name.en} ${(item.phonetic && item.phonetic.ipa) || ""} ${(item.phonetic && item.phonetic.search_ascii) || ""} ${item.insee_code || ""}`),
            count: getDishesForUnit(item.id).length,
          }))
          .filter((it) => !nq || it.hay.includes(nq))
          .sort((a, b) => (b.count - a.count) || a.code.localeCompare(b.code));

        const provPillsHtml = filteredUnits.map((it) => `
          <button type="button" class="prov-pill-btn ${it.id === selPref.id ? "active" : ""} ${it.count === 0 ? "is-empty" : ""}" data-select-province="${esc(it.id)}">
            <span>${it.code ? `${esc(it.code)} ` : ""}${esc(it.name)}</span>
            <span class="prov-pill-cnt">${it.count}</span>
          </button>`).join("");

        const primaryReg = INDEX.regions.find((r) => r.id === selPref.region_id) || INDEX.regions[0];
        const headlineName = selPref.name[lang] || selPref.name.vi;
        const ipaTxt = selPref.phonetic && selPref.phonetic.ipa ? ` · ${selPref.phonetic.ipa}${selPref.phonetic.vi_read && lang === "vi" ? ` (${selPref.phonetic.vi_read})` : ""}` : "";
        const fatWineTxt = selPref.fat_wine_profile ? (selPref.fat_wine_profile[lang] || selPref.fat_wine_profile.vi || "") : "";

        const identityCardHtml = `
          <div class="prov-identity-box">
            <div class="prov-identity-tag">${esc((selPref.tagline && (selPref.tagline[lang] || selPref.tagline.vi)) || "")}</div>
            <div class="prov-identity-ing">${icoSvg("leaf", 15)}<span><strong>${esc(u.atlasProvIngLbl)}</strong> ${esc((selPref.ingredients && (selPref.ingredients[lang] || selPref.ingredients.vi)) || "")}</span></div>
            ${fatWineTxt ? `<div class="prov-identity-ing" style="margin-top:4px;">${icoSvg("wine", 15)}<span><strong>${esc(u.atlasProvDashiLbl)}</strong> ${esc(fatWineTxt)}</span></div>` : ""}
          </div>`;

        const dishesBodyHtml = renderTieredProvinceDishesHtml(activeTiered, primaryReg.name[lang] || primaryReg.name.vi);

        atlasShell.innerHTML = `
          <div class="section-head" style="align-items:flex-end;gap:12px;">
            <div>
              <h2>${esc(u.atlasHead)}</h2>
              <p>${esc(u.atlasSub)}</p>
            </div>
            ${modeBarHtml}
          </div>
          <div class="atlas-layout">
            <div class="atlas-map-card">
              <div class="atlas-map-stage" id="atlas-map-stage">
                <svg class="vn-map-svg" id="atlas-map-svg" viewBox="${atlasMapCam.x.toFixed(2)} ${atlasMapCam.y.toFixed(2)} ${atlasMapCam.w.toFixed(2)} ${atlasMapCam.h.toFixed(2)}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Bản đồ 13 Vùng Pháp (Régions + Corse)">
                  <defs>
                    <linearGradient id="seaGradP" x1="0" y1="0" x2="1" y2="1">
                      <stop offset="0%" stop-color="#E7EEF5"/>
                      <stop offset="100%" stop-color="#D1DFEB"/>
                    </linearGradient>
                  </defs>
                  <rect x="2" y="2" width="364" height="388" rx="14" fill="url(#seaGradP)" stroke="#B7C6D6" stroke-width="1.2"/>
                  <g stroke="#B4C7D8" stroke-width="0.45" stroke-dasharray="2 3" opacity="0.55">
                    <line x1="8" y1="100" x2="360" y2="100"/>
                    <line x1="8" y1="196" x2="360" y2="196"/>
                    <line x1="8" y1="292" x2="360" y2="292"/>
                    <line x1="184" y1="8" x2="184" y2="384"/>
                  </g>
                  ${renderCorseInsetFrame()}
                  ${provSvgShapes}
                  <g transform="translate(30, 362)" opacity="0.76" pointer-events="none">
                    <circle cx="0" cy="0" r="10" fill="rgba(255,255,255,0.62)" stroke="#233D5E" stroke-width="0.75"/>
                    <polygon points="0,-7 2.4,1 0,-1 -2.4,1" fill="#233D5E"/>
                    <text x="0" y="7.5" text-anchor="middle" font-size="6" font-weight="800" fill="#233D5E">N</text>
                  </g>
                  ${selPinsSvg}
                </svg>
                ${renderZoomControlsHtml()}
              </div>
              <div class="atlas-map-hint">${esc(u.atlasZoomHint)}</div>
              <div class="prov-legend-row">
                <span class="prov-legend-item"><span class="prov-legend-swatch" style="background:#7F2232;"></span>${esc(u.atlasLegendSel)}</span>
                <span class="prov-legend-item"><span class="prov-legend-swatch" style="background:#6B9279;"></span>${esc(u.atlasLegend2p)}</span>
                <span class="prov-legend-item"><span class="prov-legend-swatch" style="background:#BBD4C4;"></span>${esc(u.atlasLegend1)}</span>
                <span class="prov-legend-item"><span class="prov-legend-swatch" style="background:#EDE4D4;"></span>${esc(u.atlasLegend0)}</span>
              </div>
              <div class="prov-cov-bar">
                <div style="display:flex;justify-content:space-between;"><span>${esc(u.atlasProvCov(coveredUnits, allProvs.length))}</span><span>${covPct}%</span></div>
                <div class="prov-cov-track"><div class="prov-cov-fill" style="width:${covPct}%;"></div></div>
              </div>
              <input type="search" class="prov-search-input" id="atlas-prov-search" value="${esc(atlasProvQ)}" placeholder="${esc(u.atlasProvSearchPh)}">
              <div class="prov-pill-list" id="atlas-prov-list">${provPillsHtml}</div>
            </div>

            <div class="atlas-detail-card" style="--rc:${esc(primaryReg.color)};">
              <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:8px;">
                <h2 class="r-h2" style="margin:0;color:#7F2232;">${esc(headlineName)}<span style="font-size:14px;color:#4C5361;font-weight:600;">${esc(ipaTxt)}</span></h2>
                <span class="vol-chip">${esc(primaryReg.name[lang])} · INSEE ${esc(selPref.insee_code || "")}</span>
              </div>
              <div class="prov-meta-row">
                <button type="button" class="prov-chip-link" data-jump-region="${esc(primaryReg.id)}">${icoSvg("globe", 13)}<span>${esc(u.atlasProvViewRegion(primaryReg.name[lang]))}</span></button>
              </div>
              ${identityCardHtml}
              <div>${dishesBodyHtml}</div>
            </div>
          </div>`;

        bindAtlasCommonHandlers();
        const mapApi = bindAtlasMapInteractive({ mode: "province", focusId: selPref.id });
        atlasShell.querySelectorAll("[data-select-province]").forEach((el) => {
          el.addEventListener("click", () => {
            if (el.closest("#atlas-map-svg") && mapApi.isSuppressingClick()) return;
            atlasProvinceId = el.dataset.selectProvince;
            renderAtlas();
            updateHash();
          });
        });
        atlasShell.querySelectorAll("[data-jump-region]").forEach((el) => {
          el.addEventListener("click", () => {
            atlasRegionId = el.dataset.jumpRegion;
            atlasMode = "region";
            renderAtlas();
            updateHash();
          });
        });
        const provSearchEl = document.getElementById("atlas-prov-search");
        if (provSearchEl) {
          provSearchEl.addEventListener("input", () => {
            atlasProvQ = provSearchEl.value || "";
            const listEl = document.getElementById("atlas-prov-list");
            if (!listEl) return;
            const nq2 = normVi(atlasProvQ.trim());
            const nextUnits = allProvs
              .map((item) => ({
                id: item.id,
                code: item.insee_code || "",
                name: item.name[lang] || item.name.vi,
                hay: normVi(`${item.name.vi} ${item.name.fr} ${item.name.en} ${(item.phonetic && item.phonetic.ipa) || ""} ${(item.phonetic && item.phonetic.search_ascii) || ""} ${item.insee_code || ""}`),
                count: getDishesForUnit(item.id).length,
              }))
              .filter((it) => !nq2 || it.hay.includes(nq2))
              .sort((a, b) => (b.count - a.count) || a.code.localeCompare(b.code));
            listEl.innerHTML = nextUnits.map((it) => `
              <button type="button" class="prov-pill-btn ${it.id === selPref.id ? "active" : ""} ${it.count === 0 ? "is-empty" : ""}" data-select-province="${esc(it.id)}">
                <span>${it.code ? `${esc(it.code)} ` : ""}${esc(it.name)}</span>
                <span class="prov-pill-cnt">${it.count}</span>
              </button>`).join("");
            listEl.querySelectorAll("[data-select-province]").forEach((el) => {
              el.addEventListener("click", () => {
                atlasProvinceId = el.dataset.selectProvince;
                renderAtlas();
                updateHash();
              });
            });
          });
        }
        bindDishCardClicks(atlasShell);
        return;
      }

      const reg = INDEX.regions.find((r) => r.id === atlasRegionId) || INDEX.regions[0];
      const lm = INDEX.landmarks[reg.landmark_id] || Object.values(INDEX.landmarks)[0];
      const regionDishes = allRecs.filter((r) => r.region === reg.id);

      const pinsSvg = INDEX.regions.map((rg) => {
        const pinObj = fm.region_pins && fm.region_pins[rg.id];
        const px = Array.isArray(pinObj) ? pinObj[0] : (pinObj && pinObj.x !== undefined ? pinObj.x : ((rg.map_pin && rg.map_pin[0]) || 180));
        const py = Array.isArray(pinObj) ? pinObj[1] : (pinObj && pinObj.y !== undefined ? pinObj.y : ((rg.map_pin && rg.map_pin[1]) || 190));
        const active = rg.id === reg.id;
        return `
          <g class="map-pin-btn" data-select-region="${esc(rg.id)}" pointer-events="none">
            ${active ? `<circle cx="${px}" cy="${py}" r="12" fill="${esc(rg.color)}" opacity="0.24"/>` : ""}
            <circle cx="${px}" cy="${py}" r="${active ? 6.2 : 4.2}" fill="${esc(rg.color)}" stroke="#FFFFFF" stroke-width="1.6"/>
          </g>`;
      }).join("");

      const regPills = INDEX.regions.map((rg) => `
        <button type="button" class="reg-pill-btn ${rg.id === reg.id ? "active" : ""}" style="--rc:${esc(rg.color)};" data-select-region="${esc(rg.id)}">
          <span class="reg-dot" style="--rc:${esc(rg.color)};"></span>
          <span>${esc(rg.name[lang])}</span>
        </button>`).join("");

      const regionFills = {
        "paris-loire": { norm: "#D9E2EC", active: "#809BB8", stroke: "#233D5E" },
        "nord-ouest": { norm: "#DFECF2", active: "#89B0C6", stroke: "#3B6282" },
        "est-centre": { norm: "#F0DCE0", active: "#C47A86", stroke: "#7F2232" },
        "sud-ouest": { norm: "#F2E3DA", active: "#CE9376", stroke: "#9C4A2D" },
        "mediterranee": { norm: "#DFEAE1", active: "#8BAE93", stroke: "#4A6B54" },
      };

      const regionsMapSvg = INDEX.regions.map((rg) => {
        const provItems = Array.isArray(fm.provinces)
          ? fm.provinces.filter((pm) => pm.region === rg.id && pm.d)
          : [];
        const pal = regionFills[rg.id] || { norm: "#ECE6DC", active: "#D4C6B4", stroke: rg.color };
        const isActive = rg.id === reg.id;
        const fillCol = isActive ? pal.active : pal.norm;
        const strokeCol = isActive ? pal.stroke : "rgba(35,61,94,0.34)";
        const sw = isActive ? 0.95 : 0.55;
        const provPaths = provItems.map((pm) => {
          const pMeta = _provMap[pm.id];
          const tipName = pMeta ? (pMeta.name[lang] || pMeta.name.vi) : pm.id;
          return `<path class="vn-prov-path" data-prov-id="${esc(pm.id)}" data-prov-region="${esc(rg.id)}" tabindex="0" role="button" aria-label="${esc(tipName)}" d="${pm.d}" fill="${fillCol}" stroke="${strokeCol}" stroke-width="${sw}" fill-rule="evenodd"/>`;
        }).join("");
        return `<g class="vn-region-group ${isActive ? "active" : ""}" data-select-region="${esc(rg.id)}">${provPaths}</g>`;
      }).join("");

      const regProvsHtml = allProvs
        .filter((p) => p.region_id === reg.id)
        .map((p) => {
          const c = getDishesForUnit(p.id).length;
          return `<button type="button" class="prov-chip-link" data-open-province="${esc(p.id)}">${icoSvg("pin", 12)}<span>${esc(p.name[lang] || p.name.vi)} (${c})</span></button>`;
        }).join("");

      atlasShell.innerHTML = `
        <div class="section-head" style="align-items:flex-end;gap:12px;">
          <div>
            <h2>${esc(u.atlasHead)}</h2>
            <p>${esc(u.atlasSub)}</p>
          </div>
          ${modeBarHtml}
        </div>
        <div class="atlas-layout">
          <div class="atlas-map-card">
            <div class="atlas-map-stage" id="atlas-map-stage">
              <svg class="vn-map-svg" id="atlas-map-svg" viewBox="${atlasMapCam.x.toFixed(2)} ${atlasMapCam.y.toFixed(2)} ${atlasMapCam.w.toFixed(2)} ${atlasMapCam.h.toFixed(2)}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Bản đồ 5 Cụm và 13 Vùng Pháp">
                <defs>
                  <linearGradient id="seaGrad" x1="0" y1="0" x2="1" y2="1">
                    <stop offset="0%" stop-color="#E7EEF5"/>
                    <stop offset="100%" stop-color="#D1DFEB"/>
                  </linearGradient>
                </defs>
                <rect x="2" y="2" width="364" height="388" rx="14" fill="url(#seaGrad)" stroke="#B7C6D6" stroke-width="1.2"/>
                <g stroke="#B4C7D8" stroke-width="0.45" stroke-dasharray="2 3" opacity="0.55">
                  <line x1="8" y1="100" x2="360" y2="100"/>
                  <line x1="8" y1="196" x2="360" y2="196"/>
                  <line x1="8" y1="292" x2="360" y2="292"/>
                  <line x1="184" y1="8" x2="184" y2="384"/>
                </g>
                ${renderCorseInsetFrame()}
                ${regionsMapSvg}
                <g transform="translate(30, 362)" opacity="0.76" pointer-events="none">
                  <circle cx="0" cy="0" r="10" fill="rgba(255,255,255,0.62)" stroke="#233D5E" stroke-width="0.75"/>
                  <polygon points="0,-7 2.4,1 0,-1 -2.4,1" fill="#233D5E"/>
                  <text x="0" y="7.5" text-anchor="middle" font-size="6" font-weight="800" fill="#233D5E">N</text>
                </g>
                ${pinsSvg}
              </svg>
              ${renderZoomControlsHtml()}
            </div>
            <div class="atlas-map-hint">${esc(u.atlasZoomHint)}</div>
            <div class="vn-map-caption">${esc(u.atlasMapNote)}</div>
            <div class="region-pill-grid">${regPills}</div>
          </div>

          <div class="atlas-detail-card" style="--rc:${esc(reg.color)};">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:8px;">
              <h2 class="r-h2" style="margin:0;color:${esc(reg.color)};">${esc(reg.name[lang])}</h2>
              <span class="vol-chip">${esc(reg.climate[lang])}</span>
            </div>
            <div class="prov-meta-row">${regProvsHtml}</div>
            <div class="landmark-banner">
              <img src="${esc(lm.image)}" alt="${esc(lm.name[lang])}">
              <div class="landmark-overlay">
                <h3>${esc(lm.name[lang])}</h3>
                <p>${esc(lm.caption[lang])}</p>
              </div>
            </div>
            <div class="atlas-yy-box">
              <strong>${esc(u.atlasYyLabel)}</strong> ${esc((reg.philosophy_note || {})[lang])}
            </div>
            <div>
              <h3 class="r-mentor-name" style="margin-bottom:10px;">${esc(u.atlasDishesTitle)} (${regionDishes.length})</h3>
              <div class="search-results-grid">${renderDishCardsHtml(regionDishes, true)}</div>
            </div>
          </div>
        </div>`;

      bindAtlasCommonHandlers();
      const mapApi = bindAtlasMapInteractive({ mode: "region", focusId: reg.id });
      atlasShell.querySelectorAll("[data-select-region]").forEach((el) => {
        el.addEventListener("click", () => {
          if (el.closest("#atlas-map-svg") && mapApi.isSuppressingClick()) return;
          const wasZoomed = (MAP_BASE_W / atlasMapCam.w) > 1.03;
          atlasRegionId = el.dataset.selectRegion;
          renderAtlas();
          if (wasZoomed && !el.closest("#atlas-map-svg")) {
            const focusBtn = document.querySelector('#atlas-map-stage [data-map-zoom="focus"]');
            if (focusBtn) focusBtn.click();
          }
          updateHash();
        });
      });
      atlasShell.querySelectorAll("[data-open-province], [data-select-province]").forEach((el) => {
        el.addEventListener("click", () => {
          if (el.closest("#atlas-map-svg") && mapApi.isSuppressingClick()) return;
          atlasProvinceId = el.dataset.openProvince || el.dataset.selectProvince;
          atlasMode = "province";
          renderAtlas();
          updateHash();
        });
      });
      bindDishCardClicks(atlasShell);
    }

    function _pantryDishHay(d) {
      if (d._hay) return d._hay;
      const swapsTxt = (d.swaps || []).map((s) => `${s.vi || ""} ${s.fr || ""} ${s.en || ""}`).join(" ");
      d._hay = normVi(`${(d.title && d.title.vi) || ""} ${(d.title && d.title.fr) || ""} ${(d.title && d.title.en) || ""} ${swapsTxt}`);
      return d._hay;
    }

    function _renderPantryResultsHtml() {
      const u = UI[lang];
      const glossary = INDEX.pantryGlossary || { categories: [], entries: [] };
      const swapsList = _pantrySwapsCache || INDEX.pantrySwaps || [];
      const catMap = Object.fromEntries((glossary.categories || []).map((c) => [c.id, c]));
      const nq = normVi(pantryQ.trim());

      if (pantrySubMode === "core") {
        const allEntries = glossary.entries || [];
        const filtered = allEntries.filter((e) => {
          if (pantryCat !== "all" && e.category !== pantryCat) return false;
          if (nq) {
            const localFind = e.vn_find || {};
            const hay = normVi([
              e.name && e.name.vi, e.name && e.name.fr, e.name && e.name.en,
              e.phonetic && e.phonetic.ipa, e.phonetic && e.phonetic.vi_read, e.phonetic && e.phonetic.search_ascii,
              e.cultural_origin && e.cultural_origin.vi, e.cultural_origin && e.cultural_origin.fr, e.cultural_origin && e.cultural_origin.en,
              e.flavor_role && e.flavor_role[lang],
              e.heritage_note && e.heritage_note[lang],
              localFind && localFind[lang], e.intl_swap && e.intl_swap[lang],
              e.usage_tip && e.usage_tip[lang], ...(e.keywords || [])
            ].join(" "));
            if (!hay.includes(nq)) return false;
          }
          return true;
        });
        const countLbl = u.pantryCountLbl(filtered.length, allEntries.length);
        if (!filtered.length) {
          return { countLbl, html: `<div class="search-box-card" style="color:#3B3432;font-size:15px;">${esc(u.pantryEmpty)}</div>` };
        }
        const cards = filtered.map((e) => {
          const localFind = e.vn_find || {};
          const catObj = catMap[e.category];
          const catLbl = catObj ? (catObj[lang] || catObj.vi) : e.category;
          const originTxt = e.cultural_origin ? (e.cultural_origin[lang] || e.cultural_origin.vi || "") : "";
          const roleTxt = e.flavor_role ? (e.flavor_role[lang] || e.flavor_role.vi || "") : "";
          const heritageTxt = e.heritage_note ? (e.heritage_note[lang] || e.heritage_note.vi || "") : "";
          const ipaTxtBadge = e.phonetic && e.phonetic.ipa ? `<span class="pantry-origin-tag">${esc(e.phonetic.ipa)}${lang === "vi" && e.phonetic.vi_read ? ` · ${esc(e.phonetic.vi_read)}` : ""}</span>` : "";
          const nKws = (e.keywords || []).map((k) => normVi(k)).filter(Boolean);
          const related = swapsList.filter((d) => {
            const h = _pantryDishHay(d);
            return nKws.some((k) => h.includes(k));
          });
          related.sort((a, b) => (Number(b.ready) - Number(a.ready)) || (a.volNum - b.volNum));
          const chipsHtml = related.slice(0, 5).map((d) => {
            const label = `${d.title[lang] || d.title.vi} · ${u.volShort(d.volNum)}`;
            return d.ready
              ? `<button type="button" class="pantry-dish-chip is-ready" data-open-vol="${esc(d.volId)}" data-open-recipe="${esc(d.id)}">${esc(label)}</button>`
              : `<span class="pantry-dish-chip">${esc(label)}</span>`;
          }).join("");
          const relatedBlock = related.length
            ? `<div class="pantry-dish-row"><div class="pantry-dish-lbl">${esc(u.pantryRelated)}</div><div class="pantry-dish-chips">${chipsHtml}</div></div>`
            : "";
          return `
            <article class="pantry-card">
              <div class="pantry-card-head">
                <img src="${esc(e.icon)}" alt="${esc(e.name[lang] || e.name.vi)}" loading="lazy">
                <div>
                  <h3 class="pantry-card-title">${esc(e.name[lang] || e.name.vi)}</h3>
                  <div class="pantry-tags-row">
                    <span class="pantry-cat-tag">${esc(catLbl)}</span>
                    ${ipaTxtBadge}
                    ${originTxt ? `<span class="pantry-origin-tag">${esc(originTxt)}</span>` : ""}
                  </div>
                </div>
              </div>
              ${roleTxt ? `<div class="pantry-role-bar">${esc(roleTxt)}</div>` : ""}
              ${heritageTxt ? `<div class="pantry-swap-box heritage"><span class="pantry-swap-lbl">${esc(u.pantryHeritageLabel)}</span>${esc(heritageTxt)}</div>` : ""}
              <div class="pantry-swap-box jp">
                <span class="pantry-swap-lbl">${esc(u.pantryJpLabel)}</span>
                ${esc(localFind[lang] || localFind.vi || "")}
              </div>
              <div class="pantry-swap-box intl">
                <span class="pantry-swap-lbl">${esc(u.pantryIntlLabel)}</span>
                ${esc(e.intl_swap[lang] || e.intl_swap.vi)}
              </div>
              <div class="pantry-swap-box tip">
                <span class="pantry-swap-lbl">${esc(u.pantryTipLabel)}</span>
                ${esc(e.usage_tip[lang] || e.usage_tip.vi)}
              </div>
              ${relatedBlock}
            </article>`;
        }).join("");
        return { countLbl, html: `<div class="pantry-grid">${cards}</div>` };
      }

      const filteredDishes = swapsList.filter((d) => !nq || _pantryDishHay(d).includes(nq));
      const countLbl = u.pantryCountLbl(filteredDishes.length, swapsList.length);
      if (!filteredDishes.length) {
        return { countLbl, html: `<div class="search-box-card" style="color:#56483E;font-size:15px;">${esc(u.pantryEmpty)}</div>` };
      }
      const dishCards = filteredDishes.map((d) => {
        const openBtn = d.ready
          ? `<button type="button" class="pantry-dish-chip is-ready" data-open-vol="${esc(d.volId)}" data-open-recipe="${esc(d.id)}">${esc(u.pantryOpenRecipe)}</button>`
          : "";
        const swapLis = (d.swaps || []).map((s) => `<li>${esc(s[lang] || s.vi)}</li>`).join("");
        return `
          <article class="pantry-dish-card">
            <div class="pantry-dish-head">
              <h3 class="pantry-dish-title">${esc(d.title[lang] || d.title.vi)}</h3>
              <div class="pantry-dish-actions">
                <span class="pantry-cat-tag">${esc(u.volShort(d.volNum))}</span>
                ${openBtn}
              </div>
            </div>
            <ul class="pantry-swap-list">${swapLis}</ul>
          </article>`;
      }).join("");
      return { countLbl, html: `<div class="pantry-dish-grid">${dishCards}</div>` };
    }

    function updatePantryResults() {
      const resultsEl = document.getElementById("pantry-results");
      const countEl = document.getElementById("pantry-count");
      if (!resultsEl || !countEl) return;
      const { countLbl, html } = _renderPantryResultsHtml();
      countEl.textContent = countLbl;
      resultsEl.innerHTML = html;
      bindDishCardClicks(resultsEl);
    }

    function renderPantry() {
      const u = UI[lang];
      const glossary = INDEX.pantryGlossary || { categories: [], entries: [] };
      const swapsList = _pantrySwapsCache || INDEX.pantrySwaps || [];
      const coreCount = (glossary.entries || []).length;
      const dishCount = swapsList.length || INDEX.pantrySwapsCount || 0;
      if (!_pantrySwapsCache) {
        ensurePantrySwapsLoaded().then((loaded) => {
          if (loaded && loaded.length && viewMode === "pantry") renderPantry();
        });
      }

      const catCounts = {};
      (glossary.entries || []).forEach((e) => { catCounts[e.category] = (catCounts[e.category] || 0) + 1; });

      const catPillsHtml = (pantrySubMode === "core")
        ? `<div class="pantry-cat-pills">
             <button type="button" class="pantry-cat-pill ${pantryCat === "all" ? "active" : ""}" data-pantry-cat="all" aria-pressed="${pantryCat === "all" ? "true" : "false"}">${esc(u.pantryAllCats)} (${coreCount})</button>
             ${(glossary.categories || []).map((c) => {
               const cnt = catCounts[c.id] || 0;
               const isAct = pantryCat === c.id;
               return `<button type="button" class="pantry-cat-pill ${isAct ? "active" : ""}" data-pantry-cat="${esc(c.id)}" aria-pressed="${isAct ? "true" : "false"}">${esc(c[lang] || c.vi)} (${cnt})</button>`;
             }).join("")}
           </div>`
        : "";

      const heritageStripHtml = (pantrySubMode === "core" && Array.isArray(u.pantryPillars) && u.pantryPillars.length)
        ? `<div class="pantry-heritage-strip">
             ${u.pantryPillars.map((p) => `
               <div class="pantry-heritage-pillar">
                 <h3>${icoSvg(p.icon || "leaf", 15)}<span>${esc(p.title)}</span></h3>
                 <p>${esc(p.body)}</p>
               </div>`).join("")}
           </div>`
        : "";

      const { countLbl, html } = _renderPantryResultsHtml();

      pantryShell.innerHTML = `
        <section class="pantry-header-card">
          <div class="section-head">
            <h2>${esc(u.pantryHead)}</h2>
            <p>${esc(u.pantrySub(coreCount, dishCount))}</p>
          </div>
          ${heritageStripHtml}
          <div class="pantry-submode-bar">
            <div class="pantry-submode-group" role="tablist">
              <button type="button" class="pantry-submode-btn ${pantrySubMode === "core" ? "active" : ""}" data-pantry-sub="core" role="tab" aria-selected="${pantrySubMode === "core" ? "true" : "false"}">${esc(u.pantryTabCore(coreCount))}</button>
              <button type="button" class="pantry-submode-btn ${pantrySubMode === "byDish" ? "active" : ""}" data-pantry-sub="byDish" role="tab" aria-selected="${pantrySubMode === "byDish" ? "true" : "false"}">${esc(u.pantryTabByDish(dishCount))}</button>
            </div>
            <span class="pantry-count" id="pantry-count">${esc(countLbl)}</span>
          </div>
          <div class="pantry-toolbar">
            <input type="search" class="search-input" id="pantry-search" aria-label="${esc(u.pantrySearchPh)}" placeholder="${esc(u.pantrySearchPh)}" value="${esc(pantryQ)}">
            ${catPillsHtml}
          </div>
        </section>
        <div id="pantry-results">${html}</div>`;

      const pInput = document.getElementById("pantry-search");
      pInput.addEventListener("input", (e) => { pantryQ = e.target.value; updatePantryResults(); });
      pantryShell.querySelectorAll("[data-pantry-sub]").forEach((btn) => {
        btn.addEventListener("click", () => { pantrySubMode = btn.dataset.pantrySub; renderPantry(); });
      });
      pantryShell.querySelectorAll("[data-pantry-cat]").forEach((btn) => {
        btn.addEventListener("click", () => { pantryCat = btn.dataset.pantryCat; renderPantry(); });
      });
      bindDishCardClicks(document.getElementById("pantry-results"));
    }

    function measureMM() {
      const r = rulerEl.getBoundingClientRect();
      if (r.width > 100 && r.height > 100) { mm148Px = r.width; mm210Px = r.height; }
    }

    function playRustle() {
      if (!soundOn) return;
      try {
        const Ctx = window.AudioContext || window.webkitAudioContext;
        if (!Ctx) return;
        const ctx = new Ctx();
        const dur = 0.20;
        const buf = ctx.createBuffer(1, Math.floor(ctx.sampleRate * dur), ctx.sampleRate);
        const data = buf.getChannelData(0);
        for (let i = 0; i < data.length; i++) {
          const t = i / data.length;
          const env = Math.sin(t * Math.PI) * (1 - 0.35 * t);
          data[i] = (Math.random() * 2 - 1) * env * 0.045;
        }
        const src = ctx.createBufferSource();
        src.buffer = buf;
        const flt = ctx.createBiquadFilter();
        flt.type = "bandpass";
        flt.Q.value = 0.9;
        flt.frequency.setValueAtTime(1050, ctx.currentTime);
        flt.frequency.exponentialRampToValueAtTime(1950, ctx.currentTime + dur);
        src.connect(flt);
        flt.connect(ctx.destination);
        src.start();
      } catch (_) {}
    }

    function pageHtml(pIdx) {
      if (!B) return "";
      const spIdx = Math.floor(pIdx / 2);
      const side = (pIdx % 2 === 0) ? "left" : "right";
      const html = (B.spreads && B.spreads[lang] && B.spreads[lang][spIdx]);
      if (html === undefined) {
        const volIdSnap = B.id;
        const langSnap = lang;
        ensureSpreadLoaded(volIdSnap, langSnap, spIdx).then((loaded) => {
          if (loaded !== null && B && B.id === volIdSnap && lang === langSnap && !activeDrag && !activeAnim) {
            if (viewMode === "spread") renderRestingSpread();
            else if (viewMode === "single") renderSinglePage();
            else if (viewMode === "reader") renderReader();
          }
        });
        return `<div class="page-scaler side-${side}">${makeEndpaper("Bếp Pháp", UI[lang].loadingPage || "...")}</div>`;
      }
      return `<div class="page-scaler side-${side}">${html}</div>`;
    }

    function makeEndpaper(titleTxt, subTxt) {
      return `<div class="endpaper"><div class="endpaper-box"><h3>${esc(titleTxt)}</h3><p>${esc(subTxt)}</p></div></div>`;
    }

    const _preloadedImgPool = new Map();
    function preloadHtmlImages(html) {
      if (!html) return;
      const re = /<img[^>]+src="([^"]+)"/g;
      let m;
      while ((m = re.exec(html)) !== null) {
        const url = m[1];
        if (!url || url.startsWith("data:") || _preloadedImgPool.has(url)) continue;
        const img = new Image();
        img.decoding = "async";
        img.src = url;
        _preloadedImgPool.set(url, img);
        if (img.decode) img.decode().catch(() => {});
      }
    }

    function preloadAdjacentImages() { if (!B) return; prefetchAdjacentSpreads(); }

    function getLeftPageHtml(state) {
      const u = UI[lang];
      if (state <= 0) return null;
      if (state === 1) return makeEndpaper(u.endFrontTitle, u.endFrontSub);
      if (state >= numLeaves) return makeEndpaper(u.endBackTitle, u.endBackSub(readyCount));
      const pIdx = 2 * state - 2;
      return pIdx < totalPages ? pageHtml(pIdx) : makeEndpaper(u.endBackTitle, u.endBackSub(readyCount));
    }

    function getRightPageHtml(state) {
      if (state === 0) return pageHtml(0);
      if (state >= numLeaves) return null;
      const pIdx = 2 * state - 1;
      return pIdx < totalPages ? pageHtml(pIdx) : makeEndpaper(UI[lang].endBackTitle, UI[lang].endBackSub(readyCount));
    }

    function shiftForState(state) {
      if (state <= 0) return -0.5;
      if (state >= numLeaves) return 0.5;
      return 0;
    }

    function applyBookShift(shiftFactor) {
      bookEl.style.transform = shiftFactor === 0 ? "" : `translateX(${(shiftFactor * curPageW).toFixed(2)}px)`;
      const lPct = 0.5 + Math.max(0, -shiftFactor) * 99;
      const rPct = 0.5 + Math.max(0, shiftFactor) * 99;
      bookShadow.style.left = `${lPct.toFixed(1)}%`;
      bookShadow.style.right = `${rPct.toFixed(1)}%`;
    }

    function setSlotContent(slotEl, html) {
      if (html === null || html === undefined) {
        slotEl.innerHTML = "";
        slotEl.classList.add("empty");
      } else {
        slotEl.innerHTML = html;
        slotEl.classList.remove("empty");
      }
    }

    function renderRestingSpread() {
      if (!B) return;
      setSlotContent(slotLeft, getLeftPageHtml(currentState));
      setSlotContent(slotRight, getRightPageHtml(currentState));
      applyArtworkProtection(slotLeft);
      applyArtworkProtection(slotRight);
      spreadCurlEl.classList.remove("active");
      applyBookShift(shiftForState(currentState));
      bookGutter.classList.toggle("hidden", currentState <= 0 || currentState >= numLeaves);
      preloadAdjacentImages();
    }

    /* ===== Apple Books Curl Math Engine ===== */
    function clipRectHalfPlane(rx0, ry0, rx1, ry1, mx, my, nx, ny) {
      let poly = [[rx0, ry0], [rx1, ry0], [rx1, ry1], [rx0, ry1]];
      const inside = (p) => (p[0] - mx) * nx + (p[1] - my) * ny >= 0;
      const intersect = (a, b) => {
        const da = (a[0] - mx) * nx + (a[1] - my) * ny;
        const db = (b[0] - mx) * nx + (b[1] - my) * ny;
        const denom = da - db;
        const t = Math.abs(denom) < 1e-6 ? 0.5 : da / denom;
        return [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])];
      };
      const out = [];
      for (let i = 0; i < poly.length; i++) {
        const cur = poly[i];
        const prev = poly[(i + poly.length - 1) % poly.length];
        const curIn = inside(cur);
        const prevIn = inside(prev);
        if (curIn) {
          if (!prevIn) out.push(intersect(prev, cur));
          out.push(cur);
        } else if (prevIn) {
          out.push(intersect(prev, cur));
        }
      }
      return out;
    }

    function polyCss(pts, ox = 0, oy = 0) {
      if (!pts || pts.length < 3) return "polygon(0px 0px, 0px 0px, 0px 0px)";
      return "polygon(" + pts.map((p) => `${(p[0] - ox).toFixed(1)}px ${(p[1] - oy).toFixed(1)}px`).join(", ") + ")";
    }

    function constrainCurlPoint(px, py, W, H, spineX, cornerY) {
      let x = px, y = py;
      let dx1 = x - spineX, dy1 = y - cornerY;
      let d1 = Math.hypot(dx1, dy1);
      if (d1 > W) {
        const s = W / d1;
        x = spineX + dx1 * s; y = cornerY + dy1 * s;
      }
      const oppY = H - cornerY;
      const maxD2 = Math.hypot(W, H);
      let dx2 = x - spineX, dy2 = y - oppY;
      let d2 = Math.hypot(dx2, dy2);
      if (d2 > maxD2) {
        const s = maxD2 / d2;
        x = spineX + dx2 * s; y = oppY + dy2 * s;
        dx1 = x - spineX; dy1 = y - cornerY; d1 = Math.hypot(dx1, dy1);
        if (d1 > W) {
          const s1 = W / d1;
          x = spineX + dx1 * s1; y = cornerY + dy1 * s1;
        }
      }
      return { x, y };
    }

    function applyCurlGeometry(els, rawPx, rawPy, W, H, dir, cornerY, isSingle, startShift = 0, endShift = 0) {
      const spineX = isSingle ? 0 : W;
      const Cx = isSingle ? W : (dir === 1 ? 2 * W : 0);
      const Cy = cornerY;
      const P = constrainCurlPoint(rawPx, rawPy, W, H, spineX, cornerY);

      let dx = P.x - Cx, dy = P.y - Cy;
      let d = Math.hypot(dx, dy);
      if (d < 1.5) {
        dx = (isSingle || dir === 1) ? -1.5 : 1.5;
        dy = (cornerY === 0 ? 0.35 : -0.35);
        d = Math.hypot(dx, dy);
        P.x = Cx + dx; P.y = Cy + dy;
      }

      const nx = dx / d, ny = dy / d;
      const alpha = Math.atan2(dy, dx);
      const deg = (alpha * 180) / Math.PI;
      const mx = (Cx + P.x) * 0.5, my = (Cy + P.y) * 0.5;
      const prog = isSingle
        ? Math.max(0, Math.min(1, (W - P.x) / (2 * W)))
        : Math.max(0, Math.min(1, dir === 1 ? (2 * W - P.x) / (2 * W) : P.x / (2 * W)));
      const arch = Math.sin(Math.PI * prog);
      const offX = (isSingle || dir === -1) ? 0 : W;
      const fullW = isSingle ? W : 2 * W;
      const tallH = H * 3, halfTallY = -H * 1.5;

      const bandW = 20 + 62 * arch;
      const underPoly = clipRectHalfPlane(offX, 0, offX + W, H, mx, my, -nx, -ny);
      if (!els.under.classList.contains("hidden")) {
        els.under.style.clipPath = polyCss(underPoly, offX, 0);
      }
      if (!els.underShadow.classList.contains("hidden")) {
        els.underShadow.style.clipPath = polyCss(underPoly);
        els.underBand.style.width = `${bandW.toFixed(1)}px`;
        els.underBand.style.height = `${tallH.toFixed(1)}px`;
        els.underBand.style.transform = `translate(${mx.toFixed(2)}px, ${my.toFixed(2)}px) rotate(${deg.toFixed(2)}deg) translate(${(-bandW).toFixed(1)}px, ${halfTallY.toFixed(1)}px)`;
        els.underBand.style.opacity = (0.14 + 0.86 * arch).toFixed(3);
      }

      const frontPoly = clipRectHalfPlane(offX, 0, offX + W, H, mx, my, nx, ny);
      els.front.style.clipPath = polyCss(frontPoly, offX, 0);
      const creaseW = 10 + 14 * arch;
      els.frontCrease.style.width = `${creaseW.toFixed(1)}px`;
      els.frontCrease.style.height = `${tallH.toFixed(1)}px`;
      els.frontCrease.style.transform = `translate(${(mx - offX).toFixed(2)}px, ${my.toFixed(2)}px) rotate(${deg.toFixed(2)}deg) translate(0px, ${halfTallY.toFixed(1)}px)`;
      els.frontCrease.style.opacity = (0.20 + 0.80 * arch).toFixed(3);

      const flapPoly = clipRectHalfPlane(0, 0, fullW, H, mx, my, nx, ny);
      els.flapClip.style.clipPath = polyCss(flapPoly);
      els.flapHost.style.filter = `drop-shadow(0 ${(3 + 7 * arch).toFixed(1)}px ${(8 + 16 * arch).toFixed(1)}px rgba(14, 8, 3, ${(0.16 + 0.24 * arch).toFixed(2)}))`;

      const anchorRightEdge = !(isSingle || dir === 1);
      els.flapPage.style.transformOrigin = anchorRightEdge ? `${W.toFixed(2)}px ${cornerY.toFixed(2)}px` : `0px ${cornerY.toFixed(2)}px`;
      const tx = anchorRightEdge ? (P.x - W) : P.x;
      const ty = P.y - cornerY;
      els.flapPage.style.transform = `translate(${tx.toFixed(2)}px, ${ty.toFixed(2)}px) rotate(${(2 * deg).toFixed(2)}deg)`;

      const localMx = anchorRightEdge ? (W - 0.5 * d * Math.cos(alpha)) : (-0.5 * d * Math.cos(alpha));
      const localMy = cornerY + 0.5 * d * Math.sin(alpha);
      const cylW = Math.max(18, Math.min(78, d * 0.45));
      els.flapSheen.style.width = `${cylW.toFixed(1)}px`;
      els.flapSheen.style.height = `${tallH.toFixed(1)}px`;
      els.flapSheen.style.transform = `translate(${localMx.toFixed(2)}px, ${localMy.toFixed(2)}px) rotate(${(-deg).toFixed(2)}deg) translate(0px, ${halfTallY.toFixed(1)}px)`;
      els.flapSheen.style.opacity = (0.30 + 0.70 * arch).toFixed(3);

      if (!isSingle) applyBookShift(startShift + (endShift - startShift) * prog);
      return { P, prog };
    }

    let activeAnim = null, activeDrag = null, hoverPeek = null;

    function cancelActiveCurl(snapTarget = false) {
      if (hoverPeek && hoverPeek.raf) cancelAnimationFrame(hoverPeek.raf);
      hoverPeek = null;
      if (activeAnim) {
        cancelAnimationFrame(activeAnim.raf);
        const fn = activeAnim.onComplete;
        activeAnim = null;
        if (snapTarget && fn) fn();
      }
      activeDrag = null;
      bookEl.classList.remove("dragging");
      singleCard.classList.remove("dragging");
    }

    function setupSpreadCurl(startSt, targetSt) {
      const dir = targetSt > startSt ? 1 : -1;
      const W = curPageW, H = curPageH;
      const offX = dir === 1 ? W : 0;
      if (dir === 1) {
        setSlotContent(slotLeft, getLeftPageHtml(startSt));
        setSlotContent(slotRight, null);
      } else {
        setSlotContent(slotRight, getRightPageHtml(startSt));
        setSlotContent(slotLeft, null);
      }
      const underHtml = dir === 1 ? getRightPageHtml(targetSt) : getLeftPageHtml(targetSt);
      const frontHtml = dir === 1 ? getRightPageHtml(startSt) : getLeftPageHtml(startSt);
      const flapHtml = dir === 1 ? getLeftPageHtml(targetSt) : getRightPageHtml(targetSt);

      scEls.under.style.left = `${offX.toFixed(2)}px`;
      scEls.front.style.left = `${offX.toFixed(2)}px`;
      scEls.under.classList.toggle("hidden", underHtml === null);
      scEls.underShadow.classList.toggle("hidden", underHtml === null);
      scEls.under.innerHTML = underHtml || "";
      scEls.frontContent.innerHTML = frontHtml || "";
      scEls.flapContent.innerHTML = flapHtml || "";
      spreadCurlEl.classList.add("active");
      bookGutter.classList.toggle("hidden", startSt === 0 || targetSt === 0 || startSt === numLeaves || targetSt === numLeaves);
      return { dir, W, H, startShift: shiftForState(startSt), endShift: shiftForState(targetSt) };
    }

    function setupSingleCurl(startPg, targetPg) {
      const dir = targetPg > startPg ? 1 : -1;
      const W = curSingleW, H = curSingleH;
      const lowerPg = dir === 1 ? startPg : targetPg;
      const upperPg = dir === 1 ? targetPg : startPg;
      const lowerHtml = pageHtml(lowerPg - 1);
      const upperHtml = pageHtml(upperPg - 1);
      singleBase.innerHTML = upperHtml;
      s1Els.under.classList.add("hidden");
      s1Els.underShadow.classList.remove("hidden");
      s1Els.frontContent.innerHTML = lowerHtml;
      s1Els.flapContent.innerHTML = lowerHtml;
      singleCurlEl.classList.add("active");
      return { dir, W, H, startShift: 0, endShift: 0 };
    }

    function renderSinglePage() {
      if (!B) return;
      singleCurlEl.classList.remove("active");
      singleBase.innerHTML = pageHtml(singlePage - 1);
      applyArtworkProtection(singleBase);
      preloadAdjacentImages();
    }

    function animateSpreadTurn(targetState, startCornerY = null, fromPt = null) {
      const next = Math.max(0, Math.min(numLeaves, targetState));
      cancelActiveCurl(true);
      if (next === currentState) { renderRestingSpread(); return; }
      const startSt = fromPt ? fromPt.startSt : currentState;
      const ctx = (fromPt && fromPt.ctx) ? fromPt.ctx : setupSpreadCurl(startSt, next);
      const W = ctx.W, H = ctx.H;
      const cornerY = startCornerY !== null ? startCornerY : H;
      const startX = fromPt ? fromPt.x : (ctx.dir === 1 ? 2 * W - 2 : 2);
      const startY = fromPt ? fromPt.y : cornerY;
      const endX = ctx.dir === 1 ? 0 : 2 * W, endY = cornerY;
      const dur = reducedMotion ? 160 : (fromPt ? 320 : 540);
      const t0 = performance.now();
      playRustle();
      const commit = () => { currentState = next; singlePage = spreadStateToPage(currentState); renderRestingSpread(); renderUI(); };
      const step = (now) => {
        const rawT = Math.min(1, (now - t0) / dur);
        const e = fromPt ? (1 - Math.pow(1 - rawT, 3)) : (rawT < 0.5 ? 4 * rawT * rawT * rawT : 1 - Math.pow(-2 * rawT + 2, 3) / 2);
        const arc = (fromPt ? 0.05 : 0.16) * Math.sin(Math.PI * rawT);
        const arcDir = cornerY === 0 ? 1 : -1;
        applyCurlGeometry(scEls, startX + (endX - startX) * e, startY + (endY - startY) * e + arc * H * arcDir, W, H, ctx.dir, cornerY, false, ctx.startShift, ctx.endShift);
        if (rawT < 1) activeAnim.raf = requestAnimationFrame(step);
        else { activeAnim = null; commit(); }
      };
      activeAnim = { raf: requestAnimationFrame(step), onComplete: commit };
    }

    function animateSingleTurn(targetPage, startCornerY = null, fromPt = null) {
      const next = Math.max(1, Math.min(totalPages, targetPage));
      cancelActiveCurl(true);
      if (!fromPt && next === singlePage) { renderSinglePage(); return; }
      const startPg = fromPt ? fromPt.startPg : singlePage;
      const ctx = (fromPt && fromPt.ctx) ? fromPt.ctx : setupSingleCurl(startPg, next);
      const W = ctx.W, H = ctx.H;
      const cornerY = startCornerY !== null ? startCornerY : H;
      const startX = fromPt ? fromPt.x : (ctx.dir === 1 ? W - 2 : -W + 2);
      const startY = fromPt ? fromPt.y : cornerY;
      const endX = ctx.dir === 1 ? -W : W, endY = cornerY;
      const dur = reducedMotion ? 160 : (fromPt ? 310 : 500);
      const t0 = performance.now();
      playRustle();
      const commit = () => { singlePage = next; currentState = pageToSpreadState(singlePage); renderSinglePage(); renderUI(); };
      const step = (now) => {
        const rawT = Math.min(1, (now - t0) / dur);
        const e = fromPt ? (1 - Math.pow(1 - rawT, 3)) : (rawT < 0.5 ? 4 * rawT * rawT * rawT : 1 - Math.pow(-2 * rawT + 2, 3) / 2);
        const arc = (fromPt ? 0.05 : 0.16) * Math.sin(Math.PI * rawT);
        const arcDir = cornerY === 0 ? 1 : -1;
        applyCurlGeometry(s1Els, startX + (endX - startX) * e, startY + (endY - startY) * e + arc * H * arcDir, W, H, ctx.dir, cornerY, true, 0, 0);
        if (rawT < 1) activeAnim.raf = requestAnimationFrame(step);
        else { activeAnim = null; commit(); }
      };
      activeAnim = { raf: requestAnimationFrame(step), onComplete: commit };
    }

    function animateSpringBack(isSingle, ctx, fromX, fromY, startSt, cornerY) {
      const els = isSingle ? s1Els : scEls;
      const W = ctx.W, H = ctx.H;
      const endX = isSingle ? (ctx.dir === 1 ? W - 1.5 : -W + 1.5) : (ctx.dir === 1 ? 2 * W - 1.5 : 1.5);
      const dur = 240, t0 = performance.now();
      const finish = () => {
        if (isSingle) renderSinglePage();
        else { currentState = startSt; renderRestingSpread(); }
      };
      const step = (now) => {
        const rawT = Math.min(1, (now - t0) / dur);
        const e = 1 - Math.pow(1 - rawT, 3);
        applyCurlGeometry(els, fromX + (endX - fromX) * e, fromY + (cornerY - fromY) * e, W, H, ctx.dir, cornerY, isSingle, ctx.startShift, ctx.endShift);
        if (rawT < 1) activeAnim.raf = requestAnimationFrame(step);
        else { activeAnim = null; finish(); }
      };
      activeAnim = { raf: requestAnimationFrame(step), onComplete: finish };
    }

    function updateStageScale() {
      measureMM();
      const z = zoomLevels[zoomIdx];
      const rootStyle = document.documentElement.style;
      const sW = spreadStage.clientWidth || window.innerWidth;
      const sH = spreadStage.clientHeight || (window.innerHeight - 92);
      const padX = window.innerWidth < 680 ? 24 : 96;
      const scaleSpread = Math.max(0.24, Math.min((sW - padX) / (2 * mm148Px), (sH - 12) / mm210Px)) * z;
      curPageW = mm148Px * scaleSpread;
      curPageH = mm210Px * scaleSpread;
      rootStyle.setProperty("--s", scaleSpread.toFixed(4));
      rootStyle.setProperty("--page-w", `${curPageW.toFixed(2)}px`);
      rootStyle.setProperty("--page-h", `${curPageH.toFixed(2)}px`);

      const pW = singleStage.clientWidth || window.innerWidth;
      const pH = singleStage.clientHeight || (window.innerHeight - 92);
      const scaleSingle = Math.max(0.32, Math.min((pW - padX) / mm148Px, (pH - 12) / mm210Px)) * z;
      curSingleW = mm148Px * scaleSingle;
      curSingleH = mm210Px * scaleSingle;
      rootStyle.setProperty("--s1", scaleSingle.toFixed(4));
      rootStyle.setProperty("--single-w", `${curSingleW.toFixed(2)}px`);
      rootStyle.setProperty("--single-h", `${curSingleH.toFixed(2)}px`);
      if (viewMode === "spread" && !activeAnim && !activeDrag && !hoverPeek) {
        applyBookShift(shiftForState(currentState));
      }
    }

    function spreadStateToPage(s) {
      if (s <= 0) return 1;
      if (s === 1) return 2;
      if (s >= numLeaves) return totalPages;
      return Math.min(totalPages, 2 * s - 1);
    }

    function pageToSpreadState(p) {
      if (!B) return 0;
      if (p <= 1) return 0;
      if (p === 2) return 1;
      return Math.min(B.spreadCount || 1, Math.floor((p + 1) / 2));
    }

    function stateToSectionIndex(state) {
      if (!B) return 0;
      let best = 0;
      for (let i = 0; i < B.sections.length; i++) {
        if (B.sections[i].state <= state) best = i;
      }
      return best;
    }


    function jumpToRecipe(recId) {
      const inBook = viewMode === "spread" || viewMode === "single" || viewMode === "reader";
      if (inBook && B && recipeToSectionIdx[recId] !== undefined) {
        const targetSt = B.sections[recipeToSectionIdx[recId]].state;
        if (viewMode === "reader") goToSection(recipeToSectionIdx[recId]);
        else if (viewMode === "single") goToSinglePage(spreadStateToPage(targetSt), true);
        else goToSpread(targetSt, true);
      } else if (INDEX.recipeToVolume && INDEX.recipeToVolume[recId]) {
        openVolumeAndJump(INDEX.recipeToVolume[recId], { recipeId: recId });
      }
    }

    function getRecipePageNum(recId) {
      if (B && B.pagination && B.pagination.actual && B.pagination.actual[recId]) return B.pagination.actual[recId][0];
      if (B && B.pagination && B.pagination.planned && B.pagination.planned[recId]) return B.pagination.planned[recId][0];
      const hit = B && B.catalog.recipes.find((r) => r.id === recId);
      return hit ? (hit.planned_pages ? hit.planned_pages[0] : 1) : 1;
    }

    function renderReader() {
      if (!B) return;
      const u = UI[lang];
      const secIdx = stateToSectionIndex(currentState);
      const curSec = B.sections[secIdx];
      const prevDisabled = secIdx <= 0 ? "disabled" : "";
      const nextDisabled = secIdx >= B.sections.length - 1 ? "disabled" : "";
      const assetBase = B.assetsPrefix || "assets";

      let bodyHtml = "";
      if (curSec.type === "front" && curSec.id === "cover") {
        const cTitle = B.title[lang];
        const cSub = B.subtitle[lang];
        bodyHtml = `
          <div class="r-card r-cover-card">
            <span class="r-eyebrow">${esc(B.badge ? B.badge[lang] : "Bếp Pháp")}</span>
            <h1 class="r-h1">${esc(cTitle)}</h1>
            <p class="r-lead">${esc(cSub)}</p>
            <img class="r-cover-hero" src="${esc(B.coverImg || "assets/volumes/vol-01/cover/cover_hero_cutout.webp")}" alt="${esc(cTitle)}">
            <div class="r-cta-row">
              <button class="r-cta-btn" id="r-btn-open">${esc(u.openBook)}</button>
              <button class="r-cta-btn alt" id="r-btn-inspect-single">${esc(u.readSingle)}</button>
            </div>
          </div>`;
      } else if (curSec.type === "front" && curSec.id === "intro") {
        const intro = B.reader.intro[lang];
        const cols = intro.mentor_colors || ["#233D5E", "#4A6B54", "#7F2232"];
        const mHtml = intro.mentors.map(([mid, name, desc], idx) => {
          const m = B.mentors[mid] || B.mentors.minh || Object.values(B.mentors)[0];
          return `
            <div class="r-mentor-item" style="--mc:${cols[idx] || "#233D5E"};">
              <img src="${esc(m.avatar)}" alt="${esc(name)}">
              <div>
                <div class="r-mentor-name">${esc(name)}</div>
                <div class="r-mentor-desc">${esc(desc)}</div>
              </div>
            </div>`;
        }).join("");
        const rulesHtml = intro.rules.map(([h, d]) => `
          <div class="r-sauce-item" style="border-left-color:#233D5E;background:#F3F6FA;">
            <div class="r-sauce-head"><span>${esc(h)}</span></div>
            <div class="r-sauce-desc">${esc(d)}</div>
          </div>`).join("");
        bodyHtml = `
          <div class="r-card">
            <h1 class="r-h2">${esc(intro.heading)}</h1>
            <p class="r-lead">${esc(intro.story)}</p>
          </div>
          <div class="r-card">
            <h2 class="r-h2">${esc(intro.mentors_title)}</h2>
            <div class="r-mentor-list">${mHtml}</div>
          </div>
          <div class="r-card">
            <h2 class="r-h2">${esc(intro.rules_title)}</h2>
            ${rulesHtml}
          </div>`;
      } else if (curSec.type === "front" && curSec.id === "toc") {
        const blocks = B.chaptersOrder.map((chId) => {
          const ch = B.chapters[chId];
          const recs = B.catalog.recipes.filter((r) => r.chapter === chId);
          const rows = recs.map((r) => {
            const ready = B.readyIdsSet.has(r.id);
            const pg = getRecipePageNum(r.id);
            return `
              <button type="button" class="r-toc-row ${ready ? "is-ready" : ""}" ${ready ? `data-jump-recipe="${esc(r.id)}"` : "disabled"}>
                <span>${esc(r.title[lang] || r.title.vi)}</span>
                <span class="r-toc-meta"><span>${esc(r.season[lang])}</span><b>p.${pg}</b></span>
              </button>`;
          }).join("");
          return `
            <div class="r-toc-ch">
              <div class="r-toc-ch-head" style="background:${ch.color};">${esc(ch.title[lang])}</div>
              ${rows}
            </div>`;
        }).join("");
        bodyHtml = `
          <div class="r-card">
            <h1 class="r-h2">${esc(curSec[lang])}</h1>
            <p class="r-lead" style="margin-bottom:12px;">${esc(u.nextChNote(readyCount, totalRecipeCount))}</p>
            ${blocks}
          </div>`;
      } else if (curSec.type === "front" && curSec.id === "calendar") {
        const seasons = B.reader.seasons;
        const buttons = [`<button class="r-filter-btn ${calSeasonFilter === "all" ? "active" : ""}" data-sfilter="all">${esc(u.calAll)}</button>`]
          .concat(seasons.map((s) => `<button class="r-filter-btn ${calSeasonFilter === s.id ? "active" : ""}" data-sfilter="${s.id}">${esc(s.label[lang])}</button>`)).join("");
        const activeSeasons = calSeasonFilter === "all" ? seasons : seasons.filter((s) => s.id === calSeasonFilter);
        const cards = activeSeasons.map((s) => {
          const dishes = B.catalog.recipes.filter((r) => r.months.some((m) => s.months.includes(m)));
          const rRows = dishes.map((r) => {
            const ready = B.readyIdsSet.has(r.id);
            const pg = getRecipePageNum(r.id);
            return `
              <button type="button" class="r-toc-row ${ready ? "is-ready" : ""}" ${ready ? `data-jump-recipe="${esc(r.id)}"` : "disabled"}>
                <span>${esc(r.title[lang])}</span>
                <span class="r-toc-meta"><span>${esc(r.season[lang])}</span><b>p.${pg}</b></span>
              </button>`;
          }).join("");
          return `
            <div class="r-card">
              <div class="r-season-hero">
                <img src="${esc(s.img)}" alt="${esc(s.label[lang])}">
                <div>
                  <div class="r-mentor-name">${esc(s.label[lang])}</div>
                  <div class="r-mentor-desc">${esc(s.produce[lang])}</div>
                </div>
              </div>
              ${rRows}
            </div>`;
        }).join("");
        bodyHtml = `
          <div class="r-card">
            <h1 class="r-h2">${esc(u.calTitle)}</h1>
            <div class="r-filter-row">${buttons}</div>
          </div>
          ${cards}`;
      } else if (curSec.type === "front" && curSec.id === "pantry") {
        const pCards = B.reader.pantry.map((it) => `
          <div class="r-item-card">
            <img src="${esc(it.img)}" alt="${esc(it[lang][0])}">
            <div class="r-item-name">${esc(it[lang][0])}</div>
            <div class="r-item-desc">${esc(it[lang][1])}</div>
          </div>`).join("");
        const hCards = B.reader.herbs.map((it) => `
          <div class="r-item-card">
            <img src="${esc(it.img)}" alt="${esc(it[lang][0])}">
            <div class="r-item-name">${esc(it[lang][0])}</div>
            <div class="r-item-desc">${esc(it[lang][1])}</div>
          </div>`).join("");
        bodyHtml = `
          <div class="r-card"><h2 class="r-h2">${esc(u.pantryTitle)}</h2><div class="r-grid-2">${pCards}</div></div>
          <div class="r-card"><h2 class="r-h2">${esc(u.herbsTitle)}</h2><div class="r-grid-herbs">${hCards}</div></div>`;
      } else if (curSec.type === "front" && curSec.id === "atlas") {
        const atlas = B.reader.atlas;
        const rowsHtml = (atlas.table_rows || []).map((row) => {
          const [c1, c2, c3] = row.cols[lang];
          return `
            <div class="r-sauce-item" style="border-left-color:${esc(row.color)};background:#FAF6F0;">
              <div class="r-sauce-head"><span>${esc(c1)}</span><span style="font-size:13px;color:#56483E;">${esc(c2)}</span></div>
              <div class="r-sauce-desc">${esc(c3)}</div>
            </div>`;
        }).join("");
        const lmHtml = (atlas.landmarks || []).map((lm) => {
          const ch = B.chapters[lm.chapter_id] || {};
          const firstRid = (ch.recipes || []).find((rid) => B.readyIdsSet.has(rid));
          return `
            <div class="dish-card" ${firstRid ? `data-jump-recipe="${esc(firstRid)}"` : ""}>
              <img src="assets/${esc(lm.image)}" style="height:140px;object-fit:cover;border-radius:var(--radius-control);" alt="${esc(lm.name[lang])}">
              <div class="dish-card-title">${esc(lm.name[lang])}</div>
              <div class="dish-card-meta">${esc(lm.place[lang])} · ${esc(lm.signature[lang])}</div>
            </div>`;
        }).join("");
        bodyHtml = `
          <div class="r-card">
            <h1 class="r-h2">${esc(atlas.essay_title[lang])}</h1>
            <p class="r-lead" style="margin-bottom:14px;">${esc(atlas.essay_body[lang])}</p>
            <h3 class="r-mentor-name" style="margin-bottom:8px;">${esc(atlas.table_title[lang])}</h3>
            ${rowsHtml}
          </div>
          <div class="r-card">
            <h2 class="r-h2">${esc(atlas.right_banner[lang])}</h2>
            <div class="r-grid-2">${lmHtml}</div>
          </div>`;
      } else if (curSec.type === "chapter") {
        const ch = B.chapters[curSec.chapterId];
        const sc = ch.showcase;
        const catById = Object.fromEntries((B.catalog.recipes || []).map((x) => [x.id, x]));
        if (sc.style === "scenic_gallery") {
          const lmImg = `assets/${sc.landmark_image}`;
          const pills = ((sc.local_ingredients && sc.local_ingredients[lang]) || []).map((p) => `<span class="r-chip">${esc(p)}</span>`).join("");
          const cards = (ch.recipes || []).map((rid) => {
            if (!B.readyIdsSet.has(rid)) return "";
            const metaR = catById[rid];
            if (!metaR) return "";
            const pg = getRecipePageNum(rid);
            const noteDesc = (metaR.philosophy_note && (metaR.philosophy_note[lang] || metaR.philosophy_note.vi)) || (metaR.season && metaR.season[lang]) || "";
            return `
              <div class="r-sauce-item" style="border-left-color:${ch.color};background:#FBF8F3;cursor:pointer;" data-jump-recipe="${esc(rid)}">
                <div class="r-sauce-head"><span>${esc(metaR.title[lang] || metaR.title.vi)}</span><span style="color:${ch.color};font-size:13px;font-weight:700;">p.${pg}</span></div>
                <div class="r-sauce-desc">${esc(noteDesc)}</div>
              </div>`;
          }).join("");
          bodyHtml = `
            <div class="r-card">
              <span class="r-eyebrow" style="background:${ch.color};">${esc(sc.eyebrow[lang])}</span>
              <h1 class="r-h2">${esc((sc.title[lang] || sc.title.vi).replace(/\n/g, " "))}</h1>
              <p class="r-lead">${esc(sc.lead[lang])}</p>
              <img class="r-scenic-img" src="${esc(lmImg)}" alt="${esc(sc.landmark_name[lang])}">
              <div style="font-weight:700;margin-bottom:6px;">${esc(sc.landmark_name[lang])} · ${esc(sc.landmark_place[lang])}</div>
              <p class="r-lead" style="margin-bottom:10px;">${esc(sc.story[lang])}</p>
              <div class="r-meta-chips" style="margin-bottom:14px;">${pills}</div>
              ${cards}
            </div>`;
        } else {
          const heroRel = sc.image.startsWith("assets/") ? sc.image : `${assetBase}/${sc.image}`;
          const heroWebp = heroRel.replace(/\.png$/, ".webp");
          const itemsHtml = sc.tags.map((tag) => {
            const rid = tag.recipe_id;
            const isReady = B.readyIdsSet.has(rid);
            const pair = tag[lang] || tag.vi;
            const pg = getRecipePageNum(rid);
            return `
              <div class="r-sauce-item" style="border-left-color:${ch.color};background:#FBF8F3;cursor:pointer;" ${isReady ? `data-jump-recipe="${esc(rid)}"` : ""}>
                <div class="r-sauce-head"><span>${esc(pair[0])}</span><span style="color:${ch.color};font-size:13px;font-weight:700;">p.${pg}</span></div>
                <div class="r-sauce-desc">${esc(pair[1])}</div>
              </div>`;
          }).join("");
          const firstReadyId = (ch.recipes || []).find((rid) => B.readyIdsSet.has(rid));
          const firstMeta = firstReadyId ? catById[firstReadyId] : null;
          const ctaHtml = firstReadyId && firstMeta
            ? `<div class="r-cta-row"><button class="r-cta-btn" style="background:${ch.color};" data-jump-recipe="${esc(firstReadyId)}">${esc(u.chBtnOpen(firstMeta.title[lang] || firstMeta.title.vi))}</button></div>`
            : "";
          bodyHtml = `
            <div class="r-card">
              <span class="r-eyebrow" style="background:${ch.color};">${esc(sc.eyebrow[lang])}</span>
              <h1 class="r-h2">${esc((sc.title[lang] || sc.title.vi).replace(/\n/g, " "))}</h1>
              <p class="r-lead">${esc(sc.lead[lang])}</p>
              <img class="r-ch1-hero" src="${esc(heroWebp)}" alt="${esc(ch.title[lang])}">
              ${itemsHtml}
              ${ctaHtml}
            </div>`;
        }
      } else {
        const recId = curSec.recipeId;
        const rec = recId && B.recipesByLang[lang] ? B.recipesByLang[lang][recId] : null;
        if (!rec) {
          const targetSp = stateToSpreadIdx(curSec.state);
          const volIdSnap = B.id;
          const langSnap = lang;
          ensureSpreadLoaded(volIdSnap, langSnap, targetSp).then((loaded) => {
            if (loaded !== null && B && B.id === volIdSnap && lang === langSnap && viewMode === "reader") renderReader();
          });
          bodyHtml = `<div class="r-card" style="text-align:center;padding:36px 20px;"><p class="r-lead">${esc(u.loadingPage)}</p></div>`;
        } else {
          const ch = B.chapters[rec.chapter_id];
          const mentor = B.mentors[rec.mentor_tip.mentor_id] || B.mentors.minh || Object.values(B.mentors)[0];
          const svgs = (B.balanceSvgsByLang[lang] && B.balanceSvgsByLang[lang][recId]) || { radar: "", yy: "" };
          const diffCount = Math.max(1, Math.min(3, Number(rec.difficulty_level) || 1));
          const diffStars = Array.from({ length: 3 }, (_, idx) => icoSvg(idx < diffCount ? "star-filled" : "star-empty", 13)).join("");
          if (!checkedIngs[recId]) checkedIngs[recId] = {};

          const locAmt = (amt) => {
            if (lang === "vi" || !amt) return amt || "";
            const tbl = [
              ["vừa đủ","à goût","to taste"],["tùy thích","au choix","to taste"],["bánh xu","choux","puffs"],
              ["bánh mì","pain","bread"],["vụn bánh","chapelure","crumbs"],["râu mực","tentacules","tentacles"],
              ["thảo mộc","herbes","herbs"],["rau thơm","herbes","herbs"],["gia vị","épices","spices"],
              ["hỗn hợp","mélange","mixed"],["hạnh nhân","amandes","almonds"],["đường hạt","sucre","sugar"],
              ["dưa chua","pickles","pickles"],["phô mai","fromage","cheese"],["bát muối","bol gros sel","cup rock salt"],
              ["bộ hương","aromates","aromatics"],["bộ phết","dorure","egg wash"],["cà bi","tomates cerises","cherry tomatoes"],
              ["lòng đỏ","jaunes","yolks"],["nửa quả","demi-pièces","halves"],["ô-liu","olives","olives"],
              ["ít lá","qques feuilles","few leaves"],["quả vani","gousse vanille","vanilla bean"],
              ["lát mỏng","tranches fines","thin slices"],["lát dày","tranches épaisses","thick slices"],
              ["tấm lớn","grande pâte","large sheet"],["hộp nhỏ","petites boîtes","small tins"],
              ["bó lớn","grands bouquets","large bunches"],["bó nhỏ","petit bouquet","small bunch"],
              ["củ lớn","gros","large"],["củ nhỏ","petit","small"],["củ vừa","moyens","medium"],
              ["cây lớn","grands","large"],["ổ lớn","grand pain","large loaf"],["ổ nhỏ","petits pains","small loaves"],
              ["quả lớn","grosses pièces","large"],["chén nhỏ","petit bol","small bowl"],["mẻ nhỏ","petit lot","small batch"],
              ["nắm nhỏ","petite poignée","small handful"],["mỗi loại","chacun","each"],["hoặc","ou","or"],
              ["nhúm","pincée","pinch"],["nhánh","brins","sprigs"],["miếng","morceaux","pcs"],["chiếc","pièces","pcs"],
              ["phần","portions","servings"],["tổng","total","total"],["trái","pièces","pcs"],["quả","pièces","pcs"],
              ["tép","gousses","cloves"],["cây","tiges","stalks"],["cồi","noix","scallops"],["củ","pièces","pcs"],
              ["cái","pièces","pcs"],["con","pièces","pcs"],["bó","bouquet","bunch"],["lát","tranches","slices"],
              ["lá","feuilles","sheets"],["hộp","boîte","box"],["đùi","cuisses","legs"],["búp","pièces","heads"],
              ["bắp","chou","head"],["chai","bouteille","bottle"],["khay","plaque","tray"],["thanh","bâtons","sticks"],
              ["nắm","poignée","handful"],["nửa","moitiés","halves"],["dải","bandes","strips"],["vụn","chapelure","crumbs"],
              ["muối","sel","salt"],["nước","eau","water"],["kem","crème","cream"],["bột","farine","flour"],
              ["đĩa","assiette","plate"],["gói","sachets","packets"],["hũ","pots","jars"],["ly","verres","glasses"],
              ["lít","L","L"],["tờ","feuilles","sheets"],["ống","tubes","tubes"],["vỏ","zeste","zest"],
              ["ớt","piment","chili"],["bộ","assortiment","set"],["ổ","pain","loaf"],["đế","fond","shell"],
              ["mẻ","lot","batch"],["hạt","grains","whole"],["viên","pièces","pcs"],["giọt","gouttes","drops"],
              ["khô","sec","dry"],["sữa","lait","milk"],["khoai","p.d.t","potatoes"],["vang","vin","wine"],
              ["giấm","vinaigre","vinegar"],["dầu","huile","oil"],["bơ","beurre","butter"],["tấm","pâte","sheet"],
              ["khuôn","moule","pan"],["lớn","grand","large"],["nhỏ","petit","small"],["vừa","moyen","medium"],
            ];
            let s = String(amt);
            const k = lang === "fr" ? 1 : 2;
            const escRe = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
            for (const row of tbl) {
              const re = new RegExp("(?<![\\p{L}])" + escRe(row[0]) + "(?![\\p{L}])", "giu");
              s = s.replace(re, row[k]);
            }
            if (lang === "fr") {
              s = s.replace(/\btbsp\b/gi, "c. à s.").replace(/\btsp\b/gi, "c. à c.");
            }
            return s;
          };
          const ingHtml = rec.ingredients.map((ing, idx) => {
            const isChecked = !!checkedIngs[recId][idx];
            return `
              <label class="r-ing-row ${isChecked ? "checked" : ""}" data-ing-idx="${idx}">
                <span class="r-ing-left">
                  <input type="checkbox" ${isChecked ? "checked" : ""} data-rec="${esc(recId)}" data-idx="${idx}">
                  <span>${esc(ing[lang])}</span>
                </span>
                <span class="r-ing-amt">${esc(locAmt(ing.amount))}</span>
              </label>`;
          }).join("");

          const swapHtml = (rec.abroad_swaps || []).map((sw) => `<li>${esc(sw[lang])}</li>`).join("");
          const stepsHtml = rec.steps.map((st) => `
            <div class="r-step-card">
              <img src="${esc(st.imageDataUri || "")}" alt="Step ${st.num}">
              <div>
                <div class="r-step-top">
                  <span class="r-step-num">${st.num}</span>
                  <span class="r-step-badge">${esc(st.badge)}</span>
                </div>
                <p class="r-step-txt">${esc(st[lang])}</p>
              </div>
            </div>`).join("");
          const eatHtml = (rec.how_to_eat || []).map((e) => `<li>${esc(e[lang])}</li>`).join("");

          const subParts = [];
          if (lang !== "vi" && rec.title.vi) subParts.push(esc(rec.title.vi));
          if (rec.phonetic && rec.phonetic.ipa) subParts.push(esc(rec.phonetic.ipa));
          if (rec.phonetic && rec.phonetic.vi_read && lang === "vi") subParts.push(esc(rec.phonetic.vi_read));
          const subLineHtml = subParts.length
            ? `<div style="font-size:15px;color:#3B3432;font-weight:600;margin-bottom:4px;">${subParts.join(" · ")}</div>`
            : "";

          const bridgeTxt = rec.viet_bridge && (rec.viet_bridge[lang] || rec.viet_bridge.vi);
          const bridgeHtml = bridgeTxt
            ? `<div class="r-viet-bridge">
                 <div class="r-viet-bridge-head">${icoSvg("book", 15)}<span>${esc(u.vietBridgeTitle)}</span></div>
                 <p class="r-lead" style="margin:0;">${esc(bridgeTxt)}</p>
               </div>`
            : "";

          bodyHtml = `
            <div class="r-card r-rec-header" style="--rc:${ch.color};">
              <span class="r-eyebrow" style="background:${ch.color};">${esc(ch.title[lang])}</span>
              <h1 class="r-h1">${esc(rec.title[lang])}</h1>
              ${subLineHtml}
              <div class="r-meta-chips">
                <span class="r-chip">${esc(rec.season[lang])}</span>
                <span class="r-chip">${esc(rec.time)}</span>
                <span class="r-chip">${/[a-zA-Z\u00C0-\u1EF9]/.test(String(rec.servings)) ? esc(rec.servings) : `${esc(rec.servings)} ${esc(u.servingsUnit)}`}</span>
                <span class="r-chip">${diffStars}</span>
              </div>
              <div class="r-hero-wrap">
                <img class="r-hero-img" src="${esc(rec.heroDataUri || "")}" alt="${esc(rec.title[lang])}">
              </div>
              <div class="r-quick-tabs">
                <button type="button" class="r-quick-link" data-scroll-target="r-ing">${esc(u.jumpIng)}</button>
                <button type="button" class="r-quick-link" data-scroll-target="r-compass">${esc(u.jumpCompass)}</button>
                <button type="button" class="r-quick-link" data-scroll-target="r-steps">${esc(u.jumpSteps)}</button>
                <button type="button" class="r-quick-link" data-scroll-target="r-tip">${esc(u.jumpTip)}</button>
              </div>
            </div>

            ${bridgeHtml}

            <div class="r-card" id="r-ing">
              <h2 class="r-h2">${esc(u.ingTitle)} (${/[a-zA-Z\u00C0-\u1EF9]/.test(String(rec.servings)) ? esc(rec.servings) : `${esc(rec.servings)} ${esc(u.servingsUnit)}`})</h2>
              ${ingHtml}
              <div class="r-swap-box"><h4>${esc(u.swapsTitle)}</h4><ul>${swapHtml}</ul></div>
            </div>

            <div class="r-card r-card-warm" id="r-compass">
              <h2 class="r-h2">${esc(u.compassTitle)}</h2>
              <div class="r-compass-wrap">
                <div class="r-svg-box">${svgs.radar}</div>
                <div>
                  <div class="r-svg-box" style="margin-bottom:8px;">${svgs.yy}</div>
                  <p class="r-lead">${esc(((rec.balance && rec.balance.philosophy && rec.balance.philosophy.note) || {})[lang] || "")}</p>
                </div>
              </div>
            </div>

            <div id="r-steps">
              <h2 class="r-h2" style="padding:0 4px;">${esc(u.stepsTitle)}</h2>
              <div class="r-step-list">${stepsHtml}</div>
            </div>

            <div class="r-card r-tip-card" id="r-tip">
              <img src="${esc(mentor.avatar)}" alt="${esc(mentor.name[lang])}">
              <div>
                <h3 class="r-mentor-name">${esc(u.tipTitle)} ${esc(mentor.name[lang])}</h3>
                <p class="r-lead">${esc(rec.mentor_tip[lang])}</p>
              </div>
            </div>

            <div class="r-card">
              <h2 class="r-h2">${esc(u.eatTitle)}</h2>
              <ul class="r-eat-list">${eatHtml}</ul>
            </div>`;
        }
      }

      readerShell.innerHTML = `
        <div class="reader-nav-banner">
          <button class="r-arrow-btn" id="r-sec-prev" ${prevDisabled}>${esc(u.prevSec)}</button>
          <div class="r-sec-title">${esc(curSec[lang])}</div>
          <button class="r-arrow-btn" id="r-sec-next" ${nextDisabled}>${esc(u.nextSec)}</button>
        </div>
        ${bodyHtml}`;
      applyArtworkProtection(readerShell);
      prefetchAdjacentSpreads();

      const pBtn = document.getElementById("r-sec-prev");
      const nBtn = document.getElementById("r-sec-next");
      if (pBtn) pBtn.addEventListener("click", () => goToSection(secIdx - 1));
      if (nBtn) nBtn.addEventListener("click", () => goToSection(secIdx + 1));

      const openBtn = document.getElementById("r-btn-open");
      if (openBtn) openBtn.addEventListener("click", () => goToSection(1));
      const inspectBtn = document.getElementById("r-btn-inspect-single");
      if (inspectBtn) inspectBtn.addEventListener("click", () => setViewMode("single"));

      readerShell.querySelectorAll("[data-jump-recipe]").forEach((el) => {
        el.addEventListener("click", () => jumpToRecipe(el.dataset.jumpRecipe));
      });
      readerShell.querySelectorAll("[data-scroll-target]").forEach((el) => {
        el.addEventListener("click", () => {
          const target = document.getElementById(el.dataset.scrollTarget);
          if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
        });
      });
      readerShell.querySelectorAll("[data-sfilter]").forEach((el) => {
        el.addEventListener("click", () => { calSeasonFilter = el.dataset.sfilter; renderReader(); });
      });
      readerShell.querySelectorAll(".r-ing-left input").forEach((chk) => {
        chk.addEventListener("change", () => {
          const rId = chk.dataset.rec, idx = Number(chk.dataset.idx);
          if (!checkedIngs[rId]) checkedIngs[rId] = {};
          checkedIngs[rId][idx] = chk.checked;
          chk.closest(".r-ing-row").classList.toggle("checked", chk.checked);
        });
      });
    }

    function getActiveRecipeContext() {
      let recipeId = null;
      if (B && (viewMode === "spread" || viewMode === "single" || viewMode === "reader")) {
        const refState = viewMode === "single" ? pageToSpreadState(singlePage) : currentState;
        const secIdx = stateToSectionIndex(refState);
        const curSec = B.sections[secIdx];
        if (curSec && curSec.recipeId) recipeId = curSec.recipeId;
      }
      return { lang, viewMode, volId: activeVolId, recipeId };
    }

    function notifyCommunityContext() {
      const ctx = getActiveRecipeContext();
      try {
        window.dispatchEvent(new CustomEvent("bepphap:contextchange", { detail: ctx }));
      } catch (_) {}
    }

    window.BEP_PHAP_APP = {
      getLang: () => lang,
      setViewMode: (m) => setViewMode(m),
      openRecipe: (recId) => jumpToRecipe(recId),
      getActiveRecipeContext,
      getAllRecipes: () => INDEX.allRecipes || [],
      getRegions: () => INDEX.regions || [],
      refreshLayout: () => updateStageScale(),
      applyWatermarkConfig: (cfg) => applyWatermarkConfigLive(cfg),
    };

    function updateHash() {
      let hash = "";
      if (viewMode === "library") {
        hash = `#view=library&lang=${lang}`;
      } else if (viewMode === "atlas") {
        if (atlasMode === "province") hash = `#view=atlas&mode=province&province=${atlasProvinceId}&lang=${lang}`;
        else hash = `#view=atlas&region=${atlasRegionId}&lang=${lang}`;
      } else if (viewMode === "pantry") {
        hash = `#view=pantry&lang=${lang}`;
      } else if (viewMode === "community") {
        const curRaw = (location.hash || "").replace(/^#/, "");
        const curP = new URLSearchParams(curRaw);
        const admPart = curP.get("admin") === "1" ? "&admin=1" : "";
        hash = `#view=community&lang=${lang}${admPart}`;
      } else if (B) {
        const secIdx = stateToSectionIndex(currentState);
        const curSec = B.sections[secIdx];
        const recPart = (curSec && curSec.recipeId) ? `&recipe=${curSec.recipeId}` : "";
        hash = `#vol=${activeVolId}&lang=${lang}&view=${viewMode}&spread=${currentState}&page=${singlePage}&section=${secIdx}${recPart}`;
      }
      if (hash) {
        try { history.replaceState(null, "", hash); } catch (_) {}
      }
    }

    function renderUI() {
      const u = UI[lang];
      const inBook = viewMode === "spread" || viewMode === "single" || viewMode === "reader";
      document.documentElement.lang = lang;
      document.body.classList.toggle("lang-fr", lang === "fr");
      document.body.classList.toggle("in-book-view", inBook);
      document.body.classList.toggle("mode-library", viewMode === "library");
      document.body.classList.toggle("mode-atlas", viewMode === "atlas");
      document.body.classList.toggle("mode-pantry", viewMode === "pantry");
      document.body.classList.toggle("mode-community", viewMode === "community");
      document.body.classList.toggle("mode-reader", viewMode === "reader");
      document.body.classList.toggle("mode-spread", viewMode === "spread");
      document.body.classList.toggle("mode-single", viewMode === "single");

      populateVolumeSelect();

      const isSm = window.innerWidth < 680;
      if (inBook && B) {
        document.getElementById("ui-brand-title").textContent = (isSm || window.innerWidth < 1380) ? u.seriesShort : (B.title[lang] || u.seriesShort);
        document.getElementById("ui-brand-sub").textContent = B.subtitle[lang];
      } else {
        document.getElementById("ui-brand-title").textContent = isSm ? u.seriesShort : INDEX.series.title[lang];
        document.getElementById("ui-brand-sub").textContent = u.subSeries;
      }

      const setElText = (id, txt) => {
        const el = document.getElementById(id);
        if (el) el.textContent = txt;
      };
      setElText("btn-view-library", isSm ? u.viewLibrarySm : u.viewLibrary);
      setElText("btn-view-atlas", isSm ? u.viewAtlasSm : u.viewAtlas);
      setElText("btn-view-sauces", isSm ? u.viewSaucesSm : u.viewSauces);
      setElText("btn-view-patisserie", isSm ? u.viewPatisserieSm : u.viewPatisserie);
      setElText("btn-view-pantry", isSm ? u.viewPantrySm : u.viewPantry);
      setElText("btn-view-community", isSm ? u.viewCommunitySm : u.viewCommunity);

      const curScale = textScaleLevels[textScaleIdx] || 1;
      const curPct = Math.round(curScale * 100);
      document.documentElement.style.setProperty("--rs", String(curScale));
      const tsCtrl = document.getElementById("text-size-ctrl");
      if (tsCtrl) tsCtrl.setAttribute("aria-label", u.textSizeCtrlLabel);
      const tsDec = document.getElementById("btn-text-dec");
      if (tsDec) {
        tsDec.disabled = textScaleIdx <= 0;
        tsDec.setAttribute("aria-label", u.textDecLabel);
        tsDec.setAttribute("title", u.textDecLabel);
      }
      const tsInc = document.getElementById("btn-text-inc");
      if (tsInc) {
        tsInc.disabled = textScaleIdx >= textScaleLevels.length - 1;
        tsInc.setAttribute("aria-label", u.textIncLabel);
        tsInc.setAttribute("title", u.textIncLabel);
      }
      const tsA = document.getElementById("btn-text-a");
      if (tsA) {
        const aLbl = u.textALabel(curPct);
        tsA.classList.toggle("is-scaled", textScaleIdx !== DEFAULT_TEXT_SCALE_IDX || viewMode === "reader");
        tsA.setAttribute("aria-label", aLbl);
        tsA.setAttribute("title", aLbl);
      }
      setElText("lbl-zoom", `${Math.round(zoomLevels[zoomIdx] * 100)}%`);

      const spBtnEl = document.getElementById("btn-global-search");
      if (spBtnEl) spBtnEl.setAttribute("title", u.searchBtnTitle);
      const spIcoEl = document.getElementById("ico-global-search");
      if (spIcoEl) spIcoEl.innerHTML = icoSvg("search", 14);
      const spLblEl = document.getElementById("lbl-global-search");
      if (spLblEl) spLblEl.textContent = u.searchBtnLbl;
      const spHeadIcoEl = document.getElementById("sp-head-ico");
      if (spHeadIcoEl) spHeadIcoEl.innerHTML = icoSvg("search", 17);
      const spClearEl = document.getElementById("btn-sp-clear");
      if (spClearEl) spClearEl.textContent = lang === "fr" ? "Effacer" : (lang === "en" ? "Clear" : "Xóa");
      const spCloseEl = document.getElementById("btn-sp-close");
      if (spCloseEl) spCloseEl.innerHTML = icoSvg("close", 15);
      const spInpEl = document.getElementById("bv-spotlight-input");
      if (spInpEl) spInpEl.setAttribute("placeholder", u.spPh);
      if (spotlightOpen) {
        renderSpotlightChips();
        renderSpotlightResults();
      }

      document.querySelectorAll(".lang-switch .seg-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.lang === lang);
      });
      syncTopNavActive();

      libraryStage.classList.toggle("hidden", viewMode !== "library");
      atlasStage.classList.toggle("hidden", viewMode !== "atlas");
      pantryStage.classList.toggle("hidden", viewMode !== "pantry");
      communityStage.classList.toggle("hidden", viewMode !== "community");
      spreadStage.classList.toggle("hidden", viewMode !== "spread");
      singleStage.classList.toggle("hidden", viewMode !== "single");
      readerStage.classList.toggle("hidden", viewMode !== "reader");

      if (inBook && B) {
        btnPrev.disabled = currentState <= 0;
        btnNext.disabled = currentState >= numLeaves;
        btnSPrev.disabled = singlePage <= 1;
        btnSNext.disabled = singlePage >= totalPages;

        if (viewMode === "single") {
          pageInd.textContent = u.singleLbl(singlePage, totalPages);
        } else if (viewMode === "reader") {
          const secIdx = stateToSectionIndex(currentState);
          pageInd.textContent = B.sections[secIdx][lang];
        } else {
          if (currentState === 0) pageInd.textContent = `${u.cover} (1 / ${totalPages})`;
          else if (currentState === 1) pageInd.textContent = u.spreadLbl(1, 2, totalPages);
          else if (currentState >= numLeaves) pageInd.textContent = u.end;
          else {
            const leftP = 2 * currentState - 1;
            const rightP = Math.min(totalPages, leftP + 1);
            pageInd.textContent = u.spreadLbl(leftP, rightP, totalPages);
          }
        }

        const pills = B.navPills || B.sections;
        const activeRefState = (viewMode === "single") ? pageToSpreadState(singlePage) : currentState;
        let activePillState = pills[0] ? pills[0].state : 0;
        for (let i = 0; i < pills.length; i++) {
          if (pills[i].state <= activeRefState) activePillState = pills[i].state;
        }
        jumpBar.innerHTML = "";
        const backPill = document.createElement("button");
        backPill.className = "jump-pill";
        backPill.innerHTML = `${icoSvg("menu", 13)} <span>${esc(isSm ? u.viewLibrarySm : u.viewLibrary)}</span>`;
        backPill.addEventListener("click", () => setViewMode("library"));
        jumpBar.appendChild(backPill);

        pills.forEach((sec) => {
          const pill = document.createElement("button");
          pill.className = "jump-pill" + (sec.state === activePillState ? " active" : "");
          pill.textContent = sec[lang];
          pill.addEventListener("click", () => {
            if (viewMode === "reader") goToSection(stateToSectionIndex(sec.state));
            else if (viewMode === "single") goToSinglePage(spreadStateToPage(sec.state), true);
            else goToSpread(sec.state, true);
          });
          jumpBar.appendChild(pill);
        });
      }

      updateStageScale();
      updateHash();
      notifyCommunityContext();
    }

    async function goToSpread(target, animate = false, cornerY = null) {
      if (!B) return;
      const next = Math.max(0, Math.min(numLeaves, target));
      const targetSp = stateToSpreadIdx(next);
      await ensureSpreadLoaded(B.id, lang, targetSp);
      if (animate && viewMode === "spread" && next !== currentState) {
        animateSpreadTurn(next, cornerY);
        return;
      }
      cancelActiveCurl(false);
      currentState = next;
      singlePage = spreadStateToPage(currentState);
      renderRestingSpread();
      if (viewMode === "reader") { renderReader(); readerStage.scrollTop = 0; }
      renderUI();
    }

    async function goToSinglePage(targetPage, animate = true, cornerY = null) {
      if (!B) return;
      const next = Math.max(1, Math.min(totalPages, targetPage));
      await ensureSpreadLoaded(B.id, lang, Math.floor((next - 1) / 2));
      if (animate && viewMode === "single" && next !== singlePage) {
        animateSingleTurn(next, cornerY);
        return;
      }
      cancelActiveCurl(false);
      singlePage = next;
      currentState = pageToSpreadState(singlePage);
      renderRestingSpread();
      renderSinglePage();
      renderUI();
    }

    async function goToSection(secIdx) {
      if (!B) return;
      cancelActiveCurl(false);
      const clamped = Math.max(0, Math.min(B.sections.length - 1, secIdx));
      currentState = B.sections[clamped].state;
      singlePage = spreadStateToPage(currentState);
      await ensureSpreadLoaded(B.id, lang, stateToSpreadIdx(currentState));
      renderRestingSpread();
      renderReader();
      readerStage.scrollTop = 0;
      renderUI();
    }

    async function setViewMode(mode) {
      cancelActiveCurl(true);
      viewMode = mode;
      if (mode === "library") { renderLibrary(); renderUI(); return; }
      if (mode === "atlas") { renderAtlas(); renderUI(); return; }
      if (mode === "pantry") { renderPantry(); renderUI(); return; }
      if (mode === "community") { renderUI(); return; }
      if (!B || B.id !== activeVolId) {
        const bundle = await ensureVolumeLoaded(activeVolId);
        bindActiveVolume(bundle);
      }
      if (mode === "single") {
        singlePage = spreadStateToPage(currentState);
        await ensureSpreadLoaded(B.id, lang, Math.floor((singlePage - 1) / 2));
        renderSinglePage();
      } else if (mode === "reader") {
        currentState = B.sections[stateToSectionIndex(currentState)].state;
        await ensureSpreadLoaded(B.id, lang, stateToSpreadIdx(currentState));
        renderReader();
        readerStage.scrollTop = 0;
      } else {
        await ensureSpreadLoaded(B.id, lang, stateToSpreadIdx(currentState));
        renderRestingSpread();
      }
      renderUI();
    }

    async function setLanguage(nextLang) {
      if (!UI[nextLang]) return;
      cancelActiveCurl(true);
      lang = nextLang;
      if (viewMode === "library") renderLibrary();
      else if (viewMode === "atlas") renderAtlas();
      else if (viewMode === "pantry") renderPantry();
      else if (B) {
        const targetSp = viewMode === "single" ? Math.floor((singlePage - 1) / 2) : stateToSpreadIdx(currentState);
        await ensureSpreadLoaded(B.id, lang, targetSp);
        renderRestingSpread();
        if (viewMode === "single") renderSinglePage();
        if (viewMode === "reader") renderReader();
      }
      renderUI();
    }

    function getActiveTopNav() {
      if (viewMode === "library") {
        if (["sauces", "mother_sauce", "braise_cocotte", "confit_roast", "bistro_classic", "seafood_soup", "viet_bridge"].includes(filterCategory)) return "sauces";
        if (["patisserie", "boulangerie", "viennoiserie", "cheese_wine"].includes(filterCategory)) return "patisserie";
        return "library";
      }
      if (viewMode === "atlas") return "atlas";
      if (viewMode === "pantry") return "pantry";
      if (viewMode === "community") return "community";
      return "";
    }

    function syncTopNavActive() {
      const activeNav = getActiveTopNav();
      document.querySelectorAll(".mode-switch .seg-btn").forEach((b) => {
        const isAct = b.dataset.nav === activeNav;
        b.classList.toggle("active", isAct);
        if (isAct) b.setAttribute("aria-current", "page");
        else b.removeAttribute("aria-current");
      });
    }

    async function openTopCategory(catId) {
      homeProvinceId = "all";
      filterCategory = catId;
      filterRegion = "all";
      filterTier = "all";
      filterSeason = "all";
      searchQ = "";
      searchShowAll = true;
      await setViewMode("library");
      const card = document.querySelector(".heritage-hub-card") || document.getElementById("library-quick-search-card");
      if (card) {
        const rm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        card.scrollIntoView({ behavior: rm ? "auto" : "smooth", block: "start" });
      }
    }

    function saveTextScaleIdx() { try { localStorage.setItem(TEXT_SCALE_KEY, String(textScaleIdx)); } catch {} }
    function cycleZoom() { zoomIdx = (zoomIdx + 1) % zoomLevels.length; renderUI(); }
    function stepTextSize(delta) {
      const next = Math.max(0, Math.min(textScaleLevels.length - 1, textScaleIdx + delta));
      const changed = next !== textScaleIdx;
      textScaleIdx = next;
      saveTextScaleIdx();
      if (delta > 0 && (viewMode === "spread" || viewMode === "single")) { setViewMode("reader"); return; }
      if (changed) renderUI();
    }
    function onClickTextA() {
      if (viewMode === "spread" || viewMode === "single") { setViewMode("reader"); return; }
      textScaleIdx = textScaleIdx !== DEFAULT_TEXT_SCALE_IDX ? DEFAULT_TEXT_SCALE_IDX : Math.min(textScaleLevels.length - 1, DEFAULT_TEXT_SCALE_IDX + 1);
      saveTextScaleIdx();
      renderUI();
    }

    document.getElementById("btn-brand-home").addEventListener("click", () => {
      homeProvinceId = "all";
      filterCategory = "all";
      searchShowAll = false;
      setViewMode("library");
      if (libraryStage) libraryStage.scrollTo({ top: 0, behavior: "smooth" });
    });
    volSelectEl.addEventListener("change", (e) => openVolumeAndJump(e.target.value, { view: viewMode }));
    document.querySelectorAll(".lang-switch .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => setLanguage(btn.dataset.lang));
    });
    document.querySelectorAll(".mode-switch .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const nav = btn.dataset.nav;
        if (nav === "library") {
          homeProvinceId = "all";
          filterCategory = "all";
          searchShowAll = false;
          setViewMode("library");
          if (libraryStage) libraryStage.scrollTo({ top: 0, behavior: "smooth" });
        } else if (nav === "atlas") {
          atlasMode = "region";
          setViewMode("atlas");
        } else if (nav === "sauces" || nav === "patisserie") {
          openTopCategory(nav);
        } else if (nav === "pantry") {
          setViewMode("pantry");
        } else if (nav === "community") {
          setViewMode("community");
        }
      });
    });
    document.getElementById("btn-text-dec").addEventListener("click", () => stepTextSize(-1));
    document.getElementById("btn-text-a").addEventListener("click", onClickTextA);
    document.getElementById("btn-text-inc").addEventListener("click", () => stepTextSize(1));
    document.getElementById("btn-zoom").addEventListener("click", cycleZoom);
    document.getElementById("btn-sound").addEventListener("click", (e) => {
      soundOn = !soundOn;
      e.currentTarget.classList.toggle("active", soundOn);
      document.getElementById("ico-sound").style.opacity = soundOn ? "1" : "0.4";
    });
    btnPrev.addEventListener("click", () => goToSpread(currentState - 1, true));
    btnNext.addEventListener("click", () => goToSpread(currentState + 1, true));
    btnSPrev.addEventListener("click", () => goToSinglePage(singlePage - 1, true));
    btnSNext.addEventListener("click", () => goToSinglePage(singlePage + 1, true));

    // ===== Interactive Drag, Tap-to-Turn & Subtle Corner Hover Peek =====
    function clearHoverPeek() {
      if (!hoverPeek) return;
      if (hoverPeek.raf) cancelAnimationFrame(hoverPeek.raf);
      hoverPeek = null;
      if (!activeAnim && !activeDrag) {
        if (viewMode === "spread") renderRestingSpread();
        else if (viewMode === "single") renderSinglePage();
      }
    }

    function updateHoverPeekTarget(isSingle, dir, cornerY, W, H, tgtX, tgtY) {
      if (hoverPeek && (hoverPeek.isSingle !== isSingle || hoverPeek.dir !== dir || hoverPeek.cornerY !== cornerY)) clearHoverPeek();
      if (!hoverPeek) {
        const startSt = currentState, startPg = singlePage;
        const ctx = isSingle ? setupSingleCurl(startPg, startPg + dir) : setupSpreadCurl(startSt, startSt + dir);
        const startX = isSingle ? (dir === 1 ? W : -W) : (dir === 1 ? 2 * W : 0);
        hoverPeek = { isSingle, dir, cornerY, ctx, curX: startX, curY: cornerY, tgtX, tgtY, raf: null };
      } else {
        hoverPeek.tgtX = tgtX; hoverPeek.tgtY = tgtY;
      }
      if (!hoverPeek.raf) {
        const tick = () => {
          if (!hoverPeek || activeAnim || activeDrag) { hoverPeek = null; return; }
          hoverPeek.curX += (hoverPeek.tgtX - hoverPeek.curX) * 0.22;
          hoverPeek.curY += (hoverPeek.tgtY - hoverPeek.curY) * 0.22;
          const els = hoverPeek.isSingle ? s1Els : scEls;
          applyCurlGeometry(els, hoverPeek.curX, hoverPeek.curY, hoverPeek.ctx.W, hoverPeek.ctx.H, hoverPeek.dir, hoverPeek.cornerY, hoverPeek.isSingle, hoverPeek.ctx.startShift, hoverPeek.ctx.endShift);
          if (Math.hypot(hoverPeek.tgtX - hoverPeek.curX, hoverPeek.tgtY - hoverPeek.curY) > 0.6) hoverPeek.raf = requestAnimationFrame(tick);
          else hoverPeek.raf = null;
        };
        hoverPeek.raf = requestAnimationFrame(tick);
      }
    }

    bookEl.addEventListener("pointermove", (e) => {
      if (e.pointerType !== "mouse" || activeDrag || activeAnim || !B) return;
      const rect = bookEl.getBoundingClientRect();
      const lx = e.clientX - rect.left, ly = e.clientY - rect.top;
      const W = curPageW, H = curPageH;
      const zoneW = Math.min(82, W * 0.22), zoneH = Math.min(98, H * 0.18);
      if (currentState < numLeaves && lx > 2 * W - zoneW && lx <= 2 * W + 10) {
        if (ly >= H - zoneH) { updateHoverPeekTarget(false, 1, H, W, H, 2 * W - W * 0.14, H - H * 0.08); return; }
        if (ly <= zoneH) { updateHoverPeekTarget(false, 1, 0, W, H, 2 * W - W * 0.14, H * 0.08); return; }
      }
      if (currentState > 0 && lx >= -10 && lx < zoneW) {
        if (ly >= H - zoneH) { updateHoverPeekTarget(false, -1, H, W, H, W * 0.14, H - H * 0.08); return; }
        if (ly <= zoneH) { updateHoverPeekTarget(false, -1, 0, W, H, W * 0.14, H * 0.08); return; }
      }
      clearHoverPeek();
    });
    bookEl.addEventListener("pointerleave", clearHoverPeek);

    bookEl.addEventListener("pointerdown", (e) => {
      if ((e.button !== 0 && e.pointerType === "mouse") || !B) return;
      clearHoverPeek();
      cancelActiveCurl(true);
      const jumpEl = e.target && e.target.closest ? e.target.closest("[data-jump-recipe]") : null;
      const rect = bookEl.getBoundingClientRect();
      const lx = e.clientX - rect.left, ly = e.clientY - rect.top;
      const cornerY = ly < curPageH * 0.42 ? 0 : curPageH;
      try { bookEl.setPointerCapture(e.pointerId); } catch (_) {}
      bookEl.classList.add("dragging");
      activeDrag = {
        isSingle: false, pointerId: e.pointerId, startClientX: e.clientX, startClientY: e.clientY,
        lastClientX: e.clientX, lastTime: performance.now(), vx: 0, lx, ly, cornerY,
        jumpRecipeId: jumpEl ? jumpEl.dataset.jumpRecipe : null, moved: false, ctx: null, dir: 0, target: currentState, lastRes: null,
      };
    });

    window.addEventListener("pointermove", (e) => {
      if (!activeDrag || e.pointerId !== activeDrag.pointerId) return;
      const d = activeDrag;
      const dx = e.clientX - d.startClientX, dy = e.clientY - d.startClientY;
      const now = performance.now(), dt = Math.max(1, now - d.lastTime);
      d.vx = 0.65 * d.vx + 0.35 * ((e.clientX - d.lastClientX) / dt);
      d.lastClientX = e.clientX; d.lastTime = now;
      if (!d.moved && Math.hypot(dx, dy) > 6) {
        d.moved = true;
        if (!d.isSingle) {
          const dir = dx < 0 ? 1 : -1, target = currentState + dir;
          if (target < 0 || target > numLeaves) { d.moved = false; return; }
          d.dir = dir; d.target = target; d.startSt = currentState; d.ctx = setupSpreadCurl(currentState, target);
        } else {
          const dir = dx < 0 ? 1 : -1, target = singlePage + dir;
          if (target < 1 || target > totalPages) { d.moved = false; return; }
          d.dir = dir; d.target = target; d.startPg = singlePage; d.ctx = setupSingleCurl(singlePage, target);
        }
      }
      if (!d.moved || !d.ctx) return;
      if (!d.isSingle) {
        const rect = bookEl.getBoundingClientRect();
        d.lastRes = applyCurlGeometry(scEls, e.clientX - rect.left, e.clientY - rect.top, d.ctx.W, d.ctx.H, d.dir, d.cornerY, false, d.ctx.startShift, d.ctx.endShift);
      } else {
        const rect = singleCard.getBoundingClientRect(), W = d.ctx.W, rawLx = e.clientX - rect.left;
        const px = d.dir === 1 ? (W - (W - rawLx) * 1.45) : (2 * rawLx - W);
        d.lastRes = applyCurlGeometry(s1Els, px, e.clientY - rect.top, W, d.ctx.H, d.dir, d.cornerY, true, 0, 0);
      }
    });

    function finishDrag(e) {
      if (!activeDrag || (e.pointerId !== undefined && e.pointerId !== activeDrag.pointerId)) return;
      const d = activeDrag;
      activeDrag = null;
      bookEl.classList.remove("dragging");
      singleCard.classList.remove("dragging");
      try { (d.isSingle ? singleCard : bookEl).releasePointerCapture(d.pointerId); } catch (_) {}

      if (!d.moved || !d.ctx || !d.lastRes) {
        if (d.jumpRecipeId && recipeToSectionIdx[d.jumpRecipeId] !== undefined) { jumpToRecipe(d.jumpRecipeId); return; }
        if (!d.isSingle) {
          let dir = d.lx >= curPageW ? 1 : -1;
          if (currentState === 0) dir = 1;
          else if (currentState >= numLeaves) dir = -1;
          goToSpread(currentState + dir, true, d.cornerY);
        } else {
          const rect = singleCard.getBoundingClientRect();
          const relX = d.lx / Math.max(1, rect.width);
          goToSinglePage(singlePage + (relX < 0.35 ? -1 : 1), true, d.cornerY);
        }
        return;
      }

      const prog = d.lastRes.prog;
      const fastFlick = d.dir === 1 ? (d.vx < -0.40) : (d.vx > 0.40);
      const shouldCommit = !d.isSingle
        ? (prog >= 0.28 || fastFlick)
        : (d.dir === 1 ? (prog >= 0.28 || fastFlick) : (prog <= 0.72 || fastFlick));
      if (shouldCommit) {
        if (!d.isSingle) animateSpreadTurn(d.target, d.cornerY, { x: d.lastRes.P.x, y: d.lastRes.P.y, startSt: d.startSt, ctx: d.ctx });
        else animateSingleTurn(d.target, d.cornerY, { x: d.lastRes.P.x, y: d.lastRes.P.y, startPg: d.startPg, ctx: d.ctx });
      } else {
        animateSpringBack(d.isSingle, d.ctx, d.lastRes.P.x, d.lastRes.P.y, d.isSingle ? d.startPg : d.startSt, d.cornerY);
      }
    }
    window.addEventListener("pointerup", finishDrag);
    window.addEventListener("pointercancel", finishDrag);

    singleCard.addEventListener("pointermove", (e) => {
      if (e.pointerType !== "mouse" || activeDrag || activeAnim || !B) return;
      const rect = singleCard.getBoundingClientRect();
      const lx = e.clientX - rect.left, ly = e.clientY - rect.top;
      const W = curSingleW, H = curSingleH;
      const zoneW = Math.min(72, W * 0.20), zoneH = Math.min(92, H * 0.18);
      if (singlePage < totalPages && lx > W - zoneW && lx <= W + 10) {
        if (ly >= H - zoneH) { updateHoverPeekTarget(true, 1, H, W, H, W - W * 0.22, H - H * 0.08); return; }
        if (ly <= zoneH) { updateHoverPeekTarget(true, 1, 0, W, H, W - W * 0.22, H * 0.08); return; }
      }
      clearHoverPeek();
    });
    singleCard.addEventListener("pointerleave", clearHoverPeek);

    singleCard.addEventListener("pointerdown", (e) => {
      if ((e.button !== 0 && e.pointerType === "mouse") || !B) return;
      clearHoverPeek();
      cancelActiveCurl(true);
      const jumpEl = e.target && e.target.closest ? e.target.closest("[data-jump-recipe]") : null;
      const rect = singleCard.getBoundingClientRect();
      const lx = e.clientX - rect.left, ly = e.clientY - rect.top;
      const cornerY = ly < curSingleH * 0.42 ? 0 : curSingleH;
      try { singleCard.setPointerCapture(e.pointerId); } catch (_) {}
      singleCard.classList.add("dragging");
      activeDrag = {
        isSingle: true, pointerId: e.pointerId, startClientX: e.clientX, startClientY: e.clientY,
        lastClientX: e.clientX, lastTime: performance.now(), vx: 0, lx, ly, cornerY,
        jumpRecipeId: jumpEl ? jumpEl.dataset.jumpRecipe : null, moved: false, ctx: null, dir: 0, target: singlePage, lastRes: null,
      };
    });

    // ===== Global Spotlight Recipe & Pantry Search (Native <dialog closedby="any">) =====
    const spBackdrop = document.getElementById("bv-search-backdrop");
    const spInput = document.getElementById("bv-spotlight-input");
    const spClearBtn = document.getElementById("btn-sp-clear");
    const spCloseBtn = document.getElementById("btn-sp-close");
    const spChipsEl = document.getElementById("bv-spotlight-chips");
    const spResultsEl = document.getElementById("bv-spotlight-results");

    function renderSpotlightChips() {
      const u = UI[lang];
      const cats = (u.searchCats || []).concat([{ id: "pantry", icon: "basket", label: u.viewPantry }]);
      spChipsEl.innerHTML = cats.map((c) => `
        <button type="button" class="sp-cat-chip ${spotlightCat === c.id ? "active" : ""}" data-sp-cat="${esc(c.id)}">
          ${icoSvg(c.icon, 12)} <span>${esc(c.label)}</span>
        </button>`).join("");
      spChipsEl.querySelectorAll("[data-sp-cat]").forEach((btn) => {
        btn.addEventListener("click", () => {
          spotlightCat = btn.dataset.spCat;
          spotlightActiveIdx = 0;
          renderSpotlightChips();
          renderSpotlightResults();
          spInput.focus();
        });
      });
    }

    function renderSpotlightResults() {
      const u = UI[lang];
      const nq = normVi(spotlightQ.trim());
      spClearBtn.classList.toggle("hidden", !spotlightQ.trim());
      const volMap = Object.fromEntries(INDEX.volumes.map((v) => [v.id, v]));
      const regMap = Object.fromEntries(INDEX.regions.map((rg) => [rg.id, rg]));

      let html = "";
      const items = [];

      if (!nq && spotlightCat === "all") {
        const popTags = (u.spPopularTags || []).map((tag) =>
          `<button type="button" class="sp-suggest-btn" data-sp-tag="${esc(tag)}">${esc(tag)}</button>`
        ).join("");
        html += `<div class="sp-section-lbl">${esc(u.spPopularLbl)}</div><div class="sp-suggest-wrap">${popTags}</div>`;
      }

      if (spotlightCat !== "pantry") {
        const matchedDishes = (INDEX.allRecipes || []).filter((r) => {
          if (spotlightCat !== "all" && !recipeMatchesCategory(r, spotlightCat)) return false;
          if (!nq) return true;
          return recipeSearchHay(r).includes(nq);
        }).slice(0, nq ? 14 : 6);

        if (matchedDishes.length) {
          html += `<div class="sp-section-lbl">${esc(u.spSecDishes)} (${matchedDishes.length})</div>`;
          matchedDishes.forEach((r) => {
            const vm = volMap[r.volumeId] || { number: 1 };
            const rg = regMap[r.region];
            const title = r.title[lang] || r.title.vi;
            const ipaTxt = (r.phonetic && r.phonetic.ipa) ? `${r.phonetic.ipa} · ` : "";
            const subVi = lang !== "vi" ? `${r.title.vi} · ` : "";
            const matchedByIng = nq && !normVi(`${r.title.vi} ${r.title.fr} ${r.title.en} ${ipaTxt}`).includes(nq) && r.ingredientsText;
            const metaLine = matchedByIng
              ? `${ipaTxt}${subVi}${rg ? rg.name[lang] : ""} · ${u.matchIngLbl} ${spotlightQ.trim()}`
              : `${ipaTxt}${subVi}${rg ? rg.name[lang] : ""}${r.originPlace ? ` · ${r.originPlace[lang] || r.originPlace.vi}` : ""}`;
            const idx = items.length;
            items.push({ type: "recipe", volId: r.volumeId, recipeId: r.id });
            html += `
              <button type="button" class="sp-item ${idx === spotlightActiveIdx ? "active" : ""}" data-sp-idx="${idx}">
                <img class="sp-thumb" src="${esc(r.thumbImg)}" alt="${esc(title)}">
                <div class="sp-info">
                  <div class="sp-title">${esc(title)}</div>
                  <div class="sp-meta">${esc(metaLine)}</div>
                </div>
                <span class="sp-badge">${esc(u.volShort(vm.number))}</span>
              </button>`;
          });
        }
      }

      if (nq && (spotlightCat === "all" || spotlightCat === "pantry")) {
        const pantryEntries = (INDEX.pantryGlossary && INDEX.pantryGlossary.entries) || [];
        const matchedPantry = pantryEntries.filter((e) => {
          const lf = e.vn_find || {};
          const ph = e.phonetic ? `${e.phonetic.ipa || ""} ${e.phonetic.vi_read || ""} ${e.phonetic.search_ascii || ""}` : "";
          const hay = normVi(`${e.name.vi} ${e.name.fr} ${e.name.en} ${ph} ${(e.keywords || []).join(" ")} ${lf[lang] || ""} ${(e.intl_swap && e.intl_swap[lang]) || ""}`);
          return hay.includes(nq);
        }).slice(0, 5);
        if (matchedPantry.length) {
          html += `<div class="sp-section-lbl">${esc(u.spSecPantry)}</div>`;
          matchedPantry.forEach((e) => {
            const idx = items.length;
            const nm = e.name[lang] || e.name.vi;
            const lf = e.vn_find || {};
            items.push({ type: "pantry", query: nm });
            html += `
              <button type="button" class="sp-item ${idx === spotlightActiveIdx ? "active" : ""}" data-sp-idx="${idx}">
                <img class="sp-thumb" src="${esc(e.icon)}" alt="${esc(nm)}">
                <div class="sp-info">
                  <div class="sp-title">${esc(nm)}</div>
                  <div class="sp-meta">${esc(lf[lang] || lf.vi || "")}</div>
                </div>
                <span class="sp-badge">${esc(u.viewPantry)}</span>
              </button>`;
          });
        }
      }

      if (nq && spotlightCat === "all") {
        const plannedMatches = INDEX.volumes.filter((v) => {
          if (v.status === "ready") return false;
          const hay = normVi(`${v.title[lang] || ""} ${v.title.vi} ${(v.planned_highlights && v.planned_highlights[lang] || []).join(" ")}`);
          return hay.includes(nq);
        }).slice(0, 3);
        if (plannedMatches.length) {
          html += `<div class="sp-section-lbl">${esc(u.spSecPlanned)}</div>`;
          plannedMatches.forEach((v) => {
            const idx = items.length;
            items.push({ type: "library" });
            html += `
              <button type="button" class="sp-item ${idx === spotlightActiveIdx ? "active" : ""}" data-sp-idx="${idx}">
                <img class="sp-thumb" src="${esc(v.cover_img)}" alt="${esc(v.title[lang])}">
                <div class="sp-info">
                  <div class="sp-title">${esc(v.title[lang] || v.title.vi)}</div>
                  <div class="sp-meta">${esc(v.subtitle[lang] || v.subtitle.vi)}</div>
                </div>
                <span class="sp-badge">${esc(u.statusPlanned)}</span>
              </button>`;
          });
        }
      }

      if (!items.length && (nq || spotlightCat !== "all")) {
        html += `<div style="padding:20px 10px;text-align:center;color:#56483E;font-size:14px;">${esc(u.spNoMatch)}</div>`;
      }

      spResultsEl.innerHTML = html;
      spResultsEl.querySelectorAll("[data-sp-tag]").forEach((btn) => {
        btn.addEventListener("click", () => {
          spotlightQ = btn.dataset.spTag;
          spInput.value = spotlightQ;
          spotlightActiveIdx = 0;
          renderSpotlightResults();
          spInput.focus();
        });
      });
      spResultsEl.querySelectorAll("[data-sp-idx]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const act = items[Number(btn.dataset.spIdx)];
          if (!act) return;
          closeSpotlight();
          if (act.type === "recipe") openVolumeAndJump(act.volId, { view: window.innerWidth < 860 ? "reader" : "spread", recipeId: act.recipeId });
          else if (act.type === "pantry") { pantryQ = act.query; setViewMode("pantry"); }
          else setViewMode("library");
        });
      });
    }

    function openSpotlight(initialQuery = "") {
      spotlightOpen = true;
      spotlightActiveIdx = 0;
      if (initialQuery) spotlightQ = initialQuery;
      spInput.value = spotlightQ;
      renderSpotlightChips();
      renderSpotlightResults();
      if (typeof spBackdrop.showModal === "function") {
        if (!spBackdrop.open) spBackdrop.showModal();
      } else {
        spBackdrop.setAttribute("open", "");
      }
      setTimeout(() => spInput.focus(), 20);
    }

    function closeSpotlight() {
      spotlightOpen = false;
      if (typeof spBackdrop.close === "function") {
        if (spBackdrop.open) spBackdrop.close();
      } else {
        spBackdrop.removeAttribute("open");
      }
    }

    document.getElementById("btn-global-search").addEventListener("click", () => openSpotlight());
    spCloseBtn.addEventListener("click", closeSpotlight);
    spClearBtn.addEventListener("click", () => {
      spotlightQ = ""; spInput.value = ""; spotlightActiveIdx = 0;
      renderSpotlightResults(); spInput.focus();
    });
    spBackdrop.addEventListener("close", () => { spotlightOpen = false; });
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      spBackdrop.addEventListener("click", (e) => {
        if (e.target === spBackdrop) closeSpotlight();
      });
    }
    spInput.addEventListener("input", () => {
      spotlightQ = spInput.value; spotlightActiveIdx = 0; renderSpotlightResults();
    });

    window.addEventListener("keydown", (e) => {
      const ae = document.activeElement;
      const inEditable = ae && (ae.tagName === "INPUT" || ae.tagName === "TEXTAREA" || ae.tagName === "SELECT" || ae.isContentEditable);

      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (spotlightOpen) spInput.focus();
        else openSpotlight();
        return;
      }
      if (e.key === "/" && !inEditable && !spotlightOpen) {
        e.preventDefault();
        openSpotlight();
        return;
      }
      if (spotlightOpen) {
        const spBtns = Array.from(spResultsEl.querySelectorAll("[data-sp-idx]"));
        if (e.key === "Escape") { e.preventDefault(); closeSpotlight(); return; }
        if (e.key === "ArrowDown" && spBtns.length) {
          e.preventDefault();
          spotlightActiveIdx = (spotlightActiveIdx + 1) % spBtns.length;
          spBtns.forEach((b, i) => b.classList.toggle("active", i === spotlightActiveIdx));
          spBtns[spotlightActiveIdx].scrollIntoView({ block: "nearest" });
          return;
        }
        if (e.key === "ArrowUp" && spBtns.length) {
          e.preventDefault();
          spotlightActiveIdx = (spotlightActiveIdx - 1 + spBtns.length) % spBtns.length;
          spBtns.forEach((b, i) => b.classList.toggle("active", i === spotlightActiveIdx));
          spBtns[spotlightActiveIdx].scrollIntoView({ block: "nearest" });
          return;
        }
        if (e.key === "Enter" && spBtns.length) {
          e.preventDefault();
          const chosen = spBtns[Math.min(spotlightActiveIdx, spBtns.length - 1)];
          if (chosen) chosen.click();
          return;
        }
        return;
      }

      if (inEditable) return;
      if (viewMode === "spread" && B) {
        if (e.key === "ArrowRight") goToSpread(currentState + 1, true);
        if (e.key === "ArrowLeft") goToSpread(currentState - 1, true);
      } else if (viewMode === "single" && B) {
        if (e.key === "ArrowRight") goToSinglePage(singlePage + 1, true);
        if (e.key === "ArrowLeft") goToSinglePage(singlePage - 1, true);
      }
    });

    window.__previewCurl = (mode = "spread", t = 0.40) => {
      if (!B) return null;
      clearHoverPeek();
      cancelActiveCurl(false);
      const frac = Math.max(0.05, Math.min(0.95, t));
      if (mode === "single") {
        const target = singlePage < totalPages ? singlePage + 1 : Math.max(1, singlePage - 1);
        const ctx = setupSingleCurl(singlePage, target);
        const W = ctx.W, H = ctx.H, cornerY = H;
        const px = ctx.dir === 1 ? (W - 2 * W * frac) : (-W + 2 * W * frac);
        const py = cornerY - Math.sin(Math.PI * frac) * 0.16 * H;
        return applyCurlGeometry(s1Els, px, py, W, H, ctx.dir, cornerY, true, 0, 0);
      }
      const target = currentState < numLeaves ? currentState + 1 : Math.max(0, currentState - 1);
      const ctx = setupSpreadCurl(currentState, target);
      const W = ctx.W, H = ctx.H, cornerY = H;
      const px = ctx.dir === 1 ? (2 * W * (1 - frac)) : (2 * W * frac);
      const py = cornerY - Math.sin(Math.PI * frac) * 0.16 * H;
      return applyCurlGeometry(scEls, px, py, W, H, ctx.dir, cornerY, false, ctx.startShift, ctx.endShift);
    };

    window.addEventListener("resize", () => renderUI());

    async function applyRouteFromHash() {
      const raw = (location.hash || "").replace(/^#/, "");
      if (!raw) {
        viewMode = "library";
        renderLibrary();
        renderUI();
        return;
      }
      const params = new URLSearchParams(raw);
      const hLang = params.get("lang");
      if (hLang && UI[hLang]) lang = hLang;

      const hView = params.get("view");
      const hVol = params.get("vol");
      const hRegion = params.get("region");
      const hAtlasMode = params.get("mode");
      const hProvince = params.get("province");
      const hRecipe = params.get("recipe");
      const hSection = params.get("section");
      const hSpread = params.get("spread");
      const hPage = params.get("page");

      if (hView === "library") {
        viewMode = "library";
        renderLibrary();
        renderUI();
        return;
      }
      if (hView === "sauces" || hView === "patisserie") {
        filterCategory = hView;
        viewMode = "library";
        renderLibrary();
        renderUI();
        return;
      }
      if (hView === "atlas") {
        if (hRegion && INDEX.regions.some((r) => r.id === hRegion)) atlasRegionId = hRegion;
        if (hAtlasMode === "province" || hProvince) {
          atlasMode = "province";
          if (hProvince && _provMap[hProvince]) atlasProvinceId = hProvince;
        } else {
          atlasMode = "region";
        }
        viewMode = "atlas";
        renderAtlas();
        renderUI();
        return;
      }
      if (hView === "pantry") { viewMode = "pantry"; renderPantry(); renderUI(); return; }
      if (hView === "community") { viewMode = "community"; renderUI(); return; }

      let targetVol = hVol || (hRecipe && INDEX.recipeToVolume[hRecipe]) || activeVolId || "vol-01";
      const bundle = await ensureVolumeLoaded(targetVol);
      bindActiveVolume(bundle);

      if (hView === "spread" || hView === "single" || hView === "reader") viewMode = hView;
      else viewMode = window.innerWidth < 860 ? "reader" : "spread";

      if (hPage && hView === "single") {
        singlePage = Math.max(1, Math.min(totalPages, Number(hPage)));
        currentState = pageToSpreadState(singlePage);
      } else if (hRecipe && recipeToSectionIdx[hRecipe] !== undefined) {
        currentState = B.sections[recipeToSectionIdx[hRecipe]].state;
        singlePage = spreadStateToPage(currentState);
      } else if (hPage) {
        singlePage = Math.max(1, Math.min(totalPages, Number(hPage)));
        currentState = pageToSpreadState(singlePage);
      } else if (hSpread !== null) {
        currentState = Math.max(0, Math.min(numLeaves, Number(hSpread)));
        singlePage = spreadStateToPage(currentState);
      } else if (hSection !== null) {
        const sIdx = Math.max(0, Math.min(B.sections.length - 1, Number(hSection)));
        currentState = B.sections[sIdx].state;
        singlePage = spreadStateToPage(currentState);
      } else {
        currentState = 0;
        singlePage = 1;
      }

      const targetSp = viewMode === "single" ? Math.floor((singlePage - 1) / 2) : stateToSpreadIdx(currentState);
      await ensureSpreadLoaded(B.id, lang, targetSp);

      renderRestingSpread();
      if (viewMode === "single") renderSinglePage();
      if (viewMode === "reader") renderReader();
      renderUI();
    }

    window.addEventListener("hashchange", () => {
      cancelActiveCurl(false);
      applyRouteFromHash();
    });

    loadContentConfig();
    applyRouteFromHash();
  </script>
  <script defer src="community/community.js"></script>
</body>
</html>
'''
    return html_doc.replace("__FAVICON_URI__", favicon_uri)


def _build_single_volume(
    vol_meta: dict,
    enc_cfg: dict,
    mentors: dict,
    web_dir: Path,
    vault_dir: Path,
    draft: bool = False,
) -> tuple[dict, list[dict]]:
    """Pack private per-spread vault shards (with inlined WebPs) and metadata for one ready volume."""
    vol_id = vol_meta["id"]
    vp = resolve_volume_paths(vol_id)
    config = json.loads(vp["config_path"].read_text(encoding="utf-8"))
    catalog = json.loads((vp["data_root"] / "catalog.json").read_text(encoding="utf-8"))
    chapters = {}
    for ch_id in config["chapters_order"]:
        ch_path = vp["data_root"] / "chapters" / f"{ch_id}.json"
        if ch_path.exists():
            chapters[ch_id] = json.loads(ch_path.read_text(encoding="utf-8"))

    assets_rel = f"assets/volumes/{vol_id}"

    spreads = {}
    for lang in ("vi", "fr", "en"):
        canvases, _ = collect_canvases(
            config, chapters, mentors, catalog, assets_uri=assets_rel, lang=lang, only_slug=None,
            asset_ext=".webp", data_root=vp["data_root"], assets_root=vp["assets_root"],
            shared_assets_uri="assets", shared_assets_root=ROOT / "assets",
        )
        spreads[lang] = canvases

    pagination = compute_book_pagination(
        config, chapters, catalog, root=ROOT,
        data_root=vp["data_root"], assets_root=vp["assets_root"], shared_assets_root=ROOT / "assets",
    )

    has_atlas = bool(config.get("atlas_spread"))
    sections = [
        {"state": 0, "type": "front", "id": "cover", "vi": "Bìa sách", "fr": "Couverture", "en": "Cover"},
        {"state": 2, "type": "front", "id": "intro", "vi": "Triết lý & Cố vấn", "fr": "Terroir & Mentors", "en": "Philosophy"},
        {"state": 3, "type": "front", "id": "toc", "vi": "Mục lục", "fr": "Sommaire", "en": "Contents"},
        {"state": 4, "type": "front", "id": "calendar", "vi": "Lịch Mùa Terroir", "fr": "Saisons & Terroir", "en": "French Seasons"},
        (
            {"state": 5, "type": "front", "id": "atlas", "vi": "5 Nốt & Danh Thắng", "fr": "5 Notes & Terroirs", "en": "5 Notes & Landmarks"}
            if has_atlas
            else {"state": 5, "type": "front", "id": "pantry", "vi": "Tủ Gia Vị Pháp", "fr": "Garde-Manger", "en": "French Pantry"}
        ),
    ]
    nav_pills = [dict(s) for s in sections]
    recipes_raw = {}
    balance_svgs = {}
    index_recipes = []
    philosophy_notes = {}

    state_cursor = 6
    for ch_id in config["chapters_order"]:
        ch = chapters.get(ch_id)
        if not ch:
            continue
        if ch_id in pagination["chapter_pages"]:
            lbl = ch.get("pill_label") or ch["title"]
            sec_entry = {
                "state": state_cursor,
                "type": "chapter",
                "chapterId": ch_id,
                "vi": lbl["vi"],
                "fr": lbl["fr"],
                "en": lbl["en"],
            }
            sections.append(sec_entry)
            nav_pills.append(dict(sec_entry))
            state_cursor += 1
        for r_id in ch.get("recipes", []):
            r_path = vp["data_root"] / "recipes" / f"{r_id}.json"
            if not r_path.exists():
                continue
            rec = json.loads(r_path.read_text(encoding="utf-8"))
            recipes_raw[r_id] = rec
            bal_obj = rec.get("balance") or {}
            bal_phil = bal_obj.get("philosophy") or {}
            philosophy_notes[r_id] = bal_phil.get("note", {})
            balance_svgs[r_id] = {}
            for lang in ("vi", "fr", "en"):
                balance_svgs[r_id][lang] = {
                    "radar": render_five_flavors_radar(bal_obj["five_flavors"], accent_color=ch["color"], lang=lang),
                    "yy": render_french_table_bar(bal_phil, accent_color=ch["color"], lang=lang),
                }
            sections.append({
                "state": state_cursor,
                "type": "recipe",
                "recipeId": r_id,
                "chapterId": ch_id,
                "vi": rec["title"]["vi"],
                "fr": rec["title"]["fr"],
                "en": rec["title"]["en"],
            })
            state_cursor += 1

            reg_code = rec.get("region_code") or "paris-loire"
            tier = rec.get("heritage_tier") or "folk"
            reg_ids = rec.get("region_ids") or []
            reg_share_ids = rec.get("regional_region_ids") or []
            index_recipes.append({
                "id": r_id,
                "volumeId": vol_id,
                "chapterId": ch_id,
                "category": _classify_dish_category(vol_id, ch_id, r_id, rec),
                "heritageTags": rec.get("heritage_tags") or [],
                "vietBridge": rec.get("viet_bridge") or None,
                "region": reg_code,
                "provinceIds": reg_ids,
                "regionalProvinceIds": reg_share_ids,
                "provinceScope": rec.get("province_scope") or "regional",
                "heritageTier": tier,
                "seasonCode": (rec.get("season") or {}).get("code", "all"),
                "months": (rec.get("season") or {}).get("months", list(range(1, 13))),
                "season": {k: rec["season"][k] for k in ("vi", "fr", "en")},
                "title": rec["title"],
                "phonetic": rec.get("phonetic") or {},
                "originPlace": rec.get("origin_place") or rec["region"],
                "ingredientsText": _compact_search_keywords(rec.get("ingredients", [])),
                "thumbImg": f"assets/thumbs/{vol_id}/{r_id}.webp",
            })

    catalog_meta = json.loads(json.dumps(catalog))
    for entry in catalog_meta.get("recipes", []):
        if isinstance(entry, dict) and entry.get("id") in philosophy_notes:
            entry["philosophy_note"] = philosophy_notes[entry["id"]]

    vol_meta_payload = {
        "id": vol_id,
        "number": vol_meta["number"],
        "assetsPrefix": assets_rel,
        "badge": vol_meta["badge"],
        "coverImg": _webp_rel(vol_meta["cover_img"]),
        "title": config["title"],
        "subtitle": config["subtitle"],
        "chaptersOrder": config["chapters_order"],
        "chapters": _rewrite_exts(chapters),
        "mentors": _rewrite_exts(mentors),
        "catalog": catalog_meta,
        "pagination": {
            "actual": pagination["actual_pages"],
            "chapter": pagination["chapter_pages"],
            "planned": pagination["planned_pages"],
            "readyIds": sorted(pagination["ready_ids"]),
        },
        "sections": sections,
        "navPills": nav_pills,
        "spreadCount": len(spreads["vi"]),
        "reader": _build_dynamic_reader_content(config),
    }
    meta_json = json.dumps(vol_meta_payload, ensure_ascii=False)
    missing_meta_assets = sorted({
        m for m in ASSET_SRC_RE.findall(meta_json)
        if not (web_dir / m).exists()
    })
    if missing_meta_assets and not draft:
        raise RuntimeError(f"[{vol_id}] Missing public WebP assets referenced in meta.json: {missing_meta_assets}")

    out_meta_dir = vault_dir / "v1" / "volumes" / vol_id
    out_meta_dir.mkdir(parents=True, exist_ok=True)
    (out_meta_dir / "meta.json").write_text(meta_json, encoding="utf-8")

    sp_to_recipe: dict[int, str] = {}
    for sec in sections:
        if sec.get("type") == "recipe" and sec.get("recipeId"):
            sp_to_recipe[int(sec["state"]) - 1] = sec["recipeId"]

    for lang in ("vi", "fr", "en"):
        lang_dir = vault_dir / "v1" / "spreads" / vol_id / lang
        lang_dir.mkdir(parents=True, exist_ok=True)
        for sp_idx, raw_html in enumerate(spreads[lang]):
            inlined_html, media_map, path_to_key = _inline_recipe_images_in_html(raw_html)
            missing_sp_assets = sorted({
                m for m in ASSET_SRC_RE.findall(inlined_html)
                if not (web_dir / m).exists()
            })
            if missing_sp_assets and not draft:
                raise RuntimeError(f"[{vol_id}:{lang}:{sp_idx}] Missing public WebP assets in spread: {missing_sp_assets}")

            def _ensure_media_key(rel_webp_path: str, src_png: Path, max_dim: int) -> str:
                if rel_webp_path in path_to_key:
                    return path_to_key[rel_webp_path]
                uri = _encode_inline_webp_data_uri(src_png, max_dim=max_dim, quality=78)
                mk = f"m{len(media_map)}"
                media_map[mk] = uri
                path_to_key[rel_webp_path] = mk
                return mk

            rec_id = sp_to_recipe.get(sp_idx)
            single_rec = None
            single_svgs = None
            if rec_id and rec_id in recipes_raw:
                rec = recipes_raw[rec_id]
                hero_rel_webp = f"{assets_rel}/recipes/{rec_id}/{_webp_rel(rec['assets']['hero'])}"
                hero_png = vp["assets_root"] / "recipes" / rec_id / rec["assets"]["hero"]
                hero_key = _ensure_media_key(hero_rel_webp, hero_png, 680)
                steps_out = []
                for st in rec.get("steps", []):
                    st_rel_webp = f"{assets_rel}/recipes/{rec_id}/{_webp_rel(st['image'])}"
                    st_png = vp["assets_root"] / "recipes" / rec_id / st["image"]
                    st_key = _ensure_media_key(st_rel_webp, st_png, 320)
                    steps_out.append({
                        "num": st["num"],
                        "badge": st["badge"],
                        lang: st.get(lang, st.get("vi", "")),
                        "imgKey": st_key,
                    })
                title_obj = {"vi": rec["title"]["vi"]}
                title_obj[lang] = rec["title"].get(lang, rec["title"]["vi"])
                vb = rec.get("viet_bridge")
                single_rec = {
                    "id": rec_id,
                    "chapter_id": rec["chapter_id"],
                    "difficulty_level": rec.get("difficulty_level", 1),
                    "time": rec.get("time", ""),
                    "servings": rec.get("servings", ""),
                    "title": title_obj,
                    "phonetic": rec.get("phonetic") or {},
                    "viet_bridge": ({lang: vb.get(lang, vb.get("vi", ""))} if isinstance(vb, dict) else None),
                    "season": {lang: rec["season"].get(lang, rec["season"]["vi"])},
                    "ingredients": [
                        {lang: ing.get(lang, ing.get("vi", "")), "amount": ing.get("amount", "")}
                        for ing in rec.get("ingredients", [])
                    ],
                    "abroad_swaps": [
                        {lang: sw.get(lang, sw.get("vi", ""))}
                        for sw in rec.get("abroad_swaps", [])
                    ],
                    "steps": steps_out,
                    "mentor_tip": {
                        "mentor_id": rec["mentor_tip"]["mentor_id"],
                        lang: rec["mentor_tip"].get(lang, rec["mentor_tip"]["vi"]),
                    },
                    "how_to_eat": [
                        {lang: e.get(lang, e.get("vi", ""))}
                        for e in rec.get("how_to_eat", [])
                    ],
                    "balance": {
                        "philosophy": {
                            "note": {lang: (rec["balance"].get("philosophy") or {}).get("note", {}).get(lang, "")},
                        },
                    },
                    "heroKey": hero_key,
                }
                single_svgs = balance_svgs[rec_id][lang]

            shard = {
                "volId": vol_id,
                "lang": lang,
                "spIdx": sp_idx,
                "html": inlined_html,
                "media": media_map,
                "recipeId": rec_id,
                "recipe": single_rec,
                "balanceSvgs": single_svgs,
            }
            (lang_dir / f"{sp_idx}.json").write_text(json.dumps(shard, ensure_ascii=False), encoding="utf-8")

    return {"ready_count": len(recipes_raw), "spreads_count": len(spreads["vi"])}, index_recipes


def build_webbook(draft: bool = False):
    global _DRAFT_MODE
    _DRAFT_MODE = draft
    enc_cfg = json.loads((ROOT / "encyclopedia.config.json").read_text(encoding="utf-8"))
    mentors = json.loads((ROOT / "data" / "mentors.json").read_text(encoding="utf-8"))

    web_dir = ROOT / "output" / "webbook"
    vault_dir = ROOT / "output" / "vault"
    web_dir.mkdir(parents=True, exist_ok=True)
    if vault_dir.exists():
        shutil.rmtree(vault_dir)
    vault_dir.mkdir(parents=True, exist_ok=True)
    _clean_legacy_files(web_dir)
    _prepare_webbook_fonts(web_dir)

    ready_volumes = []
    for vm in enc_cfg["volumes"]:
        if vm.get("status") != "ready":
            continue
        vp = resolve_volume_paths(vm["id"])
        if vp["config_path"].exists() and (vp["data_root"] / "catalog.json").exists():
            ready_volumes.append(vm)

    webp_count = _convert_all_webps(web_dir, ready_volumes, enc_cfg["volumes"])
    shutil.copy2(ROOT / "templates" / "styles" / "book.css", web_dir / "book.css")
    shared_src = ROOT / "templates" / "shared"
    if shared_src.exists():
        shared_dst = web_dir / "shared"
        if shared_dst.exists():
            shutil.rmtree(shared_dst)
        shutil.copytree(shared_src, shared_dst)
        for fav_name in ("favicon.svg", "favicon-32.png", "apple-touch-icon.png"):
            fav_file = shared_src / fav_name
            if fav_file.exists():
                shutil.copy2(fav_file, web_dir / fav_name)
    comm_src = ROOT / "templates" / "community"
    if comm_src.exists():
        comm_dst = web_dir / "community"
        if comm_dst.exists():
            shutil.rmtree(comm_dst)
        shutil.copytree(comm_src, comm_dst)

    all_recipes = []
    recipe_to_vol = {}
    ready_meta_by_id = {}
    for vm in ready_volumes:
        info, v_recs = _build_single_volume(vm, enc_cfg, mentors, web_dir, vault_dir, draft=draft)
        ready_meta_by_id[vm["id"]] = info
        all_recipes.extend(v_recs)
        for r in v_recs:
            recipe_to_vol[r["id"]] = vm["id"]

    landmarks_exist = (ROOT / "assets" / "landmarks").exists() and any((ROOT / "assets" / "landmarks").iterdir())
    landmarks_out = _rewrite_exts(enc_cfg["landmarks"])
    for lid, lm in landmarks_out.items():
        if not lm["image"].startswith("assets/"):
            lm["image"] = f"assets/{lm['image']}"
        if not landmarks_exist and not (web_dir / lm["image"]).exists():
            lm["image"] = "assets/volumes/vol-01/cover/cover_hero_cutout.webp"

    volumes_out = []
    for vm in enc_cfg["volumes"]:
        item = _rewrite_exts(dict(vm))
        if vm["id"] in ready_meta_by_id:
            item["status"] = "ready"
            item["readyRecipeCount"] = ready_meta_by_id[vm["id"]]["ready_count"]
        else:
            if item.get("status") == "ready":
                item["status"] = "upcoming"
            if not item.get("cover_img") or not (web_dir / str(item.get("cover_img", ""))).exists():
                item["cover_img"] = "assets/shared/season_summer.webp"
        volumes_out.append(item)

    fr_map_path = ROOT / "data" / "france_map_svg.json"
    if not fr_map_path.exists():
        raise RuntimeError(f"Missing {fr_map_path}. Run scripts/build_france_map_svg.py first.")
    france_map = json.loads(fr_map_path.read_text(encoding="utf-8"))

    prefs_path = ROOT / "data" / "regions_france.json"
    prefs_payload = json.loads(prefs_path.read_text(encoding="utf-8")) if prefs_path.exists() else {"provinces": [], "macro_regions": []}

    pantry_glossary_path = ROOT / "data" / "pantry_glossary.json"
    if not pantry_glossary_path.exists():
        raise RuntimeError(f"Missing {pantry_glossary_path}")
    pantry_glossary = _rewrite_exts(json.loads(pantry_glossary_path.read_text(encoding="utf-8")))

    pantry_swaps = []
    for vm in enc_cfg["volumes"]:
        vp = resolve_volume_paths(vm["id"])
        cat_path = vp["data_root"] / "catalog.json"
        if not cat_path.exists():
            continue
        vol_cat = json.loads(cat_path.read_text(encoding="utf-8"))
        for entry in vol_cat.get("recipes", []):
            rid = entry["id"] if isinstance(entry, dict) else entry
            r_path = vp["data_root"] / "recipes" / f"{rid}.json"
            if not r_path.exists():
                continue
            rec = json.loads(r_path.read_text(encoding="utf-8"))
            pantry_swaps.append({
                "id": rid,
                "volId": vm["id"],
                "volNum": vm["number"],
                "ready": vm["id"] in ready_meta_by_id,
                "title": rec["title"],
                "swaps": rec.get("abroad_swaps", []),
            })

    (vault_dir / "v1").mkdir(parents=True, exist_ok=True)
    (vault_dir / "v1" / "pantry_swaps.json").write_text(json.dumps(pantry_swaps, ensure_ascii=False), encoding="utf-8")

    index_obj = {
        "series": enc_cfg["series"],
        "regions": enc_cfg["regions"],
        "provinces": prefs_payload.get("provinces", []),
        "macroRegions": prefs_payload.get("macro_regions", []),
        "landmarks": landmarks_out,
        "volumes": volumes_out,
        "allRecipes": all_recipes,
        "recipeToVolume": recipe_to_vol,
        "franceMap": france_map,
        "pantryGlossary": pantry_glossary,
        "pantrySwapsCount": len(pantry_swaps),
    }
    index_json = json.dumps(index_obj, ensure_ascii=False)
    if landmarks_exist:
        missing_idx = sorted({
            m for m in ASSET_SRC_RE.findall(index_json)
            if not (web_dir / m).exists()
        })
        if missing_idx and not draft:
            raise RuntimeError(f"Missing WebP assets referenced in library_index.js: {missing_idx}")

    lib_js_text = f"window.ENCYCLOPEDIA_INDEX = {index_json};\n"
    (web_dir / "library_index.js").write_text(lib_js_text, encoding="utf-8")
    import hashlib
    idx_ver = hashlib.sha256(lib_js_text.encode("utf-8")).hexdigest()[:10]
    comm_js_path = web_dir / "community" / "community.js"
    comm_css_path = web_dir / "community" / "community.css"
    comm_js_ver = hashlib.sha256(comm_js_path.read_bytes()).hexdigest()[:10] if comm_js_path.exists() else idx_ver
    comm_css_ver = hashlib.sha256(comm_css_path.read_bytes()).hexdigest()[:10] if comm_css_path.exists() else idx_ver
    html_out = (
        _render_index_html()
        .replace(
            '<script src="library_index.js"></script>',
            f'<script src="library_index.js?v={idx_ver}"></script>',
            1,
        )
        .replace(
            '<link rel="stylesheet" href="community/community.css">',
            f'<link rel="stylesheet" href="community/community.css?v={comm_css_ver}">',
            1,
        )
        .replace(
            '<script defer src="community/community.js"></script>',
            f'<script defer src="community/community.js?v={comm_js_ver}"></script>',
            1,
        )
    )
    (web_dir / "index.html").write_text(html_out, encoding="utf-8")
    _write_security_files(web_dir)

    vault_files = list(vault_dir.rglob("*.json"))
    print(
        f"Built Protected Bếp Pháp Culinary Encyclopedia: {web_dir / 'index.html'} "
        f"({len(ready_volumes)} ready volumes, {len(all_recipes)} total recipes, "
        f"{webp_count} public WebPs, {len(vault_files)} private vault shards, 0 public PDFs)"
    )


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", action="store_true", help="Allow building HTML/CSS/JS before raster images exist")
    cli_args = ap.parse_args()
    build_webbook(draft=cli_args.draft)
