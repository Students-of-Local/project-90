import argparse
import hashlib
import json

SAMPLE_NO = 865

FACILITIES = [
    "Plover Bay Vivarium",
    "Red Quarry Animal House",
    "Cedar Hollow Colony Hall",
    "Brightmeadow Husbandry Wing",
    "Lowridge Care Barn",
    "Westpine Holding Hall",
    "Silvercreek Colony Hall",
    "Fairmeadow Animal House",
    "Dunlin Park Vivarium",
    "Kestrel Ridge Colony Hall",
    "Marlow Bench Animal House",
    "Tansy Court Husbandry Wing",
    "Ivywell Care Barn",
    "Highgate Colony Hall",
    "Brookfield Vivarium",
    "Elmstreet Animal House",
    "Quarry Lane Care Barn",
    "Northmill Husbandry Wing",
    "Stonebridge Colony Hall",
    "Lakeside Care Barn",
    "Orchard Glen Vivarium",
    "Granite Field Animal House",
    "Maple Court Colony Hall",
    "Willow Bend Husbandry Wing",
]

AREAS = [
    "Bay",
    "Ward",
    "Kennel",
    "Rack",
    "Cubicle",
    "Isolator",
    "Alcove",
    "Nursery",
    "Hutch",
    "Tank",
    "Run",
    "Coop",
    "Loft",
    "Mezzanine",
    "Vestibule",
]

LETTERS = "ABCDEFGH"

NOTES = [
    "mice, water checked, no sick calls",
    "rats, bedding changed this morning",
    "rabbits, hay refilled",
    "zebrafish, lids secured",
    "guinea pigs, produce given",
    "hamsters, wheels quiet",
    "ferrets, hammocks washed",
    "pigs, pens rinsed",
    "sheep, hay rack filled",
    "frogs, misting done",
    "quail, grit topped off",
    "finches, perches wiped",
]

EMPTY_NOTE = "space between cohorts, card left on the door"

STAMPS = [
    "lark",
    "quill",
    "pebble",
    "cinder",
    "brindle",
    "yarrow",
    "thimble",
    "flint",
    "osprey",
    "marigold",
    "pewter",
    "linen",
    "cask",
    "willow",
    "sorrel",
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed, n, attempt):
        block = digest(seed, n)
        for _ in range(attempt):
            block = hashlib.sha256(block).digest()
        self.block = block
        self.buf = b""
        self.i = 0

    def _more(self):
        while len(self.buf) < self.i + 4:
            self.block = hashlib.sha256(self.block).digest()
            self.buf += self.block

    def u(self):
        self._more()
        value = int.from_bytes(self.buf[self.i:self.i + 4], "big")
        self.i += 4
        return value

    def pick(self, items):
        return items[self.u() % len(items)]

    def num(self, low, high):
        return low + self.u() % (high - low + 1)


def fmt(value):
    if value < 1000:
        return str(value)
    text = str(value)
    parts = []
    while text:
        parts.append(text[-3:])
        text = text[:-3]
    return ",".join(reversed(parts))


def shape(g, kind):
    if kind == 0:
        return [g.num(1, 12)]
    if kind == 1:
        other = g.num(2, 24)
        return [0, other] if g.u() % 2 == 0 else [other, 0]
    if kind == 2:
        return [g.num(1, 18) for _ in range(6)]
    if kind == 3:
        return [g.num(1, 40), g.num(1, 40), g.num(1, 40)]
    if kind == 4:
        return [g.num(1, 9), 1000 + g.num(0, 899), g.num(1, 9), g.num(10, 35)]
    if kind == 5:
        return [0]
    if kind == 6:
        return [g.num(1500, 2400), g.num(2401, 3300), g.num(3301, 4200)]
    if kind == 7:
        return [g.num(1, 9)] + [g.num(0, 7) for _ in range(4)]
    if kind == 8:
        return [1, g.num(6, 80)]
    return [g.num(0, 5) for _ in range(8)]


def room_ids(g, count, banned):
    pool = [i for i in range(1, 37) if i not in banned]
    if not pool:
        pool = list(range(41, 90))
    found = []
    spins = 0
    while len(found) < count:
        spins += 1
        if spins > 400:
            pool = list(range(41, 90))
        rid = f"{g.pick(AREAS)} {pool[g.u() % len(pool)]}{g.pick(LETTERS)}"
        if rid not in found:
            found.append(rid)
    return found


def note_for(g, count):
    if count == 0:
        return EMPTY_NOTE
    return g.pick(NOTES)


def room_block(kind, pairs, notes):
    lines = []
    for (room, count), note in zip(pairs, notes):
        shown = fmt(count)
        if kind == 0:
            lines.append(f"{room} - housed {shown} - {note}")
        elif kind == 1:
            lines.append(f"present {shown} | {room} | {note}")
        elif kind == 2:
            lines.append(f"{room}\tentered {shown}\t{note}\tfeed box ticked")
        elif kind == 3:
            lines.append(f"- {room} kept {shown} ({note})")
        elif kind == 4:
            lines.append(f"{room}    signed {shown}    {note}")
        elif kind == 5:
            lines.append(room)
            lines.append(f"listed {shown}")
            lines.append(note)
        elif kind == 6:
            lines.append(f"{room}    recorded {shown}    {note}")
        elif kind == 7:
            lines.append(f"{note}; {room}; showing {shown}")
        elif kind == 8:
            lines.append(f"room id {room}")
            lines.append(f"held {shown}")
            lines.append(f"remark {note}")
            lines.append("")
        else:
            lines.append(f"{room} -- onsite {shown} -- {note}")
    return lines


