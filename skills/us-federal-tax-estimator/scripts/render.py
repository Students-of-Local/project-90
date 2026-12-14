#!/usr/bin/env python3
"""Deterministic renderer for the us-federal-tax-estimator Project 90 skill.

The model copies eight facts from a taxpayer brief into a JSON card. This renderer
normalizes the filing status, then computes AGI, the larger of the standard and
itemized deductions, the exact 2026 federal ordinary income tax bracket by bracket,
FICA with the Social Security wage base and Additional Medicare, the marginal and
effective rates, total tax, and refund or amount owed.

All money is Decimal with ROUND_HALF_UP to cents. No network, no subprocess, no eval.

Pinned 2026 figures: IRS Rev. Proc. 2025-32 tax rate tables and standard deductions,
FICA rates from IRC 3101, and the 2026 SSA taxable maximum of $184,500. The 2025
taxable maximum was $176,100; it does not apply to a 2026 card.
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
CARD_KEYS = (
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

# Rev. Proc. 2025-32, section 4.01: (upper bound of the bracket, rate), last bound open.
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


class CardError(ValueError):
    """A card the renderer cannot accept, carrying rule-only FIX lines."""

    def __init__(self, fixes: list[str]) -> None:
        super().__init__("\n".join(fixes))
        self.fixes = fixes


def normalize_status(value: Any) -> str | None:
    key = re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()
    return STATUS_ALIASES.get(key)


def _amount(value: Any, name: str, fixes: list[str]) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        fixes.append(f"FIX: `{name}` must be a non-negative dollar amount.")
        return None
    text = str(value).strip().replace("$", "").replace(",", "")
    try:
        dec = Decimal(text)
    except InvalidOperation:
        fixes.append(f"FIX: `{name}` must be a non-negative dollar amount.")
        return None
    if not dec.is_finite() or dec < ZERO or dec > MAX_AMOUNT:
        fixes.append(f"FIX: `{name}` must be a non-negative dollar amount.")
        return None
    return dec.quantize(CENT, ROUND_HALF_UP)


def _tax_year(value: Any, fixes: list[str]) -> int | None:
    if isinstance(value, bool):
        fixes.append("FIX: `tax_year` must be the four-digit tax year as a JSON number.")
        return None
    if isinstance(value, int):
        year = value
    elif isinstance(value, str) and re.fullmatch(r"\d{4}", value.strip()):
        year = int(value.strip())
    else:
        fixes.append("FIX: `tax_year` must be the four-digit tax year as a JSON number.")
        return None
    if year != TAX_YEAR:
        fixes.append("FIX: `tax_year` must match the pinned tax year.")
        return None
    return year


def _taxpayer_id(value: Any, fixes: list[str]) -> str | None:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 40:
        fixes.append("FIX: `taxpayer_id` must be the non-empty ID text copied from the brief.")
        return None
    if any(ord(ch) < 32 for ch in value):
        fixes.append("FIX: `taxpayer_id` must be the ID text copied from the brief.")
        return None
    return value.strip()


def validate_card(data: Any) -> dict[str, Any]:
    """Return the normalized eight facts, or raise CardError with rule-only fixes."""
    fixes: list[str] = []
    if not isinstance(data, dict):
        raise CardError(["FIX: Output one JSON object with exactly the eight fact keys."])
    missing = [key for key in CARD_KEYS if key not in data]
    extra = [key for key in data if key not in CARD_KEYS]
    if missing:
        fixes.extend(f"FIX: Add the missing key `{key}`." for key in missing)
    if extra:
        fixes.extend(f"FIX: Remove the extra key `{key}`." for key in extra)
    if fixes:
        raise CardError(fixes)
    status = normalize_status(data.get("filing_status"))
    if status is None:
        raise CardError(["FIX: `filing_status` is not a supported status; copy the status line exactly."])
    amounts: dict[str, Decimal] = {}
    for key in MONEY_KEYS:
        value = _amount(data.get(key), key, fixes)
        if value is not None:
            amounts[key] = value
    year = _tax_year(data.get("tax_year"), fixes)
    taxpayer_id = _taxpayer_id(data.get("taxpayer_id"), fixes)
    if fixes:
        raise CardError(fixes)
    if amounts["pretax_deductions"] > amounts["wages"] + amounts["other_income"]:
        raise CardError(["FIX: `pretax_deductions` cannot exceed wages plus other income."])
    return {
        "filing_status": status,
        "wages": amounts["wages"],
        "other_income": amounts["other_income"],
        "pretax_deductions": amounts["pretax_deductions"],
        "itemized_deductions": amounts["itemized_deductions"],
        "federal_withheld": amounts["federal_withheld"],
        "tax_year": year,
        "taxpayer_id": taxpayer_id,
    }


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
    """Compute the full output object from the eight normalized facts."""
    status = facts["filing_status"]
    wages = facts["wages"]
    agi = (wages + facts["other_income"] - facts["pretax_deductions"]).quantize(CENT, ROUND_HALF_UP)
    if agi < ZERO:
        raise CardError(["FIX: AGI cannot be negative; check wages, other income and pre-tax deductions."])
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
    effective = (
        (income_tax / agi * 100).quantize(CENT, ROUND_HALF_UP) if agi > ZERO else ZERO
    )
    if effective > marginal:
        raise CardError(["FIX: the effective rate cannot exceed the marginal rate; check the amounts."])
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


def parse_card(raw: str) -> Any:
    text = str(raw).strip()
    if not text:
        raise CardError(["FIX: Output is empty. Output one raw JSON object with the eight fact keys."])
    if "```" in text:
        raise CardError(["FIX: Remove the code fence. Output ONLY the raw JSON object."])
    if not (text.startswith("{") and text.endswith("}")):
        raise CardError(["FIX: Output must be exactly one JSON object starting with { and ending with }."])
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        raise CardError(["FIX: Invalid JSON. Use double quotes and no trailing commas."]) from None
    if not isinstance(data, dict):
        raise CardError(["FIX: Output must be one JSON object, not a list or a bare value."])
    return data


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    return value


def render(raw: str) -> str:
    """Render one model card to the full computed JSON object."""
    data = parse_card(raw)
    facts = validate_card(data)
    result = compute(facts)
    return json.dumps({key: _plain(value) for key, value in result.items()}, ensure_ascii=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        print(render(raw))
    except CardError as exc:
        for line in exc.fixes:
            print(line)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
