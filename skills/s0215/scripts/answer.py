from __future__ import annotations


def answer(facts):
    base = float(facts["base_fee"])
    apps = []
    total = 0.0
    for a in facts["applications"]:
        fee = base + base * float(a["surcharge_percent"]) / 100.0
        if a["late"] == "yes":
            fee += 25.0
        fee = round(fee, 2)
        apps.append({"applicant": a["applicant"], "fee": fee})
        total += fee
    return {
        "schedule_name": facts["schedule_name"],
        "applications": apps,
        "total_to_collect": round(total, 2),
    }
