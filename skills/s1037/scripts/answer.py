"""Answer key for s1037: filter to a group, merge updates by ID, sort, compile."""
from __future__ import annotations

from decimal import Decimal


def _d(x):
    return Decimal(str(x))


def _rank(rec):
    return 1 if rec["source"] == "update" else 0


def answer(facts):
    target = facts["target_group"]
    recs = facts["records"]
    scope = [r["group"] == target for r in recs]

    winner = {}
    master_ids = set()
    for i, r in enumerate(recs):
        if not scope[i]:
            continue
        rid = r["record_id"]
        if r["source"] == "master":
            master_ids.add(rid)
        cur = winner.get(rid)
        if cur is None or _rank(r) >= _rank(recs[cur]):
            winner[rid] = i

    statuses = []
    for i, r in enumerate(recs):
        if not scope[i]:
            statuses.append("skipped")
        elif winner[r["record_id"]] != i:
            statuses.append("replaced")
        elif r["source"] == "update":
            statuses.append("updated" if r["record_id"] in master_ids else "added")
        else:
            statuses.append("kept")

    final = [i for i, s in enumerate(statuses) if s in ("kept", "updated", "added")]
    if facts["sort_by"] == "name":
        final.sort(key=lambda i: (recs[i]["name"].casefold(), i))
    else:
        final.sort(key=lambda i: (-_d(recs[i]["amount"]), i))
    pos = {i: n + 1 for n, i in enumerate(final)}

    rows = []
    total = Decimal(0)
    for i, r in enumerate(recs):
        if i in pos:
            amt = float(_d(r["amount"]))
            total += _d(r["amount"])
        else:
            amt = 0.0
        rows.append({
            "record_id": r["record_id"],
            "status": statuses[i],
            "position": pos.get(i, 0),
            "final_amount": amt,
        })
    return {"rows": rows, "record_count": len(final), "total_amount": float(total)}
