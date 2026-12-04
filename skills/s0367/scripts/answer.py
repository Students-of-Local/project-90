from __future__ import annotations

import datetime

SLA_DAYS = {"critical": 15, "high": 30, "medium": 60, "low": 90, "informational": 180}
SEVERITIES = ["critical", "high", "medium", "low", "informational"]


def answer(facts):
    eng = facts["engagement"]
    end = datetime.date.fromisoformat(eng["test_end_date"])
    counts = {s: 0 for s in SEVERITIES}
    findings = []
    for f in facts["findings"]:
        sev = f["severity"]
        counts[sev] += 1
        due = end + datetime.timedelta(days=SLA_DAYS[sev])
        findings.append({
            "title": f["raw_title"],
            "severity": sev,
            "cvss_score": f["cvss_score"],
            "status": f["status"],
            "remediation_due_date": due.isoformat(),
        })
    return {
        "client_name": eng["client_name"],
        "target_name": eng["target_name"],
        "tester_name": eng["tester_name"],
        "test_end_date": end.isoformat(),
        "severity_counts": counts,
        "findings": findings,
    }
