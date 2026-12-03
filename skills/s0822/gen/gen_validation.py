#!/usr/bin/env python3
"""Validation cases for scheduling MRI appointments."""
import argparse
import datetime
import hashlib
import json
import sys

SAMPLE_NO = 822

FIRST = [
    "Alden", "Bryn", "Cassia", "Dorian", "Elspeth", "Farren", "Gideon", "Honora",
    "Idris", "Jessamyn", "Keir", "Leona", "Merritt", "Nolan", "Odette", "Pax",
    "Quilla", "Rowan", "Soren", "Tamsin", "Uriel", "Wynn", "Yael", "Zora", "Helen",
]
LAST = [
    "Ashcombe", "Bellwether", "Cairn", "Dunlevy", "Eldridge", "Fallow", "Greystone",
    "Harrow", "Ives", "Jemison", "Lowell", "Merrick", "Northrop", "Oakley", "Pender",
    "Quill", "Redfern", "Tarrant", "Underwood", "Whitlow", "Zenner", "Colburn",
    "Drake", "Ellison", "Fisk",
]
SCANNERS = [
    "Pellam Open Scanner",
    "Sutter Wide-Bore Scanner",
    "Brice Head Scanner",
    "Holm Extremity Scanner",
    "Cantrel Cranial Scanner",
    "Dorne Cardiac Scanner",
    "Ashby Spine Scanner",
    "Morin Knee Scanner",
    "Keller Neuro Scanner",
    "Yardley Body Scanner",
]
RESEARCH = ["research subject", "study participant", "enrolled in the study"]
CLINICAL = ["clinical patient", "patient referral", "referred by"]
ROLES = {
    "research subject": "Face sheet classification: research subject.",
    "study participant": "Recruitment log: study participant.",
    "enrolled in the study": "Coordinator line: enrolled in the study.",
    "clinical patient": "Registration type: clinical patient.",
    "patient referral": "Source stamp: patient referral.",
    "referred by": "Routing: referred by the memory clinic.",
}
SCAN_LINES = [
    "Once the person is on the table the imaging run continues for {n} minutes without a break for coil changes.",
    "The protocol card lists an uninterrupted acquisition lasting {n} minutes from the first localizer through the last series.",
    "Table time on this order comes to {n} minutes counting the localizers and the diagnostic series together.",
    "Active gradient time after the landmark is set comes to {n} minutes on this order.",
    "From the first pulse through the last series the acquisition block lasts {n} minutes per the sequence card.",
    "The sequence card shows bore occupancy of {n} minutes for this examination alone.",
    "Imaging apart from room setup is entered as {n} minutes on the sequence card for this visit.",
    "Adding every series on the card gives {n} minutes of gradient time for this order.",
    "After the landmark is set the exam keeps the bore for {n} minutes before the table comes out.",
    "The sequence page totals {n} minutes of imaging once positioning is finished.",
]
PREP_LINES = [
    "Staff need quiet time to screen, change, and position the person, which consumes {n} minutes before the bore door closes.",
    "Getting the coil seated, checking the locker, and settling the person takes {n} minutes ahead of the first pulse.",
    "Metal screening, coil placement, and settling on the table are allotted {n} minutes prior to any table movement.",
    "The console lead set aside {n} minutes so the team can screen and landmark before imaging starts.",
    "Changing clothes, locking belongings, and placing the coil account for {n} minutes of lead time.",
    "A technologist must hold {n} minutes to open the suite and finish the safety questions.",
    "Pads, headphones, and the safety interview occupy {n} minutes before the first sequence is allowed to run.",
    "Screening, changing, and coil placement together fill {n} minutes before the first localizer.",
    "Before any sequence is started the team uses {n} minutes for the metal check and positioning.",
    "Ear protection, coil placement, and the metal check together require {n} minutes up front.",
]


class Bag:
    def __init__(self, seed, n):
        self.data = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.i = 0

    def nxt(self):
        if self.i >= len(self.data):
            self.data = hashlib.sha256(self.data).digest()
            self.i = 0
        value = self.data[self.i]
        self.i += 1
        return value

    def num(self, mod):
        if mod <= 1:
            return 0
        return ((self.nxt() << 8) | self.nxt()) % mod


def stamp(day, hour, minute):
    return datetime.datetime(day.year, day.month, day.day, hour, minute, 0)


def with_second(moment, second):
    return datetime.datetime(moment.year, moment.month, moment.day, moment.hour, moment.minute, second)


