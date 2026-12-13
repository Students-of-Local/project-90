#!/usr/bin/env python3
"""Deterministic heldout generator for the media-triage Project 90 skill.

It draws new synthetic receipt, invoice, screenshot, chart and photo files, writes
their caption/transcript sidecars, then builds each case input from its own record
(caption, designed label, designed confidence) and computes the expected card with
its own matching rules. It never imports or runs the skill or its checker, and it
never calls a model server, so the heldout split stays blind and hermetic.
"""

from __future__ import annotations

import argparse
import json
import re
import wave
from pathlib import Path

from PIL import Image, ImageDraw

SEED = 20261213
OUT = Path(__file__).resolve().parents[2] / "skills/media-triage/evals/heldout.jsonl"
FIXTURES = Path("/tmp/p90-media-triage-heldout")
LABELS = ["receipt", "invoice", "screenshot", "chart", "photo"]


def save(image: Image.Image, name: str, caption: str) -> None:
    image.save(FIXTURES / name)
    (FIXTURES / (name + ".txt")).write_text(caption + "\n", encoding="utf-8")


def receipt(name: str, merchant: str, total: str) -> None:
    image = Image.new("RGB", (500, 680), "white")
    draw = ImageDraw.Draw(image)
    draw.text((26, 24), merchant.upper(), fill="black")
    draw.text((26, 60), "RECEIPT", fill="black")
    for index, line in enumerate(
        ["Item one ....... $12.00", "Item two ....... $24.00", "Item three ..... $9.00"]
    ):
        draw.text((26, 120 + index * 32), line, fill="black")
    draw.text((26, 250), f"TOTAL {total}", fill="black")
    draw.text((26, 290), "PAID BY CARD", fill="black")
    save(image, name, f"{merchant} receipt total {total} paid by card")


def invoice(name: str, merchant: str, due: str) -> None:
    image = Image.new("RGB", (600, 500), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 24), "INVOICE", fill="black")
    draw.text((30, 64), merchant, fill="black")
    draw.text((30, 104), "Bill To: Cedar Valley Schools", fill="black")
    draw.text((30, 170), f"AMOUNT DUE: {due}", fill="black")
    draw.text((30, 214), "Payment terms: Net 30", fill="black")
    save(image, name, f"{merchant} invoice amount due {due} payment terms net 30")


def screenshot(name: str, detail: str) -> None:
    image = Image.new("RGB", (720, 450), (240, 240, 240))
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, 720, 46], fill=(55, 55, 55))
    draw.text((16, 15), "File   Edit   View", fill="white")
    draw.rectangle([40, 80, 360, 250], fill="white", outline=(140, 140, 140))
    draw.text((60, 100), detail, fill="black")
    draw.rectangle([520, 310, 680, 360], fill=(0, 118, 214))
    draw.text((556, 328), "Apply", fill="white")
    save(image, name, f"screenshot of {detail}")


def chart(name: str, detail: str) -> None:
    image = Image.new("RGB", (620, 420), "white")
    draw = ImageDraw.Draw(image)
    draw.line([(64, 350), (580, 350)], fill="black", width=2)
    draw.line([(64, 40), (64, 350)], fill="black", width=2)
    for index, height in enumerate([70, 130, 210, 160, 280]):
        x = 96 + index * 94
        draw.rectangle([x, 350 - height, x + 54, 350], fill=(40, 96, 150))
    draw.text((210, 372), detail.upper(), fill="black")
    save(image, name, f"bar chart of {detail}")


def photo(name: str, detail: str) -> None:
    image = Image.new("RGB", (620, 420), "white")
    draw = ImageDraw.Draw(image)
    for y in range(420):
        draw.line(
            [(0, y), (620, y)],
            fill=(118 + int(y * 0.17), 160 + int(y * 0.13), 215 - int(y * 0.08)),
        )
    draw.ellipse([440, 46, 536, 142], fill=(255, 214, 88))
    draw.polygon([(0, 420), (190, 235), (380, 420)], fill=(66, 104, 66))
    draw.polygon([(240, 420), (430, 268), (620, 420)], fill=(48, 88, 48))
    save(image, name, f"photograph of {detail}")


def audio(name: str, transcript: str) -> None:
    with wave.open(str(FIXTURES / name), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * 1600)
    (FIXTURES / (name + ".txt")).write_text(transcript + "\n", encoding="utf-8")


