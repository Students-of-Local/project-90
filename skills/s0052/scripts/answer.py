from __future__ import annotations


def answer(facts):
    planned = sum(item["planned"] for item in facts["line_items"])
    disbursed = sum(item["disbursed"] for item in facts["line_items"])
    remaining = planned - disbursed
    pct = round(disbursed / planned * 100, 2) if planned else 0.0
    return {
        "currency": facts["currency"],
        "total_planned": planned,
        "total_disbursed": disbursed,
        "remaining_balance": remaining,
        "percent_used": pct,
    }
