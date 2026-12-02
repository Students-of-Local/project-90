from __future__ import annotations


def answer(facts):
    scan = facts["scan_type"]
    hour = facts["earliest_hour"]
    return {
        "patient_name": facts["patient_name"],
        "scan_type": scan,
        "date": facts["requested_date"],
        "start_time": facts["requested_date"] + "T" + format(hour, "02d") + ":00:00Z",
        "duration_minutes": facts["duration_minutes"],
        "room": facts["room"],
    }
