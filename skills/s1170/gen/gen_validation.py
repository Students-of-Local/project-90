#!/usr/bin/env python3
"""Blind checks for preparing and issuing office work schedules."""

import argparse
import datetime
import hashlib
import json
import sys

SAMPLE_NO = 1170

FIRST = [
    "Helen", "Marcus", "Owen", "Rosa", "Felix", "Naomi", "Calvin", "Ida",
    "Edith", "Simon", "Nora", "Lila", "Hugh", "Petra", "Miles", "Celia",
    "Grant", "Willa", "Jonas", "Ada", "Theo", "Maren", "Seth", "Ines",
    "Pablo", "Colin", "Leah", "Ivan", "Ruth", "Nils",
]
LAST = [
    "Cho", "Hale", "Blake", "Klein", "Dunn", "Park", "Ortiz", "Harlow",
    "Crowe", "Pell", "Voss", "Brennan", "Sato", "Lang", "Moss", "Ibarra",
    "Adler", "Brooks", "Keller", "Costa", "Doyle", "Frost", "Berg", "Shah",
    "Walsh", "Quincy", "Holm", "Ng", "Ellison", "Drake",
]
DUTIES = [
    "Quarterly invoice filing",
    "Mail sorting",
    "Visitor log update",
    "Supply closet count",
    "Records box labeling",
    "Front desk coverage",
    "Purchase order coding",
    "Archive box retrieval",
    "Timesheet collection",
    "Conference room setup",
    "Badge access audit",
    "Vendor file update",
    "Copy room restock",
    "Travel voucher check",
    "Phone roster refresh",
    "Shred bin processing",
    "Key cabinet inventory",
    "Lobby directory edit",
    "Fax queue clearance",
    "Payroll packet assembly",
    "Petty cash count",
    "Meeting minutes typing",
    "Badge renewal processing",
    "Outgoing courier prep",
    "Policy binder refresh",
    "Client intake form review",
    "Data entry backlog",
    "Voicemail triage",
    "Contract renewal tracking",
    "Printer toner restock",
    "Filing cabinet purge",
    "Holiday coverage chart",
    "Onboarding packet assembly",
    "Customer letter mailing",
]
OFFICES = [
    "Licensing window",
    "Benefits desk",
    "Registrar counter",
    "Claims clerical pool",
    "Procurement admin desk",
    "Credentialing admin desk",
    "Hearing clerk desk",
    "Switchboard admin desk",
]
PLACES = [
    "North Annex",
    "West Clerical Hall",
    "South Hall",
    "East Window",
    "Civic Counter",
    "Harbor Counter",
]
SHIFTS = ["morning", "afternoon", "evening", "full_day"]
PRIORITIES = ["high", "normal", "low"]
SHIFT_CUES = {
    "morning": ["morning shift", "AM shift"],
    "afternoon": ["afternoon shift", "PM shift"],
    "evening": ["evening shift"],
    "full_day": ["full day", "all day"],
}
PRIORITY_CUES = {
    "high": ["high priority", "urgent"],
    "normal": ["normal priority", "standard"],
    "low": ["low priority"],
}
COUNTS = [3, 4, 2, 5, 3, 6, 2, 4, 3, 5]


class Rng:
    def __init__(self, seed, n):
        self.seed = str(seed)
        self.n = n
        self.c = 0

    def _block(self):
        if self.c == 0:
            raw = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        else:
            raw = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return raw

    def int(self, modulus):
        return int.from_bytes(self._block()[:8], "big") % modulus

    def pick(self, seq):
        return seq[self.int(len(seq))]

    def sample(self, seq, k):
        pool = list(seq)
        chosen = []
        for _ in range(k):
            chosen.append(pool.pop(self.int(len(pool))))
        return chosen


def iso(year, month, day):
    return datetime.date(year, month, day).isoformat()


def pick_deadline(rng, row_index, item_index):
    forced = {
        (0, 0): (2026, 2, 28),
        (1, 0): (2026, 12, 31),
        (2, 0): (2026, 1, 1),
        (3, 1): (2026, 4, 30),
    }
    key = (row_index % 10, item_index)
    if key in forced:
        year, month, day = forced[key]
        return iso(year, month, day)
    month = 1 + rng.int(12)
    day = 1 + rng.int(28)
    return iso(2026, month, day)


