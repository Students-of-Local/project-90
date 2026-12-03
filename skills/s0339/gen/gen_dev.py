#!/usr/bin/env python3
# Development case generator for family s0339.
import argparse
import hashlib
import json

SITES = ["Harbor Supply Co", "Quillon Depot", "Ardent Freight", "Mosswood Clinic", "Pinecrest Labs", "Bramble Foods"]
NAMES_LAN = ["Front-Office", "Servers", "Warehouse-WiFi", "Dock-Hub", "Lab-Bench", "Guest-Net", "Printers", "Kiosk-Zone", "Vault-Admin", "Call-Centre"]
NAMES_WAN = ["Core-Link", "Branch-Link", "Edge-Link", "Uplink-A", "Uplink-B"]
DEVICES = {
    "router": "RTR", "switch": "SW", "hub": "HUB", "controller": "WLC", "multiplexer": "MUX"
}
KIND_CUES = {"lan_vlan": ["user LAN", "LAN segment"], "wan_link": ["WAN link", "point-to-point"]}
ROLE_CUES = {"production": ["production"], "test_bench": ["test bench", "lab test"]}
TYPE_CUES = {"router": "router", "switch": "switch", "hub": "hub", "controller": "controller", "multiplexer": "multiplexer"}


def h(seed, n, k=0):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seq, seed, n, k=0):
    return seq[h(seed, n, k) % len(seq)]


def fmt_num(v, style):
    return f"{v:,}" if style else str(v)


def build(seed, n):
    site = pick(SITES, seed, n, 1)
    base_prefix = 20 + h(seed, n, 2) % 5  # 20..24
    # base network aligned to its block size
    span = 1 << (32 - base_prefix)
    base_int = (10 << 24) | ((h(seed, n, 3) % 200) << 16) | ((h(seed, n, 4) % 250) << 8)
    base_int = (base_int // span) * span
    base_network = ".".join(str((base_int >> s) & 255) for s in (24, 16, 8, 0))

    count = 2 + h(seed, n, 5) % 4
    segs = []
    used_names = set()
    lan_pool = list(NAMES_LAN)
    wan_pool = list(NAMES_WAN)
    for i in range(count):
        is_wan = (h(seed, n, 10 + i) % 4 == 0)
        if is_wan:
            name = wan_pool[h(seed, n, 20 + i) % len(wan_pool)]
            kind = "wan_link"
            dtype = pick(["router", "switch"], seed, n, 30 + i)
            hosts = 2
        else:
            name = lan_pool[h(seed, n, 20 + i) % len(lan_pool)]
            kind = "lan_vlan"
            dtype = pick(["switch", "controller", "hub", "multiplexer", "router"], seed, n, 30 + i)
            hosts = 2 + h(seed, n, 40 + i) % 120
        if name in used_names:
            name = f"{name}-{i}"
        used_names.add(name)
        role = "test_bench" if h(seed, n, 50 + i) % 3 == 0 else "production"
        dev = f"{DEVICES[dtype]}-{pick(['01','02','03','07','09'], seed, n, 60 + i)}"
        segs.append({
            "name": name,
            "vlan_id": 10 + i * 10 + h(seed, n, 70 + i) % 9,
            "kind": kind,
            "role": role,
            "device": dev,
            "device_type": dtype,
            "hosts": hosts,
        })
    facts = {
        "site": site,
        "base_network": base_network,
        "base_prefix": base_prefix,
        "segments": segs,
    }
    return facts


def render(facts, seed, n):
    style_commas = h(seed, n, 80) % 2 == 0
    layout = h(seed, n, 81) % 3
    lines = []
    if layout == 0:
        lines.append(f"WORK ORDER - {facts['site']}")
        lines.append(f"Assigned address block: {facts['base_network']}/{facts['base_prefix']}")
        lines.append("Segment table:")
        lines.append("Name | VLAN | Kind | Role | Terminating device | Hosts")
        for s in facts["segments"]:
            lines.append(
                f"{s['name']} | VLAN {s['vlan_id']} | {KIND_CUES[s['kind']][0]} | "
                f"{ROLE_CUES[s['role']][0]} | {s['device']} ({TYPE_CUES[s['device_type']]}) | "
                f"{fmt_num(s['hosts'], style_commas)} hosts"
            )
    elif layout == 1:
        lines.append(f"Site: {facts['site']}. The customer has been assigned the block "
                     f"{facts['base_network']}/{facts['base_prefix']} for this installation.")
        for s in facts["segments"]:
            lines.append(
                f"The {s['name']} segment (VLAN {s['vlan_id']}) is a {KIND_CUES[s['kind']][1]} "
                f"and is marked as {ROLE_CUES[s['role']][0]}; it is terminated on {s['device']}, "
                f"which is a {TYPE_CUES[s['device_type']]}, and must serve "
                f"{fmt_num(s['hosts'], style_commas)} hosts."
            )
    else:
        lines.append("Packet: cover sheet")
        lines.append(f"Customer {facts['site']} - install block {facts['base_network']}/{facts['base_prefix']}.")
        lines.append("Device sheet:")
        for s in facts["segments"]:
            lines.append(
                f"- {s['device']}, {TYPE_CUES[s['device_type']]}, carries {s['name']} "
                f"(VLAN {s['vlan_id']}, {ROLE_CUES[s['role']][0]}, {KIND_CUES[s['kind']][0]}), "
                f"hosts {fmt_num(s['hosts'], style_commas)}."
            )
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(1, args.per_task + 1):
        facts = build(args.seed, n)
        text = render(facts, args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t339-{n-1:02d}",
            "sample_no": 339,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
