import argparse
import hashlib
import json
import sys

PROGRAMS = ["Welding Technology", "Automotive Service", "Culinary Arts", "Medical Assisting", "Electrical Trades", "Information Technology"]
NAMES = ["Mara Lindqvist", "Tomas Okafor", "Priya Raman", "Jules Averill", "Ines Castellano", "Dmitri Holt", "Aiko Mensah", "Robin Vasquez"]
STATUS_CUES = {
    "active": ["currently enrolled", "active"],
    "withdrawn": ["withdrew", "withdrawn"],
    "completed": ["completed", "graduated"],
}
STATUSES = ["active", "withdrawn", "completed"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_facts(seed, n):
    k = h(seed, n)
    name = NAMES[k % len(NAMES)]
    sid_num = 10000 + (h(seed, n, "id") % 89999)
    prefix = ["STU", "DST", "S"][h(seed, n, "pfx") % 3]
    program = PROGRAMS[h(seed, n, "prog") % len(PROGRAMS)]
    status = STATUSES[h(seed, n, "st") % 3]
    birth_year = 2005 + (h(seed, n, "by") % 12)
    month = 1 + (h(seed, n, "m") % 12)
    day = 1 + (h(seed, n, "d") % 28)
    term_start = f"2025-{month:02d}-{day:02d}"
    days_possible = 60 + (h(seed, n, "dp") % 121)
    days_absent = h(seed, n, "da") % (days_possible // 3 + 1)
    return {
        "student": {"name": name, "student_id": f"{prefix}-{sid_num}", "birth_year": birth_year},
        "enrollment": {"program": program, "status": status, "term_start": term_start},
        "attendance": {"days_possible": days_possible, "days_absent": days_absent},
    }


def render(facts, seed, n):
    s = facts["student"]
    e = facts["enrollment"]
    a = facts["attendance"]
    cue = STATUS_CUES[e["status"]][(h(seed, n, "cue") % 2)]
    layout = h(seed, n, "layout") % 3
    poss = a["days_possible"]
    if h(seed, n, "comma") % 2 == 0 and poss >= 1000:
        poss_s = f"{poss:,}"
    else:
        poss_s = str(poss)
    if layout == 0:
        return (
            f"Student record register.\n"
            f"Student ID: {s['student_id']} | Name: {s['name']} | Birth year: {s['birth_year']}\n"
            f"Program: {e['program']} | Status: {cue} | Term start: {e['term_start']}\n"
            f"Attendance: days possible {poss_s}, days absent {a['days_absent']}.\n"
            f"Compliance note: verify entries against district policy before filing."
        )
    if layout == 1:
        return (
            f"Hello registrar. For {s['name']} (district ID {s['student_id']}, born {s['birth_year']}), "
            f"the {e['program']} program shows the student as {cue}, with a term starting {e['term_start']}. "
            f"Out of {poss_s} instructional days possible, the student was absent {a['days_absent']} days. "
            f"Please correct the record as required."
        )
    return (
        f"Packet item 1: enrollment form, {e['program']}, {cue}, start {e['term_start']}.\n"
        f"Packet item 2: student {s['name']}, ID {s['student_id']}, birth year {s['birth_year']}.\n"
        f"Packet item 3: attendance ledger, possible days {poss_s}, absent days {a['days_absent']}."
    )


def build(seed, per_task):
    rows = []
    for n in range(per_task):
        facts = make_facts(seed, n)
        text = render(facts, seed, n)
        rows.append({
            "id": f"d-s{seed}-t688-{n:02d}",
            "sample_no": 688,
            "input": text,
            "facts": facts,
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
