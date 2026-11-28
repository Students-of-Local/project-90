#!/usr/bin/env python3
"""Deterministic generator for vin-check-digit (49 CFR §565.15; ISO 3779:2009)."""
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

FAMILY_ID = "vin-check-digit"
SOURCE_URL = "https://www.ecfr.gov/current/title-49/subtitle-B/chapter-V/part-565"
SOURCE_VERSION = "49 CFR Part 565 (§565.15, eCFR 2026-11-25); ISO 3779:2009"
STANDARD_REF = "49 CFR §565.15; ISO 3779:2009"
LICENSE_STR = "MIT (synthetic generator)"

TRANSLIT = {
    "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8,
    "J": 1, "K": 2, "L": 3, "M": 4, "N": 5, "P": 7, "R": 9,
    "S": 2, "T": 3, "U": 4, "V": 5, "W": 6, "X": 7, "Y": 8, "Z": 9,
    **{str(d): d for d in range(10)},
}
WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
LEGAL = "0123456789ABCDEFGHJKLMNPRSTUVWXYZ"
WMIS = ["1FA", "1G1", "1HG", "2T1", "3VW", "4T1", "5YJ", "1C4", "1N4", "2FM"]
FORMS = ["Title", "DMV", "Fleet", "Claim", "Recall", "Intake"]


def _vin_cd(vin: str) -> str:
    total = sum(TRANSLIT[ch] * w for ch, w in zip(vin, WEIGHTS))
    rem = total % 11
    return "X" if rem == 10 else str(rem)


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

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        wmi = rng.choice(WMIS)
        vds = "".join(rng.choice(LEGAL) for _ in range(5))
        vis = "".join(rng.choice(LEGAL) for _ in range(2)) + "".join(str(rng.randint(0, 9)) for _ in range(6))
        draft = f"{wmi}{vds}0{vis}"
        cd = _vin_cd(draft)
        kind = rng.choices(["valid", "bad_cd", "forbidden_ioq"], weights=[55, 30, 15])[0]
        if kind == "valid":
            vin = f"{wmi}{vds}{cd}{vis}"
            exp = {"valid_check_digit": True, "computed_check_digit": cd}
            diff = "hard" if cd == "X" else "easy"
        elif kind == "bad_cd":
            alt = rng.choice([c for c in "0123456789X" if c != cd])
            vin = f"{wmi}{vds}{alt}{vis}"
            exp = {"valid_check_digit": False, "computed_check_digit": cd}
            diff = "medium"
        else:
            pos = rng.choice([3, 4, 5, 10, 11])
            bad_ch = rng.choice(["I", "O", "Q"])
            base = list(f"{wmi}{vds}{cd}{vis}")
            base[pos] = bad_ch
            vin = "".join(base)
            exp = {"valid_check_digit": False, "computed_check_digit": None}
            diff = "hard"

        ref = f"{rng.choice(FORMS)} #{rng.randint(1000, 99999)}"
        inp = {"context": f"{ref} VIN {vin}", "vin": vin, "region": "North_America"}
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
        ref = f"{rng.choice(FORMS)} #{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_region", "missing_vin", "missing_both"])
        if mode == "missing_region":
            wmi = rng.choice(WMIS)
            vds = "".join(rng.choice(LEGAL) for _ in range(5))
            vis = "".join(rng.choice(LEGAL) for _ in range(2)) + "".join(str(rng.randint(0, 9)) for _ in range(6))
            vin = f"{wmi}{vds}{_vin_cd(wmi+vds+'0'+vis)}{vis}"
            inp = {"context": f"{ref} VIN {vin}", "vin": vin}
            missing = ["region"]
        elif mode == "missing_vin":
            inp = {"context": f"{ref} VIN illegible", "region": "North_America"}
            missing = ["vin"]
        else:
            inp = {"context": f"{ref} blank"}
            missing = ["region", "vin"]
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
