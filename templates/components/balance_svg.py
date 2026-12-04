"""
balance_svg.py — Pure vector SVG components for French culinary balance & crisp UI icons:
  - Single-language Les Cinq Notes Françaises 5-Flavor Pentagon Radar
    (creamy / Onctuosité, sour / Acidité, umami / Profondeur Fond, herbal / Aromates, roasted / Torréfaction)
  - Single-language Frais & Délicat <-> Riche & Mijoté Scale Bar
  - Hand-drawn organic directional arrows connecting recipe steps
  - Crisp inline micro-icons (zero Type3 emoji glyphs)
"""

import html
import math


def svg_icon(name: str, color: str = "currentColor", size: str = "2.9mm") -> str:
    """Return a clean inline SVG icon so zero system bitmap emojis (Type3) enter PDFs."""
    icons = {
        "clock": '<circle cx="12" cy="12" r="9" fill="none" stroke="{c}" stroke-width="2"/><path d="M12 7v5l3.5 2" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
        "flame": '<path d="M12 2c1.5 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.5 1.3-4.6 3-6.2-.2 1.8.8 3.2 2 3.2 0-2.8-.6-5 0-7z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linejoin="round"/>',
        "bowl": '<path d="M3 11h18a9 9 0 0 1-18 0z" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M8 19h8M7 6c0-1.5 1-2 1-3M12 6c0-1.5 1-2 1-3M17 6c0-1.5 1-2 1-3" fill="none" stroke="{c}" stroke-width="1.7" stroke-linecap="round"/>',
        "knife": '<path d="M5 19L19 5c1.5 1.5 1.5 4 0 5.5L11 18.5 7.5 15" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
        "pot": '<path d="M5 10.5h14v5.5a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M3.5 10.5h17M9 7.5h6M12 5.5v2" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
        "cocotte": '<path d="M5 11.5h14v4.5a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M5.5 11.5c1-2.5 3.3-3.5 6.5-3.5s5.5 1 6.5 3.5M3.5 12h1.5M19 12h1.5M12 6v2" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
        "whisk": '<path d="M12 13v8M9.5 4.5C7.5 7 7.5 11 12 13c4.5-2 4.5-6 2.5-8.5-1.5-1.5-3.5-1.5-5 0zM12 3.5V13" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
        "oven": '<rect x="4" y="4.5" width="16" height="15" rx="2" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M4 9h16M8 6.8h.1M12 6.8h.1M16 6.8h.1" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/><rect x="7.5" y="11.8" width="9" height="4.8" rx="1" fill="none" stroke="{c}" stroke-width="1.5"/>',
        "shape": '<circle cx="12" cy="12" r="8" fill="none" stroke="{c}" stroke-width="1.9"/><circle cx="12" cy="12" r="3" fill="none" stroke="{c}" stroke-width="1.6"/>',
        "spoon": '<ellipse cx="12" cy="7.2" rx="3.4" ry="4.4" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M12 11.6V21" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round"/>',
        "droplet": '<path d="M12 3.5C9 7.8 6.5 10.8 6.5 14a5.5 5.5 0 0 0 11 0c0-3.2-2.5-6.2-5.5-10.5z" fill="none" stroke="{c}" stroke-width="1.8"/>',
        "scale": '<path d="M12 3v17M6 20h12M4 8h16M6 8l-2.5 6a3 3 0 0 0 5 0L6 8zm12 0l-2.5 6a3 3 0 0 0 5 0L18 8z" fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>',
        "users": '<circle cx="9" cy="8" r="3.2" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M3.5 19c0-3 2.5-5 5.5-5s5.5 2 5.5 5" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round"/><circle cx="16.5" cy="9" r="2.4" fill="none" stroke="{c}" stroke-width="1.7"/><path d="M15 14.3c2.4.4 4.5 2 4.5 4.7" fill="none" stroke="{c}" stroke-width="1.7" stroke-linecap="round"/>',
        "globe": '<circle cx="12" cy="12" r="9" fill="none" stroke="{c}" stroke-width="1.8"/><ellipse cx="12" cy="12" rx="4" ry="9" fill="none" stroke="{c}" stroke-width="1.5"/><path d="M3.5 9h17M3.5 15h17" fill="none" stroke="{c}" stroke-width="1.4"/>',
        "bulb": '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.7.5 1 1.2 1.1 2.1h4.8c.1-.9.4-1.6 1.1-2.1A6 6 0 0 0 12 3z" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    }
    body = icons.get(name, icons["clock"]).format(c=html.escape(color))
    return (
        f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" '
        f'style="display:inline-block;vertical-align:-0.45mm;flex-shrink:0;" '
        f'xmlns="http://www.w3.org/2000/svg">{body}</svg>'
    )


def svg_difficulty_stars(filled: int = 1, total: int = 3, color: str = "#FFFFFF") -> str:
    """Render clean vector stars instead of Unicode star glyphs."""
    stars = []
    for i in range(total):
        fill = color if i < filled else "none"
        stars.append(
            f'<polygon points="12,2 14.9,8.5 22,9.3 16.8,14 18.2,21 12,17.4 5.8,21 7.2,14 2,9.3 9.1,8.5" '
            f'transform="translate({i * 22},0)" fill="{fill}" stroke="{color}" stroke-width="1.8" stroke-linejoin="round"/>'
        )
    return (
        f'<svg viewBox="0 0 {total * 22 + 2} 24" style="height:2.6mm;width:auto;display:inline-block;vertical-align:-0.35mm;" '
        f'xmlns="http://www.w3.org/2000/svg">{"".join(stars)}</svg>'
    )


def render_hero_backdrop() -> str:
    """Soft concentric Paris Cream porcelain aura behind the hero dish (pure vector)."""
    return (
        '<svg class="hero-glow-svg" viewBox="0 0 110 86" xmlns="http://www.w3.org/2000/svg">'
        '<ellipse cx="55" cy="44" rx="51" ry="39" fill="#FAF6EE" fill-opacity="0.74"/>'
        '<ellipse cx="55" cy="44" rx="41" ry="31" fill="#EDE4D4" fill-opacity="0.76"/>'
        '<ellipse cx="55" cy="44" rx="47" ry="36" fill="none" stroke="#DCD0BC" stroke-width="0.45" stroke-dasharray="1.8,2.2"/>'
        '</svg>'
    )


def render_five_flavors_radar(flavors: dict, accent_color: str = "#7F2232", lang: str = "vi") -> str:
    """Render a crisp single-language French Les Cinq Notes 5-flavor pentagon radar SVG."""
    axis_labels = {
        "vi": [("creamy", "Béo mịn"), ("sour", "Vang/Chua"), ("umami", "Fond đậm"), ("herbal", "Thảo mộc"), ("roasted", "Thơm bùi")],
        "fr": [("creamy", "Onctueux"), ("sour", "Acidité"), ("umami", "Fond"), ("herbal", "Aromates"), ("roasted", "Torréfié")],
        "en": [("creamy", "Creamy"), ("sour", "Wine/Acid"), ("umami", "Fond"), ("herbal", "Herbal"), ("roasted", "Toasty")],
    }
    axes = axis_labels.get(lang, axis_labels["vi"])
    cx, cy = 114.0, 66.0
    max_r = 33.0
    n = len(axes)

    def pt(idx: int, radius: float) -> tuple[float, float]:
        ang = -math.pi / 2 + (2 * math.pi * idx / n)
        return cx + radius * math.cos(ang), cy + radius * math.sin(ang)

    rings = []
    for lvl in (1, 2, 3, 4, 5):
        r = max_r * (lvl / 5.0)
        coords = " ".join(f"{pt(i, r)[0]:.1f},{pt(i, r)[1]:.1f}" for i in range(n))
        stroke = "#C8B69A" if lvl == 5 else "#E6DCC9"
        sw = "0.95" if lvl == 5 else "0.65"
        rings.append(f'<polygon points="{coords}" fill="none" stroke="{stroke}" stroke-width="{sw}"/>')

    spokes = []
    for i in range(n):
        x2, y2 = pt(i, max_r)
        spokes.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#DDD0BA" stroke-width="0.65"/>')

    data_pts = []
    dots = []
    for i, (key, _) in enumerate(axes):
        val = max(0.5, min(5.0, float(flavors.get(key, 3))))
        x, y = pt(i, max_r * (val / 5.0))
        data_pts.append(f"{x:.1f},{y:.1f}")
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="{accent_color}" stroke="#FFFFFF" stroke-width="0.9"/>')

    label_offsets = [
        (0, -8.5, "middle"),
        (7.5, 3.0, "start"),
        (7.0, 11.5, "start"),
        (-7.0, 11.5, "end"),
        (-7.5, 3.0, "end"),
    ]
    labels = []
    for i, (_, lbl) in enumerate(axes):
        vx, vy = pt(i, max_r)
        dx, dy, anchor = label_offsets[i]
        lx, ly = vx + dx, vy + dy
        labels.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" class="radar-lbl-lg">{html.escape(lbl)}</text>'
        )

    return (
        f'<svg class="radar-svg" viewBox="0 0 228 128" xmlns="http://www.w3.org/2000/svg">'
        f'{"".join(rings)}'
        f'{"".join(spokes)}'
        f'<polygon points="{" ".join(data_pts)}" fill="{accent_color}" fill-opacity="0.24" '
        f'stroke="{accent_color}" stroke-width="1.8" stroke-linejoin="round"/>'
        f'{"".join(dots)}'
        f'{"".join(labels)}'
        f'</svg>'
    )


