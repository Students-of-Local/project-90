import argparse
import hashlib
import json
import sys

SAMPLE_NO = 719

SUPERVISORS = [
    "Helen Cho",
    "Andre Polk",
    "Ruthie Nguyen",
    "Claire Voss",
    "Owen Briggs",
    "Elena Marchetti",
    "Cole Brennan",
    "Nadine Okonkwo",
    "Felix Hart",
    "Marisol Vega",
    "Jonah Ellison",
    "Priya Raman",
    "Seth Calder",
    "Leah Ostrow",
    "Hugo Benedetti",
    "Mina Farouk",
]

VENUES = [
    "Pine Street mobile unit",
    "Harbor civic stage",
    "West annex edit floor",
    "Lakeside worship hall",
    "Red barn sound stage",
    "Municipal channel control",
    "Orchard theater booth",
    "North wharf broadcast",
    "Cedar gym production",
    "Kiln room rehearsal",
]

SHOWS = [
    "the spring choir concert",
    "the council debate taping",
    "a touring dance program",
    "the morning news block",
    "rehearsal for the alumni gala",
    "the youth orchestra stream",
    "a closed workshop recording",
    "the weekend matinee",
]

VENDORS = [
    "Northwind Broadcast Supply",
    "Hale Stage Electric",
    "Little Owl Audio",
    "Brightline Screens",
    "Copper Lantern Comms",
    "Sable River Lighting",
    "Kindling Path Video",
    "Open Meadow Rigging",
]

EQUIPMENT = [
    "Truck 4 Wireless Rack WX-18",
    "Announce Mic Shure SM7B",
    "Field Mixer Zoom F8",
    "Followspot Lycian 1290",
    "LED Par Can Row C",
    "Stage Left LED Wall L4",
    "Control Monitor WM-17",
    "Gimbal Cam A RS3",
    "Edit Surface SSL-4000",
    "Patch Bay West PB-12",
    "Choir Speaker QSC-K12",
    "Booth Server PV-2",
    "Intercom Base MS-704",
    "House Projector Barco G62",
    "Encoder AJA HELO",
    "Multiview Deck MV-16",
    "Tape Machine Otari MX5050",
    "Beltpack ClearCom BP-200",
    "Lens Case Fujinon 14x",
    "DI Rack Whirlwind D4",
    "Playback Deck H264-Unit",
    "LED Wall Processor Brompton",
    "Comm Panel Studio A",
    "Amp Rack Crown ITech",
    "Camera Head Cart 2",
    "Recorder Sound Devices 833",
    "Switch Panel Blackmagic",
    "Light Board ETC Ion",
    "Mic Stand Lot Chorus",
    "Cable Trunk Catwalk",
]

CUES = {
    "cosmetic": ["cosmetic", "scuffed", "scratched casing"],
    "degraded": ["intermittent", "degraded", "noisy", "crackling"],
    "failed": ["failed", "dead", "no output", "won't power on"],
    "safety_hazard": [
        "smoking",
        "burning smell",
        "sparking",
        "exposed wiring",
        "safety hazard",
    ],
}

THRESHOLDS = [1875, 2400, 2750, 3200, 4675, 5125, 6400, 8050, 9900, 12340]

SPECS = [
    ("cosmetic", "failed", "degraded"),
    ("degraded", "cosmetic", "failed"),
    ("cosmetic", "degraded", "safety_hazard"),
    ("failed", "safety_hazard", "cosmetic", "failed"),
    ("cosmetic", "failed"),
    ("degraded", "cosmetic", "failed", "degraded", "safety_hazard"),
    ("safety_hazard",),
    ("failed", "degraded", "cosmetic", "safety_hazard"),
    ("cosmetic", "degraded"),
    ("failed", "cosmetic", "safety_hazard"),
]


