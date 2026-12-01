from __future__ import annotations

SEVERITIES = ["high", "medium", "low"]


def answer(facts):
    findings = facts["findings"]
    by_severity = []
    for sev in SEVERITIES:
        rows = [f for f in findings if f["severity"] == sev]
        by_severity.append({
            "severity": sev,
            "count": sum(f["count"] for f in rows),
            "amount": round(sum(f["amount"] for f in rows), 2),
        })
    return {
        "report_title": facts["report_title"],
        "total_findings": len(findings),
        "total_amount": round(sum(f["amount"] for f in findings), 2),
        "by_severity": by_severity,
    }
