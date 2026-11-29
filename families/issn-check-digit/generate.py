#!/usr/bin/env python3
"""Deterministic generator for issn-check-digit (ISO 3297:2022 Annex A)."""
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

FAMILY_ID = "issn-check-digit"
SOURCE_URL = "https://www.iso.org/standard/84536.html"
SOURCE_VERSION = "ISO 3297:2022 Annex A"
STANDARD_REF = "ISO 3297:2022 Annex A"
LICENSE_STR = "MIT (synthetic generator)"

JOURNALS = ["Serial", "Journal", "Issue", "Index", "Archive", "Holdings"]


def _issn_cd(b7: str) -> str:
    rem = sum(int(c) * (8 - i) for i, c in enumerate(b7)) % 11
    if rem == 0:
        return "0"
    cd = 11 - rem
    return "X" if cd == 10 else str(cd)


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
        b7 = "".join(str(rng.randint(0, 9)) for _ in range(7))
        cd = _issn_cd(b7)
        valid = rng.random() < 0.68
        shown_cd = cd if valid else ("0" if cd == "X" else str((int(cd) + rng.randint(1, 8)) % 10))
        if rng.random() < 0.35 and shown_cd == "X":
            shown_cd_txt = "x"
        else:
            shown_cd_txt = shown_cd
        sep = rng.choice(["-", " ", "", " - "])
        prefix = rng.choice(["ISSN ", "eISSN ", "p-ISSN: ", ""])
        raw = f"{prefix}{b7[:4]}{sep}{b7[4:]}{shown_cd_txt}"
        canon = f"{b7[:4]}-{b7[4:]}{cd}"
        ref = f"{rng.choice(JOURNALS)} #{rng.randint(100, 99999)}"
        inp = {"context": f"{ref} ({raw})", "issn_text": raw, "normalize_format": "NNNN-NNNC"}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if cd == "X" else ("medium" if not valid else "easy")
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected={"issn": canon, "valid": valid, "check_digit": cd},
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
        ref = f"{rng.choice(JOURNALS)} #{rng.randint(100, 99999)}"
        mode = rng.choice(["missing_issn", "missing_fmt", "missing_both"])
        if mode == "missing_issn":
            inp = {"context": f"{ref} (none)", "normalize_format": "NNNN-NNNC"}
            missing = ["issn_text"]
        elif mode == "missing_fmt":
            b7 = "".join(str(rng.randint(0, 9)) for _ in range(7))
            raw = f"{b7[:4]}-{b7[4:]}{_issn_cd(b7)}"
            inp = {"context": f"{ref} ({raw})", "issn_text": raw}
            missing = ["normalize_format"]
        else:
            inp = {"context": f"{ref} blank"}
            missing = ["issn_text", "normalize_format"]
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
