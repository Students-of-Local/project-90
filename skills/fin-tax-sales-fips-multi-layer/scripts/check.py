#!/usr/bin/env python3
"""Deterministic two-layer checker for the fin-tax-sales-fips-multi-layer skill.

Layer 1 (`runtime`): sees only the rendered result. It validates the canonical shape
  for the task id, parses every cent amount with Decimal, re-adds the rows, proves each
  tie-out the result claims, and checks the rule invariants the result itself exposes.
  Diagnostics name the rule that failed, never an expected value: the runtime layer is
  case-blind.
Layer 2 (`grade`): runs Layer 1, then dispatches on the case task id to one of fifteen
  task-specific graders. Each grader compares every expected field, row and proof flag,
  and re-proves the cent totals from the result rows, not from the expected file.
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
TOP_KEYS = ("task_id", "as_of_date", "entity", "basis", "rows", "totals", "proof")
CENT = Decimal("0.01")
ZERO = Decimal("0")
HUNDRED = Decimal("100")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONEY_RE = re.compile(r"^-?\d+\.\d{2}$")
DEC_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
VAT_RE = re.compile(r"^([A-Z]{2})([0-9A-Z]{8,12})$")
STATE_RE = re.compile(r"^[A-Z]{2}$")

ORIGIN_SOURCED = frozenset({"TX", "PA", "OH", "IL"})
FACILITATOR = frozenset({"amazon", "etsy", "ebay", "walmart", "marketplace"})
NY_APPAREL_CAP = 11000
MA_APPAREL_CAP = 17500
FLOW_MAP = {"dispatches": "dispatch", "arrivals": "arrival"}
INPUT_MISMATCH_FIX = (
    "FIX: entity or as_of_date does not match the input brief verbatim; copy them exactly from input"
)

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


def _parse_json(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Print one complete JSON result."]
    if "```" in raw:
        return None, ["FIX: Remove markdown fences. Print one bare JSON result."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be one JSON object starting with a brace and ending with a brace."]
    try:
        data = json.loads(raw, object_pairs_hook=_no_duplicate_keys)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be valid JSON with no repeated keys."]
    if not isinstance(data, dict):
        return None, ["FIX: The top-level JSON value must be one object."]
    return data, []


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate key")
    return dict(pairs)


def _money(value: Any, *, signed: bool = False) -> int | None:
    if not isinstance(value, str) or MONEY_RE.fullmatch(value) is None:
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    if not number.is_finite() or (number < ZERO and not signed):
        return None
    return int((number * 100).to_integral_value(ROUND_HALF_UP))


def _dec(value: Any) -> Decimal | None:
    if not isinstance(value, str) or DEC_RE.fullmatch(value) is None:
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def _pct(value: Any) -> Decimal | None:
    number = _dec(value)
    if number is None or number < ZERO or number > HUNDRED:
        return None
    return number


def _int(value: Any, *, minimum: int = 1) -> int | None:
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        return None
    return value


def _iso(value: Any) -> bool:
    if not isinstance(value, str) or ISO_RE.fullmatch(value) is None:
        return False
    try:
        date(int(value[0:4]), int(value[5:7]), int(value[8:10]))
    except ValueError:
        return False
    return True


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _flag(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), ROUND_HALF_UP))


def _tax(amount_cents: int, rate_pct: Decimal) -> int:
    return _round_cents(Decimal(amount_cents) * rate_pct / HUNDRED)


def _sum(rows: list[dict[str, Any]], key: str, *, signed: bool = False) -> int | None:
    values = [_money(row[key], signed=signed) for row in rows]
    if any(value is None for value in values):
        return None
    return sum(value for value in values if value is not None)


def _allocate(total_cents: int, weights: list[Decimal], indices: list[int]) -> dict[int, int]:
    if not indices:
        return {}
    if total_cents == 0:
        return {index: 0 for index in indices}
    total_weight = sum(weights[index] for index in indices)
    if total_weight <= ZERO:
        return {}
    exact = [Decimal(total_cents) * weights[index] / total_weight for index in indices]
    floors = [int(value.to_integral_value(ROUND_FLOOR)) for value in exact]
    remainder = total_cents - sum(floors)
    order = sorted(range(len(indices)), key=lambda pos: (-(exact[pos] - floors[pos]), indices[pos]))
    for pos in order[:remainder]:
        floors[pos] += 1
    return {indices[pos]: floors[pos] for pos in range(len(indices))}


def _note(fixes: list[str], message: str) -> None:
    if message not in fixes:
        fixes.append(message)


def _exact(mapping: Any, keys: tuple[str, ...], fixes: list[str], label: str) -> bool:
    if not isinstance(mapping, dict) or set(mapping) != set(keys):
        _note(fixes, f"FIX: `{label}` must carry the canonical fields.")
        return False
    return True


def _shape(
    data: dict[str, Any],
    basis_keys: tuple[str, ...],
    row_keys: tuple[str, ...],
    totals_keys: tuple[str, ...],
    proof_keys: tuple[str, ...],
    fixes: list[str],
) -> bool:
    ok = _exact(data.get("basis"), basis_keys, fixes, "basis")
    ok = _exact(data.get("totals"), totals_keys, fixes, "totals") and ok
    ok = _exact(data.get("proof"), proof_keys, fixes, "proof") and ok
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows:
        _note(fixes, "FIX: `rows` must be a non-empty array of row objects.")
        return False
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(row_keys):
            _note(fixes, "FIX: Every row must carry the canonical fields.")
            return False
    return ok


def _row_money(row: dict[str, Any], key: str, fixes: list[str], *, signed: bool = False) -> int | None:
    value = _money(row.get(key), signed=signed)
    if value is None:
        _note(fixes, f"FIX: `{key}` must be a cent amount.")
    return value


def _row_pct(row: dict[str, Any], key: str, fixes: list[str]) -> Decimal | None:
    value = _pct(row.get(key))
    if value is None:
        _note(fixes, f"FIX: `{key}` must be a supported percent.")
    return value


def _row_int(row: dict[str, Any], key: str, fixes: list[str]) -> int | None:
    value = _int(row.get(key))
    if value is None:
        _note(fixes, f"FIX: `{key}` must be a whole count.")
    return value


def _row_text(row: dict[str, Any], key: str, fixes: list[str]) -> str | None:
    value = row.get(key)
    if not _text(value):
        _note(fixes, f"FIX: `{key}` must be a non-empty text value.")
        return None
    return value.strip()


def _row_bool(row: dict[str, Any], key: str, fixes: list[str]) -> bool | None:
    value = _flag(row.get(key))
    if value is None:
        _note(fixes, f"FIX: `{key}` must be a boolean flag.")
    return value


def _row_iso(row: dict[str, Any], key: str, fixes: list[str]) -> str | None:
    value = row.get(key)
    if not _iso(value):
        _note(fixes, f"FIX: `{key}` must be an ISO calendar date.")
        return None
    return value


def _totals_money(totals: dict[str, Any], key: str, fixes: list[str], *, signed: bool = False) -> int | None:
    value = _money(totals.get(key), signed=signed)
    if value is None:
        _note(fixes, f"FIX: `{key}` must be a cent amount.")
    return value


def _proof_true(data: dict[str, Any], fixes: list[str]) -> bool:
    proof = data.get("proof")
    if not isinstance(proof, dict):
        _note(fixes, "FIX: `proof` must be one object.")
        return False
    for key, value in proof.items():
        if value is not True:
            _note(fixes, f"FIX: The `{key}` proof flag is not true.")
            return False
    return True


def _unique_rows(rows: list[dict[str, Any]], key: str, fixes: list[str]) -> None:
    seen: set[str] = set()
    for row in rows:
        value = row.get(key)
        if isinstance(value, str):
            if value in seen:
                _note(fixes, f"FIX: The `{key}` identity repeats.")
            seen.add(value)


def _envelope(data: dict[str, Any]) -> tuple[list[str], str | None]:
    fixes: list[str] = []
    if not isinstance(data, dict) or set(data) != set(TOP_KEYS):
        return ["FIX: The result must carry exactly the canonical top-level fields."], None
    task_id = data.get("task_id")
    if task_id not in TASK_IDS:
        return ["FIX: `task_id` must be one of the fifteen supported ids."], None
    if not _iso(data.get("as_of_date")):
        fixes.append("FIX: `as_of_date` must be an ISO calendar date.")
    if not _text(data.get("entity")):
        fixes.append("FIX: `entity` must be a non-empty text line.")
    return fixes, task_id


def runtime_fips(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("policy", "layer_rates", "combined_rate_pct"),
        ("line_no", "amount", "taxable", "tax"),
        ("amount_total", "taxable_total", "tax_total"),
        ("layer_sum_tie", "line_math_tie", "policy_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    basis = data["basis"]
    policy = basis.get("policy")
    if policy not in {"per_line", "per_invoice"}:
        _note(fixes, "FIX: `policy` must be a supported rounding policy.")
    layer = basis.get("layer_rates")
    layer_keys = ("state_pct", "county_pct", "city_pct", "district_pct")
    if not _exact(layer, layer_keys, fixes, "layer_rates"):
        return fixes
    rates: list[Decimal] = []
    for key in layer_keys:
        value = _pct(layer.get(key))
        if value is None:
            _note(fixes, "FIX: `layer_rates` must carry supported percents.")
            return fixes
        rates.append(value)
    combined = _pct(basis.get("combined_rate_pct"))
    if combined is None:
        _note(fixes, "FIX: `combined_rate_pct` must be a supported percent.")
        return fixes
    if combined != sum(rates, ZERO):
        _note(fixes, "FIX: The combined rate does not re-add the four layers.")
    rows = data["rows"]
    _unique_rows(rows, "line_no", fixes)
    for row in rows:
        line_no = _row_text(row, "line_no", fixes)
        if line_no is not None and not line_no.isdigit():
            _note(fixes, "FIX: `line_no` must be a whole line number.")
        amount = _row_money(row, "amount", fixes)
        tax = _row_money(row, "tax", fixes)
        taxable = _row_bool(row, "taxable", fixes)
        if amount is None or tax is None or taxable is None:
            continue
        expected = _tax(amount, combined) if taxable else 0
        if tax != expected:
            _note(fixes, "FIX: A line tax does not tie to its amount and the combined rate.")
    total_amount = _totals_money(data["totals"], "amount_total", fixes)
    total_taxable = _totals_money(data["totals"], "taxable_total", fixes)
    total_tax = _totals_money(data["totals"], "tax_total", fixes)
    if total_amount is None or total_taxable is None or total_tax is None:
        return fixes
    amount_sum = _sum(rows, "amount")
    taxable_sum = sum(_money(row["amount"]) or 0 for row in rows if row.get("taxable") is True)
    tax_sum = _sum(rows, "tax")
    if amount_sum != total_amount:
        _note(fixes, "FIX: `amount_total` does not re-add the row amounts.")
    if taxable_sum != total_taxable:
        _note(fixes, "FIX: `taxable_total` does not re-add the taxable row amounts.")
    expected_total = tax_sum if policy == "per_line" else _tax(total_taxable, combined)
    if total_tax != expected_total:
        _note(fixes, "FIX: `tax_total` does not tie to the stated rounding policy.")
    _proof_true(data, fixes)
    return fixes


def runtime_origin(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("origin_rate_pct", "dest_rate_pct", "origin_sourced_states"),
        ("order_no", "origin_state", "dest_state", "amount", "sourcing", "rate_pct", "tax"),
        ("amount_total", "tax_total"),
        ("sourcing_rule", "rate_rule", "tax_math_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    basis = data["basis"]
    origin_rate = _pct(basis.get("origin_rate_pct"))
    dest_rate = _pct(basis.get("dest_rate_pct"))
    states = basis.get("origin_sourced_states")
    if origin_rate is None or dest_rate is None or not isinstance(states, list) or not all(isinstance(x, str) for x in states):
        _note(fixes, "FIX: `basis` must carry two rates and the origin-sourced state list.")
        return fixes
    rows = data["rows"]
    _unique_rows(rows, "order_no", fixes)
    for row in rows:
        origin_state = _row_text(row, "origin_state", fixes)
        dest_state = _row_text(row, "dest_state", fixes)
        sourcing = _row_text(row, "sourcing", fixes)
        rate = _row_pct(row, "rate_pct", fixes)
        amount = _row_money(row, "amount", fixes)
        tax = _row_money(row, "tax", fixes)
        if origin_state is None or dest_state is None or sourcing is None or rate is None or amount is None or tax is None:
            continue
        if not STATE_RE.fullmatch(origin_state) or not STATE_RE.fullmatch(dest_state):
            _note(fixes, "FIX: A state code is not two capital letters.")
        if sourcing not in {"origin", "destination"}:
            _note(fixes, "FIX: `sourcing` must be a supported label.")
        expected_source = "origin" if origin_state == dest_state and origin_state in ORIGIN_SOURCED else "destination"
        if sourcing != expected_source:
            _note(fixes, "FIX: The sourcing label does not follow the origin-sourced state rule.")
        expected_rate = origin_rate if sourcing == "origin" else dest_rate
        if rate != expected_rate:
            _note(fixes, "FIX: The applied rate does not match the sourcing label.")
        if tax != _tax(amount, rate):
            _note(fixes, "FIX: A row tax does not tie to its amount and rate.")
    amount_total = _totals_money(data["totals"], "amount_total", fixes)
    tax_total = _totals_money(data["totals"], "tax_total", fixes)
    if amount_total is None or tax_total is None:
        return fixes
    if _sum(rows, "amount") != amount_total:
        _note(fixes, "FIX: `amount_total` does not re-add the row amounts.")
    if _sum(rows, "tax") != tax_total:
        _note(fixes, "FIX: `tax_total` does not re-add the row taxes.")
    _proof_true(data, fixes)
    return fixes


def runtime_saas(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("state", "customer_type", "resale_cert", "rate_pct"),
        ("sku", "category", "amount", "taxable_fraction_pct", "taxable_amount", "tax", "status"),
        ("amount_total", "taxable_total", "tax_total"),
        ("matrix_applied", "resale_exemption", "taxable_math_tie", "tax_math_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    basis = data["basis"]
    state = basis.get("state")
    customer_type = basis.get("customer_type")
    resale_cert = _flag(basis.get("resale_cert"))
    rate = _pct(basis.get("rate_pct"))
    if state not in SAAS_MATRIX or customer_type not in {"b2b", "b2c"} or resale_cert is None or rate is None:
        _note(fixes, "FIX: `basis` must carry a supported state, customer type, certificate flag and rate.")
        return fixes
    exempt = customer_type == "b2b" and resale_cert
    rows = data["rows"]
    _unique_rows(rows, "sku", fixes)
    for row in rows:
        category = _row_text(row, "category", fixes)
        fraction = _row_pct(row, "taxable_fraction_pct", fixes)
        amount = _row_money(row, "amount", fixes)
        taxable_amount = _row_money(row, "taxable_amount", fixes)
        tax = _row_money(row, "tax", fixes)
        status = _row_text(row, "status", fixes)
        if category is None or fraction is None or amount is None or taxable_amount is None or tax is None or status is None:
            continue
        if category not in {"saas", "digital", "service"}:
            _note(fixes, "FIX: `category` is outside the supported matrix labels.")
            continue
        expected_fraction = ZERO if exempt else SAAS_MATRIX[state][category]
        if fraction != expected_fraction:
            _note(fixes, "FIX: A taxable fraction does not follow the state matrix.")
        if taxable_amount != _round_cents(Decimal(amount) * fraction / HUNDRED):
            _note(fixes, "FIX: A taxable amount does not tie to its fraction.")
        if tax != _tax(taxable_amount, rate):
            _note(fixes, "FIX: A row tax does not tie to its taxable amount and rate.")
        expected_status = (
            "resale"
            if exempt
            else ("ex_state" if fraction == ZERO else ("taxable" if fraction == HUNDRED else "partial"))
        )
        if status != expected_status:
            _note(fixes, "FIX: A row status does not follow its taxable fraction.")
    amount_total = _totals_money(data["totals"], "amount_total", fixes)
    taxable_total = _totals_money(data["totals"], "taxable_total", fixes)
    tax_total = _totals_money(data["totals"], "tax_total", fixes)
    if amount_total is None or taxable_total is None or tax_total is None:
        return fixes
    if _sum(rows, "amount") != amount_total:
        _note(fixes, "FIX: `amount_total` does not re-add the row amounts.")
    if _sum(rows, "taxable_amount") != taxable_total:
        _note(fixes, "FIX: `taxable_total` does not re-add the taxable amounts.")
    if _sum(rows, "tax") != tax_total:
        _note(fixes, "FIX: `tax_total` does not re-add the row taxes.")
    _proof_true(data, fixes)
    return fixes


def runtime_resale(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("cert_scope",),
        (
            "order_no",
            "customer",
            "state",
            "date",
            "amount",
            "rate_pct",
            "cert_state",
            "cert_issued",
            "cert_expires",
            "cert_status",
            "exposure_base",
            "exposure_tax",
        ),
        ("order_base", "certified_base", "exposure_base", "exposure_tax"),
        ("every_order_tested", "state_match_rule", "expiry_rule", "exposure_math_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    rows = data["rows"]
    _unique_rows(rows, "order_no", fixes)
    for row in rows:
        state = _row_text(row, "state", fixes)
        status = _row_text(row, "cert_status", fixes)
        cert_state = row.get("cert_state")
        amount = _row_money(row, "amount", fixes)
        rate = _row_pct(row, "rate_pct", fixes)
        exposure_base = _row_money(row, "exposure_base", fixes)
        exposure_tax = _row_money(row, "exposure_tax", fixes)
        order_date = _row_iso(row, "date", fixes)
        if (
            state is None
            or status is None
            or not isinstance(cert_state, str)
            or amount is None
            or rate is None
            or exposure_base is None
            or exposure_tax is None
            or order_date is None
        ):
            continue
        if status not in {"valid", "missing", "mismatch", "future", "expired"}:
            _note(fixes, "FIX: `cert_status` is outside the supported labels.")
            continue
        if status == "missing" and cert_state != "":
            _note(fixes, "FIX: A missing certificate row carries certificate data.")
        if status in {"valid", "expired", "future"} and cert_state != state:
            _note(fixes, "FIX: A dated certificate row does not match the order state.")
        if status == "mismatch" and (cert_state == "" or cert_state == state):
            _note(fixes, "FIX: A state mismatch row does not carry a different certificate state.")
        if status == "valid":
            issued = row.get("cert_issued")
            expires = row.get("cert_expires")
            if not _iso(issued) or not _iso(expires) or not (issued <= order_date <= expires):
                _note(fixes, "FIX: A valid certificate does not cover the order date.")
        if status == "expired":
            expires = row.get("cert_expires")
            if not _iso(expires) or order_date <= expires:
                _note(fixes, "FIX: An expired certificate is not before the order date.")
        if status == "future":
            issued = row.get("cert_issued")
            if not _iso(issued) or order_date >= issued:
                _note(fixes, "FIX: A not-yet-valid certificate is not after the order date.")
        expected_base = 0 if status == "valid" else amount
        if exposure_base != expected_base:
            _note(fixes, "FIX: An exposure base does not follow the certificate status.")
        if exposure_tax != _tax(exposure_base, rate):
            _note(fixes, "FIX: An exposure tax does not tie to its exposure base.")
    order_base = _totals_money(data["totals"], "order_base", fixes)
    certified_base = _totals_money(data["totals"], "certified_base", fixes)
    exposure_total = _totals_money(data["totals"], "exposure_base", fixes)
    exposure_tax_total = _totals_money(data["totals"], "exposure_tax", fixes)
    if order_base is None or certified_base is None or exposure_total is None or exposure_tax_total is None:
        return fixes
    if _sum(rows, "amount") != order_base:
        _note(fixes, "FIX: `order_base` does not re-add the order amounts.")
    if _sum(rows, "exposure_base") != exposure_total:
        _note(fixes, "FIX: `exposure_base` does not re-add the exposure bases.")
    if _sum(rows, "exposure_tax") != exposure_tax_total:
        _note(fixes, "FIX: `exposure_tax` does not re-add the exposure taxes.")
    if certified_base + exposure_total != order_base:
        _note(fixes, "FIX: The certified and exposure bases do not tie to the order base.")
    _proof_true(data, fixes)
    return fixes


def runtime_marketplace(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("state", "rate_pct", "facilitator_channels"),
        ("order_no", "channel", "facilitator", "amount", "taxable_amount", "tax_due"),
        ("gross_sales", "facilitator_deduction", "direct_taxable_sales", "tax_due"),
        ("gross_tie", "facilitator_rule", "tax_math_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    basis = data["basis"]
    rate = _pct(basis.get("rate_pct"))
    channels = basis.get("facilitator_channels")
    if rate is None or not isinstance(channels, list) or not all(isinstance(x, str) for x in channels):
        _note(fixes, "FIX: `basis` must carry a rate and the facilitator channel list.")
        return fixes
    channel_set = {channel.lower() for channel in channels}
    rows = data["rows"]
    _unique_rows(rows, "order_no", fixes)
    for row in rows:
        channel = _row_text(row, "channel", fixes)
        facilitator = _row_bool(row, "facilitator", fixes)
        amount = _row_money(row, "amount", fixes)
        taxable = _row_money(row, "taxable_amount", fixes)
        tax = _row_money(row, "tax_due", fixes)
        if channel is None or facilitator is None or amount is None or taxable is None or tax is None:
            continue
        if facilitator != (channel.lower() in channel_set):
            _note(fixes, "FIX: A facilitator flag does not follow its channel.")
        if taxable != (0 if facilitator else amount):
            _note(fixes, "FIX: A taxable amount does not follow the facilitator flag.")
        if tax != _tax(taxable, rate):
            _note(fixes, "FIX: A tax due does not tie to its taxable amount and rate.")
    gross = _totals_money(data["totals"], "gross_sales", fixes)
    deduction = _totals_money(data["totals"], "facilitator_deduction", fixes)
    direct = _totals_money(data["totals"], "direct_taxable_sales", fixes)
    tax_total = _totals_money(data["totals"], "tax_due", fixes)
    if gross is None or deduction is None or direct is None or tax_total is None:
        return fixes
    if _sum(rows, "amount") != gross:
        _note(fixes, "FIX: `gross_sales` does not re-add the order amounts.")
    if sum(_money(row["amount"]) or 0 for row in rows if row.get("facilitator") is True) != deduction:
        _note(fixes, "FIX: `facilitator_deduction` does not re-add the facilitator orders.")
    if direct + deduction != gross:
        _note(fixes, "FIX: The direct and facilitator sales do not tie to gross sales.")
    if _sum(rows, "tax_due") != tax_total:
        _note(fixes, "FIX: `tax_due` does not re-add the row taxes.")
    _proof_true(data, fixes)
    return fixes


def runtime_holiday(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("state", "holiday_start", "holiday_end", "item_cap", "rate_pct"),
        ("txn_no", "date", "item_price", "qty", "holiday_eligible", "expected_tax", "charged_tax", "variance", "status"),
        ("expected_tax", "charged_tax", "variance", "under_count", "over_count"),
        ("window_rule", "cap_rule", "expected_math_tie", "variance_tie", "status_rule", "sum_tie"),
        fixes,
    ):
        return fixes
    basis = data["basis"]
    start = basis.get("holiday_start")
    end = basis.get("holiday_end")
    cap = _money(basis.get("item_cap"))
    rate = _pct(basis.get("rate_pct"))
    if not _iso(start) or not _iso(end) or cap is None or rate is None:
        _note(fixes, "FIX: `basis` must carry two dates, a cap and a rate.")
        return fixes
    if end < start:
        _note(fixes, "FIX: The holiday window end is before its start.")
    rows = data["rows"]
    _unique_rows(rows, "txn_no", fixes)
    for row in rows:
        txn_date = _row_iso(row, "date", fixes)
        price = _row_money(row, "item_price", fixes)
        qty = _row_int(row, "qty", fixes)
        eligible = _row_bool(row, "holiday_eligible", fixes)
        expected = _row_money(row, "expected_tax", fixes)
        charged = _row_money(row, "charged_tax", fixes)
        variance = _row_money(row, "variance", fixes, signed=True)
        status = _row_text(row, "status", fixes)
        if (
            txn_date is None
            or price is None
            or qty is None
            or eligible is None
            or expected is None
            or charged is None
            or variance is None
            or status is None
        ):
            continue
        expected_eligible = start <= txn_date <= end and price <= cap
        if eligible != expected_eligible:
            _note(fixes, "FIX: A holiday eligibility flag does not follow the window and cap.")
        expected_tax = 0 if eligible else _tax(price * qty, rate)
        if expected != expected_tax:
            _note(fixes, "FIX: An expected tax does not follow the holiday rule.")
        if variance != charged - expected:
            _note(fixes, "FIX: A variance does not tie to charged minus expected tax.")
        expected_status = (
            "correct"
            if variance == 0
            else ("under" if variance < 0 else "over")
        )
        if status != expected_status:
            _note(fixes, "FIX: A status does not follow the variance sign.")
    expected_total = _totals_money(data["totals"], "expected_tax", fixes)
    charged_total = _totals_money(data["totals"], "charged_tax", fixes)
    variance_total = _totals_money(data["totals"], "variance", fixes, signed=True)
    under = data["totals"].get("under_count")
    over = data["totals"].get("over_count")
    if expected_total is None or charged_total is None or variance_total is None:
        return fixes
    if not isinstance(under, int) or isinstance(under, bool) or not isinstance(over, int) or isinstance(over, bool):
        _note(fixes, "FIX: The under and over counts must be whole counts.")
        return fixes
    if _sum(rows, "expected_tax") != expected_total:
        _note(fixes, "FIX: `expected_tax` does not re-add the row taxes.")
    if _sum(rows, "charged_tax") != charged_total:
        _note(fixes, "FIX: `charged_tax` does not re-add the row charges.")
    if charged_total - expected_total != variance_total:
        _note(fixes, "FIX: The variance total does not tie to charged minus expected.")
    if sum(1 for row in rows if row.get("status") == "under") != under:
        _note(fixes, "FIX: The under count does not re-count the rows.")
    if sum(1 for row in rows if row.get("status") == "over") != over:
        _note(fixes, "FIX: The over count does not re-count the rows.")
    _proof_true(data, fixes)
    return fixes


def runtime_apparel(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("state", "rate_pct", "threshold"),
        ("item_no", "price", "formalwear", "taxable_base", "tax", "status"),
        ("price_total", "taxable_base_total", "tax_total"),
        ("threshold_rule", "excess_only_ma", "formalwear_rule", "tax_math_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    basis = data["basis"]
    state = basis.get("state")
    rate = _pct(basis.get("rate_pct"))
    if state not in {"NY", "MA", "PA", "NJ"} or rate is None:
        _note(fixes, "FIX: `basis` must carry a supported apparel state and rate.")
        return fixes
    rows = data["rows"]
    _unique_rows(rows, "item_no", fixes)
    for row in rows:
        price = _row_money(row, "price", fixes)
        formalwear = _row_bool(row, "formalwear", fixes)
        base = _row_money(row, "taxable_base", fixes)
        tax = _row_money(row, "tax", fixes)
        status = _row_text(row, "status", fixes)
        if price is None or formalwear is None or base is None or tax is None or status is None:
            continue
        if state == "NY":
            expected_base = 0 if price <= NY_APPAREL_CAP else price
            expected_status = "exempt" if expected_base == 0 else "full"
        elif state == "MA":
            expected_base = 0 if price <= MA_APPAREL_CAP else price - MA_APPAREL_CAP
            expected_status = "exempt" if expected_base == 0 else "excess"
        else:
            expected_base = price if formalwear else 0
            expected_status = "full" if formalwear else "exempt"
        if base != expected_base:
            _note(fixes, "FIX: A taxable base does not follow the state apparel rule.")
        if status != expected_status:
            _note(fixes, "FIX: A row status does not follow the state apparel rule.")
        if tax != _tax(base, rate):
            _note(fixes, "FIX: A row tax does not tie to its taxable base and rate.")
    price_total = _totals_money(data["totals"], "price_total", fixes)
    base_total = _totals_money(data["totals"], "taxable_base_total", fixes)
    tax_total = _totals_money(data["totals"], "tax_total", fixes)
    if price_total is None or base_total is None or tax_total is None:
        return fixes
    if _sum(rows, "price") != price_total:
        _note(fixes, "FIX: `price_total` does not re-add the item prices.")
    if _sum(rows, "taxable_base") != base_total:
        _note(fixes, "FIX: `taxable_base_total` does not re-add the bases.")
    if _sum(rows, "tax") != tax_total:
        _note(fixes, "FIX: `tax_total` does not re-add the row taxes.")
    _proof_true(data, fixes)
    return fixes


def runtime_shipping(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("state", "shipping_amount", "allocation", "shipping_rule", "rate_pct"),
        ("item_no", "price", "weight", "taxable", "shipping_allocated", "taxable_base", "tax"),
        ("price_total", "shipping_total", "shipping_taxable", "taxable_base_total", "tax_total"),
        ("basis_rule", "taxable_share_tie", "allocation_sum_tie", "tax_math_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    basis = data["basis"]
    shipping = _money(basis.get("shipping_amount"))
    allocation = basis.get("allocation")
    rule = basis.get("shipping_rule")
    rate = _pct(basis.get("rate_pct"))
    if shipping is None or allocation not in {"price", "weight"} or rule not in {"proportional", "exempt"} or rate is None:
        _note(fixes, "FIX: `basis` must carry a shipping amount, basis, rule and rate.")
        return fixes
    rows = data["rows"]
    _unique_rows(rows, "item_no", fixes)
    prices: list[int] = []
    weights: list[Decimal] = []
    taxable_flags: list[bool] = []
    for row in rows:
        price = _row_money(row, "price", fixes)
        weight = _dec(row.get("weight"))
        taxable = _row_bool(row, "taxable", fixes)
        if price is None or weight is None or weight <= ZERO or taxable is None:
            _note(fixes, "FIX: A row needs a price, a positive weight and a taxable flag.")
            return fixes
        prices.append(price)
        weights.append(weight)
        taxable_flags.append(taxable)
    basis_weights = [Decimal(price) if allocation == "price" else weight for price, weight in zip(prices, weights)]
    indices = [index for index, taxable in enumerate(taxable_flags) if taxable]
    if rule == "proportional":
        total_basis = sum(basis_weights, ZERO)
        taxable_basis = sum((basis_weights[index] for index in indices), ZERO)
        share = taxable_basis / total_basis if total_basis > ZERO else ZERO
        expected_shipping = _round_cents(Decimal(shipping) * share)
        expected_alloc = _allocate(expected_shipping, basis_weights, indices)
    else:
        expected_shipping = 0
        expected_alloc = {index: 0 for index in indices}
    for index, row in enumerate(rows):
        allocated = _row_money(row, "shipping_allocated", fixes)
        base = _row_money(row, "taxable_base", fixes)
        tax = _row_money(row, "tax", fixes)
        if allocated is None or base is None or tax is None:
            continue
        if allocated != expected_alloc.get(index, 0):
            _note(fixes, "FIX: A shipping allocation does not follow the largest-remainder rule.")
        expected_base = prices[index] + allocated if taxable_flags[index] else 0
        if base != expected_base:
            _note(fixes, "FIX: A taxable base does not tie to price plus allocated shipping.")
        if tax != _tax(base, rate):
            _note(fixes, "FIX: A row tax does not tie to its taxable base and rate.")
    price_total = _totals_money(data["totals"], "price_total", fixes)
    shipping_total = _totals_money(data["totals"], "shipping_total", fixes)
    shipping_taxable = _totals_money(data["totals"], "shipping_taxable", fixes)
    base_total = _totals_money(data["totals"], "taxable_base_total", fixes)
    tax_total = _totals_money(data["totals"], "tax_total", fixes)
    if price_total is None or shipping_total is None or shipping_taxable is None or base_total is None or tax_total is None:
        return fixes
    if shipping_total != shipping:
        _note(fixes, "FIX: `shipping_total` does not carry the basis shipping amount.")
    if shipping_taxable != expected_shipping:
        _note(fixes, "FIX: `shipping_taxable` does not follow the allocation rule.")
    if _sum(rows, "shipping_allocated") != shipping_taxable:
        _note(fixes, "FIX: The row shipping allocations do not re-add the taxable shipping.")
    if _sum(rows, "price") != price_total:
        _note(fixes, "FIX: `price_total` does not re-add the item prices.")
    if _sum(rows, "taxable_base") != base_total:
        _note(fixes, "FIX: `taxable_base_total` does not re-add the bases.")
    if _sum(rows, "tax") != tax_total:
        _note(fixes, "FIX: `tax_total` does not re-add the row taxes.")
    _proof_true(data, fixes)
    return fixes


def runtime_discount(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("discount_pct", "cap_amount"),
        ("period", "collected", "discount", "net_due"),
        ("collected", "discount", "net_due"),
        ("cap_rule", "net_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    pct = _pct(data["basis"].get("discount_pct"))
    cap = _money(data["basis"].get("cap_amount"))
    if pct is None or cap is None:
        _note(fixes, "FIX: `basis` must carry a discount percent and cap.")
        return fixes
    rows = data["rows"]
    _unique_rows(rows, "period", fixes)
    for row in rows:
        collected = _row_money(row, "collected", fixes)
        discount = _row_money(row, "discount", fixes)
        net = _row_money(row, "net_due", fixes)
        if collected is None or discount is None or net is None:
            continue
        if discount != min(_tax(collected, pct), cap):
            _note(fixes, "FIX: A discount does not follow its percent and cap.")
        if net != collected - discount:
            _note(fixes, "FIX: A net due does not tie to collected minus discount.")
    collected_total = _totals_money(data["totals"], "collected", fixes)
    discount_total = _totals_money(data["totals"], "discount", fixes)
    net_total = _totals_money(data["totals"], "net_due", fixes)
    if collected_total is None or discount_total is None or net_total is None:
        return fixes
    if _sum(rows, "collected") != collected_total:
        _note(fixes, "FIX: `collected` does not re-add the return collections.")
    if _sum(rows, "discount") != discount_total:
        _note(fixes, "FIX: `discount` does not re-add the return discounts.")
    if net_total != collected_total - discount_total:
        _note(fixes, "FIX: `net_due` does not tie to collected minus discount.")
    _proof_true(data, fixes)
    return fixes


def runtime_gl(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("opening_balance",),
        ("kind", "entry_no", "amount", "signed_effect"),
        ("opening_balance", "collected_total", "discount_total", "remitted_total", "ending_balance"),
        ("equation_tie", "sign_rule", "sum_tie"),
        fixes,
    ):
        return fixes
    opening = _money(data["basis"].get("opening_balance"))
    if opening is None:
        _note(fixes, "FIX: `opening_balance` must be a cent amount.")
        return fixes
    rows = data["rows"]
    _unique_rows(rows, "entry_no", fixes)
    for row in rows:
        kind = _row_text(row, "kind", fixes)
        amount = _row_money(row, "amount", fixes)
        effect = _row_money(row, "signed_effect", fixes, signed=True)
        if kind is None or amount is None or effect is None:
            continue
        if kind not in {"collected", "discount", "remit"}:
            _note(fixes, "FIX: `kind` is outside the supported movement labels.")
            continue
        expected = amount if kind == "collected" else -amount
        if effect != expected:
            _note(fixes, "FIX: A signed effect does not follow its movement kind.")
    opening_total = _totals_money(data["totals"], "opening_balance", fixes)
    collected = _totals_money(data["totals"], "collected_total", fixes)
    discounts = _totals_money(data["totals"], "discount_total", fixes)
    remitted = _totals_money(data["totals"], "remitted_total", fixes)
    ending = _totals_money(data["totals"], "ending_balance", fixes, signed=True)
    if opening_total is None or collected is None or discounts is None or remitted is None or ending is None:
        return fixes
    if opening_total != opening:
        _note(fixes, "FIX: `opening_balance` does not match the basis opening balance.")
    if sum(_money(row["amount"]) or 0 for row in rows if row.get("kind") == "collected") != collected:
        _note(fixes, "FIX: `collected_total` does not re-add the collected movements.")
    if sum(_money(row["amount"]) or 0 for row in rows if row.get("kind") == "discount") != discounts:
        _note(fixes, "FIX: `discount_total` does not re-add the discount movements.")
    if sum(_money(row["amount"]) or 0 for row in rows if row.get("kind") == "remit") != remitted:
        _note(fixes, "FIX: `remitted_total` does not re-add the remitted movements.")
    if ending != opening + collected - discounts - remitted:
        _note(fixes, "FIX: The ending balance does not tie to the movement equation.")
    _proof_true(data, fixes)
    return fixes


def runtime_use_tax(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("dest_rate_pct",),
        ("invoice_no", "amount", "billed_rate_pct", "expected_tax", "billed_tax", "shortfall", "overpaid", "status"),
        ("expected_tax", "billed_tax", "shortfall", "overpaid"),
        ("rate_math_tie", "shortfall_tie", "exclusive_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    dest_rate = _pct(data["basis"].get("dest_rate_pct"))
    if dest_rate is None:
        _note(fixes, "FIX: `dest_rate_pct` must be a supported percent.")
        return fixes
    rows = data["rows"]
    _unique_rows(rows, "invoice_no", fixes)
    for row in rows:
        amount = _row_money(row, "amount", fixes)
        billed_rate = _row_pct(row, "billed_rate_pct", fixes)
        expected = _row_money(row, "expected_tax", fixes)
        billed = _row_money(row, "billed_tax", fixes)
        shortfall = _row_money(row, "shortfall", fixes)
        overpaid = _row_money(row, "overpaid", fixes)
        status = _row_text(row, "status", fixes)
        if (
            amount is None
            or billed_rate is None
            or expected is None
            or billed is None
            or shortfall is None
            or overpaid is None
            or status is None
        ):
            continue
        if status not in {"exempt", "shortfall", "overpaid", "compliant"}:
            _note(fixes, "FIX: `status` is outside the supported labels.")
            continue
        if status == "exempt":
            if expected != 0 or billed != 0 or shortfall != 0 or overpaid != 0:
                _note(fixes, "FIX: An exempt invoice carries tax amounts.")
            continue
        expected_tax = _tax(amount, dest_rate)
        billed_tax = _tax(amount, billed_rate)
        if expected != expected_tax or billed != billed_tax:
            _note(fixes, "FIX: A use-tax amount does not tie to its invoice and rate.")
        difference = expected - billed
        if shortfall != max(0, difference) or overpaid != max(0, -difference):
            _note(fixes, "FIX: A shortfall or overpayment does not tie to the tax difference.")
        expected_status = "shortfall" if difference > 0 else ("overpaid" if difference < 0 else "compliant")
        if status != expected_status:
            _note(fixes, "FIX: A status does not follow the tax difference.")
    expected_total = _totals_money(data["totals"], "expected_tax", fixes)
    billed_total = _totals_money(data["totals"], "billed_tax", fixes)
    shortfall_total = _totals_money(data["totals"], "shortfall", fixes)
    overpaid_total = _totals_money(data["totals"], "overpaid", fixes)
    if expected_total is None or billed_total is None or shortfall_total is None or overpaid_total is None:
        return fixes
    if _sum(rows, "expected_tax") != expected_total:
        _note(fixes, "FIX: `expected_tax` does not re-add the invoice taxes.")
    if _sum(rows, "billed_tax") != billed_total:
        _note(fixes, "FIX: `billed_tax` does not re-add the billed taxes.")
    if _sum(rows, "shortfall") != shortfall_total:
        _note(fixes, "FIX: `shortfall` does not re-add the shortfalls.")
    if _sum(rows, "overpaid") != overpaid_total:
        _note(fixes, "FIX: `overpaid` does not re-add the overpayments.")
    _proof_true(data, fixes)
    return fixes


def runtime_uk(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("period",),
        ("kind", "invoice_no", "net", "rate", "vat", "pva"),
        ("box1", "box2", "box3", "box4", "box5", "box6", "box7", "box8", "box9"),
        ("row_vat_tie", "box3_tie", "box5_tie", "box6_tie", "box7_tie", "box8_zero", "box9_tie", "pva_in_box2"),
        fixes,
    ):
        return fixes
    rows = data["rows"]
    _unique_rows(rows, "invoice_no", fixes)
    for row in rows:
        kind = _row_text(row, "kind", fixes)
        rate_label = _row_text(row, "rate", fixes)
        net = _row_money(row, "net", fixes)
        vat = _row_money(row, "vat", fixes)
        pva = _row_bool(row, "pva", fixes)
        if kind is None or rate_label is None or net is None or vat is None or pva is None:
            continue
        if kind not in {"sale", "purchase"}:
            _note(fixes, "FIX: `kind` is outside the supported invoice labels.")
            continue
        if rate_label not in {"20", "5", "0", "exempt"}:
            _note(fixes, "FIX: `rate` is outside the supported VAT labels.")
            continue
        if kind == "sale" and pva:
            _note(fixes, "FIX: A sale carries a postponed VAT flag.")
        rate = Decimal("20") if rate_label == "20" else (Decimal("5") if rate_label == "5" else ZERO)
        if vat != _tax(net, rate):
            _note(fixes, "FIX: An invoice VAT does not tie to its net and rate.")
    totals = data["totals"]
    boxes: dict[str, int] = {}
    for name in ("box1", "box2", "box3", "box4", "box5", "box6", "box7", "box8", "box9"):
        value = _totals_money(totals, name, fixes, signed=name == "box5")
        if value is None:
            return fixes
        boxes[name] = value
    sales = [row for row in rows if row.get("kind") == "sale"]
    purchases = [row for row in rows if row.get("kind") == "purchase"]
    if _sum(sales, "vat") != boxes["box1"]:
        _note(fixes, "FIX: Box 1 does not re-add the sale VAT.")
    if sum(_money(row["vat"]) or 0 for row in purchases if row.get("pva") is True) != boxes["box2"]:
        _note(fixes, "FIX: Box 2 does not re-add the postponed VAT.")
    if boxes["box3"] != boxes["box1"] + boxes["box2"]:
        _note(fixes, "FIX: Box 3 does not tie to Box 1 plus Box 2.")
    if _sum(purchases, "vat") != boxes["box4"]:
        _note(fixes, "FIX: Box 4 does not re-add the purchase VAT.")
    if boxes["box5"] != boxes["box3"] - boxes["box4"]:
        _note(fixes, "FIX: Box 5 does not tie to Box 3 minus Box 4.")
    if _sum(sales, "net") != boxes["box6"]:
        _note(fixes, "FIX: Box 6 does not re-add the sale net values.")
    if _sum(purchases, "net") != boxes["box7"]:
        _note(fixes, "FIX: Box 7 does not re-add the purchase net values.")
    if boxes["box8"] != 0:
        _note(fixes, "FIX: Box 8 must be zero for this task.")
    if sum(_money(row["net"]) or 0 for row in purchases if row.get("pva") is True) != boxes["box9"]:
        _note(fixes, "FIX: Box 9 does not re-add the acquisition net values.")
    _proof_true(data, fixes)
    return fixes


def _vat_country(prefix: str) -> str:
    return "GR" if prefix == "EL" else prefix


def _vat_valid(raw: Any, country: str) -> bool:
    if not isinstance(raw, str):
        return False
    compact = re.sub(r"[\s.-]", "", raw.strip().upper())
    match = VAT_RE.fullmatch(compact)
    if match is None:
        return False
    mapped = _vat_country(match.group(1))
    return mapped == country and mapped in EU_COUNTRIES


def runtime_reverse(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("supplier_country", "rate_pct"),
        ("invoice_no", "net", "customer_country", "vat_id", "vat_id_valid", "status", "output_vat", "input_vat", "net_due"),
        ("net_total", "output_vat", "input_vat", "net_payable"),
        ("vat_id_rule", "cross_border_rule", "offset_tie", "journal_tie", "sum_tie"),
        fixes,
    ):
        return fixes
    supplier = data["basis"].get("supplier_country")
    rate = _pct(data["basis"].get("rate_pct"))
    if supplier not in EU_COUNTRIES or rate is None:
        _note(fixes, "FIX: `basis` must carry an EU supplier country and rate.")
        return fixes
    rows = data["rows"]
    _unique_rows(rows, "invoice_no", fixes)
    for row in rows:
        net = _row_money(row, "net", fixes)
        country = _row_text(row, "customer_country", fixes)
        vat_id = row.get("vat_id")
        valid = _row_bool(row, "vat_id_valid", fixes)
        status = _row_text(row, "status", fixes)
        output = _row_money(row, "output_vat", fixes)
        input_vat = _row_money(row, "input_vat", fixes)
        due = _row_money(row, "net_due", fixes)
        if (
            net is None
            or country is None
            or not isinstance(vat_id, str)
            or valid is None
            or status is None
            or output is None
            or input_vat is None
            or due is None
        ):
            continue
        if country not in EU_COUNTRIES:
            _note(fixes, "FIX: A customer country is outside the EU member states.")
        expected_valid = _vat_valid(vat_id, country)
        if valid != expected_valid:
            _note(fixes, "FIX: A VAT ID validity flag does not follow the ID format and country.")
        expected_status = "reverse" if valid and country != supplier else "domestic"
        if status != expected_status:
            _note(fixes, "FIX: A status does not follow the VAT ID and cross-border rule.")
        expected_output = _tax(net, rate)
        expected_input = expected_output if expected_status == "reverse" else 0
        if output != expected_output or input_vat != expected_input:
            _note(fixes, "FIX: A VAT amount does not follow the reverse-charge rule.")
        if due != output - input_vat:
            _note(fixes, "FIX: A net due does not tie to output minus input VAT.")
    net_total = _totals_money(data["totals"], "net_total", fixes)
    output_total = _totals_money(data["totals"], "output_vat", fixes)
    input_total = _totals_money(data["totals"], "input_vat", fixes)
    due_total = _totals_money(data["totals"], "net_payable", fixes)
    if net_total is None or output_total is None or input_total is None or due_total is None:
        return fixes
    if _sum(rows, "net") != net_total:
        _note(fixes, "FIX: `net_total` does not re-add the invoice nets.")
    if _sum(rows, "output_vat") != output_total:
        _note(fixes, "FIX: `output_vat` does not re-add the output VAT.")
    if _sum(rows, "input_vat") != input_total:
        _note(fixes, "FIX: `input_vat` does not re-add the input VAT.")
    if due_total != output_total - input_total:
        _note(fixes, "FIX: `net_payable` does not tie to output minus input VAT.")
    _proof_true(data, fixes)
    return fixes


def runtime_oss(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("period",),
        ("country", "rate_type", "rate_pct", "order_count", "net", "tax"),
        ("country_count", "order_count", "net_total", "tax_total"),
        ("rate_table_applied", "table_complete", "group_sum_tie", "total_tie"),
        fixes,
    ):
        return fixes
    rows = data["rows"]
    for row in rows:
        country = _row_text(row, "country", fixes)
        rate_type = _row_text(row, "rate_type", fixes)
        rate = _row_pct(row, "rate_pct", fixes)
        count = _row_int(row, "order_count", fixes)
        net = _row_money(row, "net", fixes)
        tax = _row_money(row, "tax", fixes)
        if country is None or rate_type is None or rate is None or count is None or net is None or tax is None:
            continue
        if country not in EU_VAT_RATES:
            _note(fixes, "FIX: A country is outside the EU rate table.")
            continue
        if rate_type not in {"standard", "reduced"}:
            _note(fixes, "FIX: `rate_type` is outside the supported labels.")
            continue
        if rate != EU_VAT_RATES[country][rate_type]:
            _note(fixes, "FIX: A row rate does not match the EU rate table.")
        if tax > net:
            _note(fixes, "FIX: A row tax exceeds any supported rate of its net.")
    country_count = data["totals"].get("country_count")
    order_count = data["totals"].get("order_count")
    net_total = _totals_money(data["totals"], "net_total", fixes)
    tax_total = _totals_money(data["totals"], "tax_total", fixes)
    if (
        not isinstance(country_count, int)
        or isinstance(country_count, bool)
        or not isinstance(order_count, int)
        or isinstance(order_count, bool)
        or net_total is None
        or tax_total is None
    ):
        _note(fixes, "FIX: `totals` must carry whole counts and cent totals.")
        return fixes
    if country_count != len({row.get("country") for row in rows}):
        _note(fixes, "FIX: `country_count` does not re-count the distinct countries.")
    if order_count != sum(row.get("order_count") for row in rows if isinstance(row.get("order_count"), int)):
        _note(fixes, "FIX: `order_count` does not re-add the group order counts.")
    if _sum(rows, "net") != net_total:
        _note(fixes, "FIX: `net_total` does not re-add the group nets.")
    if _sum(rows, "tax") != tax_total:
        _note(fixes, "FIX: `tax_total` does not re-add the group taxes.")
    _proof_true(data, fixes)
    return fixes


def runtime_intrastat(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if not _shape(
        data,
        ("flow", "threshold"),
        ("flow", "cn8", "partner", "line_count", "mass_kg", "stat_value", "included"),
        ("group_count", "included_groups", "dispatch_value", "arrival_value", "included_value", "mass_kg"),
        ("aggregation_tie", "threshold_rule", "flow_rule", "mass_tie"),
        fixes,
    ):
        return fixes
    flow = data["basis"].get("flow")
    threshold = _money(data["basis"].get("threshold"))
    if flow not in {"dispatches", "arrivals", "both"} or threshold is None:
        _note(fixes, "FIX: `basis` must carry a supported flow and threshold.")
        return fixes
    rows = data["rows"]
    for row in rows:
        row_flow = _row_text(row, "flow", fixes)
        cn8 = _row_text(row, "cn8", fixes)
        partner = _row_text(row, "partner", fixes)
        count = _row_int(row, "line_count", fixes)
        mass = _dec(row.get("mass_kg"))
        value = _row_money(row, "stat_value", fixes)
        included = _row_bool(row, "included", fixes)
        if row_flow is None or cn8 is None or partner is None or count is None or mass is None or value is None or included is None:
            continue
        if row_flow not in {"dispatch", "arrival"}:
            _note(fixes, "FIX: `flow` is outside the supported movement labels.")
        if flow != "both" and row_flow != FLOW_MAP[flow]:
            _note(fixes, "FIX: A row flow does not match the basis flow.")
        if not cn8.isdigit() or len(cn8) != 8:
            _note(fixes, "FIX: `cn8` must be one eight digit tariff code.")
        if partner not in EU_COUNTRIES:
            _note(fixes, "FIX: A partner country is outside the EU member states.")
        if mass < ZERO:
            _note(fixes, "FIX: `mass_kg` must be non-negative.")
        if included != (value >= threshold):
            _note(fixes, "FIX: An inclusion flag does not follow the threshold.")
    group_count = data["totals"].get("group_count")
    included_groups = data["totals"].get("included_groups")
    dispatch = _totals_money(data["totals"], "dispatch_value", fixes)
    arrival = _totals_money(data["totals"], "arrival_value", fixes)
    included_value = _totals_money(data["totals"], "included_value", fixes)
    mass_total = _dec(data["totals"].get("mass_kg"))
    if (
        not isinstance(group_count, int)
        or isinstance(group_count, bool)
        or not isinstance(included_groups, int)
        or isinstance(included_groups, bool)
        or dispatch is None
        or arrival is None
        or included_value is None
        or mass_total is None
    ):
        _note(fixes, "FIX: `totals` must carry whole counts, values and mass.")
        return fixes
    if group_count != len(rows):
        _note(fixes, "FIX: `group_count` does not re-count the rows.")
    if included_groups != sum(1 for row in rows if row.get("included") is True):
        _note(fixes, "FIX: `included_groups` does not re-count the included rows.")
    if dispatch != sum(_money(row["stat_value"]) or 0 for row in rows if row.get("included") is True and row.get("flow") == "dispatch"):
        _note(fixes, "FIX: `dispatch_value` does not re-add the included dispatch values.")
    if arrival != sum(_money(row["stat_value"]) or 0 for row in rows if row.get("included") is True and row.get("flow") == "arrival"):
        _note(fixes, "FIX: `arrival_value` does not re-add the included arrival values.")
    if included_value != dispatch + arrival:
        _note(fixes, "FIX: `included_value` does not tie to dispatch plus arrival.")
    if mass_total != sum(Decimal(row["mass_kg"]) for row in rows if row.get("included") is True and isinstance(row.get("mass_kg"), str)):
        _note(fixes, "FIX: `mass_kg` does not re-add the included group mass.")
    _proof_true(data, fixes)
    return fixes


RUNTIME = {
    "fin-tax-sales-fips-multi-layer": runtime_fips,
    "fin-tax-sales-origin-vs-dest": runtime_origin,
    "fin-tax-sales-saas-digital-mat": runtime_saas,
    "fin-tax-resale-cert-expiry-audit": runtime_resale,
    "fin-tax-marketplace-facil-ded": runtime_marketplace,
    "fin-tax-sales-tax-holiday-audit": runtime_holiday,
    "fin-tax-apparel-cap-ny-pa-nj-ma": runtime_apparel,
    "fin-tax-shipping-mixed-order": runtime_shipping,
    "fin-tax-vendor-timely-discount": runtime_discount,
    "fin-tax-sales-gl-vs-return-tie": runtime_gl,
    "fin-tax-use-tax-shortfall-audit": runtime_use_tax,
    "fin-tax-uk-mtd-9box-vat-return": runtime_uk,
    "fin-tax-eu-reverse-charge-b2b": runtime_reverse,
    "fin-tax-eu-oss-ioss-27country": runtime_oss,
    "fin-tax-eu-intrastat-cn8-roll": runtime_intrastat,
}


def _brief_value(case_input: Any, label: str) -> str | None:
    if not isinstance(case_input, str):
        return None
    pattern = re.compile(rf"^\s*{label}\s*:\s*(.*\S)\s*$", re.IGNORECASE)
    for line in case_input.splitlines():
        match = pattern.match(line)
        if match is not None:
            return match.group(1)
    return None


def _grounded_fixes(case_input: Any, data: dict[str, Any]) -> list[str]:
    for key, label in (("as_of_date", "as_of"), ("entity", "entity")):
        expected = _brief_value(case_input, label)
        if expected is not None and data.get(key) != expected:
            return [INPUT_MISMATCH_FIX]
    return []


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse_json(output)
    if fixes or data is None:
        return fixes
    envelope, task_id = _envelope(data)
    if envelope or task_id is None:
        return envelope
    grounding = _grounded_fixes(case_input, data)
    if grounding:
        return grounding
    return RUNTIME[task_id](data)


def _walk(expected: Any, actual: Any, path: str, errors: list[str]) -> None:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            errors.append(f"FAIL: `{path}` is not the expected object")
            return
        for key, value in expected.items():
            if key not in actual:
                errors.append(f"FAIL: `{path}.{key}` is missing")
            else:
                _walk(value, actual[key], f"{path}.{key}", errors)
        for key in actual:
            if key not in expected:
                errors.append(f"FAIL: `{path}.{key}` is not expected")
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            errors.append(f"FAIL: `{path}` does not have the expected row count")
            return
        for index, value in enumerate(expected):
            _walk(value, actual[index], f"{path}[{index}]", errors)
    else:
        if isinstance(expected, bool) or isinstance(actual, bool):
            if expected is not actual:
                errors.append(f"FAIL: `{path}` does not match the expected value")
        elif expected != actual:
            errors.append(f"FAIL: `{path}` does not match the expected value")


def _grade_fips(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    rows = data["rows"]
    totals = data["totals"]
    if _sum(rows, "amount") != _money(totals["amount_total"]):
        errors.append("FAIL: the amount total does not re-add the invoice lines")
    if _sum(rows, "tax") != _money(totals["tax_total"]) and data["basis"]["policy"] != "per_invoice":
        errors.append("FAIL: the per-line tax total does not re-add the line taxes")
    if data["basis"]["policy"] == "per_invoice":
        if _money(totals["tax_total"]) != _tax(_money(totals["taxable_total"]), Decimal(data["basis"]["combined_rate_pct"])):
            errors.append("FAIL: the per-invoice tax total does not tie to the taxable base")


def _grade_origin(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _sum(data["rows"], "tax") != _money(data["totals"]["tax_total"]):
        errors.append("FAIL: the tax total does not re-add the sourced rows")
    if sum(1 for row in data["rows"] if row["sourcing"] == "origin") != sum(
        1 for row in expected["rows"] if row["sourcing"] == "origin"
    ):
        errors.append("FAIL: the origin-sourced row count does not match the expected sourcing")


def _grade_saas(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _sum(data["rows"], "taxable_amount") != _money(data["totals"]["taxable_total"]):
        errors.append("FAIL: the taxable total does not re-add the matrix amounts")
    if _sum(data["rows"], "tax") != _money(data["totals"]["tax_total"]):
        errors.append("FAIL: the tax total does not re-add the item taxes")


def _grade_resale(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    certified = sum(_money(row["amount"]) for row in data["rows"] if row["cert_status"] == "valid")
    if certified != _money(data["totals"]["certified_base"]):
        errors.append("FAIL: the certified base does not re-add the valid certificate orders")
    if _money(data["totals"]["certified_base"]) + _money(data["totals"]["exposure_base"]) != _money(
        data["totals"]["order_base"]
    ):
        errors.append("FAIL: the certified and exposure bases do not tie to the order base")


def _grade_marketplace(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _sum(data["rows"], "taxable_amount") != _money(data["totals"]["direct_taxable_sales"]):
        errors.append("FAIL: the direct taxable sales do not re-add the non-facilitator orders")
    if _money(data["totals"]["facilitator_deduction"]) + _money(data["totals"]["direct_taxable_sales"]) != _money(
        data["totals"]["gross_sales"]
    ):
        errors.append("FAIL: the facilitator deduction and direct sales do not tie to gross sales")


def _grade_holiday(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _sum(data["rows"], "variance", signed=True) != _money(data["totals"]["variance"], signed=True):
        errors.append("FAIL: the variance total does not re-add the row variances")
    if _money(data["totals"]["charged_tax"]) - _money(data["totals"]["expected_tax"]) != _money(
        data["totals"]["variance"], signed=True
    ):
        errors.append("FAIL: the variance total does not tie to charged minus expected")


def _grade_apparel(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _sum(data["rows"], "price") != _money(data["totals"]["price_total"]):
        errors.append("FAIL: the price total does not re-add the item prices")
    if _sum(data["rows"], "taxable_base") != _money(data["totals"]["taxable_base_total"]):
        errors.append("FAIL: the taxable base total does not re-add the item bases")


def _grade_shipping(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _sum(data["rows"], "shipping_allocated") != _money(data["totals"]["shipping_taxable"]):
        errors.append("FAIL: the shipping allocations do not re-add the taxable shipping")
    if _sum(data["rows"], "tax") != _money(data["totals"]["tax_total"]):
        errors.append("FAIL: the tax total does not re-add the line taxes")


def _grade_discount(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _sum(data["rows"], "discount") != _money(data["totals"]["discount"]):
        errors.append("FAIL: the discount total does not re-add the return discounts")
    if _money(data["totals"]["net_due"]) != _money(data["totals"]["collected"]) - _money(data["totals"]["discount"]):
        errors.append("FAIL: the net due does not tie to collected minus discount")


def _grade_gl(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    ending = (
        _money(data["totals"]["opening_balance"])
        + _money(data["totals"]["collected_total"])
        - _money(data["totals"]["discount_total"])
        - _money(data["totals"]["remitted_total"])
    )
    if ending != _money(data["totals"]["ending_balance"], signed=True):
        errors.append("FAIL: the ending balance does not tie to the movement equation")
    if _sum(data["rows"], "signed_effect", signed=True) != _money(data["totals"]["ending_balance"], signed=True) - _money(
        data["totals"]["opening_balance"]
    ):
        errors.append("FAIL: the signed movement total does not tie to the balance change")


def _grade_use_tax(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _sum(data["rows"], "shortfall") != _money(data["totals"]["shortfall"]):
        errors.append("FAIL: the shortfall total does not re-add the invoice shortfalls")
    if _sum(data["rows"], "expected_tax") != _money(data["totals"]["expected_tax"]):
        errors.append("FAIL: the expected tax total does not re-add the invoice taxes")


def _grade_uk(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    totals = data["totals"]
    if _money(totals["box5"], signed=True) != _money(totals["box3"]) - _money(totals["box4"]):
        errors.append("FAIL: Box 5 does not tie to Box 3 minus Box 4")
    if _money(totals["box3"]) != _money(totals["box1"]) + _money(totals["box2"]):
        errors.append("FAIL: Box 3 does not tie to Box 1 plus Box 2")


def _grade_reverse(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _money(data["totals"]["output_vat"]) != _money(data["totals"]["input_vat"]) + _money(
        data["totals"]["net_payable"]
    ):
        errors.append("FAIL: output VAT does not tie to input VAT plus net payable")
    for row in data["rows"]:
        if row["status"] == "reverse" and _money(row["output_vat"]) != _money(row["input_vat"]):
            errors.append("FAIL: a reverse-charge row does not offset output and input VAT")


def _grade_oss(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    if _sum(data["rows"], "net") != _money(data["totals"]["net_total"]):
        errors.append("FAIL: the net total does not re-add the country groups")
    if _sum(data["rows"], "tax") != _money(data["totals"]["tax_total"]):
        errors.append("FAIL: the tax total does not re-add the country groups")


def _grade_intrastat(data: dict[str, Any], expected: dict[str, Any], errors: list[str]) -> None:
    _walk(expected, data, "result", errors)
    included = [row for row in data["rows"] if row["included"]]
    if _sum(included, "stat_value") != _money(data["totals"]["included_value"]):
        errors.append("FAIL: the included value does not re-add the included groups")
    if _money(data["totals"]["dispatch_value"]) + _money(data["totals"]["arrival_value"]) != _money(
        data["totals"]["included_value"]
    ):
        errors.append("FAIL: dispatch and arrival values do not tie to the included value")


GRADERS = {
    "fin-tax-sales-fips-multi-layer": _grade_fips,
    "fin-tax-sales-origin-vs-dest": _grade_origin,
    "fin-tax-sales-saas-digital-mat": _grade_saas,
    "fin-tax-resale-cert-expiry-audit": _grade_resale,
    "fin-tax-marketplace-facil-ded": _grade_marketplace,
    "fin-tax-sales-tax-holiday-audit": _grade_holiday,
    "fin-tax-apparel-cap-ny-pa-nj-ma": _grade_apparel,
    "fin-tax-shipping-mixed-order": _grade_shipping,
    "fin-tax-vendor-timely-discount": _grade_discount,
    "fin-tax-sales-gl-vs-return-tie": _grade_gl,
    "fin-tax-use-tax-shortfall-audit": _grade_use_tax,
    "fin-tax-uk-mtd-9box-vat-return": _grade_uk,
    "fin-tax-eu-reverse-charge-b2b": _grade_reverse,
    "fin-tax-eu-oss-ioss-27country": _grade_oss,
    "fin-tax-eu-intrastat-cn8-roll": _grade_intrastat,
}


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    task_id = case.get("task_id")
    if task_id not in GRADERS:
        return ["FIX: The case task id is not one of the fifteen supported ids."]
    fixes = check_runtime(case.get("input", ""), output)
    if fixes:
        return fixes
    data, _ = _parse_json(output)
    if data is None:
        return ["FIX: Output must be one JSON object."]
    errors: list[str] = []
    if data.get("task_id") != task_id:
        errors.append("FAIL: the result task id does not match the case task id")
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: The case carries no expected result."]
    GRADERS[task_id](data, expected, errors)
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
        issues = check_runtime(case.get("input", ""), output) if args.phase == "runtime" else check_grade(case, output)
    except (OSError, ValueError, KeyError, TypeError):
        print("FIX: The case or the output could not be read.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
