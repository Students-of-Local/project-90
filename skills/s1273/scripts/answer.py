from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _r2(x: Decimal) -> float:
    return float(x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    ss = Decimal(str(facts['taxable_social_security_wages'])) * Decimal(str(facts['social_security_rate_pct'])) / Decimal('100')
    med = Decimal(str(facts['gross_wages'])) * Decimal(str(facts['medicare_rate_pct'])) / Decimal('100')
    ss_r = _r2(ss)
    med_r = _r2(med)
    total = _r2(Decimal(str(ss_r)) + Decimal(str(med_r)) + Decimal(str(facts['federal_withholding'])))
    balance = _r2(Decimal(str(total)) - Decimal(str(facts['deposits_made'])))
    return {
        'employer': facts['employer'],
        'quarter': facts['quarter'],
        'social_security_tax': ss_r,
        'medicare_tax': med_r,
        'total_tax_liability': total,
        'balance_due': balance,
        'due_date': facts['filing_due'],
        'filing_status': facts['filing_status'],
    }
