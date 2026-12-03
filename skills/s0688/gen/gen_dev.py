import argparse
import hashlib
import json

FAMILY = "s0688"
SAMPLE_NO = 688
TASK_TAG = "t688"

FIRST = ["Mara", "Jonas", "Priya", "Tomasz", "Aylin", "Dmitri", "Keisha", "Lucas", "Hana", "Owen"]
LAST = ["Lindqvist", "Okafor", "Brennan", "Castellano", "Nakamura", "Haddad", "Ferreira", "Dunmore", "Villanueva", "Ostrowski"]
PROGRAMS = ["Welding Technology", "Automotive Service", "Culinary Arts", "Health Occupations", "Electrical Trades", "Information Technology", "Machining Fundamentals", "Early Childhood Education"]
STATUS_CUES = {
    "active": ["currently enrolled", "active"],
    "withdrawn": ["withdrew", "withdrawn"],
    "completed": ["completed", "graduated"],
}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_int(v, comma):
    return f"{v:,}" if comma else str(v)


def build(seed, n):
    first = pick(FIRST, seed, n, "f")
    last = pick(LAST, seed, n, "l")
    name = f"{first} {last}"
    prefix = pick(["STU", "DST", "S"], seed, n, "p")
    sid_num = 10000 + h(seed, n, "id") % 89999
    student_id = f"{prefix}-{sid_num}"
    birth_year = 2005 + h(seed, n, "by") % 12
    program = pick(PROGRAMS, seed, n, "prog")
    status = pick(["active", "withdrawn", "completed"], seed, n, "st")
    month = 1 + h(seed, n, "mo") % 12
    day = 1 + h(seed, n, "dy") % 28
    term_start = f"2025-{month:02d}-{day:02d}"
    days_possible = pick([90, 120, 150, 180], seed, n, "dp")
    days_absent = h(seed, n, "da") % (days_possible // 4)
    comma = h(seed, n, "comma") % 2 == 0
    name_first = h(seed, n, "nf") % 2 == 0
    abbrev = h(seed, n, "ab") % 2 == 0
    status_cue = pick(STATUS_CUES[status], seed, n, "cue")

    student_line = f"{name} (ID {student_id}) was born in {birth_year}."
    if name_first:
        head = f"Student record: {name}, ID {student_id}, born {birth_year}."
    else:
        head = f"Student record packet for ID {student_id}: born {birth_year}, name {name}."
    enroll = (f"Program: {program}. Status: {status_cue}. Term start {term_start}.")
    pos = fmt_int(days_possible, comma)
    att = (f"Attendance {'(YTD) ' if abbrev else ''}: {pos} instructional days possible, "
           f"{days_absent} days absent.")
    note = pick([
        "Compliance note: verify the record before filing.",
        "Registrar note: confirm fields match the district system.",
        "Audit flag: none outstanding.",
    ], seed, n, "note")
    text = "\n".join([head, student_line if not name_first else "", enroll, att, note])
    text = "\n".join(x for x in text.split("\n") if x)

    facts = {
        "student": {"name": name, "student_id": student_id, "birth_year": birth_year},
        "enrollment": {"program": program, "status": status, "term_start": term_start},
        "attendance": {"days_possible": days_possible, "days_absent": days_absent},
    }
    return text, facts


def rows(seed, per_task):
    out = []
    seen = set()
    i = 0
    while len(out) < per_task:
        text, facts = build(seed, i)
        key = " ".join(text.lower().split())
        i += 1
        if key in seen:
            continue
        seen.add(key)
        n = len(out)
        out.append({
            "id": f"d-s{seed}-{TASK_TAG}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for r in rows(a.seed, a.per_task):
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
