#!/usr/bin/env python3
"""Validation cases for LAN device subnet plans.

Notes, questions, logs, sheets and checklists. Field order and wording
differ from a ticket or work-order line. Addresses sit on the network,
first host, last host, broadcast or an unaligned host, and the host
count is under, equal to, or over the usable count.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 339
DEVICES = ["router", "switch", "hub", "controller", "multiplexer"]
MODES = ["installation", "testing"]
PLACES = [
    "north closet",
    "south dock",
    "east cage",
    "west loft",
    "core room",
    "spare rack",
    "loading bay",
    "annex hall",
    "creek lab",
    "pond wing",
]
SCENARIOS = [
    (16, "network", "one"),
    (30, "first", "exact"),
    (30, "broadcast", "over"),
    (24, "last", "exact"),
    (24, "mid", "over"),
    (20, "mid", "exact"),
    (17, "mid", "over"),
    (26, "first", "under"),
    (28, "broadcast", "one"),
    (22, "network", "comma"),
]
TEMPLATES = [
    "Change note, {place}. {hosts} hosts must be covered. Purpose of this change is {mode}. Gear on the bench is a {device}. The only address in scope is {address} and the prefix length is /{prefix}.",
    "Does the {device} slated for {mode} at {place} cover {hosts} hosts when its address is {address} with prefix /{prefix}?",
    "ops-log from {place}: {mode} window opened for one {device}. endpoint={address} cidr=/{prefix} headcount={hosts} hosts.",
    "Hello crew at {place}, please finish {mode} before Friday. We were handed {hosts} hosts, a {device}, and address {address}. Record the prefix as /{prefix}.",
    "sheet row for {place} | seats {hosts} hosts | job {mode} | box {device} | ip {address} | prefix /{prefix} |",
    "At {place} the address {address} was painted on the {device}. Staff listed {hosts} hosts and called the visit {mode}. They wrote prefix /{prefix} on the same tag.",
    "role: {mode}\ncount: {hosts} hosts\nprefix /{prefix}\nnameplate: {device}\nipv4: {address}\nsite: {place}",
    "Kindly define parameters on the {device} kept at {place}. This request is for {mode}. Host demand is {hosts} hosts. Use prefix length of {prefix} beside {address}.",
    "Confirm whether {hosts} hosts fit at {place}. ({mode}; {device}; {address}; prefix /{prefix})",
    "Seen {address} during a survey of {place}. Demand came in at {hosts} hosts. The booking says {mode}. Apply prefix /{prefix} on that {device} only.",
]


def num(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def with_commas(n):
    if n < 1000:
        return str(n)
    text = str(n)
    parts = []
    while text:
        parts.append(text[-3:])
        text = text[:-3]
    parts.reverse()
    return ",".join(parts)


def dotted(ip):
    parts = []
    for shift in (24, 16, 8, 0):
        parts.append(str((ip >> shift) & 255))
    return ".".join(parts)


def address_for(prefix, kind, raw):
    size = 1 << (32 - prefix)
    first = 11 + (raw % 200)
    if first >= 127:
        first += 1
    ip = (
        (first << 24)
        | (((raw >> 8) & 255) << 16)
        | (((raw >> 16) & 255) << 8)
        | ((raw >> 24) & 255)
    )
    mask = (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF
    net = ip & mask
    if kind == "network":
        off = 0
    elif kind == "first":
        off = 1
    elif kind == "last":
        off = size - 2
    elif kind == "broadcast":
        off = size - 1
    else:
        off = size // 2 + size // 3
        if off <= 1 or off >= size - 1:
            off = 2
    return dotted(net + off)


def host_count(prefix, kind):
    usable = (1 << (32 - prefix)) - 2
    if kind == "one":
        return 1
    if kind == "exact":
        return usable
    if kind == "over":
        return usable + 1
    if kind == "under":
        return usable - 1
    return usable + 50


def row(seed, index):
    device = DEVICES[(index + num(seed, 0)) % len(DEVICES)]
    mode = MODES[(index + num(seed, 1)) % len(MODES)]
    prefix, where, how = SCENARIOS[(index + num(seed, 2)) % len(SCENARIOS)]
    template = TEMPLATES[(index + num(seed, 3)) % len(TEMPLATES)]
    place = PLACES[index % len(PLACES)]
    hosts = host_count(prefix, how)
    address = address_for(prefix, where, num(seed, 1000 + index))
    text = template.format(
        place=place,
        hosts=with_commas(hosts),
        mode=mode,
        device=device,
        address=address,
        prefix=prefix,
    )
    facts = {
        "device": device,
        "mode": mode,
        "address": address,
        "prefix": prefix,
        "hosts_needed": hosts,
    }
    return {
        "id": "v-t339-%02d" % index,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        sys.stdout.write(json.dumps(row(args.seed, index), ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
