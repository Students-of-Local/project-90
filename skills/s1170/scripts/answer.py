"""Reference answer for family s1170: build the issued weekly schedule."""
from datetime import date, timedelta

OFF = {"none": None, "mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4}


def _d(s):
    return date.fromisoformat(s)


def answer(facts):
    ws = _d(facts["week_start"])
    closed = _d(facts["closed_date"])
    staff = facts["staff"]
    tasks = facts["tasks"]

    def is_work(s, d):
        return d.weekday() < 5 and d != closed and d.weekday() != OFF[s["day_off"]]

    def nth(s, k):
        d = ws
        n = -1
        while True:
            if is_work(s, d):
                n += 1
                if n == k:
                    return d
            d += timedelta(days=1)

    def hpd(s):
        return max(1, int(s["hours_per_day"]))

    used = [0] * len(staff)
    order = sorted(range(len(tasks)), key=lambda i: (_d(tasks[i]["due_date"]), i))
    res = [None] * len(tasks)
    for i in order:
        t = tasks[i]
        h = int(t["hours"])
        cands = [j for j, s in enumerate(staff) if s["skill"] == t["skill"]]
        if not cands:
            cands = list(range(len(staff)))
        best = None
        for j in cands:
            fin = nth(staff[j], (used[j] + h - 1) // hpd(staff[j]))
            key = (fin, j)
            if best is None or key < best:
                best = key
        fin, j = best
        start = nth(staff[j], used[j] // hpd(staff[j]))
        used[j] += h
        due = _d(t["due_date"])
        internal = due - timedelta(days=1)
        while internal.weekday() >= 5 or internal == closed:
            internal -= timedelta(days=1)
        if fin <= internal:
            status = "on_track"
        elif fin <= due:
            status = "at_risk"
        else:
            status = "late"
        res[i] = {
            "task_name": t["task_name"],
            "staff_no": j + 1,
            "start_date": start.isoformat(),
            "finish_date": fin.isoformat(),
            "internal_deadline": internal.isoformat(),
            "status": status,
        }
    load = []
    for j, s in enumerate(staff):
        wd = sum(1 for k in range(5) if is_work(s, ws + timedelta(days=k)))
        wh = wd * hpd(s)
        load.append({
            "name": s["name"],
            "work_days": wd,
            "week_hours": wh,
            "assigned_hours": used[j],
            "status": "fits_week" if used[j] <= wh else "spills_over",
        })
    return {
        "issue_date": (ws - timedelta(days=3)).isoformat(),
        "assignments": res,
        "staff_load": load,
    }
