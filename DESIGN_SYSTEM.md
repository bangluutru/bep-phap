# Bếp Pháp — Formal Design System & Aesthetic Contract

> Quy chuẩn thiết kế thống nhất cho toàn bộ hệ sinh thái **Bếp Pháp** (*Sổ Tay Ẩm Thực Pháp*, Webbook 3D, Trang đọc chữ lớn, Bản đồ 5 Cụm · 13 Régions + Đảo Corse, 5 Xốt Mẹ & Kỹ Pháp, Patisserie & Phô Mai, Từ điển Gia vị & Thảo mộc Pháp, Tìm kiếm IPA/Tam ngữ, Cộng đồng Địa cầu & Bản in A5 PDF).
> Mọi tính năng mới hoặc tập sách mới **BẮT BUỘC** tuân thủ tài liệu này và vượt qua `python3 scripts/check_design_compliance.py`.

---

## 1. Triết Lý Thị Giác (Core Aesthetic)
**"Giấy Kem Paris & Nét Mực Bistro Trầm — Đỏ Vang Bordeaux, Xanh Navy Pháp, Vàng Bơ Normandie & Xanh Thảo Mộc Provence."**

Bếp Pháp kế thừa trọn vẹn khung UX thân thiện và hệ bo góc tròn của hệ sinh thái Bếp Việt nhưng mang thần thái cổ điển Paris–Provence: nền bàn đọc đá phiến *Ardoise* (`#1E1C22`), trang giấy kem *Paris* (`#F6F1E7`), mực nâu-trầm *Bistro* (`#1F1B1A`), kết hợp bộ sắc bản sắc Pháp (*Bordeaux*, *French Navy*, *Butter Gold*, *Provence Herb*, *Lavender Slate*).

---

## 2. Hệ Màu Chuẩn (Canonical Color Tokens)

### 2.1 Nền Bàn Đọc & Thanh Điều Hướng Tối (Chrome)
| Token | Giá trị | Vai trò |
|---|---|---|
| `--desk-dark` | `#1E1C22` | Nền mặt bàn tối chế độ đọc sách 3D (Đá phiến *Ardoise* Paris) |
| `--desk-glow` | `#312C33` | Ánh sáng trung tâm phía sau trang sách mở |
| Topbar / Dock | `rgba(24, 21, 26, 0.94)` | Thanh điều hướng trên & thanh neo dưới |
| Topbar border | `rgba(255, 255, 255, 0.12)` | Viền tách mảnh giữa chrome tối & sân khấu |

### 2.2 Giấy Kem Paris, Thẻ Nội Dung & Viền (Paris Parchment Surfaces)
| Token | Giá trị | Vai trò |
|---|---|---|
| `--ground-cream` | `#EDE4D4` | Nền giấy in trang công thức A5 |
| `--paper-ground` | `#F6F1E7` | Nền vùng cuộn (Kệ sách, Atlas, 5 Xốt Mẹ, Patisserie & Phô mai, Gia vị, Cộng đồng) |
| `--paper-cream` | `#FAF6EE` | Nền bìa phụ, vùng làm dịu mắt |
| `--card-warm` | `#FFFDF9` | Thẻ nổi ưu tiên (Modal, Thẻ công thức, Sidebar cộng đồng) |
| `--card-panel` | `#F8F3E9` | Nền phụ trong modal/drawer/thẻ con |
| `--card-white` | `#FFFFFF` | Thẻ kệ sách & khung ảnh cắt nền trắng |
| Viền giấy ấm | `#DCD0BC`, `#C8B69A` | Viền thẻ tiêu chuẩn (`1px`–`1.5px`) |
| Viền vàng nhấn | `#C99936` | Viền Spotlight tìm kiếm, modal chính, thẻ nổi bật |

### 2.3 Chữ & Mực (Bistro Ink Hierarchy)
| Token | Giá trị | Vai trò |
|---|---|---|
| `--ink-dark` | `#1F1B1A` | Tiêu đề & nội dung chính trên nền sáng |
| Mực phụ trên sáng | `#5A504B` | Mô tả ngắn, chú thích, phiên âm IPA & cách đọc Việt |
| `--ink-muted` | `#D1C7BA` | Chữ phụ trên thanh công cụ tối |

