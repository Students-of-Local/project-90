import argparse
import hashlib
import json
import sys

COURSES = [
    "GEOG 1400 Earth Systems",
    "GEOG 2215 Cultural Landscapes",
    "GEOG 3104 Climate and Society",
    "GEOG 2780 Political Geography",
    "GEOG 3340 Population Geography",
    "GEOG 3512 Water Resources",
    "GEOG 2408 Economic Geography",
    "GEOG 4120 Mountain Geography",
    "GEOG 2633 Urban Field Methods",
    "GEOG 1902 Weather and Climate",
    "GEOG 3055 Biogeography",
    "GEOG 2288 Maps and Society",
]
TERMS = [
    "Fall 2024",
    "Spring 2025",
    "Summer 2025",
    "Winter 2026",
    "Summer 2026",
    "Fall 2026",
    "Spring 2027",
    "Winter 2025",
]
LASTS = [
    "Adeyemi", "Bergstrom", "Cho", "Duarte", "Elbaz", "Ferenc", "Ghosh",
    "Halvorsen", "Ibarra", "Jensen", "Khalil", "Laurent", "Mwangi", "Nowak",
    "Pell", "Quintero", "Rossi", "Sato", "Tremblay", "Ueda", "Varga", "Walsh",
    "Yara", "Zimmermann",
]
FIRSTS = [
    "Amira", "Bjorn", "Celeste", "Diego", "Elena", "Farid", "Greta", "Hana",
    "Ivan", "Jules", "Keiko", "Leila", "Mateo", "Noor", "Omar", "Priya",
    "Quinn", "Rosa", "Samir", "Tara", "Uma", "Viktor", "Willa", "Zane",
]
FORM_NAMES = [
    "syllabus acknowledgment",
    "field consent",
    "lab safety form",
    "photo release",
    "integrity pledge",
]
SETS = [
    [("Map Quiz", 10), ("Reading Notes", 15), ("Midterm", 25), ("Atlas Brief", 20), ("Final Exam", 30)],
    [("Lab Practical", 20), ("Field Journal", 30), ("Oral Review", 15), ("Course Exam", 35)],
    [("Region Sketch", 10), ("Source Essay", 20), ("Midterm Exam", 30), ("Poster Talk", 15), ("Final Paper", 25)],
    [("Checkpoint", 25), ("Terrain Report", 35), ("Closing Exam", 40)],
    [("Quiz Alpha", 5), ("Quiz Beta", 10), ("Map Critique", 15), ("Seminar Paper", 30), ("Final Portfolio", 40)],
]
# flag, form status, how many missing papers, target tenths of a point
ROW_PLANS = [
    [("ok", "received", 0, 900), ("warning", "outstanding", 0, 895), ("at_risk", "received", 1, 400)],
    [("at_risk", "outstanding", 1, 250), ("ok", "received", 0, 800)],
    [("ok", "received", 0, 795), ("warning", "outstanding", 0, 700), ("at_risk", "received", 0, 595), ("ok", "outstanding", 2, 0)],
    [("warning", "received", 0, 695), ("ok", "outstanding", 0, 600), ("at_risk", "outstanding", 1, 500)],
    [("ok", "received", 0, 1000), ("at_risk", "received", 1, 820), ("warning", "outstanding", 0, 850)],
    [("ok", "outstanding", 0, 750), ("warning", "received", 2, 320)],
    [("at_risk", "outstanding", 0, 640), ("ok", "received", 0, 910), ("warning", "received", 0, 70), ("ok", "outstanding", 1, 720)],
    [("ok", "received", 0, 930), ("warning", "received", 0, 860), ("at_risk", "received", 0, 740)],
    [("warning", "outstanding", 1, 745), ("ok", "received", 0, 675)],
    [("ok", "outstanding", 0, 955), ("at_risk", "received", 0, 505), ("warning", "outstanding", 1, 45), ("ok", "received", 0, 0)],
]
SESSIONS = [8, 8, 9, 7, 10, 6, 8, 12, 7, 9]
LIMITS = [2, 1, 3, 2, 2, 1, 3, 2, 1, 3]
PLANTS = [(False, False), (True, False), (False, True), (True, True)]


