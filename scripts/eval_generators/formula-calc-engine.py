#!/usr/bin/env python3
"""Deterministic eval generator for the formula-calc-engine Project 90 skill.

Every case lists its scenario and the normalized source inputs. `expected` is
computed here with Decimal arithmetic written independently of the skill's
renderer (the generator never imports or runs the skill).
"""

from __future__ import annotations

import argparse
import json
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Callable

REPO = Path(__file__).resolve().parents[2]
EVALS_DIR = REPO / "skills" / "formula-calc-engine" / "evals"

D = Decimal


def _q(value: Decimal, digits: int, mode: str = "half_up") -> Decimal:
    if mode == "ceil":
        value = value.to_integral_value(rounding=ROUND_CEILING)
    return value.quantize(D(1).scaleb(-digits), rounding=ROUND_HALF_UP)


def _num(value: Decimal) -> int | float:
    if value == value.to_integral_value():
        return int(value)
    return float(value)


def _dec_inputs(raw: dict[str, Any]) -> dict[str, Decimal]:
    return {key: D(str(value)) for key, value in raw.items()}


DEV_CASES: list[dict[str, Any]] = [
    {
        "id": "dev-gross-margin-northwind",
        "family": "finance",
        "input": (
            "Northwind Traders closed Q3 with revenue of $842,000 and cost of goods sold of "
            "$513,000. Commissions were $47,000 and rent was $12,500.\n"
            "FORMULA_TASK: gross margin percent. Round to 2 decimals."
        ),
        "formula_id": "gross_margin",
        "inputs": {"revenue": 842000, "cogs": 513000},
        "round_digits": 2,
        "fn": lambda i: (i["revenue"] - i["cogs"]) / i["revenue"] * 100,
    },
    {
        "id": "dev-compound-interest-priya",
        "family": "personal-finance",
        "input": (
            "Priya deposited $25,000 in a certificate of deposit paying 4.75% annual interest "
            "compounded quarterly for 6 years. She made no other deposits.\n"
            "FORMULA_TASK: compound interest earned. Round to 2 decimals."
        ),
        "formula_id": "compound_interest_earned",
        "inputs": {
            "principal": 25000,
            "annual_rate": 4.75,
            "years": 6,
            "compounds_per_year": 4,
        },
        "round_digits": 2,
        "fn": lambda i: (
            i["principal"]
            * (1 + i["annual_rate"] / 100 / i["compounds_per_year"])
            ** (i["compounds_per_year"] * i["years"])
            - i["principal"]
        ),
    },
    {
        "id": "dev-loan-payment-riverside",
        "family": "finance",
        "input": (
            "Riverside Bakery borrowed $180,000 at 6.4% APR for a 10-year equipment loan, paid "
            "monthly. The down payment was $20,000.\n"
            "FORMULA_TASK: monthly loan payment. Round to 2 decimals."
        ),
        "formula_id": "loan_payment",
        "inputs": {"principal": 180000, "annual_rate": 6.4, "months": 120},
        "round_digits": 2,
        "fn": lambda i: (
            i["principal"]
            * (i["annual_rate"] / 100 / 12)
            / (1 - (1 + i["annual_rate"] / 100 / 12) ** (-i["months"]))
        ),
    },
    {
        "id": "dev-cagr-evergreen",
        "family": "finance",
        "input": (
            "Evergreen Logistics revenue grew from $2.4 million in 2020 to $4.1 million in 2025.\n"
            "FORMULA_TASK: CAGR percent over the 5-year period. Round to 2 decimals."
        ),
        "formula_id": "cagr_percent",
        "inputs": {"start_value": 2400000, "end_value": 4100000, "years": 5},
        "round_digits": 2,
        "fn": lambda i: (
            ((i["end_value"] / i["start_value"]) ** (D(1) / i["years"]) - 1) * 100
        ),
    },
    {
        "id": "dev-net-margin-halcyon",
        "family": "accounting",
        "input": (
            "Halcyon Studio billed $1,280,000 in fees and recorded $214,000 in net income after "
            "all expenses. Owner draws were $60,000.\n"
            "FORMULA_TASK: net profit margin percent. Round to 2 decimals."
        ),
        "formula_id": "net_margin",
        "inputs": {"net_income": 214000, "revenue": 1280000},
        "round_digits": 2,
        "fn": lambda i: i["net_income"] / i["revenue"] * 100,
    },
    {
        "id": "dev-order-total-supplier",
        "family": "accounting",
        "input": (
            "A supplier invoice has a subtotal of $4,860.00. The customer receives a 7.5% trade "
            "discount. Sales tax is 8.25% on the discounted amount, and shipping is $65.00.\n"
            "FORMULA_TASK: order total. Round to 2 decimals."
        ),
        "formula_id": "order_total",
        "inputs": {
            "subtotal": 4860,
            "tax_rate": 8.25,
            "discount_rate": 7.5,
            "shipping": 65,
        },
        "round_digits": 2,
        "fn": lambda i: (
            i["subtotal"] * (1 - i["discount_rate"] / 100) * (1 + i["tax_rate"] / 100)
            + i["shipping"]
        ),
    },
    {
        "id": "dev-markup-summit",
        "family": "sales",
        "input": (
            "Summit Outfitters buys a tent for $120 and sells it for $180. Shipping to the "
            "customer is $15.\n"
            "FORMULA_TASK: markup percent on cost. Round to 2 decimals."
        ),
        "formula_id": "markup_percent",
        "inputs": {"cost": 120, "price": 180},
        "round_digits": 2,
        "fn": lambda i: (i["price"] - i["cost"]) / i["cost"] * 100,
    },
    {
        "id": "dev-margin-summit",
        "family": "sales",
        "input": (
            "Summit Outfitters buys a tent for $120 and sells it for $180. Shipping to the "
            "customer is $15.\n"
            "FORMULA_TASK: profit margin percent on price. Round to 2 decimals."
        ),
        "formula_id": "margin_percent",
        "inputs": {"cost": 120, "price": 180},
        "round_digits": 2,
        "fn": lambda i: (i["price"] - i["cost"]) / i["price"] * 100,
    },
    {
        "id": "dev-discount-price-jacket",
        "family": "sales",
        "input": (
            "A $249.00 jacket is marked down 30%. Sales tax of 8% is added at checkout.\n"
            "FORMULA_TASK: sale price. Round to 2 decimals."
        ),
        "formula_id": "discount_price",
        "inputs": {"price": 249, "discount_rate": 30},
        "round_digits": 2,
        "fn": lambda i: i["price"] * (1 - i["discount_rate"] / 100),
    },
    {
        "id": "dev-utilization-fulfillment",
        "family": "ops",
        "input": (
            "The fulfillment center scheduled 4,200 labor hours and worked 3,780 hours. Overtime "
            "was 240 hours.\n"
            "FORMULA_TASK: labor utilization percent. Round to 2 decimals."
        ),
        "formula_id": "utilization_percent",
        "inputs": {"used_hours": 3780, "capacity_hours": 4200},
        "round_digits": 2,
        "fn": lambda i: i["used_hours"] / i["capacity_hours"] * 100,
    },
    {
        "id": "dev-sla-support-desk",
        "family": "ops",
        "input": (
            "A support desk resolved 1,836 of 1,950 tickets within SLA. The backlog was 60 "
            "tickets.\n"
            "FORMULA_TASK: SLA compliance percent. Round to 2 decimals."
        ),
        "formula_id": "sla_percent",
        "inputs": {"met": 1836, "total": 1950},
        "round_digits": 2,
        "fn": lambda i: i["met"] / i["total"] * 100,
    },
    {
        "id": "dev-break-even-brightline",
        "family": "ops",
        "input": (
            "Brightline Coffee has fixed monthly costs of $18,500. Each bag sells for $24.00 and "
            "has variable cost of $9.50.\n"
            "FORMULA_TASK: break-even units. Round up to whole units."
        ),
        "formula_id": "break_even_units",
        "inputs": {"fixed_costs": 18500, "price": 24, "variable_cost": 9.5},
        "round_digits": 0,
        "mode": "ceil",
        "fn": lambda i: i["fixed_costs"] / (i["price"] - i["variable_cost"]),
    },
    {
        "id": "dev-prorated-membership",
        "family": "healthcare",
        "input": (
            "A patient's annual membership is $1,440. The plan year runs January 1 to December "
            "31. The patient joins on March 1 and is charged for 306 of 365 days.\n"
            "FORMULA_TASK: prorated amount. Round to 2 decimals."
        ),
        "formula_id": "prorated_amount",
        "inputs": {"amount": 1440, "days_used": 306, "days_in_period": 365},
        "round_digits": 2,
        "fn": lambda i: i["amount"] * i["days_used"] / i["days_in_period"],
    },
    {
        "id": "dev-percent-of-clinic",
        "family": "healthcare",
        "input": (
            "Of 12,400 clinic visits last quarter, 3,100 were telehealth and 9,300 were in "
            "person.\n"
            "FORMULA_TASK: telehealth percent of total visits. Round to 2 decimals."
        ),
        "formula_id": "percent_of",
        "inputs": {"part": 3100, "whole": 12400},
        "round_digits": 2,
        "fn": lambda i: i["part"] / i["whole"] * 100,
    },
    {
        "id": "dev-expression-wholesaler",
        "family": "finance",
        "input": (
            "A regional wholesaler has revenue of $980,000 and cost of goods sold of $612,000.\n"
            "FORMULA_TASK: compute (revenue - cogs) / revenue * 100. Round to 2 decimals."
        ),
        "formula_id": "",
        "expression": "(revenue - cogs) / revenue * 100",
        "inputs": {"revenue": 980000, "cogs": 612000},
        "round_digits": 2,
        "fn": lambda i: (i["revenue"] - i["cogs"]) / i["revenue"] * 100,
    },
    {
        "id": "dev-weighted-average-shifts",
        "family": "ops",
        "input": (
            "Three shifts produced 120 units at a 98% pass rate, 90 units at 94%, and 150 units "
            "at 97%. Scrap cost was $840.\n"
            "FORMULA_TASK: weighted average pass rate percent. Round to 2 decimals."
        ),
        "formula_id": "weighted_average",
        "inputs": {
            "value_1": 98,
            "weight_1": 120,
            "value_2": 94,
            "weight_2": 90,
            "value_3": 97,
            "weight_3": 150,
        },
        "round_digits": 2,
        "fn": lambda i: (
            (
                i["value_1"] * i["weight_1"]
                + i["value_2"] * i["weight_2"]
                + i["value_3"] * i["weight_3"]
            )
            / (i["weight_1"] + i["weight_2"] + i["weight_3"])
        ),
    },
]

