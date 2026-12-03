import argparse
import datetime
import hashlib
import json
import sys

SAMPLE_NO = 317

CUES = {
    "critical": ("critical", "blocker", "must ship"),
    "high": ("high priority", "high"),
    "medium": ("medium", "normal"),
    "low": ("low priority", "low", "nice to have"),
}
PRIORITIES = ("critical", "high", "medium", "low")
COUNTS = (2, 3, 1, 4, 2, 3, 2, 4, 1, 3)
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
FEATURE_LEFT = (
    "Lantern", "Glacier", "Signal", "Moss", "Clockwork", "Dust", "Ember",
    "Marble", "Violet", "Brass", "Cedar", "Quartz", "Tide", "Paper", "Iron",
    "Amber", "Silk", "Cinder", "Slate", "Birch", "Copper", "Granite",
    "Saffron", "Cobalt", "Juniper", "Pewter", "Olive", "Maple", "Pine",
    "Rust", "Coral", "Flint",
)
FEATURE_RIGHT = (
    "Relay", "Ferry", "Kite Line", "Garden", "Lift", "Market", "Beacon",
    "Aqueduct", "Orchard", "Compass", "Outpost", "Mirror", "Bell", "Sluice",
    "Vault", "Caravan", "Courier", "Bridge", "Court", "Switch", "Gallery",
    "Furnace", "Causeway", "Lookout", "Cistern", "Arcade", "Depot",
)
PLACES = (
    "North Dock", "Cedar Yard", "Glass Hall", "Amber Stair", "Quarry Gate",
    "Relay Tower", "Market Row", "Orchard Path", "Slate Bridge", "Kiln Court",
    "West Spur", "Round Plaza", "Echo Cave", "Pine Wharf", "Red Canal",
)
THINGS = (
    "lantern", "ferry", "kite", "cistern", "banner", "pulley", "wagon",
    "spool", "chart", "anchor", "bellows", "ledger", "beacon", "crate",
    "compass", "mirror", "token", "sluice",
)
QUALITIES = (
    "valid", "duplicate", "distant", "empty", "locked", "open", "partial",
    "paired", "solo", "marked",
)
EVENTS = (
    "sunset", "storm", "pause", "reload", "swap", "handshake", "blackout",
    "reset", "chime", "drift",
)
AUTHORS = (
    "Rowan Hale", "Mina Brooks", "Eden Cho", "Samir Quinn", "Lila Voss",
    "Theo Park", "Nora Ellis", "Jules Kemp", "Priya Shah", "Owen Blake",
    "Cara Nguyen", "Felix Ortiz", "Greta Holm", "Ivan Petrov", "Sable Trent",
    "Yara Singh",
)
STUDIOS = (
    "Northglass Games", "Red Lantern Studio", "Cedar Kiln", "Paper Compass",
    "Iron Orchard", "Glass Ferry", "Amber Works", "Violet Depot",
    "Birch Arcade", "Cobalt Cistern",
)
PACKETS = (
    "Ash", "Cove", "Dale", "Elm", "Fern", "Glen", "Heath", "Ivy", "Maple", "Pine",
)
ORDINALS = ("first", "second", "third", "fourth")
LETTERS = ("A", "B", "C", "D")
EXTRAS = (
    "Sent ahead of the Friday playtest. Animation polish stays on a separate sheet.",
    "Room booking for Thursday is still being sorted. These notes replace the whiteboard scratch.",
    "Art is a placeholder mesh. Audio stingers are not part of this page.",
    "Lighting bugs are tracked on another sheet. Rows below are the only checks to file.",
    "I will be in the kiln after lunch if a step is unclear.",
    "Please run this on the next client build, desktop and controller.",
    "Ignore the old scratch list; it was erased after review.",
    "Exported from the design tracker. Blank cells are intentional.",
    "The fish doodle on the whiteboard is not a check.",
    "Questions about camera shake go to the animation channel.",
)
INTROS = (
    "Please provide this test specification to the quality assurance staff before the Friday playtest.",
    "Quality assurance staff asked us to provide a test specification, and these notes are it.",
    "Provide this page to quality assurance staff as the test specification for the build.",
    "Provide the register rows to quality assurance staff as the test specification.",
    "I am providing the test specification to the quality assurance staff in this thread.",
    "This letter is the test specification we provide to quality assurance staff.",
    "Checklist we provide to quality assurance staff as the test specification.",
    "Provide this grid to quality assurance staff as the test specification.",
    "Provide the following test specification to quality assurance staff with the release candidate.",
    "We owe quality assurance staff a test specification, and we will provide the checks below.",
)