def draw_int(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest(), "big")


def fmt_tenths(t):
    whole, frac = divmod(t, 10)
    if frac == 0:
        return str(whole)
    if frac == 5:
        return f"{whole}.5"
    raise SystemExit(1)


def build_scores(maxes, target, missed):
    missed = set(missed)
    caps = [0 if i in missed else m * 10 for i, m in enumerate(maxes)]
    room = sum(caps)
    if target > room:
        target = room - (room % 5)
    left = target
    placed = [0] * len(maxes)
    order = sorted(range(len(maxes)), key=lambda i: caps[i], reverse=True)
    for i in order:
        take = caps[i] if caps[i] < left else left
        placed[i] = take
        left -= take
    if left != 0:
        raise SystemExit(1)
    out = []
    for i, t in enumerate(placed):
        if i in missed:
            out.append("M")
        else:
            out.append(fmt_tenths(t))
    return out


def smallest(maxes, count):
    order = sorted(range(len(maxes)), key=lambda i: (maxes[i], i))
    return order[:count]


def make_attendance(sessions, n_a, plant_l, plant_e, bag_at, seed, comma):
    codes = ["A"] * n_a
    rest = sessions - n_a
    if plant_l and rest > 0:
        codes.append("L")
        rest -= 1
    if plant_e and rest > 0:
        codes.append("E")
        rest -= 1
    codes.extend(["P"] * rest)
    i = len(codes) - 1
    n = bag_at
    while i > 0:
        j = draw_int(seed, n) % (i + 1)
        n += 1
        codes[i], codes[j] = codes[j], codes[i]
        i -= 1
    text = ", ".join(codes) if comma else " ".join(codes)
    return text, n


def cue_for(form, slot):
    if form == "received":
        return "turned in" if slot % 2 == 0 else "received"
    return "still owed" if slot % 2 == 0 else "outstanding"


def absence_count(flag, limit, slot):
    if flag == "warning":
        return limit
    if flag == "at_risk":
        return limit + 1
    if slot % 2 == 0:
        return 0
    return limit - 1


def weight_line(style, assessments):
    bits = [f"{name} weighted {pts}" for name, pts in assessments]
    body = bits[0] if len(bits) == 1 else ", ".join(bits[:-1]) + ", and " + bits[-1]
    frames = [
        "Gradebook columns stand in this order: {body}.",
        "Points available, from the left side of the gradebook, are {body}.",
        "The scoring grid allots columns in this sequence: {body}.",
        "Registrar column order for graded work is {body}.",
        "The mark sheet lists graded work as {body}.",
        "Column headings on the grade sheet, left to right, are {body}.",
        "Assessment columns kept for this class are {body}.",
        "The grade record uses these columns in order: {body}.",
        "Graded work is posted under these headings in order: {body}.",
        "The instructor gradebook opens with these columns: {body}.",
    ]
    return frames[style].format(body=body)


def policy_line(style, limit):
    frames = [
        "An unexcused total past the catalog threshold {limit} is treated as at risk, and a total sitting on the catalog threshold {limit} draws a warning.",
        "Risk starts once unexcused absences pass the posted ceiling {limit}, while the posted ceiling {limit} itself is the warning line.",
        "The faculty handbook flags at risk above {limit} unexcused absences and flags a warning when the unexcused total lands on {limit}.",
        "Students cross into at risk after unexcused absences exceed the handbook ceiling {limit}, and they sit on a warning when the unexcused total equals {limit}.",
        "Attendance follow-up marks at risk past {limit} unexcused absences and marks a warning on a total that matches {limit}.",
        "The roll absence rule treats more unexcused absences than {limit} as at risk and treats a matching total at {limit} as a warning.",
        "Department practice puts a student at risk after the unexcused count passes {limit} and writes a warning when that count equals {limit}.",
        "A warning is recorded when unexcused absences equal the stated ceiling {limit}, and at risk is recorded when they pass {limit}.",
        "Counseling holds use at risk once unexcused absences go beyond {limit}, and they use a warning when the count matches {limit}.",
        "The maintained absence rule reads at risk above the ceiling {limit} and reads a warning exactly on {limit}.",
    ]
    return frames[style].format(limit=limit)


