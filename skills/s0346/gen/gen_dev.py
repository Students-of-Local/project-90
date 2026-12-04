#!/usr/bin/env python3
# Dev case generator for family s0346 (network change documentation plan).
import argparse
import hashlib
import json
import sys

FAMILY = "s0346"
TASK_ID = "19006"

SITES = [
    "Harbor Supply Co Branch 2",
    "Quillon Clinic",
    "Redfern Logistics Hub",
    "North Ridge Dental",
    "Osprey Credit Union",
    "Maple Court Library",
]
ROLES = ["router", "switch", "firewall", "access_point"]
ROLE_CUES = {
    "router": ["router"],
    "switch": ["switch"],
    "firewall": ["firewall"],
    "access_point": ["access point", "wireless AP"],
}
CHANGE_TYPES = ["installed", "reconfigured", "replaced", "removed", "no_change"]
CHANGE_CUES = {
    "installed": ["installed", "newly racked"],
    "reconfigured": ["reconfigured", "config change"],
    "replaced": ["replaced", "swapped"],
    "removed": ["removed", "decommissioned"],
    "no_change": ["no change", "unchanged"],
}
PAGE_CUES = {
    "has_page": ["existing page", "page on file"],
    "no_page": ["no page", "not yet documented"],
}
PROJECT_CUES = {
    "new_installation": ["new installation", "new install"],
    "change_to_existing": ["change to existing installation", "change to existing"],
}
HOST_PREFIX = ["HSC", "QC", "RLH", "NRD", "OCU", "MCL"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_case(seed, n):
    site = pick(SITES, seed, n, "site")
    ref = f"CHG-{20000 + (h(seed, n, 'ref') % 9000)}"
    month = 1 + h(seed, n, "mo") % 12
    day = 1 + h(seed, n, "dy") % 28
    date = f"{2025 + h(seed, n, 'yr') % 2}-{month:02d}-{day:02d}"
    project = pick(list(PROJECT_CUES), seed, n, "proj")
    ndev = 2 + h(seed, n, "nd") % 4
    devices = []
    for i in range(ndev):
        role = pick(ROLES, seed, n, f"role{i}")
        ctype = pick(CHANGE_TYPES, seed, n, f"ct{i}")
        page = pick(list(PAGE_CUES), seed, n, f"pg{i}")
        ip = f"10.{20 + (h(seed, n, f'ip1{i}') % 10)}.{h(seed, n, f'ip2{i}') % 200}.{1 + h(seed, n, f'ip3{i}') % 250}"
        host = f"{pick(HOST_PREFIX, seed, n, 'hp')}-{role[:2].upper()}-{i + 1:02d}"
        devices.append({
            "hostname": host,
            "device_role": role,
            "ip_address": ip,
            "change_type": ctype,
            "doc_page": page,
        })
    facts = {
        "site_name": site,
        "change_ref": ref,
        "change_date": date,
        "project_type": project,
        "devices": devices,
    }
    lines = [
        f"Change ticket {ref} for site {site}, dated {date}.",
        f"Scope: {PROJECT_CUES[project][0]}.",
        "Device work log:",
    ]
    for d in devices:
        lines.append(
            f"- {d['hostname']} | {ROLE_CUES[d['device_role']][0]} | mgmt {d['ip_address']} | "
            f"{CHANGE_CUES[d['change_type']][0]} | {PAGE_CUES[d['doc_page']][0]}"
        )
    text = "\n".join(lines)
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for sample_no in [346]:
        n = 0
        k = 0
        while k < args.per_task:
            case = make_case(args.seed, n)
            n += 1
            key = case["input"].lower()
            if key in seen:
                continue
            seen.add(key)
            row = {
                "id": f"d-s{args.seed}-t{TASK_ID}-{k:02d}",
                "sample_no": sample_no,
                "input": case["input"],
                "facts": case["facts"],
            }
            sys.stdout.write(json.dumps(row) + "\n")
            k += 1


if __name__ == "__main__":
    main()
