#!/usr/bin/env python3
"""
slice_sheet.py — Clean white cutouts + grid-slice step sheets & character sheets for Bếp Pháp.
"""

from __future__ import annotations

import argparse
import json
from collections import deque
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent


def get_assets_root(volume: str = "vol-01") -> Path:
    vol_id = "vol-01" if volume in ("vol-01", "v1", "") else volume
    return ROOT / "assets" / "volumes" / vol_id


def floodfill_transparent(im: Image.Image, white_thresh: int = 238) -> Image.Image:
    """Flood-fill connected near-white background from edges -> transparent alpha=0."""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()

    def is_bg(r: int, g: int, b: int) -> bool:
        return r >= white_thresh and g >= white_thresh and b >= white_thresh and (max(r, g, b) - min(r, g, b)) <= 22

    visited = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if is_bg(r, g, b):
                idx = y * w + x
                if not visited[idx]:
                    visited[idx] = 1
                    q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, _ = px[x, y]
            if is_bg(r, g, b):
                idx = y * w + x
                if not visited[idx]:
                    visited[idx] = 1
                    q.append((x, y))

    while q:
        cx, cy = q.popleft()
        px[cx, cy] = (255, 255, 255, 0)
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx]:
                    r, g, b, _ = px[nx, ny]
                    if is_bg(r, g, b):
                        visited[idx] = 1
                        q.append((nx, ny))

    for y in range(1, h - 1):
        for x in range(1, w - 1):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            if r >= 232 and g >= 232 and b >= 232:
                has_t = any(px[nx, ny][3] == 0 for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))
                if has_t:
                    px[x, y] = (r, g, b, 90)
    return im


def trim_transparent(im: Image.Image, pad: int = 8) -> Image.Image:
    bbox = im.getbbox()
    if not bbox:
        return im
    x0, y0, x1, y1 = bbox
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(im.width, x1 + pad)
    y1 = min(im.height, y1 + pad)
    return im.crop((x0, y0, x1, y1))


def find_grid_cuts(im: Image.Image, cols: int, rows: int) -> tuple[list[int], list[int], dict]:
    """Find whitespace gutters near uniform split positions so tiles are never clipped."""
    rgb = im.convert("RGB")
    w, h = rgb.size
    px = rgb.load()

    def col_dark_count(x: int) -> int:
        return sum(1 for y in range(0, h, 2) if min(px[x, y]) < 228)

    def row_dark_count(y: int) -> int:
        return sum(1 for x in range(0, w, 2) if min(px[x, y]) < 228)

    x_cuts = [0]
    qa = {"col_dark": [], "row_dark": []}
    for c in range(1, cols):
        nom = int(round(w * c / cols))
        lo, hi = max(1, nom - int(w * 0.085)), min(w - 2, nom + int(w * 0.085))
        best_x = min(range(lo, hi + 1), key=lambda x: (col_dark_count(x), abs(x - nom)))
        qa["col_dark"].append(col_dark_count(best_x))
        x_cuts.append(best_x)
    x_cuts.append(w)

    y_cuts = [0]
    for r in range(1, rows):
        nom = int(round(h * r / rows))
        lo, hi = max(1, nom - int(h * 0.085)), min(h - 2, nom + int(h * 0.085))
        best_y = min(range(lo, hi + 1), key=lambda y: (row_dark_count(y), abs(y - nom)))
        qa["row_dark"].append(row_dark_count(best_y))
        y_cuts.append(best_y)
    y_cuts.append(h)

    return x_cuts, y_cuts, qa


def slice_grid(
    src_path: Path,
    out_paths: list[Path],
    cols: int,
    rows: int,
    white_thresh: int = 240,
    pad: int = 6,
) -> dict:
    im = Image.open(src_path).convert("RGBA")
    x_cuts, y_cuts, qa = find_grid_cuts(im, cols, rows)
    results = []
    idx = 0
    for r in range(rows):
        for c in range(cols):
            if idx >= len(out_paths):
                break
            cell = im.crop((x_cuts[c], y_cuts[r], x_cuts[c + 1], y_cuts[r + 1]))
            clean = trim_transparent(floodfill_transparent(cell, white_thresh=white_thresh), pad=pad)
            out_paths[idx].parent.mkdir(parents=True, exist_ok=True)
            clean.save(out_paths[idx], "PNG")
            results.append({"file": str(out_paths[idx].relative_to(ROOT)), "size": list(clean.size)})
            idx += 1
    return {"cut_qa": qa, "tiles": results}


