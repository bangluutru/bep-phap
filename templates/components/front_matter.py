"""
front_matter.py — Renders the Front-Matter & Chapter Opener Spreads (Pages 1–12+)
in single-language high-readability editions (lang in {"vi", "fr", "en"}) for Bếp Pháp.
"""

import html
from templates.components.balance_svg import svg_icon


def _esc(val: object) -> str:
    return html.escape(str(val or ""))


def _asset(prefix: str, rel: str, ext: str = ".png") -> str:
    clean = rel.lstrip("/")
    if ext != ".png" and clean.endswith(".png"):
        clean = clean[:-4] + ext
    return f"{prefix.rstrip('/')}/{clean}"


def render_cover_title_spread(
    config: dict,
    asset_uri_prefix: str,
    lang: str = "vi",
    asset_ext: str = ".png",
    shared_assets_uri: str | None = None,
) -> str:
    """Spread 1 (p.1–2): Front Cover (Left) + Minimalist Circle Title Page (Right)."""
    cov = config.get("cover") or {}
    cover_hero = _asset(asset_uri_prefix, cov.get("image", "cover/book_cover_hero.png"), asset_ext)
    minh_smile = _asset(shared_assets_uri or asset_uri_prefix, "shared/minh_smile.png", asset_ext)

    default_copy = {
        "vi": {
            "badge": "BẢN TIẾNG VIỆT · 5 CỤM & 13 VÙNG PHÁP",
            "title_top": "Bếp Pháp",
            "title_sub": "Terroir & Savoir-Faire",
            "subtitle": "Khám phá ẩm thực 5 cụm · 13 Vùng Pháp (Régions + Corse) qua 5 Xốt Mẹ, Patisserie & công thức chuẩn vị",
            "footer": "5 CỤM · 13 VÙNG PHÁP · CÔNG THỨC MINH HOẠ TAM NGỮ",
            "hello": "<b>Bon appétit !</b> Cùng Minh vào gian bếp Pháp nhé!",
            "colophon": "bếp pháp studio · ấn bản minh hoạ",
        },
        "fr": {
            "badge": "ÉDITION FRANÇAISE · 5 TERRITOIRES & 13 RÉGIONS",
            "title_top": "Bếp Pháp",
            "title_sub": "Carnet de Cuisine Française",
            "subtitle": "De Paris à la Corse : 5 Sauces Mères, plats mijotés en cocotte, boulangerie, pâtisserie et terroirs",
            "footer": "13 RÉGIONS · TERROIR & SAVOIR-FAIRE · CARNET ILLUSTRÉ",
            "hello": "<b>Bon appétit !</b> Cuisinons ensemble les grands classiques !",
            "colophon": "bếp pháp studio · édition illustrée",
        },
        "en": {
            "badge": "ENGLISH EDITION · 5 CLUSTERS & 13 REGIONS",
            "title_top": "Bếp Pháp",
            "title_sub": "Handbook of French Cooking",
            "subtitle": "Explore France's 13 Regions through Terroir, the 5 Mother Sauces, patisserie & timeless bistro classics",
            "footer": "5 CLUSTERS · 13 REGIONS · ILLUSTRATED RECIPES",
            "hello": "<b>Bon appétit!</b> Let's cook authentic French food at home!",
            "colophon": "bếp pháp studio · illustrated edition",
        },
    }
    copy = dict(default_copy[lang])
    if cov:
        for k in ("badge", "title_top", "title_sub", "subtitle", "footer", "hello", "colophon"):
            if isinstance(cov.get(k), dict) and lang in cov[k]:
                copy[k] = cov[k][lang]

    theme_cls = f' {cov["theme_class"]}' if cov.get("theme_class") else ""
    ring_stroke = cov.get("ring_color", "#7F2232")
    ring_dash = cov.get("ring_dash_color", "#C99936")
    ring_sub = cov.get("ring_sub", "Bếp Pháp · Carnet de Cuisine Française · Handbook of French Cuisine")

    return f'''
<div class="spread-canvas fm-cover-spread lang-{lang}">
  <div class="cover-panel{theme_cls}" data-box-name="cover-panel">
    <div class="cover-inner-frame"></div>
    <div class="cover-top-badge">{_esc(copy["badge"])}</div>
    <div class="cover-title-zone" data-dtp-frame="true" data-box-name="cover-titles">
      <h1 class="cover-vi">{_esc(copy["title_top"])}<span class="cover-vi-sub">{_esc(copy["title_sub"])}</span></h1>
      <div class="cover-desc">{_esc(copy["subtitle"])}</div>
    </div>
    <div class="cover-art-wrap">
      <div class="cover-aura"></div>
      <img src="{_esc(cover_hero)}" alt="Bếp Pháp Cover Feast">
    </div>
    <div class="cover-bottom-bar" data-dtp-frame="true" data-box-name="cover-footer">
      <span>{_esc(copy["footer"])}</span>
    </div>
  </div>

  <div class="title-page-panel{theme_cls}" data-box-name="title-page-panel">
    <div class="title-white-sheet">
      <div class="title-ring-svg-wrap">
        <svg viewBox="0 0 120 120" class="title-ring-svg" xmlns="http://www.w3.org/2000/svg">
          <circle cx="60" cy="60" r="53" fill="none" stroke="{_esc(ring_stroke)}" stroke-width="4.2"/>
          <circle cx="60" cy="60" r="47.5" fill="none" stroke="{_esc(ring_dash)}" stroke-width="0.7" stroke-dasharray="2,2"/>
        </svg>
        <div class="ring-text-inside" data-dtp-frame="true" data-box-name="title-ring-text">
          <div class="tp-vi">{_esc(copy["title_top"])}<span class="tp-vi-sub">{_esc(copy["title_sub"])}</span></div>
          <div class="tp-sub2">{_esc(ring_sub)}</div>
        </div>
      </div>

      <div class="tp-an-greeting">
        <img src="{_esc(minh_smile)}" alt="Minh">
        <div class="tp-speech">{copy["hello"]}</div>
      </div>

      <div class="tp-colophon">{_esc(copy["colophon"])}</div>
    </div>
  </div>

  <div class="folio folio-left">1</div>
  <div class="folio folio-right">2</div>
</div>
'''