def total_line(kind, total):
    shown = fmt(total)
    lines = [
        f"Animals kept on site, written on the report cover, came to {shown}",
        f"After the pages were checked, the binder lists {shown}",
        f"Footing on the carbon, all housing spaces together, {shown}",
        f"The building figure going into the report reads {shown}",
        f"Desk footing for every line above, {shown}",
        f"The notebook page now carries {shown}",
        f"Grid footing, every card on this register, {shown}",
        f"Quarter figure carried on the last line of the report, {shown}",
        f"Folder closeout figure {shown}",
        f"Handover figure for the whole site, {shown}",
    ]
    return lines[kind]


def document(kind, facility, pairs, notes, total, stamp):
    body = room_block(kind, pairs, notes)
    foot = total_line(kind, total)
    stamp_line = f"Stamp {stamp}."
    if kind == 0:
        head = [
            "WEEKLY HUSBANDRY REPORT",
            facility,
            "",
            "The veterinary assistant spent the morning writing this report for the attending veterinarian.",
            "Pencil marks in the margin were ignored. A blank sticky note was thrown away.",
            "Walk sheet, in door order.",
        ]
        tail = "File this report with the husbandry reports. The feed log is a different binder."
    elif kind == 1:
        head = [
            "RESEARCH INFORMATION BINDER",
            "Tab: colony inventory",
            facility,
            "",
            "This page was updated so the file continues to maintain research information for the active protocols.",
            "A superseded pencil line was crossed out and left unread.",
            "Inventory lines follow the door order.",
        ]
        tail = "Return the binder to the research information shelf."
    elif kind == 2:
        head = [
            "CLERICAL DUTIES SHEET",
            "Transcription from door cards into the room register",
            facility,
            "",
            "The clerk performed the clerical duties on this sheet: copy each door card, tick the feed box, and file the carbon.",
            "Do not recopy a voided card. The voided card had no readable housing line.",
        ]
        tail = "Carbon filed in the clerical drawer. The original stays on the clipboard."
    elif kind == 3:
        head = [
            "To: attending veterinarian",
            "From: veterinary assistant desk",
            "Subject: housing report",
            facility,
            "",
            "I am writing this report after late rounds. The scrap note on the cart was blank and was discarded.",
            "Housing, in walk order:",
        ]
        tail = "Please file the report with the other weekly reports."
    elif kind == 4:
        head = [
            "IN-HOUSE DELIVERY LOG",
            "Clerical copy for the receiving desk. Not an off-site shipment.",
            facility,
            "",
            "Animals already in place were signed on this log during clerical duties.",
            "No truck arrived. A loose waybill with no housing line was set aside.",
        ]
        tail = "Clerical duties close when the carbon is clipped to the log."
    elif kind == 5:
        head = [
            "PROTOCOL NOTEBOOK",
            "Purpose: maintain research information",
            facility,
            "",
            "One housing space is assigned on this protocol page.",
            "The previous page was a feed reminder and had no housing line.",
        ]
        tail = "Shelf the notebook with the protocol folder."
    elif kind == 6:
        head = [
            "CAGE CARD REGISTER",
            "Clerical duties, weekend copy",
            facility,
            "",
            "Door cards were copied onto this register and then put back on the doors.",
            "A smudged card with no readable line was left out of the register.",
        ]
        tail = "Weekend clerical copy goes in the cage-card drawer."
    elif kind == 7:
        head = [
            "QUARTERLY CARE REPORT",
            "Drafted for the records office",
            facility,
            "",
            "While writing this report the assistant copied the housing lines from the quarter folder.",
            "A loose sticky note with no figures was discarded.",
        ]
        tail = "Send the finished report to the records office."
    elif kind == 8:
        head = [
            "STUDY FOLDER UPDATE",
            "Work done: maintain research information",
            facility,
            "",
            "Entries were written in the order the doors were opened.",
            "An old printout in the folder had been crossed through and was not copied.",
        ]
        tail = "The folder goes back to the study cabinet."
    else:
        head = [
            "SHIFT PACKET",
            "Veterinary assistant handover",
            facility,
            "",
            "Part A is a short report for the incoming shift.",
            "The same packet closes the clerical duties for the outgoing shift.",
            "A margin scribble with no housing line was ignored.",
        ]
        tail = "Lights were left on the timer. The packet stays on the desk."
    return "\n".join(head + [""] + body + ["", foot, stamp_line, tail])


def build(seed, n, attempt):
    g = Bag(seed, n, attempt)
    kind = n % 10
    facility = g.pick(FACILITIES)
    counts = shape(g, kind)
    total = sum(counts)
    banned = {c for c in counts if 1 <= c <= 36}
    if 1 <= total <= 36:
        banned.add(total)
    rooms = room_ids(g, len(counts), banned)
    pairs = list(zip(rooms, counts))
    notes = [note_for(g, count) for count in counts]
    stamp = g.pick(STAMPS)
    text = document(kind, facility, pairs, notes, total, stamp)
    facts = {
        "facility": facility,
        "total_animals": total,
        "rooms": [{"room": room, "animal_count": count} for room, count in pairs],
    }
    return text, facts


def row_id(n):
    body = f"t865-{n:02d}"
    if len(body) > 40:
        body = f"t865-{n % 10**12:012d}"
    return "v-" + body


def folded(text):
    return " ".join(text.lower().split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    seen = set()
    for n in range(args.per_task):
        text = None
        facts = None
        for attempt in range(12):
            text, facts = build(args.seed, n, attempt)
            key = folded(text)
            if key not in seen:
                seen.add(key)
                break
        print(json.dumps({
            "id": row_id(n),
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }, ensure_ascii=False))


if __name__ == "__main__":
    main()
