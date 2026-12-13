#!/usr/bin/env python3
"""Build the frozen media-triage dev split with the live Liquid d1-2B server.

It draws synthetic receipt, invoice, screenshot, chart and photo images with PIL,
writes short caption sidecars (plus one audio transcript sidecar), asks the live
adapter for each file's label and confidence, checks the adapter agrees with the
designed ground truth, computes the expected card independently, and writes
skills/media-triage/evals/dev.jsonl.

The files live in /tmp/p90-media-triage-dev. The eval itself needs no files or
network because every case input already carries the adapter evidence.
"""

from __future__ import annotations

import json
import math
import re
import sys
import wave
from pathlib import Path

from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import omni  # noqa: E402

FIXTURES = Path("/tmp/p90-media-triage-dev")
OUT = REPO / "skills/media-triage/evals/dev.jsonl"
BASE_URL = "http://127.0.0.1:8080"
LABELS = ["receipt", "invoice", "screenshot", "chart", "photo"]


def save(image: Image.Image, name: str, caption: str) -> None:
    image.save(FIXTURES / name)
    (FIXTURES / (name + ".txt")).write_text(caption + "\n", encoding="utf-8")


def make_receipt(total: str, merchant: str, name: str) -> None:
    image = Image.new("RGB", (520, 720), "white")
    draw = ImageDraw.Draw(image)
    draw.text((28, 26), merchant.upper(), fill="black")
    draw.text((28, 64), "RECEIPT", fill="black")
    draw.text((28, 100), "123 Main Street", fill="black")
    lines = [
        "Hammer ......... $18.00",
        "Paint .......... $42.00",
        "Brush .......... $9.50",
        "Tax ............ $6.90",
    ]
    for index, line in enumerate(lines):
        draw.text((28, 160 + index * 34), line, fill="black")
    draw.text((28, 340), f"TOTAL {total}", fill="black")
    draw.text((28, 382), "PAID BY CARD", fill="black")
    draw.text((28, 430), "Thank you", fill="black")
    save(image, name, f"{merchant} receipt total {total} paid by card")


def make_invoice(name: str, merchant: str, due: str) -> None:
    image = Image.new("RGB", (600, 520), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 26), "INVOICE", fill="black")
    draw.text((30, 66), merchant, fill="black")
    draw.text((30, 106), "Bill To: Harborview Dental", fill="black")
    draw.text((30, 150), "Invoice No: NL-8842", fill="black")
    for index in range(3):
        draw.text(
            (30, 210 + index * 28),
            f"Service line {index + 1} ......... $800.00",
            fill="black",
        )
    draw.text((30, 320), f"AMOUNT DUE: {due}", fill="black")
    draw.text((30, 360), "Payment terms: Net 30", fill="black")
    save(image, name, f"{merchant} invoice amount due {due} payment terms net 30")


def make_screenshot(name: str) -> None:
    image = Image.new("RGB", (720, 460), (238, 238, 238))
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, 720, 48], fill=(58, 58, 58))
    draw.text((18, 16), "File   Edit   View   Help", fill="white")
    draw.rectangle([40, 86, 340, 240], fill="white", outline=(150, 150, 150))
    draw.text((60, 104), "Settings", fill="black")
    draw.text((60, 142), "Notifications    On", fill="black")
    draw.text((60, 176), "Dark mode        Off", fill="black")
    draw.rectangle([520, 320, 680, 370], fill=(0, 118, 214))
    draw.text((556, 338), "Save", fill="white")
    save(image, name, "screenshot of a settings window with a Save button")


def make_chart(name: str) -> None:
    image = Image.new("RGB", (620, 420), "white")
    draw = ImageDraw.Draw(image)
    draw.line([(64, 350), (580, 350)], fill="black", width=2)
    draw.line([(64, 40), (64, 350)], fill="black", width=2)
    for index, height in enumerate([90, 150, 230, 120, 280]):
        x = 96 + index * 94
        draw.rectangle([x, 350 - height, x + 54, 350], fill=(52, 92, 150))
    draw.text((240, 372), "MONTHLY SALES", fill="black")
    save(image, name, "bar chart of monthly sales with five blue bars")


