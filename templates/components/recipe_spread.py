"""
recipe_spread.py — Renders a clean single-language (vi | fr | en) 2-page French recipe spread
with IPA & Vietnamese phonetics, Terroir & Savoir-Faire balance, and Vietnam substitutions.
"""

import html
import re
from templates.components.balance_svg import (
    render_five_flavors_radar,
    render_flow_arrows_layer,
    render_french_table_bar,
    render_hero_backdrop,
    svg_difficulty_stars,
    svg_icon,
)

UI_COPY = {
    "vi": {
        "ch_prefix": "CHƯƠNG",
        "hero_badge": "Terroir · Savoir-Faire",
        "balance_title": "5 NỐT HƯƠNG PHÁP & THANG FRAIS ↔ MIJOTÉ",
        "ingredients_title": "NGUYÊN LIỆU",
        "servings_unit": "phần ăn",
        "swaps_title": "Mẹo mua & thay thế dễ tìm tại Việt Nam",
        "how_to_eat": "CÁCH THƯỞNG THỨC CHUẨN PHÁP",
    },
    "fr": {
        "ch_prefix": "CHAPITRE",
        "hero_badge": "Terroir · Savoir-Faire",
        "balance_title": "5 NOTES FRANÇAISES & FRAIS ↔ MIJOTÉ",
        "ingredients_title": "INGRÉDIENTS",
        "servings_unit": "portions",
        "swaps_title": "Équivalences pratiques au Vietnam & à l'étranger",
        "how_to_eat": "L'ART DE DÉGUSTER À LA FRANÇAISE",
    },
    "en": {
        "ch_prefix": "CHAPTER",
        "hero_badge": "Terroir · Savoir-Faire",
        "balance_title": "FIVE FRENCH NOTES & FRAIS ↔ RICHE",
        "ingredients_title": "INGREDIENTS",
        "servings_unit": "servings",
        "swaps_title": "Vietnam & Overseas Pantry Substitutions",
        "how_to_eat": "HOW TO SERVE THE FRENCH WAY",
    },
}


def _esc(val: object) -> str:
    return html.escape(str(val or ""))