def pick_hours(rng, row_index, item_index, shift):
    if item_index == 0 and row_index % 10 == 0:
        return 1
    if item_index == 0 and row_index % 10 == 1:
        return 8
    if item_index == 0 and row_index % 10 == 9:
        return 10
    if shift == "full_day":
        return 6 + rng.int(4)
    if shift == "evening":
        return 2 + rng.int(3)
    return 2 + rng.int(5)


def build_assignments(rng, row_index):
    count = COUNTS[row_index % 10]
    people_needed = count - 1 if row_index % 10 == 4 else count
    firsts = rng.sample(FIRST, people_needed)
    lasts = rng.sample(LAST, people_needed)
    people = [f"{first} {last}" for first, last in zip(firsts, lasts)]
    duties = rng.sample(DUTIES, count)
    assignments = []
    for item_index in range(count):
        if row_index % 10 == 4 and item_index > 0:
            staff = people[item_index - 1]
        else:
            staff = people[item_index]
        shift = SHIFTS[(row_index + item_index) % 4]
        priority = PRIORITIES[(row_index * 3 + item_index) % 3]
        if item_index == 0 and row_index % 10 == 0:
            shift = "morning"
        hours = pick_hours(rng, row_index, item_index, shift)
        deadline = pick_deadline(rng, row_index, item_index)
        shift_cue = SHIFT_CUES[shift][row_index % len(SHIFT_CUES[shift])]
        priority_cue = PRIORITY_CUES[priority][(row_index + item_index) % len(PRIORITY_CUES[priority])]
        assignments.append({
            "staff_member": staff,
            "duty": duties[item_index],
            "shift": shift,
            "deadline": deadline,
            "hours": hours,
            "priority": priority,
            "shift_cue": shift_cue,
            "priority_cue": priority_cue,
        })
    if row_index % 10 == 6 and assignments:
        shared = assignments[0]["deadline"]
        for item in assignments[1:]:
            item["deadline"] = shared
    return assignments


def render_sheet(office, place, rows):
    lines = [
        f"{place} / {office}",
        "DUTY SHEET for office administrative staff",
        "The first-line supervisor prepared this work schedule and is issuing it with the duty assignments and deadlines below.",
        "Read each line as clerk, task, watch, span, due date, rank.",
        "",
    ]
    for row in rows:
        lines.append(
            f"{row['staff_member']} // {row['duty']} // {row['shift_cue']} // "
            f"{row['hours']} hours // {row['deadline']} // {row['priority_cue']}"
        )
    lines.extend([
        "",
        "Pin the sheet in the clerical bay after issue. The coffee-fund sticky note is not part of this schedule.",
    ])
    return "\n".join(lines)


def render_semicolon(office, place, rows):
    lines = [
        "ROSTER EXPORT",
        f"Site {place}. Desk {office}.",
        "Prepared work schedule, issued to office administrative staff. Duty assignments carry their deadlines in the first field.",
        "Field order: due date; rank; span; watch; task; clerk.",
        "",
    ]
    for row in rows:
        lines.append(
            f"{row['deadline']}; {row['priority_cue']}; {row['hours']} hours; "
            f"{row['shift_cue']}; {row['duty']}; {row['staff_member']}"
        )
    lines.extend([
        "",
        "Load the export into the weekly binder. A smudged margin note about the lost stapler is not a duty assignment.",
    ])
    return "\n".join(lines)


def render_cards(office, place, rows):
    letters = "ABCDEFGH"
    blocks = [
        f"DUTY CARDS kept at {place}",
        f"Unit: {office}",
        "These cards were prepared so the supervisor can issue the work schedule, the deadlines and the duty assignments to office administrative staff.",
        "",
    ]
    for index, row in enumerate(rows):
        blocks.extend([
            f"Card {letters[index]}",
            f"Finish by ...... {row['deadline']}",
            f"Rank mark ...... {row['priority_cue']}",
            f"Booked span .... {row['hours']} hours",
            f"Watch window ... {row['shift_cue']}",
            f"Task title ..... {row['duty']}",
            f"Clerk .......... {row['staff_member']}",
            "",
        ])
    blocks.append("Hand the cards out when the schedule is issued. Skip the doodle on the envelope flap.")
    return "\n".join(blocks)