### 2.4 Năm Sắc Paris–Provence (Signature Accents)
| Token | Giá trị | Ý nghĩa sử dụng |
|---|---|---|
| `--bordeaux` | `#7F2232` | Đỏ Rượu Vang Bordeaux — CTA chính, Đông–Trung, nồi hầm vang |
| `--french-navy` | `#233D5E` | Xanh Navy Pháp — Paris, 5 Xốt Mẹ & Kỹ pháp, tiêu đề học thuật |
| `--butter-gold` | `#C99936` | Vàng Bơ Normandie — Spotlight, Patisserie, ★ đặc sản định danh vùng |
| `--provence-herb` | `#4A6B54` | Xanh Thảo Mộc Provence — Trạng thái active, đã nấu, Nam Địa Trung Hải, ⌂ hương vị chung cụm |
| `--lavender-slate` | `#64587A` | Tím Oải Hương Provence — Sắc nhấn phụ cho Patisserie & Salon de Thé |
| Live Beacon | `#FFA818` | Đèn sáng đầu bếp đang online trên Địa cầu |

### 2.5 Bộ 14 Chủ Đề Bìa Sách (`templates/styles/book.css`)
- **Vol 1 (`theme-bordeaux`):** Đỏ Rượu Vang Bordeaux (`#7F2232`) — Bistro Paris & 5 Xốt Mẹ
- **Vol 2 (`theme-navy`):** Xanh Navy Pháp (`#233D5E`) — 5 Cụm & 13 Régions
- **Vol 3 (`theme-butter`):** Vàng Bơ Normandie (`#B88626`) — Cẩm Nang 5 Xốt Mẹ & Fond
- **Vol 4 (`theme-terracotta`):** Nâu Vỏ Bánh Boulangerie (`#9B4A2D`) — Bánh Mì & Viennoiserie
- **Vol 5 (`theme-lavender`):** Tím Oải Hương Paris (`#64587A`) — Pâtisserie Kinh Điển
- **Vol 6 (`theme-manche`):** Xanh Biển Manche (`#2F5D7A`) — Bắc & Tây Bắc Bơ – Táo
- **Vol 7 (`theme-pinot`):** Vang Pinot Noir Bourgogne (`#7A283B`) — Đông–Trung, Lyon & Alps
- **Vol 8 (`theme-perigord`):** Nâu Nấm Cục Périgord (`#6D462F`) — Tây Nam Vịt & Bordeaux
- **Vol 9 (`theme-provence`):** Xanh Thảo Mộc Provence (`#4A6B54`) — Nam Địa Trung Hải & Corse
- **Vol 10 (`theme-copper`):** Đồng Nồi Pháp (`#9E5231`) — Bistro, Brasserie & Giao Thoa Việt–Pháp
- **Vol 11 (`theme-verbena`):** Xanh Cỏ Roi Ngựa (`#3C6B57`) — Rau Củ Bốn Mùa & Potage
- **Vol 12 (`theme-champagne`):** Vàng Champagne Noël (`#A87D28`) — Bàn Tiệc Lễ Hội & Phô Mai
- **Vol 13 (`theme-marseille`):** Xanh Cảng Marseille (`#245B6E`) — Hải Sản Hai Bờ Biển
- **Vol 14 (`theme-patisserie`):** Hồng Mâm Xôi Salon de Thé (`#8C3446`) — Salon de Thé & Garde-Manger

---

## 3. Hệ Typography Tam Ngữ (`VI · Français · EN` + IPA)
- **Font Tiêu Đề (Display Serif):** `"Playfair Display", "Spectral", Georgia, serif`
- **Font Giao Diện & Thân Bài (Body Sans):** `"Be Vietnam Pro", "Plus Jakarta Sans", sans-serif`
- **Font Fallback Stability:** Dùng `font-size-adjust: from-font` trên nội dung chính để hạn chế CLS khi tải font.
- **Phiên âm IPA & Cách đọc Việt:** Hiển thị nghiêng mảnh (`font-style: italic; letter-spacing: 0.015em`) ngay dưới tiêu đề món, tên vùng và mục từ điển gia vị.

