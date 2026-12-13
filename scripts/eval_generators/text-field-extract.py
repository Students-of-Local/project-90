#!/usr/bin/env python3
"""Deterministic heldout generator for the text-field-extract Project 90 skill.

Each case is a record with its printed body and its canonical facts. `expected` is
projected from those facts; `input` is rendered from the body. The generator never
imports, calls, or reads the skill or its checker.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

SEED = 20261213
FIELDS = {
    "email": "email",
    "phone": "phone",
    "amount": "currency",
    "date": "date",
    "id": "id",
    "postal": "postal",
}
MONEY_RE = re.compile(r"\d[\d.,\u00a0 ]*\d|\d")
DATE_PATTERNS = (
    r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)",
    r"(?<!\d)\d{1,2}[/.]\d{1,2}[/.]\d{2,4}(?!\d)",
    r"(?<!\d)\d{1,2}\s+[A-Za-z\u00c0-\u024f]{3,}\.?,?\s+\d{4}(?!\d)",
    r"[A-Za-z\u00c0-\u024f]{3,}\.?\s+\d{1,2},?\s+\d{4}(?!\d)",
)
ID_LABEL_RE = re.compile(
    r"(?i)\b(?:invoice|inv|order|purchase\s+order|po|receipt|account|acct|reference|ref|id|"
    r"bestellung|rechnung|facture|r\u00e9f\u00e9rence|referencia|auftrag|auftragsnummer)\b"
    r"\s*(?:no\.?|number|nr\.?|id|code|#)?\s*[:#]?\s*[A-Za-z]{0,8}[-_/]?\d"
)

CASES = [
    {
        "case_id": "heldout-01-signature-us",
        "region": "US",
        "body": [
            "--",
            "Elena Marsh",
            "VP of Finance",
            "Alder & Finch Bindery",
            "Email: elena.marsh@alderfinch.example",
            "Phone: (312) 555-0188",
            "482 Larkspur Lane, Chicago, IL 60611",
        ],
        "email": "elena.marsh@alderfinch.example",
        "cc": "1",
        "national": "3125550188",
        "printed_phone": "(312) 555-0188",
        "amount": None,
        "money": None,
        "ymd": None,
        "printed_date": None,
        "id": None,
        "postal": "60611",
    },
    {
        "case_id": "heldout-02-invoice-us",
        "region": "US",
        "body": [
            "Ridgeway Millwork",
            "Invoice No: RM-2084",
            "Invoice Date: April 2, 2026",
            "Bill To: Owen Pratt",
            "88 Cedar Lane, Boise, ID 83702",
            "Email: billing@ridgewaymillwork.example",
            "Phone: (208) 555-0164",
            "Subtotal: $240.00",
            "Tax: $19.20",
            "Total Due: $259.20",
        ],
        "email": "billing@ridgewaymillwork.example",
        "cc": "1",
        "national": "2085550164",
        "printed_phone": "(208) 555-0164",
        "amount": 259.20,
        "money": "$259.20",
        "ymd": [2026, 4, 2],
        "printed_date": "April 2, 2026",
        "id": "RM-2084",
        "postal": "83702",
    },
    {
        "case_id": "heldout-03-address-ca",
        "region": "CA",
        "body": [
            "Ship to:",
            "Amara Osei",
            "900 Burrard St, Vancouver, BC V6B 1A1",
            "Contact: (416) 555-0123",
            "amara.osei@northlinecedar.example",
            "Order ID: SO-3318",
        ],
        "email": "amara.osei@northlinecedar.example",
        "cc": "1",
        "national": "4165550123",
        "printed_phone": "(416) 555-0123",
        "amount": None,
        "money": None,
        "ymd": None,
        "printed_date": None,
        "id": "SO-3318",
        "postal": "V6B 1A1",
    },
    {
        "case_id": "heldout-04-invoice-gb",
        "region": "GB",
        "body": [
            "Ellery & Fenn Ltd",
            "Invoice ID: EF-8820",
            "Invoice Date: 19/05/2026",
            "14 Princes Street, Edinburgh EH2 2ER",
            "Email: hello@elleryfenn.example",
            "Tel: 0131 555 0182",
            "Amount: \u00a31,248.00",
        ],
        "email": "hello@elleryfenn.example",
        "cc": "44",
        "national": "1315550182",
        "printed_phone": "0131 555 0182",
        "amount": 1248.00,
        "money": "\u00a31,248.00",
        "ymd": [2026, 5, 19],
        "printed_date": "19/05/2026",
        "id": "EF-8820",
        "postal": "EH2 2ER",
    },
    {
        "case_id": "heldout-05-letter-de",
        "region": "DE",
        "body": [
            "Hansa Ger\u00e4tebau GmbH",
            "Speicherstadt 7, 20095 Hamburg",
            "Datum: 03.02.2026",
            "E-Mail: einkauf@hansa-geraetebau.example",
            "Tel. +49 40 5550 8821",
            "Bestellung: PO-2026-5583",
            "Gesamtbetrag: 1.248,00 EUR",
        ],
        "email": "einkauf@hansa-geraetebau.example",
        "cc": "49",
        "national": "4055508821",
        "printed_phone": "+49 40 5550 8821",
        "amount": 1248.00,
        "money": "1.248,00 EUR",
        "ymd": [2026, 2, 3],
        "printed_date": "03.02.2026",
        "id": "PO-2026-5583",
        "postal": "20095",
    },
    {
        "case_id": "heldout-06-invoice-fr",
        "region": "FR",
        "body": [
            "Maison Vasseur",
            "12 quai Saint-Antoine, 69002 Lyon",
            "T\u00e9l\u00e9phone : +33 4 72 10 88 40",
            "Courriel : bonjour@maisonvasseur.example",
            "Date : 21/06/2026",
            "Montant : 1 248,00 \u20ac",
            "R\u00e9f\u00e9rence : FACT-2026-204",
        ],
        "email": "bonjour@maisonvasseur.example",
        "cc": "33",
        "national": "472108840",
        "printed_phone": "+33 4 72 10 88 40",
        "amount": 1248.00,
        "money": "1 248,00 \u20ac",
        "ymd": [2026, 6, 21],
        "printed_date": "21/06/2026",
        "id": "FACT-2026-204",
        "postal": "69002",
    },
    {
        "case_id": "heldout-07-receipt-us",
        "region": "US",
        "body": [
            "Bluebird Auto Service",
            "Receipt RCP-4472",
            "Date: 11/30/26",
            "Customer: Luis Ortega",
            "912 Elm St, Denver, CO 80204",
            "Email: luis.ortega@example.com",
            "TOTAL $184.25",
        ],
        "email": "luis.ortega@example.com",
        "cc": None,
        "national": None,
        "printed_phone": None,
        "amount": 184.25,
        "money": "$184.25",
        "ymd": [2026, 11, 30],
        "printed_date": "11/30/26",
        "id": "RCP-4472",
        "postal": "80204",
    },
    {
        "case_id": "heldout-08-multiple-us",
        "region": "US",
        "body": [
            "From: Nora Holt <nora.holt@summitforge.example>",
            "Reply-To: help@summitforge.example",
            "Direct: 312-555-0166",
            "Office: 312-555-0100",
            "Invoice INV-6620",
            "Invoice date: 2026-08-05",
            "Due date: 2026-09-05",
            "Subtotal: $1,240.00",
            "Total: $1,339.20",
            "Ship to: 410 W Erie St, Chicago, IL 60654",
        ],
        "email": "nora.holt@summitforge.example",
        "cc": "1",
        "national": "3125550166",
        "printed_phone": "312-555-0166",
        "amount": 1339.20,
        "money": "$1,339.20",
        "ymd": [2026, 8, 5],
        "printed_date": "2026-08-05",
        "id": "INV-6620",
        "postal": "60654",
    },
    {
        "case_id": "heldout-09-note-phone-only",
        "region": "US",
        "body": [
            "Facilities note: call the site lead before Friday.",
            "Phone: 617-555-0199",
        ],
        "email": None,
        "cc": "1",
        "national": "6175550199",
        "printed_phone": "617-555-0199",
        "amount": None,
        "money": None,
        "ymd": None,
        "printed_date": None,
        "id": None,
        "postal": None,
    },
    {
        "case_id": "heldout-10-po-us",
        "region": "US",
        "body": [
            "Purchase Order",
            "Buyer: Lakeshore Unified School District",
            "Supplier: Northstar Tools LLC",
            "PO Number: PO-2026-1184",
            "Date: 2026-10-15",
            "Contact: purchasing@lakeshoreusd.example",
            "Tel: (608) 555-0144",
            "Total: $5,210.00",
            "Ship to: 2200 Sycamore Court, Madison, WI 53703",
        ],
        "email": "purchasing@lakeshoreusd.example",
        "cc": "1",
        "national": "6085550144",
        "printed_phone": "(608) 555-0144",
        "amount": 5210.00,
        "money": "$5,210.00",
        "ymd": [2026, 10, 15],
        "printed_date": "2026-10-15",
        "id": "PO-2026-1184",
        "postal": "53703",
    },
    {
        "case_id": "heldout-11-address-gb",
        "region": "GB",
        "body": [
            "Ship to:",
            "Ruth Okafor",
            "14 Princes Street, Edinburgh EH2 2ER",
            "Contact: 0131 555 0182",
            "ruth.okafor@example.org",
            "Order ID: SO-4420",
        ],
        "email": "ruth.okafor@example.org",
        "cc": "44",
        "national": "1315550182",
        "printed_phone": "0131 555 0182",
        "amount": None,
        "money": None,
        "ymd": None,
        "printed_date": None,
        "id": "SO-4420",
        "postal": "EH2 2ER",
    },
    {
        "case_id": "heldout-12-invoice-au",
        "region": "AU",
        "body": [
            "Southern Cross Joinery",
            "Invoice No: SC-7714",
            "Invoice Date: 18/07/2026",
            "Email: accounts@southerncrossjoinery.example",
            "Phone: +61 2 5550 1188",
            "Total Due: A$320.00",
            "Deliver to: 55 George St, Sydney NSW 2000",
        ],
        "email": "accounts@southerncrossjoinery.example",
        "cc": "61",
        "national": "255501188",
        "printed_phone": "+61 2 5550 1188",
        "amount": 320.00,
        "money": "A$320.00",
        "ymd": [2026, 7, 18],
        "printed_date": "18/07/2026",
        "id": "SC-7714",
        "postal": "2000",
    },
    {
        "case_id": "heldout-13-letter-nl",
        "region": "NL",
        "body": [
            "Vanderhoek Studio",
            "Keizersgracht 210, 1012 AB Amsterdam",
            "Date: 21/06/2026",
            "Email: studio@vanderhoek.example",
            "Phone: +31 20 555 0199",
            "Reference: VS-4410",
            "Amount: \u20ac 95,50",
        ],
        "email": "studio@vanderhoek.example",
        "cc": "31",
        "national": "205550199",
        "printed_phone": "+31 20 555 0199",
        "amount": 95.50,
        "money": "\u20ac 95,50",
        "ymd": [2026, 6, 21],
        "printed_date": "21/06/2026",
        "id": "VS-4410",
        "postal": "1012 AB",
    },
    {
        "case_id": "heldout-14-receipt-de",
        "region": "DE",
        "body": [
            "B\u00e4ckerei Vogel",
            "Receipt BEG-2051",
            "Datum: 03.02.2026",
            "E-Mail: kontakt@baeckerei-vogel.example",
            "Tel. +49 89 5550 2210",
            "Gesamt: 640,00 \u20ac",
            "Adresse: 80331 M\u00fcnchen",
        ],
        "email": "kontakt@baeckerei-vogel.example",
        "cc": "49",
        "national": "8955502210",
        "printed_phone": "+49 89 5550 2210",
        "amount": 640.00,
        "money": "640,00 \u20ac",
        "ymd": [2026, 2, 3],
        "printed_date": "03.02.2026",
        "id": "BEG-2051",
        "postal": "80331",
    },
    {
        "case_id": "heldout-15-signature-ca",
        "region": "CA",
        "body": [
            "--",
            "Tobias Grant",
            "Head of Design",
            "Northline Cedar Ltd",
            "Email: tobias.grant@northlinecedar.example",
            "Phone: (604) 555-0175",
            "1200 W Georgia St, Vancouver, BC V6E 4R2",
        ],
        "email": "tobias.grant@northlinecedar.example",
        "cc": "1",
        "national": "6045550175",
        "printed_phone": "(604) 555-0175",
        "amount": None,
        "money": None,
        "ymd": None,
        "printed_date": None,
        "id": None,
        "postal": "V6E 4R2",
    },
    {
        "case_id": "heldout-16-invoice-no-email",
        "region": "US",
        "body": [
            "Cedar & Pine Interiors",
            "Invoice No: CPI-8840",
            "Invoice Date: 11/30/26",
            "Phone: (617) 555-0199",
            "Total Due: $842.60",
            "Ship to: 19 Beacon St, Boston, MA 02116",
        ],
        "email": None,
        "cc": "1",
        "national": "6175550199",
        "printed_phone": "(617) 555-0199",
        "amount": 842.60,
        "money": "$842.60",
        "ymd": [2026, 11, 30],
        "printed_date": "11/30/26",
        "id": "CPI-8840",
        "postal": "02116",
    },
    {
        "case_id": "heldout-17-multiple-gb",
        "region": "GB",
        "body": [
            "From: Priya Shah <priya.shah@harborlane.example>",
            "Enquiries: sales@harborlane.example",
            "Tel: 020 7946 0958",
            "Accounts: 020 7946 0111",
            "Invoice No: HL-5521",
            "Invoice Date: 02/09/2026",
            "Due Date: 02/10/2026",
            "Subtotal: \u00a3780.00",
            "VAT: \u00a3156.00",
            "Total Due: \u00a3936.00",
            "Address: 18 Bishopgate, London EC1A 1BB",
        ],
        "email": "priya.shah@harborlane.example",
        "cc": "44",
        "national": "2079460958",
        "printed_phone": "020 7946 0958",
        "amount": 936.00,
        "money": "\u00a3936.00",
        "ymd": [2026, 9, 2],
        "printed_date": "02/09/2026",
        "id": "HL-5521",
        "postal": "EC1A 1BB",
    },
    {
        "case_id": "heldout-18-note-email-only",
        "region": "US",
        "body": [
            "Archive note: send the signed copy when ready.",
            "Email: records@heritagehall.example",
        ],
        "email": "records@heritagehall.example",
        "cc": None,
        "national": None,
        "printed_phone": None,
        "amount": None,
        "money": None,
        "ymd": None,
        "printed_date": None,
        "id": None,
        "postal": None,
    },
]


def parse_money(text: str) -> float:
    token = MONEY_RE.search(text).group(0).replace("\u00a0", " ").replace(" ", "")
    if "," in token and "." in token:
        token = (
            token.replace(".", "").replace(",", ".")
            if token.rfind(",") > token.rfind(".")
            else token.replace(",", "")
        )
    elif "," in token:
        parts = token.split(",")
        token = (
            token.replace(",", ".")
            if len(parts) == 2 and len(parts[1]) in (1, 2)
            else token.replace(",", "")
        )
    elif token.count(".") > 1:
        head, _, tail = token.rpartition(".")
        token = (
            head.replace(".", "") + "." + tail
            if len(tail) in (1, 2)
            else token.replace(".", "")
        )
    return float(token)


def expected_phone(case: dict) -> str | None:
    if case["cc"] is None or case["national"] is None:
        return None
    return "+" + str(case["cc"]) + str(case["national"]).lstrip("0")


def expected_date(case: dict) -> str | None:
    if case["ymd"] is None:
        return None
    year, month, day = case["ymd"]
    return date(year, month, day).isoformat()


def render(case: dict) -> str:
    return "\n".join([f"REGION: {case['region']}"] + case["body"])


def verify(case: dict, text: str, expected: dict) -> None:
    for key in ("email", "id", "postal"):
        if expected[key] is not None:
            assert expected[key] in text, (case["case_id"], key, expected[key])
    if expected["phone"] is not None:
        assert case["printed_phone"] in text, (case["case_id"], "phone")
        seen = re.sub(r"\D", "", case["printed_phone"])
        digits = expected["phone"].lstrip("+")
        assert (
            seen in (digits, digits[len(str(case["cc"])) :])
            or seen.lstrip("0") == digits[len(str(case["cc"])) :]
        ), (
            case["case_id"],
            "phone digits",
        )
    if expected["amount"] is not None:
        assert case["money"] in text, (case["case_id"], "money")
        assert abs(parse_money(case["money"]) - expected["amount"]) <= 1e-6, (
            case["case_id"],
            "amount",
        )
    if expected["date"] is not None:
        assert case["printed_date"] in text, (case["case_id"], "date")
    if expected["email"] is None:
        assert "@" not in text, (case["case_id"], "email should be absent")
    if expected["phone"] is None:
        assert not re.search(r"\+?\d[\d ()\u00a0.\-]{8,}\d", text), (
            case["case_id"],
            "phone should be absent",
        )
    if expected["amount"] is None:
        assert not re.search(r"[$€£¥₹]", text), (case["case_id"], "amount should be absent")
        assert not re.search(
            r"(?i)\b(?:total|amount|balance|montant|gesamtbetrag|summe)\b", text
        ), (
            case["case_id"],
            "amount label should be absent",
        )
    if expected["date"] is None:
        assert not any(re.search(pattern, text) for pattern in DATE_PATTERNS), (
            case["case_id"],
            "date should be absent",
        )
    if expected["id"] is None:
        assert not ID_LABEL_RE.search(text), (case["case_id"], "id label should be absent")
    if expected["postal"] is None:
        assert not re.search(
            r"\b[A-Z]{2}\s+\d{5}\b|\b[A-Z]\d[A-Z]\s?\d[A-Z]\d\b", text
        ), (
            case["case_id"],
            "postal should be absent",
        )


def build(count: int | None = None) -> list[dict]:
    chosen = CASES[:count] if count else CASES
    rows: list[dict] = []
    for case in chosen:
        text = render(case)
        expected = {
            "email": case["email"],
            "phone": expected_phone(case),
            "amount": case["amount"],
            "date": expected_date(case),
            "id": case["id"],
            "postal": case["postal"],
        }
        verify(case, text, expected)
        evidence = {
            "email": expected["email"],
            "phone": case["printed_phone"] if expected["phone"] is not None else None,
            "amount": case["money"] if expected["amount"] is not None else None,
            "date": case["printed_date"] if expected["date"] is not None else None,
            "id": expected["id"],
            "postal": expected["postal"],
        }
        rows.append(
            {
                "id": case["case_id"],
                "input": json.dumps(
                    {"FIELDS": FIELDS, "TEXT": text}, ensure_ascii=False
                ),
                "expected": expected,
                "reference_output": json.dumps(
                    {"values": expected, "evidence": evidence}, ensure_ascii=False
                ),
            }
        )
    assert len({row["id"] for row in rows}) == len(rows)
    assert len({row["input"] for row in rows}) == len(rows)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--count", type=int, default=None)
    args = ap.parse_args()
    _ = args.seed
    out = (
        Path(args.out)
        if args.out
        else Path(__file__).resolve().parents[2]
        / "skills"
        / "text-field-extract"
        / "evals"
        / "heldout.jsonl"
    )
    rows = build(args.count)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} heldout cases to {out}")


if __name__ == "__main__":
    main()
