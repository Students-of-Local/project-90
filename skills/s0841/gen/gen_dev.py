#!/usr/bin/env python3
"""Development case generator for family s0841 (medical records compilation)."""
import argparse
import hashlib
import json
import sys

FAMILY = "s0841"
SAMPLE_NO = 841
TASK_ID = "22878"

FIRST = ["Lena", "Omar", "Priya", "Mateo", "Hannah", "Kofi", "Ingrid", "Samuel", "Yuki", "Diego"]
LAST = ["Ortega", "Haddad", "Lindqvist", "Okafor", "Brennan", "Tanaka", "Moreau", "Castillo", "Novak", "Reyes"]
DIAG = [
    ("Type 2 diabetes mellitus", "chronic"),
    ("Acute bronchitis", "resolved"),
    ("Essential hypertension", "chronic"),
    ("Community-acquired pneumonia", "active"),
    ("Migraine without aura", "active"),
    ("Iron deficiency anemia", "resolved"),
    ("Asthma, mild persistent", "chronic"),
    ("Urinary tract infection", "resolved"),
]
TREAT = [
    ("Metformin 500 mg", 60),
    ("Amoxicillin 875 mg", 14),
    ("Lisinopril 10 mg", 30),
    ("Sumatriptan 50 mg", 9),
    ("Ferrous sulfate 325 mg", 90),
    ("Albuterol inhaler", 2),
    ("Nitrofurantoin 100 mg", 10),
]
VISIT_CUES = {
    "office_visit": ["office visit", "clinic visit"],
    "telehealth": ["telehealth", "video visit"],
    "inpatient": ["inpatient", "admitted"],
    "emergency": ["emergency", "ED visit"],
}
STATUS_CUES = {
    "active": ["active", "ongoing"],
    "resolved": ["resolved"],
    "chronic": ["chronic", "long-standing"],
}
VISIT_VALUES = list(VISIT_CUES.keys())


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_qty(q, style):
    return f"{q:,}" if style and q >= 1000 else str(q)


def build_case(seed, n):
    name = f"{pick(FIRST, seed, n, 'f')} {pick(LAST, seed, n, 'l')}"
    rec = f"MR-{20000 + h(seed, n, 'rec') % 9000}"
    month = 1 + h(seed, n, 'm') % 12
    day = 1 + h(seed, n, 'd') % 28
    date = f"2026-{month:02d}-{day:02d}"
    visit = VISIT_VALUES[h(seed, n, 'v') % len(VISIT_VALUES)]
    vcue = pick(VISIT_CUES[visit], seed, n, 'vc')

    ndiag = 1 + h(seed, n, 'nd') % 2
    diags = []
    for k in range(ndiag):
        desc, st = DIAG[(h(seed, n, f'dg{k}')) % len(DIAG)]
        scue = pick(STATUS_CUES[st], seed, n, f'sc{k}')
        diags.append({"description": desc, "status": st, "cue": scue})

    ntr = 1 + h(seed, n, 'nt') % 2
    treats = []
    for k in range(ntr):
        tname, base = TREAT[h(seed, n, f'tr{k}') % len(TREAT)]
        qty = base + (h(seed, n, f'q{k}') % 400) * (1 if h(seed, n, f'big{k}') % 3 == 0 else 0)
        treats.append({"treatment": tname, "quantity": qty})

    facts = {
        "patient": {"record_number": rec, "full_name": name},
        "encounter": {"visit_date": date, "visit_type": visit},
        "diagnoses": [{"description": d["description"], "status": d["status"]} for d in diags],
        "treatments": [{"treatment": t["treatment"], "quantity": t["quantity"]} for t in treats],
    }

    style = h(seed, n, 'style') % 3
    comma = h(seed, n, 'comma') % 2 == 0
    if style == 0:
        lines = [f"Chart excerpt, record {rec}. Patient {name}.",
                 f"Encounter {date}, {vcue}."]
        for d in diags:
            lines.append(f"Diagnosis: {d['description']} ({d['cue']}).")
        for t in treats:
            lines.append(f"Treatment: {t['treatment']}, {fmt_qty(t['quantity'], comma)} doses dispensed.")
        text = "\n".join(lines)
    elif style == 1:
        parts = [f"Register row: MRN {rec} | {name} | date {date} | {vcue} visit."]
        for d in diags:
            parts.append(f"Problem list entry: {d['description']}, {d['cue']}.")
        for t in treats:
            parts.append(f"Order {t['treatment']} qty {fmt_qty(t['quantity'], comma)}.")
        text = " ".join(parts)
    else:
        text = (f"Packet: (1) Face sheet, MR number {rec}, patient {name}. "
                f"(2) Encounter note dated {date}, {vcue} documented. "
                + " ".join(f"(diag) {d['description']} is {d['cue']}." for d in diags) + " "
                + " ".join(f"(rx) {t['treatment']} x{fmt_qty(t['quantity'], comma)}." for t in treats))

    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    n = 0
    out = []
    while len(out) < args.per_task:
        case = build_case(args.seed, n)
        key = " ".join(case["input"].lower().split())
        if key not in seen:
            seen.add(key)
            out.append({
                "id": f"d-s{args.seed}-t{SAMPLE_NO}-{len(out):02d}",
                "sample_no": SAMPLE_NO,
                "input": case["input"],
                "facts": case["facts"],
            })
        n += 1
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
