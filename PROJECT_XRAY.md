# PROJECT X-RAY & HANDOVER — Sổ Tay Ẩm Thực Pháp — Bếp Pháp (`bep-phap`)

> **Tài liệu nguồn sự thật duy nhất (SSOT) để bất kỳ phiên làm việc / cộng tác viên nào tiếp nối dự án mà không thất lạc bối cảnh.**
> Cập nhật lần cuối: `2026-12-04` · Nhánh sản xuất: `main` · Trạng thái: 🟢 **Production Live (14/14 Tập · 224 Món · Custom Domain + Turnstile Active)**.

---

## 1. Tổng Quan & Trạng Thái Hiện Tại (`OBSERVED`)

| Thuộc tính | Giá trị thực tế đã kiểm chứng |
|---|---|
| **Tên thương hiệu chính thức** | **Sổ Tay Ẩm Thực Pháp — Bếp Pháp** *(quy ước khiêm tốn: dùng "Sổ Tay", KHÔNG dùng "Bách Khoa")* |
| **Tên tam ngữ** | VI: *Sổ Tay Ẩm Thực Pháp — Bếp Pháp* · FR: *Carnet de Cuisine Française — Bếp Pháp* · EN: *Handbook of French Cuisine — Bếp Pháp* |
| **Thư mục cục bộ & GitHub Repo** | `/Users/tranhaibang/.gemini/antigravity-ide/scratch/chotto/bep-phap` · `https://github.com/bangluutru/bep-phap` (`main`) |
| **Production URL & Mirror** | `https://bepphap.chottoday.com` (**Proxied SSL Active**) · Mirror: `https://bep-phap.pages.dev` |
| **Worker Community & Vault API** | `https://bep-phap-community-api.bangluutru.workers.dev` |
| **Quy mô nội dung đã phát hành** | **14 / 14 Tập** · **56 Chương** · **224 Công thức độc lập** (`224/224` slug duy nhất) · **42 Gia vị & Thảo mộc Pháp** · **13 / 13 Vùng Pháp chính quốc (Régions INSEE 2016 + khung Đảo Corse)** · **5 Cụm Ẩm Thực** · **6 Nhân vật cố vấn** · **2 Chuyên mục Di sản** (`5 Xốt Mẹ & Kỹ Pháp`, `Patisserie & Phô Mai`) |
| **Ngôn ngữ & Bản địa hóa** | Tam ngữ chuyển đổi tức thì: **`VI · Français · EN`** kèm **IPA** & cách đọc ngắn tiếng Việt (`vi_read`), đơn vị đo lường bản địa hóa 100% (`0/1.344` dòng lọt đơn vị; bản Pháp dùng chuẩn `c. à s.` / `c. à c.`) |
| **Tranh màu nước nội sinh** | 100% vẽ nội sinh trong Antigravity (0 API trả phí): **14 bìa tập**, **224 tranh món hero**, **1.344 tranh bước nấu (6 bước/món)**, **5 danh thắng**, **6 cố vấn**, ảnh OG & favicon nồi gang Cocotte — **164/164 pack cắt qua `slice_wave_packs.py --strict` đạt 0 cảnh báo** |
| **Ấn phẩm in ấn (A5 / KDP)** | **42 file PDF A5 Print** (`50 trang/cuốn`) + **42 file PDF Spread** (`25 trang đôi/cuốn`) = **84 file PDF** trong `output/` (gitignored), **42/42 bộ đạt preflight 0 lỗi** |
| **Bảo mật `awf-shield` Fortress** | Private R2 Vault **`1.065` shard** (`bep-phap-vault`), Invisible Turnstile (`0x4AAAAAAGfF3Qs5QqaqmCib`), Dynamic PoW, Edge Honeypot + Bot UA auto-ban đồng bộ Durable Object (`edgeGuardSynced: true`, `vaultEnabled: true`) |
| **Trạng thái kiểm định** | `validate_content.py`: **0 lỗi (224 món đủ ảnh)** · `check_design_compliance.py`: **0 lỗi, 0 emoji** · `probe_shield.py --profile fortress --mode safe` (`bepphap.chottoday.com`): **10/10 PASS** · `test_anti_scrape.py` (`bepphap.chottoday.com`): **29/29 PASS** · Browser Visual QA Desktop & Mobile (`VI · FR · EN`): **4/4 PASS, 0 console errors** |
| **Code Health** | 🟢 **Healthy & Production Live** |

