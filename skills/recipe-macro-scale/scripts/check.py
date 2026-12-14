#!/usr/bin/env python3
"""Deterministic two-layer checker for the recipe-macro-scale Project 90 skill.

Layer 1 (`runtime`): validates the rendered result shape, types, rounding, arithmetic
invariants, and its agreement with the recipe brief.
Layer 2 (`grade`):   runs Layer 1 and compares every field with case["expected"] exactly.
Every diagnostic names the rule or field, never a computed answer.
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

TOP_KEYS = frozenset(
    {
        "recipe_id",
        "base_servings",
        "target_servings",
        "scale_factor",
        "ingredients",
        "total_calories",
        "total_protein_g",
        "total_carbs_g",
        "total_fat_g",
        "per_serving_calories",
        "per_serving_protein_g",
        "per_serving_carbs_g",
        "per_serving_fat_g",
        "macro_pct",
        "grocery_list",
    }
)
INGREDIENT_KEYS = frozenset(
    {"name", "quantity", "unit", "calories", "protein_g", "carbs_g", "fat_g"}
)
GROCERY_KEYS = frozenset({"name", "quantity", "unit"})
MACRO_KEYS = frozenset({"protein_pct", "carbs_pct", "fat_pct"})
MACRO_FIELDS = ("calories", "protein_g", "carbs_g", "fat_g")
CANONICAL_UNITS = frozenset(
    {"tbsp", "tsp", "cup", "g", "kg", "oz", "lb", "ml", "l", "each"}
)


def _reject_constant(_token: str) -> Any:
    raise ValueError("non-finite JSON number")


def _round(value: Decimal, places: int) -> Decimal:
    quantum = Decimal(1).scaleb(-places)
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def _number(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        dec = Decimal(str(value))
    except InvalidOperation:
        return None
    return dec if dec.is_finite() else None


def _decimal_text(text: str) -> Decimal | None:
    try:
        value = Decimal(text.strip())
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = output.strip()
    if not text:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with the documented result fields."
        ]
    if "```" in text:
        return None, ["FIX: Remove markdown code fences. Output only the raw JSON object."]
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be one raw JSON object."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object, not a list or scalar."]
    return data, []


def _brief_values(case_input: Any) -> dict[str, Any] | None:
    if not isinstance(case_input, str) or not case_input.strip():
        return None
    found: dict[str, Any] = {}
    for line in case_input.splitlines():
        head, sep, tail = line.partition(":")
        if not sep:
            continue
        label = head.strip().casefold()
        if label == "recipe id":
            found["recipe_id"] = tail.strip()
        elif label == "base servings":
            found["base_servings"] = _decimal_text(tail)
        elif label == "target servings":
            found["target_servings"] = _decimal_text(tail)
    if (
        not isinstance(found.get("recipe_id"), str)
        or not found["recipe_id"]
        or found.get("base_servings") is None
        or found.get("target_servings") is None
    ):
        return None
    return found


def _check_ingredients(items: Any) -> tuple[list[dict[str, Any]] | None, list[str]]:
    if not isinstance(items, list) or not items:
        return None, ["FIX: ingredients must be a non-empty array of objects."]
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in items:
        if not isinstance(item, dict) or set(item) != INGREDIENT_KEYS:
            return None, ["FIX: An ingredient object must have exactly the documented fields."]
        name = item["name"]
        if not isinstance(name, str) or not name.strip():
            return None, ["FIX: An ingredient name must be a non-empty string."]
        unit = item["unit"]
        if not isinstance(unit, str) or unit not in CANONICAL_UNITS:
            return None, ["FIX: An ingredient unit is not in the supported unit list."]
        quantity = _number(item["quantity"])
        if quantity is None or quantity <= 0:
            return None, ["FIX: Ingredient quantities must be positive numbers."]
        if _round(quantity, 2) != quantity:
            return None, ["FIX: Rounded values must use at most two decimal places."]
        macros: dict[str, Decimal] = {}
        for key in MACRO_FIELDS:
            value = _number(item[key])
            if value is None or value < 0:
                return None, ["FIX: Ingredient macros must be zero or greater."]
            if _round(value, 2) != value:
                return None, ["FIX: Rounded values must use at most two decimal places."]
            macros[key] = value
        key_pair = (name.strip().casefold(), unit)
        if key_pair in seen:
            return None, [
                "FIX: Duplicate ingredient entries must be consolidated by name and canonical unit."
            ]
        seen.add(key_pair)
        rows.append(
            {
                "name": name.strip(),
                "unit": unit,
                "quantity": quantity,
                **macros,
            }
        )
    return rows, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    """Return rule-only FIX strings. Empty list means the rendered result is consistent."""
    payload, fixes = _parse_output(output)
    if payload is None:
        return fixes
    extra = sorted(set(payload) - TOP_KEYS)
    missing = [key for key in TOP_KEYS if key not in payload]
    if extra:
        return ["FIX: Remove unexpected top-level fields."]
    if missing:
        return ["FIX: Add the missing top-level fields."]

    recipe_id = payload["recipe_id"]
    if not isinstance(recipe_id, str) or not recipe_id.strip():
        return ["FIX: recipe_id must be a non-empty string."]
    base = _number(payload["base_servings"])
    target = _number(payload["target_servings"])
    factor = _number(payload["scale_factor"])
    if base is None or base <= 0 or target is None or target <= 0 or factor is None or factor <= 0:
        return ["FIX: base_servings, target_servings, and scale_factor must be positive numbers."]
    with localcontext() as ctx:
        ctx.prec = 28
        if factor != _round(target / base, 6):
            return [
                "FIX: scale_factor must equal target_servings divided by base_servings, rounded to six decimals."
            ]

    rows, fixes = _check_ingredients(payload["ingredients"])
    if rows is None:
        return fixes

    totals: dict[str, Decimal] = {}
    for key in MACRO_FIELDS:
        value = _number(payload[f"total_{key}"])
        if value is None or value < 0:
            return ["FIX: Totals must be zero or greater numbers."]
        if _round(value, 2) != value:
            return ["FIX: Rounded values must use at most two decimal places."]
        totals[key] = value
    if totals["calories"] <= 0:
        return ["FIX: total_calories must be greater than zero."]

    with localcontext() as ctx:
        ctx.prec = 28
        for key in MACRO_FIELDS:
            if totals[key] != _round(sum(row[key] for row in rows), 2):
                return [
                    "FIX: Totals must equal the sum of the ingredient values, rounded to two decimals."
                ]
        for key in MACRO_FIELDS:
            per_serving = _number(payload[f"per_serving_{key}"])
            if per_serving is None or per_serving < 0:
                return ["FIX: Per-serving values must be zero or greater numbers."]
            if _round(per_serving, 2) != per_serving:
                return ["FIX: Rounded values must use at most two decimal places."]
            if per_serving != _round(totals[key] / target, 2):
                return [
                    "FIX: Per-serving values must equal totals divided by target_servings, rounded to two decimals."
                ]

        pct = payload["macro_pct"]
        if not isinstance(pct, dict) or set(pct) != MACRO_KEYS:
            return ["FIX: macro_pct must report protein, carbs, and fat percentages."]
        expected_pct = {
            "protein_pct": _round(
                totals["protein_g"] * Decimal(4) * Decimal(100) / totals["calories"], 2
            ),
            "carbs_pct": _round(
                totals["carbs_g"] * Decimal(4) * Decimal(100) / totals["calories"], 2
            ),
            "fat_pct": _round(
                totals["fat_g"] * Decimal(9) * Decimal(100) / totals["calories"], 2
            ),
        }
        for key in MACRO_KEYS:
            value = _number(pct[key])
            if value is None or value < 0 or _round(value, 2) != value:
                return ["FIX: macro_pct must report non-negative percentages rounded to two decimals."]
            if value != expected_pct[key]:
                return ["FIX: macro_pct must use protein and carbs at four kcal per gram and fat at nine kcal per gram."]

    grocery = payload["grocery_list"]
    if not isinstance(grocery, list) or not grocery:
        return ["FIX: grocery_list must be a non-empty array of objects."]
    parsed_grocery: list[dict[str, Any]] = []
    for item in grocery:
        if not isinstance(item, dict) or set(item) != GROCERY_KEYS:
            return ["FIX: A grocery_list entry must have exactly name, quantity, and unit."]
        name = item["name"]
        unit = item["unit"]
        quantity = _number(item["quantity"])
        if not isinstance(name, str) or not name.strip():
            return ["FIX: A grocery_list name must be a non-empty string."]
        if not isinstance(unit, str) or unit not in CANONICAL_UNITS:
            return ["FIX: A grocery_list unit is not in the supported unit list."]
        if quantity is None or quantity <= 0 or _round(quantity, 2) != quantity:
            return ["FIX: grocery_list quantities must be positive values rounded to two decimals."]
        parsed_grocery.append(
            {"name": name.strip(), "quantity": quantity, "unit": unit}
        )
    expected_grocery = [
        {"name": row["name"], "quantity": row["quantity"], "unit": row["unit"]}
        for row in sorted(rows, key=lambda row: (row["name"].casefold(), row["unit"]))
    ]
    if parsed_grocery != expected_grocery:
        return [
            "FIX: grocery_list must match the ingredients, consolidated by name and unit and sorted alphabetically."
        ]

    brief = _brief_values(case_input)
    if brief is not None:
        if recipe_id.strip() != brief["recipe_id"]:
            return ["FIX: recipe_id does not match the RECIPE ID line."]
        if base != brief["base_servings"] or target != brief["target_servings"]:
            return ["FIX: base_servings or target_servings does not match the recipe brief."]
    return []


def _diff(expected: Any, actual: Any, path: str) -> list[str]:
    label = path or "result"
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [label]
        problems: list[str] = []
        for key in sorted(set(expected) | set(actual)):
            child = f"{path}.{key}" if path else str(key)
            if key not in actual or key not in expected:
                problems.append(child)
            else:
                problems.extend(_diff(expected[key], actual[key], child))
        return problems
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return [label]
        if len(expected) != len(actual):
            return [label]
        problems = []
        for index, (want, got) in enumerate(zip(expected, actual)):
            problems.extend(_diff(want, got, f"{path}[{index}]"))
        return problems
    if isinstance(expected, bool):
        return [] if isinstance(actual, bool) and expected == actual else [label]
    if isinstance(expected, (int, float)):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return [label]
        try:
            return (
                []
                if Decimal(str(actual)) == Decimal(str(expected))
                else [label]
            )
        except InvalidOperation:
            return [label]
    if isinstance(expected, str):
        return [] if isinstance(actual, str) and actual == expected else [label]
    if expected is None:
        return [] if actual is None else [label]
    return [] if actual == expected else [label]


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    """Layer 1 plus an exact match of every field against case["expected"]."""
    errors = check_runtime(case.get("input"), output)
    target = case.get("expected")
    if not isinstance(target, dict):
        return errors + ["FAIL: This case has no structured expected result."]
    payload, fixes = _parse_output(output)
    if payload is None:
        return errors + fixes
    if errors:
        return errors
    return [
        f"FAIL: {path} does not match the expected result."
        for path in _diff(target, payload, "")
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        case = json.loads(
            Path(args.case).read_text(encoding="utf-8"),
            parse_constant=_reject_constant,
        )
        output = Path(args.output).read_text(encoding="utf-8")
        issues = (
            check_runtime(case.get("input"), output)
            if args.phase == "runtime"
            else check_grade(case, output)
        )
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
