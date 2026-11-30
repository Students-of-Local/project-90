#!/usr/bin/env python3
"""Deterministic two-layer checker for the shipping-tracking-extract Project 90 skill.

Layer 1 (`runtime`): checks ONLY case["input"] and candidate output (strict JSON schema,
carrier tracking regex validation, normalization invariants, and source groundedness).
Layer 2 (`grade`):   runs Layer 1 + exact match against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"merchant", "order_id", "carrier", "tracking_number", "eta_date"}

CARRIER_PATTERNS: dict[str, re.Pattern[str]] = {
    "UPS": re.compile(r"^1Z[0-9A-Z]{16}$"),
    "FedEx": re.compile(r"^(?:\d{12}|\d{15}|96\d{18,20})$"),
    "USPS": re.compile(r"^(?:9[1-5]\d{18,20}|[A-Z]{2}\d{9}US)$"),
    "DHL": re.compile(r"^(?:\d{10}|JJ?D\d{16,18})$"),
}
CARRIER_ORDER = ("UPS", "FedEx", "USPS", "DHL")

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_LIKE_RE = re.compile(r"^(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{4})$")

PLACEHOLDER_MERCHANTS = {
    "unknown", "n/a", "na", "none", "null", "tbd", "merchant", "store", "vendor",
    "seller", "ups", "fedex", "usps", "dhl",
}

MONTHS: dict[str, int] = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

EU_LOCALE_RE = re.compile(
    r"(?:\b(?:EUR|GBP|VAT|UK|United Kingdom|Europe|European|Germany|France|Ireland|Switzerland"
    r"|Austria|Netherlands|Belgium|Spain|Italy|Portugal)\b|[€£]|(?<!\d)\d{1,2}\.\d{1,2}\.\d{4}(?!\d))",
    re.I,
)


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output a single raw JSON object."]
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


def _norm_for_merchant_grounding(text: str) -> str:
    cleaned = re.sub(r"[*_`\"]+", "", text)
    cleaned = re.sub(r"(?<!\w)'|'(?!\w)", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def _safe_iso(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _extract_candidate_dates(input_text: str) -> set[str]:
    """Collect all valid calendar dates present in input_text in canonical YYYY-MM-DD form."""
    found: set[str] = set()
    is_eu = bool(EU_LOCALE_RE.search(input_text))

    for m in re.finditer(r"(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", input_text):
        iso = _safe_iso(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if iso:
            found.add(iso)

    for m in re.finditer(r"(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{4})(?!\d)", input_text):
        iso = _safe_iso(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if iso:
            found.add(iso)

    for m in re.finditer(r"(?<!\d)(\d{1,2})[/-](\d{1,2})[/-](\d{4})(?!\d)", input_text):
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a > 12:
            iso = _safe_iso(y, b, a)
        elif b > 12:
            iso = _safe_iso(y, a, b)
        elif is_eu:
            iso = _safe_iso(y, b, a)
        else:
            iso = _safe_iso(y, a, b)
        if iso:
            found.add(iso)

    for m in re.finditer(r"\b([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", input_text):
        mon = MONTHS.get(m.group(1).lower())
        if mon is not None:
            iso = _safe_iso(int(m.group(3)), mon, int(m.group(2)))
            if iso:
                found.add(iso)

    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\.?,?\s+(\d{4})\b", input_text):
        mon = MONTHS.get(m.group(2).lower())
        if mon is not None:
            iso = _safe_iso(int(m.group(3)), mon, int(m.group(1)))
            if iso:
                found.add(iso)

    return found


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    missing = sorted(REQUIRED_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - REQUIRED_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    merchant = data["merchant"]
    if not isinstance(merchant, str) or not merchant.strip():
        fixes.append("FIX: `merchant` must be a non-empty string.")
    else:
        if merchant != merchant.strip() or "  " in merchant:
            fixes.append("FIX: `merchant` must not contain leading, trailing, or repeated spaces.")
        if (merchant[0] in ('"', "'", "`", "*") and merchant[-1] == merchant[0]) or ("**" in merchant):
            fixes.append("FIX: Strip quotes or markdown wrappers from `merchant`.")
        if "@" in merchant or ("<" in merchant and ">" in merchant):
            fixes.append("FIX: `merchant` must be the store name only, without email addresses or angle brackets.")
        if len(merchant.strip()) < 2:
            fixes.append("FIX: `merchant` is too short; copy the full store or merchant name.")
        elif merchant.strip().lower() in PLACEHOLDER_MERCHANTS:
            fixes.append(f"FIX: `merchant` ({merchant!r}) is a placeholder or carrier, not the merchant name.")
        else:
            norm_m = _norm_for_merchant_grounding(merchant)
            norm_in = _norm_for_merchant_grounding(input_text)
            if not re.search(rf"(?<!\w){re.escape(norm_m)}(?!\w)", norm_in):
                fixes.append(f"FIX: `merchant` ({merchant!r}) is not grounded in the source email text.")

    order_id = data["order_id"]
    if not isinstance(order_id, str) or not order_id.strip():
        fixes.append("FIX: `order_id` must be a non-empty string.")
    else:
        if order_id != order_id.strip() or any(ch.isspace() for ch in order_id):
            fixes.append(f"FIX: `order_id` ({order_id!r}) must not contain whitespace.")
        if order_id.startswith("#"):
            fixes.append(f"FIX: Strip leading `#` from `order_id` ({order_id!r}).")
        if order_id != order_id.upper():
            fixes.append(f"FIX: `order_id` ({order_id!r}) must be uppercase.")
        if DATE_LIKE_RE.match(order_id):
            fixes.append(f"FIX: `order_id` ({order_id!r}) looks like a date, not an order ID.")
        clean_oid = order_id.lstrip("#").strip()
        if clean_oid:
            oid_pat = re.compile(rf"(?<![a-z0-9]){re.escape(clean_oid.lower())}(?![a-z0-9])")
            if not oid_pat.search(input_text.lower()):
                fixes.append(f"FIX: `order_id` ({order_id!r}) does not appear in the source email.")

    carrier = data["carrier"]
    if not isinstance(carrier, str) or carrier not in CARRIER_PATTERNS:
        fixes.append(
            f"FIX: `carrier` must be exactly one of {', '.join(CARRIER_ORDER)}, got {carrier!r}."
        )
        carrier_valid = False
    else:
        carrier_valid = True

    tracking = data["tracking_number"]
    if not isinstance(tracking, str) or not tracking.strip():
        fixes.append("FIX: `tracking_number` must be a non-empty string.")
    else:
        if any(ch.isspace() for ch in tracking) or "-" in tracking or tracking.startswith("#"):
            fixes.append(f"FIX: `tracking_number` ({tracking!r}) must have spaces, hyphens, and `#` removed.")
        if tracking != tracking.upper():
            fixes.append(f"FIX: `tracking_number` ({tracking!r}) must be uppercase.")
        if isinstance(order_id, str) and tracking == order_id:
            fixes.append("FIX: `tracking_number` must not be identical to `order_id`.")

        compact_tracking = re.sub(r"[\s-]+", "", tracking).lstrip("#").upper()
        if carrier_valid and not CARRIER_PATTERNS[carrier].match(compact_tracking):
            matched_other = [c for c in CARRIER_ORDER if c != carrier and CARRIER_PATTERNS[c].match(compact_tracking)]
            if matched_other:
                fixes.append(
                    f"FIX: `tracking_number` ({compact_tracking!r}) matches {matched_other[0]} format, not {carrier}. "
                    "Verify `carrier` and the active `tracking_number`."
                )
            else:
                fixes.append(
                    f"FIX: `tracking_number` ({compact_tracking!r}) does not match a valid {carrier} tracking pattern."
                )

        if compact_tracking:
            flex_pat = re.compile(
                r"(?<![A-Z0-9])" + r"[\s-]*".join(re.escape(ch) for ch in compact_tracking) + r"(?![A-Z0-9])"
            )
            if not flex_pat.search(input_text.upper()):
                fixes.append(f"FIX: `tracking_number` ({tracking!r}) is not grounded in the source email.")

    eta = data["eta_date"]
    if eta is not None:
        if not isinstance(eta, str) or not ISO_DATE_RE.match(eta):
            fixes.append(f"FIX: `eta_date` must be ISO `YYYY-MM-DD` or `null`, got {eta!r}.")
        else:
            try:
                y, m, d = (int(p) for p in eta.split("-"))
                date(y, m, d)
            except ValueError:
                fixes.append(f"FIX: `eta_date` ({eta!r}) is not a valid calendar date.")
            else:
                if eta not in _extract_candidate_dates(input_text):
                    fixes.append(f"FIX: `eta_date` ({eta!r}) does not match any date in the source email.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]
    for field in ("merchant", "order_id", "carrier", "tracking_number", "eta_date"):
        if data[field] != exp[field]:
            errors.append(f"FAIL: {field}={data[field]!r} expected {exp[field]!r}")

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
