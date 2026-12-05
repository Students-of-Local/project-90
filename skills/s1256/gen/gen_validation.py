import argparse
import datetime
import hashlib
import json
import sys

SAMPLE_NO = 1256
NL = chr(10)
OPEN_CUES = ("open", "pending", "awaiting reply")
CLOSED_CUES = ("closed", "resolved", "done")
COUNTS = (3, 3, 4, 1, 5, 2, 3, 4, 2, 3)
PREFIXES = ("CL", "MC", "LB", "TC", "LC", "CT", "WL", "PK", "ET", "SF")
PAIRS = (
    (-14, 3),
    (0, 0),
    (10, 16),
    (-12, -4),
    (1, 4),
    (-6, 8),
    (-1, 0),
    (0, 7),
    (21, 2),
    (-40, -10),
)
FORCED_AS_OF = {4: "2026-12-31", 7: "2028-02-29"}
BASKET_ALPHABET = "bcdfghjkmnprstvwxyz"


def draw_uint(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


class Stream:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def draw(self):
        value = draw_uint(self.seed, self.n)
        self.n += 1
        return value


def month_length(year, month):
    if month == 12:
        nxt = datetime.date(year + 1, 1, 1)
    else:
        nxt = datetime.date(year, month + 1, 1)
    return (nxt - datetime.timedelta(days=1)).day


def pick_iso(stream):
    year = 2024 + stream.draw() % 5
    month = 1 + stream.draw() % 12
    day = 1 + stream.draw() % month_length(year, month)
    return datetime.date(year, month, day).isoformat()


def add_days(iso, days):
    year, month, day = (int(part) for part in iso.split("-"))
    shifted = datetime.date(year, month, day) + datetime.timedelta(days=days)
    return shifted.isoformat()


def pick_ref(stream, prefix, used):
    number = 1000 + stream.draw() % 9000
    while f"{prefix}-{number}" in used:
        number = 1000 + (number - 1000 + 1) % 9000
    ref = f"{prefix}-{number}"
    used.add(ref)
    return ref


def is_boundary(ch):
    return not (ch.isalnum() or ch == "_")


def count_token(text, token):
    count = 0
    start = 0
    while True:
        found = text.find(token, start)
        if found < 0:
            return count
        before = text[found - 1] if found else " "
        after_at = found + len(token)
        after = text[after_at] if after_at < len(text) else " "
        if is_boundary(before) and is_boundary(after):
            count += 1
        start = found + 1


def require_token(text, token, row_no):
    if count_token(text, token) < 1:
        raise ValueError("missing fact on row " + str(row_no))


def check_cues(text, items, row_no):
    allowed = {}
    for item in items:
        cue = item["cue"]
        allowed[cue] = allowed.get(cue, 0) + 1
    singles = ("open", "pending", "closed", "resolved", "done", "awaiting", "reply")
    for word in singles:
        if word == "awaiting" or word == "reply":
            expected = allowed.get("awaiting reply", 0)
        else:
            expected = allowed.get(word, 0)
        if count_token(text, word) != expected:
            raise ValueError("cue mismatch on row " + str(row_no))
    phrase = "awaiting reply"
    if count_token(text, phrase) != allowed.get(phrase, 0):
        raise ValueError("phrase mismatch on row " + str(row_no))


def status_list(slot, count, stream):
    if slot == 0:
        return ["open"] * count
    if slot == 1:
        return ["closed"] * count
    if count == 1:
        return ["open"]
    chosen = ["open", "closed"]
    while len(chosen) < count:
        if stream.draw() % 2:
            chosen.append("closed")
        else:
            chosen.append("open")
    return chosen


def assign_cues(statuses, stream):
    open_rot = stream.draw() % 3
    closed_rot = stream.draw() % 3
    seen = {"open": 0, "closed": 0}
    banks = {"open": OPEN_CUES, "closed": CLOSED_CUES}
    cues = []
    for status in statuses:
        rot = open_rot if status == "open" else closed_rot
        bank = banks[status]
        cues.append(bank[(rot + seen[status]) % 3])
        seen[status] += 1
    return cues


def basket_word(index):
    alphabet = BASKET_ALPHABET
    value = index + 1
    chars = []
    for _ in range(6):
        chars.append(alphabet[value % len(alphabet)])
        value //= len(alphabet)
    return "".join(chars)


def render_0(as_of, items):
    lines = [
        "City Clerk",
        "Town of Redbridge",
        "Correspondence desk",
        "",
        "Office tracking register",
        "Prepared by Helen Voss",
        "Reporting date " + as_of,
        "",
        "Coordinate office tracking systems for correspondence using the rows below. Also schedule follow-up actions from this register, which is the desk copy of the office tracking system. Council letters and public-records letters are mixed in one list. Read each row from left to right: letter number, status phrase, follow-up due date, scheduled next action date.",
        "",
        "Letter | Status phrase | Follow-up due | Next action",
    ]
    for item in items:
        lines.append(
            item["ref"]
            + " | "
            + item["cue"]
            + " | "
            + item["due_date"]
            + " | "
            + item["next_action_date"]
        )
    lines.append("")
    lines.append("Distribution: front counter and records shelf.")
    lines.append("Retention: file with the correspondence for that year.")
    return NL.join(lines)


def render_1(as_of, items):
    lines = [
        "Millford Municipal Court",
        "Clerk of Court",
        "",
        "Follow-up book maintenance page",
        "Posted by Carl Briggs",
        "",
        "Maintain office tracking systems for follow-up actions by posting each block into the book. The same posting keeps the correspondence record current. Letters from parties and from other offices are in the stack.",
        "Book date " + as_of + ".",
        "In each block the status phrase is first, then the letter number, then the follow-up due date, then the scheduled next action date.",
        "",
    ]
    for index, item in enumerate(items):
        if index:
            lines.append("")
        lines.append("Status phrase " + item["cue"])
        lines.append("Letter " + item["ref"])
        lines.append("Follow-up due " + item["due_date"])
        lines.append("Next action " + item["next_action_date"])
    lines.append("")
    lines.append("End of page. Leave the book on the clerk's desk for the night audit.")
    return NL.join(lines)


def render_2(as_of, items):
    lines = [
        "Harrow Creek License Bureau",
        "Routing slips",
        "",
        "Coordinate office tracking systems for follow-up actions by walking these slips in the printed order. The slips are the correspondence record for license renewal letters and inspection notices.",
        "On each slip the follow-up due date is first, the scheduled next action date is second, the letter number is third, and the status phrase is last.",
        "",
    ]
    for index, item in enumerate(items):
        if index:
            lines.append("")
        lines.append("Due " + item["due_date"])
        lines.append("Next action " + item["next_action_date"])
        lines.append("Letter " + item["ref"])
        lines.append("Status phrase " + item["cue"])
    lines.append("")
    lines.append("Packet date " + as_of)
    lines.append("Return the slips to the license counter after the route.")
    return NL.join(lines)


def render_3(as_of, items):
    lines = [
        "North Saline Town Clerk",
        "Records room",
        "",
        "Card transcription",
        "Typist June Phelps",
        "",
        "Maintain office tracking systems for correspondence by typing the pulled card below. Schedule the follow-up actions with the records shelf after the transcription is checked.",
        "Field order on the card is status phrase, letter number, scheduled next action date, and follow-up due date.",
        "",
    ]
    for item in items:
        lines.append("----------------------------------------")
        lines.append("Status phrase " + item["cue"])
        lines.append("Letter " + item["ref"])
        lines.append("Next action " + item["next_action_date"])
        lines.append("Follow-up due " + item["due_date"])
        lines.append("----------------------------------------")
        lines.append("")
    lines.append("Session date " + as_of)
    lines.append("File the card back in the correspondence drawer.")
    return NL.join(lines)


def render_4(as_of, items):
    lines = [
        "Cedar County License Counter",
        "Weekly coordination agenda",
        "Chair Owen Hart",
        "",
        "Agenda date " + as_of,
        "",
        "The counter meets to coordinate correspondence and to maintain follow-up actions in the office tracking systems. Business-license letters are the only subject on this agenda. Each line lists the scheduled next action date, the follow-up due date, the status phrase, and the letter number.",
        "",
        "Next action | Follow-up due | Status phrase | Letter",
    ]
    for item in items:
        lines.append(
            item["next_action_date"]
            + " | "
            + item["due_date"]
            + " | "
            + item["cue"]
            + " | "
            + item["ref"]
        )
    lines.append("")
    lines.append("Owen Hart will call the letters in the printed order. Notes from the meeting stay on this agenda.")
    return NL.join(lines)


def render_5(as_of, items):
    lines = [
        "Lake Ordway Court Clerk",
        "Afternoon handoff",
        "From Rita Solano to the morning clerk",
        "",
        "The morning clerk will maintain correspondence in the office tracking systems and coordinate follow-up actions from this sheet. Traffic letters and ordinance letters are both on the sheet. Each line lists the letter number, the follow-up due date, the scheduled next action date, and the status phrase.",
        "",
        "Letter / Follow-up due / Next action / Status phrase",
    ]
    for item in items:
        lines.append(
            item["ref"]
            + " / "
            + item["due_date"]
            + " / "
            + item["next_action_date"]
            + " / "
            + item["cue"]
        )
    lines.append("")
    lines.append("Handoff date " + as_of)
    lines.append("The correspondence drawer stays locked. This sheet is the tracking record until the book is updated.")
    return NL.join(lines)


def render_6(as_of, items):
    lines = [
        "West Lantern City Clerk",
        "Follow-up calendar extract",
        "Clerk Ben Calder",
        "",
        "Extract date " + as_of,
        "",
        "Walk this calendar to coordinate follow-up actions, then maintain the correspondence entries in the office tracking systems. Constituent letters are listed. Each entry gives the scheduled next action date, the letter number, the status phrase, and the follow-up due date.",
        "",
    ]
    for item in items:
        lines.append(
            "Next action "
            + item["next_action_date"]
            + " -- letter "
            + item["ref"]
            + " -- phrase "
            + item["cue"]
            + " -- follow-up due "
            + item["due_date"]
        )
    lines.append("")
    lines.append("Post the extract on the counter board when the walk-through is finished.")
    return NL.join(lines)


def render_7(as_of, items):
    lines = [
        "Port Kiley License Clerk",
        "Tracking export and codebook",
        "Auditor Tess Marrow",
        "",
        "Worksheet date " + as_of,
        "",
        "Reconcile this export against the cards to maintain follow-up actions in the office tracking systems. The export lists permit correspondence.",
        "",
        "Codebook",
        "Column one is the follow-up due date.",
        "Column two is the letter number.",
        "Column three is the scheduled next action date.",
        "Column four is the status phrase, copied from the card.",
        "",
        "Export",
    ]
    for item in items:
        lines.append(
            item["due_date"]
            + ", "
            + item["ref"]
            + ", "
            + item["next_action_date"]
            + ", "
            + item["cue"]
        )
    lines.append("")
    lines.append("Sign the worksheet after posting. Return the cards to the correspondence cabinet.")
    return NL.join(lines)


def render_8(as_of, items):
    lines = [
        "Elm Township Clerk",
        "Wall board copy",
        "Copied by Paul Renn",
        "",
        "Read the board to coordinate correspondence, then update the office tracking systems for follow-up actions. Township letters are on the board. Line order is status phrase, scheduled next action date, letter number, and follow-up due date.",
        "",
        "Status phrase || Next action || Letter || Follow-up due",
    ]
    for item in items:
        lines.append(
            item["cue"]
            + " || "
            + item["next_action_date"]
            + " || "
            + item["ref"]
            + " || "
            + item["due_date"]
        )
    lines.append("")
    lines.append("Board date " + as_of)
    lines.append("Leave this copy with the front counter.")
    return NL.join(lines)


def frame_line(index, item):
    ref = item["ref"]
    cue = item["cue"]
    due = item["due_date"]
    nxt = item["next_action_date"]
    kind = index % 3
    if kind == 0:
        return (
            "Pulled "
            + ref
            + " for the docket. Follow-up due "
            + due
            + ". Next action "
            + nxt
            + ". Status phrase "
            + cue
            + "."
        )
    if kind == 1:
        return (
            "Status phrase "
            + cue
            + " on "
            + ref
            + ". Next action "
            + nxt
            + ". Follow-up due "
            + due
            + "."
        )
    return (
        "Set next action "
        + nxt
        + " for "
        + ref
        + ". Status phrase "
        + cue
        + ". Follow-up due "
        + due
        + "."
    )


def render_9(as_of, items):
    lines = [
        "Stone Ferry Municipal Clerk",
        "Correspondence docket",
        "Keeper Inez Platt",
        "",
        "Docket date " + as_of,
        "",
        "Enter this docket to maintain correspondence and to coordinate follow-up actions in the office tracking systems. The entries are municipal complaint letters, and they do not share one sentence pattern.",
        "",
    ]
    for index, item in enumerate(items):
        lines.append(frame_line(index, item))
        lines.append("")
    lines.append("Certification: the docket matches the cards pulled for this session.")
    return NL.join(lines)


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


def make_items(seed, index, slot, as_of):
    stream = Stream(seed, 100000 + index * 1000)
    count = COUNTS[slot]
    statuses = status_list(slot, count, stream)
    cues = assign_cues(statuses, stream)
    due_base, next_base = PAIRS[slot]
    used = set()
    items = []
    for item_no, status in enumerate(statuses):
        items.append(
            {
                "ref": pick_ref(stream, PREFIXES[slot], used),
                "status": status,
                "due_date": add_days(as_of, due_base + item_no * 5),
                "next_action_date": add_days(as_of, next_base + item_no * 3),
                "cue": cues[item_no],
            }
        )
    return items


def fold_input(text):
    return " ".join(text.lower().split())


def wording_key(text):
    chars = []
    in_digit = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digit:
                chars.append("0")
                in_digit = True
            in_space = False
            continue
        in_digit = False
        if ch.isspace():
            if chars and not in_space:
                chars.append(" ")
                in_space = True
            continue
        in_space = False
        chars.append(ch)
    return "".join(chars).strip()


def make_row(seed, index):
    slot = index % 10
    stream = Stream(seed, 50000 + index * 1000)
    as_of = FORCED_AS_OF.get(slot) or pick_iso(stream)
    items = make_items(seed, index, slot, as_of)
    text = RENDERERS[slot](as_of, items)
    if index >= 10:
        text = text + NL + "Basket mark " + basket_word(index) + "."
    text = text.strip() + NL
    for item in items:
        if item["cue"] in OPEN_CUES and item["status"] != "open":
            raise ValueError("status cue")
        if item["cue"] in CLOSED_CUES and item["status"] != "closed":
            raise ValueError("status cue")
        require_token(text, item["ref"], index)
        require_token(text, item["due_date"], index)
        require_token(text, item["next_action_date"], index)
        require_token(text, item["cue"], index)
    require_token(text, as_of, index)
    check_cues(text, items, index)
    facts_items = []
    for item in items:
        facts_items.append(
            {
                "ref": item["ref"],
                "status": item["status"],
                "due_date": item["due_date"],
                "next_action_date": item["next_action_date"],
            }
        )
    return {
        "id": "v-t1256-" + f"{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {"as_of": as_of, "items": facts_items},
    }


def check_rows(rows, per_task):
    folded = set()
    wording_counts = {}
    statuses = set()
    for row in rows:
        key = fold_input(row["input"])
        if key in folded:
            raise ValueError("duplicate input")
        folded.add(key)
        wording = wording_key(row["input"])
        wording_counts[wording] = wording_counts.get(wording, 0) + 1
        for item in row["facts"]["items"]:
            statuses.add(item["status"])
    if per_task >= 2:
        for count in wording_counts.values():
            if count * 2 > per_task:
                raise ValueError("wording collision")
        if "open" not in statuses or "closed" not in statuses:
            raise ValueError("enum coverage")


def build(seed, per_task):
    rows = [make_row(seed, index) for index in range(per_task)]
    check_rows(rows, per_task)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True, dest="per_task")
    args = parser.parse_args(argv)
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == "__main__":
    main()
