#!/usr/bin/env python3
"""Deterministic renderer for the recipe-macro-scale Project 90 skill.

The model copies a flat four-key card from the recipe brief: recipe_id, base_servings,
target_servings, and every ingredient line.  This script owns the arithmetic: quantity
scaling, milligram-free Decimal rounding, duplicate consolidation, calorie and macro
totals, per-serving values, macro percentages, and the alphabetical grocery list.
stdlib only, no network, no subprocess.
"""

from __future__ import annotations

import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

CARD_KEYS = ("recipe_id", "base_servings", "target_servings", "ingredient_lines")
INGREDIENT_FIELDS = 7
UNIT_ALIASES = {
    "tbsp": "tbsp",
    "tbs": "tbsp",
    "tablespoon": "tbsp",
    "tablespoons": "tbsp",
    "tsp": "tsp",
    "teaspoon": "tsp",
    "teaspoons": "tsp",
    "cup": "cup",
    "cups": "cup",
    "g": "g",
    "gram": "g",
    "grams": "g",
    "kg": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "oz": "oz",
    "ounce": "oz",
    "ounces": "oz",
    "lb": "lb",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
    "ml": "ml",
    "milliliter": "ml",
    "milliliters": "ml",
    "millilitre": "ml",
    "millilitres": "ml",
    "l": "l",
    "liter": "l",
    "liters": "l",
    "litre": "l",
    "litres": "l",
    "each": "each",
    "ea": "each",
    "unit": "each",
    "units": "each",
    "piece": "each",
    "pieces": "each",
    "clove": "each",
    "cloves": "each",
}
_FRACTION_RE = re.compile(
    r"(?:(?P<whole>[0-9]+)\s+)?(?P<num>[0-9]+)\s*/\s*(?P<den>[0-9]+)"
)
_DECIMAL_RE = re.compile(r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)")
_MACRO_FIELDS = ("calories", "protein_g", "carbs_g", "fat_g")


def _reject_constant(_token: str) -> Any:
    raise ValueError("non-finite JSON number")


def _round(value: Decimal, places: int) -> Decimal:
    quantum = Decimal(1).scaleb(-places)
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def _json_number(value: Decimal) -> Any:
    if value == value.to_integral_value():
        return int(value)
    return float(value)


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


def _decimal_text(text: str) -> Decimal | None:
    token = text.strip()
    if not _DECIMAL_RE.fullmatch(token):
        return None
    try:
        value = Decimal(token)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _quantity(text: str) -> Decimal | None:
    token = text.strip()
    match = _FRACTION_RE.fullmatch(token)
    if match is not None:
        whole = Decimal(match.group("whole") or "0")
        numerator = Decimal(match.group("num"))
        denominator = Decimal(match.group("den"))
        if denominator == 0:
            return None
        return whole + numerator / denominator
    return _decimal_text(token)


def _load_card(raw: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = raw.strip()
    if not text:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with the four card keys."
        ]
    if "```" in text:
        return None, ["FIX: Remove markdown code fences. Output only the raw JSON card."]
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError):
        return None, [
            "FIX: Output is not valid JSON. Output one raw JSON object with the four card keys."
        ]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object, not a list or scalar."]
    return data, []