def render_intro_spread(
    mentors: dict,
    asset_uri_prefix: str,
    lang: str = "vi",
    asset_ext: str = ".png",
    shared_assets_uri: str | None = None,
    config: dict | None = None,
) -> str:
    """Spread 2 (p.3–4): Story & Regional Mentors (Left) + 5 French Notes Wheel & Guide (Right)."""
    shared_uri = shared_assets_uri or asset_uri_prefix
    minh_smile = _asset(shared_uri, "shared/minh_smile.png", asset_ext)

    default_copy = {
        "vi": {
            "b_left": "TERROIR & SAVOIR-FAIRE · TRIẾT LÝ BẾP PHÁP",
            "b_right": "5 NỐT HƯƠNG PHÁP & CÁCH DÙNG SÁCH",
            "q": "“Nấu ăn kiểu Pháp là tôn trọng thổ nhưỡng, đúng lửa và kiên nhẫn với từng thìa xốt.”",
            "story": "Minh yêu Bếp Pháp vì sự kết hợp giữa <b>Terroir</b> (bơ Normandie, vang Bourgogne, mỡ vịt Périgord, dầu olive Provence) và <b>Savoir-Faire</b>: kỹ pháp hầm Cocotte, 5 Xốt Mẹ và nghệ thuật bánh nướng.",
            "mentors_head": "ĐỒNG HÀNH CÙNG CỐ VẤN BẾP PHÁP",
            "mentors": [
                ("Bếp Trưởng Henri · Paris & Loire", "Bậc thầy 5 Xốt Mẹ Escoffier, nước hầm Fond trong veo và chuẩn mực bistro Paris."),
                ("Ông Paul · Lyon & Bourgogne", "Chuyên gia nồi gang Cocotte hầm rượu vang, Bouchon Lyon, Quiche Lorraine & Gratin."),
                ("Bà Nội Solange · Marseille & Corse", "Giữ lửa miền nắng Địa Trung Hải: dầu olive, Herbes de Provence, Bouillabaisse & đảo Corse."),
            ],
            "w_title": "BIỂU ĐỒ 5 NỐT HƯƠNG & THANG FRAIS ↔ MIJOTÉ",
            "w_center": "5 Nốt Hương",
            "w_center2": "Cinq Notes",
            "w_axes": [
                ("BÉO MỊN", "Onctueux"), ("VANG/CHUA", "Acidité"), ("FOND ĐẬM", "Profond"),
                ("THẢO MỘC", "Aromates"), ("NƯỚNG BÙI", "Torréfié"),
            ],
            "w_rules_title": "3 Bí Quyết Bếp Pháp",
            "w_r1": ("Mise en Place", "Chuẩn bị sẵn Mirepoix, Bouquet Garni và định lượng trước khi bật bếp."),
            "w_r2": ("Maillard & Déglacer", "Áp chảo xém cạnh lấy cặn thơm đáy nồi rồi khử bằng vang hoặc nước hầm."),
            "w_r3": ("Monter au Beurre", "Tắt bếp rồi đánh từng viên bơ lạnh để xốt bóng mượt như nhung."),
            "h_title": "CÁCH ĐỌC MỖI TRANG CÔNG THỨC 2 MẶT",
            "h_tags": [
                ("1. Thanh Tiêu Đề", "Vùng Pháp, phiên âm IPA"),
                ("2. Ảnh Hoàn Thiện", "Nhìn ngay đĩa món chuẩn"),
                ("3. Radar & Frais–Mijoté", "5 nốt hương + thang Pháp"),
                ("4. 6 Bước Vẽ Tay", "Số thứ tự & mẹo nhiệt độ"),
                ("5. Định Lượng & Thay Thế", "Gợi ý mua/thay tại VN"),
                ("6. Góc Cố Vấn & Thưởng Thức", "Ghép vang & cách dọn bàn"),
            ],
        },
        "fr": {
            "b_left": "TERROIR & SAVOIR-FAIRE · PHILOSOPHIE",
            "b_right": "LES CINQ NOTES & MODE D'EMPLOI",
            "q": "« Respecter le produit de terroir, maîtriser le feu et soigner chaque sauce. »",
            "story": "La cuisine française unit le <b>Terroir</b> (beurre de Normandie, vins de Bourgogne, canard du Sud-Ouest, huile d'olive du Midi) au <b>Savoir-Faire</b> : fonds, 5 Sauces Mères et pâtisserie.",
            "mentors_head": "NOS MAÎTRES DE TERROIR",
            "mentors": [
                ("Chef Henri · Paris & Loire", "Gardien des 5 Sauces Mères d'Escoffier, des fonds limpides et du bistro parisien."),
                ("Monsieur Paul · Lyon & Bourgogne", "Maître de la cocotte mijotée au vin, des bouchons lyonnais et des gratins alpins."),
                ("Mamie Solange · Provence & Corse", "Cuisine du soleil : huile d'olive, herbes de Provence, bouillabaisse et Corse."),
            ],
            "w_title": "ROUE DES 5 NOTES & ÉCHELLE FRAIS ↔ MIJOTÉ",
            "w_center": "5 Notes",
            "w_center2": "Équilibre",
            "w_axes": [
                ("ONCTUEUX", "Beurre"), ("ACIDITÉ", "Vin"), ("FOND", "Umami"),
                ("AROMATES", "Herbes"), ("TORRÉFIÉ", "Doré"),
            ],
            "w_rules_title": "3 Piliers au Fourneau",
            "w_r1": ("Mise en Place", "Taillez la mirepoix et liez le bouquet garni avant d'allumer le feu."),
            "w_r2": ("Saisir & Déglacer", "Colorez bien les sucs puis déglacez au vin sec, cidre ou fond chaud."),
            "w_r3": ("Monter au Beurre", "Incorporez le beurre froid hors du feu pour une sauce nappante."),
            "h_title": "LIRE CHAQUE DOUBLE PAGE RECETTE",
            "h_tags": [
                ("1. En-Tête Région", "Terroir, saison & IPA"),
                ("2. Plat Fini", "Aquarelle de référence"),
                ("3. Radar & Échelle", "5 Notes + Frais ↔ Mijoté"),
                ("4. 6 Étapes Dessinées", "Gestes & températures"),
                ("5. Doses & Équivalences", "Astuces au Vietnam"),
                ("6. Conseil & Service", "Accord mets & table"),
            ],
        },
        "en": {
            "b_left": "TERROIR & SAVOIR-FAIRE · FRENCH CRAFT",
            "b_right": "FIVE FRENCH NOTES & HOW TO USE THIS BOOK",
            "q": "“French cooking marries true terroir with calm technique, heat control, and sauce craft.”",
            "story": "<b>Terroir</b> (Normandy butter, Burgundy wine, Périgord duck fat, Provence olive oil) meets <b>Savoir-Faire</b>: crystal stocks, the 5 Mother Sauces, cast-iron braises, and crisp patisserie.",
            "mentors_head": "MEET OUR REGIONAL FRENCH MENTORS",
            "mentors": [
                ("Chef Henri · Paris & Loire", "Master of Escoffier's 5 Mother Sauces, clear stocks, and timeless Parisian bistro fare."),
                ("Monsieur Paul · Lyon & Burgundy", "Keeper of cast-iron wine braises, Lyonnais bouchons, Quiche Lorraine & Alpine gratins."),
                ("Grandma Solange · Provence & Corsica", "Guardian of olive oil, Herbes de Provence, saffron bouillabaisse, and island stews."),
            ],
            "w_title": "FIVE FRENCH NOTES & FRAIS ↔ RICHE SCALE",
            "w_center": "5 Notes",
            "w_center2": "Balance",
            "w_axes": [
                ("CREAMY", "Butter"), ("ACIDITY", "Wine"), ("FOND", "Depth"),
                ("HERBAL", "Bouquet"), ("TOASTY", "Maillard"),
            ],
            "w_rules_title": "3 French Kitchen Keys",
            "w_r1": ("Mise en Place", "Chop mirepoix, tie the bouquet garni, and measure everything before lighting heat."),
            "w_r2": ("Sear & Deglaze", "Build deep golden pan fond, then lift every drop with dry wine or stock."),
            "w_r3": ("Monter au Beurre", "Swirl cold butter off the flame to finish sauces with restaurant gloss."),
            "h_title": "ANATOMY OF EACH TWO-PAGE RECIPE SPREAD",
            "h_tags": [
                ("1. Region Strip", "Terroir, season & IPA"),
                ("2. Watercolor Hero", "Plating cue at a glance"),
                ("3. Radar & Scale", "5 notes + Frais ↔ Riche"),
                ("4. 6 Step Tiles", "Visual sequence & temps"),
                ("5. Pantry & Swaps", "Practical swaps in Vietnam"),
                ("6. Mentor Tip & Table", "Pairing & serving customs"),
            ],
        },
    }
    c = dict(default_copy[lang])
    intro_ov = (config or {}).get("intro_override") or {}
    if lang in intro_ov and isinstance(intro_ov[lang], dict):
        for k, v in intro_ov[lang].items():
            c[k] = v

    default_ids = ["chef_henri_paris", "monsieur_paul_lyon", "mamie_solange_provence"]
    mentor_ids = intro_ov.get("mentor_ids", default_ids)
    mentor_cols = intro_ov.get("mentor_colors", ["#233D5E", "#7F2232", "#4A6B54"])
    mentor_imgs = [
        _asset(shared_uri, mentors.get(mid, {}).get("avatar", "assets/shared/minh_smile.png").replace("assets/", ""), asset_ext)
        for mid in mentor_ids
    ]

    banner_left_col = intro_ov.get("banner_left_color", "#7F2232")
    banner_right_col = intro_ov.get("banner_right_color", "#233D5E")

    m_html = []
    for idx, (m_title, m_desc) in enumerate(c["mentors"]):
        col = mentor_cols[idx % len(mentor_cols)]
        img = mentor_imgs[idx % len(mentor_imgs)]
        m_html.append(
            f'<div class="intro-mentor-card" style="--mc:{col};">'
            f'  <img src="{_esc(img)}" alt="{_esc(m_title)}">'
            f'  <div class="imc-body">'
            f'    <div class="imc-name">{_esc(m_title)}</div>'
            f'    <div class="imc-desc">{_esc(m_desc)}</div>'
            f'  </div>'
            f'</div>'
        )

    ax = c["w_axes"]
    wheel_svg = f'''
    <svg viewBox="0 0 116 116" class="harmony-wheel-svg" xmlns="http://www.w3.org/2000/svg">
      <circle cx="58" cy="58" r="50" fill="#FAF4EA" stroke="#DCD0BC" stroke-width="0.9"/>
      <circle cx="58" cy="58" r="17" fill="#FFFFFF" stroke="#C99936" stroke-width="1.1"/>
      <text x="58" y="56.2" text-anchor="middle" font-size="7.0" font-weight="700" fill="#1F1B1A">{_esc(c["w_center"])}</text>
      <text x="58" y="64.5" text-anchor="middle" font-size="5.8" font-weight="600" fill="#3B312E">{_esc(c["w_center2"])}</text>
      <g text-anchor="middle">
        <circle cx="58" cy="20" r="14.8" fill="#FBF5E4" stroke="#C99936" stroke-width="1.1"/>
        <text x="58" y="19.2" font-size="6.8" font-weight="700" fill="#1F1B1A">{_esc(ax[0][0])}</text>
        <text x="58" y="26.2" font-size="5.4" font-weight="600" fill="#3B312E">{_esc(ax[0][1])}</text>

        <circle cx="94" cy="46" r="14.8" fill="#E9EFF5" stroke="#233D5E" stroke-width="1.1"/>
        <text x="94" y="45.2" font-size="6.6" font-weight="700" fill="#1F1B1A">{_esc(ax[1][0])}</text>
        <text x="94" y="52.2" font-size="5.4" font-weight="600" fill="#3B312E">{_esc(ax[1][1])}</text>

        <circle cx="80" cy="88" r="14.8" fill="#F9ECED" stroke="#7F2232" stroke-width="1.1"/>
        <text x="80" y="87.2" font-size="6.8" font-weight="700" fill="#1F1B1A">{_esc(ax[2][0])}</text>
        <text x="80" y="94.2" font-size="5.4" font-weight="600" fill="#3B312E">{_esc(ax[2][1])}</text>

        <circle cx="36" cy="88" r="14.8" fill="#EDF3EE" stroke="#4A6B54" stroke-width="1.1"/>
        <text x="36" y="87.2" font-size="6.8" font-weight="700" fill="#1F1B1A">{_esc(ax[3][0])}</text>
        <text x="36" y="94.2" font-size="5.4" font-weight="600" fill="#3B312E">{_esc(ax[3][1])}</text>

        <circle cx="22" cy="46" r="14.8" fill="#F3EFF6" stroke="#64587A" stroke-width="1.1"/>
        <text x="22" y="45.2" font-size="6.5" font-weight="700" fill="#1F1B1A">{_esc(ax[4][0])}</text>
        <text x="22" y="52.2" font-size="5.4" font-weight="600" fill="#3B312E">{_esc(ax[4][1])}</text>
      </g>
    </svg>
    '''

    tags_html = []
    for idx, (ht_t, ht_s) in enumerate(c["h_tags"], 1):
        tags_html.append(f'<div class="hd-tag hd-t{idx}">{_esc(ht_t)}<span>{_esc(ht_s)}</span></div>')

    return f'''
<div class="spread-canvas lang-{lang}">
  <div class="inner-paper"></div>

  <div class="fm-left-col" data-dtp-frame="true" data-box-name="intro-left">
    <div class="fm-banner" style="background:{_esc(banner_left_col)};">
      <span>{_esc(c["b_left"])}</span>
    </div>

    <div class="intro-story-box">
      <img class="intro-an-pic" src="{_esc(minh_smile)}" alt="Minh">
      <div class="intro-story-txt">
        <h2>{_esc(c["q"])}</h2>
        <div class="ist-body">{c["story"]}</div>
      </div>
    </div>

    <div class="fm-subhead">
      {svg_icon("users", "#7F2232", "3mm")}
      <span>{_esc(c["mentors_head"])}</span>
    </div>

    <div class="intro-mentors-list">
      {"".join(m_html)}
    </div>
  </div>

  <div class="fm-right-col" data-dtp-frame="true" data-box-name="intro-right">
    <div class="fm-banner" style="background:{_esc(banner_right_col)};">
      <span>{_esc(c["b_right"])}</span>
    </div>

    <div class="intro-wheel-box">
      <div class="iwb-title">{_esc(c["w_title"])}</div>
      <div class="intro-wheel-grid">
        {wheel_svg}
        <div class="hw-rules-col">
          <div class="hw-rules-head">{_esc(c["w_rules_title"])}</div>
          <div class="hw-rule hw-r1"><b>{_esc(c["w_r1"][0])}</b><span>{_esc(c["w_r1"][1])}</span></div>
          <div class="hw-rule hw-r2"><b>{_esc(c["w_r2"][0])}</b><span>{_esc(c["w_r2"][1])}</span></div>
          <div class="hw-rule hw-r3"><b>{_esc(c["w_r3"][0])}</b><span>{_esc(c["w_r3"][1])}</span></div>
        </div>
      </div>
    </div>

    <div class="howto-box">
      <div class="iwb-title">{_esc(c["h_title"])}</div>
      <div class="howto-diagram">
        <div class="hd-mini-spread">
          {"".join(tags_html)}
        </div>
      </div>
    </div>
  </div>

  <div class="folio folio-left">3</div>
  <div class="folio folio-right">4</div>
</div>
'''


