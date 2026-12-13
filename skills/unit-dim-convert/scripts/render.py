#!/usr/bin/env python3
"""Deterministic renderer: exact NIST SP 811 / SP 330 unit and dimensional conversion.

P vs NP split: the <=3B student only extracts ONE bounded card (value, from_unit, to_unit,
precision) from real-world text. This script owns every number: exact rational conversion
(Fraction), dimensional compatibility, half-up rounding, and canonical JSON output. The
student never performs arithmetic.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

REQUIRED_KEYS = ("value", "from_unit", "to_unit", "precision")
CARD_KEYS = frozenset(REQUIRED_KEYS)
MAX_PRECISION = 6
SIG_DIGITS = 12

F = Fraction

# --- Exact conversion factors (NIST SP 811 / SP 330 definitions) -------------
# token -> (dimension, kind, parameter)
#   kind "linear": base_value = value * parameter
#   kind "celsius" / "fahrenheit" / "kelvin": base is kelvin
#   kind "l100" (base, litres per 100 km) / "mpgus" / "mpgimp": base = parameter / value
UNITS: dict[str, tuple[str, str, Fraction]] = {
    # length (base metre)
    "mm": ("length", "linear", F(1, 1000)),
    "cm": ("length", "linear", F(1, 100)),
    "m": ("length", "linear", F(1)),
    "km": ("length", "linear", F(1000)),
    "in": ("length", "linear", F("0.0254")),
    "ft": ("length", "linear", F("0.3048")),
    "yd": ("length", "linear", F("0.9144")),
    "mi": ("length", "linear", F("1609.344")),
    "nmi": ("length", "linear", F(1852)),
    # mass (base kilogram)
    "mg": ("mass", "linear", F(1, 1000000)),
    "g": ("mass", "linear", F(1, 1000)),
    "kg": ("mass", "linear", F(1)),
    "t": ("mass", "linear", F(1000)),
    "oz": ("mass", "linear", F("0.028349523125")),
    "lb": ("mass", "linear", F("0.45359237")),
    "ton_us": ("mass", "linear", F("907.18474")),
    # volume (base litre)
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
    # area (base square metre)
    "mm2": ("area", "linear", F(1, 1000000)),
    "cm2": ("area", "linear", F(1, 10000)),
    "m2": ("area", "linear", F(1)),
    "ha": ("area", "linear", F(10000)),
    "km2": ("area", "linear", F(1000000)),
    "in2": ("area", "linear", F("0.00064516")),
    "ft2": ("area", "linear", F("0.09290304")),
    "yd2": ("area", "linear", F("0.83612736")),
    "acre": ("area", "linear", F("4046.8564224")),
    # temperature (base kelvin, affine)
    "c": ("temperature", "celsius", F(0)),
    "f": ("temperature", "fahrenheit", F(0)),
    "k": ("temperature", "kelvin", F(0)),
    # pressure (base pascal)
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
    # energy (base joule)
    "j": ("energy", "linear", F(1)),
    "kj": ("energy", "linear", F(1000)),
    "mj": ("energy", "linear", F(1000000)),
    "cal": ("energy", "linear", F("4.184")),
    "kcal": ("energy", "linear", F(4184)),
    "btu": ("energy", "linear", F("1055.05585262")),
    "wh": ("energy", "linear", F(3600)),
    "kwh": ("energy", "linear", F(3600000)),
    # power (base watt)
    "w": ("power", "linear", F(1)),
    "kw": ("power", "linear", F(1000)),
    "mw": ("power", "linear", F(1000000)),
    "hp": ("power", "linear", F(550) * F("0.3048") * F("4.4482216152605")),
    # speed (base metre per second)
    "m_s": ("speed", "linear", F(1)),
    "km_h": ("speed", "linear", F(1000, 3600)),
    "mph": ("speed", "linear", F("1609.344") / F(3600)),
    "kn": ("speed", "linear", F(1852, 3600)),
    "ft_s": ("speed", "linear", F("0.3048")),
    # data (base byte)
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
    # torque (base newton metre)
    "nm": ("torque", "linear", F(1)),
    "ft_lb": ("torque", "linear", F("0.3048") * F("4.4482216152605")),
    "in_lb": ("torque", "linear", F("0.0254") * F("4.4482216152605")),
    # dose per body mass (base kg/kg, dimensionless ratio)
    "mcg_per_kg": ("mass_ratio", "linear", F(1, 1000000000)),
    "mg_per_kg": ("mass_ratio", "linear", F(1, 1000000)),
    "g_per_kg": ("mass_ratio", "linear", F(1, 1000)),
    "mcg_per_lb": ("mass_ratio", "linear", F(1, 1000000000) / F("0.45359237")),
    "mg_per_lb": ("mass_ratio", "linear", F(1, 1000000) / F("0.45359237")),
    # concentration (base kg per litre)
    "mcg_per_ml": ("concentration", "linear", F(1, 1000000) / F(1, 1000)),
    "mg_per_ml": ("concentration", "linear", F(1, 1000000) / F(1, 1000)),
    "g_per_l": ("concentration", "linear", F(1, 1000)),
    # price per mass (base US dollar per kilogram)
    "usd_per_kg": ("price_mass", "linear", F(1)),
    "usd_per_lb": ("price_mass", "linear", F(1) / F("0.45359237")),
    "usd_per_ton": ("price_mass", "linear", F(1) / F("907.18474")),
    # fuel economy (base litre per 100 km, inverse relation)
    "l_per_100km": ("fuel_economy", "l100", F(1)),
    "mpgus": ("fuel_economy", "mpgus", F(100) * F("3.785411784") / F("1.609344")),
    "mpgimp": ("fuel_economy", "mpgimp", F(100) * F("4.54609") / F("1.609344")),
}

ALIASES: dict[str, str] = {
    "mm": "mm",
    "millimeter": "mm",
    "millimetre": "mm",
    "millimeters": "mm",
    "millimetres": "mm",
    "cm": "cm",
    "centimeter": "cm",
    "centimetre": "cm",
    "centimeters": "cm",
    "centimetres": "cm",
    "m": "m",
    "meter": "m",
    "metre": "m",
    "meters": "m",
    "metres": "m",
    "km": "km",
    "kilometer": "km",
    "kilometre": "km",
    "kilometers": "km",
    "kilometres": "km",
    "kph": "km_h",
    "in": "in",
    "inch": "in",
    "inches": "in",
    '"': "in",
    "ft": "ft",
    "foot": "ft",
    "feet": "ft",
    "'": "ft",
    "yd": "yd",
    "yard": "yd",
    "yards": "yd",
    "mi": "mi",
    "mile": "mi",
    "miles": "mi",
    "nmi": "nmi",
    "nautical_mile": "nmi",
    "n_mi": "nmi",
    "mg": "mg",
    "milligram": "mg",
    "milligrams": "mg",
    "g": "g",
    "gram": "g",
    "grams": "g",
    "kg": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "kilo": "kg",
    "kilos": "kg",
    "t": "t",
    "tonne": "t",
    "tonnes": "t",
    "metric_ton": "t",
    "mt": "t",
    "oz": "oz",
    "ounce": "oz",
    "ounces": "oz",
    "lb": "lb",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
    "ton_us": "ton_us",
    "ton": "ton_us",
    "tons": "ton_us",
    "short_ton": "ton_us",
    "us_ton": "ton_us",
    "ml": "ml",
    "milliliter": "ml",
    "millilitre": "ml",
    "milliliters": "ml",
    "millilitres": "ml",
    "l": "l",
    "liter": "l",
    "litre": "l",
    "liters": "l",
    "litres": "l",
    "m3": "m3",
    "cubic_meter": "m3",
    "cubic_metre": "m3",
    "cubic_meters": "m3",
    "floz_us": "floz_us",
    "fl_oz": "floz_us",
    "fluid_ounce": "floz_us",
    "floz": "floz_us",
    "fl_oz_us": "floz_us",
    "cup_us": "cup_us",
    "cup": "cup_us",
    "cups": "cup_us",
    "pt_us": "pt_us",
    "pint": "pt_us",
    "pints": "pt_us",
    "pint_us": "pt_us",
    "qt_us": "qt_us",
    "quart": "qt_us",
    "quarts": "qt_us",
    "quart_us": "qt_us",
    "qt": "qt_us",
    "gal_us": "gal_us",
    "gal": "gal_us",
    "gallon": "gal_us",
    "gallons": "gal_us",
    "us_gallon": "gal_us",
    "gal_imp": "gal_imp",
    "imperial_gallon": "gal_imp",
    "uk_gallon": "gal_imp",
    "gal_uk": "gal_imp",
    "bbl_us": "bbl_us",
    "barrel": "bbl_us",
    "barrels": "bbl_us",
    "bbl": "bbl_us",
    "mm2": "mm2",
    "cm2": "cm2",
    "m2": "m2",
    "sq_m": "m2",
    "square_meter": "m2",
    "square_metre": "m2",
    "m_squared": "m2",
    "ha": "ha",
    "hectare": "ha",
    "hectares": "ha",
    "km2": "km2",
    "square_kilometer": "km2",
    "sq_km": "km2",
    "in2": "in2",
    "sq_in": "in2",
    "square_inch": "in2",
    "in_squared": "in2",
    "ft2": "ft2",
    "sq_ft": "ft2",
    "square_foot": "ft2",
    "square_feet": "ft2",
    "ft_squared": "ft2",
    "yd2": "yd2",
    "sq_yd": "yd2",
    "square_yard": "yd2",
    "acre": "acre",
    "acres": "acre",
    "ac": "acre",
    "c": "c",
    "celsius": "c",
    "centigrade": "c",
    "degc": "c",
    "dc": "c",
    "f": "f",
    "fahrenheit": "f",
    "degf": "f",
    "df": "f",
    "k": "k",
    "kelvin": "k",
    "degk": "k",
    "dk": "k",
    "pa": "pa",
    "pascal": "pa",
    "pascals": "pa",
    "kpa": "kpa",
    "kilopascal": "kpa",
    "kilopascals": "kpa",
    "mpa": "mpa",
    "megapascal": "mpa",
    "megapascals": "mpa",
    "bar": "bar",
    "bars": "bar",
    "mbar": "mbar",
    "millibar": "mbar",
    "millibars": "mbar",
    "atm": "atm",
    "atmosphere": "atm",
    "atmospheres": "atm",
    "psi": "psi",
    "psig": "psi",
    "psia": "psi",
    "lbf_in2": "psi",
    "lb_in2": "psi",
    "torr": "torr",
    "mmhg": "mmhg",
    "inhg": "inhg",
    "in_hg": "inhg",
    "j": "j",
    "joule": "j",
    "joules": "j",
    "kj": "kj",
    "kilojoule": "kj",
    "kilojoules": "kj",
    "mj": "mj",
    "megajoule": "mj",
    "megajoules": "mj",
    "cal": "cal",
    "calorie": "cal",
    "calories": "cal",
    "kcal": "kcal",
    "kilocalorie": "kcal",
    "kilocalories": "kcal",
    "btu": "btu",
    "btus": "btu",
    "btu_it": "btu",
    "wh": "wh",
    "watthour": "wh",
    "watt_hour": "wh",
    "kwh": "kwh",
    "kilowatthour": "kwh",
    "kilowatt_hour": "kwh",
    "w": "w",
    "watt": "w",
    "watts": "w",
    "kw": "kw",
    "kilowatt": "kw",
    "kilowatts": "kw",
    "mw": "mw",
    "megawatt": "mw",
    "megawatts": "mw",
    "hp": "hp",
    "horsepower": "hp",
    "bhp": "hp",
    "m_s": "m_s",
    "mps": "m_s",
    "m_per_s": "m_s",
    "meters_per_second": "m_s",
    "km_h": "km_h",
    "kmh": "km_h",
    "km_per_h": "km_h",
    "kilometers_per_hour": "km_h",
    "km_per_hr": "km_h",
    "mph": "mph",
    "mi_h": "mph",
    "miles_per_hour": "mph",
    "mi_per_h": "mph",
    "kn": "kn",
    "knot": "kn",
    "knots": "kn",
    "ft_s": "ft_s",
    "fps": "ft_s",
    "ft_per_s": "ft_s",
    "bit": "bit",
    "bits": "bit",
    "b": "bit",
    "byte": "byte",
    "bytes": "byte",
    "kb": "kb",
    "kilobyte": "kb",
    "kilobytes": "kb",
    "kib": "kib",
    "kibibyte": "kib",
    "kibibytes": "kib",
    "mb": "mb",
    "megabyte": "mb",
    "megabytes": "mb",
    "mib": "mib",
    "mebibyte": "mib",
    "mebibytes": "mib",
    "gb": "gb",
    "gigabyte": "gb",
    "gigabytes": "gb",
    "gib": "gib",
    "gibibyte": "gib",
    "gibibytes": "gib",
    "tb": "tb",
    "terabyte": "tb",
    "terabytes": "tb",
    "tib": "tib",
    "tebibyte": "tib",
    "tebibytes": "tib",
    "nm": "nm",
    "n_m": "nm",
    "newton_meter": "nm",
    "newton_metre": "nm",
    "newton_meters": "nm",
    "ft_lb": "ft_lb",
    "ftlb": "ft_lb",
    "ft_lbs": "ft_lb",
    "foot_pound": "ft_lb",
    "lb_ft": "ft_lb",
    "lbf_ft": "ft_lb",
    "in_lb": "in_lb",
    "inlb": "in_lb",
    "inch_pound": "in_lb",
    "lb_in": "in_lb",
    "lbf_in": "in_lb",
    "mg_per_kg": "mg_per_kg",
    "mg_kg": "mg_per_kg",
    "mcg_per_kg": "mcg_per_kg",
    "ug_per_kg": "mcg_per_kg",
    "mcg_kg": "mcg_per_kg",
    "ug_kg": "mcg_per_kg",
    "g_per_kg": "g_per_kg",
    "g_kg": "g_per_kg",
    "mg_per_lb": "mg_per_lb",
    "mg_lb": "mg_per_lb",
    "mcg_per_lb": "mcg_per_lb",
    "mcg_lb": "mcg_per_lb",
    "mg_per_ml": "mg_per_ml",
    "mg_ml": "mg_per_ml",
    "mcg_per_ml": "mcg_per_ml",
    "mcg_ml": "mcg_per_ml",
    "g_per_l": "g_per_l",
    "g_l": "g_per_l",
    "usd_per_kg": "usd_per_kg",
    "$/kg": "usd_per_kg",
    "usd_kg": "usd_per_kg",
    "dollars_per_kg": "usd_per_kg",
    "usd_per_lb": "usd_per_lb",
    "$/lb": "usd_per_lb",
    "usd_lb": "usd_per_lb",
    "dollars_per_lb": "usd_per_lb",
    "usd_per_ton": "usd_per_ton",
    "$/ton": "usd_per_ton",
    "usd_ton": "usd_per_ton",
    "l_per_100km": "l_per_100km",
    "l_100km": "l_per_100km",
    "l_per_100_km": "l_per_100km",
    "liters_per_100km": "l_per_100km",
    "mpgus": "mpgus",
    "mpg_us": "mpgus",
    "mpg": "mpgus",
    "us_mpg": "mpgus",
    "mpgimp": "mpgimp",
    "mpg_imp": "mpgimp",
    "mpg_uk": "mpgimp",
    "imperial_mpg": "mpgimp",
}


def _normalize_token(text: object) -> str | None:
    if not isinstance(text, str):
        return None
    raw = text.strip().lower()
    if raw in ALIASES:
        return ALIASES[raw]
    squashed = re.sub(r"[^a-z0-9]+", "_", raw).strip("_")
    if squashed in ALIASES:
        return ALIASES[squashed]
    if squashed in UNITS:
        return squashed
    return None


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
    # mpgus / mpgimp: the base unit (litres per 100 km) is inversely proportional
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
    """Exact conversion of `value` from `from_unit` to `to_unit`. Raises ValueError on mismatch."""
    src_dim, src_kind, src_param = UNITS[from_unit]
    dst_dim, dst_kind, dst_param = UNITS[to_unit]
    if src_dim != dst_dim:
        raise ValueError(f"{src_dim} cannot be converted to {dst_dim}")
    base = _to_base(src_kind, src_param, value)
    return _from_base(dst_kind, dst_param, base)


def _round_half_up(value: Fraction, places: int) -> Decimal:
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
        return Decimal(whole).scaleb(-places)


def _significant(value: Fraction) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = SIG_DIGITS
        return Decimal(value.numerator) / Decimal(value.denominator)


def _number_from_card(raw: object) -> Fraction | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return F(raw)
    if isinstance(raw, Decimal):
        return F(raw)
    return None


def _json_number(value: Fraction) -> float | int:
    if value.denominator == 1:
        return value.numerator
    return float(_significant(value))


def render_card(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: value, from_unit, to_unit, precision."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with `{`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."
        ]
    try:
        card = json.loads(raw, parse_float=Decimal)
    except (ValueError, TypeError) as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(card, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    missing = [key for key in REQUIRED_KEYS if key not in card]
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    extra = sorted(set(card) - CARD_KEYS)
    if extra:
        return None, [
            f"FIX: Remove unknown keys: {', '.join(extra)}. The card holds exactly four keys."
        ]

    value = _number_from_card(card["value"])
    if value is None:
        return None, [
            "FIX: `value` must be a JSON number copied from the text, with no commas, quotes, or unit symbol."
        ]

    from_token = _normalize_token(card["from_unit"])
    if from_token is None:
        return None, [
            "FIX: `from_unit` is not a known unit token. Use one token from the unit table in the instructions."
        ]
    to_token = _normalize_token(card["to_unit"])
    if to_token is None:
        return None, [
            "FIX: `to_unit` is not a known unit token. Use one token from the unit table in the instructions."
        ]

    precision = card["precision"]
    if (
        isinstance(precision, bool)
        or not isinstance(precision, int)
        or not 0 <= precision <= MAX_PRECISION
    ):
        return None, [
            f"FIX: `precision` must be a whole number of decimal places from 0 to {MAX_PRECISION}."
        ]

    if UNITS[from_token][0] != UNITS[to_token][0]:
        return None, [
            f"FIX: Converted dimensions must match: {from_token} is {UNITS[from_token][0]} "
            f"but {to_token} is {UNITS[to_token][0]}. Pick a `to_unit` in the same dimension as `from_unit`."
        ]

    try:
        converted = convert(value, from_token, to_token)
    except ZeroDivisionError:
        return None, [
            "FIX: Fuel economy conversion with value 0 is undefined. Copy the non-zero number from the text."
        ]

    payload = {
        "value": _json_number(value),
        "from_unit": from_token,
        "to_unit": to_token,
        "converted_value": _json_number(converted),
        "formatted": str(_round_half_up(converted, precision)),
    }
    return json.dumps(payload, ensure_ascii=False), []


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
