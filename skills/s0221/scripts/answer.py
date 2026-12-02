from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    recorded = float(facts["recorded_amount"])
    audited = float(facts["audited_amount"])
    var = round(recorded - audited, 2)
    abs_var = round(abs(var), 2)

    if abs_var < 10000.00:
        severity = "low"
    elif abs_var <= 50000.00:
        severity = "medium"
    else:
        severity = "high"

    return {
        "audit_id": facts["audit_id"],
        "engagement_name": facts["engagement_name"],
        "finding_date": facts["finding_date"],
        "recorded_amount": round(recorded, 2),
        "audited_amount": round(audited, 2),
        "variance_amount": var,
        "abs_variance_amount": abs_var,
        "control_deficiency_type": facts["control_deficiency_type"],
        "severity_classification": severity,
        "remediation_window": facts["remediation_window"],
    }