class Bag:
    def __init__(self, seed, n, attempt):
        self.base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.attempt = attempt
        self.k = 0

    def _u(self):
        self.k += 1
        digest = hashlib.sha256(
            self.base + bytes([self.attempt & 255]) + self.k.to_bytes(4, "big")
        ).digest()
        return int.from_bytes(digest[:8], "big")

    def choice(self, seq):
        return seq[self._u() % len(seq)]

    def integer(self, lo, hi):
        return lo + self._u() % (hi - lo + 1)


def appears(text, phrase, ignore_case=False):
    if not phrase or not phrase.strip():
        return False
    if ignore_case:
        hay = text.casefold()
        needle = phrase.casefold()
    else:
        hay = text
        needle = phrase
    start = 0
    while True:
        i = hay.find(needle, start)
        if i < 0:
            return False
        end = i + len(needle)
        before = i == 0 or not hay[i - 1].isalnum()
        after = end == len(hay) or not hay[end].isalnum()
        if before and after:
            return True
        start = i + 1


def mask_ci(text, phrase):
    hay = text.casefold()
    needle = phrase.casefold()
    chars = list(text)
    start = 0
    while True:
        i = hay.find(needle, start)
        if i < 0:
            break
        end = i + len(needle)
        before = i == 0 or not hay[i - 1].isalnum()
        after = end == len(hay) or not hay[end].isalnum()
        if before and after:
            for j in range(i, end):
                chars[j] = " "
            hay = "".join(chars).casefold()
            start = end
        else:
            start = i + 1
    return "".join(chars)


def has_any_cue(text):
    for phrases in CUES.values():
        for phrase in phrases:
            if appears(text, phrase, True):
                return True
    return False


def foreign_cue(text, value):
    masked = text
    for phrase in sorted(CUES[value], key=len, reverse=True):
        masked = mask_ci(masked, phrase)
    for other, phrases in CUES.items():
        if other == value:
            continue
        for phrase in phrases:
            if appears(masked, phrase, True):
                return phrase
    return None


def nested(strings):
    for i, left in enumerate(strings):
        for j, right in enumerate(strings):
            if i != j and appears(left, right):
                return True
    return False


def take(bag, pool, used):
    for _ in range(len(pool) * 2):
        item = bag.choice(pool)
        if item not in used:
            used.add(item)
            return item
    item = bag.choice(pool) + " " + bag.choice(pool)
    used.add(item)
    return item


def cap(word):
    return word[:1].upper() + word[1:]


