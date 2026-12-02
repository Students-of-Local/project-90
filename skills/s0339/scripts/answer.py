"""Reference answer for s0339: subnet parameter plan for a LAN device."""
from __future__ import annotations


def _octets(n):
    return [(n >> 24) & 255, (n >> 16) & 255, (n >> 8) & 255, n & 255]


def answer(facts):
    parts = [int(x) for x in str(facts["address"]).strip().split(".")]
    addr = 0
    for o in parts:
        addr = addr * 256 + o
    p = int(facts["prefix"])
    size = 2 ** (32 - p)
    mask_n = (0xFFFFFFFF << (32 - p)) & 0xFFFFFFFF
    net = addr & mask_n
    bc = net + size - 1
    usable = size - 2
    fits = "fits" if usable >= int(facts["hosts_needed"]) else "too_small"
    return {
        "device": facts["device"],
        "mode": facts["mode"],
        "mask": _octets(mask_n),
        "network": _octets(net),
        "broadcast": _octets(bc),
        "first_host": _octets(net + 1),
        "last_host": _octets(bc - 1),
        "usable_hosts": usable,
        "fits": fits,
    }
