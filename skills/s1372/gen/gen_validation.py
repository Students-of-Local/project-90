#!/usr/bin/env python3
"""Blind validation cases for plating schedules and machine setups."""

import argparse
import hashlib
import json
import sys


SAMPLE_NO = 1372

PROCESSES = ["zinc_plate", "nickel_plate", "chrome_plate", "anodize"]

RUN_COUNTS = [3, 2, 4, 3, 5, 2, 3, 4, 2, 3]

MACHINES = [
    "Hoist A",
    "Barrel Bank",
    "North Rackline",
    "Tank Row C",
    "West Automatic",
    "East Manual",
    "Center Station",
    "South Plater",
    "Mezzanine Unit",
    "Dockside Tank",
    "Window Hoist",
    "Pit Station",
]

PARTS = [
    "hinge leaf",
    "valve body",
    "cover plate",
    "link pin",
    "flange ring",
    "spacer kit",
    "lever arm",
    "end cap",
    "stud set",
    "housing half",
    "guide shoe",
    "clamp jaw",
    "pivot block",
    "retainer cup",
    "sleeve bush",
]

RACKS = [
    "titanium flight bar",
    "polypropylene barrel",
    "copper hook rack",
    "aluminum grid",
    "stainless basket",
    "single hook frame",
    "double hook frame",
    "mesh tray",
    "spool fixture",
    "ladder rack",
    "clip strip",
    "cage fixture",
]

BATHS = [
    "CHEM-A17",
    "CHEM-B04",
    "CHEM-C22",
    "CHEM-D08",
    "CHEM-E15",
    "CHEM-F31",
    "CHEM-G02",
    "CHEM-H19",
    "CHEM-J28",
    "CHEM-K11",
    "CHEM-L06",
    "CHEM-M35",
    "CHEM-N14",
    "CHEM-P27",
    "CHEM-Q09",
]

NAMES = [
    "Ellis",
    "Marin",
    "Parker",
    "Quinn",
    "Rowe",
    "Sloan",
    "Avery",
    "Blake",
    "Casey",
    "Drew",
    "Hayden",
    "Jordan",
    "Kendall",
    "Logan",
    "Morgan",
    "Peyton",
    "Reese",
    "Sawyer",
    "Taylor",
    "Winter",
]

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]

TAGS = [
    "alder",
    "birch",
    "cypress",
    "dogwood",
    "elder",
    "fir",
    "hazel",
    "holly",
    "ironwood",
    "juniper",
]

ORDINALS = ["First", "Second", "Third", "Fourth", "Fifth"]

AMPS = [
    2.5, 4, 6, 8, 11, 14, 16, 18.5, 22, 28, 32, 36, 42, 48, 55, 65, 72, 85,
    95, 110, 135, 160, 175, 265, 320, 410, 520, 640, 780, 960, 1250, 1480,
    1725, 2100, 2400,
]

DURS = [
    3, 4, 6, 7, 9, 11, 13, 14, 17, 19, 21, 23, 27, 33, 37, 41, 44, 48, 52,
    58, 63, 74, 88, 96, 105, 130, 165, 190, 210, 240,
]

CUES = ("zinc", "nickel", "chrome", "chromium", "anodize", "anodise")

ALLOWED = {
    "zinc_plate": ("zinc",),
    "nickel_plate": ("nickel",),
    "chrome_plate": ("chrome", "chromium"),
    "anodize": ("anodize", "anodise"),
}

RUN_KEYS = (
    "run_id",
    "machine",
    "part_family",
    "process",
    "bath_chemistry",
    "rack_type",
    "current_amps",
    "duration_min",
)

FIELD_KEYS = (
    "run_id",
    "machine",
    "part_family",
    "phrase",
    "bath",
    "rack",
    "amp",
    "dur",
)


def fail(message):
    sys.stderr.write(message.rstrip() + "\n")
    raise SystemExit(1)


def whole_word(hay, needle):
    return count_whole(hay, needle) > 0


