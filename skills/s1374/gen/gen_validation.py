#!/usr/bin/env python3
"""Blind validation cases for prepress page makeup, sample 1374."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1374

POSITIONS = ("top", "middle", "bottom")

CUES = {
    "top": ("placed at top", "top of page"),
    "middle": ("placed in middle", "center of page"),
    "bottom": ("placed at bottom", "bottom of page"),
}

NAMES = (
    "Larkspur Market hours",
    "Pine Dock menu",
    "Westford Clinic notice",
    "Amber Mill prices",
    "Cinder Yard caption",
    "Ferry time table",
    "Bright Barn rules",
    "Orchard greeting",
    "Marlow colophon",
    "Inn rate card",
    "Hill directions",
    "Basket header",
    "Sponsor band",
    "Warning band",
    "Platform list",
    "Fair blurb",
    "Clinic hours panel",
    "Grain bid note",
    "Route table",
    "Safety line",
    "County dates",
    "Welcome line",
    "Footer line",
    "Map legend",
)

SHOPS = (
    "Bramble Bindery",
    "Hollis Paperworks",
    "North Wharf Print",
    "Cedar Street Shop",
    "Lark and Co Prepress",
    "Willow Basket Plant",
    "Moth Street Pressroom",
    "Glasshouse Print Shop",
    "Copper Lantern Works",
    "Red Clover Print",
)

JOBS = (
    "Spring civic folder",
    "Wharf market piece",
    "Valley clinic guide",
    "Fair day folder",
    "School concert folder",
    "Transit rider guide",
    "Harvest price list",
    "Library week guide",
    "Town hall notice",
    "Winter lecture folder",
)

PIECES = (
    "booklet",
    "brochure",
    "program",
    "flyer",
    "catalog",
    "bulletin",
    "directory",
    "handbill",
    "newsletter",
    "pamphlet",
)

OPERATORS = (
    "R. Calder",
    "M. Ortiz",
    "S. Nguyen",
    "A. Brooks",
    "J. Patel",
    "L. Okonkwo",
    "C. Berg",
    "T. Shah",
    "N. Alvarez",
    "P. Ivers",
)

PRESSES = (
    "sheetfed press two",
    "shop press north hall",
    "small press bay",
    "main sheetfed",
    "job press",
)

PAGE_NUMS = (17, 19, 21, 23, 27, 29, 31, 33, 37, 41, 43, 47)

INT_STARTS = (7, 8, 9, 10, 11, 12, 13, 14, 16, 18)
INT_CHANGES = (-2, -1, 1, 2, 3)
DEC_STARTS = (8.5, 9.5, 10.5, 11.5, 12.5)
DEC_CHANGES = (-1.5, -0.5, 0.5, 1.5, 2.5)

ROW_PLANS = (
    (1, "int", ("neg",)),
    (2, "dec", ("pos", "neg")),
    (3, "mix", ("neg", "pos", "neg")),
    (2, "int", ("pos", "pos")),
    (4, "dec", ("neg", "pos", "neg", "pos")),
    (1, "int", ("pos",)),
    (3, "mix", ("pos", "neg", "pos")),
    (2, "dec", ("neg", "neg")),
    (2, "int", ("pos", "neg")),
    (3, "mix", ("neg", "pos", "pos")),
)

LOT = (
    "alpha", "bravo", "charlie", "delta", "echo",
    "foxtrot", "golf", "hotel", "india", "juliet",
)
WING = ("north", "south", "east", "west")

NEEDED = (
    "enter the text",
    "alter the text size",
    "position",
    "computer",
    "make up",
    "arrange pages",
    "printed materials can be produced",
)

HEADERS = (
    "PREPRESS TRAVELER\n"
    "Shop: {shop}\n"
    "Job: {job}\n"
    "Piece: {piece}\n"
    "Press: {press}\n"
    "Operator: {operator}\n"
    "Form: MK-A\n"
    "\n"
    "On the layout computer, enter the text, position it, and alter the text size. "
    "Make up and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Makeup page: {page_label}",
    "PROOF CORRECTION SHEET\n"
    "House: {shop}\n"
    "Title: {job}\n"
    "Item: {piece}\n"
    "Marked by: {operator}\n"
    "Press: {press}\n"
    "Form: MK-B\n"
    "\n"
    "Using the prepress computer, enter the text, alter the text size, and position each block. "
    "Make up the pages and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Sheet in hand: {page_label}",
    "IMPOSITION WORKSHEET\n"
    "Plant: {shop}\n"
    "Work order: {job}\n"
    "Product: {piece}\n"
    "Planner: {operator}\n"
    "Assigned press: {press}\n"
    "Form: MK-C\n"
    "\n"
    "The makeup computer is how the work is done. Enter the text, alter the text size, and position the blocks. "
    "Make up pages and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Page on the form: {page_label}",
    "PAGE MAKEUP LOG\n"
    "Bay: {shop}\n"
    "Log for: {job}\n"
    "Printed piece: {piece}\n"
    "Tech: {operator}\n"
    "Running on: {press}\n"
    "Form: MK-D\n"
    "\n"
    "Work on the page-layout computer. Enter the text, position the blocks, and alter the text size. "
    "Make up and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Page named on the log: {page_label}",
    "CUSTOMER ALTERATION SLIP\n"
    "Shop floor: {shop}\n"
    "Customer job: {job}\n"
    "Print item: {piece}\n"
    "Taken by: {operator}\n"
    "Goes to: {press}\n"
    "Form: MK-E\n"
    "\n"
    "At the workstation computer, enter the text, alter the text size, and position the blocks. "
    "Make up pages and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Page the slip covers: {page_label}",
    "SHIFT HANDOFF\n"
    "From: {operator}\n"
    "Crew at: {shop}\n"
    "Job left open: {job}\n"
    "What is printing: {piece}\n"
    "Press call: {press}\n"
    "Form: MK-F\n"
    "\n"
    "Enter the text on the prepress workstation computer, position the copy, and alter the text size. "
    "Make up and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Open page: {page_label}",
    "PLATE RELEASE CHECK\n"
    "Checker: {operator}\n"
    "Department: {shop}\n"
    "Ticket: {job}\n"
    "Printed work: {piece}\n"
    "Target press: {press}\n"
    "Form: MK-G\n"
    "\n"
    "Use the plate-room computer to enter the text, alter the text size, and position the blocks. "
    "Make up and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Checked page: {page_label}",
    "BINDERY COPY LIST\n"
    "Location: {shop}\n"
    "Title: {job}\n"
    "Bound piece: {piece}\n"
    "Writer: {operator}\n"
    "After press: {press}\n"
    "Form: MK-H\n"
    "\n"
    "The layout computer is open for this ticket. Enter the text, position it, and alter the text size. "
    "Make up pages and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Page for this list: {page_label}",
    "PRODUCTION MEMO\n"
    "To: prepress at {shop}\n"
    "From: {operator}\n"
    "Regarding: {job}\n"
    "Product to print: {piece}\n"
    "Route: {press}\n"
    "Form: MK-I\n"
    "\n"
    "On the makeup computer, enter the text, position every block, and alter the text size. "
    "Make up and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Memo page: {page_label}",
    "SIGNATURE PLAN\n"
    "Planner: {operator}\n"
    "Pressroom: {shop}\n"
    "Signature for: {job}\n"
    "Final product: {piece}\n"
    "Image carrier for: {press}\n"
    "Form: MK-J\n"
    "\n"
    "On the imposition computer, enter the text, alter the text size, and position the blocks. "
    "Make up pages and arrange pages so the printed materials can be produced.\n"
    "\n"
    "Folio under plan: {page_label}",
)

FOOTERS = (
    "Stock is uncoated book. Ink is black. The run is two thousand copies. Hold the made-up page for {press}.",
    "Paper is smooth offset. Ink is one color, black. Send the arranged page to the plate room at {shop}.",
    "Trim is letter size. The fold is a single signature. Release the arranged page to the crew on {press}.",
    "The customer approved the wording. There is no art swap. Keep the arranged page in the job bag for {press}.",
    "Return the made-up page to {press}. Stock stays the house offset sheet. Do not redraw the logo.",
    "Plates are not burned. Leave the arranged page on the rack at {shop} for the morning crew.",
    "Ink is dense black. Packing is standard. After the type is checked, release the arranged page to {press}.",
    "Bind as a saddle booklet once the sheets are printed. The arranged page is the one {press} will run.",
    "Stock stays uncoated white. Printing is one color. Route the arranged page to {press}.",
    "The backup is the reverse of this signature. Hold the arranged page at {shop} for output on {press}.",
)

BLOCK_FMTS = (
    "Copy to enter: {name}\n"
    "Point size now in the file: {start} pt\n"
    "Alter the text size by {change} pt\n"
    "{cue}",
    "{cue}\n"
    "Enter this text block: {name}\n"
    "Requested size alteration: {change} pt\n"
    "Size sitting in the file before the alteration: {start} pt",
    "Incoming point size {start} pt\n"
    "{cue}\n"
    "Text block being entered: {name}\n"
    "Size alteration to apply: {change} pt",
    "Alter the text size by {change} pt on the block {name}.\n"
    "{cue}\n"
    "The file opened at {start} pt before that alteration.",
    "Block name on the slip: {name}\n"
    "{cue}\n"
    "File size before alteration: {start} pt\n"
    "Alter text size by: {change} pt",
    "{cue}\n"
    "Alteration already marked, in points: {change}\n"
    "Starting size, in points: {start}\n"
    "Text to enter: {name}",
    "Start size on the unchecked file is {start} pt for {name}.\n"
    "{cue}\n"
    "Alter the text size by {change} pt.",
    "Change the size by {change} pt.\n"
    "{cue}\n"
    "Enter the text block {name}. It currently measures {start} pt.",
    "Enter {name} into the page. Apply a text size alteration of {change} pt.\n"
    "{cue}\n"
    "The starting size in the source file is {start} pt.",
    "{cue}\n"
    "The block starts at {start} pt and the size alteration is {change} pt.\n"
    "Enter the text under the name {name}.",
)


def draw_bytes(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Draw(object):
    def __init__(self, seed, row):
        self.seed = seed
        self.row = row
        self.k = 0

    def bits(self):
        n = self.row * 10000 + self.k
        self.k += 1
        return draw_bytes(self.seed, n)

    def choice(self, seq):
        raw = int.from_bytes(self.bits()[:4], "big")
        return seq[raw % len(seq)]

    def randint(self, lo, hi):
        raw = int.from_bytes(self.bits()[:4], "big")
        return lo + raw % (hi - lo + 1)


def as_num(value):
    number = float(value)
    if number.is_integer():
        return int(number)
    return number


def nstr(number):
    return json.dumps(number)


def pools(kind):
    if kind == "int":
        return INT_STARTS, INT_CHANGES
    if kind == "dec":
        return DEC_STARTS, DEC_CHANGES
    return INT_STARTS + DEC_STARTS, INT_CHANGES + DEC_CHANGES


def pick_pair(draw, kind, sign):
    starts, changes = pools(kind)
    for _ in range(80):
        start = draw.choice(starts)
        change = draw.choice(changes)
        if sign == "neg" and not (change < 0):
            continue
        if sign == "pos" and not (change > 0):
            continue
        if 6 <= (start + change) <= 30:
            return as_num(start), as_num(change)
    if kind == "dec" and sign == "neg":
        return 10.5, -0.5
    if kind == "dec":
        return 9.5, 0.5
    if sign == "neg":
        return 12, -1
    return 11, 1


def take_names(draw, count):
    order = list(range(len(NAMES)))
    for i in range(len(order) - 1, 0, -1):
        j = draw.randint(0, i)
        order[i], order[j] = order[j], order[i]
    picked = []
    for idx in order:
        name = NAMES[idx]
        if any((name in prior or prior in name) for prior in picked):
            continue
        picked.append(name)
        if len(picked) == count:
            return picked
    raise SystemExit(1)


def has_phrase(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        prev = text[i - 1] if i else " "
        end = i + len(phrase)
        nxt = text[end] if end < len(text) else " "
        if (not prev.isalnum()) and (not nxt.isalnum()):
            return True
        start = i + 1


def has_number(text, number):
    token = nstr(number)
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        prev = text[i - 1] if i else " "
        end = i + len(token)
        nxt = text[end] if end < len(text) else " "
        if prev.isdigit() or prev in ".-":
            start = i + 1
            continue
        if nxt.isdigit() or nxt == ".":
            start = i + 1
            continue
        return True


def all_cues():
    found = []
    for group in CUES.values():
        for cue in group:
            found.append(cue)
    return found


def block_text(fmt, block):
    text = fmt.format(
        name=block["name"],
        start=nstr(block["start_size_pt"]),
        change=nstr(block["change_pt"]),
        cue=block["cue"],
    )
    if not has_phrase(text, block["name"]):
        raise SystemExit(1)
    if not has_phrase(text, block["cue"]):
        raise SystemExit(1)
    if not has_number(text, block["start_size_pt"]):
        raise SystemExit(1)
    if not has_number(text, block["change_pt"]):
        raise SystemExit(1)
    for cue in all_cues():
        if cue != block["cue"] and has_phrase(text, cue):
            raise SystemExit(1)
    return text


def render(index, meta, blocks):
    slot = index % 10
    top = HEADERS[slot].format(**meta)
    bottom = FOOTERS[slot].format(**meta)
    shell = top + "\n" + bottom
    for cue in all_cues():
        if has_phrase(shell, cue):
            raise SystemExit(1)
    chunks = [block_text(BLOCK_FMTS[slot], block) for block in blocks]
    return top + "\n\n" + "\n\n".join(chunks) + "\n\n" + bottom + "\n"


def build_row(seed, index):
    draw = Draw(seed, index)
    meta = {
        "shop": draw.choice(SHOPS),
        "job": draw.choice(JOBS),
        "piece": draw.choice(PIECES),
        "operator": draw.choice(OPERATORS),
        "press": draw.choice(PRESSES),
        "page_label": "Page " + str(draw.choice(PAGE_NUMS)),
    }
    count, kind, signs = ROW_PLANS[index % len(ROW_PLANS)]
    names = take_names(draw, count)
    blocks = []
    for j in range(count):
        position = POSITIONS[(index + j) % 3]
        cue = CUES[position][(index + j) % 2]
        start, change = pick_pair(draw, kind, signs[j])
        blocks.append({
            "name": names[j],
            "start_size_pt": start,
            "change_pt": change,
            "position": position,
            "cue": cue,
        })
    if (index % 10) % 2 == 1:
        blocks.reverse()
    text = render(index, meta, blocks)
    if index >= 10:
        text += "Lot tag " + LOT[index % 10] + " wing " + WING[(index // 10) % 4] + "\n"
    facts_blocks = []
    for block in blocks:
        facts_blocks.append({
            "name": block["name"],
            "start_size_pt": block["start_size_pt"],
            "change_pt": block["change_pt"],
            "position": block["position"],
        })
    return {
        "id": "v-t1374-{0:02d}".format(index),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "page_label": meta["page_label"],
            "blocks": facts_blocks,
        },
    }


def valid_id(value):
    if not isinstance(value, str) or not value.startswith("v-"):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        letter = ("a" <= ch <= "z") or ("A" <= ch <= "Z")
        if not (letter or ch.isdigit() or ch == "-"):
            return False
    return True


def wording_key(text):
    parts = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isdigit():
            while i < n and text[i].isdigit():
                i += 1
            parts.append("0")
        elif ch.isspace():
            while i < n and text[i].isspace():
                i += 1
            parts.append(" ")
        else:
            parts.append(ch)
            i += 1
    return "".join(parts).strip()


def fold_input(text):
    return " ".join(text.lower().split())


def check_rows(rows):
    seen_ids = set()
    seen_inputs = set()
    wording = {}
    positions = set()
    for row in rows:
        if list(row.keys()) != ["id", "sample_no", "input", "facts"]:
            raise SystemExit(1)
        if not valid_id(row["id"]) or row["id"] in seen_ids:
            raise SystemExit(1)
        seen_ids.add(row["id"])
        if row["sample_no"] != SAMPLE_NO or isinstance(row["sample_no"], bool):
            raise SystemExit(1)
        text = row["input"]
        if not isinstance(text, str):
            raise SystemExit(1)
        folded = fold_input(text)
        if folded in seen_inputs:
            raise SystemExit(1)
        seen_inputs.add(folded)
        key = wording_key(text)
        wording[key] = wording.get(key, 0) + 1
        low = text.lower()
        for phrase in NEEDED:
            if phrase not in low:
                raise SystemExit(1)
        facts = row["facts"]
        if list(facts.keys()) != ["page_label", "blocks"]:
            raise SystemExit(1)
        label = facts["page_label"]
        if not isinstance(label, str) or label.strip() == "" or label != label.strip():
            raise SystemExit(1)
        if not has_phrase(text, label):
            raise SystemExit(1)
        blocks = facts["blocks"]
        if not isinstance(blocks, list) or not blocks:
            raise SystemExit(1)
        for block in blocks:
            if list(block.keys()) != ["name", "start_size_pt", "change_pt", "position"]:
                raise SystemExit(1)
            name = block["name"]
            if not isinstance(name, str) or name.strip() == "" or name != name.strip():
                raise SystemExit(1)
            if not has_phrase(text, name):
                raise SystemExit(1)
            for field in ("start_size_pt", "change_pt"):
                number = block[field]
                if isinstance(number, bool) or not isinstance(number, (int, float)):
                    raise SystemExit(1)
                if not has_number(text, number):
                    raise SystemExit(1)
            position = block["position"]
            if position not in CUES:
                raise SystemExit(1)
            if not any(has_phrase(text, cue) for cue in CUES[position]):
                raise SystemExit(1)
            positions.add(position)
    if len(rows) >= 2 and len(positions) < 2:
        raise SystemExit(1)
    if len(rows) >= 2:
        for count in wording.values():
            if count * 2 > len(rows):
                raise SystemExit(1)


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    for count, kind, signs in ROW_PLANS:
        if len(signs) != count or kind not in ("int", "dec", "mix"):
            raise SystemExit(1)
    rows = [build_row(args.seed, index) for index in range(args.per_task)]
    check_rows(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, allow_nan=False) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
