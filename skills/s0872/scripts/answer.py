"""Answer key for s0872: progress toward treatment objectives."""
from __future__ import annotations


def _pct(correct, trials):
    if trials <= 0:
        return 0
    # round half up using integer arithmetic
    return (int(correct) * 200 + int(trials)) // (2 * int(trials))


def _objective(obj):
    kept = [_pct(s["correct"], s["trials"]) for s in obj["sessions"] if s["session_type"] == "full"]
    target = obj["target_percent"]
    baseline = obj["baseline_percent"]
    if not kept:
        return 0, "no_data"
    latest = kept[-1]
    if len(kept) >= 2 and latest >= target and kept[-2] >= target:
        status = "met"
    elif latest > baseline:
        status = "progressing"
    elif latest == baseline:
        status = "no_change"
    else:
        status = "regressing"
    return latest, status


def answer(facts):
    items = []
    met = 0
    for obj in facts["objectives"]:
        latest, status = _objective(obj)
        if status == "met":
            met += 1
        items.append({"objective": obj["label"], "latest_percent": latest, "status": status})
    return {"client": facts["client"], "objectives": items, "met_count": met}
