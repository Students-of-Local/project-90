from __future__ import annotations

SEVERITY_ORDER = ["critical", "high", "medium", "low", "informational"]


def answer(facts):
    findings = facts["findings"]
    counts = {s: 0 for s in SEVERITY_ORDER}
    entries = []
    for f in findings:
        counts[f["severity"]] += 1
        entries.append({
            "id": f["id"],
            "host": f["host"],
            "title": f["title"],
            "severity": f["severity"],
            "status": f["status"],
        })
    return {
        "engagement": facts["engagement"],
        "total": len(findings),
        "counts": counts,
        "entries": entries,
    }
