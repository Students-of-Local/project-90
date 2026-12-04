from datetime import date, timedelta


def _offsets(before, after):
    out = [0]
    for k in range(1, max(before, after) + 1):
        if k <= before:
            out.append(-k)
        if k <= after:
            out.append(k)
    return out


def answer(facts):
    base = date.fromisoformat(facts["baseline_date"])
    closed = set(facts["site_closed_dates"])
    unavailable = set(facts["subject_unavailable_dates"])
    result = []
    for v in facts["visits"]:
        target = base + timedelta(days=v["target_day"])
        inpatient = v["visit_type"] == "inpatient_stay"
        chosen = None
        for off in _offsets(v["window_before"], v["window_after"]):
            d = target + timedelta(days=off)
            iso = d.isoformat()
            if iso in unavailable:
                continue
            if not inpatient and (d.weekday() >= 5 or iso in closed):
                continue
            chosen = d
            break
        if chosen is None:
            chosen = target
            status = "needs_review"
        else:
            status = "scheduled"
        end = chosen + timedelta(days=v["stay_nights"])
        result.append({
            "visit_name": v["visit_name"],
            "scheduled_date": chosen.isoformat(),
            "end_date": end.isoformat(),
            "status": status,
        })
    return {"subject_id": facts["subject_id"], "visits": result}
