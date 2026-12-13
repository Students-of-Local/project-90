#!/usr/bin/env python3
"""Deterministic eval-case generator for the unit-dim-convert Project 90 skill.

Each record states one real-world work order, lab note, freight spec, or clinical line with an
explicit rounding request. The expected card output is computed here, from NIST SP 811 / SP 330
definitions, with exact rational arithmetic. The skill is never executed, imported, or consulted.

Usage:
    python3 scripts/eval_generators/unit-dim-convert.py --split dev --out skills/unit-dim-convert/evals/dev.jsonl
    python3 scripts/eval_generators/unit-dim-convert.py --split heldout --out skills/unit-dim-convert/evals/heldout.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from typing import Any

F = Fraction

# Independent source table: dimension -> {token: exact factor to the dimension's base unit}.
LINEAR: dict[str, dict[str, str]] = {
    "length": {  # base metre
        "mm": "0.001",
        "cm": "0.01",
        "m": "1",
        "km": "1000",
        "in": "0.0254",
        "ft": "0.3048",
        "yd": "0.9144",
        "mi": "1609.344",
        "nmi": "1852",
    },
    "mass": {  # base kilogram
        "mg": "0.000001",
        "g": "0.001",
        "kg": "1",
        "t": "1000",
        "oz": "0.028349523125",
        "lb": "0.45359237",
        "ton_us": "907.18474",
    },
    "volume": {  # base litre
        "ml": "0.001",
        "l": "1",
        "m3": "1000",
        "floz_us": "0.0295735295625",
        "cup_us": "0.2365882365",
        "pt_us": "0.473176473",
        "qt_us": "0.946352946",
        "gal_us": "3.785411784",
        "gal_imp": "4.54609",
        "bbl_us": "158.987294928",
    },
    "area": {  # base square metre
        "mm2": "0.000001",
        "cm2": "0.0001",
        "m2": "1",
        "ha": "10000",
        "km2": "1000000",
        "in2": "0.00064516",
        "ft2": "0.09290304",
        "yd2": "0.83612736",
        "acre": "4046.8564224",
    },
    "pressure": {  # base pascal
        "pa": "1",
        "kpa": "1000",
        "mpa": "1000000",
        "bar": "100000",
        "mbar": "100",
        "atm": "101325",
        "psi": F("4.4482216152605") / F("0.00064516"),
        "torr": F(101325, 760),
        "inhg": "3386.389",
        "mmhg": "133.322387415",
    },
    "energy": {  # base joule
        "j": "1",
        "kj": "1000",
        "mj": "1000000",
        "cal": "4.184",
        "kcal": "4184",
        "btu": "1055.05585262",
        "wh": "3600",
        "kwh": "3600000",
    },
    "power": {
        "w": "1",
        "kw": "1000",
        "mw": "1000000",
        "hp": F(550) * F("0.3048") * F("4.4482216152605"),
    },
    "speed": {  # base metre per second
        "m_s": "1",
        "km_h": F(1000, 3600),
        "mph": F("1609.344") / F(3600),
        "kn": F(1852, 3600),
        "ft_s": "0.3048",
    },
    "data": {  # base byte
        "bit": "0.125",
        "byte": "1",
        "kb": "1000",
        "kib": "1024",
        "mb": "1000000",
        "mib": "1048576",
        "gb": "1000000000",
        "gib": "1073741824",
        "tb": "1000000000000",
        "tib": "1099511627776",
    },
    "torque": {"nm": "1", "ft_lb": "1.3558179483314004", "in_lb": "0.1129848290276167"},
    "mass_ratio": {  # base kg/kg
        "mcg_per_kg": "0.000000001",
        "mg_per_kg": "0.000001",
        "g_per_kg": "0.001",
        "mcg_per_lb": "0.000000001",
        "mg_per_lb": "0.000001",
    },
    "concentration": {  # base kg per litre
        "mcg_per_ml": "0.000001",
        "mg_per_ml": "0.001",
        "g_per_l": "0.001",
    },
    "price_mass": {"usd_per_kg": "1", "usd_per_lb": "1", "usd_per_ton": "1"},
}

# Divisor applied after the factor table for the per-pound ratio and price units.
PER_POUND = {
    "mcg_per_lb": "0.45359237",
    "mg_per_lb": "0.45359237",
    "usd_per_lb": "0.45359237",
}
PER_TON = {"usd_per_ton": "907.18474"}

# Fuel economy is an inverse relation: base is litre per 100 km.
MPG_TO_L100 = {
    "mpgus": F(100) * F("3.785411784") / F("1.609344"),
    "mpgimp": F(100) * F("4.54609") / F("1.609344"),
}

# Temperature is affine: base is kelvin.
TEMP_C = F("273.15")
TEMP_F = F("459.67")


def _factor(dim: str, token: str) -> Fraction:
    if token in PER_POUND:
        return F(LINEAR[dim][token]) / F(PER_POUND[token])
    if token in PER_TON:
        return F(LINEAR[dim][token]) / F(PER_TON[token])
    return F(LINEAR[dim][token])


def _linear(value: Fraction, src: str, dst: str, dim: str) -> Fraction:
    return value * _factor(dim, src) / _factor(dim, dst)


def _temperature(value: Fraction, src: str, dst: str) -> Fraction:
    if src == "c":
        kelvin = value + TEMP_C
    elif src == "f":
        kelvin = (value + TEMP_F) * F(5, 9)
    else:
        kelvin = value
    if dst == "c":
        return kelvin - TEMP_C
    if dst == "f":
        return kelvin * F(9, 5) - TEMP_F
    return kelvin


def _fuel(value: Fraction, src: str, dst: str) -> Fraction:
    base = value if src == "l_per_100km" else MPG_TO_L100[src] / value
    return base if dst == "l_per_100km" else MPG_TO_L100[dst] / base


def convert(value: Fraction, src: str, dst: str) -> Fraction:
    if src in ("c", "f", "k") and dst in ("c", "f", "k"):
        return _temperature(value, src, dst)
    if src in ("l_per_100km", "mpgus", "mpgimp") and dst in (
        "l_per_100km",
        "mpgus",
        "mpgimp",
    ):
        return _fuel(value, src, dst)
    for dim, table in LINEAR.items():
        if src in table and dst in table:
            return _linear(value, src, dst, dim)
    raise ValueError(f"no path from {src} to {dst}")


def _format(value: Fraction, places: int) -> str:
    with localcontext() as ctx:
        ctx.prec = 60
        quantum = Decimal(1).scaleb(-places)
        exact = Decimal(value.numerator) / Decimal(value.denominator)
        return str(exact.quantize(quantum, rounding=ROUND_HALF_UP))


def _near_tie(value: Fraction, places: int) -> bool:
    scaled = value * 10**places
    frac = scaled - scaled.numerator // scaled.denominator
    return abs(frac - F(1, 2)) < F(1, 10**9)


def expected_for(record: dict[str, Any]) -> dict[str, Any]:
    value = F(str(record["value"]))
    places = int(record["precision"])
    converted = convert(value, record["from"], record["to"])
    if _near_tie(converted, places):
        raise ValueError(
            f"record {record['id']} lands on a rounding tie; pick another value"
        )
    with localcontext() as ctx:
        ctx.prec = 12
        converted_json = float(
            Decimal(converted.numerator) / Decimal(converted.denominator)
        )
    return {
        "value": record["value"],
        "from_unit": record["from"],
        "to_unit": record["to"],
        "converted_value": converted_json,
        "formatted": _format(converted, places),
    }


DEV: list[dict[str, Any]] = [
    {
        "tier": "pressure",
        "value": 3000,
        "from": "psi",
        "to": "bar",
        "precision": 1,
        "input": "Work order 4471: hydrostatic test the jacket to 3,000 psi, then log the result in bar to 1 decimal place.",
    },
    {
        "tier": "mass",
        "value": 1850,
        "from": "lb",
        "to": "kg",
        "precision": 1,
        "input": "Freight spec: pallet gross weight is 1,850 lb. Show the same weight in kilograms to 1 decimal place.",
    },
    {
        "tier": "length",
        "value": 2.75,
        "from": "mi",
        "to": "km",
        "precision": 2,
        "input": "Survey note: the north boundary runs 2.75 mi along the ridge. Report that distance in kilometers to 2 decimal places.",
    },
    {
        "tier": "area",
        "value": 3200,
        "from": "ft2",
        "to": "m2",
        "precision": 1,
        "input": "Roof takeoff: 3,200 ft2 of standing-seam panel. Convert the area to square meters to 1 decimal place.",
    },
    {
        "tier": "volume",
        "value": 750,
        "from": "ml",
        "to": "qt_us",
        "precision": 2,
        "input": "Lab bench: dispense 750 mL of buffer into the carboy. Give that volume in US quarts to 2 decimals.",
    },
    {
        "tier": "temperature",
        "value": 134.0,
        "from": "c",
        "to": "f",
        "precision": 1,
        "input": "Sterilizer log: the cycle peaked at 134.0 C at 08:12. Record that temperature in Fahrenheit to 1 decimal place.",
    },
    {
        "tier": "energy",
        "value": 2450,
        "from": "kwh",
        "to": "btu",
        "precision": 0,
        "input": "Meter reading: the compressor drew 2,450 kWh this month. Express that energy in BTU to the nearest whole number.",
    },
    {
        "tier": "power",
        "value": 250,
        "from": "hp",
        "to": "kw",
        "precision": 1,
        "input": "Nameplate on the transfer pump reads 250 hp. Convert that rating to kW to 1 decimal place.",
    },
    {
        "tier": "speed",
        "value": 55,
        "from": "mph",
        "to": "km_h",
        "precision": 0,
        "input": "The site mast logged a 55 mph gust this morning. Convert that wind speed to km/h to 0 decimal places.",
    },
    {
        "tier": "data",
        "value": 750,
        "from": "mb",
        "to": "mib",
        "precision": 1,
        "input": "The upload batch is 750 MB. Report the same size in MiB to 1 decimal place.",
    },
    {
        "tier": "torque",
        "value": 85,
        "from": "ft_lb",
        "to": "nm",
        "precision": 1,
        "input": "Wheel nut spec: tighten to 85 ft-lb. Convert that torque to N-m to 1 decimal place.",
    },
    {
        "tier": "mass_ratio",
        "value": 15,
        "from": "mg_per_kg",
        "to": "mg_per_lb",
        "precision": 2,
        "input": "Dosing chart: amoxicillin at 15 mg/kg per day. Convert that dose to mg/lb to 2 decimals.",
    },
    {
        "tier": "price_mass",
        "value": 2.35,
        "from": "usd_per_lb",
        "to": "usd_per_kg",
        "precision": 2,
        "input": "Quote for cold-rolled sheet is $2.35/lb. Give the same price in $/kg to 2 decimals.",
    },
    {
        "tier": "fuel_economy",
        "value": 8.4,
        "from": "l_per_100km",
        "to": "mpgus",
        "precision": 1,
        "input": "Road test: the van returned 8.4 L/100km combined. Convert that to US mpg to 1 decimal place.",
    },
]


HELDOUT: list[dict[str, Any]] = [
    {
        "tier": "length",
        "value": 8.5,
        "from": "in",
        "to": "cm",
        "precision": 1,
        "input": "Machine shop: 8.5 in of table travel remains. Report that travel in cm to 1 decimal place.",
    },
    {
        "tier": "length",
        "value": 12.5,
        "from": "ft",
        "to": "m",
        "precision": 2,
        "input": "Rigging plan: the spreader bar is 12.5 ft long. State that length in meters to 2 decimal places.",
    },
    {
        "tier": "mass",
        "value": 2200,
        "from": "lb",
        "to": "t",
        "precision": 3,
        "input": "Scale ticket: the load came in at 2,200 lb. Convert that mass to metric tonnes to 3 decimal places.",
    },
    {
        "tier": "mass",
        "value": 14,
        "from": "oz",
        "to": "g",
        "precision": 1,
        "input": "Formulation: add 14 oz of pigment to the batch. Express that mass in grams to 1 decimal place.",
    },
    {
        "tier": "volume",
        "value": 12,
        "from": "gal_imp",
        "to": "l",
        "precision": 1,
        "input": "Tank order: 12 imperial gallons of coolant for the press. Convert that volume to liters to 1 decimal place.",
    },
    {
        "tier": "area",
        "value": 0.45,
        "from": "acre",
        "to": "m2",
        "precision": 0,
        "input": "Site plan: the detention pond covers 0.45 acre. Convert that area to square meters to the nearest whole number.",
    },
    {
        "tier": "temperature",
        "value": 98.6,
        "from": "f",
        "to": "c",
        "precision": 1,
        "input": "Patient chart: oral temperature 98.6 F. Record it in Celsius to 1 decimal place.",
    },
    {
        "tier": "temperature",
        "value": 77.4,
        "from": "k",
        "to": "c",
        "precision": 2,
        "input": "Cryo log: the dewar held 77.4 K overnight. Convert that temperature to Celsius to 2 decimal places.",
    },
    {
        "tier": "pressure",
        "value": 32,
        "from": "psi",
        "to": "kpa",
        "precision": 1,
        "input": "Tire placard: 32 psi cold. Convert that pressure to kPa to 1 decimal place.",
    },
    {
        "tier": "pressure",
        "value": 2.4,
        "from": "bar",
        "to": "psi",
        "precision": 1,
        "input": "Hydraulic spec: 2.4 bar working pressure at the relief valve. Convert to psi to 1 decimal place.",
    },
    {
        "tier": "energy",
        "value": 18000,
        "from": "btu",
        "to": "kwh",
        "precision": 2,
        "input": "Gas bill: the building used 18,000 BTU today. Convert that energy to kWh to 2 decimals.",
    },
    {
        "tier": "power",
        "value": 75,
        "from": "kw",
        "to": "hp",
        "precision": 2,
        "input": "Generator output: 75 kW continuous at the panel. Convert that rating to hp.",
    },
    {
        "tier": "speed",
        "value": 120,
        "from": "km_h",
        "to": "mph",
        "precision": 1,
        "input": "Highway limit: 120 km/h on the ring road. Convert that speed to mph to 1 decimal place.",
    },
    {
        "tier": "data",
        "value": 1.5,
        "from": "gib",
        "to": "gb",
        "precision": 2,
        "input": "Volume claim: the array holds 1.5 GiB of blocks. Report that size in GB to 2 decimals.",
    },
    {
        "tier": "torque",
        "value": 120,
        "from": "nm",
        "to": "ft_lb",
        "precision": 1,
        "input": "Service manual: lug torque is 120 N-m. Convert that torque to ft-lb to 1 decimal place.",
    },
    {
        "tier": "mass_ratio",
        "value": 0.5,
        "from": "mg_per_kg",
        "to": "mcg_per_kg",
        "precision": 0,
        "input": "Pharmacy label: 0.5 mg/kg per dose for the child. Convert that dose to mcg/kg to the nearest whole number.",
    },
    {
        "tier": "price_mass",
        "value": 0.85,
        "from": "usd_per_kg",
        "to": "usd_per_lb",
        "precision": 3,
        "input": "Commodity desk: resin is $0.85/kg today. Convert that price to $/lb to 3 decimal places.",
    },
    {
        "tier": "fuel_economy",
        "value": 32,
        "from": "mpgus",
        "to": "l_per_100km",
        "precision": 2,
        "input": "Owner report: the wagon returns 32 mpg (US) on the highway. Convert that to L/100km to 2 decimals.",
    },
]


def generate_cases(split: str) -> list[dict[str, Any]]:
    pool = DEV if split == "dev" else HELDOUT
    cases: list[dict[str, Any]] = []
    for idx, record in enumerate(pool, start=1):
        entry = dict(record, id=f"{split}-{record['tier']}-{idx:02d}")
        cases.append(
            {
                "id": entry["id"],
                "tier": entry["tier"],
                "input": entry["input"],
                "expected": expected_for(entry),
            }
        )
    return cases


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "heldout"], default="dev")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    cases = generate_cases(args.split)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(cases)} {args.split} cases to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
