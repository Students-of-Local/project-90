from __future__ import annotations


def answer(facts):
    out = {
        "store": facts["store"],
        "purchases": {"count": 0, "total": 0},
        "sales": {"count": 0, "total": 0},
        "requisitions": {"count": 0, "total": 0},
    }
    key = {"purchase": "purchases", "sale": "sales", "requisition": "requisitions"}
    for e in facts["entries"]:
        k = key[e["kind"]]
        out[k]["count"] += 1
        out[k]["total"] += e["amount"]
    for k in ("purchases", "sales", "requisitions"):
        t = out[k]["total"]
        out[k]["total"] = int(t) if float(t).is_integer() else round(t, 2)
    return out
