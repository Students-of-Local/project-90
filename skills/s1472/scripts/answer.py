from __future__ import annotations

import datetime
from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    events_out: list[dict[str, Any]] = []
    total_delay = 0
    has_accident = "no"
    has_unscheduled_stop = "no"
    has_delay = "no"
    fra_count = 0

    for item in facts["events_logged"]:
        category = item["event_category"]
        if category == "accident":
            has_accident = "yes"
        elif category == "unscheduled_stop":
            has_unscheduled_stop = "yes"
        elif category == "delay":
            has_delay = "yes"

        t_start = datetime.datetime.fromisoformat(item["start_time"].replace("Z", "+00:00"))
        t_end = datetime.datetime.fromisoformat(item["end_time"].replace("Z", "+00:00"))
        duration_minutes = int(round((t_end - t_start).total_seconds() / 60))
        total_delay += duration_minutes

        is_fra = "yes" if (category == "accident" or duration_minutes >= 60) else "no"
        if is_fra == "yes":
            fra_count += 1

        events_out.append({
            "log_id": item["log_id"],
            "event_type": category,
            "location_mp": item["location_mp"],
            "start_time": item["start_time"],
            "end_time": item["end_time"],
            "delay_minutes": duration_minutes,
            "primary_cause": item["cause"],
            "fra_reportable": is_fra,
        })

    return {
        "report_id": facts["report_id"],
        "reporting_role": facts["reporting_role"],
        "train_id": facts["train_id"],
        "subdivision": facts["subdivision"],
        "events": events_out,
        "total_delay_minutes": total_delay,
        "incident_summary": {
          "has_accident": has_accident,
          "has_unscheduled_stop": has_unscheduled_stop,
          "has_delay": has_delay,
          "total_fra_reportable_events": fra_count,
        }
    }
