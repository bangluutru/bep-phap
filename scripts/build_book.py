#!/usr/bin/env python3
"""
build_book.py — Modular build pipeline for Bếp Pháp (A5 Landscape Spread & A5 Print-Ready PDFs).

Usage:
  python3 scripts/build_book.py --volume vol-01 --lang vi
  python3 scripts/build_book.py --volume vol-01 --lang fr
  python3 scripts/build_book.py --volume vol-01 --lang all
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf as fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from templates.components.recipe_spread import render_recipe_canvas, wrap_spread_document
from templates.components.front_matter import (
    render_cover_title_spread,
    render_intro_spread,
    render_toc_spread,
    render_calendar_spread,
    render_pantry_herbs_spread,
    render_cultural_atlas_spread,
    render_chapter_showcase_spread,
    render_scenic_chapter_spread,
)

CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

MM_TO_PT = 72.0 / 25.4
SPREAD_W_PT = 296.0 * MM_TO_PT
SPREAD_H_PT = 210.0 * MM_TO_PT
SINGLE_W_PT = 148.0 * MM_TO_PT
SINGLE_H_PT = 210.0 * MM_TO_PT
BLEED_PT = 3.0 * MM_TO_PT

# Paris Cream RGB matching CSS --ground-cream (#EDE4D4) & cover (#F6F1E7)
CREAM_RGB = (237 / 255.0, 228 / 255.0, 212 / 255.0)
COVER_CREAM_RGB = (246 / 255.0, 241 / 255.0, 231 / 255.0)


def run_chrome_pdf(html_path: Path, pdf_path: Path):
    """Render HTML spread document to exact-size 296x210mm PDF via headless Chrome."""
    cmd = [
        CHROME_BIN,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--allow-file-access-from-files",
        "--print-to-pdf-no-header",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.resolve().as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not pdf_path.exists():
        print("Chrome PDF export failed:", res.stderr, file=sys.stderr)
        sys.exit(1)


def split_spread_to_a5_print(clean_spread_pdf: Path, out_pdf: Path, cover_page_zero: bool = True):
    """Split every 296x210mm landscape spread page into two 148x210mm A5 single pages with 3mm bleed."""
    src = fitz.open(str(clean_spread_pdf))
    out = fitz.open()
    for p_idx in range(len(src)):
        sp_rect = src[p_idx].rect
        mid_x = sp_rect.width / 2.0
        left_clip = fitz.Rect(0, 0, mid_x, sp_rect.height)
        right_clip = fitz.Rect(mid_x, 0, sp_rect.width, sp_rect.height)
        fill_col = COVER_CREAM_RGB if (cover_page_zero and p_idx == 0) else CREAM_RGB

        for half_idx, clip in enumerate((left_clip, right_clip)):
            pg = out.new_page(width=SINGLE_W_PT + 2 * BLEED_PT, height=SINGLE_H_PT + 2 * BLEED_PT)
            shape = pg.new_shape()
            shape.draw_rect(pg.rect)
            shape.finish(color=None, fill=fill_col)
            shape.commit()

            trim_rect = fitz.Rect(BLEED_PT, BLEED_PT, BLEED_PT + SINGLE_W_PT, BLEED_PT + SINGLE_H_PT)
            pg.show_pdf_page(trim_rect, src, p_idx, clip=clip)

            b_edge = 0.8
            top_strip = fitz.Rect(clip.x0, clip.y0, clip.x1, clip.y0 + b_edge)
            pg.show_pdf_page(fitz.Rect(BLEED_PT, 0, BLEED_PT + SINGLE_W_PT, BLEED_PT), src, p_idx, clip=top_strip)
            bot_strip = fitz.Rect(clip.x0, clip.y1 - b_edge, clip.x1, clip.y1)
            pg.show_pdf_page(fitz.Rect(BLEED_PT, BLEED_PT + SINGLE_H_PT, BLEED_PT + SINGLE_W_PT, SINGLE_H_PT + 2 * BLEED_PT), src, p_idx, clip=bot_strip)

            if half_idx == 0:
                left_strip = fitz.Rect(clip.x0, clip.y0, clip.x0 + b_edge, clip.y1)
                pg.show_pdf_page(fitz.Rect(0, BLEED_PT, BLEED_PT, BLEED_PT + SINGLE_H_PT), src, p_idx, clip=left_strip)
            else:
                right_strip = fitz.Rect(clip.x1 - b_edge, clip.y0, clip.x1, clip.y1)
                pg.show_pdf_page(fitz.Rect(BLEED_PT + SINGLE_W_PT, BLEED_PT, SINGLE_W_PT + 2 * BLEED_PT, BLEED_PT + SINGLE_H_PT), src, p_idx, clip=right_strip)

            pg.set_cropbox(pg.rect)
            pg.set_bleedbox(pg.rect)
            pg.set_trimbox(trim_rect)

    out.set_metadata({
        "title": "Bep Phap — French Culinary Handbook (A5 Print Ready)",
        "creator": "bep-phap build_book.py",
        "producer": "Google Chrome Headless + PyMuPDF",
    })
    out.save(str(out_pdf), garbage=3, deflate=True)


def resolve_volume_paths(volume: str) -> dict:
    """Resolve uniform config, data, assets and PDF prefix for every volume."""
    vol_id = "vol-01" if volume in ("vol-01", "v1", "") else volume
    return {
        "id": vol_id,
        "config_path": ROOT / "data" / "volumes" / vol_id / "book.config.json",
        "data_root": ROOT / "data" / "volumes" / vol_id,
        "assets_root": ROOT / "assets" / "volumes" / vol_id,
        "pdf_prefix": f"bep_phap_{vol_id.replace('-', '')}",
    }


def compute_book_pagination(
    config: dict,
    chapters: dict,
    catalog: dict,
    root: Path = ROOT,
    data_root: Path | None = None,
    assets_root: Path | None = None,
    shared_assets_root: Path | None = None,
) -> dict:
    """Compute exact page numbers for built spreads plus planned fallback."""
    d_root = data_root or (root / "data" / "volumes" / "vol-01")
    a_root = assets_root or (root / "assets" / "volumes" / "vol-01")
    s_root = shared_assets_root or (root / "assets")

    by_ch: dict[str, list[dict]] = {}
    for rec in catalog.get("recipes", []):
        by_ch.setdefault(rec["chapter"], []).append(rec)

    planned_pages: dict[str, list[int]] = {}
    p_cur = 11
    for ch_id in config["chapters_order"]:
        p_cur += 2
        for rec in by_ch.get(ch_id, []):
            planned_pages[rec["id"]] = [p_cur, p_cur + 1]
            p_cur += 2

    actual_pages: dict[str, list[int]] = {}
    chapter_pages: dict[str, list[int]] = {}
    a_cur = 11
    for ch_id in config["chapters_order"]:
        ch = chapters.get(ch_id)
        if not ch:
            continue
        sc = ch.get("showcase")
        has_sc_art = False
        if sc:
            if sc.get("style") == "scenic_gallery":
                lm = sc.get("landmark_image", "")
                has_sc_art = bool(lm and ((s_root / lm).exists() or (a_root / lm).exists()))
            elif sc.get("image"):
                has_sc_art = (a_root / sc["image"]).exists()
        if has_sc_art:
            chapter_pages[ch_id] = [a_cur, a_cur + 1]
            a_cur += 2
        for r_id in ch.get("recipes", []):
            if (d_root / "recipes" / f"{r_id}.json").exists():
                actual_pages[r_id] = [a_cur, a_cur + 1]
                a_cur += 2

    return {
        "actual_pages": actual_pages,
        "chapter_pages": chapter_pages,
        "planned_pages": planned_pages,
        "ready_ids": set(actual_pages.keys()),
    }


def collect_canvases(
    config: dict,
    chapters: dict,
    mentors: dict,
    catalog: dict,
    assets_uri: str,
    lang: str,
    only_slug: str | None,
    asset_ext: str = ".png",
    data_root: Path | None = None,
    assets_root: Path | None = None,
    shared_assets_uri: str | None = None,
    shared_assets_root: Path | None = None,
) -> tuple[list[str], bool]:
    """Assemble list of spread canvas HTML strings for a given volume & language."""
    d_root = data_root or (ROOT / "data" / "volumes" / "vol-01")
    a_root = assets_root or (ROOT / "assets" / "volumes" / "vol-01")
    s_root = shared_assets_root or (ROOT / "assets")
    s_uri = shared_assets_uri or assets_uri

    recipes_map: dict[str, dict] = {}
    for ch_id in config["chapters_order"]:
        ch = chapters.get(ch_id)
        if not ch:
            continue
        for r_id in ch.get("recipes", []):
            r_path = d_root / "recipes" / f"{r_id}.json"
            if r_path.exists():
                recipes_map[r_id] = json.loads(r_path.read_text(encoding="utf-8"))

    canvases = []
    if only_slug:
        rec_path = d_root / "recipes" / f"{only_slug}.json"
        if not rec_path.exists():
            print(f"Recipe not found: {rec_path}", file=sys.stderr)
            sys.exit(1)
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        canvases.append(
            render_recipe_canvas(
                rec, chapters[rec["chapter_id"]], mentors, 13, 14, assets_uri,
                lang=lang, asset_ext=asset_ext, shared_assets_uri=s_uri,
            )
        )
        return canvases, False

    pagination = compute_book_pagination(
        config, chapters, catalog, root=ROOT, data_root=d_root, assets_root=a_root, shared_assets_root=s_root
    )

    canvases.append(render_cover_title_spread(config, assets_uri, lang=lang, asset_ext=asset_ext, shared_assets_uri=s_uri))
    canvases.append(render_intro_spread(mentors, assets_uri, lang=lang, asset_ext=asset_ext, shared_assets_uri=s_uri, config=config))
    canvases.append(render_toc_spread(chapters, catalog, assets_uri, lang=lang, asset_ext=asset_ext, pagination=pagination, shared_assets_uri=s_uri, config=config))
    canvases.append(render_calendar_spread(catalog, assets_uri, lang=lang, asset_ext=asset_ext, pagination=pagination, shared_assets_uri=s_uri, config=config))
    if config.get("atlas_spread"):
        canvases.append(
            render_cultural_atlas_spread(
                config, chapters, pagination, assets_uri,
                shared_assets_uri=s_uri, lang=lang, asset_ext=asset_ext,
            )
        )
    else:
        canvases.append(render_pantry_herbs_spread(assets_uri, lang=lang, asset_ext=asset_ext))

    for ch_id in config["chapters_order"]:
        ch = chapters.get(ch_id)
        if not ch:
            continue
        if ch_id in pagination["chapter_pages"]:
            c_left, c_right = pagination["chapter_pages"][ch_id]
            if (ch.get("showcase") or {}).get("style") == "scenic_gallery":
                canvases.append(
                    render_scenic_chapter_spread(
                        ch, recipes_map, mentors, pagination, c_left, c_right, assets_uri,
                        shared_assets_uri=s_uri, lang=lang, asset_ext=asset_ext,
                    )
                )
            else:
                canvases.append(
                    render_chapter_showcase_spread(
                        ch, mentors, pagination, c_left, c_right, assets_uri,
                        lang=lang, asset_ext=asset_ext, shared_assets_uri=s_uri,
                    )
                )
        for r_id in ch.get("recipes", []):
            if r_id in recipes_map:
                rec = recipes_map[r_id]
                r_left, r_right = pagination["actual_pages"][r_id]
                canvases.append(
                    render_recipe_canvas(
                        rec, ch, mentors, r_left, r_right, assets_uri,
                        lang=lang, asset_ext=asset_ext, shared_assets_uri=s_uri,
                    )
                )
    return canvases, True


def main():
    parser = argparse.ArgumentParser(description="Build Bếp Pháp HTML & PDFs by volume and language")
    parser.add_argument("--volume", default="vol-01", help="Volume ID (vol-01..vol-14)")
    parser.add_argument("--only", help="Build only a single recipe slug")
    parser.add_argument("--lang", choices=["vi", "fr", "en", "all"], default="all")
    args = parser.parse_args()

    vp = resolve_volume_paths(args.volume)
    config = json.loads(vp["config_path"].read_text(encoding="utf-8"))
    mentors = json.loads((ROOT / "data" / "mentors.json").read_text(encoding="utf-8"))
    catalog = json.loads((vp["data_root"] / "catalog.json").read_text(encoding="utf-8"))

    chapters = {}
    for ch_id in config["chapters_order"]:
        ch_path = vp["data_root"] / "chapters" / f"{ch_id}.json"
        if ch_path.exists():
            chapters[ch_id] = json.loads(ch_path.read_text(encoding="utf-8"))

    fonts_uri = (ROOT / "assets" / "fonts" / "fonts.css").resolve().as_uri()
    book_css_uri = (ROOT / "templates" / "styles" / "book.css").resolve().as_uri()
    assets_uri = vp["assets_root"].resolve().as_uri()
    shared_assets_uri = (ROOT / "assets").resolve().as_uri()
    out_dir = ROOT / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    langs = ["vi", "fr", "en"] if args.lang == "all" else [args.lang]

    for lang in langs:
        canvases, has_cover = collect_canvases(
            config, chapters, mentors, catalog, assets_uri, lang, args.only,
            data_root=vp["data_root"], assets_root=vp["assets_root"],
            shared_assets_uri=shared_assets_uri, shared_assets_root=ROOT / "assets",
        )
        base_prefix = f"pilot_{args.only}_{lang}" if args.only else f"{vp['pdf_prefix']}_{lang}"

        spread_html = out_dir / f"{base_prefix}_spread.html"
        spread_pdf = out_dir / f"{base_prefix}_spread.pdf"
        spread_html.write_text(
            wrap_spread_document(canvases, fonts_uri, book_css_uri, config["title"][lang], show_spine=True, lang=lang),
            encoding="utf-8",
        )
        run_chrome_pdf(spread_html, spread_pdf)

        a5_pdf = out_dir / f"{base_prefix}_a5_print.pdf"
        with tempfile.TemporaryDirectory() as td:
            clean_html = Path(td) / "clean_spread.html"
            clean_pdf = Path(td) / "clean_spread.pdf"
            clean_html.write_text(
                wrap_spread_document(canvases, fonts_uri, book_css_uri, config["title"][lang], show_spine=False, lang=lang),
                encoding="utf-8",
            )
            run_chrome_pdf(clean_html, clean_pdf)
            split_spread_to_a5_print(clean_pdf, a5_pdf, cover_page_zero=has_cover)

        print(f"[{vp['id']}/{lang}] Spread PDF:   {spread_pdf} ({len(canvases)} spreads)")
        print(f"[{vp['id']}/{lang}] A5 Print PDF: {a5_pdf} ({len(canvases)*2} pages)")


if __name__ == "__main__":
    main()