def render_toc_spread(
    chapters: dict,
    catalog: dict,
    asset_uri_prefix: str,
    lang: str = "vi",
    asset_ext: str = ".png",
    pagination: dict | None = None,
    shared_assets_uri: str | None = None,
    config: dict | None = None,
) -> str:
    """Spread 3 (p.5–6): Illustrated Table of Contents + French Pantry Vignettes."""
    shared_uri = shared_assets_uri or asset_uri_prefix
    recipes_by_ch: dict[str, list[dict]] = {}
    for rec in catalog["recipes"]:
        recipes_by_ch.setdefault(rec["chapter"], []).append(rec)

    actual_pages = (pagination or {}).get("actual_pages", {})
    planned_pages = (pagination or {}).get("planned_pages", {})
    ready_ids = (pagination or {}).get("ready_ids")
    if ready_ids is None:
        ready_ids = {r["id"] for r in catalog["recipes"] if r.get("status") in ("ready", "pilot_ready")}
    total_count = len(catalog["recipes"])
    all_ready = len(ready_ids) == total_count

    copy_map = {
        "vi": {
            "title": "MỤC LỤC MINH HỌA · BẾP PHÁP",
            "front": "Trang 1–2 Bìa · 3–4 Terroir & Savoir-Faire · 7–8 Lịch Mùa Vụ · 9–10 5 Cụm & 13 Vùng Pháp",
            "royal_tag": "KINH ĐIỂN",
            "mid_h": "Cốt Lõi Tủ Bếp Pháp",
            "mid_p": "Bơ lên men, Bouquet Garni, mù tạt Dijon, vang nấu ăn & nước hầm Fond.",
            "kn_head": "GHI CHÚ NHANH TRONG GIAN BẾP PHÁP",
            "kn_1": "<b>Tỷ lệ Roux & Mirepoix:</b> Roux 1 bơ : 1 bột mì (30g/500ml); Mirepoix 2 hành tây : 1 cà rốt : 1 cần tây.",
            "kn_2": "<b>Vang không cồn tại VN:</b> Nước ép nho đỏ/táo không đường + 1–2 tsp giấm + nước hầm đậm vị.",
            "ch_titles": {},
        },
        "fr": {
            "title": "SOMMAIRE ILLUSTRÉ · BẾP PHÁP",
            "front": "P. 1–2 Couverture · 3–4 Terroir & Savoir-Faire · 7–8 Saisons · 9–10 5 Territoires & 13 Régions",
            "royal_tag": "CLASSIQUE",
            "mid_h": "Le Garde-Manger Français",
            "mid_p": "Beurre de baratte, bouquet garni, moutarde de Dijon, vins secs & fonds.",
            "kn_head": "REPÈRES RAPIDES AU FOURNEAU",
            "kn_1": "<b>Roux & Mirepoix :</b> Roux tant pour tant (30 g/500 ml) ; Mirepoix 2 oignons : 1 carotte : 1 céleri.",
            "kn_2": "<b>Sans alcool :</b> Jus de raisin ou pomme pur + 1 à 2 c. à c. de vinaigre + fond réduit.",
            "ch_titles": {},
        },
        "en": {
            "title": "ILLUSTRATED CONTENTS · BẾP PHÁP",
            "front": "p.1–2 Cover · p.3–4 Terroir & Craft · p.7–8 Seasonal Calendar · p.9–10 5 Clusters & 13 Regions",
            "royal_tag": "CLASSIC",
            "mid_h": "French Garde-Manger Core",
            "mid_p": "Cultured butter, Bouquet Garni, Dijon mustard, dry wine & classic stocks.",
            "kn_head": "QUICK FRENCH KITCHEN RATIOS",
            "kn_1": "<b>Roux & Mirepoix:</b> Equal-weight roux (30g per 500ml); Mirepoix 2 onion : 1 carrot : 1 celery.",
            "kn_2": "<b>Zero-Alcohol Wine Swap:</b> Pure unsweetened grape/apple juice + 1–2 tsp vinegar + rich stock.",
            "ch_titles": {},
        },
    }
    c = dict(copy_map[lang])
    toc_ov = ((config or {}).get("toc_override") or {}).get(lang, {})
    for k, v in toc_ov.items():
        c[k] = v

    ch_order = (config or {}).get("chapters_order") or list(chapters.keys())
    split_idx = (len(ch_order) + 1) // 2
    left_chs = ch_order[:split_idx]
    right_chs = ch_order[split_idx:]

    def render_ch_block(ch_id: str) -> str:
        ch = chapters[ch_id]
        col = ch["color"]
        ch_title = (ch.get("toc_title") or {}).get(lang) or c["ch_titles"].get(ch_id) or ch["title"][lang]
        rows = []
        for r in recipes_by_ch.get(ch_id, []):
            rid = r["id"]
            is_ready = rid in ready_ids
            pgs = actual_pages.get(rid) or planned_pages.get(rid) or r.get("planned_pages", [1])
            ready_cls = " toc-ready" if is_ready else ""
            jump_attr = f' data-jump-recipe="{_esc(rid)}"' if is_ready else ""
            star = '<span class="toc-star"><svg viewBox="0 0 16 16" width="8" height="8" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5l3.2 3.2L13 4.8"/></svg></span>' if (is_ready and not all_ready) else ""
            royal = f'<span class="toc-royal">{_esc(c["royal_tag"])}</span>' if r.get("heritage_tier") == "classic" else ""
            rows.append(
                f'<div class="toc-row{ready_cls}"{jump_attr}>'
                f'  <span class="toc-dot" style="background:{col};"></span>'
                f'  <span class="toc-title-txt">{_esc(r["title"].get(lang, r["title"]["vi"]))} {royal}{star}</span>'
                f'  <span class="toc-season">{_esc(r["season"].get(lang, r["season"]["vi"]))}</span>'
                f'  <span class="toc-pg">p.{pgs[0]}</span>'
                f'</div>'
            )
        return (
            f'<div class="toc-chapter-block">'
            f'  <div class="toc-ch-pill" style="background:{col};">{_esc(ch_title)}</div>'
            f'  <div class="toc-rows">{"".join(rows)}</div>'
            f'</div>'
        )

    p_butter = _asset(shared_uri, "shared/pantry_butter_dairy.png", asset_ext)
    p_herbs = _asset(shared_uri, "shared/pantry_herbs_bouquet.png", asset_ext)
    p_wine = _asset(shared_uri, "shared/pantry_wines_vinegars.png", asset_ext)
    herb_acc = _asset(shared_uri, "shared/bouquet_garni_accent.png", asset_ext)
    minh_wow = _asset(shared_uri, "shared/minh_wow.png", asset_ext)

    left_blocks = "".join(render_ch_block(cid) for cid in left_chs if cid in chapters)
    right_blocks = "".join(render_ch_block(cid) for cid in right_chs if cid in chapters)
    toc_density_cls = " toc-16" if total_count <= 16 else ""

    return f'''
<div class="spread-canvas toc-ground{toc_density_cls} lang-{lang}">
  <div class="toc-card toc-card-left" data-dtp-frame="true" data-box-name="toc-left">
    <div class="toc-main-head">
      <span class="toc-kicker">{_esc(c["title"])}</span>
      <div class="toc-front-mini">{c["front"]}</div>
    </div>
    {left_blocks}
  </div>

  <div class="toc-card toc-card-right" data-dtp-frame="true" data-box-name="toc-right">
    {right_blocks}

    <div class="toc-mid-vignettes">
      <img src="{_esc(p_butter)}" alt="French Butter and Cheese">
      <img src="{_esc(p_herbs)}" alt="Bouquet Garni Herbs">
      <img src="{_esc(p_wine)}" alt="French Cooking Wine">
      <div class="tmv-note">
        <b>{_esc(c["mid_h"])}</b>
        <span>{_esc(c["mid_p"])}</span>
      </div>
    </div>

    <div class="toc-kitchen-notes">
      <div class="tkn-head">
        {svg_icon("scale", "#7F2232", "2.9mm")}
        <span>{_esc(c["kn_head"])}</span>
      </div>
      <div class="tkn-grid">
        <div>{c["kn_1"]}</div>
        <div>{c["kn_2"]}</div>
      </div>
    </div>
  </div>

  <img class="toc-sticker ts-herb" src="{_esc(herb_acc)}" alt="Bouquet Garni">
  <img class="toc-sticker ts-an" src="{_esc(minh_wow)}" alt="Minh">

  <div class="folio folio-left">5</div>
  <div class="folio folio-right">6</div>
</div>
'''


