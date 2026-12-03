#!/usr/bin/env python3
"""Blind cases: telecom equipment database verification on a computer."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1325
STATUSES = ("installed", "pending", "removed")
CUES = {
    "installed": ("installed", "in service"),
    "pending": ("pending", "scheduled"),
    "removed": ("removed", "decommissioned"),
}
COUNTS = (1, 4, 2, 5, 3, 2, 4, 3, 1, 5)
EDGE_PORT = {0: 0, 1: 1, 2: 12, 3: 2048, 4: 24, 5: 1024, 6: 4096, 7: 1000, 8: 8, 9: 1536}
PORTS = (0, 1, 2, 4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 144, 192, 256, 384, 512, 768, 1000, 1024, 1536, 2048, 4096)
PREFIXES = ("EQ", "CAB", "MUX", "RTU", "DLC", "ONT", "SWC", "DSX", "CHN", "ALC")
SITES = (
    "Cedar Ridge central office",
    "Lakeview headend",
    "North Annex hut",
    "Milltown point of presence",
    "Harbor exchange",
    "Westfield remote terminal",
    "Pine Street hut",
    "Oakdale mobile switching center",
    "Red Clay node",
    "Summit radio room",
)
SYSTEMS = (
    "PlantLedger",
    "FrameBook",
    "ProvDesk",
    "AssetHut",
    "SwitchFile",
    "BayScreen",
    "NetShelf",
    "CardIndex",
    "OfficeDB",
    "WireDesk",
)
TECHS = (
    "A. Colton",
    "M. Herrera",
    "S. Okonkwo",
    "R. Pell",
    "J. Vasquez",
    "L. Nguyen",
    "D. Brooks",
    "K. Adler",
    "P. Shah",
    "T. Moreau",
)
PLANTS = (
    "channel banks",
    "a multiplexer bay",
    "optical terminals",
    "cross-connect frames",
    "remote terminals",
    "access shelves",
    "transport bays",
    "distribution frames",
    "switching shelves",
    "headend racks",
)
GEAR = ("channel bank", "multiplexer", "optical terminal", "cross-connect card", "remote shelf")
ID_LABEL = (
    "asset tag",
    "unit mark",
    "database key",
    "card code",
    "shelf mark",
    "plant number",
    "equipment code",
    "file key",
    "frame id",
    "inventory mark",
)
SE_LABEL = (
    "nameplate",
    "factory serial",
    "stamped serial",
    "bar code",
    "manufacturer serial",
    "serial plate",
    "shop serial",
    "vendor serial",
    "chassis serial",
    "etched serial",
)
CU_INTRO = (
    "The plant file reads",
    "The screen shows",
    "The condition listed is",
    "The database state is",
    "The file wording is",
    "The terminal shows",
    "The entry is",
    "The computer has this card as",
    "The file marks this card",
    "Shown on the terminal as",
)
PORT_SENT = (
    "The shelf is wired for {p} jacks, taken from that same computer row.",
    "The subscriber side holds {p} appearances according to the open database screen.",
    "The block is punched to {p} positions in the file the computer is showing.",
    "Equipped depth on this card is {p} drops, copied off the verification screen.",
    "Equipped ports for this card, read on the computer, come to {p} jacks in the database row under review.",
    "The relay side shows {p} appearances on the maintenance computer.",
    "The draw for this card lists {p} positions in the equipment database.",
    "This card serves {p} drops, as the computer file has it.",
    "The office database lists {p} appearances for the card on this line.",
    "The frame record shows {p} jacks while the verification stays on the computer.",
)
COMPACT_PORT = (
    "wired for {p} jacks on this shelf",
    "subscriber side holds {p} appearances",
    "block punched to {p} positions",
    "equipped depth {p} drops on this card",
    "horizontal carries {p} jacks",
    "relay side shows {p} appearances",
    "draw lists {p} positions for this card",
    "card serves {p} drops in the file",
    "equipped ports on the card come to {p} appearances",
    "frame shows {p} jacks on this line",
)
ORDERS = (
    ("id", "se", "cu", "po"),
    ("se", "po", "id", "cu"),
    ("cu", "id", "se", "po"),
    ("po", "se", "cu", "id"),
    ("id", "cu", "po", "se"),
    ("se", "cu", "id", "po"),
    ("cu", "po", "se", "id"),
    ("po", "id", "se", "cu"),
    ("se", "id", "po", "cu"),
    ("id", "po", "cu", "se"),
)
HEADS = (
    "Office computer at {site}, file {system}, technician {tech}, folio {folio}. Plant under review is {plant}. A database verification is open on this machine.",
    "Maintenance laptop message from {tech}. The {site} database verification is being run in {system} under folio {folio}. Gear on the job is {plant}.",
    "Computer export for a database verification. Program {system} at {site}. Technician {tech}. Folio {folio}. Equipment class on the job is {plant}.",
    "Method for the database verification on the {site} computer. Stay in {system}. Technician {tech}. Folio {folio}. The plant is {plant}.",
    "Shift note by {tech} after opening the equipment database on the {site} computer. System {system}. Folio {folio}. Work is on {plant}.",
    "Lines quoted from the {system} screen during a database verification at {site}. Technician {tech}. Folio {folio}. The plant is {plant}.",
    "Second-shift computer extract. {tech} saved this {system} database verification for {site} as folio {folio}. Job plant is {plant}.",
    "Overnight log from the {site} computer. {tech} performed the database verification in {system}. Folio {folio}. Plant is {plant}.",
    "Frame package printed from {system} at the {site} computer by {tech}. Folio {folio}. Database verification for {plant}.",
    "Conference sheet. {tech} read the {system} rows aloud from the computer during the {site} database verification. Folio {folio}. Plant is {plant}.",
)
SCENES = (
    "The laptop is on the ladder tray at the west frame, and the query stays on cards for this job.",
    "Dispatch asked for a computer read of the equipment file before any jumper work.",
    "Rows below came straight off the screen, and the codebook sits ahead of them.",
    "Follow the steps in order and stay on the same computer session.",
    "The aisle lights were on and the fiber tray was closed before the file was opened.",
    "Quoted lines keep the field order of the screen and nothing is retyped.",
    "The hut computer was the only machine used for this pass.",
    "The night tech left the session signed on for the verification.",
    "The print was made after the screen was checked once.",
    "People in the room heard each card as it was read off the screen.",
)
FEET = (
    "End of the computer session at {site}. The database verification covers every card printed above and no other.",
    "End of the laptop message. Verification scope is the cards in this note from {system}.",
    "End of export. This database verification uses these computer rows and the codebook above them.",
    "End of method. Each step above was read from the computer during the database verification at {site}.",
    "End of shift note. Cards here are the ones opened on the computer for this database verification.",
    "End of quoted screen. Those lines are the database verification view from the computer at {site}.",
    "End of second-shift export. Rows and codebook are the full computer extract for this database verification.",
    "End of overnight log. The computer file under database verification is limited to the cards above.",
    "End of frame package. Printed from {system} for this database verification only.",
    "End of conference sheet. The rows were read from the computer while the database verification was open.",
)
CONNECTORS = (
    "Next card on the same computer screen.",
    "Following row in the same database view.",
    "Another shelf came back in the query.",
    "The verification moves to the next card.",
    "Next equipment row from the computer.",
    "Same session, next database hit.",
    "The export continues with another card.",
    "Next line the computer returned.",
    "Another card in this verification.",
    "The file has another card below.",
)
COMPACT_STYLES = (1, 5, 8)
RAW_STYLES = (2, 6)
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
ORDINAL = ("First", "Second", "Third", "Fourth", "Fifth")


class Draw:
    def __init__(self, seed, n):
        self.buf = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.at = 0

    def byte(self):
        if self.at >= len(self.buf):
            self.buf = hashlib.sha256(self.buf).digest()
            self.at = 0
        value = self.buf[self.at]
        self.at += 1
        return value

    def number(self, lo, hi):
        span = hi - lo + 1
        value = 0
        for _ in range(4):
            value = (value << 8) | self.byte()
        return lo + (value % span)

    def pick(self, options):
        return options[self.number(0, len(options) - 1)]


def letters(draw, count):
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return "".join(alphabet[draw.number(0, 25)] for _ in range(count))


def spell(n):
    if n == 0:
        return "zero"
    parts = []
    while n:
        parts.append(NUMBER_WORDS[n % 10])
        n //= 10
    return "-".join(reversed(parts))


def digit_runs(text):
    runs = []
    current = ""
    for char in text:
        if char.isdigit():
            current += char
        elif current:
            runs.append(int(current))
            current = ""
    if current:
        runs.append(int(current))
    return runs


def clashes(text, ports, taken):
    if any(text in other or other in text for other in taken):
        return True
    return any(run in ports for run in digit_runs(text))


def mint(draw, maker, ports, taken):
    for _ in range(80):
        text = maker()
        if text.strip() and not clashes(text, ports, taken):
            return text
    raise RuntimeError("could not mint an identifier")


def make_id(draw):
    return draw.pick(PREFIXES) + "-" + f"{draw.number(1000, 9999)}"


def make_serial(draw):
    kind = draw.number(0, 3)
    if kind == 0:
        return "SN-" + f"{draw.number(100000, 999999)}"
    if kind == 1:
        return "FNS" + f"{draw.number(10000, 99999)}" + letters(draw, 1)
    if kind == 2:
        return "KX-" + f"{draw.number(1000000, 9999999)}"
    return "HW" + letters(draw, 2) + f"{draw.number(100000, 999999)}"


def choose_statuses(draw, count, index):
    chosen = [STATUSES[index % 3]]
    if count >= 3:
        for status in STATUSES:
            if status not in chosen:
                chosen.append(status)
    while len(chosen) < count:
        chosen.append(STATUSES[draw.number(0, 2)])
    return chosen


def port_text(value, index):
    if value >= 1000 and index % 2 == 0:
        return f"{value:,}"
    return str(value)


def shuffle(draw, items):
    items = list(items)
    index = len(items) - 1
    while index > 0:
        swap = draw.number(0, index)
        items[index], items[swap] = items[swap], items[index]
        index -= 1
    return items


def prose_record(rec, style):
    parts = {
        "id": f"The {ID_LABEL[style]} stored for this card is {rec['record_id']}.",
        "se": f"The {SE_LABEL[style]} on the chassis reads {rec['serial_number']}.",
        "cu": f"{CU_INTRO[style]} {rec['cue']}.",
        "po": PORT_SENT[style].format(p=rec["ports_text"]),
    }
    body = " ".join(parts[key] for key in ORDERS[style])
    gear = f"Gear class for this card is {rec['gear']}."
    if style % 2:
        return body + " " + gear
    return gear + " " + body


def compact_record(rec, style):
    parts = {
        "id": f"{ID_LABEL[style]} {rec['record_id']}",
        "se": f"{SE_LABEL[style]} {rec['serial_number']}",
        "cu": f"file wording {rec['cue']}",
        "po": COMPACT_PORT[style].format(p=rec["ports_text"]),
    }
    line = "gear " + rec["gear"] + " | " + " | ".join(parts[key] for key in ORDERS[style])
    if style == 5:
        return "> " + line
    if style == 8:
        return "    " + line
    return line


def field_help(style, key):
    if key == "gear":
        return "the gear class, which is not an identifier"
    if key == "id":
        return f"the {ID_LABEL[style]} exactly as the database shows it"
    if key == "se":
        return f"the {SE_LABEL[style]} exactly as the database shows it"
    if key == "cu":
        return "the plant-file wording"
    return "how many jacks are equipped"


def codebook(style, order):
    bits = [f"{ORDINAL[i]} field is {field_help(style, key)}." for i, key in enumerate(order)]
    return (
        "Codebook for this computer export: " + " ".join(bits)
        + " A double slash separates fields, and each line is one card."
    )


def raw_line(rec, order):
    fields = []
    for key in order:
        if key == "gear":
            fields.append(rec["gear"])
        elif key == "id":
            fields.append(rec["record_id"])
        elif key == "se":
            fields.append(rec["serial_number"])
        elif key == "cu":
            fields.append(rec["cue"])
        else:
            fields.append(rec["ports_text"])
    return " // ".join(fields)


def body_records(style, records):
    if style in RAW_STYLES:
        order = ("gear",) + ORDERS[style]
        lines = [codebook(style, order)]
        for rec in records:
            lines.append(raw_line(rec, order))
        return "\n".join(lines)
    chunks = []
    for step, rec in enumerate(records, 1):
        if style in COMPACT_STYLES:
            text = compact_record(rec, style)
        else:
            text = prose_record(rec, style)
            if style == 3:
                text = f"Step {spell(step)}. {text}"
            if style == 9:
                text = "Read from the computer: " + text
        chunks.append(text)
    separator = "\n" if style in (5, 8) else "\n" + CONNECTORS[style] + "\n"
    return separator.join(chunks)


def build_input(style, meta, records):
    site, system, tech, folio, plant = meta
    head = HEADS[style].format(site=site, system=system, tech=tech, folio=folio, plant=plant)
    if style == 0:
        head = head.upper()
    scope = (
        f"On this computer, verify each card's {ID_LABEL[style]}, its {SE_LABEL[style]}, "
        "the plant-file wording, and how many jacks are equipped."
    )
    foot = FEET[style].format(site=site, system=system)
    return "\n".join((head, scope, SCENES[style], body_records(style, records), foot))


def build_row(seed, n, sample, index):
    draw = Draw(seed, n)
    token = letters(draw, 4).lower()
    folio = spell(index) + "-" + letters(draw, 4)
    meta = (draw.pick(SITES), draw.pick(SYSTEMS), draw.pick(TECHS), folio, PLANTS[index % 10])
    style = index % 10
    count = COUNTS[style]
    ports = [
        EDGE_PORT[style] if slot == 0 else PORTS[draw.number(0, len(PORTS) - 1)]
        for slot in range(count)
    ]
    port_set = set(ports)
    statuses = choose_statuses(draw, count, index)
    seen = {}
    records = []
    taken = []
    for slot, status in enumerate(statuses):
        record_id = mint(draw, lambda: make_id(draw), port_set, taken)
        taken.append(record_id)
        serial = mint(draw, lambda: make_serial(draw), port_set, taken)
        taken.append(serial)
        seen[status] = seen.get(status, 0)
        cue = CUES[status][(index + seen[status]) % 2]
        seen[status] += 1
        records.append({
            "record_id": record_id,
            "serial_number": serial,
            "status": status,
            "cue": cue,
            "port_count": ports[slot],
            "ports_text": port_text(ports[slot], index),
            "gear": draw.pick(GEAR),
        })
    records = shuffle(draw, records)
    facts = {
        "records": [
            {
                "record_id": rec["record_id"],
                "serial_number": rec["serial_number"],
                "install_status": rec["status"],
                "port_count": rec["port_count"],
            }
            for rec in records
        ]
    }
    return {
        "id": f"v-t1325-{index:02d}-{token}",
        "sample_no": sample,
        "input": build_input(style, meta, records),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        row = build_row(args.seed, index, SAMPLE_NO, index)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
