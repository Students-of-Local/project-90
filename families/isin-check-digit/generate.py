#!/usr/bin/env python3
"""Deterministic generator for isin-check-digit (ISO 6166:2021; synthetic NSIN only)."""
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

FAMILY_ID = "isin-check-digit"
SOURCE_URL = "https://www.iso.org/standard/78502.html"
SOURCE_VERSION = "ISO 6166:2021"
STANDARD_REF = "ISO 6166:2021"
LICENSE_STR = "MIT (synthetic generator; synthetic NSIN, no CUSIP data)"

# Non-CUSIP synthetic prefixes (EU/international/test codes)
PREFIXES = ["XS", "DE", "GB", "FR", "NL", "CH", "JP", "AU", "IE", "LU", "SE", "NO"]
ALNUM = "0123456789ABCDEFGHJKLMNPQRSTUVWXYZ"
DESKS = ["Trade", "Custody", "Settle", "Bond", "Equity", "Position"]


def _isin_cd(body11: str) -> str:
    expanded = "".join(str(ord(c) - 55) if c.isalpha() else c for c in body11.upper())
    total = 0
    for idx, ch in enumerate(reversed(expanded)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d = (d // 10) + (d % 10)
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
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        cc = rng.choice(PREFIXES)
        nsin = "".join(rng.choice(ALNUM) for _ in range(9))
        body11 = cc + nsin
        cd = _isin_cd(body11)
        full = body11 + cd
        kind = rng.choices(["body_11", "full_valid", "full_invalid"], weights=[35, 40, 25])[0]
        if kind == "body_11":
            shown = body11.lower() if rng.random() < 0.3 else body11
            ik = "body_11"
            valid = True
            diff = "medium"
        elif kind == "full_valid":
            shown = full.lower() if rng.random() < 0.3 else full
            ik = "full_12"
            valid = True
            diff = "easy"
        else:
            bad = str((int(cd) + rng.randint(1, 9)) % 10)
            shown = body11 + bad
            ik = "full_12"
            valid = False
            diff = "hard"

        ref = f"{rng.choice(DESKS)} #{rng.randint(1000, 99999)}"
        inp = {"context": f"{ref} ISIN {shown}", "isin_text": shown, "input_kind": ik}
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
                expected={"isin": full, "valid": valid},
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
        ref = f"{rng.choice(DESKS)} #{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_isin", "missing_kind", "missing_both"])
        if mode == "missing_isin":
            inp = {"context": f"{ref} ISIN pending", "input_kind": "full_12"}
            missing = ["isin_text"]
        elif mode == "missing_kind":
            body11 = rng.choice(PREFIXES) + "".join(rng.choice(ALNUM) for _ in range(9))
            inp = {"context": f"{ref} code {body11}", "isin_text": body11}
            missing = ["input_kind"]
        else:
            inp = {"context": f"{ref} blank"}
            missing = ["input_kind", "isin_text"]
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
