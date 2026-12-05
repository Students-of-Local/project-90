#!/usr/bin/env python3
"""Blind validation rows for s1202 material recordkeeping.

Each row is one dock packet: a receiving report, a shipping manifest, or a
production log. Item lines carry quantity, quality, type, weight, test data,
and value in a table or a labeled row, not as a recited formula.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1202

RECORDS = ["receiving", "shipping", "production"]
UNITS = ["kg", "lb"]
MATERIALS = ["raw_material", "component", "finished_goods", "packaging"]
GRADES = ["grade_a", "grade_b", "grade_c"]
MAT_CUE = {
    "raw_material": "raw material",
    "component": "component",
    "finished_goods": "finished goods",
    "packaging": "packaging",
}
GRADE_CUE = {"grade_a": "Grade A", "grade_b": "Grade B", "grade_c": "Grade C"}
QTY_LABEL = {
    "receiving": "Qty Rcvd",
    "shipping": "Qty Shipped",
    "production": "Qty Made",
}
REJ_LABEL = ["Rej", "Dmg", "Scrap"]
TEST_LABEL = ["Lab", "Assay", "Test"]
PREFIX = {
    "receiving": ["DK", "IN", "WH"],
    "shipping": ["BL", "OB", "CF"],
    "production": ["ML", "JB", "LN"],
}
ROLE = {
    "receiving": "Supplier",
    "shipping": "Customer",
    "production": "Production cell",
}
CUE_BLOCK = {
    "receiving": "Receiving Report\nFreight received at dock this shift.",
    "shipping": "Shipping Manifest\nGoods shipped to the customer on this sheet.",
    "production": "Production Log\nGoods produced on line and recorded on this sheet.",
}
FILING = {
    "receiving": "Keep this sheet in the receiving records and files.",
    "shipping": "Keep this sheet in the shipping records and files.",
    "production": "Keep this sheet in the production records and files.",
}
VENDORS = [
    "Red Oak Fastener Works",
    "Cinder Mill Supply",
    "Plover Alloy Desk",
    "Quarry Lane Castings",
    "Hearthside Resin Co",
    "Bramble Wire Goods",
    "Yarrow Industrial Supply",
    "Kestrel Bolt House",
    "Fennel Paper Board",
    "Sable Creek Metals",
]
CUSTOMERS = [
    "Marlow Pump Buyers",
    "Ostler Fixture Group",
    "Tern Assembly Desk",
    "Wicket Carton Co",
    "Nimbus Tool Room",
    "Halden Parts Desk",
    "Orchard Valve Buyers",
    "Briar Housing Co",
    "Lumen Gear Buyers",
    "Sable Fork Works",
]
CELLS = [
    "North Press Cell",
    "East Weld Bay",
    "South Mold Cell",
    "West Cut Bay",
    "Upper Extrude Cell",
    "Lower Finish Bay",
    "Day Shift Mill",
    "Night Shift Mill",
    "Inland Draw Cell",
    "Ridge Paint Bay",
]
CATALOG = {
    "raw_material": [
        ("RW-7104", "Narrow steel slit coil"),
        ("RW-7220", "Copper bus bar stock"),
        ("RW-7348", "White nylon pellets"),
        ("RW-7411", "Kraft pulp bale"),
    ],
    "component": [
        ("CP-7520", "Coarse thread bolt"),
        ("CP-7633", "Gear shaft pinion"),
        ("CP-7742", "Control bracket"),
        ("CP-7855", "Valve stem blank"),
    ],
    "finished_goods": [
        ("FG-8012", "Pump housing"),
        ("FG-8126", "Window extrusion"),
        ("FG-8230", "Gear case"),
        ("FG-8344", "Hinge set"),
    ],
    "packaging": [
        ("PK-8601", "Square carton"),
        ("PK-8714", "Clear shrink film"),
        ("PK-8828", "Woven strap coil"),
        ("PK-8933", "Corner protector"),
    ],
}
BASE = ["code", "desc", "mat", "qty", "rej", "wt", "price", "grade", "assay"]
REV = list(reversed(BASE))
ORDERS = [BASE[i:] + BASE[:i] for i in range(5)] + [REV[i:] + REV[:i] for i in range(5)]
TABLE_SEPS = [" | ", " / ", " ~ ", " :: ", " -- "]
SENT_SEPS = [", ", " / ", " -- ", " ~ ", " :: "]
FRAMES = [
    "Tally clipped to the skid, bay side, night crew.",
    "Second copy for the cage, no rubber stamp on this page.",
    "Checker handwriting beside the beam scale.",
    "Sampler notes after the walk along the row.",
    "Folder copy kept with the lot jacket.",
    "Ink still wet on the weighmaster page.",
    "Count read back aloud before the sheet was filed.",
    "Cover page inside the manila jacket.",
    "Clipboard list rather than the whiteboard copy.",
    "Signed after the recount of every skid.",
]
MARKS = [
    "amber birch",
    "cedar dune",
    "ember flint",
    "grove hazel",
    "ivory jade",
    "kite linen",
    "moss north",
    "opal pearl",
    "quartz reed",
    "slate umber",
    "violet wheat",
    "yellow zinc",
    "amber dune",
    "cedar flint",
    "ember hazel",
    "grove jade",
    "ivory kite",
    "linen moss",
    "north opal",
    "pearl quartz",
]


def roll(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, "big")


def show(number):
    return json.dumps(number)


def from_cents(cents):
    if cents % 10 == 0:
        cents += 1
    return json.loads(f"{cents // 100}.{cents % 100:02d}")


def from_tenths(tenths):
    return json.loads(f"{tenths // 10}.{tenths % 10}")


def choose_item(seed, i, j, material, used):
    pool = CATALOG[material]
    start = roll(seed, f"item-{i}-{j}") % len(pool)
    for step in range(len(pool)):
        code, desc = pool[(start + step) % len(pool)]
        if code not in used:
            used.add(code)
            return code, desc
    code, desc = pool[0]
    used.add(code)
    return code, desc


def build_line(seed, i, j, material, grade, used):
    code, desc = choose_item(seed, i, j, material, used)
    mode = (i + j) % 3
    counted = 1 + roll(seed, f"cnt-{i}-{j}") % 700
    if mode == 2:
        if counted < 2:
            counted = 2
        rejected = 1 + roll(seed, f"rej-{i}-{j}") % (counted - 1)
    elif mode == 1:
        rejected = counted
    else:
        rejected = 0
        if roll(seed, f"one-{i}-{j}") % 11 == 0:
            counted = 1
    weight = from_cents(1 + roll(seed, f"wc-{i}-{j}") % 4000)
    price = from_cents(1 + roll(seed, f"pc-{i}-{j}") % 8000)
    smin_t = 15 + roll(seed, f"lo-{i}-{j}") % 700
    span_t = 4 + roll(seed, f"sp-{i}-{j}") % 40
    smax_t = smin_t + span_t
    bump = 1 + roll(seed, f"bp-{i}-{j}") % 8
    tmode = (i + j) % 5
    if tmode == 0:
        read_t = smin_t - bump
    elif tmode == 1:
        read_t = smax_t + bump
    elif tmode == 2:
        read_t = smin_t
    elif tmode == 3:
        read_t = smax_t
    else:
        read_t = smin_t + max(1, span_t // 2)
    return {
        "item_code": code,
        "description": desc,
        "material_type": material,
        "quantity_counted": counted,
        "quantity_rejected": rejected,
        "unit_weight": weight,
        "unit_value": price,
        "quality_grade": grade,
        "test_reading": from_tenths(read_t),
        "spec_min": from_tenths(smin_t),
        "spec_max": from_tenths(smax_t),
    }


def build_facts(seed, i, shift):
    record = RECORDS[(i + shift) % 3]
    unit = UNITS[(i + shift) % 2]
    nlines = 2 + (roll(seed, f"nl-{i}") + i) % 4
    used = set()
    lines = []
    for j in range(nlines):
        material = MATERIALS[(i + j + shift) % 4]
        grade = GRADES[(i + j + shift) % 3]
        lines.append(build_line(seed, i, j, material, grade, used))
    if record == "receiving":
        party = VENDORS[roll(seed, f"party-{i}") % len(VENDORS)]
    elif record == "shipping":
        party = CUSTOMERS[roll(seed, f"party-{i}") % len(CUSTOMERS)]
    else:
        party = CELLS[roll(seed, f"party-{i}") % len(CELLS)]
    prefix = PREFIX[record][roll(seed, f"px-{i}") % 3]
    serial = 200000 + i * 1000 + (roll(seed, f"sn-{i}") % 1000)
    return {
        "record_type": record,
        "document_number": f"{prefix}-{serial}",
        "party": party,
        "weight_unit": unit,
        "lines": lines,
    }


def line_maps(line, unit, qty_label, rej_label, test_label):
    assay = (
        show(line["test_reading"])
        + " ("
        + show(line["spec_min"])
        + "-"
        + show(line["spec_max"])
        + ")"
    )
    bare = {
        "code": line["item_code"],
        "desc": line["description"],
        "mat": MAT_CUE[line["material_type"]],
        "qty": show(line["quantity_counted"]),
        "rej": show(line["quantity_rejected"]),
        "wt": show(line["unit_weight"]) + " " + unit,
        "price": "$" + show(line["unit_value"]),
        "grade": GRADE_CUE[line["quality_grade"]],
        "assay": assay,
    }
    labeled = {
        "code": "Code " + bare["code"],
        "desc": "Goods " + bare["desc"],
        "mat": "Class " + bare["mat"],
        "qty": qty_label + " " + bare["qty"],
        "rej": rej_label + " " + bare["rej"],
        "wt": "Wt/ea " + bare["wt"],
        "price": "Price/ea " + bare["price"],
        "grade": bare["grade"],
        "assay": test_label + " " + assay,
    }
    headers = {
        "code": "Code",
        "desc": "Goods",
        "mat": "Class",
        "qty": qty_label,
        "rej": rej_label,
        "wt": "Wt/ea",
        "price": "Price/ea",
        "grade": "Grade",
        "assay": test_label + " (low-high)",
    }
    return bare, labeled, headers


def render_items(facts, layout, qty_label, rej_label, test_label):
    order = ORDERS[layout]
    unit = facts["weight_unit"]
    if layout < 5:
        sep = TABLE_SEPS[layout]
        header = None
        rows = []
        for line in facts["lines"]:
            bare, labeled, headers = line_maps(line, unit, qty_label, rej_label, test_label)
            if header is None:
                header = sep.join(headers[key] for key in order)
            rows.append(sep.join(bare[key] for key in order))
        return header + "\n" + "\n".join(rows)
    sep = SENT_SEPS[layout - 5]
    rows = []
    for line in facts["lines"]:
        bare, labeled, headers = line_maps(line, unit, qty_label, rej_label, test_label)
        rows.append(sep.join(labeled[key] for key in order))
    return "\n".join(rows)


def render(facts, layout, mark, qty_label, rej_label, test_label):
    record = facts["record_type"]
    unit = facts["weight_unit"]
    long_unit = "kilograms" if unit == "kg" else "pounds"
    chunks = [
        FRAMES[layout] + " Folder " + mark + ".",
        CUE_BLOCK[record],
        facts["document_number"],
        ROLE[record],
        facts["party"],
        "Weights on this sheet are in " + long_unit + " (" + unit + ").",
        FILING[record],
        "One material line per row. Inside parentheses, the first figure is the lower allowed result and the second figure is the higher allowed result.",
        render_items(facts, layout, qty_label, rej_label, test_label),
        "End of folder " + mark + ".",
    ]
    return "\n".join(chunks) + "\n"


def make_rows(seed, per_task):
    shift = roll(seed, "shift") % 10
    rows = []
    for i in range(per_task):
        facts = build_facts(seed, i, shift)
        layout = (i + shift) % 10
        mark = MARKS[i % len(MARKS)]
        if i >= len(MARKS):
            mark = mark + " " + MARKS[(i // len(MARKS)) % len(MARKS)]
        qty_label = QTY_LABEL[facts["record_type"]]
        rej_label = REJ_LABEL[(i + shift) % 3]
        test_label = TEST_LABEL[(i + 2 * shift) % 3]
        text = render(facts, layout, mark, qty_label, rej_label, test_label)
        rows.append({
            "id": f"v-t11380-{i:02d}",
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
    for row in make_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
