# Sổ Tay Ẩm Thực Pháp — Bếp Pháp (`bep-phap`)

> **Carnet de Cuisine Française · Handbook of French Cuisine**
> Bộ sổ tay ẩm thực Pháp minh họa màu nước tam ngữ **`VI · Français · EN`** (kèm phiên âm IPA & cách đọc tiếng Việt), bản đồ tương tác **5 Cụm · 13 Vùng Pháp chính quốc (Régions) + Đảo Corse**, **2 Chuyên mục Di sản** (*5 Xốt Mẹ Escoffier & Kỹ Pháp Nền* + *Patisserie, Bánh Mì & Phô Mai*), cầu nối **Giao thoa Bếp Việt ↔ Pháp** và gợi ý nguyên liệu/0% cồn thực tế tại Việt Nam.

- **Webbook 3D Live:** `https://bepphap.chottoday.com` *(mirror: `https://bep-phap.pages.dev`)*
- **Quy mô:** **14 Tập · 56 Chương · 224 Công thức độc lập · 42 Gia vị & Thảo mộc Pháp · 6 Cố vấn ẩm thực**
- **Ấn phẩm in A5:** **42 cuốn PDF A5 sẵn sàng in KDP** (`14 tập × 3 ngôn ngữ VI/FR/EN`, 50 trang/cuốn, 0 lỗi preflight)
- **Bảo mật chống cào:** `awf-shield` mức **Fortress** (Cloudflare Pages Edge Shield + Private R2 Vault `1,065` shards + Invisible Turnstile `0x4AAAAAAGfF3Qs5QqaqmCib` + Dynamic PoW + Durable Object IP-ban sync — **29/29 PASS**)

## Hệ Thiết Kế Paris–Provence
- **Bảng màu:** Giấy kem Paris `#F6F1E7`, Đỏ rượu vang Bordeaux `#7F2232`, Xanh Navy Pháp `#233D5E`, Vàng bơ Normandie `#C99936`, Xanh thảo mộc Provence `#4A6B54`, Tím oải hương `#64587A`.
- **Kiểu chữ:** `Playfair Display` + `Spectral` + `Be Vietnam Pro` (tối ưu dấu tiếng Việt & tiếng Pháp).
- **Biểu tượng & Bo góc:** 100% SVG vẽ tay (`bp_icons.js`), 0 emoji hệ điều hành, hệ bo góc cung tròn chuẩn `14px / 10px / 7px / 4px`, favicon nồi gang Cocotte nắp vòm kèm Bouquet Garni.

## Lệnh Phát Triển & Xuất Bản Nhanh

```bash
# 1. Kiểm định toàn bộ nội dung, đường dẫn ảnh & tuân thủ thiết kế
python3 scripts/validate_content.py
python3 scripts/check_design_compliance.py

# 2. Xuất bản PDF A5 Print & Spread cho 1 tập (vi, fr, en)
python3 scripts/build_book.py --volume vol-01 --lang all
python3 scripts/preflight.py --prefix bep_phap_vol01_vi

# 3. Build Webbook, đồng bộ Private R2 Vault & Deploy lên Cloudflare Pages
bash scripts/deploy.sh
```

Xem chi tiết kiến trúc, hạ tầng Cloudflare và danh mục 14 tập tại [PROJECT_XRAY.md](PROJECT_XRAY.md).