def meeting_line(style, sessions):
    frames = [
        "Every student line below carries {sessions} meeting marks, one for each class already conducted.",
        "Count the marks on a student line and you will find {sessions}, matching the classes already taught.",
        "The conducted class count for this roll is shown as {sessions} beside the class title.",
        "This term, the attendance diary has {sessions} boxes filled for each person still enrolled.",
        "Marks already entered cover {sessions} class meetings and no later meeting is on this sheet.",
        "The teaching log closes at {sessions} conducted meetings, and each roster line uses that many codes.",
        "A full attendance line on this packet contains {sessions} codes because that many classes have met.",
        "The meeting tally written on the jacket reads {sessions}, and each enrolled student has that many marks.",
        "Class has already met {sessions} times, so each attendance line holds {sessions} codes.",
        "Use {sessions} as the count of meetings already held when you read a student line.",
    ]
    return frames[style].format(sessions=sessions)


def legend_line(style):
    frames = [
        "Present marks use P, late marks use L, unexcused absences use A, and excused absences use E.",
        "Code key from the roll book: P present, L late, A unexcused absence, E excused absence.",
        "The diary legend says P for present, L for late, A for unexcused, and E for excused.",
        "Readers of this sheet treat P as present, L as late, A as unexcused, and E as excused.",
        "Mark meanings on the carbon copy: P present, L late, A unexcused, E excused.",
        "The clerk key at the foot of the roll: P present, L late, A unexcused absence, E excused absence.",
        "Attendance letters mean P present, L late, A unexcused, and E excused.",
        "How to read the roll: P is present, L is late, A is unexcused, E is excused.",
        "Legend taped to the folder: P present, L late, A unexcused absence, E excused absence.",
        "The codes on each line are only P present, L late, A unexcused, or E excused.",
    ]
    return frames[style]


def missing_line(style):
    frames = [
        "Legend: the letter M means the paper was not submitted.",
        "On the grade sheet, M stands for a paper that never arrived.",
        "A missing paper is recorded with the single letter M.",
        "The gradebook uses M when a paper was not submitted.",
        "Clerks enter M for a paper that never arrived.",
        "M marks a paper that was not submitted and carries no points.",
        "Where a column shows M, that paper was not submitted.",
        "The handoff keeps M for any paper that was not submitted.",
        "Archive rule: M means the paper was not submitted.",
        "Closing rule: M means the paper was not submitted.",
    ]
    return frames[style]


def purpose_line(style, form_name):
    frames = [
        "This jacket is the instructor maintained attendance roll, gradebook, and required {form_name} file.",
        "Please update the attendance record, the grade record, and the required {form_name} from the notes below.",
        "The binder tab holds the current attendance, the posted grades, and each student required {form_name}.",
        "Minutes of the records hour: keep the roll, the grades, and the required {form_name} together.",
        "Checklist for the class file: attendance lines, grade columns, and the required {form_name}.",
        "Close of week packet covering the roll, the grade sheet, and the required {form_name}.",
        "Chair copy of the maintained class file, with attendance, grades, and the required {form_name}.",
        "Lab handoff: the meeting roll, the grade columns, and the required {form_name} travel in one folder.",
        "Archive slip for the geography office: attendance, grades, and the required {form_name} are all in this packet.",
        "End of term records the instructor maintains: attendance marks, grades, and the required {form_name}.",
    ]
    return frames[style].format(form_name=form_name)


