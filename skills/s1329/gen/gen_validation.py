import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1329

TESTS = [
    ("Seat leakage test", "ml/min"),
    ("Actuator stroke test", "mm"),
    ("Hydrostatic shell test", "psig"),
    ("Packing leak test", "bubbles/min"),
    ("Backseat leakage test", "ml/min"),
    ("Spring bench set test", "psig"),
    ("Travel calibration test", "mm"),
    ("Shell pneumatic test", "psig"),
    ("Seat closure test", "ml/min"),
    ("Diaphragm leak test", "psig"),
    ("Zero offset test", "inches of water"),
    ("Bench set drift test", "psig"),
    ("Stem friction test", "lbf"),
    ("Positioner span test", "mm"),
]

FORCE_TESTS = {
    "neg_pass": ("Zero offset test", "inches of water"),
    "neg_fail": ("Bench set drift test", "psig"),
}

MATERIALS = [
    "Teflon seat ring",
    "O-ring kit",
    "Graphite packing ring",
    "Stem bushing",
    "Spiral wound gasket",
    "Actuator diaphragm",
    "Bonnet stud",
    "Positioner cam",
    "Lock washer",
    "Stem nut",
    "Cage retainer",
    "Lubricant cartridge",
]

REPAIRS = [
    "Replaced worn seat ring",
    "Recalibrated positioner",
    "Repacked valve stem",
    "Installed new diaphragm",
    "Lapped seating surface",
    "Tightened bonnet studs",
    "Rebuilt actuator yoke",
    "Changed stem bushing",
    "Reset travel stops",
    "Cleaned guide surfaces",
    "Fitted new cage retainer",
    "Set spring bench load",
]

PREFIXES = ["VLV", "CV", "PCV", "FCV", "HV", "LCV", "PRV", "XV", "BDV", "TCV", "PSV", "SDV"]
SUFFIXES = ["A", "B", "C", "K", "E", "H", "M", "R"]

BAYS = [
    "north crib",
    "south crib",
    "east bench",
    "west bench",
    "header bay",
    "condensate bay",
    "tank farm shop",
    "boiler feed shop",
    "manifold bench",
    "recirculation bench",
    "daylight bay",
    "night bay",
    "overhaul bench",
    "travel bench",
    "yoke bench",
    "seat bench",
]

PASS_CUES = ["PASS", "within limit"]
FAIL_CUES = ["FAIL", "exceeds limit"]

COUNTS = [
    (2, 2, 2),
    (3, 2, 2),
    (2, 3, 1),
    (4, 1, 3),
    (3, 2, 2),
    (1, 2, 2),
    (2, 3, 3),
    (3, 2, 1),
    (2, 1, 2),
    (4, 3, 2),
]

SMALL_QTY = [1, 3, 4, 6, 8, 9, 16, 18, 24, 36, 48, 60, 72]
LARGE_QTY = [1000, 1200, 1500, 1800, 2500, 2750, 3000, 3600, 4500]
NEG_QTY = [-3, -6, -9, -12, -15, -18]

HEADERS = (
    ("NORTH YARD VALVE CRIB", "Bench work packet"),
    ("From the night crew bench to the maintenance planner",),
    ("Logbook page, control valve crib",),
    ("Stores counter ticket stapled to the yoke",),
    ("Turnover certificate for the operating unit",),
    ("Shift handover, mechanical maintenance",),
    ("Job card copied off the shop clipboard",),
    ("CMMS closeout, text extract",),
    ("Superintendent walk-down notes",),
    ("Field removal and shop closeout",),
)

TEST_TITLES = (
    "Gauge sheet",
    "Checks after the seat work",
    "Margin from the gauge",
    "Acceptance checks",
    "Post-work checks",
    "Gauges left for the next crew",
    "Checks written on the card",
    "Gauge extract",
    "Yoke sheet I read",
    "Sheet still on the yoke",
)

MAT_TITLES = (
    "Stores window",
    "Bin withdrawal",
    "Pieces consumed",
    "Counter issue",
    "Material the job consumed",
    "Parts left on the bench",
    "Stores lines on the card",
    "Part extract",
    "Bin card I saw",
    "Parts consumed in the shop",
)

