#!/usr/bin/env python3
"""
slice_wave_packs.py — Universal multi-dish pack slicer & QA checker for ANY volumes of Bếp Pháp (vol-01..vol-14).

Reads each volume's data/volumes/<vol>/catalog.json in exact chapter/recipe order and processes:
  - Volume cover: assets/volumes/<vol>/cover/book_cover_hero.png
  - 3 Hero Packs in assets/packs/:
      <volid>_heroes_01.png (3x2 = recipes 0..5)
      <volid>_heroes_02.png (3x2 = recipes 6..11)
      <volid>_heroes_03.png (2x2 = recipes 12..15)
  - 8 Dual-Steps Packs in assets/packs/:
      <volid>_steps_01.png .. <volid>_steps_08.png (3x4 = 2 recipes x 6 steps each)
  - Optional --shared: slices assets/shared/* sprite sheets.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.slice_sheet import process_cover, process_hero_pack, process_shared, process_steps_pack

PACK_DIR = ROOT / "assets" / "packs"


def load_volume_slugs(vol: str) -> list[str]:
    cat_path = ROOT / "data" / "volumes" / vol / "catalog.json"
    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    slugs = [entry["id"] for entry in cat.get("recipes", [])]
    if len(slugs) != 16:
        raise ValueError(f"{vol}: expected 16 recipes in catalog.json, got {len(slugs)}")
    return slugs


def main() -> int:
    parser = argparse.ArgumentParser(description="Universal slicer & QA checker for Bếp Pháp volume packs")
    parser.add_argument("--volumes", required=True, help="Comma-separated volume IDs, e.g. vol-03,vol-04")
    parser.add_argument("--shared", action="store_true", help="Also slice shared sprite sheets")
    parser.add_argument("--strict", action="store_true", help="Exit 1 unless all packs exist and dark_px <= 40")
    args = parser.parse_args()

    vols = [v.strip() for v in args.volumes.split(",") if v.strip()]
    missing: list[str] = []
    warnings: list[str] = []
    processed: dict = {"shared": {}, "covers": [], "hero_packs": [], "steps_packs": []}

    if args.shared:
        sh_res = process_shared()
        processed["shared"] = sh_res
        for k, v in sh_res.items():
            qa = v.get("cut_qa", {})
            max_dark = max(qa.get("col_dark", [0]) + qa.get("row_dark", [0]))
            if max_dark > 40:
                warnings.append(f"shared/{k}: gutter dark_px max={max_dark}")

    total_hero_packs = 0
    total_steps_packs = 0

    for vol in vols:
        vol_tag = vol.replace("-", "")
        slugs = load_volume_slugs(vol)

        cov = ROOT / "assets" / "volumes" / vol / "cover" / "book_cover_hero.png"
        if cov.exists():
            res = process_cover(vol)
            processed["covers"].append({"volume": vol, **res})
        else:
            missing.append(str(cov.relative_to(ROOT)))

        hero_specs = [
            (f"{vol_tag}_heroes_01.png", 3, 2, slugs[0:6]),
            (f"{vol_tag}_heroes_02.png", 3, 2, slugs[6:12]),
            (f"{vol_tag}_heroes_03.png", 2, 2, slugs[12:16]),
        ]
        total_hero_packs += len(hero_specs)
        for fname, cols, rows, hslugs in hero_specs:
            p = PACK_DIR / fname
            if p.exists():
                res = process_hero_pack(p, vol, hslugs, cols=cols, rows=rows)
                qa = res["cut_qa"]
                max_dark = max(qa.get("col_dark", [0]) + qa.get("row_dark", [0]))
                if max_dark > 40:
                    warnings.append(f"{fname}: hero pack gutter dark_px max={max_dark} (threshold 40)")
                processed["hero_packs"].append({"file": fname, "vol": vol, "count": len(res["items"]), "max_dark_px": max_dark})
            else:
                missing.append(f"assets/packs/{fname}")

        for pair_idx in range(8):
            total_steps_packs += 1
            fname = f"{vol_tag}_steps_{pair_idx + 1:02d}.png"
            pair = slugs[pair_idx * 2 : pair_idx * 2 + 2]
            p = PACK_DIR / fname
            if p.exists():
                res = process_steps_pack(p, vol, pair, cols=3, rows=4)
                qa = res["cut_qa"]
                max_dark = max(qa.get("col_dark", [0]) + qa.get("row_dark", [0]))
                if max_dark > 40:
                    warnings.append(f"{fname}: steps pack gutter dark_px max={max_dark} (threshold 40)")
                processed["steps_packs"].append({"file": fname, "vol": vol, "recipes": pair, "max_dark_px": max_dark})
            else:
                missing.append(f"assets/packs/{fname}")

    report = {
        "volumes": vols,
        "processed_covers": f"{len(processed['covers'])}/{len(vols)}",
        "processed_hero_packs": f"{len(processed['hero_packs'])}/{total_hero_packs}",
        "processed_steps_packs": f"{len(processed['steps_packs'])}/{total_steps_packs}",
        "missing": missing,
        "qa_warnings": warnings,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))

    if args.strict and (missing or warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
