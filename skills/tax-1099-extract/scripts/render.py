#!/usr/bin/env python3
"""Deterministic renderer for tax-1099-extract Project 90 skill.

Pure function of `--input` only: normalizes flat extraction JSON (NFC Unicode,
whitespace, wrappers, labels, form type, tax year, dollar strings), validates
1099-NEC vs. 1099-INT box constraints, sorts non-zero boxes ascending, and
computes exact-cent `federal_withholding`, `gross_income`, and `box_sum`.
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

REQUIRED_INPUT_KEYS = {
    "form_type",
    "tax_year",
    "payer_name",
    "box_1",
    "box_2",
    "box_3",
    "box_4",
    "box_5",
    "box_8",
}
BOX_NUMBERS = (1, 2, 3, 4, 5, 8)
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

FENCE_BLOCK_RE = re.compile(r"^```(?:json)?\s*\n(.*)\n```\s*$", re.S | re.I)
LABEL_PREFIX_RE = re.compile(
    r"^(?:payer(?:'s)?\s*(?:name)?|issuer|from|institution|company|organization)\s*(?:->|--|[:=\-|])\s*",
    re.I,
)
TIN_SUFFIX_RE = re.compile(
    r"\s*[\(\[]?\s*(?:EIN|TIN|FEIN|Tax\s*ID)\s*[:#]?\s*[\d*X-]{4,}\s*[\)\]]?\s*$",
    re.I,
)


def _strip_wrappers(raw: str) -> str:
    text = unicodedata.normalize("NFC", raw).strip()
    for _ in range(4):
        prev = text
        text = text.strip()
        if len(text) >= 2 and (
            (text[0] == text[-1] and text[0] in ('"', "'", "`"))
            or (text[0] == "\u201c" and text[-1] == "\u201d")
            or (text[0] == "\u2018" and text[-1] == "\u2019")
        ):
            text = text[1:-1].strip()
        if len(text) >= 4 and text.startswith("**") and text.endswith("**"):
            text = text[2:-2].strip()
        if len(text) >= 4 and text.startswith("__") and text.endswith("__"):
            text = text[2:-2].strip()
        if text == prev:
            break
    return " ".join(text.split())


def _cents_to_float(cents: int) -> float:
    return float(Decimal(cents) / Decimal("100"))


def _parse_raw_json(raw_text: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object."]
    m_fence = FENCE_BLOCK_RE.match(raw)
    if m_fence:
        raw = m_fence.group(1).strip()
    elif "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY one raw JSON object."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must start with `{` and end with `}` as one raw JSON object."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _normalize_form_type(val: Any) -> tuple[str | None, str | None]:
    if not isinstance(val, str):
        return None, f"FIX: `form_type` must be a string ('1099-NEC' or '1099-INT'), got {val!r}."
    cleaned = _strip_wrappers(val).upper()
    if cleaned.startswith("FORM "):
        cleaned = cleaned[5:].strip()
    cleaned = cleaned.replace(" ", "-").replace("_", "-")
    if cleaned == "1099NEC":
        cleaned = "1099-NEC"
    elif cleaned == "1099INT":
        cleaned = "1099-INT"
    if cleaned not in {"1099-NEC", "1099-INT"}:
        return None, f"FIX: `form_type` must be '1099-NEC' or '1099-INT', got {val!r}."
    return cleaned, None


def _normalize_tax_year(val: Any) -> tuple[int | None, str | None]:
    if isinstance(val, bool):
        return None, f"FIX: `tax_year` must be a 4-digit integer, got {val!r}."
    year: int | None = None
    if isinstance(val, int):
        year = val
    elif isinstance(val, float) and val.is_integer():
        year = int(val)
    elif isinstance(val, str):
        cleaned = _strip_wrappers(val)
        m = re.fullmatch(r"(?:TY|TAX\s*YEAR)?\s*:?\s*(\d{4})", cleaned, re.I)
        if m:
            year = int(m.group(1))
    if year is None or not (2000 <= year <= 2035):
        return None, f"FIX: `tax_year` must be a valid 4-digit tax year (2000-2035), got {val!r}."
    return year, None


def _normalize_payer_name(val: Any) -> tuple[str | None, str | None]:
    if not isinstance(val, str):
        return None, f"FIX: `payer_name` must be a non-empty string, got {val!r}."
    cleaned = _strip_wrappers(val)
    cleaned = LABEL_PREFIX_RE.sub("", cleaned).strip()
    cleaned = TIN_SUFFIX_RE.sub("", cleaned).strip()
    cleaned = cleaned.rstrip(",;:|").strip()
    cleaned = _strip_wrappers(cleaned)
    if not cleaned or cleaned.lower() in PLACEHOLDER_PAYERS:
        return None, "FIX: `payer_name` must be a real payer organization name."
    return cleaned, None


def _parse_box_cents(val: Any, label: str) -> tuple[int | None, str | None]:
    if isinstance(val, bool):
        return None, f"FIX: `{label}` must be a dollar string or number, got boolean."
    if val is None:
        return 0, None
    if isinstance(val, (int, float)):
        try:
            dec = Decimal(str(val))
        except InvalidOperation:
            return None, f"FIX: `{label}` is not a valid decimal number ({val!r})."
        if not dec.is_finite() or dec < 0:
            return None, f"FIX: `{label}` must be >= 0.00, got {val!r}."
        if dec != dec.quantize(Decimal("0.01")):
            return None, f"FIX: `{label}` must have at most 2 decimal places, got {val!r}."
        return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)), None
    if not isinstance(val, str):
        return None, f"FIX: `{label}` must be a string or number, got {val!r}."

    cleaned = _strip_wrappers(val)
    if not cleaned or cleaned.lower() in {"none", "n/a", "na", "nil", "-", "--", "zero", "absent"}:
        return 0, None

    norm = cleaned
    for prefix in ("USD", "US$", "$"):
        if norm.upper().startswith(prefix):
            norm = norm[len(prefix) :].strip()
    if norm.upper().endswith("USD"):
        norm = norm[:-3].strip()
    if norm.startswith("$"):
        norm = norm[1:].strip()
    norm = norm.replace(",", "").replace(" ", "")

    if not re.fullmatch(r"-?\d+(?:\.\d{1,2})?", norm):
        return None, f"FIX: `{label}` could not be parsed as a valid dollar amount ({val!r})."
    dec = Decimal(norm)
    if dec < 0:
        return None, f"FIX: `{label}` must be >= 0.00, got {val!r}."
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)), None


def render_extraction(raw_text: str) -> tuple[str | None, list[str]]:
    data, fixes = _parse_raw_json(raw_text)
    if data is None:
        return None, fixes

    missing = sorted(REQUIRED_INPUT_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - REQUIRED_INPUT_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected JSON keys: {', '.join(extra)}.")
    if fixes:
        return None, fixes

    form_type, err = _normalize_form_type(data["form_type"])
    if err:
        fixes.append(err)

    tax_year, err = _normalize_tax_year(data["tax_year"])
    if err:
        fixes.append(err)

    payer_name, err = _normalize_payer_name(data["payer_name"])
    if err:
        fixes.append(err)

    cents_map: dict[int, int] = {}
    for bnum in BOX_NUMBERS:
        key = f"box_{bnum}"
        c, berr = _parse_box_cents(data[key], key)
        if berr:
            fixes.append(berr)
        elif c is not None:
            cents_map[bnum] = c

    if fixes or form_type is None or tax_year is None or payer_name is None:
        return None, fixes

    if form_type == "1099-NEC":
        bad_nec = [b for b in (2, 8) if cents_map[b] > 0]
        if bad_nec:
            names = ", ".join(f"box_{b}" for b in bad_nec)
            return None, [
                f"FIX: Non-zero dollar value in {names} is invalid for Form 1099-NEC "
                "(only box_1, box_3, box_4, and box_5 carry dollar amounts on 1099-NEC)."
            ]

    boxes = [
        {"box": bnum, "amount": _cents_to_float(cents_map[bnum])}
        for bnum in BOX_NUMBERS
        if cents_map[bnum] > 0
    ]
    gross_cents = cents_map[1] + cents_map[3] + cents_map[8]
    box_sum_cents = sum(cents_map[bnum] for bnum in BOX_NUMBERS)

    out = {
        "form_type": form_type,
        "tax_year": tax_year,
        "payer_name": payer_name,
        "boxes": boxes,
        "federal_withholding": _cents_to_float(cents_map[4]),
        "gross_income": _cents_to_float(gross_cents),
        "box_sum": _cents_to_float(box_sum_cents),
    }
    return json.dumps(out, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()
    if args.case:
        pass

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_extraction(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
