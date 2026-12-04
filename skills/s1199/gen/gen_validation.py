import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1199

FIRST = [
    "Helen", "James", "Ruth", "Owen", "Clara", "Felix", "Nora", "Ivan",
    "Adele", "Simon", "Leah", "Peter", "Greta", "Hugo", "Celia", "Martin",
    "Doris", "Anton", "Willa", "Edgar",
]
LAST = [
    "Hale", "Okada", "Brennan", "Vogel", "Santos", "Ibarra", "Cho", "Petrov",
    "Lang", "Moreau", "Duval", "Pavlov", "Berg", "Quinn", "Sato", "Meyer",
    "Novak", "Ellison", "Carter", "Blum",
]

REQUEST_CUES = {
    "address_change": ["change of address", "forwarding", "new address"],
    "theft_or_loss": ["theft", "lost mail", "missing mail", "stolen"],
    "special_service": ["registered", "priority mail", "certified"],
}
LEVEL_CUES = {
    "registered": ["registered"],
    "priority": ["priority mail", "priority"],
    "none": ["no special service", "standard"],
}
ALL_REQUEST = [cue for group in REQUEST_CUES.values() for cue in group]
ALL_LEVEL = [cue for group in LEVEL_CUES.values() for cue in group]

KINDS = (
    {"key": "coa_window", "request_type": "address_change", "service_level": "none", "name": None, "date": None, "track": "none"},
    {"key": "coa_schedule", "request_type": "address_change", "service_level": "none", "name": None, "date": None, "track": "double"},
    {"key": "coa_memo", "request_type": "address_change", "service_level": "priority", "name": "Anne-Marie Keller", "date": None, "track": "split"},
    {"key": "theft_desk", "request_type": "theft_or_loss", "service_level": "none", "name": None, "date": "2024-02-29", "track": "compact"},
    {"key": "loss_search", "request_type": "theft_or_loss", "service_level": "none", "name": None, "date": None, "track": "ea"},
    {"key": "loss_counter", "request_type": "theft_or_loss", "service_level": "priority", "name": "Patrick O'Neil", "date": None, "track": "ln"},
    {"key": "stolen_slip", "request_type": "theft_or_loss", "service_level": "none", "name": "Sofia Maren Cruz", "date": "2025-12-31", "track": "k"},
    {"key": "reg_accept", "request_type": "special_service", "service_level": "registered", "name": None, "date": None, "track": "short"},
    {"key": "reg_firm", "request_type": "special_service", "service_level": "registered", "name": None, "date": None, "track": "groups"},
    {"key": "pri_pickup", "request_type": "special_service", "service_level": "priority", "name": None, "date": "2026-01-01", "track": "long"},
)