def count_whole(hay, needle):
    if not needle:
        return 0
    count = 0
    start = 0
    while True:
        found = hay.find(needle, start)
        if found < 0:
            return count
        end = found + len(needle)
        left_ok = found == 0 or not hay[found - 1].isalnum()
        right_ok = end == len(hay) or not hay[end].isalnum()
        if left_ok and right_ok:
            count += 1
            start = end
        else:
            start = found + 1


def number_stated(text, token):
    if not token:
        return False
    start = 0
    length = len(token)
    total = len(text)
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        left = text[found - 1] if found > 0 else ""
        right = text[found + length] if found + length < total else ""
        left_bad = left.isdigit()
        if left == "." and found >= 2 and text[found - 2].isdigit():
            left_bad = True
        right_bad = right.isdigit()
        if right == "." and found + length + 1 < total and text[found + length + 1].isdigit():
            right_bad = True
        if not left_bad and not right_bad:
            return True
        start = found + 1


def fold_wording(text):
    chars = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                chars.append("0")
                in_digits = True
            in_space = False
        elif ch.isspace():
            in_digits = False
            if not in_space:
                chars.append(" ")
                in_space = True
        else:
            in_digits = False
            in_space = False
            chars.append(ch)
    return "".join(chars).strip()


def fold_input(text):
    return " ".join(text.lower().split())


def num_token(value):
    if type(value) is int:
        return str(value)
    if type(value) is float and not value.is_integer():
        return format(value, ".10f").rstrip("0").rstrip(".")
    fail("bad amp value")
    return ""


class Stream:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self, modulo):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], "big") % modulo


def pick_many(stream, pool, count):
    if count < 1 or count > len(pool):
        fail("pick count")
    chosen = []
    guard = 0
    while len(chosen) < count:
        guard += 1
        if guard > 10000:
            fail("pick loop")
        idx = stream.take(len(pool))
        if idx in chosen:
            continue
        chosen.append(idx)
    return [pool[i] for i in chosen]


def run_count_for(index):
    if index < len(RUN_COUNTS):
        return RUN_COUNTS[index]
    return 2 + (index % 4)


def shares_machine(index, run_count):
    if run_count < 2:
        return False
    if run_count == 2 and index % 2 == 1:
        return False
    return True


def tag_for(index):
    base = TAGS[index % len(TAGS)]
    cycle = index // len(TAGS)
    if cycle == 0:
        return base
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    return base + alphabet[(cycle - 1) % 26]


def cue_for(process, alt):
    if process == "zinc_plate":
        return "zinc"
    if process == "nickel_plate":
        return "nickel"
    if process == "chrome_plate":
        return "chromium" if alt else "chrome"
    if process == "anodize":
        return "anodise" if alt else "anodize"
    fail("unknown process")
    return ""


def phrase_for(process, alt, flavor):
    cue = cue_for(process, alt)
    if process == "anodize":
        frames = (
            "{cue} specification",
            "{cue} treatment specified",
            "{cue} coating specified",
        )
    elif process == "chrome_plate" and not alt:
        frames = (
            "{cue} specification",
            "hard {cue} specified",
            "{cue} electroplate specified",
        )
    else:
        frames = (
            "{cue} specification",
            "{cue} deposit specified",
            "{cue} electroplate specified",
        )
    phrase = frames[flavor].format(cue=cue)
    if not whole_word(phrase, cue):
        fail("cue missing from phrase")
    for other in CUES:
        if other != cue and whole_word(phrase, other):
            fail("foreign cue")
    return phrase, cue


