#!/usr/bin/env python3
"""Deterministic generator for the schema-field-map heldout split.

Each case is a CONTRACT record. The expected result is computed here from that record by an
independent reference implementation of the documented mapping rules (never by running the
skill or its checker). Writes skills/schema-field-map/evals/heldout.jsonl.
"""

from __future__ import annotations

import csv
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "skills" / "schema-field-map" / "evals" / "heldout.jsonl"

MISSING = object()

MONTH_NAMES = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

S = {"type": "string"}
I = {"type": "integer"}
N = {"type": "number"}
B = {"type": "boolean"}


def obj(required, properties):
    return {"type": "object", "required": required, "properties": properties}


def month_number(name):
    low = name.lower().rstrip(".")
    if low in MONTH_NAMES:
        return MONTH_NAMES[low]
    for full, number in MONTH_NAMES.items():
        if full.startswith(low[:3]):
            return number
    return None


def parse_date(text):
    text = text.strip()
    patterns = [
        (r"^(\d{4})-(\d{2})-(\d{2})$", ("y", "m", "d")),
        (r"^(\d{1,2})/(\d{1,2})/(\d{4})$", ("m", "d", "y")),
        (r"^(\d{4})(\d{2})(\d{2})$", ("y", "m", "d")),
    ]
    for pattern, order in patterns:
        match = re.match(pattern, text)
        if match:
            values = dict(zip(order, (int(g) for g in match.groups())))
            try:
                return date(values["y"], values["m"], values["d"]).isoformat()
            except ValueError:
                return None
    match = re.match(r"^([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})$", text)
    if match:
        month = month_number(match.group(1))
        if month:
            try:
                return date(int(match.group(3)), month, int(match.group(2))).isoformat()
            except ValueError:
                return None
    match = re.match(r"^(\d{1,2})[\s-]+([A-Za-z]+)\.?[\s-]+(\d{4})$", text)
    if match:
        month = month_number(match.group(2))
        if month:
            try:
                return date(int(match.group(3)), month, int(match.group(1))).isoformat()
            except ValueError:
                return None
    return None


def parse_number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    if isinstance(value, (int, float)):
        return value
    text = value.strip()
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    text = re.sub(r"(?i)usd", "", text)
    text = text.replace("$", "").replace(",", "").replace(" ", "").strip()
    if text.startswith("-"):
        negative = not negative
        text = text[1:]
    elif text.startswith("+"):
        text = text[1:]
    if not re.fullmatch(r"\d+(?:\.\d+)?", text):
        return None
    amount = float(text)
    if negative:
        amount = -amount
    return int(amount) if amount.is_integer() else amount


def parse_phone(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        text = str(value)
    elif isinstance(value, str):
        text = value.strip()
    else:
        return None
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits:
        return None
    if text.startswith("+"):
        return "+" + digits if 8 <= len(digits) <= 15 and digits[0] != "0" else None
    if len(digits) == 10 and digits[0] != "0":
        return "+1" + digits
    if len(digits) == 11 and digits[0] == "1":
        return "+" + digits
    return None


def parse_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return value == 1
    if isinstance(value, str):
        word = value.strip().lower()
        if word in {"true", "t", "yes", "y", "1"}:
            return True
        if word in {"false", "f", "no", "n", "0"}:
            return False
    return None


def transform(name, value):
    key = name.strip().lower()
    if key in {"trim", "lower", "upper", "title"}:
        if not isinstance(value, str):
            return MISSING
        if key == "trim":
            return value.strip()
        if key == "lower":
            return value.lower()
        if key == "upper":
            return value.upper()
        return value.title()
    if key == "date_iso":
        return parse_date(value) if isinstance(value, str) else None
    if key == "number":
        return parse_number(value)
    if key == "phone_e164":
        return parse_phone(value)
    if key == "bool":
        return parse_bool(value)
    return MISSING


def text_of(value):
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def coerce(value, prop):
    if not isinstance(prop, dict) or "type" not in prop:
        return True, value
    kind = prop["type"]
    kinds = [kind] if isinstance(kind, str) else list(kind)
    for one in kinds:
        if one == "null" and value is None:
            return True, None
        if (
            one == "string"
            and isinstance(value, (str, int, float, bool))
            and value is not None
        ):
            return True, text_of(value)
        if one == "integer" and not isinstance(value, bool):
            if isinstance(value, int):
                return True, value
            if isinstance(value, float) and value.is_integer():
                return True, int(value)
            if isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value.strip()):
                return True, int(value.strip())
        if one == "number" and not isinstance(value, bool):
            if isinstance(value, (int, float)):
                return True, value
            if isinstance(value, str) and re.fullmatch(
                r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", value.strip()
            ):
                number = float(value.strip())
                return True, int(number) if number.is_integer() else number
        if one == "boolean":
            parsed = parse_bool(value)
            if parsed is not None:
                return True, parsed
        if one == "object" and isinstance(value, dict):
            return True, value
        if one == "array" and isinstance(value, list):
            return True, value
    return False, None


