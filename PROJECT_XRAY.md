# PROJECT X-RAY & HANDOVER — Sổ Tay Ẩm Thực Pháp — Bếp Pháp (`bep-phap`)

> **Tài liệu nguồn sự thật (SSOT) để tiếp nối dự án ở bất kỳ conversation mới nào mà không thất lạc bối cảnh.**
> Cập nhật lần cuối: `2026-12-04` · Nhánh sản xuất: `main`.

---

## 1. Tổng Quan & Trạng Thái Hiện Tại

| Thuộc tính | Giá trị thực tế (`OBSERVED`) |
|---|---|
| **Tên thương hiệu chính thức** | **Sổ Tay Ẩm Thực Pháp — Bếp Pháp** *(quy ước khiêm tốn: dùng "Sổ Tay", KHÔNG dùng "Bách Khoa")* |
| **Thư mục cục bộ & GitHub Repo** | `/Users/tranhaibang/.gemini/antigravity-ide/scratch/chotto/bep-phap` · `https://github.com/bangluutru/bep-phap` |
| **Production URL & Pages Mirror** | `https://bepphap.chottoday.com` (**SSL Active**, Cloudflare Pages mirror: `https://bep-phap.pages.dev`) |
| **Worker Community & Vault API** | `https://bep-phap-community-api.bangluutru.workers.dev` |
| **Cloudflare Turnstile (Invisible)** | Widget `bep-phap` (`invisible`) · Public Site Key `0x4AAAAAAGfF3Qs5QqaqmCib` · Hostnames: `bepphap.chottoday.com, bep-phap.pages.dev, localhost, 127.0.0.1` · `TURNSTILE_SECRET_KEY` đã nạp vào Worker |
| **Quy mô nội dung đã phát hành** | **14 / 14 Tập** · **56 Chương** · **224 Công thức độc lập** (`224` slug duy nhất) · **42 Gia vị & Thảo mộc Pháp** · **13 / 13 Vùng Pháp chính quốc (Régions INSEE 2016 + Đảo Corse)** · **5 Cụm Ẩm Thực** · **2 Chuyên mục Di sản** (`5 Xốt Mẹ & Kỹ Pháp`, `Patisserie & Phô Mai`) |
| **Ngôn ngữ** | Tam ngữ chuyển đổi tức thì: **`VI · Français · EN`** kèm phiên âm IPA + cách đọc tiếng Việt (`vi_read`) và đơn vị đo lường bản địa hóa 100% (`0/1.344` lỗi lọt đơn vị) |
| **Ấn phẩm in ấn (Print/KDP)** | **42 file PDF A5 Print** (`50 trang/cuốn`) + **42 file PDF Spread** (`25 spread/cuốn`) = **84 file PDF** (`vol-01..vol-14` × `vi/fr/en`), **0 lỗi preflight** |
| **Kho tranh màu nước** | 100% vẽ nội sinh bằng `image-generator` (0 API trả phí): **14 bìa tập**, **224 tranh món ăn hero**, **1.344 tranh bước nấu (6 bước/món)**, **5 danh thắng**, **6 nhân vật cố vấn**, **164/164 pack cắt QA 0 cảnh báo** |
| **Trạng thái kiểm định** | `validate_content.py`: **0 lỗi (224 món)** · `check_design_compliance.py`: **PASSED (0 lỗi, 0 emoji)** · `probe_shield.py --profile fortress --mode safe` (`https://bepphap.chottoday.com`): **10/10 PASS (0 WARN, 0 FAIL)** · `test_anti_scrape.py` (`https://bepphap.chottoday.com`): **29/29 PASS (gồm Turnstile, PoW, Honeypot, Bot UA)** · Browser Visual QA Desktop + Mobile (`VI · FR · EN`): **4/4 PASS, 0 console errors** |
| **Code Health** | 🟢 **Healthy & Production Live (14/14 Volumes)** |

---

## 2. Kiến Trúc Tổng Thể & Dòng Dữ Liệu

