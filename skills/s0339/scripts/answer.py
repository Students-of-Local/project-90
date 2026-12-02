"""Reference answer for s0339: VLSM subnet plan for a LAN installation work order."""
from __future__ import annotations

import math
from fractions import Fraction

MASKS = {
    24: "255.255.255.0",
    25: "255.255.255.128",
    26: "255.255.255.192",
    27: "255.255.255.224",
    28: "255.255.255.240",
    29: "255.255.255.248",
    30: "255.255.255.252",
}


def answer(facts):
    vlans = facts["vlans"]
    needs = []
    sizes = []
    for v in vlans:
        growth = Fraction(str(v["growth_percent"]))
        need = math.ceil(Fraction(int(v["devices"])) * (100 + growth) / 100) + 1
        size = 4
        while size - 2 < need:
            size *= 2
        needs.append(need)
        sizes.append(size)
    order = sorted(range(len(vlans)), key=lambda i: (-sizes[i], i))
    offsets = [0] * len(vlans)
    cur = 0
    for i in order:
        offsets[i] = cur
        cur += sizes[i]
    rows = []
    for i, v in enumerate(vlans):
        prefix = 33 - sizes[i].bit_length()
        rows.append({
            "name": v["name"],
            "required_addresses": needs[i],
            "prefix_length": prefix,
            "subnet_mask": MASKS.get(prefix, "255.255.255.0"),
            "network_last_octet": offsets[i],
            "gateway_last_octet": offsets[i] + 1,
            "broadcast_last_octet": offsets[i] + sizes[i] - 1,
        })
    return {"vlans": rows, "addresses_allocated": cur}
