from __future__ import annotations


def answer(facts: dict) -> dict:
    m = facts["modification"]
    t = facts["tests"]
    defects = facts["defects"]
    open_defects = [d for d in defects if d["status"] == "open"]
    critical_open = [d for d in open_defects if d["severity"] == "critical"]
    ready = t["failed_cases"] == 0 and len(open_defects) == 0 and len(critical_open) == 0
    return {
        "change_id": m["change_id"],
        "tests_run": int(t["total_cases"]),
        "tests_failed": int(t["failed_cases"]),
        "open_defects": len(open_defects),
        "ready_for_implementation": bool(ready),
        "test_date": facts["environment"]["test_date"],
    }