TEMPLATES = {
    "coa_window": """Cedar Station window packet
The clerk is completing the move form from the patron's packet and a photo ID.

Window {window}
Badge {clerk}
Time {hour}:{minute}
Bin {bin}

Customer name on the ID, titles left off: {name}
Old residence: {old_no} Maple Court, Faircove
Destination residence: {street_no} Willow Lane, Oakbend
ZIP on the destination card: {zip}

What the packet says the filing is: change of address
Effective date the filing should start: {date}
Class box ticked on the packet: no special service
Tracking number copied from the old receipt, spaces kept:
{tracking}

Postage taken at the window: {fee}
Ounces the patron wrote: {oz}
Sheets in the packet: {pieces}
The patron crossed out an old city and left the lines above.
The clerk read the name back and completed the form.
""",
    "coa_schedule": """Lantern Branch residence schedule
This schedule is the source the clerk copies onto the forwarding form.
A coffee stain covers one corner. The row below is still readable.

Prepared by badge {clerk}
Office drawer {bin}

Effective date
{date}

Tracking number
{tracking}

Class ticked
standard

Prior residence
{old_no} Oak Street, Riverbend

Next residence
{street_no} Lake Street, Pineridge

Customer name
{name}

Quoted fee {fee}
Declared ounces {oz}
Blank rows under this one were not copied.
The clerk completed the form from this single schedule row.
""",
    "coa_memo": """Pineridge Annex memo
To the file room. Badge {clerk} is completing a residence form from a lease brought to window {window}.
The lease was folded and the clerk smoothed it before typing.

Customer name on the photo ID and the lease: {name}
The lease shows a new address at {street_no} Pine Road, Cedar Hollow {zip}.
Class written in the margin: priority
Effective date written on the lease: {date}
Tracking number on the older receipt:
{tracking}

Fee on the lease packet: {fee}
Ounces: {oz}
Pages: {pieces}
""",
    "theft_desk": """Oakbend Main desk report
The clerk is typing the theft form while the complainant waits.
The label was wrinkled from a coat pocket but still readable.

Tracking number on the label:
{tracking}
Effective date they want on the report: {date}
Customer name, as on the ID: {name}
They dictated that the parcel was taken by theft from the vestibule.
Class word printed on the label: no special service

Desk {window}
Badge {clerk}
Ounces on the label: {oz}
Dollars they wrote down: {fee}
No witness stayed. The form is being completed from this report only.
""",
    "loss_search": """River Annex search card
Route {window}. Badge {clerk}. The clerk completes the loss form from this card and the receipt.
The receipt was torn along the top. The barcode line was intact.

Customer name of the person who asked for the search: {name}
The carrier card calls the problem lost mail.
Effective date on the back of the receipt: {date}
Tracking number on the receipt, spaces kept:
{tracking}
Class printed on the receipt: standard

Pieces named: {pieces}
Ounces: {oz}
Search fee: {fee}
The patron waits for the case copy once the form is completed.
""",
    "loss_counter": """Faircove counter notes
Time {hour}:{minute}. Window {window}. Badge {clerk}.
I am completing the loss form from these notes.

Class word on the receipt: priority
Tracking number printed on the receipt:
{tracking}
Effective date on the receipt: {date}
Customer name on the ID: {name}
The patron says this was missing mail from a porch bin.

Postage already paid: {fee}
Ounces: {oz}
Witnesses at the counter: 0
""",
    "stolen_slip": """Westpier complaint slip
Clerk badge {clerk} is completing the loss form from the slip signed at window {window}.
Rain spotted the slip. The ink did not run.

Effective date the patron circled: {date}
Customer name signed on the slip: {name}
The slip says the item was stolen off the steps.
Tracking number copied with its spaces:
{tracking}
Handling they had paid for: no special service

Fee {fee}
Ounces {oz}
The slip is the only source for the form.
""",
    "reg_accept": """Cedar finance unit acceptance sheet
The clerk is completing the registered form for one article.
The sender paid with bills and coins, and the clerk counted them twice.

Badge {clerk}
Window {window}
Customer name on the ID: {name}
Article accepted as registered.
Effective date of the acceptance: {date}
Tracking number on the registry label:
{tracking}
Postage {fee}
Ounces {oz}
Declared pieces the sender wrote: {pieces}
The article is sealed after the form is completed, and the numbered receipt goes to the sender.
""",
    "reg_firm": """Pineridge firm desk book
One entry is being copied onto a registered form. The line above belongs to a different firm and stays out.

Tracking number
{tracking}

Effective date
{date}

Ounces
{oz}

Window
{window}

Article class
registered

Customer name
{name}

Page fee
{fee}

Clerk {clerk} is completing that one registered form before closing the book.
""",
    "pri_pickup": """Lantern carrier unit pickup slip
The clerk completes the priority mail form before the carrier goes back out.
The carrier had already left the dock, so the form is filled from the slip alone.

Stop {window}
Clerk {clerk}
Effective date marked on the slip: {date}
Tracking number on the slip:
{tracking}
Charges {fee}
Parcels {pieces}
Weight {oz} ounces
Customer name of the shipper: {name}
The shipper left the slip so the office would send the parcel by priority mail.
This slip is the only source for the form.
""",
}


class Rng:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def randint(self, lo, hi):
        raw = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        span = hi - lo + 1
        return lo + (int.from_bytes(raw, "big") % span)

    def shuffle(self, items):
        found = list(items)
        for i in range(len(found) - 1, 0, -1):
            j = self.randint(0, i)
            found[i], found[j] = found[j], found[i]
        return found


def phrase_in(text, phrase, ignore_case=False):
    if not phrase.strip():
        return False
    hay = text.lower() if ignore_case else text
    needle = phrase.lower() if ignore_case else phrase
    start = 0
    size = len(needle)
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return False
        left = hay[at - 1] if at else ""
        right = hay[at + size] if at + size < len(hay) else ""
        if (left == "" or not left.isalnum()) and (right == "" or not right.isalnum()):
            return True
        start = at + 1


