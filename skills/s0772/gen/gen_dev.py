#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s0772"
TASK_ID = "1946"
SAMPLE_NO = 772

FIRST = ["Marisol", "Tobias", "Helena", "Dmitri", "Priya", "Gordon", "NAOMI", "Iker", "Beatrix", "Yusuf"]
LAST = ["Vandergrift", "Quillon-Reyes", "Okonkwo", "Lindqvist", "Ashby", "Thornbury", "Moreau", "Castellanos", "Brandt", "Hollis"]
DRUGS = [
    ("Lisinopril", ["10 mg", "20 mg", "40 mg"]),
    ("Metformin", ["500 mg", "850 mg", "1000 mg"]),
    ("Atorvastatin", ["10 mg", "20 mg", "40 mg"]),
    ("Amoxicillin", ["250 mg", "500 mg"]),
    ("Sertraline", ["25 mg", "50 mg", "100 mg"]),
    ("Albuterol", ["90 mcg", "108 mcg"]),
    ("Cetirizine", ["5 mg", "10 mg"]),
    ("Omeprazole", ["20 mg", "40 mg"]),
    ("Levothyroxine", ["50 mcg", "75 mcg", "100 mcg"]),
    ("Amlodipine", ["2.5 mg", "5 mg", "10 mg"]),
]
EVENT_CUES = {
    "new_prescription": ["new Rx", "new prescription"],
    "refill": ["refill", "refill request"],
    "dose_change": ["dose change", "new strength"],
    "discontinued": ["discontinued", "stopped by prescriber"],
}
EVENTS = list(EVENT_CUES.keys())


def h(seed, n, tag):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def build(seed, n):
    name = f"{pick(FIRST, seed, n, 'f')} {pick(LAST, seed, n, 'l')}"
    status = ["no_profile", "profile_on_file"][h(seed, n, "st") % 2]
    # ensure variety of statuses across rows
    if n % 3 == 0:
        status = "no_profile"
    elif n % 3 == 1:
        status = "profile_on_file"
    current = []
    if status == "profile_on_file":
        k = 1 + h(seed, n, "nc") % 3
        used = set()
        i = 0
        while len(current) < k and i < 20:
            d, strengths = DRUGS[h(seed, n, f"cd{i}") % len(DRUGS)]
            if d not in used:
                used.add(d)
                current.append({"drug": d, "strength": strengths[h(seed, n, f"cs{i}") % len(strengths)]})
            i += 1
    txs = []
    m = 2 + h(seed, n, "nt") % 3
    for j in range(m):
        if current and j < len(current) and h(seed, n, f"use{j}") % 2 == 0:
            c = current[j]
            drug, strength = c["drug"], c["strength"]
        else:
            d, strengths = DRUGS[h(seed, n, f"td{j}") % len(DRUGS)]
            drug, strength = d, strengths[h(seed, n, f"ts{j}") % len(strengths)]
        ev = EVENTS[(h(seed, n, f"ev{j}") + n + j) % len(EVENTS)]
        txs.append({"drug": drug, "strength": strength, "event": ev})
    return name, status, current, txs


def render(name, status, current, txs, seed, n):
    cue = pick(
        ["existing patient", "profile located"] if status == "profile_on_file" else ["new patient", "no profile found"],
        seed, n, "sc")
    lines = []
    if n % 2 == 0:
        lines.append(f"Patient: {name}. Lookup: {cue}.")
    else:
        lines.append(f"Worksheet for the pharmacy desk. Lookup result {cue} for {name}.")
    if current:
        lines.append("Current profile medications:")
        for c in current:
            lines.append(f"  - {c['drug']} {c['strength']}")
    else:
        lines.append("Current profile medications: none on file.")
    lines.append("Today's incoming events:")
    for t in txs:
        cues = EVENT_CUES[t["event"]]
        c = cues[(h(seed, n, t["drug"]) + len(t["drug"])) % len(cues)]
        lines.append(f"  {t['drug']} {t['strength']} - {c}")
    return "\n".join(lines)


def row(seed, n):
    name, status, current, txs = build(seed, n)
    text = render(name, status, current, txs, seed, n)
    facts = {
        "patient_name": name,
        "profile_status": status,
        "current_meds": current,
        "transactions": txs,
    }
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(row(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
