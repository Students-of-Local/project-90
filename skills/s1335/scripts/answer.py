from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    labor_hours = float(facts["labor_hours"])
    materials_cost = float(facts["materials_cost"])
    labor_rate = 85.0
    total_cost = round(labor_hours * labor_rate + materials_cost, 2)

    test_verdict = facts["test_verdict"]
    handshake = facts["hdmi_edid_handshake"]
    op_status = facts["equipment_operational_status"]

    if test_verdict == "fail" or handshake == "fail":
        overall_status = "retest_required"
        follow_up = "yes"
    elif op_status == "offline_pending_parts":
        overall_status = "pending_vendor_parts"
        follow_up = "yes"
    elif test_verdict == "conditional_pass" or op_status == "operational_with_limitations":
        overall_status = "discrepancy_flagged"
        follow_up = "yes"
    else:
        overall_status = "closed_and_certified"
        follow_up = "no"

    return {
        "facility_name": facts["facility_name"],
        "work_order_no": facts["work_order_no"],
        "service_date": facts["service_date"],
        "work_order_record": {
            "service_type": facts["service_type"],
            "client_department": facts["client_department"],
            "reported_issue": facts["reported_issue"],
            "labor_hours": labor_hours,
            "materials_cost": materials_cost,
            "billing_status": facts["billing_status"],
        },
        "test_report_record": {
            "report_id": facts["report_id"],
            "audio_snr_db": float(facts["audio_snr_db"]),
            "video_jitter_ms": float(facts["video_jitter_ms"]),
            "hdmi_edid_handshake": handshake,
            "acoustic_spl_db": float(facts["acoustic_spl_db"]),
            "test_verdict": test_verdict,
        },
        "maintenance_report_record": {
            "maintenance_id": facts["maintenance_id"],
            "primary_system": facts["primary_system"],
            "action_taken": facts["action_taken"],
            "parts_replaced_count": int(facts["parts_replaced_count"]),
            "equipment_operational_status": op_status,
        },
        "record_reconciliation": {
            "overall_record_status": overall_status,
            "total_service_cost": total_cost,
            "follow_up_required": follow_up,
        },
    }
