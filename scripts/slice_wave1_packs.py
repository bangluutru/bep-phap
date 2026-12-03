#!/usr/bin/env python3
"""
slice_wave1_packs.py — Multi-dish pack slicer & QA checker for Wave 1 (Vol 1 & Vol 2) of Bếp Pháp.

Processes:
  - Shared sheets (mentors_sheet.png, minh_accent_sheet.png, pantry_sheet.png, seasons_produce_sheet.png)
  - 2 Volume covers (assets/volumes/vol-01/cover/book_cover_hero.png, vol-02/cover/book_cover_hero.png)
  - 6 Hero Packs in assets/packs/ (4x 3x2 grids + 2x 2x2 grids = 32 hero dishes)
  - 16 Dual-Steps Packs in assets/packs/ (3x4 portrait grids = 32 recipes x 6 steps = 192 tiles)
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

HERO_PACKS = [
    ("vol01_heroes_01.png", "vol-01", 3, 2, [
        "soupe-a-l-oignon-gratinee", "croque-monsieur-bechamel", "steak-frites-sauce-bearnaise",
        "saumon-poche-sauce-veloute", "boeuf-bourguignon", "coq-au-vin",
    ]),
    ("vol01_heroes_02.png", "vol-01", 3, 2, [
        "pot-au-feu", "blanquette-de-veau", "ratatouille-provencale",
        "quiche-lorraine", "poulet-roti-au-beurre-thym", "gratin-dauphinois",
    ]),
    ("vol01_heroes_03.png", "vol-01", 2, 2, [
        "baguette-de-tradition", "croissant-au-beurre",
        "creme-brulee-vanille", "mousse-au-chocolat",
    ]),
    ("vol02_heroes_01.png", "vol-02", 3, 2, [
        "carbonnade-flamande", "poulet-vallee-d-auge", "galette-bretonne-complete",
        "poisson-beurre-blanc-nantais", "tarte-tatin-sologne", "flammekueche-alsacienne",
    ]),
    ("vol02_heroes_02.png", "vol-02", 3, 2, [
        "escargots-de-bourgogne", "tartiflette-savoyarde", "confit-de-canard-sarladaise",
        "poulet-basquaise", "cassoulet-de-toulouse", "canele-de-bordeaux",
    ]),
    ("vol02_heroes_03.png", "vol-02", 2, 2, [
        "bouillabaisse-de-marseille", "salade-nicoise",
        "veau-aux-olives-corse", "fiadone-corse",
    ]),
]

STEPS_PACKS = [
    ("vol01_steps_01.png", "vol-01", ["soupe-a-l-oignon-gratinee", "croque-monsieur-bechamel"]),
    ("vol01_steps_02.png", "vol-01", ["steak-frites-sauce-bearnaise", "saumon-poche-sauce-veloute"]),
    ("vol01_steps_03.png", "vol-01", ["boeuf-bourguignon", "coq-au-vin"]),
    ("vol01_steps_04.png", "vol-01", ["pot-au-feu", "blanquette-de-veau"]),
    ("vol01_steps_05.png", "vol-01", ["ratatouille-provencale", "quiche-lorraine"]),
    ("vol01_steps_06.png", "vol-01", ["poulet-roti-au-beurre-thym", "gratin-dauphinois"]),
    ("vol01_steps_07.png", "vol-01", ["baguette-de-tradition", "croissant-au-beurre"]),
    ("vol01_steps_08.png", "vol-01", ["creme-brulee-vanille", "mousse-au-chocolat"]),
    ("vol02_steps_01.png", "vol-02", ["carbonnade-flamande", "poulet-vallee-d-auge"]),
    ("vol02_steps_02.png", "vol-02", ["galette-bretonne-complete", "poisson-beurre-blanc-nantais"]),
    ("vol02_steps_03.png", "vol-02", ["tarte-tatin-sologne", "flammekueche-alsacienne"]),
    ("vol02_steps_04.png", "vol-02", ["escargots-de-bourgogne", "tartiflette-savoyarde"]),
    ("vol02_steps_05.png", "vol-02", ["confit-de-canard-sarladaise", "poulet-basquaise"]),
    ("vol02_steps_06.png", "vol-02", ["cassoulet-de-toulouse", "canele-de-bordeaux"]),
    ("vol02_steps_07.png", "vol-02", ["bouillabaisse-de-marseille", "salade-nicoise"]),
    ("vol02_steps_08.png", "vol-02", ["veau-aux-olives-corse", "fiadone-corse"]),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Slice & QA Wave 1 multi-dish packs for Bếp Pháp")
    parser.add_argument("--strict", action="store_true", help="Exit 1 unless all packs exist and dark_px <= 40")
    args = parser.parse_args()

    missing = []
    warnings = []
    processed = {"shared": {}, "covers": [], "hero_packs": [], "steps_packs": []}

    sh_res = process_shared()
    processed["shared"] = sh_res
    for k, v in sh_res.items():
        qa = v.get("cut_qa", {})
        max_dark = max(qa.get("col_dark", [0]) + qa.get("row_dark", [0]))
        if max_dark > 40:
            warnings.append(f"shared/{k}: gutter dark_px max={max_dark}")

    for vol in ("vol-01", "vol-02"):
        cov = ROOT / "assets" / "volumes" / vol / "cover" / "book_cover_hero.png"
        if cov.exists():
            res = process_cover(vol)
            processed["covers"].append({"volume": vol, **res})
        else:
            missing.append(str(cov.relative_to(ROOT)))

    for fname, vol, cols, rows, slugs in HERO_PACKS:
        p = PACK_DIR / fname
        if p.exists():
            res = process_hero_pack(p, vol, slugs, cols=cols, rows=rows)
            qa = res["cut_qa"]
            max_dark = max(qa.get("col_dark", [0]) + qa.get("row_dark", [0]))
            if max_dark > 40:
                warnings.append(f"{fname}: hero pack gutter dark_px max={max_dark} (threshold 40)")
            processed["hero_packs"].append({"file": fname, "count": len(res["items"]), "max_dark_px": max_dark})
        else:
            missing.append(f"assets/packs/{fname}")

    for fname, vol, slugs in STEPS_PACKS:
        p = PACK_DIR / fname
        if p.exists():
            res = process_steps_pack(p, vol, slugs, cols=3, rows=4)
            qa = res["cut_qa"]
            max_dark = max(qa.get("col_dark", [0]) + qa.get("row_dark", [0]))
            if max_dark > 40:
                warnings.append(f"{fname}: steps pack gutter dark_px max={max_dark} (threshold 40)")
            processed["steps_packs"].append({"file": fname, "recipes": slugs, "max_dark_px": max_dark})
        else:
            missing.append(f"assets/packs/{fname}")

    report = {
        "processed_covers": len(processed["covers"]),
        "processed_hero_packs": f"{len(processed['hero_packs'])}/{len(HERO_PACKS)}",
        "processed_steps_packs": f"{len(processed['steps_packs'])}/{len(STEPS_PACKS)}",
        "missing": missing,
        "qa_warnings": warnings,
        "details": processed,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))

    if args.strict and (missing or warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
