#!/usr/bin/env python3
"""Blind cases for maintaining postsecondary communication section records."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 668

COURSES = (
    "COMM 210 Public Speaking",
    "COMM 318 Interpersonal Communication",
    "COMM 401 Media Law and Ethics",
    "COMM 225 Writing for Media",
    "COMM 340 Organizational Communication",
    "COMM 150 Foundations of Communication",
    "COMM 512 Seminar in Rhetoric",
    "COMM 275 Visual Rhetoric",
    "COMM 330 Small Group Communication",
    "COMM 460 Communication Research Methods",
)

TERMS = (
    "Fall 2025",
    "Spring 2026",
    "Summer 2025",
    "Winter 2026",
    "Fall 2024",
    "Spring 2025",
    "Summer 2026",
    "Winter 2025",
    "Fall 2026",
    "Spring 2024",
)

FIRST = (
    "Lena", "Maren", "Caleb", "Ruth", "Owen", "Petra", "Silas", "Naomi",
    "Edith", "Jonas", "Helen", "Marco", "Priya", "Ellen", "Gavin", "Nora",
    "Felix", "Adele", "Hugh", "Iris", "Colin", "Willa", "Dean", "Sable",
    "Trent", "Vera", "Paul", "Nina", "Oscar", "Thea", "Simon", "Clara",
    "Miles", "Joan", "Rhett", "Dana", "Ellis", "Hope", "Grant", "Leona",
)

LAST = (
    "Crowe", "Quill", "Harrow", "Pell", "Voss", "Keene", "Adler", "Brooks",
    "Lang", "Mott", "Shore", "Quinn", "Pike", "Frost", "Dale", "Berg",
    "Ames", "Ortiz", "Shah", "Patel", "Hale", "Ivers", "Jun", "Okada",
    "Nash", "Ellison", "Pruitt", "Sato", "Moreau", "Keller", "Holm", "Pereira",
    "Vasquez", "Callahan", "Cho", "Nye", "Ward", "Redding", "Blunt", "Cowan",
)

HELD = (12, 14, 15, 16, 18, 20, 21, 24, 28, 30, 32, 36, 40, 42, 45)

YES_CUES = ("withdrew", "withdrawal", "dropped")
NO_CUES = ("enrolled", "active")
CUES = YES_CUES + NO_CUES
FIELD_KEYS = ("id", "name", "held", "attended", "excused", "mark", "cue")


def die(msg):
    sys.stderr.write(msg + "\n")
    raise SystemExit(1)


def nat(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, "big")


def alpha_words(text):
    words = []
    cur = []
    for ch in text.lower():
        if "a" <= ch <= "z":
            cur.append(ch)
        elif cur:
            words.append("".join(cur))
            cur = []
    if cur:
        words.append("".join(cur))
    return words


def prose_ok(text):
    if any(ch.isdigit() for ch in text):
        return False
    return not any(word in CUES for word in alpha_words(text))


def has_phrase(text, phrase):
    start = 0
    size = len(phrase)
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ""
        after_at = found + size
        after = text[after_at] if after_at < len(text) else ""
        if not before.isalnum() and not after.isalnum():
            return True
        start = found + 1


def has_token(text, token):
    start = 0
    size = len(token)
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ""
        after_at = found + size
        after = text[after_at] if after_at < len(text) else ""
        if before not in "0123456789." and after not in "0123456789.":
            return True
        start = found + 1


def has_mark(text, mark_text):
    start = 0
    size = len(mark_text)
    tail = " percent"
    while True:
        found = text.find(mark_text, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ""
        after_at = found + size
        after = text[after_at] if after_at < len(text) else ""
        if before not in "0123456789." and after not in "0123456789.":
            if text[after_at:after_at + len(tail)] == tail:
                return True
        start = found + 1


def valid_mark(text):
    if not text or (text[0] == "0" and len(text) > 1 and text[1] != "."):
        return False
    if text.count(".") > 1:
        return False
    if "." in text:
        whole, frac = text.split(".")
        if not whole.isdigit() or not frac.isdigit():
            return False
        if not 1 <= len(frac) <= 2:
            return False
        if whole != "0" and whole.startswith("0"):
            return False
        return True
    return text.isdigit()


def id_ok(value):
    if not value.startswith("v-"):
        return False
    body = value[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch.isdigit() or ch == "-"):
            return False
    return True


def cell(student, key):
    if key == "id":
        return student["student_id"]
    if key == "name":
        return student["name"]
    if key == "held":
        return str(student["sessions_held"])
    if key == "attended":
        return str(student["sessions_attended"])
    if key == "excused":
        return str(student["sessions_excused"])
    if key == "mark":
        return student["mark_text"] + " percent"
    if key == "cue":
        return student["cue"]
    die("unknown column")


def attendance(seed, index, j, held):
    kind = (index + j) % 6
    if kind == 0:
        return 0, 0
    if kind == 1:
        return held, 0
    if kind == 2:
        span = max(1, held // 2)
        excused = 1 + nat(seed, f"{index}:exc:{j}") % span
        excused = min(excused, held)
        return held - excused, excused
    if kind == 3:
        if index % 10 == 3 and j == 0:
            return 0, held
        excused = min(held, 1 + nat(seed, f"{index}:exc:{j}") % 4)
        return 0, excused
    if kind == 4:
        return held // 2, 0
    excused = 1 if held >= 3 else 0
    missed = 1 if held - excused >= 2 else 0
    return held - excused - missed, excused


def make_mark(seed, index, j):
    slot = index % 10
    if slot == 4 and j == 0:
        return "0"
    if slot == 5 and j == 0:
        return "100"
    if slot == 2 and j == 0:
        return "59.5"
    if slot == 7 and j == 0:
        return "73.25"
    style = (index + j) % 3
    draw = nat(seed, f"{index}:mk:{j}")
    if style == 0:
        return str(draw % 101)
    whole = draw % 100
    if style == 1:
        frac = 1 + (draw // 100) % 9
        return f"{whole}.{frac}"
    frac = 1 + (draw // 97) % 99
    if frac % 10 == 0:
        return f"{whole}.{frac // 10}"
    return f"{whole}.{frac:02d}"


def build_students(seed, index, count, held):
    students = []
    used_ids = set()
    used_names = set()
    for j in range(count):
        salt = 0
        while True:
            sid = "S-%d" % (10000 + nat(seed, f"{index}:sid:{j}:{salt}") % 90000)
            name = (
                FIRST[nat(seed, f"{index}:fn:{j}:{salt}") % len(FIRST)]
                + " "
                + LAST[nat(seed, f"{index}:ln:{j}:{salt}") % len(LAST)]
            )
            if sid not in used_ids and name not in used_names:
                used_ids.add(sid)
                used_names.add(name)
                break
            salt += 1
            if salt > 30:
                die("student draw failed")
        attended, excused = attendance(seed, index, j, held)
        if attended < 0 or excused < 0 or attended + excused > held:
            die("attendance out of range")
        mark_text = make_mark(seed, index, j)
        if not valid_mark(mark_text):
            die("bad mark")
        if j % 2 == 0:
            withdrew = "no"
            cue = NO_CUES[(index + j) % 2]
        else:
            withdrew = "yes"
            cue = YES_CUES[(index + j) % 3]
        students.append(
            {
                "student_id": sid,
                "name": name,
                "sessions_held": held,
                "sessions_attended": attended,
                "sessions_excused": excused,
                "mark_text": mark_text,
                "withdrew": withdrew,
                "cue": cue,
            }
        )
    rot = nat(seed, f"{index}:rot") % count
    return students[rot:] + students[:rot]


def render_table(spec, course, term, students):
    lines = list(spec["intro"])
    lines.append(spec["course_prefix"] + course)
    lines.append(spec["term_prefix"] + term)
    lines.append(spec["delim"].join(spec["headers"]))
    for student in students:
        lines.append(spec["delim"].join(cell(student, key) for key in spec["columns"]))
    lines.extend(spec["footer"])
    return "\n".join(lines)


def render_split(spec, course, term, students):
    lines = list(spec["intro"])
    lines.append(spec["course_prefix"] + course)
    lines.append(spec["term_prefix"] + term)
    for part_no, part in enumerate(spec["parts"]):
        if part_no:
            lines.append("")
        lines.append(part["title"])
        lines.append(spec["delim"].join(part["headers"]))
        for student in students:
            lines.append(spec["delim"].join(cell(student, key) for key in part["columns"]))
    lines.extend(spec["footer"])
    return "\n".join(lines)


def render_blocks(spec, course, term, students):
    lines = list(spec["intro"])
    lines.append(spec["course_prefix"] + course)
    lines.append(spec["term_prefix"] + term)
    tick = spec.get("tick", "")
    for student in students:
        lines.append(spec["rule"])
        for key, label in spec["fields"]:
            lines.append(f"{tick}{label} {cell(student, key)}")
    lines.append(spec["rule"])
    lines.extend(spec["footer"])
    return "\n".join(lines)


def render(spec, course, term, students):
    kind = spec["kind"]
    if kind == "table":
        return render_table(spec, course, term, students)
    if kind == "split":
        return render_split(spec, course, term, students)
    if kind == "blocks":
        return render_blocks(spec, course, term, students)
    die("unknown layout")


def specs():
    return [
        {
            "kind": "table",
            "count": 3,
            "intro": [
                "Northbridge College",
                "Department of Communication",
                "Faculty packet",
                "This faculty packet is how the section maintains student attendance records, grades, and other required records.",
                "Sources filed in this packet: attendance book, gradebook, and census.",
                "Excused meetings are stored apart from meetings the student attended.",
                "Combined register",
                "Leave every student on the register so the section history stays complete.",
            ],
            "course_prefix": "Course: ",
            "term_prefix": "Term: ",
            "delim": " | ",
            "columns": ["id", "name", "held", "attended", "excused", "mark", "cue"],
            "headers": [
                "Student ID",
                "Student name",
                "Sessions held",
                "Sessions attended",
                "Sessions excused",
                "Final mark",
                "Status",
            ],
            "footer": [
                "Attestation: the register above is the maintained section record.",
                "Instructor signature",
                "Records clerk signature",
            ],
        },
        {
            "kind": "split",
            "count": 4,
            "intro": [
                "Redcedar College",
                "South Hall records room",
                "Maintain student attendance records in the attendance part, grades in the grade part, and other required records in the census part.",
                "Sources: census, attendance book, and gradebook.",
                "Match each person by the student ID across the three parts.",
                "The three parts were pulled from the attendance book, the gradebook, and the census.",
            ],
            "course_prefix": "Course header ",
            "term_prefix": "Term label ",
            "delim": " :: ",
            "parts": [
                {
                    "title": "Census part, other required records",
                    "columns": ["name", "id", "cue"],
                    "headers": ["Student name", "Student ID", "Status"],
                },
                {
                    "title": "Attendance part, student attendance records",
                    "columns": ["id", "name", "held", "attended", "excused"],
                    "headers": [
                        "Student ID",
                        "Student name",
                        "Sessions held",
                        "Sessions attended",
                        "Sessions excused",
                    ],
                },
                {
                    "title": "Grade part, grades",
                    "columns": ["name", "mark", "id"],
                    "headers": ["Student name", "Final mark", "Student ID"],
                },
            ],
            "footer": ["File the three parts together as one maintained packet."],
        },
        {
            "kind": "split",
            "count": 2,
            "intro": [
                "Windmere College",
                "East campus communication office",
                "The office maintains grades, other required records, and student attendance records in the parts below.",
                "Sources: gradebook, census, and attendance book.",
                "Read every part before updating the section file.",
                "Parts were printed from the gradebook, the census, and the attendance book.",
            ],
            "course_prefix": "Register course ",
            "term_prefix": "Register term ",
            "delim": " // ",
            "parts": [
                {
                    "title": "Grade record",
                    "columns": ["id", "mark", "name"],
                    "headers": ["Student ID", "Final mark", "Student name"],
                },
                {
                    "title": "Census record, other required records",
                    "columns": ["cue", "name", "id"],
                    "headers": ["Status", "Student name", "Student ID"],
                },
                {
                    "title": "Attendance record",
                    "columns": ["attended", "excused", "held", "name", "id"],
                    "headers": [
                        "Sessions attended",
                        "Sessions excused",
                        "Sessions held",
                        "Student name",
                        "Student ID",
                    ],
                },
            ],
            "footer": ["Return the packet to the section folder when filing is finished."],
        },
        {
            "kind": "table",
            "count": 5,
            "intro": [
                "Stonecroft College",
                "Registrar window copy",
                "Use this roll to maintain student attendance records, grades, and other required records.",
                "Sources bound into this roll: attendance book, gradebook, and census.",
                "One line is one student.",
                "Keep the roll with the section folder after the term ends.",
            ],
            "course_prefix": "Section course ",
            "term_prefix": "Section term ",
            "delim": " <> ",
            "columns": ["cue", "name", "mark", "attended", "excused", "held", "id"],
            "headers": [
                "Status",
                "Student name",
                "Final mark",
                "Sessions attended",
                "Sessions excused",
                "Sessions held",
                "Student ID",
            ],
            "footer": ["End of registrar copy."],
        },
        {
            "kind": "blocks",
            "count": 3,
            "intro": [
                "Lowater College",
                "West annex card file",
                "Card file for faculty who maintain student attendance records, grades, and other required records.",
                "Sources copied onto cards: attendance book, gradebook, and census.",
                "One card is one student.",
                "Store the cards in the section folder.",
            ],
            "course_prefix": "Course ",
            "term_prefix": "Term ",
            "rule": "Card",
            "fields": [
                ("name", "Student name"),
                ("id", "Student ID"),
                ("cue", "Status"),
                ("mark", "Final mark"),
                ("held", "Sessions held"),
                ("attended", "Sessions attended"),
                ("excused", "Sessions excused"),
            ],
            "footer": ["End of card file."],
        },
        {
            "kind": "split",
            "count": 4,
            "intro": [
                "Brightmere College",
                "Term closeout desk",
                "Closeout staff maintain student attendance records, grades, and other required records from the parts below.",
                "Sources for closeout: attendance book, gradebook, and census.",
                "Match the same student ID in each part.",
                "The parts come from the attendance book, the gradebook, and the census.",
            ],
            "course_prefix": "Closeout course ",
            "term_prefix": "Closeout term ",
            "delim": " ; ",
            "parts": [
                {
                    "title": "Attendance record",
                    "columns": ["name", "attended", "id", "excused", "held"],
                    "headers": [
                        "Student name",
                        "Sessions attended",
                        "Student ID",
                        "Sessions excused",
                        "Sessions held",
                    ],
                },
                {
                    "title": "Grade record",
                    "columns": ["mark", "name", "id"],
                    "headers": ["Final mark", "Student name", "Student ID"],
                },
                {
                    "title": "Census record, other required records",
                    "columns": ["id", "cue", "name"],
                    "headers": ["Student ID", "Status", "Student name"],
                },
            ],
            "footer": ["Closeout packet complete."],
        },
        {
            "kind": "table",
            "count": 2,
            "intro": [
                "Kestrel College",
                "College of Arts records clerk",
                "The clerk files this copy after faculty maintain student attendance records, grades, and other required records.",
                "Sources behind this copy: attendance book, gradebook, and census.",
                "Each line of the table is one student.",
                "File this copy in the section folder.",
            ],
            "course_prefix": "Clerk course ",
            "term_prefix": "Clerk term ",
            "delim": " ~ ",
            "columns": ["held", "id", "cue", "excused", "name", "mark", "attended"],
            "headers": [
                "Sessions held",
                "Student ID",
                "Status",
                "Sessions excused",
                "Student name",
                "Final mark",
                "Sessions attended",
            ],
            "footer": ["End of clerk copy."],
        },
        {
            "kind": "blocks",
            "count": 5,
            "intro": [
                "Ironwood College",
                "Department file checklist",
                "Work down the checklist to maintain student attendance records, grades, and other required records.",
                "Sources checked on this list: attendance book, gradebook, and census.",
                "Complete it at the end of the term and leave it in the section folder.",
                "Do not open a second checklist if one is already in the folder.",
            ],
            "course_prefix": "Checklist course ",
            "term_prefix": "Checklist term ",
            "rule": "Student entry",
            "tick": "[x] ",
            "fields": [
                ("id", "Campus ID"),
                ("name", "Full name"),
                ("held", "Class sessions held"),
                ("mark", "Final mark"),
                ("attended", "Sessions present"),
                ("excused", "Sessions excused"),
                ("cue", "Census standing"),
            ],
            "footer": ["Checklist complete."],
        },
        {
            "kind": "table",
            "count": 3,
            "intro": [
                "Silverpine College",
                "Bound ledger page",
                "This ledger is where faculty maintain student attendance records, grades, and other required records.",
                "Sources posted to the ledger: attendance book, gradebook, and census.",
                "Rows follow the column headings.",
                "The ledger stays in the records cage with the section folder.",
            ],
            "course_prefix": "Ledger course ",
            "term_prefix": "Ledger term ",
            "delim": " && ",
            "columns": ["mark", "excused", "name", "attended", "id", "cue", "held"],
            "headers": [
                "Final mark",
                "Sessions excused",
                "Student name",
                "Sessions attended",
                "Student ID",
                "Status",
                "Sessions held",
            ],
            "footer": ["End of ledger page."],
        },
        {
            "kind": "blocks",
            "count": 4,
            "intro": [
                "Dunwick College",
                "Student information screen print",
                "The screen print is kept to maintain student attendance records, grades, and other required records.",
                "Sources shown on the screen: attendance book, gradebook, and census.",
                "Each block is one student.",
                "Keep the print with the section folder.",
            ],
            "course_prefix": "Screen course ",
            "term_prefix": "Screen term ",
            "rule": "Screen block",
            "fields": [
                ("cue", "Roll standing"),
                ("mark", "Final score"),
                ("excused", "Excused tally"),
                ("attended", "Present tally"),
                ("held", "Meetings held"),
                ("name", "Name on roll"),
                ("id", "ID on roll"),
            ],
            "footer": ["End of screen print."],
        },
    ]


def iter_prose(spec):
    for line in spec["intro"]:
        yield line
    for line in spec["footer"]:
        yield line
    for key in ("course_prefix", "term_prefix", "delim", "rule", "tick"):
        if key in spec:
            yield spec[key]
    if spec["kind"] == "table":
        for header in spec["headers"]:
            yield header
    elif spec["kind"] == "split":
        for part in spec["parts"]:
            yield part["title"]
            for header in part["headers"]:
                yield header
    elif spec["kind"] == "blocks":
        for _key, label in spec["fields"]:
            yield label


def covered_keys(spec):
    if spec["kind"] == "table":
        if len(spec["headers"]) != len(spec["columns"]):
            return None
        return set(spec["columns"])
    if spec["kind"] == "split":
        got = set()
        for part in spec["parts"]:
            if len(part["headers"]) != len(part["columns"]):
                return None
            if "id" not in part["columns"] or "name" not in part["columns"]:
                return None
            got.update(part["columns"])
        return got
    if spec["kind"] == "blocks":
        return {key for key, _label in spec["fields"]}
    return None


def validate_specs(all_specs):
    if len(all_specs) < 2:
        die("need several layouts")
    for spec in all_specs:
        keys = covered_keys(spec)
        if keys != set(FIELD_KEYS):
            die("layout misses a field")
        if spec["count"] < 2:
            die("row needs both census statuses")
        for line in iter_prose(spec):
            if not prose_ok(line):
                die("prose clashes with a fact cue or a digit")


def wording_of(text):
    chars = []
    in_digits = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                chars.append("0")
                in_digits = True
        else:
            in_digits = False
            chars.append(ch)
    return " ".join("".join(chars).split())


def soft_of(text):
    return " ".join(text.lower().split())


def state_facts(text, course, term, students):
    if not has_phrase(text, course) or not has_phrase(text, term):
        die("course or term missing")
    if not course.strip() or not term.strip():
        die("empty string fact")
    for student in students:
        if not student["student_id"].strip() or not student["name"].strip():
            die("empty string fact")
        if not has_phrase(text, student["student_id"]):
            die("id missing")
        if not has_phrase(text, student["name"]):
            die("name missing")
        if not has_phrase(text, student["cue"]):
            die("status cue missing")
        if not has_token(text, str(student["sessions_held"])):
            die("held missing")
        if not has_token(text, str(student["sessions_attended"])):
            die("attended missing")
        if not has_token(text, str(student["sessions_excused"])):
            die("excused missing")
        if not has_mark(text, student["mark_text"]):
            die("mark missing")


def dump_line(row_id, text, course, term, students):
    facts_students = []
    replacements = []
    for i, student in enumerate(students):
        placeholder = f"__M{i}__"
        facts_students.append(
            {
                "student_id": student["student_id"],
                "name": student["name"],
                "sessions_held": student["sessions_held"],
                "sessions_attended": student["sessions_attended"],
                "sessions_excused": student["sessions_excused"],
                "final_mark": placeholder,
                "withdrew": student["withdrew"],
            }
        )
        replacements.append((f'"{placeholder}"', student["mark_text"]))
    obj = {
        "id": row_id,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {"course": course, "term": term, "students": facts_students},
    }
    raw = json.dumps(obj, ensure_ascii=True, separators=(", ", ": "))
    for placeholder, mark_text in replacements:
        needle = f'"final_mark": {placeholder}'
        if needle not in raw:
            die("mark placeholder missing")
        raw = raw.replace(placeholder, mark_text, 1)
        if f'"final_mark": {mark_text}, ' not in raw:
            die("mark json mismatch")
    if "__M" in raw or "expected" in json.loads(raw):
        die("bad row")
    loaded = json.loads(raw)
    if loaded["input"] != text or loaded["sample_no"] != SAMPLE_NO:
        die("round trip failed")
    if list(loaded.keys()) != ["id", "sample_no", "input", "facts"]:
        die("row keys")
    facts = loaded["facts"]
    if list(facts.keys()) != ["course", "term", "students"]:
        die("fact keys")
    if facts["course"] != course or facts["term"] != term:
        die("fact strings")
    if len(facts["students"]) != len(students):
        die("student count")
    for got, student in zip(facts["students"], students):
        if list(got.keys()) != [
            "student_id",
            "name",
            "sessions_held",
            "sessions_attended",
            "sessions_excused",
            "final_mark",
            "withdrew",
        ]:
            die("student keys")
        if got["student_id"] != student["student_id"] or got["name"] != student["name"]:
            die("student strings")
        if got["sessions_held"] != student["sessions_held"]:
            die("held json")
        if got["sessions_attended"] != student["sessions_attended"]:
            die("attended json")
        if got["sessions_excused"] != student["sessions_excused"]:
            die("excused json")
        if got["withdrew"] != student["withdrew"]:
            die("withdrew json")
        if not isinstance(got["sessions_held"], int):
            die("held type")
        if not isinstance(got["final_mark"], (int, float)):
            die("mark type")
    return raw


def build_line(seed, index, all_specs):
    spec = all_specs[index % len(all_specs)]
    course = COURSES[(index + nat(seed, f"{index}:course")) % len(COURSES)]
    term = TERMS[(index + nat(seed, f"{index}:term")) % len(TERMS)]
    held = HELD[(index + nat(seed, f"{index}:held")) % len(HELD)]
    students = build_students(seed, index, spec["count"], held)
    text = render(spec, course, term, students)
    state_facts(text, course, term, students)
    row_id = f"v-t668-{index:02d}"
    if not id_ok(row_id):
        die("id shape")
    raw = dump_line(row_id, text, course, term, students)
    withdrews = {student["withdrew"] for student in students}
    return raw, soft_of(text), wording_of(text), withdrews, row_id


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 1:
        die("per-task")
    all_specs = specs()
    validate_specs(all_specs)
    lines = []
    soft_seen = set()
    word_counts = {}
    id_seen = set()
    withdrews = set()
    for index in range(args.per_task):
        raw, soft, wording, row_withdrews, row_id = build_line(args.seed, index, all_specs)
        if soft in soft_seen or row_id in id_seen:
            die("duplicate row")
        soft_seen.add(soft)
        id_seen.add(row_id)
        word_counts[wording] = word_counts.get(wording, 0) + 1
        withdrews.update(row_withdrews)
        lines.append(raw)
    if not {"yes", "no"} <= withdrews:
        die("enum coverage")
    if max(word_counts.values()) > args.per_task / 2:
        die("wording variety")
    for raw in lines:
        sys.stdout.write(raw + "\n")


if __name__ == "__main__":
    main()
