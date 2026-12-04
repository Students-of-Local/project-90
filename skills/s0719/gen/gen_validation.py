import argparse
import hashlib
import json


EQUIPMENT = [
    "Orchestra Pit Snake",
    "Foyer Display Wall",
    "Green Room Playback",
    "Catwalk Dimmer Rack",
    "Scoreboard Feed Path",
    "Loading Dock Intercom",
    "Mezzanine Center Horn",
    "News Desk Teleprompter",
    "Dance Floor Washbar",
    "Press Riser Camera",
    "Piano Lid Microphone",
    "Broadcast Iso Recorder",
    "Caption Encoder Chassis",
    "Wing Left Hang",
    "Edit Bay Cart",
    "Kiosk Panel West",
    "Loft Vocal Capsule",
    "Remote Truck Desk",
    "Outdoor Delay Tower",
    "Gallery Router Frame",
    "Followspot Rail Box",
    "Stream Rack Alpha",
    "Classroom Cart West",
    "Booth Multitrack Deck",
]

SUPERVISORS = [
    "Helen Cho",
    "Marcus Webb",
    "Nora Feldman",
    "Theo March",
    "Elise Grant",
    "Ivan Petrov",
    "Ruth Keller",
    "Samir Shah",
    "Riley Brooks",
    "Quinn Adler",
    "Morgan Ellis",
    "Jordan Hale",
    "Patrick Nguyen",
    "Simone Alvarez",
    "Andre Wallace",
    "Lila Berg",
    "Hassan Darwish",
    "June Pell",
    "Victor Lang",
    "Naomi Frost",
    "Colin Ivers",
    "Beatrice Holm",
    "Yusuf Demir",
    "Gail Hopper",
]

SYMPTOMS = [
    "hum on the left bus",
    "no picture after the lunch break",
    "audio drops every few minutes",
    "warm smell at the rack",
    "stuck fader near the middle",
    "flicker across the center image",
    "buzz when the mic opens",
    "fan louder than last week",
    "frozen frame on the screen",
    "channel strip silent",
    "wobble in the pan head",
    "static on the program bus",
]

PLACES = [
    "house left shelf",
    "booth shelf",
    "gallery north wall",
    "dock cage",
    "pit corner",
    "truck bay",
    "catwalk basket",
    "podium base",
]

WINGS = [
    "north hall",
    "south hall",
    "west barn",
    "east barn",
    "upper floor",
    "lower floor",
    "court annex",
    "garden room",
]

TAGS = [
    "slate",
    "linen",
    "cedar",
    "amber",
    "quartz",
    "birch",
    "cobalt",
    "maple",
    "indigo",
    "flint",
]

REPAIR_CUES = {
    "adjustment": ["adjustment", "re-seat and clean", "recalibrate"],
    "part_swap": ["swap part", "replace cable", "replace fuse", "replace lamp"],
    "component_repair": ["bench repair", "component repair", "rewind motor"],
    "replacement": ["unit replacement", "beyond repair", "replace the whole unit"],
}

STATUS_CUES = {
    "in_service": ["still in service", "usable"],
    "out_of_service": ["out of service", "pulled from use"],
}

# Each row fixes the decision mix (cost against the limit, whole-unit work, floor condition).
# Names, cue phrases, and dollar figures still move with the seed.
SCENARIOS = [
    [
        ("adjustment", "below", "in_service", "A"),
        ("replacement", "below", "out_of_service", "B"),
        ("part_swap", "above", "in_service", "A"),
    ],
    [
        ("component_repair", "equal", "out_of_service", "A"),
        ("part_swap", "just_below", "out_of_service", "B"),
        ("replacement", "below", "in_service", "C"),
        ("adjustment", "above", "in_service", "B"),
    ],
    [
        ("component_repair", "above", "in_service", "A"),
        ("part_swap", "below", "out_of_service", "B"),
    ],
    [
        ("replacement", "above", "out_of_service", "A"),
        ("component_repair", "below", "in_service", "B"),
        ("adjustment", "equal", "out_of_service", "A"),
    ],
    [
        ("part_swap", "above", "out_of_service", "A"),
    ],
    [
        ("replacement", "equal", "in_service", "A"),
        ("part_swap", "equal", "out_of_service", "B"),
        ("adjustment", "just_below", "in_service", "A"),
        ("component_repair", "above", "out_of_service", "C"),
    ],
    [
        ("adjustment", "above", "out_of_service", "A"),
        ("replacement", "below", "out_of_service", "B"),
        ("part_swap", "below", "in_service", "A"),
    ],
    [
        ("component_repair", "just_below", "in_service", "A"),
        ("replacement", "above", "in_service", "B"),
    ],
    [
        ("part_swap", "below", "out_of_service", "A"),
        ("adjustment", "above", "in_service", "B"),
        ("component_repair", "equal", "out_of_service", "A"),
        ("replacement", "below", "in_service", "C"),
        ("part_swap", "above", "out_of_service", "B"),
    ],
    [
        ("adjustment", "below", "out_of_service", "A"),
        ("part_swap", "just_below", "in_service", "B"),
        ("component_repair", "below", "out_of_service", "C"),
    ],
]


