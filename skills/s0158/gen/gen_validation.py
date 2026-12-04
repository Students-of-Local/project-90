import argparse
import hashlib
import json
import sys

SAMPLE_NO = 158

SERIES = ["WH", "DC", "YD", "FLT", "OPS", "HUB", "TRN", "LNC", "RCV", "OUT"]
PREFIXES = ["OB", "LD", "FR", "PK", "MV", "DK", "AX", "HN", "QS", "RT"]
PLACES = [
    "Cedar Dock",
    "Millwright Yard",
    "Harbor Gate",
    "Red Barn Terminal",
    "North Spur",
    "Quarry Lane Hub",
    "West Cutoff",
    "Pine Siding",
    "Low Bridge Yard",
    "East Ramp",
]
CARRIERS = [
    "Hart Freight",
    "Lumen Cartage",
    "Birch Line",
    "Sable Haul",
    "Copper Route",
    "Meadow Trucking",
    "Kestrel Express",
    "Northwind Cartage",
    "Plover Freight",
    "Umber Haul",
]
GOODS = [
    "palletized cartons",
    "resin drums",
    "crated pumps",
    "bagged malt",
    "coil steel",
    "rolled paper",
    "sacked grain",
    "boxed fittings",
    "cased glass",
    "lumber bundles",
]
HEADINGS = [
    "BINDER PULL",
    "SHIFT HANDOVER",
    "GATE REGISTER",
    "AUDIT WORKSHEET",
    "CAGE RELEASE MEMO",
    "QUARTER FILE SCHEDULE",
    "YARD CLIPBOARD",
    "CLAIMS FOLDER REVIEW",
    "DELIVERY LOG",
    "DISCREPANCY SHEET",
]
ALPH = "abcdefghijklmnopqrstuvwxyz"


def draw(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], "big")


class Seq:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        value = draw(self.seed, self.n)
        self.n += 1
        return value


