from __future__ import annotations


def answer(facts):
    gross = [float(x) for x in facts["gross_wages"]]
    fed = [float(x) for x in facts["federal_withheld"]]
    cap = float(facts["wage_base_cap"])
    rate = float(facts["social_security_rate"]) / 100.0
    total_gross = sum(gross)
    taxable = sum(min(g, cap) for g in gross)
    emp = sum(fed)
    er = taxable * rate
    total = emp + er
    deposit = "yes" if total > float(facts["deposit_threshold"]) else "no"
    return {
        "employer_name": facts["employer_name"],
        "quarter": facts["quarter"],
        "total_gross_wages": round(total_gross, 2),
        "taxable_wages": round(taxable, 2),
        "employee_tax_withheld": round(emp, 2),
        "employer_tax_due": round(er, 2),
        "total_tax_due": round(total, 2),
        "deposit_required": deposit,
    }
