"""Answer key for s0276: release readiness of a tested system modification."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _rate(passed: int, executed: int) -> float:
    if executed == 0:
        return 0.0
    v = (Decimal(passed) * Decimal(100)) / Decimal(executed)
    return float(v.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def answer(facts):
    actions = []
    passed = failed = unexec = crit = major = 0
    for t in facts["tests"]:
        res = t["result"]
        sev = t["severity"]
        if res == "passed":
            passed += 1
            act = "accept"
        elif res == "failed":
            failed += 1
            if sev == "critical":
                crit += 1
                act = "fix_and_retest"
            elif sev == "major":
                major += 1
                act = "fix_and_retest"
            else:
                act = "log_and_defer"
        elif res == "blocked":
            unexec += 1
            act = "unblock_and_run"
        else:
            unexec += 1
            act = "execute"
        actions.append({"test_id": t["test_id"], "action": act})
    rate = _rate(passed, passed + failed)
    if crit > 0 or major > facts["max_major_allowed"] or rate < float(facts["min_pass_percent"]):
        decision = "hold_fix_defects"
    elif unexec > 0:
        decision = "hold_finish_testing"
    else:
        decision = "release"
    return {
        "change_id": facts["change_id"],
        "test_actions": actions,
        "passed_count": passed,
        "failed_count": failed,
        "unexecuted_count": unexec,
        "critical_failures": crit,
        "major_failures": major,
        "pass_rate_percent": rate,
        "decision": decision,
    }