def process_recipe(slug: str, volume: str = "vol-01") -> dict:
    rec_dir = get_assets_root(volume) / "recipes" / slug
    info = {}
    hero = rec_dir / "hero.png"
    if hero.exists():
        im = Image.open(hero)
        cutout = trim_transparent(floodfill_transparent(im, white_thresh=238), pad=8)
        out_hero = rec_dir / "hero_cutout.png"
        cutout.save(out_hero, "PNG")
        info["hero_cutout"] = list(cutout.size)

    steps_sheet = rec_dir / "steps_sheet.png"
    if steps_sheet.exists():
        step_outs = [rec_dir / "steps" / f"step_{i}.png" for i in range(1, 7)]
        info["steps"] = slice_grid(steps_sheet, step_outs, cols=3, rows=2, white_thresh=240, pad=6)
    return info


def process_shared() -> dict:
    sh_dir = ROOT / "assets" / "shared"
    res = {}

    m_sheet = sh_dir / "mentors_sheet.png"
    if m_sheet.exists():
        res["mentors"] = slice_grid(
            m_sheet,
            [
                sh_dir / "chef_henri_paris.png",
                sh_dir / "madame_claire_normandie.png",
                sh_dir / "monsieur_paul_lyon.png",
                sh_dir / "tante_margaux_bordeaux.png",
                sh_dir / "mamie_solange_provence.png",
            ],
            cols=5,
            rows=1,
            white_thresh=238,
            pad=8,
        )

    l_sheet = sh_dir / "minh_accent_sheet.png"
    if l_sheet.exists():
        res["minh_accent"] = slice_grid(
            l_sheet,
            [
                sh_dir / "minh_smile.png",
                sh_dir / "minh_wow.png",
                sh_dir / "bouquet_garni_accent.png",
            ],
            cols=3,
            rows=1,
            white_thresh=238,
            pad=8,
        )

    p_sheet = sh_dir / "pantry_sheet.png"
    if p_sheet.exists():
        res["pantry"] = slice_grid(
            p_sheet,
            [
                sh_dir / "pantry_butter_dairy.png",
                sh_dir / "pantry_herbs_bouquet.png",
                sh_dir / "pantry_aromatics_spices.png",
                sh_dir / "pantry_wines_vinegars.png",
                sh_dir / "pantry_condiments_fats.png",
                sh_dir / "pantry_flours_patisserie.png",
            ],
            cols=3,
            rows=2,
            white_thresh=238,
            pad=8,
        )

    s_sheet = sh_dir / "seasons_produce_sheet.png"
    if s_sheet.exists():
        res["seasons"] = slice_grid(
            s_sheet,
            [
                sh_dir / "season_spring.png",
                sh_dir / "season_summer.png",
                sh_dir / "season_autumn.png",
                sh_dir / "season_winter.png",
            ],
            cols=4,
            rows=1,
            white_thresh=238,
            pad=8,
        )

    return res


def process_cover(volume: str = "vol-01") -> dict:
    cov_dir = get_assets_root(volume) / "cover"
    hero = cov_dir / "book_cover_hero.png"
    if not hero.exists():
        return {}
    im = Image.open(hero)
    cutout = trim_transparent(floodfill_transparent(im, white_thresh=240), pad=10)
    out = cov_dir / "cover_hero_cutout.png"
    cutout.save(out, "PNG")
    return {"cover_hero_cutout": list(cutout.size)}


def process_hero_pack(
    src_path: Path, volume: str, slugs: list[str], cols: int = 3, rows: int = 2, white_thresh: int = 240, pad: int = 8
) -> dict:
    """Slice a multi-dish hero grid (e.g. 3x2 = 6 heroes) into hero.png + transparent hero_cutout.png."""
    if len(slugs) > cols * rows:
        raise ValueError(f"Got {len(slugs)} slugs for {cols}x{rows} grid (max {cols * rows})")
    assets_root = get_assets_root(volume)
    im = Image.open(src_path).convert("RGBA")
    x_cuts, y_cuts, cut_qa = find_grid_cuts(im, cols, rows)
    items = []
    idx = 0
    for r in range(rows):
        for c in range(cols):
            if idx >= len(slugs):
                break
            slug = slugs[idx]
            rec_dir = assets_root / "recipes" / slug
            rec_dir.mkdir(parents=True, exist_ok=True)
            cell = im.crop((x_cuts[c], y_cuts[r], x_cuts[c + 1], y_cuts[r + 1]))
            raw_hero = rec_dir / "hero.png"
            cell.convert("RGB").save(raw_hero, "PNG")
            cutout = trim_transparent(floodfill_transparent(cell, white_thresh=white_thresh), pad=pad)
            out_cut = rec_dir / "hero_cutout.png"
            cutout.save(out_cut, "PNG")
            items.append({"slug": slug, "hero": str(raw_hero.relative_to(ROOT)), "cutout": str(out_cut.relative_to(ROOT)), "size": list(cutout.size)})
            idx += 1
    return {"cut_qa": cut_qa, "items": items}


