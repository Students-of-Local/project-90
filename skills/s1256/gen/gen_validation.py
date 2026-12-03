#!/usr/bin/env python3
"""Blind validation cases for clerk correspondence and follow-up tracking."""
import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

SAMPLE_NO = 1256

OFFICES = [
    "Plover Creek Municipal Clerk",
    "Redcedar Court Clerk Office",
    "Millhaven License Clerk",
    "Sable Point Clerk Office",
    "Northwharf Municipal Office",
    "Elm Crossing License Office",
    "Ashford Court Clerk",
    "Kestrel Bay Clerk Office",
    "Dunwick License Clerk Office",
    "Calder Municipal Clerk",
    "Ironwood Court Office",
    "Bracken Hill License Clerk",
]
NAMES = [
    "Calla Fenwick",
    "Jory Hale",
    "Nessa Quinn",
    "Pim Holbrook",
    "Soren Vale",
    "Lila Trent",
    "Harlan Voss",
    "Edie Marrow",
    "Nadia Shore",
    "Ellis Crowe",
    "Mina Holt",
    "Rowan Beck",
    "Petra Moss",
    "Hugo Pellam",
    "Ivy Dunlap",
    "Seth Carrow",
]
PLANS = [
    [("open", "same")],
    [("open", "plus7"), ("closed", "minus")],
    [("open", "plus8"), ("open", "minus1"), ("closed", "plus")],
    [("closed", "minus"), ("open", "far"), ("open", "same"), ("closed", "plus7")],
    [("open", "minus1"), ("closed", "same"), ("open", "plus7"), ("open", "plus8"), ("closed", "far")],
    [("open", "minus"), ("open", "plus3"), ("closed", "plus"), ("open", "plus8"), ("closed", "minus1"), ("open", "plus7")],
    [("open", "minus"), ("open", "far")],
    [("closed", "minus"), ("closed", "same"), ("closed", "plus")],
    [("open", "plus7"), ("open", "minus1"), ("closed", "plus8"), ("open", "same")],
    [("closed", "same"), ("open", "plus8"), ("open", "minus"), ("closed", "plus7"), ("open", "plus3")],
]
CUES = [
    ["awaiting"],
    ["pending", "resolved"],
    ["awaiting", "open", "completed"],
    ["closed", "pending", "open", "resolved"],
    ["open", "completed", "awaiting", "pending", "closed"],
    ["open", "pending", "resolved", "awaiting", "completed", "closed"],
    ["pending", "awaiting"],
    ["closed", "resolved", "completed"],
    ["open", "pending", "completed", "awaiting"],
    ["resolved", "open", "awaiting", "closed", "pending"],
]


def stream(seed, n):
    block = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    buf = bytearray(block)
    while len(buf) < 64:
        block = hashlib.sha256(block).digest()
        buf.extend(block)
    return bytes(buf)


def review_for(slot, buf):
    year = 2026 + (buf[5] % 2)
    if slot == 8:
        months = (1, 3, 5, 7, 8, 10, 12)
        return date(year, months[buf[6] % 7], 31)
    if slot == 5:
        return date(year, 2, 28)
    return date(year, 1 + (buf[6] % 12), 1 + (buf[7] % 27))


def due_for(review, kind, buf, i):
    if kind == "same":
        return review
    if kind == "plus3":
        return review + timedelta(days=3)
    if kind == "plus7":
        return review + timedelta(days=7)
    if kind == "plus8":
        return review + timedelta(days=8)
    if kind == "minus1":
        return review - timedelta(days=1)
    if kind == "minus":
        return review - timedelta(days=4 + (buf[16 + i] % 18))
    if kind == "plus":
        return review + timedelta(days=11 + (buf[16 + i] % 20))
    return review + timedelta(days=28 + (buf[16 + i] % 25))


def make_ref(slot, i, buf):
    k = 2400 + slot * 90 + i * 19 + (buf[24 + i] % 17)
    forms = (
        "F-{k:04d}",
        "MUN {k}",
        "{k}-WF",
        "CLK-{k}A",
        "L{k}",
        "DKT/{k}",
        "COR.{k}",
        "REG-{k}-B",
        "LIC{k}",
        "CV-{k}",
    )
    return forms[slot].format(k=k)


def names_for(slot, count, buf):
    shift = buf[3] % len(NAMES)
    picked = [NAMES[(shift + i * 3) % len(NAMES)] for i in range(count)]
    if slot == 4 and count >= 2:
        picked[1] = picked[0]
    return picked


