#!/usr/bin/env python3
"""Deterministic generator for csv-rfc4180-serialize (RFC 4180 §2)."""
from __future__ import annotations

import importlib.util
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

_spec = importlib.util.spec_from_file_location("_csv_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
serialize_rfc4180 = _chk.serialize_rfc4180

FAMILY_ID = "csv-rfc4180-serialize"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc4180"
SOURCE_VERSION = "RFC 4180 §2 (October 2005)"
STANDARD_REF = "RFC 4180 §2"
LICENSE_STR = "MIT (synthetic generator)"

ITEMS = ["Widget", "Bracket", "Valve", "Sensor", "Adapter", "Module", "Cable", "Gasket"]
ADJS = ["Pro", "Heavy", "Mini", "Steel", "Flex", "Ultra", "Std"]
CITIES = ["Erie, PA", "Austin, TX", "Boston, MA", "Denver, CO", "Boise, ID", "Omaha, NE"]
NOTES = [
    'Say "OK" on arrival',
    'Box 12" wide',
    'Line 1\nLine 2',
    'Fragile, handle gently',
    'Standard pack',
    'Size "M", blue',
    'Note:\nCheck seal',
    'No special handling',
]


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.06))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    cols = ["sku", "title", "origin", "notes", "qty"]
    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        n_recs = rng.choice([2, 3, 4])
        recs: list[dict[str, Any]] = []
        has_nl = False
        has_q = False
        for _ in range(n_recs):
            sku = f"SKU-{rng.randint(1000, 99999)}"
            title = f"{rng.choice(ADJS)} {rng.choice(ITEMS)}"
            if rng.random() < 0.3:
                title += f' ({rng.randint(2, 12)}")'
                has_q = True
            origin = rng.choice(CITIES) if rng.random() < 0.65 else rng.choice(["Pittsburgh", "Cleveland", "Buffalo"])
            note = rng.choice(NOTES)
            if "\n" in note:
                has_nl = True
            if '"' in note:
                has_q = True
            recs.append({"sku": sku, "title": title, "origin": origin, "notes": note, "qty": rng.randint(1, 500)})
        exp = serialize_rfc4180(cols, recs)
        inp = {"context": f"Export batch #{rng.randint(100, 99999)}", "columns": cols, "records": recs}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if (has_nl and has_q) else ("medium" if (has_nl or has_q) else "easy")
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=exp,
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
        bid = rng.randint(100, 99999)
        mode = rng.choice(["missing_cols", "missing_recs", "missing_both"])
        if mode == "missing_cols":
            inp = {"context": f"Export #{bid}", "records": [{"sku": f"SKU-{bid}", "qty": 3}]}
            missing = ["columns"]
        elif mode == "missing_recs":
            inp = {"context": f"Export #{bid}", "columns": ["sku", "qty"]}
            missing = ["records"]
        else:
            inp = {"context": f"Export #{bid} empty"}
            missing = ["columns", "records"]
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