STYLES = [
    {
        "banner": "DAILY PRODUCTION SCHEDULE posted at the hoist desk",
        "sched": "Document {schedule_id}",
        "who": "Posted by planner {name} on {month} {day} for the second shift.",
        "intro": "Setters read this production schedule and determine the setups of the equipment and the machines before the shift lead releases the hoist.",
        "routing": "After unload, rinse and dry, then send the work to inspection. Set the hoist, the rectifier, the tank, and the timer from the lines below, in schedule order.",
        "note": "Quality holds each load for an adhesion check after unload.",
        "head": "{ordinal} entry",
        "lines": [
            "Machine name {machine}",
            "Part family on the sheet {part_family}",
            "Finish called {phrase}",
            "Bath charge {bath}",
            "Hang on {rack}",
            "Rectifier setting {amp} amperes",
            "Plate for {dur} minutes",
            "Run mark {run_id}",
        ],
        "lot": "Lot quantity {lot} pieces staged at the tank.",
        "lot_first": False,
        "tag": "Control mark {tag}",
        "close": "Sign the sheet after the setups are checked on the machines.",
    },
    {
        "banner": "SHIFT DISPATCH copied from the planning board",
        "sched": "Dispatch sheet {schedule_id}",
        "who": "Planner {name} copied this on {month} {day} during dispatch.",
        "intro": "The crew reads the production schedule at dispatch and determines the setups of the equipment and the machines in the printed order.",
        "routing": "Do not energize the rectifier until the fixture and the bath match this dispatch.",
        "note": "Leave the previous shift cards in the drawer before you start.",
        "head": "{ordinal} job",
        "lines": [
            "Run {run_id} sends part {part_family} to machine {machine}. Hang the load on {rack}, fill bath {bath}, and apply finish {phrase}. Hold {amp} amperes for {dur} minutes.",
        ],
        "lot": "Dispatch count is {lot} pieces.",
        "lot_first": True,
        "tag": "Control mark {tag}",
        "close": "Return the board copy to planning after the machines are set.",
    },
    {
        "banner": "RECTIFIER AND RACK LOADING SHEET",
        "sched": "Loading sheet {schedule_id}",
        "who": "Prepared by {name} on {month} {day} for the loading crew.",
        "intro": "This loading sheet is the production schedule. Use it to determine setups of the equipment and the machines, one row at a time.",
        "routing": "Read each row from left to right and set the equipment before the hoist moves.",
        "note": "Do not guess a blank cell. Call planning and wait.",
        "head": "{ordinal} row",
        "lines": [
            "{dur} minutes // {amp} amperes // {rack} // {bath} // {phrase} // {part_family} // {machine} // {run_id}",
        ],
        "lot": "Pieces on this row: {lot} pieces.",
        "lot_first": False,
        "tag": "Control mark {tag}",
        "close": "A change in any column means the equipment setup changes before the next row.",
    },
    {
        "banner": "JOB TRAVELER PACKET for the plating department",
        "sched": "Traveler packet {schedule_id}",
        "who": "Issued by {name} on {month} {day} to the plating department.",
        "intro": "Travelers carry the production schedule to the line so the setter can determine setups of the equipment and the machines for every run.",
        "routing": "Keep the packet with the load. The operator sets the rectifier only from this packet.",
        "note": "Staple this packet to the router sheet and sign it at unload.",
        "head": "{ordinal} traveler",
        "lines": [
            "Traveler {run_id} covers {part_family} for {dur} minutes on machine {machine}. The finish is {phrase}. Use fixture {rack} and bath {bath}. Set {amp} amperes.",
        ],
        "lot": "Piece count on the traveler is {lot}.",
        "lot_first": True,
        "tag": "Control mark {tag}",
        "close": "Initial the traveler after the machine setup is complete.",
    },
    {
        "banner": "PLANNER MESSAGE transcribed onto the line copy",
        "sched": "Subject line {schedule_id}",
        "who": "From planner {name}, dated {month} {day}, for the night crew.",
        "intro": "Planning sent this production schedule so the night crew can determine setups of the equipment and the machines without walking back to the office.",
        "routing": "No reply is needed. Set the tanks from the message and leave it posted at the rectifier.",
        "note": "The line copy stays posted all shift and replaces the verbal call.",
        "head": "{ordinal} instruction",
        "lines": [
            "Job {run_id} on machine {machine} is part {part_family}. The spec is {phrase}. Make up bath {bath} and hang {rack}. Power {amp} amperes. Clock {dur} minutes.",
        ],
        "lot": "Quantity inside that job is {lot} pieces.",
        "lot_first": False,
        "tag": "Control mark {tag}",
        "close": "The message is the schedule of record for these setups.",
    },
    {
        "banner": "WHITEBOARD READ-BACK taken at start of shift",
        "sched": "Board title {schedule_id}",
        "who": "Read back by {name} on {month} {day} at the start of shift.",
        "intro": "The whiteboard copies the production schedule. Read it back and determine the setups of the equipment and the machines before the first load.",
        "routing": "Leave the board in place until the shift lead has checked the rectifier, the fixture, and the bath.",
        "note": "Read from the top of the board to the bottom before the first load.",
        "head": "{ordinal} mark",
        "lines": [
            "Item {run_id} goes on machine {machine} for part {part_family}. Spec {phrase}. Solution {bath}. Hang method {rack}. Power supply {amp} amps. Clock {dur} minutes.",
        ],
        "lot": "Count chalked beside the line is {lot} pieces.",
        "lot_first": True,
        "tag": "Control mark {tag}",
        "close": "Once the read-back matches the machines, start the first setup.",
    },
    {
        "banner": "SETUP CHANGE LOG attached to the production schedule",
        "sched": "Change log for {schedule_id}",
        "who": "Opened by {name} on {month} {day} when the tanks were free.",
        "intro": "Each block on this production schedule is a setup change. Determine the setups of the equipment and the machines from the blocks in order.",
        "routing": "Drain and rinse, then rebuild the equipment whenever the bath or the fixture differs from the previous block.",
        "note": "Rebuild the tank whenever this log shows a new block.",
        "head": "{ordinal} change",
        "lines": [
            "Before run {run_id}, reset machine {machine}. New fixture {rack}. New bath {bath}. Finish now {phrase}. Part {part_family}. Rectifier {amp} amperes for {dur} minutes.",
        ],
        "lot": "Parts riding this change: {lot} pieces.",
        "lot_first": False,
        "tag": "Control mark {tag}",
        "close": "Do not reuse the previous rectifier setting after a change block.",
    },
    {
        "banner": "SPLIT INDEX AND SETUP CARDS printed by scheduling",
        "sched": "Index header {schedule_id}",
        "who": "Printed for {name} on {month} {day} by scheduling.",
        "intro": "Read the index with the setup cards. Together they are the production schedule used to determine setups of the equipment and the machines.",
        "routing": "The index names the machine and the part. The card tells the crew how to set the equipment.",
        "note": "Keep the index and the cards together until the shift ends.",
        "head": "{ordinal} pair",
        "lines": [
            "Index {run_id} | machine {machine} | part {part_family}",
            "Card {run_id}: finish {phrase}; bath {bath}; fixture {rack}; current {amp} amperes; time {dur} minutes.",
        ],
        "lot": "Quantity on the card is {lot} pieces.",
        "lot_first": True,
        "tag": "Control mark {tag}",
        "close": "File the cards in schedule order after the setups are signed.",
    },
    {
        "banner": "MACHINE SETTING CARD torn from the schedule book",
        "sched": "Card book {schedule_id}",
        "who": "Torn by {name} on {month} {day} from the schedule book.",
        "intro": "Setting cards are torn from the production schedule. Determine the setups of the equipment and the machines from the card that matches each run.",
        "routing": "Clip the card at the rectifier before the hoist moves.",
        "note": "Clip the torn card where the operator can see it.",
        "head": "{ordinal} card",
        "lines": [
            "Time on the card {dur} minutes",
            "Current on the card {amp} amperes",
            "Rack on the card {rack}",
            "Bath on the card {bath}",
            "Finish on the card {phrase}",
            "Run on the card {run_id}",
            "Part on the card {part_family}",
            "Machine on the card {machine}",
        ],
        "lot": "Pieces listed for the card: {lot} pieces.",
        "lot_first": False,
        "tag": "Control mark {tag}",
        "close": "A missing card means the machine is not set.",
    },
    {
        "banner": "FOREMAN BRIEFING for the equipment setup",
        "sched": "Briefing sheet {schedule_id}",
        "who": "Spoken by {name} on {month} {day} at the stand-up.",
        "intro": "The foreman reads the production schedule aloud so the crew can determine the setups of the equipment and the machines before startup.",
        "routing": "Repeat the bath, the fixture, and the rectifier setting before the load enters the tank.",
        "note": "The crew repeats the spoken settings before the load moves.",
        "head": "{ordinal} call",
        "lines": [
            "Machine {machine} runs finish {phrase} with bath {bath} for {dur} minutes at {amp} amperes. Fixture {rack}. Part {part_family}. Run printed on the schedule {run_id}.",
        ],
        "lot": "Load size called out is {lot} pieces.",
        "lot_first": True,
        "tag": "Control mark {tag}",
        "close": "The crew answers back with the machine name before the setup is accepted.",
    },
]


