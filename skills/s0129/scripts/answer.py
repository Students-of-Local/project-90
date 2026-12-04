"""Answer key for s0129: decide which tax forms a packet of records needs."""
from __future__ import annotations

from decimal import Decimal

FORM_1040_TYPES = {"w2_wages", "retirement_distribution", "social_security", "estimated_tax_payment"}
SCHEDULE_1_TYPES = {"unemployment", "student_loan_interest", "ira_contribution"}
ITEMIZED_TYPES = {"mortgage_interest", "property_tax", "charitable_gift"}
SE_TYPES = {"self_employment_income", "business_expense"}
SCHEDULE_1_TRIGGERS = SCHEDULE_1_TYPES | SE_TYPES | {"rental_income"}


def _d(value) -> Decimal:
    return Decimal(str(value))


def _q(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"))) + 0.0


def _yn(flag: bool) -> str:
    return "yes" if flag else "no"


def answer(facts):
    recs = facts["records"]

    def total(types):
        return sum((_d(r["amount"]) for r in recs if r["record_type"] in types), Decimal(0))

    def has(types):
        return any(r["record_type"] in types for r in recs)

    interest = total({"interest_income"})
    dividends = total({"dividend_income"})
    itemized = total(ITEMIZED_TYPES)
    net_se = total({"self_employment_income"}) - total({"business_expense"})

    sched_b = interest > 1500 or dividends > 1500
    sched_a = itemized > _d(facts["standard_deduction"])
    sched_c = has(SE_TYPES)
    sched_se = net_se >= 400
    sched_d = has({"stock_sale"})
    sched_e = has({"rental_income"})
    f8863 = has({"tuition"})
    sched_1 = has(SCHEDULE_1_TRIGGERS)

    out_records = []
    for r in recs:
        t = r["record_type"]
        if t in FORM_1040_TYPES:
            where = "form_1040"
        elif t in SE_TYPES:
            where = "schedule_c"
        elif t in ("interest_income", "dividend_income"):
            where = "schedule_b" if sched_b else "form_1040"
        elif t == "stock_sale":
            where = "schedule_d_8949"
        elif t == "rental_income":
            where = "schedule_e"
        elif t in SCHEDULE_1_TYPES:
            where = "schedule_1"
        elif t in ITEMIZED_TYPES:
            where = "schedule_a" if sched_a else "none"
        elif t == "tuition":
            where = "form_8863"
        else:
            where = "none"
        out_records.append({"payer": r["payer"], "reports_on": where})

    return {
        "interest_total": _q(interest),
        "dividend_total": _q(dividends),
        "itemized_total": _q(itemized),
        "net_self_employment_profit": _q(net_se),
        "schedule_1": _yn(sched_1),
        "schedule_a": _yn(sched_a),
        "schedule_b": _yn(sched_b),
        "schedule_c": _yn(sched_c),
        "schedule_d_8949": _yn(sched_d),
        "schedule_e": _yn(sched_e),
        "schedule_se": _yn(sched_se),
        "form_8863": _yn(f8863),
        "records": out_records,
    }