def extras(rng):
    digs = [rng.randint(0, 9) for _ in range(24)]
    fee_d = rng.randint(0, 18)
    fee_c = rng.randint(0, 99)
    return {
        "window": str(rng.randint(1, 12)),
        "fee": f"{fee_d}.{fee_c:02d}",
        "oz": str(rng.randint(1, 40)),
        "pieces": str(rng.randint(1, 5)),
        "clerk": str(rng.randint(100, 899)),
        "zip": str(rng.randint(10000, 99999)),
        "street_no": str(rng.randint(11, 899)),
        "old_no": str(rng.randint(11, 899)),
        "hour": f"{rng.randint(8, 17):02d}",
        "minute": f"{rng.randint(0, 59):02d}",
        "bin": "ABCDE"[rng.randint(0, 4)],
        "fi": rng.randint(0, len(FIRST) - 1),
        "li": rng.randint(0, len(LAST) - 1),
        "year": rng.randint(2023, 2026),
        "month": rng.randint(1, 12),
        "day": rng.randint(1, 28),
        "digs": "".join(str(digit) for digit in digs),
    }


def tracking_for(kind, digs):
    mode = kind["track"]
    if mode == "none":
        return "NONE"
    if mode == "double":
        return f"{digs[0:4]}  {digs[4:8]}  {digs[8:12]}"
    if mode == "short":
        return "R7K"
    if mode == "groups":
        return f"{digs[0:4]} {digs[4:8]} {digs[8:12]} {digs[12:16]} {digs[16:20]} {digs[20:22]}"
    if mode == "ea":
        return f"EA {digs[0:3]} {digs[3:6]} {digs[6:9]} US"
    if mode == "ln":
        return f"LN {digs[0:9]} US"
    if mode == "compact":
        return digs[0:20]
    if mode == "k":
        return f"K{digs[0:8]}"
    if mode == "split":
        return f"{digs[0:2]} {digs[2:18]}"
    return digs[0:16]


def pick_name(kind, ex, used):
    if kind["name"]:
        used.add(kind["name"])
        return kind["name"]
    fi, li = ex["fi"], ex["li"]
    for _ in range(len(FIRST) * len(LAST)):
        name = f"{FIRST[fi % len(FIRST)]} {LAST[li % len(LAST)]}"
        if name not in used:
            used.add(name)
            return name
        li += 1
        if li % len(LAST) == ex["li"] % len(LAST):
            fi += 1
    sys.stderr.write("name pool exhausted\n")
    sys.exit(1)


def check_row(text, facts):
    rt = facts["request_type"]
    sl = facts["service_level"]
    req_hits = [cue for cue in ALL_REQUEST if phrase_in(text, cue, True)]
    lvl_hits = [cue for cue in ALL_LEVEL if phrase_in(text, cue, True)]
    if not req_hits or any(cue not in REQUEST_CUES[rt] for cue in req_hits):
        return False
    if not lvl_hits or any(cue not in LEVEL_CUES[sl] for cue in lvl_hits):
        return False
    for key in ("customer_name", "effective_date", "tracking_number"):
        if not facts[key].strip() or not phrase_in(text, facts[key], False):
            return False
    return True


def build(seed, count):
    rng = Rng(str(seed))
    order = rng.shuffle(list(range(len(KINDS))))
    used = set()
    rows = []
    for i in range(count):
        kind = KINDS[order[i % len(KINDS)]]
        ex = extras(rng)
        name = pick_name(kind, ex, used)
        if kind["date"]:
            date = kind["date"]
        else:
            date = f"{ex['year']:04d}-{ex['month']:02d}-{ex['day']:02d}"
        tracking = tracking_for(kind, ex["digs"])
        text = TEMPLATES[kind["key"]].format(
            name=name,
            date=date,
            tracking=tracking,
            window=ex["window"],
            fee=ex["fee"],
            oz=ex["oz"],
            pieces=ex["pieces"],
            clerk=ex["clerk"],
            zip=ex["zip"],
            street_no=ex["street_no"],
            old_no=ex["old_no"],
            hour=ex["hour"],
            minute=ex["minute"],
            bin=ex["bin"],
        )
        facts = {
            "request_type": kind["request_type"],
            "customer_name": name,
            "effective_date": date,
            "service_level": kind["service_level"],
            "tracking_number": tracking,
        }
        if not check_row(text, facts):
            sys.stderr.write("row failed checks\n")
            sys.exit(1)
        rows.append({
            "id": f"v-1199-{i:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        json.dump(row, sys.stdout, ensure_ascii=True)
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