def make_case(bag, pattern, used):
    thing = take(bag, THINGS, used)
    thing2 = take(bag, THINGS, used)
    place = take(bag, PLACES, used)
    quality = bag.choice(QUALITIES)
    event = bag.choice(EVENTS)
    n1 = bag.integer(2, 9)
    n2 = bag.integer(3, 18)
    nums = []
    guard = 0
    while len(nums) < 3 and guard < 40:
        guard += 1
        val = bag.integer(2, 40)
        if val not in nums:
            nums.append(val)
    while len(nums) < 3:
        nums.append(2 + len(nums))
    titled = cap(thing)
    if pattern == 0:
        case = {
            "name": f"{titled} accepts a {quality} signal",
            "precondition": f"Player stands in {place}",
            "action": f"Press the {thing2} control",
            "expected_result": f"{titled} icon appears in the {place} panel",
        }
    elif pattern == 1:
        case = {
            "name": f"{titled} rejects a {quality} choice",
            "precondition": f"{n1} units of {thing2} within {n2} tiles",
            "action": f"Select {thing} A then {thing2} B",
            "expected_result": f"Warning banner shown; no {thing} created",
        }
    elif pattern == 2:
        case = {
            "name": f"{titled} pauses at {event}",
            "precondition": f"Session is on the {place} map",
            "action": f"Wait {n1} seconds beside {place}",
            "expected_result": f"Camera frames only {place}",
        }
    elif pattern == 3:
        case = {
            "name": f"{titled} stores a {quality} load",
            "precondition": f"Inventory holds {n1} units",
            "action": f"Drag {thing2} onto {place}",
            "expected_result": f"Counter for {thing} becomes {n2}",
        }
    elif pattern == 4:
        case = {
            "name": f"{titled} clears on {event}",
            "precondition": f"Timer offset is -{n1} seconds",
            "action": f"Trigger {event} from the pause menu",
            "expected_result": f"Onscreen note reads {thing} ready",
        }
    else:
        case = {
            "name": f"{titled} links the {quality} marks",
            "precondition": f"Spawn marks are {nums[0]}, {nums[1]}, and {nums[2]}",
            "action": f"Open the chart for {place}",
            "expected_result": f"A line joins every {thing} mark",
        }
    if any(not value.strip() for value in case.values()):
        return None
    if any(has_any_cue(value) for value in case.values()):
        return None
    return case


def cue_line(kind, cue):
    carriers = (
        f"Scheduling tag is {cue}.",
        f"The milestone board reads {cue}.",
        f"Production marked this {cue}.",
        f"The slice queue entry says {cue}.",
        f"Tracker rank for the feature: {cue}.",
        f"Design's call for this build is {cue}.",
        f"Board stamp: {cue}.",
        f"Queue note from production: {cue}.",
        f"The pass is tagged {cue}.",
        f"Written on the milestone card as {cue}.",
    )
    return carriers[kind]


def feature_sentence(kind, feature):
    sentences = (
        f"The feature this packet covers is {feature}.",
        f"Tracker system: {feature}.",
        feature,
        f"Feature cell: {feature}.",
        f"The feature is {feature}.",
        f"Everything above belongs to the feature {feature}.",
        feature,
        f"System under the grid: {feature}.",
        f"Feature: {feature}",
        f"The working name on the design board is {feature}.",
    )
    return sentences[kind]


def case_lines(kind, index, case):
    name = case["name"]
    pre = case["precondition"]
    action = case["action"]
    result = case["expected_result"]
    if kind == 0:
        return [
            f"Check title: {name}",
            f"Setup: {pre}",
            f"Player action: {action}",
            f"Pass when: {result}",
            "",
        ]
    if kind == 1:
        return [
            f"Pass condition - {result}",
            f"What the tester does - {action}",
            f"World before the check - {pre}",
            f"File this check as - {name}",
            "",
        ]
    if kind == 2:
        return [
            f"World state required: {pre}",
            f"Tester input: {action}",
            f"Observable result: {result}",
            f"Title on the board: {name}",
        ]
    if kind == 3:
        return [f"{name} // {result} // {pre} // {action}"]
    if kind == 4:
        word = ORDINALS[index]
        return [
            f"On the {word} check, the title is {name}",
            f"Start state: {pre}",
            f"Do this: {action}",
            f"We should see: {result}",
        ]
    if kind == 5:
        return [
            f"Check name: {name}",
            f"Given: {pre}",
            f"Player will: {action}",
            f"Result we want: {result}",
            "",
        ]
    if kind == 6:
        return [
            f"Input: {action}",
            f"Result: {result}",
            f"Title: {name}",
            f"World: {pre}",
            "",
        ]
    if kind == 7:
        fields = (result, name, pre, action)
        return [",".join('"' + field + '"' for field in fields)]
    if kind == 8:
        return [
            f"Precondition - {pre}",
            f"Name - {name}",
            f"Expected result - {result}",
            f"Action - {action}",
        ]
    letter = LETTERS[index]
    return [
        f"Check {letter}",
        f"The board title reads {name}.",
        f"Before anyone presses a key, {pre}.",
        f"The move under test: {action}.",
        f"Watch the screen for this: {result}.",
        "",
    ]


