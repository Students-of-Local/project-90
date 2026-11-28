#!/usr/bin/env python3
"""Deterministic generator for pan-luhn-validate-mask (synthetic PANs only)."""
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

FAMILY_ID = "pan-luhn-validate-mask"
SOURCE_URL = "https://www.iso.org/standard/70484.html"
SOURCE_VERSION = "ISO/IEC 7812-1:2017; PCI DSS v4.0.1 Req 3.4.1"
STANDARD_REF = "ISO/IEC 7812-1:2017; PCI DSS v4.0.1 Req 3.4.1"
LICENSE_STR = "MIT (synthetic generator; non-real synthetic PANs)"

# Generic non-issuer synthetic 6-digit test prefixes (never real customer cards)
SYNTH_PREFIXES = ["400000", "411111", "424242", "510000", "550000", "370000", "601100", "650000"]
LABELS = ["POS", "Txn", "Charge", "Refund", "Auth", "Batch", "Slip"]


def _luhn_check_digit(body: str) -> str:
    total = 0
    for idx, ch in enumerate(reversed(body)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - (total % 10)) % 10)


def _format_card(rng: random.Random, digits: str) -> str:
    style = rng.choice(["space4", "dash4", "plain", "amex"])
    if style == "space4" and len(digits) == 16:
        return f"{digits[:4]} {digits[4:8]} {digits[8:12]} {digits[12:]}"
    if style == "dash4" and len(digits) == 16:
        return f"{digits[:4]}-{digits[4:8]}-{digits[8:12]}-{digits[12:]}"
    if style == "amex" and len(digits) == 15:
        return f"{digits[:4]} {digits[4:10]} {digits[10:]}"
    return digits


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
    while len(rows) < complete_target and attempts < count * 40:
        attempts += 1
        prefix = rng.choice(SYNTH_PREFIXES)
        total_len = 15 if prefix.startswith("37") else rng.choice([16, 16, 16, 13, 19])
        mid = "".join(str(rng.randint(0, 9)) for _ in range(total_len - len(prefix) - 1))
        body = prefix + mid
        cd = _luhn_check_digit(body)
        want_valid = rng.random() < 0.65
        if want_valid:
            pan = body + cd
        else:
            bad_cd = str((int(cd) + rng.randint(1, 9)) % 10)
            pan = body + bad_cd
        shown = _format_card(rng, pan)
        masked = f"{pan[:6]}{'*' * (len(pan) - 10)}{pan[-4:]}"
        ref = f"{rng.choice(LABELS)} #{rng.randint(1000, 99999)}"
        inp = {"context": f"{ref} card {shown}", "card_text": shown, "mask_policy": "first6_last4"}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if total_len != 16 else ("medium" if not want_valid else "easy")
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected={"valid_luhn": want_valid, "masked": masked},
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
        ref = f"{rng.choice(LABELS)} #{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_policy", "missing_card", "missing_both"])
        if mode == "missing_policy":
            prefix = rng.choice(SYNTH_PREFIXES)
            body = prefix + "".join(str(rng.randint(0, 9)) for _ in range(9))
            pan = body + _luhn_check_digit(body)
            inp = {"context": f"{ref} card {pan}", "card_text": pan}
            missing = ["mask_policy"]
        elif mode == "missing_card":
            inp = {"context": f"{ref} card redacted", "mask_policy": "first6_last4"}
            missing = ["card_text"]
        else:
            inp = {"context": f"{ref} empty"}
            missing = ["card_text", "mask_policy"]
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
