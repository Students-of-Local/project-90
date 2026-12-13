#!/usr/bin/env python3
"""Deterministic heldout generator for the json-card-extract Project 90 skill.

It builds a record per case, renders TEXT from that record, and projects the record
onto the declared FIELDS to make the expected object. It never imports or runs the
skill or its checker.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from decimal import Decimal
from pathlib import Path

SEED = 20261213
CASE_COUNT = 14
NUMERAL_RE = re.compile(
    r"(?<![\d.])-?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d.])"
)

VENDORS = [
    "Alder & Finch Bindery",
    "Portside Electric Supply",
    "Marlowe Ridge Winery",
    "Cobalt Peak Outfitters",
    "Sunfield Nursery Co.",
    "Rivet & Rail Hardware",
    "Blue Heron Bookshop",
    "Kestrel Optics Lab",
]
MERCHANTS = [
    "Fernwood Grocery",
    "The Daily Grind",
    "Lantern Bay Toys",
    "Maple Street Deli",
    "Copperline Pharmacy",
    "Two Rivers Pet Supply",
    "Harbor Light Seafood",
    "Juniper Home Goods",
]
PEOPLE = [
    ("Elena Marsh", "VP of Finance"),
    ("Tobias Grant", "Head of Design"),
    ("Ruth Okafor", "Customer Success Lead"),
    ("Diego Salinas", "Staff Engineer"),
    ("Hannah Yoo", "Marketing Director"),
    ("Owen Barrett", "Regional Sales Manager"),
]
COMPANIES = [
    "Vertex Motion Labs",
    "Sableline Logistics",
    "Foundry Nine",
    "Blue Oak Health",
    "Pinnacle Grid Services",
    "Northstar Avionics",
]
SCHOOLS = [
    "Lakeshore Unified School District",
    "Cedar Valley Community College",
    "Hillside County Schools",
    "Riverbend Public Library",
]
ROLES = [
    "Mechanical Engineer",
    "Backend Developer",
    "Warehouse Supervisor",
    "Account Executive",
    "Quality Inspector",
    "UX Researcher",
]
LOCATIONS = [
    "Denver, CO",
    "Portland, OR",
    "Raleigh, NC",
    "Madison, WI",
    "Tampa, FL",
    "Salt Lake City, UT",
]
CARRIERS = ["UPS", "FedEx", "USPS", "DHL"]
STREETS = [
    "482 Larkspur Lane",
    "97 Beacon Hill Road, Unit 12",
    "2210 Sycamore Court",
    "55 Juniper Way, Apt 6",
    "830 Cedar Mill Drive",
    "19 Harbor View Terrace",
]
CITY_STATE_ZIP = [
    ("Eugene", "OR", "97401"),
    ("Boulder", "CO", "80302"),
    ("Asheville", "NC", "28801"),
    ("Provo", "UT", "84604"),
    ("Savannah", "GA", "31401"),
    ("Spokane", "WA", "99201"),
]
EVENTS = [
    "Riverfront Jazz Festival",
    "Makers Market",
    "Autumn Lantern Walk",
    "Craft Brew Tasting",
    "Winter Makers Fair",
    "Prairie Film Night",
]
VENUES = [
    "Riverside Commons",
    "The Foundry Hall",
    "Lakeside Barn",
    "Union Station Depot",
    "Miller Park Pavilion",
    "Grand County Fairgrounds",
]
SYMBOLS = ["$", "\u00a3", "\u20ac"]
PAID_FORMS = [
    ("PAID", True),
    ("UNPAID", False),
    ("Yes", True),
    ("No", False),
    ("approved", True),
    ("denied", False),
    ("confirmed", True),
    ("declined", False),
]
YES_FORMS = [("Yes", True), ("No", False), ("true", True), ("false", False)]
AMOUNTS = [
    1284.50,
    2575.00,
    3460.75,
    189.99,
    942.10,
    5210.00,
    764.35,
    1195.00,
    1875.40,
    4380.00,
    96.75,
    614.20,
    3125.50,
    748.00,
]
SALARIES = [98500, 112000, 134500, 156000, 87500, 121000, 168500, 143000]
PRICES = [12.50, 18.00, 24.75, 35.00, 9.99, 42.50]
RECEIPT_TOTALS = [42.80, 87.35, 128.90, 64.15, 213.60, 96.75, 158.20, 74.50]
INVOICE_NUMS = [
    "INV-7306",
    "INV-2841",
    "INV-9550",
    "INV-6182",
    "INV-4073",
    "INV-8619",
    "INV-3195",
]
RECEIPT_NUMS = [
    "RC-3391",
    "RC-7048",
    "RC-1825",
    "RC-9260",
    "RC-5514",
    "RC-6402",
    "RC-2757",
]
ORDER_IDS = [
    "AL-4402",
    "PT-9185",
    "MR-6217",
    "HB-2834",
    "CV-7590",
    "FS-1046",
    "KO-5368",
]
PO_NUMS = [
    "PO-2026-1184",
    "PO-2026-4472",
    "PO-2026-2095",
    "PO-2026-8317",
    "PO-2026-5620",
]
AREAS = ["206", "312", "407", "505", "612", "704", "816", "919"]
TRACKING = [
    ("UPS", "1Z 7V3 221 03 8842 1554"),
    ("FedEx", "7712 9034 6621"),
    ("USPS", "9400 1118 9922 7450 3381 26"),
    ("DHL", "JD 0148 7729 3361"),
]
STREET_PARTS = [
    ("742 Alder Street", "Salem", "OR", "97301"),
    ("16 Crescent Avenue, Apt 3C", "Albany", "NY", "12203"),
    ("3399 Prairie Wind Road", "Wichita", "KS", "67205"),
    ("88 Orchard Gate Lane", "Lexington", "KY", "40507"),
    ("2050 Rio Grande Boulevard", "Albuquerque", "NM", "87104"),
    ("407 Harbor Isle Drive", "Clearwater", "FL", "33767"),
]


def money(amount: float, symbol: str) -> str:
    if abs(amount - round(amount)) < 1e-9:
        return f"{symbol}{int(round(amount)):,}"
    return f"{symbol}{amount:,.2f}"


def collapse(text: str) -> str:
    return " ".join(str(text).split())


def numerals(text: str) -> set[Decimal]:
    return {Decimal(m.group(0).replace(",", "")) for m in NUMERAL_RE.finditer(text)}


def invoice(rng: random.Random, idx: int) -> tuple[dict, str, dict]:
    vendor = rng.choice(VENDORS)
    number = rng.choice(INVOICE_NUMS)
    total = AMOUNTS[idx % len(AMOUNTS)]
    subtotal = round(total / 1.0725, 2)
    tax = round(total - subtotal, 2)
    status_text, status = rng.choice(PAID_FORMS)
    symbol = rng.choice(SYMBOLS)
    fields = {
        "vendor": "string",
        "invoice_number": "string",
        "total": "number",
        "paid": "boolean",
    }
    record = {
        "vendor": vendor,
        "invoice_number": number,
        "total": total,
        "paid": status,
    }
    text = (
        f"{vendor}\n"
        f"Invoice No: {number}\n"
        f"Bill To: {rng.choice(COMPANIES)}\n"
        f"Invoice Date: 2026-0{rng.randint(1, 9)}-{rng.randint(10, 28)}\n"
        f"Account: AC-{rng.randint(1000, 9999)}\n"
        f"Subtotal: {money(subtotal, symbol)}\n"
        f"Tax (7.25%): {money(tax, symbol)}\n"
        f"Total Due: {money(total, symbol)}\n"
        f"Status: {status_text}"
    )
    return record, text, fields


def receipt(rng: random.Random, idx: int) -> tuple[dict, str, dict]:
    merchant = rng.choice(MERCHANTS)
    number = rng.choice(RECEIPT_NUMS)
    total = RECEIPT_TOTALS[idx % len(RECEIPT_TOTALS)]
    subtotal = round(total / 1.2, 2)
    vat = round(total - subtotal, 2)
    pay_text, paid = rng.choice(PAID_FORMS)
    symbol = rng.choice(SYMBOLS)
    qty1, qty2 = rng.randint(1, 3), rng.randint(1, 2)
    price1 = round(subtotal * 0.62 / qty1, 2)
    price2 = round(subtotal * 0.38 / qty2, 2)
    fields = {
        "merchant": "string",
        "receipt_number": "string",
        "total": "number",
        "card_paid": "boolean",
    }
    record = {
        "merchant": merchant,
        "receipt_number": number,
        "total": total,
        "card_paid": paid,
    }
    text = (
        f"{merchant}\n"
        f"Receipt #: {number}\n"
        f"Cashier: {rng.choice(['Ana', 'Dev', 'Marta', 'Sol'])}\n"
        f"{qty1} x Market Blend Coffee .. {money(price1, symbol)}\n"
        f"{qty2} x Sourdough Loaf ....... {money(price2, symbol)}\n"
        f"Items: {qty1 + qty2}\n"
        f"Subtotal .............. {money(subtotal, symbol)}\n"
        f"VAT (20%) ............. {money(vat, symbol)}\n"
        f"TOTAL ................. {money(total, symbol)}\n"
        f"Card payment: {pay_text}"
    )
    return record, text, fields


def shipping(rng: random.Random, idx: int) -> tuple[dict, str, dict]:
    merchant = rng.choice(MERCHANTS)
    order_id = rng.choice(ORDER_IDS)
    carrier, tracking = TRACKING[idx % len(TRACKING)]
    ship_text, shipped = rng.choice(YES_FORMS)
    city = rng.choice(CITY_STATE_ZIP)
    fields = {
        "merchant": "string",
        "order_id": "string",
        "carrier": "string",
        "tracking_number": "string",
        "shipped": "boolean",
    }
    record = {
        "merchant": merchant,
        "order_id": order_id,
        "carrier": carrier,
        "tracking_number": tracking,
        "shipped": shipped,
    }
    text = (
        f"Your order from {merchant} is on the way.\n"
        f"Order ID: {order_id}\n"
        f"Carrier: {carrier}\n"
        f"Tracking Number: {tracking}\n"
        f"Shipping to: {city[0]}, {city[1]} {city[2]}\n"
        f"Shipped: {ship_text}\n"
        f"Estimated delivery: 2026-{rng.randint(10, 12)}-{rng.randint(10, 28)}"
    )
    return record, text, fields


def contact(rng: random.Random, idx: int) -> tuple[dict, str, dict]:
    name, title = rng.choice(PEOPLE)
    company = rng.choice(COMPANIES)
    local = name.lower().replace(" ", ".")
    email = f"{local}@{company.split()[0].lower()}.example"
    area = AREAS[idx % len(AREAS)]
    phone = f"+1 {area} 555 01{rng.randint(10, 99)}"
    fields = {
        "full_name": "string",
        "title": "string",
        "company": "string",
        "email": "string",
        "direct_phone": "string",
    }
    record = {
        "full_name": name,
        "title": title,
        "company": company,
        "email": email,
        "direct_phone": phone,
    }
    text = (
        "--\n"
        f"{name}\n"
        f"{title}\n"
        f"{company}\n"
        f"{email}\n"
        f"Direct: {phone}\n"
        f"Switchboard: +1 {area} 555 0100\n"
        f"Office: 400 {company.split()[0]} Plaza"
    )
    return record, text, fields


def job(rng: random.Random, idx: int) -> tuple[dict, str, dict]:
    company = rng.choice(COMPANIES)
    role = rng.choice(ROLES)
    location = rng.choice(LOCATIONS)
    salary = SALARIES[idx % len(SALARIES)]
    remote_text, remote = rng.choice(YES_FORMS)
    symbol = rng.choice(SYMBOLS)
    fields = {
        "company": "string",
        "role": "string",
        "location": "string",
        "salary": "number",
        "remote": "boolean",
    }
    record = {
        "company": company,
        "role": role,
        "location": location,
        "salary": float(salary),
        "remote": remote,
    }
    text = (
        f"{company} is hiring a {role}.\n"
        f"Location: {location}\n"
        f"Openings: {rng.randint(2, 6)}\n"
        f"Base salary: {money(float(salary), symbol)} per year\n"
        f"Remote: {remote_text}\n"
        f"Apply by 2026-{rng.randint(10, 12)}-{rng.randint(10, 28)}. {rng.randint(3, 8)}+ years required."
    )
    return record, text, fields


def event(rng: random.Random, idx: int) -> tuple[dict, str, dict]:
    event_name = rng.choice(EVENTS)
    venue = rng.choice(VENUES)
    month = rng.choice(["September", "October", "November", "December"])
    day = rng.randint(10, 28)
    date = f"{month} {day}, 2026"
    price = PRICES[idx % len(PRICES)]
    reg_text, registration = rng.choice(YES_FORMS)
    fields = {
        "event_name": "string",
        "venue": "string",
        "date": "string",
        "ticket_price": "number",
        "registration_required": "boolean",
    }
    record = {
        "event_name": event_name,
        "venue": venue,
        "date": date,
        "ticket_price": price,
        "registration_required": registration,
    }
    text = (
        f"{event_name}\n"
        f"Date: {date}\n"
        f"Venue: {venue}\n"
        f"Doors: {rng.randint(4, 6)} PM. Ages {rng.randint(8, 18)}+ welcome.\n"
        f"General admission: {money(price, rng.choice(SYMBOLS))}\n"
        f"Registration required: {reg_text}"
    )
    return record, text, fields


def purchase_order(rng: random.Random, idx: int) -> tuple[dict, str, dict]:
    buyer = rng.choice(SCHOOLS)
    supplier = rng.choice(VENDORS)
    po_number = PO_NUMS[idx % len(PO_NUMS)]
    subtotal = rng.choice([1240.00, 2185.50, 3460.75, 1890.00, 5210.00])
    freight = round(rng.choice([95.0, 140.0, 210.0, 65.0]), 2)
    total = round(subtotal + freight, 2)
    approval_text, approved = rng.choice(PAID_FORMS)
    symbol = rng.choice(SYMBOLS)
    fields = {
        "buyer": "string",
        "po_number": "string",
        "supplier": "string",
        "total": "number",
        "approved": "boolean",
    }
    record = {
        "buyer": buyer,
        "po_number": po_number,
        "supplier": supplier,
        "total": total,
        "approved": approved,
    }
    text = (
        "Purchase Order\n"
        f"Buyer: {buyer}\n"
        f"Supplier: {supplier}\n"
        f"PO Number: {po_number}\n"
        f"Requisition: RQ-{rng.randint(100, 999)}\n"
        f"Line items: {rng.randint(2, 9)}\n"
        f"Subtotal: {money(subtotal, symbol)}\n"
        f"Freight: {money(freight, symbol)}\n"
        f"Total: {money(total, symbol)}\n"
        f"Approved: {approval_text}"
    )
    return record, text, fields


def address(rng: random.Random, idx: int) -> tuple[dict, str, dict]:
    name, _ = rng.choice(PEOPLE)
    street, city, state, postal = STREET_PARTS[idx % len(STREET_PARTS)]
    fields = {
        "recipient": "string",
        "street": "string",
        "city": "string",
        "state": "string",
        "postal_code": "string",
    }
    record = {
        "recipient": name,
        "street": street,
        "city": city,
        "state": state,
        "postal_code": postal,
    }
    text = f"Ship to:\n{name}\n{street}\n{city}, {state} {postal}\nUnited States"
    return record, text, fields


KINDS = [
    ("invoice", invoice),
    ("receipt", receipt),
    ("shipping", shipping),
    ("contact", contact),
    ("job", job),
    ("event", event),
    ("purchase-order", purchase_order),
    ("address", address),
    ("invoice", invoice),
    ("receipt", receipt),
    ("job", job),
    ("event", event),
    ("shipping", shipping),
    ("contact", contact),
]


def build(seed: int = SEED, count: int = CASE_COUNT) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for idx in range(count):
        kind_name, builder = KINDS[idx % len(KINDS)]
        record, text, fields = builder(rng, idx)
        expected = {name: record[name] for name in fields}
        inp = "FIELDS: " + json.dumps(fields) + "\nTEXT:\n" + text
        _verify(inp, fields, expected)
        rows.append(
            {
                "id": f"heldout-{idx + 1:02d}-{kind_name}",
                "input": inp,
                "expected": expected,
            }
        )
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    assert len({r["input"] for r in rows}) == len(rows)
    return rows


def _verify(inp: str, fields: dict[str, str], expected: dict) -> None:
    text = inp.split("TEXT:", 1)[1]
    norm = collapse(text).casefold()
    nums = numerals(text)
    assert set(expected) == set(fields)
    for key, exp in expected.items():
        kind = fields[key]
        if kind == "string":
            assert isinstance(exp, str) and exp, key
            assert collapse(exp).casefold() in norm, (key, exp)
        elif kind == "number":
            assert isinstance(exp, (int, float)) and not isinstance(exp, bool), key
            d = Decimal(str(exp))
            assert any(abs(d - n) <= Decimal("1e-9") for n in nums), (key, exp)
        else:
            assert isinstance(exp, bool), key


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--count", type=int, default=CASE_COUNT)
    args = ap.parse_args()
    out = (
        Path(args.out)
        if args.out
        else Path(__file__).resolve().parents[2]
        / "skills"
        / "json-card-extract"
        / "evals"
        / "heldout.jsonl"
    )
    rows = build(args.seed, args.count)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} heldout cases to {out}")


if __name__ == "__main__":
    main()
