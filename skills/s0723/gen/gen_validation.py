import argparse
import hashlib
import json
import sys

SAMPLE_NO = 723

CUES = {
    "within": ("within tolerance", "at limit", "nominal"),
    "above": ("over limit", "above limit", "exceeds"),
    "below": ("under limit", "below limit", "short of"),
}

# Fixed status plan: every parameter uses within, above, and below on every seed.
PLAN = (
    (("within", "within", "within"), ("int", "int", "zero")),
    (("above", "below", "within"), ("hair", "tenth", "tenth")),
    (("below", "above", "above"), ("neg", "int", "int")),
    (("above", "within", "below"), ("int", "thou", "thou")),
    (("below", "below", "above"), ("hair", "tenth", "int")),
    (("within", "above", "below"), ("int", "neg", "tenth")),
    (("within", "within", "within"), ("thou", "int", "int")),
    (("below", "above", "below"), ("int", "neg", "zero")),
    (("within", "below", "above"), ("tenth", "int", "tenth")),
    (("above", "within", "below"), ("int", "zero", "neg")),
)

ORDERS = (
    ("fidelity", "brightness", "contrast"),
    ("brightness", "contrast", "fidelity"),
    ("contrast", "fidelity", "brightness"),
    ("fidelity", "contrast", "brightness"),
    ("contrast", "brightness", "fidelity"),
    ("brightness", "fidelity", "contrast"),
    ("fidelity", "brightness", "contrast"),
    ("brightness", "contrast", "fidelity"),
    ("contrast", "fidelity", "brightness"),
    ("fidelity", "contrast", "brightness"),
)

BASES = (
    "Quarry West", "Mesa Relay", "Birch Desk", "Lantern Local", "Sable Primary",
    "Cedar Backup", "Pylon Net", "Kiln Overnight", "Oak Gallery", "Vesper South",
    "Marlin Court", "Thorn Field", "Nimbus Bay", "Cinder Road", "Wren Alley",
    "Harbor Two", "Glass Wharf", "Perry Dock",
)
TAILS = ("", " Feed", " Link", " Cast", " Room")
SHOWS = (
    "Evening Market", "Civic Forum", "County Line", "Open Studio", "Town Square",
    "Night Music", "Road Report", "School Board", "Late Desk", "Glass Hour",
    "River Talk", "Maple Court",
)
PLACES = (
    "loft east", "rack west", "booth alley", "frame shop", "gallery cage",
    "uplink nook", "tape aisle", "plant south", "dock room", "kiln bay",
)
SHIFTS = ("overnight", "early", "swing", "late", "dawn", "midday", "evening", "fill-in")
OPS = ("N. Pell", "C. Ibarra", "H. Solano", "Y. Cho", "B. Adler", "F. Mensah", "L. Petrov", "W. Lang")
SLIPS = (
    "amber", "birch", "cinder", "dune", "elm", "flint", "grove", "heath", "iris", "juniper",
)
NAMES = ("fidelity", "brightness", "contrast")


def draw(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], "big")


class Bag:
    def __init__(self, seed, row):
        self.seed = seed
        self.n = row * 200

    def take(self, mod):
        value = draw(self.seed, self.n) % mod
        self.n += 1
        return value


def pick(bag, items):
    return items[bag.take(len(items))]


def relate(reading, limit):
    if reading == limit:
        return "within"
    if reading > limit:
        return "above"
    return "below"


def pack(tenths, comma):
    neg = tenths < 0
    whole, frac = divmod(abs(int(tenths)), 10)
    if frac == 0:
        raw = str(whole)
        show = f"{whole:,}" if comma and whole >= 1000 else raw
    else:
        raw = f"{whole}.{frac}"
        show = raw
    if neg:
        raw = "-" + raw
        show = "-" + show
    value = json.loads(raw)
    if json.dumps(value) != raw:
        raise RuntimeError("number dump mismatch")
    return show, value


