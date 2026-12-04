"""Answer key for s0317: build the QA test specification from design-spec facts."""
from __future__ import annotations

TYPE_BY_AREA = {
    "performance": "performance_test",
    "networking": "network_test",
    "save_data": "data_integrity_test",
    "localization": "localization_test",
    "ui_flow": "functional_test",
    "gameplay_rules": "functional_test",
    "controls": "compatibility_test",
}

PRIORITY_BY_IMPACT = {
    "crash_or_data_loss": "P1",
    "blocks_progress": "P2",
    "gameplay_degraded": "P3",
    "cosmetic": "P4",
}

CASES_BY_PRIORITY = {"P1": 5, "P2": 3, "P3": 2, "P4": 1}

ALL_PLATFORM_AREAS = ("performance", "networking", "controls")
AUTOMATED_TYPES = ("performance_test", "data_integrity_test")


def answer(facts):
    n_platforms = len(facts["platforms"])
    entries = []
    total = 0
    blocked = 0
    for r in facts["requirements"]:
        area = r["area"]
        test_type = TYPE_BY_AREA[area]
        if r["certification"] == "required":
            priority = "P1"
        else:
            priority = PRIORITY_BY_IMPACT[r["impact"]]
        threshold = int(r["threshold"])
        comp = r["comparator"]
        if comp == "at_least":
            fail_value = threshold - 1
        else:
            fail_value = threshold + 1
        scope = "all_platforms" if area in ALL_PLATFORM_AREAS else "primary_only"
        covered = n_platforms if scope == "all_platforms" else 1
        execution = "automated" if test_type in AUTOMATED_TYPES else "manual"
        if r["status"] == "draft":
            status = "blocked_draft"
            cases = 0
            runs = 0
            blocked += 1
        else:
            status = "ready_to_test"
            cases = CASES_BY_PRIORITY[priority]
            runs = cases * covered
        total += runs
        entries.append({
            "req_id": r["req_id"],
            "test_type": test_type,
            "priority": priority,
            "comparator": comp,
            "unit": r["unit"],
            "pass_value": threshold,
            "fail_value": fail_value,
            "platform_scope": scope,
            "test_cases": cases,
            "test_runs": runs,
            "execution": execution,
            "status": status,
        })
    return {
        "feature_name": facts["feature_name"],
        "build_version": facts["build_version"],
        "requirements": entries,
        "total_test_runs": total,
        "blocked_count": blocked,
    }
