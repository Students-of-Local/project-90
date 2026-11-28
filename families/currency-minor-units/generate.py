#!/usr/bin/env python3
"""Deterministic generator for currency-minor-units (ISO 4217:2015 + SIX List One 2026-09-17)."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    DATA_DIR,
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "currency-minor-units"
SOURCE_URL = "https://www.six-group.com/dam/download/financial-information/data-center/iso-currrency/lists/list-one.xml"
SOURCE_VERSION = "ISO 4217:2015; SIX List One Pblshd=2026-09-17"
STANDARD_REF = "ISO 4217:2015; SIX List One"
LICENSE_STR = "MIT (synthetic generator; derived factual ISO 4217 minor-unit exponents)"

# Mix of 0-decimal (JPY, KRW, VND, CLP), 2-decimal (USD, EUR, GBP, CAD, CHF, AUD, MXN), 3-decimal (KWD, BHD, OMR, JOD, TND)
CCY_POOL = [
    ("USD", "$", "us"), ("EUR", "€", "eu"), ("GBP", "£", "us"), ("CAD", "CA$", "us"),
    ("AUD", "A$", "us"), ("CHF", "CHF ", "eu"), ("JPY", "¥", "zero"), ("KRW", "₩", "zero"),
    ("VND", "₫", "zero"), ("CLP", "CLP ", "zero"), ("KWD", "KWD ", "three"),
    ("BHD", "BHD ", "three"), ("OMR", "OMR ", "three"), ("JOD", "JOD ", "three"),
    ("TND", "TND ", "three"), ("INR", "₹", "us"), ("PLN", "PLN ", "eu"), ("SEK", "SEK ", "eu"),
]
DOCS = ["Invoice", "Receipt", "PO", "Expense", "Fee", "Wire", "Quote"]


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    table = json.loads((DATA_DIR / "iso4217-minor-units.json").read_text(encoding="utf-8"))["currencies"]
    inc_target = max(2, round(count * 0.08))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        code, sym, style = rng.choice(CCY_POOL)
        exp_dec = table[code]["minor_units"]
        whole = rng.randint(1, 25000)
        if exp_dec == 0:
            minor = whole
            amt_txt = f"{sym}{whole:,}" if rng.random() < 0.7 else f"{code} {whole:,}"
            diff = "medium"
        elif exp_dec == 3:
            frac = rng.choice([rng.randint(0, 999), rng.randint(1, 9) * 100, rng.randint(1, 99) * 10])
            minor = whole * 1000 + frac
            if frac % 100 == 0 and rng.random() < 0.45:
                amt_txt = f"{code} {whole:,}.{frac // 100}"
            else:
                amt_txt = f"{code} {whole:,}.{frac:03d}"
            diff = "hard"
        else:
            frac = rng.randint(0, 99)
            minor = whole * 100 + frac
            if style == "eu" and rng.random() < 0.6:
                whole_eu = f"{whole:,}".replace(",", ".")
                amt_txt = f"{sym}{whole_eu},{frac:02d}"
                diff = "hard"
            else:
                amt_txt = f"{sym}{whole:,}.{frac:02d}"
                diff = "easy"

        ref = f"{rng.choice(DOCS)} #{rng.randint(1000, 99999)}"
        inp = {"context": f"{ref} total {amt_txt} ({code})", "amount_text": amt_txt, "currency_hint": code}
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
                expected={"currency": code, "minor_units": minor},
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
        ref = f"{rng.choice(DOCS)} #{rng.randint(1000, 99999)}"
        mode = rng.choice(["bare_dollar_no_hint", "missing_amount", "missing_both"])
        if mode == "bare_dollar_no_hint":
            # Bare "$" with no country/currency hint -> send-back missing currency_hint!
            amt = f"${rng.randint(10, 9999)}.{rng.randint(0, 99):02d}"
            inp = {"context": f"{ref} total {amt}", "amount_text": amt}
            missing = ["currency_hint"]
        elif mode == "missing_amount":
            c = rng.choice(["USD", "EUR", "JPY", "KWD"])
            inp = {"context": f"{ref} ({c}) amount blank", "currency_hint": c}
            missing = ["amount_text"]
        else:
            inp = {"context": f"{ref} blank"}
            missing = ["amount_text", "currency_hint"]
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
