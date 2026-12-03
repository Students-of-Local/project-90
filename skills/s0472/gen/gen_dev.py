import argparse
import hashlib
import json
import sys

TITLES = [
    "Relay Panel Calibration Summary",
    "Harness Continuity Test Report",
    "PCB Trace Resistance Review",
    "Connector Pin Measurement Digest",
    "Power Supply Ripple Survey",
    "Enclosure Clearance Inspection Log",
]
LABELS = [
    "Bench A", "Bench B", "Bench C", "Line 2", "Station 7", "Rack East",
    "Fixture 4", "Lab Cell D", "Probe Set 3", "Panel 9",
]
STYLES = ["register", "prose", "packet"]


def h(seed, n, k=""):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def build(seed, n):
    idx = h(seed, n)
    title = TITLES[idx % len(TITLES)]
    count = 3 + (h(seed, n, "c") % 4)
    labels = []
    values = []
    start = h(seed, n, "s") % len(LABELS)
    for i in range(count):
        labels.append(LABELS[(start + i) % len(LABELS)])
        values.append(round(5 + (h(seed, n, f"v{i}") % 4000) / 100.0, 2))
    style = STYLES[h(seed, n, "st") % len(STYLES)]
    chart_type = "bar" if h(seed, n, "ct") % 2 == 0 else "line"
    lines = []
    if style == "register":
        lines.append(f"MEASUREMENT REGISTER - {title}")
        lines.append("Row | Station | Reading")
        for i, (lab, v) in enumerate(zip(labels, values)):
            lines.append(f"{i+1} | {lab} | {v:.2f}")
        lines.append(f"Rows recorded: {count}")
    elif style == "prose":
        lines.append(f"The file titled {title} records {count} measurement rows.")
        parts = [f"{lab} read {v:.2f}" for lab, v in zip(labels, values)]
        lines.append("Readings: " + "; ".join(parts) + ".")
    else:
        lines.append(f"Packet cover: {title}")
        lines.append("Sheet 1 of 2: channel readings")
        for lab, v in zip(labels, values):
            lines.append(f"  {lab} = {v:.2f}")
        lines.append(f"Sheet 2: sample count {count}")
    text = "\n".join(lines)
    facts = {
        "report_title": title,
        "sample_count": count,
        "series": [{"label": l, "value": v} for l, v in zip(labels, values)],
    }
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": 472,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
