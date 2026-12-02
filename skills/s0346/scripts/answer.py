"""Answer key for s0346: network change documentation record."""
from __future__ import annotations


def answer(facts):
    change_type = facts["change_type"]
    users = int(facts["users_affected"])
    return {
        "change_type": change_type,
        "doc_action": "create" if change_type == "new_installation" else "update",
        "device_name": facts["device_name"],
        "device_type": facts["device_type"],
        "site": facts["site"],
        "ip_address": facts["ip_address"],
        "vlan_id": int(facts["vlan_id"]),
        "port_count": int(facts["port_count"]),
        "users_affected": users,
        "change_date": facts["change_date"],
        "approval": "manager_approval" if users >= 50 else "team_lead_approval",
    }