SYNONYMS = {
    "receipt": ("receipt", "receipts"),
    "invoice": ("invoice", "invoices"),
    "screenshot": ("screenshot", "screenshots", "screen capture"),
    "chart": ("chart", "charts", "graph", "graphs", "plot"),
    "photo": ("photo", "photos", "photograph", "picture"),
}
AMOUNT_RE = re.compile(
    r"\b(over|above|more than|greater than|at least|under|below|less than|up to)\s*\$?\s*(\d+(?:\.\d+)?)",
    re.I,
)
TOTAL_RE = re.compile(
    r"\b(?:total|amount|due|subtotal|paid)\b[^0-9$]{0,24}\$?\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)",
    re.I,
)
DOLLAR_RE = re.compile(r"\$\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)")


def requested(intent: str) -> set[str]:
    low = intent.casefold()
    asked = {
        label
        for label in LABELS
        if any(
            re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", low)
            for term in SYNONYMS[label]
        )
    }
    return asked or set(LABELS)


def amount_of(caption: str) -> float | None:
    for pattern in (TOTAL_RE, DOLLAR_RE):
        match = pattern.search(caption)
        if match:
            return float(match.group(1).replace(",", ""))
    return None


def matches(
    intent: str, label: str, confidence: float, minimum: float, caption: str
) -> bool:
    if label not in requested(intent) or confidence < minimum:
        return False
    rule = AMOUNT_RE.search(intent)
    if rule and label in {"receipt", "invoice"}:
        amount = amount_of(caption)
        if amount is None:
            return False
        op, limit = rule.group(1).lower(), float(rule.group(2))
        if op in {"over", "above", "more than", "greater than"}:
            return amount > limit
        if op == "at least":
            return amount >= limit
        if op == "up to":
            return amount <= limit
        return amount < limit
    return True


