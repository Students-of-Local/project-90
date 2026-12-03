"""Deterministic answer for the s0276 family."""


def answer(facts):
    failed = facts["failed"]
    return {
        "modification": facts["modification"],
        "total_tests": facts["total_tests"],
        "passed": facts["passed"],
        "failed": failed,
        "ready": "ready" if failed == 0 else "not_ready",
    }
