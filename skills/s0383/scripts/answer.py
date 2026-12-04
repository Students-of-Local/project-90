"""Answer key for s0383: compile feeder loading data into a study report."""
from __future__ import annotations


def _tenths(projected: int, rated: int) -> int:
    # round-half-up of projected*1000/rated, i.e. percent in tenths
    return (projected * 2000 + rated) // (2 * rated)


def _status(tenths: int) -> str:
    if tenths < 800:
        return "normal"
    if tenths <= 1000:
        return "watch"
    return "overloaded"


def answer(facts):
    study = facts["study_type"]
    rows = []
    max_t = 0
    watch = 0
    over = 0
    for f in facts["feeders"]:
        rated = int(f["rated_a"])
        peak = max(int(f["morning_a"]), int(f["afternoon_a"]), int(f["evening_a"]))
        projected = peak + (int(f["added_load_a"]) if study == "potential" else 0)
        t = _tenths(projected, rated)
        st = _status(t)
        if st == "watch":
            watch += 1
        elif st == "overloaded":
            over += 1
        if t > max_t:
            max_t = t
        rows.append({
            "feeder_id": f["feeder_id"],
            "rated_a": rated,
            "peak_reading_a": peak,
            "projected_peak_a": projected,
            "loading_percent": t / 10,
            "status": st,
        })
    if over > 0:
        rec = "upgrade_required"
    elif watch > 0:
        rec = "monitor"
    else:
        rec = "no_action"
    return {
        "project_name": facts["project_name"],
        "study_type": study,
        "feeders": rows,
        "watch_count": watch,
        "overloaded_count": over,
        "max_loading_percent": max_t / 10,
        "recommendation": rec,
    }
