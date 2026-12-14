#!/usr/bin/env python3
"""Deterministic two-layer checker for the sales-tax-nexus-check Project 90 skill.

Layer 1 (`runtime`): inspects the rendered JSON card and the seller brief. It proves the
artifact has the exact key set, real types, a pinned state row, and -- because
runtime_reads_input is true -- every value recomputed from the brief matches the artifact.
Layer 2 (`grade`): runs Layer 1, then compares every field against case["expected"] exactly.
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

OUTPUT_KEYS = (
    "state_code",
    "no_sales_tax_state",
    "physical_nexus",
    "economic_nexus",
    "has_nexus",
    "nexus_basis",
    "sales_threshold_usd",
    "sales_pct_of_threshold",
    "state_base_rate_pct",
    "taxable_amount",
    "estimated_state_tax",
    "order_total",
)

BOOL_KEYS = (
    "no_sales_tax_state",
    "physical_nexus",
    "economic_nexus",
    "has_nexus",
)

MONEY_KEYS = (
    "sales_threshold_usd",
    "taxable_amount",
    "estimated_state_tax",
    "order_total",
)

RATE_KEYS = (
    "state_base_rate_pct",
)

BASES = {
    "none",
    "no_sales_tax",
    "physical",
    "economic_sales",
    "economic_transactions",
    "physical_and_economic",
}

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

NO_SALES_TAX = frozenset({"AK", "DE", "MT", "NH", "OR"})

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

CENT = Decimal("0.01")
HUNDRED = Decimal("100")
MAX_MONEY = Decimal("1000000000")
MAX_TRANSACTIONS = 100_000_000

TRUE_WORDS = frozenset({"true", "yes", "y"})
FALSE_WORDS = frozenset({"false", "no", "n"})
CURRENCY_RE = re.compile(r"(?i)\b(?:usd|dollars?)\b")
DIGITS_RE = re.compile(r"^[+]?\d+$")
LABEL_LINE_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 _'#./-]{0,60}?)\s*[:=]\s*(.+?)\s*$")
NUMBER_IN_TEXT_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")

LABEL_FIELDS = {
    "seller_id": ("seller_id", "seller", "seller_reference", "seller_reference_id", "seller_ref"),
    "state": ("state", "ship_to_state", "ship_to", "destination_state"),
    "trailing_12m_sales": (
        "trailing_12m_sales",
        "trailing_12_month_sales",
        "trailing_twelve_month_sales",
        "12_month_sales",
        "twelve_month_sales",
        "trailing_sales",
    ),
    "trailing_12m_transactions": (
        "trailing_12m_transactions",
        "trailing_12_month_transactions",
        "trailing_twelve_month_transactions",
        "12_month_transactions",
        "twelve_month_transactions",
        "trailing_transactions",
    ),
    "order_subtotal": ("order_subtotal", "order_sub_total", "subtotal", "current_order_subtotal"),
    "has_physical_presence": ("has_physical_presence", "physical_presence", "physical_nexus"),
    "buyer_exempt": ("buyer_exempt", "buyer_exemption", "exempt_buyer", "resale_certificate"),
}
LABEL_LOOKUP = {alias: field for field, aliases in LABEL_FIELDS.items() for alias in aliases}
BRIEF_LABELS = {
    "seller_id": "Seller ID",
    "state": "State",
    "trailing_12m_sales": "Trailing 12-month sales",
    "trailing_12m_transactions": "Trailing 12-month transactions",
    "order_subtotal": "Order subtotal",
    "has_physical_presence": "Physical presence",
}
BRIEF_ORDER = (
    "seller_id",
    "state",
    "trailing_12m_sales",
    "trailing_12m_transactions",
    "order_subtotal",
    "has_physical_presence",
)

_FENCE = "`" * 3


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _as_decimal(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        dec = Decimal(str(value))
    except InvalidOperation:
        return None
    return dec if dec.is_finite() else None


def _parse_money_value(raw: str) -> Decimal | None:
    text = raw.strip()
    if any(sym in text for sym in ("(", "\u2212")) or text.startswith("-"):
        return None
    text = text.replace("$", "").replace(",", "").replace("\u00a0", "").replace(" ", "")
    text = CURRENCY_RE.sub("", text)
    m = re.match(r"^[+]?\d+(?:\.\d+)?", text)
    if not m:
        return None
    try:
        dec = Decimal(m.group(0).lstrip("+"))
    except InvalidOperation:
        return None
    if not dec.is_finite() or dec < 0 or dec > MAX_MONEY or dec != dec.quantize(CENT):
        return None
    return dec


def _parse_int_value(raw: str) -> int | None:
    m = NUMBER_IN_TEXT_RE.search(raw)
    if not m:
        return None
    text = m.group(0).replace(",", "")
    if not re.fullmatch(r"\d+(?:\.0+)?", text):
        return None
    return int(float(text))


def _normalize_state(raw: str) -> str | None:
    text = " ".join(raw.strip().split())
    if not text:
        return None
    code = text.upper()
    if len(code) == 2 and code in STATE_TABLE:
        return code
    key = " ".join(text.casefold().replace(".", "").replace(",", "").split())
    return STATE_NAMES.get(key)


def _parse_bool_value(raw: str) -> bool | None:
    key = raw.strip().casefold()
    if key in TRUE_WORDS:
        return True
    if key in FALSE_WORDS:
        return False
    return None


def _parse_brief(input_text: Any) -> tuple[dict[str, Any] | None, list[str]]:
    if isinstance(input_text, str):
        text = input_text
    elif input_text is None:
        text = ""
    else:
        text = json.dumps(input_text, ensure_ascii=False)
    if not text.strip():
        return None, [
            "FIX: The seller brief is missing. Send the brief text with the Seller ID, "
            "State, Trailing 12-month sales, Trailing 12-month transactions, Order subtotal, "
            "and Physical presence lines."
        ]

    found: dict[str, str] = {}
    for line in text.splitlines():
        m = LABEL_LINE_RE.match(line)
        if not m:
            continue
        key = re.sub(r"[^a-z0-9]+", "_", m.group(1).strip().lower()).strip("_")
        field = LABEL_LOOKUP.get(key)
        if field is not None and field not in found:
            found[field] = m.group(2).strip()

    missing = [BRIEF_LABELS[field] for field in BRIEF_ORDER if field not in found]
    if missing:
        return None, [
            "FIX: The seller brief is missing these lines: "
            + ", ".join(missing)
            + ". Copy each value from its own labeled line."
        ]

    brief: dict[str, Any] = {"seller_id": found["seller_id"]}

    state_code = _normalize_state(found["state"])
    if state_code is None:
        return None, ["FIX: The State line must state a two-letter US state code or a full state name."]
    brief["state_code"] = state_code

    sales = _parse_money_value(found["trailing_12m_sales"])
    if sales is None:
        return None, ["FIX: The Trailing 12-month sales line must state a positive dollar amount."]
    brief["trailing_12m_sales"] = sales

    transactions = _parse_int_value(found["trailing_12m_transactions"])
    if transactions is None or transactions > MAX_TRANSACTIONS:
        return None, ["FIX: The Trailing 12-month transactions line must state a whole count."]
    brief["trailing_12m_transactions"] = transactions

    subtotal = _parse_money_value(found["order_subtotal"])
    if subtotal is None:
        return None, ["FIX: The Order subtotal line must state a positive dollar amount."]
    brief["order_subtotal"] = subtotal

    physical = _parse_bool_value(found["has_physical_presence"])
    if physical is None:
        return None, ["FIX: The Physical presence line must say yes or no."]
    brief["has_physical_presence"] = physical

    if "buyer_exempt" in found:
        exempt = _parse_bool_value(found["buyer_exempt"])
        if exempt is None:
            return None, ["FIX: The Buyer exempt line must say yes or no."]
        brief["buyer_exempt"] = exempt
    else:
        brief["buyer_exempt"] = False
    return brief, []


def _expected_from_brief(brief: dict[str, Any]) -> dict[str, Any]:
    state_code = brief["state_code"]
    threshold_s, txn_threshold, rate_s = STATE_TABLE[state_code]
    threshold = Decimal(threshold_s)
    rate = Decimal(rate_s)
    no_sales_tax = state_code in NO_SALES_TAX

    sales = brief["trailing_12m_sales"]
    transactions = brief["trailing_12m_transactions"]
    physical_nexus = brief["has_physical_presence"]
    sales_met = threshold > 0 and sales >= threshold
    txn_met = txn_threshold is not None and transactions >= txn_threshold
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
    pct = Decimal("0.00") if threshold == 0 else _q2(sales * HUNDRED / threshold)

    taxable = Decimal("0.00")
    if has_nexus and not brief["buyer_exempt"]:
        taxable = _q2(brief["order_subtotal"])
    tax = _q2(taxable * rate / HUNDRED)
    total = _q2(brief["order_subtotal"] + tax)

    return {
        "state_code": state_code,
        "no_sales_tax_state": no_sales_tax,
        "physical_nexus": physical_nexus,
        "economic_nexus": economic_nexus,
        "has_nexus": has_nexus,
        "nexus_basis": basis,
        "sales_threshold_usd": threshold,
        "sales_pct_of_threshold": pct,
        "state_base_rate_pct": rate,
        "taxable_amount": taxable,
        "estimated_state_tax": tax,
        "order_total": total,
    }


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. The renderer must emit one raw JSON object."]
    if _FENCE in raw:
        return None, ["FIX: Remove markdown code fences. Emit ONLY the raw JSON object."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be a single JSON object with no prose before or after it."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Emit strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object."]
    return data, []


def _check_scalars(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []

    state_code = data["state_code"]
    if not isinstance(state_code, str) or state_code not in STATE_TABLE:
        fixes.append("FIX: state_code must be the pinned two-letter US state code.")
        return fixes

    for field in BOOL_KEYS:
        if not isinstance(data[field], bool):
            fixes.append(f"FIX: {field} must be true or false.")

    basis = data["nexus_basis"]
    if not isinstance(basis, str) or basis not in BASES:
        fixes.append("FIX: nexus_basis must name the rule that sets has_nexus.")

    threshold_s, _, rate_s = STATE_TABLE[state_code]
    threshold = Decimal(threshold_s)
    rate = Decimal(rate_s)

    threshold_value = _as_decimal(data["sales_threshold_usd"])
    if threshold_value is None or threshold_value != threshold:
        fixes.append("FIX: sales_threshold_usd must match the pinned state threshold.")

    rate_value = _as_decimal(data["state_base_rate_pct"])
    if rate_value is None or rate_value != rate:
        fixes.append("FIX: state_base_rate_pct must match the pinned state base rate.")

    pct = _as_decimal(data["sales_pct_of_threshold"])
    if pct is None or pct < 0 or pct != pct.quantize(CENT):
        fixes.append("FIX: sales_pct_of_threshold must be a non-negative percent exact to two decimals.")

    for field in MONEY_KEYS:
        dec = _as_decimal(data[field])
        if dec is None or dec < 0 or dec > MAX_MONEY or dec != dec.quantize(CENT):
            fixes.append(f"FIX: {field} must be a non-negative dollar amount exact to the cent.")
    return fixes


def _check_grounding(data: dict[str, Any], brief: dict[str, Any]) -> list[str]:
    want = _expected_from_brief(brief)
    fixes: list[str] = []

    if data["state_code"] != want["state_code"]:
        fixes.append("FIX: state_code must match the State line in the brief.")
    if data["nexus_basis"] != want["nexus_basis"]:
        fixes.append("FIX: nexus_basis must name the rule that sets has_nexus.")

    for field, rule in (
        ("no_sales_tax_state", "no_sales_tax_state must follow the pinned state table."),
        ("physical_nexus", "physical_nexus must follow the Physical presence line."),
        ("economic_nexus", "economic_nexus must follow the pinned sales and transaction thresholds."),
        ("has_nexus", "has_nexus must combine physical and economic nexus under the pinned table."),
    ):
        if data[field] != want[field]:
            fixes.append(f"FIX: {rule}")

    for field, rule in (
        ("sales_threshold_usd", "sales_threshold_usd must match the pinned state threshold."),
        ("sales_pct_of_threshold", "sales_pct_of_threshold must show the trailing sales share of the state threshold."),
        ("state_base_rate_pct", "state_base_rate_pct must match the pinned state base rate."),
        ("taxable_amount", "taxable_amount must be zero unless the seller has nexus and the buyer is not exempt."),
        ("estimated_state_tax", "estimated_state_tax must apply the pinned state base rate to the taxable amount."),
        ("order_total", "order_total must add estimated_state_tax to the order subtotal."),
    ):
        if _as_decimal(data[field]) != want[field]:
            fixes.append(f"FIX: {rule}")
    return fixes


def check_runtime(input_text: Any, output: str) -> list[str]:
    data, fixes = _parse_json_strict(str(output))
    if data is None:
        return fixes

    keys = set(data.keys())
    missing = [key for key in OUTPUT_KEYS if key not in keys]
    extra = sorted(keys - set(OUTPUT_KEYS))
    if missing:
        fixes.append("FIX: The rendered card is missing required fields; rerun the renderer on the copied card.")
    if extra:
        fixes.append("FIX: The rendered card has unexpected extra fields; remove them.")
    if missing or extra:
        return fixes

    fixes.extend(_check_scalars(data))
    if fixes:
        return fixes

    brief, brief_fixes = _parse_brief(input_text)
    if brief is None:
        return brief_fixes
    fixes.extend(_check_grounding(data, brief))
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input", ""), output)
    if errors:
        return errors

    data = json.loads(str(output).strip())
    exp = case["expected"]
    if isinstance(exp, str):
        ok, parsed = _parse_json_strict(exp)
        if not ok or not isinstance(parsed, dict):
            return ["FIX: The case expected value is not a JSON object."]
        exp = parsed
    if not isinstance(exp, dict):
        return ["FIX: The case expected value is not a JSON object."]

    extra = sorted(set(data.keys()) - set(exp.keys()))
    for key in extra:
        errors.append(f"FAIL: unexpected key {key}")

    for field in OUTPUT_KEYS:
        if field not in exp:
            continue
        got, want = data.get(field), exp[field]
        if field in BOOL_KEYS or field in ("state_code", "nexus_basis"):
            if got != want:
                errors.append(f"FAIL: {field}={got!r} expected {want!r}")
            continue
        if _as_decimal(got) != _as_decimal(want):
            errors.append(f"FAIL: {field}={got!r} expected {want!r}")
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
        check_runtime(case.get("input", ""), output)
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
