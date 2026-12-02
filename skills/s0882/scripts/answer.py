from __future__ import annotations


def answer(facts: dict) -> dict:
    fee_balance = round(float(facts["fee_required_dollars"]) - float(facts["fee_paid_dollars"]), 2)
    return {
        "applicant_name": facts["applicant_name"],
        "license_type": facts["license_type"],
        "decision": facts["decision"],
        "document_number": facts["document_number"],
        "fee_balance_dollars": fee_balance,
    }
