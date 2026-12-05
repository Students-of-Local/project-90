"""Reference answer for s0794."""


def answer(facts):
    alert = facts["dose_alert_mgy"]
    out = []
    total = 0
    performed = 0
    for p in facts["procedures"]:
        st = p["status"]
        fi = p["finding"]
        co = p["complication"]
        total += int(p["contrast_ml"])
        if st != "cancelled":
            performed += 1
        if st == "cancelled" or fi == "not_assessed":
            interp = "not_applicable"
        else:
            interp = fi
        outcome = {"none": "no_complication", "minor": "minor_complication",
                   "major": "major_complication"}[co]
        if st == "cancelled":
            fu = "reschedule"
        elif co == "major":
            fu = "urgent_review"
        elif interp == "suspicious":
            fu = "tumor_board"
        elif interp == "indeterminate":
            fu = "repeat_imaging"
        elif co == "minor":
            fu = "observation"
        else:
            fu = "routine"
        out.append({
            "procedure": p["procedure_name"],
            "status": st,
            "interpretation": interp,
            "dose_flag": "above_alert" if p["dose_mgy"] > alert else "at_or_below_alert",
            "outcome": outcome,
            "follow_up": fu,
        })
    return {
        "report_id": facts["report_id"],
        "procedures": out,
        "performed_count": performed,
        "contrast_total_ml": total,
    }
