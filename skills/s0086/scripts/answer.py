from __future__ import annotations


def answer(facts):
    collected = sum(p["amount"] for p in facts["payments"])
    expended = sum(e["amount"] for e in facts["expenditures"])
    return {
        "property": facts["property"],
        "total_collected": round(collected, 2),
        "total_expenditures": round(expended, 2),
        "net_funds": round(collected - expended, 2),
    }
