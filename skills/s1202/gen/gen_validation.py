import argparse
import hashlib
import json
import sys

MATERIALS = [
    "Copper Wire",
    "Brass Rod",
    "Oak Veneer",
    "Glass Cullet",
    "Nylon Filament",
    "Kraft Liner",
    "Aluminum Billet",
    "Wool Felt",
    "Cedar Shingle",
    "Rubber Gasket",
    "Tin Ingot",
    "Hemp Twine",
    "Slate Tile",
    "Maple Dowel",
    "Cotton Batting",
    "Iron Pellet",
    "Bamboo Pulp",
    "Zinc Sheet",
    "Pine Resin",
    "Clay Brick",
]
CUES = {
    "A": ["grade A", "quality A"],
    "B": ["grade B", "quality B"],
    "C": ["grade C", "quality C"],
    "reject": ["reject", "rejected", "grade R"],
}
PREFIX = ["RC", "SH", "PR", "WH", "QC", "DN", "MF", "SP", "LG", "BK"]
LOT_PFX = ["LT", "BX", "KL", "MN", "QP", "WR", "HD", "SV"]
COUNTS = [1, 2, 3, 4, 2, 3, 1, 4, 2, 3]
QUALS = [
    ["A"],
    ["B", "C"],
    ["reject", "A", "B"],
    ["C", "reject", "A", "B"],
    ["B", "A"],
    ["reject", "C", "A"],
    ["C"],
    ["A", "reject", "B", "C"],
    ["B", "reject"],
    ["A", "C", "B"],
]
DESK = [
    "North Spoke Receiving",
    "Red Lantern Shipping",
    "Millhouse Production",
    "Cedar Yard Receiving",
    "Glassline Shipping",
    "Hopper Production",
    "Ironwharf Receiving",
    "Brightwater Shipping",
    "Kilnside Production",
    "Crossdock Transfer",
]
PLACE = [
    "north dock",
    "south scale house",
    "mill floor",
    "cedar apron",
    "glass dock",
    "hopper bay",
    "iron door",
    "bright pier",
    "kiln loft",
    "cross dock",
]
SHIFT = [
    "night shift",
    "day shift",
    "swing shift",
    "early shift",
    "late shift",
    "graveyard shift",
    "morning shift",
    "afternoon shift",
    "weekend shift",
    "holiday relief",
]
ANCHOR = [
    "inbound-jacket",
    "outbound-grid",
    "batch-jacket",
    "tally-board",
    "dispatch-folio",
    "shift-ledger",
    "door-packet",
    "export-folio",
    "mill-card",
    "transfer-docket",
]
VENDORS = [
    "Hale Supply",
    "Northline Cartage",
    "Blue Heron Freight",
    "Cedar Route Haulers",
    "Pebble Yard Trucking",
    "Marlow Bulk",
    "Ostler Warehousing",
    "Quill Freight",
    "Sable Cartage",
    "Dune Materials",
]
PURPOSE = [
    "Document quantity, quality, type, weight, test result data, and value of the materials on this jacket, then file the lines in the receiving records.",
    "Document quantity, quality, type, weight, test result data, and value of the products on this dispatch sheet, then update the shipping records.",
    "Document quantity, quality, type, weight, test result data, and value of the batch products below, then post the lines to the production records.",
    "The receiving file needs quantity, quality, type, weight, test result data, and value taken from this tally for each material.",
    "The shipping file needs quantity, quality, type, weight, test result data, and value taken from this freight packet for each product.",
    "The production file needs quantity, quality, type, weight, test result data, and value taken from this shift sheet for each product.",
    "Keep quantity, quality, type, weight, test result data, and value of these inbound materials in the receiving records and files.",
    "Keep quantity, quality, type, weight, test result data, and value of these outbound products in the shipping records and files.",
    "Keep quantity, quality, type, weight, test result data, and value of these mill products in the production records and files.",
    "Carry quantity, quality, type, weight, test result data, and value from receiving into the production records and the shipping file for these materials.",
]
MESS = [
    "Forklift delay at the north door, tag slightly torn, the lot lines below stand.",
    "Carrier left the trailer sealed and the checker broke the seal on the dock.",
    "Mixer paused briefly, and the counts below were taken after the restart.",
    "Rain on the apron, pallets tarped, the tally below is the dry count.",
    "Loader staged the freight in separate drops, and both drops are in the lines below.",
    "Night handoff, the outgoing sampler initialed the sheet before leaving.",
    "A vendor credit leaves one unit figure negative, and the lab slip was late coming back to the door.",
    "Broker asked for the unit figure before the truck was allowed to roll.",
    "Mill changed the spool size mid-run, and only the finished count is listed.",
    "This docket moves the same lots through receiving, the production file, and shipping.",
]
THRESHOLD = [
    "The jacket header says a lot stays in the receiving file only when the assay reaches {thr} or higher.",
    "The dispatch header requires an assay at or above {thr} before a lot leaves on this shipping sheet.",
    "The batch cover states the lowest acceptable assay reading {thr} for anything posted to production.",
    "The tally header tells the receiving clerk to hold a lot whose assay sits under {thr}.",
    "The freight header carries a passing assay floor {thr} for this shipping packet.",
    "The shift cover lists a passing assay {thr} before the production file is touched.",
    "The door banner records a passing assay {thr} for this receiving packet.",
    "The export banner shows a passing assay {thr} for shipping clearance.",
    "The mill header quotes a passing assay {thr} on the production jacket.",
    "The control header quotes a passing assay {thr} where receiving, production, and shipping share this docket.",
]
LOT_LINE = [
    "Receiving clerk posted lot {code} of material type {mat} after the pallet count read {qty} pieces and the floor scale settled near {w} kilograms with the tag marked {cue} while the lab slip listed assay {t} and billing figure {money} lands in the receiving record.",
    "Dispatch desk entered lot {code} carrying product type {mat} when the load count showed {qty} cartons and the certified scale printed {w} kilograms beside a stamp of {cue} after the sampler logged an assay {t} and billing figure {money} went onto the shipping file.",
    "Batch recorder listed product type {mat} on lot {code} once the crew had marked {cue} and the bench assay came back {t} with a finished count {qty} and a platform reading {w} kilograms while billing figure {money} lands on the production record.",
    "Tally board shows {cue} for material type {mat} under lot {code} after the dial stopped around {w} kilograms with a piece count {qty} and an assay slip {t} and billing figure {money} entered for the receiving file.",
    "Freight packet names product type {mat} in a bundle count {qty} for lot {code} where billing figure {money} sits beside a platform reading {w} kilograms and a stamp of {cue} plus sampler assay {t} for the shipping record.",
    "Shift ledger opens with assay {t} and a mark of {cue} on a platform reading {w} kilograms for material type {mat} lot {code} where billing figure {money} applies to a finished count {qty} in the production file.",
    "Door packet counts {qty} bags of material type {mat} on lot {code} with billing figure {money} after the checker marked {cue} and clipped assay {t} to a platform reading {w} kilograms for the receiving record.",
    "Export folio leads with billing figure {money} for product type {mat} on lot {code} after a crate count {qty} marked {cue} with a platform reading {w} kilograms and sampler assay {t} for the shipping record.",
    "Mill card starts from a platform reading {w} kilograms and assay {t} with a mark of {cue} where billing figure {money} ties back to lot {code} for material type {mat} and a finished count {qty} in the production record.",
    "Transfer docket moves lot {code} of material type {mat} with a platform reading {w} kilograms a unit count {qty} marked {cue} assay {t} and billing figure {money} from receiving through the production file into shipping.",
]
GRAMS_LINE = "Transfer docket moves lot {code} of material type {mat} with the clerk entering {w} kilograms from a scale chit of {grams} grams a unit count {qty} marked {cue} assay {t} and billing figure {money} from receiving through the production file into shipping."
CLOSE = [
    "File the jacket in the receiving records after the duty checker signs it.",
    "File the dispatch sheet in the shipping records after the duty checker signs it.",
    "File the batch jacket in the production records after the duty checker signs it.",
    "Post the tally into the receiving records and files once the duty checker signs it.",
    "Post the freight packet into the shipping records and files once the duty checker signs it.",
    "Post the shift sheet into the production records and files once the duty checker signs it.",
    "The door packet is the receiving record for these materials.",
    "The export folio is the shipping record for these products.",
    "The mill card is the production record for these products.",
    "Keep the docket with the receiving records, the production records, and the shipping file.",
]
VOID = "A struck-through scratch tally in the margin is not a lot and stays out of the record."
GRAMS = [("2.5", 2500), ("3.5", 3500), ("4.5", 4500), ("6.5", 6500), ("8.5", 8500)]
HALVES = ["70.5", "89.5", "90.5", "64.5"]


