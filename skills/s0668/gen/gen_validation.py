import argparse
import hashlib
import json


SAMPLE_NO = 668

COURSES = [
    "Organizational Communication",
    "Broadcast Announcing",
    "Speechwriting Workshop",
    "Persuasion Studio",
    "Communication Theory Seminar",
    "Interviewing Practicum",
    "Visual Rhetoric",
    "Small Group Communication",
    "Crisis Communication",
    "Podcast Production",
    "Debate Workshop",
    "Health Communication",
]

ROSTER = [
    "Mara Holt", "Cedric Peller", "Naomi Bright", "Elliot Keller", "Jonas Voss",
    "Helen Drummond", "Marcus Lang", "Lila Shaw", "Seth Quinlan", "Carmen Berg",
    "Freya Moreau", "Paul Hart", "Willa Novak", "Edgar Cruz", "Rosa Bennett",
    "Anton Doyle", "Leah Marsh", "Simon Rowe", "Greta Fraser", "Colin Okada",
    "Vera Ibarra", "Hugo Cho", "Iris Sato", "Theo Lind", "Clara Costa",
    "Miles Hale", "Esther Brooks", "Leon Nguyen", "Pearl Park", "Nadia Ortiz",
    "Jonah Blake", "Celia Frost", "Aaron Peck", "Mina Vogel", "Oscar Trent",
    "Lydia Cho", "Harvey Quinn", "Selma Brock", "Victor Moss", "Dana Ruiz",
]

STATUSES = ["complete", "missing_grades", "missing_attendance"]

CUES = {
    "complete": ["complete", "all entries"],
    "missing_grades": ["grade blank", "no grade", "pending grade"],
    "missing_attendance": ["no attendance", "attendance absent"],
}

MAXES = [50, 80, 100, 120, 150, 200, 240, 300, 400, 500, 800, 1000, 1200, 1500, 2000]

INSTRUCTORS = [
    "Prof. Adele Morin", "Prof. Hugh Ellison", "Prof. Nora Keene", "Prof. Felix Adler",
    "Prof. June Solano", "Prof. Ivan Petrov", "Prof. Ruth Calder", "Prof. Owen Bishop",
]

HALLS = [
    "Hart Hall", "Quill Hall", "Lantern Hall", "Bridge Hall",
    "Maple Annex", "Orchard Hall", "Rowe Studio", "Calder Room",
]

TERMS = ["autumn term", "spring term", "summer session", "winter term"]

SLIPS = [
    "cedar", "birch", "alder", "spruce", "willow", "poplar", "hazel", "aspen",
    "yew", "larch", "holly", "maple", "olive", "thyme", "basil", "clover",
]

COVERS = [
    "Faculty file cover. The instructor updated each student attendance record, posted grades, and filed the other required records for this class.",
    "Registrar memorandum. Staff maintained the student roll, posted grades, and flagged the other required records before the freeze.",
    "Program review exhibit. Student attendance pages, grade pages, and the other required records are clipped together here.",
    "Advising packet. The student attendance book, the grade ledger, and the other required records were lined up for each student.",
    "Raw export plus codebook. Keep student attendance records, grades, and the other required records together on each export line.",
    "Roll book transcription. The clerk copied student attendance, carried grades forward, and noted the other required records along the margin.",
    "End of term ledger. Grades were posted, the student attendance record was reconciled, and the other required records were closed on this sheet.",
    "Accreditation binder sheet. The other required records are marked beside the student attendance tally and the grade figures.",
    "Office folder transcription. Handwritten student attendance, grades, and other required records were copied for the chair.",
    "Message for the records office. This note files the maintained student attendance record, the grades, and the other required records.",
]

