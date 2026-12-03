"""Answer key for s0339: VLSM subnet plan for a LAN/WAN installation or test work order."""
from __future__ import annotations

MODE = {
    "router": "routed",
    "switch": "access",
    "controller": "access",
    "hub": "shared",
    "multiplexer": "trunk",
}


def _octets(n):
    return [(n >> 24) & 255, (n >> 16) & 255, (n >> 8) & 255, n & 255]


def _prefix_for(seg):
    if seg["kind"] == "wan_link":
        return 30
    need = int(seg["hosts"]) + 1
    p = 30
    while p > 1 and (1 << (32 - p)) - 2 < need:
        p -= 1
    return p


def answer(facts):
    parts = [int(x) for x in facts["base_network"].split(".")]
    base = (parts[0] << 24) | (parts[1] << 16) | (parts[2] << 8) | parts[3]
    bp = int(facts["base_prefix"])
    total = 1 << (32 - bp)
    base = base - (base % total)
    end = base + total
    segs = facts["segments"]
    prefixes = [_prefix_for(s) for s in segs]
    order = sorted(
        range(len(segs)),
        key=lambda i: (0 if segs[i]["role"] == "production" else 1, prefixes[i], i),
    )
    placed = {}
    cursor = base
    used = 0
    for i in order:
        size = 1 << (32 - prefixes[i])
        start = ((cursor - base + size - 1) // size) * size + base
        if start + size <= end:
            placed[i] = start
            cursor = start + size
            used += size
    out = []
    for i, s in enumerate(segs):
        p = prefixes[i]
        size = 1 << (32 - p)
        if i in placed:
            net = placed[i]
            network = _octets(net)
            gateway = _octets(net + 1)
            broadcast = _octets(net + size - 1)
            status = "allocated"
        else:
            network = [0, 0, 0, 0]
            gateway = [0, 0, 0, 0]
            broadcast = [0, 0, 0, 0]
            status = "no_space"
        out.append({
            "name": s["name"],
            "vlan_id": int(s["vlan_id"]),
            "device": s["device"],
            "interface_mode": MODE[s["device_type"]],
            "prefix": p,
            "network": network,
            "gateway": gateway,
            "broadcast": broadcast,
            "usable_hosts": size - 2,
            "status": status,
        })
    return {
        "site": facts["site"],
        "segments": out,
        "addresses_used": used,
        "addresses_free": total - used,
    }