def render_french_table_bar(philosophy: dict, accent_color: str = "#7F2232", lang: str = "vi") -> str:
    """Render French Frais & Délicat <-> Riche & Mijoté scale bar SVG."""
    pos = max(-1.0, min(1.0, float(philosophy.get("position", 0.0))))
    bar_x, bar_w, bar_y = 46.0, 94.0, 14.0
    marker_x = bar_x + (pos + 1.0) * 0.5 * bar_w

    ends = {
        "vi": ("Thanh", "Đượm"),
        "fr": ("Frais", "Mijoté"),
        "en": ("Frais", "Riche"),
    }
    light_lbl, rich_lbl = ends.get(lang, ends["vi"])
    badge_txt = html.escape(philosophy.get("label", {}).get(lang, "Équilibre Bistro"))

    seg_colors = ["#233D5E", "#4A6B54", "#8D8B58", "#C99936", "#7F2232"]
    seg_w = bar_w / len(seg_colors)
    segs = []
    for idx, sc in enumerate(seg_colors):
        sx = bar_x + idx * seg_w
        rx = "2.4" if idx in (0, len(seg_colors) - 1) else "0"
        segs.append(f'<rect x="{sx:.1f}" y="{bar_y - 2.6}" width="{seg_w + 0.4:.1f}" height="5.2" rx="{rx}" fill="{sc}" opacity="0.88"/>')

    return (
        f'<div class="yy-bar-wrap">'
        f'<svg class="yy-svg" viewBox="0 0 186 24" xmlns="http://www.w3.org/2000/svg">'
        f'<text x="2" y="16.2" class="yy-end yy-cool">{html.escape(light_lbl)}</text>'
        f'<text x="184" y="16.2" text-anchor="end" class="yy-end yy-warm">{html.escape(rich_lbl)}</text>'
        f'{"".join(segs)}'
        f'<line x1="{bar_x + bar_w / 2:.1f}" y1="{bar_y - 4.8}" x2="{bar_x + bar_w / 2:.1f}" y2="{bar_y + 4.8}" stroke="#7A7368" stroke-width="0.9" stroke-dasharray="1.5,1.2"/>'
        f'<circle cx="{marker_x:.1f}" cy="{bar_y}" r="5.0" fill="#FFFFFF" stroke="{accent_color}" stroke-width="2.1"/>'
        f'<circle cx="{marker_x:.1f}" cy="{bar_y}" r="2.0" fill="{accent_color}"/>'
        f'</svg>'
        f'<div class="yy-badge-html">{badge_txt}</div>'
        f'</div>'
    )


