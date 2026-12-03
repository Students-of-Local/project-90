from __future__ import annotations


def answer(facts: dict) -> dict:
    f = facts["finding"]
    return {
        "title": f["title"],
        "host": f["host"],
        "severity": f["severity"],
        "cvss_score": f["cvss_score"],
        "status": f["status"],
        "evidence": f["evidence"],
        "remediation": f["remediation"],
    }
