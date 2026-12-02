#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s0472"

TITLES = [
    ("Panel Load Test Report", "panel load test"),
    ("Conductor Continuity Report", "continuity"),
    ("Circuit Breaker Trip Report", "breaker trip"),
]
STATS = [
    ("mean", "average"),
    ("total", "total"),
    ("maximum", "peak"),
]
CHARTS = [("bar", "bar chart"), ("line", "line chart"), ("pie", "pie chart")]
XLABELS = [("Circuit", "circuit"), ("Date", "date"), ("Panel", "panel")]
YLABELS = [
    ("Load (A)", "load in amps"),
    ("Count", "count"),
    ("Voltage (V)", "volts"),
]

NAMES = ["Panel A3", "Panel B7", "Panel C2", "Bay 4", "Unit North", "Unit South"]
LOGS = ["TL-14", "TL-22", "TL-35", "TL-41"]


def h(s):
    return hashlib.sha256(s.encode()).digest()


def pick(seed, n, tag, options):
    d = h(f"{seed}-{n}-{tag}")
    return options[int.from_bytes(d[:4], "big") % len(options)]


def num(seed, n, tag, lo, hi):
    d = h(f"{seed}-{n}-{tag}")
    return lo + int.from_bytes(d[:4], "big") % (hi - lo + 1)


def make_row(seed, sample_no, n):
    title, title_cue = pick(seed, n, "title", TITLES)
    stat, stat_cue = pick(seed, n, "stat", STATS)
    chart, chart_cue = pick(seed, n, "chart", CHARTS)
    xl, x_cue = pick(seed, n, "x", XLABELS)
    yl, y_cue = pick(seed, n, "y", YLABELS)
    count = num(seed, n, "count", 3, 6)
    values = []
    for i in range(count):
        whole = num(seed, n, f"v{i}", 5, 480)
        frac = num(seed, n, f"f{i}", 0, 9)
        values.append(round(whole + frac / 10.0, 1))
    name = pick(seed, n, "name", NAMES)
    log = pick(seed, n, "log", LOGS)
    vals_txt = ", ".join(f"{v:.1f}" for v in values)
    lines = [
        f"Drafting log {log} for {name}.",
        f"Report: {title_cue} summary.",
        f"Requested statistic: {stat_cue} of the readings.",
        f"Readings: {vals_txt}",
        f"Chart request: {chart_cue} with x-axis {x_cue} and y-axis {y_cue}.",
    ]
    text = "\n".join(lines)
    facts = {
        "report_title": title,
        "statistic_label": stat,
        "values": values,
        "chart_type": chart,
        "x_label": xl,
        "y_label": yl,
    }
    return {
        "id": f"d-s{seed}-t773-{sample_no}-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, 472, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