def render(kind, meta, cases):
    cue = cue_line(kind, meta["cue"])
    feature = feature_sentence(kind, meta["feature"])
    blocks = []
    for index, case in enumerate(cases):
        blocks.extend(case_lines(kind, index, case))
    body = "\n".join(blocks).rstrip()
    stamp = (
        f"Author: {meta['author']}\n"
        f"Date: {meta['when']}\n"
        f"Studio: {meta['studio']}\n"
        f"Build: {meta['build']}\n"
        f"Packet: {meta['packet']}\n"
        f"Ticket: {meta['ticket']}"
    )
    intro = INTROS[kind]
    extra = EXTRAS[kind]
    if kind == 0:
        text = (
            f"From: {meta['author']}, design\n"
            "To: Quality assurance staff\n"
            f"{stamp}\n\n"
            f"{intro}\n"
            f"{feature}\n"
            f"{cue}\n\n"
            f"{body}\n"
            f"{extra}"
        )
    elif kind == 1:
        text = (
            "Playtest sync notes\n"
            f"Recorder: {meta['author']}\n"
            f"{stamp}\n\n"
            f"{intro}\n\n"
            f"{body}\n\n"
            f"{feature}\n"
            f"{cue}\n"
            f"{extra}"
        )
    elif kind == 2:
        text = (
            f"{feature}\n\n"
            "Design section for quality assurance staff\n"
            f"{stamp}\n\n"
            f"{intro}\n"
            f"{cue}\n\n"
            f"{body}\n\n"
            f"{extra}"
        )
    elif kind == 3:
        text = (
            "Verification register\n"
            "Audience: quality assurance staff\n"
            f"Clerk: {meta['author']}\n"
            f"{stamp}\n\n"
            f"{intro}\n"
            f"{feature}\n"
            f"{cue}\n"
            "Columns run title, then result, then world, then action.\n"
            f"{body}\n"
            f"{extra}"
        )
    elif kind == 4:
        when = meta["when"]
        author = meta["author"]
        lines = [
            f"[{when}] {author}: {intro}",
            (
                f"[{when}] {author}: studio {meta['studio']}, build {meta['build']}, "
                f"ticket {meta['ticket']}, packet {meta['packet']}."
            ),
            f"[{when}] {author}: {cue}",
            f"[{when}] {author}: {feature}",
        ]
        for index, case in enumerate(cases):
            for line in case_lines(4, index, case):
                lines.append(f"[{when}] {author}: {line}")
        lines.append(f"[{when}] {author}: {extra}")
        text = "\n".join(lines)
    elif kind == 5:
        text = (
            f"{meta['when']}\n"
            f"{meta['studio']}\n"
            f"Build {meta['build']}\n"
            f"Packet {meta['packet']}\n"
            f"Ticket {meta['ticket']}\n\n"
            "Hello quality assurance staff,\n\n"
            f"{meta['author']} from design. {intro}\n"
            f"{cue}\n\n"
            f"{body}\n\n"
            f"{feature}\n"
            f"{extra}"
        )
    elif kind == 6:
        text = (
            f"{feature}\n"
            f"{intro}\n"
            f"Writer: {meta['author']} | {meta['when']} | {meta['studio']} | "
            f"build {meta['build']} | packet {meta['packet']} | ticket {meta['ticket']}\n\n"
            f"{cue}\n\n"
            f"{body}\n"
            f"{extra}"
        )
    elif kind == 7:
        text = (
            f"Exported on {meta['when']} by {meta['author']}.\n"
            f"Studio {meta['studio']}. Packet {meta['packet']}. "
            f"Build {meta['build']}. Ticket {meta['ticket']}.\n"
            f"{intro}\n"
            f"{feature}\n"
            f"{cue}\n"
            "sees,title,given,does\n"
            f"{body}\n"
            f"{extra}"
        )
    elif kind == 8:
        text = (
            "Margin note, not the marketing blurb\n"
            f"From {meta['author']} at {meta['studio']}\n"
            f"{meta['when']}, build {meta['build']}, packet {meta['packet']}, "
            f"ticket {meta['ticket']}\n\n"
            f"{intro} Ignore the old scratch list on the whiteboard; it was erased.\n"
            f"{cue}\n"
            f"{feature}\n\n"
            "Only one check survived review.\n"
            f"{body}\n\n"
            f"{extra}"
        )
    else:
        text = (
            "Walkthrough draft\n"
            f"{meta['studio']} / {meta['author']} / {meta['when']}\n"
            f"Build {meta['build']}. Packet {meta['packet']}. Ticket {meta['ticket']}.\n\n"
            f"{intro}\n"
            f"{feature}\n"
            f"{cue}\n\n"
            f"{body}\n"
            f"{extra}"
        )
    return text


