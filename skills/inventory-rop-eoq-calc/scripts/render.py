#!/usr/bin/env python3
"""Deterministic renderer for the inventory-rop-eoq-calc Project 90 skill.

The model copies a flat 9-key card from the SKU brief; this script owns every
computed number with exact Decimal arithmetic. stdlib only, no network, no
subprocess. Prints one JSON card that carries the 9 inputs plus the derived
inventory fields.
"""

from __future__ import annotations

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
Z_TABLE = {
    Decimal("90"): Decimal("1.2816"),
    Decimal("95"): Decimal("1.6449"),
    Decimal("97.5"): Decimal("1.9600"),
    Decimal("98"): Decimal("2.0537"),
    Decimal("99"): Decimal("2.3263"),
}


def _reject_constant(_token: str) -> Any:
    raise ValueError("non-finite JSON number")


def _load_card(raw: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = raw.strip()
    if not text:
        return None, ["FIX: Output is empty. Output one raw JSON object with the nine card keys."]
    if "```" in text:
        return None, ["FIX: Remove markdown code fences. Output ONLY the raw JSON object."]
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError):
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            return None, ["FIX: Output must be one JSON object with the nine card keys."]
        try:
            data = json.loads(text[start : end + 1], parse_constant=_reject_constant)
        except (json.JSONDecodeError, ValueError):
            return None, ["FIX: Output is not valid JSON. Output one raw JSON object with the nine card keys."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object, not a list or scalar."]
    return data, []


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
        return None, ["FIX: Remove unexpected keys. Emit only the nine documented card keys."]
    missing = [key for key in BASE_KEYS if key not in card and key not in DEFAULTED_KEYS]
    if missing:
        return None, ["FIX: Add the missing card key(s). Emit all nine documented keys."]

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
        return None, ["FIX: service_level_pct must be one of 90, 95, 97.5, 98, or 99."]
    return base, []


def _round(value: Decimal, places: int) -> Decimal:
    quantum = Decimal(1).scaleb(-places)
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def _json_number(value: Decimal) -> Any:
    if value == value.to_integral_value():
        return int(value)
    return float(value)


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


def render(raw: str) -> tuple[str | None, list[str]]:
    card, fixes = _load_card(raw)
    if card is None:
        return None, fixes
    base, fixes = _read_base(card)
    if base is None:
        return None, fixes
    result = compute(base)
    payload: dict[str, Any] = {"sku": base["sku"]}
    for key in BASE_KEYS[1:]:
        payload[key] = _json_number(base[key])
    for key in DERIVED_KEYS:
        value = result[key]
        payload[key] = _json_number(value) if isinstance(value, Decimal) else value
    return json.dumps(payload, ensure_ascii=False), []


def main() -> int:
    input_path: str | None = None
    args = sys.argv[1:]
    for idx, arg in enumerate(args):
        if arg == "--input" and idx + 1 < len(args):
            input_path = args[idx + 1]
    if input_path is None:
        print("FIX: Missing --input argument.")
        return 1
    try:
        raw = Path(input_path).read_text(encoding="utf-8")
        rendered, fixes = render(raw)
    except (OSError, UnicodeError, ValueError):
        print("FIX: Could not read the card. Output one raw JSON object with the nine card keys.")
        return 1
    if rendered is None:
        for fix in fixes:
            print(fix)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
