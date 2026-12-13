#!/usr/bin/env python3
"""Deterministic eval-case generator for the unit-currency-calc Project 90 skill.

Writes skills/unit-currency-calc/evals/heldout.jsonl. Every expected value is recomputed
here from the case record with its own Decimal implementation of the same documented
table and formulas; the skill's render.py and check.py are never imported or run.
stdlib only.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "skills" / "unit-currency-calc" / "evals" / "heldout.jsonl"

# unit -> (dimension, how many base units one of it is worth)
UNITS = {
    "mi": ("length", Decimal("1609.344")),
    "km": ("length", Decimal("1000")),
    "m": ("length", Decimal("1")),
    "cm": ("length", Decimal("0.01")),
    "mm": ("length", Decimal("0.001")),
    "ft": ("length", Decimal("0.3048")),
    "in": ("length", Decimal("0.0254")),
    "kg": ("mass", Decimal("1000")),
    "g": ("mass", Decimal("1")),
    "lb": ("mass", Decimal("453.59237")),
    "oz": ("mass", Decimal("28.349523125")),
    "gal": ("volume", Decimal("3.785411784")),
    "L": ("volume", Decimal("1")),
    "mL": ("volume", Decimal("0.001")),
    "mph": ("speed", Decimal("1.609344")),
    "km/h": ("speed", Decimal("1")),
    "m/s": ("speed", Decimal("3.6")),
    "acre": ("area", Decimal("4046.8564224")),
    "m2": ("area", Decimal("1")),
    "ft2": ("area", Decimal("0.09290304")),
    "ha": ("area", Decimal("10000")),
    "GB": ("data", Decimal("1000000000")),
    "GiB": ("data", Decimal("1073741824")),
    "MB": ("data", Decimal("1000000")),
    "MiB": ("data", Decimal("1048576")),
    "TB": ("data", Decimal("1000000000000")),
    "TiB": ("data", Decimal("1099511627776")),
    "h": ("time", Decimal("3600")),
    "min": ("time", Decimal("60")),
    "s": ("time", Decimal("1")),
    "day": ("time", Decimal("86400")),
}


def _quantize(value: Decimal, digits: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)


def _number(value: Decimal):
    return int(value) if value == value.to_integral_value() else float(value)


def _convert(amount: Decimal, source: str, target: str) -> Decimal:
    if source in {"C", "F", "K"} or target in {"C", "F", "K"}:
        if source == "C":
            celsius = amount
        elif source == "F":
            celsius = (amount - Decimal(32)) * Decimal(5) / Decimal(9)
        else:
            celsius = amount - Decimal("273.15")
        if target == "C":
            return celsius
        if target == "F":
            return celsius * Decimal(9) / Decimal(5) + Decimal(32)
        return celsius + Decimal("273.15")
    left, right = UNITS[source], UNITS[target]
    if left[0] != right[0]:
        raise ValueError(f"{source} and {target} are different dimensions")
    return amount * left[1] / right[1]


def _raw(record: dict) -> tuple[Decimal, str | None]:
    """Unrounded running value and unit after the record's action (or action chain)."""
    kind = record["kind"]
    amount = Decimal(str(record["value"]))
    if kind == "convert":
        value = _convert(amount, record["from"], record["to"])
        unit = record["to"]
    elif kind == "percent_of":
        value = amount * Decimal(str(record["pct"])) / Decimal(100)
        unit = None
    elif kind == "percent_change":
        value = amount * (Decimal(1) + Decimal(str(record["pct"])) / Decimal(100))
        unit = None
    elif kind == "margin":
        value = amount / (Decimal(1) - Decimal(str(record["pct"])) / Decimal(100))
        unit = None
    elif kind == "markup":
        value = amount * (Decimal(1) + Decimal(str(record["pct"])) / Decimal(100))
        unit = None
    elif kind == "rate":
        value = amount / Decimal(str(record["base"])) * Decimal(100)
        unit = "%"
    elif kind == "interest_simple":
        years = Decimal(str(record["years"]))
        value = amount * (
            Decimal(1) + Decimal(str(record["rate"])) * years / Decimal(100)
        )
        unit = None
    elif kind == "interest_compound":
        value = amount * (
            (Decimal(1) + Decimal(str(record["rate"])) / Decimal(100))
            ** int(record["years"])
        )
        unit = None
    elif kind == "fx":
        value = amount * Decimal(str(record["rate"]))
        unit = record["code"]
    else:
        raise ValueError(f"unknown kind {kind}")

    chain = record.get("chain")
    if chain:
        if chain["kind"] != "percent_change":
            raise ValueError(f"unknown chain kind {chain['kind']}")
        value = value * (Decimal(1) + Decimal(str(chain["pct"])) / Decimal(100))
    return value, unit