def digest_for(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Draw:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.buf = bytearray()
        self.p = 0
        self.k = 0

    def _pull(self):
        if self.k == 0:
            block = digest_for(self.seed, self.n)
        else:
            block = digest_for(f"{self.seed}-{self.k}", self.n)
        self.k += 1
        self.buf.extend(block)

    def byte(self):
        if self.p >= len(self.buf):
            self._pull()
        value = self.buf[self.p]
        self.p += 1
        return value

    def pick(self, options):
        return options[self.byte() % len(options)]


def money(amount):
    if type(amount) is not int:
        raise RuntimeError("amount type")
    if amount < 0:
        return f"-{abs(amount):,}"
    return f"${amount:,}"


def digit_runs(text):
    runs = []
    current = []
    for ch in text:
        if ch.isdigit():
            current.append(ch)
        elif current:
            runs.append("".join(current))
            current = []
    if current:
        runs.append("".join(current))
    return runs


def estimates_for(kind, threshold):
    if kind == 0:
        return [threshold - 800, threshold + 2400, 125]
    if kind == 1:
        return [threshold, 640, 310]
    if kind == 2:
        return [450, 875, threshold + 50]
    if kind == 3:
        return [threshold + 12000, 215, 980, threshold + 75]
    if kind == 4:
        return [threshold + 500, threshold - 500]
    if kind == 5:
        return [150, 480, threshold, 760, threshold + 3333]
    if kind == 6:
        return [threshold + 1]
    if kind == 7:
        return [threshold - 1, threshold + 1, 55, threshold + 8800]
    if kind == 8:
        return [threshold - 1, threshold]
    if kind == 9:
        return [threshold + 25000, 0, 190]
    raise RuntimeError("kind")


def assign_cues(draw, conds):
    chosen = []
    for cond in conds:
        options = CUES[cond]
        start = draw.byte() % len(options)
        pick = options[start]
        for step in range(len(options)):
            cand = options[(start + step) % len(options)]
            if cand not in chosen:
                pick = cand
                break
        chosen.append(pick)
    return chosen


def pick_equipment(draw, count, numbers):
    banned = {str(abs(number)) for number in numbers}
    decorated = []
    for name in EQUIPMENT:
        decorated.append((draw.byte(), draw.byte(), draw.byte(), name))
    decorated.sort()
    chosen = []
    for _a, _b, _c, name in decorated:
        if any(run in banned for run in digit_runs(name)):
            continue
        if any(name in other or other in name for other in chosen):
            continue
        chosen.append(name)
        if len(chosen) == count:
            return chosen
    raise RuntimeError("equipment pool exhausted")


def item_text(kind, it):
    eq = it["equipment"]
    cue = it["cue"]
    amt = money(it["estimate"])
    if kind == 0:
        return (
            f"Pulled card for {eq}, with a handwritten symptom of {cue}. "
            f"The vendor figure on that card is {amt}."
        )
    if kind == 1:
        return "\n".join(
            [
                f"Slip amount: {amt}.",
                f"Gear name: {eq}.",
                f"Bench note: {cue}.",
            ]
        )
    if kind == 2:
        return (
            f"Before the model line, the incoming card shows {cue}. "
            f"The model line is {eq}, and the repair slip lists {amt}."
        )
    if kind == 3:
        return "\n".join(
            [
                f"Tag name: {eq}.",
                f"Tag total: {amt}.",
                f"Crew language: {cue}.",
            ]
        )
    if kind == 4:
        return (
            f"Accounts entered {amt} for this piece. "
            f"Symptom words on the voucher are {cue}. "
            f"The piece is {eq}."
        )
    if kind == 5:
        return (
            f"The engineer set aside {eq}. "
            f"Logged wording is {cue}. "
            f"The figure written beside that line is {amt}."
        )
    if kind == 6:
        return (
            f"The unit on the lone slip is {eq}. "
            f"The only symptom line is {cue}. "
            f"The lone slip shows {amt}."
        )
    if kind == 7:
        return (
            f"Night lead wrote {cue} in the margin. "
            f"The price in that margin is {amt}. "
            f"The unit named in the margin is {eq}."
        )
    if kind == 8:
        return (
            f"The dock line names {eq}. "
            f"The price column shows {amt}. "
            f"The receiving note says {cue}."
        )
    if kind == 9:
        return (
            f"Vendor observed {cue} on this line. "
            f"The amount column shows {amt}. "
            f"The bench name is {eq}."
        )
    raise RuntimeError("unknown kind")


def render(kind, venue, show, vendor, supervisor, threshold, items):
    amt = money(threshold)
    blocks = [item_text(kind, it) for it in items]
    if kind == 0:
        parts = [
            "SHIFT PACKET",
            f"Site: {venue}",
            f"Show on the board: {show}",
            f"Slips in this packet came from {vendor}.",
            "The house rule taped inside the doghouse lid is the rule this shop uses before a repair notice goes out.",
            f"A repair quote at or above {amt} counts as a major repair.",
            f"When a quote meets that rule, notify {supervisor}.",
            "Cards are copied here in the order they were pulled off the board.",
            *blocks,
            "Leave the packet on the shop desk for the morning lead.",
        ]
    elif kind == 1:
        parts = [
            "QUOTE ENVELOPE",
            f"Kept at {venue}",
            f"For {show}.",
            f"Slips below were stapled in arrival order. They came from {vendor}.",
            f"A major-repair notice from this envelope is how the shop will notify {supervisor}.",
            *blocks,
            f"The booth binder cutoff for a major repair is {amt}, meaning that amount and anything higher.",
            "File the envelope with the show binder once the notice decision is made.",
        ]
    elif kind == 2:
        parts = [
            "DOCK INTAKE",
            f"Door: {venue}",
            f"Returning from {show}.",
            f"Paperwork is from {vendor}.",
            "Cases were opened in the order written here.",
            *blocks,
            f"The rental agreement schedule treats an estimate of {amt} or more as a major repair.",
            f"When a line meets that schedule, notify {supervisor}.",
            "Initial the dock sheet and hang it on the cage.",
        ]
    elif kind == 3:
        parts = [
            "BOOTH CLIPBOARD",
            f"Posted at {venue}",
            f"Copied for {show}.",
            f"Quote shop listed on the tags: {vendor}.",
            f"Major repair status starts at {amt}, which counts, as does any higher quote.",
            "Tags stay in the order they were hung on the clipboard.",
            *blocks,
            f"When a tag meets that status, notify {supervisor}.",
            "Return the clipboard to the booth drawer.",
        ]
    elif kind == 4:
        parts = [
            "ACCOUNTS BUNDLE",
            f"Office for {venue}",
            f"Show file: {show}",
            f"Vendor of record: {vendor}.",
            f"Accounts marks a major repair when the quote is {amt} or higher.",
            f"When a figure meets that test, notify {supervisor}.",
            "Figures below stay in the order accounts received them.",
            *blocks,
            "Pin the accounts copy to the green board.",
        ]
    elif kind == 5:
        parts = [
            "RADIO LOG",
            f"Room: {venue}",
            f"Program: {show}",
            f"Quote shop: {vendor}",
            "Calls were copied in the order the board handed them over.",
            blocks[0],
            blocks[1],
            f"Handbook line copied into the log here: a repair estimate of {amt} or any higher amount counts as a major repair.",
            blocks[2],
            blocks[3],
            blocks[4],
            f"When a line meets that handbook rule, notify {supervisor}.",
            "Slide the handbook sheet back into the plastic sleeve.",
        ]
    elif kind == 6:
        parts = [
            "CAPITAL TRAY",
            f"Shop: {venue}",
            f"After {show}, the tray was sorted.",
            "The rest of the package was expendables and gaff tape, and no other repair slip was attached.",
            f"Quote shop on the slip: {vendor}.",
            blocks[0],
            "Nothing else in the tray carries a repair figure.",
            f"Policy box on the tray: a quote at or above {amt} counts as a major repair.",
            f"When a slip meets that box, notify {supervisor}.",
            "Set the lone slip in the wooden tray by the patch.",
        ]
    elif kind == 7:
        parts = [
            "GATE LOG",
            f"Gate at {venue}",
            f"Event: {show}",
            f"Shop that priced the tags: {vendor}",
            "Crew cards follow in walk order. Night-lead margins are transcribed below.",
            f"The gate copy of the repair rule says a quote of {amt} or more is a major repair.",
            *blocks,
            f"When a card meets that rule, notify {supervisor}.",
            "Lock the gate log in the rolling cabinet.",
        ]
    elif kind == 8:
        parts = [
            "RENTAL RETURN",
            f"Cage: {venue}",
            f"Came back from {show}.",
            f"Pricing shop: {vendor}",
            "The clerk wrote the rows in the order the cases hit the dock.",
            f"The name on the notify line is {supervisor}.",
            *blocks,
            f"Footer stamp: an estimate of {amt} or more counts as a major repair.",
            "Stamp the dock log and walk it upstairs.",
        ]
    elif kind == 9:
        parts = [
            "VENDOR BUNDLE",
            f"Received at {venue} after {show}.",
            f"The bundle is the {vendor} packet, still in arrival order.",
            *blocks,
            "COVER SLIP",
            f"A quote at or above {amt} is a major repair under the house rule copied onto this slip.",
            f"Cover slip says to notify {supervisor}.",
            "Paper-clip the cover slip to the vendor bundle.",
        ]
    else:
        raise RuntimeError("unknown kind")
    return "\n\n".join(parts)


def row_id(seed, index):
    suffix = digest_for(seed, index)[:2].hex()
    return f"v-719-{index:02d}-{suffix}"


def build_row(seed, index):
    kind = index % 10
    draw = Draw(seed, index)
    threshold = THRESHOLDS[draw.byte() % len(THRESHOLDS)]
    estimates = estimates_for(kind, threshold)
    conds = SPECS[kind]
    if len(estimates) != len(conds):
        raise RuntimeError("spec length")
    cues = assign_cues(draw, conds)
    names = pick_equipment(draw, len(conds), [threshold, *estimates])
    supervisor = draw.pick(SUPERVISORS)
    venue = draw.pick(VENUES)
    show = draw.pick(SHOWS)
    vendor = draw.pick(VENDORS)
    items = []
    for equipment, cond, estimate, cue in zip(names, conds, estimates, cues):
        items.append(
            {
                "equipment": equipment,
                "condition": cond,
                "estimate": estimate,
                "cue": cue,
            }
        )
    text = render(kind, venue, show, vendor, supervisor, threshold, items)
    facts_items = [
        {
            "equipment": it["equipment"],
            "condition": it["condition"],
            "estimate": it["estimate"],
        }
        for it in items
    ]
    return {
        "id": row_id(seed, index),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "supervisor": supervisor,
            "threshold": threshold,
            "items": facts_items,
        },
        "cue_list": [it["cue"] for it in items],
    }


