def answer(facts):
    out = {"store": facts["store"], "purchases": {"count": 0, "units": 0, "amount": 0.0}, "sales": {"count": 0, "units": 0, "amount": 0.0}, "requisitions": {"count": 0, "units": 0, "amount": 0.0}}
    key = {"purchase": "purchases", "sale": "sales", "requisition": "requisitions"}
    for e in facts["entries"]:
        b = out[key[e["kind"]]]
        b["count"] += 1
        b["units"] += e["quantity"]
        b["amount"] = round(b["amount"] + e["amount"], 2)
    return out
