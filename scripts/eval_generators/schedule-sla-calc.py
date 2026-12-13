#!/usr/bin/env python3
"""Deterministic eval-case generator for the schedule-sla-calc Project 90 skill.

Each record is a realistic notice (SLA ticket, contract renewal, lease amendment, vendor
billing notice, termination clause, or project schedule). The expected canonical JSON is
computed HERE from the record with Python's datetime + calendar modules, applying the published
rules directly: calendar-day offsets, business-day stepping that skips weekends and the listed
holidays, month shifts clamped to the target month's last day, and repeated day-interval
schedules. The skill is never executed, imported, or consulted.

Usage:
    python3 scripts/eval_generators/schedule-sla-calc.py --split heldout --out skills/schedule-sla-calc/evals/heldout.jsonl
"""

from __future__ import annotations

import argparse
import calendar
import json
import sys
from datetime import date, timedelta
from pathlib import Path

DAY_NAMES = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def _long(iso: str) -> str:
    day = date.fromisoformat(iso)
    return f"{MONTH_NAMES[day.month - 1]} {day.day}, {day.year}"


def _dmy(iso: str) -> str:
    day = date.fromisoformat(iso)
    return f"{day.day} {MONTH_NAMES[day.month - 1]} {day.year}"


def _fmt(iso: str, style: str) -> str:
    if style == "long":
        return _long(iso)
    if style == "dmy":
        return _dmy(iso)
    return iso


def _advance_months(anchor: date, months: int) -> date:
    """Whole-month shift with last-day clamping (never rolls past the shorter month)."""
    total = anchor.year * 12 + anchor.month - 1 + months
    year, month_index = divmod(total, 12)
    first = date(year, month_index + 1, 1)
    length = calendar.monthrange(first.year, first.month)[1]
    return first.replace(day=min(anchor.day, length))


def _walk_business_days(
    anchor: date, amount: int, closed: list[str], forward: bool
) -> date:
    shut = {date.fromisoformat(day) for day in closed}
    direction = 1 if forward else -1
    cursor = anchor
    counted = 0
    while counted < amount:
        cursor = cursor + timedelta(days=direction)
        weekend = cursor.weekday() >= 5
        if not weekend and cursor not in shut:
            counted += 1
    return cursor


def _schedule(operation: str, amount: int, count: int) -> str:
    if operation == "recurring_dates":
        word = "day" if amount == 1 else "days"
        return f"every {amount} {word} x{count}"
    if operation == "add_months":
        word = "month" if amount == 1 else "months"
        return f"add {amount} {word}"
    if operation in ("add_days", "sub_days"):
        word = "day" if amount == 1 else "days"
    else:
        word = "business day" if amount == 1 else "business days"
    verb = "add" if operation.startswith("add_") else "subtract"
    return f"{verb} {amount} {word}"


def _resolve(record: dict) -> dict:
    anchor = date.fromisoformat(record["anchor"])
    op = record["op"]
    amount = record["amount"]
    holidays = record.get("holidays") or []
    count = record.get("count") or 0

    if op == "add_days":
        result = anchor + timedelta(days=amount)
    elif op == "sub_days":
        result = anchor - timedelta(days=amount)
    elif op == "add_business_days":
        result = _walk_business_days(anchor, amount, holidays, True)
    elif op == "sub_business_days":
        result = _walk_business_days(anchor, amount, holidays, False)
    elif op == "add_months":
        result = _advance_months(anchor, amount)
    elif op == "recurring_dates":
        if count < 1:
            raise ValueError(f"{record['id']}: recurring_dates needs count")
        result = anchor + timedelta(days=amount * count)
    else:
        raise ValueError(f"{record['id']}: unsupported operation {op}")

    return {
        "label": record["label"],
        "anchor_date": anchor.isoformat(),
        "result_date": result.isoformat(),
        "schedule": _schedule(op, amount, count),
        "day_of_week": DAY_NAMES[result.weekday()],
    }


def _holiday_lines(record: dict) -> str:
    holidays = record.get("holidays") or []
    if not holidays:
        return ""
    listed = ", ".join(
        f"{day} ({DAY_NAMES[date.fromisoformat(day).weekday()]})" for day in holidays
    )
    closed_days = "Closed days: " + listed + "."
    return closed_days + "\n"


