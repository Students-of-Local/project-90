import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0472"
SAMPLE_NO = 472
TASK_STMT = "Write technical reports and draw charts that display statistics and data."

TITLES = [
    "Relay Panel Calibration Summary",
    "Bench Voltage Test Report",
    "PCB Trace Resistance Survey",
    "Board Thermal Log Review",
    "Harness Continuity Measurement Digest",
    "Sensor Drift Test Summary",
    "Power Supply Ripple Study",
    "Connector Insertion Force Report",
]
LABEL_SETS = [
    ["Bench A", "Bench B", "Bench C"],
    ["Lot 1", "Lot 2", "Lot 3", "Lot 4"],
    ["Rev A", "Rev B"],
    ["Line 3", "Line 7", "Line 9", "Line 12", "Line 15"],
    ["Ch-1", "Ch-2", "Ch-3"],
]
NAMES_FIRST = ["Alvarez", "Okafor", "Lindqvist", "Park", "Moreau", "Tanaka"]
CHART_CUES = {"bar": ["bar chart", "column plot"], "line": ["line chart", "trend line"]}


def pick(seed, n, k):
    h = hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest()
    return int(h, 16)


def build(seed, n):
    title = TITLES[pick(seed, n, 0) % len(TITLES)]
    labels = LABEL_SETS[pick(seed, n, 1) % len(LABEL_SETS)]
    chart_type = ["bar", "line"][pick(seed, n, 2) % 2]
    values = []
    for i in range(len(labels)):
        v = 100 + (pick(seed, n, 10 + i) % 90000) / 100.0
        values.append(round(v, 2))
    count = len(labels) * (1 + pick(seed, n, 3) % 3)
    series = [{"label": labels[i], "value": values[i]} for i in range(len(labels))]
    # Surface variation
    sheet = NAMES_FIRST[pick(seed, n, 4) % len(NAMES_FIRST)]
    style = pick(seed, n, 5) % 3
    lines = []
    if style == 0:
        lines.append(f"{title}")
        lines.append(f"Prepared by {sheet} for the drafting group.")
        lines.append(f"Measurement rows recorded: {count}")
        lines.append("Series readings:")
        for s in series:
            v = s["value"]
            lines.append(f"  {s['label']}: {v:,.2f}" if v >= 1000 else f"  {s['label']}: {v}")
    elif style == 1:
        lines.append(f"Source file header: {title}. Analyst {sheet}. Rows logged: {count}.")
        lines.append("Readings (label | value):")
        for s in series:
            lines.append(f"{s['label']} | {s['value']}")
    else:
        lines.append(f"Log for {sheet}. Count of records {count}; header reads '{title}'.")
        seg = "; ".join(f"{s['label']} reads {s['value']}" for s in series)
        lines.append("Observed: " + seg)
    lines.append(f"Requested chart style: {CHART_CUES[chart_type][pick(seed, n, 6) % 2]}.")
    text = "\n".join(lines)
    facts = {"report_title": title, "sample_count": count, "series": series}
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    out = []
    for n in range(a.per_task):
        row = build(a.seed, n)
        key = " ".join(row["input"].lower().split())
        tries = 0
        while key in seen and tries < 50:
            tries += 1
            row = build(a.seed, n * 100 + tries)
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        rid = f"d-s{a.seed}-t773-{n:02d}"
        out.append({"id": rid, "sample_no": SAMPLE_NO, "input": row["input"], "facts": row["facts"]})
    for r in out:
        sys.stdout.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
