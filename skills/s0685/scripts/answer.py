"""Answer key for s0685: student record audit."""
from __future__ import annotations


def _action(row):
    on_file = row["entries_on_file"]
    required = row["entries_required"]
    if on_file == 0:
        return "request_missing"
    if on_file < required:
        return "complete_entry"
    if row["source_check"] == "mismatch":
        return "correct_entry"
    return "keep_as_is"


def _priority(action, authority):
    if action == "keep_as_is":
        return "none"
    if authority in ("law", "regulation"):
        return "high"
    return "normal"


def answer(facts):
    rows = []
    needing = 0
    for r in facts["records"]:
        act = _action(r)
        if act != "keep_as_is":
            needing += 1
        rows.append({
            "item": r["item"],
            "action": act,
            "priority": _priority(act, r["authority"]),
        })
    return {
        "student_name": facts["student_name"],
        "records": rows,
        "items_needing_action": needing,
        "file_result": "compliant" if needing == 0 else "needs_action",
    }
