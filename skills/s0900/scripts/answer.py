from datetime import datetime, timedelta

HIGH_CATS = {"cheating_suspected"}
MED_CATS = {"procedure_violation", "patron_dispute", "medical_safety"}


def _mins(s):
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def _priority(cat, amt):
    if cat in HIGH_CATS or amt >= 5000:
        return "high"
    if cat in MED_CATS or amt >= 1000:
        return "medium"
    return "low"


def _fmt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:00Z")


def answer(facts):
    start = _mins(facts["shift_start"])
    y, mo, d = [int(x) for x in facts["shift_date"].split("-")]
    base = datetime(y, mo, d) + timedelta(minutes=start)
    existing = facts["existing_log"]
    keys = {(e["time"], e["location"], e["category"]) for e in existing}
    max_no = max([e["entry_no"] for e in existing]) if existing else 0
    rows = []
    offsets = []
    for i, o in enumerate(facts["observations"]):
        off = (_mins(o["time"]) - start) % 1440
        offsets.append(off)
        dup = (o["time"], o["location"], o["category"]) in keys
        rows.append({
            "location": o["location"],
            "logged_at": _fmt(base + timedelta(minutes=off)),
            "category": o["category"],
            "priority": _priority(o["category"], o["amount_at_risk"]),
            "action": "skip_duplicate" if dup else "add_to_log",
            "entry_no": 0,
        })
    adds = [i for i, r in enumerate(rows) if r["action"] == "add_to_log"]
    adds.sort(key=lambda i: (offsets[i], i))
    first = max_no + 1
    for rank, i in enumerate(adds):
        rows[i]["entry_no"] = first + rank
    high = sum(1 for i in adds if rows[i]["priority"] == "high")
    return {
        "property": facts["property_name"],
        "shift_start_at": _fmt(base),
        "entries": rows,
        "next_entry_no": first + len(adds),
        "added_count": len(adds),
        "high_priority_added": high,
        "shift_close": "notify_supervisor" if high >= 1 else "routine_close",
    }
