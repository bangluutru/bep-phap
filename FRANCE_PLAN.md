# Sổ Tay Ẩm Thực Pháp — Bếp Pháp (`bep-phap`)

> **Trạng thái triển khai (`2026-12-04`):** 🟢 **ĐÃ HOÀN THÀNH 14/14 TẬP · 56 CHƯƠNG · 224 CÔNG THỨC LIVE** tại `https://bepphap.chottoday.com` (Custom Domain SSL Active + Cloudflare Turnstile Invisible + Fortress R2 Vault `1.065` shards + 84 PDFs A5/Spread preflight 0 lỗi). Xem hồ sơ kỹ thuật vận hành chi tiết tại [PROJECT_XRAY.md](PROJECT_XRAY.md).

> **Tuyên ngôn bộ sách / Manifeste / Handbook Manifesto**
> - **VI:** Bộ sổ tay ẩm thực minh họa tam ngữ (`VI · Français · EN`) kèm phiên âm **IPA & cách đọc ngắn tiếng Việt** cho tên món, 13 vùng Pháp và gia vị; tôn vinh triết lý **Terroir (Thổ Nhưỡng)** & **Savoir-Faire (Kỹ Pháp Chuẩn Mực)** xuyên suốt **5 Cụm Ẩm Thực · 13 Vùng Chính Quốc (*Régions* + Đảo Corse)**, gắn kết **5 Xốt Mẹ Escoffier**, **Patisserie – Bánh Mì – Phô Mai**, những giao thoa lịch sử thú vị với **Bếp Việt** và hướng dẫn mua/thay thế nguyên liệu thực tế tại Việt Nam.
> - **Français:** Un carnet illustré trilingue (`VI · Français · EN`) avec transcription phonétique IPA pour les plats, régions et ingrédients — célébrant le **Terroir** et le **Savoir-Faire** à travers **5 Grands Territoires et 13 Régions métropolitaines (Corse incluse)**, les **5 Sauces Mères**, la **Pâtisserie, Boulangerie & Fromages**, les ponts historiques avec la cuisine vietnamienne et des équivalences pratiques au Vietnam.
> - **EN:** A trilingual (`VI · Français · EN`) illustrated handbook of French cuisine with IPA and Vietnamese pronunciation guides — uniting **Terroir & Savoir-Faire**, an interactive 5-cluster / 13-region (+ Corsica) culinary atlas, the **5 Mother Sauces**, **Patisserie, Bread & Cheese**, Franco-Vietnamese culinary bridges, and practical ingredient swaps for cooks in Vietnam and worldwide.

---

## 0. Định Danh Thương Hiệu & Chuẩn Ngôn Ngữ

- **Tên bộ sách:**
  - **VI:** Sổ Tay Ẩm Thực Pháp — Bếp Pháp
  - **Français:** Carnet de Cuisine Française — Bếp Pháp
  - **EN:** Handbook of French Cuisine — Bếp Pháp
- **Slug & Tên miền:** `bep-phap` · `https://bepphap.chottoday.com` (`https://bep-phap.pages.dev`)
- **3 ngôn ngữ cố định:** `VI · Français · EN` (`vi`, `fr`, `en`) + trường `phonetic` (`ipa`, `vi_read`, `search_ascii` chuẩn hóa `œ→oe`, `ç→c`, bỏ dấu Pháp & Việt cho Spotlight Search).

---

## 1. Bản Đồ 5 Cụm Ẩm Thực · 13 Vùng Pháp Chính Quốc (*Régions* + Đảo Corse)

Phân vùng theo chuẩn hành chính INSEE 2016 và **"Tam Giác Chất Béo Pháp" (*La Carte des Matières Grasses*: Bơ & Kem — Mỡ Vịt/Ngỗng — Dầu Olive)**:

1. **Paris & Thung Lũng Hoàng Gia (*Paris & Val de Loire* · 2 vùng):** `Île-de-France` (`11`), `Centre-Val de Loire` (`24`) — *Bistro Paris, Haute Cuisine, Pâtisserie cổ điển, Tarte Tatin & phô mai dê Loire.*
2. **Bắc & Tây Bắc Bơ – Táo – Biển (*Nord & Ouest Beurre–Cidre* · 4 vùng):** `Hauts-de-France` (`32`), `Normandie` (`28`), `Bretagne` (`53`), `Pays de la Loire` (`52`) — *Bơ lên men & bơ muối, kem Crème fraîche, rượu táo Cidre, bia Flandre, kiều mạch & xốt bơ trắng Beurre Blanc.*
3. **Đông – Trung: Rượu Vang, Lyon & Alps (*Est, Bourgogne & Alpes* · 3 vùng):** `Grand Est` (`44`), `Bourgogne-Franche-Comté` (`27`), `Auvergne-Rhône-Alpes` (`84`) — *Hầm rượu vang đỏ Bourgogne, mù tạt Dijon, Quiche Lorraine, Alsace, Bouchon Lyonnais & phô mai núi Alps.*
4. **Tây Nam: Vịt, Nấm Cục & Bordeaux – Basque (*Sud-Ouest Terroir* · 1 vùng lớn):** `Nouvelle-Aquitaine` (`75`) — *Mỡ vịt Confit, nấm cục Périgord, vang Bordeaux, Canelé & ớt Espelette xứ Basque.*
5. **Nam Địa Trung Hải & Đảo Corse (*Midi & Corse* · 3 vùng):** `Occitanie` (`76`, cầu nối kép Toulouse–Tây Nam & Languedoc–Địa Trung Hải), `Provence-Alpes-Côte d'Azur` (`93`), `Corse` (`94`) — *Dầu olive nguyên chất, Herbes de Provence, nghệ tây, súp cá Bouillabaisse, Cassoulet & phô mai Brocciu đảo Corse.*

### Hệ 2 Tầng Địa Lý Trên Sổ Tay 13 Régions
- **Tầng 1 ★ (`region_ids`):** *Đặc sản định danh vùng (Spécialité Régionale)*.
- **Tầng 2 ⌂ (`regional_region_ids`):** *Hương vị truyền thống chung cụm/liên vùng (Cuisine de Terroir)* — bảo đảm **13/13 Régions** đều có đặc sản ★ và món liên kết ⌂ chuẩn học thuật ngay từ Wave 1.

---

## 2. Triết Lý Bếp Pháp, 2 Chuyên Mục Topbar & Giao Thoa Bếp Việt

- **Biểu đồ Radar 5 Nốt Hương Bếp Pháp (*Les Cinq Notes Françaises*):** Béo Mịn (*Onctuosité*) · Chua Thanh (*Acidité*) · Đậm Đà Fond (*Profondeur*) · Thảo Mộc (*Aromates*) · Thơm Bùi Maillard (*Torréfaction*).
- **Thang Sắc Vị Bàn Ăn Pháp (*Échelle Gastronomique*):** **Frais & Délicat** (`-1.0`) ↔ **Riche & Mijoté** (`+1.0`).
- **6 mục Topbar:**
  - VI: `Kệ Sách` · `5 Cụm · 13 Vùng` · `5 Xốt Mẹ & Kỹ Pháp` · `Patisserie & Phô Mai` · `Gia Vị` · `Cộng Đồng`
  - Français: `Bibliothèque` · `13 Régions` · `5 Sauces Mères` · `Pâtisserie & Fromages` · `Garde-Manger` · `Communauté`
  - EN: `Library` · `13 Regions` · `5 Mother Sauces` · `Patisserie & Cheese` · `Pantry` · `Community`
- **Cầu nối Bếp Pháp ↔ Bếp Việt:** Pot-au-Feu ↔ Phở bò, Bœuf Bourguignon ↔ Bò sốt vang, Baguette ↔ Bánh mì, Pâté de Campagne ↔ Patê gan, Crème Brûlée/Caramel ↔ Bánh flan, Escargots bơ tỏi ↔ Ốc nướng bơ tỏi.

---

## 3. Đội Ngũ 6 Cố Vấn Ẩm Thực Bản Địa (`data/mentors.json`)