---

## 2. Quick Start & Yêu Cầu Môi Trường

### Yêu cầu cài đặt cục bộ
- **Python 3.11+** (không cần pip package ngoài cho pipeline webbook/PDF; dùng thư viện chuẩn + `/usr/bin/sips` của macOS và `cwebp` để nén WebP).
- **Google Chrome** (dùng chế độ headless in PDF A5 và kiểm tra preflight tràn chữ).
- **Node.js 22+ & Wrangler** (`npx wrangler`, đã đăng nhập OAuth tài khoản `bangluutru@gmail.com`).
- **Tệp bí mật cục bộ (gitignored):** copy `.env.example` thành `.env.admin.local` (quyền `600`) và điền `ADMIN_SECRET` để chạy `scripts/test_anti_scrape.py`.

### Kiểm thử nhanh cục bộ
```bash
cd /Users/tranhaibang/.gemini/antigravity-ide/scratch/chotto/bep-phap

# 1. Kiểm định 14 tập / 224 món / 13 Régions / 42 gia vị + kiểm tra tồn tại ảnh màu nước
python3 scripts/validate_content.py

# 2. Kiểm tra tuân thủ DESIGN_SYSTEM.md (0 emoji, bo góc tròn 14/10/7/4px, không squircle)
python3 scripts/check_design_compliance.py

# 3. Kiểm tra TypeScript cho Worker API
cd worker/community-api && npx tsc --noEmit && cd ../..
```

---

## 3. Kiến Trúc Tổng Thể, Cây Thư Mục & Danh Mục Script

```text
[Source Data & Assets (Git)]
  encyclopedia.config.json                     (14 tập, 5 cụm, 5 danh thắng)
  data/volumes/vol-01..vol-14/                 (56 chương, 224 recipes/*.json, catalog.json)
  data/regions_france.json                     (13 Régions INSEE 2016 + đảo Corse)
  data/pantry_glossary.json                    (42 mục gia vị, bơ sữa, thảo mộc, thay thế 0% cồn)
  data/mentors.json                            (6 nhân vật cố vấn)
  data/france_map_svg.json                     (Vector 368×392, 0.00px hở biên giới + khung Corse)
  templates/{shared,community,components,styles}/
        │
        ├──► python3 scripts/build_book.py ──► output/bep_phap_volXX_{vi,fr,en}_{a5_print,spread}.pdf (84 PDFs)
        │
        ▼  python3 scripts/build_webbook.py
[Build Artifacts (gitignored)]
  ├── output/webbook/                          ──► Cloudflare Pages (`bep-phap` -> bepphap.chottoday.com)
  │     ├── index.html, library_index.js           (chỉ metadata nhẹ, KHÔNG chứa toàn văn công thức)
  │     ├── _worker.js, _headers, robots.txt       (Fortress Edge Shield: Honeypot, AI/Bot ban, Social allowlist)
  │     ├── assets/ (262 public WebPs, Cocotte favicon, OG)
  │     └── shared/bp_icons.js, community/*
  └── output/vault/ (1,065 private shards)     ──► python3 scripts/sync_vault.py ──► Cloudflare R2 (`bep-phap-vault`)
                                                                                              ▲
[Reader Browser] ──► Invisible Turnstile + Dynamic PoW ──► Worker (`bep-phap-community-api`)
                     ──► Short-lived IP-bound Session Token ──► Fetch decrypted/watermarked spread & image shards
```

### Danh Mục File & Script Quan Trọng

