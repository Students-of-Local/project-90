from __future__ import annotations


def _days(a: str, b: str) -> int:
    import datetime as dt
    da = dt.date(*map(int, a.split("-")))
    db = dt.date(*map(int, b.split("-")))
    return (db - da).days


def answer(facts: dict) -> dict:
    limit = facts["policy_days"]
    out_records = []
    breaches = 0
    total = 0.0
    for r in facts["records"]:
        status = r["status"]
        if status == "received":
            elapsed = _days(r["dispatch_date"], r["receipt_date"])
            if elapsed > limit:
                action = "escalate_policy_breach"
                breaches += 1
            else:
                action = "close_record"
        elif status == "lost":
            action = "open_claim"
            breaches += 1
        else:
            action = "follow_up_transit"
        total += r["weight_kg"]
        out_records.append({
            "shipment_id": r["shipment_id"],
            "status": status,
            "maintenance_action": action,
        })
    return {
        "depot": facts["depot"],
        "records": out_records,
        "breaches": breaches,
        "total_weight_kg": round(total, 2),
    }
