#!/usr/bin/env python3
"""Deterministic two-layer checker for the inventory-rop-eoq-calc Project 90 skill.

Layer 1 (`runtime`): case-blind shape and arithmetic-consistency check of the rendered card.
Layer 2 (`grade`):   layer 1 plus an exact field-by-field match against case["expected"].
stdlib only. Every diagnostic names the rule or field, never a computed answer.
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

BASE_KEYS = (
    "sku",
    "annual_demand",
    "order_cost",
    "holding_cost_per_unit",
    "lead_time_days",
    "daily_demand_std",
    "service_level_pct",
    "on_hand",
    "on_order",
)
DEFAULTED_KEYS = frozenset({"daily_demand_std", "service_level_pct", "on_order"})
DEFAULTS = {
    "daily_demand_std": 0,
    "service_level_pct": 95,
    "on_order": 0,
}
DERIVED_KEYS = (
    "eoq",
    "orders_per_year",
    "annual_ordering_cost",
    "annual_holding_cost",
    "daily_demand",
    "z_score",
    "safety_stock",
    "reorder_point",
    "inventory_position",
    "needs_reorder",
    "recommended_order_qty",
)
INT_KEYS = frozenset({"eoq", "safety_stock", "reorder_point", "recommended_order_qty"})
Z_TABLE = {
    Decimal("90"): Decimal("1.2816"),
    Decimal("95"): Decimal("1.6449"),
    Decimal("97.5"): Decimal("1.9600"),
    Decimal("98"): Decimal("2.0537"),
    Decimal("99"): Decimal("2.3263"),
}


def _reject_constant(_token: str) -> Any:
    raise ValueError("non-finite JSON number")


def _number(value: Any, field: str) -> tuple[Decimal | None, str | None]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, f"FIX: {field} must be a JSON number, not a string or object."
    try:
        dec = Decimal(str(value))
    except InvalidOperation:
        return None, f"FIX: {field} must be a finite JSON number."
    if not dec.is_finite():
        return None, f"FIX: {field} must be a finite JSON number."
    return dec, None


def _read_base(card: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    extra = sorted(set(card) - set(BASE_KEYS))
    if extra:
        return None, ["FIX: Remove unexpected keys. Emit only the documented card keys."]
    missing = [key for key in BASE_KEYS if key not in card and key not in DEFAULTED_KEYS]
    if missing:
        return None, ["FIX: Add the missing card key(s). Emit every documented key."]

    sku = card.get("sku")
    if not isinstance(sku, str) or not sku.strip():
        return None, ["FIX: sku must be a non-empty JSON string copied from the SKU line."]

    base: dict[str, Any] = {"sku": sku.strip()}
    for key in BASE_KEYS[1:]:
        raw = card[key] if key in card else DEFAULTS[key]
        dec, fix = _number(raw, key)
        if fix is not None:
            return None, [fix]
        base[key] = dec

    if base["annual_demand"] <= 0:
        return None, ["FIX: annual_demand must be greater than zero."]
    if base["order_cost"] <= 0:
        return None, ["FIX: order_cost must be greater than zero."]
    if base["holding_cost_per_unit"] <= 0:
        return None, ["FIX: holding_cost_per_unit must be greater than zero."]
    if base["lead_time_days"] < 0:
        return None, ["FIX: lead_time_days must be zero or greater."]
    if base["daily_demand_std"] < 0:
        return None, ["FIX: daily_demand_std must be zero or greater."]
    if base["on_hand"] < 0:
        return None, ["FIX: on_hand must be zero or greater."]
    if base["on_order"] < 0:
        return None, ["FIX: on_order must be zero or greater."]
    if base["service_level_pct"] not in Z_TABLE:
        return None, ["FIX: service_level_pct must be one of the supported service levels."]
    return base, []


def _round(value: Decimal, places: int) -> Decimal:
    quantum = Decimal(1).scaleb(-places)
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def compute(base: dict[str, Any]) -> dict[str, Any]:
    demand = base["annual_demand"]
    order_cost = base["order_cost"]
    holding = base["holding_cost_per_unit"]
    lead_time = base["lead_time_days"]
    demand_std = base["daily_demand_std"]
    service = base["service_level_pct"]
    on_hand = base["on_hand"]
    on_order = base["on_order"]

    with localcontext() as ctx:
        ctx.prec = 28
        eoq = int((Decimal(2) * demand * order_cost / holding).sqrt().to_integral_value(rounding=ROUND_HALF_UP))
        if eoq < 1:
            eoq = 1
        orders_per_year = _round(demand / Decimal(eoq), 2)
        annual_ordering_cost = _round((demand / Decimal(eoq)) * order_cost, 2)
        annual_holding_cost = _round((Decimal(eoq) / Decimal(2)) * holding, 2)
        daily_demand = _round(demand / Decimal(365), 4)
        z_score = Z_TABLE[service]
        if demand_std == 0:
            safety_stock = 0
        else:
            safety_stock = int(
                (z_score * demand_std * lead_time.sqrt()).to_integral_value(rounding=ROUND_CEILING)
            )
        reorder_point = int(
            (daily_demand * lead_time + Decimal(safety_stock)).to_integral_value(rounding=ROUND_CEILING)
        )
        inventory_position = on_hand + on_order
        needs_reorder = inventory_position <= reorder_point
        recommended_order_qty = eoq if needs_reorder else 0

    return {
        "eoq": eoq,
        "orders_per_year": orders_per_year,
        "annual_ordering_cost": annual_ordering_cost,
        "annual_holding_cost": annual_holding_cost,
        "daily_demand": daily_demand,
        "z_score": z_score,
        "safety_stock": safety_stock,
        "reorder_point": reorder_point,
        "inventory_position": inventory_position,
        "needs_reorder": needs_reorder,
        "recommended_order_qty": recommended_order_qty,
    }


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty. Output one raw JSON object."]
    if "```" in text:
        return None, ["FIX: Remove markdown code fences. Output ONLY the raw JSON object."]
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be one raw JSON object."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object, not a list or scalar."]
    return data, []


def _matches(candidate: Any, target: Any) -> bool:
    if isinstance(target, bool):
        return isinstance(candidate, bool) and candidate == target
    if isinstance(target, int):
        return isinstance(candidate, int) and not isinstance(candidate, bool) and candidate == target
    if isinstance(target, (int, float, Decimal)):
        if isinstance(candidate, bool) or not isinstance(candidate, (int, float)):
            return False
        try:
            value = Decimal(str(candidate))
        except InvalidOperation:
            return False
        return value.is_finite() and value == Decimal(str(target))
    if isinstance(target, str):
        return isinstance(candidate, str) and candidate == target
    return False


def _derived_fix(candidate: Any, key: str) -> str | None:
    if key == "needs_reorder":
        if not isinstance(candidate, bool):
            return "FIX: needs_reorder must be a JSON boolean."
        return None
    if key in INT_KEYS:
        if not isinstance(candidate, int) or isinstance(candidate, bool):
            return f"FIX: {key} must be a JSON integer."
        if candidate < (1 if key == "eoq" else 0):
            return f"FIX: {key} is out of range."
        return None
    if isinstance(candidate, bool) or not isinstance(candidate, (int, float)):
        return f"FIX: {key} must be a JSON number."
    try:
        value = Decimal(str(candidate))
    except InvalidOperation:
        return f"FIX: {key} must be a finite JSON number."
    return None if value.is_finite() else f"FIX: {key} must be a finite JSON number."


def check_runtime(case_input: Any, output: str) -> list[str]:
    """Return rule-only FIX strings. Empty list means the rendered card is consistent."""
    del case_input
    payload, fixes = _parse_output(output)
    if payload is None:
        return fixes
    expected_keys = set(BASE_KEYS) | set(DERIVED_KEYS)
    extra = sorted(set(payload) - expected_keys)
    if extra:
        return ["FIX: Remove unexpected keys. Emit only the documented result fields."]
    missing = [key for key in (*BASE_KEYS, *DERIVED_KEYS) if key not in payload]
    if missing:
        return ["FIX: Add the missing result field(s). Emit every documented field."]

    base, fixes = _read_base({key: payload[key] for key in BASE_KEYS})
    if base is None:
        return fixes
    for key in DERIVED_KEYS:
        fix = _derived_fix(payload[key], key)
        if fix is not None:
            fixes.append(fix)
    if fixes:
        return fixes

    computed = compute(base)
    for key in DERIVED_KEYS:
        if not _matches(payload[key], computed[key]):
            fixes.append(f"FIX: {key} does not match the deterministic result of the input fields.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    """Layer 1 plus an exact match of all card and derived fields against case["expected"]."""
    errors = check_runtime(case.get("input"), output)
    target = case.get("expected")
    if not isinstance(target, dict):
        return errors + ["FAIL: This case has no structured expected result."]
    payload, fixes = _parse_output(output)
    if payload is None:
        return errors + fixes
    if errors:
        return errors

    base, _ = _read_base({key: target.get(key) for key in BASE_KEYS})
    if base is None:
        return errors + ["FAIL: The expected result is not self-consistent with its input fields."]
    computed = compute(base)
    for key in DERIVED_KEYS:
        if key not in target or not _matches(target[key], computed[key]):
            return errors + ["FAIL: The expected result is not self-consistent with its input fields."]

    for key in (*BASE_KEYS, *DERIVED_KEYS):
        if key not in target or not _matches(payload[key], target[key]):
            errors.append(f"FAIL: {key} does not match the expected result.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"), parse_constant=_reject_constant)
        output = Path(args.output).read_text(encoding="utf-8")
        issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    except (OSError, UnicodeError, ValueError, KeyError, TypeError):
        print("FIX: Could not read the case or output. Resend one raw JSON object.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