def render_calendar_spread(
    catalog: dict,
    asset_uri_prefix: str,
    lang: str = "vi",
    asset_ext: str = ".png",
    pagination: dict | None = None,
    shared_assets_uri: str | None = None,
    config: dict | None = None,
) -> str:
    """Spread 4 (p.7–8): 2-Page Panoramic 12-Month French Terroir Seasonal Calendar."""
    shared_uri = shared_assets_uri or asset_uri_prefix
    s_spring = _asset(shared_uri, "shared/season_spring.png", asset_ext)
    s_summer = _asset(shared_uri, "shared/season_summer.png", asset_ext)
    s_autumn = _asset(shared_uri, "shared/season_autumn.png", asset_ext)
    s_winter = _asset(shared_uri, "shared/season_winter.png", asset_ext)

    actual_pages = (pagination or {}).get("actual_pages", {})
    planned_pages = (pagination or {}).get("planned_pages", {})
    ready_ids = (pagination or {}).get("ready_ids")
    if ready_ids is None:
        ready_ids = {r["id"] for r in catalog["recipes"] if r.get("status") in ("ready", "pilot_ready")}

    c = {
        "vi": {
            "hl": "LỊCH MÙA VỤ TERROIR 5 CỤM PHÁP", "sl": "Tháng 1–6 · Xuân Thanh Mát & Nắng Sớm",
            "hr": "NHỊP MÙA HÈ – THU – ĐÔNG PHÁP", "sr": "Tháng 7–12 · Thảo Mộc Provence, Nấm & Hầm Vang",
            "s1": "XUÂN (T1–T3)", "s2": "HẠ (T4–T6)", "s3": "THU (T7–T9)", "s4": "ĐÔNG (T10–T12)",
            "dish_col": "Món đặc trưng",
            "reg": {
                "paris-loire": "Paris", "nord-ouest": "Tây Bắc", "est-centre": "Đông–Trung",
                "sud-ouest": "Tây Nam", "mediterranee": "Nam Pháp", "all": "Toàn Pháp",
            },
            "prod": [
                ("Mùa Xuân · Printemps", "Măng tây trắng, Đậu Hà Lan, Phô mai dê & Dâu Gariguette"),
                ("Mùa Hè · Été", "Cà tím, Bí ngòi, Cà chua Provence, Húng quế & Quả mơ"),
                ("Mùa Thu · Automne", "Nấm Cèpes, Táo Normandie, Nho thu hoạch & Vịt Tây Nam"),
                ("Mùa Đông · Hiver", "Tỏi tây, Nấm cục Truffe, Sò điệp, Phô mai Alps & Hầm vang"),
            ],
        },
        "fr": {
            "hl": "CALENDRIER DES SAISONS & TERROIRS", "sl": "Janvier–Juin · Printemps & Premiers Soleils",
            "hr": "ÉTÉ, VENDANGES & COCOTTES D'HIVER", "sr": "Juillet–Décembre · Provence, Pommes & Mijotés",
            "s1": "PRINTEMPS (1–3)", "s2": "ÉTÉ (4–6)", "s3": "AUTOMNE (7–9)", "s4": "HIVER (10–12)",
            "dish_col": "Plat emblématique",
            "reg": {
                "paris-loire": "Paris", "nord-ouest": "Ouest", "est-centre": "Est",
                "sud-ouest": "Sud-Ouest", "mediterranee": "Midi", "all": "France",
            },
            "prod": [
                ("Printemps", "Asperges blanches, Petits pois, Chèvres frais & Fraises"),
                ("Été", "Aubergines, Courgettes, Tomates du Midi & Herbes fraîches"),
                ("Automne", "Cèpes, Pommes à cidre, Vendanges & Canard du Sud-Ouest"),
                ("Hiver", "Poireaux, Truffe noire, Saint-Jacques & Fromages d'alpage"),
            ],
        },
        "en": {
            "hl": "FRENCH SEASONAL TERROIR CALENDAR", "sl": "Months 1–6 · Crisp Spring & Early Sun",
            "hr": "SUMMER HARVEST & WINTER COCOTTE", "sr": "Months 7–12 · Provence Herbs, Apples & Braises",
            "s1": "SPRING (JAN–MAR)", "s2": "SUMMER (APR–JUN)", "s3": "AUTUMN (JUL–SEP)", "s4": "WINTER (OCT–DEC)",
            "dish_col": "Featured Dish",
            "reg": {
                "paris-loire": "Paris", "nord-ouest": "Northwest", "est-centre": "East",
                "sud-ouest": "Southwest", "mediterranee": "South", "all": "France",
            },
            "prod": [
                ("Spring · Printemps", "White Asparagus, Sweet Peas, Fresh Chèvre & Berries"),
                ("Summer · Été", "Eggplant, Zucchini, Sunlit Tomatoes & Provence Herbs"),
                ("Autumn · Automne", "Porcini Cèpes, Normandy Apples, Wine Harvest & Duck"),
                ("Winter · Hiver", "Sweet Leeks, Black Truffle, Scallops & Alpine Cheeses"),
            ],
        },
    }[lang]

    cal_ov = ((config or {}).get("calendar_override") or {}).get(lang, {})
    for k, v in cal_ov.items():
        c[k] = v

    region_colors = {
        "paris-loire": "#233D5E",
        "nord-ouest": "#3B6282",
        "est-centre": "#7F2232",
        "sud-ouest": "#9C4A2D",
        "mediterranee": "#4A6B54",
        "all": "#7F2232",
    }

    cal_rows = (config or {}).get("calendar_rows")
    if cal_rows:
        left_items = cal_rows["left"]
        right_items = cal_rows["right"]
    else:
        half = (len(catalog["recipes"]) + 1) // 2
        left_items = [(r["id"], r.get("months", list(range(1, 7)))) for r in catalog["recipes"][:half]]
        right_items = [(r["id"], r.get("months", list(range(7, 13)))) for r in catalog["recipes"][half:]]

    rec_map = {r["id"]: r for r in catalog["recipes"]}

    def render_half_rows(items: list[tuple[str, list[int]]], start_m: int) -> str:
        out = []
        for rid, months in items:
            if rid not in rec_map:
                continue
            r = rec_map[rid]
            reg_key = r.get("region_code") or r.get("region") or "paris-loire"
            col = region_colors.get(reg_key, "#7F2232")
            rtag = c["reg"].get(reg_key, reg_key)
            pgs = actual_pages.get(rid) or planned_pages.get(rid) or r.get("planned_pages", [1])
            pg = f"p.{pgs[0]}"
            is_ready = rid in ready_ids
            jump_attr = f' data-jump-recipe="{_esc(rid)}"' if is_ready else ""
            cells = []
            for m in range(start_m, start_m + 6):
                active = m in months
                cls = "cal-cell active" if active else "cal-cell"
                style = f'background:{col};' if active else ""
                cells.append(f'<div class="{cls}" style="{style}"></div>')
            pg_badge = f'<span class="cal-pg cal-pg-pilot">{pg}</span>' if is_ready else f'<span class="cal-pg">{pg}</span>'
            out.append(
                f'<div class="cal-row"{jump_attr}>'
                f'  <div class="cal-dish">'
                f'    <span class="cal-rtag" style="color:{col};">{_esc(rtag)}</span>'
                f'    <span class="cal-name">{_esc(r["title"].get(lang, r["title"]["vi"]))}</span>'
                f'    {pg_badge}'
                f'  </div>'
                f'  <div class="cal-grid6">{"".join(cells)}</div>'
                f'</div>'
            )
        return "".join(out)

    m_lbls_l = ["T1", "T2", "T3", "T4", "T5", "T6"] if lang == "vi" else (["Jan", "Fév", "Mar", "Avr", "Mai", "Jui"] if lang == "fr" else ["Jan", "Feb", "Mar", "Apr", "May", "Jun"])
    m_lbls_r = ["T7", "T8", "T9", "T10", "T11", "T12"] if lang == "vi" else (["Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"] if lang == "fr" else ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])

    return f'''
<div class="spread-canvas lang-{lang}">
  <div class="inner-paper"></div>

  <div class="cal-half cal-left" data-dtp-frame="true" data-box-name="cal-left">
    <div class="cal-header">
      <h1>{_esc(c["hl"])}</h1>
      <div class="cal-sub">{_esc(c["sl"])}</div>
    </div>
    <div class="cal-season-bands">
      <div class="csb csb-spring">{_esc(c["s1"])}</div>
      <div class="csb csb-summer">{_esc(c["s2"])}</div>
    </div>
    <div class="cal-month-head">
      <div class="cmh-label">{_esc(c["dish_col"])}</div>
      <div class="cmh-cols">{"".join(f"<span>{m}</span>" for m in m_lbls_l)}</div>
    </div>
    <div class="cal-body">{render_half_rows(left_items, 1)}</div>

    <div class="cal-produce-strip">
      <div class="cps-item">
        <img src="{_esc(s_spring)}" alt="Spring">
        <div><b>{_esc(c["prod"][0][0])}</b><span>{_esc(c["prod"][0][1])}</span></div>
      </div>
      <div class="cps-item">
        <img src="{_esc(s_summer)}" alt="Summer">
        <div><b>{_esc(c["prod"][1][0])}</b><span>{_esc(c["prod"][1][1])}</span></div>
      </div>
    </div>
  </div>

  <div class="cal-half cal-right" data-dtp-frame="true" data-box-name="cal-right">
    <div class="cal-header cal-header-r">
      <h1>{_esc(c["hr"])}</h1>
      <div class="cal-sub">{_esc(c["sr"])}</div>
    </div>
    <div class="cal-season-bands">
      <div class="csb csb-autumn">{_esc(c["s3"])}</div>
      <div class="csb csb-winter">{_esc(c["s4"])}</div>
    </div>
    <div class="cal-month-head">
      <div class="cmh-label">{_esc(c["dish_col"])}</div>
      <div class="cmh-cols">{"".join(f"<span>{m}</span>" for m in m_lbls_r)}</div>
    </div>
    <div class="cal-body">{render_half_rows(right_items, 7)}</div>

    <div class="cal-produce-strip">
      <div class="cps-item">
        <img src="{_esc(s_autumn)}" alt="Autumn">
        <div><b>{_esc(c["prod"][2][0])}</b><span>{_esc(c["prod"][2][1])}</span></div>
      </div>
      <div class="cps-item">
        <img src="{_esc(s_winter)}" alt="Winter">
        <div><b>{_esc(c["prod"][3][0])}</b><span>{_esc(c["prod"][3][1])}</span></div>
      </div>
    </div>
  </div>

  <div class="folio folio-left">7</div>
  <div class="folio folio-right">8</div>
</div>
'''