def note_line(style):
    notes = [
        "The department clerk retyped this packet after the binder rings tore.",
        "A coffee stain covers the margin and does not hide any mark.",
        "The instructor updated this file after the last class of the week.",
        "An earlier draft named a visitor who never enrolled, and that line was removed before filing.",
        "The map cabinet copy and this copy were compared, and this copy is the one on file.",
        "Office hours comments in the margin were left off this clean copy.",
        "The scanner cropped the letterhead, so the clerk added the course line again at the top of the notes.",
        "Field gear was returned before this handoff was written.",
        "The reading room staff stamped the folder and sent it back to the instructor.",
        "Nothing in the scratch column survived the recopy, so only the lines below are current.",
    ]
    return notes[style]


def score_phrase(assessments, scores):
    return ", ".join(f"{name} {score}" for (name, _pts), score in zip(assessments, scores))


def student_sentence(style, student, form_name):
    sid = student["student_id"]
    name = student["name"]
    marks = student["attendance"]
    scores = student["score_phrase"]
    cue = student["cue"]
    frames = [
        "File card {sid} {name}. Meeting marks in order read {marks}. Gradebook entries in column order are {scores}. The required {form_name} is {cue}.",
        "Form log: {sid} {name}, required {form_name} {cue}.",
        "{name} ({sid}) has the required {form_name} {cue}. Posted marks are {marks}. Posted scores in column order are {scores}.",
        "Roll line {sid} {name} with meeting marks {marks}.",
        "Item {sid} {name}: attendance codes {marks}; column scores {scores}; required {form_name} {cue}.",
        "Enrolled {sid}, {name}. Scores in column order: {scores}. Marks in meeting order: {marks}. Required {form_name}: {cue}.",
        "Folder {sid} for {name} records meeting marks {marks}, then column scores {scores}, and the required {form_name} is {cue}.",
        "Handoff row {sid} {name}: the {form_name} is {cue}. Column scores read {scores}. Meeting marks read {marks}.",
        "Slip {sid} {name}. Required {form_name} status on the slip: {cue}. Attendance codes: {marks}. Scores in column order: {scores}.",
        "Closing entry {sid} {name} keeps grades {scores}, then the roll codes {marks}, and shows the required {form_name} as {cue}.",
    ]
    return frames[style].format(
        sid=sid, name=name, marks=marks, scores=scores, form_name=form_name, cue=cue,
    )


def extra_grades(style, students):
    ordered = list(students)
    if style in (3, 6, 9):
        ordered = list(reversed(students))
    lines = ["Second copy of the grade columns, same scores, resorted by the clerk:"]
    for student in ordered:
        lines.append(f"{student['student_id']} {student['score_phrase']}")
    return lines


