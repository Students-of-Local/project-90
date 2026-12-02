from __future__ import annotations

from datetime import date, timedelta


SUMMARIES = {
    "prenatal": "Prenatal visit at {w} weeks, stable, routine follow-up.",
    "postpartum": "Postpartum visit, stable, routine follow-up.",
    "well_woman": "Well woman visit, stable, routine follow-up.",
}


def answer(facts: dict) -> dict:
    enc = facts["encounter"]
    d = date.fromisoformat(enc["date"])
    nxt = d + timedelta(days=7 * int(facts["plan"]["next_visit_weeks"]))
    vt = enc["visit_type"]
    summary = SUMMARIES[vt].format(w=enc["gestational_weeks"])
    return {
        "record_entry": facts["clinical"]["findings"],
        "provider_summary": summary,
        "next_visit_date": nxt.isoformat(),
    }
