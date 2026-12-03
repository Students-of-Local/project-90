import argparse
import hashlib
import json
import sys

COURSES = [
    "Public Speaking Practicum",
    "Intercultural Communication",
    "Media Writing Seminar",
    "Interpersonal Communication",
    "Rhetoric and Argument",
]

NAMES = [
    "Ilse Varona", "Tobin Ashgrove", "Mara Quellin", "Dario Fenwick",
    "Priya Lindqvist", "Jonas Okereke", "Helena Brandt", "Yusuf Tamberlain",
    "Sofia Marchetti", "Ravi Castellane", "Noor Vandermeer", "Felix Idowu",
]

STATUS_CUES = {
    "complete": ["complete", "all entries"],
    "missing_grades": ["grade blank", "no grade", "pending grade"],
    "missing_attendance": ["no attendance", "attendance absent"],
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_int(v, comma):
    return f"{v:,}" if comma else str(v)


def make_student(seed, n, i):
    name = NAMES[(h(seed, n, f"name{i}") % len(NAMES))]
    held = 16 + (h(seed, n, f"held{i}") % 9)
    attended = (h(seed, n, f"att{i}") % (held + 1))
    grade_max = 100 * (1 + h(seed, n, f"gm{i}") % 3)
    grade_points = round(grade_max * ((h(seed, n, f"gp{i}") % 1000) / 1000.0), 1)
    status_choice = h(seed, n, f"st{i}") % 6
    if status_choice == 0:
        status = "missing_grades"
    elif status_choice == 1:
        status = "missing_attendance"
    else:
        status = "complete"
    return {
        "name": name,
        "sessions_held": held,
        "sessions_attended": attended,
        "grade_points": grade_points,
        "grade_max": grade_max,
        "record_status": status,
    }


def render(course, students, seed, n):
    layout = h(seed, n, "layout") % 3
    comma = (h(seed, n, "comma") % 2) == 0
    cue_idx = h(seed, n, "cue") % 3
    lines = []
    if layout == 0:
        lines.append(f"Records extract for {course} (section code omitted).")
        lines.append("Name | Sessions held | Sessions attended | Points earned | Points possible | Record")
        for s in students:
            status = s["record_status"]
            cue = STATUS_CUES[status][cue_idx % len(STATUS_CUES[status])]
            lines.append(
                f"{s['name']} | {fmt_int(s['sessions_held'], False)} | {fmt_int(s['sessions_attended'], False)} | "
                f"{s['grade_points']} | {fmt_int(int(s['grade_max']), comma)} | {cue}"
            )
    elif layout == 1:
        lines.append(f"Course: {course}.")
        for s in students:
            status = s["record_status"]
            cue = STATUS_CUES[status][cue_idx % len(STATUS_CUES[status])]
            lines.append(
                f"Student {s['name']} attended {s['sessions_attended']} of {s['sessions_held']} sessions, "
                f"earned {s['grade_points']} of {fmt_int(int(s['grade_max']), comma)} points; status {cue}."
            )
    else:
        lines.append(f"Packet for course {course}.")
        for k, s in enumerate(students):
            status = s["record_status"]
            cue = STATUS_CUES[status][cue_idx % len(STATUS_CUES[status])]
            lines.append(f"-- Doc {k + 1} --")
            lines.append(f"Learner: {s['name']}")
            lines.append(f"Attendance: {s['sessions_attended']} attended, {s['sessions_held']} held")
            lines.append(f"Grades: {s['grade_points']} / {fmt_int(int(s['grade_max']), comma)} YTD")
            lines.append(f"Entry state: {cue}")
    return "\n".join(lines)


def build(seed, n):
    course = COURSES[h(seed, n, "course") % len(COURSES)]
    count = 1 + (h(seed, n, "count") % 3)
    students = [make_student(seed, n, i) for i in range(count)]
    text = render(course, students, seed, n)
    facts = {"course": course, "students": students}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t668-{n:02d}",
            "sample_no": 668,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
