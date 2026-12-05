#!/usr/bin/env python3
"""Blind validation cases: equipment maintenance, repair, and required-update records."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1312

FOLIOS = [
    "heron",
    "maple",
    "cobalt",
    "linen",
    "pebble",
    "willow",
    "amber",
    "cedar",
    "flint",
    "yarrow",
    "thistle",
    "brook",
    "lantern",
    "meadow",
    "osprey",
    "quartz",
]

MODELS = [
    "Harbor",
    "Nimbus",
    "Keel",
    "Pylon",
    "Sable",
    "Quill",
    "Marlin",
    "Cinder",
    "Oakline",
    "Brisk",
    "Fathom",
    "Ledger",
    "Pinebar",
    "Lowan",
    "Kestrel",
    "Barrow",
    "Tinder",
    "Westford",
    "Copperline",
    "Drift",
]

PREFIXES = [
    "CE",
    "IMG",
    "BM",
    "AN",
    "RT",
    "OR",
    "LB",
    "SP",
    "IF",
    "ED",
    "XR",
    "VT",
    "PD",
    "NX",
    "QM",
]

DEPTS = [
    "Imaging Services",
    "Respiratory Care",
    "Surgical Services",
    "Infusion Clinic",
    "Central Supply",
    "Laboratory",
    "Sterile Processing",
    "Emergency Care",
]

PLACES = [
    "Room 118",
    "Room 214",
    "Room 305",
    "Bay 4",
    "Bay 6",
    "Block 2",
    "Ward C",
    "Suite 12",
    "Cage 3",
    "Hall East",
    "Bench 7",
    "Ward D",
]

TECHS = [
    "J. Hale",
    "R. Okonkwo",
    "M. Petrov",
    "S. Alvarez",
    "L. Nguyen",
    "P. Shah",
    "D. Brooks",
    "A. Cole",
    "K. Ibrahim",
    "T. Walsh",
]

VENDORS = [
    "Northline Service",
    "Fieldglass Biomed",
    "Harborlight Parts",
    "Kite Supply",
    "Lowell Bench Co",
    "Paperwharf Service",
]

MAINT_CUES = ["calibration", "PM", "preventive", "inspection"]
REPAIR_CUES = ["repair", "replaced", "fault", "corrective"]
UPDATE_EXTRAS = ["firmware", "software update", "patch"]


class Seq:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def take(self):
        raw = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return raw

    def randint(self, lo, hi):
        span = hi - lo + 1
        value = int.from_bytes(self.take()[:8], "big")
        return lo + (value % span)

    def pick(self, options):
        return options[self.randint(0, len(options) - 1)]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def from_quarters(q):
    whole, rem = divmod(int(q), 4)
    if rem == 0:
        return whole
    frac = {1: "25", 2: "5", 3: "75"}[rem]
    text = f"{whole}.{frac}" if whole else f"0.{frac}"
    return float(text)


def grouped(n):
    neg = n < 0
    mag = -n if neg else n
    if isinstance(mag, float):
        cents = int(round(mag * 100))
        whole, frac = divmod(cents, 100)
        if frac == 0:
            body = f"{whole:,}"
        elif frac % 10 == 0:
            body = f"{whole:,}.{frac // 10}"
        else:
            body = f"{whole:,}.{frac:02d}"
    else:
        body = f"{int(mag):,}"
    if neg:
        return "-" + body
    return body


def show_money(n, style):
    shown = grouped(n)
    if n < 0:
        if style == "usd":
            return "USD " + shown
        return shown
    if style == "dollar":
        return "$" + shown
    if style == "usd":
        return "USD " + shown
    return shown


def ints_in(text):
    found = []
    cur = ""
    for ch in text:
        if ch.isdigit():
            cur += ch
        elif cur:
            found.append(int(cur))
            cur = ""
    if cur:
        found.append(int(cur))
    return found


def build_desc(seq, cue):
    if cue == "calibration":
        return seq.pick([
            "quarterly calibration during maintenance of the output stage",
            "calibration during maintenance of the pressure channel",
            "calibration during maintenance after lamp warm-up",
        ])
    if cue == "PM":
        return seq.pick([
            "scheduled PM during maintenance of the power rail",
            "PM during maintenance of the cooling fans",
            "semiannual PM during maintenance of the locks",
        ])
    if cue == "preventive":
        return seq.pick([
            "preventive maintenance of the door seals",
            "preventive maintenance cleaning of the filters",
            "preventive maintenance torque check on the mounts",
        ])
    if cue == "inspection":
        return seq.pick([
            "visual inspection during maintenance of the alarm lamps",
            "inspection during maintenance of the casters and brakes",
            "inspection during maintenance of the line cord",
        ])
    if cue == "repair":
        return seq.pick([
            "repair of the pump head",
            "repair of the cracked bezel",
            "repair of the latch assembly",
        ])
    if cue == "replaced":
        return seq.pick([
            "replaced the seal kit during repair",
            "replaced the battery pack during repair",
            "replaced the fuse block during repair",
        ])
    if cue == "fault":
        return seq.pick([
            "fault traced to the heater during repair",
            "fault found in the keypad during repair",
            "fault isolated to the valve during repair",
        ])
    if cue == "corrective":
        return seq.pick([
            "corrective adjustment of the flow sensor during repair",
            "corrective wiring of the ground lead during repair",
            "corrective seating of the connector during repair",
        ])
    if cue == "required update":
        notice = seq.randint(10, 99)
        return seq.pick([
            f"required update per notice {notice}",
            f"required update posted under notice {notice}",
            f"required update logged for notice {notice}",
        ])
    if cue == "firmware":
        major = seq.randint(1, 9)
        minor = seq.randint(0, 9)
        level = seq.randint(0, 15)
        return seq.pick([
            f"firmware {major}.{minor}.{level} load for the required update",
            f"firmware {major}.{minor}.{level} install for the required update",
            f"firmware {major}.{minor}.{level} applied for the required update",
        ])
    if cue == "software update":
        build = seq.randint(2, 40)
        return seq.pick([
            f"software update to build {build} for the required update",
            f"software update build {build} for the required update",
            f"software update package {build} for the required update",
        ])
    if cue == "patch":
        return seq.pick([
            "patch applied to the alarm module for the required update",
            "patch applied to the display board for the required update",
            "patch applied to the network stack for the required update",
        ])
    raise RuntimeError("unknown cue")


def desc_for(seq, cue, used):
    for _ in range(15):
        text = build_desc(seq, cue)
        if text not in used:
            used.add(text)
            return text
    for _ in range(10):
        text = build_desc(seq, cue) + f" ref {seq.randint(100, 999)}"
        if text not in used:
            used.add(text)
            return text
    text = build_desc(seq, cue) + f" ref {seq.randint(1000, 9999)} extra"
    used.add(text)
    return text


def make_date(seq, used):
    for _ in range(60):
        year = seq.randint(2023, 2026)
        month = seq.randint(1, 12)
        day = seq.randint(1, 28)
        text = f"{year:04d}-{month:02d}-{day:02d}"
        if text not in used:
            used.add(text)
            return text
    raise RuntimeError("no open date")


def raw_cost(seq, mode):
    if mode == "zero":
        return 0
    if mode == "negative":
        quarters = seq.randint(20, 480)
        if quarters % 4 == 0:
            quarters += 1
        return -from_quarters(quarters)
    if mode == "fraction":
        quarters = seq.randint(1, 600)
        if quarters % 4 == 0:
            quarters += 1
        return from_quarters(quarters)
    if mode == "big":
        return seq.randint(2400, 16840)
    if seq.randint(0, 1) == 0:
        quarters = seq.randint(1, 360)
        if quarters % 4 == 0:
            quarters += 1
        return from_quarters(quarters)
    return seq.randint(18, 740)


def choose_cost(seq, mode, banned, used):
    if mode == "zero":
        return 0
    last = 0
    for _ in range(40):
        last = raw_cost(seq, mode)
        if last in used or last in banned or -last in used:
            continue
        used.add(last)
        return last
    used.add(last)
    return last


def mode_for(role, i, dec_slot, neg_slot, big_slot):
    if role == "base_maint":
        if i == dec_slot:
            return "fraction"
        if i % 2 == 0:
            return "small"
        return "zero"
    if role == "base_repair":
        if i == neg_slot:
            return "negative"
        if i == big_slot:
            return "big"
        return "small"
    if role == "base_update":
        if i % 2 == 0:
            return "zero"
        return "small"
    if role == "extra_update":
        if i % 2 == 0:
            return "small"
        return "zero"
    if role == "extra_maint":
        return "zero"
    return "small"


def make_id(i):
    if i < 100:
        body = f"t1312-{i:02d}"
    else:
        body = f"t1312-{i}"
    return "v-" + body


def render_work_order(ctx, equip, events):
    lines = [
        "CLINICAL ENGINEERING WORK ORDER",
        f"Order {ctx['wo']}",
        f"Shop {ctx['dept']}",
        f"Place {ctx['place']}",
        f"Clerk {ctx['tech']}",
        f"Folio {ctx['folio']}",
        "Filed after the day shift.",
        f"Asset {equip['asset_tag']}",
        f"Plate {equip['model']}",
        "Day | Work | Amount",
    ]
    for ev in events:
        amt = show_money(ev["cost_usd"], "dollar")
        lines.append(f"{ev['date']} | {ev['description']} | {amt}")
    lines.append("History copy for the device jacket.")
    return "\n".join(lines)


def render_invoice(ctx, equip, events):
    lines = [
        "VENDOR INVOICE",
        f"Seller {ctx['vendor']}",
        f"Invoice {ctx['inv']}",
        f"Bill to {ctx['dept']}, {ctx['place']}",
        f"Buyer mark {ctx['folio']}",
        f"Reference {ctx['wo']}",
        f"Equipment tag {equip['asset_tag']}",
        f"Equipment model {equip['model']}",
        "Service day | Line detail | Extended",
    ]
    for ev in events:
        amt = show_money(ev["cost_usd"], "usd")
        lines.append(f"{ev['date']} | {ev['description']} | {amt}")
    lines.append(f"Prepared by {ctx['tech']}. Pay the extended column only.")
    return "\n".join(lines)


def render_history_card(ctx, equip, events):
    lines = [
        "EQUIPMENT HISTORY CARD",
        f"Card {ctx['wo']}",
        f"Dept {ctx['dept']}",
        f"Binder slot west, {ctx['place']}",
        f"Clerk {ctx['tech']}",
        f"Folio {ctx['folio']}",
        f"MODEL {equip['model']}",
        f"TAG {equip['asset_tag']}",
        "DATE | ENTRY | AMOUNT",
    ]
    for ev in events:
        amt = show_money(ev["cost_usd"], "plain")
        lines.append(f"{ev['date']} | {ev['description']} | {amt}")
    lines.append("Card stays in the device file.")
    return "\n".join(lines)


def render_logbook(ctx, equip, events):
    lines = [
        "SHOP LOGBOOK PAGE",
        f"Page {ctx['wo']}",
        f"Area {ctx['place']}",
        f"Department {ctx['dept']}",
        f"Keeper {ctx['tech']}",
        f"Folio {ctx['folio']}",
        f"Device {equip['model']}",
        f"Tag {equip['asset_tag']}",
        "When | What happened | Charge",
    ]
    for ev in events:
        amt = show_money(ev["cost_usd"], "dollar")
        lines.append(f"{ev['date']} | {ev['description']} | {amt}")
    lines.append("Logbook page stays on the bench.")
    return "\n".join(lines)


def render_packet(ctx, equip, events):
    lines = [
        "STAPLED PACKET",
        f"Packet {ctx['wo']}",
        f"Cover clerk {ctx['tech']}",
        f"Location {ctx['place']}",
        f"Department {ctx['dept']}",
        f"Folio {ctx['folio']}",
        "---- device plate ----",
        f"Model {equip['model']}",
        f"---- parts slip {ctx['vendor']} ----",
        f"Customer tag {equip['asset_tag']}",
        "Slip day | Slip text | Slip charge",
    ]
    for ev in events:
        amt = show_money(ev["cost_usd"], "plain")
        lines.append(f"{ev['date']} | {ev['description']} | {amt}")
    lines.append("End of stapled packet.")
    return "\n".join(lines)


def render_register(ctx, equip, events):
    lines = [
        "DEPT SERVICE REGISTER",
        f"Register {ctx['wo']}",
        f"{ctx['dept']} / {ctx['place']}",
        f"Entered by {ctx['tech']}",
        f"Folio {ctx['folio']}",
        f"Seller on file {ctx['vendor']}",
        f"Model name {equip['model']}",
        f"Tag number {equip['asset_tag']}",
        "Charge | Note | Day",
    ]
    for ev in events:
        amt = show_money(ev["cost_usd"], "usd")
        lines.append(f"{amt} | {ev['description']} | {ev['date']}")
    lines.append("Register stays with the clerk.")
    return "\n".join(lines)


def render_ticket(ctx, equip, events):
    lines = [
        "LABOR TICKET",
        f"Ticket {ctx['wo']}",
        f"Opened for {ctx['dept']}",
        f"Tech {ctx['tech']}",
        f"Place {ctx['place']}",
        f"Folio {ctx['folio']}",
        f"Called {ctx['vendor']}",
    ]
    for ev in events:
        amt = show_money(ev["cost_usd"], "dollar")
        lines.append(ev["date"])
        lines.append(ev["description"])
        lines.append(f"Charge {amt}")
        lines.append("----")
    lines.append(f"Nameplate {equip['model']}")
    lines.append(f"Control number {equip['asset_tag']}")
    lines.append("Closed ticket stays in the device file.")
    return "\n".join(lines)


def render_jacket(ctx, equip, events):
    cut = (len(events) + 1) // 2
    first = events[:cut]
    second = events[cut:]
    lines = [
        "JACKET WITH TWO SLIPS",
        f"Jacket {ctx['wo']}",
        f"{ctx['dept']} holds this jacket at {ctx['place']}.",
        f"Clerk {ctx['tech']}",
        f"Folio {ctx['folio']}",
        f"Nameplate {equip['model']}",
        f"Tag {equip['asset_tag']}",
        f"SLIP ONE {ctx['vendor']}",
        "Day | Detail | Charge",
    ]
    for ev in first:
        amt = show_money(ev["cost_usd"], "plain")
        lines.append(f"{ev['date']} | {ev['description']} | {amt}")
    lines.append(f"SLIP TWO {ctx['vendor2']}")
    lines.append("Day | Detail | Charge")
    for ev in second:
        amt = show_money(ev["cost_usd"], "plain")
        lines.append(f"{ev['date']} | {ev['description']} | {amt}")
    lines.append("Second slip ends.")
    return "\n".join(lines)


def render_route(ctx, equip, events):
    lines = [
        "ROUTE SHEET AND CALL SLIPS",
        f"Sheet {ctx['wo']}",
        f"Walker {ctx['tech']}",
        f"Area {ctx['place']}",
        f"Department {ctx['dept']}",
        f"Folio {ctx['folio']}",
        f"Equipment model {equip['model']}",
        f"Equipment tag {equip['asset_tag']}",
        "Stop day | Note | Amount",
    ]
    for ev in events:
        amt = show_money(ev["cost_usd"], "usd")
        lines.append(f"{ev['date']} | {ev['description']} | {amt}")
    lines.append("Sheet stays at the desk.")
    return "\n".join(lines)


def render_binder(ctx, equip, events):
    lines = [
        "BINDER LEAF",
        f"Leaf {ctx['wo']}",
        f"{ctx['vendor']} dropped this leaf at {ctx['place']}.",
        f"{ctx['dept']} clerk {ctx['tech']} stamped folio {ctx['folio']}.",
        "Day | Amount | Note",
    ]
    for ev in events:
        amt = show_money(ev["cost_usd"], "dollar")
        lines.append(f"{ev['date']} | {amt} | {ev['description']}")
    lines.append(f"Nameplate model {equip['model']}")
    lines.append(f"Asset tag {equip['asset_tag']}")
    lines.append("Leaf stays in the binder.")
    return "\n".join(lines)


RENDERERS = [
    render_work_order,
    render_invoice,
    render_history_card,
    render_logbook,
    render_packet,
    render_register,
    render_ticket,
    render_jacket,
    render_route,
    render_binder,
]


def build_row(seed, i, n_rows, neg_slot, big_slot, dec_slot):
    seq = Seq(seed, 5000 + i * 5000)
    asset = f"{seq.pick(PREFIXES)}-{seq.randint(1000, 9999)}"
    model = f"{seq.pick(MODELS)} {seq.randint(20, 980)}"
    vendor = seq.pick(VENDORS)
    offset = 1 + seq.randint(0, len(VENDORS) - 2)
    vendor2 = VENDORS[(VENDORS.index(vendor) + offset) % len(VENDORS)]
    folio = FOLIOS[i % len(FOLIOS)]
    if n_rows > len(FOLIOS):
        folio = folio + " " + FOLIOS[(i // len(FOLIOS)) % len(FOLIOS)]
    ctx = {
        "dept": seq.pick(DEPTS),
        "place": seq.pick(PLACES),
        "tech": seq.pick(TECHS),
        "vendor": vendor,
        "vendor2": vendor2,
        "folio": folio,
        "wo": f"WO-{seq.randint(1000, 9999)}",
        "inv": f"INV-{seq.randint(10000, 99999)}",
    }
    specs = [
        ("maintenance", MAINT_CUES[i % len(MAINT_CUES)], "base_maint"),
        ("repair", REPAIR_CUES[i % len(REPAIR_CUES)], "base_repair"),
        ("update", "required update", "base_update"),
        ("update", UPDATE_EXTRAS[i % len(UPDATE_EXTRAS)], "extra_update"),
    ]
    if i % 2 == 0:
        specs.append(("maintenance", MAINT_CUES[(i + 1) % len(MAINT_CUES)], "extra_maint"))
    else:
        specs.append(("repair", REPAIR_CUES[(i + 1) % len(REPAIR_CUES)], "extra_repair"))

    used_desc = set()
    used_dates = set()
    drafted = []
    for kind, cue, role in specs:
        drafted.append({
            "date": make_date(seq, used_dates),
            "kind": kind,
            "description": desc_for(seq, cue, used_desc),
            "role": role,
        })

    banned = set()
    for piece in (
        asset,
        model,
        ctx["dept"],
        ctx["place"],
        ctx["tech"],
        ctx["vendor"],
        ctx["vendor2"],
        ctx["folio"],
        ctx["wo"],
        ctx["inv"],
    ):
        banned.update(ints_in(piece))
    for ev in drafted:
        banned.update(ints_in(ev["date"]))
        banned.update(ints_in(ev["description"]))

    used_costs = set()
    events = []
    for ev in drafted:
        cost = choose_cost(
            seq,
            mode_for(ev["role"], i, dec_slot, neg_slot, big_slot),
            banned,
            used_costs,
        )
        events.append({
            "date": ev["date"],
            "kind": ev["kind"],
            "description": ev["description"],
            "cost_usd": cost,
        })
    events.sort(key=lambda ev: ev["date"])

    equip = {"asset_tag": asset, "model": model}
    text = RENDERERS[i % len(RENDERERS)](ctx, equip, events)
    facts = {
        "equipment": {"asset_tag": asset, "model": model},
        "events": events,
    }
    return {
        "id": make_id(i),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def generate(seed, per_task):
    n_rows = per_task
    neg_slot = int.from_bytes(digest(seed, 0)[:4], "big") % n_rows
    big_slot = int.from_bytes(digest(seed, 1)[:4], "big") % n_rows
    if big_slot == neg_slot:
        big_slot = (big_slot + 1) % n_rows
    dec_slot = int.from_bytes(digest(seed, 2)[:4], "big") % n_rows
    return [
        build_row(seed, i, n_rows, neg_slot, big_slot, dec_slot)
        for i in range(n_rows)
    ]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args(argv)
    if args.per_task < 1:
        sys.exit(2)
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    main()