| Đường dẫn | Vai trò | Lưu ý bắt buộc khi chỉnh sửa |
|---|---|---|
| `DESIGN_SYSTEM.md` | Hợp đồng thiết kế Paris–Provence | Bảng màu `#F6F1E7 / #7F2232 / #233D5E / #C99936 / #4A6B54 / #64587A`, hệ bo góc tròn `14/10/7/4px`, **KHÔNG** dùng `corner-shape: squircle`, **0 emoji hệ điều hành** |
| `FRANCE_PLAN.md` | Đề án nội dung 5 Cụm · 13 Régions · 14 Tập | Tham chiếu triết lý *Terroir & Savoir-Faire*, 2 chuyên mục di sản, cầu nối Việt–Pháp |
| `encyclopedia.config.json` | Khai báo series, 5 cụm, 5 danh thắng & 14 tập | Nguồn sự thật cho metadata 14 tập (`status: "ready"` cho cả `vol-01..vol-14`) |
| `data/regions_france.json` | Hồ sơ 13 Régions + Đảo Corse (mô hình 2 tầng ★ / ⌂) | `region_ids` = đặc sản định danh ★; `regional_region_ids` = chung vùng ⌂ |
| `data/france_map_svg.json` | Vector bản đồ Pháp + Corse liền mạch `0.00px` | Sinh tự động từ `scripts/build_france_map_svg.py` (không sửa tay) |
| `scripts/build_webbook.py` | Engine build toàn bộ Webbook + `_worker.js` + Private Vault | Chứa UI Webbook, Spotlight Search, Map zoom/pan `1×–6×`, Mobile Reader (`locAmt`), CSP header |
| `templates/components/recipe_spread.py` | Renderer spread 2 trang 296×210 mm (`vi/fr/en`) | Chứa `localize_amount()` bản địa hóa 98 từ đơn vị Việt + đổi `tbsp/tsp` → `c. à s./c. à c.` ở bản Pháp |
| `templates/components/balance_svg.py` | Vẽ Radar 5 nốt hương (`viewBox="0 0 228 128"`) & thang `Frais ↔ Mijoté` | Nhãn triết lý render bằng HTML `.yy-badge-html` dưới thanh scale để xuống dòng gọn không bao giờ cắt chữ |
| `templates/styles/book.css` | CSS dàn trang cho cả 3D Spread Webbook & PDF A5 | Chứa 14 cover theme + `.yy-badge-html` + `.swap-item` tối ưu không tràn trang |
| `templates/shared/bp_icons.js` | Thư viện SVG icon nội tuyến vẽ tay | Mọi icon mới PHẢI đăng ký tại đây — tuyệt đối không chèn emoji hệ điều hành |
| `templates/community/{community.css,community.js}` | Giao diện & logic Góc Cộng Đồng Địa Cầu | **LUÔN sửa tại `templates/community/`**, không sửa bản copy trong `output/webbook/community/` |
| `scripts/slice_wave_packs.py` | Bộ cắt tự động pack màu nước (cover, 2×3 hero, 2×6 dual-steps) cho mọi tập `vol-01..vol-14` | Luôn chạy kèm `--strict` (đảm bảo `missing: []`, `qa_warnings: []`, `dark_px <= 40`) |
| `scripts/build_book.py` & `scripts/preflight.py` | Biên dịch PDF A5 (50 trang) + Spread (25 spread) & kiểm tra tràn chữ/lỗi trang | Đã xuất và preflight sạch đủ 84 file PDF cho 14 tập × 3 ngôn ngữ |
| `scripts/validate_content.py` | Kiểm định schema, độ dài mềm, trùng slug, 13/13 Régions, 42 pantry & tồn tại ảnh | Chạy bắt buộc trước mọi lần deploy (`exit 0`) |
| `scripts/check_design_compliance.py` | Kiểm định 0 emoji, token thiết kế & không có `squircle` | Chạy bắt buộc trước mọi lần deploy (`exit 0`) |
| `scripts/sync_vault.py` & `scripts/deploy.sh` | Đồng bộ tăng dần (`incremental`) `1.065` shard lên R2 `bep-phap-vault` & deploy Pages | Lưu cache hash cục bộ tại `.vault-sync-cache.json` (gitignored) |
| `scripts/test_anti_scrape.py` | Bộ regression test bảo mật live **29 assertions** (tự unban IP test trong `finally`) | Mặc định trỏ `https://bepphap.chottoday.com`; override bằng `BP_PAGES_URL` |

---

## 4. Lộ Trình 14 Tập · 224 Công Thức (`vol-01` → `vol-14`)

