"""Answer key for s1175: availability check and space assignment."""
from __future__ import annotations


def answer(facts):
    rows = {}
    for r in facts["inventory"]:
        rows[(r["date"], r["cabin"])] = {
            "cap": r["capacity"],
            "booked": r["booked"],
            "status": r["status"],
        }
    results = []
    for q in facts["requests"]:
        row = rows.get((q["date"], q["cabin"]))
        party = q["party_size"]
        if row is None or row["status"] != "open":
            decision, first, last, left = "not_operating", 0, 0, 0
        else:
            avail = max(0, row["cap"] - row["booked"])
            if party > avail:
                decision, first, last, left = "insufficient_space", 0, 0, avail
            else:
                first = row["booked"] + 1
                last = row["booked"] + party
                row["booked"] += party
                decision = "assigned"
                left = max(0, row["cap"] - row["booked"])
        results.append(
            {
                "customer": q["customer"],
                "decision": decision,
                "first_space": first,
                "last_space": last,
                "open_after": left,
            }
        )
    return {"results": results}
