"""Answer key for s0274: organize, check, adjust and weight a raw survey file."""
from __future__ import annotations

import math
from fractions import Fraction

GROUPS = ["north", "south", "east"]


def _fr(x):
    return Fraction(str(x))


def _rnd(fr, nd):
    s = 10 ** nd
    return Fraction(math.floor(fr * s + Fraction(1, 2)), s)


def answer(facts):
    recs = facts["records"]
    lo = _fr(facts["valid_min"])
    hi = _fr(facts["valid_max"])
    miss = _fr(facts["missing_code"])
    factor = _fr(facts["adjustment_factor"])
    pops = facts["populations"]

    seen = set()
    status = []
    for r in recs:
        v = _fr(r["value"])
        if r["record_id"] in seen:
            st = "duplicate"
        elif v == miss:
            st = "missing"
        elif v < lo or v > hi:
            st = "out_of_range"
        else:
            st = "ok"
        seen.add(r["record_id"])
        status.append(st)

    adj = []
    for r, st in zip(recs, status):
        adj.append(_rnd(_fr(r["value"]) * factor, 2) if st == "ok" else Fraction(0))

    order = sorted(range(len(recs)), key=lambda i: (GROUPS.index(recs[i]["group"]), i))
    pos = [0] * len(recs)
    for p, i in enumerate(order, start=1):
        pos[i] = p

    gsum = {}
    for g in GROUPS:
        idx = [i for i in range(len(recs)) if recs[i]["group"] == g and status[i] == "ok"]
        n = len(idx)
        pop = int(pops[g])
        if n > 0:
            w = _rnd(Fraction(pop, n), 4)
            tot = _rnd(sum(adj[i] for i in idx) * pop / n, 2)
        else:
            w = Fraction(0)
            tot = Fraction(0)
        gsum[g] = (n, w, tot, pop)

    out_recs = []
    for i, r in enumerate(recs):
        ok = status[i] == "ok"
        out_recs.append({
            "record_id": r["record_id"],
            "status": status[i],
            "sort_position": pos[i],
            "adjusted_value": float(adj[i]),
            "weight": float(gsum[r["group"]][1]) if ok else 0.0,
        })

    groups = []
    num = Fraction(0)
    den = 0
    for g in GROUPS:
        n, w, tot, pop = gsum[g]
        groups.append({"group": g, "valid_count": n, "weight": float(w), "weighted_total": float(tot)})
        if n > 0:
            num += tot
            den += pop
    mean = _rnd(num / den, 2) if den > 0 else Fraction(0)

    return {
        "records": out_recs,
        "groups": groups,
        "flagged_count": sum(1 for s in status if s != "ok"),
        "weighted_mean": float(mean),
    }