REP_TITLES = (
    "Work the fitter finished",
    "Work finished",
    "Corrections written up",
    "Repair punch list",
    "Completed work",
    "Work done this shift",
    "What got repaired",
    "Work extract",
    "Fitter writeup",
    "Shop work",
)

ORDERS = (
    ("tests", "materials", "repairs"),
    ("repairs", "materials", "tests"),
    ("materials", "repairs", "tests"),
    ("materials", "tests", "repairs"),
    ("repairs", "tests", "materials"),
    ("tests", "repairs", "materials"),
    ("materials", "repairs", "tests"),
    ("repairs", "tests", "materials"),
    ("tests", "materials", "repairs"),
    ("repairs", "materials", "tests"),
)

CLOSERS = (
    "Return the packet to the maintenance drawer when the line is signed back.",
    "Leave this note on the planner spike before the end of the shift.",
    "The log stays in the crib until the clerk copies it into the file.",
    "File the ticket under mechanical and not under projects.",
    "The certificate stays with the valve traveler.",
    "The bench is clear except for the traveler packet.",
    "The card goes back to the planner with the old packing in the bag.",
    "End of the closeout extract.",
    "I initialed the folder and left it on the clerk spike.",
    "The packet is complete for the maintenance file.",
)

RECORD_LINES = (
    "The clerk is to record the maintenance information from this packet, including the test results, the material usage, and the repairs made.",
    "Record the maintenance information in the valve file, including the test results, the material usage, and the repairs made.",
    "Record the maintenance information on this page: test results, material usage, and repairs made.",
    "Record the maintenance information off this ticket, including the test results, the material usage, and the repairs made.",
    "Record the maintenance information before the line is filled, including the test results, the material usage, and the repairs made.",
    "Record the maintenance information for the incoming crew, including the test results, the material usage, and the repairs made.",
    "Record the maintenance information from this card: test results, material usage, and repairs made.",
    "Record the maintenance information in the closeout: test results, material usage, and repairs made.",
    "Record the maintenance information from these notes, including the test results, the material usage, and the repairs made.",
    "Record the maintenance information from the pages below: test results, material usage, and repairs made.",
)


def mix(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, "big")


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        value = mix(self.seed, self.n)
        self.n += 1
        return value

    def below(self, span):
        return self.take() % span


