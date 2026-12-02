import argparse
import hashlib
import json
import sys

COURSES = [
    "ENG 214: Rhetoric and Composition",
    "MATH 118: College Algebra",
    "BIOL 101: General Biology",
    "HIST 220: Modern World History",
    "CSCI 150: Introduction to Programming",
    "PSYC 101: General Psychology",
    "ACCT 210: Principles of Accounting",
    "NURS 110: Foundations of Nursing",
    "ART 105: Two-Dimensional Design",
    "COMM 120: Public Speaking",
]

CUTOFF_SETS = [
    (93, 87, 78, 65),
    (90, 80, 70, 60),
    (95, 85, 75, 65),
    (92, 82, 72, 62),
    (94, 86, 76, 64),
    (91, 81, 71, 61),
]

FIRST = [
    "Avery", "Jordan", "Riley", "Morgan", "Casey", "Taylor", "Jamie", "Drew",
    "Cameron", "Parker", "Quinn", "Reese", "Skyler", "Devon", "Harper", "Rowan",
    "Sasha", "Emerson", "Kai", "Noel",
]

LAST = [
    "Ndiaye", "Okafor", "Silva", "Kowalski", "Haddad", "Nakamura", "Dubois",
    "Mensah", "Petrov", "Rahman", "Costa", "Yilmaz", "Santos", "Ibrahim",
    "Novak", "Fischer", "Moreau", "Adeyemi", "Kaur", "Rossi",
]

STATUSES = ["complete", "missing_grade", "missing_attendance"]

CUES = {
    "complete": ["all records on file", "record complete"],
    "missing_grade": ["grade not entered", "no final grade"],
    "missing_attendance": ["attendance not recorded", "no attendance"],
}

def digest(seed, n, tag):
    return hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()

def make_students(seed, n):
    count = 3 + int(digest(seed, n, "count")[:4], 16) % 3
    students = []
    used = set()
    for i in range(count):
        sd = digest(seed, n, f"student-{i}")
        first = FIRST[int(sd[0:8], 16) % len(FIRST)]
        last = LAST[int(sd[8:16], 16) % len(LAST)]
        name = f"{first} {last}"
        if name in used:
            name = f"{first} {chr(65 + int(sd[16:20], 16) % 26)}. {last}"
        used.add(name)
        held = 24 + int(sd[20:24], 16) % 9
        attended = int(sd[24:28], 16) % (held + 1)
        pct = 55 + int(sd[28:32], 16) % 45
        status = STATUSES[(i + n) % 3]
        cue = CUES[status][int(sd[32:36], 16) % len(CUES[status])]
        students.append({
            "name": name,
            "sessions_held": held,
            "sessions_attended": attended,
            "course_percent": pct,
            "record_status": status,
            "cue": cue,
        })
    return students

