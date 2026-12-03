"""Answer key for s1175: check availability per request and assign spaces."""
from __future__ import annotations


def answer(facts):
    spaces = facts["spaces"]
    requests = facts["requests"]
    taken = [0] * len(spaces)
    out_requests = []
    for number, req in enumerate(requests, 1):
        matching = [
            i
            for i, s in enumerate(spaces)
            if taken[i] == 0
            and s["status"] == "open"
            and s["travel_date"] == req["travel_date"]
            and s["space_class"] == req["space_class"]
        ]
        need = int(req["party_size"])
        if len(matching) >= need and need > 0:
            for i in matching[:need]:
                taken[i] = number
            decision = "assigned"
            given = need
        else:
            decision = "not_available"
            given = 0
        out_requests.append(
            {
                "customer": req["customer"],
                "open_matching": len(matching),
                "decision": decision,
                "spaces_assigned": given,
            }
        )
    out_spaces = [
        {"space_id": s["space_id"], "assigned_request": taken[i]}
        for i, s in enumerate(spaces)
    ]
    return {"requests": out_requests, "spaces": out_spaces}