def _read_card(card: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    extra = sorted(set(card) - set(CARD_KEYS))
    if extra:
        return None, ["FIX: Remove unexpected keys. Emit only the four card keys."]
    missing = [key for key in CARD_KEYS if key not in card]
    if missing:
        return None, ["FIX: Add the missing card key(s). Emit all four card keys."]

    recipe_id = card["recipe_id"]
    if not isinstance(recipe_id, str) or not recipe_id.strip():
        return None, [
            "FIX: recipe_id must be a non-empty JSON string copied from the RECIPE ID line."
        ]

    base, fix = _number(card["base_servings"], "base_servings")
    if fix is not None:
        return None, [fix]
    target, fix = _number(card["target_servings"], "target_servings")
    if fix is not None:
        return None, [fix]
    if base <= 0:
        return None, ["FIX: base_servings must be greater than zero."]
    if target <= 0:
        return None, ["FIX: target_servings must be greater than zero."]

    lines = card["ingredient_lines"]
    if not isinstance(lines, list) or not lines:
        return None, [
            "FIX: ingredient_lines must be a non-empty array of copied ingredient lines."
        ]
    if not all(isinstance(line, str) for line in lines):
        return None, ["FIX: Every ingredient_lines entry must be a JSON string."]
    return {
        "recipe_id": recipe_id.strip(),
        "base_servings": base,
        "target_servings": target,
        "ingredient_lines": lines,
    }, []


def _parse_line(text: str, number: int) -> tuple[dict[str, Any] | None, list[str]]:
    parts = [part.strip() for part in text.split("|")]
    if len(parts) != INGREDIENT_FIELDS:
        return None, [
            f"FIX: Ingredient line {number} must have exactly seven pipe-separated fields."
        ]
    name = " ".join(parts[0].split())
    if not name:
        return None, [f"FIX: Ingredient line {number} has an empty name."]
    unit = UNIT_ALIASES.get(parts[2].casefold())
    if unit is None:
        return None, [
            f"FIX: Ingredient line {number} has an unsupported unit. Use one of the documented units."
        ]
    quantity = _quantity(parts[1])
    if quantity is None:
        return None, [
            f"FIX: Ingredient line {number} has an invalid quantity. Use a number or a mixed fraction."
        ]
    if quantity <= 0:
        return None, [f"FIX: Ingredient line {number} quantity must be greater than zero."]

    macros: list[Decimal] = []
    for offset, field in enumerate(_MACRO_FIELDS, start=3):
        value = _decimal_text(parts[offset])
        if value is None or value < 0:
            return None, [
                f"FIX: Ingredient line {number} has an invalid or negative {field} value."
            ]
        macros.append(value)

    return {
        "name": name,
        "unit": unit,
        "quantity": quantity,
        "raw_calories": quantity * macros[0],
        "raw_protein_g": quantity * macros[1],
        "raw_carbs_g": quantity * macros[2],
        "raw_fat_g": quantity * macros[3],
    }, []


def _consolidate(lines: list[str]) -> tuple[list[dict[str, Any]] | None, list[str]]:
    groups: list[dict[str, Any]] = []
    index: dict[tuple[str, str], int] = {}
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            return None, [f"FIX: Ingredient line {number} is empty. Copy every ingredient line."]
        parsed, fixes = _parse_line(line, number)
        if parsed is None:
            return None, fixes
        key = (parsed["name"].casefold(), parsed["unit"])
        if key in index:
            group = groups[index[key]]
            group["quantity"] += parsed["quantity"]
            group["raw_calories"] += parsed["raw_calories"]
            group["raw_protein_g"] += parsed["raw_protein_g"]
            group["raw_carbs_g"] += parsed["raw_carbs_g"]
            group["raw_fat_g"] += parsed["raw_fat_g"]
        else:
            index[key] = len(groups)
            groups.append(parsed)
    return groups, []


def compute(
    recipe_id: str, base: Decimal, target: Decimal, lines: list[str]
) -> tuple[dict[str, Any] | None, list[str]]:
    groups, fixes = _consolidate(lines)
    if groups is None:
        return None, fixes

    with localcontext() as ctx:
        ctx.prec = 28
        factor = target / base
        scaled: list[dict[str, Any]] = []
        for group in groups:
            scaled.append(
                {
                    "name": group["name"],
                    "unit": group["unit"],
                    "quantity": _round(group["quantity"] * factor, 2),
                    "calories": _round(group["raw_calories"] * factor, 2),
                    "protein_g": _round(group["raw_protein_g"] * factor, 2),
                    "carbs_g": _round(group["raw_carbs_g"] * factor, 2),
                    "fat_g": _round(group["raw_fat_g"] * factor, 2),
                }
            )

        totals = {
            key: _round(sum(row[key] for row in scaled), 2) for key in _MACRO_FIELDS
        }
        if totals["calories"] <= 0:
            return None, [
                "FIX: total_calories must be greater than zero. Check the calorie-per-unit values."
            ]
        per_serving = {
            key: _round(totals[key] / target, 2) for key in _MACRO_FIELDS
        }
        protein_pct = _round(
            totals["protein_g"] * Decimal(4) * Decimal(100) / totals["calories"], 2
        )
        carbs_pct = _round(
            totals["carbs_g"] * Decimal(4) * Decimal(100) / totals["calories"], 2
        )
        fat_pct = _round(
            totals["fat_g"] * Decimal(9) * Decimal(100) / totals["calories"], 2
        )
        scale_factor = _round(factor, 6)

    ingredients = [
        {
            "name": row["name"],
            "quantity": _json_number(row["quantity"]),
            "unit": row["unit"],
            "calories": _json_number(row["calories"]),
            "protein_g": _json_number(row["protein_g"]),
            "carbs_g": _json_number(row["carbs_g"]),
            "fat_g": _json_number(row["fat_g"]),
        }
        for row in scaled
    ]
    grocery = [
        {
            "name": row["name"],
            "quantity": _json_number(row["quantity"]),
            "unit": row["unit"],
        }
        for row in sorted(scaled, key=lambda row: (row["name"].casefold(), row["unit"]))
    ]
    payload = {
        "recipe_id": recipe_id,
        "base_servings": _json_number(base),
        "target_servings": _json_number(target),
        "scale_factor": _json_number(scale_factor),
        "ingredients": ingredients,
        "total_calories": _json_number(totals["calories"]),
        "total_protein_g": _json_number(totals["protein_g"]),
        "total_carbs_g": _json_number(totals["carbs_g"]),
        "total_fat_g": _json_number(totals["fat_g"]),
        "per_serving_calories": _json_number(per_serving["calories"]),
        "per_serving_protein_g": _json_number(per_serving["protein_g"]),
        "per_serving_carbs_g": _json_number(per_serving["carbs_g"]),
        "per_serving_fat_g": _json_number(per_serving["fat_g"]),
        "macro_pct": {
            "protein_pct": _json_number(protein_pct),
            "carbs_pct": _json_number(carbs_pct),
            "fat_pct": _json_number(fat_pct),
        },
        "grocery_list": grocery,
    }
    return payload, []


def render(raw: str) -> tuple[str | None, list[str]]:
    card, fixes = _load_card(raw)
    if card is None:
        return None, fixes
    read, fixes = _read_card(card)
    if read is None:
        return None, fixes
    payload, fixes = compute(
        read["recipe_id"],
        read["base_servings"],
        read["target_servings"],
        read["ingredient_lines"],
    )
    if payload is None:
        return None, fixes
    return json.dumps(payload, ensure_ascii=False), []


def main() -> int:
    input_path: str | None = None
    args = sys.argv[1:]
    for index, arg in enumerate(args):
        if arg == "--input" and index + 1 < len(args):
            input_path = args[index + 1]
    if input_path is None:
        print("FIX: Missing --input argument.")
        return 1
    try:
        raw = Path(input_path).read_text(encoding="utf-8")
        rendered, fixes = render(raw)
    except (OSError, UnicodeError, ValueError):
        print("FIX: Could not read the card. Output one raw JSON object with the four card keys.")
        return 1
    if rendered is None:
        for fix in fixes:
            print(fix)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
