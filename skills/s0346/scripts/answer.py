"""Answer key for s0346: decide documentation work for network installs/changes."""
from __future__ import annotations


def answer(facts):
    entries = []
    for d in facts["devices"]:
        listed = d["documented_ip"] != "none"
        if d["action"] == "removed":
            act, fld = ("retire_entry", "all") if listed else ("no_change", "none")
        elif not listed:
            act, fld = "create_entry", "all"
        else:
            ip = d["as_built_ip"] != d["documented_ip"]
            vl = d["as_built_vlan"] != d["documented_vlan"]
            if ip and vl:
                act, fld = "update_entry", "ip_address_and_vlan"
            elif ip:
                act, fld = "update_entry", "ip_address"
            elif vl:
                act, fld = "update_entry", "vlan"
            else:
                act, fld = "no_change", "none"
        entries.append({"hostname": d["hostname"], "doc_action": act, "fields_changed": fld})
    work = sum(1 for e in entries if e["doc_action"] != "no_change")
    topo = any(e["doc_action"] in ("create_entry", "retire_entry") for e in entries)
    rev = int(facts["current_revision"]) + (1 if work > 0 else 0)
    return {
        "change_ticket": facts["change_ticket"],
        "entries": entries,
        "entries_needing_work": work,
        "topology_diagram_update": "required" if topo else "not_required",
        "new_revision": rev,
    }
