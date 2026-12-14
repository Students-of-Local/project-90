#!/usr/bin/env python3
"""Deterministic two-layer checker for the us-state-tax-router Project 90 skill.

Layer 1 (`runtime`): inspects the case input and the rendered canonical JSON. It proves the
artifact is well formed and internally consistent: exact key set, real types, a known state
code and regime, non-negative money, the effective rate at or below the marginal rate, and a
total equal to state tax plus local tax. Because runtime_reads_input is true, it also parses
the brief, recomputes the card from the six labeled facts, and compares every field.
Layer 2 (`grade`): runs Layer 1, then compares every field against the case expected value.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
HUNDRED = Decimal("100")
MAX_MONEY = Decimal("100000000")
MAX_LOCAL_RATE = Decimal("20")
CARD_KEYS = (
    "taxpayer_id",
    "state",
    "filing_status",
    "taxable_income",
    "local_rate_pct",
    "multi_state",
)
OUTPUT_KEYS = (
    "taxpayer_id",
    "state_code",
    "regime",
    "state_tax",
    "local_tax",
    "total_state_local_tax",
    "effective_state_rate_pct",
    "marginal_state_rate_pct",
    "needs_multistate_escalation",
)
REGIMES = ("no_income_tax", "flat", "progressive")
STATUSES = ("single", "mfj")

STATE_NAMES = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "DC": "District of Columbia",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}
STATE_LOOKUP = {code.casefold(): code for code in STATE_NAMES}
STATE_LOOKUP.update({name.casefold(): code for code, name in STATE_NAMES.items()})
STATE_LOOKUP.update(
    {
        "d c": "DC",
        "district of columbia": "DC",
        "washington dc": "DC",
        "washington d c": "DC",
    }
)

NO_INCOME_TAX = frozenset({"AK", "FL", "NV", "NH", "SD", "TN", "TX", "WA", "WY"})

FLAT_RATES = {
    "AZ": Decimal("0.025"),
    "CO": Decimal("0.044"),
    "GA": Decimal("0.0539"),
    "ID": Decimal("0.05695"),
    "IL": Decimal("0.0495"),
    "IN": Decimal("0.03"),
    "IA": Decimal("0.038"),
    "KY": Decimal("0.04"),
    "LA": Decimal("0.03"),
    "MI": Decimal("0.0425"),
    "MS": Decimal("0.044"),
    "NC": Decimal("0.0425"),
    "PA": Decimal("0.0307"),
    "UT": Decimal("0.0455"),
}

# Pinned 2026 progressive schedules: (upper bound of the bracket, rate), last bound open.
PROGRESSIVE_BRACKETS = {
    "CA": {
        "single": (
            (Decimal("10756"), Decimal("0.01")),
            (Decimal("25499"), Decimal("0.02")),
            (Decimal("40245"), Decimal("0.04")),
            (Decimal("55866"), Decimal("0.06")),
            (Decimal("70606"), Decimal("0.08")),
            (Decimal("360659"), Decimal("0.093")),
            (Decimal("432787"), Decimal("0.103")),
            (Decimal("721318"), Decimal("0.113")),
            (None, Decimal("0.123")),
        ),
        "mfj": (
            (Decimal("21512"), Decimal("0.01")),
            (Decimal("50998"), Decimal("0.02")),
            (Decimal("80490"), Decimal("0.04")),
            (Decimal("111732"), Decimal("0.06")),
            (Decimal("141212"), Decimal("0.08")),
            (Decimal("721318"), Decimal("0.093")),
            (Decimal("865574"), Decimal("0.103")),
            (Decimal("1442636"), Decimal("0.113")),
            (None, Decimal("0.123")),
        ),
    },
    "NY": {
        "single": (
            (Decimal("8500"), Decimal("0.04")),
            (Decimal("11700"), Decimal("0.045")),
            (Decimal("13900"), Decimal("0.0525")),
            (Decimal("80650"), Decimal("0.055")),
            (Decimal("215400"), Decimal("0.06")),
            (Decimal("1077550"), Decimal("0.0685")),
            (Decimal("5000000"), Decimal("0.0965")),
            (Decimal("25000000"), Decimal("0.103")),
            (None, Decimal("0.109")),
        ),
        "mfj": (
            (Decimal("17150"), Decimal("0.04")),
            (Decimal("23600"), Decimal("0.045")),
            (Decimal("27900"), Decimal("0.0525")),
            (Decimal("161550"), Decimal("0.055")),
            (Decimal("323200"), Decimal("0.06")),
            (Decimal("2155350"), Decimal("0.0685")),
            (Decimal("5000000"), Decimal("0.0965")),
            (Decimal("25000000"), Decimal("0.103")),
            (None, Decimal("0.109")),
        ),
    },
    "NJ": {
        "single": (
            (Decimal("20000"), Decimal("0.014")),
            (Decimal("35000"), Decimal("0.0175")),
            (Decimal("40000"), Decimal("0.035")),
            (Decimal("75000"), Decimal("0.05525")),
            (Decimal("500000"), Decimal("0.0637")),
            (Decimal("1000000"), Decimal("0.0897")),
            (None, Decimal("0.1075")),
        ),
        "mfj": (
            (Decimal("20000"), Decimal("0.014")),
            (Decimal("50000"), Decimal("0.0175")),
            (Decimal("70000"), Decimal("0.0245")),
            (Decimal("80000"), Decimal("0.035")),
            (Decimal("150000"), Decimal("0.05525")),
            (Decimal("500000"), Decimal("0.0637")),
            (Decimal("1000000"), Decimal("0.0897")),
            (None, Decimal("0.1075")),
        ),
    },
    "MA": {
        "single": (
            (Decimal("1000000"), Decimal("0.05")),
            (None, Decimal("0.09")),
        ),
        "mfj": (
            (Decimal("1000000"), Decimal("0.05")),
            (None, Decimal("0.09")),
        ),
    },
    "MD": {
        "single": (
            (Decimal("1000"), Decimal("0.02")),
            (Decimal("2000"), Decimal("0.03")),
            (Decimal("3000"), Decimal("0.04")),
            (Decimal("100000"), Decimal("0.0475")),
            (Decimal("125000"), Decimal("0.05")),
            (Decimal("150000"), Decimal("0.0525")),
            (Decimal("250000"), Decimal("0.055")),
            (None, Decimal("0.0575")),
        ),
        "mfj": (
            (Decimal("1000"), Decimal("0.02")),
            (Decimal("2000"), Decimal("0.03")),
            (Decimal("3000"), Decimal("0.04")),
            (Decimal("150000"), Decimal("0.0475")),
            (Decimal("175000"), Decimal("0.05")),
            (Decimal("225000"), Decimal("0.0525")),
            (Decimal("300000"), Decimal("0.055")),
            (None, Decimal("0.0575")),
        ),
    },
    "MN": {
        "single": (
            (Decimal("31690"), Decimal("0.0535")),
            (Decimal("104090"), Decimal("0.068")),
            (Decimal("193240"), Decimal("0.0785")),
            (None, Decimal("0.0985")),
        ),
        "mfj": (
            (Decimal("46330"), Decimal("0.0535")),
            (Decimal("184040"), Decimal("0.068")),
            (Decimal("321450"), Decimal("0.0785")),
            (None, Decimal("0.0985")),
        ),
    },
    "OH": {
        "single": (
            (Decimal("26050"), Decimal("0.0275")),
            (Decimal("100000"), Decimal("0.035")),
            (None, Decimal("0.0375")),
        ),
        "mfj": (
            (Decimal("26050"), Decimal("0.0275")),
            (Decimal("100000"), Decimal("0.035")),
            (None, Decimal("0.0375")),
        ),
    },
    "OR": {
        "single": (
            (Decimal("4300"), Decimal("0.0475")),
            (Decimal("10750"), Decimal("0.0675")),
            (Decimal("125000"), Decimal("0.0875")),
            (None, Decimal("0.099")),
        ),
        "mfj": (
            (Decimal("8600"), Decimal("0.0475")),
            (Decimal("21500"), Decimal("0.0675")),
            (Decimal("250000"), Decimal("0.0875")),
            (None, Decimal("0.099")),
        ),
    },
    "VA": {
        "single": (
            (Decimal("3000"), Decimal("0.02")),
            (Decimal("5000"), Decimal("0.03")),
            (Decimal("17000"), Decimal("0.05")),
            (None, Decimal("0.0575")),
        ),
        "mfj": (
            (Decimal("3000"), Decimal("0.02")),
            (Decimal("5000"), Decimal("0.03")),
            (Decimal("17000"), Decimal("0.05")),
            (None, Decimal("0.0575")),
        ),
    },
    "WI": {
        "single": (
            (Decimal("14320"), Decimal("0.035")),
            (Decimal("28640"), Decimal("0.044")),
            (Decimal("315310"), Decimal("0.053")),
            (None, Decimal("0.0765")),
        ),
        "mfj": (
            (Decimal("19090"), Decimal("0.035")),
            (Decimal("38190"), Decimal("0.044")),
            (Decimal("420420"), Decimal("0.053")),
            (None, Decimal("0.0765")),
        ),
    },
    "CT": {
        "single": (
            (Decimal("10000"), Decimal("0.02")),
            (Decimal("50000"), Decimal("0.045")),
            (Decimal("100000"), Decimal("0.055")),
            (Decimal("200000"), Decimal("0.06")),
            (Decimal("250000"), Decimal("0.065")),
            (Decimal("500000"), Decimal("0.069")),
            (None, Decimal("0.0699")),
        ),
        "mfj": (
            (Decimal("20000"), Decimal("0.02")),
            (Decimal("100000"), Decimal("0.045")),
            (Decimal("200000"), Decimal("0.055")),
            (Decimal("400000"), Decimal("0.06")),
            (Decimal("500000"), Decimal("0.065")),
            (Decimal("1000000"), Decimal("0.069")),
            (None, Decimal("0.0699")),
        ),
    },
    "DC": {
        "single": (
            (Decimal("10000"), Decimal("0.04")),
            (Decimal("40000"), Decimal("0.06")),
            (Decimal("60000"), Decimal("0.065")),
            (Decimal("250000"), Decimal("0.085")),
            (Decimal("500000"), Decimal("0.0925")),
            (Decimal("1000000"), Decimal("0.0975")),
            (None, Decimal("0.1075")),
        ),
        "mfj": (
            (Decimal("10000"), Decimal("0.04")),
            (Decimal("40000"), Decimal("0.06")),
            (Decimal("60000"), Decimal("0.065")),
            (Decimal("250000"), Decimal("0.085")),
            (Decimal("500000"), Decimal("0.0925")),
            (Decimal("1000000"), Decimal("0.0975")),
            (None, Decimal("0.1075")),
        ),
    },
    "ME": {
        "single": (
            (Decimal("26800"), Decimal("0.058")),
            (Decimal("63450"), Decimal("0.0675")),
            (None, Decimal("0.0715")),
        ),
        "mfj": (
            (Decimal("53600"), Decimal("0.058")),
            (Decimal("126900"), Decimal("0.0675")),
            (None, Decimal("0.0715")),
        ),
    },
    "MO": {
        "single": (
            (Decimal("1273"), Decimal("0.02")),
            (Decimal("2546"), Decimal("0.025")),
            (Decimal("3819"), Decimal("0.03")),
            (Decimal("5092"), Decimal("0.035")),
            (Decimal("6365"), Decimal("0.04")),
            (Decimal("7638"), Decimal("0.045")),
            (None, Decimal("0.0495")),
        ),
        "mfj": (
            (Decimal("1273"), Decimal("0.02")),
            (Decimal("2546"), Decimal("0.025")),
            (Decimal("3819"), Decimal("0.03")),
            (Decimal("5092"), Decimal("0.035")),
            (Decimal("6365"), Decimal("0.04")),
            (Decimal("7638"), Decimal("0.045")),
            (None, Decimal("0.0495")),
        ),
    },
    "SC": {
        "single": (
            (Decimal("3560"), Decimal("0")),
            (Decimal("17830"), Decimal("0.03")),
            (None, Decimal("0.062")),
        ),
        "mfj": (
            (Decimal("3560"), Decimal("0")),
            (Decimal("17830"), Decimal("0.03")),
            (None, Decimal("0.062")),
        ),
    },
    "VT": {
        "single": (
            (Decimal("45400"), Decimal("0.0335")),
            (Decimal("110050"), Decimal("0.066")),
            (Decimal("229550"), Decimal("0.076")),
            (None, Decimal("0.0875")),
        ),
        "mfj": (
            (Decimal("75800"), Decimal("0.0335")),
            (Decimal("183400"), Decimal("0.066")),
            (Decimal("279450"), Decimal("0.076")),
            (None, Decimal("0.0875")),
        ),
    },
    "HI": {
        "single": (
            (Decimal("2400"), Decimal("0.014")),
            (Decimal("4800"), Decimal("0.032")),
            (Decimal("9600"), Decimal("0.055")),
            (Decimal("14400"), Decimal("0.064")),
            (Decimal("19200"), Decimal("0.068")),
            (Decimal("24000"), Decimal("0.072")),
            (Decimal("36000"), Decimal("0.076")),
            (Decimal("48000"), Decimal("0.0825")),
            (Decimal("150000"), Decimal("0.09")),
            (Decimal("175000"), Decimal("0.10")),
            (None, Decimal("0.11")),
        ),
        "mfj": (
            (Decimal("4800"), Decimal("0.014")),
            (Decimal("9600"), Decimal("0.032")),
            (Decimal("19200"), Decimal("0.055")),
            (Decimal("28800"), Decimal("0.064")),
            (Decimal("38400"), Decimal("0.068")),
            (Decimal("48000"), Decimal("0.072")),
            (Decimal("72000"), Decimal("0.076")),
            (Decimal("96000"), Decimal("0.0825")),
            (Decimal("300000"), Decimal("0.09")),
            (Decimal("350000"), Decimal("0.10")),
            (None, Decimal("0.11")),
        ),
    },
}

FALLBACK_BRACKETS = {
    "single": (
        (Decimal("10000"), Decimal("0.02")),
        (Decimal("50000"), Decimal("0.04")),
        (Decimal("100000"), Decimal("0.055")),
        (None, Decimal("0.065")),
    ),
    "mfj": (
        (Decimal("10000"), Decimal("0.02")),
        (Decimal("50000"), Decimal("0.04")),
        (Decimal("100000"), Decimal("0.055")),
        (None, Decimal("0.065")),
    ),
}

BRIEF_LABELS = {
    "taxpayer id": "taxpayer_id",
    "state": "state",
    "filing status": "filing_status",
    "taxable income": "taxable_income",
    "local rate pct": "local_rate_pct",
    "multi state": "multi_state",
}
LABEL_NAMES = {
    "taxpayer_id": "Taxpayer ID",
    "state": "State",
    "filing_status": "Filing status",
    "taxable_income": "Taxable income",
    "local_rate_pct": "Local rate pct",
    "multi_state": "Multi-state",
}
FIELD_FIX = {
    "taxpayer_id": "`taxpayer_id` does not match the brief.",
    "state_code": "`state_code` does not match the state in the brief.",
    "regime": "`regime` does not match the state's pinned regime.",
    "state_tax": "`state_tax` does not follow from the brief facts.",
    "local_tax": "`local_tax` does not follow from the brief facts.",
    "total_state_local_tax": "`total_state_local_tax` does not follow from the brief facts.",
    "effective_state_rate_pct": "`effective_state_rate_pct` does not follow from the brief facts.",
    "marginal_state_rate_pct": "`marginal_state_rate_pct` does not follow from the brief facts.",
    "needs_multistate_escalation": "`needs_multistate_escalation` does not match the brief.",
}


class BriefError(ValueError):
    """The brief lacks a fact this checker needs."""


class EngineError(ValueError):
    """A fact combination the engine cannot accept."""


def normalize_state(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    key = re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()
    if not key:
        return None
    code = STATE_LOOKUP.get(key)
    if code is not None:
        return code
    compact = key.replace(" ", "")
    if len(compact) == 2:
        return STATE_LOOKUP.get(compact)
    return None


def normalize_status(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    key = value.strip().casefold()
    return key if key in STATUSES else None


def regime_for(code: str) -> tuple[str, Any]:
    if code in NO_INCOME_TAX:
        return "no_income_tax", None
    if code in FLAT_RATES:
        return "flat", FLAT_RATES[code]
    return "progressive", PROGRESSIVE_BRACKETS.get(code, FALLBACK_BRACKETS)


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _amount(value: Any, name: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise EngineError(f"`{name}` must be a non-negative dollar amount")
    text = str(value).strip().replace("$", "").replace(",", "")
    try:
        dec = Decimal(text)
    except InvalidOperation:
        raise EngineError(f"`{name}` must be a non-negative dollar amount") from None
    if not dec.is_finite() or dec < ZERO or dec > MAX_MONEY:
        raise EngineError(f"`{name}` must be a non-negative dollar amount")
    return dec.quantize(CENT, ROUND_HALF_UP)


def _rate(value: Any) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise EngineError("`local_rate_pct` must be a non-negative percent number")
    text = str(value).strip().replace("%", "").replace(",", "")
    try:
        dec = Decimal(text)
    except InvalidOperation:
        raise EngineError("`local_rate_pct` must be a non-negative percent number") from None
    if not dec.is_finite() or dec < ZERO or dec > MAX_LOCAL_RATE:
        raise EngineError("`local_rate_pct` must be a non-negative percent number")
    return dec


def parse_brief(text: str) -> dict[str, Any]:
    """Read the six labeled facts from the brief; missing optional lines use the safe default."""
    raw: dict[str, str] = {}
    for line in str(text).splitlines():
        if ":" not in line:
            continue
        label, _, value = line.partition(":")
        key = BRIEF_LABELS.get(_label_key(label))
        if key is None:
            continue
        if key in raw:
            raise BriefError(f"FIX: The brief has more than one `{LABEL_NAMES[key]}:` line.")
        raw[key] = value.strip()
    fixes: list[str] = []
    for key in ("taxpayer_id", "state", "filing_status", "taxable_income"):
        if key not in raw or not raw[key]:
            fixes.append(f"FIX: The brief is missing a `{LABEL_NAMES[key]}:` line.")
    if fixes:
        raise BriefError("\n".join(fixes))
    taxpayer_id = raw["taxpayer_id"]
    if len(taxpayer_id) > 40 or any(ord(ch) < 32 for ch in taxpayer_id):
        raise BriefError("FIX: The `Taxpayer ID:` line must be non-empty ID text.")
    state_code = normalize_state(raw["state"])
    if state_code is None:
        raise BriefError("FIX: The `State:` line must name a US state or two-letter code.")
    status = normalize_status(raw["filing_status"])
    if status is None:
        raise BriefError("FIX: The `Filing status:` line must be single or mfj.")
    try:
        taxable = _amount(raw["taxable_income"], "Taxable income")
    except EngineError:
        raise BriefError("FIX: The `Taxable income:` line must be a non-negative dollar amount.") from None
    local_rate = ZERO
    if raw.get("local_rate_pct"):
        try:
            local_rate = _rate(raw["local_rate_pct"])
        except EngineError:
            raise BriefError("FIX: The `Local rate pct:` line must be a non-negative percent number.") from None
    multi_state = False
    if raw.get("multi_state"):
        value = raw["multi_state"].strip().casefold()
        if value not in {"true", "false"}:
            raise BriefError("FIX: The `Multi-state:` line must be true or false.")
        multi_state = value == "true"
    return {
        "taxpayer_id": taxpayer_id,
        "state_code": state_code,
        "filing_status": status,
        "taxable_income": taxable,
        "local_rate_pct": local_rate,
        "multi_state": multi_state,
    }


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def _progressive_tax(taxable: Decimal, brackets: tuple[tuple[Decimal | None, Decimal], ...]) -> tuple[Decimal, Decimal]:
    lower = ZERO
    tax = ZERO
    marginal = brackets[0][1]
    for upper, rate in brackets:
        if taxable <= lower:
            break
        ceiling = taxable if upper is None else min(taxable, upper)
        tax += (ceiling - lower) * rate
        if upper is None or taxable <= upper:
            marginal = rate
            break
        lower = upper
    return _q2(tax), _q2(marginal * HUNDRED)


def compute(facts: dict[str, Any]) -> dict[str, Any]:
    code = facts["state_code"]
    regime, table = regime_for(code)
    taxable = facts["taxable_income"]
    if regime == "no_income_tax":
        state_tax = ZERO
        marginal = ZERO
    elif regime == "flat":
        state_tax = _q2(taxable * table)
        marginal = _q2(table * HUNDRED)
    else:
        state_tax, marginal = _progressive_tax(taxable, table[facts["filing_status"]])
    if taxable > ZERO:
        effective = min(_q2(state_tax / taxable * HUNDRED), marginal)
    else:
        effective = ZERO
    local_tax = _q2(taxable * facts["local_rate_pct"] / HUNDRED)
    total = _q2(state_tax + local_tax)
    return {
        "taxpayer_id": facts["taxpayer_id"],
        "state_code": code,
        "regime": regime,
        "state_tax": state_tax,
        "local_tax": local_tax,
        "total_state_local_tax": total,
        "effective_state_rate_pct": effective,
        "marginal_state_rate_pct": marginal,
        "needs_multistate_escalation": facts["multi_state"],
    }


def read_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = str(output).strip()
    if not text:
        return None, ["FIX: Output is empty. Output one raw JSON object with the nine computed keys."]
    if "```" in text:
        return None, ["FIX: Remove the code fence. Output ONLY the raw JSON object."]
    if not (text.startswith("{") and text.endswith("}")):
        return None, ["FIX: Output must be exactly one JSON object starting with { and ending with }."]
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Invalid JSON. Use double quotes and no trailing commas."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object, not a list or a bare value."]
    return data, []


def _dec_number(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    dec = value if isinstance(value, Decimal) else Decimal(str(value))
    if not dec.is_finite():
        return None
    return dec.quantize(CENT, ROUND_HALF_UP)


def check_structure(data: dict[str, Any]) -> list[str]:
    if set(data) != set(OUTPUT_KEYS):
        return ["FIX: Output must contain exactly the nine computed keys listed in SKILL.md."]
    fixes: list[str] = []
    taxpayer_id = data.get("taxpayer_id")
    if not isinstance(taxpayer_id, str) or not taxpayer_id.strip() or len(taxpayer_id.strip()) > 40:
        fixes.append("FIX: `taxpayer_id` must be the non-empty ID text.")
    state_code = data.get("state_code")
    if not isinstance(state_code, str) or state_code not in STATE_NAMES:
        fixes.append("FIX: `state_code` must be a two-letter uppercase US state code.")
    if data.get("regime") not in REGIMES:
        fixes.append("FIX: `regime` must be no_income_tax, flat, or progressive.")
    money: dict[str, Decimal] = {}
    for key in ("state_tax", "local_tax", "total_state_local_tax"):
        value = _dec_number(data.get(key))
        if value is None or value < ZERO:
            fixes.append(f"FIX: `{key}` must be a non-negative JSON number of dollars.")
        else:
            money[key] = value
    rates: dict[str, Decimal] = {}
    for key in ("effective_state_rate_pct", "marginal_state_rate_pct"):
        value = _dec_number(data.get(key))
        if value is None or value < ZERO or value > HUNDRED:
            fixes.append(f"FIX: `{key}` must be a JSON number of percent points.")
        else:
            rates[key] = value
    if not isinstance(data.get("needs_multistate_escalation"), bool):
        fixes.append("FIX: `needs_multistate_escalation` must be true or false.")
    if len(money) == 3 and money["total_state_local_tax"] != money["state_tax"] + money["local_tax"]:
        fixes.append("FIX: `total_state_local_tax` must equal `state_tax` plus `local_tax`.")
    if len(rates) == 2 and rates["effective_state_rate_pct"] > rates["marginal_state_rate_pct"]:
        fixes.append("FIX: `effective_state_rate_pct` cannot exceed `marginal_state_rate_pct`.")
    return fixes


def _same_field(key: str, got: Any, want: Any) -> bool:
    if key in ("taxpayer_id", "state_code", "regime"):
        return isinstance(got, str) and isinstance(want, str) and got == want
    if key == "needs_multistate_escalation":
        return isinstance(got, bool) and isinstance(want, bool) and got == want
    got_dec, want_dec = _dec_number(got), _dec_number(want)
    return got_dec is not None and want_dec is not None and got_dec == want_dec


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = read_output(output)
    if data is None:
        return fixes
    structure = check_structure(data)
    if structure:
        return structure
    try:
        facts = parse_brief(input_text)
    except BriefError as exc:
        return str(exc).splitlines()
    try:
        expected = compute(facts)
    except EngineError as exc:
        return [f"FIX: {exc}; check the brief."]
    for key in OUTPUT_KEYS:
        if not _same_field(key, data.get(key), expected[key]):
            fixes.append(f"FIX: {FIELD_FIX[key]}")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case.get("input", "")), output)
    if errors:
        return errors
    data, _ = read_output(output)
    if data is None:
        return ["FAIL: Output is not a JSON object."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: The case expected value must be a JSON object."]
    for key in OUTPUT_KEYS:
        if key not in expected:
            return ["FAIL: The case expected value is incomplete."]
        if not _same_field(key, data.get(key), expected.get(key)):
            errors.append(f"FAIL: `{key}` does not match the expected value.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = (
        check_runtime(str(case.get("input", "")), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
