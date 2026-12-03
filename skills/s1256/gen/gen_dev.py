#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

SAMPLE_NO = 1256
TASK_ID = "23287"

OFFICES = [
    "Brindle County Clerk Office",
    "Harrow Municipal Clerk Office",
    "Lantern Ridge License Clerk Office",
    "Cobalt Valley Court Clerk Office",
    "Tamsin Falls Municipal Clerk Office",
    "Quarry Bend License Office",
]
NAMES = [
    "Alder Rowe", "Tessa Vance", "Orin Keval", "Bria Lindqvist", "Mateo Dunn",
    "Sunniva Oake", "Idris Pell", "Marisol Quen", "Teodor Haas", "Wren Castell",
    "Hollis Marr", "Ines Farrow",
]
OPEN_CUES = ["open", "pending", "awaiting"]
CLOSED_CUES = ["closed", "resolved", "completed"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_date(d):
    return d.isoformat()


def build(seed, n):
    base = date(2026, 1, 1) + timedelta(days=h(seed, n, "base") % 120)
    review = base + timedelta(days=40 + h(seed, n, "rv") % 30)
    office = pick(OFFICES, seed, n, "off")
    count = 3 + h(seed, n, "cnt") % 4
    items = []
    for i in range(count):
        offset = (h(seed, n, f"off{i}") % 31) - 15
        due = review + timedelta(days=offset)
        status = "open" if h(seed, n, f"st{i}") % 2 == 0 else "closed"
        ref = f"CR-{4400 + (h(seed, n, f'ref{i}') % 900)}"
        name = pick(NAMES, seed, n, f"nm{i}")
        items.append({
            "reference": ref,
            "correspondent": name,
            "due_date": fmt_date(due),
            "status": status,
        })
    # ensure unique references
    seen = set()
    for idx, it in enumerate(items):
        while it["reference"] in seen:
            it["reference"] = f"CR-{5300 + idx * 7 + h(seed, n, 'dup') % 50}"
        seen.add(it["reference"])
    facts = {"office": office, "review_date": fmt_date(review), "items": items}
    style = h(seed, n, "style") % 3
    cue_pick = h(seed, n, "cue")
    lines = []
    if style == 0:
        lines.append(f"{office} - correspondence follow-up register")
        lines.append(f"Review as of: {fmt_date(review)}")
        lines.append("Ref | Correspondent | Follow-up due | Status")
        for it in items:
            cue = (OPEN_CUES if it["status"] == "open" else CLOSED_CUES)[cue_pick % 3]
            lines.append(f"{it['reference']} | {it['correspondent']} | {it['due_date']} | {cue}")
    elif style == 1:
        lines.append(f"Tracking log for {office}.")
        lines.append(f"The log is reviewed as of {fmt_date(review)}.")
        for it in items:
            cue = (OPEN_CUES if it["status"] == "open" else CLOSED_CUES)[cue_pick % 3]
            lines.append(
                f"Item {it['reference']} from {it['correspondent']} needs follow-up by "
                f"{it['due_date']}; the item is {cue}."
            )
    else:
        lines.append(f"Packet for {office}")
        lines.append(f"Date of review: {fmt_date(review)}")
        lines.append("Correspondence entries:")
        for it in items:
            cue = (OPEN_CUES if it["status"] == "open" else CLOSED_CUES)[cue_pick % 3]
            lines.append(f"- {it['correspondent']}, ref {it['reference']}, due {it['due_date']}, {cue}")
        lines.append("End of packet.")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
