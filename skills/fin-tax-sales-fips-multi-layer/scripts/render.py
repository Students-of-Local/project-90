#!/usr/bin/env python3
"""Deterministic renderer for the fin-tax-sales-fips-multi-layer Project 90 skill.

The student model copies the prompt's as-of date, entity, params lines and records
lines into one flat JSON card. This script owns every mechanical step: it parses the
card, routes accidental pipe-delimited record lines out of params, dispatches on the
task id, applies the stated tax rule with Decimal cent math, proves the tie-outs, and
prints one canonical compact JSON result.

Fifteen dedicated solvers:

1. stacked state, county, city and special district rates under per-line or per-invoice rounding
2. origin versus destination sourcing for intrastate orders in origin-sourced states
3. SaaS, digital and service taxability matrices with a B2B resale exemption
4. resale certificate state, date and expiry matching to uncertified exposure
5. gross state sales less marketplace facilitator orders to tax due
6. state tax holiday window and per-item cap against charged tax
7. NY, MA, PA and NJ apparel thresholds including the MA excess-only rule
8. mixed taxable and exempt carts with prorata shipping by price or weight
9. prompt-filing vendor discount percent and cap to net remittance
10. collected tax credits, retained discounts and remittances to the payable balance
11. vendor-billed tax against destination use tax to the exact shortfall
12. UK HMRC MTD boxes 1 to 9, including postponed VAT accounting
13. EU B2B VAT ID validation and the symmetric reverse-charge offset
14. EU OSS destination rates across the 27 member states
15. Intrastat CN8 aggregation by flow, partner, mass and statistical value

Every invalid card exits 1 with a rule-only FIX line. The renderer never reads eval
data and never invents a number the student did not copy.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TASK_IDS = (
    "fin-tax-sales-fips-multi-layer",
    "fin-tax-sales-origin-vs-dest",
    "fin-tax-sales-saas-digital-mat",
    "fin-tax-resale-cert-expiry-audit",
    "fin-tax-marketplace-facil-ded",
    "fin-tax-sales-tax-holiday-audit",
    "fin-tax-apparel-cap-ny-pa-nj-ma",
    "fin-tax-shipping-mixed-order",
    "fin-tax-vendor-timely-discount",
    "fin-tax-sales-gl-vs-return-tie",
    "fin-tax-use-tax-shortfall-audit",
    "fin-tax-uk-mtd-9box-vat-return",
    "fin-tax-eu-reverse-charge-b2b",
    "fin-tax-eu-oss-ioss-27country",
    "fin-tax-eu-intrastat-cn8-roll",
)
CARD_KEYS = {"task_id", "as_of_date", "entity", "params", "records"}
CENT = Decimal("0.01")
ZERO = Decimal("0")
HUNDRED = Decimal("100")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DEC_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
PAIR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)\s*=\s*(.*)$")
RECORD_PAIR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)\s*[=:]\s*(.*)$")
VAT_RE = re.compile(r"^([A-Z]{2})([0-9A-Z]{8,12})$")

ORIGIN_SOURCED = frozenset({"TX", "PA", "OH", "IL"})
FACILITATOR = frozenset({"amazon", "etsy", "ebay", "walmart", "marketplace"})
APPAREL_STATES = ("NY", "MA", "PA", "NJ")
NY_APPAREL_CAP = 11000
MA_APPAREL_CAP = 17500
FLOW_MAP = {"dispatches": "dispatch", "arrivals": "arrival"}
USE_TAX_KIND_ALIASES = {
    "ap": "invoice",
    "ap_bill": "invoice",
    "ap_invoice": "invoice",
    "bill": "invoice",
    "bills": "invoice",
    "inv": "invoice",
    "invoice_line": "invoice",
    "invoice_record": "invoice",
    "invoices": "invoice",
    "payable_invoice": "invoice",
    "purchase_invoice": "invoice",
    "supplier_invoice": "invoice",
    "tax_invoice": "invoice",
    "vendor_bill": "invoice",
    "vendor_invoice": "invoice",
}

SAAS_MATRIX: dict[str, dict[str, Decimal]] = {
    "NY": {"saas": Decimal("80"), "digital": Decimal("100"), "service": Decimal("100")},
    "TX": {"saas": Decimal("80"), "digital": Decimal("100"), "service": Decimal("100")},
    "MA": {"saas": Decimal("100"), "digital": Decimal("100"), "service": Decimal("100")},
    "WA": {"saas": Decimal("100"), "digital": Decimal("100"), "service": Decimal("100")},
    "CA": {"saas": ZERO, "digital": ZERO, "service": ZERO},
    "FL": {"saas": ZERO, "digital": ZERO, "service": ZERO},
}

EU_COUNTRIES = frozenset(
    {
        "AT",
        "BE",
        "BG",
        "HR",
        "CY",
        "CZ",
        "DK",
        "EE",
        "FI",
        "FR",
        "DE",
        "GR",
        "HU",
        "IE",
        "IT",
        "LV",
        "LT",
        "LU",
        "MT",
        "NL",
        "PL",
        "PT",
        "RO",
        "SK",
        "SI",
        "ES",
        "SE",
    }
)

# Destination VAT percent by member state. Denmark has one rate, so its reduced
# entry repeats the standard rate; every other state carries its published reduced rate.
EU_VAT_RATES: dict[str, dict[str, Decimal]] = {
    "AT": {"standard": Decimal("20"), "reduced": Decimal("10")},
    "BE": {"standard": Decimal("21"), "reduced": Decimal("6")},
    "BG": {"standard": Decimal("20"), "reduced": Decimal("9")},
    "HR": {"standard": Decimal("25"), "reduced": Decimal("5")},
    "CY": {"standard": Decimal("19"), "reduced": Decimal("5")},
    "CZ": {"standard": Decimal("21"), "reduced": Decimal("12")},
    "DK": {"standard": Decimal("25"), "reduced": Decimal("25")},
    "EE": {"standard": Decimal("22"), "reduced": Decimal("9")},
    "FI": {"standard": Decimal("25.5"), "reduced": Decimal("10")},
    "FR": {"standard": Decimal("20"), "reduced": Decimal("5.5")},
    "DE": {"standard": Decimal("19"), "reduced": Decimal("7")},
    "GR": {"standard": Decimal("24"), "reduced": Decimal("6")},
    "HU": {"standard": Decimal("27"), "reduced": Decimal("5")},
    "IE": {"standard": Decimal("23"), "reduced": Decimal("13.5")},
    "IT": {"standard": Decimal("22"), "reduced": Decimal("10")},
    "LV": {"standard": Decimal("21"), "reduced": Decimal("12")},
    "LT": {"standard": Decimal("21"), "reduced": Decimal("9")},
    "LU": {"standard": Decimal("17"), "reduced": Decimal("3")},
    "MT": {"standard": Decimal("18"), "reduced": Decimal("5")},
    "NL": {"standard": Decimal("21"), "reduced": Decimal("9")},
    "PL": {"standard": Decimal("23"), "reduced": Decimal("5")},
    "PT": {"standard": Decimal("23"), "reduced": Decimal("6")},
    "RO": {"standard": Decimal("21"), "reduced": Decimal("11")},
    "SK": {"standard": Decimal("23"), "reduced": Decimal("19")},
    "SI": {"standard": Decimal("22"), "reduced": Decimal("9.5")},
    "ES": {"standard": Decimal("21"), "reduced": Decimal("10")},
    "SE": {"standard": Decimal("25"), "reduced": Decimal("6")},
}


class CardError(ValueError):
    """A card the renderer must reject with a rule-only FIX line."""


def _fail(message: str) -> None:
    raise CardError(message)


def _text(value: Any, *, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        _fail(f"FIX: `{field}` must be a non-empty text value.")
    return value.strip()


def _iso(value: Any, *, field: str) -> str:
    text = _text(value, field=field)
    if ISO_RE.fullmatch(text) is None:
        _fail(f"FIX: `{field}` must be an ISO calendar date.")
    try:
        date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
    except ValueError:
        _fail(f"FIX: `{field}` must be an ISO calendar date.")
    return text


def _dec(
    value: Any,
    *,
    field: str,
    minimum: Decimal | None = None,
    maximum: Decimal | None = None,
) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        _fail(f"FIX: `{field}` must be a decimal number.")
    raw = str(value).strip().replace("$", "").replace(",", "")
    negative = raw.startswith("(") and raw.endswith(")")
    if negative:
        raw = raw[1:-1].strip()
    if raw.lower().startswith("usd "):
        raw = raw[4:].strip()
    if not raw or DEC_RE.fullmatch(raw) is None:
        _fail(f"FIX: `{field}` must be a decimal number.")
    try:
        number = Decimal(raw)
    except InvalidOperation:
        _fail(f"FIX: `{field}` must be a decimal number.")
    if not number.is_finite():
        _fail(f"FIX: `{field}` must be a decimal number.")
    if negative:
        number = -number
    if minimum is not None and number < minimum:
        _fail(f"FIX: `{field}` must be at or above its supported minimum.")
    if maximum is not None and number > maximum:
        _fail(f"FIX: `{field}` must be at or below its supported maximum.")
    return number


def _money(value: Any, *, field: str, allow_zero: bool = True, signed: bool = False) -> int:
    number = _dec(value, field=field)
    if number != number.quantize(CENT):
        _fail(f"FIX: `{field}` must have at most two decimal places.")
    cents = int((number * 100).to_integral_value(ROUND_HALF_UP))
    if not signed and cents < 0:
        _fail(f"FIX: `{field}` must be non-negative.")
    if not allow_zero and cents == 0:
        _fail(f"FIX: `{field}` must be greater than zero.")
    return cents


def _pct(value: Any, *, field: str) -> Decimal:
    number = _dec(value, field=field, minimum=ZERO, maximum=HUNDRED)
    if number != number.quantize(Decimal("0.0001")):
        _fail(f"FIX: `{field}` must have at most four decimal places.")
    return number


def _qty(value: Any, *, field: str) -> Decimal:
    number = _dec(value, field=field)
    if number <= ZERO:
        _fail(f"FIX: `{field}` must be greater than zero.")
    if number != number.quantize(Decimal("0.001")):
        _fail(f"FIX: `{field}` must have at most three decimal places.")
    return number


def _mass(value: Any, *, field: str) -> Decimal:
    number = _dec(value, field=field, minimum=ZERO)
    if number != number.quantize(Decimal("0.001")):
        _fail(f"FIX: `{field}` must have at most three decimal places.")
    return number


def _int(value: Any, *, field: str) -> int:
    number = _dec(value, field=field)
    if number != number.to_integral_value() or number < 1:
        _fail(f"FIX: `{field}` must be a whole number of at least one.")
    return int(number)


def _flag(value: Any, *, field: str) -> bool:
    text = _text(value, field=field).lower()
    if text in {"yes", "true", "y", "1"}:
        return True
    if text in {"no", "false", "n", "0"}:
        return False
    _fail(f"FIX: `{field}` must be yes or no.")
    return False


def _vat_rate(value: Any, *, field: str) -> tuple[Decimal, str]:
    text = _text(value, field=field).lower()
    if text in {"exempt", "e"}:
        return ZERO, "exempt"
    if text in {"0", "0%", "zero", "zero-rated"}:
        return ZERO, "0"
    if text in {"20", "20%", "standard"}:
        return Decimal("20"), "20"
    if text in {"5", "5%", "reduced"}:
        return Decimal("5"), "5"
    _fail(f"FIX: `{field}` must be one supported VAT rate label.")
    return ZERO, "0"


def _fmt(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    amount = abs(cents)
    return f"{sign}{amount // 100}.{amount % 100:02d}"


def _fmt_dec(value: Decimal, places: int | None = None) -> str:
    if places is not None:
        quant = Decimal(1).scaleb(-places)
        return format(value.quantize(quant, ROUND_HALF_UP), "f")
    text = format(value.normalize(), "f")
    return text if text else "0"


def _round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), ROUND_HALF_UP))


def _tax(amount_cents: int, rate_pct: Decimal) -> int:
    return _round_cents(Decimal(amount_cents) * rate_pct / HUNDRED)


def _key(text: str) -> str:
    return re.sub(r"[\s-]+", "_", text.strip().lower())


def _pairs(lines: list[str], *, label: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail(f"FIX: Every `{label}` line must be one text string.")
        row: dict[str, str] = {}
        for part in re.split(r"[|;]", raw):
            part = part.strip()
            if not part:
                continue
            match = RECORD_PAIR_RE.match(part)
            if match is None:
                _fail(f"FIX: Every `{label}` line must use key=value or key: value fields.")
            name = _key(match.group(1))
            value = match.group(2).strip()
            if not name or not value:
                _fail(f"FIX: Every `{label}` field needs a name and a value.")
            if name in row:
                _fail(f"FIX: A `{label}` line repeats one field name.")
            row[name] = value
        if not row:
            _fail(f"FIX: Every `{label}` line must carry at least one field.")
        rows.append(row)
    return rows


def _insert_param(values: dict[str, str], name: str, value: str) -> None:
    if not name or not value:
        _fail("FIX: Every params line must use key=value with a value.")
    if name in values:
        _fail(f"FIX: The params key `{name}` appears more than once.")
    values[name] = value


def _split_card_lists(params: list[str], records: list[str]) -> tuple[dict[str, str], list[dict[str, str]]]:
    """Parse params and records, routing accidental record lines out of params.

    A pipe-delimited line the model copied into params is a record, not a parameter.
    It moves to records and the full semantic field set deduplicates it, so the
    rendered params object never carries a record line.
    """
    values: dict[str, str] = {}
    routed: list[str] = []
    for raw in params:
        if not isinstance(raw, str):
            _fail("FIX: Every params line must be one text string.")
        line = raw.strip()
        if not line:
            continue
        if "|" in line:
            routed.append(line)
            continue
        for token in line.split(";"):
            token = token.strip()
            if not token:
                continue
            match = PAIR_RE.match(token)
            if match is None:
                _fail("FIX: Every params line must use key=value.")
            _insert_param(values, _key(match.group(1)), match.group(2).strip())
    parsed: list[dict[str, str]] = []
    seen: set[tuple[tuple[str, str], ...]] = set()
    for row in [*_pairs(records, label="records"), *_pairs(routed, label="records")]:
        key = tuple(sorted(row.items()))
        if key in seen:
            continue
        seen.add(key)
        parsed.append(row)
    if not values:
        _fail("FIX: params is empty. Copy every params line.")
    if not parsed:
        _fail("FIX: records is empty. Copy every records line.")
    return values, parsed


def _param(params: dict[str, str], key: str) -> str:
    value = params.get(key)
    if value is None or value == "":
        _fail(f"FIX: The card is missing the params line `{key}`.")
    return value


def _need(row: dict[str, str], keys: tuple[str, ...], *, kind: str) -> None:
    if any(key not in row or row[key] == "" for key in keys):
        _fail(f"FIX: Every `{kind}` record needs its named fields.")


def _by_kind(
    records: list[dict[str, str]],
    kinds: tuple[str, ...],
    *,
    aliases: dict[str, str] | None = None,
) -> dict[str, list[dict[str, str]]]:
    out: dict[str, list[dict[str, str]]] = {kind: [] for kind in kinds}
    for row in records:
        kind = _key(row.get("kind", ""))
        if aliases is not None:
            kind = aliases.get(kind, kind)
        if kind not in out:
            _fail("FIX: A record kind is outside the supported labels.")
        out[kind].append(row)
    return out


def _unique(rows: list[dict[str, Any]], key: str, *, label: str) -> None:
    seen: set[str] = set()
    for row in rows:
        value = row[key]
        if value in seen:
            _fail(f"FIX: Every `{label}` identity must be unique.")
        seen.add(value)


def _allocate(total_cents: int, weights: list[Decimal], indices: list[int]) -> dict[int, int]:
    """Allocate integer cents by weight with the largest-remainder rule."""
    if not indices:
        return {}
    if total_cents == 0:
        return {index: 0 for index in indices}
    total_weight = sum(weights[index] for index in indices)
    if total_weight <= ZERO:
        _fail("FIX: The allocation basis must carry a positive total.")
    if total_cents < 0:
        _fail("FIX: An allocation total must be non-negative.")
    exact = [Decimal(total_cents) * weights[index] / total_weight for index in indices]
    floors = [int(value.to_integral_value(ROUND_FLOOR)) for value in exact]
    remainder = total_cents - sum(floors)
    order = sorted(range(len(indices)), key=lambda pos: (-(exact[pos] - floors[pos]), indices[pos]))
    for pos in order[:remainder]:
        floors[pos] += 1
    return {indices[pos]: floors[pos] for pos in range(len(indices))}


def _sum_rows(rows: list[dict[str, Any]], key: str) -> int:
    return sum(_money(row[key], field=key) for row in rows)


def _sum_signed(rows: list[dict[str, Any]], key: str) -> int:
    return sum(_money(row[key], field=key, signed=True) for row in rows)


def _envelope(card: dict[str, Any]) -> tuple[str, str, str, dict[str, str], list[dict[str, str]]]:
    if not isinstance(card, dict) or set(card) != CARD_KEYS:
        _fail("FIX: The card must carry exactly task_id, as_of_date, entity, params and records.")
    task_id = card.get("task_id")
    if task_id not in TASK_IDS:
        _fail("FIX: `task_id` must be one of the fifteen supported ids.")
    as_of = _iso(card.get("as_of_date"), field="as_of_date")
    entity = _text(card.get("entity"), field="entity")
    params = card.get("params")
    records = card.get("records")
    if not isinstance(params, list) or not all(isinstance(item, str) for item in params):
        _fail("FIX: `params` must be an array of text lines.")
    if not isinstance(records, list) or not records or not all(isinstance(item, str) for item in records):
        _fail("FIX: `records` must be a non-empty array of text lines.")
    parsed_params, parsed_records = _split_card_lists(params, records)
    return task_id, as_of, entity, parsed_params, parsed_records


def solve_fips(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    policy = _text(_param(params, "policy"), field="policy").lower()
    if policy not in {"per_line", "per_invoice"}:
        _fail("FIX: `policy` must be a supported rounding policy.")
    names = ("state_rate_pct", "county_rate_pct", "city_rate_pct", "district_rate_pct")
    rates = {name: _pct(_param(params, name), field=name) for name in names}
    combined = sum(rates.values(), ZERO)
    groups = _by_kind(records, ("line",))
    if not groups["line"]:
        _fail("FIX: The card needs at least one line record.")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["line"]:
        _need(record, ("line_no", "amount", "taxable"), kind="line")
        line_no = _text(record["line_no"], field="line_no")
        if not line_no.isdigit():
            _fail("FIX: Every line needs a whole line number.")
        if line_no in seen:
            _fail("FIX: Every line number must be unique.")
        seen.add(line_no)
        amount = _money(record["amount"], field="amount")
        taxable = _flag(record["taxable"], field="taxable")
        line_tax = _tax(amount, combined) if taxable else 0
        rows.append(
            {
                "line_no": line_no,
                "amount": _fmt(amount),
                "taxable": taxable,
                "tax": _fmt(line_tax),
            }
        )
    amount_total = _sum_rows(rows, "amount")
    taxable_total = sum(_money(row["amount"], field="amount") for row in rows if row["taxable"])
    if policy == "per_line":
        tax_total = _sum_rows(rows, "tax")
    else:
        tax_total = _tax(taxable_total, combined)
    line_math = all(
        _money(row["tax"], field="tax") == (_tax(_money(row["amount"], field="amount"), combined) if row["taxable"] else 0)
        for row in rows
    )
    return {
        "task_id": "fin-tax-sales-fips-multi-layer",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {
            "policy": policy,
            "layer_rates": {name.replace("_rate_pct", "_pct"): _fmt_dec(value) for name, value in rates.items()},
            "combined_rate_pct": _fmt_dec(combined),
        },
        "rows": rows,
        "totals": {
            "amount_total": _fmt(amount_total),
            "taxable_total": _fmt(taxable_total),
            "tax_total": _fmt(tax_total),
        },
        "proof": {
            "layer_sum_tie": combined == sum(rates.values(), ZERO),
            "line_math_tie": line_math,
            "policy_tie": tax_total
            == (_sum_rows(rows, "tax") if policy == "per_line" else _tax(taxable_total, combined)),
            "sum_tie": amount_total == _sum_rows(rows, "amount")
            and taxable_total
            == sum(_money(row["amount"], field="amount") for row in rows if row["taxable"]),
        },
    }


def solve_origin(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    origin_rate = _pct(_param(params, "origin_rate_pct"), field="origin_rate_pct")
    dest_rate = _pct(_param(params, "dest_rate_pct"), field="dest_rate_pct")
    groups = _by_kind(records, ("order",))
    if not groups["order"]:
        _fail("FIX: The card needs at least one order record.")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["order"]:
        _need(record, ("order_no", "origin_state", "dest_state", "amount"), kind="order")
        order_no = _text(record["order_no"], field="order_no")
        if order_no in seen:
            _fail("FIX: Every order number must be unique.")
        seen.add(order_no)
        origin_state = _text(record["origin_state"], field="origin_state").upper()
        dest_state = _text(record["dest_state"], field="dest_state").upper()
        amount = _money(record["amount"], field="amount")
        origin_rule = origin_state == dest_state and origin_state in ORIGIN_SOURCED
        sourcing = "origin" if origin_rule else "destination"
        rate = origin_rate if origin_rule else dest_rate
        rows.append(
            {
                "order_no": order_no,
                "origin_state": origin_state,
                "dest_state": dest_state,
                "amount": _fmt(amount),
                "sourcing": sourcing,
                "rate_pct": _fmt_dec(rate),
                "tax": _fmt(_tax(amount, rate)),
            }
        )
    rule_ok = all(
        (row["sourcing"] == "origin")
        == (row["origin_state"] == row["dest_state"] and row["origin_state"] in ORIGIN_SOURCED)
        for row in rows
    )
    rate_ok = all(
        Decimal(row["rate_pct"]) == (origin_rate if row["sourcing"] == "origin" else dest_rate) for row in rows
    )
    tax_ok = all(
        _money(row["tax"], field="tax") == _tax(_money(row["amount"], field="amount"), Decimal(row["rate_pct"]))
        for row in rows
    )
    amount_total = _sum_rows(rows, "amount")
    tax_total = _sum_rows(rows, "tax")
    totals = {
        "amount_total": _fmt(amount_total),
        "tax_total": _fmt(tax_total),
    }
    return {
        "task_id": "fin-tax-sales-origin-vs-dest",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {
            "origin_rate_pct": _fmt_dec(origin_rate),
            "dest_rate_pct": _fmt_dec(dest_rate),
            "origin_sourced_states": sorted(ORIGIN_SOURCED),
        },
        "rows": rows,
        "totals": totals,
        "proof": {
            "sourcing_rule": rule_ok,
            "rate_rule": rate_ok,
            "tax_math_tie": tax_ok,
            "sum_tie": _money(totals["amount_total"], field="amount_total") == sum(_money(row["amount"], field="amount") for row in rows)
            and _money(totals["tax_total"], field="tax_total") == sum(_money(row["tax"], field="tax") for row in rows),
        },
    }


def solve_saas(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    state = _text(_param(params, "state"), field="state").upper()
    if state not in SAAS_MATRIX:
        _fail("FIX: `state` is outside the supported taxability matrix.")
    customer_type = _text(_param(params, "customer_type"), field="customer_type").lower()
    if customer_type not in {"b2b", "b2c"}:
        _fail("FIX: `customer_type` must be b2b or b2c.")
    resale_cert = _flag(_param(params, "resale_cert"), field="resale_cert")
    rate = _pct(_param(params, "rate_pct"), field="rate_pct")
    exempt = customer_type == "b2b" and resale_cert
    groups = _by_kind(records, ("item",))
    if not groups["item"]:
        _fail("FIX: The card needs at least one item record.")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["item"]:
        _need(record, ("sku", "category", "amount"), kind="item")
        sku = _text(record["sku"], field="sku")
        if sku in seen:
            _fail("FIX: Every SKU must be unique.")
        seen.add(sku)
        category = _text(record["category"], field="category").lower()
        if category not in {"saas", "digital", "service"}:
            _fail("FIX: A category is outside the supported matrix labels.")
        amount = _money(record["amount"], field="amount")
        fraction = ZERO if exempt else SAAS_MATRIX[state][category]
        taxable_amount = _round_cents(Decimal(amount) * fraction / HUNDRED)
        tax = _tax(taxable_amount, rate)
        if exempt:
            status = "resale"
        elif fraction == ZERO:
            status = "ex_state"
        elif fraction == HUNDRED:
            status = "taxable"
        else:
            status = "partial"
        rows.append(
            {
                "sku": sku,
                "category": category,
                "amount": _fmt(amount),
                "taxable_fraction_pct": _fmt_dec(fraction),
                "taxable_amount": _fmt(taxable_amount),
                "tax": _fmt(tax),
                "status": status,
            }
        )
    matrix_ok = all(
        Decimal(row["taxable_fraction_pct"])
        == (ZERO if exempt else SAAS_MATRIX[state][row["category"]])
        for row in rows
    )
    taxable_ok = all(
        _money(row["taxable_amount"], field="taxable_amount")
        == _round_cents(Decimal(_money(row["amount"], field="amount")) * Decimal(row["taxable_fraction_pct"]) / HUNDRED)
        for row in rows
    )
    tax_ok = all(
        _money(row["tax"], field="tax")
        == _tax(_money(row["taxable_amount"], field="taxable_amount"), rate)
        for row in rows
    )
    amount_total = _sum_rows(rows, "amount")
    taxable_total = _sum_rows(rows, "taxable_amount")
    tax_total = _sum_rows(rows, "tax")
    totals = {
        "amount_total": _fmt(amount_total),
        "taxable_total": _fmt(taxable_total),
        "tax_total": _fmt(tax_total),
    }
    return {
        "task_id": "fin-tax-sales-saas-digital-mat",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {
            "state": state,
            "customer_type": customer_type,
            "resale_cert": resale_cert,
            "rate_pct": _fmt_dec(rate),
        },
        "rows": rows,
        "totals": totals,
        "proof": {
            "matrix_applied": matrix_ok,
            "resale_exemption": all(
                (row["status"] == "resale") == exempt for row in rows
            ),
            "taxable_math_tie": taxable_ok,
            "tax_math_tie": tax_ok,
            "sum_tie": _money(totals["amount_total"], field="amount_total") == _sum_rows(rows, "amount")
            and _money(totals["taxable_total"], field="taxable_total") == _sum_rows(rows, "taxable_amount")
            and _money(totals["tax_total"], field="tax_total") == _sum_rows(rows, "tax"),
        },
    }


def solve_resale(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    cert_scope = _text(_param(params, "cert_scope"), field="cert_scope").lower()
    if cert_scope != "ship_to":
        _fail("FIX: `cert_scope` must be the supported certificate scope.")
    groups = _by_kind(records, ("cert", "order"))
    certs_by_customer: dict[str, list[dict[str, str]]] = {}
    seen: set[tuple[str, str]] = set()
    for record in groups["cert"]:
        _need(record, ("customer", "state", "issued", "expires"), kind="cert")
        customer = _text(record["customer"], field="customer")
        state = _text(record["state"], field="state").upper()
        issued = _iso(record["issued"], field="issued")
        expires = _iso(record["expires"], field="expires")
        if expires < issued:
            _fail("FIX: A certificate expiry cannot precede its issue date.")
        if (customer.casefold(), state) in seen:
            _fail("FIX: Every customer and state certificate pair must be unique.")
        seen.add((customer.casefold(), state))
        certs_by_customer.setdefault(customer.casefold(), []).append(
            {"state": state, "issued": issued, "expires": expires}
        )
    rows: list[dict[str, Any]] = []
    seen_orders: set[str] = set()
    for record in groups["order"]:
        _need(record, ("order_no", "customer", "state", "date", "amount", "rate_pct"), kind="order")
        order_no = _text(record["order_no"], field="order_no")
        if order_no in seen_orders:
            _fail("FIX: Every order number must be unique.")
        seen_orders.add(order_no)
        customer = _text(record["customer"], field="customer")
        state = _text(record["state"], field="state").upper()
        order_date = _iso(record["date"], field="date")
        amount = _money(record["amount"], field="amount")
        rate = _pct(record["rate_pct"], field="rate_pct")
        certs = certs_by_customer.get(customer.casefold(), [])
        match = next((cert for cert in certs if cert["state"] == state), None)
        if not certs:
            status = "missing"
        elif match is None:
            status = "mismatch"
        elif order_date < match["issued"]:
            status = "future"
        elif order_date > match["expires"]:
            status = "expired"
        else:
            status = "valid"
        exposure_base = 0 if status == "valid" else amount
        shown = match if match is not None else (certs[0] if certs else None)
        rows.append(
            {
                "order_no": order_no,
                "customer": customer,
                "state": state,
                "date": order_date,
                "amount": _fmt(amount),
                "rate_pct": _fmt_dec(rate),
                "cert_state": shown["state"] if shown is not None else "",
                "cert_issued": shown["issued"] if shown is not None else "",
                "cert_expires": shown["expires"] if shown is not None else "",
                "cert_status": status,
                "exposure_base": _fmt(exposure_base),
                "exposure_tax": _fmt(_tax(exposure_base, rate)),
            }
        )
    order_base = _sum_rows(rows, "amount")
    exposure_base = _sum_rows(rows, "exposure_base")
    certified_base = sum(
        _money(row["amount"], field="amount") for row in rows if row["cert_status"] == "valid"
    )
    state_match_ok = all(
        (row["cert_status"] == "missing") == (row["cert_state"] == "")
        and (row["cert_status"] == "mismatch")
        == (row["cert_state"] != "" and row["cert_state"] != row["state"])
        for row in rows
    )
    expiry_ok = all(
        (row["cert_status"] == "valid")
        == (
            row["cert_state"] == row["state"]
            and row["cert_issued"] != ""
            and row["cert_issued"] <= row["date"] <= row["cert_expires"]
        )
        and (row["cert_status"] != "expired" or (row["cert_expires"] != "" and row["date"] > row["cert_expires"]))
        and (row["cert_status"] != "future" or (row["cert_issued"] != "" and row["date"] < row["cert_issued"]))
        for row in rows
    )
    exposure_ok = all(
        _money(row["exposure_base"], field="exposure_base")
        == (0 if row["cert_status"] == "valid" else _money(row["amount"], field="amount"))
        and _money(row["exposure_tax"], field="exposure_tax")
        == _tax(_money(row["exposure_base"], field="exposure_base"), Decimal(row["rate_pct"]))
        for row in rows
    )
    return {
        "task_id": "fin-tax-resale-cert-expiry-audit",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {"cert_scope": cert_scope},
        "rows": rows,
        "totals": {
            "order_base": _fmt(order_base),
            "certified_base": _fmt(certified_base),
            "exposure_base": _fmt(exposure_base),
            "exposure_tax": _fmt(_sum_rows(rows, "exposure_tax")),
        },
        "proof": {
            "every_order_tested": len(rows) == len(groups["order"]),
            "state_match_rule": state_match_ok,
            "expiry_rule": expiry_ok,
            "exposure_math_tie": exposure_ok,
            "sum_tie": order_base == certified_base + exposure_base,
        },
    }


def solve_marketplace(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    state = _text(_param(params, "state"), field="state").upper()
    rate = _pct(_param(params, "rate_pct"), field="rate_pct")
    groups = _by_kind(records, ("sale",))
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["sale"]:
        _need(record, ("order_no", "channel", "state", "amount"), kind="sale")
        order_no = _text(record["order_no"], field="order_no")
        if order_no in seen:
            _fail("FIX: Every order number must be unique.")
        seen.add(order_no)
        if _text(record["state"], field="state").upper() != state:
            _fail("FIX: Every sale state must match the return state.")
        channel = _text(record["channel"], field="channel").lower()
        amount = _money(record["amount"], field="amount")
        facilitator = channel in FACILITATOR
        taxable = 0 if facilitator else amount
        rows.append(
            {
                "order_no": order_no,
                "channel": channel,
                "facilitator": facilitator,
                "amount": _fmt(amount),
                "taxable_amount": _fmt(taxable),
                "tax_due": _fmt(_tax(taxable, rate)),
            }
        )
    gross = _sum_rows(rows, "amount")
    deduction = sum(_money(row["amount"], field="amount") for row in rows if row["facilitator"])
    direct = sum(_money(row["amount"], field="amount") for row in rows if not row["facilitator"])
    facilitator_ok = all(row["facilitator"] == (row["channel"] in FACILITATOR) for row in rows)
    tax_ok = all(
        _money(row["tax_due"], field="tax_due")
        == _tax(_money(row["taxable_amount"], field="taxable_amount"), rate)
        for row in rows
    )
    return {
        "task_id": "fin-tax-marketplace-facil-ded",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {
            "state": state,
            "rate_pct": _fmt_dec(rate),
            "facilitator_channels": sorted(FACILITATOR),
        },
        "rows": rows,
        "totals": {
            "gross_sales": _fmt(gross),
            "facilitator_deduction": _fmt(deduction),
            "direct_taxable_sales": _fmt(direct),
            "tax_due": _fmt(_sum_rows(rows, "tax_due")),
        },
        "proof": {
            "gross_tie": gross == deduction + direct,
            "facilitator_rule": facilitator_ok,
            "tax_math_tie": tax_ok,
            "sum_tie": _sum_rows(rows, "taxable_amount") == direct,
        },
    }


def solve_holiday(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    state = _text(_param(params, "state"), field="state").upper()
    start = _iso(_param(params, "holiday_start"), field="holiday_start")
    end = _iso(_param(params, "holiday_end"), field="holiday_end")
    if end < start:
        _fail("FIX: The holiday end cannot precede its start.")
    cap = _money(_param(params, "item_cap"), field="item_cap")
    rate = _pct(_param(params, "rate_pct"), field="rate_pct")
    groups = _by_kind(records, ("txn",))
    if not groups["txn"]:
        _fail("FIX: The card needs at least one transaction record.")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["txn"]:
        _need(record, ("txn_no", "date", "item_price", "qty", "charged_tax"), kind="txn")
        txn_no = _text(record["txn_no"], field="txn_no")
        if txn_no in seen:
            _fail("FIX: Every transaction number must be unique.")
        seen.add(txn_no)
        txn_date = _iso(record["date"], field="date")
        price = _money(record["item_price"], field="item_price")
        qty = _int(record["qty"], field="qty")
        charged = _money(record["charged_tax"], field="charged_tax")
        eligible = start <= txn_date <= end and price <= cap
        expected = 0 if eligible else _tax(price * qty, rate)
        variance = charged - expected
        if variance == 0:
            status = "correct"
        elif variance < 0:
            status = "under"
        else:
            status = "over"
        rows.append(
            {
                "txn_no": txn_no,
                "date": txn_date,
                "item_price": _fmt(price),
                "qty": qty,
                "holiday_eligible": eligible,
                "expected_tax": _fmt(expected),
                "charged_tax": _fmt(charged),
                "variance": _fmt(variance),
                "status": status,
            }
        )
    expected_total = _sum_rows(rows, "expected_tax")
    charged_total = _sum_rows(rows, "charged_tax")
    window_ok = all(
        row["holiday_eligible"]
        == (start <= row["date"] <= end and _money(row["item_price"], field="item_price") <= cap)
        for row in rows
    )
    expected_ok = all(
        _money(row["expected_tax"], field="expected_tax")
        == (
            0
            if row["holiday_eligible"]
            else _tax(_money(row["item_price"], field="item_price") * row["qty"], rate)
        )
        for row in rows
    )
    variance_ok = all(
        _money(row["variance"], field="variance", signed=True)
        == _money(row["charged_tax"], field="charged_tax") - _money(row["expected_tax"], field="expected_tax")
        for row in rows
    )
    status_ok = all(
        row["status"]
        == (
            "correct"
            if _money(row["variance"], field="variance", signed=True) == 0
            else ("under" if _money(row["variance"], field="variance", signed=True) < 0 else "over")
        )
        for row in rows
    )
    return {
        "task_id": "fin-tax-sales-tax-holiday-audit",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {
            "state": state,
            "holiday_start": start,
            "holiday_end": end,
            "item_cap": _fmt(cap),
            "rate_pct": _fmt_dec(rate),
        },
        "rows": rows,
        "totals": {
            "expected_tax": _fmt(expected_total),
            "charged_tax": _fmt(charged_total),
            "variance": _fmt(charged_total - expected_total),
            "under_count": sum(1 for row in rows if row["status"] == "under"),
            "over_count": sum(1 for row in rows if row["status"] == "over"),
        },
        "proof": {
            "window_rule": window_ok,
            "cap_rule": all((not row["holiday_eligible"]) or _money(row["item_price"], field="item_price") <= cap for row in rows),
            "expected_math_tie": expected_ok,
            "variance_tie": variance_ok,
            "status_rule": status_ok,
            "sum_tie": expected_total == _sum_rows(rows, "expected_tax"),
        },
    }


def solve_apparel(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    state = _text(_param(params, "state"), field="state").upper()
    if state not in APPAREL_STATES:
        _fail("FIX: `state` is outside the supported apparel states.")
    rate = _pct(_param(params, "rate_pct"), field="rate_pct")
    groups = _by_kind(records, ("item",))
    if not groups["item"]:
        _fail("FIX: The card needs at least one item record.")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["item"]:
        _need(record, ("item_no", "price", "formalwear"), kind="item")
        item_no = _text(record["item_no"], field="item_no")
        if item_no in seen:
            _fail("FIX: Every item number must be unique.")
        seen.add(item_no)
        price = _money(record["price"], field="price")
        formalwear = _flag(record["formalwear"], field="formalwear")
        if state == "NY":
            base = 0 if price <= NY_APPAREL_CAP else price
            status = "exempt" if base == 0 else "full"
        elif state == "MA":
            base = 0 if price <= MA_APPAREL_CAP else price - MA_APPAREL_CAP
            status = "exempt" if base == 0 else "excess"
        else:
            base = price if formalwear else 0
            status = "full" if formalwear else "exempt"
        rows.append(
            {
                "item_no": item_no,
                "price": _fmt(price),
                "formalwear": formalwear,
                "taxable_base": _fmt(base),
                "tax": _fmt(_tax(base, rate)),
                "status": status,
            }
        )
    if state == "NY":
        threshold = _fmt(NY_APPAREL_CAP)
        rule_ok = all(
            _money(row["taxable_base"], field="taxable_base")
            == (0 if _money(row["price"], field="price") <= NY_APPAREL_CAP else _money(row["price"], field="price"))
            for row in rows
        )
        excess_ok = True
        formal_ok = True
    elif state == "MA":
        threshold = _fmt(MA_APPAREL_CAP)
        rule_ok = all(
            _money(row["taxable_base"], field="taxable_base")
            == (
                0
                if _money(row["price"], field="price") <= MA_APPAREL_CAP
                else _money(row["price"], field="price") - MA_APPAREL_CAP
            )
            for row in rows
        )
        excess_ok = all(
            row["status"] != "excess"
            or _money(row["taxable_base"], field="taxable_base")
            == _money(row["price"], field="price") - MA_APPAREL_CAP
            for row in rows
        )
        formal_ok = True
    else:
        threshold = "none"
        rule_ok = all(
            _money(row["taxable_base"], field="taxable_base")
            == (_money(row["price"], field="price") if row["formalwear"] else 0)
            for row in rows
        )
        excess_ok = True
        formal_ok = all(
            (row["status"] == "full") == row["formalwear"] for row in rows
        )
    tax_ok = all(
        _money(row["tax"], field="tax")
        == _tax(_money(row["taxable_base"], field="taxable_base"), rate)
        for row in rows
    )
    price_total = _sum_rows(rows, "price")
    base_total = _sum_rows(rows, "taxable_base")
    tax_total = _sum_rows(rows, "tax")
    totals = {
        "price_total": _fmt(price_total),
        "taxable_base_total": _fmt(base_total),
        "tax_total": _fmt(tax_total),
    }
    return {
        "task_id": "fin-tax-apparel-cap-ny-pa-nj-ma",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {"state": state, "rate_pct": _fmt_dec(rate), "threshold": threshold},
        "rows": rows,
        "totals": totals,
        "proof": {
            "threshold_rule": rule_ok,
            "excess_only_ma": excess_ok,
            "formalwear_rule": formal_ok,
            "tax_math_tie": tax_ok,
            "sum_tie": _money(totals["price_total"], field="price_total") == price_total
            and _money(totals["taxable_base_total"], field="taxable_base_total") == base_total
            and _money(totals["tax_total"], field="tax_total") == tax_total,
        },
    }


def solve_shipping(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    state = _text(_param(params, "state"), field="state").upper()
    shipping = _money(_param(params, "shipping_amount"), field="shipping_amount")
    allocation = _text(_param(params, "allocation"), field="allocation").lower()
    if allocation not in {"price", "weight"}:
        _fail("FIX: `allocation` must be price or weight.")
    shipping_rule = _text(_param(params, "shipping_rule"), field="shipping_rule").lower()
    if shipping_rule not in {"proportional", "exempt"}:
        _fail("FIX: `shipping_rule` must be proportional or exempt.")
    rate = _pct(_param(params, "rate_pct"), field="rate_pct")
    groups = _by_kind(records, ("item",))
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["item"]:
        _need(record, ("item_no", "price", "weight", "taxable"), kind="item")
        item_no = _text(record["item_no"], field="item_no")
        if item_no in seen:
            _fail("FIX: Every item number must be unique.")
        seen.add(item_no)
        items.append(
            {
                "item_no": item_no,
                "price": _money(record["price"], field="price"),
                "weight": _qty(record["weight"], field="weight"),
                "taxable": _flag(record["taxable"], field="taxable"),
            }
        )
    basis_weights = [
        Decimal(item["price"]) if allocation == "price" else item["weight"] for item in items
    ]
    taxable_indices = [index for index, item in enumerate(items) if item["taxable"]]
    if shipping_rule == "proportional":
        total_basis = sum(basis_weights, ZERO)
        taxable_basis = sum((basis_weights[index] for index in taxable_indices), ZERO)
        share = taxable_basis / total_basis if total_basis > ZERO else ZERO
        shipping_taxable = _round_cents(Decimal(shipping) * share)
        allocated = _allocate(shipping_taxable, basis_weights, taxable_indices)
    else:
        share = ZERO
        shipping_taxable = 0
        allocated = {index: 0 for index in taxable_indices}
    rows: list[dict[str, Any]] = []
    for index, item in enumerate(items):
        ship_alloc = allocated.get(index, 0)
        base = item["price"] + ship_alloc if item["taxable"] else 0
        rows.append(
            {
                "item_no": item["item_no"],
                "price": _fmt(item["price"]),
                "weight": _fmt_dec(item["weight"]),
                "taxable": item["taxable"],
                "shipping_allocated": _fmt(ship_alloc),
                "taxable_base": _fmt(base),
                "tax": _fmt(_tax(base, rate)),
            }
        )
    allocation_ok = all(
        row["shipping_allocated"] == "0.00"
        for row in rows
        if not row["taxable"]
    ) and _sum_rows(rows, "shipping_allocated") == shipping_taxable
    tax_ok = all(
        _money(row["tax"], field="tax")
        == _tax(_money(row["taxable_base"], field="taxable_base"), rate)
        and _money(row["taxable_base"], field="taxable_base")
        == (
            _money(row["price"], field="price")
            + _money(row["shipping_allocated"], field="shipping_allocated")
            if row["taxable"]
            else 0
        )
        for row in rows
    )
    price_total = _sum_rows(rows, "price")
    base_total = _sum_rows(rows, "taxable_base")
    tax_total = _sum_rows(rows, "tax")
    totals = {
        "price_total": _fmt(price_total),
        "shipping_total": _fmt(shipping),
        "shipping_taxable": _fmt(shipping_taxable),
        "taxable_base_total": _fmt(base_total),
        "tax_total": _fmt(tax_total),
    }
    return {
        "task_id": "fin-tax-shipping-mixed-order",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {
            "state": state,
            "shipping_amount": _fmt(shipping),
            "allocation": allocation,
            "shipping_rule": shipping_rule,
            "rate_pct": _fmt_dec(rate),
        },
        "rows": rows,
        "totals": totals,
        "proof": {
            "basis_rule": allocation in {"price", "weight"},
            "taxable_share_tie": (shipping_taxable == _round_cents(Decimal(shipping) * share))
            if shipping_rule == "proportional"
            else shipping_taxable == 0,
            "allocation_sum_tie": allocation_ok,
            "tax_math_tie": tax_ok,
            "sum_tie": _money(totals["price_total"], field="price_total") == price_total
            and _money(totals["shipping_taxable"], field="shipping_taxable") == shipping_taxable
            and _money(totals["taxable_base_total"], field="taxable_base_total") == base_total
            and _money(totals["tax_total"], field="tax_total") == tax_total,
        },
    }


def solve_discount(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    pct = _pct(_param(params, "discount_pct"), field="discount_pct")
    cap = _money(_param(params, "cap_amount"), field="cap_amount")
    groups = _by_kind(records, ("return",))
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["return"]:
        _need(record, ("period", "collected"), kind="return")
        period = _text(record["period"], field="period")
        if period in seen:
            _fail("FIX: Every return period must be unique.")
        seen.add(period)
        collected = _money(record["collected"], field="collected")
        discount = min(_tax(collected, pct), cap)
        rows.append(
            {
                "period": period,
                "collected": _fmt(collected),
                "discount": _fmt(discount),
                "net_due": _fmt(collected - discount),
            }
        )
    cap_ok = all(
        _money(row["discount"], field="discount")
        == min(_tax(_money(row["collected"], field="collected"), pct), cap)
        for row in rows
    )
    net_ok = all(
        _money(row["net_due"], field="net_due")
        == _money(row["collected"], field="collected") - _money(row["discount"], field="discount")
        for row in rows
    )
    return {
        "task_id": "fin-tax-vendor-timely-discount",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {"discount_pct": _fmt_dec(pct), "cap_amount": _fmt(cap)},
        "rows": rows,
        "totals": {
            "collected": _fmt(_sum_rows(rows, "collected")),
            "discount": _fmt(_sum_rows(rows, "discount")),
            "net_due": _fmt(_sum_rows(rows, "net_due")),
        },
        "proof": {
            "cap_rule": cap_ok,
            "net_tie": net_ok,
            "sum_tie": _sum_rows(rows, "net_due") == _sum_rows(rows, "collected") - _sum_rows(rows, "discount"),
        },
    }


def solve_gl(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    opening = _money(_param(params, "opening_balance"), field="opening_balance")
    groups = _by_kind(records, ("collected", "discount", "remit"))
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for kind in ("collected", "discount", "remit"):
        for record in groups[kind]:
            _need(record, ("entry_no", "amount"), kind=kind)
            entry_no = _text(record["entry_no"], field="entry_no")
            if entry_no in seen:
                _fail("FIX: Every entry number must be unique.")
            seen.add(entry_no)
            amount = _money(record["amount"], field="amount")
            effect = amount if kind == "collected" else -amount
            rows.append(
                {
                    "kind": kind,
                    "entry_no": entry_no,
                    "amount": _fmt(amount),
                    "signed_effect": _fmt(effect),
                }
            )
    collected = _sum_rows([row for row in rows if row["kind"] == "collected"], "amount")
    discounts = _sum_rows([row for row in rows if row["kind"] == "discount"], "amount")
    remitted = _sum_rows([row for row in rows if row["kind"] == "remit"], "amount")
    ending = opening + collected - discounts - remitted
    sign_ok = all(
        _money(row["signed_effect"], field="signed_effect", signed=True)
        == (_money(row["amount"], field="amount") if row["kind"] == "collected" else -_money(row["amount"], field="amount"))
        for row in rows
    )
    return {
        "task_id": "fin-tax-sales-gl-vs-return-tie",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {"opening_balance": _fmt(opening)},
        "rows": rows,
        "totals": {
            "opening_balance": _fmt(opening),
            "collected_total": _fmt(collected),
            "discount_total": _fmt(discounts),
            "remitted_total": _fmt(remitted),
            "ending_balance": _fmt(ending),
        },
        "proof": {
            "equation_tie": ending == opening + collected - discounts - remitted,
            "sign_rule": sign_ok,
            "sum_tie": _sum_signed(rows, "signed_effect") == collected - discounts - remitted,
        },
    }


def solve_use_tax(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    dest_rate = _pct(_param(params, "dest_rate_pct"), field="dest_rate_pct")
    groups = _by_kind(records, ("invoice",), aliases=USE_TAX_KIND_ALIASES)
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["invoice"]:
        _need(record, ("invoice_no", "amount", "billed_rate_pct", "taxable"), kind="invoice")
        invoice_no = _text(record["invoice_no"], field="invoice_no")
        if invoice_no in seen:
            _fail("FIX: Every invoice number must be unique.")
        seen.add(invoice_no)
        amount = _money(record["amount"], field="amount")
        billed_rate = _pct(record["billed_rate_pct"], field="billed_rate_pct")
        taxable = _flag(record["taxable"], field="taxable")
        expected = _tax(amount, dest_rate) if taxable else 0
        billed = _tax(amount, billed_rate) if taxable else 0
        difference = expected - billed
        shortfall = max(0, difference)
        overpaid = max(0, -difference)
        if not taxable:
            status = "exempt"
        elif shortfall > 0:
            status = "shortfall"
        elif overpaid > 0:
            status = "overpaid"
        else:
            status = "compliant"
        rows.append(
            {
                "invoice_no": invoice_no,
                "amount": _fmt(amount),
                "billed_rate_pct": _fmt_dec(billed_rate),
                "expected_tax": _fmt(expected),
                "billed_tax": _fmt(billed),
                "shortfall": _fmt(shortfall),
                "overpaid": _fmt(overpaid),
                "status": status,
            }
        )
    rate_ok = all(
        row["status"] == "exempt"
        or (
            _money(row["expected_tax"], field="expected_tax")
            == _tax(_money(row["amount"], field="amount"), dest_rate)
            and _money(row["billed_tax"], field="billed_tax")
            == _tax(_money(row["amount"], field="amount"), Decimal(row["billed_rate_pct"]))
        )
        for row in rows
    )
    shortfall_ok = all(
        _money(row["shortfall"], field="shortfall")
        == max(
            0,
            _money(row["expected_tax"], field="expected_tax") - _money(row["billed_tax"], field="billed_tax"),
        )
        for row in rows
    )
    exclusive_ok = all(
        _money(row["shortfall"], field="shortfall") == 0
        or _money(row["overpaid"], field="overpaid") == 0
        for row in rows
    )
    expected_total = _sum_rows(rows, "expected_tax")
    billed_total = _sum_rows(rows, "billed_tax")
    shortfall_total = _sum_rows(rows, "shortfall")
    overpaid_total = _sum_rows(rows, "overpaid")
    totals = {
        "expected_tax": _fmt(expected_total),
        "billed_tax": _fmt(billed_total),
        "shortfall": _fmt(shortfall_total),
        "overpaid": _fmt(overpaid_total),
    }
    return {
        "task_id": "fin-tax-use-tax-shortfall-audit",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {"dest_rate_pct": _fmt_dec(dest_rate)},
        "rows": rows,
        "totals": totals,
        "proof": {
            "rate_math_tie": rate_ok,
            "shortfall_tie": shortfall_ok,
            "exclusive_tie": exclusive_ok,
            "sum_tie": _money(totals["expected_tax"], field="expected_tax") == expected_total
            and _money(totals["billed_tax"], field="billed_tax") == billed_total
            and _money(totals["shortfall"], field="shortfall") == shortfall_total
            and _money(totals["overpaid"], field="overpaid") == overpaid_total,
        },
    }


def solve_uk_vat(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    period = _text(_param(params, "period"), field="period")
    groups = _by_kind(records, ("sale", "purchase"))
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["sale"]:
        _need(record, ("invoice_no", "net", "rate"), kind="sale")
        invoice_no = _text(record["invoice_no"], field="invoice_no")
        if invoice_no in seen:
            _fail("FIX: Every invoice number must be unique.")
        seen.add(invoice_no)
        net = _money(record["net"], field="net")
        rate, label = _vat_rate(record["rate"], field="rate")
        rows.append(
            {
                "kind": "sale",
                "invoice_no": invoice_no,
                "net": _fmt(net),
                "rate": label,
                "vat": _fmt(_tax(net, rate)),
                "pva": False,
            }
        )
    for record in groups["purchase"]:
        _need(record, ("invoice_no", "net", "rate", "pva"), kind="purchase")
        invoice_no = _text(record["invoice_no"], field="invoice_no")
        if invoice_no in seen:
            _fail("FIX: Every invoice number must be unique.")
        seen.add(invoice_no)
        net = _money(record["net"], field="net")
        rate, label = _vat_rate(record["rate"], field="rate")
        rows.append(
            {
                "kind": "purchase",
                "invoice_no": invoice_no,
                "net": _fmt(net),
                "rate": label,
                "vat": _fmt(_tax(net, rate)),
                "pva": _flag(record["pva"], field="pva"),
            }
        )
    sales = [row for row in rows if row["kind"] == "sale"]
    purchases = [row for row in rows if row["kind"] == "purchase"]
    box1 = _sum_rows(sales, "vat")
    box2 = sum(_money(row["vat"], field="vat") for row in purchases if row["pva"])
    box4 = _sum_rows(purchases, "vat")
    box6 = _sum_rows(sales, "net")
    box7 = _sum_rows(purchases, "net")
    box9 = sum(_money(row["net"], field="net") for row in purchases if row["pva"])
    box3 = box1 + box2
    box5 = box3 - box4
    row_vat_ok = all(
        _money(row["vat"], field="vat")
        == _tax(_money(row["net"], field="net"), Decimal(row["rate"]) if row["rate"] != "exempt" else ZERO)
        for row in rows
    )
    return {
        "task_id": "fin-tax-uk-mtd-9box-vat-return",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {"period": period},
        "rows": rows,
        "totals": {
            "box1": _fmt(box1),
            "box2": _fmt(box2),
            "box3": _fmt(box3),
            "box4": _fmt(box4),
            "box5": _fmt(box5),
            "box6": _fmt(box6),
            "box7": _fmt(box7),
            "box8": "0.00",
            "box9": _fmt(box9),
        },
        "proof": {
            "row_vat_tie": row_vat_ok,
            "box3_tie": box3 == box1 + box2,
            "box5_tie": box5 == box3 - box4,
            "box6_tie": box6 == _sum_rows(sales, "net"),
            "box7_tie": box7 == _sum_rows(purchases, "net"),
            "box8_zero": True,
            "box9_tie": box9 == sum(_money(row["net"], field="net") for row in purchases if row["pva"]),
            "pva_in_box2": box2 == sum(_money(row["vat"], field="vat") for row in purchases if row["pva"]),
        },
    }


def _vat_country(prefix: str) -> str:
    return "GR" if prefix == "EL" else prefix


def _vat_valid(raw: str, customer_country: str) -> bool:
    compact = re.sub(r"[\s.-]", "", raw.strip().upper())
    match = VAT_RE.fullmatch(compact)
    if match is None:
        return False
    return _vat_country(match.group(1)) == customer_country and _vat_country(match.group(1)) in EU_COUNTRIES


def solve_reverse_charge(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    supplier_country = _text(_param(params, "supplier_country"), field="supplier_country").upper()
    if supplier_country not in EU_COUNTRIES:
        _fail("FIX: `supplier_country` must be one EU member state.")
    rate = _pct(_param(params, "rate_pct"), field="rate_pct")
    groups = _by_kind(records, ("invoice",))
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in groups["invoice"]:
        _need(record, ("invoice_no", "net", "customer_country", "vat_id"), kind="invoice")
        invoice_no = _text(record["invoice_no"], field="invoice_no")
        if invoice_no in seen:
            _fail("FIX: Every invoice number must be unique.")
        seen.add(invoice_no)
        net = _money(record["net"], field="net")
        customer_country = _text(record["customer_country"], field="customer_country").upper()
        vat_id = _text(record["vat_id"], field="vat_id")
        valid = _vat_valid(vat_id, customer_country)
        reverse = valid and customer_country != supplier_country
        output_vat = _tax(net, rate)
        input_vat = output_vat if reverse else 0
        rows.append(
            {
                "invoice_no": invoice_no,
                "net": _fmt(net),
                "customer_country": customer_country,
                "vat_id": vat_id,
                "vat_id_valid": valid,
                "status": "reverse" if reverse else "domestic",
                "output_vat": _fmt(output_vat),
                "input_vat": _fmt(input_vat),
                "net_due": _fmt(output_vat - input_vat),
            }
        )
    output_total = _sum_rows(rows, "output_vat")
    input_total = _sum_rows(rows, "input_vat")
    due_total = _sum_rows(rows, "net_due")
    offset_ok = all(
        row["status"] != "reverse"
        or _money(row["output_vat"], field="output_vat") == _money(row["input_vat"], field="input_vat")
        for row in rows
    )
    status_ok = all(
        (row["status"] == "reverse")
        == (row["vat_id_valid"] and row["customer_country"] != supplier_country)
        for row in rows
    )
    return {
        "task_id": "fin-tax-eu-reverse-charge-b2b",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {"supplier_country": supplier_country, "rate_pct": _fmt_dec(rate)},
        "rows": rows,
        "totals": {
            "net_total": _fmt(_sum_rows(rows, "net")),
            "output_vat": _fmt(output_total),
            "input_vat": _fmt(input_total),
            "net_payable": _fmt(due_total),
        },
        "proof": {
            "vat_id_rule": all(row["vat_id_valid"] == _vat_valid(row["vat_id"], row["customer_country"]) for row in rows),
            "cross_border_rule": status_ok,
            "offset_tie": offset_ok,
            "journal_tie": output_total == input_total + due_total,
            "sum_tie": due_total == _sum_rows(rows, "net_due"),
        },
    }


def solve_oss(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    period = _text(_param(params, "period"), field="period")
    groups = _by_kind(records, ("order",))
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    seen: set[str] = set()
    for record in groups["order"]:
        _need(record, ("order_no", "country", "net", "rate_type"), kind="order")
        order_no = _text(record["order_no"], field="order_no")
        if order_no in seen:
            _fail("FIX: Every order number must be unique.")
        seen.add(order_no)
        country = _text(record["country"], field="country").upper()
        if country not in EU_VAT_RATES:
            _fail("FIX: `country` must be one EU member state in the rate table.")
        rate_type = _text(record["rate_type"], field="rate_type").lower()
        if rate_type not in {"standard", "reduced"}:
            _fail("FIX: `rate_type` must be standard or reduced.")
        net = _money(record["net"], field="net")
        rate = EU_VAT_RATES[country][rate_type]
        key = (country, rate_type)
        bucket = grouped.setdefault(
            key,
            {"country": country, "rate_type": rate_type, "rate": rate, "order_count": 0, "net": 0, "tax": 0},
        )
        bucket["order_count"] += 1
        bucket["net"] += net
        bucket["tax"] += _tax(net, rate)
    rows: list[dict[str, Any]] = []
    for key in sorted(grouped):
        bucket = grouped[key]
        rows.append(
            {
                "country": bucket["country"],
                "rate_type": bucket["rate_type"],
                "rate_pct": _fmt_dec(bucket["rate"]),
                "order_count": bucket["order_count"],
                "net": _fmt(bucket["net"]),
                "tax": _fmt(bucket["tax"]),
            }
        )
    rate_ok = all(
        Decimal(row["rate_pct"]) == EU_VAT_RATES[row["country"]][row["rate_type"]] for row in rows
    )
    net_total = _sum_rows(rows, "net")
    tax_total = _sum_rows(rows, "tax")
    totals = {
        "country_count": len({row["country"] for row in rows}),
        "order_count": sum(row["order_count"] for row in rows),
        "net_total": _fmt(net_total),
        "tax_total": _fmt(tax_total),
    }
    return {
        "task_id": "fin-tax-eu-oss-ioss-27country",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {"period": period},
        "rows": rows,
        "totals": totals,
        "proof": {
            "rate_table_applied": rate_ok,
            "table_complete": len(EU_VAT_RATES) == 27,
            "group_sum_tie": totals["order_count"] == len(groups["order"]),
            "total_tie": _money(totals["net_total"], field="net_total") == net_total
            and _money(totals["tax_total"], field="tax_total") == tax_total,
        },
    }


def solve_intrastat(as_of: str, entity: str, params: dict[str, str], records: list[dict[str, str]]) -> dict[str, Any]:
    flow = _text(_param(params, "flow"), field="flow").lower()
    if flow not in {"dispatches", "arrivals", "both"}:
        _fail("FIX: `flow` must be dispatches, arrivals or both.")
    threshold = _money(_param(params, "threshold"), field="threshold")
    groups = _by_kind(records, ("movement",))
    grouped: dict[tuple[str, str, str], dict[str, Any]] = {}
    seen: set[str] = set()
    for record in groups["movement"]:
        _need(record, ("ref", "flow", "cn8", "partner", "mass_kg", "stat_value"), kind="movement")
        ref = _text(record["ref"], field="ref")
        if ref in seen:
            _fail("FIX: Every movement reference must be unique.")
        seen.add(ref)
        row_flow = _text(record["flow"], field="flow").lower()
        if row_flow not in {"dispatch", "arrival"}:
            _fail("FIX: A movement flow must be dispatch or arrival.")
        if flow != "both" and row_flow != FLOW_MAP[flow]:
            continue
        cn8 = _text(record["cn8"], field="cn8")
        if not cn8.isdigit() or len(cn8) != 8:
            _fail("FIX: `cn8` must be one eight digit tariff code.")
        partner = _text(record["partner"], field="partner").upper()
        if partner not in EU_COUNTRIES:
            _fail("FIX: `partner` must be one EU member state.")
        mass = _mass(record["mass_kg"], field="mass_kg")
        value = _money(record["stat_value"], field="stat_value")
        key = (row_flow, cn8, partner)
        bucket = grouped.setdefault(
            key,
            {"flow": row_flow, "cn8": cn8, "partner": partner, "line_count": 0, "mass": ZERO, "value": 0},
        )
        bucket["line_count"] += 1
        bucket["mass"] += mass
        bucket["value"] += value
    rows: list[dict[str, Any]] = []
    for key in sorted(grouped):
        bucket = grouped[key]
        rows.append(
            {
                "flow": bucket["flow"],
                "cn8": bucket["cn8"],
                "partner": bucket["partner"],
                "line_count": bucket["line_count"],
                "mass_kg": _fmt_dec(bucket["mass"], 3),
                "stat_value": _fmt(bucket["value"]),
                "included": bucket["value"] >= threshold,
            }
        )
    included = [row for row in rows if row["included"]]
    dispatch_value = sum(
        _money(row["stat_value"], field="stat_value") for row in included if row["flow"] == "dispatch"
    )
    arrival_value = sum(
        _money(row["stat_value"], field="stat_value") for row in included if row["flow"] == "arrival"
    )
    included_value = _sum_rows(included, "stat_value")
    mass_total = sum(Decimal(row["mass_kg"]) for row in included)
    return {
        "task_id": "fin-tax-eu-intrastat-cn8-roll",
        "as_of_date": as_of,
        "entity": entity,
        "basis": {"flow": flow, "threshold": _fmt(threshold)},
        "rows": rows,
        "totals": {
            "group_count": len(rows),
            "included_groups": len(included),
            "dispatch_value": _fmt(dispatch_value),
            "arrival_value": _fmt(arrival_value),
            "included_value": _fmt(included_value),
            "mass_kg": _fmt_dec(mass_total, 3),
        },
        "proof": {
            "aggregation_tie": included_value == dispatch_value + arrival_value,
            "threshold_rule": all(row["included"] == (_money(row["stat_value"], field="stat_value") >= threshold) for row in rows),
            "flow_rule": flow == "both" or all(row["flow"] == FLOW_MAP[flow] for row in rows),
            "mass_tie": mass_total == sum(Decimal(row["mass_kg"]) for row in included),
        },
    }


SOLVERS = {
    "fin-tax-sales-fips-multi-layer": solve_fips,
    "fin-tax-sales-origin-vs-dest": solve_origin,
    "fin-tax-sales-saas-digital-mat": solve_saas,
    "fin-tax-resale-cert-expiry-audit": solve_resale,
    "fin-tax-marketplace-facil-ded": solve_marketplace,
    "fin-tax-sales-tax-holiday-audit": solve_holiday,
    "fin-tax-apparel-cap-ny-pa-nj-ma": solve_apparel,
    "fin-tax-shipping-mixed-order": solve_shipping,
    "fin-tax-vendor-timely-discount": solve_discount,
    "fin-tax-sales-gl-vs-return-tie": solve_gl,
    "fin-tax-use-tax-shortfall-audit": solve_use_tax,
    "fin-tax-uk-mtd-9box-vat-return": solve_uk_vat,
    "fin-tax-eu-reverse-charge-b2b": solve_reverse_charge,
    "fin-tax-eu-oss-ioss-27country": solve_oss,
    "fin-tax-eu-intrastat-cn8-roll": solve_intrastat,
}


def render_card(card: dict[str, Any]) -> dict[str, Any]:
    task_id, as_of, entity, params, records = _envelope(card)
    return SOLVERS[task_id](as_of, entity, params, records)


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate key")
    return dict(pairs)


def render(raw: str) -> str:
    """Render one raw JSON card string to the canonical compact result text."""
    try:
        card = json.loads(raw, object_pairs_hook=_no_duplicate_keys)
    except (json.JSONDecodeError, ValueError):
        _fail("FIX: The card could not be read as one complete JSON object.")
    return json.dumps(render_card(card), ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
        text = render(raw)
    except CardError as exc:
        print(str(exc))
        return 1
    except (OSError, ValueError, TypeError):
        print("FIX: The card could not be read as one complete JSON object.")
        return 1
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
