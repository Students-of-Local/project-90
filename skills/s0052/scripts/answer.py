"""Deterministic answer key for s0052: reconcile budget against disbursements."""


def answer(facts):
    cats = []
    tb = 0
    td = 0
    tv = 0
    for c in facts["categories"]:
        b = int(c["budgeted"])
        d = int(c["disbursed"])
        v = d - b
        if d > b:
            status = "over"
        elif d < b:
            status = "under"
        else:
            status = "within"
        cats.append({"name": c["name"], "budgeted": b, "disbursed": d, "variance": v, "status": status})
        tb += b
        td += d
        tv += v
    return {
        "study_id": facts["study_id"],
        "currency": facts["currency"],
        "categories": cats,
        "total_budgeted": tb,
        "total_disbursed": td,
        "total_variance": tv,
    }
