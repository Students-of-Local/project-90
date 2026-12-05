from __future__ import annotations

import calendar
from datetime import date
from typing import Any


def add_months(orig_date: date, months: int) -> date:
    year = orig_date.year + (orig_date.month + months - 1) // 12
    month = (orig_date.month + months - 1) % 12 + 1
    max_day = calendar.monthrange(year, month)[1]
    day = min(orig_date.day, max_day)
    return date(year, month, day)


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    office_id = facts["office_id"]
    as_of = date.fromisoformat(facts["as_of_date"])

    output_patients: list[dict[str, Any]] = []
    patients_due_or_overdue = 0
    immediate_contact_count = 0

    for p in facts["patients"]:
        last_visit = date.fromisoformat(p["last_visit_date"])
        perio = p["periodontal_status"]
        caries = p["caries_risk"]
        pref = p["preferred_contact"]
        scheduled = p["scheduled_appointment"]

        # 1. Interval
        if perio == "perio_maintenance":
            interval = 3
        else:
            # healthy or gingivitis
            interval = 4 if caries == "high" else 6

        # 2. Due date
        due_d = add_months(last_visit, interval)
        due_str = due_d.isoformat()

        # 3. Status
        if due_d > as_of:
            status = "upcoming"
        elif due_d == as_of:
            status = "due"
        else:
            status = "overdue"

        if status in ("due", "overdue"):
            patients_due_or_overdue += 1

        # 4. Contact action
        if scheduled == "yes":
            action = "none"
        else:
            if status == "upcoming":
                delta_days = (due_d - as_of).days
                if 0 < delta_days <= 30:
                    action = "send_reminder"
                else:
                    action = "none"
            elif status == "due":
                pref_map = {
                    "sms": "send_sms",
                    "call": "phone_call",
                    "email": "send_email",
                    "mail": "send_postcard",
                }
                action = pref_map[pref]
            else:  # overdue
                overdue_days = (as_of - due_d).days
                if overdue_days <= 60:
                    pref_map = {
                        "sms": "send_sms",
                        "call": "phone_call",
                        "email": "send_email",
                        "mail": "send_postcard",
                    }
                    action = pref_map[pref]
                else:
                    action = "escalate_phone_call"

        if action != "none":
            immediate_contact_count += 1

        output_patients.append({
            "patient_id": p["patient_id"],
            "patient_name": p["patient_name"],
            "recall_interval_months": interval,
            "due_date": due_str,
            "recall_status": status,
            "contact_action": action,
        })

    return {
        "office_id": office_id,
        "as_of_date": facts["as_of_date"],
        "patients": output_patients,
        "total_patients": len(output_patients),
        "patients_due_or_overdue": patients_due_or_overdue,
        "immediate_contact_count": immediate_contact_count,
    }