HELDOUT_CASES: list[dict[str, Any]] = [
    {
        "id": "heldout-gross-margin-ironclad",
        "family": "construction",
        "input": (
            "Ironclad Builders booked $1,450,000 in revenue on a hospital project and carried "
            "$1,015,000 in cost of goods sold. Equipment rental was $88,000.\n"
            "FORMULA_TASK: gross margin percent. Round to 2 decimals."
        ),
        "formula_id": "gross_margin",
        "inputs": {"revenue": 1450000, "cogs": 1015000},
        "round_digits": 2,
        "fn": lambda i: (i["revenue"] - i["cogs"]) / i["revenue"] * 100,
    },
    {
        "id": "heldout-net-profit-mesa",
        "family": "ops",
        "input": (
            "Mesa Courier Service collected $268,400 in revenue and paid $211,750 in total "
            "expenses, including fuel and driver wages.\n"
            "FORMULA_TASK: net profit. Round to 2 decimals."
        ),
        "formula_id": "net_profit",
        "inputs": {"revenue": 268400, "expenses": 211750},
        "round_digits": 2,
        "fn": lambda i: i["revenue"] - i["expenses"],
    },
    {
        "id": "heldout-net-margin-lumen",
        "family": "sales",
        "input": (
            "Lumen Supply billed $720,000 in sales and posted $86,400 in net income after all "
            "expenses. Returns were $18,000.\n"
            "FORMULA_TASK: net profit margin percent. Round to 2 decimals."
        ),
        "formula_id": "net_margin",
        "inputs": {"net_income": 86400, "revenue": 720000},
        "round_digits": 2,
        "fn": lambda i: i["net_income"] / i["revenue"] * 100,
    },
    {
        "id": "heldout-markup-orchard",
        "family": "sales",
        "input": (
            "Orchard Hardware buys a generator for $52.00 and sells it for $78.00. Freight is "
            "$6.00.\n"
            "FORMULA_TASK: markup percent. Round to 2 decimals."
        ),
        "formula_id": "markup_percent",
        "inputs": {"cost": 52, "price": 78},
        "round_digits": 2,
        "fn": lambda i: (i["price"] - i["cost"]) / i["cost"] * 100,
    },
    {
        "id": "heldout-margin-orchard",
        "family": "sales",
        "input": (
            "Orchard Hardware buys a generator for $52.00 and sells it for $78.00. Freight is "
            "$6.00.\n"
            "FORMULA_TASK: profit margin percent. Round to 2 decimals."
        ),
        "formula_id": "margin_percent",
        "inputs": {"cost": 52, "price": 78},
        "round_digits": 2,
        "fn": lambda i: (i["price"] - i["cost"]) / i["price"] * 100,
    },
    {
        "id": "heldout-compound-balance-marcus",
        "family": "personal-finance",
        "input": (
            "Marcus placed $8,200 in a savings account earning 3.9% annual interest compounded "
            "monthly for 5 years.\n"
            "FORMULA_TASK: compound balance. Round to 2 decimals."
        ),
        "formula_id": "compound_balance",
        "inputs": {
            "principal": 8200,
            "annual_rate": 3.9,
            "years": 5,
            "compounds_per_year": 12,
        },
        "round_digits": 2,
        "fn": lambda i: (
            i["principal"]
            * (1 + i["annual_rate"] / 100 / i["compounds_per_year"])
            ** (i["compounds_per_year"] * i["years"])
        ),
    },
    {
        "id": "heldout-compound-interest-treasury",
        "family": "finance",
        "input": (
            "A treasury account holds $40,000 at 5.25% annual interest compounded quarterly for "
            "8 years.\n"
            "FORMULA_TASK: compound interest earned. Round to 2 decimals."
        ),
        "formula_id": "compound_interest_earned",
        "inputs": {
            "principal": 40000,
            "annual_rate": 5.25,
            "years": 8,
            "compounds_per_year": 4,
        },
        "round_digits": 2,
        "fn": lambda i: (
            i["principal"]
            * (1 + i["annual_rate"] / 100 / i["compounds_per_year"])
            ** (i["compounds_per_year"] * i["years"])
            - i["principal"]
        ),
    },
    {
        "id": "heldout-simple-interest-loan",
        "family": "personal-finance",
        "input": (
            "A $12,500 personal loan charges 6.5% simple annual interest for 3 years. The "
            "origination fee was $150.\n"
            "FORMULA_TASK: simple interest. Round to 2 decimals."
        ),
        "formula_id": "simple_interest",
        "inputs": {"principal": 12500, "annual_rate": 6.5, "years": 3},
        "round_digits": 2,
        "fn": lambda i: i["principal"] * (i["annual_rate"] / 100) * i["years"],
    },
    {
        "id": "heldout-loan-payment-granite",
        "family": "construction",
        "input": (
            "Granite Peak Excavation financed a $95,000 skid steer at 7.2% APR over 5 years, "
            "paid monthly. A $10,000 trade-in reduced the sticker price.\n"
            "FORMULA_TASK: monthly loan payment. Round to 2 decimals."
        ),
        "formula_id": "loan_payment",
        "inputs": {"principal": 95000, "annual_rate": 7.2, "months": 60},
        "round_digits": 2,
        "fn": lambda i: (
            i["principal"]
            * (i["annual_rate"] / 100 / 12)
            / (1 - (1 + i["annual_rate"] / 100 / 12) ** (-i["months"]))
        ),
    },
    {
        "id": "heldout-roi-warehouse",
        "family": "ops",
        "input": (
            "A warehouse automation project cost $42,000 and produced $58,000 in savings. "
            "Maintenance was $3,000 per year.\n"
            "FORMULA_TASK: ROI percent. Round to 2 decimals."
        ),
        "formula_id": "roi_percent",
        "inputs": {"gain": 58000, "cost": 42000},
        "round_digits": 2,
        "fn": lambda i: (i["gain"] - i["cost"]) / i["cost"] * 100,
    },
    {
        "id": "heldout-cagr-subscription",
        "family": "finance",
        "input": (
            "Subscription revenue rose from $750,000 to $1,120,000 over 4 years. Headcount "
            "doubled in the same period.\n"
            "FORMULA_TASK: CAGR percent. Round to 2 decimals."
        ),
        "formula_id": "cagr_percent",
        "inputs": {"start_value": 750000, "end_value": 1120000, "years": 4},
        "round_digits": 2,
        "fn": lambda i: (
            ((i["end_value"] / i["start_value"]) ** (D(1) / i["years"]) - 1) * 100
        ),
    },
    {
        "id": "heldout-break-even-clinic",
        "family": "healthcare",
        "input": (
            "A rural clinic has fixed monthly costs of $42,000. Each visit bills $85 and has "
            "variable cost of $28.\n"
            "FORMULA_TASK: break-even units. Round up to whole units."
        ),
        "formula_id": "break_even_units",
        "inputs": {"fixed_costs": 42000, "price": 85, "variable_cost": 28},
        "round_digits": 0,
        "mode": "ceil",
        "fn": lambda i: i["fixed_costs"] / (i["price"] - i["variable_cost"]),
    },
    {
        "id": "heldout-growth-march",
        "family": "sales",
        "input": (
            "March sales were $184,600, up from $172,300 in February. Returns were $4,100.\n"
            "FORMULA_TASK: MoM growth percent. Round to 2 decimals."
        ),
        "formula_id": "growth_percent",
        "inputs": {"current": 184600, "previous": 172300},
        "round_digits": 2,
        "fn": lambda i: (i["current"] - i["previous"]) / i["previous"] * 100,
    },
    {
        "id": "heldout-order-total-catalog",
        "family": "sales",
        "input": (
            "An order subtotal is $2,340.50. The customer gets a 12% discount, pays 7.25% sales "
            "tax on the discounted amount, and $45.00 for shipping.\n"
            "FORMULA_TASK: order total. Round to 2 decimals."
        ),
        "formula_id": "order_total",
        "inputs": {
            "subtotal": 2340.5,
            "tax_rate": 7.25,
            "discount_rate": 12,
            "shipping": 45,
        },
        "round_digits": 2,
        "fn": lambda i: (
            i["subtotal"] * (1 - i["discount_rate"] / 100) * (1 + i["tax_rate"] / 100)
            + i["shipping"]
        ),
    },
    {
        "id": "heldout-discount-price-desk",
        "family": "sales",
        "input": (
            "A $129.99 desk lamp is 15% off. Assembly is $20.\n"
            "FORMULA_TASK: sale price. Round to 2 decimals."
        ),
        "formula_id": "discount_price",
        "inputs": {"price": 129.99, "discount_rate": 15},
        "round_digits": 2,
        "fn": lambda i: i["price"] * (1 - i["discount_rate"] / 100),
    },
    {
        "id": "heldout-line-total-framing",
        "family": "construction",
        "input": (
            "A framing crew installed 1,250 linear feet of trim at $3.85 per foot. Waste allowance "
            "was 5%.\n"
            "FORMULA_TASK: line total. Round to 2 decimals."
        ),
        "formula_id": "line_total",
        "inputs": {"quantity": 1250, "unit_price": 3.85},
        "round_digits": 2,
        "fn": lambda i: i["quantity"] * i["unit_price"],
    },
    {
        "id": "heldout-utilization-hospital",
        "family": "healthcare",
        "input": (
            "A hospital ran 3,640 staffed bed hours against 4,000 available bed hours. "
            "Admissions were 212.\n"
            "FORMULA_TASK: utilization percent. Round to 2 decimals."
        ),
        "formula_id": "utilization_percent",
        "inputs": {"used_hours": 3640, "capacity_hours": 4000},
        "round_digits": 2,
        "fn": lambda i: i["used_hours"] / i["capacity_hours"] * 100,
    },
    {
        "id": "heldout-sla-field-service",
        "family": "ops",
        "input": (
            "A field service team completed 4,782 of 4,900 work orders within SLA. Average "
            "response was 3.2 hours.\n"
            "FORMULA_TASK: SLA compliance percent. Round to 2 decimals."
        ),
        "formula_id": "sla_percent",
        "inputs": {"met": 4782, "total": 4900},
        "round_digits": 2,
        "fn": lambda i: i["met"] / i["total"] * 100,
    },
    {
        "id": "heldout-prorated-subscription",
        "family": "accounting",
        "input": (
            "A $3,600 annual software subscription starts April 18 and covers 74 of 365 days in "
            "the current fiscal year.\n"
            "FORMULA_TASK: prorated amount. Round to 2 decimals."
        ),
        "formula_id": "prorated_amount",
        "inputs": {"amount": 3600, "days_used": 74, "days_in_period": 365},
        "round_digits": 2,
        "fn": lambda i: i["amount"] * i["days_used"] / i["days_in_period"],
    },
    {
        "id": "heldout-weighted-average-lines",
        "family": "ops",
        "input": (
            "Three production lines ran at 96% for 300 units, 88% for 150 units, and 92% for 550 "
            "units. Downtime cost was $2,100.\n"
            "FORMULA_TASK: weighted average pass rate percent. Round to 2 decimals."
        ),
        "formula_id": "weighted_average",
        "inputs": {
            "value_1": 96,
            "weight_1": 300,
            "value_2": 88,
            "weight_2": 150,
            "value_3": 92,
            "weight_3": 550,
        },
        "round_digits": 2,
        "fn": lambda i: (
            (
                i["value_1"] * i["weight_1"]
                + i["value_2"] * i["weight_2"]
                + i["value_3"] * i["weight_3"]
            )
            / (i["weight_1"] + i["weight_2"] + i["weight_3"])
        ),
    },
    {
        "id": "heldout-percent-of-lab",
        "family": "healthcare",
        "input": (
            "Of 4,500 lab orders this month, 1,260 were marked urgent.\n"
            "FORMULA_TASK: urgent percent of total orders. Round to 2 decimals."
        ),
        "formula_id": "percent_of",
        "inputs": {"part": 1260, "whole": 4500},
        "round_digits": 2,
        "fn": lambda i: i["part"] / i["whole"] * 100,
    },
    {
        "id": "heldout-tax-amount-equipment",
        "family": "accounting",
        "input": (
            "A $8,750 equipment purchase is subject to 6.5% state sales tax. Delivery is included "
            "in the price.\n"
            "FORMULA_TASK: tax amount. Round to 2 decimals."
        ),
        "formula_id": "tax_amount",
        "inputs": {"amount": 8750, "tax_rate": 6.5},
        "round_digits": 2,
        "fn": lambda i: i["amount"] * i["tax_rate"] / 100,
    },
    {
        "id": "heldout-expression-agency",
        "family": "finance",
        "input": (
            "An agency has revenue of $512,000 and expenses of $389,000. Payroll was $301,000 of "
            "the expenses.\n"
            "FORMULA_TASK: compute (revenue - expenses) / revenue * 100. Round to 2 decimals."
        ),
        "formula_id": "",
        "expression": "(revenue - expenses) / revenue * 100",
        "inputs": {"revenue": 512000, "expenses": 389000},
        "round_digits": 2,
        "fn": lambda i: (i["revenue"] - i["expenses"]) / i["revenue"] * 100,
    },
]


