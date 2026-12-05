from __future__ import annotations


def answer(facts):
    log = [
        {"time": o["time"], "location": o["location"], "activity": o["activity"]}
        for o in facts["observations"]
    ]
    return {
        "subject": facts["subject"],
        "area": facts["area"],
        "observer": facts["observer"],
        "log": log,
    }
