"""Answer key for s0285: file system notes into documentation sections."""
from __future__ import annotations

SECTION = {
    "requirement": "design_specification",
    "architecture": "design_specification",
    "interface": "design_specification",
    "prerequisite": "installation_instruction",
    "install_step": "installation_instruction",
    "verify_step": "installation_instruction",
    "contact": "system_information",
    "known_issue": "system_information",
    "environment": "system_information",
}


def answer(facts):
    entries = []
    step = 0
    design = 0
    install = 0
    info = 0
    for note in facts["notes"]:
        sec = SECTION[note["kind"]]
        if sec == "installation_instruction":
            step += 1
            install += 1
            no = step
        else:
            no = 0
            if sec == "design_specification":
                design += 1
            else:
                info += 1
        entries.append({"text": note["text"], "section": sec, "step_no": no})
    return {
        "system_name": facts["system_name"],
        "entries": entries,
        "design_count": design,
        "install_count": install,
        "info_count": info,
    }
