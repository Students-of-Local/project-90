from __future__ import annotations


def answer(facts):
    tcs = facts["test_cases"]
    specs = []
    for i, tc in enumerate(tcs, start=1):
        specs.append({
            "test_id": f"TC-{i:02d}",
            "name": tc["name"],
            "precondition": tc["precondition"],
            "action": tc["action"],
            "expected_result": tc["expected_result"],
        })
    return {
        "feature_name": facts["feature_name"],
        "priority": facts["priority_label"],
        "test_specifications": specs,
    }
