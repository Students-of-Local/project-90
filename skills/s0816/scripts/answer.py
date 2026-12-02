from __future__ import annotations

import datetime as _dt


def answer(facts: dict) -> dict:
    enc = _dt.date.fromisoformat(facts["encounter_date"])
    nxt = enc + _dt.timedelta(days=int(facts["interval_days"]))
    return {
        "patient_id": facts["patient_id"],
        "encounter_date": enc.isoformat(),
        "visit_type": facts["visit_type"],
        "gestational_weeks": int(facts["gestational_weeks"]),
        "status": facts["status"],
        "next_visit_date": nxt.isoformat(),
    }
