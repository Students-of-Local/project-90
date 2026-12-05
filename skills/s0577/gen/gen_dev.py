#!/usr/bin/env python3
# Dev case generator for family s0577 (hydrologic data delivery lookup).
import argparse
import hashlib
import json
import sys

FAMILY = "s0577"
TASK_SAMPLE = 577

REQUESTERS = [
    "Harbor Supply Co", "Oakridge Contractors LLC", "Pinecrest Engineering",
    "Valley Water Authority", "Northfork Survey Group", "Cedar Basin Partners",
    "Redstone Civil Works", "Lakeview Municipal Office", "Delta Irrigation District",
    "Summit Environmental Inc",
]
TYPES = {
    "streamflow": ("streamflow", "discharge", "cfs"),
    "precipitation": ("precipitation", "rainfall", "in"),
    "water_quality": ("water quality", "turbidity", "NTU"),
}
TYPE_ORDER = ["streamflow", "precipitation", "water_quality"]
STATIONS = ["GS-1182", "GS-4417", "GS-2290", "GS-0731", "GS-5508", "GS-3346"]
MONTHS = [("2025-01-01", "2025-01-31"), ("2025-02-01", "2025-02-28"),
          ("2025-03-01", "2025-03-31"), ("2025-04-01", "2025-04-30"),
          ("2025-05-01", "2025-05-31")]


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def fmt_num(x, commas):
    if isinstance(x, float):
        s = f"{x:.1f}"
        if commas:
            whole, frac = s.split(".")
            return f"{int(whole):,}.{frac}"
        return s
    return f"{x:,}" if commas else str(x)


def build(seed, n):
    key = f"{seed}-{n}"
    requester = pick(REQUESTERS, key + "r")
    rtype = pick(TYPE_ORDER, key + "t")
    station = pick(STATIONS, key + "s")
    ps, pe = pick(MONTHS, key + "m")
    count = 8 + h(key + "c") % 40
    base = 50 + h(key + "v") % 900
    vals = []
    for i in range(count):
        vals.append(round(base + ((h(f"{key}{i}") % 1000) / 10.0), 1))
    total = round(sum(vals), 1)
    commas = (h(key + "k") % 2 == 0)
    name, cue, unit = TYPES[rtype]
    style = n % 3
    rows = []
    for i, v in enumerate(vals):
        day = 1 + i
        rows.append(f"{ps[:8]}{day:02d} {station} {fmt_num(v, False)} {unit}")
    if style == 0:
        text = (
            f"DATA REQUEST LOG\nRequester: {requester}\n"
            f"Request category: {cue} records requested for station {station}, "
            f"period {ps} through {pe}.\n"
            f"Register extract (date station value unit):\n" + "\n".join(rows) +
            f"\nTotal of measured values in this register: {fmt_num(total, commas)}\n"
        )
    elif style == 1:
        text = (
            f"Please deliver the {cue} data for {station} covering {ps} to {pe}. "
            f"This request comes from {requester}. The gauge logged {count} matching "
            f"entries with measured values summing to {fmt_num(total, commas)} {unit}. "
            f"Entries: " + "; ".join(rows) + "."
        )
    else:
        text = (
            f"Packet item 1: Customer request form. Name: {requester}.\n"
            f"Packet item 2: {name} observations, station {station}, {ps} - {pe}.\n"
            f"Packet item 3: row listing\n" + "\n".join(rows) + "\n"
            f"Packet item 4: subtotal {fmt_num(total, commas)} across {count} records.\n"
        )
    facts = {
        "requester": requester,
        "request_type": rtype,
        "station": station,
        "period_start": ps,
        "period_end": pe,
        "record_count": count,
        "total_volume": total,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{n:02d}",
            "sample_no": TASK_SAMPLE,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
