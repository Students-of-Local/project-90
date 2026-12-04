import argparse
import hashlib
import json

SAMPLE_NO = 158

POLICIES = [
    "Northline File Retention Rule",
    "Cedar Dock Record Policy",
    "Bramble Yard Retention Order",
    "Keel Warehouse File Standard",
    "Sable Route Records Policy",
    "Ironwharf Retention Directive",
    "Lumen Freight File Policy",
    "Plover Gate Record Standard",
    "Hearth Lane Retention Policy",
    "Quarry Bend File Rule",
]

OFFICES = [
    "Oak Siding",
    "Milltown Spur",
    "Cedar Switch",
    "North Pier",
    "East Ramp",
    "West Yard",
    "South Gate",
    "River Dock",
    "Hill Cut",
    "Lantern Lot",
]

CLERKS = [
    "Ada Pell",
    "Noah Kim",
    "Ruth Hale",
    "Owen Pike",
    "Leah Voss",
    "Mark Dyer",
    "Ivy Chen",
    "Paul Soto",
    "Cora Lind",
    "Seth Ward",
]

LANES = [
    "ash",
    "birch",
    "dove",
    "elm",
    "fern",
    "gull",
    "hazel",
    "iris",
    "juniper",
    "kelp",
]

CARRIERS = [
    "Redpine Freight",
    "Mallow Cartage Co",
    "Brisk Owl Lines",
    "Tern Harbor Co",
    "Fallow Road Transport",
    "Nimble Peak Co",
    "Cinder Wharf Lines",
    "Yellow Lark Freight",
    "Ostler Gate Co",
    "Pebble Run Transport",
    "Kindling Street Lines",
    "Wren Field Co",
]

# status, cue, age mode, weight kind
SPECS = [
    {
        "retention": 365,
        "recs": [
            ("complete", "all fields", "zero", "int"),
        ],
    },
    {
        "retention": 730,
        "recs": [
            ("incomplete", "pending", "equal", "half"),
            ("complete", "complete", "under", "int"),
        ],
    },
    {
        "retention": 30,
        "recs": [
            ("missing_fields", "missing", "over", "int"),
            ("incomplete", "incomplete", "zero", "half"),
            ("complete", "all fields", "far", "large"),
        ],
    },
    {
        "retention": 1095,
        "recs": [
            ("missing_fields", "blank", "far", "large"),
            ("complete", "all fields", "equal", "half"),
            ("incomplete", "pending", "under", "int"),
            ("missing_fields", "missing", "neg", "zero"),
        ],
    },
    {
        "retention": 1,
        "recs": [
            ("complete", "complete", "equal", "smallhalf"),
            ("incomplete", "pending", "over", "int"),
        ],
    },
    {
        "retention": 180,
        "recs": [
            ("missing_fields", "blank", "under", "int"),
            ("complete", "complete", "hash", "large"),
            ("incomplete", "incomplete", "far", "half"),
        ],
    },
    {
        "retention": 0,
        "recs": [
            ("complete", "all fields", "zero", "int"),
            ("missing_fields", "missing", "over", "half"),
        ],
    },
    {
        "retention": 2555,
        "recs": [
            ("incomplete", "pending", "neg", "half"),
            ("complete", "complete", "under", "int"),
            ("missing_fields", "blank", "equal", "large"),
        ],
    },
    {
        "retention": 90,
        "recs": [
            ("complete", "all fields", "far", "large"),
            ("incomplete", "incomplete", "equal", "int"),
            ("missing_fields", "missing", "zero", "half"),
            ("complete", "complete", "under", "int"),
        ],
    },
    {
        "retention": 540,
        "recs": [
            ("missing_fields", "blank", "under", "large"),
            ("incomplete", "pending", "over", "large"),
            ("complete", "all fields", "zero", "half"),
        ],
    },
]


def block(*rows):
    return "\n".join(rows)


