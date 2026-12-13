#!/usr/bin/env python3
"""Deterministic heldout generator for the d1-audio-image-router Project 90 skill.

Each case is a source record: an intake label, a file name, a tag list, and the text a
person or device wrote down. The generator renders the FILTER and ITEM text from that
record and projects the routing card with its own local rules. It never imports or runs
the skill, its checker, or its dev cases.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SEED = 20261213
CASE_COUNT = 20

AUDIO_EXT = {
    "wav",
    "mp3",
    "m4a",
    "ogg",
    "flac",
    "aac",
    "amr",
    "opus",
    "wma",
}
IMAGE_EXT = {
    "jpg",
    "jpeg",
    "png",
    "heic",
    "heif",
    "webp",
    "gif",
    "bmp",
    "tif",
    "tiff",
    "avif",
}

AUDIO_TYPES = {"voicemail", "voice_memo", "call_recording", "meeting_snippet"}
IMAGE_TYPES = {
    "receipt_photo",
    "scanned_invoice",
    "chart_screenshot",
    "shipping_label",
    "whiteboard_photo",
}

SOURCE_RULES = (
    ("voicemail", ("voicemail", "missed call message")),
    ("voice_memo", ("voice memo", "voice note")),
    ("call_recording", ("call recording", "recorded call")),
    ("meeting_snippet", ("meeting clip", "meeting audio", "standup clip")),
    ("receipt_photo", ("receipt",)),
    ("scanned_invoice", ("invoice",)),
    ("chart_screenshot", ("chart", "graph screenshot", "dashboard")),
    (
        "shipping_label",
        ("shipping label", "packing label", "mailing label", "barcode label"),
    ),
    ("whiteboard_photo", ("whiteboard",)),
    ("spreadsheet", ("spreadsheet", "excel", "csv export")),
    ("email", ("email", "outlook", "gmail")),
)

HEAD = {
    "voicemail": "LFM3-Omni-2B",
    "voice_memo": "LFM3-Omni-2B",
    "call_recording": "LFM3-Omni-2B",
    "meeting_snippet": "LFM3-Omni-2B",
    "receipt_photo": "LFM3-VL-2B",
    "scanned_invoice": "LFM3-VL-2B",
    "chart_screenshot": "LFM3-VL-2B",
    "shipping_label": "LFM3-VL-2B",
    "whiteboard_photo": "LFM3-VL-2B",
}

EXTRACT = {
    "voicemail": "voicemail-triage-json",
    "voice_memo": "voice-memo-actions",
    "call_recording": "voice-crm-call-log",
    "meeting_snippet": "meeting-clip-decisions",
    "receipt_photo": "receipt-photo-extract",
    "scanned_invoice": "invoice-extract",
    "chart_screenshot": "chart-screenshot-csv",
    "shipping_label": "shipping-tracking-extract",
    "whiteboard_photo": "whiteboard-to-mermaid",
    "spreadsheet": "csv-table-normalize",
    "email": "text-field-extract",
    "text_document": "text-field-extract",
}

URGENT = (
    "urgent",
    "asap",
    "overdue",
    "past due",
    "final notice",
    "escalate",
    "due today",
    "expires today",
    "immediately",
    "emergency",
    "p1",
)
LOW = (
    "low priority",
    "fyi",
    "newsletter",
    "digest",
    "promo",
    "marketing",
    "telemetry",
    "no rush",
)

RECORDS = [
    {
        "id": "ho-01-vm-water",
        "filter": '"water damage"',
        "file": "voicemail_1206.wav",
        "source": "voicemail",
        "from": "Luis Ortega 415-555-0142",
        "tags": "facility, incident",
        "text": "Hi, this is Luis in shipping. There is water damage under the loading dock and the pallets are wet as of this morning.",
        "flags": "none",
    },
    {
        "id": "ho-02-vm-no-match",
        "filter": "tag:delivery",
        "file": "missed_1204.mp3",
        "source": "voicemail",
        "from": "unknown caller",
        "tags": "voicemail, personal",
        "text": "Hey, it is Sam, just calling to confirm dinner on Saturday at seven.",
        "flags": "none",
    },
    {
        "id": "ho-03-memo-low",
        "filter": "tag:restock",
        "file": "voice_note_1203.m4a",
        "source": "voice note",
        "from": "self",
        "tags": "parts, shop",
        "text": "Add two boxes of gloves and a spare blade to the parts list, no rush on either.",
        "flags": "none",
    },
    {
        "id": "ho-04-call-final-notice",
        "filter": '"account balance"',
        "file": "supplier_call.ogg",
        "source": "call recording",
        "from": "Theresa Lang",
        "tags": "ap, vendor",
        "text": "This is a final notice from Larkin Metals, the account balance is past due and service stops Friday.",
        "flags": "none",
    },
    {
        "id": "ho-05-standup-no-match",
        "filter": "tag:hiring",
        "file": "standup_1205.wav",
        "source": "standup clip recording",
        "from": "engineering",
        "tags": "standup, ops",
        "text": "Three tickets closed yesterday, the deploy is on track, and the cache fix ships Thursday.",
        "flags": "none",
    },
    {
        "id": "ho-06-receipt-match",
        "filter": '"hand truck"',
        "file": "IMG_8842.jpg",
        "source": "receipt",
        "from": "Ridgeline Supply",
        "tags": "expense, tools",
        "text": "Receipt for a hand truck and two straps, subtotal 142.50, tax 11.04, total 153.54.",
        "flags": "none",
    },
    {
        "id": "ho-07-invoice-pdf-urgent",
        "filter": "tag:ap",
        "file": "INV-77120_scan.pdf",
        "source": "invoice scan",
        "from": "Larkin Metals",
        "tags": "ap, metal",
        "text": "Invoice 77120, balance past due since November, remit by wire to avoid a hold.",
        "flags": "none",
    },
    {
        "id": "ho-08-invoice-png-no-match",
        "filter": '"payroll"',
        "file": "invoice_6119.png",
        "source": "scanned invoice",
        "from": "Cedar Office",
        "tags": "ap, office",
        "text": "Scanned invoice 6119 for printer toner, total 88.20, net 30 terms.",
        "flags": "none",
    },
    {
        "id": "ho-09-chart-tag",
        "filter": "tag:quota",
        "file": "pipeline_chart.png",
        "source": "dashboard",
        "from": "revops",
        "tags": "forecast, sales",
        "text": "Bar chart of open pipeline by stage, weighted total 2.4 million, four stages shown.",
        "flags": "none",
    },
    {
        "id": "ho-10-chart-low-no-match",
        "filter": '"refunds"',
        "file": "revenue_graph.webp",
        "source": "revenue graph screenshot",
        "from": "finance",
        "tags": "revenue, monthly",
        "text": "Line graph of monthly revenue, a fyi copy for the leadership folder.",
        "flags": "none",
    },
    {
        "id": "ho-11-label-escalate",
        "filter": '"overnight"',
        "file": "packing_label_88.heic",
        "source": "packing label",
        "from": "dock 3",
        "tags": "outbound, freight",
        "text": "FedEx overnight label to Austin, 18 lb, tracking 7712 9900 4411, escalate if it misses the truck.",
        "flags": "none",
    },
    {
        "id": "ho-12-whiteboard-tag",
        "filter": "tag:retro",
        "file": "retro_board.jpg",
        "source": "whiteboard",
        "from": "team room",
        "tags": "retro, process",
        "text": "Whiteboard with three columns for keep, drop, and try, plus arrows between them.",
        "flags": "none",
    },
    {
        "id": "ho-13-email-due-today",
        "filter": '"security review"',
        "file": "vendor_review.eml",
        "source": "Gmail",
        "from": "audit@meridian.example",
        "tags": "security, vendor",
        "text": "The security review questionnaire is due today, please return the signed copy before five.",
        "flags": "urgent",
    },
    {
        "id": "ho-14-email-digest-no-match",
        "filter": "tag:invoices",
        "file": "weekly_digest.msg",
        "source": "Outlook email",
        "from": "roundup@opsec.example",
        "tags": "digest, news",
        "text": "Weekly digest of facility news and a short note about the parking garage sweep.",
        "flags": "none",
    },
    {
        "id": "ho-15-csv-tag",
        "filter": "tag:cycle-count",
        "file": "aisle_counts.csv",
        "source": "csv export",
        "from": "warehouse",
        "tags": "cycle-count, inventory",
        "text": "Aisle counts exported from the warehouse scanner after the morning walk.",
        "flags": "none",
    },
    {
        "id": "ho-16-xlsx-no-text",
        "filter": '"safety stock"',
        "file": "safety_stock.xlsx",
        "source": "spreadsheet",
        "from": "planning",
        "tags": "inventory, planning",
        "text": "none",
        "flags": "none",
    },
    {
        "id": "ho-17-note-tag",
        "filter": "tag:vendor",
        "file": "call_notes.txt",
        "source": "memo",
        "from": "desk",
        "tags": "vendor, pricing",
        "text": "Vendor call notes: ask for a volume price on the 6 inch couplings.",
        "flags": "none",
    },
    {
        "id": "ho-18-letter-promo-no-match",
        "filter": '"lease renewal"',
        "file": "tenant_letter.md",
        "source": "letter",
        "from": "property manager",
        "tags": "tenant, promo",
        "text": "A promo flyer for the winter market, no lease terms are mentioned in this letter.",
        "flags": "none",
    },
    {
        "id": "ho-19-call-emergency",
        "filter": "tag:oncall",
        "file": "oncall_1210.aac",
        "source": "call recording",
        "from": "night shift",
        "tags": "oncall, plant",
        "text": "This is an emergency, the boiler pressure alarm is going off and the night lead needs a callback immediately.",
        "flags": "none",
    },
    {
        "id": "ho-20-board-no-match",
        "filter": "tag:sprint",
        "file": "planning_board.png",
        "source": "whiteboard photo",
        "from": "war room",
        "tags": "planning, q1",
        "text": "Photo of the planning board, six sticky notes and a timeline across the bottom.",
        "flags": "none",
    },
]


def _word(text: str, phrase: str) -> bool:
    pattern = r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])"
    return re.search(pattern, text, re.IGNORECASE) is not None


def _extension(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _doc_type(record: dict[str, str]) -> str:
    source = record["source"].casefold()
    for doc_type, phrases in SOURCE_RULES:
        if any(_word(source, phrase) for phrase in phrases):
            return doc_type
    return "text_document"


def _modality(record: dict[str, str], doc_type: str) -> str:
    ext = _extension(record["file"])
    if ext in AUDIO_EXT:
        return "audio"
    if ext in IMAGE_EXT:
        return "image"
    if ext:
        return "document"
    if doc_type in AUDIO_TYPES:
        return "audio"
    if doc_type in IMAGE_TYPES:
        return "image"
    return "document"


def _filter_parts(filter_text: str) -> tuple[str, str]:
    text = filter_text.strip()
    if text.lower().startswith("tag:"):
        return "tag", text[4:].strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return "phrase", text[1:-1]
    return "phrase", text


def _matches(record: dict[str, str]) -> tuple[bool, str]:
    kind, term = _filter_parts(record["filter"])
    if kind == "tag":
        tags = [tag.strip().casefold() for tag in record["tags"].split(",")]
        return term.casefold() in tags, term
    haystack = " ".join(
        record[key] for key in ("text", "from", "subject", "tags") if key in record
    ).casefold()
    return term.casefold() in haystack, term


def _priority(record: dict[str, str]) -> str:
    haystack = " ".join(record.values()).casefold()
    if any(_word(haystack, marker) for marker in URGENT):
        return "urgent"
    if any(_word(haystack, marker) for marker in LOW):
        return "low"
    return "normal"


def _has_text(record: dict[str, str]) -> bool:
    return record["text"].strip().casefold() not in {"", "-", "none", "n/a", "na"}


def project(record: dict[str, str]) -> dict[str, object]:
    doc_type = _doc_type(record)
    matched, term = _matches(record)
    if doc_type in HEAD:
        head = HEAD[doc_type]
    elif not _has_text(record):
        head = "d1-2B"
    else:
        head = "LFM3-1.7B"
    return {
        "modality": _modality(record, doc_type),
        "head": head,
        "doc_type": doc_type,
        "matches_filter": matched,
        "extract_skill": EXTRACT[doc_type] if matched else "none",
        "priority": _priority(record),
        "reason": term if matched else record["source"],
    }


def render(record: dict[str, str]) -> str:
    lines = [
        f"FILTER: {record['filter']}",
        "ITEM:",
        f"id: {record['id']}",
        f"file: {record['file']}",
        f"source: {record['source']}",
    ]
    for key in ("from", "subject", "tags", "text", "flags"):
        if key in record:
            lines.append(f"{key}: {record[key]}")
    return "\n".join(lines)


def build(seed: int = SEED, count: int = CASE_COUNT) -> list[dict[str, object]]:
    del seed  # the record list is fixed and ordered; kept for CLI parity
    records = RECORDS[:count]
    rows: list[dict[str, object]] = []
    for record in records:
        rows.append(
            {
                "id": record["id"],
                "input": render(record),
                "expected": project(record),
            }
        )
    assert len(rows) == count
    assert len({row["id"] for row in rows}) == len(rows)
    assert len({row["input"] for row in rows}) == len(rows)
    return rows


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
        / "d1-audio-image-router"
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
