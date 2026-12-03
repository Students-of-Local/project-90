#!/usr/bin/env python3
"""Development case generator for family s0699 (preschool special education records)."""
import argparse
import hashlib
import json
import sys

FAMILY = "s0699"
N_SAMPLES = 699

FIRST = ["Mira", "Eli", "Jonah", "Priya", "Tomas", "Lena", "Omar", "Nadia", "Felix", "Ada"]
LAST = ["Ostrowe", "Brandt", "Quincy", "Marsh", "Delgado", "Yamada", "Hollis", "Reyes", "Kowalski", "Ingram"]
IEP_CUES = {
    "current": ["IEP current", "review on schedule"],
    "overdue": ["IEP overdue", "review past due"],
    "missing": ["no IEP on file", "IEP missing"],
}
CONSENT_CUES = {
    "on_file": ["consent on file", "consent signed"],
    "missing": ["consent missing", "no consent"],
    "expired": ["consent expired", "consent lapsed"],
}
SERVICE_CUES = {
    "complete": ["service log complete", "all sessions logged"],
    "incomplete": ["service log incomplete", "sessions missing"],
}


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seed, n, k, options):
    return options[h(seed, n, k) % len(options)]


def build(seed, n, task_index):
    first = pick(seed, n, 1, FIRST)
    last = pick(seed, n, 2, LAST)
    name = f"{first} {last}"
    sid = f"PS-{40000 + h(seed, n, 3) % 9000}"
    age = 3 + h(seed, n, 4) % 3

    interval = 365
    iep_status = pick(seed, n, 5, ["current", "overdue", "missing"])
    if iep_status == "missing":
        days_since = 0
    elif iep_status == "current":
        days_since = 30 + h(seed, n, 6) % 330
    else:
        days_since = 366 + h(seed, n, 6) % 200

    consent_status = pick(seed, n, 7, ["on_file", "missing", "expired"])

    required = 20 + h(seed, n, 8) % 30
    if h(seed, n, 9) % 2 == 0:
        logged = required
        svc = "complete"
    else:
        logged = max(0, required - (1 + h(seed, n, 10) % 5))
        svc = "incomplete"

    fields_required = 15
    missing_fields = h(seed, n, 11) % 4
    fields_present = fields_required - missing_fields

    # layout variants
    name_first = h(seed, n, 12) % 2 == 0
    comma_nums = h(seed, n, 13) % 2 == 0
    use_abbrev = h(seed, n, 14) % 2 == 0
    iep_cue = pick(seed, n, 15, IEP_CUES[iep_status])
    con_cue = pick(seed, n, 16, CONSENT_CUES[consent_status])
    svc_cue = pick(seed, n, 17, SERVICE_CUES[svc])

    def num(x):
        return f"{x:,}" if comma_nums and x >= 1000 else str(x)

    name_line = f"{name}" if name_first else f"Student record for {name}"
    lines = []
    if name_first:
        lines.append(f"{name} - preschool special education file, student ID {sid}, age {age} years at record date.")
    else:
        lines.append(f"Preschool special education student record extract. {name_line}, student ID {sid}, age {age} years.")
    abbr = "IEP" if use_abbrev else "individualized education program"
    lines.append(f"{abbr} status: {iep_cue}. Days since last IEP review: {days_since}. Required review interval: {interval} days.")
    lines.append(f"Parental consent: {con_cue}.")
    lines.append(f"Service sessions: {svc_cue}; sessions logged {num(logged)} of {num(required)} required by the IEP.")
    lines.append(f"Record fields: {fields_present} of {fields_required} required fields are filled in.")
    text = "\n".join(lines)

    facts = {
        "student": {"student_name": name, "student_id": sid, "age_years": age},
        "iep": {"iep_status": iep_status, "days_since_iep_review": days_since, "review_interval_days": interval},
        "consent": {"consent_status": consent_status},
        "services": {"service_log_status": svc, "sessions_logged": logged, "sessions_required": required},
        "record_fields": {"fields_present": fields_present, "fields_required": fields_required},
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for n in range(1, N_SAMPLES + 1):
        pass
    # Only one task: sample 699.
    for i in range(args.per_task):
        text, facts = build(args.seed, i, 0)
        row = {
            "id": f"d-s{args.seed}-t699-{i:02d}",
            "sample_no": 699,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
