"""Answer key for s0285: documentation plan from handover notes."""
from __future__ import annotations

DOC_OF = {
    "requirement": "design_specification",
    "interface": "design_specification",
    "data_model": "design_specification",
    "prerequisite": "installation_instructions",
    "install_step": "installation_instructions",
    "configuration": "installation_instructions",
    "verification": "installation_instructions",
    "contact": "system_information",
    "license": "system_information",
    "known_issue": "system_information",
    "backup_schedule": "system_information",
}
DECISION = {"confirmed": "publish", "draft": "hold_for_review"}


def answer(facts):
    counts = {
        "design_specification": 0,
        "installation_instructions": 0,
        "system_information": 0,
    }
    held = 0
    entries = []
    for e in facts["entries"]:
        doc = DOC_OF[e["category"]]
        counts[doc] += 1
        decision = DECISION[e["status"]]
        if decision == "hold_for_review":
            held += 1
        entries.append({
            "text": e["text"],
            "category": e["category"],
            "status": e["status"],
            "document": doc,
            "seq": counts[doc],
            "decision": decision,
        })
    return {
        "system_name": facts["system_name"],
        "doc_version": facts["doc_version"],
        "entries": entries,
        "design_count": counts["design_specification"],
        "install_count": counts["installation_instructions"],
        "info_count": counts["system_information"],
        "held_count": held,
    }
