#!/usr/bin/env python3
"""Sync built private vault shards (output/vault/v1/*) to Bếp Pháp R2 private bucket via Worker Admin API."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAULT_OUT = ROOT / "output" / "vault"
CACHE_PATH = ROOT / ".vault-sync-cache.json"
API_BASE = os.environ.get("BP_API_BASE", "https://bep-phap-community-api.bangluutru.workers.dev").rstrip("/")
UA = "BepPhap-VaultSync/1.0 (https://bepphap.chottoday.com)"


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


def api_post(path: str, payload: dict, admin_token: str | None = None, timeout: int = 45) -> dict:
    data = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": UA}
    if admin_token:
        headers["X-Admin-Token"] = admin_token
    req = urllib.request.Request(f"{API_BASE}{path}", data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"POST {path} -> HTTP {e.code}: {body[:300]}") from e


def main() -> None:
    if not VAULT_OUT.exists():
        raise SystemExit("ERROR: output/vault does not exist. Run python3 scripts/build_webbook.py first.")
    secret = load_admin_secret()
    login_res = api_post("/api/admin/login", {"secret": secret})
    token = login_res.get("token")
    if not token:
        raise SystemExit(f"ERROR: Admin login failed: {login_res}")

    cache: dict[str, str] = {}
    if CACHE_PATH.exists():
        try:
            cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    files = sorted(p for p in VAULT_OUT.rglob("*.json") if p.is_file())
    to_upload = []
    current_hashes = {}
    for fp in files:
        key = fp.relative_to(VAULT_OUT).as_posix()
        raw = fp.read_bytes()
        h = hashlib.sha256(raw).hexdigest()
        current_hashes[key] = h
        if cache.get(key) != h:
            to_upload.append((key, fp, h, len(raw)))

    print(f"Vault scan: {len(files)} local files, {len(to_upload)} changed/new.")
    if not to_upload:
        print("Vault already up to date in Cloudflare R2.")
        return

    batches = []
    cur = []
    cur_bytes = 0
    for entry in to_upload:
        size = entry[3]
        if cur and (len(cur) >= 8 or cur_bytes + size > 350_000):
            batches.append(cur)
            cur = []
            cur_bytes = 0
        cur.append(entry)
        cur_bytes += size
    if cur:
        batches.append(cur)

    uploaded_total = 0
    for idx, batch in enumerate(batches, 1):
        items = [{"key": k, "body": fp.read_text(encoding="utf-8")} for k, fp, _, _ in batch]
        res = None
        last_err = None
        for attempt in range(1, 5):
            try:
                res = api_post("/api/admin/vault/batch", {"items": items}, admin_token=token, timeout=90)
                if res.get("ok"):
                    break
            except Exception as err:
                last_err = err
                if attempt < 4:
                    time.sleep(1.5 * attempt)
        if not res or not res.get("ok"):
            raise RuntimeError(f"Batch {idx}/{len(batches)} failed after retries: {last_err or res}")
        for k, _, h, _ in batch:
            cache[k] = h
        uploaded_total += len(batch)
        CACHE_PATH.write_text(json.dumps(cache, indent=2, sort_keys=True), encoding="utf-8")
        if idx % 10 == 0 or idx == len(batches):
            print(f"  Synced {uploaded_total}/{len(to_upload)} changed vault objects (batch {idx}/{len(batches)})")

    final_cache = {k: v for k, v in cache.items() if k in current_hashes}
    CACHE_PATH.write_text(json.dumps(final_cache, indent=2, sort_keys=True), encoding="utf-8")
    print(f"Vault sync complete: {uploaded_total} uploaded, {len(files)} total objects in private R2.")


if __name__ == "__main__":
    main()