def render_pantry_herbs_spread(asset_uri_prefix: str, lang: str = "vi", asset_ext: str = ".png") -> str:
    """Fallback Spread 5 (p.9–10) when atlas_spread is omitted."""
    banners = {
        "vi": ("TỦ GIA VỊ & BƠ KEM BẾP PHÁP", "THẢO MỘC, VANG NẤU ĂN & NỀN TẢNG FOND"),
        "fr": ("GARDE-MANGER & BEURRES FRANÇAIS", "HERBES, VINS DE CUISINE & FONDS"),
        "en": ("ESSENTIAL FRENCH GARDE-MANGER", "HERBS, COOKING WINES & CLASSIC STOCKS"),
    }[lang]

    pantry_data = [
        ("shared/pantry_butter_dairy.png", {
            "vi": ("Bơ Lên Men, Crème Fraîche & Phô Mai", "Nền béo mượt của Normandie, Paris và Alps."),
            "fr": ("Beurre, Crème Fraîche & Fromages", "Onctuosité de Normandie, de Paris et des Alpes."),
            "en": ("Cultured Butter, Cream & Cheeses", "Velvety backbone from Normandy to the Alps."),
        }),
        ("shared/pantry_herbs_bouquet.png", {
            "vi": ("Bouquet Garni & Herbes de Provence", "Húng tây, nguyệt quế, ngải giấm & nghệ tây."),
            "fr": ("Bouquet Garni & Herbes de Provence", "Thym, laurier, estragon, persil et safran."),
            "en": ("Bouquet Garni & Provence Herbs", "Thyme, bay leaf, tarragon, parsley & saffron."),
        }),
        ("shared/pantry_aromatics_spices.png", {
            "vi": ("Hành Échalote, Tỏi Tây & Nhục Đậu Khấu", "Nền hương Mirepoix, tiêu & vani Bourbon."),
            "fr": ("Échalote, Poireau & Noix de Muscade", "Mirepoix, piment d'Espelette et vanille."),
            "en": ("Shallots, Leeks & Fresh Nutmeg", "Sweet Mirepoix, Espelette spice & vanilla."),
        }),
        ("shared/pantry_wines_vinegars.png", {
            "vi": ("Vang Đỏ/Trắng, Cidre & Giấm Pháp", "Khử chảo Déglacer kèm cách thay không cồn."),
            "fr": ("Vins Secs, Cidre Brut & Vinaigres", "Déglaçage, réductions et équivalences sans alcool."),
            "en": ("Dry Wines, Cidre & Wine Vinegars", "Pan deglazing plus zero-alcohol swaps."),
        }),
        ("shared/pantry_condiments_fats.png", {
            "vi": ("Mù Tạt Dijon, Hoa Muối & Mỡ Vịt", "Nhũ hóa Vinaigrette, Confit & ô-liu Nice."),
            "fr": ("Moutarde de Dijon, Fleur de Sel & Graisses", "Vinaigrette, confit de canard & huile d'olive."),
            "en": ("Dijon Mustard, Sea Salt & Duck Fat", "Emulsifiers, Périgord confit & olive oil."),
        }),
        ("shared/pantry_flours_patisserie.png", {
            "vi": ("Bột T45–T65, Sô-cô-la & Fond – Roux", "Quy đổi bột VN, ca cao 70% và 5 Xốt Mẹ."),
            "fr": ("Farines T45–T65, Chocolat & Fonds", "Boulangerie, pâtisserie et bases d'Escoffier."),
            "en": ("T45–T65 Flours, Chocolate & Stocks", "Bakery flours, 70% cacao, roux & fonds."),
        }),
    ]
    pantry_cards = []
    for rel, txt_map in pantry_data:
        src = _asset(asset_uri_prefix, rel, asset_ext)
        t, d = txt_map[lang]
        pantry_cards.append(
            f'<div class="pantry-card">'
            f'  <img src="{_esc(src)}" alt="{_esc(t)}">'
            f'  <div><b>{_esc(t)}</b><span>{_esc(d)}</span></div>'
            f'</div>'
        )

    return f'''
<div class="spread-canvas lang-{lang}">
  <div class="inner-paper"></div>
  <div class="fm-left-col" data-dtp-frame="true" data-box-name="pantry-left">
    <div class="fm-banner" style="background:#233D5E;"><span>{_esc(banners[0])}</span></div>
    <div class="pantry-grid">{"".join(pantry_cards[:3])}</div>
  </div>
  <div class="fm-right-col" data-dtp-frame="true" data-box-name="herbs-right">
    <div class="fm-banner" style="background:#7F2232;"><span>{_esc(banners[1])}</span></div>
    <div class="pantry-grid">{"".join(pantry_cards[3:])}</div>
  </div>
  <div class="folio folio-left">9</div>
  <div class="folio folio-right">10</div>
</div>
'''


