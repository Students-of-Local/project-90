#!/usr/bin/env python3
"""Deterministic schema field-mapping engine for the schema-field-map skill.

The student model copies the CONTRACT (source, target_schema, mapping, strict) into a card.
This renderer applies the mapping and prints the graded result object. It is the single
implementation of the mapping semantics; it never reads case or answer files.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

ABSENT = object()

MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
US_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
COMPACT_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
MONTH_D_Y_RE = re.compile(r"^([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})$")
D_MONTH_Y_RE = re.compile(r"^(\d{1,2})[\s-]+([A-Za-z]+)\.?[\s-]+(\d{4})$")
INT_RE = re.compile(r"^[+-]?\d+$")
NUM_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")

TRUE_WORDS = {"true", "t", "yes", "y", "1"}
FALSE_WORDS = {"false", "f", "no", "n", "0"}


def _fix(lines: list[str]) -> list[str]:
    return [line if line.startswith("FIX:") else "FIX: " + line for line in lines]


def _parse_card(raw: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = raw.strip()
    if not text:
        return None, _fix(["Output is empty. Copy the CONTRACT JSON object."])
    if "```" in text:
        return None, _fix(
            ["Remove markdown code fences. Output only the raw JSON card."]
        )
    try:
        card = json.loads(text)
    except json.JSONDecodeError:
        return None, _fix(
            ["Output is not valid JSON. Copy the CONTRACT and fix the punctuation."]
        )
    if not isinstance(card, dict):
        return None, _fix(["Output must be one JSON object, not a list or scalar."])
    missing = [k for k in ("source", "target_schema", "mapping") if k not in card]
    if missing:
        return None, _fix(
            [
                "The card must contain the CONTRACT keys source, target_schema, mapping, and strict. "
                "Missing: " + ", ".join(missing)
            ]
        )
    if (
        not isinstance(card["target_schema"], dict)
        or card["target_schema"].get("type") != "object"
    ):
        return None, _fix(
            ["target_schema must be a JSON Schema object with type 'object'."]
        )
    if not isinstance(card["mapping"], list):
        return None, _fix(["mapping must be a JSON array of mapping entries."])
    for idx, entry in enumerate(card["mapping"]):
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("from"), str)
            or not isinstance(entry.get("to"), str)
        ):
            return None, _fix(
                [
                    f"mapping entry {idx + 1} must be an object with string 'from' and 'to'."
                ]
            )
    return card, []


def _source_record(source: Any) -> tuple[dict[str, Any] | None, list[str]]:
    if isinstance(source, dict):
        return dict(source), []
    if isinstance(source, str):
        text = source
        if "\n" not in text and len(text) < 400:
            try:
                path = Path(text)
                if path.is_file():
                    text = path.read_text(encoding="utf-8")
            except OSError:
                text = source
        rows = [
            row
            for row in csv.reader(io.StringIO(text))
            if any(cell.strip() for cell in row)
        ]
        if len(rows) < 2:
            return None, _fix(
                ["source CSV needs a header row and exactly one data row."]
            )
        if len(rows) > 2:
            return None, _fix(["source CSV must hold exactly one data row."])
        header = [cell.strip() for cell in rows[0]]
        record: dict[str, Any] = {}
        for idx, name in enumerate(header):
            record[name] = rows[1][idx].strip() if idx < len(rows[1]) else ""
        return record, []
    return None, _fix(["source must be a JSON object or a one-row CSV string."])


def _get_path(record: dict[str, Any], path: str) -> Any:
    if path in record:
        return record[path]
    if "." in path:
        cur: Any = record
        for part in path.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return ABSENT
            cur = cur[part]
        return cur
    return ABSENT


def _schema_at(schema: dict[str, Any], path: str) -> dict[str, Any] | None:
    node: Any = schema
    for part in path.split("."):
        if not isinstance(node, dict):
            return None
        props = node.get("properties")
        if not isinstance(props, dict):
            return None
        node = props.get(part)
        if not isinstance(node, dict):
            return None
    return node


def _set_path(target: dict[str, Any], path: str, value: Any) -> bool:
    parts = path.split(".")
    cur: Any = target
    for part in parts[:-1]:
        existing = cur.get(part, ABSENT)
        if existing is ABSENT:
            cur[part] = {}
            cur = cur[part]
        elif isinstance(existing, dict):
            cur = existing
        else:
            return False
    cur[parts[-1]] = value
    return True


def _number(value: Any) -> tuple[bool, Any]:
    if isinstance(value, bool):
        return False, None
    if isinstance(value, (int, float)):
        return True, value
    if not isinstance(value, str):
        return False, None
    text = value.strip()
    negative = False
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1].strip()
        negative = True
    text = re.sub(r"(?i)usd", "", text)
    text = text.replace("$", "").replace(",", "").replace(" ", "")
    if text.startswith("-"):
        negative = not negative
        text = text[1:]
    elif text.startswith("+"):
        text = text[1:]
    if not re.fullmatch(r"\d+(?:\.\d+)?", text):
        return False, None
    number = float(text)
    if negative:
        number = -number
    if number.is_integer():
        return True, int(number)
    return True, number


def _bool(value: Any) -> tuple[bool, Any]:
    if isinstance(value, bool):
        return True, value
    if isinstance(value, int) and value in (0, 1):
        return True, bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in TRUE_WORDS:
            return True, True
        if text in FALSE_WORDS:
            return True, False
    return False, None


def _date_iso(value: Any) -> tuple[bool, Any]:
    if not isinstance(value, str):
        return False, None
    text = value.strip()
    year = month = day = None
    match = ISO_RE.match(text)
    if match:
        year, month, day = (int(match.group(i)) for i in (1, 2, 3))
    if year is None:
        match = US_RE.match(text)
        if match:
            month, day, year = (int(match.group(i)) for i in (1, 2, 3))
    if year is None:
        match = COMPACT_RE.match(text)
        if match:
            year, month, day = (int(match.group(i)) for i in (1, 2, 3))
    if year is None:
        match = MONTH_D_Y_RE.match(text)
        if match:
            name = match.group(1).lower()[:3]
            month, day, year = (
                MONTHS.get(name),
                int(match.group(2)),
                int(match.group(3)),
            )
    if year is None:
        match = D_MONTH_Y_RE.match(text)
        if match:
            name = match.group(2).lower()[:3]
            day, month, year = (
                int(match.group(1)),
                MONTHS.get(name),
                int(match.group(3)),
            )
    if not (year and month and day):
        return False, None
    try:
        valid = date(year, month, day)
    except ValueError:
        return False, None
    return True, f"{valid.year:04d}-{valid.month:02d}-{valid.day:02d}"


def _phone_e164(value: Any) -> tuple[bool, Any]:
    if isinstance(value, int) and not isinstance(value, bool):
        text = str(value)
    elif isinstance(value, str):
        text = value.strip()
    else:
        return False, None
    digits = re.sub(r"\D", "", text)
    if not digits:
        return False, None
    if text.startswith("+"):
        if 8 <= len(digits) <= 15 and not digits.startswith("0"):
            return True, "+" + digits
        return False, None
    if len(digits) == 10 and not digits.startswith("0"):
        return True, "+1" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return True, "+" + digits
    return False, None


def _text(value: Any) -> tuple[bool, str]:
    return isinstance(value, str), value if isinstance(value, str) else ""


def _transform(name: str, value: Any) -> tuple[bool, Any]:
    key = name.strip().lower()
    if key == "trim":
        ok, text = _text(value)
        return (True, text.strip()) if ok else (False, None)
    if key == "lower":
        ok, text = _text(value)
        return (True, text.lower()) if ok else (False, None)
    if key == "upper":
        ok, text = _text(value)
        return (True, text.upper()) if ok else (False, None)
    if key == "title":
        ok, text = _text(value)
        return (True, text.title()) if ok else (False, None)
    if key == "date_iso":
        return _date_iso(value)
    if key == "number":
        return _number(value)
    if key == "phone_e164":
        return _phone_e164(value)
    if key == "bool":
        return _bool(value)
    return False, None


def _as_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else str(value)
    return str(value)


def _coerce(value: Any, schema: dict[str, Any] | None) -> tuple[bool, Any]:
    if not isinstance(schema, dict):
        return False, None
    raw_type = schema.get("type")
    if raw_type is None:
        return True, value
    types = (
        [raw_type]
        if isinstance(raw_type, str)
        else [t for t in raw_type if isinstance(t, str)]
    )
    if not types:
        return True, value
    for kind in types:
        if kind == "null" and value is None:
            return True, None
        if (
            kind == "string"
            and isinstance(value, (str, int, float, bool))
            and value is not None
        ):
            return True, _as_text(value)
        if kind == "integer" and not isinstance(value, bool):
            if isinstance(value, int):
                return True, value
            if isinstance(value, float) and value.is_integer():
                return True, int(value)
            if isinstance(value, str) and INT_RE.match(value.strip()):
                return True, int(value.strip())
        if kind == "number" and not isinstance(value, bool):
            if isinstance(value, (int, float)):
                return True, value
            if isinstance(value, str) and NUM_RE.match(value.strip()):
                number = float(value.strip())
                return (True, int(number)) if number.is_integer() else (True, number)
        if kind == "boolean":
            ok, bool_value = _bool(value)
            if ok:
                return True, bool_value
        if kind == "object" and isinstance(value, dict):
            return True, value
        if kind == "array" and isinstance(value, list):
            return True, value
    return False, None


def _type_label(schema: dict[str, Any]) -> str:
    raw_type = schema.get("type")
    if isinstance(raw_type, str):
        return raw_type
    if isinstance(raw_type, list):
        return "/".join(t for t in raw_type if isinstance(t, str)) or "value"
    return "value"


def _missing_required(
    schema: dict[str, Any], mapped: dict[str, Any], prefix: str = ""
) -> list[str]:
    out: list[str] = []
    required = schema.get("required")
    props = schema.get("properties")
    if not isinstance(required, list) or not isinstance(props, dict):
        return out
    for key in required:
        if not isinstance(key, str):
            continue
        if key not in mapped:
            out.append(prefix + key)
            continue
        sub = props.get(key)
        if (
            isinstance(sub, dict)
            and sub.get("type") == "object"
            and isinstance(mapped[key], dict)
        ):
            out.extend(_missing_required(sub, mapped[key], prefix + key + "."))
    return out


def apply(card: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    record, fixes = _source_record(card["source"])
    if record is None:
        return None, fixes
    schema = card["target_schema"]
    mapping = card["mapping"]
    strict = card.get("strict", True)
    if not isinstance(strict, bool):
        strict = bool(strict)

    mapped: dict[str, Any] = {}
    warnings: list[str] = []
    used: set[str] = set()

    for entry in mapping:
        source_path = entry["from"]
        target_path = entry["to"]
        used.add(source_path.split(".")[0])
        prop = _schema_at(schema, target_path)
        if prop is None:
            warnings.append(f"unknown target field: {target_path}")
            continue
        raw = _get_path(record, source_path)
        if raw is ABSENT or raw is None or (isinstance(raw, str) and not raw.strip()):
            if "default" in entry:
                value = entry["default"]
            else:
                warnings.append(f"missing source field: {source_path}")
                continue
        else:
            transform = entry.get("transform")
            if isinstance(transform, str) and transform.strip():
                ok, value = _transform(transform, raw)
                if not ok:
                    warnings.append(
                        f"transform {transform.strip().lower()} failed for {source_path}"
                    )
                    continue
            else:
                value = raw
        ok, value = _coerce(value, prop)
        if not ok:
            warnings.append(
                f"type mismatch for {target_path}: expected {_type_label(prop)}"
            )
            continue
        if not _set_path(mapped, target_path, value):
            warnings.append(f"target path conflict: {target_path}")

    unmapped = [key for key in record if key not in used]
    if strict:
        for key in unmapped:
            warnings.append(f"unmapped source field: {key}")

    result = {
        "mapped": mapped,
        "unmapped_source": unmapped,
        "missing_required": _missing_required(schema, mapped),
        "warnings": warnings,
    }
    return result, []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    card, fixes = _parse_card(raw)
    if card is None:
        for line in fixes:
            print(line)
        return 1
    result, fixes = apply(card)
    if result is None:
        for line in fixes:
            print(line)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