def schema_at(schema, path):
    node = schema
    for part in path.split("."):
        if not isinstance(node, dict) or not isinstance(node.get("properties"), dict):
            return None
        node = node["properties"].get(part)
    return node if isinstance(node, dict) else None


def read_source(source):
    if isinstance(source, dict):
        return dict(source)
    rows = [r for r in csv.reader(io.StringIO(source)) if any(c.strip() for c in r)]
    header = [c.strip() for c in rows[0]]
    row = rows[1]
    return {h: (row[i].strip() if i < len(row) else "") for i, h in enumerate(header)}


def value_at(record, path):
    if path in record:
        return record[path]
    if "." in path:
        node = record
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return MISSING
            node = node[part]
        return node
    return MISSING


def put_path(target, path, value):
    parts = path.split(".")
    node = target
    for part in parts[:-1]:
        child = node.setdefault(part, {})
        if not isinstance(child, dict):
            return False
        node = child
    node[parts[-1]] = value
    return True


def required_missing(schema, mapped, prefix=""):
    result = []
    required = schema.get("required") or []
    props = schema.get("properties") or {}
    for key in required:
        if key not in mapped:
            result.append(prefix + key)
        elif (
            isinstance(props.get(key), dict)
            and props[key].get("type") == "object"
            and isinstance(mapped[key], dict)
        ):
            result.extend(required_missing(props[key], mapped[key], prefix + key + "."))
    return result


def compute(contract):
    record = read_source(contract["source"])
    schema = contract["target_schema"]
    mapped = {}
    warnings = []
    used = set()
    for entry in contract["mapping"]:
        frm, to = entry["from"], entry["to"]
        used.add(frm.split(".")[0])
        prop = schema_at(schema, to)
        if prop is None:
            warnings.append(f"unknown target field: {to}")
            continue
        raw = value_at(record, frm)
        if raw is MISSING or raw is None or (isinstance(raw, str) and not raw.strip()):
            if "default" in entry:
                value = entry["default"]
            else:
                warnings.append(f"missing source field: {frm}")
                continue
        elif entry.get("transform"):
            value = transform(entry["transform"], raw)
            if value is MISSING or value is None:
                warnings.append(
                    f"transform {entry['transform'].strip().lower()} failed for {frm}"
                )
                continue
        else:
            value = raw
        ok, coerced = coerce(value, prop)
        if not ok:
            warnings.append(
                f"type mismatch for {to}: expected {prop.get('type', 'value')}"
            )
            continue
        if not put_path(mapped, to, coerced):
            warnings.append(f"target path conflict: {to}")
    unmapped = [key for key in record if key not in used]
    if contract.get("strict", True):
        for key in unmapped:
            warnings.append(f"unmapped source field: {key}")
    return {
        "mapped": mapped,
        "unmapped_source": unmapped,
        "missing_required": required_missing(schema, mapped),
        "warnings": warnings,
    }


