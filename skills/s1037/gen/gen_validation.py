import argparse
import hashlib
import json


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def below(seed, n, span):
    return int.from_bytes(digest(seed, n)[:4], "big") % span


def shuffled(seed, tag, items):
    items = list(items)
    for j in range(len(items) - 1, 0, -1):
        k = below(seed, f"{tag}-{j}", j + 1)
        items[j], items[k] = items[k], items[j]
    return items


GROUPS = [
    "Billing",
    "Payroll",
    "Purchasing",
    "Shipping",
    "Archives",
    "Facilities",
    "Reception",
    "Contracts",
]

ODD_NAMES = [
    "acme Binder Co",
    "alder Wick Forms",
    "birch Carbon Co",
    "beacon Sheet Feed",
    "aspen Note Co",
]

LATE_NAMES = [
    "Copper Kettle Print",
    "Fairview Seals",
    "Goldfinch Lettershop",
    "Halcyon Stamp Co",
    "Ironwood Perforators",
    "Kindling Storage Co",
    "Lowell Carton Co",
    "Marigold Duplicating",
    "Northwind Paper Co",
    "Oakline Cartage",
    "Quillmark Ledgers",
    "Red Lantern Forms",
    "Riverbend Tickets",
    "Silver Quill Press",
    "Summit Ribbon Co",
    "Thornfield Supplies",
    "Waverly Carbon Co",
    "Yellow Dock Supply",
]

POOL = [
    "Elm Street Bindery",
    "Lantern Hill Copies",
    "Mossbank Envelopes",
    "Meadowlark Forms",
    "Stonebridge Filing",
    "Ivy Court Services",
    "Tinderbox Carbons",
    "Sparrow Wick Forms",
    "Cinder Path Labels",
    "Ash Grove Binders",
    "Bluebird Filing Co",
    "Dryden Forms Co",
    "Farrow Envelope Co",
    "Gable Stamp Works",
    "Harrow Ledger Co",
    "Jasper Carbon Co",
    "Keel Ribbon Co",
    "Linden Carton Co",
    "Millrace Duplicating",
    "Pelham Supplies",
    "Ramsey Filing Co",
    "Umber Perforators",
    "Vesper Labels Co",
    "Yarrow Dock Supply",
]

OFFICES = [
    "Cedar Annex Clerical",
    "Westbridge Document Unit",
    "Fieldstone Typing Pool",
    "Pinecrest Records Room",
    "Larkspur Word Processing",
    "Brookside File Room",
    "Hearthside Administrative Desk",
    "Orchard Gate Correspondence",
    "Sable Point Documents",
    "Clearwater Clerical Pool",
]

PACKETS = [
    "Willow",
    "Hemlock",
    "Spruce",
    "Alder",
    "Rowan",
    "Hazel",
    "Aspen",
    "Poplar",
    "Cypress",
    "Juniper",
]

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]

PREFIXES = list("KRMQTWBFHLNSVCG")

PHRASES = {
    "name": ["alphabetical by name", "sort by name A to Z"],
    "amount_high_to_low": [
        "largest amount first",
        "sort by amount, highest first",
    ],
}

BODIES = [
    "Electronically retrieve the stored documents, update the documents the batch replaces, and merge the documents. Compile the text and the numerical data for the {group} group only.",
    "Retrieve the register documents, update those documents when the batch lists the same account, and merge the documents. Compile text and numerical data, keeping the {group} group only.",
    "Please retrieve both documents, update the replaced documents, and merge the documents into one list. Compile the text and the numerical data. Limit that list to the {group} group.",
    "Retrieve the card documents and update the documents where the batch names the same account, then merge the documents. Compile the text and numerical data that belong to the {group} group.",
    "Retrieve the register documents, update the documents the batch replaces, and merge the documents. Compile the text and numerical data for the {group} group.",
    "Retrieve the worksheet documents, update the documents the batch replaces, and merge the documents. Compile text together with numerical data for the {group} group.",
    "Retrieve the two documents, update the documents from the batch, and merge the documents. Compile the text and the numerical data for the {group} group.",
    "Retrieve the logged documents, update any documents the batch replaces, and merge the documents. Compile text and numerical data restricted to the {group} group.",
    "Retrieve the account documents, update the documents the batch replaces, and merge the documents. Compile the text and numerical data for the {group} group.",
    "Retrieve the queued documents, update the documents the batch replaces, and merge the documents. Compile the text and numerical data for the {group} group.",
]

