import argparse
import hashlib
import json


SAMPLE_NO = 943
TYPES = (
    "golf_course",
    "tennis_court",
    "bowling_alley",
    "softball_diamond",
)
CUE = {
    "golf_course": "golf course",
    "tennis_court": "tennis court",
    "bowling_alley": "bowling alley",
    "softball_diamond": "softball diamond",
}
SHORT = {
    "golf_course": "golf",
    "tennis_court": "tennis",
    "bowling_alley": "bowling",
    "softball_diamond": "softball",
}
NAMES = {
    "golf_course": (
        "Fairway Municipal Golf Course",
        "West Ridge Golf Course",
        "Pine Bend Golf Course",
        "Lakeside Municipal Golf Course",
        "Oak Valley Golf Course",
        "Red Barn Golf Course",
    ),
    "tennis_court": (
        "North Park Tennis Court",
        "Elm Street Tennis Court",
        "Riverside Tennis Court",
        "Hilltop Tennis Court",
        "Civic Center Tennis Court",
        "Meadow Lawn Tennis Court",
    ),
    "bowling_alley": (
        "Lantern Lanes Bowling Alley",
        "Kingpin Lanes Bowling Alley",
        "Midtown Lanes Bowling Alley",
        "Sunset Lanes Bowling Alley",
        "Parkside Lanes Bowling Alley",
        "River Street Bowling Alley",
    ),
    "softball_diamond": (
        "Birch Hollow Softball Diamond",
        "Riverbend Softball Diamond",
        "East Field Softball Diamond",
        "Maple Park Softball Diamond",
        "South Lot Softball Diamond",
        "Willow Creek Softball Diamond",
    ),
}
PREFIX = {
    "golf_course": ("GL", "GF"),
    "tennis_court": ("TN", "CT"),
    "bowling_alley": ("BL", "WL"),
    "softball_diamond": ("SB", "DM"),
}
HOLDERS = (
    "Early Bird League",
    "Noon Walking Club",
    "City Works League",
    "School PE Block",
    "Ladies Morning Club",
    "Mens Evening Club",
    "Garden Plot Club",
    "Choir Rehearsal",
    "Hospital Night Staff",
    "Depot Night Crew",
    "Campus Intramurals",
    "Parish Supper Club",
)
GROUPS = (
    "Aspen Chapel Group",
    "Hale Family",
    "Brick Works Staff",
    "Cedar Scouts",
    "Summit Club",
    "Quinn Team",
    "Station House Team",
    "Poe Family",
    "North Wharf Club",
    "Adler Family",
    "West End Choir",
    "Library Staff",
    "Clinic Night",
    "Keller Family",
    "Ivy Club",
    "Porter Family",
    "Linden Club",
    "Foster Family",
    "Civic Chorus",
    "Market Vendors",
)
FACT_KEYS = (
    "schedule_date",
    "facility_name",
    "facility_type",
    "open_hour",
    "close_hour",
    "max_hours",
    "existing_bookings",
    "requests",
)
BOOK_KEYS = ("holder", "start_hour", "end_hour")
REQ_KEYS = ("request_id", "group_name", "start_hour", "hours")