def count_whole(text, phrase):
    count = 0
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return count
        before_ok = found == 0 or not text[found - 1].isalnum()
        end = found + len(phrase)
        after_ok = end == len(text) or not text[end].isalnum()
        if before_ok and after_ok:
            count += 1
            start = end
        else:
            start = found + 1


def strip_money_punct(text):
    chars = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "$":
            i += 1
            continue
        if (
            ch == ","
            and chars
            and chars[-1].isdigit()
            and i + 1 < len(text)
            and text[i + 1].isdigit()
        ):
            i += 1
            continue
        chars.append(ch)
        i += 1
    return "".join(chars)


def count_number(text, number):
    folded = strip_money_punct(text)
    count = 0
    i = 0
    n = len(folded)
    while i < n:
        ch = folded[i]
        if ch == "-" and i + 1 < n and folded[i + 1].isdigit():
            prev = folded[i - 1] if i else ""
            if prev == "" or not prev.isalnum():
                j = i + 1
                while j < n and folded[j].isdigit():
                    j += 1
                if int(folded[i:j]) == number:
                    count += 1
                i = j
                continue
        if ch.isdigit():
            j = i
            while j < n and folded[j].isdigit():
                j += 1
            if int(folded[i:j]) == number:
                count += 1
            i = j
            continue
        i += 1
    return count


