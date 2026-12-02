from __future__ import annotations


def answer(facts):
    e = facts["employee"]
    p = facts["pay"]
    if e["pay_type"] == "hourly":
        annual = round(p["rate"] * p["hours_per_week"] * 52, 2)
    else:
        annual = float(p["rate"])
    return {
        "employee_name": e["first_name"],
        "employee_id": e["employee_id"],
        "pay_type": e["pay_type"],
        "annual_pay": annual,
        "filing_status": facts["tax"]["filing_status"],
        "allowances": int(facts["tax"]["allowances"]),
        "health_plan": facts["deductions"]["health_plan"],
        "retirement_pct": float(facts["deductions"]["retirement_pct"]),
        "direct_deposit_account": facts["bank"]["bank_name"],
        "start_date": facts["start_date"],
    }
