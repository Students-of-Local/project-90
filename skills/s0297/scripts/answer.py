from __future__ import annotations


def answer(facts):
    kind = facts["notice_kind"]
    messages = {
        "problem": "Problem reported; investigating.",
        "resolution": "Problem resolved.",
        "change": "Change applied.",
        "update": "Update released.",
    }
    return {
        "notice_kind": kind,
        "affected_area": facts["affected_area"],
        "event_date": facts["event_date"],
        "status": facts["status"],
        "message": messages[kind],
    }