def _sla_ticket(record: dict) -> str:
    anchor = _fmt(record["anchor"], record["style"])
    return f"""Service desk ticket export
Ticket: {record["label"]}
Opened: {anchor} 08:40 local time
Priority: {record["priority"]}
Requester: {record["requester"]}

Summary: {record["subject"]}

First response is due within {record["amount"]} business days of the opened timestamp.
The clock skips Saturdays, Sundays, and every closed day below.
{_holiday_lines(record)}Assign the ticket to the on-call engineer before the response window closes.
"""


def _renewal_notice(record: dict) -> str:
    anchor = _fmt(record["anchor"], record["style"])
    return f"""From: Contract Administration <contracts@{record["domain"]}.example>
To: {record["contact"]} <{record["contact"].split()[0].lower()}@example.com>
Subject: {record["label"]} renewal and cancellation window

Hello {record["contact"].split()[0]},

The service agreement {record["label"]} runs through {anchor} and renews automatically for
another term unless written notice arrives in time.

Per section {record["section"]}, written cancellation must be received at least
{record["amount"]} days before the agreement end date. Notice that arrives later does not stop
the renewal.

Rates and service levels stay the same for the next term.
"""


def _lease_amendment(record: dict) -> str:
    anchor = _fmt(record["anchor"], record["style"])
    months = record["amount"]
    word = "month" if months == 1 else "months"
    return f"""Property management memorandum
Reference: {record["label"]}
Tenant: {record["tenant"]}
Unit: {record["unit"]}

1. The commencement date of this term is {anchor}.
2. The renewal term begins {months} {word} after the commencement date, on the same
   day of the month. Where that day does not exist in the renewal month, the term begins on the
   last day of that month.
3. Utilities and parking are billed separately under the existing addendum.
"""


def _billing_notice(record: dict) -> str:
    anchor = _fmt(record["anchor"], record["style"])
    header = f"""From: {record["vendor"]} Billing <billing@{record["domain"]}.example>
Subject: {record["label"]} payment schedule update

This notice confirms the billing terms on file for {record["label"]}.

The account renews on {anchor}.
"""
    if record["op"] == "add_months":
        months = record["amount"]
        word = "month" if months == 1 else "months"
        body = (
            f"Charges post on the billing cycle, so the next billing date is {months} {word} after the renewal\n"
            "date, on the same day of the month, shortened to the last day of the month when that day\n"
            "does not exist.\n"
        )
    else:
        body = (
            f"From the renewal date, charges post every {record['amount']} days, and\n"
            f"{record['count_word']} ({record.get('count', 0)}) charges remain before the next contract review.\n"
        )
    return (
        header
        + "\n"
        + body
        + "\nDraft dates are fixed and are not moved for weekends or holidays.\n"
    )


def _termination_clause(record: dict) -> str:
    anchor = _fmt(record["anchor"], record["style"])
    return f"""Agreement extract - {record["label"]}

Section 12.4 Termination for convenience.
The agreement terminates on {anchor}.

Either party may end the agreement by delivering written notice no later than
{record["amount"]} business days before the termination date. Business days exclude Saturdays,
Sundays, and the closed days listed below.
{_holiday_lines(record)}Notice delivered by email counts as delivered on the send date.
"""


def _cure_notice(record: dict) -> str:
    anchor = _fmt(record["anchor"], record["style"])
    return f"""From: Accounts Receivable <ar@{record["domain"]}.example>
Subject: {record["label"]} cure period

The account statement for {record["label"]} shows an open balance.

This notice is dated {anchor}. Under the services agreement you have {record["amount"]} days from
the notice date to clear the balance and avoid suspension.

Payment received during the cure period closes the notice. Interest is waived if the balance
clears in time.
"""


def _project_schedule(record: dict) -> str:
    anchor = _fmt(record["anchor"], record["style"])
    return f"""Delivery calendar - {record["client"]} ({record["label"]})

Kickoff: {anchor}
Cadence: {record["item"]} every {record["amount"]} days after kickoff
Booked: {record["count_word"]} ({record["count"]})

The client signs off at the end of the cadence. {record["closer"]}
"""


