#!/usr/bin/env python3
"""Deterministic two-layer checker for the unit-dim-convert Project 90 skill.

Layer 1 (`runtime`): case-blind verification of the rendered JSON only. It re-derives the
conversion from the student's own `value`, `from_unit`, and `to_unit` with exact rational
arithmetic, so a hand-written or drifted `converted_value`/`formatted` is rejected.
Layer 2 (`grade`):   Layer 1 plus exact comparison against case["expected"] (1e-6 tolerance).

The conversion table is duplicated from scripts/render.py on purpose: the checker must verify
the renderer, not trust it. tests/skills/test_unit_dim_convert_check.py asserts the two tables
stay identical.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from typing import Any

RENDERED_KEYS = ("value", "from_unit", "to_unit", "converted_value", "formatted")
RENDERED_KEY_SET = frozenset(RENDERED_KEYS)
REL_TOL = 1e-6
ABS_TOL = 1e-6
FORMATTED_RE = re.compile(r"^-?\d+(?:\.\d+)?$")

F = Fraction

# token -> (dimension, kind, parameter); identical to scripts/render.py UNITS.
UNITS: dict[str, tuple[str, str, Fraction]] = {
    "mm": ("length", "linear", F(1, 1000)),
    "cm": ("length", "linear", F(1, 100)),
    "m": ("length", "linear", F(1)),
    "km": ("length", "linear", F(1000)),
    "in": ("length", "linear", F("0.0254")),
    "ft": ("length", "linear", F("0.3048")),
    "yd": ("length", "linear", F("0.9144")),
    "mi": ("length", "linear", F("1609.344")),
    "nmi": ("length", "linear", F(1852)),
    "mg": ("mass", "linear", F(1, 1000000)),
    "g": ("mass", "linear", F(1, 1000)),
    "kg": ("mass", "linear", F(1)),
    "t": ("mass", "linear", F(1000)),
    "oz": ("mass", "linear", F("0.028349523125")),
    "lb": ("mass", "linear", F("0.45359237")),
    "ton_us": ("mass", "linear", F("907.18474")),
    "ml": ("volume", "linear", F(1, 1000)),
    "l": ("volume", "linear", F(1)),
    "m3": ("volume", "linear", F(1000)),
    "floz_us": ("volume", "linear", F("0.0295735295625")),
    "cup_us": ("volume", "linear", F("0.2365882365")),
    "pt_us": ("volume", "linear", F("0.473176473")),
    "qt_us": ("volume", "linear", F("0.946352946")),
    "gal_us": ("volume", "linear", F("3.785411784")),
    "gal_imp": ("volume", "linear", F("4.54609")),
    "bbl_us": ("volume", "linear", F("158.987294928")),
    "mm2": ("area", "linear", F(1, 1000000)),
    "cm2": ("area", "linear", F(1, 10000)),
    "m2": ("area", "linear", F(1)),
    "ha": ("area", "linear", F(10000)),
    "km2": ("area", "linear", F(1000000)),
    "in2": ("area", "linear", F("0.00064516")),
    "ft2": ("area", "linear", F("0.09290304")),
    "yd2": ("area", "linear", F("0.83612736")),
    "acre": ("area", "linear", F("4046.8564224")),
    "c": ("temperature", "celsius", F(0)),
    "f": ("temperature", "fahrenheit", F(0)),
    "k": ("temperature", "kelvin", F(0)),
    "pa": ("pressure", "linear", F(1)),
    "kpa": ("pressure", "linear", F(1000)),
    "mpa": ("pressure", "linear", F(1000000)),
    "bar": ("pressure", "linear", F(100000)),
    "mbar": ("pressure", "linear", F(100)),
    "atm": ("pressure", "linear", F(101325)),
    "psi": ("pressure", "linear", F("4.4482216152605") / F("0.00064516")),
    "torr": ("pressure", "linear", F(101325, 760)),
    "inhg": ("pressure", "linear", F("3386.389")),
    "mmhg": ("pressure", "linear", F("133.322387415")),
    "j": ("energy", "linear", F(1)),
    "kj": ("energy", "linear", F(1000)),
    "mj": ("energy", "linear", F(1000000)),
    "cal": ("energy", "linear", F("4.184")),
    "kcal": ("energy", "linear", F(4184)),
    "btu": ("energy", "linear", F("1055.05585262")),
    "wh": ("energy", "linear", F(3600)),
    "kwh": ("energy", "linear", F(3600000)),
    "w": ("power", "linear", F(1)),
    "kw": ("power", "linear", F(1000)),
    "mw": ("power", "linear", F(1000000)),
    "hp": ("power", "linear", F(550) * F("0.3048") * F("4.4482216152605")),
    "m_s": ("speed", "linear", F(1)),
    "km_h": ("speed", "linear", F(1000, 3600)),
    "mph": ("speed", "linear", F("1609.344") / F(3600)),
    "kn": ("speed", "linear", F(1852, 3600)),
    "ft_s": ("speed", "linear", F("0.3048")),
    "bit": ("data", "linear", F(1, 8)),
    "byte": ("data", "linear", F(1)),
    "kb": ("data", "linear", F(1000)),
    "kib": ("data", "linear", F(1024)),
    "mb": ("data", "linear", F(1000000)),
    "mib": ("data", "linear", F(1048576)),
    "gb": ("data", "linear", F(1000000000)),
    "gib": ("data", "linear", F(1073741824)),
    "tb": ("data", "linear", F(1000000000000)),
    "tib": ("data", "linear", F(1099511627776)),
    "nm": ("torque", "linear", F(1)),
    "ft_lb": ("torque", "linear", F("0.3048") * F("4.4482216152605")),
    "in_lb": ("torque", "linear", F("0.0254") * F("4.4482216152605")),
    "mcg_per_kg": ("mass_ratio", "linear", F(1, 1000000000)),
    "mg_per_kg": ("mass_ratio", "linear", F(1, 1000000)),
    "g_per_kg": ("mass_ratio", "linear", F(1, 1000)),
    "mcg_per_lb": ("mass_ratio", "linear", F(1, 1000000000) / F("0.45359237")),
    "mg_per_lb": ("mass_ratio", "linear", F(1, 1000000) / F("0.45359237")),
    "mcg_per_ml": ("concentration", "linear", F(1, 1000000) / F(1, 1000)),
    "mg_per_ml": ("concentration", "linear", F(1, 1000000) / F(1, 1000)),
    "g_per_l": ("concentration", "linear", F(1, 1000)),
    "usd_per_kg": ("price_mass", "linear", F(1)),
    "usd_per_lb": ("price_mass", "linear", F(1) / F("0.45359237")),
    "usd_per_ton": ("price_mass", "linear", F(1) / F("907.18474")),
    "l_per_100km": ("fuel_economy", "l100", F(1)),
    "mpgus": ("fuel_economy", "mpgus", F(100) * F("3.785411784") / F("1.609344")),
    "mpgimp": ("fuel_economy", "mpgimp", F(100) * F("4.54609") / F("1.609344")),
}


def _to_base(kind: str, param: Fraction, value: Fraction) -> Fraction:
    if kind == "linear":
        return value * param
    if kind == "celsius":
        return value + F("273.15")
    if kind == "fahrenheit":
        return (value + F("459.67")) * F(5, 9)
    if kind == "kelvin":
        return value
    if kind == "l100":
        return value
    return param / value


def _from_base(kind: str, param: Fraction, base: Fraction) -> Fraction:
    if kind == "linear":
        return base / param
    if kind == "celsius":
        return base - F("273.15")
    if kind == "fahrenheit":
        return base * F(9, 5) - F("459.67")
    if kind == "kelvin":
        return base
    if kind == "l100":
        return base
    return param / base


def convert(value: Fraction, from_unit: str, to_unit: str) -> Fraction:
    src_dim, src_kind, src_param = UNITS[from_unit]
    dst_dim, dst_kind, dst_param = UNITS[to_unit]
    if src_dim != dst_dim:
        raise ValueError(f"{src_dim} cannot be converted to {dst_dim}")
    return _from_base(dst_kind, dst_param, _to_base(src_kind, src_param, value))


def _round_half_up(value: Fraction, places: int) -> str:
    scale = 10**places
    scaled = value * scale
    num, den = scaled.numerator, scaled.denominator
    negative = num < 0
    if negative:
        num = -num
    whole, rem = divmod(num, den)
    if 2 * rem >= den:
        whole += 1
    if negative:
        whole = -whole
    with localcontext() as ctx:
        ctx.prec = 60
        return str(Decimal(whole).scaleb(-places))


def _as_fraction(raw: Any) -> Fraction | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return F(raw)
    if isinstance(raw, (float, Decimal)):
        number = Decimal(str(raw)) if isinstance(raw, float) else raw
        if not number.is_finite():
            return None
        return F(number)
    return None


def _close(actual: Fraction, expected: Fraction) -> bool:
    return math.isclose(
        float(actual), float(expected), rel_tol=REL_TOL, abs_tol=ABS_TOL
    )


def _load_object(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty. Output the single rendered JSON object."]
    fixes: list[str] = []
    if "```" in text:
        fixes.append("FIX: Remove markdown code fences. Output ONLY the JSON object.")
    try:
        parsed = json.loads(text, parse_float=Decimal)
    except (ValueError, TypeError):
        fixes.append(
            "FIX: Output is not one valid JSON object. Output only `{...}` with five keys."
        )
        return None, fixes
    if not isinstance(parsed, dict):
        fixes.append("FIX: Output must be a JSON object with five keys.")
        return None, fixes
    return parsed, fixes


def check_runtime(output: str) -> list[str]:
    """Case-blind: the rendered JSON must be well formed and internally consistent."""
    parsed, fixes = _load_object(output)
    if parsed is None:
        return fixes

    missing = [key for key in RENDERED_KEYS if key not in parsed]
    if missing:
        return fixes + [f"FIX: Missing rendered keys: {', '.join(missing)}."]
    extra = sorted(set(parsed) - RENDERED_KEY_SET)
    if extra:
        return fixes + [
            f"FIX: Remove unknown keys: {', '.join(extra)}. Exactly five keys are rendered."
        ]

    value = _as_fraction(parsed["value"])
    if value is None:
        return fixes + ["FIX: `value` must be a JSON number."]

    from_unit = parsed["from_unit"]
    to_unit = parsed["to_unit"]
    if not isinstance(from_unit, str) or from_unit not in UNITS:
        return fixes + [
            "FIX: `from_unit` must be one canonical unit token from the unit table."
        ]
    if not isinstance(to_unit, str) or to_unit not in UNITS:
        return fixes + [
            "FIX: `to_unit` must be one canonical unit token from the unit table."
        ]

    src_dim, dst_dim = UNITS[from_unit][0], UNITS[to_unit][0]
    if src_dim != dst_dim:
        return fixes + [
            f"FIX: Incompatible dimensions: {from_unit} is {src_dim} and {to_unit} is {dst_dim}. "
            f"Both units must measure the same quantity."
        ]

    converted = _as_fraction(parsed["converted_value"])
    if converted is None:
        return fixes + ["FIX: `converted_value` must be a JSON number."]

    try:
        exact = convert(value, from_unit, to_unit)
    except ZeroDivisionError:
        return fixes + [
            "FIX: The conversion divides by zero; `value` must be non-zero for these units."
        ]
    if not _close(converted, exact):
        return fixes + [
            f"FIX: `converted_value` does not match the exact {from_unit} -> {to_unit} conversion of `value`."
        ]

    formatted = parsed["formatted"]
    if not isinstance(formatted, str) or not FORMATTED_RE.match(formatted.strip()):
        return fixes + [
            "FIX: `formatted` must be a plain decimal string such as 12.50 (no exponent, commas, or units)."
        ]
    shown = F(Decimal(formatted.strip()))
    places = len(formatted.strip().split(".")[1]) if "." in formatted.strip() else 0
    if abs(shown - exact) > F(1, 2) * F(1, 10**places):
        return fixes + [
            f"FIX: `formatted` is not `converted_value` rounded to {places} decimal places."
        ]
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    """Runtime checks plus exact comparison with case["expected"]."""
    errors = check_runtime(output)
    parsed, _ = _load_object(output)
    if parsed is None:
        return errors

    expected = case["expected"]
    if not isinstance(expected, dict):
        return errors + ["FAIL: case expected value is malformed"]

    exp_value = _as_fraction(expected.get("value"))
    got_value = _as_fraction(parsed.get("value"))
    if exp_value is None or got_value is None or not _close(got_value, exp_value):
        errors.append(
            "FAIL: `value` is wrong; copy the number exactly as the text states it."
        )

    for key in ("from_unit", "to_unit"):
        if parsed.get(key) != expected.get(key):
            errors.append(f"FAIL: `{key}` is wrong.")

    exp_converted = _as_fraction(expected.get("converted_value"))
    got_converted = _as_fraction(parsed.get("converted_value"))
    if (
        exp_converted is None
        or got_converted is None
        or not _close(got_converted, exp_converted)
    ):
        errors.append("FAIL: `converted_value` is wrong.")

    if parsed.get("formatted") != expected.get("formatted"):
        errors.append(
            "FAIL: `formatted` is wrong; check the requested decimal places and rounding."
        )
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
        check_runtime(output) if args.phase == "runtime" else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
