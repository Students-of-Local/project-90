"""Reference answer for family s0124: accounting method compliance exam."""
from __future__ import annotations


def answer(facts):
    exam = facts["exam_year"]
    rows = [r for r in facts["gross_receipts"] if r["year"] < exam]
    rows = sorted(rows, key=lambda r: r["year"], reverse=True)[:3]
    total = sum(r["amount"] for r in rows)
    limit = facts["gross_receipts_limit"]
    over = total > 3 * limit
    accrual_required = over and (
        facts["entity_type"] == "c_corporation" or facts["sells_inventory"] == "yes"
    )
    used = facts["method_used"]
    compliant = (not accrual_required) or used == "accrual"
    governing = "accrual" if accrual_required else used
    entries = []
    misstated = 0
    for e in facts["entries"]:
        proper = e["event_year"] if governing == "accrual" else e["cash_year"]
        ok = e["recorded_year"] == proper
        if not ok:
            misstated += e["amount"]
        entries.append(
            {"entry_id": e["entry_id"], "finding": "correct_year" if ok else "wrong_year"}
        )
    return {
        "taxpayer": facts["taxpayer"],
        "total_gross_receipts": total,
        "size_status": "over_limit" if over else "at_or_under_limit",
        "accrual_required": "yes" if accrual_required else "no",
        "method_finding": "compliant" if compliant else "not_compliant",
        "governing_method": governing,
        "entries": entries,
        "total_misstated_amount": misstated,
    }