| Tập | Chủ đề chính | Accent | Theme CSS | Số món | Trạng thái |
|---|---|---|---|---|---|
| **Tập 1** (`vol-01`) | Tinh Hoa Bistro Paris, 5 Xốt Mẹ & Giao Thoa Việt–Pháp | `#7F2232` | `theme-bordeaux` | 16 | Live · 3 A5 PDFs |
| **Tập 2** (`vol-02`) | Hành Trình 5 Cụm & 13 Vùng Pháp: Biển Manche Đến Đảo Corse | `#233D5E` | `theme-navy` | 16 | Live · 3 A5 PDFs |
| **Tập 3** (`vol-03`) | Cẩm Nang 5 Xốt Mẹ, Nước Hầm Fond & Kỹ Pháp Nền Bếp Pháp | `#B88626` | `theme-butter` | 16 | Live · 3 A5 PDFs |
| **Tập 4** (`vol-04`) | Boulangerie & Viennoiserie: Bánh Mì Men Tự Nhiên & Ngàn Lớp | `#9B4A2D` | `theme-hearth` | 16 | Live · 3 A5 PDFs |
| **Tập 5** (`vol-05`) | Pâtisserie Kinh Điển & Tiệm Bánh Ngọt Paris | `#64587A` | `theme-lavender` | 16 | Live · 3 A5 PDFs |
| **Tập 6** (`vol-06`) | Bắc & Tây Bắc: Xứ Bơ, Rượu Táo & Biển Đại Tây Dương | `#2F5D7A` | `theme-manche` | 16 | Live · 3 A5 PDFs |
| **Tập 7** (`vol-07`) | Đông – Trung Pháp: Bouchon Lyon, Vang Bourgogne & Núi Alps | `#7A283B` | `theme-pinot` | 16 | Live · 3 A5 PDFs |
| **Tập 8** (`vol-08`) | Tây Nam Trù Phú: Vịt Périgord, Bordeaux & Xứ Basque | `#6D462F` | `theme-perigord` | 16 | Live · 3 A5 PDFs |
| **Tập 9** (`vol-09`) | Nam Địa Trung Hải & Đảo Corse: Dầu Olive & Thảo Mộc Nắng Vàng | `#4A6B54` | `theme-provence` | 16 | Live · 3 A5 PDFs |
| **Tập 10** (`vol-10`) | Bistro, Brasserie, Charcuterie & Giao Thoa Bếp Việt – Pháp | `#9E5231` | `theme-copper` | 16 | Live · 3 A5 PDFs |
| **Tập 11** (`vol-11`) | Rau Củ Bốn Mùa, Súp Potage & Bếp Chay Thanh Nhã | `#3C6B57` | `theme-verbena` | 16 | Live · 3 A5 PDFs |
| **Tập 12** (`vol-12`) | Bàn Tiệc Lễ Hội Noël, Bản Đồ Phô Mai & Nghệ Thuật Rượu Vang | `#A87D28` | `theme-champagne` | 16 | Live · 3 A5 PDFs |
| **Tập 13** (`vol-13`) | Hải Sản Bờ Biển Pháp: Hào, Vẹm, Tôm Hùm & Cá Hai Miền Biển | `#245B6E` | `theme-marseille` | 16 | Live · 3 A5 PDFs |
| **Tập 14** (`vol-14`) | Salon de Thé, Mứt Quả, Đồ Muối Garde-Manger & Apéritif Pháp | `#8C3446` | `theme-patisserie` | 16 | Live · 3 A5 PDFs |

**Đội ngũ 6 Cố vấn (`data/mentors.json`):** `minh` (Minh — Bạn Bếp Việt–Pháp), `chef_henri_paris` (Paris & Loire), `madame_claire_normandie` (Bắc & Tây Bắc), `monsieur_paul_lyon` (Đông–Trung & Alps), `tante_margaux_bordeaux` (Tây Nam), `mamie_solange_provence` (Nam Địa Trung Hải & Corse).

---

## 5. Hạ Tầng Cloudflare, Biến Môi Trường & Bảo Mật (`awf-shield` Fortress)

### 5.1 Tài Nguyên Cloudflare (`OBSERVED`)
- **Cloudflare Account:** `1b9498a0ce4a2d692b5639adbc2fbb37` (`bangluutru@gmail.com`)
- **Pages Project:** `bep-phap`
  - Custom Domain: **`https://bepphap.chottoday.com`** (CNAME proxied `bepphap -> bep-phap.pages.dev` trên zone `chottoday.com`, SSL Active; mirror `https://bep-phap.pages.dev`)
  - Pages Secret: `EDGE_GUARD_SECRET` (khớp Worker)