def static_clean():
    blobs = list(EXTRAS) + list(INTROS) + list(AUTHORS) + list(STUDIOS) + list(PACKETS)
    blobs.extend(FEATURE_LEFT)
    blobs.extend(FEATURE_RIGHT)
    blobs.extend(PLACES)
    blobs.extend(THINGS)
    blobs.extend(QUALITIES)
    blobs.extend(EVENTS)
    blobs.extend(MONTHS)
    for kind in range(10):
        blobs.append(feature_sentence(kind, "X"))
        blobs.append(cue_line(kind, "X"))
    return not any(has_any_cue(blob) for blob in blobs)


def build(seed, n, attempt):
    if not static_clean():
        return None
    kind = n % 10
    bag = Bag(seed, n, attempt)
    priority = PRIORITIES[n % 4]
    cue = CUES[priority][bag._u() % len(CUES[priority])]
    feature = bag.choice(FEATURE_LEFT) + " " + bag.choice(FEATURE_RIGHT)
    if has_any_cue(feature):
        return None
    count = COUNTS[kind]
    used = set()
    cases = []
    seen = set()
    for index in range(count):
        found = None
        for _ in range(12):
            pattern = (n + index + attempt + bag.integer(0, 5)) % 6
            case = make_case(bag, pattern, used)
            if case is None:
                continue
            values = list(case.values())
            if any(value in seen for value in values):
                continue
            if nested([feature, *seen, *values]):
                continue
            found = case
            break
        if found is None:
            return None
        cases.append(found)
        seen.update(found.values())
    when_day = datetime.date(2026, 1, 5) + datetime.timedelta(days=bag.integer(0, 320))
    when = f"{when_day.day} {MONTHS[when_day.month - 1]} {when_day.year}"
    meta = {
        "feature": feature,
        "cue": cue,
        "author": bag.choice(AUTHORS),
        "studio": bag.choice(STUDIOS),
        "when": when,
        "build": f"{bag.integer(1, 9)}.{bag.integer(0, 42)}.{bag.integer(1, 25)}",
        "packet": bag.choice(PACKETS),
        "ticket": f"VG-{bag.integer(1000, 9999)}",
    }
    text = render(kind, meta, cases)
    strings = [feature]
    for case in cases:
        strings.extend(case.values())
    if nested(strings):
        return None
    if any(not appears(text, value) for value in strings):
        return None
    if not appears(text, cue, True):
        return None
    if foreign_cue(text, priority):
        return None
    facts = {
        "feature_name": feature,
        "priority_label": priority,
        "test_cases": cases,
    }
    return {
        "id": f"v-t317-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.exit(2)
    seen = set()
    for n in range(args.per_task):
        row = None
        for attempt in range(48):
            candidate = build(args.seed, n, attempt)
            if candidate is None:
                continue
            folded = " ".join(candidate["input"].lower().split())
            if folded in seen:
                continue
            row = candidate
            break
        if row is None:
            sys.stderr.write("gen_validation: no row\n")
            sys.exit(1)
        seen.add(" ".join(row["input"].lower().split()))
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
