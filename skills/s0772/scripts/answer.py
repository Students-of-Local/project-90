"""Answer key for s0772: establish or maintain a patient profile medication list."""
from __future__ import annotations

DECISION = {
    ("yes", "new_rx"): "keep",
    ("no", "new_rx"): "add",
    ("yes", "stop"): "remove",
    ("no", "stop"): "skip",
    ("yes", "no_change"): "keep",
    ("no", "no_change"): "skip",
}


def answer(facts):
    action = "create" if facts["profile_status"] == "new_patient" else "update"
    meds = []
    for m in facts["medications"]:
        meds.append({
            "name": m["name"],
            "decision": DECISION[(m["on_profile"], m["activity"])],
        })
    count = sum(1 for m in meds if m["decision"] in ("add", "keep"))
    return {
        "patient_name": facts["patient_name"],
        "date_of_birth": facts["date_of_birth"],
        "profile_action": action,
        "medications": meds,
        "active_count": count,
    }
