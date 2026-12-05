import argparse
import hashlib
import json
import sys

COURSES = [
    ("GEOG 2310 World Regions", "Fall 2025"),
    ("GEOG 1101 Physical Geography Lab", "Spring 2026"),
    ("GEOG 3420 Urban Geography", "Winter 2026"),
    ("GEOG 2205 Cartography Basics", "Summer 2025"),
]
FIRST = ["Dana", "Pavel", "Ayesha", "Tomas", "Rei", "Maria", "Yusuf", "Lena", "Kofi", "Ines"]
LAST = ["Okafor", "Lindqvist", "Lindgren", "Brandt", "Nakamura", "Silva", "Haddad", "Moreau", "Ortega", "Petrov"]
ASSESS_POOL = [
    ("Quiz 1", 10), ("Quiz 2", 10), ("Midterm", 30), ("Map Project", 20),
    ("Final", 30), ("Lab 1", 20), ("Lab 2", 20), ("Field Report", 30), ("Exam", 30),
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seed, n, salt, options):
    return options[h(seed, n, salt) % len(options)]


def build(seed, n):
    course, term = pick(seed, n, "c", COURSES)
    sessions = 6 + h(seed, n, "s") % 5
    limit = 1 + h(seed, n, "l") % 3
    k = 3 + h(seed, n, "k") % 3
    # choose assessments whose max points sum to 100
    pool = list(ASSESS_POOL)
    chosen = []
    start = h(seed, n, "a") % len(pool)
    rot = pool[start:] + pool[:start]
    total = 0
    for name, mp in rot:
        if len(chosen) == k - 1:
            break
        if total + mp < 100:
            chosen.append((name, mp))
            total += mp
    rest = 100 - total
    if rest <= 0 or len(chosen) < 2:
        chosen = [("Quiz 1", 20), ("Midterm", 30), ("Final", 50)]
        total = 100
    else:
        chosen.append(("Final", rest))
    assessments = [{"name": a, "max_points": m} for a, m in chosen]

    nstud = 2 + h(seed, n, "ns") % 3
    students = []
    for i in range(nstud):
        sid = f"S-{4000 + (h(seed, n, f'id{i}') % 900)}"
        name = f"{pick(seed, n, f'ln{i}', LAST)}, {pick(seed, n, f'fn{i}', FIRST)}"
        codes = [pick(seed, n, f"att{i}{j}", ["P", "P", "P", "L", "A", "E"]) for j in range(sessions)]
        scores = []
        for j, a in enumerate(assessments):
            if h(seed, n, f"m{i}{j}") % 7 == 0:
                scores.append("M")
            else:
                v = h(seed, n, f"sc{i}{j}") % (a["max_points"] + 1)
                scores.append(str(v))
        form = pick(seed, n, f"f{i}", ["received", "outstanding"])
        students.append({"student_id": sid, "name": name,
                         "attendance": " ".join(codes), "scores": scores,
                         "form_status": form})
    facts = {"course": course, "term": term, "sessions_held": sessions,
             "unexcused_limit": limit, "assessments": assessments, "students": students}

    lines = [f"Course: {course}", f"Term: {term}",
             f"Class meetings held: {sessions}",
             f"Unexcused absence policy: more than {limit} unexcused absences is at risk; exactly {limit} is a warning.",
             "Assessments (max points):"]
    for a in assessments:
        lines.append(f"- {a['name']}: {a['max_points']} points")
    lines.append("Roster:")
    for s in students:
        sc = ", ".join(f"{a['name']} {v}" for a, v in zip(assessments, s["scores"]))
        lines.append(f"{s['student_id']} | {s['name']} | attendance: {s['attendance']} | scores: {sc} | required form: {s['form_status']}")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        row = {"id": f"d-s{args.seed}-t644-{n:02d}", "sample_no": 644,
               "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
