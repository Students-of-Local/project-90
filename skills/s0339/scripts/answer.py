"""Answer key for s0339: network segment parameter sheet."""
from __future__ import annotations

STEPS = {
    ("installation", "router"): "set_interface_ip_and_routes",
    ("installation", "switch"): "create_vlan_and_assign_ports",
    ("installation", "hub"): "connect_cables_and_power",
    ("installation", "controller"): "set_management_ip_and_uplink",
    ("installation", "multiplexer"): "map_channels_and_clock",
    ("testing", "router"): "ping_and_traceroute",
    ("testing", "switch"): "check_port_link_and_vlan",
    ("testing", "hub"): "check_link_lights",
    ("testing", "controller"): "check_management_reachability",
    ("testing", "multiplexer"): "run_channel_loopback",
}


def subnet_for(hosts: int):
    k = 2
    while 2 ** k < hosts + 2 and k < 8:
        k += 1
    block = 2 ** k
    prefix = 32 - k
    usable = block - 2
    mask = 256 - block if block < 256 else 0
    return prefix, mask, usable


def answer(facts):
    purpose = facts["purpose"]
    segs = []
    for s in facts["segments"]:
        hosts = int(s["hosts_required"])
        prefix, mask, usable = subnet_for(hosts)
        segs.append({
            "segment_name": s["segment_name"],
            "device_type": s["device_type"],
            "link_scope": s["link_scope"],
            "vlan_id": int(s["vlan_id"]),
            "prefix_length": prefix,
            "subnet_mask_last_octet": mask,
            "usable_hosts": usable,
            "spare_hosts": usable - hosts,
            "step": STEPS[(purpose, s["device_type"])],
        })
    return {"site": facts["site"], "purpose": purpose, "segments": segs}