# (id, intent, min_confidence, [(file name, kind, detail, label, confidence)])
CASES = [
    (
        "held-receipt-over-50",
        "find receipts over $50",
        0.5,
        [
            (
                "harbor_receipt.png",
                "receipt",
                ("Harbor Hardware", "$54.25"),
                "receipt",
                0.93,
            ),
            (
                "pharmacy_receipt.png",
                "receipt",
                ("Kite Pharmacy", "$9.80"),
                "receipt",
                0.88,
            ),
        ],
    ),
    (
        "held-invoice-at-least-500",
        "find invoices at least $500",
        0.5,
        [
            (
                "rivet_invoice.png",
                "invoice",
                ("Rivet & Rail", "$740.00"),
                "invoice",
                0.71,
            ),
            (
                "nursery_invoice.png",
                "invoice",
                ("Sunfield Nursery", "$120.00"),
                "invoice",
                0.66,
            ),
        ],
    ),
    (
        "held-screenshot-mail",
        "find screenshots",
        0.5,
        [
            (
                "mail_window.png",
                "screenshot",
                ("a mail window with an Inbox list",),
                "screenshot",
                0.97,
            ),
        ],
    ),
    (
        "held-terminal-not-chart",
        "find charts",
        0.5,
        [
            (
                "terminal_error.png",
                "screenshot",
                ("a terminal with a build error",),
                "screenshot",
                0.95,
            ),
        ],
    ),
    (
        "held-line-graph",
        "find charts and graphs",
        0.5,
        [
            (
                "revenue_line.png",
                "chart",
                ("weekly revenue with a rising trend",),
                "chart",
                0.94,
            ),
        ],
    ),
    (
        "held-chart-not-photo",
        "find photos",
        0.5,
        [
            ("survey_bars.png", "chart", ("survey responses",), "chart", 0.92),
        ],
    ),
    (
        "held-photo-lake",
        "find photos",
        0.5,
        [
            (
                "lake_sunrise.png",
                "photo",
                ("a mountain lake at sunrise",),
                "photo",
                0.96,
            ),
        ],
    ),
    (
        "held-photo-below-min",
        "find photos",
        0.9,
        [
            (
                "red_bicycle.png",
                "photo",
                ("a red bicycle against a wall",),
                "photo",
                0.55,
            ),
        ],
    ),
    (
        "held-voicemail-receipt",
        "find receipts over $50",
        0.5,
        [
            (
                "parts_voicemail.wav",
                "audio",
                (
                    "voicemail transcript: the receipt total is $72.15 for the parts order",
                ),
                "receipt",
                0.84,
            ),
        ],
    ),
    (
        "held-voicemail-invoice",
        "find invoices under $400",
        0.5,
        [
            (
                "vendor_voicemail.wav",
                "audio",
                ("voicemail transcript: please review the invoice amount due $310.00",),
                "invoice",
                0.62,
            ),
        ],
    ),
    (
        "held-invoice-and-chart",
        "find invoices and charts",
        0.8,
        [
            (
                "cascade_invoice.png",
                "invoice",
                ("Cascade Office Supply", "$210.00"),
                "invoice",
                0.73,
            ),
            ("quarter_chart.png", "chart", ("quarterly profit",), "chart", 0.91),
        ],
    ),
    (
        "held-receipts-under-25",
        "find receipts under $25",
        0.5,
        [
            (
                "cafe_receipt.png",
                "receipt",
                ("Bluebird Diner", "$18.50"),
                "receipt",
                0.90,
            ),
            (
                "party_receipt.png",
                "receipt",
                ("Party Store", "$95.00"),
                "receipt",
                0.91,
            ),
        ],
    ),
    (
        "held-any-file",
        "find any file in the folder",
        0.5,
        [
            (
                "garden_receipt.png",
                "receipt",
                ("Garden Center", "$31.00"),
                "receipt",
                0.86,
            ),
            ("budget_chart.png", "chart", ("monthly budget",), "chart", 0.90),
            ("desk_photo.png", "photo", ("a wooden desk by a window",), "photo", 0.42),
        ],
    ),
    (
        "held-spreadsheet-and-chart",
        "find charts",
        0.5,
        [
            (
                "spreadsheet_window.png",
                "screenshot",
                ("a spreadsheet with a chart",),
                "screenshot",
                0.77,
            ),
            ("profit_chart.png", "chart", ("quarterly profit",), "chart", 0.93),
        ],
    ),
    (
        "held-screenshot-tutorial",
        "find screenshots",
        0.7,
        [
            (
                "tutorial_step.png",
                "screenshot",
                ("a tutorial window with a Next button",),
                "screenshot",
                0.89,
            ),
        ],
    ),
    (
        "held-mixed-high-min",
        "find invoices and receipts",
        0.6,
        [
            ("tool_invoice.png", "invoice", ("Tool Supply", "$48.00"), "invoice", 0.58),
            (
                "lunch_receipt.png",
                "receipt",
                ("Lunch Counter", "$14.20"),
                "receipt",
                0.94,
            ),
        ],
    ),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(OUT))
    args = parser.parse_args()
    out = Path(args.out)
    FIXTURES.mkdir(parents=True, exist_ok=True)

    rows = []
    for case_id, intent, minimum, files in CASES:
        items = []
        evidence = {}
        for record in files:
            name, kind = record[0], record[1]
            if kind == "receipt":
                merchant, total = record[2]
                receipt(name, merchant, total)
                caption = f"{merchant} receipt total {total} paid by card"
            elif kind == "invoice":
                merchant, due = record[2]
                invoice(name, merchant, due)
                caption = f"{merchant} invoice amount due {due} payment terms net 30"
            elif kind == "screenshot":
                detail = record[2][0]
                screenshot(name, detail)
                caption = f"screenshot of {detail}"
            elif kind == "chart":
                detail = record[2][0]
                chart(name, detail)
                caption = f"bar chart of {detail}"
            elif kind == "photo":
                detail = record[2][0]
                photo(name, detail)
                caption = f"photograph of {detail}"
            else:
                transcript = record[2][0]
                audio(name, transcript)
                caption = transcript
            label, confidence = record[3], record[4]
            others = [v for v in LABELS if v != label]
            probabilities = {label: confidence}
            share = round((1.0 - confidence) / len(others), 4)
            for other in others:
                probabilities[other] = share
            evidence[str(FIXTURES / name)] = {
                "caption": caption,
                "label": label,
                "confidence": confidence,
                "probabilities": probabilities,
            }
            items.append(
                {
                    "file": str(FIXTURES / name),
                    "label": label,
                    "confidence": confidence,
                    "reason": caption,
                    "match": matches(intent, label, confidence, minimum, caption),
                }
            )
        request = {
            "files": [str(FIXTURES / record[0]) for record in files],
            "intent": intent,
            "labels": LABELS,
            "min_confidence": minimum,
            "evidence": evidence,
        }
        rows.append(
            {
                "id": case_id,
                "input": json.dumps(request, ensure_ascii=False),
                "expected": {"items": items, "count": len(items)},
            }
        )

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} heldout cases to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