def sha(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def take(seed, n, k):
    buf = bytearray()
    block = 0
    while len(buf) < k:
        buf.extend(sha(seed, f"{n}.{block}"))
        block += 1
    return bytes(buf[:k])


def pick_distinct(seed, tag, pool, k):
    raw = take(seed, tag, max(k, 1))
    chosen = []
    guard = 0
    while len(chosen) < k:
        idx = (raw[guard % len(raw)] + guard * 3 + len(chosen)) % len(pool)
        guard += 1
        if pool[idx] not in chosen:
            chosen.append(pool[idx])
        if guard > 500:
            raise SystemExit("name pool exhausted")
    return chosen


def iso_date(seed, i):
    raw = sha(seed, f"date-{i}")
    month = 1 + (raw[0] + i * 3) % 12
    lengths = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    day = 1 + (raw[1] + i) % lengths[month - 1]
    return f"2026-{month:02d}-{day:02d}"


def hours_for(i, raw):
    slot = i % 10
    if slot == 0:
        open_h = 8 + raw[0] % 3
        close_h = 20 + raw[1] % 3
        max_h = 2 + raw[2] % 2
        bookings = []
        requests = [
            (open_h - 1, 2),
            (open_h + 1, max_h),
            (open_h + 1, max_h),
            (close_h - 1, 2),
            (open_h + 4, max_h + 1),
        ]
    elif slot == 1:
        open_h = 8
        close_h = 21 + raw[0] % 3
        max_h = 3
        bookings = [(8, 11)]
        requests = [
            (6, 2),
            (11, 2),
            (9, 2),
            (14, max_h),
        ]
    elif slot == 2:
        open_h = 9
        close_h = 22
        max_h = 2 + raw[0] % 2
        bookings = [(9, 12), (18, 21)]
        requests = [
            (12, max_h),
            (12, max_h),
            (13, max_h + 2),
            (15, 2),
            (21, 2),
        ]
    elif slot == 3:
        open_h = 10
        close_h = 18
        max_h = 2
        crack = 13 + raw[0] % 2
        bookings = [(10, crack), (crack + 1, 18)]
        requests = [
            (crack, 1),
            (crack, 2),
            (crack - 1, 2),
        ]
    elif slot == 4:
        open_h = 7 + raw[0] % 2
        close_h = 19
        max_h = 1
        bookings = [(open_h + 2, open_h + 5)]
        requests = [
            (open_h, 2),
            (open_h, 1),
            (open_h + 5, 1),
            (open_h + 6, 1),
            (close_h - 1, 1),
        ]
    elif slot == 5:
        open_h = 6
        close_h = 24
        max_h = 4
        bookings = [(8, 12), (19, 22)]
        requests = [
            (6, 2),
            (12, 4),
            (16, 4),
            (22, 2),
            (22, 3),
            (5, 2),
        ]
    elif slot == 6:
        open_h = 8 + raw[0] % 2
        close_h = open_h + 12
        max_h = 3
        bookings = [
            (open_h, open_h + 4),
            (open_h + 4, open_h + 8),
            (open_h + 8, open_h + 12),
        ]
        requests = [
            (open_h, 2),
            (open_h + 2, 2),
            (open_h + 5, 2),
            (open_h + 9, 2),
            (close_h, 1),
        ]
    elif slot == 7:
        open_h = 11
        close_h = 20
        max_h = 3
        bookings = [(17, 20)]
        requests = [
            (11, 3),
            (14, 3),
            (14, 2),
            (16, 2),
        ]
    elif slot == 8:
        open_h = 12
        close_h = 21
        max_h = 2
        bookings = [(12, 14)]
        requests = [
            (14, 2),
            (14, 2),
            (15, 2),
            (18, 2),
            (19, 3),
        ]
    else:
        open_h = 9
        close_h = 17 + raw[0] % 2
        max_h = 2
        bookings = [(9, 11)]
        requests = [
            (11, 2),
            (close_h - 2, 2),
            (close_h - 1, 2),
            (8, 1),
            (13, 1),
        ]
    return open_h, close_h, max_h, bookings, requests


def make_ids(prefix, raw, count):
    used = set()
    out = []
    for j in range(count):
        n = 100 + raw[j] % 800
        rid = f"{prefix}-{n}"
        spins = 0
        while rid in used:
            n += 1
            if n > 998:
                n = 100
            rid = f"{prefix}-{n}"
            spins += 1
            if spins > 1000:
                raise SystemExit("request ids exhausted")
        used.add(rid)
        out.append(rid)
    return out


def build_facts(seed, i):
    raw = take(seed, f"row-{i}", 32)
    rot = sha(seed, "type-rot")[0] % 4
    ftype = TYPES[(rot + i) % 4]
    name = NAMES[ftype][(raw[4] + i) % len(NAMES[ftype])]
    open_h, close_h, max_h, blocks, asks = hours_for(i, raw)
    holders = pick_distinct(seed, f"holders-{i}", HOLDERS, len(blocks))
    groups = pick_distinct(seed, f"groups-{i}", GROUPS, len(asks))
    prefix = PREFIX[ftype][raw[5] % 2]
    ids = make_ids(prefix, raw[6:], len(asks))
    bookings = []
    for holder, (start, end) in zip(holders, blocks):
        bookings.append({
            "holder": holder,
            "start_hour": start,
            "end_hour": end,
        })
    requests = []
    for rid, group, (start, hours) in zip(ids, groups, asks):
        requests.append({
            "request_id": rid,
            "group_name": group,
            "start_hour": start,
            "hours": hours,
        })
    return {
        "schedule_date": iso_date(seed, i),
        "facility_name": name,
        "facility_type": ftype,
        "open_hour": open_h,
        "close_hour": close_h,
        "max_hours": max_h,
        "existing_bookings": bookings,
        "requests": requests,
    }


def span(n):
    if n == 1:
        return "1 hour"
    return f"{n} hours"


def join_blocks(empty, lines):
    if not lines:
        return empty
    return "\n".join(lines)


def render_0(f):
    cue = CUE[f["facility_type"]]
    holds = [
        f"{b['holder']} keeps the floor from {b['start_hour']} until {b['end_hour']}"
        for b in f["existing_bookings"]
    ]
    slips = [
        f"Slip {r['request_id']}, {r['group_name']}, asked to start at {r['start_hour']} and use {span(r['hours'])}."
        for r in f["requests"]
    ]
    return "\n".join([
        "PARKS DESK DAY SHEET",
        "Recreation desk copy for the attendant who builds today's board.",
        f"Sheet date {f['schedule_date']}",
        f"House {f['facility_name']}",
        f"Attendants know this house as a {cue}.",
        f"Doors open at {f['open_hour']} and the lights go out at {f['close_hour']}.",
        f"A block sold today may not exceed {span(f['max_hours'])}.",
        "Already holding the floor",
        join_blocks("Nobody has the floor yet.", holds),
        "Slips pinned under the clipboard, oldest slip first",
        "\n".join(slips),
    ])


def render_1(f):
    cue = CUE[f["facility_type"]]
    slips = [
        f"{r['request_id']} is {r['group_name']}. They want hour {r['start_hour']} and they asked for {span(r['hours'])}."
        for r in f["requests"]
    ]
    holds = [
        f"{b['holder']} is painted from {b['start_hour']} to {b['end_hour']}."
        for b in f["existing_bookings"]
    ]
    return "\n".join([
        "Night note for the morning crew",
        f"Subject: {f['facility_name']} on {f['schedule_date']}",
        f"Please read this as the {cue} handoff from last night.",
        "The slips below are in the order they were phoned in.",
        "\n".join(slips),
        "Names still painted on the board",
        join_blocks("The board is blank.", holds),
        f"We unlock at {f['open_hour']}. We lock at {f['close_hour']}. The longest paint allowed is {span(f['max_hours'])}.",
    ])


def render_2(f):
    cue = CUE[f["facility_type"]]
    if f["existing_bookings"]:
        marks = "; ".join(
            f"{b['holder']} marked {b['start_hour']} through {b['end_hour']}"
            for b in f["existing_bookings"]
        )
        carry = f"Carry-over marks: {marks}."
    else:
        carry = "Carry-over marks: clear."
    calls = [
        f"Call {r['request_id']}, caller {r['group_name']}, begin {r['start_hour']}, span {span(r['hours'])}."
        for r in f["requests"]
    ]
    return "\n".join([
        "COUNTER RADIO LOG",
        "The next shift places these calls around the marks already on the log.",
        f"Operator copy for {f['facility_name']}.",
        f"Channel tag {cue}.",
        f"Log day {f['schedule_date']}. Opening bell {f['open_hour']}. Closing bell {f['close_hour']}. Cap on a rental is {span(f['max_hours'])}.",
        carry,
        "Incoming calls, kept in call order",
        "\n".join(calls),
    ])


def render_3(f):
    cue = CUE[f["facility_type"]]
    cards = [
        f"Card {r['request_id']}. Party {r['group_name']}. Beginning hour {r['start_hour']}. Duration {span(r['hours'])}."
        for r in f["requests"]
    ]
    holds = [
        f"Hold for {b['holder']}, begin {b['start_hour']}, end {b['end_hour']}."
        for b in f["existing_bookings"]
    ]
    return "\n".join([
        "RESERVATION PACKET",
        "The packet is what the counter uses to place rentals for the day.",
        f"Facility printed on the cover: {f['facility_name']}",
        f"Category stamp: {cue}",
        "Rule card",
        f"Maximum rental {span(f['max_hours'])}.",
        f"Closing hour {f['close_hour']}.",
        f"Opening hour {f['open_hour']}.",
        "Request cards, top card received first",
        "\n".join(cards),
        "Holds copied from the prior day",
        join_blocks("Holds copied from the prior day: none on file.", holds),
        f"Packet day {f['schedule_date']}.",
    ])


def render_4(f):
    cue = CUE[f["facility_type"]]
    bits = [
        f"{r['request_id']} for {r['group_name']}, starting {r['start_hour']}, lasting {span(r['hours'])}."
        for r in f["requests"]
    ]
    heard = " I wrote them down in order. ".join(bits)
    if f["existing_bookings"]:
        held = " ".join(
            f"{b['holder']} is held over, running {b['start_hour']} and finishing {b['end_hour']}."
            for b in f["existing_bookings"]
        )
    else:
        held = "No one is held over."
    return "\n".join([
        f"Phone note from the booth at {f['facility_name']}",
        f"I took calls for the {cue} on {f['schedule_date']}.",
        heard,
        held,
        f"Remember we are open from {f['open_hour']} and closed after {f['close_hour']}, and I cannot book more than {span(f['max_hours'])} in a row.",
    ])


def render_5(f):
    cue = CUE[f["facility_type"]]
    holds = [
        f"Chalk still shows {b['holder']} occupying {b['start_hour']} up to {b['end_hour']}."
        for b in f["existing_bookings"]
    ]
    queue = [
        f"Queued {r['request_id']} under {r['group_name']}, chalked at {r['start_hour']} for {span(r['hours'])}."
        for r in f["requests"]
    ]
    return "\n".join([
        "CHALK BOARD COPY",
        "The closer copied the board before wiping it, and the opener schedules from this copy.",
        f"House written at the top is {f['facility_name']}.",
        f"The board is for the {cue}.",
        f"The date in the corner is {f['schedule_date']}.",
        f"Staff chalked the opening as {f['open_hour']} and the shutdown as {f['close_hour']}.",
        f"The house limit chalked beside that is {span(f['max_hours'])}.",
        "Chalk holds, top line first",
        join_blocks("No hold is chalked.", holds),
        "Queue under the holds, first line arrived first",
        "\n".join(queue),
    ])


def render_6(f):
    cue = CUE[f["facility_type"]]
    got = [
        f"Received {r['request_id']} from {r['group_name']}: they named {r['start_hour']} as the start and asked for {span(r['hours'])}."
        for r in f["requests"]
    ]
    prior = [
        f"{b['holder']} must be done by {b['end_hour']} and was promised to begin at {b['start_hour']}."
        for b in f["existing_bookings"]
    ]
    return "\n".join([
        "SHIFT REPORT",
        f"Writer walked {f['facility_name']} on {f['schedule_date']}.",
        f"This report is only for the {cue}.",
        f"Window staff keep: arrive by {f['open_hour']}, leave at {f['close_hour']}.",
        f"Do not promise a party more than {span(f['max_hours'])}.",
        "Asks taken during the shift, earliest ask first",
        "\n".join(got),
        "Prior promises",
        join_blocks("Prior promises: there are none.", prior),
    ])


def render_7(f):
    cue = CUE[f["facility_type"]]
    dry = [
        f"Row {b['holder']} entered at {b['start_hour']} and released at {b['end_hour']}."
        for b in f["existing_bookings"]
    ]
    wet = [
        f"Slip row {r['request_id']}; name {r['group_name']}; entered {r['start_hour']}; hours bought {r['hours']}."
        for r in f["requests"]
    ]
    return "\n".join([
        "INK LEDGER",
        "The ledger is the book the desk schedules against.",
        f"Where: {f['facility_name']}",
        f"What the ledger calls it: {cue}",
        f"When: {f['schedule_date']}",
        f"Columns for the public window are opening {f['open_hour']}, closing {f['close_hour']}, and a cap of {span(f['max_hours'])}.",
        "Ink already dry",
        join_blocks("Ink already dry: no rows.", dry),
        "Wet slips, oldest wet slip first",
        "\n".join(wet),
    ])


def render_8(f):
    cue = CUE[f["facility_type"]]
    blocks = [
        f"- {b['holder']} blocked starting {b['start_hour']} and ending {b['end_hour']}"
        for b in f["existing_bookings"]
    ]
    asks = [
        f"- {r['request_id']} on behalf of {r['group_name']} seeks a start of {r['start_hour']} for a length of {span(r['hours'])}"
        for r in f["requests"]
    ]
    return "\n".join([
        "LEAGUE SECRETARY PACKET",
        "The secretary left this packet so the attendant can place the new asks.",
        f"Building {f['facility_name']}",
        f"Use agreed in the packet: {cue}",
        f"Meeting date {f['schedule_date']}",
        f"The secretary recorded the cap as {span(f['max_hours'])}, the opening as {f['open_hour']}, and the closing as {f['close_hour']}.",
        "Parties already promised a block",
        join_blocks("- no block promised", blocks),
        "New asks, in the order the secretary heard them",
        "\n".join(asks),
    ])


def render_9(f):
    cue = CUE[f["facility_type"]]
    slips = [
        f"* {r['group_name']} filed {r['request_id']} wanting {span(r['hours'])} beginning at {r['start_hour']}"
        for r in f["requests"]
    ]
    standing = [
        f"* {b['holder']} reserved {b['end_hour']} as the end and {b['start_hour']} as the start"
        for b in f["existing_bookings"]
    ]
    return "\n".join([
        "MAINTENANCE BOARD AND COUNTER CUP",
        "The cup and the board are the only sources for today's placements.",
        f"Site {f['facility_name']}",
        f"Board reads {cue}",
        "Cup slips, first slip is the earliest ask",
        "\n".join(slips),
        "Standing reservations",
        join_blocks("Standing reservations: the board lists nobody.", standing),
        f"Hours posted on the glass: open {f['open_hour']}, close {f['close_hour']}, no rental over {span(f['max_hours'])}.",
        f"Glass date {f['schedule_date']}.",
    ])


RENDERERS = (
    render_0,
    render_1,
    render_2,
    render_3,
    render_4,
    render_5,
    render_6,
    render_7,
    render_8,
    render_9,
)


def edge(ch):
    if ch == "":
        return True
    return not (ch.isalnum() or ch == "_")


def token_present(text, token):
    start = 0
    n = len(token)
    if n == 0:
        return False
    while True:
        j = text.find(token, start)
        if j < 0:
            return False
        before = text[j - 1] if j else ""
        after = text[j + n] if j + n < len(text) else ""
        if edge(before) and edge(after):
            return True
        start = j + 1


def is_int(n):
    return type(n) is int


def check_facts(facts, text):
    if tuple(facts.keys()) != FACT_KEYS:
        raise SystemExit("fact keys")
    if facts["facility_type"] not in CUE:
        raise SystemExit("type")
    if not isinstance(facts["schedule_date"], str) or not facts["schedule_date"].strip():
        raise SystemExit("date")
    if not isinstance(facts["facility_name"], str) or not facts["facility_name"].strip():
        raise SystemExit("name")
    if not token_present(text, facts["schedule_date"]):
        raise SystemExit("date missing")
    if not token_present(text, facts["facility_name"]):
        raise SystemExit("name missing")
    cue = CUE[facts["facility_type"]]
    if not token_present(text, cue):
        raise SystemExit("cue missing")
    for other, word in SHORT.items():
        if other != facts["facility_type"] and token_present(text, word):
            raise SystemExit("foreign cue")
    for key in ("open_hour", "close_hour", "max_hours"):
        if not is_int(facts[key]) or not token_present(text, str(facts[key])):
            raise SystemExit("number missing")
    if not (0 <= facts["open_hour"] <= 23 and 1 <= facts["close_hour"] <= 24):
        raise SystemExit("hour range")
    if facts["close_hour"] <= facts["open_hour"] or facts["max_hours"] < 1:
        raise SystemExit("window")
    if not isinstance(facts["existing_bookings"], list):
        raise SystemExit("bookings type")
    last = None
    for b in facts["existing_bookings"]:
        if tuple(b.keys()) != BOOK_KEYS:
            raise SystemExit("booking keys")
        if not isinstance(b["holder"], str) or not b["holder"].strip():
            raise SystemExit("holder")
        if b["holder"] != b["holder"].strip():
            raise SystemExit("holder space")
        if not is_int(b["start_hour"]) or not is_int(b["end_hour"]):
            raise SystemExit("booking int")
        if not token_present(text, b["holder"]):
            raise SystemExit("holder missing")
        if not token_present(text, str(b["start_hour"])) or not token_present(text, str(b["end_hour"])):
            raise SystemExit("booking number")
        if not (facts["open_hour"] <= b["start_hour"] < b["end_hour"] <= facts["close_hour"]):
            raise SystemExit("booking outside")
        if last is not None and b["start_hour"] < last:
            raise SystemExit("overlap")
        last = b["end_hour"]
    if not isinstance(facts["requests"], list) or not facts["requests"]:
        raise SystemExit("requests")
    seen = set()
    for r in facts["requests"]:
        if tuple(r.keys()) != REQ_KEYS:
            raise SystemExit("request keys")
        if not isinstance(r["request_id"], str) or not r["request_id"].strip():
            raise SystemExit("request id")
        if not isinstance(r["group_name"], str) or not r["group_name"].strip():
            raise SystemExit("group")
        if "-" not in r["request_id"]:
            raise SystemExit("id dash")
        if r["request_id"] in seen:
            raise SystemExit("dup id")
        seen.add(r["request_id"])
        if not is_int(r["start_hour"]) or not is_int(r["hours"]):
            raise SystemExit("request int")
        if r["hours"] < 1 or not (0 <= r["start_hour"] <= 23):
            raise SystemExit("request range")
        if not token_present(text, r["request_id"]) or not token_present(text, r["group_name"]):
            raise SystemExit("request text")
        if not token_present(text, str(r["start_hour"])) or not token_present(text, str(r["hours"])):
            raise SystemExit("request number")


def fold_input(text):
    return " ".join(text.lower().split())


def wording_key(text):
    chars = []
    prev_digit = False
    prev_space = False
    for ch in text:
        if ch.isdigit():
            if not prev_digit:
                chars.append("0")
            prev_digit = True
            prev_space = False
        elif ch.isspace():
            if not prev_space:
                chars.append(" ")
            prev_space = True
            prev_digit = False
        else:
            chars.append(ch)
            prev_digit = False
            prev_space = False
    return "".join(chars).strip()


def check_rows(rows):
    seen_ids = set()
    seen_inputs = set()
    wordings = {}
    types = set()
    for row in rows:
        if "expected" in row or "expected" in row["facts"]:
            raise SystemExit("expected")
        if row["id"] in seen_ids:
            raise SystemExit("dup row id")
        seen_ids.add(row["id"])
        folded = fold_input(row["input"])
        if folded in seen_inputs:
            raise SystemExit("dup input")
        seen_inputs.add(folded)
        key = wording_key(row["input"])
        wordings[key] = wordings.get(key, 0) + 1
        types.add(row["facts"]["facility_type"])
    if rows and len(types) < 2:
        raise SystemExit("enum variety")
    if rows:
        limit = len(rows) / 2
        for count in wordings.values():
            if count > limit:
                raise SystemExit("wording variety")


def build_rows(seed, n):
    rows = []
    for i in range(n):
        facts = build_facts(seed, i)
        text = RENDERERS[i % 10](facts)
        check_facts(facts, text)
        rows.append({
            "id": f"v-s943-{i:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    check_rows(rows)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True, dest="per_task")
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
