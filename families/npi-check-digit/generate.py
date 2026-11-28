#!/usr/bin/env python3
"""Deterministic generator for npi-check-digit (CMS NPI Check Digit spec, 2004; synthetic NPIs only)."""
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

FAMILY_ID = "npi-check-digit"
SOURCE_URL = "https://www.cms.gov/Regulations-and-Guidance/Administrative-Simplification/NationalProvIdentStand/Downloads/NPIcheckdigit.pdf"
SOURCE_VERSION = "CMS NPI Check Digit (Jan 23, 2004; 69 FR 3434)"
STANDARD_REF = "CMS NPI Check Digit (2004)"
LICENSE_STR = "MIT (synthetic generator; random NPIs not tied to real providers)"

CLAIMS = ["EDI-837", "CMS-1500", "Claim", "PriorAuth", "Referral", "Enroll"]


def _npi_cd(base9: str) -> str:
    total = 24
    for idx, ch in enumerate(reversed(base9)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            total += (d // 10) + (d % 10)
        else:
            total += d
    return str((10 - (total % 10)) % 10)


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
        base9 = rng.choice(["1", "2"]) + "".join(str(rng.randint(0, 9)) for _ in range(8))
        cd = _npi_cd(base9)
        full = base9 + cd
        kind = rng.choices(["base_9", "full_valid", "full_invalid"], weights=[35, 40, 25])[0]
        if kind == "base_9":
            shown, ik, valid, diff = base9, "base_9", True, "medium"
        elif kind == "full_valid":
            shown, ik, valid, diff = full, "full_10", True, "easy"
        else:
            bad = str((int(cd) + rng.randint(1, 9)) % 10)
            shown, ik, valid, diff = base9 + bad, "full_10", False, "hard"

        ref = f"{rng.choice(CLAIMS)} #{rng.randint(1000, 99999)}"
        inp = {"context": f"{ref} NPI {shown}", "npi_text": shown, "input_kind": ik}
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
                expected={"npi": full, "valid": valid},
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
        ref = f"{rng.choice(CLAIMS)} #{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_npi", "missing_kind", "missing_both"])
        if mode == "missing_npi":
            inp = {"context": f"{ref} NPI blank", "input_kind": "full_10"}
            missing = ["npi_text"]
        elif mode == "missing_kind":
            b9 = rng.choice(["1", "2"]) + "".join(str(rng.randint(0, 9)) for _ in range(8))
            inp = {"context": f"{ref} id {b9}", "npi_text": b9}
            missing = ["input_kind"]
        else:
            inp = {"context": f"{ref} missing"}
            missing = ["input_kind", "npi_text"]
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
