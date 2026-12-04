"""Reference answer for s0055: book subject visits inside protocol windows."""
from __future__ import annotations

import datetime


def _d(s):
    return datetime.date.fromisoformat(str(s).strip())


def answer(facts):
    base = _d(facts["baseline_date"])
    closed = set(_d(s) for s in facts["closed_dates"])

    def is_open(d):
        return d.weekday() < 5 and d not in closed

    out = []
    unplaced = 0
    for v in facts["visits"]:
        one = datetime.timedelta(days=1)
        target = base + datetime.timedelta(days=int(v["target_day"]))
        before = int(v["window_before"])
        after = int(v["window_after"])
        w_open = target - datetime.timedelta(days=before)
        w_close = target + datetime.timedelta(days=after)
        vt = v["visit_type"]
        if vt == "inpatient_stay":
            sched = target
            end = target + datetime.timedelta(days=int(v["stay_nights"]))
            status = "on_target"
        else:
            sched = None
            status = "on_target"
            if is_open(target):
                sched = target
            else:
                for k in range(1, after + 1):
                    c = target + datetime.timedelta(days=k)
                    if is_open(c):
                        sched = c
                        status = "moved_within_window"
                        break
                if sched is None:
                    for k in range(1, before + 1):
                        c = target - datetime.timedelta(days=k)
                        if is_open(c):
                            sched = c
                            status = "moved_within_window"
                            break
            if sched is None:
                sched = target
                status = "no_open_day"
                unplaced += 1
            end = sched
        out.append({
            "visit_name": v["name"],
            "visit_type": vt,
            "target_date": target.isoformat(),
            "window_open": w_open.isoformat(),
            "window_close": w_close.isoformat(),
            "scheduled_date": sched.isoformat(),
            "end_date": end.isoformat(),
            "status": status,
        })
    return {"subject_id": facts["subject_id"], "visits": out, "unplaced_count": unplaced}