def _label(record: dict, kind: str, pct: str | None = None) -> str:
    value = record["value"]
    if kind == "convert":
        return f"{value} {record['from']} to {record['to']}"
    if kind == "percent_of":
        return f"{record['pct']}% of {value}"
    if kind == "percent_change":
        share = record["pct"] if pct is None else pct
        return f"{'' if str(share).startswith('-') else '+'}{share}% change"
    if kind == "margin":
        return f"price at {record['pct']}% margin"
    if kind == "markup":
        return f"{record['pct']}% markup"
    if kind == "rate":
        return f"{value} of {record['base']} as percent"
    if kind in {"interest_simple", "interest_compound"}:
        return f"{record['rate']}% for {record['years']} years"
    if kind == "fx":
        return f"currency at supplied rate {record['rate']}"
    raise ValueError(f"unknown kind {kind}")


def _steps(record: dict) -> list[dict]:
    """Running results per action, rounded with the case rule, as the engine shows them."""
    digits = int(record.get("dp", 2))
    plain = record.get("round") == "none"

    def shown(value: Decimal) -> Decimal:
        return value if plain else _quantize(value, digits)

    first_value, first_unit = _raw({**record, "chain": None})
    steps = [
        {
            "op": _label(record, record["kind"]),
            "value": _number(shown(first_value)),
            "unit": first_unit,
        }
    ]
    chain = record.get("chain")
    if chain:
        second = first_value * (Decimal(1) + Decimal(str(chain["pct"])) / Decimal(100))
        steps.append(
            {
                "op": _label(record, chain["kind"], chain["pct"]),
                "value": _number(shown(second)),
                "unit": first_unit,
            }
        )
    return steps


def _expected(record: dict) -> dict:
    value, unit = _raw(record)
    if record.get("round") != "none":
        value = _quantize(value, int(record.get("dp", 2)))
    return {"value": _number(value), "unit": unit, "steps": _steps(record)}


