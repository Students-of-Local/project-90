#!/usr/bin/env python3
"""Blind validation cases: assign residence-hall rooms to a waiting list."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 944

FEMALE_FIRST = [
    "Maya", "Lena", "Priya", "Zoe", "Hana", "Iris", "Mina", "Yara", "Dana", "Nora",
    "Leah", "Ruth", "Clara", "Elena", "Sofia", "Ines", "Maren", "Talia", "Willa", "Greta",
    "Helen", "June", "Adele", "Petra", "Nadine", "Lila",
]
MALE_FIRST = [
    "Omar", "Eli", "Noah", "Leo", "Ravi", "Caleb", "Jonah", "Felix", "Hugo", "Ivan",
    "Marco", "Nolan", "Oscar", "Paulo", "Ruben", "Seth", "Tomas", "Victor", "Wesley", "Andre",
    "Miles", "Silas", "Grant", "Cole", "Ellis",
]
LASTS = [
    "Ortiz", "Park", "Reyes", "Bell", "Cruz", "Haddad", "Novak", "Nair", "Hart", "Lowe",
    "Stone", "Kim", "Adler", "Brooks", "Cho", "Dalton", "Eng", "Frost", "Gupta", "Hahn",
    "Ibarra", "Kline", "Lang", "Moss", "Okada", "Perez", "Quill", "Shah", "Tran", "Ulrich",
    "Voss", "Walsh", "Yates", "Keene", "Holtz",
]
HALLS = [
    "Cedar Hall", "Linden House", "Quarry Court", "Maple Lodge", "Birch Annex",
    "Sycamore House", "Pine Court", "Alder Hall", "Rowan House", "Elm Lodge",
]
TERMS = [
    "opening weekend", "spring return", "winter check-in", "fall arrival", "summer session",
    "midyear move", "january intake", "march return", "august opening", "may turnover",
]
MARKS = ["ash", "bay", "cove", "dale", "fern", "glen", "hill", "isle", "jade", "knoll"]
LETTERS = "ABCDEFGHJKLNPQRSTUVWXYZ"
WING_CUES = {
    "female": ["Women's Wing", "Women's Floor"],
    "male": ["Men's Wing", "Men's Floor"],
}
TYPE_CUES = {
    "accessible": ["accessible", "ADA"],
    "standard": ["standard", "regular"],
}
GENDER_CUES = {"female": ["Female", "F"], "male": ["Male", "M"]}
ACC_CUES = {
    "required": ["accessible room required", "accommodation approved"],
    "not_required": ["no accommodation"],
}
# Room tuple: wing, room_type, beds, filled. Student tuple: gender, accessibility.
# Each pattern is a full placement: wing, build, and open beds all bind, and someone stays unhoused.
SCENARIOS = [
    (
        [("female", "accessible", 2, 0), ("female", "standard", 2, 1),
         ("male", "standard", 2, 0), ("male", "accessible", 1, 0)],
        [("female", "not_required"), ("female", "required"), ("male", "not_required"),
         ("male", "required"), ("female", "not_required")],
    ),
    (
        [("female", "standard", 2, 2), ("female", "standard", 1, 0),
         ("male", "standard", 3, 3), ("male", "accessible", 2, 0),
         ("female", "accessible", 1, 1)],
        [("female", "not_required"), ("female", "not_required"), ("male", "required"),
         ("male", "not_required"), ("female", "required")],
    ),
    (
        [("male", "standard", 4, 1), ("female", "standard", 2, 0),
         ("female", "accessible", 1, 0), ("male", "accessible", 1, 1)],
        [("male", "not_required"), ("male", "not_required"), ("female", "required"),
         ("female", "not_required"), ("male", "not_required"), ("male", "not_required")],
    ),
    (
        [("male", "standard", 1, 0), ("female", "standard", 1, 0),
         ("male", "standard", 1, 0), ("female", "accessible", 2, 0),
         ("male", "accessible", 1, 0)],
        [("female", "not_required"), ("male", "required"), ("female", "required"),
         ("male", "not_required"), ("female", "not_required")],
    ),
    (
        [("female", "standard", 3, 2), ("female", "standard", 2, 2),
         ("male", "standard", 2, 1), ("male", "standard", 2, 2),
         ("female", "accessible", 2, 0), ("male", "accessible", 2, 2)],
        [("female", "not_required"), ("male", "not_required"), ("female", "required"),
         ("male", "required"), ("female", "not_required")],
    ),
    (
        [("female", "accessible", 1, 0), ("female", "accessible", 1, 0),
         ("female", "standard", 2, 0), ("male", "standard", 2, 1),
         ("male", "accessible", 1, 0)],
        [("female", "required"), ("female", "required"), ("female", "not_required"),
         ("male", "not_required"), ("female", "required"), ("male", "required")],
    ),
    (
        [("female", "accessible", 2, 0), ("female", "standard", 2, 0),
         ("male", "standard", 1, 0), ("male", "standard", 1, 1)],
        [("female", "required"), ("female", "required"), ("female", "not_required"),
         ("female", "not_required"), ("male", "not_required"), ("male", "not_required"),
         ("female", "required")],
    ),
    (
        [("male", "accessible", 2, 0), ("male", "standard", 2, 2),
         ("female", "standard", 3, 1), ("female", "accessible", 1, 0)],
        [("male", "not_required"), ("male", "required"), ("female", "not_required"),
         ("female", "not_required"), ("female", "required"), ("male", "required")],
    ),
    (
        [("female", "standard", 1, 0), ("female", "standard", 4, 0),
         ("male", "accessible", 1, 0), ("male", "standard", 3, 0)],
        [("female", "not_required"), ("female", "not_required"), ("male", "not_required"),
         ("male", "required"), ("female", "not_required"), ("female", "required")],
    ),
    (
        [("female", "standard", 2, 1), ("male", "standard", 2, 0),
         ("female", "accessible", 1, 0), ("male", "accessible", 1, 1)],
        [("female", "not_required"), ("male", "not_required"), ("female", "required"),
         ("male", "required"), ("female", "not_required")],
    ),
]


class Draw:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def digest(self):
        raw = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return raw

    def inte(self, lo, hi):
        span = hi - lo + 1
        value = int.from_bytes(self.digest()[:8], "big")
        return lo + value % span

    def pick(self, seq):
        return seq[self.inte(0, len(seq) - 1)]


def person(draw, pool, used):
    name = draw.pick(pool) + " " + draw.pick(LASTS)
    while name in used:
        name = name + " " + draw.pick(LASTS)
    used.append(name)
    return name


def room_label(draw, used):
    label = LETTERS[draw.inte(0, len(LETTERS) - 1)] + str(draw.inte(100, 999))
    while label in used:
        label = LETTERS[draw.inte(0, len(LETTERS) - 1)] + str(draw.inte(100, 999))
    used.append(label)
    return label


def style_handoff(hall, term, mark, rooms, students):
    lines = [
        f"Night desk handoff for {hall}, {term}, mark {mark}.",
        "The wing lead read the board from the top down. Keep that inventory order.",
        "Filled counts beds already taken by returning residents.",
        "Blotter note: do not lend the master key.",
        "These room lines are every room on the board.",
        "Room board",
    ]
    for r in rooms:
        lines.append(
            f"{r['wing_cue']}: {r['room']} is {r['type_cue']}, with {r['beds']} beds and {r['filled']} filled."
        )
    lines.append("Waiting students, first in line at the top. These are everyone still waiting.")
    for s in students:
        lines.append(f"{s['name']} marked {s['gender_cue']}. Note says {s['acc_cue']}.")
    lines.append("West stair light is out. Facilities already has the call.")
    return "\n".join(lines)


def style_clipboard(hall, term, mark, rooms, students):
    lines = [
        f"Move-in clipboard for {hall}, {term}, mark {mark}.",
        "Arrival cards were stacked in waiting-list order. Do not reshuffle them.",
        "A filled count is beds returners already occupy.",
        "The top clip is bent.",
        "These cards are every student still waiting for a key.",
        "Arrival cards",
    ]
    for s in students:
        lines.append(
            f"Housing note {s['acc_cue']}. Legal name {s['name']}. Form sex {s['gender_cue']}."
        )
    lines.append("Inventory taped to the back, top line first. These envelopes are the whole hall.")
    for r in rooms:
        lines.append(
            f"{r['room']} ; {r['type_cue']} ; {r['filled']} filled ; {r['beds']} beds ; {r['wing_cue']}"
        )
    lines.append("Spare fobs sit in the red tin.")
    return "\n".join(lines)


def style_email(hall, term, mark, rooms, students):
    lines = [
        "From: Hall director",
        f"To: Duty staff at {hall}",
        f"Subject: {term} sheets, mark {mark}",
        "House the queue from the printed inventory below. The print order is the inventory order.",
        "Filled is the count of beds returning residents already hold.",
        "Sent from the hall office laptop.",
        "The lines that follow are the whole room inventory.",
    ]
    for r in rooms:
        lines.append(
            f"Build {r['type_cue']} for {r['room']} on {r['wing_cue']}. Count {r['beds']} beds, of them {r['filled']} filled."
        )
    lines.append("Students still without a key, in waiting-list order. This is the whole queue.")
    for s in students:
        lines.append(f"Sex {s['gender_cue']}, then {s['acc_cue']}, name {s['name']}.")
    lines.append("Reply if a printed sheet is missing a line.")
    return "\n".join(lines)


def style_board(hall, term, mark, rooms, students):
    lines = [
        f"Whiteboard transcript for {hall}, {term}, mark {mark}.",
        "Rooms were written left to right. This copy keeps that inventory order.",
        "Filled means beds already taken by people who stayed.",
        "Green marker ran dry halfway down.",
        "Every room on the board is in the next block.",
    ]
    for r in rooms:
        lines.append(
            f"taken {r['filled']} filled, stock {r['beds']} beds, {r['wing_cue']}, build {r['type_cue']}, label {r['room']}"
        )
    lines.append("Queue columns are the housing note, the sex, then the name.")
    lines.append("Names stay in waiting-list order. Everyone waiting is listed.")
    for s in students:
        lines.append(f"{s['acc_cue']} / {s['gender_cue']} / {s['name']}")
    lines.append("The smudged corner was blank.")
    return "\n".join(lines)


def style_extract(hall, term, mark, rooms, students):
    lines = [
        f"Housing-system extract for {hall}, {term}, mark {mark}.",
        "Codebook: each inventory row is room code, wing designation, beds already filled, build, then total beds.",
        "In that codebook, filled is beds already taken by returning residents.",
        "Rows stay in inventory order and cover the whole hall.",
        "Pull was saved to the desk folder.",
    ]
    for r in rooms:
        lines.append(
            f"{r['room']}  {r['wing_cue']}  {r['filled']} filled  {r['type_cue']}  {r['beds']} beds"
        )
    lines.append("Queue codebook: sex, housing note, then student name.")
    lines.append("Order is the waiting list, and it is complete.")
    for s in students:
        lines.append(f"{s['gender_cue']}  {s['acc_cue']}  {s['name']}")
    lines.append("Extract pulled after quiet hours.")
    return "\n".join(lines)


def style_memos(hall, term, mark, rooms, students):
    lines = [
        f"Census and request packet for {hall}, {term}, mark {mark}.",
        "Memo one is the quiet-hours census. Rooms follow the inventory binder, top to bottom.",
        "Returners are the beds already filled.",
        "The request memo is on yellow paper.",
        "This census is the full inventory.",
    ]
    for r in rooms:
        lines.append(
            f"{r['wing_cue']} / {r['type_cue']} / {r['room']} / returners {r['filled']} filled / capacity {r['beds']} beds"
        )
    lines.append("Memo two is the request slips, stapled in waiting-list order.")
    lines.append("Every waiting student has a slip.")
    for s in students:
        lines.append(f"Slip for {s['name']}: sex {s['gender_cue']}; office wrote {s['acc_cue']}.")
    lines.append("Slips were stapled before the desk opened.")
    return "\n".join(lines)


def style_minutes(hall, term, mark, rooms, students):
    lines = [
        f"Floor meeting minutes for {hall}, {term}, mark {mark}.",
        "Staff walked the inventory in printed order, then went through the queue.",
        "Returners means beds already taken.",
        "Someone left the window open.",
        "The room list ends with this block.",
    ]
    for r in rooms:
        lines.append(
            f"Type {r['type_cue']}. {r['wing_cue']}. Returners {r['filled']} filled. Label {r['room']}. Capacity {r['beds']} beds."
        )
    lines.append("Queue discussed. The first speaker is the first student.")
    lines.append("The queue ends with the last line of this block.")
    for s in students:
        lines.append(f"Sex {s['gender_cue']}. {s['name']} has the note {s['acc_cue']}.")
    lines.append("Minutes stop there. The kettle was left on.")
    return "\n".join(lines)


def style_keys(hall, term, mark, rooms, students):
    lines = [
        f"Key drawer index for {hall}, {term}, mark {mark}.",
        "Envelopes are clipped in inventory order. Pull one only for a student you are housing.",
        "Filled is how many beds returning residents already keep.",
        "The drawer sticks on the left side.",
        "The envelope block is the entire inventory.",
    ]
    for r in rooms:
        lines.append(
            f"Envelope {r['room']}: {r['beds']} beds, {r['filled']} filled, {r['type_cue']}, {r['wing_cue']}."
        )
    lines.append("Students without keys, waiting-list order. Later pages add no student.")
    for s in students:
        lines.append(f"{s['gender_cue']} student {s['name']}. Accommodation line: {s['acc_cue']}.")
    lines.append("Loose key rings were put back in the tin.")
    return "\n".join(lines)


def style_binder(hall, term, mark, rooms, students):
    lines = [
        f"Opening weekend binder for {hall}, {term}, mark {mark}.",
        "Section 1 is the room inventory in order. Section 2 is the waiting list in order.",
        "Filled counts beds already taken before opening.",
        "The tab was torn and taped.",
        "Section 1",
    ]
    for r in rooms:
        lines.append(
            f"Room code {r['room']}; {r['filled']} filled; {r['wing_cue']}; {r['beds']} beds; build {r['type_cue']}."
        )
    lines.append("Section 2. These lines are every student who still needs a room.")
    for s in students:
        lines.append(f"Accommodation {s['acc_cue']}. Name {s['name']}. Sex {s['gender_cue']}.")
    lines.append("A gray hoodie and a couple of umbrellas are in lost and found.")
    return "\n".join(lines)


def style_log(hall, term, mark, rooms, students):
    lines = [
        f"Overnight desk log for {hall}, {term}, mark {mark}.",
        "Room entries were copied from the wing sheets and stay in inventory order.",
        "Already back means beds filled by returning residents.",
        "The radio was quiet.",
        "The room block is complete.",
    ]
    for r in rooms:
        lines.append(
            f"Wing sheet {r['wing_cue']}. Capacity {r['beds']} beds. Code {r['room']}. Build {r['type_cue']}. Already back: {r['filled']} filled."
        )
    lines.append("Student entries stay in waiting-list order and name everyone still to house.")
    for s in students:
        lines.append(f"Queue card {s['name']}. Office note {s['acc_cue']}. Sex listed {s['gender_cue']}.")
    lines.append("Coffee tin is empty. Quiet night otherwise.")
    return "\n".join(lines)


STYLES = [
    style_handoff, style_clipboard, style_email, style_board, style_extract,
    style_memos, style_minutes, style_keys, style_binder, style_log,
]


def build_case(draw, index):
    room_specs, student_specs = SCENARIOS[index % len(SCENARIOS)]
    used_labels = []
    rooms = []
    for wing, room_type, beds, filled in room_specs:
        rooms.append({
            "room": room_label(draw, used_labels),
            "wing": wing,
            "room_type": room_type,
            "beds": beds,
            "filled": filled,
            "wing_cue": draw.pick(WING_CUES[wing]),
            "type_cue": draw.pick(TYPE_CUES[room_type]),
        })
    used_names = []
    students = []
    for gender, accessibility in student_specs:
        pool = FEMALE_FIRST if gender == "female" else MALE_FIRST
        students.append({
            "name": person(draw, pool, used_names),
            "gender": gender,
            "accessibility": accessibility,
            "gender_cue": draw.pick(GENDER_CUES[gender]),
            "acc_cue": draw.pick(ACC_CUES[accessibility]),
        })
    text = STYLES[index % len(STYLES)](
        HALLS[index % len(HALLS)],
        TERMS[index % len(TERMS)],
        MARKS[index % len(MARKS)],
        rooms,
        students,
    )
    facts = {
        "rooms": [
            {
                "room": r["room"],
                "wing": r["wing"],
                "room_type": r["room_type"],
                "beds": r["beds"],
                "filled": r["filled"],
            }
            for r in rooms
        ],
        "students": [
            {"name": s["name"], "gender": s["gender"], "accessibility": s["accessibility"]}
            for s in students
        ],
    }
    return {"id": f"v-t6983-{index:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def rows_for(seed, per_task):
    draw = Draw(seed)
    return [build_case(draw, index) for index in range(per_task)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in rows_for(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