- **Worker API:** `bep-phap-community-api` (`worker/community-api/`, URL `https://bep-phap-community-api.bangluutru.workers.dev`)
  - **D1 Database:** `bep-phap-community` (binding `DB`, ID `8a755838-335e-4171-90b7-93db6958c958`, schema tại `worker/community-api/schema.sql`)
  - **R2 Bucket (Private Vault):** `bep-phap-vault` (binding `CONTENT_VAULT`, **`1.065`** shard đã đồng bộ)
  - **Durable Object:** `KitchenGlobeRoom` (binding `GLOBE_ROOM` — WebSocket presence + trạng thái IP-ban toàn cục + phát hiện hành vi cào)
  - **Workers AI:** binding `AI` (`@cf/google/gemma-4-26b-a4b-it`, fallback `@cf/meta/llama-4-scout-17b-16e-instruct` & `@cf/meta/m2m100-1.2b`)
  - **Turnstile Widget:** `bep-phap` (chế độ `invisible`, public sitekey `0x4AAAAAAGfF3Qs5QqaqmCib` trong `worker/community-api/wrangler.jsonc`, hostnames: `bepphap.chottoday.com`, `bep-phap.pages.dev`, `localhost`, `127.0.0.1`)

### 5.2 Biến Môi Trường & Secrets (KHÔNG BAO GIỜ commit bí mật vào Git)

| Biến | Nơi lưu | Tính chất | Vai trò |
|---|---|---|---|
| `ADMIN_SECRET` | Worker Secret + `.env.admin.local` (gitignored) | Bí mật | Đăng nhập Admin Security / Unban IP & chạy `test_anti_scrape.py` |
| `EDGE_GUARD_SECRET` | Worker Secret + Pages Secret (`bep-phap`) | Bí mật | Xác thực đồng bộ danh sách ban Pages `_worker.js` ↔ Worker API (`edgeGuardSynced: true`) |
| `TOKEN_HMAC_SECRET` | Worker Secret | Bí mật | Ký token phiên đọc nội dung ngắn hạn gắn IP (`/api/content/session`) |
| `TURNSTILE_SECRET_KEY` | Worker Secret | Bí mật | Xác thực `siteverify` phía server với Cloudflare Turnstile |
| `TURNSTILE_SITE_KEY` | `worker/community-api/wrangler.jsonc` | Công khai | `0x4AAAAAAGfF3Qs5QqaqmCib` |
| `TURNSTILE_HOSTNAMES` | `worker/community-api/wrangler.jsonc` | Công khai | `bepphap.chottoday.com,bep-phap.pages.dev` (không đưa `localhost` vào allowlist prod) |
| `ALLOWED_ORIGINS` | `worker/community-api/wrangler.jsonc` | Công khai | `https://bepphap.chottoday.com,https://bep-phap.pages.dev,http://localhost,http://127.0.0.1` |

---

## 6. API Reference (`worker/community-api/src/index.ts`)

| Endpoint | Method | Chức năng |
|---|---|---|
| `/api/health` | `GET` | Trạng thái Worker, `edgeGuardSynced`, `vaultEnabled`, AI model |
| `/api/content/config` | `GET` | Cấu hình watermark không phá hủy & Turnstile public sitekey |
| `/api/content/challenge` | `POST` | Cấp dynamic PoW nonce (kiểm tra chặt `Origin`, độ khó động `13–16`) |
| `/api/content/session` | `POST` | Verify PoW (single-use) + Turnstile `siteverify` → cấp short-lived reader session |
| `/api/content/volume/:volId/meta` | `GET` | Trả metadata + mục lục từng tập từ R2 Private Vault |
| `/api/content/spread/:volId/:lang/:idx` | `GET` | Trả spread HTML + ảnh WebP cho `lang` thuộc `(vi\|fr\|en)` từ R2 Private Vault |
| `/api/content/pantry-swaps` | `GET` | Trả dữ liệu thay thế nguyên liệu từ R2 Private Vault |
| `/api/bootstrap`, `/api/locations`, `/api/recipes/stats` | `GET` | Khởi tạo Góc Cộng Đồng Địa Cầu, vị trí địa lý & thống kê nấu món |
| `/api/passport`, `/recover`, `/me`, `/logout` | `POST/GET/PATCH` | Quản lý Hộ chiếu đầu bếp cộng đồng |
| `/api/messages`, `/api/checkins`, `/api/reports` | `GET/POST` | Tin nhắn cộng đồng, check-in đã nấu món (dịch AI) & báo cáo vi phạm |
| `/ws` | `WebSocket` | Kết nối realtime Địa cầu Cộng đồng (`KitchenGlobeRoom` DO) |
| `/api/admin/login`, `/overview`, `/security`, `/security/unban`, `/watermark`, `/vault/batch` | `GET/POST` | Bảng quản trị, xem/gỡ khóa IP bị ban, đồng bộ vault |
| `/api/internal/edge/bans`, `/api/internal/edge/report` | `GET/POST` | Đồng bộ IP-ban nội bộ Pages Edge ↔ Worker (`X-Edge-Secret`) |