def render(style, ctx):
    course = ctx["course"]
    term = ctx["term"]
    form_name = ctx["form_name"]
    students = ctx["students"]
    if style == 0:
        blocks = [
            course,
            term,
            purpose_line(style, form_name),
            meeting_line(style, ctx["sessions"]),
            policy_line(style, ctx["limit"]),
            legend_line(style),
            missing_line(style),
            weight_line(style, ctx["assessments"]),
            note_line(style),
        ]
        blocks.extend(student_sentence(style, s, form_name) for s in students)
    elif style == 1:
        blocks = [
            "To the geography records clerk:",
            purpose_line(style, form_name),
            f"Term on the label: {term}.",
            policy_line(style, ctx["limit"]),
            "Form log comes first.",
        ]
        blocks.extend(student_sentence(style, s, form_name) for s in students)
        blocks.append(weight_line(style, ctx["assessments"]))
        blocks.append(missing_line(style))
        blocks.append("Grade copy, column order, one student a line.")
        for s in students:
            blocks.append(f"{s['student_id']} {s['name']} {s['score_phrase']}")
        blocks.append(meeting_line(style, ctx["sessions"]))
        blocks.append(legend_line(style))
        blocks.append("Attendance copy, meeting order.")
        for s in students:
            blocks.append(f"{s['student_id']} {s['attendance']}")
        blocks.append(f"Course named on the tab: {course}.")
        blocks.append(note_line(style))
    elif style == 2:
        blocks = [
            f"Subject line for the department list: {course}",
            f"Hello from the instructor of record during {term}.",
            purpose_line(style, form_name),
            weight_line(style, ctx["assessments"]),
            meeting_line(style, ctx["sessions"]),
            policy_line(style, ctx["limit"]),
            legend_line(style),
            missing_line(style),
            note_line(style),
        ]
        blocks.extend(student_sentence(style, s, form_name) for s in students)
    elif style == 3:
        blocks = [
            f"Records hour notes, {term}.",
            purpose_line(style, form_name),
            meeting_line(style, ctx["sessions"]),
            legend_line(style),
            missing_line(style),
            "Attendance diary, enrolled order.",
        ]
        for s in students:
            blocks.append(f"{s['student_id']} {s['name']} {s['attendance']}")
        blocks.append(policy_line(style, ctx["limit"]))
        blocks.append(weight_line(style, ctx["assessments"]))
        blocks.extend(extra_grades(style, students))
        blocks.append("Required forms, enrolled order.")
        for s in students:
            blocks.append(f"{s['student_id']} {s['name']} required {form_name} {s['cue']}")
        blocks.append(f"Course title on the minutes header: {course}.")
        blocks.append(note_line(style))
    elif style == 4:
        blocks = [
            "Class file checklist",
            purpose_line(style, form_name),
            f"Course written on the cover: {course}",
            f"Term written on the cover: {term}",
            policy_line(style, ctx["limit"]),
            legend_line(style),
            missing_line(style),
            note_line(style),
        ]
        for s in students:
            blocks.append(student_sentence(style, s, form_name))
        blocks.append(meeting_line(style, ctx["sessions"]))
        blocks.append(weight_line(style, ctx["assessments"]))
    elif style == 5:
        blocks = [
            "Weekly close packet",
            f"{course} / {term}",
            purpose_line(style, form_name),
            weight_line(style, ctx["assessments"]),
        ]
        for s in students:
            blocks.append(student_sentence(style, s, form_name))
        blocks.append(legend_line(style))
        blocks.append(missing_line(style))
        blocks.append(policy_line(style, ctx["limit"]))
        blocks.append(meeting_line(style, ctx["sessions"]))
        blocks.append(note_line(style))
    elif style == 6:
        blocks = [
            "Copy for the department chair",
            purpose_line(style, form_name),
            f"Please keep {course} with the {term} file.",
            "Students in enrolled order, forms and marks first.",
        ]
        for s in students:
            blocks.append(
                f"{s['student_id']} {s['name']} required {form_name} {s['cue']}, meeting marks {s['attendance']}"
            )
        blocks.append(meeting_line(style, ctx["sessions"]))
        blocks.append(legend_line(style))
        blocks.append(missing_line(style))
        blocks.append(policy_line(style, ctx["limit"]))
        blocks.append(weight_line(style, ctx["assessments"]))
        blocks.extend(extra_grades(style, students))
        blocks.append(note_line(style))
    elif style == 7:
        blocks = [
            "Lab coordinator handoff",
            purpose_line(style, form_name),
            course,
            term,
            "Consent lines are listed with the scores and the meeting marks.",
        ]
        for s in students:
            blocks.append(student_sentence(style, s, form_name))
        blocks.append(weight_line(style, ctx["assessments"]))
        blocks.append(policy_line(style, ctx["limit"]))
        blocks.append(meeting_line(style, ctx["sessions"]))
        blocks.append(legend_line(style))
        blocks.append(missing_line(style))
        blocks.append(note_line(style))
    elif style == 8:
        blocks = [
            "Geography office archive slip",
            note_line(style),
            purpose_line(style, form_name),
            f"Packet course: {course}",
            f"Packet term: {term}",
            legend_line(style),
            missing_line(style),
            policy_line(style, ctx["limit"]),
            meeting_line(style, ctx["sessions"]),
        ]
        for s in students:
            blocks.append(student_sentence(style, s, form_name))
        blocks.append(weight_line(style, ctx["assessments"]))
    else:
        blocks = [
            "End of term records",
            purpose_line(style, form_name),
            weight_line(style, ctx["assessments"]),
            missing_line(style),
            "Grades are listed first, then the roll, then the forms.",
            "Grade lines in enrolled order:",
        ]
        for s in students:
            blocks.append(f"{s['student_id']} {s['name']} {s['score_phrase']}")
        blocks.append(meeting_line(style, ctx["sessions"]))
        blocks.append(legend_line(style))
        blocks.append(policy_line(style, ctx["limit"]))
        blocks.append("Roll lines, clerk resorted this copy:")
        for s in reversed(students):
            blocks.append(f"{s['student_id']} {s['attendance']}")
        blocks.append("Form lines in enrolled order:")
        for s in students:
            blocks.append(f"{s['student_id']} {s['name']} required {form_name} {s['cue']}")
        blocks.append(f"{course} is the course on the closing sheet for {term}.")
        blocks.append(note_line(style))
    return "\n".join(blocks)