def zulu(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def profile(k, day):
    one = datetime.timedelta(days=1)
    if k == 0:
        return stamp(day, 8, 20), stamp(day, 12, 50), False, 75, 0
    if k == 1:
        return stamp(day, 13, 10), stamp(day, 16, 40), False, 25, 40
    if k == 2:
        return stamp(day, 22, 40), stamp(day + one, 2, 10), False, 95, 12
    if k == 3:
        return stamp(day, 0, 15), stamp(day, 4, 45), False, 50, 35
    if k == 4:
        return stamp(day, 9, 50), stamp(day, 15, 20), True, 50, 18
    if k == 5:
        return stamp(day, 11, 20), stamp(day, 11, 50), False, 60, 15
    if k == 6:
        return stamp(day, 7, 40), stamp(day, 12, 10), False, 1, 0
    if k == 7:
        return stamp(day, 6, 10), stamp(day, 18, 40), False, 180, 25
    if k == 8:
        return stamp(day, 23, 50), stamp(day + one, 3, 20), False, 40, 20
    return stamp(day, 16, 40), stamp(day, 21, 10), False, 55, 8


def safe_pair(start, end, ban):
    for _ in range(400):
        bad_date = False
        bad = False
        for moment in (start, end):
            if moment.month in ban or moment.day in ban:
                bad_date = True
                bad = True
            if moment.hour in ban or moment.minute in ban:
                bad = True
        if not bad and end > start:
            return start, end
        delta = datetime.timedelta(days=1) if bad_date or end <= start else datetime.timedelta(minutes=5)
        start = start + delta
        end = end + delta
    return start, end


def earlier_day(day, ban):
    req = day - datetime.timedelta(days=1)
    for _ in range(80):
        if req.month not in ban and req.day not in ban:
            return req
        req = req - datetime.timedelta(days=1)
    return req


def choose_name(bag, n, used):
    fi = bag.num(len(FIRST))
    li = bag.num(len(LAST))
    span = len(FIRST) * len(LAST)
    for step in range(span):
        name = "%s %s" % (FIRST[(fi + step) % len(FIRST)], LAST[(li + step * 3 + n) % len(LAST)])
        if name not in used:
            used.add(name)
            return name
    return "%s %s" % (FIRST[n % len(FIRST)], LAST[n % len(LAST)])


def choose_second(scan, prep):
    ban = {scan, prep}
    for second in (41, 53, 7, 19, 23):
        if second not in ban:
            return second
    return 59


def clock(bag, n):
    day = datetime.date(2026, 2, 2) + datetime.timedelta(days=bag.num(640))
    jit = bag.num(3) * 5
    start, end, shifted, scan, prep = profile(n % 10, day)
    second = choose_second(scan, prep)
    start = start + datetime.timedelta(minutes=jit)
    end = end + datetime.timedelta(minutes=jit)
    ban = {scan, prep, second}
    ban.discard(0)
    start, end = safe_pair(start, end, ban)
    req = earlier_day(start.date(), ban) if shifted else start.date()
    return with_second(start, second), with_second(end, second), req, scan, prep


def doc_email(p):
    return "\n".join([
        "CEDAR WING MRI DESK",
        "To the technologist posting the board.",
        "",
        "Please schedule an appointment. The request is still unplaced, and the bore chart has a gap.",
        "Person to place: %s." % p["name"],
        p["role"],
        "Day asked for: %s." % p["date"],
        "Earliest acceptable start: %s." % p["start"],
        "Latest acceptable finish: %s." % p["end"],
        p["scan_line"],
        p["prep_line"],
        "Bore to assign: %s." % p["scanner"],
        "Contrast is not on the order. The safety sheet is still blank. Put the appointment on the board when the bore is free.",
    ])


def doc_register(p):
    return "\n".join([
        "LOWER MAGNET HALL UNSCHEDULED REGISTER",
        "Use this row to schedule an appointment. Do not copy a cancelled hold onto the board.",
        "",
        "Bore reserved for the row: %s." % p["scanner"],
        p["prep_line"],
        p["scan_line"],
        "Latest the exam may finish: %s." % p["end"],
        "Earliest the exam may begin: %s." % p["start"],
        "Preferred day written on the slip: %s." % p["date"],
        p["role"],
        "Name on the armband line: %s." % p["name"],
        "The locker key is at the desk. No interpreter was requested. File the row once the appointment is posted.",
    ])


def doc_letter(p):
    return "\n".join([
        "NEUROLOGY CLINIC IMAGING ORDER",
        "Dictated for the magnet schedule.",
        "",
        "Please schedule an appointment and send the time back to the clinic.",
        p["role"],
        "I am sending %s." % p["name"],
        "Put the visit on %s." % p["scanner"],
        "The day they asked for is %s." % p["date"],
        p["prep_line"],
        p["scan_line"],
        "Do not start the visit before %s." % p["start"],
        "The visit has to be finished by %s." % p["end"],
        "The safety form will be signed at arrival. No contrast is requested.",
    ])


def doc_sheet(p):
    return "\n".join([
        "CONSOLE DAY SHEET",
        "Open hold. Schedule an appointment into the gap under the prior case.",
        "",
        "%s is the day written at the top of the slip." % p["date"],
        "%s is the only bore cleared for the order." % p["scanner"],
        "%s is the name on the wristband." % p["name"],
        p["role"],
        "The window opens at %s." % p["start"],
        p["scan_line"],
        "The window closes at %s." % p["end"],
        p["prep_line"],
        "The coil is already in the room. Leave the appointment penciled until the safety interview is done.",
    ])


def doc_phone(p):
    return "\n".join([
        "FRONT CONSOLE PHONE MEMO",
        "Call taken while the bore was running. Please schedule an appointment from the message.",
        "",
        "They asked for %s." % p["name"],
        "They named the bore %s." % p["scanner"],
        p["role"],
        p["prep_line"],
        "They can come on %s." % p["date"],
        "They must be done by %s." % p["end"],
        p["scan_line"],
        "They cannot arrive before %s." % p["start"],
        "No callback extension was left. The caller said the safety card is in the jacket.",
    ])


def doc_worksheet(p):
    return "\n".join([
        "VISIT WORKSHEET FOR THE MAGNET SUITE",
        "The appointment is not on the calendar yet. Schedule an appointment from this worksheet.",
        "",
        p["scan_line"],
        "Wristband: %s." % p["name"],
        "Finish no later than %s." % p["end"],
        p["role"],
        p["prep_line"],
        "Date on the request: %s." % p["date"],
        "Cleared bore: %s." % p["scanner"],
        "Do not open the window earlier than %s." % p["start"],
        "Headphones are in the cabinet. Contrast is not part of this visit.",
    ])


def doc_memo(p):
    return "\n".join([
        "CENTRAL SCHEDULING MEMORANDUM",
        "To the technologists on duty. Schedule an appointment for the hold described here.",
        "",
        "Window opens: %s." % p["start"],
        "Window closes: %s." % p["end"],
        "Bore named on the hold: %s." % p["scanner"],
        "Date requested: %s." % p["date"],
        "Name to print on the card: %s." % p["name"],
        p["scan_line"],
        p["role"],
        p["prep_line"],
        "Post the appointment on the daily board and leave the safety screen for the console lead.",
    ])


def doc_handoff(p):
    return "\n".join([
        "EVENING SHIFT HANDOFF",
        "The day shift left this unplaced. Schedule an appointment before leaving the suite.",
        "",
        p["prep_line"],
        p["role"],
        "Use %s." % p["scanner"],
        "The wristband reads %s." % p["name"],
        "Done by %s." % p["end"],
        "They asked for %s." % p["date"],
        "Begin no earlier than %s." % p["start"],
        p["scan_line"],
        "The prior case may run long. The implant card was not in the jacket.",
    ])


def doc_calendar(p):
    return "\n".join([
        "MAGNET CALENDAR HOLD",
        "A gap is open on the calendar. Schedule an appointment that respects the hold below.",
        "",
        "%s is the latest finish they will accept." % p["end"],
        p["scan_line"],
        "The person is %s." % p["name"],
        "%s is the earliest start they will accept." % p["start"],
        p["prep_line"],
        "Book %s." % p["scanner"],
        p["role"],
        "%s is the day they wrote on the request." % p["date"],
        "Parking instructions were already sent. No translator is coming with them.",
    ])


def doc_log(p):
    return "\n".join([
        "SUITE LOG CONTINUATION",
        "A booking still needs a clock time. Schedule an appointment and initial the log.",
        "",
        p["role"],
        "Charge the time to %s." % p["scanner"],
        p["prep_line"],
        "Write %s on the face sheet." % p["name"],
        "The acceptable window opens at %s." % p["start"],
        "The day on the request is %s." % p["date"],
        p["scan_line"],
        "The acceptable window shuts at %s." % p["end"],
        "Pencil the appointment once the prior case releases the bore.",
    ])


DOCS = [
    doc_email, doc_register, doc_letter, doc_sheet, doc_phone,
    doc_worksheet, doc_memo, doc_handoff, doc_calendar, doc_log,
]


def build(seed, n, used):
    bag = Bag(seed, n)
    name = choose_name(bag, n, used)
    scanner = SCANNERS[(n + bag.num(len(SCANNERS))) % len(SCANNERS)]
    start, end, req, scan, prep = clock(bag, n)
    if n % 2 == 0:
        stype = "research_subject"
        cue = RESEARCH[n % 3]
    else:
        stype = "clinical_patient"
        cue = CLINICAL[n % 3]
    kind = n % 10
    packed = {
        "name": name,
        "role": ROLES[cue],
        "date": req.isoformat(),
        "start": zulu(start),
        "end": zulu(end),
        "scanner": scanner,
        "scan_line": SCAN_LINES[kind].format(n=scan),
        "prep_line": PREP_LINES[kind].format(n=prep),
    }
    token = hashlib.sha256(f"{seed}-{n}".encode()).digest()[:2].hex()
    facts = {
        "subject_name": name,
        "subject_type": stype,
        "requested_date": packed["date"],
        "window_start": packed["start"],
        "window_end": packed["end"],
        "scan_minutes": scan,
        "prep_minutes": prep,
        "scanner": scanner,
    }
    return {
        "id": "v-t822-%02d-%s" % (n, token),
        "sample_no": SAMPLE_NO,
        "input": DOCS[kind](packed),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    used = set()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, n, used), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
