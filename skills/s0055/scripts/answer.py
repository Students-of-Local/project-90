"""Answer key for s0055: schedule protocol visits from a Day 0 date.

Conventions:
- Day N = Day 0 + N calendar days.
- clinic_visit landing on Saturday/Sunday is moved by weekend_rule:
  next_monday: Sat +2, Sun +1; previous_friday: Sat -1, Sun -2.
- inpatient_stay is never moved.
- Output order is input order; dates are YYYY-MM-DD.
"""
from __future__ import annotations

from datetime import date, timedelta


def answer(facts):
    d0 = date.fromisoformat(facts["day0"])
    rule = facts["weekend_rule"]
    out = []
    for v in facts["visits"]:
        d = d0 + timedelta(days=int(v["day"]))
        if v["visit_type"] == "clinic_visit":
            wd = d.weekday()
            if wd >= 5:
                if rule == "next_monday":
                    d = d + timedelta(days=7 - wd)
                else:
                    d = d - timedelta(days=wd - 4)
        out.append({"name": v["name"], "date": d.isoformat()})
    return {
        "study_code": facts["study_code"],
        "subject_id": facts["subject_id"],
        "visits": out,
    }
