#!/usr/bin/env python3
"""Deterministic case generator for the spreadsheet-formula-build P90 skill.

Each case starts as clean source records (names, money, counts). The generator formats
those records into the messy pipe-delimited DATA block the student sees, and computes the
whole expected workbook (headers, A1 references, canonical Excel formulas, values, number
formats) straight from the records. It never imports or runs the skill, its renderer, or
its checker.

Usage:
  python3 scripts/eval_generators/spreadsheet-formula-build.py --dev   # write evals/dev.jsonl
  python3 scripts/eval_generators/spreadsheet-formula-build.py         # write evals/heldout.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "spreadsheet-formula-build"
DEV_OUT = SKILL / "evals" / "dev.jsonl"
HELDOUT_OUT = SKILL / "evals" / "heldout.jsonl"

MONEY_FORMAT = "#,##0.00"
PERCENT_FORMAT = "0.00%"
MONEY_WORDS = (
    "budget",
    "actual",
    "cost",
    "revenue",
    "sales",
    "price",
    "spend",
    "amount",
    "profit",
    "expense",
    "payroll",
    "salary",
    "fee",
    "cash",
    "booking",
    "income",
    "turnover",
    "maintenance",
    "fuel",
    "wage",
    "invoice",
    "payment",
)
PERCENT_WORDS = ("%", "percent", "pct", "rate", "margin", "share")


# --------------------------------------------------------------------------- formatting


def column_letters(index: int) -> str:
    letters = ""
    n = index
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def letters(zero_based: int) -> str:
    return column_letters(zero_based + 1)


def ref(zero_based_col: int, row: int) -> str:
    return f"{column_letters(zero_based_col + 1)}{row}"


def money_text(value: Decimal, style: int) -> str:
    negative = value < 0
    body = f"{abs(value):,.2f}"
    if style % 3 == 0:
        body = "$" + body
    elif style % 3 == 1:
        body = "USD " + body
    if negative:
        return f"({body})" if style % 2 == 0 else "-" + body
    return body


def cell_text(value: object, kind: str, style: int) -> str:
    if kind == "money":
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
        return money_text(amount, style)
    if kind == "int":
        return str(int(value))
    return str(value)


def data_block(case: dict) -> list[str]:
    rows = case["rows"]
    kinds = [kind for _name, kind in case["columns"]]
    lines = []
    for row_index, row in enumerate(rows):
        cells = []
        for col_index, value in enumerate(row):
            text = cell_text(value, kinds[col_index], row_index + col_index)
            if col_index == 0 and row_index % 2 == 1:
                text = "  " + text + " "
            cells.append(text)
        lines.append(" | ".join(cells))
    return lines


def case_input(case: dict) -> str:
    header = ", ".join(name for name, _kind in case["columns"])
    parts = [f"SHEET: {case['sheet']}", f"COLUMNS: {header}", "DATA:"]
    parts.extend(data_block(case))
    parts.append("ASK: " + case["ask"])
    return "\n".join(parts)


# --------------------------------------------------------------------------- expected math


def fill_down(expression: str, offset: int) -> str:
    """Same rule Excel applies when a formula fills down: relative rows shift, $ rows do not."""
    if offset == 0:
        return expression
    pattern = re.compile(r"(\$?)([A-Z]{1,3})(\$?)(\d+)")

    def shift(match):
        col_anchor, col, row_anchor, row = match.groups()
        new_row = row if row_anchor else str(int(row) + offset)
        return f"{col_anchor}{col}{row_anchor}{new_row}"

    parts = expression.split('"')
    for index in range(0, len(parts), 2):
        parts[index] = pattern.sub(shift, parts[index])
    return '"'.join(parts)


def as_decimal(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def json_number(value: Decimal) -> float:
    rounded = value.quantize(Decimal("1.0000000000"), rounding=ROUND_HALF_UP)
    return float(rounded)


def default_format(header: str, recipe: str | None) -> str | None:
    if recipe in ("VARIANCE_PCT", "YOY", "MARGIN", "PCT_OF_TOTAL"):
        return PERCENT_FORMAT
    if recipe == "VARIANCE":
        return MONEY_FORMAT
    flat = header.casefold()
    if "%" in header or any(word in flat for word in PERCENT_WORDS):
        return PERCENT_FORMAT
    if any(word in flat for word in MONEY_WORDS):
        return MONEY_FORMAT
    return None


def column_index(columns: list[str], name: str) -> int:
    for index, column in enumerate(columns):
        if column == name:
            return index
    raise KeyError(name)


def expected_workbook(case: dict) -> dict:
    data_columns = [name for name, _kind in case["columns"]]
    computed = case.get("computed", [])
    summaries = case.get("summaries", [])
    columns = data_columns + [spec["header"] for spec in computed]
    width = len(columns)
    data_rows = len(case["rows"])
    last_data_row = data_rows + 1

    cells: dict[str, dict] = {}
    values: list[list[object]] = []
    for row_index, row in enumerate(case["rows"]):
        values.append(list(row))
    for row_index, row in enumerate(values):
        row_number = row_index + 2
        while len(row) < width:
            row.append(None)
        for col_index in range(len(data_columns)):
            cells[ref(col_index, row_number)] = {"value": _json_cell(row[col_index])}

    def column_numeric(index: int) -> list[Decimal]:
        return [as_decimal(values[row_index][index]) for row_index in range(data_rows)]

    for spec in computed:
        header = spec["header"]
        target = column_index(columns, header)
        recipe = spec["recipe"]
        sources = spec.get("sources", [])
        source_indices = [column_index(columns, name) for name in sources]
        for row_index in range(data_rows):
            row_number = row_index + 2
            if recipe in ("VARIANCE", "VARIANCE_PCT", "YOY"):
                base = source_indices[0]
                compare = source_indices[1]
                a = as_decimal(values[row_index][base])
                b = as_decimal(values[row_index][compare])
                formula = f"={letters(compare)}{row_number}-{letters(base)}{row_number}"
                value = b - a
                if recipe != "VARIANCE":
                    formula = (
                        f"=({letters(compare)}{row_number}-{letters(base)}"
                        f"{row_number})/{letters(base)}{row_number}"
                    )
                    value = (b - a) / a
                values[row_index][target] = value
            elif recipe == "MARGIN":
                revenue = source_indices[0]
                cost = source_indices[1]
                a = as_decimal(values[row_index][revenue])
                b = as_decimal(values[row_index][cost])
                formula = (
                    f"=({letters(revenue)}{row_number}-{letters(cost)}"
                    f"{row_number})/{letters(revenue)}{row_number}"
                )
                value = (a - b) / a
                values[row_index][target] = value
            elif recipe == "PCT_OF_TOTAL":
                source = source_indices[0]
                total = sum(column_numeric(source), Decimal(0))
                a = as_decimal(values[row_index][source])
                formula = (
                    f"={letters(source)}{row_number}"
                    f"/SUM(${letters(source)}$2:${letters(source)}${last_data_row})"
                )
                value = a / total
                values[row_index][target] = value
            elif recipe == "IF":
                source = column_index(columns, spec["column"])
                tested = as_decimal(values[row_index][source])
                threshold = as_decimal(spec["value"])
                op = spec["op"]
                hit = _compare(op, tested, threshold)
                value = spec["then"] if hit else spec["else"]
                formula = (
                    f"=IF({letters(source)}{row_number}{op}{spec['value']},"
                    f'"{spec["then"]}","{spec["else"]}")'
                )
                values[row_index][target] = value
            elif recipe == "EXACT":
                formula = fill_down(spec["expression"], row_index)
                values[row_index][target] = as_decimal(spec["values"][row_index])
            else:
                raise ValueError(f"unsupported per-row recipe {recipe}")
            cells[ref(target, row_number)] = {
                "formula": formula,
                "value": _json_cell(values[row_index][target]),
            }

    summary_start = last_data_row + 1
    for offset, spec in enumerate(summaries):
        row_number = summary_start + offset
        label = spec["label"]
        recipe = spec["recipe"]
        cells[ref(0, row_number)] = {"value": label}
        if recipe in ("SUM", "AVERAGE", "MIN", "MAX", "COUNT"):
            for name in spec["columns"]:
                index = column_index(columns, name)
                numbers = column_numeric(index)
                formula = (
                    f"={recipe}({letters(index)}2:{letters(index)}{last_data_row})"
                )
                if recipe == "SUM":
                    value: object = sum(numbers, Decimal(0))
                elif recipe == "AVERAGE":
                    value = sum(numbers, Decimal(0)) / Decimal(len(numbers))
                elif recipe == "MIN":
                    value = min(numbers)
                elif recipe == "MAX":
                    value = max(numbers)
                else:
                    value = Decimal(len(numbers))
                cells[ref(index, row_number)] = {
                    "formula": formula,
                    "value": _json_cell(value),
                }
        elif recipe == "SUMIF":
            crit_index = column_index(columns, spec["criteria_column"])
            sum_index = column_index(columns, spec["sum_column"])
            criteria = spec["criteria"]
            total = Decimal(0)
            for row_index in range(data_rows):
                if str(values[row_index][crit_index]) == criteria:
                    total += as_decimal(values[row_index][sum_index])
            formula = (
                f"=SUMIF(${letters(crit_index)}$2:${letters(crit_index)}"
                f'${last_data_row},"{criteria}",${letters(sum_index)}$2:'
                f"${letters(sum_index)}${last_data_row})"
            )
            cells[ref(sum_index, row_number)] = {
                "formula": formula,
                "value": json_number(total),
            }
        elif recipe == "COUNTIF":
            crit_index = column_index(columns, spec["criteria_column"])
            target = column_index(columns, spec["column"])
            criteria = spec["criteria"]
            count = sum(
                1
                for row_index in range(data_rows)
                if str(values[row_index][crit_index]) == criteria
            )
            formula = (
                f"=COUNTIF(${letters(crit_index)}$2:${letters(crit_index)}"
                f'${last_data_row},"{criteria}")'
            )
            cells[ref(target, row_number)] = {"formula": formula, "value": count}
        elif recipe == "WEIGHTED_AVERAGE":
            value_index = column_index(columns, spec["columns"][0])
            weight_index = column_index(columns, spec["columns"][1])
            weighted = Decimal(0)
            weight_total = Decimal(0)
            for row_index in range(data_rows):
                amount = as_decimal(values[row_index][value_index])
                weight = as_decimal(values[row_index][weight_index])
                weighted += amount * weight
                weight_total += weight
            formula = (
                f"=SUMPRODUCT({letters(value_index)}2:{letters(value_index)}"
                f"{last_data_row},{letters(weight_index)}2:{letters(weight_index)}"
                f"{last_data_row})/SUM({letters(weight_index)}2:"
                f"{letters(weight_index)}{last_data_row})"
            )
            cells[ref(value_index, row_number)] = {
                "formula": formula,
                "value": json_number(weighted / weight_total),
            }
        elif recipe == "EXACT":
            index = column_index(columns, spec["column"])
            cells[ref(index, row_number)] = {
                "formula": spec["expression"],
                "value": _json_cell(as_decimal(spec["value"])),
            }
        else:
            raise ValueError(f"unsupported summary recipe {recipe}")

    formats: dict[str, str] = {}
    for index, column in enumerate(columns):
        recipe = None
        for spec in computed:
            if spec["header"] == column:
                recipe = spec["recipe"]
        chosen = default_format(column, recipe)
        if chosen is not None:
            formats[column] = chosen

    return {
        "sheet_name": case["sheet"],
        "columns": columns,
        "cells": cells,
        "number_formats": formats,
    }


def _json_cell(value: object) -> object:
    if isinstance(value, Decimal):
        return json_number(value)
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    return value


def _compare(op: str, left: Decimal, right: Decimal) -> bool:
    if op == ">=":
        return left >= right
    if op == "<=":
        return left <= right
    if op == ">":
        return left > right
    if op == "<":
        return left < right
    if op == "=":
        return left == right
    if op == "<>":
        return left != right
    raise ValueError(op)


def build(case: dict) -> dict:
    return {
        "id": case["id"],
        "input": case_input(case),
        "expected": expected_workbook(case),
    }


# --------------------------------------------------------------------------- dev cases


def dev_cases() -> list[dict]:
    return [
        {
            "id": "dev-sales-variance-total",
            "sheet": "Q3 Sales vs Plan",
            "columns": [
                ("Month", "text"),
                ("Budget", "money"),
                ("Actual", "money"),
                ("Units", "int"),
            ],
            "rows": [
                ["Jan", Decimal("12000"), Decimal("13500"), 40],
                ["Feb", Decimal("15000"), Decimal("14200"), 44],
                ["Mar", Decimal("9000"), Decimal("8200"), 26],
                ["Apr", Decimal("11000"), Decimal("11900"), 33],
                ["May", Decimal("13000"), Decimal("12400"), 37],
            ],
            "computed": [
                {
                    "header": "Variance",
                    "recipe": "VARIANCE",
                    "sources": ["Budget", "Actual"],
                },
                {
                    "header": "Variance %",
                    "recipe": "VARIANCE_PCT",
                    "sources": ["Budget", "Actual"],
                },
            ],
            "summaries": [
                {
                    "label": "Total",
                    "recipe": "SUM",
                    "columns": ["Budget", "Actual", "Units"],
                },
            ],
            "ask": (
                "add a Variance column (Actual minus Budget) and a Variance % column "
                "(Variance divided by Budget); add one Total row summing Budget, Actual "
                "and Units."
            ),
        },
        {
            "id": "dev-pipeline-sumif-countif",
            "sheet": "Regional Pipeline",
            "columns": [
                ("Region", "text"),
                ("Rep", "text"),
                ("Amount", "money"),
                ("Stage", "text"),
            ],
            "rows": [
                ["West", "Ana Ruiz", Decimal("48000"), "Won"],
                ["East", "Ben Cole", Decimal("32500"), "Won"],
                ["West", "Cal Ng", Decimal("21000"), "Open"],
                ["North", "Dee Park", Decimal("17400"), "Won"],
                ["East", "Eli Moss", Decimal("9800"), "Open"],
            ],
            "computed": [],
            "summaries": [
                {
                    "label": "West Won",
                    "recipe": "SUMIF",
                    "criteria_column": "Region",
                    "criteria": "West",
                    "sum_column": "Amount",
                },
                {
                    "label": "East Deals",
                    "recipe": "COUNTIF",
                    "criteria_column": "Region",
                    "criteria": "East",
                    "column": "Rep",
                },
            ],
            "ask": (
                "add a summary row labelled West Won that sums Amount where Region is West, "
                "and a second summary row labelled East Deals that counts the Region = East "
                "rows and puts the count in the Rep column."
            ),
        },
        {
            "id": "dev-margin-weighted-average",
            "sheet": "Product Margin Review",
            "columns": [
                ("Product", "text"),
                ("Revenue", "money"),
                ("Cost", "money"),
                ("Units", "int"),
            ],
            "rows": [
                ["Aurora Lamp", Decimal("86000"), Decimal("51600"), 640],
                ["Breeze Fan", Decimal("54000"), Decimal("37800"), 480],
                ["Cedar Desk", Decimal("132000"), Decimal("79200"), 220],
                ["Drift Shelf", Decimal("41500"), Decimal("24900"), 380],
            ],
            "computed": [
                {
                    "header": "Gross Margin %",
                    "recipe": "MARGIN",
                    "sources": ["Revenue", "Cost"],
                },
            ],
            "summaries": [
                {
                    "label": "Weighted Avg Revenue",
                    "recipe": "WEIGHTED_AVERAGE",
                    "columns": ["Revenue", "Units"],
                },
            ],
            "ask": (
                "add a Gross Margin % column (Revenue minus Cost, divided by Revenue); "
                "add one summary row labelled Weighted Avg Revenue that is the "
                "unit-weighted average of Revenue using Units as the weight."
            ),
        },
        {
            "id": "dev-store-yoy-growth",
            "sheet": "Store YoY Growth",
            "columns": [
                ("Store", "text"),
                ("2025 Revenue", "money"),
                ("2026 Revenue", "money"),
            ],
            "rows": [
                ["Pine Street", Decimal("184000"), Decimal("201500")],
                ["Harbor Mall", Decimal("96000"), Decimal("88200")],
                ["Ridge Plaza", Decimal("143000"), Decimal("168400")],
                ["Sunset Row", Decimal("72000"), Decimal("79500")],
            ],
            "computed": [
                {
                    "header": "YoY Growth %",
                    "recipe": "YOY",
                    "sources": ["2025 Revenue", "2026 Revenue"],
                },
            ],
            "summaries": [
                {
                    "label": "Average Growth",
                    "recipe": "AVERAGE",
                    "columns": ["YoY Growth %"],
                },
            ],
            "ask": (
                "add a YoY Growth % column (2026 Revenue minus 2025 Revenue, divided by "
                "2025 Revenue); add one summary row labelled Average Growth that averages "
                "the YoY Growth % column."
            ),
        },
        {
            "id": "dev-exact-change-formula",
            "sheet": "Team Budget Check",
            "columns": [("Team", "text"), ("Budget", "money"), ("Actual", "money")],
            "rows": [
                ["Design", Decimal("42000"), Decimal("45100")],
                ["Platform", Decimal("68000"), Decimal("65100")],
                ["Support", Decimal("31000"), Decimal("33750")],
                ["Research", Decimal("26500"), Decimal("24800")],
            ],
            "computed": [
                {
                    "header": "Change",
                    "recipe": "EXACT",
                    "expression": "=C2-B2",
                    "values": [
                        Decimal("3100"),
                        Decimal("-2900"),
                        Decimal("2750"),
                        Decimal("-1700"),
                    ],
                },
            ],
            "summaries": [
                {
                    "label": "Total",
                    "recipe": "EXACT",
                    "column": "Budget",
                    "expression": "=SUM(B2:B5)",
                    "value": Decimal("167500"),
                },
            ],
            "ask": (
                "add a Change column that must use exactly the formula =C2-B2 in every row; "
                "add one Total row whose Budget cell uses exactly the formula =SUM(B2:B5)."
            ),
        },
        {
            "id": "dev-sla-if-status",
            "sheet": "Support SLA Review",
            "columns": [
                ("Ticket", "text"),
                ("Priority", "text"),
                ("Response Mins", "int"),
            ],
            "rows": [
                ["T-1041", "High", 42],
                ["T-1042", "Low", 95],
                ["T-1043", "High", 61],
                ["T-1044", "Medium", 58],
                ["T-1045", "Low", 120],
            ],
            "computed": [
                {
                    "header": "Status",
                    "recipe": "IF",
                    "column": "Response Mins",
                    "op": ">=",
                    "value": 60,
                    "then": "Breach",
                    "else": "Met",
                },
            ],
            "summaries": [],
            "ask": (
                "add a Status column with an IF formula: Response Mins of 60 or more is "
                "Breach, anything lower is Met."
            ),
        },
        {
            "id": "dev-channel-share",
            "sheet": "Channel Mix",
            "columns": [("Channel", "text"), ("Orders", "int"), ("Revenue", "money")],
            "rows": [
                ["Web", 1840, Decimal("212500")],
                ["Store", 920, Decimal("148000")],
                ["Wholesale", 310, Decimal("96500")],
                ["Partner", 205, Decimal("58700")],
            ],
            "computed": [
                {
                    "header": "Revenue Share %",
                    "recipe": "PCT_OF_TOTAL",
                    "sources": ["Revenue"],
                },
            ],
            "summaries": [],
            "ask": (
                "add a Revenue Share % column that divides each row Revenue by the total "
                "Revenue of the table."
            ),
        },
        {
            "id": "dev-auto-margin",
            "sheet": "Margin Auto Select",
            "columns": [("Line", "text"), ("Revenue", "money"), ("Cost", "money")],
            "rows": [
                ["Gloves", Decimal("38000"), Decimal("24700")],
                ["Helmets", Decimal("61000"), Decimal("39650")],
                ["Lights", Decimal("18400"), Decimal("12650")],
                ["Locks", Decimal("9500"), Decimal("6650")],
            ],
            "computed": [
                {
                    "header": "Gross Margin %",
                    "recipe": "MARGIN",
                    "sources": ["Revenue", "Cost"],
                },
            ],
            "summaries": [],
            "ask": (
                "add a Gross Margin % column; leave formula_columns empty so the engine "
                "selects the formula and its source columns itself."
            ),
        },
        {
            "id": "dev-fleet-cost-per-mile",
            "sheet": "Fleet Cost Report",
            "columns": [
                ("Vehicle", "text"),
                ("Fuel Cost", "money"),
                ("Maintenance", "money"),
                ("Miles", "int"),
            ],
            "rows": [
                ["Van 12", Decimal("8400"), Decimal("2150"), 38200],
                ["Van 14", Decimal("11250"), Decimal("1420"), 51600],
                ["Truck 07", Decimal("19800"), Decimal("6350"), 42750],
                ["Truck 09", Decimal("16700"), Decimal("4100"), 36100],
            ],
            "computed": [
                {
                    "header": "Cost per Mile",
                    "recipe": "EXACT",
                    "expression": "=(B2+C2)/D2",
                    "values": [
                        (Decimal("8400") + Decimal("2150")) / Decimal("38200"),
                        (Decimal("11250") + Decimal("1420")) / Decimal("51600"),
                        (Decimal("19800") + Decimal("6350")) / Decimal("42750"),
                        (Decimal("16700") + Decimal("4100")) / Decimal("36100"),
                    ],
                },
            ],
            "summaries": [
                {
                    "label": "Highest Maintenance",
                    "recipe": "MAX",
                    "columns": ["Maintenance"],
                },
                {
                    "label": "Lowest Maintenance",
                    "recipe": "MIN",
                    "columns": ["Maintenance"],
                },
            ],
            "ask": (
                "add a Cost per Mile column that must use exactly the formula =(B2+C2)/D2; "
                "add summary rows Highest Maintenance with =MAX(C2:C5) in the Maintenance "
                "column and Lowest Maintenance with =MIN(C2:C5) in the Maintenance column."
            ),
        },
        {
            "id": "dev-region-variance-average",
            "sheet": "Region Target Check",
            "columns": [("Region", "text"), ("Target", "money"), ("Revenue", "money")],
            "rows": [
                ["Coastal", Decimal("150000"), Decimal("163400")],
                ["Mountain", Decimal("98000"), Decimal("91300")],
                ["Prairie", Decimal("74000"), Decimal("78900")],
                ["Metro", Decimal("210000"), Decimal("196500")],
            ],
            "computed": [
                {
                    "header": "Variance",
                    "recipe": "VARIANCE",
                    "sources": ["Target", "Revenue"],
                },
                {
                    "header": "Variance %",
                    "recipe": "VARIANCE_PCT",
                    "sources": ["Target", "Revenue"],
                },
            ],
            "summaries": [
                {
                    "label": "Average Revenue",
                    "recipe": "AVERAGE",
                    "columns": ["Revenue"],
                },
            ],
            "ask": (
                "add Variance (Revenue minus Target) and Variance % (Variance divided by "
                "Target) columns; add one summary row labelled Average Revenue that averages "
                "the Revenue column."
            ),
        },
    ]


# --------------------------------------------------------------------------- heldout cases


def heldout_cases() -> list[dict]:
    return [
        {
            "id": "ho-q1-variance-total",
            "sheet": "Q1 Actuals vs Budget",
            "columns": [("Month", "text"), ("Budget", "money"), ("Actual", "money")],
            "rows": [
                ["January", Decimal("62000"), Decimal("58700")],
                ["February", Decimal("58000"), Decimal("61300")],
                ["March", Decimal("67500"), Decimal("64100")],
            ],
            "computed": [
                {
                    "header": "Variance",
                    "recipe": "VARIANCE",
                    "sources": ["Budget", "Actual"],
                },
            ],
            "summaries": [
                {"label": "Total", "recipe": "SUM", "columns": ["Budget", "Actual"]},
            ],
            "ask": (
                "add a Variance column (Actual minus Budget); add one Total row summing "
                "Budget and Actual."
            ),
        },
        {
            "id": "ho-territory-sumif",
            "sheet": "Territory Bookings",
            "columns": [
                ("Territory", "text"),
                ("Owner", "text"),
                ("Bookings", "money"),
            ],
            "rows": [
                ["North", "Ines Duarte", Decimal("54000")],
                ["South", "Omar Haddad", Decimal("38500")],
                ["North", "Pia Lindgren", Decimal("21000")],
                ["West", "Quinn Avery", Decimal("47200")],
            ],
            "computed": [],
            "summaries": [
                {
                    "label": "North Bookings",
                    "recipe": "SUMIF",
                    "criteria_column": "Territory",
                    "criteria": "North",
                    "sum_column": "Bookings",
                },
            ],
            "ask": (
                "add a summary row labelled North Bookings that sums Bookings where "
                "Territory is North."
            ),
        },
        {
            "id": "ho-margin-weighted",
            "sheet": "Service Line Margin",
            "columns": [
                ("Service", "text"),
                ("Revenue", "money"),
                ("Cost", "money"),
                ("Hours", "int"),
            ],
            "rows": [
                ["Audit", Decimal("124000"), Decimal("78120"), 860],
                ["Tax", Decimal("68000"), Decimal("37400"), 410],
                ["Advisory", Decimal("91500"), Decimal("51240"), 520],
            ],
            "computed": [
                {
                    "header": "Gross Margin %",
                    "recipe": "MARGIN",
                    "sources": ["Revenue", "Cost"],
                },
            ],
            "summaries": [
                {
                    "label": "Weighted Avg Rate",
                    "recipe": "WEIGHTED_AVERAGE",
                    "columns": ["Revenue", "Hours"],
                },
            ],
            "ask": (
                "add a Gross Margin % column (Revenue minus Cost, divided by Revenue); add "
                "one summary row labelled Weighted Avg Rate that weights Revenue by Hours."
            ),
        },
        {
            "id": "ho-yoy-average",
            "sheet": "Branch YoY",
            "columns": [
                ("Branch", "text"),
                ("2024 Sales", "money"),
                ("2025 Sales", "money"),
            ],
            "rows": [
                ["Ashford", Decimal("212000"), Decimal("228400")],
                ["Belmont", Decimal("158000"), Decimal("149300")],
                ["Cedar", Decimal("94500"), Decimal("106200")],
                ["Dover", Decimal("187500"), Decimal("181000")],
            ],
            "computed": [
                {
                    "header": "YoY Growth %",
                    "recipe": "YOY",
                    "sources": ["2024 Sales", "2025 Sales"],
                },
            ],
            "summaries": [
                {
                    "label": "Average Growth",
                    "recipe": "AVERAGE",
                    "columns": ["YoY Growth %"],
                },
            ],
            "ask": (
                "add a YoY Growth % column (2025 Sales minus 2024 Sales, divided by 2024 "
                "Sales); add one summary row labelled Average Growth averaging that column."
            ),
        },
        {
            "id": "ho-exact-delta",
            "sheet": "Warehouse Count Check",
            "columns": [
                ("Item", "text"),
                ("System Count", "int"),
                ("Physical Count", "int"),
            ],
            "rows": [
                ["Bolts M8", 1240, 1215],
                ["Washers", 860, 874],
                ["Brackets", 410, 396],
            ],
            "computed": [
                {
                    "header": "Delta",
                    "recipe": "EXACT",
                    "expression": "=C2-B2",
                    "values": [Decimal("-25"), Decimal("14"), Decimal("-14")],
                },
            ],
            "summaries": [
                {
                    "label": "Total Delta",
                    "recipe": "EXACT",
                    "column": "Delta",
                    "expression": "=SUM(D2:D4)",
                    "value": Decimal("-25"),
                },
            ],
            "ask": (
                "add a Delta column that must use exactly the formula =C2-B2; add one "
                "summary row labelled Total Delta whose Delta cell uses exactly "
                "=SUM(D2:D4)."
            ),
        },
        {
            "id": "ho-sla-if",
            "sheet": "Vendor SLA Check",
            "columns": [("Vendor", "text"), ("Days to Deliver", "int")],
            "rows": [
                ["Kestrel", 12],
                ["Northwind", 34],
                ["Paloma", 21],
                ["Ridgeway", 45],
            ],
            "computed": [
                {
                    "header": "Result",
                    "recipe": "IF",
                    "column": "Days to Deliver",
                    "op": ">",
                    "value": 30,
                    "then": "Late",
                    "else": "On Time",
                },
            ],
            "summaries": [],
            "ask": (
                "add a Result column using IF: Days to Deliver above 30 is Late, otherwise "
                "On Time."
            ),
        },
        {
            "id": "ho-channel-share",
            "sheet": "Lead Source Mix",
            "columns": [("Source", "text"), ("Leads", "int"), ("Pipeline", "money")],
            "rows": [
                ["Search", 1420, Decimal("318000")],
                ["Partner", 380, Decimal("142500")],
                ["Event", 215, Decimal("76400")],
                ["Referral", 640, Decimal("201300")],
            ],
            "computed": [
                {
                    "header": "Pipeline Share %",
                    "recipe": "PCT_OF_TOTAL",
                    "sources": ["Pipeline"],
                },
            ],
            "summaries": [],
            "ask": (
                "add a Pipeline Share % column dividing each row Pipeline by the total "
                "Pipeline."
            ),
        },
        {
            "id": "ho-auto-margin",
            "sheet": "Margin Engine Auto",
            "columns": [("Item", "text"), ("Revenue", "money"), ("Cost", "money")],
            "rows": [
                ["Kettle", Decimal("24500"), Decimal("15680")],
                ["Toaster", Decimal("18700"), Decimal("12900")],
                ["Grinder", Decimal("36800"), Decimal("22800")],
            ],
            "computed": [
                {
                    "header": "Gross Margin %",
                    "recipe": "MARGIN",
                    "sources": ["Revenue", "Cost"],
                },
            ],
            "summaries": [],
            "ask": (
                "add a Gross Margin % column; leave formula_columns empty so the engine "
                "picks the formula and its source columns."
            ),
        },
        {
            "id": "ho-cost-per-mile-minmax",
            "sheet": "Route Cost Summary",
            "columns": [
                ("Route", "text"),
                ("Fuel Cost", "money"),
                ("Maintenance", "money"),
                ("Miles", "int"),
            ],
            "rows": [
                ["R-11", Decimal("5200"), Decimal("980"), 18400],
                ["R-12", Decimal("7400"), Decimal("1560"), 26700],
                ["R-13", Decimal("3900"), Decimal("720"), 12800],
            ],
            "computed": [
                {
                    "header": "Cost per Mile",
                    "recipe": "EXACT",
                    "expression": "=(B2+C2)/D2",
                    "values": [
                        (Decimal("5200") + Decimal("980")) / Decimal("18400"),
                        (Decimal("7400") + Decimal("1560")) / Decimal("26700"),
                        (Decimal("3900") + Decimal("720")) / Decimal("12800"),
                    ],
                },
            ],
            "summaries": [
                {
                    "label": "Highest Maintenance",
                    "recipe": "MAX",
                    "columns": ["Maintenance"],
                },
                {
                    "label": "Lowest Maintenance",
                    "recipe": "MIN",
                    "columns": ["Maintenance"],
                },
            ],
            "ask": (
                "add a Cost per Mile column using exactly =(B2+C2)/D2; add summary rows "
                "Highest Maintenance and Lowest Maintenance using =MAX(C2:C4) and "
                "=MIN(C2:C4) in the Maintenance column."
            ),
        },
        {
            "id": "ho-messy-variance-average",
            "sheet": "District Target Check",
            "columns": [
                ("District", "text"),
                ("Target", "money"),
                ("Revenue", "money"),
            ],
            "rows": [
                ["Lakeside", Decimal("128000"), Decimal("139600")],
                ["Hillcrest", Decimal("76000"), Decimal("71400")],
                ["Fairview", Decimal("91000"), Decimal("92500")],
                ["Brookline", Decimal("105000"), Decimal("112800")],
                ["Oakfield", Decimal("58000"), Decimal("54800")],
            ],
            "computed": [
                {
                    "header": "Variance",
                    "recipe": "VARIANCE",
                    "sources": ["Target", "Revenue"],
                },
                {
                    "header": "Variance %",
                    "recipe": "VARIANCE_PCT",
                    "sources": ["Target", "Revenue"],
                },
            ],
            "summaries": [
                {
                    "label": "Average Revenue",
                    "recipe": "AVERAGE",
                    "columns": ["Revenue"],
                },
            ],
            "ask": (
                "add Variance (Revenue minus Target) and Variance % (Variance divided by "
                "Target); add one summary row labelled Average Revenue averaging Revenue."
            ),
        },
        {
            "id": "ho-two-region-sums",
            "sheet": "Two Region Rollup",
            "columns": [("Region", "text"), ("Account", "text"), ("Spend", "money")],
            "rows": [
                ["West", "Alta Co", Decimal("18300")],
                ["East", "Blue Ridge", Decimal("24700")],
                ["West", "Cobalt", Decimal("12800")],
                ["East", "Delta Works", Decimal("9600")],
            ],
            "computed": [],
            "summaries": [
                {
                    "label": "West Spend",
                    "recipe": "SUMIF",
                    "criteria_column": "Region",
                    "criteria": "West",
                    "sum_column": "Spend",
                },
                {
                    "label": "East Spend",
                    "recipe": "SUMIF",
                    "criteria_column": "Region",
                    "criteria": "East",
                    "sum_column": "Spend",
                },
            ],
            "ask": (
                "add summary rows West Spend and East Spend that sum Spend where Region is "
                "West and East."
            ),
        },
        {
            "id": "ho-margin-and-share",
            "sheet": "Product Mix Board",
            "columns": [("Product", "text"), ("Revenue", "money"), ("Cost", "money")],
            "rows": [
                ["Atlas", Decimal("54000"), Decimal("33480")],
                ["Beacon", Decimal("32000"), Decimal("20800")],
                ["Crown", Decimal("46000"), Decimal("27140")],
                ["Dune", Decimal("18000"), Decimal("11700")],
            ],
            "computed": [
                {
                    "header": "Gross Margin %",
                    "recipe": "MARGIN",
                    "sources": ["Revenue", "Cost"],
                },
                {
                    "header": "Revenue Share %",
                    "recipe": "PCT_OF_TOTAL",
                    "sources": ["Revenue"],
                },
            ],
            "summaries": [],
            "ask": (
                "add a Gross Margin % column (Revenue minus Cost, divided by Revenue) and a "
                "Revenue Share % column dividing each Revenue by the total Revenue."
            ),
        },
        {
            "id": "ho-countif-total",
            "sheet": "Ticket Queue Review",
            "columns": [("Queue", "text"), ("Agent", "text"), ("Tickets", "int")],
            "rows": [
                ["Billing", "Rae", 24],
                ["Billing", "Seth", 18],
                ["Tech", "Tara", 31],
                ["Tech", "Umar", 27],
                ["Tech", "Vera", 12],
            ],
            "computed": [],
            "summaries": [
                {
                    "label": "Tech Agents",
                    "recipe": "COUNTIF",
                    "criteria_column": "Queue",
                    "criteria": "Tech",
                    "column": "Agent",
                },
                {"label": "All Tickets", "recipe": "SUM", "columns": ["Tickets"]},
            ],
            "ask": (
                "add a summary row labelled Tech Agents that counts Queue = Tech rows into "
                "the Agent column, and a second summary row labelled All Tickets that sums "
                "the Tickets column."
            ),
        },
        {
            "id": "ho-if-and-variance",
            "sheet": "Campaign Review",
            "columns": [("Campaign", "text"), ("Plan", "money"), ("Spend", "money")],
            "rows": [
                ["Spring", Decimal("42000"), Decimal("45100")],
                ["Summer", Decimal("38000"), Decimal("36200")],
                ["Fall", Decimal("51000"), Decimal("54800")],
            ],
            "computed": [
                {
                    "header": "Variance",
                    "recipe": "VARIANCE",
                    "sources": ["Plan", "Spend"],
                },
                {
                    "header": "Flag",
                    "recipe": "IF",
                    "column": "Variance",
                    "op": ">",
                    "value": 0,
                    "then": "Over",
                    "else": "Under",
                },
            ],
            "summaries": [],
            "ask": (
                "add a Variance column (Spend minus Plan) and a Flag column using IF: a "
                "Variance above 0 is Over, otherwise Under."
            ),
        },
        {
            "id": "ho-yoy-and-max",
            "sheet": "Region Growth Deck",
            "columns": [
                ("Region", "text"),
                ("2024 Revenue", "money"),
                ("2025 Revenue", "money"),
            ],
            "rows": [
                ["North", Decimal("310000"), Decimal("342500")],
                ["South", Decimal("228000"), Decimal("214600")],
                ["East", Decimal("265000"), Decimal("291400")],
            ],
            "computed": [
                {
                    "header": "YoY Growth %",
                    "recipe": "YOY",
                    "sources": ["2024 Revenue", "2025 Revenue"],
                },
            ],
            "summaries": [
                {"label": "Peak Revenue", "recipe": "MAX", "columns": ["2025 Revenue"]},
            ],
            "ask": (
                "add a YoY Growth % column (2025 Revenue minus 2024 Revenue, divided by 2024 "
                "Revenue); add one summary row labelled Peak Revenue with =MAX(C2:C4) in the "
                "2025 Revenue column."
            ),
        },
        {
            "id": "ho-exact-summary-and-variance",
            "sheet": "Ops Checkout",
            "columns": [("Shift", "text"), ("Planned", "int"), ("Completed", "int")],
            "rows": [
                ["Mon AM", 180, 172],
                ["Mon PM", 160, 165],
                ["Tue AM", 175, 158],
            ],
            "computed": [
                {
                    "header": "Variance",
                    "recipe": "VARIANCE",
                    "sources": ["Planned", "Completed"],
                },
            ],
            "summaries": [
                {
                    "label": "Total Planned",
                    "recipe": "EXACT",
                    "column": "Planned",
                    "expression": "=SUM(B2:B4)",
                    "value": Decimal("515"),
                },
            ],
            "ask": (
                "add a Variance column (Completed minus Planned); add one summary row "
                "labelled Total Planned whose Planned cell uses exactly =SUM(B2:B4)."
            ),
        },
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dev", action="store_true", help="write the dev split instead"
    )
    args = parser.parse_args()
    cases = dev_cases() if args.dev else heldout_cases()
    out = DEV_OUT if args.dev else HELDOUT_OUT
    payload = [build(case) for case in cases]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in payload) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(payload)} cases to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
