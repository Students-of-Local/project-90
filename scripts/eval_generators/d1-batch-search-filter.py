#!/usr/bin/env python3
"""Deterministic heldout generator for the d1-batch-search-filter Project 90 skill.

It builds a structured record and a search query, renders the QUERY and RECORD text from that
record, then projects the record onto the 5-field filter card with its own rules. It never
imports or runs the skill, its checker, or the dev cases.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

CASE_COUNT = 20

CATEGORY_BY_KIND = {
    "email": "email",
    "mail": "email",
    "eml": "email",
    "ticket": "ticket",
    "case": "ticket",
    "jira": "ticket",
    "zendesk": "ticket",
    "call": "call",
    "voicemail": "call",
    "audio": "call",
    "transcript": "call",
    "phone": "call",
    "image": "image",
    "photo": "image",
    "scan": "image",
    "screenshot": "image",
    "picture": "image",
    "file": "file",
    "txt": "file",
    "log": "file",
    "md": "file",
    "note": "file",
    "doc": "doc",
    "document": "doc",
    "pdf": "doc",
    "docx": "doc",
    "contract": "doc",
    "invoice": "doc",
    "statement": "doc",
}

ROUTE_ORDER = (
    (
        "support",
        (
            "bug",
            "error",
            "stack trace",
            "crash",
            "broken",
            "defect",
            "login",
            "cannot log in",
            "password reset",
            "outage",
            "timeout",
            "slow",
            "500",
            "access denied",
            "not loading",
        ),
    ),
    (
        "billing",
        (
            "invoice",
            "payment",
            "refund",
            "charge",
            "charged",
            "receipt",
            "subscription",
            "statement",
            "balance",
            "late fee",
            "wire transfer",
            "credit card",
        ),
    ),
    (
        "sales",
        (
            "quote",
            "quotation",
            "pricing",
            "demo",
            "free trial",
            "proposal",
            "order form",
            "purchase order",
            "bulk order",
            "discount",
        ),
    ),
    (
        "legal",
        (
            "contract",
            "agreement",
            "nda",
            "lease",
            "compliance",
            "subpoena",
            "terms of service",
            "trademark",
            "addendum",
            "data processing agreement",
        ),
    ),
    (
        "hr",
        (
            "candidate",
            "resume",
            "interview",
            "hiring",
            "headcount",
            "onboarding",
            "payroll",
            "benefits",
            "pto",
            "time off",
            "offer letter",
            "performance review",
            "new hire",
        ),
    ),
)
URGENT = (
    "urgent",
    "asap",
    "immediately",
    "final notice",
    "overdue",
    "past due",
    "due today",
    "deadline today",
    "expires today",
    "outage",
    "production down",
    "p1",
    "escalat",
    "breach",
)
LOW = (
    "newsletter",
    "digest",
    "fyi",
    "no action needed",
    "no action required",
    "unsubscribe",
    "marketing",
    "promo",
    "low priority",
    "for your records",
    "informational",
    "notice only",
)
REQUEST = (
    "please reply",
    "reply by",
    "please respond",
    "respond by",
    "let us know",
    "let me know",
    "please confirm",
    "confirm by",
    "please approve",
    "approval needed",
    "needs approval",
    "please sign",
    "signature required",
    "sign and return",
    "please send",
    "send us",
    "please schedule",
    "schedule a call",
    "book a time",
    "call me back",
    "please call",
    "assign this",
    "awaiting your reply",
)

SEARCH_KEYS = (
    "subject",
    "title",
    "body",
    "transcript",
    "caption",
    "description",
    "filename",
    "tags",
)


def flat(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def has_cue(text: str, cue: str) -> bool:
    """A cue matches when it starts a word, so lease never matches please."""
    return re.search(r"(?<![a-z0-9])" + re.escape(cue), text) is not None


def matches_any(text: str, cues: tuple[str, ...]) -> bool:
    return any(has_cue(text, cue) for cue in cues)


def query_term(query: str) -> str:
    text = flat(query)
    while text and text[0] in "\"'":
        text = text[1:]
    while text and text[-1] in "\"'":
        text = text[:-1]
    return text.strip()


def record_text(record: dict[str, str]) -> str:
    return flat(" ".join(record.get(key, "") for key in SEARCH_KEYS))


def project(record: dict[str, str], query: str) -> dict[str, object]:
    """The 5-field card this record and query determine, computed by the generator's own rules."""
    text = record_text(record)
    kind = flat(record.get("kind", ""))
    category = CATEGORY_BY_KIND.get(kind, "doc")
    route = "general"
    for family, cues in ROUTE_ORDER:
        if matches_any(text, cues):
            route = family
            break
    if matches_any(text, URGENT):
        priority = "urgent"
    elif matches_any(text, LOW):
        priority = "low"
    else:
        priority = "normal"
    term = query_term(query)
    return {
        "relevant": bool(term) and term in text,
        "route": route,
        "priority": priority,
        "needs_followup": matches_any(text, REQUEST),
        "category": category,
    }


