"""Answer key for family s0285: documentation index from engineer's notes."""
from __future__ import annotations

SECTION_BY_KIND = {
    "requirement": "design_specification",
    "install_action": "installation_instructions",
    "operational_remark": "system_information",
}
SECTION_ORDER = ["design_specification", "installation_instructions", "system_information"]


def answer(facts):
    entries = facts["entries"]
    sections = [SECTION_BY_KIND[e["note_kind"]] for e in entries]
    install_idx = [i for i, s in enumerate(sections) if s == "installation_instructions"]
    ranked = sorted(install_idx, key=lambda i: (int(entries[i]["seq"]), i))
    rank = {i: n + 1 for n, i in enumerate(ranked)}
    out_entries = []
    for i, e in enumerate(entries):
        out_entries.append(
            {
                "entry_id": e["entry_id"],
                "component": e["component"],
                "section": sections[i],
                "install_order": rank.get(i, 0),
            }
        )
    counts = {s: sections.count(s) for s in SECTION_ORDER}
    missing = "none"
    for s in SECTION_ORDER:
        if counts[s] == 0:
            missing = s
            break
    return {
        "system_name": facts["system_name"],
        "release": facts["release"],
        "entries": out_entries,
        "design_specification_count": counts["design_specification"],
        "installation_instructions_count": counts["installation_instructions"],
        "system_information_count": counts["system_information"],
        "missing_section": missing,
    }
