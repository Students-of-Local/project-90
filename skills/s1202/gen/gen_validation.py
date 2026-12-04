#!/usr/bin/env python3
"""Blind validation cases for s1202 shipping, receiving, and production files."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1202

SITES = [
    "Cedar Bend Metals Co",
    "North Pier Warehousing Co",
    "Red Oak Mill Co",
    "Lakeward Freight Yard Co",
    "Plainfield Castings Co",
    "Westline Finishing Plant Co",
    "Iron Gate Logistics Co",
    "Summit Coil Works Co",
    "Drydock Materials Co",
    "Harrow Lane Depot Co",
]

CARRIERS = [
    "Holm Freight",
    "Bram Line",
    "Kestrel Cartage",
    "Pell Hauling",
    "Voss Transit",
    "Orchid Drayage",
    "Nimbus Trucking",
    "Quarry Cartage",
    "Lark Express",
    "Fenn Logistics",
]

CLERKS = [
    "A. Bram",
    "C. Holt",
    "L. Voss",
    "P. Kem",
    "S. Dall",
    "M. Quinn",
    "J. Sable",
    "T. Wren",
    "H. Moss",
    "E. Lang",
]

CONSIGNEES = [
    "Fenn Assembly",
    "Lark Stores",
    "Moss Fabrication",
    "Holt Panels",
    "Wren Fixtures",
    "Dall Cabinets",
    "Quinn Machinery",
    "Lang Containers",
    "Bram Goods",
    "Voss Kitchens",
]

SHIFTS = ["Day", "Swing", "Night"]
MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

QUALITY_VALUES = ["grade_a", "grade_b", "reject"]
MATERIAL_VALUES = ["steel", "copper", "polymer"]
TEST_VALUES = ["pass", "fail", "pending"]

QUALITY_CUES = {
    "grade_a": ["grade A", "Grade A", "A-grade"],
    "grade_b": ["grade B", "Grade B", "B-grade"],
    "reject": ["reject", "Reject", "rejected"],
}
MATERIAL_CUES = {
    "steel": ["steel", "Steel"],
    "copper": ["copper", "Copper"],
    "polymer": ["polymer", "Polymer"],
}
TEST_CUES = {
    "pass": ["test: pass", "PASS", "passed"],
    "fail": ["test: fail", "FAIL", "failed"],
    "pending": ["test: pending", "PENDING", "awaiting"],
}

LOT_COUNTS = [2, 3, 1, 4, 2, 5, 1, 3, 4, 2]
DOC_PREFIX = ["RCV", "SHP", "PRD", "SCL", "BAY", "SFT", "HLD", "PKG", "TRV", "NTL"]
DELIMS = [" | ", " / ", " * ", " // ", " ; ", " ++ ", " ~ ", " :: ", " -- ", " <> "]

LOT_NOTES = [
    "Banding was intact and the tag was readable.",
    "The skid sat on the painted square.",
    "A second count matched the first count.",
    "The crate stencil was legible.",
    "No torn wrap was seen on the load.",
    "The forklift set the load down once.",
    "The office copy was initialed at the desk.",
    "The specimen jar went to the lab drawer.",
]

COLUMNS = [
    ["material", "lot_id", "weight", "quality", "test", "qty", "value"],
    ["value", "test", "quality", "qty", "material", "weight", "lot_id"],
    None,
    ["material", "quality", "test", "qty", "value"],
    ["lot_id", "quality", "material", "test", "weight", "value", "qty"],
    ["qty", "value", "lot_id", "weight", "material", "quality", "test"],
    ["quality", "test", "lot_id", "material", "weight", "qty", "value"],
    ["material", "qty", "lot_id", "value", "weight", "test", "quality"],
    ["weight", "value", "test", "material", "lot_id", "qty", "quality"],
    ["lot_id", "material", "quality", "weight", "value", "qty", "test"],
]

HEADERS = [
    ["Type", "Lot", "Weight", "Quality", "Test result data", "Quantity", "Value"],
    ["Value", "Test result data", "Quality", "Quantity", "Type", "Weight", "Lot"],
    None,
    ["Commodity", "Grade stamp", "Lab", "Pieces", "Unit value"],
    ["Lot", "Grade stamp", "Commodity", "Lab", "Net kg", "Unit value", "Pieces"],
    ["Pieces", "Unit value", "Lot", "Net kg", "Commodity", "Grade stamp", "Lab"],
    ["Grade stamp", "Lab", "Lot", "Commodity", "Net kg", "Pieces", "Unit value"],
    ["Commodity", "Pieces", "Lot", "Unit value", "Net kg", "Lab", "Grade stamp"],
    ["Net kg", "Unit value", "Lab", "Commodity", "Lot", "Pieces", "Grade stamp"],
    ["Lot", "Commodity", "Grade stamp", "Net kg", "Unit value", "Pieces", "Lab"],
]

CLOSERS = [
    "Entered by {clerk}",
    "Posted by {clerk}",
    "Recorded by {clerk}",
    "Weighed and entered by {clerk}",
    "Checked by {clerk}",
    "Sampled and recorded by {clerk}",
    "Held and entered by {clerk}",
    "Tallied by {clerk}",
    "Measured by {clerk}",
    "Night entry by {clerk}",
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def u32(seed, n):
    return int.from_bytes(digest(seed, n)[:4], "big")


def shuffled_sites(seed):
    sites = list(SITES)
    for i in range(len(sites) - 1, 0, -1):
        j = u32(seed, 100 + i) % (i + 1)
        sites[i], sites[j] = sites[j], sites[i]
    return sites


def format_date(style, year, month, day):
    mon = MONTHS[month - 1]
    if style == 0:
        return f"{month:02d}/{day:02d}/{year}"
    if style == 1:
        return f"{day} {mon} {year}"
    if style == 2:
        return f"{year}-{month:02d}-{day:02d}"
    if style == 3:
        return f"{mon} {day}, {year}"
    if style == 4:
        return f"{day}-{mon}-{year}"
    if style == 5:
        return f"{mon} {year}, day {day}"
    if style == 6:
        return f"{day:02d}.{month:02d}.{year}"
    if style == 7:
        return f"{year}/{month:02d}/{day:02d}"
    if style == 8:
        return f"{mon}-{day:02d}-{year}"
    return f"day {day} of {mon} {year}"


def format_lot_id(style, n):
    if style == 3:
        return f"WK-{n // 100:02d}-{n % 100:02d}"
    if style == 4:
        return f"LN{n:04d}"
    prefixes = ["LT", "BCH", "PLT", "WK", "LN", "S", "HX", "PK", "TV", "NY"]
    return f"{prefixes[style]}-{n:04d}"


def alloc_lot_id(seed, seq, style, used):
    n = u32(seed, 3000 + seq) % 10000
    for _ in range(10000):
        lot_id = format_lot_id(style, n)
        if lot_id not in used:
            used.add(lot_id)
            return lot_id
        n = (n + 1) % 10000
    raise RuntimeError("lot id space exhausted")


def show_number(whole, qidx, money):
    hundredths = (0, 25, 50, 75)[qidx]
    number = float(f"{whole}.{hundredths:02d}")
    if money:
        shown = f"${whole:,}.{hundredths:02d}"
    elif hundredths == 0:
        shown = f"{whole:,}.0"
    elif hundredths == 50:
        shown = f"{whole:,}.5"
    else:
        shown = f"{whole:,}.{hundredths:02d}"
    return number, shown


def qty_for(seq, seed):
    roll = (seq + u32(seed, 11)) % 6
    r = u32(seed, 6000 + seq)
    if roll == 0:
        return 1 + (r % 9)
    if roll == 1:
        return 10 + (r % 90)
    if roll == 2:
        return 100 + (r % 900)
    if roll == 3:
        return 1000 + (r % 9000)
    if roll == 4:
        return 10000 + (r % 90000)
    return 100000 + (r % 400000)


def weight_for(seq, seed):
    roll = (seq + u32(seed, 12)) % 4
    r = u32(seed, 7000 + seq)
    if roll == 0:
        whole = 0
        qidx = 1 + (r % 3)
    elif roll == 1:
        whole = 1 + (r % 98)
        qidx = (r // 98) % 4
    elif roll == 2:
        whole = 100 + (r % 900)
        qidx = (r // 900) % 4
    else:
        whole = 1000 + (r % 24000)
        qidx = (r // 24000) % 4
    number, shown = show_number(whole, qidx, False)
    return number, shown + " kg"


def value_for(seq, seed):
    roll = (seq + u32(seed, 13)) % 4
    r = u32(seed, 8000 + seq)
    if roll == 0:
        whole = 0
        qidx = 1 + (r % 3)
    elif roll == 1:
        whole = 1 + (r % 9)
        qidx = (r // 9) % 4
    elif roll == 2:
        whole = 10 + (r % 990)
        qidx = (r // 990) % 4
    else:
        whole = 1000 + (r % 9000)
        qidx = (r // 9000) % 4
    return show_number(whole, qidx, True)


def make_lot(seed, seq, style, offsets, used):
    oq, om, ot = offsets
    quality = QUALITY_VALUES[(oq + seq) % 3]
    material = MATERIAL_VALUES[(om + (2 * seq)) % 3]
    test = TEST_VALUES[(ot + (2 * seq)) % 3]
    quantity = qty_for(seq, seed)
    weight, weight_shown = weight_for(seq, seed)
    unit_value, value_shown = value_for(seq, seed)
    lot_id = alloc_lot_id(seed, seq, style, used)
    view = {
        "lot_id": lot_id,
        "qty": f"{quantity:,}",
        "quality": QUALITY_CUES[quality][u32(seed, 5000 + seq) % 3],
        "material": MATERIAL_CUES[material][u32(seed, 5100 + seq) % 2],
        "weight": weight_shown,
        "test": TEST_CUES[test][u32(seed, 5200 + seq) % 3],
        "value": value_shown,
        "note": LOT_NOTES[u32(seed, 5300 + seq) % len(LOT_NOTES)],
    }
    facts = {
        "lot_id": lot_id,
        "quantity": quantity,
        "quality": quality,
        "material": material,
        "weight_kg": weight,
        "test_result": test,
        "unit_value": unit_value,
    }
    return facts, view


def seq_start(index):
    total = 0
    for k in range(index):
        total += LOT_COUNTS[k % 10]
    return total


def table_lines(style, views):
    delim = DELIMS[style]
    lines = [delim.join(HEADERS[style])]
    for view in views:
        lines.append(delim.join(view[key] for key in COLUMNS[style]))
    return lines


def note_lines(style, views):
    leaders = [
        "{lot_id}: {note}",
        "{lot_id} - {note}",
        "Note {lot_id} / {note}",
        "Ticket note {lot_id} = {note}",
        "{lot_id} remark - {note}",
        "Batch note {lot_id}: {note}",
        "Hold note {lot_id} - {note}",
        "Desk note {lot_id}: {note}",
        "Traveler note {lot_id} - {note}",
        "Blotter note {lot_id}: {note}",
    ]
    lines = ["Lot notes"]
    pattern = leaders[style]
    for view in views:
        lines.append(pattern.format(lot_id=view["lot_id"], note=view["note"]))
    return lines


def render(style, site, meta, views):
    clerk = meta["clerk"]
    if style == 0:
        lines = [
            site,
            "Inbound receiving record",
            f"File {meta['doc']}",
            f"Arrived {meta['date']}",
            f"Door {meta['door']}",
            f"Carrier {meta['carrier']}",
            f"Trailer {meta['trailer']}",
            f"Seal {meta['seal']}",
            f"Checker {clerk}",
            "",
            "This receiving record is the dock file for materials and products unloaded at the door. Documented by the checker after the count and the scale reading, then filed with the receiving records and files.",
            "Copies: office, dock, and carrier tender.",
            "",
        ]
        lines.extend(table_lines(style, views))
    elif style == 1:
        lines = [
            site,
            "Outbound shipping record",
            f"Manifest {meta['doc']}",
            f"Departs {meta['date']}",
            f"Bay {meta['bay']}",
            f"Carrier {meta['carrier']}",
            f"Consignee {meta['consignee']}",
            f"Clerk {clerk}",
            "",
            "This shipping record is the file for products and materials that left the yard. Documented at the bay and kept with the shipping records and files.",
            "Copies: dispatch, gate, and carrier.",
            "",
        ]
        lines.extend(table_lines(style, views))
    elif style == 2:
        delim = DELIMS[style]
        lines = [
            site,
            "Production record",
            f"Order {meta['doc']}",
            f"Ran {meta['date']}",
            f"Shift {meta['shift']}",
            f"Line {meta['line']}",
            f"Keeper {clerk}",
            "",
            "This production record is the file for materials and products run on the line. Documented from the floor scale and the lab slip, then stored with the production records and files.",
            "Copies: shift board, lab hook, and office.",
            "",
            "The measurer read the floor scale onto each card.",
            "Card heading: " + delim.join(["Lot", "Type", "Quantity", "Weight"]),
            "Card footing: " + delim.join(["Quality", "Test result data", "Value"]),
            "",
        ]
        for view in views:
            lines.append("Entry")
            lines.append(delim.join([view["lot_id"], view["material"], view["qty"], view["weight"]]))
            lines.append(delim.join([view["quality"], view["test"], view["value"]]))
            lines.append("")
    elif style == 3:
        delim = DELIMS[style]
        lines = [
            site,
            "Receiving scale log",
            f"Bundle {meta['doc']}",
            f"Weighed {meta['date']}",
            f"Door {meta['door']}",
            f"Carrier {meta['carrier']}",
            f"Trailer {meta['trailer']}",
            f"Scale clerk {clerk}",
            "",
            "These scale tickets belong in the receiving record and the receiving file. Documented by the weigher at the door for materials and products, and kept as the weighing record.",
            "Copies: scale house and receiving desk.",
            "",
        ]
        for view in views:
            lines.append(f"TICKET {view['lot_id']}")
            lines.append(f"Net weight {view['weight']}")
            lines.append(delim.join(HEADERS[style]))
            lines.append(delim.join(view[key] for key in COLUMNS[style]))
            lines.append("")
    elif style == 4:
        lines = [
            site,
            "Shipping checker sheet",
            "Certification",
            f"{clerk} signed on {meta['date']}.",
            "Documented on this shipping record after the outbound recount. The sheet is the shipping file for materials and products handed to the carrier.",
            "Copies: bay clipboard and billing drawer.",
            "",
        ]
        lines.extend(table_lines(style, views))
        lines.extend([
            "",
            f"Manifest {meta['doc']}",
            f"Bay {meta['bay']}",
            f"Carrier {meta['carrier']}",
            f"Consignee {meta['consignee']}",
        ])
    elif style == 5:
        lines = [
            site,
            "Production batch file",
            f"Batch {meta['doc']}",
            f"Shift {meta['shift']}, {meta['date']}",
            f"Line {meta['line']}",
            f"Recorder {clerk}",
            "",
            "Documented while the line ran materials and products. The sampler took a piece for the lab. This batch file is part of the production records and files.",
            "Copies: line book and production office.",
            "",
        ]
        lines.extend(table_lines(style, views))
    elif style == 6:
        lines = [
            site,
            "Receiving hold file",
            f"Hold packet {meta['doc']}",
            f"Logged {meta['date']}",
            f"Door {meta['door']}",
            f"Carrier {meta['carrier']}",
            f"Seal {meta['seal']}",
            f"Hold clerk {clerk}",
            "",
            "Documented as a receiving record for materials and products that cannot ship yet. The packet stays in the receiving file.",
            "Copies: hold cage and receiving desk.",
            "",
        ]
        lines.extend(table_lines(style, views))
    elif style == 7:
        lines = [
            site,
            "Shipping departure file",
            f"Departure {meta['doc']}",
            f"Cutoff {meta['date']}",
            f"Bay {meta['bay']}",
            f"Carrier {meta['carrier']}",
            f"Consignee {meta['consignee']}",
            f"Desk {clerk}",
            "",
            "Documented on the departure file for the shipping records and files. Materials and products were tallied as they went on the trailer.",
            "Copies: gate and shipping office.",
            "",
        ]
        lines.extend(table_lines(style, views))
    elif style == 8:
        lines = [
            site,
            "Production traveler",
            f"Traveler {meta['doc']}",
            f"Issued {meta['date']}",
            f"Shift {meta['shift']}",
            f"Line {meta['line']}",
            f"Issuer {clerk}",
            "",
            "Documented by the measurer on this production record. The traveler is placed in the production file when the run ends.",
            "Copies: traveler sleeve and line book.",
            "",
        ]
        lines.extend(table_lines(style, views))
    else:
        lines = [
            site,
            "Night receiving blotter",
            f"Blotter {meta['doc']}",
            f"Opened {meta['date']}",
            f"Door {meta['door']}",
            f"Carrier {meta['carrier']}",
            f"Trailer {meta['trailer']}",
            f"Night clerk {clerk}",
            "",
            "The night checker documented the unload of materials and products. This blotter is the receiving record and the receiving file.",
            "Copies: night desk and day tray.",
            "",
        ]
        lines.extend(table_lines(style, views))
    lines.append("")
    lines.extend(note_lines(style, views))
    lines.append(CLOSERS[style].format(clerk=clerk))
    return "\n".join(lines)


def build_row(seed, index, sites, offsets, used):
    style = index % 10
    site = sites[index % len(sites)]
    base = 2000 + index * 30
    month = 1 + u32(seed, base) % 12
    day = 1 + u32(seed, base + 1) % 28
    year = 2024 + u32(seed, base + 2) % 4
    meta = {
        "doc": f"{DOC_PREFIX[style]}-{10000 + u32(seed, base + 3) % 90000}",
        "date": format_date(style, year, month, day),
        "door": str(1 + u32(seed, base + 4) % 16),
        "bay": str(1 + u32(seed, base + 5) % 12),
        "line": str(1 + u32(seed, base + 6) % 8),
        "carrier": CARRIERS[u32(seed, base + 7) % len(CARRIERS)],
        "clerk": CLERKS[u32(seed, base + 8) % len(CLERKS)],
        "consignee": CONSIGNEES[u32(seed, base + 9) % len(CONSIGNEES)],
        "shift": SHIFTS[u32(seed, base + 10) % len(SHIFTS)],
        "seal": f"SL-{u32(seed, base + 11) % 100000:05d}",
        "trailer": f"TRL-{1000 + u32(seed, base + 12) % 9000}",
    }
    start = seq_start(index)
    lots = []
    views = []
    for j in range(LOT_COUNTS[style]):
        facts, view = make_lot(seed, start + j, style, offsets, used)
        lots.append(facts)
        views.append(view)
    text = render(style, site, meta, views)
    return {
        "id": f"v-t1202-{index:02d}-{digest(seed, 900000 + index).hex()[:4]}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {"site": site, "lots": lots},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    sites = shuffled_sites(args.seed)
    offsets = (
        u32(args.seed, 1) % 3,
        u32(args.seed, 2) % 3,
        u32(args.seed, 3) % 3,
    )
    used = set()
    for index in range(args.per_task):
        row = build_row(args.seed, index, sites, offsets, used)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
