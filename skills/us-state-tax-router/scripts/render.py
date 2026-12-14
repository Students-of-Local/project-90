#!/usr/bin/env python3
"""Deterministic renderer for the us-state-tax-router Project 90 skill.

The model copies six labeled facts from one taxpayer brief: taxpayer_id, state,
filing_status, taxable_income, local_rate_pct, and multi_state. This renderer normalizes the
state and filing status, applies the pinned 2026 state income tax table, computes the local
tax from the stated local rate, and reports the state tax, local tax, total, effective rate,
marginal rate, and multi-state escalation flag.

The table pins nine no-income-tax jurisdictions, fourteen flat-rate states, and explicit
progressive schedules for the major progressive states and every state used by the skill
briefs. The remaining states use one pinned fallback progressive schedule. No network, no
subprocess, and no floating point arithmetic.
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


class CardError(ValueError):
    """A card the renderer cannot accept, carrying rule-only FIX lines."""

    def __init__(self, fixes: list[str]) -> None:
        super().__init__("\n".join(fixes))
        self.fixes = fixes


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


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def _taxpayer_id(value: Any, fixes: list[str]) -> str | None:
    if not isinstance(value, str):
        fixes.append("FIX: `taxpayer_id` must be the ID text copied from the brief.")
        return None
    text = value.strip()
    if not text or len(text) > 40 or any(ord(ch) < 32 for ch in text):
        fixes.append("FIX: `taxpayer_id` must be the ID text copied from the brief.")
        return None
    return text


def _money(value: Any, name: str, fixes: list[str]) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        fixes.append(f"FIX: `{name}` must be a non-negative dollar amount.")
        return None
    text = str(value).strip().replace("$", "").replace(",", "")
    try:
        dec = Decimal(text)
    except InvalidOperation:
        fixes.append(f"FIX: `{name}` must be a non-negative dollar amount.")
        return None
    if not dec.is_finite() or dec < ZERO or dec > MAX_MONEY:
        fixes.append(f"FIX: `{name}` must be a non-negative dollar amount.")
        return None
    return dec.quantize(CENT, ROUND_HALF_UP)


def _rate(value: Any, fixes: list[str]) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        fixes.append("FIX: `local_rate_pct` must be a non-negative percent number.")
        return None
    text = str(value).strip().replace("%", "").replace(",", "")
    try:
        dec = Decimal(text)
    except InvalidOperation:
        fixes.append("FIX: `local_rate_pct` must be a non-negative percent number.")
        return None
    if not dec.is_finite() or dec < ZERO or dec > MAX_LOCAL_RATE:
        fixes.append("FIX: `local_rate_pct` must be a non-negative percent number.")
        return None
    return dec


def validate_card(data: Any) -> dict[str, Any]:
    """Return the normalized six facts, or raise CardError with rule-only fixes."""
    if not isinstance(data, dict):
        raise CardError(["FIX: Output one JSON object with exactly the six fact keys."])
    fixes: list[str] = []
    missing = [key for key in CARD_KEYS if key not in data]
    extra = [key for key in data if key not in CARD_KEYS]
    if missing:
        fixes.extend(f"FIX: Add the missing key `{key}`." for key in missing)
    if extra:
        fixes.extend(f"FIX: Remove the extra key `{key}`." for key in extra)
    if fixes:
        raise CardError(fixes)

    taxpayer_id = _taxpayer_id(data.get("taxpayer_id"), fixes)
    state_code = normalize_state(data.get("state"))
    if state_code is None:
        fixes.append("FIX: `state` must be a US state name or two-letter code from the brief.")
    status = normalize_status(data.get("filing_status"))
    if status is None:
        fixes.append("FIX: `filing_status` must be single or mfj.")
    taxable = _money(data.get("taxable_income"), "taxable_income", fixes)
    local_rate = _rate(data.get("local_rate_pct"), fixes)
    multi_state = data.get("multi_state")
    if not isinstance(multi_state, bool):
        fixes.append("FIX: `multi_state` must be true or false.")
    if fixes:
        raise CardError(fixes)
    return {
        "taxpayer_id": taxpayer_id,
        "state_code": state_code,
        "filing_status": status,
        "taxable_income": taxable,
        "local_rate_pct": local_rate,
        "multi_state": multi_state,
    }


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
    """Compute the full output object from the six normalized facts."""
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


def parse_card(raw: str) -> Any:
    text = str(raw).strip()
    if not text:
        raise CardError(["FIX: Output is empty. Output one raw JSON object with the six fact keys."])
    if "```" in text:
        raise CardError(["FIX: Remove the code fence. Output ONLY the raw JSON object."])
    if not (text.startswith("{") and text.endswith("}")):
        raise CardError(["FIX: Output must be exactly one JSON object starting with { and ending with }."])
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        raise CardError(["FIX: Invalid JSON. Use double quotes and no trailing commas."]) from None
    if not isinstance(data, dict):
        raise CardError(["FIX: Output must be one JSON object, not a list or a bare value."])
    return data


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    return value


def render(raw: str) -> str:
    """Render one model card to the full computed JSON object."""
    data = parse_card(raw)
    facts = validate_card(data)
    result = compute(facts)
    return json.dumps({key: _plain(value) for key, value in result.items()}, ensure_ascii=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        print(render(raw))
    except CardError as exc:
        for line in exc.fixes:
            print(line)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
