import argparse
import hashlib
import json
import sys

TYPES = ["postcard", "letter", "flyer", "catalog", "envelope", "booklet", "label", "brochure"]

SIZES = ["6 x 9 in", "9 x 12 in", "4 x 6 in", "8.5 x 11 in", "5 x 7 in", "3 x 5 in", "11 x 17 in", "4.25 x 5.5 in", "6 x 4 in", "7 x 10 in"]

CUES = {
    "postcard": ["postcard"],
    "letter": ["letter"],
    "flyer": ["flyer"],
    "catalog": ["catalog"],
    "envelope": ["envelope"],
    "booklet": ["booklet"],
    "label": ["label"],
    "brochure": ["brochure"],
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}{salt}".encode()).hexdigest(), 16)


def make_row(seed, sample_no, idx):
    k = h(seed, idx, "k")
    count = 1 + (k % 4)
    items = []
    for j in range(count):
        t = TYPES[h(seed, idx, f"t{j}") % len(TYPES)]
        s = SIZES[h(seed, idx, f"s{j}") % len(SIZES)]
        items.append({"item_type": t, "size": s})
    qty_base = 500 + (h(seed, idx, "q") % 9000)
    style = idx % 3
    cue_pick = lambda t, j: CUES[t][(h(seed, idx, f"c{j}")) % len(CUES[t])]
    lines = []
    if style == 0:
        lines.append("PRODUCTION ORDER -- register")
        lines.append("Ref  | Piece      | Trim size   | Qty")
        for j, it in enumerate(items):
            lines.append(f"L{j+1:02d}  | {cue_pick(it['item_type'], j)} | {it['size']} | {qty_base + j*37:,}")
    elif style == 1:
        lines.append("Production order for the spring mailing run.")
        for j, it in enumerate(items):
            lead = "Also schedule" if j else "Schedule"
            lines.append(f"{lead} a {cue_pick(it['item_type'], j)} printed at {it['size']}, quantity {qty_base + j*37}.")
    else:
        lines.append("Packet, part 1 of 2: job sheet.")
        for j, it in enumerate(items):
            lines.append(f"Item {j+1}: {cue_pick(it['item_type'], j)} | size {it['size']}")
        lines.append("Part 2 of 2: mailing notes only, no further items.")
    text = "\n".join(lines)
    return {
        "id": f"d-s{seed}-t1211-{sample_no}-{idx:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": {"items": items},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    sample_no = 1211
    for idx in range(a.per_task):
        row = make_row(a.seed, sample_no, idx)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
