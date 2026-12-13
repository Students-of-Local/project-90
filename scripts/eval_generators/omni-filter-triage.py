#!/usr/bin/env python3
"""Deterministic heldout generator for the omni-filter-triage Project 90 skill.

It builds a structured record and a search query, renders the ITEM text from that record,
then projects the record onto the 7-field triage card with its own rules. It never imports
or runs the skill, its checker, or the dev cases.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path

SEED = 20261213
CASE_COUNT = 20

AUDIO_TYPES = {
    "audio",
    "mp3",
    "wav",
    "m4a",
    "voicemail",
    "call",
    "podcast",
    "transcript",
}
IMAGE_TYPES = {"image", "jpg", "jpeg", "png", "heic", "photo", "scan", "screenshot"}
TABLE_TYPES = {"csv", "xlsx", "tsv", "sheet", "spreadsheet"}
SKIP_TYPES = {"spam", "duplicate", "telemetry", "corrupt", "malware", "system"}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(
    r"(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}\b"
)
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
ADDRESS_RE = re.compile(
    r"\b\d{1,6}\s+[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3}\s+"
    r"(?:street|st|avenue|ave|road|rd|lane|ln|drive|dr|boulevard|blvd|court|ct|way|place|pl)\b",
    re.IGNORECASE,
)

URGENT = (
    "urgent",
    "asap",
    "overdue",
    "past due",
    "final notice",
    "escalate",
    "deadline today",
    "due today",
)
LOW = ("low priority", "fyi", "newsletter", "digest", "promo", "marketing", "telemetry")
OCR = (
    "scanned",
    "scan",
    "handwritten",
    "no text layer",
    "image-only",
    "photo of",
    "fax",
)

FIRST = [
    "Dana",
    "Miles",
    "Priya",
    "Owen",
    "Hannah",
    "Rafael",
    "Keiko",
    "Tobias",
    "Camille",
    "Devon",
]
LAST = [
    "Mercer",
    "Okafor",
    "Lindqvist",
    "Castillo",
    "Yoo",
    "Barrett",
    "Salinas",
    "Kessler",
    "Laurent",
    "Haddad",
]
COMPANIES = [
    "Crestline Freight",
    "Northstar Tools",
    "Harborline Robotics",
    "Summit Rail Systems",
    "Oakridge Cold Storage",
    "Verdant Packaging",
    "Bluewater Marine",
    "Ironclad Foundry",
    "Lumenforge Optics",
    "Redwood Civic Labs",
]
DOMAINS = [
    "crestline.example",
    "northstartools.example",
    "harborline.example",
    "summitrail.example",
]
TAGS = [
    "invoice",
    "receipt",
    "inventory",
    "onboarding",
    "legal",
    "facility",
    "finance",
    "payroll",
    "shipment",
]
PHRASES = [
    "wire transfer",
    "purchase order",
    "lease agreement",
    "water damage",
    "safety incident",
    "tax invoice",
    "vendor contract",
    "background check",
    "shipping label",
    "expense report",
    "parking permit",
    "safety training",
]
STREETS = ["Maple Street", "Cedar Avenue", "Harbor Road", "Willow Lane", "Summit Drive"]
CITIES = ["Springfield", "Portland", "Raleigh", "Madison", "Tampa"]


def _word(text: str, token: str) -> bool:
    return (
        re.search(r"(?<![a-z0-9])" + re.escape(token) + r"(?![a-z0-9])", text)
        is not None
    )


def _pii(values: list[str]) -> bool:
    text = " ".join(values)
    if (
        EMAIL_RE.search(text)
        or PHONE_RE.search(text)
        or SSN_RE.search(text)
        or ADDRESS_RE.search(text)
    ):
        return True
    lowered = text.casefold()
    if _word(lowered, "ssn") or _word(lowered, "dob"):
        return True
    return any(
        marker in lowered for marker in ("passport", "date of birth", "card ending")
    )


def card(record: dict[str, str], query: str) -> dict:
    """The 7-field triage card for one record, computed from the record alone."""
    item_type = record["type"].lower()
    if item_type in SKIP_TYPES:
        route = "skip"
    elif item_type in AUDIO_TYPES:
        route = "audio"
    elif item_type in IMAGE_TYPES:
        route = "image"
    elif item_type in TABLE_TYPES:
        route = "table"
    else:
        route = "document"

    if query.lower().startswith("tag:"):
        term = query[4:].strip()
        tags = [
            tag.strip().lower()
            for tag in record.get("tags", "").split(",")
            if tag.strip()
        ]
        matched = term.lower() in tags
        reason = term
    else:
        term = query.strip().strip('"')
        haystack = " ".join(
            record.get(key, "")
            for key in (
                "title",
                "body",
                "transcript",
                "description",
                "tags",
                "filename",
            )
        ).casefold()
        matched = term.casefold() in haystack
        reason = term
    values = list(record.values())
    blob = " ".join(values).casefold()

    if any(marker in blob for marker in URGENT):
        priority = "urgent"
    elif route == "skip" or any(marker in blob for marker in LOW):
        priority = "low"
    else:
        priority = "normal"

    needs_ocr = (
        False
        if route == "skip"
        else (route == "image" or any(marker in blob for marker in OCR))
    )

    if route == "skip" or not matched:
        action = "archive"
    elif priority == "urgent":
        action = "escalate"
    elif needs_ocr or route in {"audio", "table"}:
        action = "extract"
    else:
        action = "keep"

    return {
        "modality_route": route,
        "priority": priority,
        "action": action,
        "needs_ocr": needs_ocr,
        "contains_pii": _pii(values),
        "matches_query": matched,
        "match_reason": reason if matched else "",
    }


def render(record: dict[str, str], query: str) -> str:
    lines = [f"QUERY: {query}", "ITEM:"]
    for key in (
        "id",
        "type",
        "from",
        "filename",
        "tags",
        "title",
        "body",
        "transcript",
        "description",
        "flags",
    ):
        if record.get(key):
            lines.append(f"{key}: {record[key]}")
    return "\n".join(lines)


def _person(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def _email(rng: random.Random) -> str:
    return f"{rng.choice(FIRST).lower()}@{rng.choice(DOMAINS)}"


def _phone(rng: random.Random) -> str:
    return f"{rng.choice(['206', '312', '303', '404', '512', '612'])}-555-{rng.randint(100, 199):04d}"


def _address(rng: random.Random) -> str:
    return f"{rng.randint(100, 9900)} {rng.choice(STREETS)}, {rng.choice(CITIES)}"


def build(seed: int, count: int) -> list[dict]:
    rng = random.Random(seed)
    rows: list[dict] = []

    def add(kind: str, record: dict[str, str], query: str) -> None:
        record = {key: value for key, value in record.items() if value}
        expected = card(record, query)
        rows.append(
            {
                "id": f"heldout-{len(rows) + 1:02d}-{kind}",
                "input": render(record, query),
                "expected": expected,
            }
        )

    add(
        "audio-match",
        {
            "id": f"call-{rng.randint(1000, 9999)}",
            "type": rng.choice(["audio", "voicemail", "transcript"]),
            "source": "voicemail",
            "transcript": f"Hi, this is {_person(rng)}. Please call me back at {_phone(rng)} about the {PHRASES[0]} approval.",
            "flags": "none",
        },
        f'"{PHRASES[0]}"',
    )
    add(
        "audio-urgent",
        {
            "id": f"call-{rng.randint(1000, 9999)}",
            "type": "audio",
            "transcript": f"Customer reports a {PHRASES[4]} at dock 3. This is urgent, please respond asap.",
            "flags": "none",
        },
        f'"{PHRASES[4]}"',
    )
    add(
        "audio-no-match",
        {
            "id": f"call-{rng.randint(1000, 9999)}",
            "type": "audio",
            "transcript": f"Reminder that the {PHRASES[7]} interview is scheduled for Tuesday at 10am.",
            "flags": "none",
        },
        f'"{PHRASES[1]}"',
    )
    add(
        "image-tag",
        {
            "id": f"img-{rng.randint(1000, 9999)}",
            "type": rng.choice(["image", "photo", "heic"]),
            "filename": f"IMG_{rng.randint(1000, 9999)}.heic",
            "tags": f"{TAGS[1]}, expense",
            "description": f"photo of a paper {TAGS[1]} from {rng.choice(COMPANIES)}, total {rng.randint(10, 400)}.{rng.randint(10, 99)}",
            "flags": "none",
        },
        f"tag:{TAGS[1]}",
    )
    add(
        "image-urgent",
        {
            "id": f"img-{rng.randint(1000, 9999)}",
            "type": "photo",
            "filename": f"IMG_{rng.randint(1000, 9999)}.jpg",
            "tags": f"{TAGS[5]}, incident",
            "description": f"photo of {PHRASES[3]} under the break room sink",
            "flags": "urgent",
        },
        f'"{PHRASES[3]}"',
    )
    add(
        "image-no-match",
        {
            "id": f"img-{rng.randint(1000, 9999)}",
            "type": "image",
            "filename": f"IMG_{rng.randint(1000, 9999)}.png",
            "tags": "marketing, event",
            "description": "group photo from the company picnic",
            "flags": "none",
        },
        f'"{PHRASES[1]}"',
    )
    add(
        "document-urgent",
        {
            "id": f"eml-{rng.randint(1000, 9999)}",
            "type": "email",
            "from": f"{_person(rng)} <{_email(rng)}>",
            "tags": f"{TAGS[6]}, approval",
            "title": f"{PHRASES[1]} {rng.randint(1000, 9999)} ready for signoff",
            "body": f"The {PHRASES[1]} needs your signature by 5pm today. This is urgent.",
            "flags": "urgent",
        },
        f'"{PHRASES[1]}"',
    )
    add(
        "document-newsletter",
        {
            "id": f"eml-{rng.randint(1000, 9999)}",
            "type": "email",
            "from": f"Ops Roundup <roundup@{rng.choice(DOMAINS)}>",
            "tags": "newsletter, digest",
            "title": f"quarterly digest for {rng.choice(['operations', 'warehouse', 'finance'])}",
            "body": "This quarter: new dock schedule, safety awards, and spend highlights.",
            "flags": "newsletter",
        },
        '"quarterly digest"',
    )
    add(
        "document-scanned",
        {
            "id": f"doc-{rng.randint(1000, 9999)}",
            "type": "pdf",
            "filename": f"scan_{rng.randint(1000, 9999)}.pdf",
            "tags": f"{TAGS[4]}, {rng.choice(['lease', 'permit', 'contract'])}",
            "title": f"scanned {PHRASES[2]}",
            "body": "image-only scan with no text layer.",
            "flags": "none",
        },
        f'"{PHRASES[2]}"',
    )
    add(
        "document-no-match",
        {
            "id": f"eml-{rng.randint(1000, 9999)}",
            "type": "email",
            "from": f"{rng.choice(['Events', 'Travel Desk', 'Facilities'])} <{_email(rng)}>",
            "tags": "events, invite",
            "title": "Holiday party rsvp",
            "body": f"Join us Friday at 6pm in the atrium. Please rsvp or call {_phone(rng)}.",
            "flags": "none",
        },
        f'"{PHRASES[0]}"',
    )
    add(
        "document-address",
        {
            "id": f"doc-{rng.randint(1000, 9999)}",
            "type": "pdf",
            "filename": f"onboarding_{rng.randint(1000, 9999)}.pdf",
            "tags": f"{TAGS[3]}, hr",
            "title": "New hire onboarding checklist",
            "body": f"Ship welcome kit to {_address(rng)}. Call {_phone(rng)} with questions.",
            "flags": "none",
        },
        f"tag:{TAGS[3]}",
    )
    add(
        "table-tag",
        {
            "id": f"file-{rng.randint(1000, 9999)}",
            "type": rng.choice(["csv", "xlsx", "tsv"]),
            "filename": f"q4_{TAGS[2]}_counts.csv",
            "tags": f"{TAGS[2]}, warehouse",
            "title": f"Q4 {TAGS[2]} counts",
            "flags": "none",
        },
        f"tag:{TAGS[2]}",
    )
    add(
        "table-low",
        {
            "id": f"file-{rng.randint(1000, 9999)}",
            "type": "xlsx",
            "filename": f"{PHRASES[9].replace(' ', '_')}.xlsx",
            "tags": f"{TAGS[6]}, monthly",
            "title": f"monthly {PHRASES[9]} for the finance team",
            "body": "FYI summary for the finance team, low priority.",
            "flags": "fyi",
        },
        f'"{PHRASES[9]}"',
    )
    add(
        "skip-spam",
        {
            "id": f"msg-{rng.randint(1000, 9999)}",
            "type": "spam",
            "from": "Lucky Draw Team",
            "tags": "promo",
            "title": "You won a gift card",
            "body": "Claim your prize now.",
            "flags": "none",
        },
        f"tag:{TAGS[0]}",
    )
    add(
        "skip-telemetry",
        {
            "id": f"sys-{rng.randint(1000, 9999)}",
            "type": "telemetry",
            "source": "agent",
            "tags": "telemetry",
            "title": f"nightly {PHRASES[11]} report",
            "body": f"automated {PHRASES[11]} job finished with status ok.",
            "flags": "none",
        },
        f'"{PHRASES[11]}"',
    )
    add(
        "skip-duplicate",
        {
            "id": f"dup-{rng.randint(1000, 9999)}",
            "type": "duplicate",
            "from": f"Billing <billing@{rng.choice(DOMAINS)}>",
            "tags": f"{TAGS[0]}, {TAGS[6]}",
            "title": f"duplicate copy of {PHRASES[5]}",
            "body": "This message duplicates an earlier thread.",
            "flags": "none",
        },
        f"tag:{TAGS[0]}",
    )
    add(
        "image-scan",
        {
            "id": f"scan-{rng.randint(1000, 9999)}",
            "type": rng.choice(["scan", "screenshot"]),
            "filename": f"scan_{rng.randint(1000, 9999)}.png",
            "tags": f"{TAGS[7]}, signed",
            "title": f"{PHRASES[1]} signature page",
            "description": "scanned page with a handwritten signature.",
            "flags": "none",
        },
        f"tag:{TAGS[7]}",
    )
    add(
        "document-ssn",
        {
            "id": f"doc-{rng.randint(1000, 9999)}",
            "type": "pdf",
            "filename": f"{PHRASES[6].replace(' ', '_')}_{rng.randint(1000, 9999)}.pdf",
            "tags": f"{TAGS[4]}, compliance",
            "title": f"{PHRASES[6]} packet",
            "body": f"Form includes SSN {rng.randint(100, 899)}-{rng.randint(10, 99)}-{rng.randint(1000, 9999)} for the applicant.",
            "flags": "none",
        },
        f'"{PHRASES[6]}"',
    )
    add(
        "audio-low",
        {
            "id": f"call-{rng.randint(1000, 9999)}",
            "type": "audio",
            "transcript": f"FYI, the {PHRASES[8]} handoff is complete. No action needed, low priority.",
            "flags": "none",
        },
        f'"{PHRASES[8]}"',
    )
    add(
        "table-no-match",
        {
            "id": f"file-{rng.randint(1000, 9999)}",
            "type": "csv",
            "filename": f"{TAGS[2]}_{rng.randint(1000, 9999)}.csv",
            "tags": f"{TAGS[2]}, warehouse",
            "title": "monthly count sheet",
            "flags": "none",
        },
        f'"{PHRASES[2]}"',
    )

    assert len(rows) == CASE_COUNT
    assert len({row["id"] for row in rows}) == len(rows)
    assert len({row["input"] for row in rows}) == len(rows)
    return rows[:count]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=None)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--count", type=int, default=CASE_COUNT)
    args = parser.parse_args()
    out = (
        Path(args.out)
        if args.out
        else Path(__file__).resolve().parents[2]
        / "skills"
        / "omni-filter-triage"
        / "evals"
        / "heldout.jsonl"
    )
    rows = build(args.seed, args.count)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} heldout cases to {out}")


if __name__ == "__main__":
    main()
