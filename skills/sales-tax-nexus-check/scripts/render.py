#!/usr/bin/env python3
"""Deterministic renderer for the sales-tax-nexus-check Project 90 skill.

A <=3B student reads one seller brief and emits one flat JSON card of seven fields.
This script owns every rule: state normalization, the pinned fifty-state plus DC threshold
and base-rate table, physical and economic nexus, the nexus basis label, the sales share of
the threshold, the taxable amount, the estimated state tax, and the order total. The model
never computes a threshold, a percentage, or a dollar amount.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

CARD_KEYS = (
    "seller_id",
    "state",
    "trailing_12m_sales",
    "trailing_12m_transactions",
    "order_subtotal",
    "has_physical_presence",
    "buyer_exempt",
)
REQUIRED_KEYS = CARD_KEYS[:-1]
ALLOWED_KEYS = set(CARD_KEYS)

# state_code: (sales_threshold_usd, txn_threshold_or_none, base_rate_pct)
STATE_TABLE: dict[str, tuple[str, int | None, str]] = {
    "AL": ("250000", None, "4.00"),
    "AK": ("0", None, "0.00"),
    "AZ": ("100000", None, "5.60"),
    "AR": ("100000", None, "6.50"),
    "CA": ("500000", None, "7.25"),
    "CO": ("100000", None, "2.90"),
    "CT": ("100000", 200, "6.35"),
    "DC": ("100000", None, "6.00"),
    "DE": ("0", None, "0.00"),
    "FL": ("100000", None, "6.00"),
    "GA": ("100000", 200, "4.00"),
    "HI": ("100000", None, "4.00"),
    "ID": ("100000", None, "6.00"),
    "IL": ("100000", 200, "6.25"),
    "IN": ("100000", None, "7.00"),
    "IA": ("100000", None, "6.00"),
    "KS": ("100000", None, "6.50"),
    "KY": ("100000", None, "6.00"),
    "LA": ("100000", None, "4.45"),
    "ME": ("100000", None, "5.50"),
    "MD": ("100000", None, "6.00"),
    "MA": ("100000", None, "6.25"),
    "MI": ("100000", None, "6.00"),
    "MN": ("100000", 200, "6.875"),
    "MS": ("250000", None, "7.00"),
    "MO": ("100000", None, "4.225"),
    "MT": ("0", None, "0.00"),
    "NE": ("100000", None, "5.50"),
    "NV": ("100000", None, "6.85"),
    "NH": ("0", None, "0.00"),
    "NJ": ("100000", None, "6.625"),
    "NM": ("100000", None, "4.875"),
    "NY": ("500000", None, "4.00"),
    "NC": ("100000", 200, "4.75"),
    "ND": ("100000", None, "5.00"),
    "OH": ("100000", None, "5.75"),
    "OK": ("100000", None, "4.50"),
    "OR": ("0", None, "0.00"),
    "PA": ("100000", None, "6.00"),
    "RI": ("100000", None, "7.00"),
    "SC": ("100000", None, "6.00"),
    "SD": ("100000", None, "4.50"),
    "TN": ("100000", None, "7.00"),
    "TX": ("500000", None, "6.25"),
    "UT": ("100000", None, "6.10"),
    "VT": ("100000", None, "6.00"),
    "VA": ("100000", None, "5.30"),
    "WA": ("100000", None, "6.50"),
    "WV": ("100000", None, "6.00"),
    "WI": ("100000", None, "5.00"),
    "WY": ("100000", None, "4.00"),
}

STATE_NAMES: dict[str, str] = {
    "alabama": "AL",
    "alaska": "AK",
    "arizona": "AZ",
    "arkansas": "AR",
    "california": "CA",
    "colorado": "CO",
    "connecticut": "CT",
    "delaware": "DE",
    "district of columbia": "DC",
    "washington dc": "DC",
    "florida": "FL",
    "georgia": "GA",
    "hawaii": "HI",
    "idaho": "ID",
    "illinois": "IL",
    "indiana": "IN",
    "iowa": "IA",
    "kansas": "KS",
    "kentucky": "KY",
    "louisiana": "LA",
    "maine": "ME",
    "maryland": "MD",
    "massachusetts": "MA",
    "michigan": "MI",
    "minnesota": "MN",
    "mississippi": "MS",
    "missouri": "MO",
    "montana": "MT",
    "nebraska": "NE",
    "nevada": "NV",
    "new hampshire": "NH",
    "new jersey": "NJ",
    "new mexico": "NM",
    "new york": "NY",
    "north carolina": "NC",
    "north dakota": "ND",
    "ohio": "OH",
    "oklahoma": "OK",
    "oregon": "OR",
    "pennsylvania": "PA",
    "rhode island": "RI",
    "south carolina": "SC",
    "south dakota": "SD",
    "tennessee": "TN",
    "texas": "TX",
    "utah": "UT",
    "vermont": "VT",
    "virginia": "VA",
    "washington": "WA",
    "west virginia": "WV",
    "wisconsin": "WI",
    "wyoming": "WY",
}

NO_SALES_TAX = frozenset({"AK", "DE", "MT", "NH", "OR"})

BASES = {
    "none",
    "no_sales_tax",
    "physical",
    "economic_sales",
    "economic_transactions",
    "physical_and_economic",
}

CENT = Decimal("0.01")
HUNDRED = Decimal("100")
MAX_MONEY = Decimal("1000000000")
MAX_TRANSACTIONS = 100_000_000
MAX_ID_CHARS = 80

TRUE_WORDS = frozenset({"true", "yes", "y"})
FALSE_WORDS = frozenset({"false", "no", "n"})
CURRENCY_RE = re.compile(r"(?i)\b(?:usd|dollars?)\b")


def _normalize_seller_id(raw: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw, str):
        return None, "FIX: seller_id must be a string copied from the brief."
    text = raw.strip()
    for wrapper in ('"', "'"):
        if len(text) >= 2 and text.startswith(wrapper) and text.endswith(wrapper):
            text = text[1:-1].strip()
    if not text:
        return None, "FIX: seller_id must be the Seller ID printed in the brief."
    if any(ord(ch) < 32 for ch in text):
        return None, "FIX: seller_id must be a plain printed reference code."
    if len(text) > MAX_ID_CHARS:
        return None, f"FIX: seller_id is too long (max {MAX_ID_CHARS} characters)."
    return text, None


def _normalize_state(raw: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw, str):
        return None, "FIX: state must be a US state code or full name copied from the brief."
    text = " ".join(raw.strip().split())
    if not text:
        return None, "FIX: state must be the State printed in the brief."
    code = text.upper()
    if len(code) == 2 and code in STATE_TABLE:
        return code, None
    key = " ".join(text.casefold().replace(".", "").replace(",", "").split())
    found = STATE_NAMES.get(key)
    if found is None:
        return None, "FIX: state must be a two-letter US state code or a full state name."
    return found, None


def _parse_money(raw: Any, field: str) -> tuple[Decimal | None, str | None]:
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return None, f"FIX: {field} must be a plain dollar amount copied from the brief."
    if isinstance(raw, int):
        dec = Decimal(raw)
    elif isinstance(raw, float):
        if not math.isfinite(raw):
            return None, f"FIX: {field} must be a finite dollar amount."
        dec = Decimal(str(raw))
    else:
        text = raw.strip()
        if any(sym in text for sym in ("(", "\u2212")) or text.startswith("-"):
            return None, f"FIX: {field} must be zero or a positive dollar amount."
        text = text.replace("$", "").replace(",", "").replace("\u00a0", "").replace(" ", "")
        text = CURRENCY_RE.sub("", text).rstrip(".")
        if text.startswith("+"):
            text = text[1:]
        if not re.fullmatch(r"\d+(?:\.\d+)?", text):
            return None, f"FIX: {field} must be a plain dollar amount copied from the brief."
        try:
            dec = Decimal(text)
        except InvalidOperation:
            return None, f"FIX: {field} must be a plain dollar amount copied from the brief."
    if not dec.is_finite():
        return None, f"FIX: {field} must be a finite dollar amount."
    if dec < 0:
        return None, f"FIX: {field} must be zero or a positive dollar amount."
    if dec > MAX_MONEY:
        return None, f"FIX: {field} is too large for a sales tax worksheet."
    if dec != dec.quantize(CENT):
        return None, f"FIX: {field} must be exact to the cent (at most two decimal places)."
    return dec, None


def _parse_transactions(raw: Any) -> tuple[int | None, str | None]:
    if isinstance(raw, bool):
        return None, "FIX: trailing_12m_transactions must be a whole count copied from the brief."
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, float):
        if not math.isfinite(raw) or not raw.is_integer():
            return None, "FIX: trailing_12m_transactions must be a whole count copied from the brief."
        value = int(raw)
    elif isinstance(raw, str):
        text = raw.strip().replace(",", "").replace(" ", "")
        if text.startswith("+"):
            text = text[1:]
        if not re.fullmatch(r"\d+", text):
            return None, "FIX: trailing_12m_transactions must be a whole count copied from the brief."
        value = int(text)
    else:
        return None, "FIX: trailing_12m_transactions must be a whole count copied from the brief."
    if value < 0:
        return None, "FIX: trailing_12m_transactions must be zero or a positive whole count."
    if value > MAX_TRANSACTIONS:
        return None, "FIX: trailing_12m_transactions is too large for a sales tax worksheet."
    return value, None


def _parse_bool(raw: Any, field: str) -> tuple[bool | None, str | None]:
    if isinstance(raw, bool):
        return raw, None
    if isinstance(raw, str):
        key = raw.strip().casefold()
        if key in TRUE_WORDS:
            return True, None
        if key in FALSE_WORDS:
            return False, None
    return None, f"FIX: {field} must be true or false, copied from the brief."


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def compute_payload(
    seller_id: str,
    state_code: str,
    trailing_12m_sales: Decimal,
    trailing_12m_transactions: int,
    order_subtotal: Decimal,
    has_physical_presence: bool,
    buyer_exempt: bool,
) -> dict[str, Any]:
    threshold_s, txn_threshold, rate_s = STATE_TABLE[state_code]
    threshold = Decimal(threshold_s)
    rate = Decimal(rate_s)
    no_sales_tax = state_code in NO_SALES_TAX

    physical_nexus = has_physical_presence
    sales_met = threshold > 0 and trailing_12m_sales >= threshold
    txn_met = txn_threshold is not None and trailing_12m_transactions >= txn_threshold
    economic_nexus = (not no_sales_tax) and (sales_met or txn_met)

    if no_sales_tax:
        basis = "no_sales_tax"
    elif physical_nexus and economic_nexus:
        basis = "physical_and_economic"
    elif physical_nexus:
        basis = "physical"
    elif sales_met:
        basis = "economic_sales"
    elif txn_met:
        basis = "economic_transactions"
    else:
        basis = "none"

    has_nexus = (not no_sales_tax) and (physical_nexus or economic_nexus)
    pct = Decimal("0.00") if threshold == 0 else _q2(trailing_12m_sales * HUNDRED / threshold)

    taxable = Decimal("0.00")
    if has_nexus and not buyer_exempt:
        taxable = _q2(order_subtotal)
    tax = _q2(taxable * rate / HUNDRED)
    total = _q2(order_subtotal + tax)

    return {
        "state_code": state_code,
        "no_sales_tax_state": no_sales_tax,
        "physical_nexus": physical_nexus,
        "economic_nexus": economic_nexus,
        "has_nexus": has_nexus,
        "nexus_basis": basis,
        "sales_threshold_usd": float(threshold),
        "sales_pct_of_threshold": float(pct),
        "state_base_rate_pct": float(rate),
        "taxable_amount": float(taxable),
        "estimated_state_tax": float(tax),
        "order_total": float(total),
    }


def render_card_json(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: "
            "seller_id, state, trailing_12m_sales, trailing_12m_transactions, "
            "order_subtotal, has_physical_presence, buyer_exempt."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with an opening brace."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single raw JSON object that starts with an opening brace and ends with a closing brace."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object."]

    keys = set(data.keys())
    missing = [key for key in REQUIRED_KEYS if key not in keys]
    extra = sorted(keys - ALLOWED_KEYS)
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    if extra:
        return None, [f"FIX: Remove unexpected JSON keys: {', '.join(extra)}."]

    fixes: list[str] = []

    seller_id, err = _normalize_seller_id(data["seller_id"])
    if err:
        fixes.append(err)

    state_code, err = _normalize_state(data["state"])
    if err:
        fixes.append(err)

    sales, err = _parse_money(data["trailing_12m_sales"], "trailing_12m_sales")
    if err:
        fixes.append(err)

    transactions, err = _parse_transactions(data["trailing_12m_transactions"])
    if err:
        fixes.append(err)

    subtotal, err = _parse_money(data["order_subtotal"], "order_subtotal")
    if err:
        fixes.append(err)

    physical, err = _parse_bool(data["has_physical_presence"], "has_physical_presence")
    if err:
        fixes.append(err)

    exempt = False
    if "buyer_exempt" in keys:
        parsed, err = _parse_bool(data["buyer_exempt"], "buyer_exempt")
        if err:
            fixes.append(err)
        elif parsed is not None:
            exempt = parsed

    if (
        fixes
        or seller_id is None
        or state_code is None
        or sales is None
        or transactions is None
        or subtotal is None
        or physical is None
    ):
        return None, fixes

    payload = compute_payload(
        seller_id,
        state_code,
        sales,
        transactions,
        subtotal,
        physical,
        exempt,
    )
    return json.dumps(payload, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_card_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