LEADS = [
    "Electronically sort the compiled list under this rule: {cue}.",
    "Electronically sort that compiled list by this rule: {cue}.",
    "Electronically sort the finished list under this rule: {cue}.",
    "Electronically sort the merged list under this rule: {cue}.",
    "Electronically sort the {group} list under this rule: {cue}.",
    "Electronically sort only that compiled list under this rule: {cue}.",
    "Electronically sort the compiled text and numbers under this rule: {cue}.",
    "Electronically sort the final compiled list under this rule: {cue}.",
    "Electronically sort the compiled register under this rule: {cue}.",
    "Electronically sort the compiled documents under this rule: {cue}.",
]

FOOTERS = [
    "End of memorandum.",
    "End of docket.",
    "End of extract.",
    "End of transcription.",
    "End of message.",
    "End of worksheet.",
    "End of packet.",
    "End of log.",
    "End of schedule.",
    "End of filing docket.",
]

PLACES = [
    "top",
    "top",
    "top",
    "mid",
    "bottom",
    "mid",
    "bottom",
    "top",
    "mid",
    "bottom",
]


def amount_fact(cents):
    whole, frac = divmod(cents, 100)
    if frac == 0:
        return whole
    if frac % 10 == 0:
        return json.loads(f"{whole}.{frac // 10}")
    return json.loads(f"{whole}.{frac:02d}")


def format_amount(cents, style):
    whole, frac = divmod(cents, 100)
    if style == 0:
        return f"${whole:,}.{frac:02d}"
    if style == 1:
        return f"{whole:,}.{frac:02d}"
    if style == 2:
        return f"${whole}.{frac:02d}"
    return f"{whole}.{frac:02d}"


def take_cents(seed, i, tag, used, kind):
    if kind == "zero":
        used.add(0)
        return 0
    if kind == "penny":
        used.add(1)
        return 1
    attempt = 0
    while attempt < 1000:
        n = f"{i}-{tag}-{attempt}"
        attempt += 1
        if kind == "large":
            c = 100000 + below(seed, n, 30000000)
        elif kind == "small":
            c = 1 + below(seed, n, 2499)
        elif kind == "whole":
            c = (30 + below(seed, n, 8000)) * 100
        else:
            c = 2500 + below(seed, n, 200000)
        if c not in used:
            used.add(c)
            return c
    c = 2
    while c in used:
        c += 1
    used.add(c)
    return c


def sort_mode(seed, i, per_task):
    shift = digest(seed, "sort")[0] & 1
    half = (per_task + 1) // 2
    if shift:
        first, second = "amount_high_to_low", "name"
    else:
        first, second = "name", "amount_high_to_low"
    if i < half:
        return first
    return second


def make_ids(seed, i, prefix):
    found = []
    seen = set()
    k = 0
    while len(found) < 7:
        num = 100 + below(seed, f"{i}-rid-{k}", 900)
        k += 1
        if num not in seen:
            seen.add(num)
            found.append(f"{prefix}-{num}")
    return found


def rec(rid, name, group, cents):
    return {
        "record_id": rid,
        "name": name,
        "group": group,
        "cents": cents,
    }


def merged_targets(master, updates, target):
    latest = {}
    seq = []
    for item in master + updates:
        rid = item["record_id"]
        if rid not in latest:
            seq.append(rid)
        latest[rid] = item
    return [latest[rid] for rid in seq if latest[rid]["group"] == target]


def disrupt(master, updates, target, mode):
    rows = merged_targets(master, updates, target)
    if len(rows) < 2:
        return
    if mode == "name":
        keys = [item["name"].casefold() for item in rows]
        if keys == sorted(keys):
            rows[0]["name"], rows[1]["name"] = rows[1]["name"], rows[0]["name"]
    else:
        keys = [item["cents"] for item in rows]
        if keys == sorted(keys, reverse=True):
            rows[0]["cents"], rows[1]["cents"] = rows[1]["cents"], rows[0]["cents"]


