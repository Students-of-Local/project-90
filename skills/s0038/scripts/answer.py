"""Answer key for s0038: one employee's payroll deductions for one pay period."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

SS_RATE = Decimal("0.062")
MED_RATE = Decimal("0.0145")
CENT = Decimal("0.01")


def _d(x):
    return Decimal(str(x))


def _q(x):
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def _f(x):
    return float(_q(x))


def answer(facts):
    gross = _q(_d(facts["regular_pay"])) + _q(_d(facts["overtime_pay"]))
    defer = _q(gross * _d(facts["retirement_pct"]) / 100)
    health = _q(_d(facts["health_premium"]))
    fica = gross - health
    if facts["retirement_type"] == "traditional":
        taxable = fica - defer
    else:
        taxable = fica

    if facts["filing_status"] == "married":
        table = facts["married_brackets"]
    else:
        table = facts["single_brackets"]
    rows = sorted(table, key=lambda r: _d(r["over"]))
    chosen = rows[0]
    for r in rows:
        if _d(r["over"]) <= taxable:
            chosen = r
    excess = taxable - _d(chosen["over"])
    if excess < 0:
        excess = Decimal(0)
    fed = _q(_d(chosen["base"]) + _d(chosen["rate_pct"]) * excess / 100)

    state = _q(taxable * _d(facts["state_rate_pct"]) / 100)

    remaining = _d(facts["ss_wage_base"]) - _d(facts["ytd_ss_wages"])
    if remaining <= 0:
        status = "none"
        ss_wages = Decimal(0)
    elif remaining >= fica:
        status = "full"
        ss_wages = fica
    else:
        status = "partial"
        ss_wages = remaining
    ss = _q(ss_wages * SS_RATE)
    med = _q(fica * MED_RATE)

    garn = _q(_d(facts["garnishment"]))
    union = _q(_d(facts["union_dues"]))
    total = defer + health + fed + state + ss + med + garn + union
    net = gross - total
    deposit = fed + 2 * ss + 2 * med

    return {
        "employee_name": facts["employee_name"],
        "filing_status": facts["filing_status"],
        "retirement_type": facts["retirement_type"],
        "gross_pay": _f(gross),
        "retirement_deferral": _f(defer),
        "health_premium": _f(health),
        "fica_wages": _f(fica),
        "taxable_wages": _f(taxable),
        "federal_withholding": _f(fed),
        "state_withholding": _f(state),
        "social_security_status": status,
        "social_security": _f(ss),
        "medicare": _f(med),
        "garnishment": _f(garn),
        "union_dues": _f(union),
        "total_deductions": _f(total),
        "net_pay": _f(net),
        "federal_deposit": _f(deposit),
    }
