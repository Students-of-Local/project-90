from __future__ import annotations


def answer(facts):
    grounding = facts["grounding_verified"]
    grounding_status = "pass" if grounding == "yes" else "fail"
    return {
        "project": facts["project_name"],
        "items": [
            {"area": "array", "check": "verify_panel_count", "status": "pass"},
            {"area": "mounting", "check": "verify_torque", "status": "not_applicable"},
            {"area": "grounding", "check": "verify_grounding", "status": grounding_status},
            {"area": "documentation", "check": "verify_labels", "status": "not_applicable"},
            {"area": "inverter", "check": "verify_inverter_commissioned", "status": "not_applicable"},
            {"area": "documentation", "check": "verify_permits", "status": "not_applicable"},
        ],
    }