---

## 7. Database Schema (`worker/community-api/schema.sql` — Cloudflare D1)

| Bảng | Mục đích | Ghi chú tương thích |
|---|---|---|
| `profiles` | Hồ sơ hộ chiếu đầu bếp (tên, khu vực, tọa độ, số món đã nấu, `recovery_hash`) | Giữ cột `region_label_it` kế thừa tương thích chung schema cộng đồng họ Bếp |
| `messages` | Tin nhắn cộng đồng & thảo luận từng món (`channel`, `recipe_id`, `translations_json`, `reactions_json`) | Có index theo `(channel, is_deleted, created_at DESC)` và `(recipe_id, ...)` |
| `cooked_checkins` | Ghi nhận người dùng đã nấu món (`UNIQUE(recipe_id, profile_id)`) | Hỗ trợ ghi chú đa ngôn ngữ |
| `reports` | Báo cáo tin nhắn vi phạm cho admin xử lý | `status`: `open` / `resolved` |
| `site_settings` | Cấu hình động (thông báo toàn site, cấu hình watermark) | Lưu dạng `key` / `value_json` |
| `admin_audit_logs` | Nhật ký thao tác quản trị (unban, xóa tin nhắn, đổi cấu hình) | Truy vết bảo mật |
| `security_events` | Nhật ký sự kiện chống cào (`edge_honeypot`, `bot_ua_ban`, `turnstile_failed`, `challenge_replayed`) | Index theo thời gian và `ip_hash` |

---

## 8. Runbook Thao Tác Thường Dùng

### A. Sửa UI / Dữ liệu Webbook & Deploy Live
```bash
cd /Users/tranhaibang/.gemini/antigravity-ide/scratch/chotto/bep-phap
python3 scripts/validate_content.py
python3 scripts/check_design_compliance.py
bash scripts/deploy.sh
```

### B. Deploy Cập Nhật Worker API
```bash
cd /Users/tranhaibang/.gemini/antigravity-ide/scratch/chotto/bep-phap/worker/community-api
npx tsc --noEmit
npx wrangler deploy
```

### C. Chạy Kiểm Định Bảo Mật Đầy Đủ Trên Production
```bash
cd /Users/tranhaibang/.gemini/antigravity-ide/scratch/chotto/bep-phap
# 1. Safe probe (không tự ban IP)
python3 ~/.gemini/config/skills/awf-shield/scripts/probe_shield.py \
  --url https://bepphap.chottoday.com --profile fortress --mode safe

# 2. Full 29-assertion regression suite (test Turnstile, PoW, Honeypot, Bot UA + tự unban IP)
python3 scripts/test_anti_scrape.py
```

### D. Xuất Lại PDF A5 & Preflight Cho 1 Tập (hoặc 14 Tập)
```bash
python3 scripts/build_book.py --volume vol-01 --lang all
for l in vi fr en; do python3 scripts/preflight.py --prefix "bep_phap_vol01_${l}"; done
```

### E. Mở Rộng Thêm Tập 15+ Trong Tương Lai
1. Thêm khai báo `vol-15` vào `encyclopedia.config.json` và tạo thư mục `data/volumes/vol-15/` (`book.config.json`, `chapters/ch01..04.json`, `recipes/<16-slugs>.json`, `catalog.json` — đảm bảo 100% slug không trùng 224 slug cũ, tiêu đề `<= 44` ký tự, nguyên liệu `<= 52` ký tự, `how_to_eat <= 120` ký tự).
2. Vẽ 12 pack màu nước nội sinh (1 cover + 3 hero pack 2×3 + 8 dual-steps pack 2×6 nền trắng `#FFFFFF`), đặt vào `assets/packs/vol-15/` rồi chạy `python3 scripts/slice_wave_packs.py --volumes vol-15 --strict`.
3. Chạy `validate_content.py`, `build_book.py --volume vol-15 --lang all`, `preflight.py`, `check_design_compliance.py` và `bash scripts/deploy.sh`.

---

## 9. Quy Ước Bất Biến & Bẫy Đã Khắc Phục (Lessons Learned — Đừng Lặp Lại)

