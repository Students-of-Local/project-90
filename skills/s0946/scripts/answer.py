from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

OBS = {
    "lameness": ("health", "follow_up"),
    "vomiting": ("health", "follow_up"),
    "wound_check": ("health", "routine"),
    "vaccine_given": ("health", "routine"),
    "appetite_loss": ("diet", "follow_up"),
    "diet_change": ("diet", "routine"),
    "supplement_added": ("diet", "routine"),
    "aggression": ("behavior", "follow_up"),
    "fear_response": ("behavior", "routine"),
    "pacing": ("behavior", "follow_up"),
    "cue_response": ("behavior", "routine"),
}


def answer(facts):
    prev = Decimal(str(facts["previous_weight_kg"]))
    cur = Decimal(str(facts["current_weight_kg"]))
    raw = cur - prev
    change = float(raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    limit = prev * Decimal("0.05")
    if raw <= -limit:
        wstatus = "loss"
    elif raw >= limit:
        wstatus = "gain"
    else:
        wstatus = "stable"

    offered = sum(int(m["offered_g"]) for m in facts["meals"])
    eaten = sum(int(m["eaten_g"]) for m in facts["meals"])
    pct = (200 * eaten + offered) // (2 * offered)
    if pct >= 90:
        istatus = "full"
    elif pct >= 50:
        istatus = "reduced"
    else:
        istatus = "poor"

    obs = []
    for n in facts["notes"]:
        rtype, flag = OBS[n["observation"]]
        obs.append({"record_type": rtype, "flag": flag})

    escalate = (
        any(o["flag"] == "follow_up" for o in obs)
        or wstatus == "loss"
        or istatus == "poor"
    )
    return {
        "animal_name": facts["animal_name"],
        "species": facts["species"],
        "record_date": facts["record_date"],
        "weight_change_kg": change,
        "weight_status": wstatus,
        "intake_percent": int(pct),
        "intake_status": istatus,
        "observations": obs,
        "next_step": "escalate" if escalate else "routine",
    }