def fail(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


def lines(*parts):
    return "\n".join(parts)


def fmt_tenths(k):
    sign = "-" if k < 0 else ""
    k = abs(k)
    return sign + str(k // 10) + "." + str(k % 10)


def fmt_qty(qty):
    sign = "-" if qty < 0 else ""
    digits = str(abs(qty))
    groups = []
    while digits:
        groups.append(digits[-3:])
        digits = digits[:-3]
    return sign + ",".join(reversed(groups))


def bay_name(index):
    if index < len(BAYS):
        return BAYS[index]
    alpha = "abcdefghijklmnop"
    return "spare " + alpha[index % 16] + alpha[(index // 16) % 16] + " bench"


def pick_many(bag, pool, count):
    chosen = []
    guard = 0
    while len(chosen) < count and guard < 80:
        guard += 1
        item = pool[bag.below(len(pool))]
        if item not in chosen:
            chosen.append(item)
    if len(chosen) < count:
        for item in pool:
            if item not in chosen:
                chosen.append(item)
            if len(chosen) == count:
                break
    return chosen


def outcomes_for(index, count):
    kind = index % 5
    if kind == 0:
        return ["pass"] * count
    if kind == 1:
        return ["fail"] * count
    if kind == 2:
        return ["fail" if j == 0 else "pass" for j in range(count)]
    if kind == 3:
        return ["pass" if j % 2 == 0 else "fail" for j in range(count)]
    return ["fail" if j % 2 == 0 else "pass" for j in range(count)]


def special_for(index, outcomes):
    specs = [None] * len(outcomes)
    if index % 10 == 0 and outcomes:
        specs[0] = "equal"
    elif index % 10 == 4:
        for j, outcome in enumerate(outcomes):
            if outcome == "pass":
                specs[j] = "neg_pass"
                break
    elif index % 10 == 8:
        for j, outcome in enumerate(outcomes):
            if outcome == "fail":
                specs[j] = "neg_fail"
                break
    return specs


def pos_tenths(bag):
    return bag.below(50) * 10 + (bag.below(9) + 1)


def choose_pair(bag, outcome, special):
    if special == "equal":
        value = pos_tenths(bag)
        return value, value
    if special == "neg_pass":
        return -pos_tenths(bag), pos_tenths(bag)
    if special == "neg_fail":
        limit = -pos_tenths(bag)
        reading = limit + 1 + bag.below(30)
        if reading % 10 == 0:
            reading += 1
        return reading, limit
    if outcome == "pass":
        limit = pos_tenths(bag)
        gap = 1 + bag.below(12)
        reading = limit - gap
        if reading <= 0 or reading % 10 == 0:
            alt = limit - 1
            if alt > 0 and alt % 10 != 0:
                reading = alt
            else:
                alt = limit - 2
                reading = alt if alt > 0 and alt % 10 != 0 else limit
        return reading, limit
    limit = pos_tenths(bag)
    reading = limit + 1 + bag.below(20)
    if reading % 10 == 0:
        reading += 1
    return reading, limit


def take_pair(bag, outcome, special, used):
    for _ in range(50):
        reading_k, limit_k = choose_pair(bag, outcome, special)
        if reading_k % 10 == 0 or limit_k % 10 == 0:
            continue
        if outcome == "pass" and reading_k > limit_k:
            continue
        if outcome == "fail" and reading_k <= limit_k:
            continue
        reading_s = fmt_tenths(reading_k)
        limit_s = fmt_tenths(limit_k)
        fresh = {reading_s, limit_s}
        if fresh & used:
            continue
        used |= fresh
        return reading_s, limit_s
    fail("numbers")


def take_qty(bag, banned, kind):
    pool = {"small": SMALL_QTY, "large": LARGE_QTY, "neg": NEG_QTY}[kind]
    choices = [qty for qty in pool if qty not in banned and abs(qty) not in banned]
    if not choices:
        qty = 72
        while qty in banned or abs(qty) in banned:
            qty += 6
        choices = [qty]
    picked = choices[bag.below(len(choices))]
    banned.add(picked)
    banned.add(abs(picked))
    return picked


def make_date(bag, index, used):
    for _ in range(40):
        year = 2024 + bag.below(3)
        month = 1 + bag.below(12)
        day = 1 + bag.below(28)
        text = f"{year:04d}-{month:02d}-{day:02d}"
        if text not in used:
            used.add(text)
            return text, {year, month, day}
    step = 0
    year = 2024
    month = 1
    day = 1
    text = ""
    while step < 400:
        year = 2024 + ((index + step) % 3)
        month = 1 + ((index + step) % 12)
        day = 1 + ((index + step) % 27)
        text = f"{year:04d}-{month:02d}-{day:02d}"
        if text not in used:
            break
        step += 1
    if text in used:
        fail("date")
    used.add(text)
    return text, {year, month, day}


def make_unit(bag, index, used):
    for _ in range(40):
        prefix = PREFIXES[bag.below(len(PREFIXES))]
        serial = 7000 + bag.below(2000)
        suffix = SUFFIXES[bag.below(len(SUFFIXES))]
        kind = index % 3
        if kind == 0:
            text = prefix + "-" + str(serial) + "-" + suffix
        elif kind == 1:
            text = prefix + "-" + str(serial)
        else:
            text = prefix + str(serial) + "-" + suffix
        if text not in used:
            used.add(text)
            return text, serial
    serial = 9000 + index
    text = "VLV-" + str(serial) + "-Q"
    while text in used:
        serial += 1
        text = "VLV-" + str(serial) + "-Q"
    used.add(text)
    return text, serial


def assign_tests(bag, count, specials):
    forced = {}
    excluded = []
    for j, spec in enumerate(specials):
        if spec in FORCE_TESTS:
            forced[j] = FORCE_TESTS[spec]
            excluded.append(FORCE_TESTS[spec])
    pool = [item for item in TESTS if item not in excluded]
    picked = pick_many(bag, pool, count - len(forced))
    cursor = 0
    chosen = []
    for j in range(count):
        if j in forced:
            chosen.append(forced[j])
        else:
            chosen.append(picked[cursor])
            cursor += 1
    return chosen


def render_test(style, item):
    name = item["test_name"]
    dial = item["reading_s"]
    ceiling = item["limit_s"]
    cue = item["cue"]
    uom = item["uom"]
    if style == 0:
        body = (
            name + " on the bench gauge landed at " + dial + " " + uom + ".",
            "Shop ceiling for " + name + " is capped at " + ceiling + " " + uom + ".",
            "Disposition " + cue + ".",
        )
    elif style == 1:
        body = (
            "After warmup, " + name + " showed " + dial + " " + uom + " on the dial.",
            "Allowable ceiling " + ceiling + " " + uom + " for " + name + ".",
            "Call " + cue + ".",
        )
    elif style == 2:
        body = (
            "Gauge note, " + name + ", dial " + dial + " " + uom + ".",
            "Do not accept past " + ceiling + " " + uom + " on " + name + ".",
            "Mark " + cue + ".",
        )
    elif style == 3:
        body = (
            "Acceptance ceiling " + ceiling + " " + uom + " on " + name + ".",
            "Dial afterward " + dial + " " + uom + " for " + name + ".",
            "Marked " + cue + ".",
        )
    elif style == 4:
        body = (
            "The " + name + " came back at " + dial + " " + uom + " once the bench air was steady.",
            "Acceptance ceiling capped at " + ceiling + " " + uom + " per the shop standard on " + name + ".",
            "Result " + cue + ".",
        )
    elif style == 5:
        body = (
            "Handover gauge " + name + " sat at " + dial + " " + uom + ".",
            "Handover ceiling sat at " + ceiling + " " + uom + " for the same " + name + ".",
            "Handover mark " + cue + ".",
        )
    elif style == 6:
        body = (
            "Clipboard line " + name + " shows dial " + dial + " " + uom + " after the seat work.",
            "Clipboard ceiling " + ceiling + " " + uom + " applies to " + name + ".",
            "Clipboard mark " + cue + ".",
        )
    elif style == 7:
        body = (
            "Extract ceiling " + ceiling + " " + uom + " written for " + name + " after assembly.",
            "Extract dial " + dial + " " + uom + " taken on " + name + ".",
            "Extract mark " + cue + ".",
        )
    elif style == 8:
        body = (
            "On the yoke sheet, " + name + " landed at " + dial + " " + uom + " while I watched.",
            "The ceiling written beside " + name + " is capped at " + ceiling + " " + uom + ".",
            "The fitter had already marked " + cue + ".",
        )
    else:
        body = (
            "Yoke ceiling capped at " + ceiling + " " + uom + " for " + name + ".",
            "Yoke sheet, I read " + dial + " " + uom + " off the gauge for " + name + ".",
            "Yoke disposition " + cue + ".",
        )
    return lines(*body)


def render_mat(style, material, qty_s):
    if qty_s.startswith("-"):
        frames = (
            "Cage return posted " + qty_s + " for " + material + ".",
            "Return slip shows " + qty_s + " against " + material + ".",
            "Posted " + qty_s + " back to stores for " + material + ".",
            "Counter return " + qty_s + " on " + material + ".",
            "Traveler return " + qty_s + " for " + material + ".",
            "Bench return " + qty_s + " for " + material + ".",
            "Card return " + qty_s + " on " + material + ".",
            "Extract return " + qty_s + " for " + material + ".",
            "I saw return " + qty_s + " under " + material + ".",
            "Shop return " + qty_s + " for " + material + ".",
        )
    else:
        frames = (
            "Pulled " + qty_s + " from the cage for " + material + ".",
            "The bin card for " + material + " shows " + qty_s + " withdrawn for this job.",
            "Consumed " + qty_s + " while fitting " + material + ".",
            "Counter handed " + material + " across as " + qty_s + ".",
            "Traveler lists " + qty_s + " under " + material + ".",
            "Counted " + qty_s + " for the drawn " + material + ".",
            "Issued " + material + " as " + qty_s + " on the card.",
            "Part row " + material + " drawn as " + qty_s + ".",
            "Bin card under " + material + " had " + qty_s + " on it.",
            "Fitting " + material + " took " + qty_s + " from stores.",
        )
    return frames[style]


def render_rep(style, repair):
    frames = (
        "Job line: " + repair + ".",
        "Finished this item, " + repair + ".",
        "Writeup says " + repair + ".",
        "Punch item, " + repair + ".",
        "Certificate line, " + repair + ".",
        "Shift work, " + repair + ".",
        "Card note, " + repair + ".",
        "Closeout line, " + repair + ".",
        "Fitter wrote " + repair + ".",
        "Shop line, " + repair + ".",
    )
    return frames[style]


def intro_text(style, unit_id, service_date, bay):
    record = RECORD_LINES[style]
    if style == 0:
        return lines(
            "Asset on the yoke tag: " + unit_id,
            "Folder date: " + service_date,
            "Worked at the " + bay + ". " + record + " The valve came off the condensate header with a stiff handwheel and wet packing.",
        )
    if style == 1:
        return lines(
            "Night note from the " + bay + " after the tank farm outage.",
            "Service date " + service_date,
            "Valve " + unit_id,
            record + " The actuator was sluggish and the stem packing was wet.",
        )
    if style == 2:
        return lines(
            service_date,
            "Tag " + unit_id,
            "Page for the " + bay + ". The shop was dry on the day shift. " + record + " The valve had been dripping at the stem before it was pulled.",
        )
    if style == 3:
        return lines(
            "Valve " + unit_id + " sits on the counter at the " + bay + ". The fitter is stacking the old packing beside the vise. " + record,
            "Service date " + service_date,
        )
    if style == 4:
        return lines(
            "Asset " + unit_id + " may go back on the header.",
            "Service date " + service_date,
            "Shop spot is the " + bay + ". " + record,
        )
    if style == 5:
        return lines(
            "Outgoing crew finished " + unit_id + " at the " + bay + " and cleared the bench.",
            "Service date in the book: " + service_date,
            "Incoming crew should not reopen the body. " + record,
        )
    if style == 6:
        return lines(
            "Clipboard at the " + bay + ".",
            "Valve " + unit_id,
            "Date on the card " + service_date,
            "Operations said the valve would not hold on the boiler feed recirculation line. " + record,
        )
    if style == 7:
        return lines(
            "Equipment " + unit_id,
            "Completed " + service_date,
            "Extract site is the " + bay + ". Planner group is mechanical. The field complaint was a soft seat and a wet stem. There was no hot work on this job. " + record,
        )
    if style == 8:
        return lines(
            "I checked the crib file for " + unit_id + " at the " + bay + ".",
            "Service date on the folder: " + service_date,
            "The old packing was already in a bag. " + record,
        )
    return lines(
        "The crew pulled the valve during the header outage and rolled it to the " + bay + ". Isolation was already hung. There was no welding.",
        "Service date " + service_date,
        "Equipment tag " + unit_id,
        record,
    )


def document(style, bay, unit_id, service_date, tests, materials, repairs):
    test_block = "\n\n".join(render_test(style, item) for item in tests)
    mat_block = "\n".join(render_mat(style, item["material"], item["qty_s"]) for item in materials)
    rep_block = "\n".join(render_rep(style, item["repair"]) for item in repairs)
    titled = {
        "tests": TEST_TITLES[style] + "\n" + test_block,
        "materials": MAT_TITLES[style] + "\n" + mat_block,
        "repairs": REP_TITLES[style] + "\n" + rep_block,
    }
    middle = "\n\n".join(titled[key] for key in ORDERS[style])
    return lines(lines(*HEADERS[style]), intro_text(style, unit_id, service_date, bay), middle, CLOSERS[style]) + "\n"


def has_phrase(text, phrase):
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before_ok = at == 0 or not (text[at - 1].isalnum() or text[at - 1] == "_")
        end = at + len(phrase)
        after_ok = end == len(text) or not (text[end].isalnum() or text[end] == "_")
        if before_ok and after_ok:
            return True
        start = at + 1


def has_number(text, formatted):
    start = 0
    digits = "0123456789"
    while True:
        at = text.find(formatted, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ""
        end = at + len(formatted)
        after = text[end] if end < len(text) else ""
        if formatted[0] == "-":
            before_ok = before == "" or not (before.isalnum() or before == "_")
        else:
            before_ok = before not in digits and before != "-"
        after_ok = after not in digits
        if before_ok and after_ok:
            return True
        start = at + 1


def require(text, phrase):
    if not has_phrase(text, phrase):
        fail("missing phrase")


def require_num(text, formatted):
    if not has_number(text, formatted):
        fail("missing number")


def row_ident(index, per_task):
    width = max(2, len(str(max(per_task - 1, 0))))
    return "v-t1329-" + str(index).zfill(width)


def build_row(bag, index, per_task, used_units, used_dates):
    style = index % 10
    n_tests, n_mats, n_reps = COUNTS[style]
    unit_id, serial = make_unit(bag, index, used_units)
    service_date, banned = make_date(bag, index, used_dates)
    banned = set(banned)
    banned.add(serial)
    outcomes = outcomes_for(index, n_tests)
    specials = special_for(index, outcomes)
    picked = assign_tests(bag, n_tests, specials)
    if not (len(picked) == n_tests == len(outcomes) == len(specials)):
        fail("tests")
    used_text = set()
    tests = []
    fact_tests = []
    for j in range(n_tests):
        outcome = outcomes[j]
        reading_s, limit_s = take_pair(bag, outcome, specials[j], used_text)
        name, uom = picked[j]
        cue = (PASS_CUES if outcome == "pass" else FAIL_CUES)[(index + j) % 2]
        tests.append({
            "test_name": name,
            "reading_s": reading_s,
            "limit_s": limit_s,
            "cue": cue,
            "uom": uom,
        })
        fact_tests.append({
            "test_name": name,
            "reading": float(reading_s),
            "limit": float(limit_s),
            "outcome": outcome,
        })
    kinds = ["small"] * n_mats
    if n_mats and style in (1, 5, 9):
        kinds[0] = "large"
    if n_mats and style == 6:
        kinds[0] = "neg"
    mat_names = pick_many(bag, MATERIALS, n_mats)
    rep_names = pick_many(bag, REPAIRS, n_reps)
    if len(mat_names) != n_mats or len(rep_names) != n_reps:
        fail("lists")
    materials = []
    fact_mats = []
    for kind, material in zip(kinds, mat_names):
        qty = take_qty(bag, banned, kind)
        qty_s = fmt_qty(qty)
        materials.append({"material": material, "qty_s": qty_s})
        fact_mats.append({"material": material, "quantity": qty})
    repairs = [{"repair": repair} for repair in rep_names]
    text = document(style, bay_name(index), unit_id, service_date, tests, materials, repairs)
    require(text, unit_id)
    require(text, service_date)
    for item in tests:
        require(text, item["test_name"])
        require(text, item["cue"])
        require_num(text, item["reading_s"])
        require_num(text, item["limit_s"])
    for item in materials:
        require(text, item["material"])
        require_num(text, item["qty_s"])
    for item in repairs:
        require(text, item["repair"])
    ident = row_ident(index, per_task)
    if not ident.startswith("v-") or not (1 <= len(ident) - 2 <= 40):
        fail("id")
    return {
        "id": ident,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "unit_id": unit_id,
            "service_date": service_date,
            "test_results": fact_tests,
            "material_usage": fact_mats,
            "repairs": repairs,
        },
    }


def wording(text):
    out = []
    prev = False
    for ch in text:
        if ch.isdigit():
            if not prev:
                out.append("0")
            prev = True
        else:
            prev = False
            out.append(ch)
    return " ".join("".join(out).split())


def build_rows(seed, per_task):
    bag = Bag(seed)
    used_units = set()
    used_dates = set()
    rows = [build_row(bag, index, per_task, used_units, used_dates) for index in range(per_task)]
    seen_id = set()
    seen_in = set()
    seen_word = {}
    outcomes = set()
    for row in rows:
        if row["id"] in seen_id:
            fail("id")
        seen_id.add(row["id"])
        folded = " ".join(row["input"].split()).lower()
        if folded in seen_in:
            fail("input")
        seen_in.add(folded)
        key = wording(row["input"])
        seen_word[key] = seen_word.get(key, 0) + 1
        for test in row["facts"]["test_results"]:
            outcomes.add(test["outcome"])
    if len(rows) >= 2:
        if max(seen_word.values()) > len(rows) // 2:
            fail("variety")
        if outcomes != {"pass", "fail"}:
            fail("enum")
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
