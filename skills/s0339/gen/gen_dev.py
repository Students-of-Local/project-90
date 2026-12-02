#!/usr/bin/env python3
"""Development case generator for family s0339 (LAN device subnet parameter plans)."""
import argparse
import hashlib
import json
import sys

DEVICES = ["router", "switch", "hub", "controller", "multiplexer"]
MODES = ["installation", "testing"]

PHRASES = {
    "router": ["router"],
    "switch": ["switch"],
    "hub": ["hub"],
    "controller": ["controller"],
    "multiplexer": ["multiplexer"],
}
MODE_PHRASES = {
    "installation": ["installation"],
    "testing": ["testing"],
}

TEMPLATES = [
    "Please configure the {device} for {mode}. Address {address}/{prefix}, we need {hosts} hosts.",
    "Ticket: {mode} of {device}. IP {address} with prefix /{prefix}. Hosts required: {hosts}.",
    "Set up a {device} for {mode} on the site LAN. Use {address} as the address, mask length {prefix}, need room for {hosts} hosts.",
    "{mode_cap} work order -- {device}; address {address} prefix {prefix} hosts needed {hosts}.",
    "For the {device} {mode} run, the interface is {address}, prefix length {prefix}, and {hosts} hosts must fit.",
    "Network team: a {device} is due for {mode} this week. Assigned {address}/{prefix}; required hosts {hosts}.",
]


def rnd(seed, n, tag):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return int.from_bytes(h[:8], "big")


def pick(seed, n, tag, options):
    return options[rnd(seed, n, tag) % len(options)]


def make_row(seed, sample_no, idx):
    device = DEVICES[(rnd(seed, idx, "dev") + idx) % len(DEVICES)]
    mode = MODES[rnd(seed, idx, "mode") % len(MODES)]
    a = 10 + rnd(seed, idx, "a") % 170
    b = rnd(seed, idx, "b") % 256
    c = rnd(seed, idx, "c") % 256
    d = rnd(seed, idx, "d") % 256
    prefix = 16 + rnd(seed, idx, "p") % 15
    max_hosts = (1 << (32 - prefix)) - 2
    hosts = 1 + rnd(seed, idx, "h") % max(1, min(max_hosts + 40, 6000))
    address = f"{a}.{b}.{c}.{d}"
    template = pick(seed, idx, "tpl", TEMPLATES)
    text = template.format(
        device=device,
        mode=mode,
        mode_cap=mode.capitalize(),
        address=address,
        prefix=prefix,
        hosts=f"{hosts:,}" if hosts >= 1000 and rnd(seed, idx, "comma") % 2 else str(hosts),
    )
    facts = {
        "device": device,
        "mode": mode,
        "address": address,
        "prefix": prefix,
        "hosts_needed": hosts,
    }
    return {
        "id": f"d-s{seed}-t339-{sample_no:03d}-{idx:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_no = 339
    out = []
    for i in range(args.per_task):
        out.append(make_row(args.seed, sample_no, i))
    seen = set()
    for row in out:
        key = " ".join(row["input"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
