from __future__ import annotations


def answer(facts):
    findings = []
    for f in facts["findings"]:
        findings.append({
            "finding_id": f["finding_id"],
            "title": f["title"],
            "severity": f["severity"],
            "asset": f["asset"],
            "status": f["status"],
            "cvss_score": f["cvss_score"],
            "repro_steps_count": f["repro_steps_count"],
            "retested": f["retested"],
        })
    return {
        "client": facts["engagement"]["client_name"],
        "test_window_end": facts["engagement"]["test_window_end"],
        "tester_count": facts["engagement"]["tester_count"],
        "findings": findings,
        "open_count": sum(1 for f in facts["findings"] if f["status"] == "open"),
        "critical_or_high_count": sum(1 for f in facts["findings"] if f["severity"] in ("critical", "high")),
    }