def make_pair(bag, status, kind):
    comma = False
    if kind == "zero":
        if status == "within":
            reading = limit = 0
        elif status == "above":
            limit = 0
            reading = 10 * (1 + bag.take(25))
        else:
            reading = 0
            limit = 10 * (1 + bag.take(40))
    elif kind == "neg":
        if status == "within":
            limit = -10 * (1 + bag.take(60))
            reading = limit
        elif status == "above":
            # Both stay negative, and the meter is less negative than the mark.
            limit = -10 * (20 + bag.take(30))
            reading = limit + 10 * (1 + bag.take(5))
        else:
            limit = 10 * (1 + bag.take(40))
            reading = -10 * (1 + bag.take(40))
    elif kind == "thou":
        limit_whole = 1200 + bag.take(7000)
        delta = 1 + bag.take(250)
        if status == "within":
            reading_whole = limit_whole
        elif status == "above":
            reading_whole = limit_whole + delta
        else:
            reading_whole = limit_whole - delta
        reading, limit = reading_whole * 10, limit_whole * 10
        comma = True
    elif kind in ("tenth", "hair"):
        limit = 11 + bag.take(800)
        if limit % 10 == 0:
            limit += 1
        delta = 1 if kind == "hair" else 1 + bag.take(20)
        if status == "within":
            reading = limit
        elif status == "above":
            reading = limit + delta
        else:
            reading = limit - delta
    else:
        limit = 10 * bag.take(100)
        delta = 10 * (1 + bag.take(20))
        if status == "within":
            reading = limit
        elif status == "above":
            reading = limit + delta
        else:
            reading = limit - delta
    meter, meter_v = pack(reading, comma)
    mark, mark_v = pack(limit, comma)
    if relate(meter_v, mark_v) != status:
        raise RuntimeError("pair status drift")
    return meter, mark, meter_v, mark_v


def tid_from(n, style):
    if style == 0:
        return f"FEED-{n}"
    if style == 1:
        return f"AIR{n}"
    if style == 2:
        return f"HX-{n}-K"
    if style == 3:
        return f"SLOT-{n}"
    if style == 4:
        return f"M{n}R"
    return f"DAY-{n}"


def pick_tid(bag, banned, style):
    n = 9100 + bag.take(800)
    for _ in range(60):
        trial = 2400 + bag.take(6000)
        if trial not in banned:
            n = trial
            break
    guard = 0
    while n in banned and guard < 20:
        n += 1
        guard += 1
    return tid_from(n, style)


