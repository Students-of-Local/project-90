#!/usr/bin/env python3
"""Deterministic Decimal formula engine for the formula-calc-engine P90 skill.

The <=3B student never does floating-point arithmetic. It emits a bounded card:
  {"formula_id": "...", "expression": "", "inputs": {...}, "round_digits": 2}
or an explicit-expression card:
  {"formula_id": "", "expression": "(revenue - cogs) / revenue * 100", "inputs": {...}, "round_digits": 2}

This script normalizes the named inputs, evaluates a documented formula or a
safe recursive-descent arithmetic expression with Decimal math (NO eval/exec),
then prints canonical JSON: {"formula", "inputs", "round_digits", "result"}.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import (
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    ROUND_CEILING,
    ROUND_HALF_UP,
    getcontext,
)
from pathlib import Path
from typing import Any

getcontext().prec = 60

FENCE_RE = re.compile(r"^\s*```(?:json)?\s*\n?(.*?)\n?\s*```\s*$", re.S | re.I)
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
FUNCTIONS = {"min", "max", "round", "abs", "sum", "avg"}
MAX_WEIGHTED_PAIRS = 4


class FormulaError(Exception):
    """A deterministic, user-fixable card error."""


def _f_gross_margin(i: dict[str, Decimal]) -> Decimal:
    if i["revenue"] == 0:
        raise FormulaError("`revenue` must not be 0 for gross_margin.")
    return (i["revenue"] - i["cogs"]) / i["revenue"] * 100


def _f_net_profit(i: dict[str, Decimal]) -> Decimal:
    return i["revenue"] - i["expenses"]


def _f_net_margin(i: dict[str, Decimal]) -> Decimal:
    if i["revenue"] == 0:
        raise FormulaError("`revenue` must not be 0 for net_margin.")
    return i["net_income"] / i["revenue"] * 100


def _f_markup_percent(i: dict[str, Decimal]) -> Decimal:
    if i["cost"] == 0:
        raise FormulaError("`cost` must not be 0 for markup_percent.")
    return (i["price"] - i["cost"]) / i["cost"] * 100


def _f_margin_percent(i: dict[str, Decimal]) -> Decimal:
    if i["price"] == 0:
        raise FormulaError("`price` must not be 0 for margin_percent.")
    return (i["price"] - i["cost"]) / i["price"] * 100


def _compound_balance(i: dict[str, Decimal]) -> Decimal:
    rate = i["annual_rate"] / 100
    periods = i["compounds_per_year"]
    if periods <= 0:
        raise FormulaError("`compounds_per_year` must be greater than 0.")
    return i["principal"] * (1 + rate / periods) ** (periods * i["years"])


def _f_compound_balance(i: dict[str, Decimal]) -> Decimal:
    return _compound_balance(i)


def _f_compound_interest_earned(i: dict[str, Decimal]) -> Decimal:
    return _compound_balance(i) - i["principal"]


def _f_simple_interest(i: dict[str, Decimal]) -> Decimal:
    return i["principal"] * (i["annual_rate"] / 100) * i["years"]


def _f_loan_payment(i: dict[str, Decimal]) -> Decimal:
    months = i["months"]
    principal = i["principal"]
    if months <= 0:
        raise FormulaError("`months` must be greater than 0.")
    rate = i["annual_rate"] / 100 / 12
    if rate == 0:
        return principal / months
    return principal * rate / (1 - (1 + rate) ** (-months))


def _f_roi_percent(i: dict[str, Decimal]) -> Decimal:
    if i["cost"] == 0:
        raise FormulaError("`cost` must not be 0 for roi_percent.")
    return (i["gain"] - i["cost"]) / i["cost"] * 100


def _f_cagr_percent(i: dict[str, Decimal]) -> Decimal:
    if i["start_value"] <= 0:
        raise FormulaError("`start_value` must be greater than 0 for cagr_percent.")
    if i["years"] <= 0:
        raise FormulaError("`years` must be greater than 0 for cagr_percent.")
    return ((i["end_value"] / i["start_value"]) ** (Decimal(1) / i["years"]) - 1) * 100


def _f_break_even_units(i: dict[str, Decimal]) -> Decimal:
    margin = i["price"] - i["variable_cost"]
    if margin <= 0:
        raise FormulaError(
            "`price` must be greater than `variable_cost` for break_even_units."
        )
    return i["fixed_costs"] / margin


def _f_growth_percent(i: dict[str, Decimal]) -> Decimal:
    if i["previous"] == 0:
        raise FormulaError("`previous` must not be 0 for growth_percent.")
    return (i["current"] - i["previous"]) / i["previous"] * 100


def _f_order_total(i: dict[str, Decimal]) -> Decimal:
    discounted = i["subtotal"] * (1 - i["discount_rate"] / 100)
    return discounted * (1 + i["tax_rate"] / 100) + i["shipping"]


def _f_discount_price(i: dict[str, Decimal]) -> Decimal:
    return i["price"] * (1 - i["discount_rate"] / 100)


def _f_line_total(i: dict[str, Decimal]) -> Decimal:
    return i["quantity"] * i["unit_price"]


def _f_utilization_percent(i: dict[str, Decimal]) -> Decimal:
    if i["capacity_hours"] == 0:
        raise FormulaError("`capacity_hours` must not be 0 for utilization_percent.")
    return i["used_hours"] / i["capacity_hours"] * 100


def _f_sla_percent(i: dict[str, Decimal]) -> Decimal:
    if i["total"] == 0:
        raise FormulaError("`total` must not be 0 for sla_percent.")
    return i["met"] / i["total"] * 100


def _f_prorated_amount(i: dict[str, Decimal]) -> Decimal:
    if i["days_in_period"] == 0:
        raise FormulaError("`days_in_period` must not be 0 for prorated_amount.")
    return i["amount"] * i["days_used"] / i["days_in_period"]


def _f_weighted_average(i: dict[str, Decimal]) -> Decimal:
    total_weight = Decimal(0)
    total = Decimal(0)
    for index in range(1, MAX_WEIGHTED_PAIRS + 1):
        value = i.get(f"value_{index}")
        weight = i.get(f"weight_{index}")
        if value is None or weight is None:
            continue
        total += value * weight
        total_weight += weight
    if total_weight == 0:
        raise FormulaError("Weighted average weights must not sum to 0.")
    return total / total_weight


def _f_tax_amount(i: dict[str, Decimal]) -> Decimal:
    return i["amount"] * i["tax_rate"] / 100


def _f_percent_of(i: dict[str, Decimal]) -> Decimal:
    if i["whole"] == 0:
        raise FormulaError("`whole` must not be 0 for percent_of.")
    return i["part"] / i["whole"] * 100


FORMULAS: dict[str, dict[str, Any]] = {
    "gross_margin": {
        "required": ("revenue", "cogs"),
        "optional": (),
        "fn": _f_gross_margin,
    },
    "net_profit": {
        "required": ("revenue", "expenses"),
        "optional": (),
        "fn": _f_net_profit,
    },
    "net_margin": {
        "required": ("net_income", "revenue"),
        "optional": (),
        "fn": _f_net_margin,
    },
    "markup_percent": {
        "required": ("cost", "price"),
        "optional": (),
        "fn": _f_markup_percent,
    },
    "margin_percent": {
        "required": ("cost", "price"),
        "optional": (),
        "fn": _f_margin_percent,
    },
    "compound_balance": {
        "required": ("principal", "annual_rate", "years"),
        "optional": ("compounds_per_year",),
        "defaults": {"compounds_per_year": Decimal(1)},
        "fn": _f_compound_balance,
    },
    "compound_interest_earned": {
        "required": ("principal", "annual_rate", "years"),
        "optional": ("compounds_per_year",),
        "defaults": {"compounds_per_year": Decimal(1)},
        "fn": _f_compound_interest_earned,
    },
    "simple_interest": {
        "required": ("principal", "annual_rate", "years"),
        "optional": (),
        "fn": _f_simple_interest,
    },
    "loan_payment": {
        "required": ("principal", "annual_rate"),
        "optional": (),
        "fn": _f_loan_payment,
    },
    "roi_percent": {"required": ("gain", "cost"), "optional": (), "fn": _f_roi_percent},
    "cagr_percent": {
        "required": ("start_value", "end_value", "years"),
        "optional": (),
        "fn": _f_cagr_percent,
    },
    "break_even_units": {
        "required": ("fixed_costs", "price", "variable_cost"),
        "optional": (),
        "fn": _f_break_even_units,
        "round_mode": "ceil",
    },
    "growth_percent": {
        "required": ("current", "previous"),
        "optional": (),
        "fn": _f_growth_percent,
    },
    "order_total": {
        "required": ("subtotal",),
        "optional": ("tax_rate", "discount_rate", "shipping"),
        "defaults": {
            "tax_rate": Decimal(0),
            "discount_rate": Decimal(0),
            "shipping": Decimal(0),
        },
        "fn": _f_order_total,
    },
    "discount_price": {
        "required": ("price", "discount_rate"),
        "optional": (),
        "fn": _f_discount_price,
    },
    "line_total": {
        "required": ("quantity", "unit_price"),
        "optional": (),
        "fn": _f_line_total,
    },
    "utilization_percent": {
        "required": ("used_hours", "capacity_hours"),
        "optional": (),
        "fn": _f_utilization_percent,
    },
    "sla_percent": {"required": ("met", "total"), "optional": (), "fn": _f_sla_percent},
    "prorated_amount": {
        "required": ("amount", "days_used", "days_in_period"),
        "optional": (),
        "fn": _f_prorated_amount,
    },
    "weighted_average": {
        "required": ("value_1", "weight_1"),
        "optional": (),
        "fn": _f_weighted_average,
    },
    "tax_amount": {
        "required": ("amount", "tax_rate"),
        "optional": (),
        "fn": _f_tax_amount,
    },
    "percent_of": {"required": ("part", "whole"), "optional": (), "fn": _f_percent_of},
}


def _to_decimal(value: Any, label: str) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise FormulaError(f"Input `{label}` must be a JSON number, got {value!r}.")
    if isinstance(value, (int, float)):
        try:
            dec = Decimal(str(value))
        except InvalidOperation as exc:
            raise FormulaError(
                f"Input `{label}` is not a valid decimal number."
            ) from exc
    elif isinstance(value, str):
        cleaned = (
            value.strip()
            .replace(",", "")
            .replace("$", "")
            .replace("%", "")
            .replace(" ", "")
        )
        if not cleaned:
            raise FormulaError(f"Input `{label}` is empty; use a JSON number.")
        try:
            dec = Decimal(cleaned)
        except InvalidOperation as exc:
            raise FormulaError(
                f"Input `{label}` could not be parsed as a number: {value!r}."
            ) from exc
    else:
        raise FormulaError(
            f"Input `{label}` must be a JSON number, got {type(value).__name__}."
        )
    if not dec.is_finite():
        raise FormulaError(f"Input `{label}` must be a finite number.")
    return dec


def _parse_round_digits(value: Any) -> int:
    if value is None:
        return 2
    if isinstance(value, bool):
        raise FormulaError("`round_digits` must be an integer from 0 to 6.")
    if isinstance(value, int):
        digits = value
    elif isinstance(value, float) and value.is_integer():
        digits = int(value)
    elif isinstance(value, str) and value.strip().isdigit():
        digits = int(value.strip())
    else:
        raise FormulaError("`round_digits` must be an integer from 0 to 6.")
    if not 0 <= digits <= 6:
        raise FormulaError("`round_digits` must be an integer from 0 to 6.")
    return digits


def _parse_card(raw_text: str) -> dict[str, Any]:
    raw = raw_text.strip()
    if not raw:
        raise FormulaError("Output is empty. Output one raw JSON object.")
    match = FENCE_RE.match(raw)
    if match:
        raw = match.group(1).strip()
    if "```" in raw:
        raise FormulaError(
            "Remove markdown code fences. Output ONLY one raw JSON object."
        )
    if not (raw.startswith("{") and raw.endswith("}")):
        raise FormulaError(
            "Output must start with `{` and end with `}` as one raw JSON object."
        )
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise FormulaError(
            f"Invalid JSON syntax ({exc}). Output strictly valid JSON."
        ) from exc
    if not isinstance(data, dict):
        raise FormulaError("Top-level JSON value must be an object `{...}`.")
    return data


def _normalize_loan(raw: dict[str, Any]) -> dict[str, Decimal]:
    allowed = {"principal", "annual_rate", "months", "years"}
    unknown = sorted(set(raw) - allowed)
    if unknown:
        raise FormulaError(
            "Remove unexpected input keys for loan_payment: " + ", ".join(unknown) + "."
        )
    missing = [key for key in ("principal", "annual_rate") if key not in raw]
    has_months = "months" in raw
    has_years = "years" in raw
    if not has_months and not has_years:
        missing.append("months (or years)")
    if missing:
        raise FormulaError("loan_payment needs inputs: " + ", ".join(missing) + ".")
    principal = _to_decimal(raw["principal"], "principal")
    annual_rate = _to_decimal(raw["annual_rate"], "annual_rate")
    if has_months and has_years:
        months = _to_decimal(raw["months"], "months")
        years_months = _to_decimal(raw["years"], "years") * 12
        if months != years_months:
            raise FormulaError("`months` and `years` disagree; give only one of them.")
    elif has_months:
        months = _to_decimal(raw["months"], "months")
    else:
        months = _to_decimal(raw["years"], "years") * 12
    if months <= 0:
        raise FormulaError("The loan term must be greater than 0 months.")
    if months != months.to_integral_value():
        raise FormulaError("The loan term must convert to a whole number of months.")
    return {"principal": principal, "annual_rate": annual_rate, "months": months}


def _normalize_weighted(raw: dict[str, Any]) -> dict[str, Decimal]:
    allowed: set[str] = set()
    for index in range(1, MAX_WEIGHTED_PAIRS + 1):
        allowed.add(f"value_{index}")
        allowed.add(f"weight_{index}")
    unknown = sorted(set(raw) - allowed)
    if unknown:
        raise FormulaError(
            "Remove unexpected input keys for weighted_average: "
            + ", ".join(unknown)
            + "."
        )
    normalized: dict[str, Decimal] = {}
    pairs = 0
    for index in range(1, MAX_WEIGHTED_PAIRS + 1):
        value_key = f"value_{index}"
        weight_key = f"weight_{index}"
        has_value = value_key in raw
        has_weight = weight_key in raw
        if not has_value and not has_weight:
            continue
        if has_value != has_weight:
            raise FormulaError(
                f"Provide both `{value_key}` and `{weight_key}` for each weighted pair."
            )
        weight = _to_decimal(raw[weight_key], weight_key)
        value = _to_decimal(raw[value_key], value_key)
        if weight < 0:
            raise FormulaError(f"`{weight_key}` must be >= 0.")
        if weight == 0:
            continue
        normalized[value_key] = value
        normalized[weight_key] = weight
        pairs += 1
    if pairs == 0:
        raise FormulaError(
            "weighted_average needs at least `value_1` and `weight_1` with a non-zero weight."
        )
    return normalized


def _normalize_formula_inputs(
    formula_id: str, raw: dict[str, Any]
) -> dict[str, Decimal]:
    if formula_id == "loan_payment":
        return _normalize_loan(raw)
    if formula_id == "weighted_average":
        return _normalize_weighted(raw)

    spec = FORMULAS[formula_id]
    required = tuple(spec["required"])
    optional = tuple(spec.get("optional", ()))
    defaults: dict[str, Decimal] = dict(spec.get("defaults", {}))
    allowed = set(required) | set(optional)
    unknown = sorted(set(raw) - allowed)
    missing = sorted(set(required) - set(raw))
    if unknown:
        raise FormulaError(
            f"Remove unexpected input keys for {formula_id}: "
            + ", ".join(unknown)
            + ". Allowed keys: "
            + ", ".join(required + optional)
            + "."
        )
    if missing:
        raise FormulaError(f"{formula_id} needs inputs: " + ", ".join(missing) + ".")
    normalized: dict[str, Decimal] = {}
    for key in required + optional:
        if key in raw:
            normalized[key] = _to_decimal(raw[key], key)
        else:
            normalized[key] = defaults[key]
    return normalized


def _tokenize(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    position = 0
    length = len(text)
    while position < length:
        char = text[position]
        if char.isspace():
            position += 1
            continue
        match = NUMBER_RE.match(text, position)
        if match:
            tokens.append(("num", match.group(0)))
            position = match.end()
            continue
        match = NAME_RE.match(text, position)
        if match:
            tokens.append(("name", match.group(0)))
            position = match.end()
            continue
        if text.startswith("**", position):
            tokens.append(("op", "**"))
            position += 2
            continue
        if char in "+-*/(),":
            tokens.append(("op", char))
            position += 1
            continue
        raise FormulaError(f"Expression has unsupported character {char!r}.")
    if not tokens:
        raise FormulaError("`expression` is empty.")
    return tokens


def _apply_function(name: str, args: list[Decimal]) -> Decimal:
    if name == "min":
        return min(args)
    if name == "max":
        return max(args)
    if name == "sum":
        return sum(args, Decimal(0))
    if name == "avg":
        return sum(args, Decimal(0)) / len(args)
    if name == "abs":
        if len(args) != 1:
            raise FormulaError("abs() takes exactly 1 argument.")
        return abs(args[0])
    if name == "round":
        if len(args) == 1:
            return args[0].to_integral_value(rounding=ROUND_HALF_UP)
        if len(args) == 2:
            digits = int(args[1])
            return args[0].quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
        raise FormulaError("round() takes 1 or 2 arguments.")
    raise FormulaError(
        f"Unknown function `{name}`; allowed: min, max, round, abs, sum, avg."
    )


def _parse_primary(
    tokens: list[tuple[str, str]],
    index: int,
    values: dict[str, Decimal],
    used: set[str],
) -> tuple[Decimal, int]:
    if index >= len(tokens):
        raise FormulaError("Expression ends unexpectedly.")
    kind, text = tokens[index]
    if kind == "num":
        return Decimal(text), index + 1
    if kind == "name":
        if index + 1 < len(tokens) and tokens[index + 1] == ("op", "("):
            args, next_index = _parse_call(tokens, index + 2, values, used)
            return _apply_function(text.lower(), args), next_index
        used.add(text)
        if text not in values:
            raise FormulaError(f"Expression uses `{text}` but inputs has no `{text}`.")
        return values[text], index + 1
    if (kind, text) == ("op", "("):
        result, next_index = _parse_sum(tokens, index + 1, values, used)
        if next_index >= len(tokens) or tokens[next_index] != ("op", ")"):
            raise FormulaError("Missing closing parenthesis `)` in expression.")
        return result, next_index + 1
    raise FormulaError(f"Unexpected token {text!r} in expression.")


def _parse_call(
    tokens: list[tuple[str, str]],
    index: int,
    values: dict[str, Decimal],
    used: set[str],
) -> tuple[list[Decimal], int]:
    args: list[Decimal] = []
    if index < len(tokens) and tokens[index] == ("op", ")"):
        return args, index + 1
    value, index = _parse_sum(tokens, index, values, used)
    args.append(value)
    while index < len(tokens) and tokens[index] == ("op", ","):
        value, index = _parse_sum(tokens, index + 1, values, used)
        args.append(value)
    if index >= len(tokens) or tokens[index] != ("op", ")"):
        raise FormulaError("Missing closing parenthesis `)` in function call.")
    return args, index + 1


def _parse_unary(
    tokens: list[tuple[str, str]],
    index: int,
    values: dict[str, Decimal],
    used: set[str],
) -> tuple[Decimal, int]:
    if index < len(tokens) and tokens[index] in (("op", "+"), ("op", "-")):
        sign, text = tokens[index]
        value, next_index = _parse_unary(tokens, index + 1, values, used)
        return (value if text == "+" else -value), next_index
    return _parse_primary(tokens, index, values, used)


def _parse_power(
    tokens: list[tuple[str, str]],
    index: int,
    values: dict[str, Decimal],
    used: set[str],
) -> tuple[Decimal, int]:
    base, index = _parse_unary(tokens, index, values, used)
    if index < len(tokens) and tokens[index] == ("op", "**"):
        exponent, index = _parse_power(tokens, index + 1, values, used)
        try:
            return base**exponent, index
        except (InvalidOperation, Overflow, DivisionByZero) as exc:
            raise FormulaError(
                "Exponentiation failed; check the base and exponent."
            ) from exc
    return base, index


def _parse_product(
    tokens: list[tuple[str, str]],
    index: int,
    values: dict[str, Decimal],
    used: set[str],
) -> tuple[Decimal, int]:
    value, index = _parse_power(tokens, index, values, used)
    while (
        index < len(tokens)
        and tokens[index][0] == "op"
        and tokens[index][1] in ("*", "/")
    ):
        operator = tokens[index][1]
        right, index = _parse_power(tokens, index + 1, values, used)
        try:
            value = value * right if operator == "*" else value / right
        except (DivisionByZero, InvalidOperation) as exc:
            raise FormulaError(
                "Division by zero in `expression`; check the divider input."
            ) from exc
    return value, index


def _parse_sum(
    tokens: list[tuple[str, str]],
    index: int,
    values: dict[str, Decimal],
    used: set[str],
) -> tuple[Decimal, int]:
    value, index = _parse_product(tokens, index, values, used)
    while (
        index < len(tokens)
        and tokens[index][0] == "op"
        and tokens[index][1] in ("+", "-")
    ):
        operator = tokens[index][1]
        right, index = _parse_product(tokens, index + 1, values, used)
        value = value + right if operator == "+" else value - right
    return value, index


def _expression_variables(tokens: list[tuple[str, str]]) -> list[str]:
    variables: list[str] = []
    for index, (kind, text) in enumerate(tokens):
        if kind != "name":
            continue
        if index + 1 < len(tokens) and tokens[index + 1] == ("op", "("):
            continue
        if text not in variables:
            variables.append(text)
    return variables


def _normalize_expression_inputs(
    expression: str, raw: dict[str, Any]
) -> tuple[dict[str, Decimal], list[str]]:
    tokens = _tokenize(expression)
    variables = _expression_variables(tokens)
    if not variables:
        raise FormulaError(
            "`expression` must use at least one input name, such as revenue or cogs."
        )
    unknown = sorted(set(raw) - set(variables))
    if unknown:
        raise FormulaError(
            "Remove input keys not used by `expression`: "
            + ", ".join(unknown)
            + ". Used names: "
            + ", ".join(variables)
            + "."
        )
    missing = [name for name in variables if name not in raw]
    if missing:
        raise FormulaError("Expression needs inputs: " + ", ".join(missing) + ".")
    normalized = {name: _to_decimal(raw[name], name) for name in variables}
    return normalized, tokens


def _evaluate_expression(
    tokens: list[tuple[str, str]], values: dict[str, Decimal]
) -> Decimal:
    used: set[str] = set()
    value, index = _parse_sum(tokens, 0, values, used)
    if index != len(tokens):
        raise FormulaError(f"Unexpected token {tokens[index][1]!r} in expression.")
    return value


def _quantize(value: Decimal, digits: int, round_mode: str) -> Decimal:
    if round_mode == "ceil":
        value = value.to_integral_value(rounding=ROUND_CEILING)
    try:
        return value.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise FormulaError(
            "Result is too large or too small to round; check the inputs."
        ) from exc


def _json_number(value: Decimal) -> int | float:
    if value == value.to_integral_value():
        return int(value)
    return float(value)


def render_card(raw_text: str) -> tuple[str | None, list[str]]:
    try:
        data = _parse_card(raw_text)
        allowed_keys = {"formula_id", "expression", "inputs", "round_digits"}
        unknown = sorted(set(data) - allowed_keys)
        if unknown:
            raise FormulaError(
                "Remove unexpected top-level keys: " + ", ".join(unknown) + "."
            )
        if "inputs" not in data:
            raise FormulaError("Missing required key: inputs.")
        inputs = data["inputs"]
        if not isinstance(inputs, dict):
            raise FormulaError("`inputs` must be a JSON object of number values.")
        formula_id = str(data.get("formula_id") or "").strip()
        expression = " ".join(str(data.get("expression") or "").split())
        if formula_id and expression:
            raise FormulaError(
                'Set `formula_id` to a documented id and `expression` to ""; use only one mode.'
            )
        if not formula_id and not expression:
            raise FormulaError(
                "Set `formula_id` to a documented id, or set `expression` to the formula."
            )

        digits = _parse_round_digits(data.get("round_digits"))
        if expression:
            normalized, tokens = _normalize_expression_inputs(expression, inputs)
            result = _evaluate_expression(tokens, normalized)
            formula = expression
            round_mode = "half_up"
        else:
            if formula_id not in FORMULAS:
                raise FormulaError(
                    f"Unknown formula_id {formula_id!r}. Use a documented id from SKILL.md, "
                    'or set formula_id to "" and copy the explicit formula into `expression`.'
                )
            normalized = _normalize_formula_inputs(formula_id, inputs)
            result = FORMULAS[formula_id]["fn"](normalized)
            formula = formula_id
            round_mode = str(FORMULAS[formula_id].get("round_mode", "half_up"))

        rounded = _quantize(result, digits, round_mode)
        payload = {
            "formula": formula,
            "inputs": {key: _json_number(value) for key, value in normalized.items()},
            "round_digits": digits,
            "result": _json_number(rounded),
        }
        return json.dumps(payload, ensure_ascii=False), []
    except FormulaError as exc:
        return None, [f"FIX: {exc}"]
    except (DivisionByZero, InvalidOperation, Overflow) as exc:
        return None, [
            f"FIX: Arithmetic failed ({exc}); check for a zero denominator or negative base."
        ]
    except (TypeError, ValueError) as exc:
        return None, [
            f"FIX: Card values are not usable ({exc}); output plain JSON numbers."
        ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_card(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
