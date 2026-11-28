#!/usr/bin/env python3
"""Deterministic generator for country-code-normalize (ISO 3166-1:2020 via pycountry==26.2.16)."""
from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

import pycountry

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "country-code-normalize"
SOURCE_URL = "https://www.iso.org/standard/72482.html"
SOURCE_VERSION = "ISO 3166-1:2020; pycountry==26.2.16 (Debian iso-codes)"
STANDARD_REF = "ISO 3166-1:2020"
LICENSE_STR = "MIT (synthetic generator) + pycountry LGPL-2.1"

# Documented unambiguous real-world variants (also documented in families/README.md)
VARIANT_TO_ALPHA2: dict[str, str] = {
    "UK": "GB",
    "United Kingdom": "GB",
    "Great Britain": "GB",
    "Britain": "GB",
    "USA": "US",
    "U.S.A.": "US",
    "United States of America": "US",
    "Holland": "NL",
    "The Netherlands": "NL",
    "Ivory Coast": "CI",
    "Côte d'Ivoire": "CI",
    "Cote d'Ivoire": "CI",
    "Czech Republic": "CZ",
    "Czechia": "CZ",
    "South Korea": "KR",
    "Republic of Korea": "KR",
    "North Korea": "KP",
    "Turkey": "TR",
    "Türkiye": "TR",
    "Burma": "MM",
    "Myanmar": "MM",
    "Swaziland": "SZ",
    "Eswatini": "SZ",
    "Cape Verde": "CV",
    "Cabo Verde": "CV",
    "East Timor": "TL",
    "Timor-Leste": "TL",
    "Macedonia": "MK",
    "North Macedonia": "MK",
    "Russia": "RU",
    "Vietnam": "VN",
    "Laos": "LA",
    "Bolivia": "BO",
    "Venezuela": "VE",
    "Tanzania": "TZ",
    "Moldova": "MD",
    "Taiwan": "TW",
    "Iran": "IR",
    "Syria": "SY",
    "UAE": "AE",
    "U.A.E.": "AE",
    "DR Congo": "CD",
    "DRC": "CD",
    "Republic of the Congo": "CG",
    "Vatican": "VA",
    "Vatican City": "VA",
    "Micronesia": "FM",
    "Brunei": "BN",
}
FORMS = ["Customs", "ShipTo", "KYC", "TaxForm", "Vendor", "Origin"]


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.08))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    all_countries_full = sorted(list(pycountry.countries), key=lambda c: c.alpha_2)
    variant_items_full = sorted(VARIANT_TO_ALPHA2.items())
    if split == "sealed":
        all_countries = [c for idx, c in enumerate(all_countries_full) if idx % 3 == 0]
        variant_items = [v for idx, v in enumerate(variant_items_full) if idx % 3 == 0]
    else:
        all_countries = [c for idx, c in enumerate(all_countries_full) if idx % 3 != 0]
        variant_items = [v for idx, v in enumerate(variant_items_full) if idx % 3 != 0]

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        use_variant = rng.random() < 0.55
        if use_variant:
            shown, a2 = rng.choice(variant_items)
            c = pycountry.countries.get(alpha_2=a2)
            diff = "hard" if shown in {"UK", "Holland", "Ivory Coast", "Burma", "Swaziland", "Macedonia", "DR Congo", "Turkey"} else "medium"
        else:
            c = rng.choice(all_countries)
            shown = getattr(c, "common_name", None) if (hasattr(c, "common_name") and rng.random() < 0.4) else c.name
            diff = "easy"
        if c is None:
            continue
        ref = f"{rng.choice(['Parcel', 'Docket', 'Filing', 'Manifest', 'Import', 'Export'] if split == 'sealed' else FORMS)} #{rng.randint(1000, 99999)}"
        phrase = rng.choice([f"Ship {shown}", f"Territory: {shown}", f"Filed: {shown}"] if split == "sealed" else [f"Destination: {shown}", f"Origin country {shown}", f"Registered in {shown}"])
        inp = {"context": f"{ref} — {phrase}", "country_text": shown, "standard": "iso3166_1"}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected={"alpha2": c.alpha_2, "alpha3": c.alpha_3, "numeric": c.numeric},
                incomplete=False,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    inc_added = 0
    attempts = 0
    while inc_added < inc_target and attempts < count * 20:
        attempts += 1
        ref = f"{rng.choice(FORMS)} #{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_country", "missing_std", "missing_both"])
        if mode == "missing_country":
            inp = {"context": f"{ref} country blank", "standard": "iso3166_1"}
            missing = ["country_text"]
        elif mode == "missing_std":
            shown, _ = rng.choice(variant_items)
            inp = {"context": f"{ref} origin {shown}", "country_text": shown}
            missing = ["standard"]
        else:
            inp = {"context": f"{ref} empty"}
            missing = ["country_text", "standard"]
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        inc_added += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=make_sendback_expected(missing),
                incomplete=True,
                difficulty="hard",
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    rng.shuffle(rows)
    for i, r in enumerate(rows, start=1):
        r["id"] = f"{FAMILY_ID}-{split}-{i:04d}"
    return rows
