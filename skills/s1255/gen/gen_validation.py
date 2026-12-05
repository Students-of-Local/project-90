#!/usr/bin/env python3
"""Blind validation rows for municipal-clerk office packets."""

import argparse
import hashlib
import json


SAMPLE_NO = 1255

PREFIXES = ["OF", "CL", "MC", "WL", "DK", "RG", "BN", "HT", "JP", "QS"]

PLACES = [
    "Harbor", "Ridge", "Mill", "North", "Cedar", "Birch", "Walnut", "Pine",
    "Oak", "Alder", "Ferry", "Quarry", "Maple", "Elm", "Lake", "West",
]

NOUNS = [
    "Supply", "Lumber", "Transit", "Bakery", "Print", "Glass", "Hardware",
    "Stone", "Market", "Clinic", "Library", "Depot",
]

SUFFIXES = {
    "transcribe": ["Minutes", "Ballot", "Hearing"],
    "type": ["Letter", "Notice", "Request"],
    "proofread": ["Letter", "Notice", "Request"],
    "distribute": ["Permit", "Renewal", "Order"],
    "file": ["Order", "Summons", "Notice"],
    "schedule": ["Hearing", "Request", "Ballot"],
}

DUTIES = {
    ("transcribe", "dictation"): 'take dictation titled "{s}"',
    ("transcribe", "transcribe"): 'transcribe the dictation named "{s}"',
    ("type", "type"): 'type the correspondence called "{s}"',
    ("type", "typing"): 'do the typing for correspondence under the name "{s}"',
    ("proofread", "proofread"): 'proofread the correspondence titled "{s}"',
    ("proofread", "proofing"): 'do the proofing on correspondence named "{s}"',
    ("distribute", "distribute"): 'distribute the official forms called "{s}"',
    ("distribute", "distribution"): 'handle distribution of official forms under the name "{s}"',
    ("file", "file"): 'file the official forms titled "{s}"',
    ("file", "filing"): 'do the filing for official forms named "{s}"',
    ("schedule", "schedule"): 'schedule the appointment called "{s}"',
    ("schedule", "appointment"): 'book the appointment under the name "{s}"',
}

UNITS = {
    "transcribe": "page",
    "type": "page",
    "proofread": "page",
    "distribute": "recipient",
    "file": "copy",
    "schedule": "recipient",
}

# action, cue, count mode, date mode. Paired by index with RENDERERS.
PLANS = [
    [("transcribe", "dictation", "one", "leap")],
    [
        ("type", "type", "small", "mayday"),
        ("proofread", "proofread", "small", "any"),
    ],
    [
        ("distribute", "distribute", "small", "any"),
        ("file", "file", "one", "any"),
    ],
    [
        ("schedule", "schedule", "small", "any"),
        ("transcribe", "transcribe", "small", "yearend"),
    ],
    [
        ("type", "typing", "small", "any"),
        ("distribute", "distribution", "comma", "any"),
        ("file", "filing", "small", "any"),
    ],
    [("proofread", "proofing", "one", "nov30")],
    [
        ("schedule", "appointment", "small", "any"),
        ("type", "type", "twenty", "any"),
        ("proofread", "proofread", "small", "any"),
        ("file", "file", "small", "any"),
    ],
    [
        ("distribute", "distribute", "hundred", "any"),
        ("transcribe", "dictation", "small", "any"),
    ],
    [
        ("file", "filing", "small", "any"),
        ("schedule", "schedule", "one", "any"),
    ],
    [
        ("proofread", "proofing", "small", "jan31"),
        ("distribute", "distribution", "comma", "any"),
        ("type", "typing", "small", "any"),
    ],
]


class Stream:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def integer(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest, "big")