def render_cultural_atlas_spread(
    config: dict,
    chapters: dict,
    pagination: dict | None,
    asset_uri_prefix: str,
    shared_assets_uri: str | None = None,
    lang: str = "vi",
    asset_ext: str = ".png",
) -> str:
    """Spread 5 (p.9–10): French Cultural Table & 4 Scenic Landmark Postcards."""
    shared_uri = shared_assets_uri or asset_uri_prefix
    atlas = config["atlas_spread"]
    chapter_pages = (pagination or {}).get("chapter_pages", {})
    actual_pages = (pagination or {}).get("actual_pages", {})

    rows_html = []
    for row in atlas["table_rows"]:
        col = row.get("color", "#7F2232")
        c1, c2, c3 = row["cols"][lang]
        rows_html.append(
            f'<div class="atlas-trow">'
            f'  <span class="atlas-dot" style="background:{_esc(col)};"></span>'
            f'  <div class="atlas-c1">{_esc(c1)}</div>'
            f'  <div class="atlas-c2">{_esc(c2)}</div>'
            f'  <div class="atlas-c3">{_esc(c3)}</div>'
            f'</div>'
        )

    lm_html = []
    for card in atlas["landmarks"]:
        ch_id = card["chapter_id"]
        ch = chapters.get(ch_id, {})
        ch_color = ch.get("color", "#7F2232")
        img_src = _asset(shared_uri, card["image"], asset_ext)
        first_rid = next((rid for rid in ch.get("recipes", []) if rid in actual_pages), None)
        ch_pg = chapter_pages.get(ch_id, [11])[0]
        jump_attr = f' data-jump-recipe="{_esc(first_rid)}"' if first_rid else ""
        lm_html.append(
            f'<div class="atlas-lm-card"{jump_attr} style="--lmc:{_esc(ch_color)};">'
            f'  <div class="atlas-lm-img-wrap">'
            f'    <img src="{_esc(img_src)}" alt="{_esc(card["name"][lang])}">'
            f'    <span class="atlas-lm-pg">p.{ch_pg}</span>'
            f'  </div>'
            f'  <div class="atlas-lm-body">'
            f'    <div class="atlas-lm-name">{_esc(card["name"][lang])}</div>'
            f'    <div class="atlas-lm-place">{_esc(card["place"][lang])}</div>'
            f'    <div class="atlas-lm-dish">{_esc(card["signature"][lang])}</div>'
            f'  </div>'
            f'</div>'
        )

    return f'''
<div class="spread-canvas lang-{lang}">
  <div class="inner-paper"></div>

  <div class="fm-left-col atlas-col" data-dtp-frame="true" data-box-name="atlas-left">
    <div class="fm-banner" style="background:{_esc(atlas.get("left_banner_color", "#7F2232"))};">
      <span>{_esc(atlas["left_banner"][lang])}</span>
    </div>
    <div class="atlas-essay">
      <h2>{_esc(atlas["essay_title"][lang])}</h2>
      <p>{_esc(atlas["essay_body"][lang])}</p>
    </div>
    <div class="atlas-table-wrap">
      <div class="atlas-thead">{_esc(atlas["table_title"][lang])}</div>
      <div class="atlas-tbody">{"".join(rows_html)}</div>
    </div>
    <div class="atlas-callout">{atlas["callout"][lang]}</div>
  </div>

  <div class="fm-right-col atlas-col" data-dtp-frame="true" data-box-name="atlas-right">
    <div class="fm-banner" style="background:{_esc(atlas.get("right_banner_color", "#233D5E"))};">
      <span>{_esc(atlas["right_banner"][lang])}</span>
    </div>
    <div class="atlas-landmarks-grid">
      {"".join(lm_html)}
    </div>
    <div class="atlas-right-note">{_esc(atlas["right_note"][lang])}</div>
  </div>

  <div class="folio folio-left">9</div>
  <div class="folio folio-right">10</div>
</div>
'''


