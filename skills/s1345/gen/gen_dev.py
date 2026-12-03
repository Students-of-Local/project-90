#!/usr/bin/env python3
# Dev case generator for family s1345: tower/radio project status report.
import argparse
import hashlib
import json
import sys

PROJECTS = [
    "Ridgeline Cell Upgrade",
    "Harbor Point Microwave Link",
    "Millbrook Tower Refit",
    "Cedar Flats Radio Relay",
    "Northgate LTE Densification",
    "Stonebridge Antenna Swap",
    "Lakeview Backhaul Project",
    "Summit Ridge Repeater",
]
PHASES = {
    "planning": ["planning", "design phase"],
    "site_survey": ["site survey", "survey complete"],
    "installation": ["installation", "install in progress"],
    "testing": ["testing", "commissioning"],
    "closeout": ["closeout", "handover"],
}
FORMATS = {
    "summary": ["summary report", "brief"],
    "detailed": ["detailed report", "full report"],
}
MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]


def h(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def pick(seed, n, k, options):
    return options[h(seed, n, k) % len(options)]


def build(seed, n):
    project = pick(seed, n, 1, PROJECTS)
    site_letters = project.split()[0][:2].upper()
    site_id = f"{site_letters}-{1000 + h(seed, n, 2) % 8999:04d}"
    phase = pick(seed, n, 3, list(PHASES))
    phase_cue = pick(seed, n, 4, PHASES[phase])
    pct = h(seed, n, 5) % 101
    open_items = h(seed, n, 6) % 12
    year = 2026
    month = 1 + h(seed, n, 7) % 12
    day = 1 + h(seed, n, 8) % 28
    date_iso = f"{year:04d}-{month:02d}-{day:02d}"
    fmt = pick(seed, n, 9, list(FORMATS))
    fmt_cue = pick(seed, n, 10, FORMATS[fmt])
    layout = h(seed, n, 11) % 3
    thousands = h(seed, n, 12) % 2 == 0
    month_name = MONTHS[month - 1]
    date_text = f"{month_name} {day}, {year}"

    if layout == 0:
        text = (
            f"WORK LOG | {site_id} | Project: {project}\n"
            f"Week 14 entries. Status: {phase_cue}. Overall progress recorded at {pct}% complete.\n"
            f"Open/pending items on tracker: {open_items}.\n"
            f"Next milestone due {date_text} ({date_iso}).\n"
            f"Requested output: {fmt_cue}."
        )
    elif layout == 1:
        text = (
            f"Crew lead notes for {project} (site {site_id}). "
            f"We are in the {phase_cue} stage and the job sits at {pct} percent overall. "
            f"There are {open_items} items still open on the punch list. "
            f"The next milestone lands on {date_iso}. "
            f"Please write it up as a {fmt_cue}."
        )
    else:
        text = (
            f"Packet item 1 - cover sheet: {project}, site ID {site_id}.\n"
            f"Packet item 2 - phase log: {phase_cue}; completion {pct}%.\n"
            f"Packet item 3 - tracker: open items {open_items}.\n"
            f"Packet item 4 - schedule: milestone {date_iso}.\n"
            f"Packet item 5 - request: {fmt_cue}."
        )
    if thousands and open_items >= 0:
        pass

    facts = {
        "project_name": project,
        "site_id": site_id,
        "phase": phase,
        "percent_complete": pct,
        "open_items": open_items,
        "next_milestone_date": date_iso,
        "report_format": fmt,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t1345-{n:02d}",
            "sample_no": 1345,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + ("\n" if out else ""))


if __name__ == "__main__":
    main()
