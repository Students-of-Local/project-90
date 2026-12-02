from __future__ import annotations


def answer(facts):
    total_assets = sum(int(a["amount"]) for a in facts["assets"])
    total_liabilities = sum(int(l["amount"]) for l in facts["liabilities"])
    loan_review = [
        {"loan_id": loan["loan_id"], "documentation": loan["documentation"]}
        for loan in facts["loans"]
    ]
    return {
        "institution": facts["institution"],
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "loan_review": loan_review,
    }
