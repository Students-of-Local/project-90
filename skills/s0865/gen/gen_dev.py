#!/usr/bin/env python3
# Development case generator for family s0865.
import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0865"
SAMPLE_NO = 865
TASK_ID = "4329"

FACILITIES = [
    "Harbor Research Vivarium",
    "Pinecrest Animal Research Unit",
    "Northgate Laboratory Animal Center",
    "Riverbend Veterinary Research Facility",
    "Cedar Hollow Animal Unit",
    "Summit Ridge Vivarium",
    "Lakeside Comparative Medicine Unit",
    "Westfield Small Animal Facility",
    "Oakmont Research Animal Holding",
    "Bayview Laboratory Animal Facility",
]

RECORD_TYPES = {
    "care_report": ["care report", "daily report"],
    "research_update": ["research record", "study record"],
    "clerical_total": ["clerical", "total"],
}

DATES = [
    "2026-01-09", "2026-02-17", "2026-03-03", "2026-03-14", "2026-04-22",
    "2026-05-05", "2026-06-30", "2026-07-11", "2026-08-27", "2026-09-08",
]


def pick(seed, n, tag, options):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return options[int(h, 16) % len(options)]


def num(seed, n, tag, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return lo + int(h, 16) % (hi - lo + 1)


def fmt_num(value, n, use_commas):
    if use_commas and value >= 1000:
        return f"{value:,}"
    return str(value)


def build_case(seed, n):
    facility = pick(seed, n, "fac", FACILITIES)
    rtype = pick(seed, n, "rtype", list(RECORD_TYPES.keys()))
    cue = pick(seed, n, "cue", RECORD_TYPES[rtype])
    animal_count = num(seed, n, "animals", 8, 1400)
    entries_recorded = num(seed, n, "rec", 20, 4000)
    entries_missing = num(seed, n, "miss", 0, 60)
    sign_off = pick(seed, n, "date", DATES)
    use_commas = (n + seed) % 2 == 0
    abbrev = (n + seed) % 3 == 0
    facility_first = (n + seed) % 2 == 1

    fac_str = facility
    animals_str = fmt_num(animal_count, n, use_commas)
    rec_str = fmt_num(entries_recorded, n, use_commas)
    miss_str = fmt_num(entries_missing, n, use_commas)

    if rtype == "care_report":
        opener = f"Write a {cue} from the animal care log."
    elif rtype == "research_update":
        opener = f"Update the {cue} from the facility log."
    else:
        opener = f"Perform the {cue} calculation on the facility log."

    header_lines = []
    if facility_first:
        header_lines.append(f"Facility: {fac_str}")
    else:
        header_lines.append(f"Log for {fac_str}")
    header_lines.append(f"Request: {opener}")

    body = []
    body.append(f"Animals housed: {animals_str}")
    if abbrev:
        body.append(f"Care entries recorded (cnt): {rec_str}")
        body.append(f"Expected care entries not recorded (missing): {miss_str}")
    else:
        body.append(f"Care entries recorded: {rec_str}")
        body.append(f"Expected care entries not recorded: {miss_str}")
    body.append(f"Log signed off on {sign_off}.")

    if not facility_first:
        body.insert(0, f"Facility name as in header: {fac_str}")

    text = "\n".join(header_lines + body)

    facts = {
        "facility": facility,
        "record_type": rtype,
        "animal_count": animal_count,
        "entries_recorded": entries_recorded,
        "entries_missing": entries_missing,
        "sign_off_date": sign_off,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()

    seen = set()
    for n in range(args.per_task):
        text, facts = build_case(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
