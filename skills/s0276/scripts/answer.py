"""Answer key for s0276: grade each test case of a system change and decide go / no-go."""
from __future__ import annotations

from decimal import Decimal


def answer(facts):
    tol = Decimal(str(facts["tolerance"]))
    results = []
    passed = failed = deferred = 0
    crit_fail = major_fail = minor_fail = 0
    for case in facts["test_cases"]:
        if case["scope"] == "deferred":
            outcome = "deferred"
            deferred += 1
        else:
            diff = abs(Decimal(str(case["actual_value"])) - Decimal(str(case["expected_value"])))
            if diff <= tol:
                outcome = "pass"
                passed += 1
            else:
                outcome = "fail"
                failed += 1
                if case["priority"] == "critical":
                    crit_fail += 1
                elif case["priority"] == "major":
                    major_fail += 1
                else:
                    minor_fail += 1
        results.append({"case_id": case["case_id"], "outcome": outcome})
    if crit_fail >= 1:
        decision = "no_go"
    elif major_fail >= 1 or minor_fail >= 3:
        decision = "conditional_go"
    else:
        decision = "go"
    return {
        "change_id": facts["change_id"],
        "results": results,
        "passed": passed,
        "failed": failed,
        "deferred": deferred,
        "decision": decision,
    }
