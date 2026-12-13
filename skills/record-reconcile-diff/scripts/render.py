#!/usr/bin/env python3
"""Deterministic renderer for the record-reconcile-diff Project 90 skill.

The <=3B student does ONE bounded job: copy the two keyed tables out of the
two-source text into a flat JSON card.  This script owns every mechanical
step after that: id normalization, exact decimal parsing, the id join, the
four difference buckets, both source totals, the net variance, and the
reconciled flag.

Pure function of `--input` only (the student's JSON card).  No ground truth,
no case payload, no prose.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TOP_KEYS = ("source_a", "source_b")
RECORD_KEYS = {"id", "amount", "status"}
CURRENCY_WORD_RE = re.compile(r"(?i)\b(?:usd|eur|gbp|cad|aud)\b")
NUMERIC_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
FENCE_RE = re.compile(r"^```(?:json)?\s*\n(.*)\n```\s*$", re.S | re.I)


def _clean_amount_text(value: str) -> str | None:
    """Reduce a printed money token to a plain decimal string, or None."""
    text = str(value).strip()
    if not text:
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()
    for symbol in ("$", "\u20ac", "\u00a3", "\u00a5", "\u00a0"):
        text = text.replace(symbol, "")
    text = CURRENCY_WORD_RE.sub("", text)
    text = text.replace("\u2212", "-").replace(",", "").replace(" ", "")
    if text.startswith("+"):
        text = text[1:]
    if not NUMERIC_RE.fullmatch(text):
        return None
    if negative:
        text = "-" + text.lstrip("-")
    return text


def _amount_to_cents(value: Any, label: str, fixes: list[str]) -> int | None:
    if isinstance(value, bool) or value is None:
        fixes.append(f"FIX: `{label}` must be the printed amount text, got {value!r}.")
        return None
    if isinstance(value, (int, float)):
        text = repr(value)
    else:
        text = str(value)
    cleaned = _clean_amount_text(text)
    if cleaned is None:
        fixes.append(
            f"FIX: `{label}` is not a readable amount ({value!r}). "
            "Copy the printed number, for example 1250.00, $1,250.00, or -45.00."
        )
        return None
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        fixes.append(f"FIX: `{label}` is not a valid decimal number ({value!r}).")
        return None
    if not dec.is_finite():
        fixes.append(f"FIX: `{label}` must be a finite number, got {value!r}.")
        return None
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _normalize_id(value: Any, label: str, fixes: list[str]) -> str | None:
    if isinstance(value, bool) or value is None:
        fixes.append(f"FIX: `{label}` must be the printed record id, got {value!r}.")
        return None
    text = " ".join(str(value).split()).strip()
    if not text:
        fixes.append(f"FIX: `{label}` is empty. Copy the printed record id.")
        return None
    return text.upper()


def _normalize_status(value: Any, label: str, fixes: list[str]) -> str | None:
    if isinstance(value, bool) or value is None:
        fixes.append(f"FIX: `{label}` must be the printed status text, got {value!r}.")
        return None
    text = " ".join(str(value).split()).strip().lower().rstrip(".")
    if not text:
        fixes.append(f"FIX: `{label}` is empty. Copy the printed status.")
        return None
    return text


def _parse_card(raw_text: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys source_a and source_b."
        ]
    fenced = FENCE_RE.match(raw)
    if fenced:
        raw = fenced.group(1).strip()
    elif "```" in raw:
        return None, [
            "FIX: Remove markdown code fences (```). Output ONLY one raw JSON object starting with `{`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one raw JSON object starting with `{` and ending with `}`."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _parse_rows(
    data: dict[str, Any], key: str
) -> tuple[list[tuple[str, int, str]] | None, list[str]]:
    fixes: list[str] = []
    rows = data.get(key)
    if not isinstance(rows, list):
        return None, [f"FIX: `{key}` must be a JSON array of records."]
    parsed: list[tuple[str, int, str]] = []
    seen: set[str] = set()
    for index, item in enumerate(rows, start=1):
        label = f"{key}[{index}]"
        if not isinstance(item, dict):
            fixes.append(
                f"FIX: `{label}` must be an object with keys id, amount, status."
            )
            continue
        missing = sorted(RECORD_KEYS - set(item.keys()))
        extra = sorted(set(item.keys()) - RECORD_KEYS)
        if missing:
            fixes.append(f"FIX: `{label}` is missing keys: {', '.join(missing)}.")
        if extra:
            fixes.append(
                f"FIX: `{label}` has extra keys: {', '.join(extra)}. Keep only id, amount, status."
            )
        if missing or extra:
            continue
        rec_id = _normalize_id(item["id"], f"{label}.id", fixes)
        cents = _amount_to_cents(item["amount"], f"{label}.amount", fixes)
        status = _normalize_status(item["status"], f"{label}.status", fixes)
        if rec_id is None or cents is None or status is None:
            continue
        if rec_id in seen:
            fixes.append(
                f"FIX: Duplicate id {rec_id!r} in `{key}`. Copy each printed record exactly once."
            )
            continue
        seen.add(rec_id)
        parsed.append((rec_id, cents, status))
    return parsed, fixes


def _cents_to_number(cents: int) -> float:
    return float(Decimal(cents) / Decimal("100"))


def reconcile(
    source_a: list[tuple[str, int, str]],
    source_b: list[tuple[str, int, str]],
) -> dict[str, Any]:
    """Join two keyed tables on id and return the canonical reconciliation object."""
    a_map = {rec_id: (cents, status) for rec_id, cents, status in source_a}
    b_map = {rec_id: (cents, status) for rec_id, cents, status in source_b}

    a_ids = set(a_map)
    b_ids = set(b_map)
    matched_ids = sorted(a_ids & b_ids)
    only_in_a = sorted(a_ids - b_ids)
    only_in_b = sorted(b_ids - a_ids)

    amount_mismatches = []
    status_mismatches = []
    for rec_id in matched_ids:
        a_cents, a_status = a_map[rec_id]
        b_cents, b_status = b_map[rec_id]
        if a_cents != b_cents:
            amount_mismatches.append(
                {
                    "id": rec_id,
                    "a_amount": _cents_to_number(a_cents),
                    "b_amount": _cents_to_number(b_cents),
                    "delta": _cents_to_number(a_cents - b_cents),
                }
            )
        if a_status != b_status:
            status_mismatches.append(
                {"id": rec_id, "a_status": a_status, "b_status": b_status}
            )

    total_a_cents = sum(cents for _id, cents, _status in source_a)
    total_b_cents = sum(cents for _id, cents, _status in source_b)
    reconciled = not (only_in_a or only_in_b or amount_mismatches or status_mismatches)

    return {
        "matched_ids": matched_ids,
        "only_in_a": only_in_a,
        "only_in_b": only_in_b,
        "amount_mismatches": amount_mismatches,
        "status_mismatches": status_mismatches,
        "total_a": _cents_to_number(total_a_cents),
        "total_b": _cents_to_number(total_b_cents),
        "net_variance": _cents_to_number(total_a_cents - total_b_cents),
        "reconciled": reconciled,
    }


def render_reconciliation(raw_text: str) -> tuple[str | None, list[str]]:
    data, fixes = _parse_card(raw_text)
    if data is None:
        return None, fixes

    missing = sorted(set(TOP_KEYS) - set(data.keys()))
    extra = sorted(set(data.keys()) - set(TOP_KEYS))
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(
            f"FIX: Remove unexpected JSON keys: {', '.join(extra)}. Keep only source_a and source_b."
        )
    if fixes:
        return None, fixes

    rows_a, fixes_a = _parse_rows(data, "source_a")
    rows_b, fixes_b = _parse_rows(data, "source_b")
    fixes.extend(fixes_a)
    fixes.extend(fixes_b)
    if fixes or rows_a is None or rows_b is None:
        return None, fixes

    result = reconcile(rows_a, rows_b)
    return json.dumps(result, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()
    if args.case:
        pass

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_reconciliation(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