CONTRACTS = [
    (
        "heldout-01-contact-import-strict",
        {
            "source": {
                "Full Name": "iris chen",
                "Email": "IRIS@Example.COM",
                "Signup Date": "2026-02-11",
                "Cell": "415-555-0199",
                "Marketing": "no",
                "Source Code": "WEB",
            },
            "target_schema": obj(
                ["name", "email", "signup_date", "phone", "marketing"],
                {"name": S, "email": S, "signup_date": S, "phone": S, "marketing": B},
            ),
            "mapping": [
                {"from": "Full Name", "to": "name", "transform": "title"},
                {"from": "Email", "to": "email", "transform": "lower"},
                {"from": "Signup Date", "to": "signup_date", "transform": "date_iso"},
                {"from": "Cell", "to": "phone", "transform": "phone_e164"},
                {"from": "Marketing", "to": "marketing", "transform": "bool"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-02-account-create-defaults",
        {
            "source": {
                "account": "  Q-77 ",
                "plan": None,
                "region": "eu",
                "seats": "003",
            },
            "target_schema": obj(
                ["account_id", "plan", "region", "seats"],
                {"account_id": S, "plan": S, "region": S, "seats": I, "status": S},
            ),
            "mapping": [
                {"from": "account", "to": "account_id", "transform": "trim"},
                {"from": "plan", "to": "plan", "default": "starter"},
                {"from": "region", "to": "region", "transform": "upper"},
                {"from": "seats", "to": "seats", "transform": "number"},
                {"from": "status", "to": "status", "default": "active"},
            ],
            "strict": False,
        },
    ),
    (
        "heldout-03-order-negative-parenthesis",
        {
            "source": {
                "Order": "INV-55",
                "Qty": "0002",
                "Unit": "USD 249.99",
                "Total": "($499.98)",
                "Tax": "10.5",
            },
            "target_schema": obj(
                ["order_id", "quantity", "unit_price", "total", "tax"],
                {"order_id": S, "quantity": I, "unit_price": N, "total": N, "tax": N},
            ),
            "mapping": [
                {"from": "Order", "to": "order_id", "transform": "trim"},
                {"from": "Qty", "to": "quantity", "transform": "number"},
                {"from": "Unit", "to": "unit_price", "transform": "number"},
                {"from": "Total", "to": "total", "transform": "number"},
                {"from": "Tax", "to": "tax", "transform": "number"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-04-order-integer-coercion",
        {
            "source": {"SKU": "AB-9", "On Hand": "000045", "Reorder": "15"},
            "target_schema": obj(
                ["sku", "on_hand", "reorder_point"],
                {"sku": S, "on_hand": I, "reorder_point": I, "warehouse": S},
            ),
            "mapping": [
                {"from": "SKU", "to": "sku", "transform": "trim"},
                {"from": "On Hand", "to": "on_hand", "transform": "number"},
                {"from": "Reorder", "to": "reorder_point"},
                {"from": "Warehouse", "to": "warehouse", "default": "MAIN"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-05-edi-flat-compact-date",
        {
            "source": {
                "N1": "NORTHLINE PARTS",
                "N104": "30301",
                "DTM": "20251201",
                "QTY": "0012",
                "AMT": "875.5",
                "ACK": "N",
            },
            "target_schema": obj(
                [
                    "vendor",
                    "postal_code",
                    "invoice_date",
                    "units",
                    "amount",
                    "acknowledged",
                ],
                {
                    "vendor": S,
                    "postal_code": S,
                    "invoice_date": S,
                    "units": I,
                    "amount": N,
                    "acknowledged": B,
                },
            ),
            "mapping": [
                {"from": "N1", "to": "vendor", "transform": "title"},
                {"from": "N104", "to": "postal_code", "transform": "trim"},
                {"from": "DTM", "to": "invoice_date", "transform": "date_iso"},
                {"from": "QTY", "to": "units"},
                {"from": "AMT", "to": "amount", "transform": "number"},
                {"from": "ACK", "to": "acknowledged", "transform": "bool"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-06-edi-day-month-and-phone",
        {
            "source": {
                "SUPPLIER": "harbor freight co",
                "SHIP_DATE": "3 December 2026",
                "CONTACT_PHONE": "1 (206) 555-0142",
                "QTY": "008",
            },
            "target_schema": obj(
                ["supplier", "ship_date", "contact_phone", "qty"],
                {"supplier": S, "ship_date": S, "contact_phone": S, "qty": I},
            ),
            "mapping": [
                {"from": "SUPPLIER", "to": "supplier", "transform": "title"},
                {"from": "SHIP_DATE", "to": "ship_date", "transform": "date_iso"},
                {
                    "from": "CONTACT_PHONE",
                    "to": "contact_phone",
                    "transform": "phone_e164",
                },
                {"from": "QTY", "to": "qty", "transform": "number"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-07-date-variants",
        {
            "source": {
                "a": "2026-07-04",
                "b": "12/31/2025",
                "c": "Sept 9, 2024",
                "d": "7 Mar 2023",
            },
            "target_schema": obj(
                ["a", "b", "c", "d"], {"a": S, "b": S, "c": S, "d": S}
            ),
            "mapping": [
                {"from": "a", "to": "a", "transform": "date_iso"},
                {"from": "b", "to": "b", "transform": "date_iso"},
                {"from": "c", "to": "c", "transform": "date_iso"},
                {"from": "d", "to": "d", "transform": "date_iso"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-08-phone-variants",
        {
            "source": {
                "p1": "+33 1 42 68 53 00",
                "p2": "206.555.0175",
                "p3": "1-800-555-0199",
                "p4": "5551234",
            },
            "target_schema": obj(["p1", "p2", "p3"], {"p1": S, "p2": S, "p3": S}),
            "mapping": [
                {"from": "p1", "to": "p1", "transform": "phone_e164"},
                {"from": "p2", "to": "p2", "transform": "phone_e164"},
                {"from": "p3", "to": "p3", "transform": "phone_e164"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-09-defaults-blank-null-missing",
        {
            "source": {"name": "  ", "tier": None, "region": "west"},
            "target_schema": obj(
                ["name", "tier", "region", "active"],
                {"name": S, "tier": S, "region": S, "active": B, "note": S},
            ),
            "mapping": [
                {"from": "name", "to": "name", "default": "Unknown"},
                {"from": "tier", "to": "tier", "default": "free"},
                {"from": "region", "to": "region", "transform": "upper"},
                {"from": "active", "to": "active", "default": True},
                {"from": "note", "to": "note", "default": "none"},
            ],
            "strict": False,
        },
    ),
    (
        "heldout-10-missing-required-two",
        {
            "source": {"handle": "@zoe", "bio": "hello"},
            "target_schema": obj(
                ["handle", "display_name", "email"],
                {"handle": S, "display_name": S, "email": S, "bio": S},
            ),
            "mapping": [
                {"from": "handle", "to": "handle", "transform": "trim"},
                {"from": "display_name", "to": "display_name", "transform": "trim"},
                {"from": "email", "to": "email", "transform": "lower"},
                {"from": "bio", "to": "bio", "transform": "trim"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-11-extra-source-strict",
        {
            "source": {
                "given": "LUCA",
                "family": "moretti",
                "mail": "LUCA@Example.ORG",
                "created": "2026-05-06",
                "campaign": "spring",
                "utm": "em",
                "ref": "9",
            },
            "target_schema": obj(
                ["first_name", "last_name", "email", "created"],
                {"first_name": S, "last_name": S, "email": S, "created": S},
            ),
            "mapping": [
                {"from": "given", "to": "first_name", "transform": "title"},
                {"from": "family", "to": "last_name", "transform": "title"},
                {"from": "mail", "to": "email", "transform": "lower"},
                {"from": "created", "to": "created", "transform": "date_iso"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-12-strict-off-extras",
        {
            "source": {
                "id": "P-9",
                "total": "$1,000",
                "code": "ABC",
                "x": "1",
                "y": "2",
            },
            "target_schema": obj(
                ["id", "total", "code"],
                {"id": S, "total": N, "code": S},
            ),
            "mapping": [
                {"from": "id", "to": "id", "transform": "trim"},
                {"from": "total", "to": "total", "transform": "number"},
                {"from": "code", "to": "code", "transform": "lower"},
            ],
            "strict": False,
        },
    ),
    (
        "heldout-13-nested-shipping",
        {
            "source": {
                "Addr1": "  9 elm street ",
                "City": "springfield",
                "State": "il",
                "Zip": "62704",
            },
            "target_schema": {
                "type": "object",
                "required": ["shipping"],
                "properties": {
                    "shipping": {
                        "type": "object",
                        "required": ["line1", "city", "state", "zip"],
                        "properties": {"line1": S, "city": S, "state": S, "zip": S},
                    }
                },
            },
            "mapping": [
                {"from": "Addr1", "to": "shipping.line1", "transform": "trim"},
                {"from": "City", "to": "shipping.city", "transform": "title"},
                {"from": "State", "to": "shipping.state", "transform": "upper"},
                {"from": "Zip", "to": "shipping.zip", "transform": "trim"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-14-nested-missing-child",
        {
            "source": {"city": "reno", "zip": "89501"},
            "target_schema": {
                "type": "object",
                "required": ["location"],
                "properties": {
                    "location": {
                        "type": "object",
                        "required": ["city", "state", "zip"],
                        "properties": {"city": S, "state": S, "zip": S},
                    }
                },
            },
            "mapping": [
                {"from": "city", "to": "location.city", "transform": "title"},
                {"from": "zip", "to": "location.zip", "transform": "trim"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-15-type-mismatch",
        {
            "source": {"Code": "X1", "Count": "many", "Price": "$5", "Flag": "2"},
            "target_schema": obj(
                ["code", "count", "price", "flag"],
                {"code": S, "count": I, "price": N, "flag": B},
            ),
            "mapping": [
                {"from": "Code", "to": "code", "transform": "trim"},
                {"from": "Count", "to": "count", "transform": "number"},
                {"from": "Price", "to": "price", "transform": "number"},
                {"from": "Flag", "to": "flag", "transform": "bool"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-16-transform-failures",
        {
            "source": {
                "id": "R-3",
                "start": "2026-13-01",
                "phone": "12345",
                "amount": "abc",
            },
            "target_schema": obj(
                ["id", "start_date", "phone", "amount"],
                {"id": S, "start_date": S, "phone": S, "amount": N, "memo": S},
            ),
            "mapping": [
                {"from": "id", "to": "id", "transform": "trim"},
                {"from": "start", "to": "start_date", "transform": "date_iso"},
                {"from": "phone", "to": "phone", "transform": "phone_e164"},
                {"from": "amount", "to": "amount", "transform": "number"},
                {"from": "memo_source", "to": "memo", "default": "ok"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-17-number-edges",
        {
            "source": {
                "a": "$0",
                "b": "-$12.50",
                "c": "USD 1,000",
                "d": "(7.25)",
                "e": "000.50",
            },
            "target_schema": obj(
                ["a", "b", "c", "d", "e"], {"a": N, "b": N, "c": N, "d": N, "e": N}
            ),
            "mapping": [
                {"from": "a", "to": "a", "transform": "number"},
                {"from": "b", "to": "b", "transform": "number"},
                {"from": "c", "to": "c", "transform": "number"},
                {"from": "d", "to": "d", "transform": "number"},
                {"from": "e", "to": "e", "transform": "number"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-18-unknown-target-strict-off",
        {
            "source": {
                "PORT": "busan",
                "ACTIVE": "TRUE",
                "CODE": "ab-12",
                "ghost": "x",
            },
            "target_schema": obj(
                ["port", "active", "code", "note"],
                {"port": S, "active": B, "code": S, "note": S},
            ),
            "mapping": [
                {"from": "PORT", "to": "port", "transform": "lower"},
                {"from": "ACTIVE", "to": "active", "transform": "bool"},
                {"from": "CODE", "to": "code", "transform": "upper"},
                {"from": "legacy", "to": "legacy_rating"},
                {"from": "note", "to": "note", "default": "n/a"},
            ],
            "strict": False,
        },
    ),
    (
        "heldout-19-csv-contact-row",
        {
            "source": "Full Name,Email,Signup Date,Phone\n  Maya Patel , MAYA@Example.COM ,2026-01-05, 206-555-0100 ",
            "target_schema": obj(
                ["name", "email", "signup_date", "phone"],
                {"name": S, "email": S, "signup_date": S, "phone": S},
            ),
            "mapping": [
                {"from": "Full Name", "to": "name", "transform": "title"},
                {"from": "Email", "to": "email", "transform": "lower"},
                {"from": "Signup Date", "to": "signup_date", "transform": "date_iso"},
                {"from": "Phone", "to": "phone", "transform": "phone_e164"},
            ],
            "strict": True,
        },
    ),
    (
        "heldout-20-csv-edi-row",
        {
            "source": "N1,N104,DTM,AMT\nGREENWAY LTD,85001,20240229,42.75",
            "target_schema": obj(
                ["vendor", "postal_code", "invoice_date", "amount"],
                {"vendor": S, "postal_code": S, "invoice_date": S, "amount": N},
            ),
            "mapping": [
                {"from": "N1", "to": "vendor", "transform": "title"},
                {"from": "N104", "to": "postal_code", "transform": "trim"},
                {"from": "DTM", "to": "invoice_date", "transform": "date_iso"},
                {"from": "AMT", "to": "amount", "transform": "number"},
            ],
            "strict": True,
        },
    ),
]


def build_cases():
    cases = []
    for case_id, contract in CONTRACTS:
        cases.append(
            {
                "id": case_id,
                "input": json.dumps(
                    contract, ensure_ascii=False, separators=(",", ":")
                ),
                "expected": compute(contract),
            }
        )
    return cases


def main() -> int:
    cases = build_cases()
    OUT.write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(cases)} heldout cases to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
