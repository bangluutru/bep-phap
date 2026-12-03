#!/usr/bin/env python3
"""End-to-end regression test suite for Bếp Pháp anti-scraping & automatic IP-ban defenses."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES_URL = os.environ.get("BP_PAGES_URL", "https://bepphap.chottoday.com").rstrip("/")
API_URL = os.environ.get("BP_API_BASE", "https://bep-phap-community-api.bangluutru.workers.dev").rstrip("/")
BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def load_admin_secret() -> str:
    sec = os.environ.get("ADMIN_SECRET", "").strip()
    if sec:
        return sec
    env_local = ROOT / ".env.admin.local"
    if env_local.exists():
        for line in env_local.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "ADMIN_SECRET":
                return v.strip().strip('"').strip("'")
    raise SystemExit("ERROR: ADMIN_SECRET not found in env or .env.admin.local")


def http_req(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: dict | None = None,
) -> tuple[int, dict[str, str], str]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = {"User-Agent": BROWSER_UA}
    if body is not None:
        hdrs["Content-Type"] = "application/json"
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read().decode("utf-8", errors="replace")


def has_zero_bits(digest: bytes, bits: int) -> bool:
    full = bits // 8
    rem = bits % 8
    for i in range(full):
        if digest[i] != 0:
            return False
    if rem:
        mask = (0xFF << (8 - rem)) & 0xFF
        if (digest[full] & mask) != 0:
            return False
    return True


def solve_pow(nonce: str, difficulty: int) -> str:
    chars = "0123456789abcdefghijklmnopqrstuvwxyz"

    def to_base36(n: int) -> str:
        if n == 0:
            return "0"
        out = []
        while n:
            n, r = divmod(n, 36)
            out.append(chars[r])
        return "".join(reversed(out))

    for i in range(2_000_000):
        sol = to_base36(i)
        d = hashlib.sha256(f"{nonce}:{sol}".encode("ascii")).digest()
        if has_zero_bits(d, difficulty):
            return sol
    raise RuntimeError("Failed to solve PoW within limit")


def assert_eq(label: str, actual, expected):
    if actual != expected:
        raise AssertionError(f"FAIL [{label}]: expected {expected!r}, got {actual!r}")
    print(f"  PASS  {label} -> {actual!r}")


def assert_true(label: str, cond: bool, detail: str = ""):
    if not cond:
        raise AssertionError(f"FAIL [{label}]: {detail}")
    print(f"  PASS  {label}" + (f" ({detail})" if detail else ""))


def admin_login(secret: str) -> str:
    code, _, raw = http_req(f"{API_URL}/api/admin/login", "POST", body={"secret": secret})
    if code != 200:
        raise RuntimeError(f"Admin login failed ({code}): {raw[:200]}")
    return json.loads(raw)["token"]


def unban_all_recent_test_ips(admin_token: str, reasons: set[str]) -> int:
    code, _, raw = http_req(f"{API_URL}/api/admin/security", "GET", headers={"X-Admin-Token": admin_token})
    if code != 200:
        return 0
    bans = (json.loads(raw).get("guardStats") or {}).get("activeBans") or []
    cleared = 0
    for b in bans:
        if b.get("reason") in reasons and b.get("ipHash"):
            http_req(
                f"{API_URL}/api/admin/security/unban",
                "POST",
                headers={"X-Admin-Token": admin_token},
                body={"ipHash": b["ipHash"]},
            )
            cleared += 1
    return cleared


def main() -> None:
    admin_secret = load_admin_secret()
    admin_token = admin_login(admin_secret)
    test_reasons = {"edge_honeypot", "bot_ua_ban", "edge_bot_ua", "honeypot"}
    unban_all_recent_test_ips(admin_token, test_reasons)

    try:
        print("=== 1. Health & Edge Guard Sync Status ===")
        code, _, raw = http_req(f"{API_URL}/api/health")
        assert_eq("api/health HTTP", code, 200)
        health = json.loads(raw)
        assert_true("edgeGuardSynced", bool(health.get("edgeGuardSynced")), str(health))
        assert_true("vaultEnabled", bool(health.get("vaultEnabled")))

        print("=== 2. Legitimate Human Browser & Social Share Preview ===")
        code, hdrs, _ = http_req(f"{PAGES_URL}/")
        assert_eq("GET / with Chrome UA", code, 200)
        assert_eq("X-Frame-Options", hdrs.get("x-frame-options"), "DENY")

        code, _, robots = http_req(f"{PAGES_URL}/robots.txt")
        assert_eq("GET /robots.txt", code, 200)
        assert_true("robots blocks GPTBot", "User-agent: GPTBot" in robots)

        code, _, _ = http_req(f"{PAGES_URL}/pdf/test.pdf")
        assert_eq("GET /pdf/test.pdf -> 410 Gone", code, 410)

        code, _, _ = http_req(f"{PAGES_URL}/", headers={"User-Agent": "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)"})
        assert_eq("Social share preview on / allowed", code, 200)

        print("=== 3. Direct library_index.js Anti-Harvesting ===")
        code, _, _ = http_req(f"{PAGES_URL}/library_index.js", headers={"Sec-Fetch-Site": "cross-site"})
        assert_eq("library_index.js cross-site blocked", code, 403)

        code, _, _ = http_req(f"{PAGES_URL}/library_index.js", headers={"Sec-Fetch-Dest": "document"})
        assert_eq("library_index.js direct document open blocked", code, 403)

        print("=== 4. Strict Origin, Dynamic PoW & Turnstile Enforcement ===")
        code, _, raw = http_req(f"{API_URL}/api/content/challenge", "POST", body={})
        assert_eq("Challenge without Origin rejected", code, 403)

        origin_hdr = {"Origin": PAGES_URL}
        code, _, raw = http_req(f"{API_URL}/api/content/challenge", "POST", headers=origin_hdr, body={})
        assert_eq("Challenge with valid Origin", code, 200)
        ch = json.loads(raw)
        assert_true("Dynamic PoW difficulty >= 13", int(ch["difficulty"]) >= 13, f"diff={ch['difficulty']}")
        assert_true("Turnstile required on challenge", bool(ch.get("turnstileRequired")), str(ch.get("turnstileSiteKey")))
        sol = solve_pow(ch["nonce"], int(ch["difficulty"]))
        sess_payload = {
            "nonce": ch["nonce"],
            "exp": ch["exp"],
            "difficulty": ch["difficulty"],
            "sig": ch["sig"],
            "solution": sol,
            "cfTurnstileToken": "XXXX.DUMMY.TOKEN.XXXX",
        }
        code1, _, raw1 = http_req(f"{API_URL}/api/content/session", "POST", headers=origin_hdr, body=sess_payload)
        assert_eq("HTTP script with valid PoW but fake Turnstile rejected", code1, 403)
        assert_true("Turnstile rejection error code", "turnstile_failed" in raw1, raw1)

        code2, _, raw2 = http_req(f"{API_URL}/api/content/session", "POST", headers=origin_hdr, body=sess_payload)
        assert_eq("Replayed PoW nonce rejected", code2, 403)
        assert_true("Replay error code", "challenge_replayed" in raw2, raw2)

        print("=== 5. Edge Honeypot -> Automatic Global IP Ban (Pages + API) ===")
        code, _, _ = http_req(f"{PAGES_URL}/api/export-all-recipes.json")
        assert_eq("Pages edge honeypot -> 403", code, 403)
        time.sleep(1.5)

        code, _, raw = http_req(f"{API_URL}/api/bootstrap", headers=origin_hdr)
        assert_eq("Banned IP blocked on /api/bootstrap", code, 403)
        assert_true("API returns ip_banned", "ip_banned" in raw, raw)

        code, _, raw = http_req(f"{API_URL}/api/content/challenge", "POST", headers=origin_hdr, body={})
        assert_eq("Banned IP blocked on /api/content/challenge", code, 403)

        code, _, raw_sec = http_req(f"{API_URL}/api/admin/security", "GET", headers={"X-Admin-Token": admin_token})
        assert_eq("Admin security overview accessible", code, 200)
        sec_data = json.loads(raw_sec)
        bans = (sec_data.get("guardStats") or {}).get("activeBans") or []
        assert_true("Active ban recorded in Durable Object", any(b.get("reason") == "edge_honeypot" for b in bans), str(bans))

        cleared = unban_all_recent_test_ips(admin_token, test_reasons)
        assert_true("Admin unban cleared test IP", cleared >= 1, f"cleared={cleared}")
        code, _, _ = http_req(f"{API_URL}/api/bootstrap", headers=origin_hdr)
        assert_eq("Unbanned IP immediately restored on API", code, 200)

        print("=== 6. Bot User-Agent Automatic IP Ban (python-requests) ===")
        code, _, raw = http_req(f"{API_URL}/api/bootstrap", headers={"User-Agent": "python-requests/2.32.3"})
        assert_eq("python-requests UA blocked & banned", code, 403)
        assert_true("Bot UA auto-ban payload", "ip_banned" in raw and "bot_ua_ban" in raw, raw)

        code, _, raw = http_req(f"{API_URL}/api/bootstrap", headers=origin_hdr)
        assert_eq("Spoofing Chrome UA after bot_ua_ban still blocked", code, 403)

        print("=== ALL ANTI-SCRAPING REGRESSION TESTS PASSED ===")
    finally:
        cleared = unban_all_recent_test_ips(admin_token, test_reasons)
        print(f"Cleanup: unbanned {cleared} test IP record(s) from Durable Object.")


if __name__ == "__main__":
    main()
