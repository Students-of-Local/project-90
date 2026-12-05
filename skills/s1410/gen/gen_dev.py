import argparse
import hashlib
import json
import sys

WO_PREFIX = ["WO"]
NAMES = ["Photoresist Coat", "Oxide Etch", "Resist Strip", "Furnace Anneal", "Nitride Deposition", "Final Rinse", "Hot Plate Bake", "Ion Implant", "Metal Sputter", "Wet Clean"]
MODES = ["per_wafer", "batch"]
PER_WAFER_CUES = ["per wafer", "each wafer", "min/wafer"]
BATCH_CUES = ["per lot", "per batch", "whole lot", "batch time"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def build_facts(seed, n):
    k = 3 + h(seed, n, "k") % 4  # 3..6 operations
    names = []
    idx = h(seed, n, "names") % len(NAMES)
    for i in range(k):
        names.append(NAMES[(idx + i * 3) % len(NAMES)])
    # chain order: a permutation of names
    order = list(range(k))
    rot = h(seed, n, "rot") % k
    order = order[rot:] + order[:rot]
    chain = [names[i] for i in order]
    after = {}
    prev = "START"
    for c in chain:
        after[c] = prev
        prev = c
    ops = []
    for c in names:
        mode = pick(MODES, seed, n, "mode" + c)
        minutes = 1 + h(seed, n, "min" + c) % 60
        setpoint = 20 + h(seed, n, "sp" + c) % 900
        tol = h(seed, n, "tol" + c) % 10
        ops.append({
            "name": c, "after": after[c], "mode": mode,
            "minutes": minutes, "setpoint_c": float(setpoint),
            "tolerance_c": float(tol),
        })
    wafers = 5 + h(seed, n, "wafers") % 40
    facts = {
        "work_order_no": f"WO-{10000 + h(seed, n, 'wo') % 89999}",
        "lot_id": f"LT-{1000 + h(seed, n, 'lot') % 8999}",
        "wafer_count": wafers,
        "operations": ops,
    }
    return facts, chain


def render(facts, seed, n):
    style = h(seed, n, "style") % 3
    ops = facts["operations"]
    lines = []
    if style == 0:
        lines.append(f"WORK ORDER {facts['work_order_no']}  Lot {facts['lot_id']}  Qty {facts['wafer_count']} wafers")
        lines.append("Processing chart (listed top to bottom):")
        for i, o in enumerate(ops, 1):
            cue = PER_WAFER_CUES[0] if o["mode"] == "per_wafer" else BATCH_CUES[0]
            lines.append(f"{i}. {o['name']} | after: {o['after']} | {o['minutes']} min ({cue}) | setpoint {o['setpoint_c']} C +/- {o['tolerance_c']} C")
    elif style == 1:
        lines.append(f"Work order {facts['work_order_no']} covers lot {facts['lot_id']}, a load of {facts['wafer_count']} wafers.")
        parts = []
        for o in ops:
            cue = PER_WAFER_CUES[1] if o["mode"] == "per_wafer" else BATCH_CUES[1]
            parts.append(f"{o['name']} runs after {o['after']} for {o['minutes']} minutes {cue}, held at {o['setpoint_c']} C within {o['tolerance_c']} C")
        lines.append("Steps: " + "; ".join(parts) + ".")
    else:
        lines.append("--- WO PACKET ---")
        lines.append(f"Work order: {facts['work_order_no']}")
        lines.append(f"Lot: {facts['lot_id']}")
        lines.append(f"Wafers: {facts['wafer_count']}")
        for o in ops:
            cue = PER_WAFER_CUES[2] if o["mode"] == "per_wafer" else BATCH_CUES[2]
            lines.append(f"Op {o['name']}: prior step {o['after']}; time {o['minutes']} ({cue}); temp {o['setpoint_c']} tol {o['tolerance_c']}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seed = a.seed
    for n in range(a.per_task):
        facts, _ = build_facts(seed, n)
        text = render(facts, seed, n)
        row = {
            "id": f"d-s{seed}-t1410-{n:02d}",
            "sample_no": 1410,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
