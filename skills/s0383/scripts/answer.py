from decimal import Decimal, ROUND_HALF_UP


def _q(d):
    return d.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def answer(facts):
    g = Decimal(str(facts["growth_percent"]))
    rows = []
    total_rated = 0
    total_proj = Decimal("0")
    over = 0
    watch = 0
    for c in facts["circuits"]:
        peak = max(c["readings_amps"])
        rated = int(c["rated_amps"])
        proj = _q(Decimal(peak) * (Decimal(100) + g) / Decimal(100))
        util = _q(proj / Decimal(rated) * Decimal(100))
        if util > 100:
            st = "overloaded"
            over += 1
        elif util > 80:
            st = "watch"
            watch += 1
        else:
            st = "ok"
        total_rated += rated
        total_proj += proj
        rows.append({"circuit_id": c["circuit_id"], "projected_amps": float(proj),
                     "utilization_percent": float(util), "status": st})
    if over > 0:
        rec = "upgrade"
    elif watch > 0:
        rec = "monitor"
    else:
        rec = "no_action"
    return {
        "project_name": facts["project_name"],
        "study_type": facts["study_type"],
        "circuits": rows,
        "total_rated_amps": total_rated,
        "total_projected_amps": float(total_proj),
        "overloaded_count": over,
        "recommendation": rec,
    }
