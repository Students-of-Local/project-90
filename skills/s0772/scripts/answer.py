"""Answer key for s0772: establish or maintain a pharmacy patient profile."""
from __future__ import annotations


def _n(s):
    return " ".join(str(s).lower().split())


def _s(s):
    return "".join(str(s).lower().split())


def answer(facts):
    profile = facts["profile_list"]
    orders = facts["new_orders"]
    allergies = set(_n(a) for a in facts["allergies"])
    pmap = {}
    for p in profile:
        pmap.setdefault(_n(p["drug"]), _s(p["strength"]))

    results = []
    for o in orders:
        d = _n(o["drug"])
        t = o["order_type"]
        if d in allergies and t != "discontinue":
            r = "allergy_hold"
        elif t == "discontinue":
            r = "remove_from_profile" if d in pmap else "pharmacist_review"
        elif d not in pmap:
            r = "add_to_profile" if t == "new_rx" else "pharmacist_review"
        elif pmap[d] == _s(o["strength"]):
            r = "no_change"
        else:
            r = "update_strength"
        results.append({"drug": o["drug"], "result": r})

    review = []
    for p in profile:
        d = _n(p["drug"])
        mine = [x["result"] for x, o in zip(results, orders) if _n(o["drug"]) == d]
        if "remove_from_profile" in mine:
            st = "removed"
        elif "update_strength" in mine:
            st = "strength_changed"
        else:
            st = "continue"
        review.append({"drug": p["drug"], "status": st})

    count = sum(1 for x in review if x["status"] != "removed")
    count += sum(1 for x in results if x["result"] == "add_to_profile")

    action = "establish_new_profile" if facts["profile_on_file"] == "no" else "maintain_existing_profile"
    return {
        "patient_name": facts["patient_name"],
        "patient_id": facts["patient_id"],
        "profile_action": action,
        "profile_updated": facts["update_date"],
        "profile_review": review,
        "order_results": results,
        "active_medication_count": count,
    }
