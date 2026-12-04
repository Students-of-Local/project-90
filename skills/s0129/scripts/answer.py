"""Reference answer for s0129."""

ORDER = ["Schedule 1", "Schedule A", "Schedule B", "Schedule C",
         "Schedule D and Form 8949", "Schedule E", "Form 8863"]
NONE = "No extra form"
BASE = {
    "w2_wages": NONE,
    "social_security_benefits": NONE,
    "nec_income": "Schedule C",
    "business_expense": "Schedule C",
    "broker_sale": "Schedule D and Form 8949",
    "rental_income": "Schedule E",
    "tuition_statement": "Form 8863",
    "student_loan_interest": "Schedule 1",
    "unemployment_income": "Schedule 1",
}
BD = ("interest_income", "dividend_income")
ITEM = ("mortgage_interest", "property_tax", "charitable_gift")


def answer(facts):
    recs = facts["records"]
    bd = round(sum(r["amount"] for r in recs if r["doc_type"] in BD), 2)
    item = round(sum(r["amount"] for r in recs if r["doc_type"] in ITEM), 2)
    need_b = bd > 1500
    need_a = item > facts["standard_deduction"]
    out = []
    for r in recs:
        t = r["doc_type"]
        if t in BD:
            form = "Schedule B" if need_b else NONE
        elif t in ITEM:
            form = "Schedule A" if need_a else NONE
        else:
            form = BASE[t]
        out.append({"issuer": r["issuer"], "form": form})
    used = {o["form"] for o in out}
    return {
        "taxpayer": facts["taxpayer"],
        "record_forms": out,
        "forms_to_file": [f for f in ORDER if f in used],
    }
