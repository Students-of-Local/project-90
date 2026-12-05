#!/usr/bin/env python3
"""Blind validation cases: develop and maintain a log of surveillance observations."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 900

OBSERVERS = (
    "Dana Whitcomb",
    "Elena Marsh",
    "Marcus Hale",
    "Priya Nandak",
    "Owen Briggs",
    "Celia Duarte",
    "Noah Pell",
    "Ruth Okonkwo",
    "Seth Adler",
    "Lila Cho",
    "Grant Ivers",
    "Irene Solt",
    "Marco Velez",
    "Paul Keene",
    "Tess Marlow",
    "Andre Bloom",
    "June Harp",
    "Colin Frost",
    "Nadia Shah",
    "Helen Cho",
    "Rita Bonner",
    "Clark Ibanez",
    "Willa Trent",
    "Hugo Pell",
    "Sara Quill",
    "Leon Hart",
    "Beth Crowe",
    "Ivan Solt",
    "Marta Quinn",
    "Edgar Cho",
)

SUBJECTS = (
    "Table 7 seat 3",
    "Table 12 seat 1",
    "Table 4 seat 6",
    "Blackjack 4 seat 6",
    "Blackjack 2 seat 5",
    "Roulette wheel 2",
    "Poker table 9 seat 5",
    "Craps table 3",
    "Baccarat table 1 seat 8",
    "Slot bank C machine 14",
    "Player card PC-44821",
    "High limit seat HL-2",
    "Table 18 seat 2",
    "Midi baccarat seat 4",
    "Pai gow table 6 seat 1",
    "Ultimate table 3 seat 7",
    "Craps table 1 stick side",
    "Roulette wheel 5",
    "Poker table 2 seat 8",
    "Table 9 seat 4",
)

AREAS = (
    "High Limit Room",
    "Main Pit",
    "Poker Room",
    "Sports Book",
    "Slot Floor East",
    "Baccarat Salon",
    "Race Book",
    "Keno Lounge",
    "Table Games West",
    "VIP Salon",
    "North Pit",
    "High Limit Salon",
    "Electronic Table Pit",
    "Live Poker Hall",
    "Cage Mezzanine",
)

HOUSES = (
    "Graveline Casino",
    "Red Lantern Club",
    "Cedar House",
    "Mile Marker Hall",
    "Oak Street Club",
    "Riverbend Rooms",
    "Lantern Bay Casino",
    "West Fork Hall",
    "Copper Kettle Club",
    "Silver Current Casino",
    "Bright Water Club",
    "Low Barn Hall",
)

LOCATIONS = (
    "Cashier cage",
    "Pit podium",
    "Elevator bank",
    "Restroom corridor",
    "Bar rail",
    "North exit",
    "Chip bank",
    "Side betting circle",
    "East aisle",
    "Valet corridor",
    "Players club desk",
    "Smoking lounge door",
    "Main cage window",
    "West stairwell",
    "Gift shop alcove",
    "Lounge banquette",
    "South fire exit",
    "Change booth",
)

ACTIVITIES = (
    "Subject placed chips on the pass line",
    "Subject exchanged chips for cash",
    "Subject left the seat and walked toward the cage",
    "Subject used a phone under the table rail",
    "Subject passed chips to the player on the left",
    "Subject disputed a payout with the dealer",
    "Subject removed a stack from the betting circle",
    "Subject stood and signaled the floor supervisor",
    "Subject tucked chips into a jacket pocket",
    "Subject rejoined the same seat after a short absence",
    "Subject asked the dealer to color up the stacks",
    "Subject leaned across the rail and spoke to a bystander",
    "Subject held a card low and then exposed it late",
    "Subject switched a chip stack between two betting spots",
    "Subject refused to show both hands when asked",
    "Subject collected a payout and did not stack it",
    "Subject moved from a sitting position to standing behind the chair",
    "Subject handed a marker slip to the dealer",
    "Subject looked at a phone and then placed a late bet",
    "Subject covered the bet with a hand while the dealer paid the table",
    "Subject walked off the game and returned with a different chip color",
    "Subject argued about the dice call and would not let the stick continue",
    "Subject palmed a chip during the color-up",
    "Subject stood in the aisle and watched a single betting spot",
    "Subject requested a table change and stayed to watch the next hand",
)

MARKS = (
    "ash",
    "birch",
    "clover",
    "dune",
    "elm",
    "fern",
    "gorse",
    "heath",
    "ivy",
    "kelp",
    "lark",
    "moss",
    "nuthatch",
    "osprey",
    "pebble",
    "quill",
    "reed",
    "thistle",
    "willow",
    "yarrow",
)

# verb, how many observations, clock band
PLANS = (
    ("develop", 1, "midnight"),
    ("maintain", 4, "late"),
    ("develop", 3, "day"),
    ("maintain", 2, "day"),
    ("develop", 2, "day"),
    ("maintain", 3, "day"),
    ("develop", 3, "day"),
    ("maintain", 1, "early"),
    ("develop", 4, "day"),
    ("maintain", 2, "day"),
)


class Bag:
    def __init__(self, seed, n):
        prev = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        parts = [prev]
        for _ in range(15):
            prev = hashlib.sha256(prev).digest()
            parts.append(prev)
        self.data = b"".join(parts)
        self.pos = 0

    def nat(self, mod):
        chunk = self.data[self.pos:self.pos + 8]
        self.pos += 8
        if len(chunk) < 8 or mod <= 0:
            raise SystemExit("rng exhausted")
        return int.from_bytes(chunk, "big") % mod


def boundary(ch):
    return not (ch.isalnum() or ch == "_")


def whole_word(text, fact):
    if not fact or fact.strip() != fact or not fact.strip():
        return False
    start = 0
    while True:
        found = text.find(fact, start)
        if found < 0:
            return False
        before = text[found - 1] if found else " "
        end = found + len(fact)
        after = text[end] if end < len(text) else " "
        if boundary(before) and boundary(after):
            return True
        start = found + 1


def valid_time(value):
    if len(value) != 5 or value[2] != ":":
        return False
    hour, minute = value[:2], value[3:]
    if not (hour.isdigit() and minute.isdigit()):
        return False
    return 0 <= int(hour) <= 23 and 0 <= int(minute) <= 59


def valid_id(ident):
    if not ident.startswith("v-"):
        return False
    body = ident[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == "-"):
            return False
    return True


def times_for(bag, count, mode):
    if mode == "midnight":
        cursor = bag.nat(25)
    elif mode == "late":
        cursor = 23 * 60 + bag.nat(8)
    elif mode == "early":
        cursor = (1 + bag.nat(3)) * 60 + bag.nat(15)
    else:
        cursor = (8 + bag.nat(8)) * 60 + bag.nat(20)
    found = []
    for _ in range(count):
        if cursor > 23 * 60 + 59:
            raise SystemExit("time overflow")
        hour, minute = divmod(cursor, 60)
        found.append(f"{hour:02d}:{minute:02d}")
        cursor += 5 + bag.nat(6)
    if len(set(found)) != len(found):
        raise SystemExit("duplicate time")
    return found


def take_rotated(bag, pool, count):
    start = bag.nat(len(pool))
    return [pool[(start + offset) % len(pool)] for offset in range(count)]


def mark_for(index):
    number = index + 1
    parts = []
    while number:
        number, rem = divmod(number, len(MARKS))
        parts.append(MARKS[rem])
    return " ".join(parts)


def render_obs(style, observations):
    lines = []
    for ob in observations:
        clock = ob["time"]
        loc = ob["location"]
        act = ob["activity"]
        if style == 0:
            lines.append(
                "The picture worth logging was clocked at "
                + clock
                + ". The camera was holding on "
                + loc
                + ". "
                + act
                + "."
            )
        elif style == 1:
            lines.append(
                "At "
                + clock
                + " the operator rolled the shot onto "
                + loc
                + " and held it. "
                + act
                + "."
            )
        elif style == 2:
            lines.append(
                "I wrote this down because it has to be in the log: "
                + act
                + ". That was at "
                + clock
                + ", and I was watching "
                + loc
                + "."
            )
        elif style == 3:
            lines.append(
                "The rover called from "
                + loc
                + " and stamped the clock at "
                + clock
                + ". "
                + act
                + "."
            )
        elif style == 4:
            lines.append(
                "The dealer reported that this occurred: "
                + act
                + ". The dealer pointed out "
                + loc
                + " and gave the time "
                + clock
                + "."
            )
        elif style == 5:
            lines.append(
                "Incoming note, still unwritten, from "
                + loc
                + " at "
                + clock
                + ". "
                + act
                + "."
            )
        elif style == 6:
            lines.append(
                "At "
                + clock
                + " I had "
                + loc
                + " in the frame and I did not cut away. "
                + act
                + "."
            )
        elif style == 7:
            lines.append(
                "The window clerk saw the patron at "
                + clock
                + " at "
                + loc
                + ". "
                + act
                + "."
            )
        elif style == 8:
            lines.append(
                "Review mark "
                + clock
                + ", camera held on "
                + loc
                + ". "
                + act
                + "."
            )
        elif style == 9:
            lines.append(
                act
                + ". The jacket clock for that line is "
                + clock
                + ", and the spot named is "
                + loc
                + "."
            )
        else:
            raise SystemExit("bad style")
    return "\n".join(lines)


def render(style, house, observer, subject, area, mark, observations):
    body = render_obs(style, observations)
    route = "Routing words " + mark + "."
    if style == 0:
        parts = [
            house,
            "Camera desk scratch sheet. " + route,
            "",
            "No log of surveillance observations is on file for this patron. "
            + observer
            + " finished the after-midnight pass in the "
            + area
            + " and asked the clerk to develop a log of surveillance observations from the scratch sheet alone.",
            "",
            "The patron followed on the pass was " + subject + ".",
            "",
            body,
            "",
            "Nothing on this sheet is optional. The rest of the pass was empty aisles and is not part of the log. Send the new log to the shift lieutenant when it is typed.",
        ]
    elif style == 1:
        parts = [
            house,
            "Late watch continuation. " + route,
            "",
            observer
            + " already opened the book on "
            + subject
            + " and needs the clerk to maintain the log of surveillance observations. Do not open another book for the same patron.",
            "",
            body,
            "",
            "Each contact above belongs on the "
            + area
            + " book. The late watch ends when the lieutenant signs the pages.",
        ]
    elif style == 2:
        parts = [
            house,
            "Message for the surveillance clerk. " + route,
            "",
            "From "
            + observer
            + ". I was covering the "
            + area
            + " and I have notes on "
            + subject
            + ", but no log exists yet. Please develop a log of surveillance observations before this shift ends.",
            "",
            body,
            "",
            "I will sign the log after the clerk has typed it. Do not leave any line above out of the log.",
        ]
    elif style == 3:
        parts = [
            house,
            "Radio transcript, surveillance channel. " + route,
            "",
            "Desk copy of "
            + observer
            + ", who stayed in the "
            + area
            + " and kept eyes on "
            + subject
            + ". The instruction on the air was to maintain the log of surveillance observations already started this shift.",
            "",
            body,
            "",
            "Dispatch told the rover to stay off the channel. The channel went quiet after that. Type every call above into the open log.",
        ]
    elif style == 4:
        parts = [
            house,
            "Dealer call-down brought upstairs. " + route,
            "",
            "The "
            + area
            + " desk has no log of surveillance observations for the player the dealer named, "
            + subject
            + ". "
            + observer
            + " took the call and wants the clerk to develop a log of surveillance observations from the call-down.",
            "",
            body,
            "",
            "Return the typed log to the pit so the dealer can initial the jacket. Use every report above.",
        ]
    elif style == 5:
        parts = [
            house,
            "Outgoing floor handover. " + route,
            "",
            observer
            + " is leaving the "
            + area
            + " with the book still open on "
            + subject
            + ". Incoming staff will maintain the log of surveillance observations by adding the contacts that are not written in yet.",
            "",
            body,
            "",
            "After those lines are in, the handover is complete and the same log stays with the incoming officer. Do not drop a line.",
        ]
    elif style == 6:
        parts = [
            house,
            "Floor notebook page, copied for the clerk. " + route,
            "",
            "Cameras stayed in the "
            + area
            + ". The page was written by "
            + observer
            + ". A log of surveillance observations has not been started, and the clerk should develop a log of surveillance observations from this page.",
            "",
            body,
            "",
            "The page names a single patron, "
            + subject
            + ". Do not add anyone else to the new log. Every notebook line above belongs in it.",
        ]
    elif style == 7:
        parts = [
            house,
            "Cage window slip for surveillance. " + route,
            "",
            observer
            + " left this slip so the clerk would maintain the log of surveillance observations, which is already open. The slip is about "
            + subject
            + ", and the play described was in the "
            + area
            + ". It was an early morning cash-out.",
            "",
            body,
            "",
            "Staple the slip to the open log after the line is entered.",
        ]
    elif style == 8:
        parts = [
            house,
            "Camera review memo. " + route,
            "",
            "Reviewer "
            + observer
            + " watched "
            + subject
            + " during a quiet stretch of the day. The clerk must develop a log of surveillance observations from the memo. Coverage on this memo is the "
            + area
            + ".",
            "",
            body,
            "",
            "The memo is the full set of marks. Type the pages from these marks and no other reel.",
        ]
    elif style == 9:
        parts = [
            house,
            "Incident jacket, still open. " + route,
            "",
            "Officer "
            + observer
            + " returned to the jacket on "
            + subject
            + " while assigned to the "
            + area
            + ". The clerk has to maintain the log of surveillance observations inside the jacket.",
            "",
            body,
            "",
            "Close the jacket only after the log has been brought current with every line above.",
        ]
    else:
        raise SystemExit("bad style")
    return "\n".join(parts)


def phrase_for(verb):
    if verb == "develop":
        return "develop a log of surveillance observations"
    if verb == "maintain":
        return "maintain the log of surveillance observations"
    raise SystemExit("bad verb")


def check_row(text, facts):
    if tuple(facts.keys()) != ("observer", "subject", "area", "observations"):
        raise SystemExit("fact keys")
    for key in ("observer", "subject", "area"):
        value = facts[key]
        if not isinstance(value, str) or not whole_word(text, value):
            raise SystemExit("unstated")
    observations = facts["observations"]
    if not isinstance(observations, list) or not observations:
        raise SystemExit("observations")
    for ob in observations:
        if tuple(ob.keys()) != ("time", "location", "activity"):
            raise SystemExit("obs keys")
        for key in ("time", "location", "activity"):
            value = ob[key]
            if not isinstance(value, str) or not whole_word(text, value):
                raise SystemExit("unstated")
        if not valid_time(ob["time"]):
            raise SystemExit("bad time")


def fold(text):
    return " ".join(text.lower().split())


def wording_key(text):
    out = []
    index = 0
    raw = text.lower()
    size = len(raw)
    while index < size:
        if raw[index].isdigit():
            while index < size and raw[index].isdigit():
                index += 1
            out.append("0")
        elif raw[index].isspace():
            while index < size and raw[index].isspace():
                index += 1
            out.append(" ")
        else:
            out.append(raw[index])
            index += 1
    return "".join(out).strip()


def build(seed, index):
    style = index % len(PLANS)
    verb, count, mode = PLANS[style]
    bag = Bag(seed, index)
    observer = OBSERVERS[bag.nat(len(OBSERVERS))]
    subject = SUBJECTS[bag.nat(len(SUBJECTS))]
    area = AREAS[bag.nat(len(AREAS))]
    house = HOUSES[bag.nat(len(HOUSES))]
    clocks = times_for(bag, count, mode)
    locations = take_rotated(bag, LOCATIONS, count)
    activities = take_rotated(bag, ACTIVITIES, count)
    if not (len(clocks) == len(locations) == len(activities) == count):
        raise SystemExit("count")
    observations = []
    for clock, loc, act in zip(clocks, locations, activities):
        observations.append({"time": clock, "location": loc, "activity": act})
    facts = {
        "observer": observer,
        "subject": subject,
        "area": area,
        "observations": observations,
    }
    text = render(style, house, observer, subject, area, mark_for(index), observations)
    if phrase_for(verb) not in text:
        raise SystemExit("coverage phrase")
    check_row(text, facts)
    ident = "v-t21145-" + f"{index:02d}"
    if not valid_id(ident):
        raise SystemExit("id")
    return {
        "id": ident,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", dest="per_task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit("bad count")
    rows = [build(args.seed, index) for index in range(args.per_task)]
    seen = set()
    ids = set()
    wordings = {}
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise SystemExit("keys")
        if row["id"] in ids:
            raise SystemExit("id")
        ids.add(row["id"])
        if row["sample_no"] != SAMPLE_NO or not isinstance(row["sample_no"], int):
            raise SystemExit("sample")
        folded = fold(row["input"])
        if not folded or folded in seen:
            raise SystemExit("duplicate input")
        seen.add(folded)
        key = wording_key(row["input"])
        wordings[key] = wordings.get(key, 0) + 1
    if rows and len(rows) >= 2 and max(wordings.values()) * 2 > len(rows):
        raise SystemExit("wording")
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
