from __future__ import annotations


def answer(facts):
    rate = float(facts["hourly_rate"])
    sheet = float(facts["sheet_hours"])
    chart = float(facts["chart_hours"])
    comp_hours = float(facts["computed_hours"])
    comp_rate = float(facts["computed_rate"])
    discrepancies = []
    if sheet != chart:
        amt = round((chart - sheet) * rate, 2)
        discrepancies.append({"source": "time_sheet", "kind": "hours_mismatch", "reported": sheet, "expected": chart, "reconciled_amount": amt})
    if comp_hours != sheet:
        amt = round((sheet - comp_hours) * rate, 2)
        discrepancies.append({"source": "wage_computation", "kind": "hours_mismatch", "reported": comp_hours, "expected": sheet, "reconciled_amount": amt})
    if comp_rate != rate:
        amt = round((rate - comp_rate) * comp_hours, 2)
        discrepancies.append({"source": "wage_computation", "kind": "rate_mismatch", "reported": comp_rate, "expected": rate, "reconciled_amount": amt})
    total = round(sum(d["reconciled_amount"] for d in discrepancies), 2)
    return {
        "employee": facts["employee"],
        "period_start": facts["period_start"],
        "period_end": facts["period_end"],
        "discrepancies": discrepancies,
        "total_reconciled_amount": total,
    }