TEMPLATES = {
    "sla": _sla_ticket,
    "renewal": _renewal_notice,
    "lease": _lease_amendment,
    "billing": _billing_notice,
    "termination": _termination_clause,
    "cure": _cure_notice,
    "project": _project_schedule,
}


def _input(record: dict) -> str:
    return TEMPLATES[record["template"]](record)


RECORDS: list[dict] = [
    {
        "id": "ho-sla-holiday-recess",
        "tier": "realistic",
        "template": "sla",
        "anchor": "2027-11-24",
        "style": "long",
        "op": "add_business_days",
        "amount": 4,
        "holidays": ["2027-11-25", "2027-11-26"],
        "count": 0,
        "label": "SLA-3108",
        "priority": "P1 - critical outage",
        "requester": "marcus@example.com",
        "subject": "Billing API returns 502 for all requests",
    },
    {
        "id": "ho-sla-weekend-open",
        "tier": "realistic",
        "template": "sla",
        "anchor": "2027-06-12",
        "style": "iso",
        "op": "add_business_days",
        "amount": 2,
        "holidays": [],
        "count": 0,
        "label": "SLA-4482",
        "priority": "P3 - cosmetic defect",
        "requester": "nadia@example.com",
        "subject": "Sidebar label overlaps on narrow screens",
    },
    {
        "id": "ho-sla-year-end-closures",
        "tier": "adversarial",
        "template": "sla",
        "anchor": "2027-12-30",
        "style": "dmy",
        "op": "add_business_days",
        "amount": 3,
        "holidays": ["2027-12-31", "2028-01-01", "2028-01-03"],
        "count": 0,
        "label": "SLA-6612",
        "priority": "P2 - high",
        "requester": "owen@example.com",
        "subject": "Webhook retries exhausted overnight",
    },
    {
        "id": "ho-renewal-45-day-window",
        "tier": "realistic",
        "template": "renewal",
        "anchor": "2027-09-30",
        "style": "long",
        "op": "sub_days",
        "amount": 45,
        "holidays": [],
        "count": 0,
        "label": "CTR-2027-088",
        "domain": "northpeak",
        "contact": "Dana Whitfield",
        "section": "7.2",
    },
    {
        "id": "ho-renewal-leap-window",
        "tier": "realistic",
        "template": "renewal",
        "anchor": "2028-03-15",
        "style": "iso",
        "op": "sub_days",
        "amount": 30,
        "holidays": [],
        "count": 0,
        "label": "CTR-2028-003",
        "domain": "harborline",
        "contact": "Priya Nair",
        "section": "3.1",
    },
    {
        "id": "ho-renewal-90-day-notice",
        "tier": "adversarial",
        "template": "renewal",
        "anchor": "2027-12-31",
        "style": "dmy",
        "op": "sub_days",
        "amount": 90,
        "holidays": [],
        "count": 0,
        "label": "CTR-2027-121",
        "domain": "cascadehealth",
        "contact": "Elena Ruiz",
        "section": "11.4",
    },
    {
        "id": "ho-lease-january-clamp",
        "tier": "adversarial",
        "template": "lease",
        "anchor": "2027-01-31",
        "style": "long",
        "op": "add_months",
        "amount": 1,
        "holidays": [],
        "count": 0,
        "label": "LA-4471",
        "tenant": "Ironwood Fabrication",
        "unit": "Suite 18B",
    },
    {
        "id": "ho-lease-leap-start",
        "tier": "adversarial",
        "template": "lease",
        "anchor": "2028-01-31",
        "style": "iso",
        "op": "add_months",
        "amount": 1,
        "holidays": [],
        "count": 0,
        "label": "LA-5502",
        "tenant": "Fernpath Studio",
        "unit": "Floor 3, Unit 302",
    },
    {
        "id": "ho-lease-six-month-term",
        "tier": "realistic",
        "template": "lease",
        "anchor": "2027-09-30",
        "style": "dmy",
        "op": "add_months",
        "amount": 6,
        "holidays": [],
        "count": 0,
        "label": "LA-6187",
        "tenant": "Brightline Analytics",
        "unit": "Suite 405",
    },
    {
        "id": "ho-billing-annual-cycle",
        "tier": "realistic",
        "template": "billing",
        "anchor": "2027-06-30",
        "style": "long",
        "op": "add_months",
        "amount": 12,
        "holidays": [],
        "count": 0,
        "label": "ACCT-33017",
        "vendor": "Lumen Park",
        "domain": "lumenpark",
        "count_word": "zero",
    },
    {
        "id": "ho-billing-quarterly-clamp",
        "tier": "adversarial",
        "template": "billing",
        "anchor": "2027-11-30",
        "style": "iso",
        "op": "add_months",
        "amount": 3,
        "holidays": [],
        "count": 0,
        "label": "INV-90255",
        "vendor": "Sable Ridge",
        "domain": "sableridge",
        "count_word": "zero",
    },
    {
        "id": "ho-termination-holiday-block",
        "tier": "adversarial",
        "template": "termination",
        "anchor": "2027-12-20",
        "style": "long",
        "op": "sub_business_days",
        "amount": 10,
        "holidays": ["2027-12-24", "2027-12-27"],
        "count": 0,
        "label": "SR-7719",
    },
    {
        "id": "ho-termination-year-end",
        "tier": "adversarial",
        "template": "termination",
        "anchor": "2028-01-04",
        "style": "iso",
        "op": "sub_business_days",
        "amount": 5,
        "holidays": ["2028-01-03"],
        "count": 0,
        "label": "SR-8091",
    },
    {
        "id": "ho-cure-30-day-period",
        "tier": "realistic",
        "template": "cure",
        "anchor": "2027-01-31",
        "style": "long",
        "op": "add_days",
        "amount": 30,
        "holidays": [],
        "count": 0,
        "label": "INV-71620",
        "domain": "northgate",
    },
    {
        "id": "ho-cure-crosses-year",
        "tier": "realistic",
        "template": "cure",
        "anchor": "2027-12-22",
        "style": "dmy",
        "op": "add_days",
        "amount": 15,
        "holidays": [],
        "count": 0,
        "label": "INV-74018",
        "domain": "brightwater",
    },
    {
        "id": "ho-project-two-week-cadence",
        "tier": "realistic",
        "template": "project",
        "anchor": "2027-04-05",
        "style": "long",
        "op": "recurring_dates",
        "amount": 14,
        "holidays": [],
        "count": 6,
        "label": "PRJ-TALLOW",
        "client": "Harbor Point Realty",
        "item": "progress review",
        "count_word": "six",
        "closer": "Reviews move to the launch gate after the last one.",
    },
    {
        "id": "ho-project-weekly-cadence",
        "tier": "realistic",
        "template": "project",
        "anchor": "2027-10-01",
        "style": "iso",
        "op": "recurring_dates",
        "amount": 7,
        "holidays": [],
        "count": 9,
        "label": "PRJ-BRAMBLE",
        "client": "Lakeseed Co-op",
        "item": "build demo",
        "count_word": "nine",
        "closer": "No demo is scheduled on the kickoff day itself.",
    },
    {
        "id": "ho-billing-30-day-drafts",
        "tier": "realistic",
        "template": "billing",
        "anchor": "2027-06-01",
        "style": "long",
        "op": "recurring_dates",
        "amount": 30,
        "holidays": [],
        "count": 12,
        "label": "ACCT-51884",
        "vendor": "Copperline",
        "domain": "copperline",
        "count_word": "twelve",
    },
    {
        "id": "ho-billing-90-day-drafts",
        "tier": "adversarial",
        "template": "billing",
        "anchor": "2027-02-15",
        "style": "iso",
        "op": "recurring_dates",
        "amount": 90,
        "holidays": [],
        "count": 4,
        "label": "ACCT-60205",
        "vendor": "Granite Peak",
        "domain": "granitepeak",
        "count_word": "four",
    },
]


DEV_IDS: set[str] = set()


def generate_cases(split: str) -> list[dict]:
    if split != "heldout":
        raise ValueError(
            "this generator only emits the heldout split; dev.jsonl is hand-built"
        )
    cases: list[dict] = []
    for record in RECORDS:
        text = _input(record)
        cases.append(
            {
                "id": record["id"],
                "input": text,
                "expected": _resolve(record),
            }
        )
    return cases


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["heldout"], default="heldout")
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
