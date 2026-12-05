"""Reference answer for s0944: assign rooms to students.

Rules (all conventions live here):
- Students are handled in roster order.
- Candidate rooms: same wing and at least one free bed (beds - filled - already assigned).
- Accessible need yes: only accessible rooms. Otherwise avoid accessible rooms if any other candidate exists.
- Quiet pref quiet: prefer quiet rooms; pref any: prefer standard rooms (only when such candidates exist).
- Lowest room number wins (ties: earlier in the room list).
- No candidate: waitlist with room 0.
"""


def answer(facts):
    rooms = facts["rooms"]
    used = [int(r["occupied"]) for r in rooms]
    out = []
    for s in facts["students"]:
        cand = [i for i, r in enumerate(rooms)
                if r["wing"] == s["wing"] and int(r["beds"]) - used[i] > 0]
        if s["accessible_need"] == "yes":
            cand = [i for i in cand if rooms[i]["accessible"] == "yes"]
        else:
            plain = [i for i in cand if rooms[i]["accessible"] == "no"]
            if plain:
                cand = plain
        want = "quiet" if s["quiet_pref"] == "quiet" else "standard"
        match = [i for i in cand if rooms[i]["floor"] == want]
        if match:
            cand = match
        if cand:
            best = min(cand, key=lambda j: (int(rooms[j]["room_number"]), j))
            used[best] += 1
            out.append({"student": s["name"], "room": int(rooms[best]["room_number"]), "status": "assigned"})
        else:
            out.append({"student": s["name"], "room": 0, "status": "waitlist"})
    return {"assignments": out}