1. **Regex ngôn ngữ trên Worker R2 Vault (`worker/community-api/src/index.ts`):** Đã sửa từ `(vi|it|en)` sang **`(vi|fr|en)`** — tuyệt đối giữ đúng `fr` cho mọi route `/api/content/spread/:vol/:lang/:idx`.
2. **Nhãn triết lý thang `Frais ↔ Mijoté` (`balance_svg.py` + `book.css`):** Không đặt chuỗi dài vào `<text>` cố định trong SVG `viewBox="0 0 186 38"` (sẽ bị cắt hai đầu); luôn giữ cơ chế `<div class="yy-badge-html">` nằm ngay dưới thanh SVG `viewBox="0 0 186 24"` để xuống dòng giữa gọn 100%.
3. **Radar 5 nốt hương (`balance_svg.py`):** Giữ `viewBox="0 0 228 128"`, `cx=114.0`, `max_r=33.0` để nhãn 2 bên (`Vang/Chua`, `Thơm Bùi`, `Wine/Acid`) không bao giờ chạm biên.
4. **Bản địa hóa đơn vị nguyên liệu (`recipe_spread.py` + `build_webbook.py`):** Mọi đơn vị mới thêm vào trường `ingredients[*].amount` cần kiểm tra qua `localize_amount()` (khớp theo ranh giới từ Unicode, không phân biệt hoa thường, chuyển `tbsp/tsp` → `c. à s./c. à c.` cho tiếng Pháp) để tránh lọt tiếng Việt sang bản `FR`/`EN`.
5. **Header nhân vật cố vấn trong spread `FR`/`EN` (`recipe_spread.py`):** Để `mentor_sub = ""` để không hiện phụ đề tiếng Việt dưới tên cố vấn tiếng Pháp/Anh.
6. **Tooltip bản đồ 13 Régions (`build_webbook.py`):** Giữ `max-width: 270px; white-space: normal; overflow-wrap: break-word;` để tên vùng dài như `Provence-Alpes-Côte d'Azur` không bị tràn phải.
7. **Bản đồ vector liền mạch `0.00px` (`build_france_map_svg.py`):** Luôn đơn giản hóa trên cung chung topology thay vì đơn giản hóa rời từng đa giác vùng.
8. **CSP & Turnstile (`scripts/build_webbook.py`):** Giữ nguyên `https://challenges.cloudflare.com` trong `script-src`, `connect-src` và `frame-src` của cả `_headers` lẫn `_worker.js`.
9. **Kỷ luật thẩm mỹ:** 0 emoji hệ điều hành (100% dùng `bp_icons.js`), chỉ dùng bo góc tròn `14px / 10px / 7px / 4px` (cấm `squircle`), luôn sửa CSS cộng đồng ở `templates/community/` chứ không sửa trong `output/webbook/`.

---

## 10. Liên Kết Hệ Sinh Thái & Backlog Mở Rộng

- **Danh mục tổng các dự án Chotto:** `../_danh-muc/repos.json` (đã đăng ký `chotto/bep-phap` → `bepphap.chottoday.com`).
- **Bộ hướng dẫn chuẩn họ Bếp:** `../_huong-dan/COOKBOOK_PLAYBOOK.md`.
- **Backlog mở rộng gợi ý:**
  1. **Nhánh in ấn KDP (`print-kdp`):** Toàn bộ 42 file PDF A5 (`50 trang/cuốn`, preflight 0 lỗi) đã sẵn sàng trong `output/`; có thể tách nhánh `print-kdp` bổ sung bìa lưng/gáy sách khi xuất bản giấy Amazon KDP.
  2. **Tủ Sách Liên Kết (Cross-Kitchen Switcher):** Kết nối `bepphap.chottoday.com` với `bepviet`, `bepnhat`, `bephan`, `bepthai`, `bepy` trên cổng `bepthegioi.chottoday.com`.
  3. **Mở rộng Tập 15–18 (nếu muốn tăng quy mô vượt 224 món):** *Ẩm Thực Hải Ngoại Pháp (Outre-Mer: Martinique, Réunion)*, *Cẩm Nang Vang Pháp & Nghệ Thuật Phối Món*, *Bếp Gia Đình Hàng Ngày 30 Phút*, *Bánh Kẹo Vùng Miền (Calissons, Nougat, Caramels)*.
