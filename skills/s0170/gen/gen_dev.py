#!/usr/bin/env python3
"""Development case generator for family s0170.

Prints N JSON case rows per task (one task: sample_no 170) to stdout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0170"
SAMPLE_NOS = [170]

STATUSES = ["met", "partially_met", "not_met", "not_reported"]

PLACES = ["Northfield", "Lakeside", "Harbor Point", "Redwood", "Eastgate", "Riverbend"]
UNITS = ["orders", "tickets", "shipments", "claims", "audits", "installs"]
OBJ_TEMPLATES = [
    "Reduce average {u} backlog",
    "Process {u} within SLA",
    "Cut operating cost by {p} percent",
    "Grow quarterly revenue by {p} percent",
    "Complete continuity drill for {place} site",
    "Launch {u} self-service portal",
    "Maintain uptime above {p} percent",
]
TITLES = [
    "Quarterly Operations Results",
    "Continuity Program Performance Report",
    "Annual Accomplishments Summary",
    "Operational and Financial Review",
    "Objective Attainment Report",
]


def _h(seed: int, n: int) -> int:
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def _pick(seq, seed: int, n: int, salt: str):
    return seq[int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16) % len(seq)]


def _num(seed: int, n: int, salt: str, lo: int, hi: int) -> int:
    return lo + int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16) % (hi - lo + 1)


def make_case(seed: int, sample_no: int, idx: int) -> dict:
    n = idx
    place = _pick(PLACES, seed, n, "place")
    unit = _pick(UNITS, seed, n, "unit")
    title = _pick(TITLES, seed, n, "title")
    count = 1 + _num(seed, n, "count", 0, 3)
    objectives = []
    results = []
    for k in range(count):
        tmpl = _pick(OBJ_TEMPLATES, seed, n, f"obj{k}")
        pct = _num(seed, n, f"pct{k}", 5, 40)
        objective_text = tmpl.format(u=unit, p=pct, place=place)
        status = _pick(STATUSES, seed, n, f"st{k}")
        if status == "not_reported":
            result = "No result was reported for this objective."
        else:
            achieved = _num(seed, n, f"ach{k}", 0, 100)
            result = f"Achieved {achieved} percent of target at {place}."
        objectives.append({"objective": objective_text, "status": status, "result": result})
    overall = (
        f"{count} objective(s) reviewed for {place}; "
        f"{sum(1 for o in objectives if o['status'] == 'met')} met."
    )
    expected = {"report_title": title, "objectives": objectives, "overall_summary": overall}
    spec = {"place": place, "unit": unit, "title": title, "objectives": [
        {"objective": o["objective"], "status": o["status"], "result": o["result"]} for o in objectives]}
    input_text = json.dumps({"description": f"Report on {place} objectives", "spec": spec}, sort_keys=True)
    return {
        "id": f"d-s{seed}-t{sample_no}-{idx:02d}",
        "sample_no": sample_no,
        "input": input_text,
        "expected": expected,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen: set[str] = set()
    for sample_no in SAMPLE_NOS:
        produced = 0
        idx = 0
        while produced < args.per_task:
            case = make_case(args.seed, sample_no, idx)
            idx += 1
            key = case["input"].strip().lower()
            if key in seen:
                continue
            seen.add(key)
            sys.stdout.write(json.dumps(case, sort_keys=True) + "\n")
            produced += 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
