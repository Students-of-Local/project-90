from __future__ import annotations

import datetime


def _month_end_after(date_text: str) -> str:
    d = datetime.date.fromisoformat(date_text)
    year = d.year + (1 if d.month == 12 else 0)
    month = 1 if d.month == 12 else d.month + 1
    if month == 12:
        last = datetime.date(year, 12, 31)
    else:
        last = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
    return last.isoformat()


def _status(filed: str, due: str) -> str:
    if filed == "none":
        return "late"
    if datetime.date.fromisoformat(filed) <= datetime.date.fromisoformat(due):
        return "filed on time"
    return "late"


def answer(facts: dict) -> dict:
    fica = round(facts["fica_wages"] * (facts["social_security_rate"] + facts["medicare_rate"]) / 100, 2)
    withholding = facts["federal_income_tax_withheld"]
    futa = round(facts["futa_taxable_wages"] * facts["futa_rate"] / 100, 2)
    state = round(facts["state_taxable_wages"] * facts["state_unemployment_rate"] / 100, 2)
    deposit = round(withholding + fica + fica, 2)
    due = _month_end_after(facts["quarter_end_date"])
    fed_status = _status(facts["federal_return_filed_date"], due)
    st_status = _status(facts["state_return_filed_date"], due)
    return {
        "employer": facts["employer"]["legal_name"],
        "quarter": facts["quarter"],
        "federal_withholding": withholding,
        "fica_employee": fica,
        "fica_employer": fica,
        "total_federal_deposit": deposit,
        "futa_liability": futa,
        "state_unemployment_liability": state,
        "state_return_status": st_status,
        "federal_return_status": fed_status,
        "federal_due_date": due,
        "state_due_date": due,
    }
