from __future__ import annotations


def answer(facts):
    entries = []
    for obs in facts["observations"]:
        entries.append({
            "time": obs["time"],
            "location": obs["location"],
            "subject": obs["subject"],
            "activity": obs["activity"],
        })
    return {"log_title": facts["log_title"], "entries": entries}
