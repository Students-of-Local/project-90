#!/usr/bin/env python3
"""Development case generator for family s1170.

Prints JSON lines: {"id", "sample_no", "input", "facts"}.
"""
import argparse
import hashlib
import json
import sys
import datetime

SAMPLE_NO = 1170
TASK_ID = "9713"

FIRST = ["Ilse", "Tomas", "Priya", "Daniel", "Ming", "Greta", "Owen", "Leila", "Kofi", "Marta"]
LAST = ["Marrow", "Abel", "Vance", "Okafor", "Lindqvist", "Dorsey", "Haruna", "Pelletier", "Quintero", "Brandt"]
TITLES = [
    "Quarterly Vendor Reconciliation", "Filing Backlog Cleanup", "Payroll Audit Prep",
    "Invoice Matching Sweep", "Records Retention Review", "Travel Expense Sorting",
    "Client Mailing Merge", "Badge Access Log Review", "Supplier Master Update",
    "Meeting Minutes Archive",
]
PRIORITY_CUES = {
    "high": ["high priority", "urgent", "priority: high"],
    "normal": ["normal priority", "priority: normal", "standard"],
    "low": ["low priority", "priority: low", "when time allows"],
}
PRIORITIES = ["high", "normal", "low"]
BASE_DATE = datetime.date(2026, 3, 2)


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def build(seed, n):
    k = h(seed, n, "k")
    # staff
    n_staff = 2 + (k % 3)
    staff = []
    used = set()
    for i in range(n_staff):
        fn = pick(FIRST, seed, n, f"f{i}")
        ln = pick(LAST, seed, n, f"l{i}")
        name = f"{fn} {ln}"
        if name in used:
            name = f"{fn} {ln}son"
        used.add(name)
        start = 8 * 60 + 30 * (h(seed, n, f"s{i}") % 3)
        length = 7 * 60 + 30 * (h(seed, n, f"e{i}") % 2) + 60
        staff.append({"name": name, "shift_start": fmt_time(start),
                      "shift_end": fmt_time(start + length)})
    # tasks
    n_tasks = 2 + (h(seed, n, "nt") % 3)
    tasks = []
    for i in range(n_tasks):
        title = pick(TITLES, seed, n, f"t{i}")
        if any(t["title"] == title for t in tasks):
            title = title + " Part " + str(i + 1)
        off = 3 + (h(seed, n, f"d{i}") % 25)
        due = BASE_DATE + datetime.timedelta(days=off)
        hours_tenths = 10 + (h(seed, n, f"h{i}") % 90)
        hours = hours_tenths / 10.0
        prio = PRIORITIES[(h(seed, n, f"p{i}") + i) % 3]
        tasks.append({"title": title, "due_date": due.isoformat(),
                      "hours_needed": hours, "priority": prio})
    facts = {"staff": staff, "tasks": tasks}
    return facts


def render_hours(x, style):
    if style == 0:
        return f"{x:.1f} hours"
    return f"{x:.1f} hrs"


def render_prio(p, n, seed):
    cues = PRIORITY_CUES[p]
    return cues[(h(seed, n, "cue" + p)) % len(cues)]


def render_input(facts, seed, n):
    style = h(seed, n, "style") % 3
    staff = facts["staff"]
    tasks = facts["tasks"]
    lines = []
    if style == 0:
        # register / table style
        lines.append("STAFFING BRIEF - office support")
        lines.append("Staff roster:")
        for s in staff:
            lines.append(f"  {s['name']} | shift {s['shift_start']} to {s['shift_end']}")
        lines.append("Open tasks:")
        for t in tasks:
            lines.append(
                f"  {t['title']} | due {t['due_date']} | needs {render_hours(t['hours_needed'], 0)} | {render_prio(t['priority'], n, seed)}"
            )
    elif style == 1:
        # running prose
        parts = ["Please plan the coming week for the office team."]
        names = []
        for s in staff:
            names.append(f"{s['name']} works {s['shift_start']} to {s['shift_end']}")
        parts.append("Staffing: " + "; ".join(names) + ".")
        for t in tasks:
            parts.append(
                f"The task {t['title']} is due on {t['due_date']}, needs {render_hours(t['hours_needed'], 1)}, and is {render_prio(t['priority'], n, seed)}."
            )
        lines.append(" ".join(parts))
    else:
        # packet of short documents
        lines.append("Packet memo 1 (roster):")
        for s in staff:
            lines.append(f"Staff member {s['name']}, shift from {s['shift_start']} until {s['shift_end']}.")
        lines.append("")
        lines.append("Packet memo 2 (work queue):")
        for t in tasks:
            lines.append(
                f"Item: {t['title']}. Deadline {t['due_date']}. Effort {render_hours(t['hours_needed'], 0)}. Flag: {render_prio(t['priority'], n, seed)}."
            )
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        facts = build(args.seed, n)
        text = render_input(facts, args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            facts = build(args.seed, n + 1000)
            text = render_input(facts, args.seed, n + 1000)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{TASK_ID}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