def render_calendar(office, place, rows):
    lines = [
        f"POSTED CALENDAR at {place}",
        f"Pool: {office}",
        "This is the work schedule prepared for office administrative staff and issued with one duty assignment per block. Each block states its deadline.",
        "",
    ]
    for row in rows:
        lines.extend([
            f"<< {row['deadline']} >>",
            f"Watch listed as {row['shift_cue']}",
            f"Clerk on the block: {row['staff_member']}",
            f"Task on the block: {row['duty']}",
            f"Rank on the block: {row['priority_cue']}",
            f"Length booked: {row['hours']} hours",
            "",
        ])
    lines.append("Leave the calendar on the counter after issue. The plant-watering reminder is not on this schedule.")
    return "\n".join(lines)


def render_orders(office, place, rows):
    letters = "ABCDEFGH"
    parts = [
        "INTERNAL WORK ORDER PACKET",
        f"Held at {place} for {office}.",
        "Packet prepared so the first-line supervisor can issue the work schedule, deadlines and duty assignments for office administrative staff.",
        "",
    ]
    for index, row in enumerate(rows):
        parts.extend([
            f"---- order {letters[index]} ----",
            f"Perform {row['duty']}",
            f"Assign the clerk {row['staff_member']}",
            f"Coverage is {row['shift_cue']}",
            f"Finish no later than {row['deadline']}",
            f"Allow {row['hours']} hours",
            f"Treat the order as {row['priority_cue']}",
            "",
        ])
    parts.append("After signature, post the packet as the issued schedule. The crossed-out supply joke stays off the roster.")
    return "\n".join(parts)


def render_minutes(office, place, rows):
    letters = "ABCDEFGH"
    lines = [
        f"MINUTES from the scheduling meeting at {place}",
        f"Group: office administrative staff, {office}",
        "The supervisor prepared the work schedule during the meeting and issued the duty assignments before adjournment. Deadlines were read into the record.",
        "",
    ]
    for index, row in enumerate(rows):
        lines.append(
            f"Motion {letters[index]} records {row['staff_member']} for {row['duty']}, "
            f"watch {row['shift_cue']}, finish {row['deadline']}, "
            f"set aside {row['hours']} hours, rank {row['priority_cue']}."
        )
    lines.extend([
        "",
        "These minutes are the issued schedule. A side remark about the noisy radiator is not a duty assignment.",
    ])
    return "\n".join(lines)


def render_board(office, place, rows):
    lines = [
        f"WHITEBOARD TRANSCRIPT, {place}",
        f"Board belongs to {office}.",
        "Copied after the supervisor prepared and issued the work schedule for office administrative staff.",
        "Each stroke reads rank, span, due date, watch, clerk, task.",
        "",
    ]
    for row in rows:
        lines.append(
            f"{row['priority_cue']} / {row['hours']} hours / {row['deadline']} / "
            f"{row['shift_cue']} / {row['staff_member']} / {row['duty']}"
        )
    lines.extend([
        "",
        "The erased corner mentioned a birthday cake and is not part of the duty assignments.",
    ])
    return "\n".join(lines)


def render_memo(office, place, rows):
    lines = [
        "MEMORANDUM",
        f"To: office administrative staff at {office}",
        f"From: first-line supervisor, {place}",
        "Subject: work schedule issued with deadlines and duty assignments",
        "",
        "I prepared the schedule in this memo and I am issuing it now. Each duty assignment names its deadline.",
        "",
    ]
    for row in rows:
        lines.append(
            f"Deadline {row['deadline']}. Rank {row['priority_cue']}. "
            f"{row['hours']} hours. Watch {row['shift_cue']}. "
            f"Task {row['duty']}. Clerk {row['staff_member']}."
        )
        lines.append("")
    lines.append("Initial the break-room copy. The joke about the missing mug is not a duty assignment.")
    return "\n".join(lines)


