"""Reference answer for family s1037: update, merge, retrieve, sort, compile."""
from __future__ import annotations


def answer(facts):
    updates = {}
    for u in facts["updates"]:
        updates[u["record_no"]] = u["new_amount"]
    target = facts["retrieve_dept"]
    order = facts["sort_order"]

    master_rows = []
    merge_rows = []
    entries = []  # (row, dept)
    master_nos = set()

    for r in facts["master"]:
        rn = r["record_no"]
        master_nos.add(rn)
        updated = rn in updates
        amt = updates[rn] if updated else r["amount"]
        inc = r["dept"] == target
        row = {
            "record_no": rn,
            "name": r["name"],
            "change": "updated" if updated else "unchanged",
            "final_amount": float(amt),
            "included": "yes" if inc else "no",
            "rank": 0,
        }
        master_rows.append(row)
        if inc:
            entries.append(row)

    seen = set(master_nos)
    for r in facts["merge_file"]:
        rn = r["record_no"]
        dup = rn in seen
        seen.add(rn)
        inc = (not dup) and r["dept"] == target
        row = {
            "record_no": rn,
            "name": r["name"],
            "change": "duplicate_skipped" if dup else "added",
            "final_amount": float(r["amount"]),
            "included": "yes" if inc else "no",
            "rank": 0,
        }
        merge_rows.append(row)
        if inc:
            entries.append(row)

    def key(row):
        if order == "name_a_to_z":
            return (row["name"].lower(), row["record_no"])
        if order == "amount_high_to_low":
            return (-row["final_amount"], row["record_no"])
        return (row["record_no"], row["name"].lower())

    for i, row in enumerate(sorted(entries, key=key), start=1):
        row["rank"] = i

    total = round(sum(e["final_amount"] for e in entries), 2)
    return {
        "master_rows": master_rows,
        "merge_rows": merge_rows,
        "included_count": len(entries),
        "included_total": float(total),
    }
