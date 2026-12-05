from __future__ import annotations

FREQ_OUT = {"weekly": "weekly", "biweekly": "biweekly", "semimonthly": "semimonthly", "monthly": "monthly"}


def answer(facts: dict) -> dict:
    emp = facts["employee"]
    job = facts["employment"]
    pay = facts["pay"]
    tax = facts["tax_setup"]
    bank = facts["bank"]
    rate = pay["pay_rate"]
    if float(rate).is_integer():
        rate = int(rate)
    return {
        "employee_name": emp["full_name"],
        "start_date": job["start_date"],
        "department": job["department"],
        "pay_method": pay["pay_method"],
        "pay_rate": rate,
        "pay_frequency": FREQ_OUT[pay["pay_frequency"]],
        "filing_status": tax["federal_filing_status"],
        "direct_deposit": bank["direct_deposit"],
    }
