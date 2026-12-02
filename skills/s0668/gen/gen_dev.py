import argparse
import hashlib
import json

TASK_STATEMENT = "Maintain student attendance records, grades, and other required records."

COURSES = [
    "COMM 201 Public Speaking",
    "COMM 110 Interpersonal Communication",
    "COMM 305 Media Writing",
    "COMM 150 Intro to Rhetoric",
    "COMM 220 Group Dynamics",
]

NAMES = [
    "Ruth Okafor", "Liam Brennan", "Mei Tanaka", "Diego Ramos", "Asha Verma",
    "Tomas Novak", "Grace Lindholm", "Kwame Mensah", "Elena Petrova", "Samir Haddad",
    "Yuki Sato", "Noah Whitfield", "Priya Nair", "Felix Dubois", "Ines Costa",
]

STATUS_VALUES = ["complete", "missing_grade", "missing_attendance"]
STATUS_CUES = {
    "complete": ["all records on file", "record complete"],
    "missing_grade": ["grade not entered", "no final grade"],
    "missing_attendance": ["attendance not recorded", "no attendance"],
}


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def letter(pct, cuts):
    if pct >= cuts["A"]:
        return "A"
    if pct >= cuts["B"]:
        return "B"
    if pct >= cuts["C"]:
        return "C"
    if pct >= cuts["D"]:
        return "D"
    return "F"


def build(seed, n):
    course = COURSES[h(seed, n, "course") % len(COURSES)]
    cuts = {"A": 90, "B": 80, "C": 70, "D": 60}
    if h(seed, n, "cut") % 3 == 0:
        cuts = {"A": 93, "B": 85, "C": 75, "D": 65}
    count = 2 + h(seed, n, "count") % 3
    held = 20 + h(seed, n, "held") % 13
    students = []
    used = set()
    for i in range(count):
        name = NAMES[(h(seed, n, f"name{i}")) % len(NAMES)]
        while name in used:
            name = NAMES[(NAMES.index(name) + 1) % len(NAMES)]
        used.add(name)
        attended = (held * (50 + h(seed, n, f"att{i}") % 51)) // 100
        pct = round(55 + (h(seed, n, f"pct{i}") % 4500) / 100, 1)
        status = STATUS_VALUES[h(seed, n, f"st{i}") % 3]
        students.append({
            "name": name,
            "held": held,
            "attended": attended,
            "pct": pct,
            "status": status,
        })
    return course, cuts, students


def render(seed, n, course, cuts, students):
    cue_pick = h(seed, n, "cue")
    lines = []
    lines.append(f"Roster header: {course}")
    lines.append(
        f"Grading policy minimums: A {cuts['A']}%, B {cuts['B']}%, C {cuts['C']}%, D {cuts['D']}%."
    )
    lines.append("Sessions held this term: " + str(students[0]["held"]) + ".")
    for i, s in enumerate(students):
        cue = STATUS_CUES[s["status"]][(cue_pick + i) % 2]
        att = s["attended"]
        att_txt = f"{att:,}" if att >= 1000 else str(att)
        if (cue_pick + i) % 2 == 0:
            line = (f"{s['name']} | attended {att_txt} of {s['held']} sessions | "
                    f"course score {s['pct']}% | {cue}")
        else:
            line = (f"{s['name']}: {att_txt} attended of {s['held']} held; "
                    f"weighted course percentage {s['pct']}%; {cue}.")
        lines.append(line)
    return "\n".join(lines)


def facts_for(course, cuts, students):
    return {
        "course": course,
        "grade_cutoffs": {"A": cuts["A"], "B": cuts["B"], "C": cuts["C"], "D": cuts["D"]},
        "students": [
            {
                "name": s["name"],
                "sessions_held": s["held"],
                "sessions_attended": s["attended"],
                "course_percent": s["pct"],
                "record_status": s["status"],
            }
            for s in students
        ],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        course, cuts, students = build(args.seed, n)
        text = render(args.seed, n, course, cuts, students)
        row = {
            "id": f"d-s{args.seed}-t668-{n:02d}",
            "sample_no": 668,
            "input": (f"Registrar extract for maintaining records. Task: {TASK_STATEMENT}\n"
                      + text),
            "facts": facts_for(course, cuts, students),
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
