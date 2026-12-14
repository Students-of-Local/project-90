#!/usr/bin/env python3
"""Deterministic two-layer checker for the quarterly-estimated-tax-calc Project 90 skill.

Layer 1 (`runtime`): inspects ONLY the case input and the rendered canonical JSON. It proves
the artifact is well formed and internally consistent: exact key set, real types, four
installments in Q1..Q4 order, weekday ISO due dates, an even split whose parts sum exactly
to net_estimated_due, and -- because runtime_reads_input is true -- every value recomputed
from the taxpayer brief matches the artifact.
Layer 2 (`grade`): runs Layer 1, then compares every field against case["expected"] exactly.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

OUTPUT_KEYS = (
    "taxpayer_id",
    "tax_year",
    "prior_year_multiplier_pct",
    "safe_harbor_basis",
    "required_annual_payment",
    "net_estimated_due",
    "estimated_tax_required",
    "installments",
)
INSTALLMENT_KEYS = {"quarter", "due_date", "amount"}
QUARTERS = ("Q1", "Q2", "Q3", "Q4")
BASES = {"current_90", "prior_100", "prior_110", "exempt_under_1000"}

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

LABEL_FIELDS = {
    "taxpayer_id": ("taxpayer_id", "taxpayer", "taxpayer_reference", "taxpayer_reference_id", "client_id"),
    "tax_year": ("tax_year", "year", "estimate_year", "calendar_year"),
    "filing_status": ("filing_status", "status"),
    "prior_year_agi": ("prior_year_agi", "prior_agi", "prior_year_adjusted_gross_income", "last_year_agi"),
    "prior_year_tax": ("prior_year_tax", "prior_tax", "prior_year_total_tax", "last_year_tax"),
    "current_year_est_tax": (
        "current_year_estimated_tax",
        "current_year_est_tax",
        "current_estimate",
        "estimated_tax",
        "current_year_tax",
    ),
    "current_year_withholding": (
        "current_year_withholding",
        "withholding",
        "current_withholding",
        "tax_withheld",
        "federal_withholding",
    ),
}
LABEL_LOOKUP = {alias: field for field, aliases in LABEL_FIELDS.items() for alias in aliases}
BRIEF_LABELS = {
    "taxpayer_id": "Taxpayer ID",
    "tax_year": "Tax year",
    "filing_status": "Filing status",
    "prior_year_agi": "Prior-year AGI",
    "prior_year_tax": "Prior-year tax",
    "current_year_est_tax": "Current-year estimated tax",
}
BRIEF_ORDER = (
    "taxpayer_id",
    "tax_year",
    "filing_status",
    "prior_year_agi",
    "prior_year_tax",
    "current_year_est_tax",
)

CENT = Decimal("0.01")
NINETY = Decimal("0.90")
ONE = Decimal("1.00")
HIGH = Decimal("1.10")
HIGH_EARNER_THRESHOLD = Decimal("150000")
HIGH_EARNER_THRESHOLD_MFS = Decimal("75000")
DE_MINIMIS = Decimal("1000")
MAX_MONEY = Decimal("1000000000")

ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
DIGITS_RE = re.compile(r"^[+]?\d+$")
LABEL_LINE_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 _'#./-]{0,60}?)\s*[:=]\s*(.+?)\s*$")
NUMBER_IN_TEXT_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
CURRENCY_RE = re.compile(r"(?i)\b(?:usd|dollars?)\b")

_FENCE = "`" * 3


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _as_decimal(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        dec = Decimal(str(value))
    except InvalidOperation:
        return None
    return dec if dec.is_finite() else None


def _parse_money_value(raw: str) -> Decimal | None:
    text = raw.strip()
    if any(sym in text for sym in ("(", "\u2212")) or text.startswith("-"):
        return None
    text = text.replace("$", "").replace(",", "").replace("\u00a0", "").replace(" ", "")
    text = CURRENCY_RE.sub("", text)
    m = re.match(r"^[+]?\d+(?:\.\d+)?", text)
    if not m:
        return None
    try:
        dec = Decimal(m.group(0).lstrip("+"))
    except InvalidOperation:
        return None
    if not dec.is_finite() or dec < 0 or dec > MAX_MONEY or dec != dec.quantize(CENT):
        return None
    return dec


def _parse_int_value(raw: str) -> int | None:
    m = NUMBER_IN_TEXT_RE.search(raw)
    if not m:
        return None
    text = m.group(0).replace(",", "")
    if not re.fullmatch(r"\d+(?:\.0+)?", text):
        return None
    return int(float(text))


def _normalize_status(raw: str) -> str | None:
    key = re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_")
    return STATUS_ALIASES.get(key)


def _parse_brief(input_text: Any) -> tuple[dict[str, Any] | None, list[str]]:
    if isinstance(input_text, str):
        text = input_text
    elif input_text is None:
        text = ""
    else:
        text = json.dumps(input_text, ensure_ascii=False)
    if not text.strip():
        return None, [
            "FIX: The taxpayer brief is missing. Send the brief text with the Taxpayer ID, "
            "Tax year, Filing status, Prior-year AGI, Prior-year tax, and Current-year estimated tax lines."
        ]

    found: dict[str, str] = {}
    for line in text.splitlines():
        m = LABEL_LINE_RE.match(line)
        if not m:
            continue
        key = re.sub(r"[^a-z0-9]+", "_", m.group(1).strip().lower()).strip("_")
        field = LABEL_LOOKUP.get(key)
        if field is not None and field not in found:
            found[field] = m.group(2).strip()

    missing = [BRIEF_LABELS[field] for field in BRIEF_ORDER if field not in found]
    if missing:
        return None, [
            "FIX: The taxpayer brief is missing these lines: "
            + ", ".join(missing)
            + ". Copy each value from its own labeled line."
        ]

    brief: dict[str, Any] = {"taxpayer_id": found["taxpayer_id"]}

    status = _normalize_status(found["filing_status"])
    if status is None:
        return None, [
            "FIX: The Filing status line must be single, mfj, mfs, or hoh (or the full status name)."
        ]
    brief["filing_status"] = status

    year = _parse_int_value(found["tax_year"])
    if year is None or not 1900 <= year <= 2200:
        return None, ["FIX: The Tax year line must state a four-digit tax year."]
    brief["tax_year"] = year

    for field in ("prior_year_agi", "prior_year_tax", "current_year_est_tax"):
        value = _parse_money_value(found[field])
        if value is None:
            return None, [f"FIX: The {BRIEF_LABELS[field]} line must state a positive dollar amount."]
        brief[field] = value

    if "current_year_withholding" in found:
        value = _parse_money_value(found["current_year_withholding"])
        if value is None:
            return None, ["FIX: The Current-year withholding line must state a positive dollar amount."]
        brief["current_year_withholding"] = value
    else:
        brief["current_year_withholding"] = Decimal("0.00")
    return brief, []


def _installment_dates(tax_year: int) -> list[str]:
    days = (date(tax_year, 4, 15), date(tax_year, 6, 15), date(tax_year, 9, 15), date(tax_year + 1, 1, 15))
    rolled: list[str] = []
    for day in days:
        while day.weekday() >= 5:
            day = date.fromordinal(day.toordinal() + 1)
        rolled.append(day.isoformat())
    return rolled


def _expected_from_brief(brief: dict[str, Any]) -> dict[str, Any]:
    prior_year_agi = brief["prior_year_agi"]
    prior_year_tax = brief["prior_year_tax"]
    current_year_est_tax = brief["current_year_est_tax"]
    withholding = brief["current_year_withholding"]
    status = brief["filing_status"]

    threshold = HIGH_EARNER_THRESHOLD_MFS if status == "mfs" else HIGH_EARNER_THRESHOLD
    multiplier = HIGH if prior_year_agi > threshold else ONE
    multiplier_pct = 110 if multiplier == HIGH else 100

    current_90 = _q2(current_year_est_tax * NINETY)
    prior_safe = _q2(prior_year_tax * multiplier)
    required = min(current_90, prior_safe)
    net = max(Decimal("0.00"), _q2(required - withholding))

    if (current_year_est_tax - withholding) < DE_MINIMIS:
        estimated_required = False
        net = Decimal("0.00")
        basis = "exempt_under_1000"
    else:
        estimated_required = True
        if current_90 <= prior_safe:
            basis = "current_90"
        elif multiplier_pct == 110:
            basis = "prior_110"
        else:
            basis = "prior_100"

    cents = int((net * 100).to_integral_value(rounding=ROUND_HALF_UP))
    base, rem = divmod(cents, 4)
    parts = (base + rem, base, base, base)

    return {
        "taxpayer_id": brief["taxpayer_id"],
        "tax_year": brief["tax_year"],
        "prior_year_multiplier_pct": multiplier_pct,
        "safe_harbor_basis": basis,
        "required_annual_payment": required,
        "net_estimated_due": net,
        "estimated_tax_required": estimated_required,
        "installments": [
            {"quarter": f"Q{idx + 1}", "due_date": due, "amount": Decimal(part) / 100}
            for idx, (due, part) in enumerate(zip(_installment_dates(brief["tax_year"]), parts))
        ],
    }


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. The renderer must emit one raw JSON object."]
    if _FENCE in raw:
        return None, ["FIX: Remove markdown code fences. Emit ONLY the raw JSON object."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be a single JSON object with no prose before or after it."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Emit strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object."]
    return data, []


def _check_scalars(data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    taxpayer_id = data["taxpayer_id"]
    if not isinstance(taxpayer_id, str) or not taxpayer_id.strip():
        fixes.append("FIX: taxpayer_id must be a non-empty string copied from the brief.")

    tax_year = data["tax_year"]
    if isinstance(tax_year, bool) or not isinstance(tax_year, int):
        fixes.append("FIX: tax_year must be an integer tax year.")

    pct = data["prior_year_multiplier_pct"]
    if isinstance(pct, bool) or not isinstance(pct, int) or pct not in (100, 110):
        fixes.append("FIX: prior_year_multiplier_pct must be the whole percent 100 or 110.")

    basis = data["safe_harbor_basis"]
    if not isinstance(basis, str) or basis not in BASES:
        fixes.append(
            "FIX: safe_harbor_basis must be one of current_90, prior_100, prior_110, exempt_under_1000."
        )

    for field in ("required_annual_payment", "net_estimated_due"):
        dec = _as_decimal(data[field])
        if dec is None or dec < 0 or dec > MAX_MONEY or dec != dec.quantize(CENT):
            fixes.append(f"FIX: {field} must be a non-negative dollar amount exact to the cent.")

    if not isinstance(data["estimated_tax_required"], bool):
        fixes.append("FIX: estimated_tax_required must be true or false.")

    installments = data["installments"]
    if not isinstance(installments, list) or len(installments) != 4:
        fixes.append("FIX: installments must be a list of exactly four quarter objects.")
        return fixes

    amounts: list[Decimal] = []
    for idx, item in enumerate(installments):
        if not isinstance(item, dict) or set(item.keys()) != INSTALLMENT_KEYS:
            fixes.append(f"FIX: installments[{idx}] must have exactly quarter, due_date, and amount.")
            continue
        if item["quarter"] != QUARTERS[idx]:
            fixes.append("FIX: installments must list Q1, Q2, Q3, Q4 in that order.")
        due = item["due_date"]
        m = ISO_DATE_RE.match(due) if isinstance(due, str) else None
        if not m:
            fixes.append(f"FIX: installments[{idx}].due_date must be ISO YYYY-MM-DD.")
            continue
        try:
            day = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            fixes.append(f"FIX: installments[{idx}].due_date is not a real calendar date.")
            continue
        if day.weekday() >= 5:
            fixes.append("FIX: a due_date must fall on a weekday after the weekend roll.")
        dec = _as_decimal(item["amount"])
        if dec is None or dec < 0 or dec > MAX_MONEY or dec != dec.quantize(CENT):
            fixes.append(f"FIX: installments[{idx}].amount must be a non-negative cent amount.")
            continue
        amounts.append(dec)

    if len(amounts) == 4:
        net = _as_decimal(data["net_estimated_due"])
        if net is not None and sum(amounts) != net:
            fixes.append("FIX: The four installment amounts must add up exactly to net_estimated_due.")
        if not (amounts[1] == amounts[2] == amounts[3]):
            fixes.append("FIX: The last three installments must be equal after the even split.")
        if amounts[0] < amounts[1] or amounts[0] - amounts[1] > Decimal("0.03"):
            fixes.append("FIX: Q1 may exceed Q2 by at most three cents; no other split is allowed.")
    return fixes


def _check_grounding(data: dict[str, Any], brief: dict[str, Any]) -> list[str]:
    want = _expected_from_brief(brief)
    fixes: list[str] = []

    if data["taxpayer_id"] != want["taxpayer_id"]:
        fixes.append("FIX: taxpayer_id must be copied exactly from the brief.")
    if data["tax_year"] != want["tax_year"]:
        fixes.append("FIX: tax_year must match the Tax year line in the brief.")
    if data["prior_year_multiplier_pct"] != want["prior_year_multiplier_pct"]:
        fixes.append("FIX: prior_year_multiplier_pct must follow the high-earner prior-year AGI threshold.")
    if data["safe_harbor_basis"] != want["safe_harbor_basis"]:
        fixes.append("FIX: safe_harbor_basis must name the safe-harbor rule that sets required_annual_payment.")
    if _as_decimal(data["required_annual_payment"]) != want["required_annual_payment"]:
        fixes.append("FIX: required_annual_payment must be the lower safe-harbor amount.")
    if _as_decimal(data["net_estimated_due"]) != want["net_estimated_due"]:
        fixes.append(
            "FIX: net_estimated_due mismatch: re-read current_year_withholding and "
            "current_year_est_tax digit for digit (keep every zero and decimal digit)."
        )
    if data["estimated_tax_required"] != want["estimated_tax_required"]:
        fixes.append("FIX: estimated_tax_required must follow the de minimis rule.")
    if "installments" in data and isinstance(data["installments"], list):
        got = data["installments"]
        if len(got) != 4:
            fixes.append("FIX: installments must be the four IRS quarterly dates.")
        else:
            for idx, (item, exp) in enumerate(zip(got, want["installments"])):
                if not isinstance(item, dict):
                    fixes.append("FIX: installments must be quarter objects.")
                    break
                if item.get("quarter") != exp["quarter"]:
                    fixes.append("FIX: installments must list Q1, Q2, Q3, Q4 in that order.")
                    break
                if item.get("due_date") != exp["due_date"]:
                    fixes.append(
                        "FIX: installments must use the four IRS due dates for the tax year, "
                        "rolled to Monday after a weekend."
                    )
                    break
                if _as_decimal(item.get("amount")) != exp["amount"]:
                    fixes.append("FIX: installments must split net_estimated_due evenly, with any odd cents on Q1.")
                    break
    return fixes


def check_runtime(input_text: Any, output: str) -> list[str]:
    data, fixes = _parse_json_strict(str(output))
    if data is None:
        return fixes

    keys = set(data.keys())
    missing = [key for key in OUTPUT_KEYS if key not in keys]
    extra = sorted(keys - set(OUTPUT_KEYS))
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    fixes.extend(_check_scalars(data))
    if fixes:
        return fixes

    brief, brief_fixes = _parse_brief(input_text)
    if brief is None:
        return brief_fixes
    fixes.extend(_check_grounding(data, brief))
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input", ""), output)
    if errors:
        return errors

    data = json.loads(str(output).strip())
    exp = case["expected"]
    if isinstance(exp, str):
        ok, parsed = _parse_json_strict(exp)
        if not ok or not isinstance(parsed, dict):
            return ["FIX: The case expected value is not a JSON object."]
        exp = parsed
    if not isinstance(exp, dict):
        return ["FIX: The case expected value is not a JSON object."]

    extra = sorted(set(data.keys()) - set(exp.keys()))
    for key in extra:
        errors.append(f"FAIL: unexpected key {key}")

    for field in OUTPUT_KEYS:
        if field not in exp:
            continue
        got, want = data.get(field), exp[field]
        if field in ("taxpayer_id", "safe_harbor_basis", "estimated_tax_required",
                     "tax_year", "prior_year_multiplier_pct"):
            if got != want:
                errors.append(f"FAIL: {field}={got!r} expected {want!r}")
            continue
        if field in ("required_annual_payment", "net_estimated_due"):
            if _as_decimal(got) != _as_decimal(want):
                errors.append(f"FAIL: {field}={got!r} expected {want!r}")
            continue
        if not isinstance(got, list) or not isinstance(want, list) or len(got) != len(want):
            errors.append(f"FAIL: {field}={got!r} expected {want!r}")
            continue
        for idx, (item, exp_item) in enumerate(zip(got, want)):
            if not isinstance(item, dict) or not isinstance(exp_item, dict):
                errors.append(f"FAIL: {field}[{idx}]={item!r} expected {exp_item!r}")
                continue
            for sub in ("quarter", "due_date", "amount"):
                if sub == "amount":
                    if _as_decimal(item.get(sub)) != _as_decimal(exp_item.get(sub)):
                        errors.append(f"FAIL: {field}[{idx}].{sub}={item.get(sub)!r} expected {exp_item.get(sub)!r}")
                elif item.get(sub) != exp_item.get(sub):
                    errors.append(f"FAIL: {field}[{idx}].{sub}={item.get(sub)!r} expected {exp_item.get(sub)!r}")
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
        check_runtime(case.get("input", ""), output)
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
