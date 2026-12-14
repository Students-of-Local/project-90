#!/usr/bin/env python3
"""Deterministic renderer for the quarterly-estimated-tax-calc Project 90 skill.

A <=3B student reads one taxpayer brief and emits one flat JSON card of seven fields.
This script owns every rule and every date: filing-status normalization, the prior-year
safe-harbor multiplier (100% or 110%), the 90% current-year safe harbor, the $1,000
de minimis test, the lower-of safe-harbor choice, the even four-way split with any odd
cents on Q1, and the four IRS installment dates rolled forward to Monday on a weekend.
The model never computes an amount or a date.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

CARD_KEYS = (
    "taxpayer_id",
    "tax_year",
    "filing_status",
    "prior_year_agi",
    "prior_year_tax",
    "current_year_est_tax",
    "current_year_withholding",
)
REQUIRED_KEYS = CARD_KEYS[:-1]
ALLOWED_KEYS = set(CARD_KEYS)

MONEY_FIELDS = (
    "prior_year_agi",
    "prior_year_tax",
    "current_year_est_tax",
    "current_year_withholding",
)

STATUS_ALIASES = {
    "single": "single",
    "filer_single": "single",
    "unmarried": "single",
    "mfj": "mfj",
    "married_filing_jointly": "mfj",
    "married_joint": "mfj",
    "married_jointly": "mfj",
    "joint": "mfj",
    "mfs": "mfs",
    "married_filing_separately": "mfs",
    "married_separate": "mfs",
    "married_separately": "mfs",
    "separate": "mfs",
    "hoh": "hoh",
    "head_of_household": "hoh",
    "head_household": "hoh",
}

STATUS_HINTS = "single, mfj, mfs, hoh"

CENT = Decimal("0.01")
NINETY = Decimal("0.90")
ONE = Decimal("1.00")
HIGH = Decimal("1.10")
HIGH_EARNER_THRESHOLD = Decimal("150000")
HIGH_EARNER_THRESHOLD_MFS = Decimal("75000")
DE_MINIMIS = Decimal("1000")
MAX_MONEY = Decimal("1000000000")
MIN_TAX_YEAR = 1900
MAX_TAX_YEAR = 2200
MAX_ID_CHARS = 80

CURRENCY_RE = re.compile(r"(?i)\b(?:usd|dollars?)\b")
DIGITS_RE = re.compile(r"^[+]?\d+$")


def _normalize_status(raw: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw, str):
        return None, f"FIX: filing_status must be a string. Use one of: {STATUS_HINTS}."
    key = re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_")
    status = STATUS_ALIASES.get(key)
    if status is None:
        return None, f"FIX: filing_status {raw!r} is not allowed. Use one of: {STATUS_HINTS}."
    return status, None


def _parse_tax_year(raw: Any) -> tuple[int | None, str | None]:
    if isinstance(raw, bool):
        return None, "FIX: tax_year must be a whole year such as 2026."
    if isinstance(raw, int):
        year = raw
    elif isinstance(raw, float):
        if not math.isfinite(raw) or not raw.is_integer():
            return None, "FIX: tax_year must be a whole year such as 2026."
        year = int(raw)
    elif isinstance(raw, str):
        text = raw.strip().strip('"').strip("'").strip()
        m = DIGITS_RE.match(text)
        if not m:
            return None, "FIX: tax_year must be a whole year such as 2026."
        year = int(text.lstrip("+"))
    else:
        return None, "FIX: tax_year must be a whole year such as 2026."
    if year < MIN_TAX_YEAR or year > MAX_TAX_YEAR:
        return None, f"FIX: tax_year must be between {MIN_TAX_YEAR} and {MAX_TAX_YEAR}."
    return year, None


def _parse_money(raw: Any, field: str) -> tuple[Decimal | None, str | None]:
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return None, f"FIX: {field} must be a plain dollar amount copied from the brief."
    if isinstance(raw, int):
        dec = Decimal(raw)
    elif isinstance(raw, float):
        if not math.isfinite(raw):
            return None, f"FIX: {field} must be a finite dollar amount."
        dec = Decimal(str(raw))
    else:
        text = raw.strip()
        if any(sym in text for sym in ("(", "\u2212")) or text.startswith("-"):
            return None, f"FIX: {field} must be zero or a positive dollar amount."
        text = text.replace("$", "").replace(",", "").replace("\u00a0", "").replace(" ", "")
        text = CURRENCY_RE.sub("", text).rstrip(".")
        if text.startswith("+"):
            text = text[1:]
        if not re.fullmatch(r"\d+(?:\.\d+)?", text):
            return None, f"FIX: {field} must be a plain dollar amount copied from the brief."
        try:
            dec = Decimal(text)
        except InvalidOperation:
            return None, f"FIX: {field} must be a plain dollar amount copied from the brief."
    if not dec.is_finite():
        return None, f"FIX: {field} must be a finite dollar amount."
    if dec < 0:
        return None, f"FIX: {field} must be zero or a positive dollar amount."
    if dec > MAX_MONEY:
        return None, f"FIX: {field} is too large for a tax worksheet."
    if dec != dec.quantize(CENT):
        return None, f"FIX: {field} must be exact to the cent (at most two decimal places)."
    return dec, None


def _normalize_taxpayer_id(raw: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw, str):
        return None, "FIX: taxpayer_id must be a string copied from the brief."
    text = raw.strip()
    for wrapper in ('"', "'"):
        if len(text) >= 2 and text.startswith(wrapper) and text.endswith(wrapper):
            text = text[1:-1].strip()
    if not text:
        return None, "FIX: taxpayer_id must be the Taxpayer ID printed in the brief."
    if any(ord(ch) < 32 for ch in text):
        return None, "FIX: taxpayer_id must be a plain printed reference code."
    if len(text) > MAX_ID_CHARS:
        return None, f"FIX: taxpayer_id is too long (max {MAX_ID_CHARS} characters)."
    return text, None


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _roll_weekend(day: date) -> date:
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _installment_dates(tax_year: int) -> list[date]:
    return [
        _roll_weekend(date(tax_year, 4, 15)),
        _roll_weekend(date(tax_year, 6, 15)),
        _roll_weekend(date(tax_year, 9, 15)),
        _roll_weekend(date(tax_year + 1, 1, 15)),
    ]


def _split_quarters(net: Decimal) -> list[Decimal]:
    cents = int((net * 100).to_integral_value(rounding=ROUND_HALF_UP))
    base, rem = divmod(cents, 4)
    parts = (base + rem, base, base, base)
    return [Decimal(part) / 100 for part in parts]


def compute_payload(
    taxpayer_id: str,
    tax_year: int,
    filing_status: str,
    prior_year_agi: Decimal,
    prior_year_tax: Decimal,
    current_year_est_tax: Decimal,
    current_year_withholding: Decimal,
) -> dict[str, Any]:
    threshold = HIGH_EARNER_THRESHOLD_MFS if filing_status == "mfs" else HIGH_EARNER_THRESHOLD
    multiplier = HIGH if prior_year_agi > threshold else ONE
    multiplier_pct = 110 if multiplier == HIGH else 100

    safe_harbor_current_90 = _q2(current_year_est_tax * NINETY)
    safe_harbor_prior = _q2(prior_year_tax * multiplier)
    required = min(safe_harbor_current_90, safe_harbor_prior)
    net = max(Decimal("0.00"), _q2(required - current_year_withholding))

    exempt = (current_year_est_tax - current_year_withholding) < DE_MINIMIS
    if exempt:
        estimated_tax_required = False
        net = Decimal("0.00")
        basis = "exempt_under_1000"
    else:
        estimated_tax_required = True
        if safe_harbor_current_90 <= safe_harbor_prior:
            basis = "current_90"
        elif multiplier_pct == 110:
            basis = "prior_110"
        else:
            basis = "prior_100"

    amounts = _split_quarters(net)
    installments = [
        {"quarter": f"Q{idx + 1}", "due_date": due.isoformat(), "amount": float(amounts[idx])}
        for idx, due in enumerate(_installment_dates(tax_year))
    ]
    return {
        "taxpayer_id": taxpayer_id,
        "tax_year": tax_year,
        "prior_year_multiplier_pct": multiplier_pct,
        "safe_harbor_basis": basis,
        "required_annual_payment": float(required),
        "net_estimated_due": float(net),
        "estimated_tax_required": estimated_tax_required,
        "installments": installments,
    }


def render_card_json(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: "
            "taxpayer_id, tax_year, filing_status, prior_year_agi, prior_year_tax, "
            "current_year_est_tax, current_year_withholding."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with an opening brace."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single raw JSON object that starts with an opening brace and ends with a closing brace."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object."]

    keys = set(data.keys())
    missing = [key for key in REQUIRED_KEYS if key not in keys]
    extra = sorted(keys - ALLOWED_KEYS)
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    if extra:
        return None, [f"FIX: Remove unexpected JSON keys: {', '.join(extra)}."]

    fixes: list[str] = []

    taxpayer_id, err = _normalize_taxpayer_id(data["taxpayer_id"])
    if err:
        fixes.append(err)

    tax_year, err = _parse_tax_year(data["tax_year"])
    if err:
        fixes.append(err)

    filing_status, err = _normalize_status(data["filing_status"])
    if err:
        fixes.append(err)

    values: dict[str, Decimal] = {}
    for field in MONEY_FIELDS:
        if field == "current_year_withholding" and field not in keys:
            values[field] = Decimal("0.00")
            continue
        dec, err = _parse_money(data.get(field), field)
        if err:
            fixes.append(err)
        elif dec is not None:
            values[field] = dec

    if fixes or taxpayer_id is None or tax_year is None or filing_status is None or len(values) != 4:
        return None, fixes

    payload = compute_payload(
        taxpayer_id,
        tax_year,
        filing_status,
        values["prior_year_agi"],
        values["prior_year_tax"],
        values["current_year_est_tax"],
        values["current_year_withholding"],
    )
    return json.dumps(payload, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument(
        "--case",
        default=None,
        help="Accepted for CLI compatibility; ignored by this pure renderer.",
    )
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_card_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
