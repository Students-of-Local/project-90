#!/usr/bin/env python3
"""Deterministic generator for isbn-10-13-convert (ISO 2108:2017)."""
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

FAMILY_ID = "isbn-10-13-convert"
SOURCE_URL = "https://www.iso.org/standard/65483.html"
SOURCE_VERSION = "ISO 2108:2017"
STANDARD_REF = "ISO 2108:2017"
LICENSE_STR = "MIT (synthetic generator)"

TAGS = ["Catalog", "Bib", "Shelf", "Acquire", "Order", "MARC"]


def _cd10(b9: str) -> str:
    rem = (11 - (sum(int(c) * (10 - i) for i, c in enumerate(b9)) % 11)) % 11
    return "X" if rem == 10 else str(rem)


def _cd13(b12: str) -> str:
    return str((10 - (sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(b12)) % 10)) % 10)


def _hyphenate(rng: random.Random, s: str) -> str:
    if len(s) == 10:
        return rng.choice([f"{s[0]}-{s[1:4]}-{s[4:9]}-{s[9]}", f"{s[0]} {s[1:5]} {s[5:9]} {s[9]}", s])
    return rng.choice([f"{s[:3]}-{s[3]}-{s[4:7]}-{s[7:12]}-{s[12]}", f"{s[:3]} {s[3:12]} {s[12]}", s])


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
        kind = rng.choices(["isbn10", "isbn13_978", "isbn13_979", "invalid"], weights=[35, 30, 15, 20])[0]
        b9 = "".join(str(rng.randint(0, 9)) for _ in range(9))
        if kind == "isbn10":
            cd10 = _cd10(b9)
            i10 = b9 + cd10
            i13 = "978" + b9 + _cd13("978" + b9)
            shown = _hyphenate(rng, i10.lower() if (cd10 == "X" and rng.random() < 0.4) else i10)
            exp = {"isbn13": i13, "isbn10": i10, "valid": True}
            diff = "hard" if cd10 == "X" else "easy"
        elif kind == "isbn13_978":
            i13 = "978" + b9 + _cd13("978" + b9)
            i10 = b9 + _cd10(b9)
            shown = _hyphenate(rng, i13)
            exp = {"isbn13": i13, "isbn10": i10, "valid": True}
            diff = "medium" if i10.endswith("X") else "easy"
        elif kind == "isbn13_979":
            # 979-prefix has NO ISBN-10 equivalent (expected isbn10: null, valid: true)
            i13 = "979" + b9 + _cd13("979" + b9)
            shown = _hyphenate(rng, i13)
            exp = {"isbn13": i13, "isbn10": None, "valid": True}
            diff = "hard"
        else:
            if rng.random() < 0.5:
                cd10 = _cd10(b9)
                bad = "0" if cd10 == "X" else str((int(cd10) + rng.randint(1, 8)) % 10)
                shown = _hyphenate(rng, b9 + bad)
            else:
                cd13 = _cd13("978" + b9)
                bad = str((int(cd13) + rng.randint(1, 9)) % 10)
                shown = _hyphenate(rng, "978" + b9 + bad)
            exp = {"isbn13": None, "isbn10": None, "valid": False}
            diff = "medium"

        ref = f"{rng.choice(TAGS)}-{rng.randint(1000, 99999)}"
        inp = {"context": f"{ref} ISBN {shown}", "isbn_text": shown, "output_mode": "unhyphenated"}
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
        ref = f"{rng.choice(TAGS)}-{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_isbn", "missing_mode", "missing_both"])
        if mode == "missing_isbn":
            inp = {"context": f"{ref} ISBN missing", "output_mode": "unhyphenated"}
            missing = ["isbn_text"]
        elif mode == "missing_mode":
            b9 = "".join(str(rng.randint(0, 9)) for _ in range(9))
            shown = "978" + b9 + _cd13("978" + b9)
            inp = {"context": f"{ref} ISBN {shown}", "isbn_text": shown}
            missing = ["output_mode"]
        else:
            inp = {"context": f"{ref} blank"}
            missing = ["isbn_text", "output_mode"]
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