def _expected(case: dict[str, Any]) -> tuple[dict[str, Any], str]:
    inputs = _dec_inputs(case["inputs"])
    result = _q(
        case["fn"](inputs), int(case["round_digits"]), str(case.get("mode", "half_up"))
    )
    result_num = _num(result)
    expression = str(case.get("expression", ""))
    rendered: dict[str, Any] = {
        "formula": expression if expression else case["formula_id"],
        "inputs": case["inputs"],
        "round_digits": case["round_digits"],
        "result": result_num,
    }
    if expression:
        expected = {
            "formula": expression,
            "inputs": case["inputs"],
            "round_digits": case["round_digits"],
            "result": result_num,
        }
    else:
        expected = {
            "formula_id": case["formula_id"],
            "inputs": case["inputs"],
            "round_digits": case["round_digits"],
            "result": result_num,
        }
    return expected, json.dumps(rendered, ensure_ascii=False)


def _build(split: str) -> list[dict[str, Any]]:
    source = DEV_CASES if split == "dev" else HELDOUT_CASES
    cases = []
    for case in source:
        expected, reference = _expected(case)
        cases.append(
            {
                "id": case["id"],
                "input": case["input"],
                "expected": expected,
                "reference_output": reference,
            }
        )
    return cases


def _write(split: str, cases: list[dict[str, Any]]) -> Path:
    path = EVALS_DIR / f"{split}.jsonl"
    path.write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in cases) + "\n",
        encoding="utf-8",
    )
    return path


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Generate deterministic formula-calc-engine eval splits."
    )
    ap.add_argument(
        "--write", action="store_true", help="Write dev.jsonl and heldout.jsonl."
    )
    args = ap.parse_args()
    splits = [("dev", _build("dev"))]
    if HELDOUT_CASES:
        splits.append(("heldout", _build("heldout")))
    for split, cases in splits:
        print(f"{split}: {len(cases)} cases")
        if args.write:
            print(f"wrote {_write(split, cases)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