def wording_key(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            out.append("0")
            while i < n and text[i].isdigit():
                i += 1
            continue
        if text[i].isspace():
            if not out or out[-1] != " ":
                out.append(" ")
            while i < n and text[i].isspace():
                i += 1
            continue
        out.append(text[i])
        i += 1
    return "".join(out).strip()


def id_ok(value):
    if not value.startswith("v-"):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isascii() and (ch.isalnum() or ch == "-")):
            return False
    return True


def screen_constants():
    blobs = SUPERVISORS + VENUES + SHOWS + VENDORS + EQUIPMENT
    for blob in blobs:
        if not blob.strip():
            raise RuntimeError("blank name")
        for phrases in CUES.values():
            for phrase in phrases:
                if count_whole(blob, phrase) or count_whole(blob.lower(), phrase):
                    raise RuntimeError("cue leaked into name list")
        if blob not in EQUIPMENT and any(ch.isdigit() for ch in blob):
            raise RuntimeError("unexpected digit")


def public_row(row):
    return {
        "id": row["id"],
        "sample_no": row["sample_no"],
        "input": row["input"],
        "facts": row["facts"],
    }


def validate(rows):
    screen_constants()
    ids = []
    folds = []
    keys = []
    seen_conditions = set()
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts", "cue_list"}:
            raise RuntimeError("internal keys")
        if "expected" in row:
            raise RuntimeError("expected")
        if not id_ok(row["id"]):
            raise RuntimeError("bad id")
        if type(row["sample_no"]) is not int or row["sample_no"] != SAMPLE_NO:
            raise RuntimeError("sample")
        facts = row["facts"]
        if set(facts) != {"supervisor", "threshold", "items"}:
            raise RuntimeError("fact keys")
        supervisor = facts["supervisor"]
        threshold = facts["threshold"]
        items = facts["items"]
        if type(supervisor) is not str or not supervisor.strip():
            raise RuntimeError("supervisor")
        if type(threshold) is not int:
            raise RuntimeError("threshold type")
        if type(items) is not list or not items:
            raise RuntimeError("items")
        text = row["input"]
        if count_whole(text, supervisor) != 1:
            raise RuntimeError("supervisor count")
        wanted_numbers = {threshold: 1}
        cues_wanted = {}
        for cue in row["cue_list"]:
            cues_wanted[cue] = cues_wanted.get(cue, 0) + 1
        if len(row["cue_list"]) != len(items):
            raise RuntimeError("cue length")
        for it, cue in zip(items, row["cue_list"]):
            if set(it) != {"equipment", "condition", "estimate"}:
                raise RuntimeError("item keys")
            if type(it["equipment"]) is not str or not it["equipment"].strip():
                raise RuntimeError("equipment")
            if type(it["estimate"]) is not int:
                raise RuntimeError("estimate type")
            if it["condition"] not in CUES or cue not in CUES[it["condition"]]:
                raise RuntimeError("cue map")
            if count_whole(text, it["equipment"]) != 1:
                raise RuntimeError("equipment count")
            wanted_numbers[it["estimate"]] = wanted_numbers.get(it["estimate"], 0) + 1
            seen_conditions.add(it["condition"])
        for phrase_list in CUES.values():
            for phrase in phrase_list:
                if count_whole(text, phrase) != cues_wanted.get(phrase, 0):
                    raise RuntimeError("cue count")
        for number, want in wanted_numbers.items():
            got = count_number(text, number)
            if got != want:
                raise RuntimeError("number mismatch")
        if not any(it["estimate"] >= threshold for it in items):
            raise RuntimeError("no major repair")
        ids.append(row["id"])
        folds.append(" ".join(text.lower().split()))
        keys.append(wording_key(text))
    if len(set(ids)) != len(ids):
        raise RuntimeError("duplicate id")
    if len(set(folds)) != len(folds):
        raise RuntimeError("duplicate input")
    if rows and len(seen_conditions) < 2:
        raise RuntimeError("enum variety")
    if len(rows) >= 2:
        for key in set(keys):
            if keys.count(key) * 2 > len(rows):
                raise RuntimeError("wording variety")
    if len(rows) >= 10:
        flags = {
            "equal": False,
            "below": False,
            "cosmetic_major": False,
            "failed_minor": False,
            "hazard_major": False,
            "hazard_minor": False,
            "degraded_major": False,
        }
        for row in rows:
            limit = row["facts"]["threshold"]
            for it in row["facts"]["items"]:
                estimate = it["estimate"]
                cond = it["condition"]
                if estimate == limit:
                    flags["equal"] = True
                if estimate >= limit:
                    if cond == "cosmetic":
                        flags["cosmetic_major"] = True
                    if cond == "degraded":
                        flags["degraded_major"] = True
                    if cond == "safety_hazard":
                        flags["hazard_major"] = True
                else:
                    flags["below"] = True
                    if cond == "failed":
                        flags["failed_minor"] = True
                    if cond == "safety_hazard":
                        flags["hazard_minor"] = True
        if not all(flags.values()):
            raise RuntimeError("coverage gap")


def generate(seed, per_task):
    rows = [build_row(seed, index) for index in range(per_task)]
    validate(rows)
    return [public_row(row) for row in rows]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args(argv)
    if args.per_task < 0:
        raise SystemExit(2)
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
