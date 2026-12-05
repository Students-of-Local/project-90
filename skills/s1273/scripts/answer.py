from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _m(x) -> float:
    return float(Decimal(str(x)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    emps = facts['employees']
    total_wages = sum(e['gross_wages'] for e in emps)
    ss_wages = sum(e['gross_wages'] for e in emps if e['status'] == 'regular')
    fui_wages = sum(e['fui_wage_base'] for e in emps)
    r = facts['rates']
    ss = ss_wages * r['ss_rate'] / 100.0
    med = ss_wages * r['medicare_rate'] / 100.0
    emp_fica = ss + med
    er_fica = emp_fica
    fui = fui_wages * r['fui_rate'] / 100.0
    wh = sum(e['federal_withholding'] for e in emps)
    liability = emp_fica + er_fica + fui + wh
    deposits = sum(d['amount'] for d in facts['deposits'])
    if liability > deposits:
        bal, over, status = liability - deposits, 0.0, 'balance_due'
    elif deposits > liability:
        bal, over, status = 0.0, deposits - liability, 'overpaid'
    else:
        bal, over, status = 0.0, 0.0, 'settled'
    return {
        'employer': facts['employer'],
        'period_end': facts['period_end'],
        'filing_due': facts['filing_due'],
        'total_wages': _m(total_wages),
        'taxable_ss_wages': _m(ss_wages),
        'taxable_medicare_wages': _m(ss_wages),
        'taxable_fui_wages': _m(fui_wages),
        'employee_fica_tax': _m(emp_fica),
        'employer_fica_tax': _m(er_fica),
        'fui_tax': _m(fui),
        'federal_withholding_total': _m(wh),
        'total_liability': _m(liability),
        'total_deposits': _m(deposits),
        'balance_due': _m(bal),
        'overpayment': _m(over),
        'filing_status': status,
    }
