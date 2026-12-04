"""Answer key for s0129: forms needed from a client's financial records (tax year 2024)."""
from __future__ import annotations

ORDER = [
    "Form 1040", "Form 2441", "Form 8863", "Form 8949", "Schedule 1",
    "Schedule 8812", "Schedule A", "Schedule B", "Schedule C",
    "Schedule D", "Schedule E", "Schedule SE",
]

STANDARD_DEDUCTION = {
    "single": 14600,
    "married_joint": 29200,
    "head_of_household": 21900,
}

SALT_CAP = 10000
INTEREST_DIVIDEND_THRESHOLD = 1500
SE_THRESHOLD = 400


def answer(facts):
    docs = facts.get("documents", [])

    def total(kind):
        return sum(int(round(d["amount"])) for d in docs if d["doc_type"] == kind)

    def count(kind):
        return sum(1 for d in docs if d["doc_type"] == kind)

    interest_div = total("interest_income") + total("dividend_income")
    net = total("business_income") - total("business_expense")
    salt = min(SALT_CAP, total("property_tax") + total("state_income_tax"))
    itemized = total("mortgage_interest") + salt + total("charitable_gift")
    std = STANDARD_DEDUCTION[facts["filing_status"]]

    forms = {"Form 1040"}
    sched_c = count("business_income") + count("business_expense") > 0
    sched_se = sched_c and net >= SE_THRESHOLD
    sched_e = count("rental_income") + count("rental_expense") > 0
    if sched_c:
        forms.add("Schedule C")
    if sched_se:
        forms.add("Schedule SE")
    if sched_e:
        forms.add("Schedule E")
    if (sched_c or sched_se or sched_e or count("unemployment_comp") > 0
            or count("student_loan_interest") > 0):
        forms.add("Schedule 1")
    if count("stock_sale") > 0:
        forms.add("Schedule D")
        forms.add("Form 8949")
    if interest_div > INTEREST_DIVIDEND_THRESHOLD:
        forms.add("Schedule B")
    if itemized > std:
        forms.add("Schedule A")
    if count("tuition_paid") > 0:
        forms.add("Form 8863")
    if count("childcare_expense") > 0:
        forms.add("Form 2441")
    if any(int(a) < 17 for a in facts.get("dependent_child_ages", [])):
        forms.add("Schedule 8812")

    return {
        "interest_and_dividends_total": int(interest_div),
        "business_net_profit": int(net),
        "itemized_deductions_total": int(itemized),
        "forms_needed": [f for f in ORDER if f in forms],
    }
