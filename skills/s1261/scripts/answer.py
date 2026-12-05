from __future__ import annotations


def answer(facts: dict) -> dict:
    name = facts["customer_name"]
    std = facts["standard"]
    strict = std == "strict"
    late_lim = 0 if strict else 1
    missed_lim = 0 if strict else 2
    util_lim = 35 if strict else 60

    if facts["derogatory_marks"] >= 1:
        reason = "derogatory_marks_present"
    elif facts["months_history"] < 24:
        reason = "insufficient_history"
    elif facts["late_payments_90d"] > late_lim:
        reason = "late_payments_exceed_limit"
    elif facts["missed_payments_12m"] > missed_lim:
        reason = "missed_payments_exceed_limit"
    elif facts["utilization_pct"] > util_lim:
        reason = "utilization_too_high"
    else:
        reason = "meets_standard"
    decision = "approve" if reason == "meets_standard" else "deny"
    return {"customer_name": name, "decision": decision, "reason": reason}
