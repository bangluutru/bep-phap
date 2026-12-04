# CHANGELOG — Sổ Tay Ẩm Thực Pháp (`bep-phap`)

## [1.0.0] — 2026-12-04 — Full 14-Volume Encyclopedia Release (224 Recipes)

### Added
- **Complete 14-Volume · 56-Chapter · 224-Recipe Trilingual Corpus (`VI · Français · EN` + IPA & `vi_read`):**
  - **Wave 1 (`vol-01` & `vol-02`):** Paris Bistro, 5 Mother Sauces introduction, Franco-Vietnamese culinary bridges, and Grand Tour covering all 13/13 Régions + Corsica (32 recipes).
  - **Wave 2 (`vol-03` & `vol-04`):** Escoffier's 5 Mother Sauces, Stocks/Roux/Petites Sauces & Artisan Boulangerie/Viennoiserie (32 recipes).
  - **Wave 3 (`vol-05` & `vol-06`):** Classic Parisian Patisserie & North/Normandy/Brittany Butter-Cider Terroirs (32 recipes).
  - **Wave 4 (`vol-07` & `vol-08`):** East–Central Burgundy/Alsace/Lyon/Alps & Southwest Duck/Bordeaux/Basque Country (32 recipes).
  - **Wave 5 (`vol-09` & `vol-10`):** Sunlit Mediterranean Provence/Occitanie/Corsica & Brasserie/Charcuterie/Franco-Vietnamese Heritage (32 recipes).
  - **Wave 6 (`vol-11` & `vol-12`):** Four-Season Garden Vegetables/Potages & Festive Noël Banquets/8-Family French Cheese Board/Wine Pairing (32 recipes).
  - **Wave 7 (`vol-13` & `vol-14`):** Atlantic & Mediterranean Coastal Seafood & Parisian Salon de Thé/Confitures/Garde-Manger/Apéritif (32 recipes).
- **Seamless 13-Région (+ Corsica Inset) Interactive Vector Map:** `0.00px` shared-arc border gaps, `1×–6×` smooth zoom/pan, and responsive hover/focus tooltips.
- **2 Dedicated French Heritage Hubs:** *5 Xốt Mẹ & Kỹ Pháp Nền* and *Patisserie, Bánh Mì & Phô Mai*, plus 42-entry French Pantry & 0%-Alcohol Substitution Glossary.
- **100% Native Watercolor Illustration Suite:** 14 covers, 224 recipe heroes, 1,344 step illustrations, 5 landmarks, 6 mentors, pantry & OG graphics (`164/164` sliced packs passed `--strict` QA with 0 warnings).
- **84 Print-Ready PDFs:** 42 A5 Print PDFs (50 pages each) + 42 Spread PDFs (25 spreads each), all preflighted with 0 overflow/bleed errors.
- **Fortress Anti-Scrape Stack (`awf-shield`):** Cloudflare Pages Edge Shield (`_worker.js`, honeypots, AI bot blocklist, social preview allowlist), Worker API (`bep-phap-community-api`), D1 Community DB, Durable Object IP-ban sync, and Private R2 Vault (`1,065` encrypted/protected shards).

### Fixed (During Live Browser Visual QA)
- Enabled `fr` vault shard route (`(vi|fr|en)`) in `worker/community-api/src/index.ts`.
- Widened 5-note flavor radar `viewBox="0 0 228 128"` and replaced fixed-width SVG philosophy text with multi-line centered HTML `.yy-badge-html` to guarantee zero horizontal clipping across all 672 spreads.
- Implemented complete word-boundary-safe `localize_amount()` in both Python spread renderer and JS Mobile Reader (`0/1,344` unit leaks in FR & EN; authentic `c. à s.` / `c. à c.` in French).
- Removed Vietnamese mentor sublabels from French & English recipe spreads and widened map tooltips (`270px`, wrapped) so long region names (`Provence-Alpes-Côte d'Azur`) never clip.
