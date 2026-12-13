#!/usr/bin/env python3
"""Deterministic generator for the csv-table-normalize heldout split.

Builds dirty CSV blocks from clean records, then computes the expected canonical CSV from
those same records by applying the documented rules independently (never by running the skill
or its checker).  Writes skills/csv-table-normalize/evals/heldout.jsonl.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "skills" / "csv-table-normalize" / "evals" / "heldout.jsonl"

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

# (clean name, clean email, (year, month, day), amount in cents)
RECORDS: list[tuple[str, str, tuple[int, int, int], int]] = [
    ("Nora Whitfield", "nora.whitfield@brightpath.example", (2026, 1, 17), 34875),
    ("Ortiz, Maria", "maria.ortiz@lumenmail.example", (2026, 2, 3), 125000),
    ("julian foster", "julian.foster@northgate.example", (2025, 12, 1), 9900),
    ("Hana Sato", "hana.sato@kiteworks.example", (2026, 4, 22), -4500),
    ("Desmond Clarke", "desmond.clarke@arcfield.example", (2026, 5, 9), 250000),
    ("Priya Raman", "priya.raman@solstice.example", (2026, 6, 15), 0),
    ("Elena Vasquez", "elena.vasquez@redbrick.example", (2026, 7, 4), 120750),
    ("Tomas Berg", "tomas.berg@fjordline.example", (2026, 8, 19), -9950),
    ("Amara Okafor", "amara.okafor@greenwell.example", (2026, 9, 2), 1875),
    ("Felix Marsh", "felix.marsh@stonebridge.example", (2026, 10, 31), 420000),
    ("Grace Lindqvist", "grace.lindqvist@harborview.example", (2026, 11, 11), 1599),
    ("Idris Bello", "idris.bello@cedarlane.example", (2026, 12, 6), -250),
    ("Wei Chen", "wei.chen@maplepeak.example", (2025, 3, 28), 64500),
    ("Sofia Moreau", "sofia.moreau@rivage.example", (2025, 4, 13), 7899),
    ("Owen Brady", "owen.brady@fairmont.example", (2025, 5, 25), 1000),
    ("Lena Fischer", "lena.fischer@nordwind.example", (2025, 6, 8), 32750),
    ("Caleb Nunez", "caleb.nunez@sunridge.example", (2025, 7, 30), -180000),
    ("Mira Patel", "mira.patel@clearwater.example", (2025, 8, 14), 500),
    ("Dara O'Neal", "dara.oneal@westgate.example", (2025, 9, 21), 275000),
]

DEFAULT_COLUMNS = ["name", "email", "signup_date", "amount"]
REORDERED_COLUMNS = ["email", "name", "amount", "signup_date"]


def title_case(text: str) -> str:
    """Independent title-caser: capital after start, space, apostrophe, or hyphen."""
    out: list[str] = []
    upper_next = True
    for ch in text:
        if upper_next and ch.isalpha():
            out.append(ch.upper())
            upper_next = False
        elif ch.isalpha():
            out.append(ch.lower())
        else:
            out.append(ch)
            if ch in " -'":
                upper_next = True
    return "".join(out)


def iso_date(ymd: tuple[int, int, int]) -> str:
    y, m, d = ymd
    return f"{y:04d}-{m:02d}-{d:02d}"


def decimal_text(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, rest = divmod(abs(cents), 100)
    return f"{sign}{whole}.{rest:02d}"


def dirty_name(name: str, style: str) -> str:
    if style == "upper":
        return " " + name.upper() + "  "
    if style == "lower":
        return name.lower()
    if style == "mixed":
        return (
            "  "
            + " ".join(
                w.upper() if i % 2 == 0 else w.lower()
                for i, w in enumerate(name.split())
            )
            + " "
        )
    if style == "title":
        return name
    raise ValueError(style)


def dirty_email(email: str, style: str) -> str:
    if style == "upper":
        return " " + email.upper() + " "
    if style == "mixed":
        local, domain = email.split("@", 1)
        return local.capitalize() + "@" + domain.capitalize()
    if style == "plain":
        return email
    raise ValueError(style)


def dirty_date(ymd: tuple[int, int, int], style: str) -> str:
    y, m, d = ymd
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


def dirty_amount(cents: int, style: str) -> str:
    """Render a money cell. Styles with commas may split if left unquoted."""
    whole, rest = divmod(abs(cents), 100)
    head = f"{whole:,}"
    if rest == 0:
        short = head
    elif rest % 10 == 0:
        short = f"{head}.{rest // 10}"
    else:
        short = f"{head}.{rest:02d}"
    full = f"{head}.{rest:02d}"
    if style in {"dollar_full", "dollar_short", "usd_short", "usd_full"}:
        assert cents >= 0, f"positive-only amount style {style} used for {cents}"
    if style in {"paren", "minus"}:
        assert cents < 0, f"negative-only amount style {style} used for {cents}"
    if style == "usd_short":
        return "USD " + short
    if style == "usd_full":
        return "USD " + full
    if style == "dollar_full":
        return "$" + full
    if style == "dollar_short":
        return "$" + short
    if style == "paren":
        return "($" + full + ")"
    if style == "minus":
        return "-$" + short
    if style == "bare":
        return ("-" if cents < 0 else "") + short
    raise ValueError(style)


def csv_cells(cells: list[tuple[str, bool]]) -> str:
    parts = []
    for text, quote in cells:
        if quote:
            parts.append('"' + text.replace('"', '""') + '"')
        else:
            parts.append(text)
    return ",".join(parts)


def build_row(rec_idx: int, spec: dict) -> tuple[str, list[str]]:
    """Return (dirty CSV line, list of correctly-formed field values) for one record."""
    name, email, ymd, cents = RECORDS[rec_idx]
    dirty_cells = {
        "name": dirty_name(name, spec.get("name_style", "upper")),
        "email": dirty_email(email, spec.get("email_style", "upper")),
        "signup_date": dirty_date(ymd, spec.get("date_style", "us")),
        "amount": dirty_amount(cents, spec.get("amount_style", "dollar_full")),
    }
    columns = spec["columns"]
    quote_flags = {
        "name": spec.get("quote_name", False),
        "email": False,
        "signup_date": spec.get("quote_date", False),
        "amount": spec.get("quote_amount", False),
    }
    line = csv_cells([(dirty_cells[c], quote_flags[c]) for c in columns])

    # Validate that the rendered line parses back to one field per column. When it does not,
    # the overflow must be an unquoted money cell in the last column (the documented repair).
    parsed = next(csv.reader(io.StringIO(line)))
    if len(parsed) > len(columns):
        assert columns[-1] == "amount", "only a trailing unquoted amount may overflow"
        assert len(parsed) == len(columns) + 1, "only one unquoted comma may overflow"
        assert (
            not quote_flags["amount"]
            and "," in dirty_cells["amount"]
            and sum("," in dirty_cells[c] for c in columns if not quote_flags[c]) == 1
        )
    elif len(parsed) < len(columns):
        raise AssertionError(f"row lost fields: {line!r}")
    return line, [title_case(name), email, iso_date(ymd), decimal_text(cents)]


def make_case(
    case_id: str,
    columns: list[str],
    specs: list[dict],
    blank_after: tuple[int, ...] = (),
) -> dict:
    lines = ["COLUMNS: " + ",".join(columns), "CSV:"]
    canonical_rows: list[list[str]] = []
    index = {"name": 0, "email": 1, "signup_date": 2, "amount": 3}
    for pos, spec in enumerate(specs):
        spec = dict(spec)
        spec["columns"] = columns
        line, fields = build_row(spec["rec"], spec)
        lines.append("   " + line if pos % 2 else "  " + line)
        canonical_rows.append([fields[index[c]] for c in columns])
        if pos in blank_after:
            lines.append("  , , ,")
    header = ",".join(columns)
    body = [header] + [
        csv_cells([(cell, "," in cell) for cell in row]) for row in canonical_rows
    ]
    return {"id": case_id, "input": "\n".join(lines), "expected": "\n".join(body)}


def build_cases() -> list[dict]:
    cases = [
        make_case(
            "heldout-01-casing-and-us-dates",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 0,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "us",
                    "amount_style": "dollar_short",
                },
                {
                    "rec": 2,
                    "name_style": "lower",
                    "email_style": "mixed",
                    "date_style": "iso",
                    "amount_style": "usd_full",
                },
                {
                    "rec": 4,
                    "name_style": "mixed",
                    "email_style": "upper",
                    "date_style": "us",
                    "amount_style": "dollar_short",
                },
            ],
        ),
        make_case(
            "heldout-02-quoted-comma-name",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 1,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "month_full",
                    "amount_style": "dollar_short",
                    "quote_name": True,
                    "quote_date": True,
                },
                {
                    "rec": 3,
                    "name_style": "title",
                    "email_style": "mixed",
                    "date_style": "day_month",
                    "amount_style": "paren",
                },
            ],
        ),
        make_case(
            "heldout-03-blank-rows",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 5,
                    "name_style": "lower",
                    "email_style": "upper",
                    "date_style": "iso",
                    "amount_style": "dollar_full",
                },
                {
                    "rec": 6,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "us",
                    "amount_style": "dollar_short",
                },
                {
                    "rec": 7,
                    "name_style": "mixed",
                    "email_style": "mixed",
                    "date_style": "month_abbr",
                    "amount_style": "minus",
                },
            ],
            blank_after=(0, 2),
        ),
        make_case(
            "heldout-04-unquoted-thousands",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 9,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "month_full",
                    "amount_style": "dollar_short",
                    "quote_date": True,
                },
                {
                    "rec": 8,
                    "name_style": "mixed",
                    "email_style": "upper",
                    "date_style": "us",
                    "amount_style": "dollar_full",
                },
            ],
        ),
        make_case(
            "heldout-05-negative-paren",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 16,
                    "name_style": "lower",
                    "email_style": "upper",
                    "date_style": "iso",
                    "amount_style": "paren",
                },
                {
                    "rec": 11,
                    "name_style": "title",
                    "email_style": "mixed",
                    "date_style": "month_abbr",
                    "amount_style": "paren",
                },
                {
                    "rec": 17,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "day_month",
                    "amount_style": "usd_full",
                },
            ],
        ),
        make_case(
            "heldout-06-apostrophe-name",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 18,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "us",
                    "amount_style": "dollar_short",
                },
                {
                    "rec": 12,
                    "name_style": "lower",
                    "email_style": "mixed",
                    "date_style": "iso",
                    "amount_style": "bare",
                },
            ],
        ),
        make_case(
            "heldout-07-zero-and-small",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 17,
                    "name_style": "title",
                    "email_style": "upper",
                    "date_style": "iso",
                    "amount_style": "dollar_short",
                },
                {
                    "rec": 14,
                    "name_style": "mixed",
                    "email_style": "mixed",
                    "date_style": "month_full",
                    "amount_style": "dollar_full",
                    "quote_date": True,
                },
            ],
            blank_after=(0,),
        ),
        make_case(
            "heldout-08-mixed-date-styles",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 13,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "day_month",
                    "amount_style": "dollar_short",
                },
                {
                    "rec": 15,
                    "name_style": "lower",
                    "email_style": "mixed",
                    "date_style": "month_abbr",
                    "amount_style": "usd_short",
                },
                {
                    "rec": 11,
                    "name_style": "title",
                    "email_style": "upper",
                    "date_style": "us",
                    "amount_style": "minus",
                },
            ],
        ),
        make_case(
            "heldout-09-reordered-columns",
            REORDERED_COLUMNS,
            [
                {
                    "rec": 6,
                    "name_style": "mixed",
                    "email_style": "upper",
                    "date_style": "iso",
                    "amount_style": "dollar_short",
                    "quote_amount": True,
                },
                {
                    "rec": 2,
                    "name_style": "lower",
                    "email_style": "mixed",
                    "date_style": "us",
                    "amount_style": "dollar_full",
                },
            ],
        ),
        make_case(
            "heldout-10-reordered-negative",
            REORDERED_COLUMNS,
            [
                {
                    "rec": 3,
                    "name_style": "title",
                    "email_style": "upper",
                    "date_style": "month_abbr",
                    "amount_style": "minus",
                },
                {
                    "rec": 0,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "day_month",
                    "amount_style": "dollar_full",
                },
            ],
            blank_after=(1,),
        ),
        make_case(
            "heldout-11-quoted-comma-and-thousands",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 1,
                    "name_style": "title",
                    "email_style": "mixed",
                    "date_style": "us",
                    "amount_style": "dollar_full",
                    "quote_name": True,
                },
                {
                    "rec": 9,
                    "name_style": "lower",
                    "email_style": "upper",
                    "date_style": "month_abbr",
                    "amount_style": "dollar_short",
                    "quote_date": True,
                },
            ],
        ),
        make_case(
            "heldout-12-spacing",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 4,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "month_full",
                    "amount_style": "bare",
                    "quote_date": True,
                },
                {
                    "rec": 5,
                    "name_style": "lower",
                    "email_style": "mixed",
                    "date_style": "us",
                    "amount_style": "dollar_full",
                },
                {
                    "rec": 15,
                    "name_style": "mixed",
                    "email_style": "upper",
                    "date_style": "iso",
                    "amount_style": "usd_short",
                },
            ],
        ),
        make_case(
            "heldout-13-usd-prefix",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 10,
                    "name_style": "lower",
                    "email_style": "upper",
                    "date_style": "iso",
                    "amount_style": "usd_short",
                },
                {
                    "rec": 16,
                    "name_style": "upper",
                    "email_style": "mixed",
                    "date_style": "month_full",
                    "amount_style": "paren",
                    "quote_date": True,
                },
            ],
        ),
        make_case(
            "heldout-14-single-row",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 12,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "month_abbr",
                    "amount_style": "dollar_short",
                },
            ],
        ),
        make_case(
            "heldout-15-many-blanks",
            DEFAULT_COLUMNS,
            [
                {
                    "rec": 18,
                    "name_style": "mixed",
                    "email_style": "upper",
                    "date_style": "day_month",
                    "amount_style": "dollar_full",
                },
                {
                    "rec": 14,
                    "name_style": "upper",
                    "email_style": "mixed",
                    "date_style": "us",
                    "amount_style": "dollar_full",
                },
                {
                    "rec": 12,
                    "name_style": "lower",
                    "email_style": "upper",
                    "date_style": "iso",
                    "amount_style": "dollar_short",
                },
            ],
            blank_after=(0, 1, 2),
        ),
        make_case(
            "heldout-16-reordered-casing",
            REORDERED_COLUMNS,
            [
                {
                    "rec": 8,
                    "name_style": "upper",
                    "email_style": "upper",
                    "date_style": "month_full",
                    "amount_style": "dollar_short",
                    "quote_date": True,
                },
                {
                    "rec": 11,
                    "name_style": "lower",
                    "email_style": "mixed",
                    "date_style": "iso",
                    "amount_style": "bare",
                },
                {
                    "rec": 13,
                    "name_style": "mixed",
                    "email_style": "upper",
                    "date_style": "us",
                    "amount_style": "usd_short",
                },
            ],
        ),
    ]
    return cases


def main() -> int:
    cases = build_cases()
    OUT.write_text("\n".join(json.dumps(c) for c in cases) + "\n", encoding="utf-8")
    print(f"wrote {len(cases)} heldout cases to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