def assert_pool(pool):
    seen = []
    for item in pool:
        if type(item) is not str or not item or item != item.strip():
            fail("blank pool item")
        for cue in CUES:
            if whole_word(item, cue):
                fail("cue in pool item")
        for prev in seen:
            if item in prev or prev in item:
                fail("pool overlap")
        seen.append(item)


def assert_styles():
    banners = []
    for style in STYLES:
        blob = "\n".join(style["lines"])
        for key in FIELD_KEYS:
            if "{" + key + "}" not in blob:
                fail("style missing " + key)
        for key, source in (
            ("schedule_id", style["sched"]),
            ("name", style["who"]),
            ("month", style["who"]),
            ("day", style["who"]),
            ("lot", style["lot"]),
            ("ordinal", style["head"]),
            ("tag", style["tag"]),
        ):
            if "{" + key + "}" not in source:
                fail("style missing " + key)
        intro = style["intro"]
        for needle in ("production schedule", "setups", "equipment", "machines"):
            if needle not in intro:
                fail("intro missing " + needle)
        static = " ".join([
            style["banner"],
            style["sched"],
            style["who"],
            style["intro"],
            style["routing"],
            style["note"],
            style["head"],
            blob,
            style["lot"],
            style["tag"],
            style["close"],
        ])
        for cue in CUES:
            if whole_word(static, cue):
                fail("static cue")
        banners.append(style["banner"])
    if len(set(banners)) != len(banners):
        fail("banner collision")


