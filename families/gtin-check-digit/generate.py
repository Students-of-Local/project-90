#!/usr/bin/env python3
"""Deterministic generator for gtin-check-digit (GS1 General Specifications v26.0.0)."""
from __future__ import annotations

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

FAMILY_ID = "gtin-check-digit"
SOURCE_URL = "https://ref.gs1.org/standards/genspecs/"
SOURCE_VERSION = "GS1 General Specifications v26.0.0 (Jan 2026)"
STANDARD_REF = "GS1 General Specifications v26.0.0 §7.9"
LICENSE_STR = "MIT (synthetic generator)"

TYPES = [("UPC-A", 12), ("EAN-13", 13), ("GTIN-14", 14), ("GTIN-8", 8)]
ITEMS = ["SKU", "Pallet", "Carton", "Item", "Case", "Scan"]


def _gs1_cd(body: str) -> int:
    total = sum(int(ch) * (3 if i % 2 == 0 else 1) for i, ch in enumerate(reversed(body)))
    return (10 - (total % 10)) % 10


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

    attempts = 0
    while len(rows) < complete_target and attempts < count * 40:
        attempts += 1
        btype, length = rng.choice(TYPES)
        body = "".join(str(rng.randint(0, 9)) for _ in range(length - 1))
        cd = _gs1_cd(body)
        is_valid = rng.random() < 0.65
        shown_cd = cd if is_valid else (cd + rng.randint(1, 9)) % 10
        barcode = body + str(shown_cd)
        gtin14 = (body + str(cd)).zfill(14)
        ref = f"{rng.choice(ITEMS)}-{rng.randint(1000, 99999)}"
        inp = {"context": f"{ref} {btype} {barcode}", "barcode": barcode, "barcode_type": btype}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if (not is_valid and length == 14) else ("medium" if not is_valid else "easy")
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected={"gtin14": gtin14, "valid": is_valid, "check_digit": cd},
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
        ref = f"{rng.choice(ITEMS)}-{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_barcode", "missing_type", "missing_both"])
        if mode == "missing_barcode":
            bt = rng.choice([t[0] for t in TYPES])
            inp = {"context": f"{ref} {bt} unreadable", "barcode_type": bt}
            missing = ["barcode"]
        elif mode == "missing_type":
            body = "".join(str(rng.randint(0, 9)) for _ in range(11))
            bc = body + str(_gs1_cd(body))
            inp = {"context": f"{ref} code {bc}", "barcode": bc}
            missing = ["barcode_type"]
        else:
            inp = {"context": f"{ref} empty"}
            missing = ["barcode", "barcode_type"]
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