class Bag:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def draw(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], "big")

    def pick(self, seq):
        return seq[self.draw() % len(seq)]

    def randint(self, lo, hi):
        return lo + self.draw() % (hi - lo + 1)


def take(bag, pool, k):
    arr = list(pool)
    for i in range(k):
        j = i + bag.randint(0, len(arr) - i - 1)
        arr[i], arr[j] = arr[j], arr[i]
    return arr[:k]


def money(amount, style):
    plain = str(amount)
    comma = f"{amount:,}"
    return [plain, "$" + plain, "$" + comma, "USD " + comma][style]


def next_phrase(bag, seen, mapping, value):
    opts = mapping[value]
    i = seen.get(value, 0)
    seen[value] = i + 1
    shift = bag.randint(0, len(opts) - 1)
    return opts[(i + shift) % len(opts)]


def pick_cost(bag, kind, limit, used):
    if kind == "equal":
        return limit
    if kind == "just_below":
        used.add(limit - 1)
        return limit - 1
    if kind == "below":
        for _ in range(40):
            cand = bag.randint(1000, limit - 2)
            if cand not in used and cand != limit - 1:
                used.add(cand)
                return cand
        cand = 1000
        while cand < limit and (cand in used or cand == limit - 1):
            cand += 1
        used.add(cand)
        return cand
    for _ in range(40):
        cand = bag.randint(limit + 1, 9999)
        if cand not in used:
            used.add(cand)
            return cand
    cand = 9999
    while cand > limit and cand in used:
        cand -= 1
    used.add(cand)
    return cand