LAYOUTS = [
    (
        block(
            "MEMORANDUM",
            "Records desk, {office}",
            "From: {clerk}",
            "Yard lane {lane}",
            "Purpose: maintain the open logistics records in accordance with corporate policies.",
            "",
            "Excerpt copied from the corporate policy manual",
            "{policy}",
            "Retention stated in that policy: {retention} days.",
            "",
            "Register exported from the shipment log.",
        ),
        "Ref {id}. Ship date {date}. Carrier {carrier}. Scale {weight} kg. File mark {cue}. Age {age} days.",
        "End of memorandum. Return the register to the policy drawer.",
    ),
    (
        block(
            "NIGHT DESK NOTE",
            "From: {clerk}",
            "To: the logistics analyst on duty",
            "Site: {office}",
            "Yard lane {lane}",
            "Please maintain these logistics records in accordance with corporate policies before the morning handoff.",
            "",
            "Manual citation",
            "{policy}",
            "Hold each shipment file {retention} days, counting from the shipment date on the tender.",
            "",
            "Notes taken from the delivery stack",
        ),
        "{carrier} hauled {id} on {date}. Scale ticket {weight} kilograms. Days on the books: {age}. Notation on the jacket: {cue}.",
        "Leave the stack on the policy shelf when the pass is done.",
    ),
    (
        block(
            "DOCK PACKET",
            "Location {office}",
            "Prepared by {clerk}",
            "Yard lane {lane}",
            "This packet is the source for maintaining logistics records in accordance with corporate policies.",
            "",
            "Quoted policy title",
            "{policy}",
            "The retention line in the quote is {retention} days.",
            "",
            "Columns copied from the dock terminal, one shipment per line.",
            "Field order is shipment date, record, age, carrier, file mark, then kilograms.",
        ),
        "{date} / {id} / age {age} days / {carrier} / {cue} / {weight} kg",
        "Packet closed by the dock clerk. No other shipments are attached.",
    ),
    (
        block(
            "QUARTERLY BINDER SHEET",
            "Office {office}",
            "Analyst {clerk}",
            "Yard lane {lane}",
            "Maintain these logistics records in accordance with corporate policies. Jackets were pulled from the quarterly drawer. The governing policy is printed after the jackets.",
            "",
            "Jacket listing",
        ),
        "{id} left the dock with {carrier} on {date}, weighing {weight} kilograms, jacket note {cue}, and the counter shows {age} days.",
        block(
            "Governing corporate policy name",
            "{policy}",
            "Retention in that policy is {retention} days.",
        ),
    ),
    (
        block(
            "ARCHIVE WORKSHEET",
            "{office} file room",
            "Clerk {clerk}",
            "Yard lane {lane}",
            "The analyst maintains each logistics record below in accordance with corporate policies. Rows were typed from the archive cards. The policy citation sits at the foot of the sheet.",
            "",
            "Cards",
        ),
        "Age counter {age} days. Jacket mark {cue}. Scale {weight} kilograms. Hauled by {carrier}. Shipment date {date}. File {id}.",
        block(
            "Corporate policy name",
            "{policy}",
            "Files remain active {retention} days under that policy, then move to the review bin.",
        ),
    ),
    (
        block(
            "INBOUND CARRIER REGISTER",
            "Terminal {office}",
            "Keeper {clerk}",
            "Yard lane {lane}",
            "Maintain every logistics record on this register in accordance with corporate policies.",
            "",
            "{policy}",
            "Retention window {retention} days.",
            "",
            "Lines taken from the inbound tender pile",
        ),
        "On {date}, file {id} moved under {carrier}. The weighmaster recorded {weight} kilograms. Age on the pile: {age} days. The mark reads {cue}.",
        "Register returned to the policy cabinet.",
    ),
    (
        block(
            "STATION TICKLER",
            "{office}",
            "{clerk} keeps this card",
            "Yard lane {lane}",
            "Maintain the logistics records in accordance with corporate policies. Entries were copied from the station tickler.",
            "",
            "{policy}",
            "A file stays on the tickler {retention} days.",
        ),
        "{weight} kilograms, file {id}, carrier {carrier}, shipment date {date}, mark {cue}, age {age} days.",
        "Tickler closed for this shift.",
    ),
    (
        block(
            "AUDIT SAMPLE",
            "Pulled at {office} by {clerk}",
            "Yard lane {lane}",
            "The logistics analyst maintains the sampled records in accordance with corporate policies. Rows were lifted from the audit sample.",
            "",
            "Sampled logistics records",
        ),
        "Carrier {carrier}; shipment date {date}; age {age} days; record {id}; notation {cue}; weight {weight} kilograms.",
        block(
            "Corporate policy applied to the sample",
            "{policy}",
            "The policy sets retention at {retention} days, and the sample is maintained to that rule.",
        ),
    ),
    (
        block(
            "REVIEW QUEUE PRINTOUT",
            "Yard {office}",
            "Printed for {clerk}",
            "Yard lane {lane}",
            "These logistics records are maintained in accordance with corporate policies. Lines were printed from the review queue. The queue shows each jacket as it stands, and the retention figure is the one on the policy.",
            "",
            "Policy title",
            "{policy}",
            "Retention {retention} days.",
            "",
            "Queue",
        ),
        "- File {id} shipped {date} by {carrier}. Weight {weight} kilograms. File mark {cue}. Age {age} days.",
        "Nothing else is in the queue for this yard.",
    ),
    (
        block(
            "SHARED DRIVE INDEX",
            "Cabinet {office}",
            "Indexer {clerk}",
            "Yard lane {lane}",
            "Column guide: carrier, then shipment date, then record, then weight in kilograms, then file notation, then age in days. The logistics analyst maintains the index in accordance with corporate policies. Entries were read from the shared drive index.",
            "",
            "Header quote",
            "{policy}",
            "The quote sets a retention of {retention} days.",
            "",
            "Index lines",
        ),
        "[{carrier}] {date} :: {id} :: {weight} kg :: {cue} :: age {age}",
        "Index stored beside the policy quote.",
    ),
]


