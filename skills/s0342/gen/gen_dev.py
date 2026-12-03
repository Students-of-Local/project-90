#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s0342"
SAMPLE_NO = 342
TASK_TAG = "t342"

HOSTS = ["edge-rtr-07", "core-sw-12", "branch-fw-03", "dc2-gw-101", "lab-host-22", "ws-finance-04", "vpn-hub-9", "mgmt-node-5"]

SOFTWARE = {
    "network": ["Harbor VPN Client", "Meridian Route Agent", "Cascade SD-WAN Agent", "Lattice Net Monitor"],
    "security": ["Aegis Endpoint Guard", "Vanguard Antivirus", "Sentinel Endpoint Security", "Bastion Security Suite"],
    "firewall": ["Sentinel Firewall", "Ironwall NGFW", "Parapet Firewall Core", "Bulwark Packet Filter"],
}

CAT_CUES = {
    "network": ["network", "router", "vpn client"],
    "security": ["antivirus", "endpoint", "security"],
    "firewall": ["firewall"],
}

STATUS_CUES = {
    "installed": ["installed", "completed"],
    "failed": ["failed", "error"],
    "pending": ["pending", "queued"],
}

VERSIONS = ["4.2.1", "9.0", "2.10", "1.0.3", "7.4", "12.1.0", "3.3", "5.0.2"]


def h(seed, n, salt=""):
    digest = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(digest, 16)


def make_case(seed, n):
    r = h(seed, n)
    host = HOSTS[r % len(HOSTS)]
    count = 1 + (h(seed, n, "count") % 3)
    installs = []
    cats = ["network", "security", "firewall"]
    for i in range(count):
        cat = cats[(h(seed, n, f"cat{i}") + i) % 3]
        names = SOFTWARE[cat]
        sw = names[h(seed, n, f"sw{i}") % len(names)]
        ver = VERSIONS[h(seed, n, f"ver{i}") % len(VERSIONS)]
        status = ["installed", "failed", "pending"][h(seed, n, f"st{i}") % 3]
        installs.append({"software": sw, "category": cat, "version": ver, "status": status})
    blocking = sum(1 for x in installs if x["status"] == "failed")
    if h(seed, n, "extra") % 4 == 0:
        blocking += 1
    facts = {"host": host, "installs": installs, "blocking_issues": blocking}

    style = h(seed, n, "style") % 3
    lines = []
    if style == 0:
        lines.append(f"Install request for host {host}.")
    elif style == 1:
        lines.append(f"Network software install log. Target: {host}.")
    else:
        lines.append(f"Work order: push software to {host}.")
    for it in installs:
        cue_cat = CAT_CUES[it["category"]][h(seed, n, it["software"]) % len(CAT_CUES[it["category"]])]
        cue_st = STATUS_CUES[it["status"]][h(seed, n, it["version"]) % len(STATUS_CUES[it["status"]])]
        lines.append(f"- {it['software']} version {it['version']}, {cue_cat} package, status {cue_st}.")
    if blocking:
        lines.append(f"Blocking issues reported: {blocking}.")
    else:
        lines.append("Blocking issues reported: 0.")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = make_case(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-{TASK_TAG}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