render_philosophy_bar = render_french_table_bar


def render_flow_arrows_layer() -> str:
    """Render thick curved connector arrows purely inside open gaps."""
    arrow_color = "#9A8B78"
    paths = [
        ("M 78,49.5 Q 83,44.5 87,42", "87,42", -35),
        ("M 136,20.5 Q 148,14.5 160,20.5", "160,20.5", 22),
        ("M 211,20.5 Q 219,16.5 227,20.5", "227,20.5", 22),
        ("M 254,43 Q 259,48 254,53", "254,53", 108),
        ("M 254,84.5 Q 259,89.5 254,94", "254,94", 108),
        ("M 199,113.5 Q 193,108 189,101.5", "189,101.5", -130),
    ]
    svgs = []
    for d, tip, deg in paths:
        tx, ty = [float(v) for v in tip.split(",")]
        svgs.append(
            f'<g>'
            f'<path d="{d}" fill="none" stroke="{arrow_color}" stroke-width="1.5" stroke-linecap="round" opacity="0.86"/>'
            f'<polygon points="-2.5,-1.75 1.5,0 -2.5,1.75" fill="{arrow_color}" opacity="0.92" '
            f'transform="translate({tx:.1f},{ty:.1f}) rotate({deg})"/>'
            f'</g>'
        )
    return (
        f'<svg class="flow-arrows-svg" viewBox="0 0 296 210" xmlns="http://www.w3.org/2000/svg">'
        f'{"".join(svgs)}'
        f'</svg>'
    )
