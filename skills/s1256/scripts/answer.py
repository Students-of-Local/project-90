from __future__ import annotations


def answer(facts):
    as_of = facts["as_of"]
    items = []
    open_count = 0
    overdue_count = 0
    for it in facts["items"]:
        is_open = it["status"] == "open"
        overdue = is_open and it["due_date"] < as_of
        if is_open:
            open_count += 1
        if overdue:
            overdue_count += 1
        items.append({
            "ref": it["ref"],
            "overdue": "yes" if overdue else "no",
            "next_action_date": it["next_action_date"],
        })
    return {"open_count": open_count, "overdue_count": overdue_count, "items": items}