class ByteStream:
    def __init__(self, seed, n):
        self._buf = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self._pos = 0

    def next_byte(self):
        if self._pos >= len(self._buf):
            self._buf = hashlib.sha256(self._buf).digest()
            self._pos = 0
        byte = self._buf[self._pos]
        self._pos += 1
        return byte

    def rand(self, modulus):
        value = 0
        for _ in range(4):
            value = (value << 8) | self.next_byte()
        return value % modulus


def lane_name(index):
    primary = LANES[index % len(LANES)]
    if index < len(LANES):
        return primary
    extra = LANES[(index // len(LANES)) % len(LANES)]
    return primary + " " + extra


def pick_id(stream, used):
    base = 1000 + stream.rand(8000)
    for shift in range(1000):
        record_id = "LR-" + str(base + shift)
        if record_id not in used:
            used.add(record_id)
            return record_id
    raise ValueError("ids exhausted")


def pick_date(stream, used):
    year = 2017 + stream.rand(9)
    month = 1 + stream.rand(12)
    day = 1 + stream.rand(28)
    for shift in range(28):
        bumped = ((day - 1 + shift) % 28) + 1
        iso = f"{year:04d}-{month:02d}-{bumped:02d}"
        if iso not in used:
            used.add(iso)
            return iso
    month = month % 12 + 1
    iso = f"{year:04d}-{month:02d}-{day:02d}"
    used.add(iso)
    return iso


def pick_carrier(stream, used, prefer_co):
    pool = []
    for name in CARRIERS:
        if name in used:
            continue
        has_co = name.endswith(" Co")
        if prefer_co is True and not has_co:
            continue
        if prefer_co is False and has_co:
            continue
        pool.append(name)
    if not pool:
        pool = [name for name in CARRIERS if name not in used] or list(CARRIERS)
    choice = pool[stream.rand(len(pool))]
    used.add(choice)
    return choice


def pick_age(stream, mode, retention):
    if mode == "zero":
        return 0
    if mode == "neg":
        return -(1 + stream.rand(15))
    if mode == "equal":
        return int(retention)
    if mode == "under":
        if int(retention) <= 0:
            return 0
        return int(retention) - 1
    if mode == "over":
        return int(retention) + 1
    if mode == "far":
        return int(retention) + 200 + stream.rand(1500)
    if mode == "hash":
        return stream.rand(max(int(retention), 1) + 50)
    raise ValueError(mode)


def pick_weight(stream, kind):
    if kind == "zero":
        return 0
    if kind == "smallhalf":
        return 0.5
    if kind == "int":
        return 15 + stream.rand(900)
    if kind == "half":
        return 15 + stream.rand(900) + 0.5
    if kind == "large":
        return 1000 + stream.rand(9000)
    raise ValueError(kind)


def fmt_int(value):
    return str(int(value))


def fmt_weight(value):
    if isinstance(value, float):
        return f"{value:.1f}"
    return str(int(value))


def render(index, facts, cues, meta):
    head, record_tmpl, tail = LAYOUTS[index % len(LAYOUTS)]
    fields = {
        "office": meta["office"],
        "clerk": meta["clerk"],
        "lane": meta["lane"],
        "policy": facts["policy_name"],
        "retention": fmt_int(facts["retention_days"]),
    }
    chunks = []
    for rec, cue in zip(facts["records"], cues):
        chunks.append(
            record_tmpl.format(
                id=rec["record_id"],
                date=rec["shipment_date"],
                carrier=rec["carrier"],
                weight=fmt_weight(rec["weight_kg"]),
                cue=cue,
                age=fmt_int(rec["age_days"]),
            ).rstrip()
        )
    parts = [head.format(**fields).strip(), "\n\n".join(chunks)]
    if tail:
        parts.append(tail.format(**fields).strip())
    return "\n\n".join(parts) + "\n"


def build_row(seed, index):
    spec = SPECS[index % len(SPECS)]
    stream = ByteStream(seed, index)
    used_ids = set()
    used_carriers = set()
    used_dates = set()
    records = []
    cues = []
    for offset, item in enumerate(spec["recs"]):
        status, cue, age_mode, weight_kind = item
        if offset == 0:
            prefer_co = index % 2 == 0
        else:
            prefer_co = None
        records.append(
            {
                "record_id": pick_id(stream, used_ids),
                "shipment_date": pick_date(stream, used_dates),
                "carrier": pick_carrier(stream, used_carriers, prefer_co),
                "weight_kg": pick_weight(stream, weight_kind),
                "status": status,
                "age_days": pick_age(stream, age_mode, spec["retention"]),
            }
        )
        cues.append(cue)
    facts = {
        "policy_name": POLICIES[index % len(POLICIES)],
        "retention_days": spec["retention"],
        "records": records,
    }
    meta = {
        "office": OFFICES[index % len(OFFICES)],
        "clerk": CLERKS[index % len(CLERKS)],
        "lane": lane_name(index),
    }
    return {
        "id": f"v-t{SAMPLE_NO}-{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": render(index, facts, cues, meta),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        print(json.dumps(build_row(args.seed, index)))


if __name__ == "__main__":
    main()
