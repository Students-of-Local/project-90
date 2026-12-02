#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

COURSES = ["COMM 210", "COMM 115", "SPCH 101", "COMM 330", "MEDA 240"]
NAMES_PREFIX = ["S", "ST", "R"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_row(seed, n, sample_no):
    k = h(seed, n, "k")
    course = pick(COURSES, seed, n, "course")
    n_students = 2 + (k % 3)
    held = 16 + (h(seed, n, "held") % 9)
    records = []
    lines = []
    for i in range(n_students):
        sid = f"{pick(NAMES_PREFIX, seed, n, f'p{i}')}-{1000 + (h(seed, n, f's{i}') % 8999)}"
        attended = (h(seed, n, f'a{i}') % (held + 1))
        score = round(40 + (h(seed, n, f'sc{i}') % 6000) / 100.0, 1)
        records.append({
            "student_id": sid,
            "sessions_held": held,
            "sessions_attended": attended,
            "score_percent": score,
        })
    style = h(seed, n, "style") % 3
    if style == 0:
        lines.append(f"Course: {course}")
        lines.append("Student ID | Sessions held | Sessions attended | Final score")
        for r in records:
            lines.append(f"{r['student_id']} | {r['sessions_held']} | {r['sessions_attended']} | {r['score_percent']}%")
    elif style == 1:
        lines.append(f"Roster extract for {course}.")
        for r in records:
            lines.append(f"- {r['student_id']}: attended {r['sessions_attended']} of {r['sessions_held']} sessions; weighted score {r['score_percent']} percent.")
    else:
        lines.append(f"{course} gradebook export")
        for r in records:
            lines.append(f"{r['student_id']}\t{r['sessions_held']}\t{r['sessions_attended']}\t{r['score_percent']}%")
    text = "\n".join(lines)
    facts = {"course_code": course, "records": records}
    return {
        "id": f"d-s{seed}-t668-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_nos = [668]
    for sn in sample_nos:
        for n in range(args.per_task):
            row = make_row(args.seed, n, sn)
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
