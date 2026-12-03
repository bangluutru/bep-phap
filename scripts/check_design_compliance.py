#!/usr/bin/env python3
"""
check_design_compliance.py — Automated design-system & security lint for Bếp Pháp.

Verifies:
  1. Required Paris-Provence palette tokens (#1E1C22, #F6F1E7, #7F2232, #233D5E, #C99936, #4A6B54)
  2. Icon hygiene (0 OS emojis in templates/scripts/rendered output, shared/bp_icons.js)
  3. Zero squircles (`corner-shape: squircle` forbidden; circular arc radii only)
  4. Zero leftover sibling-kitchen identifiers (bep-y, bep-nhat, washoku, romaji, by_icons, etc.)
  5. Modern Web Guidance invariants (`overscroll-behavior: contain`, `aria-current`, `font-size-adjust: from-font`)
  6. Consistent localStorage key (`bp_globe_spin_speed`)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA70-\U0001FAFF"
    "\u2600-\u27BF"
    "]+"
)

LEFTOVER_RE = re.compile(
    r"\b(bep-nhat|bepnhat|bep-y|bepy|washoku|dashi|romaji|prefecture|okinawa|bn_icons|bn_globe|by_icons|by_globe|cucina povera|stagionalità)\b",
    re.IGNORECASE,
)


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    check_files: list[Path] = []
    for sub in ("templates", "scripts"):
        d = ROOT / sub
        if d.exists():
            for p in d.rglob("*"):
                if p.is_file() and p.suffix in (".py", ".js", ".css", ".html", ".json"):
                    if p.name == "check_design_compliance.py" or "vendor" in p.parts:
                        continue
                    check_files.append(p)

    book_css = ROOT / "templates" / "styles" / "book.css"
    if not book_css.exists():
        errors.append("Missing templates/styles/book.css")
    else:
        btxt = book_css.read_text(encoding="utf-8")
        for tok in ("#EDE4D4", "#F6F1E7", "#7F2232", "#4A6B54", "Playfair Display", "Be Vietnam Pro"):
            if tok not in btxt:
                errors.append(f"templates/styles/book.css: missing expected token {tok!r}")

    icons_js = ROOT / "templates" / "shared" / "bp_icons.js"
    if not icons_js.exists():
        errors.append("Missing templates/shared/bp_icons.js")

    comm_js = ROOT / "templates" / "community" / "community.js"
    comm_css = ROOT / "templates" / "community" / "community.css"
    webbook_py = ROOT / "scripts" / "build_webbook.py"

    for p in check_files:
        txt = p.read_text(encoding="utf-8", errors="ignore")
        rel = p.relative_to(ROOT)
        for idx, line in enumerate(txt.splitlines(), 1):
            if EMOJI_RE.search(line):
                errors.append(f"{rel}:{idx}: raw OS emoji found ({EMOJI_RE.search(line).group(0)!r})")
            if "squircle" in line.lower():
                errors.append(f"{rel}:{idx}: forbidden corner-shape: squircle")
            if p.name != "validate_content.py":
                m = LEFTOVER_RE.search(line)
                if m:
                    errors.append(f"{rel}:{idx}: leftover reference {m.group(0)!r}")

    if comm_js.exists():
        cjs = comm_js.read_text(encoding="utf-8")
        if "bp_globe_spin_speed" not in cjs:
            errors.append("templates/community/community.js: missing bp_globe_spin_speed key")
        if "bep-phap-community-api.bangluutru.workers.dev" not in cjs:
            errors.append("templates/community/community.js: missing Bếp Pháp worker API endpoint")

    if comm_css.exists():
        ccss = comm_css.read_text(encoding="utf-8")
        if "overscroll-behavior: contain" not in ccss:
            warnings.append("templates/community/community.css: missing overscroll-behavior: contain on modals")

    if webbook_py.exists():
        wtxt = webbook_py.read_text(encoding="utf-8")
        for req in (
            "#1E1C22",
            "#F6F1E7",
            "#7F2232",
            "#233D5E",
            "#C99936",
            "#4A6B54",
            "bp_icons.js",
            "aria-current",
            "font-size-adjust: from-font",
            "overscroll-behavior: contain",
        ):
            if req not in wtxt:
                errors.append(f"scripts/build_webbook.py: missing required design/a11y token {req!r}")

    out_idx = ROOT / "output" / "webbook" / "index.html"
    if out_idx.exists():
        htxt = out_idx.read_text(encoding="utf-8", errors="ignore")
        if EMOJI_RE.search(htxt):
            errors.append("output/webbook/index.html: raw OS emoji rendered in HTML")
        if "squircle" in htxt.lower():
            errors.append("output/webbook/index.html: squircle rendered in CSS")
        m = LEFTOVER_RE.search(htxt)
        if m:
            errors.append(f"output/webbook/index.html: leftover reference {m.group(0)!r}")
        for req in ("#1E1C22", "#F6F1E7", "#7F2232", "#233D5E", "#C99936", "#4A6B54", "bp_icons.js", "data-prov-id"):
            if req not in htxt:
                errors.append(f"output/webbook/index.html: missing expected {req!r}")
        for tok in ("viewport-fit=cover", "apple-touch-icon", "og:image"):
            if tok not in htxt:
                errors.append(f"output/webbook/index.html: missing <head> meta/link {tok!r}")
    else:
        warnings.append("output/webbook/index.html not built yet (run build_webbook.py for HTML audit)")

    for w in warnings:
        print(f"WARN: {w}")
    if errors:
        print(f"\nDESIGN COMPLIANCE FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print(f"DESIGN COMPLIANCE PASSED: checked {len(check_files)} source files + outputs (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
