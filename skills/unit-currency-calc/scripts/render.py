#!/usr/bin/env python3
"""Deterministic calculation engine for the unit-currency-calc Project 90 skill.

The student model only maps the request into a small JSON op card (ops, numbers, unit
symbols, rounding rule). This script owns the arithmetic: the documented conversion
table, percentages, margin/markup, simple and compound interest, a supplied FX rate
(never fetched), and half-away-from-zero rounding. It prints one raw JSON object:

    {"value": <number>, "unit": <string|null>, "steps": [{"op", "value", "unit"}, ...]}

On a malformed or unknown card it prints FIX lines and exits 1. stdlib only.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

# --- documented conversion table: unit -> (dimension, factor to that dimension's base unit)
BASE_UNITS = {
    # length, base metre
    "mi": ("length", Decimal("1609.344")),
    "km": ("length", Decimal("1000")),
    "m": ("length", Decimal("1")),
    "cm": ("length", Decimal("0.01")),
    "mm": ("length", Decimal("0.001")),
    "ft": ("length", Decimal("0.3048")),
    "in": ("length", Decimal("0.0254")),
    "yd": ("length", Decimal("0.9144")),
    "nmi": ("length", Decimal("1852")),
    # mass, base gram
    "kg": ("mass", Decimal("1000")),
    "g": ("mass", Decimal("1")),
    "mg": ("mass", Decimal("0.001")),
    "lb": ("mass", Decimal("453.59237")),
    "oz": ("mass", Decimal("28.349523125")),
    "t": ("mass", Decimal("1000000")),
    "st": ("mass", Decimal("6350.29318")),
    # volume, base litre
    "L": ("volume", Decimal("1")),
    "mL": ("volume", Decimal("0.001")),
    "gal": ("volume", Decimal("3.785411784")),
    "qt": ("volume", Decimal("0.946352946")),
    "pt": ("volume", Decimal("0.473176473")),
    "cup": ("volume", Decimal("0.2365882365")),
    "floz": ("volume", Decimal("0.0295735295625")),
    "tbsp": ("volume", Decimal("0.01478676478125")),
    "tsp": ("volume", Decimal("0.00492892159375")),
    "m3": ("volume", Decimal("1000")),
    # speed, base km/h
    "mph": ("speed", Decimal("1.609344")),
    "km/h": ("speed", Decimal("1")),
    "m/s": ("speed", Decimal("3.6")),
    "knot": ("speed", Decimal("1.852")),
    # area, base square metre
    "acre": ("area", Decimal("4046.8564224")),
    "m2": ("area", Decimal("1")),
    "ft2": ("area", Decimal("0.09290304")),
    "km2": ("area", Decimal("1000000")),
    "ha": ("area", Decimal("10000")),
    "sqmi": ("area", Decimal("2589988.110336")),
    # data, base byte (decimal and binary prefixes stay distinct)
    "GB": ("data", Decimal("1000000000")),
    "GiB": ("data", Decimal("1073741824")),
    "MB": ("data", Decimal("1000000")),
    "MiB": ("data", Decimal("1048576")),
    "TB": ("data", Decimal("1000000000000")),
    "TiB": ("data", Decimal("1099511627776")),
    "KB": ("data", Decimal("1000")),
    "KiB": ("data", Decimal("1024")),
    "byte": ("data", Decimal("1")),
    "bit": ("data", Decimal("0.125")),
    # time, base second
    "h": ("time", Decimal("3600")),
    "min": ("time", Decimal("60")),
    "s": ("time", Decimal("1")),
    "ms": ("time", Decimal("0.001")),
    "day": ("time", Decimal("86400")),
    "week": ("time", Decimal("604800")),
}
TEMPERATURE_UNITS = ("C", "F", "K")
KNOWN_OPS = (
    "convert",
    "percent_of",
    "percent_change",
    "margin",
    "markup",
    "rate",
    "interest_simple",
    "interest_compound",
    "fx",
    "add",
    "mul",
)


def _unit_symbol(raw) -> str:
    text = str(raw).strip()
    for suffix in ("°", "degrees "):
        if text.lower().startswith(suffix):
            text = text[len(suffix) :].strip()
    return text


def _number(raw):
    """A finite Decimal from a JSON number or numeric string, else None."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        try:
            value = Decimal(str(raw))
        except InvalidOperation:
            return None
        return value if value.is_finite() else None
    if isinstance(raw, str):
        text = raw.strip().replace(",", "").replace("$", "").replace("%", "")
        try:
            value = Decimal(text)
        except InvalidOperation:
            return None
        return value if value.is_finite() else None
    return None


