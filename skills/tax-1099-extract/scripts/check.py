#!/usr/bin/env python3
"""Deterministic two-layer checker for tax-1099-extract Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and candidate output (JSON schema,
grounded tax year/payer/amounts, sorted non-zero boxes, and exact-cent box-sum).
Layer 2 (`grade`):   runs Layer 1 + exact match assertions against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REQUIRED_TOP_KEYS = {
    "form_type",
    "tax_year",
    "payer_name",
    "boxes",
    "federal_withholding",
    "gross_income",
    "box_sum",
}
REQUIRED_BOX_KEYS = {"box", "amount"}
ALLOWED_FORM_TYPES = {"1099-NEC", "1099-INT"}
ALLOWED_BOXES_BY_FORM = {
    "1099-NEC": {1, 3, 4, 5},
    "1099-INT": {1, 2, 3, 4, 5, 8},
}
PLACEHOLDER_PAYERS = {
    "tbd",
    "n/a",
    "na",
    "none",
    "null",
    "unknown",
    "payer",
    "payer name",
    "company name",
    "todo",
    "xxx",
    "redacted",
}

DOLLAR_TOKEN_RE = re.compile(
    r"(?<![\d.])\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?(?!\d)(?!\.\d)|(?<![\d.])\d+(?:\.\d{1,2})?(?!\d)(?!\.\d)"
)


def _to_cents(val: Any, label: str, fixes: list[str]) -> int | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        fixes.append(f"FIX: `{label}` must be a JSON number (not string/null/bool), got {val!r}.")
        return None
    try:
        dec = Decimal(str(val))
    except InvalidOperation:
        fixes.append(f"FIX: `{label}` is not a valid decimal number: {val!r}.")
        return None
    if not dec.is_finite():
        fixes.append(f"FIX: `{label}` must be a finite decimal number: {val!r}.")
        return None
    if dec != dec.quantize(Decimal("0.01")):
        fixes.append(f"FIX: `{label}` must have at most 2 decimal places (exact cents), got {val!r}.")
        return None
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _token_to_cents(tok: str) -> int | None:
    cleaned = tok.replace(",", "").strip()
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not dec.is_finite() or dec < 0 or dec != dec.quantize(Decimal("0.01")):
        return None
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _fmt_cents(cents: int) -> str:
    return f"{Decimal(cents) / Decimal('100'):.2f}"


def _extract_input_cents(input_text: str) -> set[int]:
    seen: set[int] = set()
    for tok in DOLLAR_TOKEN_RE.findall(input_text):
        c = _token_to_cents(tok)
        if c is not None:
            seen.add(c)
    return seen


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY the raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must start with `{` and end with `}` with no prose before or after."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _payer_in_input(payer_name: str, input_text: str) -> bool:
    norm_payer = unicodedata.normalize("NFC", payer_name)
    norm_input = unicodedata.normalize("NFC", input_text)
    collapsed_lines = [" ".join(ln.split()) for ln in norm_input.splitlines() if ln.strip()]
    collapsed_lines.append(" ".join(norm_input.split()))
    prefix = r"(?<!\w)" if norm_payer[0].isalnum() else ""
    pat = re.compile(rf"{prefix}{re.escape(norm_payer)}(?!\w)", re.I)
    return any(pat.search(hay) is not None for hay in collapsed_lines)


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    missing = sorted(REQUIRED_TOP_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - REQUIRED_TOP_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if fixes:
        return fixes

    form_type = data["form_type"]
    if not isinstance(form_type, str) or form_type not in ALLOWED_FORM_TYPES:
        fixes.append(f"FIX: `form_type` must be '1099-NEC' or '1099-INT', got {form_type!r}.")

    tax_year = data["tax_year"]
    if isinstance(tax_year, bool) or not isinstance(tax_year, int) or not (2000 <= tax_year <= 2035):
        fixes.append(f"FIX: `tax_year` must be an integer between 2000 and 2035, got {tax_year!r}.")
    elif not re.search(rf"(?<!\d){tax_year}(?!\d)", input_text):
        fixes.append(f"FIX: `tax_year` ({tax_year}) does not appear in the source text.")

    payer_name = data["payer_name"]
    if not isinstance(payer_name, str) or not payer_name.strip():
        fixes.append("FIX: `payer_name` must be a non-empty string.")
    else:
        p_clean = " ".join(payer_name.split())
        if p_clean != payer_name:
            fixes.append("FIX: `payer_name` must not contain leading/trailing or repeated whitespace.")
        elif p_clean.lower() in PLACEHOLDER_PAYERS:
            fixes.append(f"FIX: `payer_name` ({p_clean!r}) is a placeholder, not a real payer name.")
        elif p_clean.startswith(('"', "'", "`")) or p_clean.endswith(('"', "'", "`")):
            fixes.append("FIX: Remove surrounding quotes/backticks from `payer_name`.")
        elif re.search(r"\b(?:EIN|TIN|FEIN)\b", p_clean, re.I):
            fixes.append("FIX: `payer_name` must contain the organization name only (no EIN/TIN numbers).")
        elif not _payer_in_input(p_clean, input_text):
            fixes.append(
                f"FIX: `payer_name` ({p_clean!r}) does not appear verbatim in the source text."
            )

    seen_cents = _extract_input_cents(input_text)
    boxes = data["boxes"]
    box_cents: dict[int, int] = {}
    boxes_valid = True
    allowed_boxes = (
        ALLOWED_BOXES_BY_FORM.get(form_type, {1, 2, 3, 4, 5, 8})
        if isinstance(form_type, str)
        else {1, 2, 3, 4, 5, 8}
    )

    if not isinstance(boxes, list):
        fixes.append("FIX: `boxes` must be a JSON array of `{box, amount}` objects.")
        boxes_valid = False
    else:
        prev_box = -1
        for idx, item in enumerate(boxes, start=1):
            if not isinstance(item, dict):
                fixes.append(f"FIX: boxes[{idx}] must be an object.")
                boxes_valid = False
                continue
            bmissing = sorted(REQUIRED_BOX_KEYS - set(item.keys()))
            bextra = sorted(set(item.keys()) - REQUIRED_BOX_KEYS)
            if bmissing or bextra:
                fixes.append(
                    f"FIX: boxes[{idx}] must have exact keys `box` and `amount` (missing={bmissing}, extra={bextra})."
                )
                boxes_valid = False
                continue
            bnum = item["box"]
            if isinstance(bnum, bool) or not isinstance(bnum, int) or bnum not in allowed_boxes:
                fixes.append(
                    f"FIX: boxes[{idx}].box ({bnum!r}) is invalid for {form_type!r}; allowed boxes: {sorted(allowed_boxes)}."
                )
                boxes_valid = False
                continue
            if bnum in box_cents:
                fixes.append(f"FIX: Duplicate box {bnum} in `boxes`.")
                boxes_valid = False
                continue
            if bnum <= prev_box:
                fixes.append("FIX: `boxes` must be sorted ascending by `box` number.")
                boxes_valid = False
            prev_box = bnum
            amt_c = _to_cents(item["amount"], f"boxes[{idx}].amount", fixes)
            if amt_c is None:
                boxes_valid = False
                continue
            if amt_c <= 0:
                fixes.append(f"FIX: boxes[{idx}].amount must be > 0 (omit zero-value boxes from `boxes`).")
                boxes_valid = False
                continue
            if amt_c not in seen_cents:
                fixes.append(
                    f"FIX: Box {bnum} amount ({_fmt_cents(amt_c)}) does not appear in the source text."
                )
                boxes_valid = False
            box_cents[bnum] = amt_c

    fed_c = _to_cents(data["federal_withholding"], "federal_withholding", fixes)
    gross_c = _to_cents(data["gross_income"], "gross_income", fixes)
    sum_c = _to_cents(data["box_sum"], "box_sum", fixes)

    if fed_c is not None and fed_c < 0:
        fixes.append("FIX: `federal_withholding` must be >= 0.")
    if gross_c is not None and gross_c < 0:
        fixes.append("FIX: `gross_income` must be >= 0.")
    if sum_c is not None and sum_c < 0:
        fixes.append("FIX: `box_sum` must be >= 0.")

    if boxes_valid:
        expected_fed = box_cents.get(4, 0)
        if fed_c is not None and fed_c != expected_fed:
            fixes.append(
                f"FIX: `federal_withholding` ({_fmt_cents(fed_c)}) does not match Box 4 in `boxes` ({_fmt_cents(expected_fed)})."
            )
        if fed_c is not None and fed_c > 0 and fed_c not in seen_cents:
            fixes.append(
                f"FIX: `federal_withholding` ({_fmt_cents(fed_c)}) does not appear in the source text."
            )

        expected_gross = box_cents.get(1, 0) + box_cents.get(3, 0) + box_cents.get(8, 0)
        if gross_c is not None and gross_c != expected_gross:
            fixes.append(
                f"FIX: `gross_income` ({_fmt_cents(gross_c)}) does not match Box 1 + Box 3 + Box 8 ({_fmt_cents(expected_gross)})."
            )

        expected_sum = sum(box_cents.values())
        if sum_c is not None and sum_c != expected_sum:
            fixes.append(
                f"FIX: `box_sum` ({_fmt_cents(sum_c)}) does not match the sum of `boxes` ({_fmt_cents(expected_sum)})."
            )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]

    if data["form_type"] != exp["form_type"]:
        errors.append(f"FAIL: form_type={data['form_type']!r} expected {exp['form_type']!r}")
    if data["tax_year"] != exp["tax_year"]:
        errors.append(f"FAIL: tax_year={data['tax_year']!r} expected {exp['tax_year']!r}")
    if data["payer_name"] != exp["payer_name"]:
        errors.append(f"FAIL: payer_name={data['payer_name']!r} expected {exp['payer_name']!r}")

    got_boxes = [
        (b["box"], _to_cents(b["amount"], f"boxes[{idx}]", []))
        for idx, b in enumerate(data["boxes"], start=1)
    ]
    exp_boxes = [
        (b["box"], _to_cents(b["amount"], f"exp_boxes[{idx}]", []))
        for idx, b in enumerate(exp["boxes"], start=1)
    ]
    if got_boxes != exp_boxes:
        errors.append(f"FAIL: boxes={data['boxes']!r} expected {exp['boxes']!r}")

    for field in ("federal_withholding", "gross_income", "box_sum"):
        got_c = _to_cents(data[field], field, [])
        exp_c = _to_cents(exp[field], field, [])
        if got_c != exp_c:
            errors.append(f"FAIL: {field}={data[field]} expected {exp[field]}")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(str(case["input"]), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