def fresh_schedule(stream, used):
    guard = 0
    while guard < 50:
        guard += 1
        schedule_id = "SCHED-" + str(1000 + stream.take(9000))
        if schedule_id not in used:
            used.append(schedule_id)
            return schedule_id
    fail("schedule ids")
    return ""


def render(style, ctx):
    lines = [
        style["banner"],
        style["sched"].format(**ctx),
        style["who"].format(**ctx),
        style["intro"],
        style["routing"],
        style["note"],
        "",
    ]
    for run in ctx["runs"]:
        lines.append(style["head"].format(**run))
        body = [fmt.format(**run) for fmt in style["lines"]]
        lot = style["lot"].format(**run)
        if style["lot_first"]:
            lines.append(lot)
            lines.extend(body)
        else:
            lines.extend(body)
            lines.append(lot)
        lines.append("")
    lines.append(style["tag"].format(**ctx))
    lines.append(style["close"])
    return "\n".join(lines).rstrip() + "\n"


def build_row(stream, index, seen, used_sched):
    run_count = run_count_for(index)
    if run_count < 2 or run_count > len(ORDINALS):
        fail("run count")
    schedule_id = fresh_schedule(stream, used_sched)
    name = NAMES[stream.take(len(NAMES))]
    month = MONTHS[stream.take(len(MONTHS))]
    day = 2 + stream.take(26)
    base = 100 + stream.take(700)
    share = shares_machine(index, run_count)
    if share:
        picked = pick_many(stream, MACHINES, run_count - 1)
        machines = [picked[0], picked[0]] + picked[1:]
    else:
        machines = pick_many(stream, MACHINES, run_count)
    if index == 4:
        picked_parts = pick_many(stream, PARTS, run_count - 1)
        parts = picked_parts + [picked_parts[0]]
    else:
        parts = pick_many(stream, PARTS, run_count)
    baths = pick_many(stream, BATHS, run_count)
    racks = pick_many(stream, RACKS, run_count)
    if not (len(machines) == len(parts) == len(baths) == len(racks) == run_count):
        fail("row length")
    views = []
    facts_runs = []
    for r in range(run_count):
        process = PROCESSES[(index * 3 + r) % 4]
        alt = False
        if process in seen:
            alt = seen[process] % 2 == 1
            seen[process] += 1
        flavor = stream.take(3)
        amp_value = AMPS[stream.take(len(AMPS))]
        dur_value = DURS[stream.take(len(DURS))]
        if index == 8 and r == 0:
            amp_value = 2400
            dur_value = 210
        elif index == 9 and r == 0:
            amp_value = 2.5
            dur_value = 3
        elif index == 3 and r == 1:
            amp_value = 18.5
        elif index == 4 and r == run_count - 1:
            dur_value = 240
        lot = 12 + stream.take(160)
        phrase, cue = phrase_for(process, alt, flavor)
        view = {
            "run_id": "RUN-" + f"{base + r:03d}",
            "machine": machines[r],
            "part_family": parts[r],
            "phrase": phrase,
            "bath": baths[r],
            "rack": racks[r],
            "amp": num_token(amp_value),
            "dur": str(dur_value),
            "lot": str(lot),
            "ordinal": ORDINALS[r],
            "cue": cue,
            "process": process,
            "amp_value": amp_value,
            "dur_value": dur_value,
        }
        if json.dumps(amp_value, allow_nan=False) != view["amp"]:
            fail("amp token")
        if json.dumps(dur_value, allow_nan=False) != view["dur"]:
            fail("dur token")
        views.append(view)
        facts_runs.append({
            "run_id": view["run_id"],
            "machine": view["machine"],
            "part_family": view["part_family"],
            "process": process,
            "bath_chemistry": view["bath"],
            "rack_type": view["rack"],
            "current_amps": amp_value,
            "duration_min": dur_value,
        })
    ctx = {
        "schedule_id": schedule_id,
        "name": name,
        "month": month,
        "day": str(day),
        "tag": tag_for(index),
        "runs": views,
    }
    text = render(STYLES[index % len(STYLES)], ctx)
    ident = "v-s1372-" + f"{index:02d}"
    return {
        "id": ident,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "schedule_id": schedule_id,
            "runs": facts_runs,
        },
    }