def ticket(index):
    return "slip " + ALPH[index % 26] + ALPH[(index // 26) % 26]


def policy_line(style, ctx):
    place, carrier, goods = ctx["place"], ctx["carrier"], ctx["goods"]
    policy_id, required = ctx["policy_id"], ctx["required"]
    lines = [
        f"At {place}, the corporate policy {policy_id} governs {carrier} jackets of {goods}. The required field count is {required}.",
        f"Handover at {place}: corporate policy {policy_id} applies to the {carrier} load of {goods}. The required field count equals {required}.",
        f"Gate copy for {place}. Apply corporate policy {policy_id} to the {carrier} freight of {goods}. The required field count reads {required}.",
        f"Audit scope at {place} covers {carrier} and {goods} under corporate policy {policy_id}. The required field count shows {required}.",
        f"Cage release at {place} for {carrier}, commodity {goods}, follows corporate policy {policy_id}. The required field count totals {required}.",
        f"Quarter schedule at {place}, lane {carrier}, commodity {goods}. Corporate policy {policy_id} is the standard on this schedule. The required field count is {required}.",
        f"Yard sheet at {place}. {carrier} dropped {goods}. The corporate policy on the clipboard is {policy_id}. The required field count equals {required}.",
        f"Claims stack at {place} for {carrier} goods ({goods}) is reviewed under corporate policy {policy_id}. The required field count reads {required}.",
        f"Delivery header for {place}, carrier {carrier}, goods {goods}. Corporate policy on the header is {policy_id}. The required field count shows {required}.",
        f"Discrepancy desk at {place}. {carrier} bills for {goods} are being corrected under corporate policy {policy_id}. The required field count totals {required}.",
    ]
    return lines[style]


def record_line(style, ctx, rec):
    sid, present = rec["shipment_id"], rec["fields_present"]
    carrier, goods = ctx["carrier"], ctx["goods"]
    if style == 0:
        return f"{sid} | {carrier} | {goods} | fields noted {present}"
    if style == 1:
        return f"- {carrier} | shipment {sid} | {goods} | fields completed {present}"
    if style == 2:
        return f"Fields posted {present} | shipment {sid} | {goods} | {carrier}"
    if style == 3:
        return f"Finding: shipment {sid} / {carrier} / {goods} / fields captured {present}"
    if style == 4:
        return f"Folder {sid} ({carrier}, {goods}) fields logged {present}"
    if style == 5:
        return f"{goods} | {sid} | fields entered {present} | {carrier}"
    if style == 6:
        return f"Fields written {present} for shipment {sid}, {carrier}, {goods}"
    if style == 7:
        return f"Front to back: shipment {sid}, {goods}, {carrier}, fields recorded {present}"
    if style == 8:
        return f"Stop {sid}    {carrier}    {goods}    fields shown {present}"
    return f"{carrier} discrepancy, shipment {sid}, {goods}, fields listed {present}"


def document(style, ctx):
    head = HEADINGS[style]
    mark = ctx["ticket"]
    place, carrier, goods = ctx["place"], ctx["carrier"], ctx["goods"]
    rule = policy_line(style, ctx)
    rows = [record_line(style, ctx, rec) for rec in ctx["records"]]
    if style == 0:
        parts = [
            f"{head} {mark}",
            f"{place} outbound cage. Morning file maintenance for {carrier}.",
            "The consignee pouch is on the rail. No damage call was written up for this pull.",
            rule,
            "Open jackets, top of the stack first. One shipment record on each line.",
            "Shipment | Carrier | Goods | Fields noted",
            *rows,
            "Night clerk left the office copy in the cage. File this binder with the morning records.",
        ]
    elif style == 1:
        parts = [
            f"{head} {mark}",
            f"From the file desk at {place} to the oncoming clerk.",
            f"The {carrier} door is still working {goods}. Keep the logistics records with the corporate policy before the truck rolls.",
            rule,
            "Open items the outgoing clerk did not finish, in jacket order:",
            *rows,
            "The seal pouch is on the counter. The office copy stays in the cage until the oncoming clerk signs the handover.",
        ]
    elif style == 2:
        parts = [
            f"{head} {mark}",
            f"{place} gatehouse copy. {carrier} is on the pad with {goods}.",
            "Truck lines were copied off the gate board before the policy block, so the jackets are read first.",
            "Pad lines, arrival order:",
            *rows,
            rule,
            "Hold a short jacket at the gate until the records desk finishes it. The driver packet stays in the box.",
        ]
    elif style == 3:
        parts = [
            f"{head} {mark}",
            f"Records maintenance review at {place}. Sample pulled from the {carrier} lane.",
            rule,
            "The reviewer did not re-weigh freight. This sheet is the file completeness pass only.",
            "Finding lines, in the order the folders were pulled:",
            *rows,
            "Return the worksheet to the records desk. The sample pouches go back on the same rail.",
        ]
    elif style == 4:
        parts = [
            f"{head} {mark}",
            f"To the cage lead at {place}.",
            f"Release {goods} to {carrier} only after each jacket matches the corporate policy.",
            rule,
            "Drawer order, top folder first:",
            *rows,
            "Send this memo back with the pouch. A jacket that is short does not leave the cage.",
        ]
    elif style == 5:
        parts = [
            f"{head} {mark}",
            f"{place} logistics records, {carrier} lane, commodity {goods}.",
            "The rows below are the shipment jackets due for upkeep on this quarter schedule.",
            rule,
            "Schedule rows, file order. Do not close a row early.",
            "Goods | Shipment | Fields entered | Carrier",
            *rows,
            "Blank spots on a jacket stay open until the clerk posts them. The schedule copy lives at the records desk.",
        ]
    elif style == 6:
        parts = [
            f"{head} {mark}",
            f"Yard walker copy, {place}. Weather note: freight stayed dry on the pad.",
            f"{carrier} dropped {goods} and the walker copied the jackets before the truck left.",
            "Clipboard lines, walk order:",
            *rows,
            rule,
            "Bring the clipboard back to the records desk. The yard copy is not the billing copy.",
        ]
    elif style == 7:
        parts = [
            f"{head} {mark}",
            f"Preventive file check at {place} before a claim folder can move.",
            f"Carrier on the bill: {carrier}. Goods in the stack: {goods}.",
            "Folders in the stack, front to back:",
            *rows,
            "Corporate policy that governs the stack, copied onto the review cover:",
            rule,
            "A short folder is not ready for claim review. Leave it with the records desk.",
        ]
    elif style == 8:
        parts = [
            f"{head} {mark}",
            f"{carrier} arrival at {place}. Bills are in the driver box.",
            "Header block from the receiving stamp:",
            rule,
            f"Commodity on the trailer: {goods}. The log stays with the records desk overnight.",
            "Stop lines, unload order:",
            *rows,
            "The driver was not asked to correct jackets. Corrections belong to the records desk.",
        ]
    else:
        parts = [
            f"{head} {mark}",
            f"{place} records desk. These {carrier} jackets for {goods} disagreed with the corporate policy on the last pass.",
            "The clerk is maintaining them in file order, not in carrier order.",
            rule,
            "Discrepancy lines:",
            *rows,
            "Send the sheet back when the jackets have been brought into line. The pouch copy travels with the freight.",
        ]
    return "\n".join(parts)


def make_row(seq, index):
    style = index % 10
    required = 5 + seq.take() % 4
    extra = seq.take() % 3
    policy_num = 200 + index * 80 + seq.take() % 60
    base = 3000 + index * 600 + seq.take() % 500
    miss_small = 1 + seq.take() % 2
    miss_deep = 3 + seq.take() % 3
    presents = [required, required - miss_small, max(0, required - miss_deep)]
    for _ in range(extra):
        presents.append(required - (seq.take() % (required + 1)))
    if index % 10 == 1:
        presents[1] = required - 1
    if index % 10 == 2:
        presents[1] = required - 2
    if index % 10 == 4:
        presents[2] = 0
    if index % 10 == 7:
        presents[2] = required - 3
    prefix = PREFIXES[style]
    records = []
    for offset, present in enumerate(presents):
        records.append({"shipment_id": f"{prefix}-{base + offset}", "fields_present": present})
    ctx = {
        "policy_id": f"Policy {SERIES[style]}-{policy_num}",
        "required": required,
        "records": records,
        "place": PLACES[style],
        "carrier": CARRIERS[style],
        "goods": GOODS[style],
        "ticket": ticket(index),
    }
    tag = f"{seq.take() % 0x1000000:06x}"
    facts = {
        "policy": {"policy_id": ctx["policy_id"], "required_fields": required},
        "records": records,
    }
    return {
        "id": f"v-m158-{index:02d}-{tag}",
        "sample_no": SAMPLE_NO,
        "input": document(style, ctx),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    seq = Seq(args.seed)
    for index in range(args.per_task):
        sys.stdout.write(json.dumps(make_row(seq, index), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
