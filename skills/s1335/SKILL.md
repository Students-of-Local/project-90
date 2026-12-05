---
name: s1335
description: Maintain and reconcile comprehensive records of audiovisual work orders, test reports, and maintenance reports.
---

# Audiovisual Work Order, Test, and Maintenance Records Management

Process audiovisual field service records containing work orders, equipment test procedures, and maintenance logs into standardized, auditable archive records.

## Output Format

Emit a single JSON object without markdown code fences or narrative explanation:

{
  "facility_name": "<Exact facility name from input>",
  "work_order_no": "<Exact work order identifier>",
  "service_date": "YYYY-MM-DD",
  "work_order_record": {
    "service_type": "installation" | "preventive_maintenance" | "corrective_repair" | "emergency_service",
    "client_department": "<Exact department name>",
    "reported_issue": "<Exact issue or work description>",
    "labor_hours": 0.0,
    "materials_cost": 0.0,
    "billing_status": "billable" | "warranty" | "maintenance_contract" | "non_billable"
  },
  "test_report_record": {
    "report_id": "<Exact test report ID>",
    "audio_snr_db": 0.0,
    "video_jitter_ms": 0.0,
    "hdmi_edid_handshake": "pass" | "fail",
    "acoustic_spl_db": 0.0,
    "test_verdict": "pass" | "conditional_pass" | "fail"
  },
  "maintenance_report_record": {
    "maintenance_id": "<Exact maintenance log ID>",
    "primary_system": "conference_room_display" | "auditorium_pa" | "video_wall" | "telepresence_suite" | "paging_intercom",
    "action_taken": "firmware_upgrade" | "cable_replacement" | "filter_cleaning" | "amplifier_recalibration" | "component_swap",
    "parts_replaced_count": 0,
    "equipment_operational_status": "fully_operational" | "operational_with_limitations" | "offline_pending_parts"
  },
  "record_reconciliation": {
    "overall_record_status": "closed_and_certified" | "pending_vendor_parts" | "retest_required" | "discrepancy_flagged",
    "total_service_cost": 0.0,
    "follow_up_required": "yes" | "no"
  }
}

## Rules & Derivations

1. Copy string fields (`facility_name`, `work_order_no`, `client_department`, `reported_issue`, `report_id`, `maintenance_id`) exactly as written in the source artifact.
2. Dates: Format as `YYYY-MM-DD`.
3. Billing / Labor rates: Standard labor rate is $85.00/hour. Total service cost = (labor_hours * 85.00) + materials_cost, rounded to 2 decimal places.
4. Record reconciliation rules:
   - If `test_verdict` == "fail" or `hdmi_edid_handshake` == "fail": `overall_record_status` = "retest_required"; `follow_up_required` = "yes".
   - Else if `equipment_operational_status` == "offline_pending_parts": `overall_record_status` = "pending_vendor_parts"; `follow_up_required` = "yes".
   - Else if `test_verdict` == "conditional_pass" or `equipment_operational_status` == "operational_with_limitations": `overall_record_status` = "discrepancy_flagged"; `follow_up_required` = "yes".
   - Otherwise: `overall_record_status` = "closed_and_certified"; `follow_up_required` = "no".

## Example (EXAMPLE ONLY - do not copy values into your answer)

Input:
AUDIOVISUAL SERVICE & RECORD PACKET
Facility: Metro General Hospital
Work Order: WO-9041
Date: 2026-04-12
Dept: Emergency Operations Center
Service Category: Emergency Service Call
Reported Issue: Main video wall displaying intermittent blackout
Technician Labor Hours: 4.5
Materials Consumed: $320.00
Billing Terms: Maintenance Contract

TEST REPORT (TR-5521):
Audio SNR: 62.5 dB
Video Jitter: 1.2 ms
HDMI EDID Handshake: Handshake successful
Acoustic SPL: 74.0 dB
Verdict: All test criteria passed

MAINTENANCE LOG (ML-8810):
Primary System: Video Wall Matrix
Action Taken: Replaced damaged HDMI patch leads
Parts Replaced: 4
System Status: Fully operational

Output:
{
  "facility_name": "Metro General Hospital",
  "work_order_no": "WO-9041",
  "service_date": "2026-04-12",
  "work_order_record": {
    "service_type": "emergency_service",
    "client_department": "Emergency Operations Center",
    "reported_issue": "Main video wall displaying intermittent blackout",
    "labor_hours": 4.5,
    "materials_cost": 320.0,
    "billing_status": "maintenance_contract"
  },
  "test_report_record": {
    "report_id": "TR-5521",
    "audio_snr_db": 62.5,
    "video_jitter_ms": 1.2,
    "hdmi_edid_handshake": "pass",
    "acoustic_spl_db": 74.0,
    "test_verdict": "pass"
  },
  "maintenance_report_record": {
    "maintenance_id": "ML-8810",
    "primary_system": "video_wall",
    "action_taken": "cable_replacement",
    "parts_replaced_count": 4,
    "equipment_operational_status": "fully_operational"
  },
  "record_reconciliation": {
    "overall_record_status": "closed_and_certified",
    "total_service_cost": 702.5,
    "follow_up_required": "no"
  }
}