def build_rows(seed, count):
    stream = Stream(seed)
    seen = {"chrome_plate": 0, "anodize": 0}
    used_sched = []
    return [build_row(stream, index, seen, used_sched) for index in range(count)]


def valid_id(value):
    if type(value) is not str or not value.startswith("v-"):
        return False
    body = value[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == "-"):
            return False
    return True


def validate(rows, count):
    if len(rows) != count:
        fail("row count")
    ids = []
    folded_inputs = []
    wordings = []
    processes = []
    cue_needed = {}
    saw_repeat = False
    saw_two = False
    for row in rows:
        if set(row.keys()) != {"id", "sample_no", "input", "facts"}:
            fail("row keys")
        if "expected" in row:
            fail("expected")
        if not valid_id(row["id"]):
            fail("id")
        if type(row["sample_no"]) is not int or row["sample_no"] != SAMPLE_NO:
            fail("sample_no")
        text = row["input"]
        if type(text) is not str or not text.strip():
            fail("input")
        for bad in (
            "zinc_plate",
            "nickel_plate",
            "chrome_plate",
            "current_amps",
            "duration_min",
            "bath_chemistry",
            "part_family",
            "schedule_id",
            "run_id",
            "rack_type",
        ):
            if bad in text:
                fail("schema leak")
        for needle in ("production schedule", "setups", "equipment", "machines"):
            if needle not in text:
                fail("task wording")
        facts = row["facts"]
        if type(facts) is not dict or tuple(facts.keys()) != ("schedule_id", "runs"):
            fail("facts keys")
        schedule_id = facts["schedule_id"]
        if type(schedule_id) is not str or not schedule_id.strip():
            fail("schedule")
        if not whole_word(text, schedule_id):
            fail("schedule missing")
        runs = facts["runs"]
        if type(runs) is not list or len(runs) < 2:
            fail("runs")
        stated = [schedule_id]
        machines = []
        for run in runs:
            if type(run) is not dict or tuple(run.keys()) != RUN_KEYS:
                fail("run keys")
            process = run["process"]
            if process not in ALLOWED:
                fail("enum")
            processes.append(process)
            if type(run["duration_min"]) is not int:
                fail("duration type")
            if type(run["current_amps"]) not in (int, float):
                fail("amp type")
            if json.dumps(run["current_amps"], allow_nan=False) and not number_stated(text, json.dumps(run["current_amps"], allow_nan=False)):
                fail("amp missing")
            if not number_stated(text, str(run["duration_min"])):
                fail("duration missing")
            for key in ("run_id", "machine", "part_family", "bath_chemistry", "rack_type"):
                value = run[key]
                if type(value) is not str or not value.strip():
                    fail("string fact")
                if not whole_word(text, value):
                    fail("string missing")
                stated.append(value)
            machines.append(run["machine"])
        for i, left in enumerate(stated):
            for right in stated:
                if left != right and left in right:
                    fail("fact overlap")
        if len(set(machines)) >= 2:
            saw_two = True
        for i in range(len(runs) - 1):
            same = runs[i]["machine"] == runs[i + 1]["machine"]
            changed = (
                runs[i]["bath_chemistry"] != runs[i + 1]["bath_chemistry"]
                or runs[i]["rack_type"] != runs[i + 1]["rack_type"]
                or runs[i]["process"] != runs[i + 1]["process"]
            )
            if same and changed:
                saw_repeat = True
        ids.append(row["id"])
        folded_inputs.append(fold_input(text))
        wordings.append(fold_wording(text))
        # Cue presence is checked from the rendered phrases stored beside facts.
        # Re-read cues by scanning allowed phrases already required in the input.
        for run in runs:
            found = None
            for cue in ALLOWED[run["process"]]:
                if whole_word(text, cue):
                    if found is None:
                        found = cue
            if found is None:
                fail("cue missing")
            cue_needed[found] = cue_needed.get(found, 0) + 1
    if len(set(ids)) != len(ids):
        fail("duplicate id")
    if len(set(folded_inputs)) != len(folded_inputs):
        fail("duplicate input")
    if count >= 2:
        shares = {}
        for wording in wordings:
            shares[wording] = shares.get(wording, 0) + 1
        if max(shares.values()) > count // 2:
            fail("wording variety")
        if len(set(processes)) < 2:
            fail("enum variety")
        if not saw_repeat or not saw_two:
            fail("setup coverage")
    chrome_runs = processes.count("chrome_plate")
    anodize_runs = processes.count("anodize")
    if chrome_runs >= 2 and ("chrome" not in cue_needed or "chromium" not in cue_needed):
        fail("chrome wording")
    if anodize_runs >= 2 and ("anodize" not in cue_needed or "anodise" not in cue_needed):
        fail("anodize wording")


def main(argv):
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int, dest="per_task")
    args = parser.parse_args(argv)
    if args.per_task < 0:
        fail("per-task must be non-negative")
    for pool in (MACHINES, PARTS, RACKS, BATHS, NAMES, MONTHS, TAGS):
        assert_pool(pool)
    assert_styles()
    rows = build_rows(args.seed, args.per_task)
    validate(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
