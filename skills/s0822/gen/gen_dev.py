#!/usr/bin/env python3
"""Development case generator for family s0822 (MRI appointment scheduling)."""
import argparse
import hashlib
import json
import sys

FAMILY_SAMPLE_NOS = [822]
TASK_ID = "19235"

NAMES = [
    "Orrin Vautrin", "Marisol Teague", "Dacey Ornellas", "Piero Halvorsen",
    "Ilse Marrante", "Tobin Achebe", "Rhiannon Costa", "Benedek Solis",
    "Yusra Fallon", "Corwin Adeyemi", "Sabeen Ruddock", "Halvard Kimura",
]
SCANNERS = [
    "Quillon 3T Scanner", "Kestrel 1.5T Scanner", "Aldous 7T Scanner",
    "Brenmoor 3T Scanner", "Tarsen 1.5T",
]
TYPES = ["research_subject", "clinical_patient"]
CUES = {
    "research_subject": ["research subject", "study participant", "enrolled in the study"],
    "clinical_patient": ["clinical patient", "patient referral", "referred by"],
}
MONTHS_DAYS = [(2026, 1, d) for d in range(1, 29)] + [(2026, 3, d) for d in range(1, 29)]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(v, style):
    return f"{v:,}" if style else str(v)


def build(seed, n):
    name = pick(NAMES, seed, n, "name")
    stype = TYPES[h(seed, n, "type") % 2]
    scanner = pick(SCANNERS, seed, n, "scanner")
    y, m, d = pick(MONTHS_DAYS, seed, n, "date")
    date = f"{y:04d}-{m:02d}-{d:02d}"
    start_h = 7 + h(seed, n, "sh") % 8
    window_len = 2 + h(seed, n, "wl") % 4
    scan = [30, 45, 60, 75, 90][h(seed, n, "sc") % 5]
    prep = [0, 10, 15, 20, 30][h(seed, n, "pr") % 5]
    ws = f"{date}T{start_h:02d}:00:00Z"
    we = f"{date}T{min(start_h + window_len, 23):02d}:00:00Z"
    cue = CUES[stype][h(seed, n, "cue") % 3]
    style = h(seed, n, "style") % 3
    num_style = h(seed, n, "num") % 2
    name_first = h(seed, n, "nf") % 2 == 0
    scan_s = fmt_num(scan, num_style)
    prep_s = fmt_num(prep, num_style)
    if style == 0:
        body = (f"Scheduling request. Subject {name} is a {cue}. Requested scan date {date}. "
                f"Availability window from {ws} to {we}. Scan takes {scan_s} minutes and prep "
                f"takes {prep_s} minutes. Book on the {scanner}.")
    elif style == 1:
        body = (f"| Field | Value |\n|---|---|\n| Subject | {name} |\n| Status | {cue} |\n"
                f"| Date | {date} |\n| Window | {ws} - {we} |\n| Scan min | {scan_s} |\n"
                f"| Prep min | {prep_s} |\n| Scanner | {scanner} |")
    else:
        body = (f"Packet item 1: referral note, {cue}, for {name}.\nPacket item 2: slot request "
                f"date {date}, window {ws} to {we}.\nPacket item 3: scan {scan_s} min, prep "
                f"{prep_s} min, scanner {scanner}.")
    if name_first:
        text = f"{name}: " + body
    else:
        text = body.replace(name, f"the subject {name}", 1) if style != 1 else body
    facts = {
        "subject_name": name,
        "subject_type": stype,
        "requested_date": date,
        "window_start": ws,
        "window_end": we,
        "scan_minutes": scan,
        "prep_minutes": prep,
        "scanner": scanner,
    }
    return {"id": f"d-s{seed}-t{TASK_ID}-{n:02d}", "sample_no": FAMILY_SAMPLE_NOS[0],
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for sn in FAMILY_SAMPLE_NOS:
        for n in range(args.per_task):
            row = build(args.seed, n)
            row["sample_no"] = sn
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
