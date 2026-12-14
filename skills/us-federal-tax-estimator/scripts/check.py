#!/usr/bin/env python3
"""Deterministic two-layer checker for the us-federal-tax-estimator Project 90 skill.

Layer 1 (`runtime`): reads the taxpayer brief from case["input"] and the rendered JSON.
It enforces the exact 22-key object, JSON types, cents, and brief grounding, then
recomputes AGI, the deduction, the 2026 bracket tax, FICA, rates, total tax, and
refund from the brief's own facts. Every FIX line names a rule and never an answer.
Layer 2 (`grade`): runs Layer 1, then compares every field exactly with case["expected"].

The tax engine is duplicated from render.py on purpose: P90 stages each script alone
for the honesty audit, so check.py cannot import its sibling.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
TAX_YEAR = 2026
MAX_AMOUNT = Decimal("100000000")
SOCIAL_SECURITY_RATE = Decimal("0.062")
MEDICARE_RATE = Decimal("0.0145")
ADDITIONAL_MEDICARE_RATE = Decimal("0.009")
SOCIAL_SECURITY_WAGE_BASE = Decimal("184500")
FACT_KEYS = (
    "filing_status",
    "wages",
    "other_income",
    "pretax_deductions",
    "itemized_deductions",
    "federal_withheld",
    "tax_year",
    "taxpayer_id",
)
MONEY_KEYS = (
    "wages",
    "other_income",
    "pretax_deductions",
    "itemized_deductions",
    "federal_withheld",
)
COMPUTED_KEYS = (
    "agi",
    "standard_deduction",
    "deduction_used",
    "deduction_method",
    "taxable_income",
    "income_tax",
    "social_security_tax",
    "medicare_tax",
    "additional_medicare_tax",
    "fica_tax",
    "marginal_rate_pct",
    "effective_rate_pct",
    "total_tax",
    "refund_or_owed",
)
OUTPUT_KEYS = (*FACT_KEYS, *COMPUTED_KEYS)
DEDUCTION_METHODS = ("standard", "itemized")

BRACKETS = {
    "married filing jointly": (
        (Decimal("24800"), Decimal("0.10")),
        (Decimal("100800"), Decimal("0.12")),
        (Decimal("211400"), Decimal("0.22")),
        (Decimal("403550"), Decimal("0.24")),
        (Decimal("512450"), Decimal("0.32")),
        (Decimal("768700"), Decimal("0.35")),
        (None, Decimal("0.37")),
    ),
    "head of household": (
        (Decimal("17700"), Decimal("0.10")),
        (Decimal("67450"), Decimal("0.12")),
        (Decimal("105700"), Decimal("0.22")),
        (Decimal("201750"), Decimal("0.24")),
        (Decimal("256200"), Decimal("0.32")),
        (Decimal("640600"), Decimal("0.35")),
        (None, Decimal("0.37")),
    ),
    "single": (
        (Decimal("12400"), Decimal("0.10")),
        (Decimal("50400"), Decimal("0.12")),
        (Decimal("105700"), Decimal("0.22")),
        (Decimal("201775"), Decimal("0.24")),
        (Decimal("256225"), Decimal("0.32")),
        (Decimal("640600"), Decimal("0.35")),
        (None, Decimal("0.37")),
    ),
    "married filing separately": (
        (Decimal("12400"), Decimal("0.10")),
        (Decimal("50400"), Decimal("0.12")),
        (Decimal("105700"), Decimal("0.22")),
        (Decimal("201775"), Decimal("0.24")),
        (Decimal("256225"), Decimal("0.32")),
        (Decimal("384350"), Decimal("0.35")),
        (None, Decimal("0.37")),
    ),
}
STANDARD_DEDUCTION = {
    "married filing jointly": Decimal("32200"),
    "head of household": Decimal("24150"),
    "single": Decimal("16100"),
    "married filing separately": Decimal("16100"),
}
ADDITIONAL_MEDICARE_THRESHOLD = {
    "married filing jointly": Decimal("250000"),
    "head of household": Decimal("200000"),
    "single": Decimal("200000"),
    "married filing separately": Decimal("125000"),
}
STATUS_ALIASES = {
    "single": "single",
    "s": "single",
    "single filer": "single",
    "unmarried": "single",
    "mfj": "married filing jointly",
    "joint": "married filing jointly",
    "married filing joint": "married filing jointly",
    "married filing jointly": "married filing jointly",
    "married joint": "married filing jointly",
    "mfs": "married filing separately",
    "married filing separate": "married filing separately",
    "married filing separately": "married filing separately",
    "separate": "married filing separately",
    "hoh": "head of household",
    "head of household": "head of household",
    "head of household filer": "head of household",
}
BRIEF_LABELS = {
    "filing status": "filing_status",
    "taxpayer id": "taxpayer_id",
    "tax year": "tax_year",
    "wages": "wages",
    "other income": "other_income",
    "pre tax deductions": "pretax_deductions",
    "pretax deductions": "pretax_deductions",
    "itemized deductions": "itemized_deductions",
    "federal withholding": "federal_withheld",
}
LABEL_NAMES = {
    "filing_status": "Filing status",
    "taxpayer_id": "Taxpayer ID",
    "tax_year": "Tax year",
    "wages": "Wages",
    "other_income": "Other income",
    "pretax_deductions": "Pre-tax deductions",
    "itemized_deductions": "Itemized deductions",
    "federal_withheld": "Federal withholding",
}


class BriefError(ValueError):
    """The brief lacks a fact this checker needs."""


class EngineError(ValueError):
    """A fact combination the engine cannot accept."""


def normalize_status(value: Any) -> str | None:
    key = re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()
    return STATUS_ALIASES.get(key)


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _amount(value: Any, name: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise EngineError(f"`{name}` must be a non-negative dollar amount")
    text = str(value).strip().replace("$", "").replace(",", "")
    try:
        dec = Decimal(text)
    except InvalidOperation:
        raise EngineError(f"`{name}` must be a non-negative dollar amount") from None
    if not dec.is_finite() or dec < ZERO or dec > MAX_AMOUNT:
        raise EngineError(f"`{name}` must be a non-negative dollar amount")
    return dec.quantize(CENT, ROUND_HALF_UP)


def parse_brief(text: str) -> dict[str, Any]:
    """Read the eight labeled facts from the brief; missing optional money lines are zero."""
    raw: dict[str, str] = {}
    for line in str(text).splitlines():
        if ":" not in line:
            continue
        label, _, value = line.partition(":")
        key = BRIEF_LABELS.get(_label_key(label))
        if key is None:
            continue
        if key in raw:
            raise BriefError(f"FIX: The brief has more than one `{LABEL_NAMES[key]}:` line.")
        raw[key] = value.strip()
    fixes: list[str] = []
    for key in ("filing_status", "taxpayer_id", "tax_year", "wages"):
        if key not in raw:
            fixes.append(f"FIX: The brief is missing a `{LABEL_NAMES[key]}:` line.")
    if fixes:
        raise BriefError("\n".join(fixes))
    status = normalize_status(raw["filing_status"])
    if status is None:
        raise BriefError("FIX: The brief has an unsupported filing status.")
    if not raw["taxpayer_id"] or len(raw["taxpayer_id"]) > 40:
        raise BriefError("FIX: The `Taxpayer ID:` line must be non-empty text.")
    if not re.fullmatch(r"\d{4}", raw["tax_year"]):
        raise BriefError("FIX: The `Tax year:` line must be a four-digit year.")
    if int(raw["tax_year"]) != TAX_YEAR:
        raise BriefError("FIX: The brief must be for the pinned tax year.")
    facts: dict[str, Any] = {
        "filing_status": status,
        "taxpayer_id": raw["taxpayer_id"],
        "tax_year": int(raw["tax_year"]),
    }
    for key in MONEY_KEYS:
        try:
            facts[key] = _amount(raw.get(key, "0"), key) if key in raw else ZERO
        except EngineError:
            raise BriefError(f"FIX: The `{LABEL_NAMES[key]}:` line must be a non-negative dollar amount.") from None
    if facts["pretax_deductions"] > facts["wages"] + facts["other_income"]:
        raise BriefError("FIX: `Pre-tax deductions:` cannot exceed wages plus other income.")
    return facts


def _income_tax(taxable: Decimal, status: str) -> tuple[Decimal, Decimal]:
    lower = ZERO
    tax = ZERO
    for upper, rate in BRACKETS[status]:
        if taxable <= lower:
            break
        ceiling = taxable if upper is None else min(taxable, upper)
        tax += (ceiling - lower) * rate
        if upper is None or taxable <= upper:
            break
        lower = upper
    marginal = BRACKETS[status][-1][1]
    for upper, rate in BRACKETS[status]:
        if upper is None or taxable < upper:
            marginal = rate
            break
    return tax.quantize(CENT, ROUND_HALF_UP), (marginal * 100).quantize(CENT)


def compute(facts: dict[str, Any]) -> dict[str, Any]:
    status = facts["filing_status"]
    wages = facts["wages"]
    agi = (wages + facts["other_income"] - facts["pretax_deductions"]).quantize(CENT, ROUND_HALF_UP)
    if agi < ZERO:
        raise EngineError("AGI cannot be negative")
    standard = STANDARD_DEDUCTION[status]
    itemized = facts["itemized_deductions"]
    if itemized > standard:
        deduction_used = itemized
        method = "itemized"
    else:
        deduction_used = standard
        method = "standard"
    taxable = max(agi - deduction_used, ZERO).quantize(CENT, ROUND_HALF_UP)
    income_tax, marginal = _income_tax(taxable, status)
    social_security = (min(wages, SOCIAL_SECURITY_WAGE_BASE) * SOCIAL_SECURITY_RATE).quantize(CENT, ROUND_HALF_UP)
    medicare = (wages * MEDICARE_RATE).quantize(CENT, ROUND_HALF_UP)
    additional_base = max(wages - ADDITIONAL_MEDICARE_THRESHOLD[status], ZERO)
    additional_medicare = (additional_base * ADDITIONAL_MEDICARE_RATE).quantize(CENT, ROUND_HALF_UP)
    fica = (social_security + medicare + additional_medicare).quantize(CENT, ROUND_HALF_UP)
    total_tax = (income_tax + fica).quantize(CENT, ROUND_HALF_UP)
    effective = (income_tax / agi * 100).quantize(CENT, ROUND_HALF_UP) if agi > ZERO else ZERO
    if effective > marginal:
        raise EngineError("the effective rate cannot exceed the marginal rate")
    refund = (facts["federal_withheld"] - income_tax).quantize(CENT, ROUND_HALF_UP)
    return {
        "filing_status": status,
        "tax_year": facts["tax_year"],
        "taxpayer_id": facts["taxpayer_id"],
        "wages": wages,
        "other_income": facts["other_income"],
        "pretax_deductions": facts["pretax_deductions"],
        "itemized_deductions": itemized,
        "federal_withheld": facts["federal_withheld"],
        "agi": agi,
        "standard_deduction": standard,
        "deduction_used": deduction_used,
        "deduction_method": method,
        "taxable_income": taxable,
        "income_tax": income_tax,
        "social_security_tax": social_security,
        "medicare_tax": medicare,
        "additional_medicare_tax": additional_medicare,
        "fica_tax": fica,
        "marginal_rate_pct": marginal,
        "effective_rate_pct": effective,
        "total_tax": total_tax,
        "refund_or_owed": refund,
    }


def read_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = str(output).strip()
    if not text:
        return None, ["FIX: Output is empty. Output one raw JSON object with the eight fact keys."]
    if "```" in text:
        return None, ["FIX: Remove the code fence. Output ONLY the raw JSON object."]
    if not (text.startswith("{") and text.endswith("}")):
        return None, ["FIX: Output must be exactly one JSON object starting with { and ending with }."]
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Invalid JSON. Use double quotes and no trailing commas."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object, not a list or a bare value."]
    return data, []


def _dec_number(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    dec = value if isinstance(value, Decimal) else Decimal(str(value))
    if not dec.is_finite():
        return None
    return dec.quantize(CENT, ROUND_HALF_UP)


def check_structure(data: dict[str, Any]) -> list[str]:
    if set(data) != set(OUTPUT_KEYS):
        return ["FIX: Output must contain exactly the keys listed in SKILL.md: the eight fact keys and the fourteen computed keys."]
    fixes: list[str] = []
    if not isinstance(data.get("filing_status"), str) or normalize_status(data.get("filing_status")) is None:
        fixes.append("FIX: `filing_status` must be a supported filing status.")
    if not isinstance(data.get("taxpayer_id"), str) or not data.get("taxpayer_id"):
        fixes.append("FIX: `taxpayer_id` must be the non-empty ID text.")
    if isinstance(data.get("tax_year"), bool) or not isinstance(data.get("tax_year"), int):
        fixes.append("FIX: `tax_year` must be the four-digit tax year as a JSON number.")
    for key in MONEY_KEYS:
        if _dec_number(data.get(key)) is None:
            fixes.append(f"FIX: `{key}` must be a non-negative JSON number.")
    if data.get("deduction_method") not in DEDUCTION_METHODS:
        fixes.append("FIX: `deduction_method` must name the deduction that was used.")
    for key in ("standard_deduction", "deduction_used", "taxable_income", "income_tax",
                "social_security_tax", "medicare_tax", "additional_medicare_tax", "fica_tax",
                "total_tax", "refund_or_owed"):
        if _dec_number(data.get(key)) is None:
            fixes.append(f"FIX: `{key}` must be a JSON number of dollars.")
    for key in ("marginal_rate_pct", "effective_rate_pct"):
        if _dec_number(data.get(key)) is None:
            fixes.append(f"FIX: `{key}` must be a JSON number of percent points.")
    if _dec_number(data.get("agi")) is None:
        fixes.append("FIX: `agi` must be a JSON number of dollars.")
    return fixes


def _same_field(key: str, got: Any, want: Any) -> bool:
    if key in ("filing_status", "taxpayer_id", "deduction_method"):
        return isinstance(got, str) and isinstance(want, str) and got == want
    if key == "tax_year":
        return isinstance(got, int) and not isinstance(got, bool) and got == want
    got_dec, want_dec = _dec_number(got), _dec_number(want)
    return got_dec is not None and want_dec is not None and got_dec == want_dec


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = read_output(output)
    if data is None:
        return fixes
    structure = check_structure(data)
    if structure:
        return structure
    try:
        facts = parse_brief(input_text)
    except BriefError as exc:
        return str(exc).splitlines()
    try:
        expected = compute(facts)
    except EngineError as exc:
        return [f"FIX: {exc}; check the brief."]
    for key in FACT_KEYS:
        if not _same_field(key, data.get(key), expected[key]):
            fixes.append(f"FIX: `{key}` does not match the brief.")
    for key in COMPUTED_KEYS:
        if not _same_field(key, data.get(key), expected[key]):
            fixes.append(f"FIX: `{key}` does not follow from the brief facts.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case.get("input", "")), output)
    if errors:
        return errors
    data, _ = read_output(output)
    if data is None:
        return ["FAIL: Output is not a JSON object."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: The case expected value must be a JSON object."]
    for key in OUTPUT_KEYS:
        if key not in expected:
            return ["FAIL: The case expected value is incomplete."]
        if not _same_field(key, data.get(key), expected.get(key)):
            errors.append(f"FAIL: `{key}` does not match the expected value.")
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
        check_runtime(str(case.get("input", "")), output)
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
