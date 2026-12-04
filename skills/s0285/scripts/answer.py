"""Reference answer for s0285: build the structured system document from facts."""
from __future__ import annotations

SECTIONS = ("design_specification", "installation_instruction", "system_information")


def answer(facts):
    entries = facts["entries"]
    install_idx = [i for i, e in enumerate(entries) if e["kind"] == "installation_instruction"]
    ordered = sorted(install_idx, key=lambda i: (entries[i]["log_seq"], i))
    step_of = {i: n + 1 for n, i in enumerate(ordered)}
    out_entries = []
    for i, e in enumerate(entries):
        out_entries.append({
            "component": e["component"],
            "text": e["text"],
            "section": e["kind"],
            "step": step_of.get(i, 0),
        })
    return {
        "system_name": facts["system_name"],
        "entries": out_entries,
        "spec_count": sum(1 for e in entries if e["kind"] == "design_specification"),
        "install_count": len(install_idx),
        "info_count": sum(1 for e in entries if e["kind"] == "system_information"),
    }