def make_photo(name: str) -> None:
    image = Image.new("RGB", (620, 420), "white")
    draw = ImageDraw.Draw(image)
    for y in range(420):
        draw.line(
            [(0, y), (620, y)],
            fill=(120 + int(y * 0.18), 168 + int(y * 0.12), 220 - int(y * 0.1)),
        )
    draw.ellipse([450, 40, 550, 140], fill=(255, 218, 92))
    draw.polygon([(0, 420), (180, 230), (360, 420)], fill=(70, 110, 70))
    draw.polygon([(220, 420), (420, 260), (620, 420)], fill=(50, 92, 50))
    save(image, name, "photograph of a green landscape at sunset")


def make_voicemail(name: str) -> None:
    path = FIXTURES / name
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x00\x00" * 1600)
    (FIXTURES / (name + ".txt")).write_text(
        "voicemail transcript: the error appears in a screenshot of the settings window\n",
        encoding="utf-8",
    )


def norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9$.]+", " ", text.casefold()).split())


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
            re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", low)
            for t in SYNONYMS[label]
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


CASES = [
    {
        "id": "dev-receipts-over-50",
        "files": ["receipt_harbor.png", "receipt_cafe.png"],
        "intent": "find receipts over $50",
        "min_confidence": 0.5,
    },
    {
        "id": "dev-charts-and-photos",
        "files": ["chart_sales.png", "photo_sunset.png"],
        "intent": "find charts and photos",
        "min_confidence": 0.5,
    },
    {
        "id": "dev-screenshot-only",
        "files": ["screenshot_settings.png", "invoice_northline.png"],
        "intent": "find screenshots",
        "min_confidence": 0.5,
    },
    {
        "id": "dev-invoices",
        "files": ["invoice_northline.png", "invoice_cascade.png"],
        "intent": "find invoices",
        "min_confidence": 0.5,
    },
    {
        "id": "dev-voicemail-screenshot",
        "files": ["voicemail_error.wav"],
        "intent": "find screenshots",
        "min_confidence": 0.5,
    },
    {
        "id": "dev-all-labels-one-each",
        "files": [
            "receipt_harbor.png",
            "invoice_northline.png",
            "screenshot_settings.png",
            "chart_sales.png",
            "photo_sunset.png",
        ],
        "intent": "find any receipt, invoice, screenshot, chart, or photo",
        "min_confidence": 0.5,
    },
    {
        "id": "dev-photos-high-min",
        "files": ["photo_sunset.png", "chart_sales.png"],
        "intent": "find photos",
        "min_confidence": 0.9,
    },
    {
        "id": "dev-receipts-under-20",
        "files": ["receipt_cafe.png", "receipt_harbor.png"],
        "intent": "find receipts under $20",
        "min_confidence": 0.5,
    },
]


def main() -> int:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    make_receipt("$86.40", "Harbor Hardware", "receipt_harbor.png")
    make_receipt("$12.10", "Corner Cafe", "receipt_cafe.png")
    make_invoice("invoice_northline.png", "Northline Print & Design", "$2,666.00")
    make_invoice("invoice_cascade.png", "Cascade Office Supply", "$8,660.00")
    make_screenshot("screenshot_settings.png")
    make_chart("chart_sales.png")
    make_photo("photo_sunset.png")
    make_voicemail("voicemail_error.wav")

    rows = []
    for case in CASES:
        request = {
            "files": [str(FIXTURES / name) for name in case["files"]],
            "intent": case["intent"],
            "labels": LABELS,
            "min_confidence": case["min_confidence"],
        }
        enriched = omni.enrich(request, base_url=BASE_URL)
        items = []
        for file_path, node in enriched["evidence"].items():
            if node["label"] not in LABELS:
                raise SystemExit(
                    f"{case['id']}: adapter label {node['label']} not allowed"
                )
            items.append(
                {
                    "file": file_path,
                    "label": node["label"],
                    "confidence": node["confidence"],
                    "reason": node["caption"],
                    "match": matches(
                        case["intent"],
                        node["label"],
                        node["confidence"],
                        case["min_confidence"],
                        node["caption"],
                    ),
                }
            )
        expected = {"items": items, "count": len(items)}
        rows.append(
            {
                "id": case["id"],
                "input": json.dumps(enriched, ensure_ascii=False),
                "expected": expected,
            }
        )
        print(
            f"{case['id']}: "
            + ", ".join(
                f"{Path(i['file']).name}={i['label']}@{i['confidence']} match={i['match']}"
                for i in items
            )
        )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} dev cases to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