def render(query: str, record: dict[str, str]) -> str:
    lines = [f"QUERY: {query}", "RECORD:"]
    lines.extend(f"{key}: {value}" for key, value in record.items())
    return "\n".join(lines)


# (case id, query with quotes, record fields in render order)
RECORDS: tuple[tuple[str, str, dict[str, str]], ...] = (
    (
        "hl-01-email-duplicate-refund",
        '"refund"',
        {
            "kind": "email",
            "source": "mail",
            "filename": "msg-3312.eml",
            "subject": "Refund for duplicate charge on order 5512",
            "body": "The card was charged twice for order 5512. Please reply with the last four digits so we can refund the extra charge.",
            "tags": "orders, customer",
        },
    ),
    (
        "hl-02-ticket-checkout-outage",
        '"checkout outage"',
        {
            "kind": "ticket",
            "source": "pagerduty",
            "filename": "inc-2091.json",
            "subject": "Checkout outage in eu-west",
            "body": "The checkout endpoint is failing for every customer in eu-west since 14:02. On-call has been paged. No action needed from the support queue.",
            "tags": "incident",
        },
    ),
    (
        "hl-03-call-payroll-budget",
        '"budget approval"',
        {
            "kind": "call",
            "source": "voicemail",
            "filename": "call-5510.txt",
            "transcript": "Hi, this is Ana in payroll. The budget approval for the new hire is sitting in your queue. Please sign and return the form by Thursday.",
        },
    ),
    (
        "hl-04-image-license-plate",
        '"license plate"',
        {
            "kind": "image",
            "source": "dock camera",
            "filename": "IMG_7781.jpg",
            "caption": "Photo of a delivery van at dock 3 with license plate 8FJ-221, rear door open.",
        },
    ),
    (
        "hl-05-doc-terms-update",
        '"terms of service"',
        {
            "kind": "doc",
            "source": "vendor portal",
            "filename": "vendor-terms-2026.pdf",
            "subject": "Updated terms of service",
            "body": "Attached are the updated terms of service from the vendor. Sent for your records.",
        },
    ),
    (
        "hl-06-file-backup-log",
        '"disk usage"',
        {
            "kind": "file",
            "source": "local disk",
            "filename": "backup-nightly.log",
            "description": "Nightly backup log for the archive volume shows disk usage at 96 percent at 03:10.",
        },
    ),
    (
        "hl-07-email-office-move",
        '"solar inverter"',
        {
            "kind": "email",
            "source": "mail",
            "filename": "msg-8804.eml",
            "subject": "Office move update for the third floor",
            "body": "The third floor team moves to the east wing next month. FYI only, no decisions are needed yet.",
            "tags": "facilities",
        },
    ),
    (
        "hl-08-ticket-seat-pricing",
        '"pricing"',
        {
            "kind": "ticket",
            "source": "salesforce",
            "filename": "ticket-6610.json",
            "subject": "Pricing request for 25 seats",
            "body": "A prospect asked for pricing on 25 seats for the analytics product. Please send the quote template to the account owner.",
        },
    ),
    (
        "hl-09-image-paid-invoice",
        '"invoice"',
        {
            "kind": "image",
            "source": "phone camera",
            "filename": "IMG_3312.heic",
            "caption": "Scan of invoice 4471 from Northwind Supply for 1,240.00 dollars, stamped paid on April 9.",
        },
    ),
    (
        "hl-10-call-lease-addendum",
        '"lease"',
        {
            "kind": "call",
            "source": "inbound call",
            "filename": "call-6620.txt",
            "transcript": "The lease addendum needs one more signature. Please have the tenant sign and return it this week.",
        },
    ),
    (
        "hl-11-email-subpoena",
        '"subpoena"',
        {
            "kind": "email",
            "source": "mail",
            "filename": "msg-4421.eml",
            "subject": "Subpoena received for account 88-221",
            "body": "Legal received a subpoena this morning. Please confirm the records hold date is in place.",
            "tags": "legal",
        },
    ),
    (
        "hl-12-doc-signed-po",
        '"purchase order"',
        {
            "kind": "doc",
            "source": "ap inbox",
            "filename": "po-8891-signed.pdf",
            "subject": "Purchase order 8891 signed",
            "body": "The purchase order is signed and attached. No action required.",
        },
    ),
    (
        "hl-13-ticket-onboarding-deadline",
        '"onboarding"',
        {
            "kind": "ticket",
            "source": "jira",
            "filename": "HR-3312.json",
            "subject": "Onboarding packet for the new hire",
            "body": "The new hire starts Monday and the onboarding packet must be signed deadline today. Please approve the access list.",
        },
    ),
    (
        "hl-14-file-stack-trace",
        '"stack trace"',
        {
            "kind": "file",
            "source": "local disk",
            "filename": "worker-error.log",
            "description": "Error log with a stack trace from the checkout worker after the deploy. Escalated to the platform team.",
        },
    ),
    (
        "hl-15-email-wire-confirmation",
        '"wire transfer"',
        {
            "kind": "email",
            "source": "bank alerts",
            "filename": "msg-1190.eml",
            "subject": "Wire transfer confirmation",
            "body": "The wire transfer of 9,800 dollars left this morning. This is an automated notification, do not reply.",
        },
    ),
    (
        "hl-16-ticket-demo-request",
        '"demo"',
        {
            "kind": "ticket",
            "source": "website form",
            "filename": "ticket-9902.json",
            "subject": "Demo request from Halden Group",
            "body": "Halden Group wants a demo of the search product for four analysts. Please book a time with their lead.",
        },
    ),
    (
        "hl-17-image-travel-receipt",
        '"receipt"',
        {
            "kind": "image",
            "source": "screenshot",
            "filename": "IMG_5521.png",
            "caption": "Screenshot of the receipt page from the travel portal, total 412.90 dollars, trip to Denver.",
        },
    ),
    (
        "hl-18-doc-review-drafts",
        '"performance review"',
        {
            "kind": "doc",
            "source": "hr folder",
            "filename": "review-drafts-q2.docx",
            "subject": "Q2 performance review drafts",
            "body": "The Q2 performance review drafts are ready for each manager. Let us know which managers still need theirs.",
        },
    ),
    (
        "hl-19-call-repair-quote",
        '"password reset"',
        {
            "kind": "call",
            "source": "support line",
            "filename": "call-7710.txt",
            "transcript": "The customer called about a cracked screen on the loaner laptop and asked for a repair quote before Friday.",
        },
    ),
    (
        "hl-20-ticket-pto-reminder",
        '"pto"',
        {
            "kind": "ticket",
            "source": "hr portal",
            "filename": "HR-8801.json",
            "subject": "PTO balance reminder",
            "body": "Your PTO balance for the quarter is 4.5 days. Sent for your records.",
        },
    ),
)


def build(count: int = CASE_COUNT) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for case_id, query, record in RECORDS:
        rows.append(
            {
                "id": case_id,
                "input": render(query, record),
                "expected": project(record, query),
            }
        )
    assert len(rows) == len(RECORDS)
    assert len({row["id"] for row in rows}) == len(rows)
    assert len({row["input"] for row in rows}) == len(rows)
    return rows[:count]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=None)
    parser.add_argument("--count", type=int, default=CASE_COUNT)
    args = parser.parse_args()
    out = (
        Path(args.out)
        if args.out
        else Path(__file__).resolve().parents[2]
        / "skills"
        / "d1-batch-search-filter"
        / "evals"
        / "heldout.jsonl"
    )
    rows = build(args.count)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} heldout cases to {out}")


if __name__ == "__main__":
    main()
