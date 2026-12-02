"""Answer key for s1037: merge, update, sort, compile and retrieve account records."""
from __future__ import annotations

DEPTS = ["Accounts", "Billing", "Facilities", "Records"]


def answer(facts):
    recs = facts["records"]
    master_ids = {r["record_id"] for r in recs if r["source"] == "master"}
    incoming_ids = {r["record_id"] for r in recs if r["source"] == "incoming"}
    req_dept = facts["request_department"]
    req_min = facts["request_min_amount"]

    disps = []
    for r in recs:
        if r["source"] == "master":
            disps.append("superseded" if r["record_id"] in incoming_ids else "kept")
        else:
            disps.append("updated" if r["record_id"] in master_ids else "added")

    active = [i for i, d in enumerate(disps) if d != "superseded"]
    active.sort(key=lambda i: (recs[i]["department"], recs[i]["name"].casefold(), recs[i]["record_id"]))
    rank = {i: n + 1 for n, i in enumerate(active)}

    out_recs = []
    counts = {d: 0 for d in DEPTS}
    totals = {d: 0 for d in DEPTS}
    retrieved_count = 0
    retrieved_total = 0
    for i, r in enumerate(recs):
        if disps[i] == "superseded":
            dept, amt, rk, ret = "none", 0, 0, "no"
        else:
            dept, amt, rk = r["department"], r["amount"], rank[i]
            counts[dept] += 1
            totals[dept] += amt
            if dept == req_dept and amt >= req_min:
                ret = "yes"
                retrieved_count += 1
                retrieved_total += amt
            else:
                ret = "no"
        out_recs.append({
            "record_id": r["record_id"],
            "name": r["name"],
            "disposition": disps[i],
            "current_department": dept,
            "current_amount": amt,
            "sort_rank": rk,
            "retrieved": ret,
        })
    return {
        "records": out_recs,
        "department_totals": [{"department": d, "count": counts[d], "total": totals[d]} for d in DEPTS],
        "merged_count": len(active),
        "grand_total": sum(totals.values()),
        "retrieved_count": retrieved_count,
        "retrieved_total": retrieved_total,
    }