def process_steps_pack(
    src_path: Path, volume: str, slugs: list[str], cols: int = 3, rows: int = 4, white_thresh: int = 240, pad: int = 8
) -> dict:
    """Slice a multi-recipe 3x4 dual steps pack (rows 1-2 -> slug[0], rows 3-4 -> slug[1]) into steps/step_1..6.png."""
    if rows % 2 != 0 or cols != 3:
        raise ValueError("steps-pack requires cols=3 and even rows (2 rows per recipe, e.g. rows=4 for 2 recipes)")
    max_recipes = rows // 2
    if len(slugs) > max_recipes:
        raise ValueError(f"Got {len(slugs)} slugs for {cols}x{rows} steps-pack (max {max_recipes} recipes)")
    assets_root = get_assets_root(volume)
    im = Image.open(src_path).convert("RGBA")
    x_cuts, y_cuts, cut_qa = find_grid_cuts(im, cols, rows)
    items = []
    for rec_idx, slug in enumerate(slugs):
        rec_dir = assets_root / "recipes" / slug
        steps_dir = rec_dir / "steps"
        steps_dir.mkdir(parents=True, exist_ok=True)
        r_start = rec_idx * 2
        sheet_crop = im.crop((0, y_cuts[r_start], im.width, y_cuts[r_start + 2]))
        sheet_path = rec_dir / "steps_sheet.png"
        sheet_crop.convert("RGB").save(sheet_path, "PNG")
        saved = []
        step_num = 1
        for r in (r_start, r_start + 1):
            for c in range(cols):
                cell = im.crop((x_cuts[c], y_cuts[r], x_cuts[c + 1], y_cuts[r + 1]))
                clean = trim_transparent(floodfill_transparent(cell, white_thresh=white_thresh), pad=pad)
                out_p = steps_dir / f"step_{step_num}.png"
                clean.save(out_p, "PNG")
                saved.append(str(out_p.relative_to(ROOT)))
                step_num += 1
        items.append({"slug": slug, "sheet": str(sheet_path.relative_to(ROOT)), "steps": saved})
    return {"cut_qa": cut_qa, "items": items}


def main():
    parser = argparse.ArgumentParser(description="Clean backgrounds & slice illustration sheets for Bếp Pháp")
    parser.add_argument("--volume", default="vol-01")
    parser.add_argument("--recipe", help="Process single recipe slug")
    parser.add_argument("--cover", action="store_true")
    parser.add_argument("--shared", action="store_true")
    parser.add_argument("--all-recipes", action="store_true")
    parser.add_argument("--hero-pack", help="Composite grid image containing multiple dishes (e.g. 3x2 = 6 heroes)")
    parser.add_argument("--steps-pack", help="Dual-recipe 3x4 steps grid image (12 cells = 2 recipes x 6 steps)")
    parser.add_argument("--slugs", help="Comma-separated recipe slugs in left-to-right, top-to-bottom order")
    parser.add_argument("--cols", type=int, default=3)
    parser.add_argument("--rows", type=int)
    args = parser.parse_args()

    report = {}
    if args.hero_pack:
        if not args.slugs:
            parser.error("--hero-pack requires --slugs s1,s2,...")
        slug_list = [s.strip() for s in args.slugs.split(",") if s.strip()]
        report["hero_pack"] = process_hero_pack(
            Path(args.hero_pack), args.volume, slug_list, cols=args.cols, rows=args.rows or 2
        )
    if args.steps_pack:
        if not args.slugs:
            parser.error("--steps-pack requires --slugs s1,s2")
        slug_list = [s.strip() for s in args.slugs.split(",") if s.strip()]
        report["steps_pack"] = process_steps_pack(
            Path(args.steps_pack), args.volume, slug_list, cols=args.cols, rows=args.rows or 4
        )
    if args.shared:
        report["shared"] = process_shared()
    if args.cover:
        report[f"cover_{args.volume}"] = process_cover(args.volume)
    if args.recipe:
        report[args.recipe] = process_recipe(args.recipe, volume=args.volume)
    if args.all_recipes:
        rec_root = get_assets_root(args.volume) / "recipes"
        if rec_root.exists():
            for d in sorted(rec_root.iterdir()):
                if d.is_dir():
                    report[d.name] = process_recipe(d.name, volume=args.volume)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