def days_in_month(year, month):
    lengths = [0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if month == 2 and year % 4 == 0 and (year % 100 != 0 or year % 400 == 0):
        return 29
    return lengths[month]


def draw_date(stream, mode):
    forced = {
        "leap": "2024-02-29",
        "mayday": "2026-05-01",
        "yearend": "2025-12-31",
        "nov30": "2024-11-30",
        "jan31": "2026-01-31",
    }
    if mode in forced:
        return forced[mode]
    year = 2024 + (stream.integer() % 3)
    month = 1 + (stream.integer() % 12)
    day = 1 + (stream.integer() % days_in_month(year, month))
    return f"{year:04d}-{month:02d}-{day:02d}"


def draw_count(stream, mode):
    if mode == "one":
        return 1
    if mode == "twenty":
        return 24
    if mode == "hundred":
        return 100
    if mode == "comma":
        return 2501 + (stream.integer() % 1499)
    return 2 + (stream.integer() % 35)


def count_phrase(count, action):
    unit = UNITS[action]
    if count != 1:
        unit = unit + "s"
    if count >= 1000:
        shown = f"{count:,}"
    else:
        shown = str(count)
    return shown + " " + unit


def draw_id(stream, used):
    for _ in range(10000):
        prefix = PREFIXES[stream.integer() % len(PREFIXES)]
        number = 1 + (stream.integer() % 999)
        item_id = prefix + "-" + f"{number:03d}"
        if item_id not in used:
            used.add(item_id)
            return item_id
    raise RuntimeError("item id space exhausted")


def subject_clashes(subject, used):
    for other in used:
        if subject in other or other in subject:
            return True
    return False


def draw_subject(stream, used, action, style):
    for _ in range(10000):
        place = PLACES[stream.integer() % len(PLACES)]
        noun = NOUNS[stream.integer() % len(NOUNS)]
        suffix = SUFFIXES[action][stream.integer() % len(SUFFIXES[action])]
        if style == 0:
            subject = place + " " + noun + " Co " + suffix
        elif style == 1:
            subject = place + " " + suffix
        else:
            subject = place + " " + noun + " " + suffix
        if subject not in used and not subject_clashes(subject, used):
            used.add(subject)
            return subject
    raise RuntimeError("subject space exhausted")


def pack_items(stream, plan, used_ids, used_subjects):
    items = []
    for action, cue, count_mode, date_mode in plan:
        item_id = draw_id(stream, used_ids)
        style = len(used_subjects) % 3
        subject = draw_subject(stream, used_subjects, action, style)
        date = draw_date(stream, date_mode)
        count = draw_count(stream, count_mode)
        duty = DUTIES[(action, cue)].replace("{s}", subject)
        items.append({
            "item_id": item_id,
            "action": action,
            "subject": subject,
            "date": date,
            "count": count,
            "duty": duty,
            "count_phrase": count_phrase(count, action),
        })
    return items


def render_memo(items):
    blocks = []
    for it in items:
        blocks.append(
            "Jacket " + it["item_id"] + " is stamped " + it["date"] + ". "
            "Please " + it["duty"] + ". "
            "Attach " + it["count_phrase"] + ". "
            "Return the jacket to the license window when the work is done."
        )
    body = "\n\n".join(blocks)
    return (
        "Municipal Clerk\n"
        "Memorandum\n"
        "\n"
        "To: Counter staff\n"
        "From: Records desk\n"
        "Re: Papers left for the Quarry Bend license window\n"
        "\n"
        "Council chamber left this pile before the window opened. "
        "Each jacket names the paper and the work, along with how many to attach or send.\n"
        "\n"
        + body
        + "\n\nEnd of memorandum.\n"
    )


def render_register(items):
    lines = [
        "CITY CLERK INTAKE REGISTER",
        "Office: Alder Reach license window",
        "Pulled from the overnight slot for the morning counter.",
        "",
        "quantity | stamp | work | jacket",
    ]
    for it in items:
        lines.append(
            it["count_phrase"] + " | " + it["date"] + " | clerk to "
            + it["duty"] + " | " + it["item_id"]
        )
    lines.append("")
    lines.append("Register closed for this batch.")
    return "\n".join(lines) + "\n"


def render_email(items):
    blocks = []
    for it in items:
        blocks.append(
            "Kindly " + it["duty"] + ". "
            "Mark jacket " + it["item_id"] + ". "
            "The paper carries " + it["date"] + ". "
            "Send along " + it["count_phrase"] + ". "
            "Reply on this note when the piece is done."
        )
    body = "\n\n".join(blocks)
    return (
        "From: clerk.counter@cityhall.example\n"
        "To: records.room@cityhall.example\n"
        "Re: Side tray for the Birch Hollow license window\n"
        "\n"
        "Hello records room,\n"
        "\n"
        "The side tray by the license stamp holds the pieces below. "
        "Work each piece as the line says.\n"
        "\n"
        + body
        + "\n\nThanks,\nCounter clerk\n"
    )


def render_blotter(items):
    blocks = []
    for it in items:
        blocks.append(
            "On " + it["date"] + ", jacket " + it["item_id"] + " comes due. "
            "The clerk should " + it["duty"] + ". "
            "The pile holds " + it["count_phrase"] + ". "
            "Cross it off the blotter when the work is done."
        )
    body = "\n\n".join(blocks)
    return (
        "DESK BLOTTER\n"
        "Elm Crossing City Clerk\n"
        "Shift: morning counter\n"
        "\n"
        "Use this blotter for the pile on the license window.\n"
        "\n"
        + body
        + "\n\nBlotter ends.\n"
    )


def render_cards(items):
    blocks = []
    for it in items:
        quoted = '"' + it["subject"] + '"'
        blocks.append(
            "The paper " + quoted + " sits in jacket " + it["item_id"] + ", "
            "stamped " + it["date"] + ", with " + it["count_phrase"] + ". "
            "Window staff are to " + it["duty"] + ". "
            "Put the paper back in the stack when the work is done."
        )
    body = "\n\n".join(blocks)
    return (
        "RECORDS ROOM TRAY\n"
        "Pine Landing clerk counter\n"
        "\n"
        "These are the papers from the morning pile. "
        "Read each one and do the work it names.\n"
        "\n"
        + body
        + "\n\nEnd of stack.\n"
    )


def render_huddle(items):
    blocks = []
    for it in items:
        blocks.append(
            "We still owe " + it["count_phrase"] + " for jacket " + it["item_id"] + ". "
            "Counter will " + it["duty"] + ". "
            "That paper is marked " + it["date"] + ". "
            "Bring questions to the records desk."
        )
    body = "\n\n".join(blocks)
    return (
        "CLERK HUDDLE NOTES\n"
        "Place: Ferry Notch license counter\n"
        "Purpose: split the morning pile among the staff\n"
        "\n"
        + body
        + "\n\nNotes stop here.\n"
    )


def render_delivery(items):
    blocks = []
    for it in items:
        blocks.append(
            "Runner left jacket " + it["item_id"] + ", dated " + it["date"] + ", "
            "holding " + it["count_phrase"] + ", so records will " + it["duty"] + ". "
            "Sign the runner sheet when the piece is done."
        )
    body = "\n\n".join(blocks)
    return (
        "PRINT SHOP DELIVERY LOG\n"
        "Received at the Maple Rest clerk counter\n"
        "Carrier: city hall runner\n"
        "\n"
        "The runner brought the pieces below from the print shop.\n"
        "\n"
        + body
        + "\n\nLog complete.\n"
    )


def render_checklist(items):
    letters = "ABCDEFGH"
    blocks = []
    for index, it in enumerate(items):
        blocks.append(
            "Entry " + letters[index] + ": jacket " + it["item_id"] + "; "
            "quantity " + it["count_phrase"] + "; "
            "marked " + it["date"] + "; "
            "the assigned clerk will " + it["duty"] + ". "
            "Tick the entry when the work is done."
        )
    body = "\n\n".join(blocks)
    return (
        "SIDE DESK CHECKLIST\n"
        "Cedar Wharf city clerk\n"
        "Leave this with the evening staff.\n"
        "\n"
        + body
        + "\n\nChecklist complete.\n"
    )


def render_phone(items):
    blocks = []
    for it in items:
        blocks.append(
            "Slip " + it["item_id"] + " says office staff will " + it["duty"] + ". "
            "The day written down is " + it["date"] + ". "
            "They asked for " + it["count_phrase"] + ". "
            "Call the desk back when the work is done."
        )
    body = "\n\n".join(blocks)
    return (
        "PHONE MESSAGE SLIPS\n"
        "Oak Meadow clerk counter\n"
        "Taken down for the office pile.\n"
        "\n"
        + body
        + "\n\nNo further slips.\n"
    )


def render_calendar(items):
    blocks = []
    for it in items:
        blocks.append(
            "On " + it["date"] + ", today the clerk will " + it["duty"] + ". "
            "The box lists " + it["count_phrase"] + ". "
            "Jacket on that box is " + it["item_id"] + ". "
            "Mark the box when the work is done."
        )
    body = "\n\n".join(blocks)
    return (
        "COUNTER CALENDAR PAGE\n"
        "West Landing City Clerk\n"
        "Boxes filled from the morning pile.\n"
        "\n"
        + body
        + "\n\nPage ends.\n"
    )


RENDERERS = [
    render_memo,
    render_register,
    render_email,
    render_blotter,
    render_cards,
    render_huddle,
    render_delivery,
    render_checklist,
    render_phone,
    render_calendar,
]


def generate(seed, per_task):
    stream = Stream(str(seed))
    used_ids = set()
    used_subjects = set()
    rows = []
    for index in range(per_task):
        plan = PLANS[index % len(PLANS)]
        items = pack_items(stream, plan, used_ids, used_subjects)
        text = RENDERERS[index % len(RENDERERS)](items)
        facts_items = []
        for it in items:
            facts_items.append({
                "item_id": it["item_id"],
                "action": it["action"],
                "subject": it["subject"],
                "date": it["date"],
                "count": it["count"],
            })
        rows.append({
            "id": "v-t1255-" + f"{index:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": {"items": facts_items},
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
