#!/usr/bin/env python3
"""Development case generator for family s0408 (work-assignment planning)."""
import argparse
import hashlib
import json
import sys

FAMILY = "s0408"
SAMPLE_NO = 408

WORKER_NAMES = ["Alder", "Birch", "Cedar", "Hazel", "Juniper", "Maple", "Rowan", "Sorrel", "Tamarack", "Willow"]
MACHINE_NAMES = ["M1", "M2", "M3", "P4", "P7", "L2", "Press-A", "Lathe-3"]
DELAY_PHRASES = {
    "none": ["no delay", "no delays"],
    "minor": ["minor delay", "short delay"],
    "major": ["major delay", "long delay"],
}


def h(seed, n, salt=""):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()[:8], "big")


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def build(seed, n):
    k = 2 + h(seed, n, "k") % 3
    wnames = []
    start = h(seed, n, "wstart") % len(WORKER_NAMES)
    for i in range(k):
        wnames.append(WORKER_NAMES[(start + i) % len(WORKER_NAMES)])
    mnames = []
    mstart = h(seed, n, "mstart") % len(MACHINE_NAMES)
    for i in range(k):
        mnames.append(MACHINE_NAMES[(mstart + i) % len(MACHINE_NAMES)])
    workers = [{"name": w, "units_per_shift": 20 + h(seed, n, f"w{i}") % 60} for i, w in enumerate(wnames)]
    machines = [{"name": m, "capacity_units": 30 + h(seed, n, f"m{i}") % 80} for i, m in enumerate(mnames)]
    delay_values = ["none", "minor", "major"]
    delay = delay_values[(h(seed, n, "delay") + n) % 3]
    phrase = pick(DELAY_PHRASES[delay], seed, n, "dphrase")

    wlines = "\n".join(
        f"  - {w['name']}: observed {w['units_per_shift']} units per shift (log week {1 + i})"
        for i, w in enumerate(workers)
    )
    mlines = "\n".join(
        f"  {m['name']} | shift capacity {m['capacity_units']} units" for m in machines
    )
    style = h(seed, n, "style") % 2
    if style == 0:
        text = (
            f"Shift planning packet, sample {n} (seed {seed}).\n"
            f"Worker performance log:\n{wlines}\n"
            f"Machine capacity table:\n{mlines}\n"
            f"Production schedule note: plan the next shift from the figures above. "
            f"Anticipated status: {phrase}."
        )
    else:
        text = (
            f"Work order digest #{n}-{seed}. Workers: "
            + "; ".join(f"{w['name']} ran {w['units_per_shift']} units/shift" for w in workers)
            + ". Machines: "
            + "; ".join(f"{m['name']} cap {m['capacity_units']}" for m in machines)
            + f". Delay notice: {phrase}."
        )
    facts = {"workers": workers, "machines": machines, "delay_status": delay}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
