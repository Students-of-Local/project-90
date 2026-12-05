import argparse
import hashlib
import json
import sys

TASK_SN = 644
TASK_ID = "6010"

COURSES = ["GEO 210", "GEO 305", "GEO 118", "GEO 402"]
TERMS = ["Fall 2025", "Spring 2026", "Summer 2025"]
NAMES = [
    "Mara Ostrovsky", "Devon Area Quist", "Ines Halvorsen", "Tobin Ashwell",
    "Priya Nandakumar", "Callum Brissette", "Yara Venkataraman", "Oskar Lindqvist",
    "Sefa Okonkwo", "Lena Marchetti", "Ravi Settipalli", "Greta Holloway",
]
RECORDS = ["attendance_log", "grade_sheet", "enrollment_form", "advising_note"]
CUES = {
    "attendance_log": ["attendance log", "attendance"],
    "grade_sheet": ["grade sheet", "grades"],
    "enrollment_form": ["enrollment form", "enrollment"],
    "advising_note": ["advising note", "advising"],
}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def build(seed, n):
    course = pick(COURSES, seed, n, "course")
    term = pick(TERMS, seed, n, "term")
    k = 2 + h(seed, n, "k") % 3
    start = h(seed, n, "start") % len(NAMES)
    names = [NAMES[(start + i) % len(NAMES)] for i in range(k)]
    held = 20 + h(seed, n, "held") % 10
    students = []
    for i, name in enumerate(names):
        att = held - (h(seed, n, f"miss{i}") % (held // 2))
        weight = pick([100, 150, 200, 250], seed, n, f"w{i}")
        pts = round(weight * (50 + h(seed, n, f"pts{i}") % 51) / 100, 1)
        recs = [r for j, r in enumerate(RECORDS) if h(seed, n, f"rec{i}{j}") % 3 != 0]
        students.append({
            "name": name,
            "sessions_held": held,
            "sessions_attended": att,
            "grade_points": pts,
            "grade_weight": weight,
            "records_on_file": recs,
        })
    required = list(RECORDS)
    facts = {
        "course_code": course,
        "term": term,
        "students": students,
        "required_records": required,
    }
    lines = [f"Course {course}, {term}.", "Required records checklist: " + ", ".join(CUES[r][0] for r in required) + "."]
    for s in students:
        lines.append(
            f"{s['name']}: attended {s['sessions_attended']} of {s['sessions_held']} sessions held; "
            f"grade book {s['grade_points']} of {s['grade_weight']} points; "
            f"on file: " + ", ".join(CUES[r][0] for r in s["records_on_file"]) + "."
        )
    text = "\n".join(lines)
    return {"text": text}, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        inp, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SN}-{n:02d}",
            "sample_no": TASK_SN,
            "input": inp,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