_AMOUNT_RULES: list[tuple[str, str, str]] = [
    ("vừa đủ", "à goût", "to taste"),
    ("tùy thích", "au choix", "to taste"),
    ("bánh xu", "choux", "puffs"),
    ("bánh mì", "pain", "bread"),
    ("vụn bánh", "chapelure", "crumbs"),
    ("râu mực", "tentacules", "tentacles"),
    ("thảo mộc", "herbes", "herbs"),
    ("rau thơm", "herbes", "herbs"),
    ("gia vị", "épices", "spices"),
    ("hỗn hợp", "mélange", "mixed"),
    ("hạnh nhân", "amandes", "almonds"),
    ("đường hạt", "sucre", "sugar"),
    ("dưa chua", "pickles", "pickles"),
    ("phô mai", "fromage", "cheese"),
    ("bát muối", "bol gros sel", "cup rock salt"),
    ("bộ hương", "aromates", "aromatics"),
    ("bộ phết", "dorure", "egg wash"),
    ("cà bi", "tomates cerises", "cherry tomatoes"),
    ("lòng đỏ", "jaunes", "yolks"),
    ("nửa quả", "demi-pièces", "halves"),
    ("ô-liu", "olives", "olives"),
    ("ít lá", "qques feuilles", "few leaves"),
    ("quả vani", "gousse vanille", "vanilla bean"),
    ("lát mỏng", "tranches fines", "thin slices"),
    ("lát dày", "tranches épaisses", "thick slices"),
    ("tấm lớn", "grande pâte", "large sheet"),
    ("hộp nhỏ", "petites boîtes", "small tins"),
    ("bó lớn", "grands bouquets", "large bunches"),
    ("bó nhỏ", "petit bouquet", "small bunch"),
    ("củ lớn", "gros", "large"),
    ("củ nhỏ", "petit", "small"),
    ("củ vừa", "moyens", "medium"),
    ("cây lớn", "grands", "large"),
    ("ổ lớn", "grand pain", "large loaf"),
    ("ổ nhỏ", "petits pains", "small loaves"),
    ("quả lớn", "grosses pièces", "large"),
    ("chén nhỏ", "petit bol", "small bowl"),
    ("mẻ nhỏ", "petit lot", "small batch"),
    ("nắm nhỏ", "petite poignée", "small handful"),
    ("mỗi loại", "chacun", "each"),
    ("hoặc", "ou", "or"),
    ("nhúm", "pincée", "pinch"),
    ("nhánh", "brins", "sprigs"),
    ("miếng", "morceaux", "pcs"),
    ("chiếc", "pièces", "pcs"),
    ("phần", "portions", "servings"),
    ("tổng", "total", "total"),
    ("trái", "pièces", "pcs"),
    ("quả", "pièces", "pcs"),
    ("tép", "gousses", "cloves"),
    ("cây", "tiges", "stalks"),
    ("cồi", "noix", "scallops"),
    ("củ", "pièces", "pcs"),
    ("cái", "pièces", "pcs"),
    ("con", "pièces", "pcs"),
    ("bó", "bouquet", "bunch"),
    ("lát", "tranches", "slices"),
    ("lá", "feuilles", "sheets"),
    ("hộp", "boîte", "box"),
    ("đùi", "cuisses", "legs"),
    ("búp", "pièces", "heads"),
    ("bắp", "chou", "head"),
    ("chai", "bouteille", "bottle"),
    ("khay", "plaque", "tray"),
    ("thanh", "bâtons", "sticks"),
    ("nắm", "poignée", "handful"),
    ("nửa", "moitiés", "halves"),
    ("dải", "bandes", "strips"),
    ("vụn", "chapelure", "crumbs"),
    ("muối", "sel", "salt"),
    ("nước", "eau", "water"),
    ("kem", "crème", "cream"),
    ("bột", "farine", "flour"),
    ("đĩa", "assiette", "plate"),
    ("gói", "sachets", "packets"),
    ("hũ", "pots", "jars"),
    ("ly", "verres", "glasses"),
    ("lít", "L", "L"),
    ("tờ", "feuilles", "sheets"),
    ("ống", "tubes", "tubes"),
    ("vỏ", "zeste", "zest"),
    ("ớt", "piment", "chili"),
    ("bộ", "assortiment", "set"),
    ("ổ", "pain", "loaf"),
    ("đế", "fond", "shell"),
    ("mẻ", "lot", "batch"),
    ("hạt", "grains", "whole"),
    ("viên", "pièces", "pcs"),
    ("giọt", "gouttes", "drops"),
    ("khô", "sec", "dry"),
    ("sữa", "lait", "milk"),
    ("khoai", "p.d.t", "potatoes"),
    ("vang", "vin", "wine"),
    ("giấm", "vinaigre", "vinegar"),
    ("dầu", "huile", "oil"),
    ("bơ", "beurre", "butter"),
    ("tấm", "pâte", "sheet"),
    ("khuôn", "moule", "pan"),
    ("lớn", "grand", "large"),
    ("nhỏ", "petit", "small"),
    ("vừa", "moyen", "medium"),
]

_WORD_BOUNDARY_L = r"(?<![A-Za-zÀ-ỹĐđ])"
_WORD_BOUNDARY_R = r"(?![A-Za-zÀ-ỹĐđ])"
_AMOUNT_REGEXES: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(_WORD_BOUNDARY_L + re.escape(vi) + _WORD_BOUNDARY_R, re.IGNORECASE), fr, en)
    for vi, fr, en in _AMOUNT_RULES
]
_FR_UNIT_REGEXES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\btbsp\b", re.IGNORECASE), "c. à s."),
    (re.compile(r"\btsp\b", re.IGNORECASE), "c. à c."),
]