LEGENDS = [
    "Each roster line lists the student, the meeting tally as class sessions held, the presence tally as sessions attended, the scored sum as points earned, the point ceiling as the maximum points, and the clerk stamp as the required record phrase.",
    "Each worksheet line lists the required record phrase, then the point ceiling as the maximum points, the scored sum as points earned, the presence tally as sessions attended, the meeting tally as class sessions held, and the student last.",
    "Each exhibit line lists the student, the scored sum as points earned, the point ceiling as the maximum points, the required record phrase, the meeting tally as class sessions held, and the presence tally as sessions attended.",
    "Each advising line lists the presence tally as sessions attended, the meeting tally as class sessions held, the student, the required record phrase, the scored sum as points earned, and the point ceiling as the maximum points.",
    "Field order is student name, meeting tally as class sessions held, presence tally as sessions attended, scored sum as points earned, point ceiling as the maximum points, and the required record phrase, with a place note after the phrase.",
    "Each roll line lists the student, the presence tally as sessions attended, the meeting tally as class sessions held, the required record phrase, the scored sum as points earned, and the point ceiling as the maximum points.",
    "Each ledger line lists the student, the point ceiling as the maximum points, the scored sum as points earned, the meeting tally as class sessions held, the presence tally as sessions attended, and the required record phrase.",
    "Each binder line starts with the required record phrase, then the student, the meeting tally as class sessions held, the presence tally as sessions attended, the scored sum as points earned, and the point ceiling as the maximum points.",
    "Each hand copy lists the student, the came count as sessions attended, the held count as class sessions held, the score sum as points earned, the cap mark as the maximum points, and the office phrase as the required record phrase.",
    "Each clerk note lists the student, the meeting tally as class sessions held, the presence tally as sessions attended, the scored sum as points earned, the point ceiling as the maximum points, and the quoted phrase as the required record phrase.",
]

TEMPLATES = [
    "{name} meeting tally {held} presence tally {came} scored sum {scored} point ceiling {ceiling} clerk stamp {cue} after the debate showcase in the speech studio at {hall}",
    "Clearance note {cue} for ceiling mark {ceiling} then scored sum {scored} then presence tally {came} then meeting tally {held} belongs to {name} on the commencement worksheet beside {hall}",
    "{name} scored sum {scored} sits under ceiling mark {ceiling} while the folder says {cue} and meeting tally {held} pairs with presence tally {came} inside the program review exhibit stored at {hall}",
    "Presence tally {came} against meeting tally {held} names {name} whose packet reads {cue} with scored sum {scored} and ceiling mark {ceiling} on the advising sheet from {hall}",
    "{name} {held} {came} {scored} {ceiling} {cue} raw export row for the podcast roster kept at {hall}",
    "Roll page lists {name} as presence tally {came} across meeting tally {held} with the portal phrase {cue} and scored sum {scored} under ceiling mark {ceiling} filed by the department clerk at {hall}",
    "Ledger posting for {name} carries ceiling mark {ceiling} and scored sum {scored} while the attendance book shows meeting tally {held} plus presence tally {came} and required record phrase {cue} during studio reviews at {hall}",
    "{cue} remains the required record for {name} even though meeting tally {held} and presence tally {came} were copied from the paper roll and scored sum {scored} compares with ceiling mark {ceiling} in the binder at {hall}",
    "Hand copy {name} came count {came} held count {held} score sum {scored} cap mark {ceiling} office phrase {cue} written beside the interviewing notes at {hall}",
    "Note to the records clerk keeps {name} on this roster with meeting tally {held} presence tally {came} scored sum {scored} ceiling mark {ceiling} and the quoted phrase {cue} taken from the faculty folder at {hall}",
]

NOTES = [
    "A coffee stain hides an older scratch column, so only the roster lines on this page are kept.",
    "The freeze is described in words on the jacket and not beside these lines.",
    "The syllabus sits behind this roster in the exhibit tab.",
    "A late add was turned away and is not listed on the lines above.",
    "Codebook letter C stays in the drawer, and this sheet carries no suffix.",
    "The copier cut off the footer, so the ink lines are the ones to file.",
    "Studio reviews ran all week and the ledger was initialed in ink.",
    "A binder clip holds this sheet to the syllabus, which is stored apart from the roster.",
    "Pencil marks were erased, and the ink lines are the ones that count.",
    "The records clerk asked for this note ahead of the holiday break.",
]


class Bag:
    def __init__(self, seed, n):
        self.data = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.k = 0

    def byte(self):
        if self.k >= len(self.data):
            self.data = hashlib.sha256(self.data).digest()
            self.k = 0
        value = self.data[self.k]
        self.k += 1
        return value

    def num(self, lo, hi):
        span = hi - lo + 1
        draw = (self.byte() << 8) | self.byte()
        return lo + (draw % span)


