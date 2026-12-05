"""Reference answer for s0872: progress record per treatment objective."""
from fractions import Fraction


def _frac(x):
    return Fraction(str(x))


def answer(facts):
    results = []
    met_count = 0
    for o in facts["objectives"]:
        data = [
            s for s in o["sessions"]
            if s["session_status"] == "data_taken" and int(s["trials_total"]) > 0
        ]
        target = _frac(o["target_percent"])
        baseline = _frac(o["baseline_percent"])
        required = int(o["required_sessions"])
        pcts = [Fraction(100 * int(s["trials_correct"]), int(s["trials_total"])) for s in data]
        streak = 0
        for p in reversed(pcts):
            if p >= target:
                streak += 1
            else:
                break
        if not pcts:
            latest = 0
            status = "not_assessed"
        else:
            last = pcts[-1]
            latest = int((last + Fraction(1, 2)) // 1)
            if streak >= required:
                status = "met"
            else:
                change = last - baseline
                if change >= 10:
                    status = "progressing"
                elif change <= -10:
                    status = "regressed"
                else:
                    status = "no_change"
        if status == "met":
            nxt = "close_objective"
            met_count += 1
        elif status == "progressing":
            nxt = "continue_plan"
        else:
            nxt = "flag_for_slp"
        results.append({
            "label": o["label"],
            "sessions_with_data": len(pcts),
            "latest_percent": latest,
            "consecutive_at_criterion": streak,
            "status": status,
            "next_step": nxt,
        })
    total = len(results)
    if total > 0 and met_count == total:
        overall = "all_met"
    elif met_count == 0:
        overall = "none_met"
    else:
        overall = "some_met"
    return {
        "client_id": facts["client_id"],
        "objectives_met": met_count,
        "overall_status": overall,
        "objectives": results,
    }