def layout_invoice(ctx):
    lines = [
        "NORTHLINE SCENIC SUPPLY",
        "Commercial invoice clipped to the house roster",
        f"Job site {ctx['wing']}",
        f"Clerk packet {ctx['stamp']}",
        "",
        "Facilities binder tab 4, stapled to the back of this invoice.",
        f"A written quote that reaches {ctx['limit_s']} or more counts as major work, and the house lead named on that line is told the same day.",
        "",
        "Lines stay in the order the shop logged them.",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines += [
            "",
            f"Line {n}. Gear on the invoice: {it['equipment']}. Symptom: {it['symptom']}.",
            f"House lead {it['supervisor']} owns this line.",
            f"Shop wording: {it['repair_cue']}.",
            f"The paperwork shows {it['cost_s']} for the visit at {it['place']} today.",
            f"Today the piece is {it['status_cue']}.",
        ]
    lines += ["", f"End of invoice. File mark {ctx['tag']}."]
    return "\n".join(lines)


def layout_log(ctx):
    lines = [
        "BROOKSIDE COUNCIL CHAMBER",
        "Engineering discrepancy log for the municipal feed",
        f"Room {ctx['wing']}",
        f"Log serial {ctx['stamp']}",
        "",
        f"Patchbay card: once a quote hits {ctx['limit_s']}, the job counts as major work.",
        "Entries stay in the order they were written on the overnight sheet.",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines += [
            "",
            f"Entry {n}. Condition written on the sheet: {it['status_cue']}.",
            f"The overnight sheet lists {it['cost_s']} for the visit at {it['place']} today.",
            f"Gear named {it['equipment']}. Symptom: {it['symptom']}.",
            f"Bench note: {it['repair_cue']}.",
            f"House lead on the card: {it['supervisor']}.",
        ]
    lines += ["", f"Log closed. File mark {ctx['tag']}."]
    return "\n".join(lines)


def layout_minutes(ctx):
    lines = [
        "LANTERN FILM STAGE",
        "Production meeting notes",
        f"Call held in the {ctx['wing']}",
        f"Minutes id {ctx['stamp']}",
        "",
        "Gear faults were copied off the shop whiteboard in the order listed.",
        f"Facilities binder: quotes at {ctx['limit_s']} and upward count as major work for the lead named with the gear.",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines += [
            "",
            f"Agenda {n}. {it['supervisor']} reported {it['equipment']}.",
            f"Tonight it is {it['status_cue']}. Symptom noted: {it['symptom']}.",
            f"Shop wording: {it['repair_cue']}.",
            f"The minutes record {it['cost_s']} for the visit at {it['place']} today.",
        ]
    lines += ["", f"Meeting adjourned. File mark {ctx['tag']}."]
    return "\n".join(lines)


def layout_register(ctx):
    lines = [
        "HART AND PINE TECHNICAL",
        "Purchasing register for house audio-video",
        f"Delivery wing {ctx['wing']}",
        f"Register {ctx['stamp']}",
        "",
        f"Purchasing note: the figure {ctx['limit_s']} is where a quote becomes major work.",
        "Each row runs shop wording, then the quote, then the floor, then the lead, then the gear.",
        "",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines.append(
            f"Row {n}  shop wording {it['repair_cue']}  "
            f"quoted figure {it['cost_s']} for the visit at {it['place']} today  "
            f"floor today {it['status_cue']}  "
            f"house lead {it['supervisor']}  "
            f"gear {it['equipment']}  "
            f"symptom {it['symptom']}"
        )
    lines += ["", f"No rolled-up column is printed. File mark {ctx['tag']}."]
    return "\n".join(lines)


def layout_email(ctx):
    lines = [
        "From: booth desk",
        "To: facilities file",
        f"Subject: overnight note, {ctx['wing']}",
        f"Message id {ctx['stamp']}",
        "",
        "Notes below follow the order on the booth scratch pad.",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines += [
            "",
            f"Note {n}. The booth note lists {it['cost_s']} for the visit at {it['place']} today.",
            f"Tonight the gear is {it['status_cue']}.",
            f"House lead {it['supervisor']} has the call for {it['equipment']}.",
            f"Symptom: {it['symptom']}. Shop wording: {it['repair_cue']}.",
        ]
    lines += [
        "",
        f"Door card copied at the bottom of the note: major work starts when the quote hits {ctx['limit_s']}.",
        f"Sent from the booth. File mark {ctx['tag']}.",
    ]
    return "\n".join(lines)


def layout_school(ctx):
    lines = [
        "WEST ARBOR SCHOOL",
        "Plant office work-order copies",
        f"Building {ctx['wing']}",
        f"Batch {ctx['stamp']}",
        "",
        f"Plant office rule: any quote that meets or passes {ctx['limit_s']} counts as major work.",
        "Copies are stacked in log order.",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines += [
            "",
            f"Copy {n}",
            f"Gear {it['equipment']}. Symptom: {it['symptom']}.",
            f"Shop wording: {it['repair_cue']}.",
            f"Tonight it is {it['status_cue']}.",
            f"The plant copy lists {it['cost_s']} for the visit at {it['place']} today.",
            f"House lead {it['supervisor']}.",
        ]
    lines += ["", f"Copies filed. File mark {ctx['tag']}."]
    return "\n".join(lines)


def layout_kit(ctx):
    lines = [
        "RED MAPLE STAGING",
        "Remote kit sheet",
        f"Show site {ctx['wing']}",
        f"Kit id {ctx['stamp']}",
        "",
        f"Kit rule: a quote reaching {ctx['limit_s']} marks major work for the lead listed on the kit.",
        "Rows follow the order the trunk was checked.",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines.append(
            f"Trunk row {n}. House lead {it['supervisor']} signed the sheet. "
            f"Tonight the gear is {it['status_cue']}. "
            f"The kit sheet lists {it['cost_s']} for the visit at {it['place']} today. "
            f"Gear {it['equipment']}. Symptom: {it['symptom']}. "
            f"Shop wording: {it['repair_cue']}."
        )
    lines += ["", f"Trunk closed. File mark {ctx['tag']}."]
    return "\n".join(lines)


def layout_board(ctx):
    lines = [
        "OAK GALLERY",
        "Downtime board, transcribed at closing",
        f"Wing {ctx['wing']}",
        f"Board id {ctx['stamp']}",
        "",
        "Cards stay in board order, left to right.",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines += [
            "",
            f"Card {n}",
            f"Tonight: {it['status_cue']}.",
            f"Piece: {it['equipment']}.",
            f"Lead: {it['supervisor']}.",
            f"Symptom: {it['symptom']}.",
            f"The board copy lists {it['cost_s']} for the visit at {it['place']} today.",
            f"Shop wording: {it['repair_cue']}.",
        ]
    lines += [
        "",
        f"Office card, copied after the last piece: major work begins once the quote hits {ctx['limit_s']}.",
        f"Board wiped after copying. File mark {ctx['tag']}.",
    ]
    return "\n".join(lines)


def layout_punch(ctx):
    lines = [
        "HARBOR CONFERENCE CENTER",
        "Load-in punch list",
        f"Hall {ctx['wing']}",
        f"Punch id {ctx['stamp']}",
        "",
        f"Show binder: the quote level for major work sits at {ctx['limit_s']} on this event.",
        "Punch items follow the stage manager list order.",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines.append(
            f"Punch {n}. Shop wording: {it['repair_cue']}. "
            f"Gear {it['equipment']}. Symptom: {it['symptom']}. "
            f"House lead {it['supervisor']}. "
            f"Tonight: {it['status_cue']}. "
            f"The punch line lists {it['cost_s']} for the visit at {it['place']} today."
        )
    lines += ["", f"Load-in closed. File mark {ctx['tag']}."]
    return "\n".join(lines)


def layout_turnover(ctx):
    lines = [
        "SILVER PINES COMMUNITY HALL",
        "Rental turnover packet",
        f"Client space {ctx['wing']}",
        f"Turnover id {ctx['stamp']}",
        "",
        "The outgoing crew left these notes in list order.",
    ]
    for n, it in enumerate(ctx["items"], 1):
        lines += [
            "",
            f"Note {n}. The turnover note lists {it['cost_s']} for the visit at {it['place']} today on {it['equipment']}.",
            f"Shop wording: {it['repair_cue']}.",
            f"Tonight: {it['status_cue']}.",
            f"House lead {it['supervisor']}.",
            f"Symptom: {it['symptom']}.",
        ]
    lines += [
        "",
        f"Turnover rule, written under the notes: treat a quote as major work when it hits {ctx['limit_s']} before tax.",
        f"Keys returned. File mark {ctx['tag']}.",
    ]
    return "\n".join(lines)


LAYOUTS = [
    layout_invoice,
    layout_log,
    layout_minutes,
    layout_register,
    layout_email,
    layout_school,
    layout_kit,
    layout_board,
    layout_punch,
    layout_turnover,
]


def build(seed, index):
    bag = Bag(seed, index * 1000)
    scenario = SCENARIOS[index % len(SCENARIOS)]
    style = bag.randint(0, 3)
    limit = 2000 + bag.randint(0, 60) * 100
    wing = bag.pick(WINGS)
    stamp = "K-" + str(10000 + bag.randint(0, 89999))
    labels = [row[3] for row in scenario]
    uniq = []
    for lab in labels:
        if lab not in uniq:
            uniq.append(lab)
    people = take(bag, SUPERVISORS, len(uniq))
    pmap = {lab: people[i] for i, lab in enumerate(uniq)}
    equips = take(bag, EQUIPMENT, len(scenario))
    repair_seen = {}
    status_seen = {}
    used = set()
    items = []
    view = []
    for i, (repair, kind, status, lab) in enumerate(scenario):
        cost = pick_cost(bag, kind, limit, used)
        items.append({
            "equipment": equips[i],
            "supervisor": pmap[lab],
            "repair_type": repair,
            "estimated_cost": cost,
            "service_status": status,
        })
        view.append({
            "equipment": equips[i],
            "supervisor": pmap[lab],
            "repair_cue": next_phrase(bag, repair_seen, REPAIR_CUES, repair),
            "status_cue": next_phrase(bag, status_seen, STATUS_CUES, status),
            "cost_s": money(cost, style),
            "symptom": bag.pick(SYMPTOMS),
            "place": bag.pick(PLACES),
        })
    ctx = {
        "wing": wing,
        "stamp": stamp,
        "limit_s": money(limit, style),
        "items": view,
        "tag": TAGS[index % len(TAGS)],
    }
    text = LAYOUTS[index % len(LAYOUTS)](ctx)
    if index >= len(LAYOUTS):
        text += "\nSupplement sheet " + TAGS[index % len(TAGS)] + " copy " + str(index) + "."
    facts = {"major_cost_limit": limit, "items": items}
    return facts, text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    seen = set()
    for index in range(args.per_task):
        facts, text = build(args.seed, index)
        folded = " ".join(text.lower().split())
        if folded in seen:
            text = text + "\nClerk rider " + str(index) + "."
            folded = " ".join(text.lower().split())
        seen.add(folded)
        row = {
            "id": f"v-t719-{index:02d}",
            "sample_no": 719,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