def show(value):
    if isinstance(value, float):
        whole = int(value)
        if value != whole + 0.5:
            raise SystemExit(1)
        if whole >= 1000:
            return f"{whole:,}.5"
        return f"{whole}.5"
    if value >= 1000:
        return f"{value:,}"
    return str(value)


def pick_max(bag, n, i):
    if n % 10 == 4:
        return (1000, 1200, 1500, 2000)[i % 4]
    return MAXES[bag.num(0, len(MAXES) - 1)]


def pick_points(bag, grade_max, n, i):
    if n % 10 == 0 and i == 0:
        return grade_max
    if n % 10 in (1, 7) and i == 0:
        return 0
    if n % 10 == 5 and i == 0:
        return (grade_max - 1) + 0.5
    if n % 10 == 6 and i == 0:
        return 0.5
    slot = bag.num(0, 4)
    if slot == 0:
        return 0
    if slot == 1:
        return grade_max
    if slot == 2:
        return 0.5
    if slot == 3:
        return (grade_max - 1) + 0.5
    steps = bag.num(0, grade_max * 2)
    whole, rem = divmod(steps, 2)
    if rem:
        return whole + 0.5
    return whole


def pick_attendance(bag, n, i):
    if n % 10 == 3 and i == 0:
        return 0, 0
    held = bag.num(8, 36)
    if (n % 10 == 0 or n % 10 == 7) and i == 0:
        return held, held
    if n % 10 == 2 and i == 0:
        return held, 0
    roll = bag.num(0, 4)
    if roll == 0:
        return held, 0
    if roll == 1:
        return held, held
    return held, bag.num(0, held)


def render_line(layout, spec, hall):
    fields = dict(spec)
    fields["hall"] = hall
    return TEMPLATES[layout].format(**fields)


def document(layout, course, lines, meta):
    head = [
        "Department of Communication student records.",
        COVERS[layout],
        f"Course title: {course}",
        f"Instructor of record: {meta['instructor']}",
        f"Meeting place: {meta['hall']} during the {meta['term']}",
        "Section code stays on the jacket and is not part of the title.",
        LEGENDS[layout],
        f"Drawer card {meta['slip']} is clipped on this course file.",
    ]
    return "\n".join(head + lines + [NOTES[layout]])


def build(seed, n):
    bag = Bag(str(seed), n)
    course = COURSES[bag.num(0, len(COURSES) - 1)]
    count = 2 + (n % 4)
    pool = list(ROSTER)
    names = []
    while len(names) < count:
        names.append(pool.pop(bag.num(0, len(pool) - 1)))
    students = []
    specs = []
    layout = n % 10
    for i, name in enumerate(names):
        status = STATUSES[(n + i) % 3]
        cue = CUES[status][(n + 2 * i) % len(CUES[status])]
        grade_max = pick_max(bag, n, i)
        grade_points = pick_points(bag, grade_max, n, i)
        held, came = pick_attendance(bag, n, i)
        if came > held or grade_points < 0 or grade_points > grade_max:
            raise SystemExit(1)
        students.append({
            "name": name,
            "sessions_held": held,
            "sessions_attended": came,
            "grade_points": grade_points,
            "grade_max": grade_max,
            "record_status": status,
        })
        specs.append({
            "name": name,
            "held": show(held),
            "came": show(came),
            "scored": show(grade_points),
            "ceiling": show(grade_max),
            "cue": cue,
        })
    meta = {
        "instructor": INSTRUCTORS[bag.num(0, len(INSTRUCTORS) - 1)],
        "hall": HALLS[bag.num(0, len(HALLS) - 1)],
        "term": TERMS[bag.num(0, len(TERMS) - 1)],
        "slip": SLIPS[n % len(SLIPS)] + " " + SLIPS[(n // len(SLIPS) + 1) % len(SLIPS)],
    }
    lines = [render_line(layout, spec, meta["hall"]) for spec in specs]
    facts = {"course": course, "students": students}
    return document(layout, course, lines, meta), facts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        row = {
            "id": f"v-t668-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