def localize_amount(amount: str, lang: str) -> str:
    if lang == "vi" or not amount:
        return amount
    out = str(amount)
    is_fr = lang == "fr"
    for pat, fr_tok, en_tok in _AMOUNT_REGEXES:
        out = pat.sub(fr_tok if is_fr else en_tok, out)
    if is_fr:
        for pat, rep in _FR_UNIT_REGEXES:
            out = pat.sub(rep, out)
    return out


def render_recipe_canvas(
    recipe: dict,
    chapter: dict,
    mentors: dict,
    left_page_num: int,
    right_page_num: int,
    asset_uri_prefix: str,
    lang: str = "vi",
    asset_ext: str = ".png",
    shared_assets_uri: str | None = None,
) -> str:
    """Return the shared 296x210mm .spread-canvas HTML for one French recipe."""
    slug = recipe["id"]
    ch_color = chapter.get("color", "#7F2232")
    ch_num = chapter.get("number", 1)
    base_uri = asset_uri_prefix.rstrip("/")
    shared_uri = (shared_assets_uri or asset_uri_prefix).rstrip("/")
    u = UI_COPY.get(lang, UI_COPY["vi"])

    def asset(rel: str, prefix: str = base_uri) -> str:
        clean = rel.lstrip("/")
        if asset_ext != ".png" and clean.endswith(".png"):
            clean = clean[:-4] + asset_ext
        return f"{prefix}/{clean}"

    hero_src = asset(f"recipes/{slug}/{recipe['assets']['hero']}")
    mentor_id = recipe["mentor_tip"]["mentor_id"]
    mentor = mentors.get(mentor_id, mentors["minh"])
    mentor_avatar = asset(mentor.get("avatar", mentor.get("avatar_smile", "assets/shared/minh_smile.png")).replace("assets/", ""), shared_uri)
    minh_wow = asset("shared/minh_wow.png", shared_uri)
    herb_art = asset("shared/bouquet_garni_accent.png", shared_uri)

    step_layouts = {1: "layout-side", 2: "layout-stack", 3: "layout-stack", 4: "layout-stack", 5: "layout-side", 6: "layout-side"}
    steps_html = []
    for st in recipe["steps"]:
        n = int(st["num"])
        layout_cls = step_layouts.get(n, "layout-stack")
        step_img = asset(f"recipes/{slug}/{st['image']}")
        icon_html = svg_icon(st.get("icon", "clock"), "#5A504B", "2.6mm")
        tag_html = f'<span class="step-tag">{icon_html}<span>{_esc(st.get("badge", ""))}</span></span>'
        text_val = _esc(st.get(lang, st["vi"]))

        if layout_cls == "layout-side":
            steps_html.append(
                f'<div class="step-card step-pos-{n} layout-side" data-dtp-frame="true" data-box-name="step-{n}">'
                f'  <div class="step-visual">'
                f'    <img src="{_esc(step_img)}" alt="Step {n}">'
                f'    <span class="step-num-badge">{n}</span>'
                f'  </div>'
                f'  <div class="step-text">'
                f'    <div class="step-side-head">{tag_html}</div>'
                f'    <div class="step-body">{text_val}</div>'
                f'  </div>'
                f'</div>'
            )
        else:
            steps_html.append(
                f'<div class="step-card step-pos-{n} layout-stack" data-dtp-frame="true" data-box-name="step-{n}">'
                f'  <div class="step-visual">'
                f'    <img src="{_esc(step_img)}" alt="Step {n}">'
                f'    <span class="step-num-badge">{n}</span>'
                f'    {tag_html}'
                f'  </div>'
                f'  <div class="step-text">'
                f'    <div class="step-body">{text_val}</div>'
                f'  </div>'
                f'</div>'
            )

    ing_html = []
    for item in recipe["ingredients"]:
        ing_html.append(
            f'<div class="ing-row">'
            f'  <span class="ing-name">{_esc(item.get(lang, item["vi"]))}</span>'
            f'  <span class="ing-amt">{_esc(localize_amount(item["amount"], lang))}</span>'
            f'</div>'
        )

    swaps_html = []
    for sw in recipe.get("abroad_swaps", [])[:3]:
        swaps_html.append(f'<div class="swap-item">{_esc(sw.get(lang, sw["vi"]))}</div>')

    hte_html = []
    for hte in recipe.get("how_to_eat", []):
        hte_html.append(f'<div class="hte-item">• {_esc(hte.get(lang, hte["vi"]))}</div>')

    bal = recipe["balance"]
    phil = bal.get("philosophy") or {}
    radar_svg = render_five_flavors_radar(bal["five_flavors"], ch_color, lang=lang)
    phil_svg = render_french_table_bar(phil, ch_color, lang=lang)
    phil_note = (phil.get("note") or {}).get(lang, "")
    arrows_svg = render_flow_arrows_layer()
    hero_backdrop_svg = render_hero_backdrop()

    t = recipe["title"]
    ph = recipe.get("phonetic", {})
    ipa = ph.get("ipa", "")
    vi_read = ph.get("vi_read", "")
    season = recipe["season"]
    region = recipe["region"]
    origin = recipe.get("origin_place")
    eye_region = (origin.get(lang, origin.get("vi", "")) if isinstance(origin, dict) else None) or region[lang]
    tier = recipe.get("heritage_tier", "bistro")
    is_special = tier in ("classic", "royal", "patisserie")

    vb = recipe.get("viet_bridge")
    ft = recipe.get("french_table") or {}
    aop = ", ".join(ft.get("aop_igp") or [])
    if isinstance(vb, dict) and vb.get(lang):
        hero_badge_text = {
            "vi": "Giao Thoa Bếp Việt ↔ Pháp",
            "fr": "Passerelle France ↔ Vietnam",
            "en": "France ↔ Vietnam Bridge",
        }.get(lang, "Giao Thoa Bếp Việt ↔ Pháp")
    elif aop and len(aop) <= 44:
        hero_badge_text = aop
    else:
        hero_badge_text = u["hero_badge"]

    mt = recipe["mentor_tip"]
    diff_lvl = int(recipe.get("difficulty_level", 1))

    if lang == "fr":
        ch_eye = f'CHAPITRE {ch_num} · {_esc(eye_region.upper())}'
        main_title = _esc(t["fr"])
        sub_title = f'{_esc(ipa)} · {_esc(t["vi"])}'
    elif lang == "en":
        ch_eye = f'CHAPTER {ch_num} · {_esc(eye_region.upper())}'
        main_title = _esc(t["en"])
        sub_title = f'{_esc(t["fr"])} · {_esc(ipa)}'
    else:
        ch_eye = f'CHƯƠNG {ch_num} · {_esc(eye_region.upper())}'
        main_title = _esc(t["vi"])
        sub_title = f'{_esc(t["fr"])} · {_esc(ipa)}' + (f' ({_esc(vi_read)})' if vi_read else '')

    mentor_sub = ""

    return f'''
<div class="spread-canvas lang-{lang}" style="--chapter-color: {_esc(ch_color)};">
  <div class="inner-paper"></div>

  <header class="recipe-header" data-dtp-frame="true" data-box-name="header">
    <div class="chapter-eyebrow">{ch_eye}</div>
    <div class="title-block">
      <h1 class="title-main">{main_title}</h1>
      <div class="title-sub">{sub_title}</div>
    </div>
    <div class="meta-strip">
      <span class="meta-pill">{_esc(season.get(lang, season["vi"]))}</span>
      <span class="meta-pill">{svg_icon("clock", "#FFFFFF", "2.4mm")} {_esc(recipe["time"])}</span>
      <span class="meta-pill">{svg_difficulty_stars(diff_lvl, 3, "#FFFFFF")}</span>
    </div>
  </header>

  {arrows_svg}

  <div class="hero-glow">{hero_backdrop_svg}</div>
  <div class="hero-wrap" data-box-name="hero">
    <img src="{_esc(hero_src)}" alt="{main_title}">
  </div>
  <div class="hero-caption-pill{" is-imperial" if is_special else ""}" data-box-name="hero-caption">
    {_esc(hero_badge_text)}
  </div>

  {"".join(steps_html)}

  <section class="balance-card" data-dtp-frame="true" data-box-name="balance">
    <div class="card-kicker">
      <span class="kicker-flex">{svg_icon("scale", ch_color, "2.8mm")} {_esc(u["balance_title"])}</span>
    </div>
    <div class="balance-grid">
      <div class="radar-col">{radar_svg}</div>
      <div class="yy-col">
        {phil_svg}
        <div class="yy-note-body">{_esc(phil_note)}</div>
      </div>
    </div>
  </section>

  <section class="ingredients-card" data-dtp-frame="true" data-box-name="ingredients">
    <div class="ing-header">
      <div class="ing-title">{_esc(u["ingredients_title"])}</div>
      <div class="ing-servings">{svg_icon("users", "#FFFFFF", "2.6mm")} {_esc(str(recipe["servings"]).strip() if any(c.isalpha() for c in str(recipe["servings"])) else f'{recipe["servings"]} {u["servings_unit"]}')}</div>
    </div>
    <div class="ing-list">
      {"".join(ing_html)}
    </div>
    <div class="swaps-box">
      <div class="swaps-title">{svg_icon("globe", ch_color, "2.6mm")} {_esc(u["swaps_title"])}</div>
      <div class="swaps-grid">
        {"".join(swaps_html)}
      </div>
    </div>
  </section>

  <section class="mentor-bubble" data-dtp-frame="true" data-box-name="mentor">
    <div class="mentor-card">
      <div class="mentor-card-inner">
        <div class="mentor-header">
          {svg_icon("bulb", ch_color, "2.8mm")} {_esc(mentor["name"].get(lang, mentor["name"]["vi"]))}
          {f'<small>{mentor_sub}</small>' if mentor_sub else ''}
        </div>
        <div class="mentor-body">{_esc(mt.get(lang, mt["vi"]))}</div>
      </div>
    </div>
    <img class="mentor-avatar" src="{_esc(mentor_avatar)}" alt="{_esc(mentor["name"]["vi"])}">
  </section>

  <section class="how-to-eat" data-dtp-frame="true" data-box-name="how-to-eat">
    <div>
      <div class="hte-title">
        {svg_icon("cocotte", "#7F2232", "2.9mm")} {_esc(u["how_to_eat"])}
      </div>
      {"".join(hte_html)}
    </div>
    <div class="hte-footer-art">
      <img class="herb-sticker" src="{_esc(herb_art)}" alt="Bouquet Garni">
      <img class="an-wow-sticker" src="{_esc(minh_wow)}" alt="Minh">
    </div>
  </section>

  <div class="folio folio-left">{left_page_num}</div>
  <div class="folio folio-right">{right_page_num}</div>
</div>
'''


def wrap_spread_document(
    canvases: list[str],
    fonts_css_uri: str,
    book_css_uri: str,
    title: str,
    show_spine: bool = True,
    lang: str = "vi",
) -> str:
    """Wrap spread canvases into a 296x210mm HTML document."""
    spine_div = '<div class="spine-shadow"></div>' if show_spine else ""
    pages = "\n".join(
        f'<div class="spread-page">{c}{spine_div}</div>'
        for c in canvases
    )
    return _html_shell(pages, "296mm 210mm", fonts_css_uri, book_css_uri, title, lang)


def _html_shell(body_inner: str, page_size: str, fonts_css_uri: str, book_css_uri: str, title: str, lang: str) -> str:
    return f'''<!DOCTYPE html>
<html lang="{_esc(lang)}">
<head>
  <meta charset="UTF-8">
  <title>{_esc(title)}</title>
  <link rel="stylesheet" href="{_esc(fonts_css_uri)}">
  <link rel="stylesheet" href="{_esc(book_css_uri)}">
  <style>
    @page {{
      size: {page_size};
      margin: 0;
    }}
  </style>
</head>
<body>
{body_inner}
</body>
</html>
'''
