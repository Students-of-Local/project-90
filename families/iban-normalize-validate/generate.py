#!/usr/bin/env python3
"""Deterministic generator for iban-normalize-validate (ISO 13616-1:2020 + schwifty)."""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path
from typing import Any

import schwifty
import schwifty.registry as sr

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "iban-normalize-validate"
SOURCE_URL = "https://www.iso.org/standard/81090.html"
SOURCE_VERSION = "ISO 13616-1:2020; schwifty==2026.11.4 (127 country specs)"
STANDARD_REF = "ISO 13616-1:2020; ISO/IEC 7064 MOD 97-10"
LICENSE_STR = "MIT (synthetic generator + schwifty MIT)"

COUNTRIES = [
    "DE", "GB", "FR", "ES", "IT", "NL", "BE", "AT", "CH", "IE",
    "PT", "PL", "SE", "NO", "DK", "FI", "CZ", "GR", "LU", "RO",
]
WIRES = ["Wire", "SEPA", "Payout", "Remit", "Vendor", "Treasury"]


def _random_bban_for_country(rng: random.Random, cc: str) -> str:
    spec = sr.get_iban_spec(cc)
    out: list[str] = []
    for num_s, kind in re.findall(r"(\d+)!([nac])", spec.bban_spec):
        n = int(num_s)
        if kind == "n":
            out.append("".join(rng.choice("0123456789") for _ in range(n)))
        elif kind == "a":
            out.append("".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(n)))
        else:
            out.append("".join(rng.choice("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(n)))
    return "".join(out)


def _compute_iban_check(cc: str, bban: str) -> str:
    rearranged = f"{bban}{cc}00"
    expanded = "".join(str(ord(c) - 55) if c.isalpha() else c for c in rearranged)
    cd = 98 - (int(expanded) % 97)
    return f"{cd:02d}"


def _messy_print(rng: random.Random, compact: str) -> str:
    style = rng.choice(["grouped", "lower_grouped", "mixed_dash", "compact_lower"])
    if style == "grouped":
        return " ".join(compact[i : i + 4] for i in range(0, len(compact), 4))
    if style == "lower_grouped":
        s = compact.lower()
        return " ".join(s[i : i + 4] for i in range(0, len(s), 4))
    if style == "mixed_dash":
        return "-".join(compact[i : i + 4] for i in range(0, len(compact), 4))
    return compact.lower()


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
        mode = rng.choices(["valid", "bad_checksum", "unknown_country"], weights=[65, 25, 10])[0]
        if mode == "unknown_country":
            cc = rng.choice(["ZZ", "XX", "QQ", "YY"])
            bban = "".join(rng.choice("0123456789") for _ in range(16))
            cd = _compute_iban_check(cc, bban)
            compact = f"{cc}{cd}{bban}"
            valid = False
            diff = "hard"
        else:
            cc = rng.choice(COUNTRIES)
            bban = _random_bban_for_country(rng, cc)
            cd = _compute_iban_check(cc, bban)
            if mode == "bad_checksum":
                bad = (int(cd) + rng.randint(1, 95)) % 97
                if bad == int(cd):
                    bad = (bad + 1) % 97
                compact = f"{cc}{bad:02d}{bban}"
                valid = False
                diff = "medium"
            else:
                compact = f"{cc}{cd}{bban}"
                # Cross-check with schwifty
                try:
                    ib = schwifty.IBAN(compact, allow_invalid=False)
                    if not ib.is_valid:
                        continue
                except Exception:
                    continue
                valid = True
                diff = "easy"

        shown = _messy_print(rng, compact)
        ref = f"{rng.choice(WIRES)} #{rng.randint(1000, 99999)}"
        inp = {"context": f"{ref} IBAN {shown}", "iban_text": shown, "format_mode": "electronic"}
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
                expected={"iban": compact, "country": compact[:2], "valid": valid},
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
        ref = f"{rng.choice(WIRES)} #{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_iban", "missing_mode", "missing_both"])
        if mode == "missing_iban":
            inp = {"context": f"{ref} IBAN pending", "format_mode": "electronic"}
            missing = ["iban_text"]
        elif mode == "missing_mode":
            cc = rng.choice(COUNTRIES)
            bban = _random_bban_for_country(rng, cc)
            compact = f"{cc}{_compute_iban_check(cc, bban)}{bban}"
            inp = {"context": f"{ref} IBAN {compact}", "iban_text": compact}
            missing = ["format_mode"]
        else:
            inp = {"context": f"{ref} blank"}
            missing = ["format_mode", "iban_text"]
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