# Each record is the independent source of truth for one heldout case.
HELDOUT = [
    {
        "tier": "realistic",
        "kind": "convert",
        "text": "Convert 26.2 mi to km. Round to 2 decimals.",
        "value": "26.2",
        "from": "mi",
        "to": "km",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "convert",
        "text": "Convert 72 F to C. Round to 1 decimal.",
        "value": "72",
        "from": "F",
        "to": "C",
        "dp": 1,
    },
    {
        "tier": "realistic",
        "kind": "convert",
        "text": "Convert 1.5 lb to kg. Round to 3 decimals.",
        "value": "1.5",
        "from": "lb",
        "to": "kg",
        "dp": 3,
    },
    {
        "tier": "realistic",
        "kind": "convert",
        "text": "A tank holds 5 gal. How many litres is that? Round to 2 decimals.",
        "value": "5",
        "from": "gal",
        "to": "L",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "convert",
        "text": "Convert 100 mph to km/h. Round to the nearest whole number.",
        "value": "100",
        "from": "mph",
        "to": "km/h",
        "dp": 0,
    },
    {
        "tier": "realistic",
        "kind": "convert",
        "text": "Convert 3 acres to m2. Round to 2 decimals.",
        "value": "3",
        "from": "acre",
        "to": "m2",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "convert",
        "text": "Convert 2048 MiB to GB. Round to 2 decimals.",
        "value": "2048",
        "from": "MiB",
        "to": "GB",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "convert",
        "text": "Convert 90 min to h. Round to 2 decimals.",
        "value": "90",
        "from": "min",
        "to": "h",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "percent_of",
        "text": "What is 12.5% of 480? Round to 2 decimals.",
        "value": "480",
        "pct": "12.5",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "percent_change",
        "text": "A jacket costs 85. It is discounted 20%. What is the sale price? Round to 2 decimals.",
        "value": "85",
        "pct": "-20",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "markup",
        "text": "A watch costs 64. What price is a 20% markup? Round to 2 decimals.",
        "value": "64",
        "pct": "20",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "rate",
        "text": "What percent of 240 is 30? Round to 1 decimal.",
        "value": "30",
        "base": "240",
        "dp": 1,
    },
    {
        "tier": "realistic",
        "kind": "interest_simple",
        "text": "Deposit 800 at 3% simple interest for 4 years. What is the total? Round to 2 decimals.",
        "value": "800",
        "rate": "3",
        "years": "4",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "interest_compound",
        "text": "Invest 500 at 4% compounded annually for 3 years. What is the balance? Round to 2 decimals.",
        "value": "500",
        "rate": "4",
        "years": "3",
        "dp": 2,
    },
    {
        "tier": "realistic",
        "kind": "fx",
        "text": "Convert 320 USD to CAD at the supplied rate. Round to 2 decimals.",
        "value": "320",
        "code": "CAD",
        "rate": "1.37",
        "dp": 2,
    },
    {
        "tier": "adversarial",
        "kind": "convert",
        "text": "Convert -15 C to F. Round to 2 decimals.",
        "value": "-15",
        "from": "C",
        "to": "F",
        "dp": 2,
    },
    {
        "tier": "stress",
        "kind": "convert",
        "text": "Convert 5.5 km to mi, then add 12% for a detour. Round to 2 decimals.",
        "value": "5.5",
        "from": "km",
        "to": "mi",
        "dp": 2,
        "chain": {"kind": "percent_change", "pct": "12"},
    },
    {
        "tier": "realistic",
        "kind": "convert",
        "text": "Convert 3 kg to lb.",
        "value": "3",
        "from": "kg",
        "to": "lb",
        "dp": 2,
        "round": None,
    },
    {
        "tier": "adversarial",
        "kind": "convert",
        "text": "Convert 2500 m to km. Do not round.",
        "value": "2500",
        "from": "m",
        "to": "km",
        "dp": 2,
        "round": "none",
    },
    {
        "tier": "realistic",
        "kind": "margin",
        "text": "A supplier quotes 18.75 per unit. What price gives a 35% margin? Round to 2 decimals.",
        "value": "18.75",
        "pct": "35",
        "dp": 2,
    },
]


def _case_input(record: dict):
    """Plain text when the request states its own rounding, otherwise a JSON line."""
    if record["kind"] == "fx":
        return {
            "expr": record["text"],
            "round": f"{record['dp']}dp",
            "currency": {"code": record["code"], "rate": float(record["rate"])},
        }
    round_rule = record.get("round")
    if round_rule is None:
        return record["text"]
    if round_rule == "none":
        return {"expr": record["text"], "round": "none"}
    token = "int" if "whole" in record["text"] else f"{record['dp']}dp"
    return {"expr": record["text"], "round": token}


def build() -> list[dict]:
    cases = []
    for index, record in enumerate(HELDOUT, start=1):
        cases.append(
            {
                "id": f"heldout-{index:02d}-{record['kind']}",
                "tier": record["tier"],
                "input": _case_input(record),
                "expected": _expected(record),
            }
        )
    return cases


def main() -> int:
    cases = build()
    lines = [json.dumps(case, ensure_ascii=False) for case in cases]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(cases)} heldout cases to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
