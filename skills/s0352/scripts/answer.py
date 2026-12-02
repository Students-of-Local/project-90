"""Answer generator for s0352 database change test evaluations."""
from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    baseline_p99 = float(facts["baseline_p99_latency_ms"])
    post_p99 = float(facts["post_change_p99_latency_ms"])
    max_p99 = float(facts["max_allowed_latency_ms"])
    errors = int(facts["error_count"])
    discrepancies = int(facts["row_discrepancy_count"])

    latency_delta = round(post_p99 - baseline_p99, 2)
    latency_status = "PASS" if post_p99 <= max_p99 else "FAIL"
    data_integrity_status = "PASS" if discrepancies == 0 else "FAIL"
    error_status = "PASS" if errors == 0 else "FAIL"

    all_passed = (
        latency_status == "PASS"
        and data_integrity_status == "PASS"
        and error_status == "PASS"
    )

    overall_result = "PASSED" if all_passed else "FAILED"
    rollback_required = "NO" if all_passed else "YES"
    deployment_action = "APPROVE_PROMOTION" if all_passed else "TRIGGER_ROLLBACK"

    return {
        "change_id": str(facts["change_id"]),
        "target_system": str(facts["target_system"]),
        "change_type": str(facts["change_type"]),
        "latency_delta_ms": latency_delta,
        "latency_status": latency_status,
        "data_integrity_status": data_integrity_status,
        "error_status": error_status,
        "overall_result": overall_result,
        "rollback_required": rollback_required,
        "deployment_action": deployment_action,
    }