1. `minh` — **Minh — Bạn Bếp Việt–Pháp** *(Người dẫn chuyện · Cầu nối Việt–Pháp)*
2. `chef_henri_paris` — **Bếp Trưởng Henri (Paris)** *(Paris & Loire · 5 Xốt Mẹ Escoffier, Bistro & Kỹ Pháp Fond)*
3. `madame_claire_normandie` — **Bà Claire (Normandie)** *(Bắc & Tây Bắc · Bơ lên men, Crème fraîche, Cidre & Galette)*
4. `monsieur_paul_lyon` — **Ông Paul (Lyon & Bourgogne)** *(Đông–Trung & Alps · Nồi gang Cocotte, Hầm Vang, Bouchon & Gratin)*
5. `tante_margaux_bordeaux` — **Cô Margaux (Bordeaux)** *(Tây Nam · Vịt Confit, Cassoulet, Xứ Basque & Canelé)*
6. `mamie_solange_provence` — **Bà Nội Solange (Marseille)** *(Nam Địa Trung Hải & Corse · Dầu olive, Herbes de Provence, Bouillabaisse & Bếp đảo Corse)*

---

## 4. Lộ Trình Trọn Bộ 14 Tập · 224 Công Thức (Waves 1–7)

Mỗi tập gồm **4 chương × 4 món = 16 công thức** (`25 spreads` / `50 trang A5 + 3 mm bleed`):

- **Wave 1 (`vol-01` & `vol-02` · 32 món — MVP Live):**
  - `vol-01` — *Tinh Hoa Bistro Paris, 5 Xốt Mẹ & Giao Thoa Việt–Pháp* (16 món)
  - `vol-02` — *Hành Trình 5 Cụm & 13 Vùng Pháp: Từ Biển Manche Đến Đảo Corse* (16 món, phủ đủ 13/13 Régions ★)
- **Wave 2 (`vol-03` & `vol-04` · 32 món):**
  - `vol-03` — *Cẩm Nang 5 Xốt Mẹ, Nước Hầm Fond & Kỹ Pháp Nền Bếp Pháp* (16 công thức nền & xốt con)
  - `vol-04` — *Boulangerie & Viennoiserie: Bánh Mì Men Tự Nhiên & Bánh Ngàn Lớp* (16 món)
- **Wave 3 (`vol-05` & `vol-06` · 32 món):**
  - `vol-05` — *Pâtisserie Kinh Điển & Tiệm Bánh Ngọt Paris* (16 món)
  - `vol-06` — *Bắc & Tây Bắc: Xứ Bơ, Rượu Táo & Biển Đại Tây Dương* (16 món)
- **Wave 4 (`vol-07` & `vol-08` · 32 món):**
  - `vol-07` — *Đông – Trung Pháp: Bouchon Lyon, Vang Bourgogne, Alsace & Núi Alps* (16 món)
  - `vol-08` — *Tây Nam Trù Phú: Vịt Périgord, Bordeaux, Toulouse & Xứ Basque* (16 món)
- **Wave 5 (`vol-09` & `vol-10` · 32 món):**
  - `vol-09` — *Nam Địa Trung Hải & Đảo Corse: Dầu Olive, Hải Sản & Thảo Mộc* (16 món)
  - `vol-10` — *Bistro, Brasserie, Charcuterie & Giao Thoa Bếp Việt – Pháp* (16 món)
- **Wave 6 (`vol-11` & `vol-12` · 32 món):**
  - `vol-11` — *Rau Củ Bốn Mùa, Súp Potage & Bếp Chay Thanh Nhã* (16 món)
  - `vol-12` — *Bàn Tiệc Lễ Hội Noël, Bản Đồ Phô Mai & Nghệ Thuật Rượu Vang* (16 món)
- **Wave 7 (`vol-13` & `vol-14` · 32 món):**
  - `vol-13` — *Hải Sản Bờ Biển Pháp: Hào, Vẹm, Tôm Hùm & Cá Hai Bờ Biển* (16 món)
  - `vol-14` — *Salon de Thé, Mứt Trái Cây, Đồ Muối Garde-Manger & Apéritif Pháp* (16 món)