---

## 4. Hợp Đồng Biểu Tượng (Iconography — ZERO System Emojis)
- **TUYỆT ĐỐI CẤM** emoji/emoticon hệ điều hành (`U+1F300–U+1FAFF`, `U+1F1E6–U+1F1FF`, `U+2600–U+27BF`) trong toàn bộ mã giao diện Web và PDF.
- Toàn bộ icon dùng SVG nội tuyến tại `templates/shared/bp_icons.js` và `templates/components/balance_svg.py` theo chuẩn `viewBox="0 0 24 24"`, `stroke="currentColor"`, `stroke-width="1.75"`, `stroke-linecap="round"`, kèm `fill-opacity="0.18"` tông màu Paris–Provence.
- **Favicon Riêng (`favicon.svg`, `favicon-32.png`, `apple-touch-icon.png`):** Nồi gang Cocotte / Nồi đồng Pháp nắp vòm tông Đỏ Bordeaux `#7F2232`, núm vàng bơ `#C99936`, nhánh thảo mộc Bouquet Garni xanh Provence `#4A6B54` & ngọn lửa ấm nhỏ trên nền giấy kem `#F6F1E7`.

---

## 5. Hợp Đồng Minh Họa Món Ăn (French Watercolor Contract)
- **Chất liệu:** Màu nước thủ công tươi sáng kết hợp nét viền mực nâu-trầm Bistro (`#352926`).
- **Nền tách (Cutout):** Nền trắng thuần `#FFFFFF` sạch tuyệt đối, không bóng đổ xám, không khung viền, không chữ/số trong ảnh.
- **Độ sạch rãnh cắt 3×2 / 3×4:** Cắt bằng `scripts/slice_sheet.py` đạt rãnh sạch (`dark_px == 0` mục tiêu, ngưỡng cứng `<= 40`).
- **Đạo cụ chuẩn văn hóa Pháp:** Nồi gang tráng men *Cocotte* (Bordeaux/Navy), chảo đồng *Mauviel*, bát súp sứ trắng đầu sư tử *Bol Lion*, đĩa sứ *Limoges/Gien*, thớt gỗ sồi, bó thảo mộc *Bouquet Garni* buộc dây gai, cây đánh trứng *fouet*, khay bánh nướng.

---

## 6. Ngữ Pháp Bố Cục & Hệ Bo Góc Chuẩn
- **Circular Arc Corner System (KHÔNG dùng `corner-shape: squircle`):**
  - `--radius-card: 14px`
  - `--radius-control: 10px`
  - `--radius-control-sm: 7px`
  - `--radius-micro: 4px`
- **Topbar (`33px` desktop / `29px` mobile):** Favicon Nồi Cocotte Bếp Pháp trái | Ngôn ngữ `VI · Français · EN` + 6 mục menu (`Kệ Sách · 5 Cụm · 13 Vùng · 5 Xốt Mẹ & Kỹ Pháp · Patisserie & Phô Mai · Gia Vị · Cộng Đồng`) + `Tìm món (/)` + `[ − | A | + ]` phải.
- **Thanh Trái (`aside.prov-rail`) & Sổ Tay 13 Régions 2 Tầng:** Gom 5 cụm ẩm thực, tách bạch Tầng 1 ★ Đặc sản Vùng vs Tầng 2 ⌂ Hương vị chung Cụm.
- **Bản đồ 13 Régions (+ Corse) Vector `0.00px`:** Rút gọn cung chung topology 1 lần (`ARC_EPS = 0.14`, 2 chữ số thập phân), `vector-effect: non-scaling-stroke`, Zoom/Pan `1×–6×`, Tooltip nổi WCAG 1.4.13 ở cả 2 chế độ bản đồ (có né góc trên-phải thanh zoom).
- **Địa Cầu Cộng Đồng:** MapLibre GL 3D + fallback D3 Orthographic Canvas, tốc độ xoay chuẩn `deltaTime` mặc định **25%**, thanh trượt `0%–100%` đồng bộ `localStorage` (`bp_globe_spin_speed`).
