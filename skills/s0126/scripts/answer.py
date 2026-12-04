from __future__ import annotations


def answer(facts: dict) -> dict:
    total_assets = sum(int(a["amount"]) for a in facts["assets"])
    total_liabilities = sum(int(l["amount"]) for l in facts["liabilities"])
    net_operating_income = sum(int(i["amount"]) for i in facts["income"])
    loans_total = len(facts["loans"])
    loans_documented = sum(1 for l in facts["loans"] if l["documented"] == "yes")
    return {
        "institution": facts["institution"],
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "net_operating_income": net_operating_income,
        "loans_documented": loans_documented,
        "loans_total": loans_total,
        "assets_match": "match" if total_assets == facts["reported_total_assets"] else "mismatch",
        "liabilities_match": "match" if total_liabilities == facts["reported_total_liabilities"] else "mismatch",
    }
