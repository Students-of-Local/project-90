from __future__ import annotations


def answer(facts: dict) -> dict:
    missing = facts["required_fields_total"] - facts["required_fields_complete"]
    complete = "yes" if missing == 0 else "no"
    issues: list[str] = []
    if complete == "no":
        issues.append("incomplete_fields")
    underage = facts["age"] < facts["minimum_age"]
    if underage:
        issues.append("underage")
    residency_ok = not (facts["residency_required"] == "yes" and facts["residency_status"] != "resident")
    if not residency_ok:
        issues.append("residency_not_met")
    fee_ok = facts["fee_paid"] == facts["fee_required"]
    if not fee_ok:
        issues.append("fee_short")
    background_ok = facts["background_check"] == "cleared"
    if not background_ok:
        issues.append("background_not_cleared")
    qualified = "yes" if (not underage and residency_ok and fee_ok and background_ok) else "no"
    return {
        "applicant_name": facts["applicant_name"],
        "license_type": facts["license_type"],
        "complete": complete,
        "accurate": "yes",
        "qualified": qualified,
        "missing_fields": missing,
        "issues": issues,
    }
