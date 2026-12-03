#!/usr/bin/env python3
"""
preflight.py — Hard-Gate Print & Layout Verification for Bếp Pháp.
"""

import argparse
import json
import sys
from pathlib import Path

import pymupdf as fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa"

MM_TO_PT = 72.0 / 25.4
SPREAD_W_PT = 296.0 * MM_TO_PT
SPREAD_H_PT = 210.0 * MM_TO_PT
A5_BLEED_W_PT = 154.0 * MM_TO_PT
A5_BLEED_H_PT = 216.0 * MM_TO_PT
MARGIN_PT = 4.0 * MM_TO_PT


def check_pdf_pages_and_margins(pdf_path: Path, exp_w: float, exp_h: float, tol_pt: float = 2.0) -> list[str]:
    errs = []
    doc = fitz.open(str(pdf_path))
    if len(doc) == 0:
        return [f"{pdf_path.name}: 0 pages"]
    for i, pg in enumerate(doc):
        r = pg.rect
        if abs(r.width - exp_w) > tol_pt or abs(r.height - exp_h) > tol_pt:
            errs.append(f"{pdf_path.name} p.{i+1}: size {r.width:.1f}x{r.height:.1f}pt != expected {exp_w:.1f}x{exp_h:.1f}pt")
        pix = pg.get_pixmap(dpi=60)
        samples = pix.samples
        if len(set(samples[::47])) <= 1:
            errs.append(f"{pdf_path.name} p.{i+1}: blank page detected")
        is_a5 = abs(exp_w - A5_BLEED_W_PT) < tol_pt
        for b in pg.get_text("blocks"):
            x0, y0, x1, y1, txt = b[:5]
            if not txt.strip():
                continue
            if is_a5 and 355.0 <= y0 and y1 <= 380.0:
                if (i % 2 == 0 and x0 > 300.0 and x1 >= r.width - MARGIN_PT) or (i % 2 == 1 and x1 < 140.0 and x0 <= MARGIN_PT):
                    continue
            if x0 < MARGIN_PT or y0 < MARGIN_PT or x1 > (r.width - MARGIN_PT) or y1 > (r.height - MARGIN_PT):
                errs.append(
                    f"{pdf_path.name} p.{i+1}: text block touches unsafe edge "
                    f"[{x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f}]: {txt.strip()[:40]!r}"
                )
    return errs


def main():
    parser = argparse.ArgumentParser(description="Preflight check for Bếp Pháp PDF outputs")
    parser.add_argument("--lang", choices=["vi", "fr", "en", "all"], default="vi")
    parser.add_argument("--prefix", default="bep_phap_vol01_vi", help="Output filename prefix when running a single edition")
    args = parser.parse_args()

    QA_DIR.mkdir(parents=True, exist_ok=True)
    if args.prefix != "bep_phap_vol01_vi":
        prefixes = [args.prefix]
    elif args.lang == "all":
        prefixes = ["bep_phap_vol01_vi", "bep_phap_vol01_fr", "bep_phap_vol01_en"]
    else:
        prefixes = [f"bep_phap_vol01_{args.lang}"]

    all_errs = []
    summary = []
    for pref in prefixes:
        sp_pdf = OUT_DIR / f"{pref}_spread.pdf"
        a5_pdf = OUT_DIR / f"{pref}_a5_print.pdf"
        if not sp_pdf.exists() or not a5_pdf.exists():
            all_errs.append(f"Missing build files for {pref} (checked {sp_pdf.name}, {a5_pdf.name})")
            continue
        all_errs.extend(check_pdf_pages_and_margins(sp_pdf, SPREAD_W_PT, SPREAD_H_PT))
        all_errs.extend(check_pdf_pages_and_margins(a5_pdf, A5_BLEED_W_PT, A5_BLEED_H_PT))

        doc = fitz.open(str(sp_pdf))
        for p_idx in range(len(doc)):
            pix = doc[p_idx].get_pixmap(dpi=130)
            pix.save(str(QA_DIR / f"{pref}_spread_{p_idx+1}.png"))

        a5_doc = fitz.open(str(a5_pdf))
        summary.append({"prefix": pref, "spread_pages": len(doc), "a5_pages": len(a5_doc)})

    print(json.dumps({"summary": summary, "errors": all_errs}, ensure_ascii=False, indent=2))
    if all_errs:
        sys.exit(1)
    print("PREFLIGHT PASSED: 0 bleed/overflow/blank-page errors across all checked editions.")


if __name__ == "__main__":
    main()
