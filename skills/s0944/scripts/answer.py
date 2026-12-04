"""Reference answer for s0944: assign rooms to students."""
from __future__ import annotations


def answer(facts):
    rooms = facts["rooms"]
    open_beds = [int(r["beds"]) - int(r["filled"]) for r in rooms]
    result = []
    for s in facts["students"]:
        want_type = "accessible" if s["accessibility"] == "required" else "standard"
        pos = 0
        for i, r in enumerate(rooms):
            if r["wing"] != s["gender"]:
                continue
            if r["room_type"] != want_type:
                continue
            if open_beds[i] < 1:
                continue
            pos = i + 1
            open_beds[i] -= 1
            break
        result.append({"student": s["name"], "room_position": pos})
    return {"assignments": result}
