"""Answer key for s0346: build the updated network documentation record."""
from __future__ import annotations

NOT_LISTED = "not listed"
SECTIONS = ["device_inventory", "ip_address_plan", "vlan_table", "port_map"]


def answer(facts):
    entries = []
    any_add = False
    any_retire = False
    ip_changed = False
    vlan_changed = False
    port_changed = False
    for d in facts["devices"]:
        changed = []
        if d["device_status"] == "decommissioned":
            act = "retire_entry"
            any_retire = True
        elif d["doc_ip"] == NOT_LISTED:
            act = "add_entry"
            any_add = True
        else:
            if d["field_ip"] != d["doc_ip"]:
                changed.append("mgmt_ip")
            if d["field_port"] != d["doc_port"]:
                changed.append("uplink_port")
            if str(int(d["field_vlan"])) != str(d["doc_vlan"]).strip():
                changed.append("vlan")
            act = "update_entry" if changed else "keep_entry"
        if "mgmt_ip" in changed:
            ip_changed = True
        if "vlan" in changed:
            vlan_changed = True
        if "uplink_port" in changed:
            port_changed = True
        if act == "retire_entry":
            label = "retired"
        elif d["test_result"] == "pass":
            label = "as_built"
        else:
            label = "planned_unverified"
        entries.append({
            "hostname": d["hostname"],
            "device_type": d["device_type"],
            "mgmt_ip": d["field_ip"],
            "uplink_port": d["field_port"],
            "vlan": int(d["field_vlan"]),
            "entry_action": act,
            "changed_fields": changed,
            "doc_label": label,
        })
    rev = int(facts["existing_revision"])
    if rev == 0:
        doc_action = "create_new"
        sections = list(SECTIONS)
    else:
        doc_action = "update_existing"
        sections = []
        if any_add or any_retire:
            sections.append("device_inventory")
        if any_add or any_retire or ip_changed:
            sections.append("ip_address_plan")
        if any_add or vlan_changed:
            sections.append("vlan_table")
        if any_add or any_retire or port_changed:
            sections.append("port_map")
    return {
        "change_ref": facts["change_ref"],
        "document_title": facts["document_title"],
        "project_type": facts["project_type"],
        "doc_action": doc_action,
        "new_revision": rev + 1,
        "sections_to_revise": sections,
        "entries": entries,
    }