def _rounding_rule(raw) -> tuple[str, int] | None:
    text = str(raw if raw is not None else "2dp").strip().lower().replace(" ", "")
    if text in {"int", "integer", "whole", "0dp", "nearest"}:
        return ("dp", 0)
    if text in {"none", "no", "exact", "unrounded"}:
        return ("none", 0)
    if text.endswith("dp") and text[:-2].isdigit():
        return ("dp", int(text[:-2]))
    if text.isdigit():
        return ("dp", int(text))
    return None


def _temp_to_celsius(value: Decimal, unit: str) -> Decimal:
    if unit == "C":
        return value
    if unit == "F":
        return (value - Decimal(32)) * Decimal(5) / Decimal(9)
    return value - Decimal("273.15")


def _from_celsius(value: Decimal, unit: str) -> Decimal:
    if unit == "C":
        return value
    if unit == "F":
        return value * Decimal(9) / Decimal(5) + Decimal(32)
    return value + Decimal("273.15")


def _convert(value: Decimal, source: str, target: str):
    if source in TEMPERATURE_UNITS or target in TEMPERATURE_UNITS:
        if source not in TEMPERATURE_UNITS or target not in TEMPERATURE_UNITS:
            return None
        return _from_celsius(_temp_to_celsius(value, source), target)
    left = BASE_UNITS.get(source)
    right = BASE_UNITS.get(target)
    if left is None or right is None or left[0] != right[0]:
        return None
    return value * left[1] / right[1]


def _round(value: Decimal, rule: tuple[str, int]) -> Decimal:
    kind, digits = rule
    if kind == "none":
        return value
    quantum = Decimal(1).scaleb(-digits)
    return value.quantize(quantum)


def _num_out(value: Decimal):
    if value == value.to_integral_value():
        return int(value)
    return float(value)


