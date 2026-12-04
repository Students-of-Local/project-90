from __future__ import annotations


def answer(facts):
    net = facts["operating_cash_inflow"] - facts["operating_cash_outflow"]
    ratio = round(facts["reserve_balance"] / facts["required_reserve"] * 100, 2)
    status = "meets_requirement" if facts["reserve_balance"] >= facts["required_reserve"] else "below_requirement"
    return {
        "entity": facts["entity_name"],
        "period_end": facts["period_end"],
        "net_cash_flow": net,
        "reserve_ratio_pct": ratio,
        "reserve_status": status,
        "regulation": facts["regulation_cited"],
    }
