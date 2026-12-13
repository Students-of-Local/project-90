#!/usr/bin/env python3
"""Deterministic two-layer checker for the record-reconcile-diff Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and the rendered reconciliation.
  It re-parses the two SOURCE blocks, re-runs the id join, and requires the
  rendered object to equal that independent computation exactly.  This catches
  dropped records, invented records, copied totals, and cross-case answers.
Layer 2 (`grade`):   runs Layer 1 + an exact match against case["expected"].
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TOP_KEYS = {
    "matched_ids",
    "only_in_a",
    "only_in_b",
    "amount_mismatches",
    "status_mismatches",
    "total_a",
    "total_b",
    "net_variance",
    "reconciled",
}
MISMATCH_KEYS = {"id", "a_amount", "b_amount", "delta"}
STATUS_KEYS = {"id", "a_status", "b_status"}
NUMERIC_FIELDS = ("total_a", "total_b", "net_variance")
CURRENCY_WORD_RE = re.compile(r"(?i)\b(?:usd|eur|gbp|cad|aud)\b")
NUMERIC_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
SOURCE_A_RE = re.compile(r"^SOURCE_A\s*:\s*(.*)$", re.I)
SOURCE_B_RE = re.compile(r"^SOURCE_B\s*:\s*(.*)$", re.I)


def _clean_amount_text(value: str) -> str | None:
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


def _to_cents(val: Any) -> int | None:
    """Exact cents for a JSON number, or None when it is not cent-exact."""
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    try:
        dec = Decimal(str(val))
    except InvalidOperation:
        return None
    if not dec.is_finite():
        return None
    if dec != dec.quantize(Decimal("0.01")):
        return None
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _normalize_id(text: str) -> str:
    return " ".join(text.split()).strip().upper()


def _normalize_status(text: str) -> str:
    return " ".join(text.split()).strip().lower().rstrip(".")


def _parse_rendered(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. The renderer must emit one reconciliation JSON object."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences (```). Output ONLY the reconciliation JSON object."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one JSON object starting with `{` and ending with `}`."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _parse_source_block(
    lines: list[str],
) -> tuple[list[tuple[str, int, str]], bool, list[str]]:
    """Parse `id | amount | status` record lines; return (rows, duplicate_ok, fixes)."""
    rows: list[tuple[str, int, str]] = []
    seen: set[str] = set()
    fixes: list[str] = []
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        parts = [part.strip() for part in line.split("|")]
        if len(parts) != 3:
            continue
        id_part, amount_part, status_part = parts
        if not id_part or not status_part or id_part.endswith(":"):
            continue
        cleaned = _clean_amount_text(amount_part)
        if cleaned is None:
            continue
        try:
            dec = Decimal(cleaned)
        except InvalidOperation:
            continue
        if not dec.is_finite():
            continue
        cents = int(
            (dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        rec_id = _normalize_id(id_part)
        if not rec_id:
            continue
        if rec_id in seen:
            fixes.append(
                f"FIX: Source text repeats id {rec_id!r} inside one block; the case is ambiguous."
            )
            continue
        seen.add(rec_id)
        rows.append((rec_id, cents, _normalize_status(status_part)))
    return rows, True, fixes


def _parse_sources(
    text: str,
) -> tuple[
    list[tuple[str, int, str]] | None, list[tuple[str, int, str]] | None, list[str]
]:
    lines = text.splitlines()
    block_a: list[str] = []
    block_b: list[str] = []
    current: list[str] | None = None
    found_a = False
    found_b = False
    for line in lines:
        stripped = line.strip()
        if SOURCE_A_RE.match(stripped):
            found_a = True
            current = block_a
            continue
        if SOURCE_B_RE.match(stripped):
            found_b = True
            current = block_b
            continue
        if current is not None:
            current.append(line)

    fixes: list[str] = []
    if not found_a:
        fixes.append(
            "FIX: Source text has no SOURCE_A: block, so the reconciliation cannot be verified."
        )
    if not found_b:
        fixes.append(
            "FIX: Source text has no SOURCE_B: block, so the reconciliation cannot be verified."
        )
    if fixes:
        return None, None, fixes

    rows_a, _ok_a, fixes_a = _parse_source_block(block_a)
    rows_b, _ok_b, fixes_b = _parse_source_block(block_b)
    fixes.extend(fixes_a)
    fixes.extend(fixes_b)
    if not rows_a:
        fixes.append(
            "FIX: No SOURCE_A records could be read from the `id | amount | status` lines."
        )
    if not rows_b:
        fixes.append(
            "FIX: No SOURCE_B records could be read from the `id | amount | status` lines."
        )
    if fixes:
        return None, None, fixes
    return rows_a, rows_b, []


def _expected_reconciliation(
    source_a: list[tuple[str, int, str]],
    source_b: list[tuple[str, int, str]],
) -> dict[str, Any]:
    a_map = {rec_id: (cents, status) for rec_id, cents, status in source_a}
    b_map = {rec_id: (cents, status) for rec_id, cents, status in source_b}
    a_ids = set(a_map)
    b_ids = set(b_map)
    matched_ids = sorted(a_ids & b_ids)

    amount_mismatches = []
    status_mismatches = []
    for rec_id in matched_ids:
        a_cents, a_status = a_map[rec_id]
        b_cents, b_status = b_map[rec_id]
        if a_cents != b_cents:
            amount_mismatches.append(
                {
                    "id": rec_id,
                    "a_cents": a_cents,
                    "b_cents": b_cents,
                    "delta_cents": a_cents - b_cents,
                }
            )
        if a_status != b_status:
            status_mismatches.append(
                {"id": rec_id, "a_status": a_status, "b_status": b_status}
            )

    total_a_cents = sum(cents for _id, cents, _status in source_a)
    total_b_cents = sum(cents for _id, cents, _status in source_b)
    return {
        "matched_ids": matched_ids,
        "only_in_a": sorted(a_ids - b_ids),
        "only_in_b": sorted(b_ids - a_ids),
        "amount_mismatches": amount_mismatches,
        "status_mismatches": status_mismatches,
        "total_a_cents": total_a_cents,
        "total_b_cents": total_b_cents,
        "net_variance_cents": total_a_cents - total_b_cents,
        "reconciled": not (
            (a_ids - b_ids) or (b_ids - a_ids) or amount_mismatches or status_mismatches
        ),
    }


def _check_id_list(data: dict[str, Any], key: str, fixes: list[str]) -> list[str]:
    value = data.get(key)
    if not isinstance(value, list):
        fixes.append(f"FIX: `{key}` must be a JSON array of id strings.")
        return []
    cleaned: list[str] = []
    for index, item in enumerate(value, start=1):
        if not isinstance(item, str) or not item.strip():
            fixes.append(
                f"FIX: `{key}[{index}]` must be a non-empty id string, got {item!r}."
            )
            continue
        norm = _normalize_id(item)
        if norm != item:
            fixes.append(
                f"FIX: `{key}[{index}]` ({item!r}) must be the trimmed uppercase id {norm!r}."
            )
        cleaned.append(norm)
    if cleaned != sorted(cleaned):
        fixes.append(f"FIX: `{key}` must be sorted in ascending id order.")
    if len(cleaned) != len(set(cleaned)):
        fixes.append(f"FIX: `{key}` must not repeat an id.")
    return cleaned


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_rendered(output)
    if data is None:
        return fixes

    missing = sorted(TOP_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - TOP_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected JSON keys: {', '.join(extra)}.")
    if fixes:
        return fixes

    matched = _check_id_list(data, "matched_ids", fixes)
    only_a = _check_id_list(data, "only_in_a", fixes)
    only_b = _check_id_list(data, "only_in_b", fixes)

    overlap = (set(matched) & (set(only_a) | set(only_b))) | (set(only_a) & set(only_b))
    if overlap:
        fixes.append(
            f"FIX: Ids must appear in exactly one bucket; repeated across buckets: {sorted(overlap)}."
        )

    mismatch_cents: dict[str, tuple[int, int, int]] = {}
    raw_mismatches = data.get("amount_mismatches")
    if not isinstance(raw_mismatches, list):
        fixes.append("FIX: `amount_mismatches` must be a JSON array.")
        raw_mismatches = []
    for index, item in enumerate(raw_mismatches, start=1):
        label = f"amount_mismatches[{index}]"
        if not isinstance(item, dict):
            fixes.append(
                f"FIX: `{label}` must be an object with id, a_amount, b_amount, delta."
            )
            continue
        if set(item.keys()) != MISMATCH_KEYS:
            fixes.append(
                f"FIX: `{label}` must have exactly the keys id, a_amount, b_amount, delta."
            )
            continue
        rec_id = item["id"]
        if not isinstance(rec_id, str) or not rec_id:
            fixes.append(f"FIX: `{label}.id` must be a non-empty id string.")
            continue
        a_c = _to_cents(item["a_amount"])
        b_c = _to_cents(item["b_amount"])
        d_c = _to_cents(item["delta"])
        if a_c is None or b_c is None or d_c is None:
            fixes.append(
                f"FIX: `{label}` amounts and delta must be cent-exact JSON numbers."
            )
            continue
        if rec_id in mismatch_cents:
            fixes.append(f"FIX: `amount_mismatches` repeats id {rec_id!r}.")
            continue
        mismatch_cents[rec_id] = (a_c, b_c, d_c)
    ids_in_order = [
        item["id"]
        for item in raw_mismatches
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ]
    if ids_in_order != sorted(ids_in_order):
        fixes.append("FIX: `amount_mismatches` must be sorted in ascending id order.")

    status_cents: dict[str, tuple[str, str]] = {}
    raw_status = data.get("status_mismatches")
    if not isinstance(raw_status, list):
        fixes.append("FIX: `status_mismatches` must be a JSON array.")
        raw_status = []
    for index, item in enumerate(raw_status, start=1):
        label = f"status_mismatches[{index}]"
        if not isinstance(item, dict):
            fixes.append(
                f"FIX: `{label}` must be an object with id, a_status, b_status."
            )
            continue
        if set(item.keys()) != STATUS_KEYS:
            fixes.append(
                f"FIX: `{label}` must have exactly the keys id, a_status, b_status."
            )
            continue
        rec_id = item["id"]
        a_status = item["a_status"]
        b_status = item["b_status"]
        if not isinstance(rec_id, str) or not rec_id:
            fixes.append(f"FIX: `{label}.id` must be a non-empty id string.")
            continue
        if (
            not isinstance(a_status, str)
            or not isinstance(b_status, str)
            or not a_status
            or not b_status
        ):
            fixes.append(f"FIX: `{label}` statuses must be non-empty strings.")
            continue
        if (
            _normalize_status(a_status) != a_status
            or _normalize_status(b_status) != b_status
        ):
            fixes.append(f"FIX: `{label}` statuses must be trimmed lowercase text.")
        if rec_id in status_cents:
            fixes.append(f"FIX: `status_mismatches` repeats id {rec_id!r}.")
            continue
        status_cents[rec_id] = (a_status, b_status)
    status_order = [
        item["id"]
        for item in raw_status
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ]
    if status_order != sorted(status_order):
        fixes.append("FIX: `status_mismatches` must be sorted in ascending id order.")

    numeric: dict[str, int] = {}
    for field in NUMERIC_FIELDS:
        cents = _to_cents(data.get(field))
        if cents is None:
            fixes.append(
                f"FIX: `{field}` must be a cent-exact JSON number, got {data.get(field)!r}."
            )
        else:
            numeric[field] = cents

    if not isinstance(data.get("reconciled"), bool):
        fixes.append("FIX: `reconciled` must be a JSON boolean (true or false).")

    if len(numeric) == len(NUMERIC_FIELDS):
        if numeric["net_variance"] != numeric["total_a"] - numeric["total_b"]:
            fixes.append("FIX: `net_variance` must equal total_a minus total_b.")
    empty_buckets = (
        not only_a and not only_b and not mismatch_cents and not status_cents
    )
    if isinstance(data.get("reconciled"), bool) and data["reconciled"] != empty_buckets:
        fixes.append(
            "FIX: `reconciled` must be true only when matched_ids, only_in_a, only_in_b, "
            "amount_mismatches, and status_mismatches are all empty."
        )

    rows_a, rows_b, source_fixes = _parse_sources(input_text)
    fixes.extend(source_fixes)
    if rows_a is None or rows_b is None:
        return fixes
    expected = _expected_reconciliation(rows_a, rows_b)

    if matched != expected["matched_ids"]:
        fixes.append(
            "FIX: `matched_ids` must list every id that appears in both SOURCE blocks, "
            "once each and in ascending order; copy every SOURCE_A and SOURCE_B record."
        )
    if only_a != expected["only_in_a"]:
        fixes.append(
            "FIX: `only_in_a` must list every SOURCE_A id that has no SOURCE_B record."
        )
    if only_b != expected["only_in_b"]:
        fixes.append(
            "FIX: `only_in_b` must list every SOURCE_B id that has no SOURCE_A record."
        )

    exp_amounts = {item["id"]: item for item in expected["amount_mismatches"]}
    if set(mismatch_cents) != set(exp_amounts):
        fixes.append(
            "FIX: `amount_mismatches` must cover exactly the matched ids whose SOURCE_A "
            "and SOURCE_B amounts differ, once each."
        )
    else:
        for rec_id, (a_c, b_c, d_c) in mismatch_cents.items():
            exp = exp_amounts[rec_id]
            if (a_c, b_c, d_c) != (exp["a_cents"], exp["b_cents"], exp["delta_cents"]):
                fixes.append(
                    "FIX: each `amount_mismatches` entry must report a_amount from SOURCE_A, "
                    "b_amount from SOURCE_B, and delta = a_amount - b_amount."
                )

    exp_status = {
        item["id"]: (item["a_status"], item["b_status"])
        for item in expected["status_mismatches"]
    }
    if status_cents != exp_status:
        fixes.append(
            "FIX: `status_mismatches` must list every matched id whose SOURCE_A and "
            "SOURCE_B status text differ, with both statuses copied exactly."
        )

    if len(numeric) == len(NUMERIC_FIELDS):
        rules = {
            "total_a": "the exact sum of the SOURCE_A amounts",
            "total_b": "the exact sum of the SOURCE_B amounts",
            "net_variance": "total_a minus total_b",
        }
        for field, exp_key in (
            ("total_a", "total_a_cents"),
            ("total_b", "total_b_cents"),
            ("net_variance", "net_variance_cents"),
        ):
            if numeric[field] != expected[exp_key]:
                fixes.append(f"FIX: `{field}` must equal {rules[field]}.")

    if (
        isinstance(data.get("reconciled"), bool)
        and data["reconciled"] != expected["reconciled"]
    ):
        fixes.append(
            "FIX: `reconciled` must be true only when both sources match on every id, "
            "amount, and status."
        )

    return fixes


def _diff_expected(data: dict[str, Any], exp: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in ("matched_ids", "only_in_a", "only_in_b"):
        if data.get(key) != exp.get(key):
            errors.append(f"FAIL: {key}={data.get(key)!r} expected {exp.get(key)!r}")

    got_amounts = [
        (
            item.get("id"),
            _to_cents(item.get("a_amount")),
            _to_cents(item.get("b_amount")),
            _to_cents(item.get("delta")),
        )
        for item in data.get("amount_mismatches", [])
    ]
    exp_amounts = [
        (
            item.get("id"),
            _to_cents(item.get("a_amount")),
            _to_cents(item.get("b_amount")),
            _to_cents(item.get("delta")),
        )
        for item in exp.get("amount_mismatches", [])
    ]
    if got_amounts != exp_amounts:
        errors.append(
            f"FAIL: amount_mismatches={data.get('amount_mismatches')!r} expected {exp.get('amount_mismatches')!r}"
        )

    if data.get("status_mismatches") != exp.get("status_mismatches"):
        errors.append(
            f"FAIL: status_mismatches={data.get('status_mismatches')!r} expected {exp.get('status_mismatches')!r}"
        )

    for field in NUMERIC_FIELDS:
        if _to_cents(data.get(field)) != _to_cents(exp.get(field)):
            errors.append(
                f"FAIL: {field}={data.get(field)!r} expected {exp.get(field)!r}"
            )

    if data.get("reconciled") is not exp.get("reconciled"):
        errors.append(
            f"FAIL: reconciled={data.get('reconciled')!r} expected {exp.get('reconciled')!r}"
        )
    return errors


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors
    data = json.loads(output.strip())
    errors.extend(_diff_expected(data, case["expected"]))
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(str(case["input"]), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
