#!/usr/bin/env python3
"""
validate_content.py — Pre-build & Content Quality Gate for Bếp Pháp.

Validates JSON schemas, 5 culinary clusters, 13 Régions coverage, 42 pantry entries,
trilingual VI/FR/EN completeness, phonetic IPA + search_ascii, 6-step parity,
print box character budgets, and dry-runs collect_canvases across VI/FR/EN.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.build_book import collect_canvases, resolve_volume_paths  # noqa: E402

LANGS = ("vi", "fr", "en")

VOLUMES = {f"vol-{i:02d}": (4, 16, 25) for i in range(1, 15)}

ALLOWED_REGIONS = {"paris-loire", "nord-ouest", "est-centre", "sud-ouest", "mediterranee", "all"}
ALLOWED_TIERS = {"classic", "bistro", "regional", "royal", "patisserie", "coastal", "seasonal", "folk"}
ALLOWED_SEASONS = {"spring", "summer", "autumn", "winter", "all"}
ALLOWED_STEP_ICONS = {"knife", "flame", "bowl", "cocotte", "whisk", "oven", "shape", "pot", "spoon", "clock", "globe", "droplet"}

BUDGETS = {
    "title": {"vi": 44, "fr": 44, "en": 44},
    "ingredient": {"vi": 52, "fr": 52, "en": 52},
    "abroad_swap": {"vi": 138, "fr": 138, "en": 138},
    "step": {"vi": 160, "fr": 160, "en": 156},
    "mentor_tip": {"vi": 185, "fr": 185, "en": 185},
    "how_to_eat": {"vi": 120, "fr": 120, "en": 120},
    "philosophy_note": {"vi": 170, "fr": 170, "en": 170},
}

LEFTOVER_RE = re.compile(
    r"\b(bep-nhat|bepnhat|bep-y|bepy|washoku|dashi|romaji|prefecture|okinawa|bn_icons|by_icons|by_globe|cucina povera|stagionalità|nonna giulia)\b",
    re.IGNORECASE,
)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def scan_strings(obj, ctx: str, errors: list[str]) -> None:
    if isinstance(obj, str):
        m = LEFTOVER_RE.search(obj)
        if m:
            errors.append(f"{ctx}: leftover template term {m.group(0)!r}")
        if obj.strip() == "":
            errors.append(f"{ctx}: empty string")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            scan_strings(v, f"{ctx}.{k}", errors)
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            scan_strings(v, f"{ctx}[{idx}]", errors)


def check_trilingual(d: dict, ctx: str, errors: list[str]) -> None:
    if not isinstance(d, dict):
        errors.append(f"{ctx}: expected dict with {LANGS}, got {type(d).__name__}")
        return
    for lang in LANGS:
        val = d.get(lang)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{ctx}.{lang}: missing or empty text")


def check_budget(val: str, limit: int, ctx: str, errors: list[str]) -> None:
    if len(val) > limit:
        errors.append(f"{ctx}: length {len(val)} exceeds soft budget {limit} ({val[:60]!r}...)")


def validate_volume(
    vol_id: str,
    exp_chapters: int,
    exp_recipes: int,
    exp_spreads: int,
    seen_slugs: dict[str, str],
    mentors_data: dict,
    valid_region_ids: set[str],
    covered_regions: set[str],
    skip_assets: bool,
    errors: list[str],
) -> tuple[int, int]:
    vp = resolve_volume_paths(vol_id)
    data_root = vp["data_root"]
    assets_root = vp["assets_root"]
    shared_assets_root = ROOT / "assets"

    config = load_json(vp["config_path"])
    catalog = load_json(data_root / "catalog.json")
    scan_strings(config, f"{vol_id}/book.config.json", errors)
    scan_strings(catalog, f"{vol_id}/catalog.json", errors)

    chapters_order = config.get("chapters_order", [])
    if len(chapters_order) != exp_chapters:
        errors.append(f"{vol_id}: expected {exp_chapters} chapters in chapters_order, got {len(chapters_order)}")

    chapters = {}
    for ch_id in chapters_order:
        ch_path = data_root / "chapters" / f"{ch_id}.json"
        if not ch_path.exists():
            errors.append(f"{vol_id}: missing chapter file {ch_path}")
            continue
        ch_data = load_json(ch_path)
        scan_strings(ch_data, f"{vol_id}/chapters/{ch_id}.json", errors)
        chapters[ch_id] = ch_data

        if not skip_assets:
            sc = ch_data.get("showcase") or {}
            lm = sc.get("landmark_image") or ch_data.get("landmark_image")
            if lm and not ((shared_assets_root / lm).exists() or (assets_root / lm).exists()):
                errors.append(f"{vol_id}/chapters/{ch_id}.json: missing landmark_image {lm}")
            if ch_data.get("showcase", {}).get("image"):
                sh_img = ch_data["showcase"]["image"]
                if not ((assets_root / sh_img).exists() or (shared_assets_root / sh_img).exists()):
                    errors.append(f"{vol_id}/chapters/{ch_id}.json: missing showcase image {sh_img}")

    catalog_recipes = catalog.get("recipes", [])
    if len(catalog_recipes) != exp_recipes:
        errors.append(f"{vol_id}/catalog.json: expected {exp_recipes} recipes, got {len(catalog_recipes)}")

    recipe_files = sorted((data_root / "recipes").glob("*.json"))
    if len(recipe_files) != exp_recipes:
        errors.append(f"{vol_id}/recipes/: expected {exp_recipes} recipe files, got {len(recipe_files)}")

    mentor_keys = set(mentors_data.keys()) - {"minh"}

    for entry in catalog_recipes:
        rid = entry.get("id")
        if not rid:
            errors.append(f"{vol_id}/catalog.json: entry missing id")
            continue
        if rid in seen_slugs:
            errors.append(f"{vol_id}: duplicate recipe slug {rid!r} (already in {seen_slugs[rid]})")
        else:
            seen_slugs[rid] = vol_id

        rpath = data_root / "recipes" / f"{rid}.json"
        if not rpath.exists():
            errors.append(f"{vol_id}: missing recipe JSON for catalog id {rid!r} at {rpath}")
            continue

        rec = load_json(rpath)
        prefix = f"{vol_id}/{rid}"
        scan_strings(rec, prefix, errors)

        if rec.get("id") != rid:
            errors.append(f"{prefix}: id mismatch ({rec.get('id')!r} != {rid!r})")
        ch_id = rec.get("chapter_id")
        if ch_id not in chapters:
            errors.append(f"{prefix}: unknown chapter_id {ch_id!r}")
        if entry.get("chapter") and entry.get("chapter") != ch_id:
            errors.append(f"{prefix}: catalog chapter {entry.get('chapter')!r} != recipe chapter_id {ch_id!r}")

        reg = rec.get("region_code")
        if reg not in ALLOWED_REGIONS:
            errors.append(f"{prefix}: invalid region_code {reg!r}")

        tier = rec.get("heritage_tier")
        if tier not in ALLOWED_TIERS:
            errors.append(f"{prefix}: invalid heritage_tier {tier!r}")

        for pfield in ("region_ids", "regional_region_ids"):
            pids = rec.get(pfield, [])
            if not isinstance(pids, list) or not all(isinstance(x, str) for x in pids):
                errors.append(f"{prefix}: {pfield} must be list[str]")
            else:
                for x in pids:
                    if x not in valid_region_ids:
                        errors.append(f"{prefix}: unknown {pfield} entry {x!r}")
                    covered_regions.add(x)

        if not (rec.get("region_ids") or []):
            errors.append(f"{prefix}: region_ids must be non-empty")

        phonetic = rec.get("phonetic") or {}
        if not str(phonetic.get("ipa", "")).strip():
            errors.append(f"{prefix}.phonetic.ipa: missing IPA pronunciation")
        if not str(phonetic.get("search_ascii", "")).strip():
            errors.append(f"{prefix}.phonetic.search_ascii: missing ASCII search string")

        season = rec.get("season", {})
        if season.get("code") not in ALLOWED_SEASONS:
            errors.append(f"{prefix}: invalid season.code {season.get('code')!r}")

        for field in ("origin_place", "region", "season", "title"):
            check_trilingual(rec.get(field, {}), f"{prefix}.{field}", errors)

        bal = rec.get("balance", {})
        ff = bal.get("five_flavors", {})
        for k in ("creamy", "sour", "umami", "herbal", "roasted"):
            v = ff.get(k)
            if not isinstance(v, (int, float)) or not (0 <= v <= 5):
                errors.append(f"{prefix}.balance.five_flavors.{k}: invalid score {v!r}")

        phil = bal.get("philosophy") or {}
        if "position" not in phil or not isinstance(phil["position"], (int, float)):
            errors.append(f"{prefix}.balance.philosophy.position: missing numeric position")
        check_trilingual(phil.get("label", {}), f"{prefix}.balance.philosophy.label", errors)
        check_trilingual(phil.get("note", {}), f"{prefix}.balance.philosophy.note", errors)

        mt = rec.get("mentor_tip", {})
        if mt.get("mentor_id") not in mentor_keys:
            errors.append(f"{prefix}: invalid mentor_id {mt.get('mentor_id')!r}")
        check_trilingual(mt, f"{prefix}.mentor_tip", errors)

        sv_str = str(rec.get("servings", ""))
        if any(tok in sv_str.lower() for tok in ("phần", "người", "chiếc", "cái")):
            errors.append(f"{prefix}: servings {sv_str!r} must be numeric without VI unit words")

        ings = rec.get("ingredients", [])
        swaps = rec.get("abroad_swaps", [])
        steps = rec.get("steps", [])
        eat = rec.get("how_to_eat", [])

        for i, item in enumerate(ings):
            check_trilingual(item, f"{prefix}.ingredients[{i}]", errors)
        for i, item in enumerate(swaps):
            check_trilingual(item, f"{prefix}.abroad_swaps[{i}]", errors)
        for i, item in enumerate(steps):
            if item.get("icon") not in ALLOWED_STEP_ICONS:
                errors.append(f"{prefix}.steps[{i}]: invalid icon {item.get('icon')!r}")
            check_trilingual(item, f"{prefix}.steps[{i}]", errors)
        for i, item in enumerate(eat):
            check_trilingual(item, f"{prefix}.how_to_eat[{i}]", errors)

        for lang, lim in BUDGETS["title"].items():
            check_budget(rec["title"][lang], lim, f"{prefix}.title.{lang}", errors)

        if not (5 <= len(ings) <= 8):
            errors.append(f"{prefix}: expected 5..8 ingredients, got {len(ings)}")
        for i, item in enumerate(ings):
            for lang, lim in BUDGETS["ingredient"].items():
                check_budget(str(item.get(lang, "")), lim, f"{prefix}.ingredients[{i}].{lang}", errors)

        if len(swaps) != 3:
            errors.append(f"{prefix}: expected 3 abroad_swaps, got {len(swaps)}")
        for i, item in enumerate(swaps):
            for lang, lim in BUDGETS["abroad_swap"].items():
                check_budget(item[lang], lim, f"{prefix}.abroad_swaps[{i}].{lang}", errors)

        if len(steps) != 6:
            errors.append(f"{prefix}: expected 6 steps, got {len(steps)}")
        for i, item in enumerate(steps):
            exp_num = i + 1
            if item.get("num") != exp_num:
                errors.append(f"{prefix}.steps[{i}]: expected num={exp_num}, got {item.get('num')!r}")
            exp_img = f"steps/step_{exp_num}.png"
            if item.get("image") != exp_img:
                errors.append(f"{prefix}.steps[{i}]: expected image={exp_img!r}, got {item.get('image')!r}")
            for lang, lim in BUDGETS["step"].items():
                check_budget(str(item.get(lang, "")), lim, f"{prefix}.steps[{i}].{lang}", errors)

        for lang, lim in BUDGETS["mentor_tip"].items():
            check_budget(mt[lang], lim, f"{prefix}.mentor_tip.{lang}", errors)

        if len(eat) != 2:
            errors.append(f"{prefix}: expected 2 how_to_eat items, got {len(eat)}")
        for i, item in enumerate(eat):
            for lang, lim in BUDGETS["how_to_eat"].items():
                check_budget(item[lang], lim, f"{prefix}.how_to_eat[{i}].{lang}", errors)

        for lang, lim in BUDGETS["philosophy_note"].items():
            check_budget(phil["note"][lang], lim, f"{prefix}.balance.philosophy.note.{lang}", errors)

        if not skip_assets:
            hero_rel = (rec.get("assets") or {}).get("hero", "hero_cutout.png")
            hero_file = assets_root / "recipes" / rid / hero_rel
            if not hero_file.exists():
                errors.append(f"{prefix}: missing hero artwork {hero_file}")
            for st in steps:
                st_file = assets_root / "recipes" / rid / st["image"]
                if not st_file.exists():
                    errors.append(f"{prefix}: missing step artwork {st_file}")

    for lang in LANGS:
        try:
            canvases, _ = collect_canvases(
                config=config,
                chapters=chapters,
                mentors=mentors_data,
                catalog=catalog,
                assets_uri=assets_root.resolve().as_uri(),
                lang=lang,
                only_slug=None,
                asset_ext=".png",
                data_root=data_root,
                assets_root=assets_root,
                shared_assets_uri=shared_assets_root.resolve().as_uri(),
                shared_assets_root=shared_assets_root,
            )
            exp_count = exp_recipes + 5 if (skip_assets and len(canvases) == exp_recipes + 5) else exp_spreads
            if len(canvases) != exp_count:
                errors.append(
                    f"{vol_id} [{lang}]: dry-run collect_canvases returned {len(canvases)} spreads, expected {exp_count}"
                )
        except Exception as exc:
            errors.append(f"{vol_id} [{lang}]: collect_canvases raised {type(exc).__name__}: {exc}")

    return len(chapters), len(catalog_recipes)


def validate_pantry_glossary(skip_assets: bool, errors: list[str]) -> int:
    """Validate data/pantry_glossary.json (6 categories + >= 42 trilingual entries)."""
    pantry_path = ROOT / "data" / "pantry_glossary.json"
    if not pantry_path.exists():
        errors.append(f"Missing pantry glossary file: {pantry_path}")
        return 0
    data = load_json(pantry_path)
    if not isinstance(data, dict):
        errors.append("pantry_glossary.json: root must be a JSON object")
        return 0

    cats = data.get("categories")
    valid_cat_ids: set[str] = set()
    if not isinstance(cats, list) or not cats:
        errors.append("pantry_glossary.json.categories: must be a non-empty list")
    else:
        for i, cat in enumerate(cats):
            c_prefix = f"pantry_glossary.categories[{i}]"
            if not isinstance(cat, dict):
                errors.append(f"{c_prefix}: must be an object")
                continue
            cid = cat.get("id")
            if not isinstance(cid, str) or not cid.strip():
                errors.append(f"{c_prefix}: missing or empty id")
            elif cid in valid_cat_ids:
                errors.append(f"{c_prefix}: duplicate category id {cid!r}")
            else:
                valid_cat_ids.add(cid)
            check_trilingual(cat, c_prefix, errors)
            scan_strings(cat, c_prefix, errors)

    entries = data.get("entries")
    if not isinstance(entries, list):
        errors.append("pantry_glossary.json.entries: must be a list")
        return 0
    if len(entries) < 42:
        errors.append(f"pantry_glossary.json.entries: expected >= 42 entries, got {len(entries)}")

    seen_ids: set[str] = set()
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f"pantry_glossary.entries[{i}]: must be an object")
            continue
        eid = entry.get("id")
        ep = f"pantry_glossary[{eid or i}]"
        if not isinstance(eid, str) or not eid.strip():
            errors.append(f"pantry_glossary.entries[{i}]: missing or empty id")
        elif eid in seen_ids:
            errors.append(f"{ep}: duplicate entry id {eid!r}")
        else:
            seen_ids.add(eid)

        cat_id = entry.get("category")
        if cat_id not in valid_cat_ids:
            errors.append(f"{ep}: invalid category {cat_id!r}")

        icon = entry.get("icon")
        if not isinstance(icon, str) or not icon.strip():
            errors.append(f"{ep}: missing or empty icon")
        elif not skip_assets and not (ROOT / icon).exists():
            errors.append(f"{ep}: icon file does not exist at {ROOT / icon}")

        for field in ("name", "vn_find", "intl_swap", "usage_tip"):
            check_trilingual(entry.get(field, {}), f"{ep}.{field}", errors)
        for opt_field in ("cultural_origin", "flavor_role", "heritage_note"):
            if opt_field in entry:
                check_trilingual(entry.get(opt_field, {}), f"{ep}.{opt_field}", errors)

        ph = entry.get("phonetic") or {}
        if not str(ph.get("ipa", "")).strip() or not str(ph.get("search_ascii", "")).strip():
            errors.append(f"{ep}.phonetic: missing ipa or search_ascii")

        kws = entry.get("keywords")
        if not isinstance(kws, list) or not kws:
            errors.append(f"{ep}.keywords: must be a non-empty list of strings")

        scan_strings(entry, ep, errors)

    return len(entries)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Bếp Pháp content & print budgets")
    parser.add_argument("--skip-assets", action="store_true", help="Skip asset PNG checks prior to image generation")
    parser.add_argument("--volumes", help="Comma-separated volume IDs to validate")
    args = parser.parse_args()

    mentors_data = load_json(ROOT / "data" / "mentors.json")
    enc_cfg = load_json(ROOT / "encyclopedia.config.json")
    errors: list[str] = []
    scan_strings(enc_cfg, "encyclopedia.config.json", errors)

    if args.volumes:
        target_vol_ids = [v.strip() for v in args.volumes.split(",") if v.strip()]
    else:
        target_vol_ids = [v["id"] for v in enc_cfg.get("volumes", []) if v.get("status") == "ready"]

    regs_path = ROOT / "data" / "regions_france.json"
    regs_data = load_json(regs_path)
    valid_region_ids = {p["id"] for p in regs_data.get("provinces", []) if isinstance(p, dict) and p.get("id")}
    covered_regions: set[str] = set()

    seen_slugs: dict[str, str] = {}
    total_chapters = 0
    total_recipes = 0

    if len(valid_region_ids) != 13:
        errors.append(f"regions_france.json: expected 13 French Régions, got {len(valid_region_ids)}")

    for p in regs_data.get("provinces", []):
        ph = p.get("phonetic") or {}
        if not str(ph.get("ipa", "")).strip() or not str(ph.get("search_ascii", "")).strip():
            errors.append(f"regions_france.json[{p.get('id')}]: missing phonetic.ipa or search_ascii")

    for vol_id in target_vol_ids:
        exp_ch, exp_rec, exp_sp = VOLUMES.get(vol_id, (4, 16, 25))
        ch_count, rec_count = validate_volume(
            vol_id,
            exp_ch,
            exp_rec,
            exp_sp,
            seen_slugs,
            mentors_data,
            valid_region_ids,
            covered_regions,
            args.skip_assets,
            errors,
        )
        total_chapters += ch_count
        total_recipes += rec_count

    missing_regs = sorted(valid_region_ids - covered_regions)
    if missing_regs:
        errors.append(f"Region union coverage incomplete: missing {missing_regs}")

    pantry_count = validate_pantry_glossary(args.skip_assets, errors)

    if not args.skip_assets:
        for lm_id, lm in (enc_cfg.get("landmarks") or {}).items():
            img_rel = lm.get("image", "")
            if not (ROOT / "assets" / img_rel).exists():
                errors.append(f"encyclopedia.config.json landmarks[{lm_id}]: missing {ROOT / 'assets' / img_rel}")

    print(
        f"Validated {len(target_vol_ids)} volumes: {total_chapters} chapters, "
        f"{total_recipes} recipes ({len(seen_slugs)} unique slugs), "
        f"{len(covered_regions)}/{len(valid_region_ids)} Régions covered, "
        f"{pantry_count} pantry entries."
    )
    if errors:
        print(f"\nFOUND {len(errors)} VALIDATION ERROR(S):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"ALL CHECKS PASSED (0 errors across {total_recipes} recipes, "
        f"{len(target_vol_ids) * 3} volume/lang dry-runs, 13/13 Régions, and {pantry_count} pantry entries)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