def render(idx, course, cut, students):
    A, B, C, D = cut
    if idx == 0:
        lines = [
            "NORTHFIELD COMMUNITY COLLEGE",
            "OFFICE OF THE REGISTRAR",
            "ROSTER AND GRADEBOOK EXTRACT",
            f"Course: {course}",
            f"Grading policy: A {A}%, B {B}%, C {C}%, D {D}%",
            "Student | Sessions held | Attended | Course % | Record note",
        ]
        for s in students:
            lines.append(f"{s['name']} | {s['sessions_held']} | {s['sessions_attended']} | {s['course_percent']}% | {s['cue']}")
        return "\n".join(lines)
    if idx == 1:
        lines = [
            f"course_header | {course}",
            f"cutoffs | A {A}% | B {B}% | C {C}% | D {D}%",
            "name | sessions_held | sessions_attended | course_percent | record_note",
        ]
        for s in students:
            lines.append(f"{s['name']} | {s['sessions_held']} | {s['sessions_attended']} | {s['course_percent']}% | {s['cue']}")
        return "\n".join(lines)
    if idx == 2:
        lines = [
            "MEMORANDUM",
            "To: Division Dean",
            f"Re: {course}",
            f"Minimum percent by letter: A {A}%; B {B}%; C {C}%; D {D}%.",
            "Attendance and grade ledger follows.",
        ]
        for s in students:
            lines.append(f"Student: {s['name']}; held: {s['sessions_held']}; attended: {s['sessions_attended']}; score: {s['course_percent']}%; note: {s['cue']}.")
        return "\n".join(lines)
    if idx == 3:
        lines = [
            f"COURSE FILE {course}",
            f"Cutoffs (minimum %): A {A}%, B {B}%, C {C}%, D {D}%",
            "Student | Course % | Record note | Attended | Held",
        ]
        for s in students:
            lines.append(f"{s['name']} | {s['course_percent']}% | {s['cue']} | {s['sessions_attended']} | {s['sessions_held']}")
        return "\n".join(lines)
    if idx == 4:
        lines = [
            "SYLLABUS APPENDIX",
            f"Course title as printed: {course}",
            f"Policy: A at or above {A}%; B at or above {B}%; C at or above {C}%; D at or above {D}%.",
            "Enrollment record (one line per student):",
        ]
        for s in students:
            lines.append(f"- {s['name']}: sessions held {s['sessions_held']}; sessions attended {s['sessions_attended']}; weighted course percentage {s['course_percent']}%; record status note: {s['cue']}.")
        return "\n".join(lines)
    if idx == 5:
        lines = [
            "DIVISION OFFICE WORKSHEET",
            f"Header course: {course}",
            f"Grade scale: A {A} percent, B {B} percent, C {C} percent, D {D} percent.",
            "Rows: name / held / attended / percent / note",
        ]
        for s in students:
            lines.append(f"{s['name']} / {s['sessions_held']} / {s['sessions_attended']} / {s['course_percent']} percent / {s['cue']}")
        return "\n".join(lines)
    if idx == 6:
        lines = [
            "GRADE ROLL (printout)",
            f"{course}",
            f"Cutoffs: A {A}% | B {B}% | C {C}% | D {D}%",
            f"{'Student':<18}{'Held':>5}{'Att':>5}{'Pct':>6}  Note",
        ]
        for s in students:
            lines.append(f"{s['name']:<18}{s['sessions_held']:>5}{s['sessions_attended']:>5}{s['course_percent']:>5}%  {s['cue']}")
        return "\n".join(lines)
    if idx == 7:
        lines = [
            "REGISTRAR BATCH",
            f"Course: {course}",
            f"Cutoffs: A={A}%; B={B}%; C={C}%; D={D}%",
        ]
        for s in students:
            lines.append(f"{s['name']}; held={s['sessions_held']}; attended={s['sessions_attended']}; course_percent={s['course_percent']}%; record={s['cue']}")
        return "\n".join(lines)
    if idx == 8:
        lines = [
            "INSTRUCTIONAL RECORD PACKET",
            f"Roster header reads: {course}",
            f"Grading policy minimums: A {A}%, B {B}%, C {C}%, D {D}%.",
            "Student entries:",
        ]
        for s in students:
            lines.append(f"* {s['name']} — held {s['sessions_held']}, attended {s['sessions_attended']}, course percent {s['course_percent']}%, {s['cue']}.")
        return "\n".join(lines)
    lines = [
        "COURSE FILE / ATTENDANCE SUMMARY",
        f"Course code and title: {course}",
        f"Required minimum percentages: A {A}%; B {B}%; C {C}%; D {D}%",
        "Name | Note | Held | Attended | Percent",
    ]
    for s in students:
        lines.append(f"{s['name']} | {s['cue']} | {s['sessions_held']} | {s['sessions_attended']} | {s['course_percent']}%")
    return "\n".join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        d = digest(args.seed, n, "row")
        course = COURSES[int(d[0:8], 16) % len(COURSES)]
        cut = CUTOFF_SETS[int(d[8:16], 16) % len(CUTOFF_SETS)]
        students = make_students(args.seed, n)
        input_text = render(n % 10, course, cut, students)
        facts = {
            "course": course,
            "grade_cutoffs": {"A": cut[0], "B": cut[1], "C": cut[2], "D": cut[3]},
            "students": [
                {
                    "name": s["name"],
                    "sessions_held": s["sessions_held"],
                    "sessions_attended": s["sessions_attended"],
                    "course_percent": s["course_percent"],
                    "record_status": s["record_status"],
                }
                for s in students
            ],
        }
        row = {
            "id": "v-t668-" + f"{n:02d}" + "-" + digest(args.seed, n, "id")[:6],
            "sample_no": 668,
            "input": input_text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")

if __name__ == "__main__":
    main()
