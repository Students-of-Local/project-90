"""Compute the expected install record from facts."""
from __future__ import annotations


def answer(facts):
    installs = []
    for item in facts["installs"]:
        installs.append({
            "software": item["software"],
            "category": item["category"],
            "version": item["version"],
            "status": item["status"],
        })
    return {
        "host": facts["host"],
        "installs": installs,
        "blocking_issues": int(facts["blocking_issues"]),
    }