def render_checklist(office, place, rows):
    lines = [
        f"ISSUE CHECKLIST for {office}",
        f"Location {place}.",
        "Step A. Prepare the work schedule for office administrative staff.",
        "Step B. Issue the duty assignments and the deadlines on this list.",
        "Step C. File the checklist in the weekly binder.",
        "",
    ]
    for row in rows:
        lines.append(
            f"[ ] {row['duty']} :: {row['deadline']} :: {row['staff_member']} :: "
            f"{row['shift_cue']} :: {row['priority_cue']} :: {row['hours']} hours"
        )
    lines.extend([
        "",
        "A blank box only means the clerk has not initialed. The lines above are still the issued schedule.",
    ])
    return "\n".join(lines)


def render_ledger(office, place, rows):
    letters = "abcdefgh"
    lines = [
        "ASSIGNMENT LEDGER",
        f"Office pool {office}, kept at {place}.",
        "Use this ledger to prepare the work schedule and to issue duty assignments and deadlines to office administrative staff.",
        "",
    ]
    for index, row in enumerate(rows):
        lines.extend([
            f"* entry {letters[index]}",
            f"    task = {row['duty']}",
            f"    clerk = {row['staff_member']}",
            f"    watch = {row['shift_cue']}",
            f"    due = {row['deadline']}",
            f"    rank = {row['priority_cue']}",
            f"    span = {row['hours']} hours",
        ])
    lines.extend([
        "",
        "The ledger replaces yesterday's scrap notes. A penciled arrow about the window shade is not a duty assignment.",
    ])
    return "\n".join(lines)


RENDERERS = [
    render_sheet,
    render_semicolon,
    render_cards,
    render_calendar,
    render_orders,
    render_minutes,
    render_board,
    render_memo,
    render_checklist,
    render_ledger,
]


def word_bounded(text, phrase, ignore_case):
    haystack = text.lower() if ignore_case else text
    needle = phrase.lower() if ignore_case else phrase
    start = 0
    while True:
        found = haystack.find(needle, start)
        if found < 0:
            return False
        before = haystack[found - 1] if found else " "
        after_at = found + len(needle)
        after = haystack[after_at] if after_at < len(haystack) else " "
        if not (before.isalnum() or before == "_") and not (after.isalnum() or after == "_"):
            return True
        start = found + 1


def number_bounded(text, value):
    token = str(value)
    start = 0
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        before = text[found - 1] if found else " "
        after_at = found + len(token)
        after = text[after_at] if after_at < len(text) else " "
        if before.isdigit() or after.isdigit() or before in "-\u2212":
            start = found + 1
            continue
        return True


def assert_stated(text, rows):
    for row in rows:
        if not word_bounded(text, row["staff_member"], False):
            raise SystemExit(1)
        if not word_bounded(text, row["duty"], False):
            raise SystemExit(1)
        if not word_bounded(text, row["deadline"], False):
            raise SystemExit(1)
        if not word_bounded(text, row["shift_cue"], True):
            raise SystemExit(1)
        if not word_bounded(text, row["priority_cue"], True):
            raise SystemExit(1)
        if not number_bounded(text, row["hours"]):
            raise SystemExit(1)


def row_id(seed, index):
    tag = hashlib.sha256(f"{seed}-{index}".encode()).hexdigest()[:4]
    return f"v-t1170-{tag}-{index:02d}"


def build_row(seed, index):
    rng = Rng(seed, index)
    office = rng.pick(OFFICES)
    place = rng.pick(PLACES)
    assignments = build_assignments(rng, index)
    text = RENDERERS[index % 10](office, place, assignments)
    assert_stated(text, assignments)
    facts = {
        "assignments": [
            {
                "staff_member": item["staff_member"],
                "duty": item["duty"],
                "shift": item["shift"],
                "deadline": item["deadline"],
                "hours": item["hours"],
                "priority": item["priority"],
            }
            for item in assignments
        ]
    }
    return {
        "id": row_id(seed, index),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        row = build_row(args.seed, index)
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