def build_lists(seed, i):
    gshift = digest(seed, "group")[0]
    gindex = (i + gshift) % len(GROUPS)
    target = GROUPS[gindex]
    side = GROUPS[(gindex + 1) % len(GROUPS)]
    other = GROUPS[(gindex + 2) % len(GROUPS)]
    prefix = PREFIXES[below(seed, f"{i}-prefix", len(PREFIXES))]
    ids = make_ids(seed, i, prefix)
    names = shuffled(seed, f"{i}-names", POOL)
    odd = ODD_NAMES[i % len(ODD_NAMES)]
    late = LATE_NAMES[i % len(LATE_NAMES)]
    edge = i % 5
    used = set()
    if edge == 4:
        c_m5 = take_cents(seed, i, "m5", used, "penny")
    else:
        c_m5 = None
    if edge == 3:
        c_m2 = take_cents(seed, i, "m2", used, "zero")
    else:
        c_m2 = take_cents(seed, i, "m2", used, "small")
    if c_m5 is None:
        c_m5 = take_cents(seed, i, "m5", used, "mid")
    c_m1 = take_cents(seed, i, "m1", used, "large")
    c_u1 = take_cents(seed, i, "u1", used, "mid")
    c_u2 = take_cents(seed, i, "u2", used, "large")
    c_m3 = take_cents(seed, i, "m3", used, "whole")
    c_m4 = take_cents(seed, i, "m4", used, "mid")
    c_u3 = take_cents(seed, i, "u3", used, "small")
    c_move = take_cents(seed, i, "mv", used, "whole")
    m1 = rec(ids[0], names[0], target, c_m1)
    m2 = rec(ids[1], odd, target, c_m2)
    m3 = rec(ids[2], names[2], side, c_m3)
    m5 = rec(ids[3], names[3], target, c_m5)
    master = [m1, m2, m3, m5]
    if i % 2 == 1:
        master.append(rec(ids[4], names[4], other, c_m4))
    if edge == 0:
        u1 = rec(ids[0], names[1], target, c_u1)
    elif edge == 1:
        u1 = rec(ids[0], names[0], side, c_u1)
    else:
        u1 = rec(ids[0], names[0], target, c_u1)
    updates = [u1, rec(ids[5], late, target, c_u2)]
    if i % 3 == 0:
        updates.append(rec(ids[6], names[5], other, c_u3))
    if edge == 2:
        updates.append(rec(ids[2], names[2], target, c_move))
    master = shuffled(seed, f"{i}-mo", master)
    updates = shuffled(seed, f"{i}-uo", updates)
    return master, updates, target


def fact_record(source, item):
    return {
        "source": source,
        "record_id": item["record_id"],
        "name": item["name"],
        "group": item["group"],
        "amount": amount_fact(item["cents"]),
    }


def intro_for(layout, office, packet, date_line):
    packet_line = f"Packet {packet}"
    if layout == 0:
        lines = [office, "Interoffice memorandum", packet_line, date_line]
    elif layout == 1:
        lines = ["JOB DOCKET", f"Typing unit: {office}", packet_line, f"Prepared {date_line}"]
    elif layout == 2:
        lines = ["ELECTRONIC LEDGER EXTRACT", f"Office: {office}", packet_line, f"Run date {date_line}"]
    elif layout == 3:
        lines = ["CARD FILE TRANSCRIPTION", f"Desk: {office}", packet_line, f"Copied {date_line}"]
    elif layout == 4:
        lines = [
            f"From: {office}",
            "To: Word processing",
            packet_line,
            f"Sent {date_line}",
            "Subject: Compile a group list",
        ]
    elif layout == 5:
        lines = ["WORKSHEET", f"Section: {office}", packet_line, f"Opened {date_line}"]
    elif layout == 6:
        lines = [
            "DOCUMENT PACKET",
            f"Holder: {office}",
            packet_line,
            f"Cover date {date_line}",
            "Two documents are clipped together. The first document is the stored register. The second document is the batch of replacements.",
        ]
    elif layout == 7:
        lines = ["CLERK LOG", f"Station: {office}", packet_line, f"Logged {date_line}"]
    elif layout == 8:
        lines = ["SCHEDULE SHEET", f"Room: {office}", packet_line, f"Printed {date_line}"]
    else:
        lines = ["FILING DOCKET", f"Pool: {office}", packet_line, f"Docket date {date_line}"]
    return "\n".join(lines)