def digest_at(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return digest, n + 1


def pick(seed, n, lo, hi):
    digest, n = digest_at(seed, n)
    return lo + int.from_bytes(digest[:8], "big") % (hi - lo + 1), n


def show(number):
    if isinstance(number, int):
        sign = "-" if number < 0 else ""
        return sign + f"{abs(number):,}"
    return json.dumps(number)


def money_phrase(number):
    if number < 0:
        return show(number) + " dollars"
    return "$" + show(number)


def mode_for(slot, index, count):
    if count > 1 and index == count - 1 and slot % 3 == 0:
        return "equal"
    if index % 2 == 1:
        return "below"
    return "above"


def make_row(seed, n, i):
    slot = i % 10
    digest, n = digest_at(seed, n)
    row_id = "v-w" + digest.hex()[:8] + "-" + f"{i:02d}"
    packet_no, n = pick(seed, n, 5100, 5999)
    packet_id = PREFIX[slot] + "-" + str(packet_no)
    count = COUNTS[slot]
    pool = list(MATERIALS)
    names = []
    for _ in range(count):
        at, n = pick(seed, n, 0, len(pool) - 1)
        names.append(pool.pop(at))
    vendor_at, n = pick(seed, n, 0, len(VENDORS) - 1)
    lots = []
    used_codes = set()
    for j in range(count):
        lot_no, n = pick(seed, n, 610, 860)
        while lot_no in used_codes:
            lot_no = 610 + (lot_no - 609) % 251
        used_codes.add(lot_no)
        lots.append({
            "lot_code": LOT_PFX[j] + "-" + str(lot_no),
            "material": names[j],
            "quantity": 0,
            "weight_kg": 0,
            "quality": QUALS[slot][j],
            "test_result": 0,
            "unit_value": 0,
        })
    threshold, n = pick(seed, n, 75, 87)
    for j, lot in enumerate(lots):
        qty, n = pick(seed, n, 4, 32)
        weight, n = pick(seed, n, 210, 340)
        mode = mode_for(slot, j, count)
        if mode == "equal":
            test = threshold
        elif mode == "below":
            test, n = pick(seed, n, 51, 67)
        else:
            test, n = pick(seed, n, 91, 98)
        value, n = pick(seed, n, 102, 140)
        lot["quantity"] = qty
        lot["weight_kg"] = weight
        lot["test_result"] = test
        lot["unit_value"] = value
    grams_note = None
    if slot == 2:
        whole, n = pick(seed, n, 210, 340)
        lots[0]["weight_kg"] = json.loads(str(whole) + ".5")
    elif slot == 4:
        at, n = pick(seed, n, 0, len(HALVES) - 1)
        lots[0]["test_result"] = json.loads(HALVES[at])
    elif slot == 6:
        whole, n = pick(seed, n, 2, 9)
        lots[0]["unit_value"] = json.loads("-" + str(whole) + ".5")
    elif slot == 8:
        lots[0]["quantity"], n = pick(seed, n, 1900, 2400)
    elif slot == 9:
        at, n = pick(seed, n, 0, len(GRAMS) - 1)
        grams_text, grams_note = GRAMS[at]
        lots[0]["weight_kg"] = json.loads(grams_text)
    lines = [
        DESK[slot],
        "Packet " + packet_id,
        "Station " + PLACE[slot] + ", " + SHIFT[slot] + ", sheet " + ANCHOR[slot] + ".",
        "Vendor " + VENDORS[vendor_at] + ".",
        PURPOSE[slot],
        MESS[slot],
        THRESHOLD[slot].format(thr=show(threshold)),
        VOID,
    ]
    for j, lot in enumerate(lots):
        cue = CUES[lot["quality"]][(i + j) % len(CUES[lot["quality"]])]
        fields = {
            "code": lot["lot_code"],
            "mat": lot["material"],
            "qty": show(lot["quantity"]),
            "w": show(lot["weight_kg"]),
            "cue": cue,
            "t": show(lot["test_result"]),
            "money": money_phrase(lot["unit_value"]),
            "grams": show(grams_note) if grams_note is not None else "",
        }
        if grams_note is not None and j == 0:
            lines.append(GRAMS_LINE.format(**fields))
        else:
            lines.append(LOT_LINE[slot].format(**fields))
    lines.append(CLOSE[slot])
    facts = {"packet_id": packet_id, "test_threshold": threshold, "lots": lots}
    return {"id": row_id, "sample_no": 1202, "input": "\n".join(lines), "facts": facts}, n


def build(seed, per_task):
    n = 0
    rows = []
    for i in range(per_task):
        row, n = make_row(seed, n, i)
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
