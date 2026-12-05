from __future__ import annotations

import calendar
import datetime
from typing import Any

INTERVAL_MAP = {
    "perio_maintenance": 3,
    "moderate_gingivitis_ortho": 4,
    "routine_adult": 6,
    "pediatric_low_risk": 12,
}


def add_months(d: datetime.date, months: int) -> datetime.date:
    month_idx = d.month - 1 + months
    year = d.year + (month_idx // 12)
    month = (month_idx % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    day = min(d.day, max_day)
    return datetime.date(year, month, day)


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    as_of = datetime.date.fromisoformat(facts["as_of_date"])
    out_patients = []
    scheduled_count = 0
    overdue_count = 0

    for p in facts.get("patients", []):
        interval = INTERVAL_MAP[p["clinical_category"]]
        last_visit = datetime.date.fromisoformat(p["last_visit_date"])
        due_date = add_months(last_visit, interval)
        pref = p["preferred_contact"]

        diff_days = (due_date - as_of).days
        if due_date < as_of:
            status = "overdue"
            overdue_count += 1
            if pref == "phone":
                action = "call_patient"
            elif pref == "email":
                action = "send_overdue_email"
            else:
                action = "send_overdue_postcard"
        elif diff_days <= 30:
            status = "due_soon"
            if pref == "phone":
                action = "call_to_schedule"
            elif pref == "email":
                action = "send_email_reminder"
            else:
                action = "send_postcard_reminder"
        else:
            status = "scheduled"
            scheduled_count += 1
            action = "none"

        out_patients.append({
            "patient_id": p["patient_id"],
            "patient_name": p["patient_name"],
            "recall_interval_months": interval,
            "recall_due_date": due_date.isoformat(),
            "status": status,
            "action": action,
        })

    return {
        "clinic_name": facts["clinic_name"],
        "as_of_date": facts["as_of_date"],
        "total_patients_reviewed": len(out_patients),
        "scheduled_recalls": scheduled_count,
        "overdue_count": overdue_count,
        "patients": out_patients,
    }
