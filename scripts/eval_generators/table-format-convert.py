#!/usr/bin/env python3
"""Deterministic generator for the table-format-convert heldout split.

Each case is built from clean typed records: the source table is printed in one of the five
supported formats from those records, and the expected finished table is computed from the SAME
records by this file's own coercion, filtering, sorting, and serialization code.  The skill and
its renderer are never imported or executed here.

Writes skills/table-format-convert/evals/heldout.jsonl
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "skills" / "table-format-convert" / "evals" / "heldout.jsonl"

MONTHS = {
    1: ("January", "Jan"),
    2: ("February", "Feb"),
    3: ("March", "Mar"),
    4: ("April", "Apr"),
    5: ("May", "May"),
    6: ("June", "Jun"),
    7: ("July", "Jul"),
    8: ("August", "Aug"),
    9: ("September", "Sep"),
    10: ("October", "Oct"),
    11: ("November", "Nov"),
    12: ("December", "Dec"),
}

RECORDS = [
    {
        "name": "Harbor Point Logistics",
        "code": "HP-204",
        "cents": 128450,
        "count": 1250,
        "day": (2026, 2, 15),
        "tag": "West",
    },
    {
        "name": "Cedar Lane Foods",
        "code": "CL-118",
        "cents": 45875,
        "count": 480,
        "day": (2026, 1, 8),
        "tag": "East",
    },
    {
        "name": "Sunridge Hardware",
        "code": "SR-077",
        "cents": 0,
        "count": 96,
        "day": (2025, 12, 28),
        "tag": "West",
    },
    {
        "name": "Maple Peak Textiles",
        "code": "MP-331",
        "cents": -4500,
        "count": 2000,
        "day": (2026, 3, 2),
        "tag": "North",
    },
    {
        "name": "Nordan Wind Labs",
        "code": "NW-045",
        "cents": 23999,
        "count": 12,
        "day": (2026, 4, 19),
        "tag": "South",
    },
    {
        "name": "Brightwater Dental",
        "code": "BW-512",
        "cents": 987650,
        "count": 8750,
        "day": (2025, 11, 3),
        "tag": "West",
    },
    {
        "name": "Kiteworks Studio",
        "code": "KS-166",
        "cents": 1275,
        "count": 340,
        "day": (2026, 5, 4),
        "tag": "North",
    },
    {
        "name": "Stonebridge Freight",
        "code": "SB-289",
        "cents": 54300,
        "count": 75,
        "day": (2026, 6, 11),
        "tag": "East",
    },
    {
        "name": "Greenwell Farms",
        "code": "GW-903",
        "cents": -1280,
        "count": 1580,
        "day": (2025, 10, 21),
        "tag": "South",
    },
    {
        "name": "Arcfield Optics",
        "code": "AF-620",
        "cents": 760200,
        "count": 48,
        "day": (2026, 7, 9),
        "tag": "West",
    },
    {
        "name": "Rivage Hotels",
        "code": "RV-358",
        "cents": 31250,
        "count": 610,
        "day": (2026, 8, 26),
        "tag": "North",
    },
    {
        "name": "Nordwind Parts",
        "code": "NP-741",
        "cents": 8040,
        "count": 2200,
        "day": (2025, 9, 14),
        "tag": "East",
    },
]


def money_text(cents: int, style: str) -> str:
    whole, rest = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    head = f"{whole:,}"
    if style == "dollar_full":
        return (
            ("(" + "$" + head + f".{rest:02d}" + ")")
            if cents < 0
            else "$" + head + f".{rest:02d}"
        )
    if style == "dollar_short":
        short = head if rest % 10 == 0 else f"{head}.{rest // 10:01d}"
        return sign + "$" + short
    if style == "usd":
        return "USD " + sign + head + f".{rest:02d}"
    if style == "paren":
        return ("(" + head + f".{rest:02d}" + ")") if cents < 0 else sign + head + f".{rest:02d}"
    if style == "bare":
        return sign + head + f".{rest:02d}"
    if style == "plain":
        short = (
            head
            if rest == 0
            else (
                f"{head}.{rest // 10:01d}" if rest % 10 == 0 else f"{head}.{rest:02d}"
            )
        )
        return sign + short
    raise ValueError(style)


def count_text(count: int, style: str) -> str:
    return f"{count:,}" if style == "comma" else str(count)


def date_text(day: tuple[int, int, int], style: str) -> str:
    y, m, d = day
    if style == "us":
        return f"{m}/{d}/{y}"
    if style == "iso":
        return f"{y:04d}-{m:02d}-{d:02d}"
    if style == "month_full":
        return f"{MONTHS[m][0]} {d}, {y}"
    if style == "month_abbr":
        return f"{MONTHS[m][1]} {d} {y}"
    if style == "day_month":
        return f"{d} {MONTHS[m][0]} {y}"
    raise ValueError(style)


def printed(record: dict, field: str, style: str) -> str:
    value = record[field]
    if field == "cents":
        return money_text(value, style)
    if field == "count":
        return count_text(value, style)
    if field == "day":
        return date_text(value, style)
    return str(value)


def expected_cell(record: dict, field: str, kind: str) -> str:
    value = record[field]
    if kind == "int":
        return str(int(value))
    if kind == "decimal":
        cents = int(value)
        sign = "-" if cents < 0 else ""
        whole, rest = divmod(abs(cents), 100)
        return f"{sign}{whole}.{rest:02d}"
    if kind == "date":
        y, m, d = value
        return f"{y:04d}-{m:02d}-{d:02d}"
    return str(value)


def sort_key(record: dict, field: str, kind: str):
    value = record[field]
    if kind == "text":
        return str(value).casefold()
    if kind == "decimal":
        return int(value)
    if kind == "int":
        return int(value)
    y, m, d = value
    return f"{y:04d}-{m:02d}-{d:02d}"


def source_block(
    source_format: str, header: list[str], printed_rows: list[list[str]]
) -> str:
    if source_format == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(printed_rows)
        return buffer.getvalue().rstrip("\n")
    if source_format == "tsv":
        return "\n".join(["\t".join(header)] + ["\t".join(row) for row in printed_rows])
    if source_format == "markdown":
        lines = [
            "| " + " | ".join(header) + " |",
            "| " + " | ".join("---" for _ in header) + " |",
        ]
        lines.extend("| " + " | ".join(row) + " |" for row in printed_rows)
        return "\n".join(lines)
    if source_format == "jsonl":
        return "\n".join(
            json.dumps(
                {name: cell for name, cell in zip(header, row)}, ensure_ascii=False
            )
            for row in printed_rows
        )
    if source_format == "html":
        cells = "".join(f"<th>{name}</th>" for name in header)
        lines = ["<table>", f"<tr>{cells}</tr>"]
        for row in printed_rows:
            lines.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>")
        lines.append("</table>")
        return "\n".join(lines)
    raise ValueError(source_format)


def serialize(
    target: str, header: list[str], rows: list[list[str]], kinds: list[str]
) -> str:
    if target == "markdown":
        lines = [
            "| " + " | ".join(header) + " |",
            "| " + " | ".join("---" for _ in header) + " |",
        ]
        lines.extend("| " + " | ".join(row) + " |" for row in rows)
        return "\n".join(lines)
    if target == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
        return buffer.getvalue().rstrip("\n")
    if target == "tsv":
        return "\n".join(["\t".join(header)] + ["\t".join(row) for row in rows])
    lines = []
    for row in rows:
        record = {}
        for name, kind, cell in zip(header, kinds, row):
            record[name] = int(cell) if kind == "int" else cell
        lines.append(json.dumps(record, ensure_ascii=False))
    return "\n".join(lines)


def build(
    case_id: str,
    target: str,
    source_format: str,
    columns: list[tuple[str, str, str, str]],
    record_ids: list[int],
    sort_by: str | None = None,
    filter_spec: dict | None = None,
) -> dict:
    """columns: (source_col, record_field, target_col, kind, print_style)."""
    header = [column[0] for column in columns]
    printed_rows = [
        [printed(RECORDS[rid], column[1], column[4]) for column in columns]
        for rid in record_ids
    ]
    request_lines = [
        f"TARGET: {target}",
        "COLUMNS: "
        + ", ".join(f"{source}->{tgt}:{kind}" for source, _f, tgt, kind, _s in columns),
        "SORT BY: " + (sort_by if sort_by else "-"),
        "FILTER: "
        + (
            f"{filter_spec['column']} {filter_spec['op']} {filter_spec['value']}"
            if filter_spec
            else "-"
        ),
        f"SOURCE: {source_format}",
        source_block(source_format, header, printed_rows),
    ]
    input_text = "\n".join(request_lines)

    records = [dict(RECORDS[rid]) for rid in record_ids]
    if filter_spec is not None:
        records = [record for record in records if filter_spec["test"](record)]

    target_header = [column[2] for column in columns]
    kinds = [column[3] for column in columns]
    body = [
        [expected_cell(record, column[1], column[3]) for column in columns]
        for record in records
    ]

    if sort_by:
        column_name, _sep, direction = sort_by.rpartition(" ")
        match = [column for column in columns if column[2] == column_name]
        if not match:
            raise AssertionError(
                f"sort column {column_name!r} is not a target column in {case_id}"
            )
        field, kind = match[0][1], match[0][3]
        order = sorted(
            range(len(records)),
            key=lambda idx: sort_key(records[idx], field, kind),
            reverse=direction.strip().lower().startswith("desc"),
        )
        body = [body[idx] for idx in order]

    return {
        "id": case_id,
        "input": input_text,
        "expected": serialize(target, target_header, body, kinds),
    }


def west(record):
    return record["tag"] == "West"


def east(record):
    return record["tag"] == "East"


def north(record):
    return record["tag"] == "North"


def build_cases() -> list[dict]:
    cases = [
        build(
            "heldout-01-csv-to-markdown-invoices",
            "markdown",
            "csv",
            [
                ("supplier", "name", "vendor", "text", "plain"),
                ("invoice", "code", "invoice_no", "text", "plain"),
                ("due", "day", "due_date", "date", "us"),
                ("balance", "cents", "amount_due", "decimal", "dollar_full"),
            ],
            [0, 1, 3],
        ),
        build(
            "heldout-02-markdown-to-jsonl-stock",
            "jsonl",
            "markdown",
            [
                ("sku", "code", "sku", "text", "plain"),
                ("item", "name", "item", "text", "plain"),
                ("on_hand", "count", "on_hand", "int", "comma"),
                ("warehouse", "tag", "warehouse", "text", "plain"),
            ],
            [0, 2, 4, 6],
            sort_by="on_hand desc",
            filter_spec={
                "column": "warehouse",
                "op": "=",
                "value": "West",
                "test": west,
            },
        ),
        build(
            "heldout-03-tsv-to-csv-labs",
            "csv",
            "tsv",
            [
                ("panel", "name", "panel", "text", "plain"),
                ("result", "cents", "value", "decimal", "plain"),
                ("collected", "day", "collected", "date", "month_full"),
            ],
            [5, 7, 8],
            sort_by="collected asc",
        ),
        build(
            "heldout-04-html-to-jsonl-routes",
            "jsonl",
            "html",
            [
                ("route", "code", "route", "text", "plain"),
                ("driver", "name", "driver", "text", "plain"),
                ("stops", "count", "stops", "int", "comma"),
                ("zone", "tag", "zone", "text", "plain"),
            ],
            [2, 5, 9, 11],
            sort_by="stops asc",
            filter_spec={
                "column": "stops",
                "op": ">=",
                "value": "100",
                "test": lambda r: r["count"] >= 100,
            },
        ),
        build(
            "heldout-05-jsonl-to-markdown-revenue",
            "markdown",
            "jsonl",
            [
                ("region", "tag", "region", "text", "plain"),
                ("revenue", "cents", "revenue", "decimal", "plain"),
                ("period", "day", "period_end", "date", "iso"),
            ],
            [1, 6, 10],
            sort_by="region asc",
        ),
        build(
            "heldout-06-csv-to-tsv-credits",
            "tsv",
            "csv",
            [
                ("client", "name", "client", "text", "plain"),
                ("credit", "cents", "credit", "decimal", "dollar_short"),
                ("issued", "day", "issued", "date", "day_month"),
                ("status", "tag", "status", "text", "plain"),
            ],
            [3, 8, 10],
            sort_by="credit desc",
            filter_spec={
                "column": "status",
                "op": "!=",
                "value": "East",
                "test": lambda r: r["tag"] != "East",
            },
        ),
        build(
            "heldout-07-markdown-to-csv-parts",
            "csv",
            "markdown",
            [
                ("part", "code", "part", "text", "plain"),
                ("qty", "count", "qty", "int", "comma"),
                ("unit_cost", "cents", "unit_cost", "decimal", "bare"),
            ],
            [4, 9, 11],
            sort_by="qty desc",
            filter_spec={
                "column": "qty",
                "op": "<",
                "value": "2000",
                "test": lambda r: r["count"] < 2000,
            },
        ),
        build(
            "heldout-08-html-to-tsv-shipments",
            "tsv",
            "html",
            [
                ("carrier", "name", "carrier", "text", "plain"),
                ("rate", "cents", "rate", "decimal", "usd"),
                ("ship_date", "day", "ship_date", "date", "month_abbr"),
                ("hub", "tag", "hub", "text", "plain"),
            ],
            [1, 2, 7, 8],
            sort_by="ship_date desc",
            filter_spec={"column": "hub", "op": "=", "value": "East", "test": east},
        ),
        build(
            "heldout-09-jsonl-to-csv-adjustments",
            "csv",
            "jsonl",
            [
                ("check_id", "code", "check_id", "text", "plain"),
                ("adjustment", "cents", "adjustment", "decimal", "paren"),
                ("vendor", "name", "vendor", "text", "plain"),
            ],
            [3, 8, 5],
            sort_by="adjustment asc",
        ),
        build(
            "heldout-10-tsv-to-jsonl-uptime",
            "jsonl",
            "tsv",
            [
                ("service", "name", "service", "text", "plain"),
                ("minutes", "count", "downtime_minutes", "int", "comma"),
                ("checked", "day", "checked_on", "date", "us"),
                ("site", "tag", "site", "text", "plain"),
            ],
            [2, 5, 9, 11],
            sort_by="checked_on asc",
            filter_spec={"column": "site", "op": "=", "value": "West", "test": west},
        ),
        build(
            "heldout-11-csv-to-markdown-renewals",
            "markdown",
            "csv",
            [
                ("account", "name", "account", "text", "plain"),
                ("renews", "day", "renews_on", "date", "month_full"),
                ("fee", "cents", "annual_fee", "decimal", "dollar_short"),
                ("owner", "code", "owner", "text", "plain"),
            ],
            [6, 7, 10],
            sort_by="account desc",
        ),
        build(
            "heldout-12-markdown-to-tsv-batches",
            "tsv",
            "markdown",
            [
                ("batch", "code", "batch", "text", "plain"),
                ("units", "count", "units", "int", "comma"),
                ("yield", "cents", "yield_pct", "decimal", "plain"),
                ("warehouse", "tag", "warehouse", "text", "plain"),
                ("run_date", "day", "run_date", "date", "iso"),
            ],
            [0, 4, 7],
            sort_by="yield_pct asc",
        ),
        build(
            "heldout-13-html-to-csv-single-row",
            "csv",
            "html",
            [
                ("invoice", "code", "invoice", "text", "plain"),
                ("customer", "name", "customer", "text", "plain"),
                ("total", "cents", "total", "decimal", "dollar_full"),
                ("due", "day", "due", "date", "us"),
            ],
            [0, 1, 9],
            filter_spec={
                "column": "customer",
                "op": "=",
                "value": "Arcfield Optics",
                "test": lambda r: r["name"] == "Arcfield Optics",
            },
        ),
        build(
            "heldout-14-jsonl-to-tsv-counts",
            "tsv",
            "jsonl",
            [
                ("sku", "code", "sku", "text", "plain"),
                ("units", "count", "units", "int", "comma"),
                ("unit_price", "cents", "unit_price", "decimal", "dollar_short"),
            ],
            [0, 3, 5, 10],
            sort_by="units desc",
            filter_spec={
                "column": "units",
                "op": ">=",
                "value": "0",
                "test": lambda r: r["count"] >= 0,
            },
        ),
        build(
            "heldout-15-csv-to-jsonl-tickets",
            "jsonl",
            "csv",
            [
                ("ticket", "code", "ticket", "text", "plain"),
                ("queue", "tag", "queue", "text", "plain"),
                ("opened", "day", "opened_on", "date", "day_month"),
            ],
            [2, 5, 6, 8],
            sort_by="opened_on asc",
            filter_spec={
                "column": "queue",
                "op": "!=",
                "value": "South",
                "test": lambda r: r["tag"] != "South",
            },
        ),
        build(
            "heldout-16-tsv-to-markdown-valuations",
            "markdown",
            "tsv",
            [
                ("asset", "name", "asset", "text", "plain"),
                ("book_value", "cents", "book_value", "decimal", "bare"),
                ("units", "count", "units", "int", "comma"),
                ("as_of", "day", "as_of", "date", "iso"),
            ],
            [0, 5, 9],
            sort_by="units asc",
        ),
    ]
    return cases


def main() -> int:
    cases = build_cases()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(cases)} heldout cases to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