def line_for(layout, item, amt, number):
    name = item["name"]
    group = item["group"]
    rid = item["record_id"]
    if layout == 0:
        return f"{name} | {group} | {amt} | {rid}"
    if layout == 1:
        return f"Vendor {name} -- account {rid} -- unit {group} -- posted {amt}"
    if layout == 2:
        return f"{amt} ; {group} ; {rid} ; {name}"
    if layout == 3:
        return f"Account {rid}\nVendor {name}\nUnit {group}\nPosted {amt}"
    if layout == 4:
        return f"{group} :: {name} :: {amt} :: {rid}"
    if layout == 5:
        return f"{number}) unit {group}; posted {amt}; vendor {name}; account {rid}"
    if layout == 6:
        return f"{name} / {rid} / {amt} / {group}"
    if layout == 7:
        return f"Vendor {name} | account {rid} | unit {group} | balance {amt}"
    if layout == 8:
        return f"Account {rid}\nBalance {amt}\nVendor {name}\nUnit {group}"
    return f"BAL {amt} ~ UNIT {group} ~ VENDOR {name} ~ ACCT {rid}"


def section_block(layout, heading, items, style):
    header = {
        0: "Vendor | Unit | Amount | Account",
        2: "Amount ; Unit ; Account ; Vendor",
        4: "Unit :: Vendor :: Amount :: Account",
        6: "Vendor / Account / Amount / Unit",
    }.get(layout)
    rendered = []
    for number, item in enumerate(items, start=1):
        amt = format_amount(item["cents"], style)
        rendered.append(line_for(layout, item, amt, number))
    if layout in (3, 8):
        body = "\n\n".join(rendered)
    else:
        body = "\n".join(rendered)
    if header:
        return heading + "\n" + header + "\n" + body
    return heading + "\n" + body


def render(seed, i, master, updates, target, cue):
    layout = i % 10
    office = OFFICES[below(seed, f"{i}-office", len(OFFICES))]
    month = MONTHS[below(seed, f"{i}-month", 12)]
    day = 1 + below(seed, f"{i}-day", 28)
    year = 2024 + below(seed, f"{i}-year", 4)
    date_line = f"{day} {month} {year}"
    packet = PACKETS[i % len(PACKETS)]
    intro = intro_for(layout, office, packet, date_line)
    instruction = BODIES[layout].format(group=target) + " " + LEADS[layout].format(
        cue=cue, group=target
    )
    if layout % 2 == 0:
        master_heading = "MASTER LIST"
        update_heading = "UPDATE BATCH"
    else:
        master_heading = "on file"
        update_heading = "incoming change"
    style = i % 4
    master_block = section_block(layout, master_heading, master, style)
    update_block = section_block(layout, update_heading, updates, style)
    place = PLACES[layout]
    parts = {
        "top": [intro, instruction, master_block, update_block],
        "mid": [intro, master_block, instruction, update_block],
        "bottom": [intro, master_block, update_block, instruction],
    }[place]
    parts.append(FOOTERS[layout])
    return "\n\n".join(parts) + "\n"


def build_row(seed, i, per_task):
    mode = sort_mode(seed, i, per_task)
    cue = PHRASES[mode][i % 2]
    master, updates, target = build_lists(seed, i)
    disrupt(master, updates, target, mode)
    text = render(seed, i, master, updates, target, cue)
    records = [fact_record("master", item) for item in master]
    records.extend(fact_record("update", item) for item in updates)
    return {
        "id": f"v-t1037-{i:02d}",
        "sample_no": 1037,
        "input": text,
        "facts": {
            "target_group": target,
            "sort_by": mode,
            "records": records,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build_row(args.seed, i, args.per_task), ensure_ascii=True))


if __name__ == "__main__":
    main()