def _short(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    return text


def _evaluate(card: dict, rule: tuple[str, int]):
    ops = card.get("ops")
    if not isinstance(ops, list) or not ops:
        return None, 'FIX: The card needs a non-empty "ops" list, one op per action.'
    if len(ops) > 8:
        return (
            None,
            "FIX: Use at most 8 ops; split the request instead of listing more.",
        )

    value = None
    unit = None
    steps = []
    for index, op in enumerate(ops):
        if not isinstance(op, dict):
            return (
                None,
                'FIX: Every entry of "ops" must be a JSON object with an "op" key.',
            )
        kind = str(op.get("op", "")).strip()
        if kind not in KNOWN_OPS:
            return None, (
                "FIX: Unknown op "
                + repr(kind)
                + ". Use one of: "
                + ", ".join(KNOWN_OPS)
                + "."
            )
        if index == 0:
            start = _number(op.get("value"))
            if start is None:
                return (
                    None,
                    'FIX: The first op needs a numeric "value" with the starting amount.',
                )
            value = start
        # Later ops read the running result; a "value" field there is ignored on purpose.

        if kind == "convert":
            source = _unit_symbol(op.get("from", ""))
            target = _unit_symbol(op.get("to", ""))
            result = _convert(value, source, target)
            if result is None:
                return None, (
                    "FIX: Cannot convert "
                    + (repr(source) or "?")
                    + " to "
                    + (repr(target) or "?")
                    + ". Use two symbols from the same table row in the skill."
                )
            label = _short(value) + " " + source + " to " + target
            value, unit = result, target
        elif kind in {"percent_of", "percent_change", "margin", "markup"}:
            pct = _number(op.get("pct"))
            if pct is None:
                return None, 'FIX: Op "' + kind + '" needs a numeric "pct".'
            if kind == "percent_of":
                label = _short(pct) + "% of " + _short(value)
                value = value * pct / Decimal(100)
            elif kind == "percent_change":
                sign = "+" if pct >= 0 else ""
                label = sign + _short(pct) + "% change"
                value = value * (Decimal(1) + pct / Decimal(100))
            elif kind == "margin":
                if pct >= 100:
                    return None, "FIX: A margin must be below 100%."
                label = "price at " + _short(pct) + "% margin"
                value = value / (Decimal(1) - pct / Decimal(100))
            else:
                label = _short(pct) + "% markup"
                value = value * (Decimal(1) + pct / Decimal(100))
        elif kind == "rate":
            base = _number(op.get("base"))
            if base is None or base == 0:
                return None, 'FIX: Op "rate" needs a non-zero numeric "base".'
            label = _short(value) + " of " + _short(base) + " as percent"
            value = value / base * Decimal(100)
            unit = "%"
        elif kind in {"interest_simple", "interest_compound"}:
            rate = _number(op.get("rate"))
            years = _number(op.get("years"))
            if rate is None or years is None:
                return None, 'FIX: Op "' + kind + '" needs numeric "rate" and "years".'
            label = _short(rate) + "% for " + _short(years) + " years"
            if kind == "interest_simple":
                value = value * (Decimal(1) + rate * years / Decimal(100))
            else:
                if years != years.to_integral_value():
                    return None, "FIX: Compound interest here uses whole years only."
                value = value * (Decimal(1) + rate / Decimal(100)) ** int(years)
        elif kind == "fx":
            code = _unit_symbol(op.get("code", ""))
            rate = _number(op.get("rate"))
            if not code or rate is None:
                return (
                    None,
                    'FIX: Op "fx" needs a currency "code" and the supplied numeric "rate".',
                )
            label = "currency at supplied rate " + _short(rate)
            value = value * rate
            unit = code
        elif kind == "add":
            amount = _number(op.get("amount"))
            if amount is None:
                return None, 'FIX: Op "add" needs a numeric "amount".'
            label = "add " + _short(amount)
            value = value + amount
        else:  # mul
            factor = _number(op.get("factor"))
            if factor is None:
                return None, 'FIX: Op "mul" needs a numeric "factor".'
            label = "multiply by " + _short(factor)
            value = value * factor

        steps.append(
            {"op": label, "value": _num_out(_round(value, rule)), "unit": unit}
        )

    return (
        {
            "value": _num_out(_round(value, rule)),
            "unit": unit,
            "steps": steps,
        },
        None,
    )


def _load_card(raw: str):
    text = raw.strip()
    if not text:
        return (
            None,
            'FIX: Output is empty. Output one raw JSON card such as {"round": "2dp", "ops": [{"op": "convert", "value": 3, "from": "kg", "to": "lb"}]}.',
        )
    if "```" in text:
        return (
            None,
            "FIX: Remove the code fence. Output ONLY the raw JSON card, starting with { and ending with }.",
        )
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        return None, "FIX: Output must be one JSON object with keys round and ops."
    try:
        card = json.loads(text[start : end + 1])
    except ValueError as exc:
        return None, "FIX: Invalid JSON (" + str(exc) + "). Output one raw JSON object."
    if not isinstance(card, dict):
        return None, "FIX: The card must be a JSON object with keys round and ops."
    extra = sorted(set(card) - {"round", "ops"})
    if extra:
        return None, "FIX: Remove unexpected top-level keys: " + ", ".join(
            extra
        ) + '. Emit only "round" and "ops".'
    return card, None


def main() -> int:
    args = sys.argv[1:]
    input_path = None
    index = 0
    while index < len(args):
        if args[index] == "--input" and index + 1 < len(args):
            input_path = args[index + 1]
            index += 2
            continue
        index += 1
    if input_path is None:
        print("FIX: Missing --input argument.")
        return 1
    try:
        raw = Path(input_path).read_text(encoding="utf-8")
    except OSError as exc:
        print("FIX: Cannot read the model output: " + str(exc))
        return 1

    card, problem = _load_card(raw)
    if problem is not None:
        print(problem)
        return 1
    rule = _rounding_rule(card.get("round"))
    if rule is None:
        print(
            'FIX: "round" must be "2dp", "int", "none", or "<n>dp". Copy it from the input.'
        )
        return 1
    result, problem = _evaluate(card, rule)
    if problem is not None:
        print(problem)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