def bounded(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else " "
        after_i = i + len(phrase)
        after = text[after_i] if after_i < len(text) else " "
        if not before.isalnum() and not after.isalnum():
            return True
        start = i + 1


def limit_only_in_cues(text, cues):
    start = 0
    while True:
        i = text.find("limit", start)
        if i < 0:
            return True
        ok = False
        for cue in cues:
            j = cue.find("limit")
            if j < 0:
                continue
            begin = i - j
            if begin >= 0 and text[begin:begin + len(cue)] == cue:
                ok = True
                break
        if not ok:
            return False
        start = i + 5


def fold(text):
    out = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            while i < len(text) and text[i].isdigit():
                i += 1
            out.append("0")
        elif text[i].isspace():
            while i < len(text) and text[i].isspace():
                i += 1
            out.append(" ")
        else:
            out.append(text[i])
            i += 1
    return "".join(out).strip()


def doc_delivery(c):
    lines = [
        "HOP DELIVERY LOG",
        f"Slip {c['slip']} / {c['shift']} / {c['place']}",
        f"Program on the book: {c['show']}",
        f"Video transmission {c['tid']}",
        f"Release path {c['channel']}",
        "Board in use: video console control panel",
        f"Operator {c['op']} had to regulate fidelity, regulate brightness, and regulate contrast of video transmissions, using video console control panels, before this hop was released.",
        "Legend on this log: measured is the live meter, and configured mark is the notch held on the panel.",
        "The rehearsal scribble in the margin is void and was not used for this pass.",
        "",
    ]
    for name in c["order"]:
        item = c["params"][name]
        lines.extend([
            name,
            f"  measured {item['meter']}",
            f"  configured mark {item['mark']}",
            f"  desk flag {item['cue']}",
            "",
        ])
    lines.append(f"Path stayed on {c['channel']} through the segment. Audio embed was left with the sound bench.")
    lines.append(f"Signed {c['op']} after the picture pass.")
    return "\n".join(lines) + "\n"


def doc_diary(c):
    lines = [
        "MASTER CONTROL DIARY",
        f"{c['shift']} turn, {c['place']}, slip {c['slip']}",
        f"Show: {c['show']}",
        f"Booked transmission {c['tid']}",
        f"House path {c['channel']}",
        f"{c['op']} regulated the fidelity, regulated the brightness, and regulated the contrast of the video transmissions, using video console control panels.",
        "In this diary the measured meter is the live picture and the configured notch is what the panel was holding.",
        "A side note about the rehearsal is void.",
        "",
    ]
    for name in c["order"]:
        item = c["params"][name]
        lines.append(
            f"While regulating {name}, the configured notch sat at {item['mark']} and the measured meter sat at {item['meter']}."
        )
        lines.append(f"The booth flag for {name}: {item['cue']}.")
        lines.append("")
    lines.append(f"The path remained {c['channel']} until the break. No second picture pass was opened.")
    return "\n".join(lines) + "\n"


def doc_truck(c):
    lines = [
        "FLYAWAY WHITEBOARD",
        f"Truck parked at {c['place']} for {c['show']}",
        f"Shift {c['shift']}, slip {c['slip']}, tech {c['op']}",
        f"Air copy {c['tid']}",
        f"Destination name {c['channel']}",
        "Job on the board: regulate fidelity and regulate brightness and regulate contrast of video transmissions, using video console control panels in the truck.",
        "Whiteboard key: measured trace is the meter, configured stop is the panel setting.",
        "Chalk from the rehearsal was wiped and does not count.",
        "",
    ]
    for name in c["order"]:
        item = c["params"][name]
        lines.append(
            f"{name} / flag {item['cue']} / measured trace {item['meter']} / configured stop {item['mark']}"
        )
    lines.append("")
    lines.append(f"Leave the route on {c['channel']}. The shade stays with {c['op']}.")
    return "\n".join(lines) + "\n"


def doc_form(c):
    lines = [
        "DISCREPANCY FORM",
        f"Picture desk, {c['place']}",
        f"Slip {c['slip']} / {c['shift']}",
        f"Program {c['show']}",
        f"Traffic id {c['tid']}",
        f"Listed path {c['channel']}",
        "The form records work to regulate the fidelity, to regulate the brightness, and to regulate the contrast of video transmissions, using video console control panels.",
        "Box meaning: measured sample comes off the meter; configured detent is the held panel position.",
        "Earlier boxes were struck and are void.",
        "",
    ]
    for name in c["order"]:
        item = c["params"][name]
        lines.extend([
            f"---- {name} ----",
            f"measured sample {item['meter']}",
            f"configured detent {item['mark']}",
            f"call {item['cue']}",
            "",
        ])
    lines.append(f"Filed by {c['op']}. Path on the air copy remains {c['channel']}.")
    return "\n".join(lines) + "\n"


def doc_rundown(c):
    measured, marks, flags = [], [], []
    for name in c["order"]:
        item = c["params"][name]
        measured.append(f"{name} {item['meter']}")
        marks.append(f"{name} {item['mark']}")
        flags.append(f"{name} {item['cue']}")
    lines = [
        "PROGRAM RUNDOWN MARGIN",
        f"{c['show']} / {c['shift']} / {c['place']} / slip {c['slip']}",
        f"Pass id {c['tid']}",
        f"Air name {c['channel']}",
        f"Margin note from {c['op']}: regulate fidelity, regulate brightness, and regulate contrast of video transmissions, using video console control panels.",
        "Control order on this margin: " + ", ".join(c["order"]) + ".",
        "The first list is the measured needle. The second list is the configured tick. The third list is the desk flag.",
        "Scratch beside the rehearsal column is void.",
        "",
        "Measured needle",
        *measured,
        "",
        "Configured tick",
        *marks,
        "",
        "Desk flag",
        *flags,
        "",
        f"Stay on {c['channel']} for the rest of {c['show']}.",
    ]
    return "\n".join(lines) + "\n"


def doc_memo(c):
    lines = [
        "HANDOVER MEMO",
        f"To the incoming {c['shift']} board",
        f"From {c['op']} at {c['place']}",
        f"Slip {c['slip']}",
        f"Show left on the desk: {c['show']}",
        f"Log id {c['tid']}",
        f"Route {c['channel']}",
        "Before the handoff we did regulate fidelity, regulate brightness, and regulate contrast of video transmissions, using video console control panels.",
        "Memo key: measured window is the meter taken off the glass, and configured screw is the panel position we held.",
        "Ignore the void rehearsal line at the top of the scratch pad.",
        "",
    ]
    for name in c["order"]:
        item = c["params"][name]
        lines.append(
            f"{name}: configured screw {item['mark']}; measured window {item['meter']}; flag {item['cue']}"
        )
    lines.append("")
    lines.append(f"Incoming board keeps {c['channel']} until the next live break.")
    return "\n".join(lines) + "\n"


def doc_tape(c):
    lines = [
        "ALARM TAPE",
        f"Master bay printer, {c['place']}",
        f"Slip {c['slip']} during {c['shift']}",
        f"Show tagged {c['show']}",
        f"Circuit id {c['tid']}",
        f"Outgoing name {c['channel']}",
        "Printer cause: regulate fidelity, regulate brightness, and regulate contrast of video transmissions, using video console control panels.",
        "Printer key: measured blip is the meter, configured peg is the held stop, flag is the desk call.",
        f"A warmup line before the live pass was voided by {c['op']}.",
        "",
    ]
    for name in c["order"]:
        item = c["params"][name]
        lines.append(f"EVENT {name} measured blip {item['meter']}")
        lines.append(f"EVENT {name} configured peg {item['mark']}")
        lines.append(f"EVENT {name} flag {item['cue']}")
    lines.append("")
    lines.append(f"End of picture pass. Route left on {c['channel']}.")
    return "\n".join(lines) + "\n"


def doc_routing(c):
    lines = [
        "TRAFFIC ROUTING SLIP",
        f"Packet for {c['show']}",
        f"{c['op']} / {c['place']} / {c['shift']} / slip {c['slip']}",
        f"Packet id {c['tid']}",
        f"Circuit {c['channel']}",
        "Traffic ask: regulate fidelity, regulate brightness, and regulate contrast of video transmissions, using video console control panels, and attach this slip.",
        "Slip key: measured take is what the meter showed, configured notch is the panel mark we set.",
        "The courier copy of the rehearsal slip is void.",
        "",
    ]
    for name in c["order"]:
        item = c["params"][name]
        lines.extend([
            f"Control {name}",
            f"configured notch {item['mark']}",
            f"flag {item['cue']}",
            f"measured take {item['meter']}",
            "",
        ])
    lines.append(f"Delivered path {c['channel']}. No further picture move on this packet.")
    return "\n".join(lines) + "\n"


def doc_card(c):
    lines = [
        "PANEL MAINTENANCE CARD",
        f"Video console control panel at {c['place']}",
        f"Card slip {c['slip']}, {c['shift']} shift, tech {c['op']}",
        f"Program {c['show']}",
        f"Booked transmission {c['tid']}",
        f"Feed name {c['channel']}",
        "Card work: regulate fidelity, regulate brightness, and regulate contrast of video transmissions, using video console control panels.",
        "Card key: measured height is the meter after the pass, configured stop is the notch left on the knob.",
        "Shop notes from the dead rehearsal are void.",
        "",
    ]
    for name in c["order"]:
        item = c["params"][name]
        lines.extend([
            f"[{name}]",
            f"measured height {item['meter']}",
            f"configured stop {item['mark']}",
            f"tag {item['cue']}",
            "",
        ])
    lines.append(f"Card closed by {c['op']}. Feed left on {c['channel']}.")
    return "\n".join(lines) + "\n"


def doc_scope(c):
    lines = [
        "WAVEFORM SNAPSHOT",
        f"Scope parked at {c['place']} for {c['show']}",
        f"{c['shift']} shift, slip {c['slip']}, operator {c['op']}",
        f"Tape id {c['tid']}",
        f"Booked path {c['channel']}",
        "Snapshot during the pass to regulate fidelity, regulate brightness, and regulate contrast of video transmissions, using video console control panels.",
        "Snapshot key: measured dot is the scope meter, configured mark is the scale we held, flag is the call.",
        "The pretest snapshot was voided and is not this page.",
        "",
    ]
    for name in c["order"]:
        item = c["params"][name]
        lines.extend([
            name,
            f"flag {item['cue']}",
            f"configured mark {item['mark']}",
            f"measured dot {item['meter']}",
            "",
        ])
    lines.append(f"Hold {c['channel']} on the program out.")
    return "\n".join(lines) + "\n"


DOCS = (
    doc_delivery, doc_diary, doc_truck, doc_form, doc_rundown,
    doc_memo, doc_tape, doc_routing, doc_card, doc_scope,
)


def check_row(text, facts, params):
    if not bounded(text, facts["transmission_id"]):
        raise RuntimeError("missing transmission id")
    if not bounded(text, facts["channel"]):
        raise RuntimeError("missing channel")
    if bounded(text.lower(), "reading"):
        raise RuntimeError("used reading")
    needed = set()
    for name in NAMES:
        item = params[name]
        needed.add(item["cue"])
        if item["meter"] not in text or item["mark"] not in text:
            raise RuntimeError("missing number")
        if not bounded(text, item["cue"]):
            raise RuntimeError("missing cue")
    present = set()
    for cues in CUES.values():
        for cue in cues:
            if bounded(text, cue):
                present.add(cue)
    if present != needed:
        raise RuntimeError("cue set mismatch")
    if not limit_only_in_cues(text, needed):
        raise RuntimeError("stray limit")


def build(seed, row):
    bag = Bag(str(seed), row)
    statuses, kinds = PLAN[row % len(PLAN)]
    params = {}
    banned = set()
    for name, status, kind in zip(NAMES, statuses, kinds):
        meter, mark, meter_v, mark_v = make_pair(bag, status, kind)
        cue = CUES[status][(row + bag.take(3)) % 3]
        params[name] = {
            "meter": meter,
            "mark": mark,
            "cue": cue,
            "meter_v": meter_v,
            "mark_v": mark_v,
            "status": status,
        }
        for value in (meter_v, mark_v):
            if isinstance(value, int):
                banned.add(abs(value))
    tail = pick(bag, TAILS)
    base = pick(bag, BASES)
    if tail.strip() and tail.strip() in base:
        tail = ""
    channel = base + tail
    ctx = {
        "tid": pick_tid(bag, banned, row % 6),
        "channel": channel,
        "show": pick(bag, SHOWS),
        "place": pick(bag, PLACES),
        "shift": pick(bag, SHIFTS),
        "op": pick(bag, OPS),
        "slip": SLIPS[row % len(SLIPS)],
        "order": ORDERS[row % len(ORDERS)],
        "params": params,
    }
    text = DOCS[row % len(DOCS)](ctx)
    facts = {
        "transmission_id": ctx["tid"],
        "channel": channel,
        "parameters": {
            name: {
                "reading": params[name]["meter_v"],
                "limit": params[name]["mark_v"],
                "status": params[name]["status"],
            }
            for name in NAMES
        },
    }
    check_row(text, facts, params)
    return {
        "id": f"v-t723-{row:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def rows_for(seed, count):
    rows = [build(seed, i) for i in range(count)]
    seen_id, seen_in, seen_fold = set(), set(), set()
    for row in rows:
        if row["id"] in seen_id:
            raise RuntimeError("id collision")
        seen_id.add(row["id"])
        folded_in = " ".join(row["input"].lower().split())
        if folded_in in seen_in:
            raise RuntimeError("input collision")
        seen_in.add(folded_in)
        folded = fold(row["input"])
        if folded in seen_fold:
            raise RuntimeError("template collision")
        seen_fold.add(folded)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in rows_for(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