def render_chapter_showcase_spread(
    chapter: dict,
    mentors: dict,
    pagination: dict | None,
    left_page_num: int,
    right_page_num: int,
    asset_uri_prefix: str,
    lang: str = "vi",
    asset_ext: str = ".png",
    shared_assets_uri: str | None = None,
) -> str:
    """Generalized Chapter Opener + Panoramic Showcase Spread."""
    sc = chapter["showcase"]
    ch_color = chapter.get("color", "#7F2232")
    showcase = _asset(asset_uri_prefix, sc["image"], asset_ext)

    mentor_id = sc.get("mentor_id", "minh")
    if mentor_id == "minh":
        mentor_rel = "shared/minh_wow.png"
    else:
        m_obj = mentors.get(mentor_id, mentors.get("minh", {}))
        mentor_rel = m_obj.get("avatar", "assets/shared/minh_wow.png").replace("assets/", "")
    mentor_img = _asset(shared_assets_uri or asset_uri_prefix, mentor_rel, asset_ext)

    actual_pages = (pagination or {}).get("actual_pages", {})
    planned_pages = (pagination or {}).get("planned_pages", {})
    ready_ids = (pagination or {}).get("ready_ids", set())

    paths_out = []
    dots_out = []
    for path_d, cx, cy in sc.get("pointers", []):
        paths_out.append(f'<path d="{_esc(path_d)}"/>')
        dots_out.append(f'<circle cx="{cx}" cy="{cy}" r="1.5"/>')

    pointer_svg = f'''
    <svg class="ch1-pointers-svg" viewBox="0 0 296 210" xmlns="http://www.w3.org/2000/svg">
      <g fill="none" stroke="{_esc(ch_color)}" stroke-width="1.05" stroke-dasharray="1.8,1.5" opacity="0.88">
        {"".join(paths_out)}
      </g>
      <g fill="{_esc(ch_color)}">
        {"".join(dots_out)}
      </g>
    </svg>
    '''

    tags_out = []
    for tag in sc.get("tags", []):
        slot = int(tag["slot"])
        rid = tag["recipe_id"]
        t_head, t_desc = tag.get(lang, tag["vi"])
        pgs = actual_pages.get(rid) or planned_pages.get(rid) or [1]
        t_pg = f"p.{pgs[0]}"
        jump_attr = f' data-jump-recipe="{_esc(rid)}"' if rid in ready_ids else ""
        tags_out.append(
            f'<div class="sc-tag sc-t{slot}" data-dtp-frame="true" data-box-name="sc-tag-{slot}"{jump_attr}>'
            f'  <div class="sc-tag-top"><b>{_esc(t_head)}</b><span class="sc-pg">{_esc(t_pg)}</span></div>'
            f'  <div class="sc-desc">{_esc(t_desc)}</div>'
            f'</div>'
        )

    eye_txt = sc["eyebrow"].get(lang, sc["eyebrow"]["vi"])
    title_html = _esc(sc["title"].get(lang, sc["title"]["vi"])).replace("\n", "<br>")
    lead_txt = sc["lead"].get(lang, sc["lead"]["vi"])
    cheer_html = sc["cheer"].get(lang, sc["cheer"]["vi"])

    return f'''
<div class="spread-canvas lang-{lang}" style="--chapter-color: {_esc(ch_color)};">
  <div class="inner-paper"></div>

  <header class="ch-opener-header" style="background:{_esc(ch_color)};" data-dtp-frame="true" data-box-name="ch1-header">
    <div class="chapter-eyebrow">{_esc(eye_txt)}</div>
    <h1 class="coh-vi">{title_html}</h1>
    <div class="coh-lead">{_esc(lead_txt)}</div>
  </header>

  {pointer_svg}

  <div class="ch1-hero-wrap" data-box-name="ch1-showcase">
    <img src="{_esc(showcase)}" alt="{_esc(eye_txt)}">
  </div>

  {"".join(tags_out)}

  <div class="ch1-an-cheer" data-dtp-frame="true" data-box-name="ch1-an">
    <img src="{_esc(mentor_img)}" alt="{_esc(mentor_id)}">
    <div class="ch1-an-text">{cheer_html}</div>
  </div>

  <div class="folio folio-left">{left_page_num}</div>
  <div class="folio folio-right">{right_page_num}</div>
</div>
'''


