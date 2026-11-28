#!/usr/bin/env python3
"""Deterministic generator for e164-phone-normalize (ITU-T E.164 02/26; phonenumbers==9.0.44; synthetic numbers)."""
from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

import phonenumbers
from phonenumbers import PhoneNumberFormat, PhoneNumberType

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "e164-phone-normalize"
SOURCE_URL = "https://www.itu.int/rec/T-REC-E.164"
SOURCE_VERSION = "ITU-T E.164 (02/2026); phonenumbers==9.0.44"
STANDARD_REF = "ITU-T E.164 (02/2026)"
LICENSE_STR = "MIT (synthetic generator) + phonenumbers Apache-2.0 (synthetic random numbers)"

REGIONS = ["US", "GB", "DE", "FR", "CA", "AU", "JP", "IT", "ES", "NL", "BR", "IN"]
SIGS = ["Direct:", "Desk:", "Tel.", "Mobile:", "Call:", "Office:"]


def _synth_valid_number(rng: random.Random, region: str) -> phonenumbers.PhoneNumber | None:
    """Mutate trailing digits of libphonenumber example numbers into synthetic valid numbers."""
    ptype = rng.choice([PhoneNumberType.FIXED_LINE, PhoneNumberType.MOBILE])
    ex = phonenumbers.example_number_for_type(region, ptype)
    if ex is None:
        ex = phonenumbers.example_number(region)
    if ex is None:
        return None
    nsn = str(ex.national_number)
    # Keep prefix (area/mobile code) and randomize last 4 digits (avoiding 0000)
    keep = max(2, len(nsn) - 4)
    for _ in range(15):
        cand_nsn = nsn[:keep] + "".join(str(rng.randint(0, 9)) for _ in range(len(nsn) - keep))
        try:
            num = phonenumbers.parse(cand_nsn, region)
            if phonenumbers.is_valid_number(num) and phonenumbers.is_valid_number_for_region(num, region):
                return num
        except Exception:
            continue
    return ex if phonenumbers.is_valid_number(ex) else None


def _messy_format(rng: random.Random, num: phonenumbers.PhoneNumber) -> tuple[str, str]:
    style = rng.choice(["national", "dots", "intl_00", "spaces", "ext_noise"])
    nat = phonenumbers.format_number(num, PhoneNumberFormat.NATIONAL)
    if style == "national":
        return nat, "easy"
    if style == "dots":
        return nat.replace("-", ".").replace(" ", ".").replace("(", "").replace(")", ""), "medium"
    if style == "intl_00":
        intl = phonenumbers.format_number(num, PhoneNumberFormat.INTERNATIONAL)
        return "00" + intl[1:], "hard"
    if style == "spaces":
        return nat.replace("-", " "), "easy"
    return f"{nat} (ask for desk {rng.randint(1, 9)})", "hard"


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
        region = rng.choice(REGIONS)
        num = _synth_valid_number(rng, region)
        if num is None:
            continue
        e164 = phonenumbers.format_number(num, PhoneNumberFormat.E164)
        shown, diff = _messy_format(rng, num)
        ctx = f"{rng.choice(SIGS)} {shown} [{region}]"
        inp = {"context": ctx, "number": shown, "country": region}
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
                expected=e164,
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
        mode = rng.choice(["missing_country", "missing_number", "missing_both"])
        rid = rng.randint(100, 9999)
        if mode == "missing_country":
            # National-format number with no '+' and no country context
            num = _synth_valid_number(rng, rng.choice(["US", "GB", "DE", "FR"]))
            if num is None:
                continue
            shown = phonenumbers.format_number(num, PhoneNumberFormat.NATIONAL)
            inp = {"context": f"Contact #{rid} {shown}", "number": shown}
            missing = ["country"]
        elif mode == "missing_number":
            reg = rng.choice(REGIONS)
            inp = {"context": f"Contact #{rid} ({reg}) phone blank", "country": reg}
            missing = ["number"]
        else:
            inp = {"context": f"Contact #{rid} no phone"}
            missing = ["country", "number"]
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
