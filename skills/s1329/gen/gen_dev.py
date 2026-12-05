#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s1329"

UNITS = ["VLV-4471-B", "VLV-2209-K", "CTL-1032-A", "VLV-7755-D", "CTL-8810-F", "VLV-3366-Q"]
TESTS = ["Seat leakage test", "Actuator stroke test", "Pressure hold test", "Positioner calibration check", "Torque test"]
MATERIALS = ["Teflon seat ring", "O-ring kit", "Gasket set", "Packing ring", "Lubricant pouch", "Stem seal"]
REPAIRS = ["Replaced worn seat ring", "Recalibrated positioner", "Replaced stem packing", "Tightened actuator bolts", "Cleaned pilot orifice", "Replaced diaphragm"]
OUTCOME_CUES = {"pass": ["PASS", "within limit"], "fail": ["FAIL", "exceeds limit"]}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_int(v, comma):
    return f"{v:,}" if comma else str(v)


def build(seed, n):
    unit = pick(UNITS, seed, n, "unit")
    day = 1 + h(seed, n, "day") % 28
    month = 1 + h(seed, n, "mon") % 12
    date = f"2026-{month:02d}-{day:02d}"
    comma = h(seed, n, "comma") % 2 == 0
    layout = h(seed, n, "layout") % 3
    k_tests = 1 + h(seed, n, "kt") % 2
    k_mats = 1 + h(seed, n, "km") % 3
    k_reps = 1 + h(seed, n, "kr") % 2

    tests = []
    for i in range(k_tests):
        name = TESTS[(h(seed, n, f"tn{i}")) % len(TESTS)]
        limit = 5 + h(seed, n, f"tl{i}") % 20
        over = h(seed, n, f"to{i}") % 2 == 0
        reading = limit + 1 + h(seed, n, f"tr{i}") % 5 if over else max(0, limit - 1 - h(seed, n, f"tr{i}") % 4)
        if h(seed, n, f"tb{i}") % 4 == 0:
            reading = limit
        outcome = "pass" if reading <= limit else "fail"
        tests.append({"test_name": name, "reading": reading, "limit": limit, "outcome": outcome})

    mats = []
    for i in range(k_mats):
        mname = MATERIALS[h(seed, n, f"mn{i}") % len(MATERIALS)]
        q = 1 + h(seed, n, f"mq{i}") % 2500
        mats.append({"material": mname, "quantity": q})

    reps = []
    for i in range(k_reps):
        reps.append({"repair": REPAIRS[h(seed, n, f"rp{i}") % len(REPAIRS)]})

    total = sum(m["quantity"] for m in mats)

    cue_pick = lambda k: OUTCOME_CUES[k][h(seed, n, "cue") % 2]

    lines = []
    if layout == 0:
        lines.append(f"Work order for {unit}, serviced {date}.")
        lines.append("Test log:")
        for t in tests:
            lines.append(f"  {t['test_name']}: reading {fmt_int(t['reading'], False)}, limit {fmt_int(t['limit'], False)}, result {cue_pick(t['outcome'])}")
        lines.append("Material usage:")
        for m in mats:
            lines.append(f"  {m['material']} qty {fmt_int(m['quantity'], comma)}")
        lines.append("Repairs:")
        for r in reps:
            lines.append(f"  {r['repair']}")
    elif layout == 1:
        lines.append(f"Technician note: on {date} we serviced unit {unit}.")
        tt = "; ".join(f"{t['test_name']} read {t['reading']} against a limit of {t['limit']} ({cue_pick(t['outcome'])})" for t in tests)
        lines.append(f"Tests were: {tt}.")
        mm = ", ".join(f"{m['material']} x{fmt_int(m['quantity'], comma)}" for m in mats)
        lines.append(f"Materials consumed: {mm}.")
        rr = "; ".join(r["repair"] for r in reps)
        lines.append(f"Repairs made: {rr}.")
    else:
        lines.append(f"Packet part 1 - header: unit {unit}, service date {date}.")
        lines.append("Part 2 - test sheet:")
        for t in tests:
            lines.append(f"  | {t['test_name']} | {t['reading']} | {t['limit']} | {cue_pick(t['outcome'])} |")
        lines.append("Part 3 - parts drawn:")
        for m in mats:
            lines.append(f"  {m['material']}: {fmt_int(m['quantity'], comma)} units")
        lines.append("Part 4 - repair notes:")
        for r in reps:
            lines.append(f"  - {r['repair']}")
    text = "\n".join(lines)

    facts = {
        "unit_id": unit,
        "service_date": date,
        "test_results": tests,
        "material_usage": mats,
        "repairs": reps,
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
            "id": f"d-s{a.seed}-t{1329}-{n:02d}",
            "sample_no": 1329,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