def render_scenic_chapter_spread(
    chapter: dict,
    recipes_map: dict,
    mentors: dict,
    pagination: dict | None,
    left_page_num: int,
    right_page_num: int,
    asset_uri_prefix: str,
    shared_assets_uri: str | None = None,
    lang: str = "vi",
    asset_ext: str = ".png",
) -> str:
    """Scenic Landmark Chapter Opener (Left) + 2x2 Signature Dish Gallery (Right)."""
    shared_uri = shared_assets_uri or asset_uri_prefix
    sc = chapter["showcase"]
    ch_color = chapter.get("color", "#7F2232")
    landmark_src = _asset(shared_uri, sc["landmark_image"], asset_ext)

    mentor_id = sc.get("mentor_id", chapter.get("mentor_id", "minh"))
    m_obj = mentors.get(mentor_id, mentors.get("minh", {}))
    mentor_rel = m_obj.get("avatar", "assets/shared/minh_wow.png").replace("assets/", "")
    mentor_img = _asset(shared_uri, mentor_rel, asset_ext)

    actual_pages = (pagination or {}).get("actual_pages", {})
    ready_ids = (pagination or {}).get("ready_ids", set())

    pills_html = "".join(
        f'<span class="scenic-ing-pill">{_esc(p)}</span>'
        for p in sc.get("local_ingredients", {}).get(lang, [])[:3]
    )

    cards_html = []
    for idx, r_id in enumerate(chapter.get("recipes", [])[:4], 1):
        rec = recipes_map.get(r_id)
        if not rec:
            continue
        hero_rel = f"recipes/{r_id}/{rec['assets']['hero']}"
        hero_src = _asset(asset_uri_prefix, hero_rel, asset_ext)
        pgs = actual_pages.get(r_id, [left_page_num + idx * 2])
        origin = rec.get("origin_place", {}).get(lang) or rec["region"].get(lang, "")
        bal = rec.get("balance", {})
        phil = bal.get("philosophy") or {}
        short_desc = sc.get("card_descs", {}).get(r_id, {}).get(lang) or phil.get("note", {}).get(lang, "")
        tier_cls = " is-imperial" if rec.get("heritage_tier") in ("classic", "royal") else ""
        jump_attr = f' data-jump-recipe="{_esc(r_id)}"' if r_id in ready_ids else ""
        cards_html.append(
            f'<div class="scenic-dish-card{tier_cls}" data-dtp-frame="true" data-box-name="scenic-card-{idx}"{jump_attr}>'
            f'  <div class="sdc-top">'
            f'    <span class="sdc-origin">{_esc(origin)}</span>'
            f'    <span class="sdc-pg">p.{pgs[0]}</span>'
            f'  </div>'
            f'  <div class="sdc-art"><img src="{_esc(hero_src)}" alt="{_esc(rec["title"][lang])}"></div>'
            f'  <div class="sdc-title">{_esc(rec["title"][lang])}</div>'
            f'  <div class="sdc-desc">{_esc(short_desc)}</div>'
            f'</div>'
        )

    eye_txt = sc["eyebrow"].get(lang, sc["eyebrow"]["vi"])
    title_html = _esc(sc["title"].get(lang, sc["title"]["vi"])).replace("\n", "<br>")
    lead_txt = sc["lead"].get(lang, sc["lead"]["vi"])
    lm_title = sc["landmark_name"].get(lang, sc["landmark_name"]["vi"])
    lm_place = sc["landmark_place"].get(lang, sc["landmark_place"]["vi"])
    story_txt = sc["story"].get(lang, sc["story"]["vi"])
    cheer_html = sc["cheer"].get(lang, sc["cheer"]["vi"])
    gallery_title = sc.get("gallery_head", {}).get(lang) or {
        "vi": "4 Món Đặc Sản · Chạm Để Mở Công Thức",
        "fr": "4 Spécialités · Touchez pour Ouvrir la Recette",
        "en": "4 Signature Dishes · Tap Any Card to Cook",
    }[lang]

    return f'''
<div class="spread-canvas lang-{lang}" style="--chapter-color: {_esc(ch_color)};">
  <div class="inner-paper"></div>

  <header class="scenic-header" style="background:{_esc(ch_color)};" data-dtp-frame="true" data-box-name="scenic-header">
    <div class="chapter-eyebrow">{_esc(eye_txt)}</div>
    <h1 class="scenic-title">{title_html}</h1>
    <div class="scenic-lead">{_esc(lead_txt)}</div>
  </header>

  <div class="scenic-art" data-box-name="scenic-art">
    <img src="{_esc(landmark_src)}" alt="{_esc(lm_title)}">
    <div class="scenic-caption">
      <b>{_esc(lm_title)}</b>
      <span>{_esc(lm_place)}</span>
    </div>
  </div>

  <section class="scenic-story" data-dtp-frame="true" data-box-name="scenic-story">
    <div class="scenic-story-txt">{_esc(story_txt)}</div>
    <div class="scenic-ing-pills">{pills_html}</div>
    <div class="scenic-mentor">
      <img src="{_esc(mentor_img)}" alt="{_esc(mentor_id)}">
      <div class="scenic-mentor-txt">{cheer_html}</div>
    </div>
  </section>

  <div class="scenic-gallery-head" style="background:{_esc(ch_color)};" data-dtp-frame="true" data-box-name="scenic-gallery-head">
    <span>{_esc(gallery_title)}</span>
  </div>

  <div class="scenic-gallery-grid">
    {"".join(cards_html)}
  </div>

  <div class="folio folio-left">{left_page_num}</div>
  <div class="folio folio-right">{right_page_num}</div>
</div>
'''
