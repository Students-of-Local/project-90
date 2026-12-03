from __future__ import annotations

from datetime import date


def answer(facts):
    review = date.fromisoformat(facts["review_date"])
    items = []
    for it in facts["items"]:
        if it["status"] == "closed":
            state = "closed"
        else:
            due = date.fromisoformat(it["due_date"])
            delta = (due - review).days
            if delta < 0:
                state = "overdue"
            elif delta <= 7:
                state = "due_within_7_days"
            else:
                state = "on_track"
        items.append({"reference": it["reference"], "follow_up_state": state})
    return {"office": facts["office"], "review_date": facts["review_date"], "items": items}
