"""Answer key for s0346: documentation plan for a network installation or change."""
from __future__ import annotations

BASE_SECTIONS = {
    "installed": ["hardware_inventory", "ip_addressing", "vlan_assignment", "topology_diagram"],
    "reconfigured": ["ip_addressing", "vlan_assignment", "config_backup"],
    "replaced": ["hardware_inventory", "config_backup"],
    "removed": ["hardware_inventory", "topology_diagram"],
    "no_change": [],
}


def next_review(change_date: str) -> str:
    y = int(change_date[0:4])
    m = int(change_date[5:7]) + 3
    if m > 12:
        m -= 12
        y += 1
    return "%04d-%02d-01" % (y, m)


def answer(facts):
    devices = []
    create = 0
    update = 0
    diagram = False
    for d in facts["devices"]:
        ct = d["change_type"]
        has = d["doc_page"] == "has_page"
        if ct == "no_change":
            act = "no_action"
        elif ct == "removed":
            act = "mark_decommissioned" if has else "no_action"
        else:
            act = "update_page" if has else "create_page"
        if act == "no_action":
            secs = []
        else:
            secs = list(BASE_SECTIONS[ct])
            if d["device_role"] == "firewall":
                secs.append("firewall_rules")
        if act == "create_page":
            create += 1
        elif act in ("update_page", "mark_decommissioned"):
            update += 1
        if "topology_diagram" in secs:
            diagram = True
        devices.append({
            "hostname": d["hostname"],
            "ip_address": d["ip_address"],
            "doc_action": act,
            "sections": secs,
        })
    return {
        "change_ref": facts["change_ref"],
        "site_name": facts["site_name"],
        "document_type": "installation_record" if facts["project_type"] == "new_installation" else "change_record",
        "revision_date": facts["change_date"],
        "next_review_date": next_review(facts["change_date"]),
        "devices": devices,
        "pages_to_create": create,
        "pages_to_update": update,
        "diagram_update": "yes" if diagram else "no",
    }