```text
[Source Data & Assets (Git)]
  encyclopedia.config.json                     (14 tập, 5 cụm, 5 danh thắng)
  data/volumes/vol-01..vol-14/recipes/*.json   (224 công thức độc lập)
  data/regions_france.json                     (13 Régions INSEE 2016 + đảo Corse)
  data/pantry_glossary.json                    (42 mục gia vị, bơ sữa, thảo mộc, rượu vang & mẹo thay thế 0% cồn)
  data/mentors.json                            (6 nhân vật cố vấn: Minh, Henri, Claire, Paul, Margaux, Solange)
  data/france_map_svg.json                     (Bản đồ vector 368×392, 0.00px hở biên giới + khung đảo Corse)
  templates/{shared,community,components,styles}/
        │
        ▼  python3 scripts/build_webbook.py
[Build Artifacts (gitignored)]
  ├── output/webbook/                          ──► Cloudflare Pages (`bep-phap` -> bep-phap.pages.dev)
  │     ├── index.html, library_index.js           (metadata tìm kiếm nhẹ, KHÔNG lộ toàn văn công thức)
  │     ├── _worker.js, _headers, robots.txt       (Fortress Edge Shield: Honeypot, Bot/AI ban, Social allowlist)
  │     ├── assets/ (262 public WebPs, Cocotte SVG favicon, OG image)
  │     └── shared/bp_icons.js, community/*
  └── output/vault/ (1,065 private shards)     ──► python3 scripts/sync_vault.py ──► Cloudflare R2 (`bep-phap-vault`)
                                                                                              ▲
[Reader Browser] ──► Dynamic PoW (+ optional Turnstile) ──► Worker (`bep-phap-community-api`)
                     ──► Short-lived IP-bound Session Token ──► Fetch protected recipe & spread shards
```

---

## 3. Lộ Trình 14 Tập · 224 Công Thức (`vol-01` → `vol-14`)

| Tập | Chủ đề chính | Accent | Số món | Trạng thái |
|---|---|---|---|---|
| **Tập 1** (`vol-01`) | Tinh Hoa Bistro Paris, 5 Xốt Mẹ & Giao Thoa Việt–Pháp | `#7F2232` | 16 | Ready · Live · 3 PDFs |
| **Tập 2** (`vol-02`) | Hành Trình 5 Cụm & 13 Vùng Pháp: Biển Manche Đến Đảo Corse | `#233D5E` | 16 | Ready · Live · 3 PDFs |
| **Tập 3** (`vol-03`) | Cẩm Nang 5 Xốt Mẹ, Nước Hầm Fond & Kỹ Pháp Nền Bếp Pháp | `#B88626` | 16 | Ready · Live · 3 PDFs |
| **Tập 4** (`vol-04`) | Boulangerie & Viennoiserie: Bánh Mì Men Tự Nhiên & Ngàn Lớp | `#9B4A2D` | 16 | Ready · Live · 3 PDFs |
| **Tập 5** (`vol-05`) | Pâtisserie Kinh Điển & Tiệm Bánh Ngọt Paris | `#64587A` | 16 | Ready · Live · 3 PDFs |
| **Tập 6** (`vol-06`) | Bắc & Tây Bắc: Xứ Bơ, Rượu Táo & Biển Đại Tây Dương | `#2F5D7A` | 16 | Ready · Live · 3 PDFs |
| **Tập 7** (`vol-07`) | Đông – Trung Pháp: Bouchon Lyon, Vang Bourgogne & Núi Alps | `#7A283B` | 16 | Ready · Live · 3 PDFs |
| **Tập 8** (`vol-08`) | Tây Nam Trù Phú: Vịt Périgord, Bordeaux & Xứ Basque | `#6D462F` | 16 | Ready · Live · 3 PDFs |
| **Tập 9** (`vol-09`) | Nam Địa Trung Hải & Đảo Corse: Dầu Olive & Thảo Mộc Nắng Vàng | `#4A6B54` | 16 | Ready · Live · 3 PDFs |
| **Tập 10** (`vol-10`) | Bistro, Brasserie, Charcuterie & Giao Thoa Bếp Việt – Pháp | `#9E5231` | 16 | Ready · Live · 3 PDFs |
| **Tập 11** (`vol-11`) | Rau Củ Bốn Mùa, Súp Potage & Bếp Chay Thanh Nhã | `#3C6B57` | 16 | Ready · Live · 3 PDFs |
| **Tập 12** (`vol-12`) | Bàn Tiệc Lễ Hội Noël, Bản Đồ Phô Mai & Nghệ Thuật Rượu Vang | `#A87D28` | 16 | Ready · Live · 3 PDFs |
| **Tập 13** (`vol-13`) | Hải Sản Bờ Biển Pháp: Hào, Vẹm, Tôm Hùm & Cá Hai Miền Biển | `#245B6E` | 16 | Ready · Live · 3 PDFs |
| **Tập 14** (`vol-14`) | Salon de Thé, Mứt Quả, Đồ Muối Garde-Manger & Apéritif Pháp | `#8C3446` | 16 | Ready · Live · 3 PDFs |

