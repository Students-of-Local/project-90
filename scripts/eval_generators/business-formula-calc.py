#!/usr/bin/env python3
"""Deterministic heldout-case generator for the business-formula-calc skill.

Each record carries its own inputs, canonical expression, unit, rounding, and a small
plain-Python function that recomputes the expected value independently of the skill
(no import of the skill's renderer or checker). Run it to write
skills/business-formula-calc/evals/heldout.jsonl.

    python3 scripts/eval_generators/business-formula-calc.py
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = ROOT / "skills" / "business-formula-calc" / "evals" / "heldout.jsonl"


def rounded(raw: float, spec: str) -> float:
    if spec == "none":
        return float(raw)
    places = int(spec.replace("dp", ""))
    return float(
        Decimal(str(float(raw))).quantize(
            Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP
        )
    )


def _days_between(end: str, start: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


SPECS: list[dict[str, Any]] = [
    {
        "id": "h-percent-commission",
        "family": "percent_of",
        "task": "A sales rep earns a 3.2% commission on $84,500 of sales. What is the commission?",
        "inputs": {"sales": 84500, "pct": 3.2},
        "expression": "sales * pct / 100",
        "raw": lambda i: i["sales"] * i["pct"] / 100,
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "Commission is paid on total sales.",
    },
    {
        "id": "h-markup-price",
        "family": "markup",
        "task": "A part costs $72.40 and is marked up 35%. What is the selling price?",
        "inputs": {"cost": 72.4, "markup_pct": 35},
        "expression": "cost * (1 + markup_pct / 100)",
        "raw": lambda i: i["cost"] * (1 + i["markup_pct"] / 100),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "Markup is applied to cost.",
    },
    {
        "id": "h-discount-price",
        "family": "discount",
        "task": "A $189.99 item is discounted 15%. What is the sale price?",
        "inputs": {"price": 189.99, "discount_pct": 15},
        "expression": "price * (1 - discount_pct / 100)",
        "raw": lambda i: i["price"] * (1 - i["discount_pct"] / 100),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "The discount applies to the listed price.",
    },
    {
        "id": "h-tax-total",
        "family": "tax",
        "task": "An invoice totals $1,360 before tax and sales tax is 7.25%. What is the total with tax?",
        "inputs": {"amount": 1360, "tax_pct": 7.25},
        "expression": "amount * (1 + tax_pct / 100)",
        "raw": lambda i: i["amount"] * (1 + i["tax_pct"] / 100),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "Tax applies to the full amount.",
    },
    {
        "id": "h-simple-interest",
        "family": "simple_interest",
        "task": "A $24,000 loan carries 4.5% simple interest for 3 years. What is the interest?",
        "inputs": {"principal": 24000, "rate_pct": 4.5, "years": 3},
        "expression": "principal * rate_pct / 100 * years",
        "raw": lambda i: i["principal"] * i["rate_pct"] / 100 * i["years"],
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "Interest is simple and not compounded.",
    },
    {
        "id": "h-compound-quarterly",
        "family": "compound_interest",
        "task": "$8,200 is deposited at 5% compounded quarterly for 3 years. What is the balance?",
        "inputs": {"principal": 8200, "rate_pct": 5, "periods": 4, "years": 3},
        "expression": "principal * (1 + rate_pct / 100 / periods) ** (periods * years)",
        "raw": lambda i: (
            i["principal"]
            * (1 + i["rate_pct"] / 100 / i["periods"]) ** (i["periods"] * i["years"])
        ),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "Interest compounds once per period with no deposits or withdrawals.",
    },
    {
        "id": "h-depreciation-book",
        "family": "depreciation",
        "task": "Equipment costing $62,000 with $8,000 salvage depreciates straight-line over 7 years. What is book value after 3 years?",
        "inputs": {"cost": 62000, "salvage": 8000, "life_years": 7, "years": 3},
        "expression": "cost - (cost - salvage) * years / life_years",
        "raw": lambda i: (
            i["cost"] - (i["cost"] - i["salvage"]) * i["years"] / i["life_years"]
        ),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "Straight-line depreciation with no partial-year convention.",
    },
    {
        "id": "h-unit-price",
        "family": "unit_price",
        "task": "A purchase of $48,750 covers 1,150 units. What is the unit price?",
        "inputs": {"total": 48750, "units": 1150},
        "expression": "total / units",
        "raw": lambda i: i["total"] / i["units"],
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "The total includes all units.",
    },
    {
        "id": "h-rebate-below-threshold",
        "family": "rebate_tier",
        "task": "Supplier spend is $180,000. The rebate is 2.5% only when spend reaches $250,000. What rebate is earned?",
        "inputs": {"spend": 180000, "threshold": 250000, "rebate_pct": 2.5},
        "expression": "IF(spend >= threshold, spend * rebate_pct / 100, 0)",
        "raw": lambda i: (
            i["spend"] * i["rebate_pct"] / 100 if i["spend"] >= i["threshold"] else 0
        ),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "No rebate is earned below the threshold.",
    },
    {
        "id": "h-sla-credit",
        "family": "sla_penalty",
        "task": "The monthly fee is $14,200 and the SLA credits 2% of the fee per day late, for 9 days late. What is the credit?",
        "inputs": {"monthly_fee": 14200, "penalty_pct": 2, "days_late": 9},
        "expression": "monthly_fee * penalty_pct / 100 * days_late",
        "raw": lambda i: i["monthly_fee"] * i["penalty_pct"] / 100 * i["days_late"],
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "The credit is not capped.",
    },
    {
        "id": "h-payroll-net",
        "family": "payroll",
        "task": "An employee works 92 hours at $31.25 per hour. Withholding is 22% and the 401(k) deduction is $210. What is net pay?",
        "inputs": {"hours": 92, "rate": 31.25, "tax_pct": 22, "deduction": 210},
        "expression": "hours * rate * (1 - tax_pct / 100) - deduction",
        "raw": lambda i: (
            i["hours"] * i["rate"] * (1 - i["tax_pct"] / 100) - i["deduction"]
        ),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "Withholding applies to gross pay before the fixed deduction.",
    },
    {
        "id": "h-break-even",
        "family": "break_even",
        "task": "Fixed costs are $84,000, the price is $45, and variable cost is $27 per unit. What is the break-even quantity?",
        "inputs": {"fixed_costs": 84000, "price": 45, "variable_cost": 27},
        "expression": "fixed_costs / (price - variable_cost)",
        "raw": lambda i: i["fixed_costs"] / (i["price"] - i["variable_cost"]),
        "unit": "units",
        "round": "2dp",
        "assumption": "Fixed costs and unit margins stay constant.",
    },
    {
        "id": "h-roi-rounded",
        "family": "roi",
        "task": "A project cost $37,500 and returned $46,800 in total benefits. What is the ROI percent rounded to a whole percent?",
        "inputs": {"cost": 37500, "gain": 46800},
        "expression": "(gain - cost) / cost * 100",
        "raw": lambda i: (i["gain"] - i["cost"]) / i["cost"] * 100,
        "unit": "%",
        "round": "0dp",
        "assumption": "ROI is net gain divided by total cost.",
    },
    {
        "id": "h-cagr",
        "family": "cagr",
        "task": "Revenue grew from $120,000 to $185,000 over 4 years. What is the CAGR percent?",
        "inputs": {"start": 120000, "end": 185000, "years": 4},
        "expression": "((end / start) ** (1 / years) - 1) * 100",
        "raw": lambda i: ((i["end"] / i["start"]) ** (1 / i["years"]) - 1) * 100,
        "unit": "%",
        "round": "2dp",
        "assumption": "Growth is compounded annually.",
    },
    {
        "id": "h-amortized-payment",
        "family": "amortized_payment",
        "task": "A $250,000 loan at 6.5% annual interest is repaid monthly over 15 years. What is the monthly payment?",
        "inputs": {"principal": 250000, "rate_pct": 6.5, "years": 15},
        "expression": "principal * (rate_pct / 100 / 12) * (1 + rate_pct / 100 / 12) ** (years * 12) / ((1 + rate_pct / 100 / 12) ** (years * 12) - 1)",
        "raw": lambda i: (
            i["principal"]
            * (i["rate_pct"] / 100 / 12)
            * (1 + i["rate_pct"] / 100 / 12) ** (i["years"] * 12)
            / ((1 + i["rate_pct"] / 100 / 12) ** (i["years"] * 12) - 1)
        ),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "Equal monthly payments with interest charged monthly.",
    },
    {
        "id": "h-variance",
        "family": "variance",
        "task": "Actual spend was $91,200 against an $88,000 budget. What is the variance percent?",
        "inputs": {"actual": 91200, "budget": 88000},
        "expression": "(actual - budget) / budget * 100",
        "raw": lambda i: (i["actual"] - i["budget"]) / i["budget"] * 100,
        "unit": "%",
        "round": "2dp",
        "assumption": "A positive variance means actual exceeded budget.",
    },
    {
        "id": "h-proration-days-no-round",
        "family": "proration",
        "task": "Prorate the annual fee of $9,600 for 75 days, with no rounding.",
        "inputs": {"annual": 9600, "days": 75},
        "expression": "annual * days / 365",
        "raw": lambda i: i["annual"] * i["days"] / 365,
        "unit": "USD",
        "currency": "USD",
        "round": "none",
        "assumption": "A 365-day year and no rounding.",
    },
    {
        "id": "h-proration-dates",
        "family": "proration_dates",
        "task": "Prorate the annual fee of $54,000 for the period 2026-07-01 to 2026-09-15.",
        "inputs": {"annual": 54000, "start": "2026-07-01", "end": "2026-09-15"},
        "expression": "annual * DAYS(end, start) / 365",
        "raw": lambda i: i["annual"] * _days_between(i["end"], i["start"]) / 365,
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "A 365-day year and elapsed days from start to end.",
    },
    {
        "id": "h-user-formula",
        "family": "user_formula",
        "task": "Use the carrier's formula for the total freight charge.",
        "inputs": {
            "base_fee": 250,
            "miles": 480,
            "rate_per_mile": 1.85,
            "fuel_pct": 12,
        },
        "expression": "(base_fee + miles * rate_per_mile) * (1 + fuel_pct / 100)",
        "formula": "(base_fee + miles * rate_per_mile) * (1 + fuel_pct / 100)",
        "raw": lambda i: (
            (i["base_fee"] + i["miles"] * i["rate_per_mile"])
            * (1 + i["fuel_pct"] / 100)
        ),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "The fuel surcharge applies to the line-haul charge.",
    },
    {
        "id": "h-price-from-margin",
        "family": "price_from_margin",
        "task": "A product costs $84 and the required gross margin is 30%. What selling price is needed?",
        "inputs": {"cost": 84, "margin_pct": 30},
        "expression": "cost / (1 - margin_pct / 100)",
        "raw": lambda i: i["cost"] / (1 - i["margin_pct"] / 100),
        "unit": "USD",
        "currency": "USD",
        "round": "2dp",
        "assumption": "Margin is a share of the selling price.",
    },
]


def generate_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for spec in SPECS:
        raw = spec["raw"](spec["inputs"])
        value = rounded(raw, spec["round"])
        request: dict[str, Any] = {
            "task": spec["task"],
            "inputs": dict(spec["inputs"]),
            "round": spec["round"],
        }
        if spec.get("currency"):
            request["currency"] = spec["currency"]
        if spec.get("unit") and not spec.get("currency"):
            request["unit"] = spec["unit"]
        if spec.get("formula"):
            request["formula"] = spec["formula"]
        cases.append(
            {
                "id": spec["id"],
                "input": json.dumps(request, ensure_ascii=False),
                "expected": {
                    "expression": spec["expression"],
                    "value": value,
                    "unit": spec["unit"],
                    "steps": [
                        {"label": spec["expression"], "value": round(float(raw), 10)}
                    ],
                    "assumptions": [spec["assumption"]],
                },
            }
        )
    return cases


def main() -> int:
    cases = generate_cases()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(cases)} cases to {OUT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
