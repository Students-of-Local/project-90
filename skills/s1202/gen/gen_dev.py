import argparse
import hashlib
import json
import sys

TASK_ID = "11380"
SAMPLE_NO = 1202

MATERIALS = [
    "Copper Wire", "Steel Strip", "Aluminum Sheet", "Brass Rod", "Nylon Pellets",
    "Polymer Resin", "Zinc Ingot", "Glass Vial", "Paper Roll", "Cotton Bale",
]
QUALITIES = ["A", "B", "C", "reject"]
CUES = {
    "A": ["grade A", "quality A"],
    "B": ["grade B", "quality B"],
    "C": ["grade C", "quality C"],
    "reject": ["reject", "rejected", "grade R"],
}
NAMES = ["Harbor", "Mill", "Bay", "North", "Valley", "Ridge", "Summit", "River"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def make_row(seed, n):
    packet_id = f"RC-{1000 + h(seed, n, 'pid') % 8999}"
    threshold = float(70 + h(seed, n, 'thr') % 25)
    n_lots = 2 + h(seed, n, 'nl') % 4
    lots = []
    for i in range(n_lots):
        salt = f"lot{i}"
        material = pick(MATERIALS, seed, n, salt + 'm')
        quantity = 5 + h(seed, n, salt + 'q') % 90
        weight_kg = round(10 + (h(seed, n, salt + 'w') % 90000) / 100.0, 1)
        quality = QUALITIES[h(seed, n, salt + 'g') % 4]
        test_result = round(60 + (h(seed, n, salt + 't') % 4000) / 100.0, 1)
        unit_value = round(1 + (h(seed, n, salt + 'v') % 20000) / 100.0, 2)
        lot_code = f"L-{n:02d}{i + 1}"
        lots.append({
            "lot_code": lot_code,
            "material": material,
            "quantity": quantity,
            "weight_kg": weight_kg,
            "quality": quality,
            "test_result": test_result,
            "unit_value": unit_value,
        })
    facts = {"packet_id": packet_id, "test_threshold": threshold, "lots": lots}
    return facts


def render_lot(lot, style, seed, n, i):
    cue = pick(CUES[lot["quality"]], seed, n, f"cue{i}")
    qty = lot["quantity"]
    w = lot["weight_kg"]
    wtxt = f"{w:,.1f}" if w >= 1000 and style % 2 == 0 else f"{w:.1f}"
    val = f"{lot['unit_value']:.2f}"
    tr = f"{lot['test_result']:.1f}"
    if style == 0:
        return (f"  {lot['lot_code']} | {lot['material']} | qty {qty} | "
                f"weight {wtxt} kg | {cue} | test {tr} | unit value ${val}")
    if style == 1:
        return (f"Lot {lot['lot_code']} holds {qty} units of {lot['material']}, "
                f"weighing {wtxt} kg, {cue}; test result {tr}, valued at ${val} per unit.")
    return (f"{lot['lot_code']}: {lot['material']}, {qty} pcs, {wtxt} kilograms, "
            f"{cue}, test value {tr}, unit price ${val}")


def render(facts, seed, n):
    style = h(seed, n, 'style') % 3
    lines = []
    if style == 0:
        lines.append(f"RECEIVING RECORD PACKET {facts['packet_id']}")
        lines.append(f"Minimum passing test result: {facts['test_threshold']:.1f}")
        lines.append("Line items:")
        for i, lot in enumerate(facts["lots"]):
            lines.append(render_lot(lot, 0, seed, n, i))
    elif style == 1:
        lines.append(f"Packet {facts['packet_id']} was logged at the dock this morning.")
        lines.append(f"The passing test threshold on the header reads {facts['test_threshold']:.1f}.")
        for i, lot in enumerate(facts["lots"]):
            lines.append(render_lot(lot, 1, seed, n, i))
    else:
        lines.append(f"Receiving packet record, ID {facts['packet_id']}.")
        for i, lot in enumerate(facts["lots"]):
            lines.append(render_lot(lot, 2, seed, n, i))
        lines.append(f"Header note: test threshold {facts['test_threshold']:.1f}.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        facts = make_row(args.seed, n)
        text = render(facts, args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{TASK_ID}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
