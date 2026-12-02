from __future__ import annotations


def answer(facts: dict) -> dict:
    docs = facts["required_documents"]
    complete = all(docs[k] == "received" for k in ("identity_proof", "residence_proof", "training_certificate"))
    paid = float(facts["fee_paid"])
    due = float(facts["fee_due"])
    if paid == due:
        fee_status = "paid_in_full"
    elif paid < due:
        fee_status = "underpaid"
    else:
        fee_status = "overpaid"
    age_ok = int(facts["age_years"]) >= int(facts["minimum_age_years"])
    revocation_clear = facts["has_prior_revocation"] == "no"
    qualified = complete and fee_status == "paid_in_full" and age_ok and revocation_clear
    return {
        "applicant_name": facts["applicant_name"],
        "documents_complete": "complete" if complete else "incomplete",
        "fee_status": fee_status,
        "age_requirement_met": age_ok,
        "prior_revocation_clear": revocation_clear,
        "qualified": qualified,
    }