def render(slot, office, review, items):
    lines = [office]
    if slot == 0:
        lines += [
            "Use this sheet to coordinate the office tracking system for incoming correspondence.",
            f"Sheet date {review}",
            "Morning mail was walked over from the front counter.",
        ]
        for it in items:
            lines += [
                f"Letter writer {it['correspondent']}",
                f"Tracking code {it['reference']}",
                f"Reply due {it['due_date']}",
                f"File mark {it['cue']}",
                "----",
            ]
        lines.append("End of coordination sheet. The vault copy stays in the cabinet.")
    elif slot == 1:
        lines = [
            "FOLLOW-UP CARD DRAWER",
            office,
            "Maintain the office tracking system for follow-up actions. These cards are the live file.",
            f"Cards read {review}",
        ]
        for it in items:
            lines += [
                f"Card {it['reference']}",
                f"Who wrote {it['correspondent']}",
                f"Action falls due {it['due_date']}",
                f"Drawer tab {it['cue']}",
                "",
            ]
        lines.append("Return the cards to the follow-up drawer after this maintenance.")
    elif slot == 2:
        lines += [
            "Coordinate follow-up actions in the office tracking system from this docket.",
            f"Docket pulled {review}",
            "Each line keeps due, mark, party, file, and the day the piece was logged.",
        ]
        for it in items:
            lines.append(
                f"due {it['due_date']} / mark {it['cue']} / party {it['correspondent']} / "
                f"file {it['reference']} / logged {it['logged']}"
            )
        lines.append("Front counter keeps this docket until the next pull.")
    elif slot == 3:
        lines += [
            "Maintain the correspondence tracking system. Each line is one letter still on the index.",
            f"Index maintained {review}",
            "Columns run person, then file, then due date, then notation.",
        ]
        for it in items:
            lines.append(
                f"{it['correspondent']}; {it['reference']}; due {it['due_date']}; {it['cue']}"
            )
        lines.append("Index put back on the correspondence shelf.")
    elif slot == 4:
        lines += [
            "The clerk is maintaining the office tracking system that holds correspondence.",
            "Two cards name the same writer. Keep both. They are different files.",
        ]
        for i, it in enumerate(items, 1):
            lines.append(
                f"{i}. {it['correspondent']} wrote in. The follow-up due date on the tracking card is "
                f"{it['due_date']}. The card is marked {it['cue']}. The tracking code is {it['reference']}."
            )
        lines.append(f"Clerk review date {review}")
        lines.append("File the print with the morning mail.")
    elif slot == 5:
        lines += [
            "Coordinate the office tracking system so every follow-up action below is on one sheet.",
            "February tickler. The sheet continues on the same page.",
        ]
        for it in items:
            lines += [
                f"Action due {it['due_date']}",
                f"Condition {it['cue']}",
                f"Correspondent {it['correspondent']}",
                f"System reference {it['reference']}",
                f"First logged {it['logged']}",
                "~~",
            ]
        lines.append(f"Counter sheet {review}")
        lines.append("Leave the sheet on the counter spike.")
    elif slot == 6:
        lines += [
            "Maintain both correspondence and follow-up actions in the tracking book.",
            f"Book updated {review}",
        ]
        for i, it in enumerate(items):
            kind = "incoming correspondence" if i % 2 == 0 else "follow-up action"
            lines.append(
                f"{it['reference']} held for {it['correspondent']}. Kind: {kind}. "
                f"Due day {it['due_date']}. Book notation {it['cue']}."
            )
        lines.append("Book returned to the clerk shelf.")
    elif slot == 7:
        lines = [
            f"From the tracking desk at {office}",
            "These notes were filed to maintain follow-up actions in the tracking system.",
            f"Filed on {review}",
        ]
        for it in items:
            lines += [
                f"Subject line cites {it['reference']}",
                f"Sender {it['correspondent']}",
                f"Please treat the follow-up as {it['cue']}",
                f"Response due {it['due_date']}",
                "",
            ]
        lines.append("Notes stapled to the follow-up folder.")
    elif slot == 8:
        lines = [
            "TRACKING LEDGER",
            office,
            "Coordinate correspondence in the tracking ledger.",
            f"Leaf date {review}",
            "Month-end leaf. Dates that fall next month stay on this leaf.",
        ]
        for it in items:
            lines.append(
                f"[{it['cue']}] {it['correspondent']} -- code {it['reference']} -- due {it['due_date']}"
            )
        lines.append("Ledger leaf left in the correspondence binder.")
    else:
        lines += [
            "Coordinate correspondence and maintain follow-up actions together in the office tracking system.",
            "The morning mail and the tickler cards were copied in desk order.",
        ]
        for i, it in enumerate(items):
            role = "Correspondence row" if i % 2 == 0 else "Follow-up action row"
            lines += [
                role,
                f"Person: {it['correspondent']}",
                f"Code: {it['reference']}",
                f"Logged: {it['logged']}",
                f"Due: {it['due_date']}",
                f"State word: {it['cue']}",
            ]
        lines.append(f"Packet date {review}")
        lines.append("Packet clipped and returned to the clerk cage.")
    return "\n".join(lines)


def build(seed, n):
    slot = n % 10
    buf = stream(seed, n)
    plan = PLANS[slot]
    cues = CUES[slot]
    review = review_for(slot, buf)
    office = OFFICES[(buf[2] + slot) % len(OFFICES)]
    people = names_for(slot, len(plan), buf)
    items = []
    for i, ((status, kind), cue, person) in enumerate(zip(plan, cues, people)):
        items.append({
            "reference": make_ref(slot, i, buf),
            "correspondent": person,
            "due_date": due_for(review, kind, buf, i).isoformat(),
            "status": status,
            "cue": cue,
            "logged": (review - timedelta(days=40 + i)).isoformat(),
        })
    text = render(slot, office, review.isoformat(), items)
    facts = {
        "office": office,
        "review_date": review.isoformat(),
        "items": [
            {
                "reference": it["reference"],
                "correspondent": it["correspondent"],
                "due_date": it["due_date"],
                "status": it["status"],
            }
            for it in items
        ],
    }
    tag = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:8]
    return {"id": f"v-{tag}-{n:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, n), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