def pick_name(seed, n, used):
    guard = 0
    while guard < 40:
        last = LASTS[draw_int(seed, n) % len(LASTS)]
        n += 1
        first = FIRSTS[draw_int(seed, n) % len(FIRSTS)]
        n += 1
        name = f"{last}, {first}"
        guard += 1
        if name not in used:
            used.add(name)
            return name, n
    raise SystemExit(1)


def build_row(seed, index):
    n = index * 400
    course = COURSES[draw_int(seed, n) % len(COURSES)]
    n += 1
    term = TERMS[draw_int(seed, n) % len(TERMS)]
    n += 1
    form_name = FORM_NAMES[draw_int(seed, n) % len(FORM_NAMES)]
    n += 1
    base = 6200 + (draw_int(seed, n) % 1800)
    n += 1
    sessions = SESSIONS[index]
    limit = LIMITS[index]
    assessments = SETS[index % len(SETS)]
    maxes = [pts for _name, pts in assessments]
    students = []
    used = set()
    comma = index % 2 == 1
    for slot, (flag, form, miss_n, band) in enumerate(ROW_PLANS[index]):
        name, n = pick_name(seed, n, used)
        sid = f"S-{base + slot * 19}"
        n_a = absence_count(flag, limit, slot)
        plant_l, plant_e = PLANTS[slot % 4]
        attendance, n = make_attendance(sessions, n_a, plant_l, plant_e, n, seed, comma)
        missed = smallest(maxes, miss_n)
        scores = build_scores(maxes, band, missed)
        students.append({
            "student_id": sid,
            "name": name,
            "attendance": attendance,
            "scores": scores,
            "form_status": form,
            "cue": cue_for(form, slot),
            "score_phrase": score_phrase(assessments, scores),
        })
    ctx = {
        "course": course,
        "term": term,
        "sessions": sessions,
        "limit": limit,
        "form_name": form_name,
        "assessments": assessments,
        "students": students,
    }
    text = render(index, ctx)
    facts = {
        "course": course,
        "term": term,
        "sessions_held": sessions,
        "unexcused_limit": limit,
        "assessments": [{"name": name, "max_points": pts} for name, pts in assessments],
        "students": [
            {
                "student_id": s["student_id"],
                "name": s["name"],
                "attendance": s["attendance"],
                "scores": s["scores"],
                "form_status": s["form_status"],
            }
            for s in students
        ],
    }
    tag = hashlib.sha256(f"{seed}-{900000 + index}".encode()).hexdigest()[:6]
    return {
        "id": f"v-{tag}-{index:02d}",
        "sample_no": 644,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for index in range(args.per_task):
        row = build_row(args.seed, index)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