---

## 4. Hạ Tầng Cloudflare & Bảo Mật (`awf-shield` — Profile Fortress)

### 4.1 Tài Nguyên Cloudflare (`OBSERVED`)
- **Cloudflare Account:** `1b9498a0ce4a2d692b5639adbc2fbb37` (`bangluutru@gmail.com`)
- **Pages Project:** `bep-phap` — Custom Domain **`https://bepphap.chottoday.com`** (CNAME proxied trên zone `chottoday.com`, SSL Active; mirror `https://bep-phap.pages.dev`) — Pages Secret `EDGE_GUARD_SECRET` đã cài khớp Worker.
- **Worker API:** `bep-phap-community-api` (`https://bep-phap-community-api.bangluutru.workers.dev`)
  - **D1 Database:** `bep-phap-community` (`8a755838-335e-4171-90b7-93db6958c958`)
  - **R2 Private Vault:** `bep-phap-vault` (`1,065` shard đã đồng bộ)
  - **Durable Object:** `KitchenGlobeRoom` (`GLOBE_ROOM` — presence + IP-ban sync + scraper behavior detection)
  - **Workers AI:** `@cf/google/gemma-4-26b-a4b-it`
  - **Turnstile Widget:** `bep-phap` (chế độ `invisible`, sitekey public `0x4AAAAAAGfF3Qs5QqaqmCib` trong `wrangler.jsonc`, secret `TURNSTILE_SECRET_KEY` đã nạp trên Worker, `siteverify` kiểm tra đủ `success`, `action: "reader_session"`, và `hostname`).

### 4.2 Trạng Thái Production
- Toàn bộ Custom Domain (`https://bepphap.chottoday.com`), SSL/TLS, Invisible Turnstile, Dynamic PoW, Edge Honeypot và Private R2 Vault đã kích hoạt hoàn chỉnh và vượt qua **29/29 kiểm thử `scripts/test_anti_scrape.py`** + **10/10 `probe_shield.py --profile fortress`**.

---

## 5. Danh Mục Script Vận Hành Nhanh

| Lệnh | Mục đích |
|---|---|
| `python3 scripts/validate_content.py` | Kiểm định toàn bộ 14 tập / 224 món / 13 Régions / 42 gia vị + kiểm tra đủ ảnh màu nước (`0` lỗi) |
| `python3 scripts/check_design_compliance.py` | Kiểm tra tuân thủ `DESIGN_SYSTEM.md` (0 emoji, hệ bo góc tròn `14/10/7/4px`, không `squircle`) |
| `python3 scripts/slice_wave_packs.py --volumes vol-01..vol-14 --strict` | Cắt pack màu nước 2×3 / 3×2 & kiểm định sạch viền (`dark_px <= 40`) |
| `python3 scripts/build_book.py --volume vol-XX --lang all` | Xuất PDF A5 Print (50 trang) & Spread (25 trang đôi) cho cả 3 ngôn ngữ `vi/fr/en` |
| `python3 scripts/preflight.py --prefix bep_phap_volXX_vi` | Kiểm tra tràn chữ, số trang & lỗi dàn trang trên PDF đầu ra |
| `bash scripts/deploy.sh` | Build Webbook + Sync R2 Private Vault tăng dần + Deploy Cloudflare Pages |
| `python3 scripts/build_france_map_svg.py` | Tái tạo bản đồ SVG 13 Régions + Corse liền mạch `0.00px` từ nguồn GeoJSON |
