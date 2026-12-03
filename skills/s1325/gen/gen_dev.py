#!/usr/bin/env python3
# Dev case generator for family s1325: database verification of equipment records.
import argparse
import hashlib
import json
import sys

FAMILY = "s1325"
TASK_ID = "11677"

STATUS_CUES = {
    "installed": ["installed", "in service"],
    "pending": ["pending", "scheduled"],
    "removed": ["removed", "decommissioned"],
}

PREFIXES = ["EQ", "RX", "NE", "CP", "ST"]
SERIAL_PREFIXES = ["SN", "SR", "HW", "AX"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(v, commas):
    if commas and v >= 1000:
        return f"{v:,}"
    return str(v)


def build_row(seed, n):
    k = seed * 100000 + n
    count = 3 + h(seed, n, "count") % 4
    prefix = pick(PREFIXES, seed, n, "pfx")
    serial_pfx = pick(SERIAL_PREFIXES, seed, n, "spfx")
    layout = h(seed, n, "layout") % 3
    commas = h(seed, n, "commas") % 2 == 0
    records = []
    for i in range(count):
        rid = f"{prefix}-{1000 + (k * 7 + i * 13) % 8999}"
        serial = f"{serial_pfx}-{10000 + (k * 31 + i * 97) % 89999}"
        status = pick(["installed", "pending", "removed"], seed, n, f"st{i}")
        ports = pick([0, 4, 8, 12, 16, 24, 32, 48, 1200, 2400], seed, n, f"p{i}")
        cue = pick(STATUS_CUES[status], seed, n, f"cue{i}")
        records.append({
            "record_id": rid,
            "serial_number": serial,
            "install_status": status,
            "port_count": ports,
            "_cue": cue,
        })
    rule_min = pick([4, 8, 12, 16], seed, n, "rule")
    lines = []
    if layout == 0:
        lines.append("Equipment register export (verification rule: ports must be at least "
                     f"{rule_min}; status must be installed or in service):")
        for r in records:
            lines.append(f"  {r['record_id']} | serial {r['serial_number']} | {r['_cue']} | ports {fmt_num(r['port_count'], commas)}")
    elif layout == 1:
        parts = []
        for r in records:
            parts.append(f"record {r['record_id']} (serial {r['serial_number']}) is {r['_cue']} with {fmt_num(r['port_count'], commas)} ports")
        lines.append("Verification request. Rule: at least "
                     f"{rule_min} ports, status installed. Records: " + "; ".join(parts) + ".")
    else:
        lines.append("Packet of records for review. Verification rule: port count of "
                     f"{rule_min} or more and install status installed.")
        for r in records:
            lines.append(f"Doc: equipment {r['record_id']}. Serial {r['serial_number']}. Status: {r['_cue']}. Ports recorded: {fmt_num(r['port_count'], commas)}.")
    text = "\n".join(lines)
    clean = [{k2: v2 for k2, v2 in r.items() if k2 != "_cue"} for r in records]
    return text, {"records": clean}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for n in range(args.per_task):
        text, facts = build_row(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{TASK_ID}-{n:02d}",
            "sample_no": 1325,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
