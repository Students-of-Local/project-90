import argparse
import hashlib
import json

SAMPLE_NO = 565

SPECS = [
    ("mg/L", "mg/L", "Nitrate"),
    ("ug/mL", "\u00b5g/mL", "Cortisol"),
    ("ng/mL", "ng/mL", "Troponin I"),
    ("%", "percent", "Hematocrit"),
    ("cells/uL", "cells/\u00b5L", "Lymphocytes"),
    ("U/L", "U/L", "Alkaline Phosphatase"),
    ("mg/L", "mg per L", "Ammonia"),
    ("mmol/L", "mmol/L", "Lactate"),
    ("ug/mL", "ug/mL", "C-Reactive Protein"),
    ("cells/uL", "cells/uL", "Platelets"),
]

PREFIXES = ["NW-", "CC-", "RF-", "HM-", "CL-", "EZ-", "WC-", "BG-", "IM-", "DV-"]

WORDS = (
    "amber", "birch", "cedar", "dune", "elm", "fern", "grove", "heath", "iris", "juniper",
    "kelp", "larch", "moss", "north", "oak", "pine", "quill", "reed", "sage", "thorn",
)


def u64(seed, tag):
    digest = hashlib.sha256(f"{seed}-{tag}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def avoid(seed, tag, lo, hi, bad):
    span = hi - lo + 1
    start = u64(seed, tag) % span
    for step in range(span):
        number = lo + (start + step) % span
        if number not in bad:
            return number
    return lo


def avoid_signed(seed, tag, lo, hi, bad):
    span = hi - lo + 1
    start = u64(seed, tag) % span
    for step in range(span):
        number = lo + (start + step) % span
        if number not in bad and abs(number) not in bad:
            return number
    return lo


def commas(number):
    sign = "-" if number < 0 else ""
    body = str(abs(number))
    groups = []
    while body:
        groups.append(body[-3:])
        body = body[:-3]
    return sign + ",".join(reversed(groups))


def show_int(number, grouped):
    if grouped and abs(number) >= 1000:
        return commas(number)
    return str(number)


def pick_tenths(seed, tag, lo, hi):
    span = hi - lo + 1
    start = u64(seed, tag) % span
    for step in range(span):
        number = lo + (start + step) % span
        if number % 10 != 0:
            return number
    return lo + 1


def pair_tenths(tenths):
    sign = "-" if tenths < 0 else ""
    magnitude = abs(tenths)
    raw = sign + str(magnitude // 10) + "." + str(magnitude % 10)
    value = json.loads(raw)
    return value, json.dumps(value)


def make_date(seed, tag):
    year = 2024 + avoid(seed, tag + "y", 0, 2, set())
    month = avoid(seed, tag + "m", 1, 12, set())
    lengths = [0, 31, 29 if year % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    day = avoid(seed, tag + "d", 1, lengths[month], set())
    return f"{year:04d}-{month:02d}-{day:02d}"


def blocked(date, sample_id):
    year_s, month_s, day_s = date.split("-")
    bad = {int(year_s), int(month_s), int(day_s)}
    buf = []
    for char in sample_id:
        if char.isdigit():
            buf.append(char)
        elif buf:
            bad.add(int("".join(buf)))
            buf = []
    if buf:
        bad.add(int("".join(buf)))
    return bad


def stamp_for(index):
    if index < len(WORDS):
        return WORDS[index]
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    number = index
    chars = []
    while True:
        chars.append(alphabet[number % 26])
        number //= 26
        if number == 0:
            break
    return "lot" + "".join(reversed(chars))


def choose_numbers(kind, seed, tag, bad):
    if kind == 0:
        value = avoid(seed, tag + "v", 1000, 9999, bad)
        ref = avoid(seed, tag + "r", 32, 900, bad | {value})
        return value, show_int(value, True), ref, show_int(ref, False)
    if kind == 1:
        value, vtext = pair_tenths(pick_tenths(seed, tag + "v", 51, 249))
        ref, rtext = pair_tenths(pick_tenths(seed, tag + "r", 260, 449))
        return value, vtext, ref, rtext
    if kind == 2:
        ref = avoid(seed, tag + "r", 32, 180, bad)
        value = avoid(seed, tag + "v", ref + 5, ref + 120, bad | {ref})
        return value, show_int(value, False), ref, show_int(ref, False)
    if kind == 3:
        value, vtext = pair_tenths(pick_tenths(seed, tag + "v", 301, 499))
        ref, rtext = pair_tenths(pick_tenths(seed, tag + "r", 520, 649))
        return value, vtext, ref, rtext
    if kind == 4:
        value = avoid(seed, tag + "v", 1100, 3900, bad)
        ref = avoid(seed, tag + "r", 4100, 6900, bad | {value})
        return value, show_int(value, True), ref, show_int(ref, True)
    if kind == 5:
        value = avoid(seed, tag + "v", 40, 360, bad)
        shown = show_int(value, False)
        return value, shown, value, shown
    if kind == 6:
        ref = avoid(seed, tag + "r", 32, 90, bad)
        return 0, "0", ref, show_int(ref, False)
    if kind == 7:
        value = avoid_signed(seed, tag + "v", -9, -1, bad)
        ref = avoid(seed, tag + "r", 32, 90, bad | {value, abs(value)})
        return value, show_int(value, False), ref, show_int(ref, False)
    if kind == 8:
        value, vtext = pair_tenths(pick_tenths(seed, tag + "v", 1, 99))
        ref, rtext = pair_tenths(pick_tenths(seed, tag + "r", 101, 249))
        return value, vtext, ref, rtext
    value = avoid(seed, tag + "v", 120000, 390000, bad)
    ref = avoid(seed, tag + "r", 400000, 540000, bad | {value})
    return value, show_int(value, True), ref, show_int(ref, True)


def document(kind, stamp, sid, date, analyte, vtext, cue, rtext):
    if kind == 0:
        return f"""NORTHWIND ANALYTICAL BENCH
Surface-water nutrient worksheet, packet {stamp}
Enter this slip into the wet-chemistry database after the supervisor releases the batch.

Matrix: chilled surface water
Preservative: none
Appearance: clear, no debris, bottle seal intact
Method: cadmium reduction, uncorrected
Courier note: morning route, paperwork clipped to the bottle

Accession block
Sample ID: {sid}
Collection date: {date}
Analyte: {analyte}

Instrument slip to transcribe
printed concentration {vtext} {cue}
upper reference limit {rtext} {cue}

Hold the duplicate cup for the paper file. Post the slip figure only. An earlier printout was voided because the ink smeared, and no figure from that printout was kept.
"""
    if kind == 1:
        return f"""HARBOR CLINICAL CHEMISTRY
Analyzer tape for the hormone database, packet {stamp}
The night clerk keys this tape into the hormone database when the run finishes.

Serum, morning draw, no repeat
Appearance: slight hemolysis, no clot, still reportable
Calibration: current, control cups accepted on the paper log

Result block
printed concentration {vtext} {cue}
Analyte: {analyte}
upper reference limit {rtext} {cue}

Identity block
Collection date: {date}
Sample ID: {sid}

Flag column on the tape was left blank. Do not recalculate the printed figure.
"""
    if kind == 2:
        return f"""FIELDSTONE REFERRAL DESK
Send-out packet {stamp} for the referral database
Enter the accession on the referral database queue. Do not convert units.

The tube arrived by courier from the municipal clinic wing. The barcode on the primary tube matched the requisition. The secondary label was smudged and was rewritten before filing.

Requisition
Collection date: {date}
Sample ID: {sid}
Matrix: lithium heparin plasma
Priority: routine

Immunoassay slip
Analyte: {analyte}
printed concentration {vtext} {cue}
upper reference limit {rtext} {cue}
Method: contemporary sensitive immunoassay
"""
    if kind == 3:
        return f"""CEDAR COUNTY HEMATOLOGY
Daily bench register for the CBC database, packet {stamp}
Key this register row into the CBC database. Column order on this sheet is not the screen order.

Shift: day bench, window closed
Specimen: EDTA whole blood, inverted, no clot
Smear comment: no nucleated red cells on the film

| Collection date | Analyte | printed concentration | upper reference limit | Sample ID |
| {date} | {analyte} | {vtext} {cue} | {rtext} {cue} | {sid} |

Enter the spun figure from this row. The film comment stays on paper.
"""
    if kind == 4:
        return f"""LUMEN CELL COUNTING
Notebook page for the cell-count database, packet {stamp}
Transcribe the notebook line into the cell-count database.

Counter: impedance, no dilution correction recorded on this page
Tube: warm, no clot, stain batch current
Repeat counts stayed on the paper tape and are not copied here

Analyte: {analyte}
printed concentration {vtext} {cue}
upper reference limit {rtext} {cue}
Sample ID {sid}
Collection date: {date}
"""
    if kind == 5:
        return f"""WESTBRIDGE ENZYMOLOGY
Cover sheet for the enzyme database, packet {stamp}
Post the cover figures into the enzyme database. Enter each field on its own.

Reagent: AMP buffer, bottle seal intact, calibration current
Matrix: serum, not hemolyzed
No other reportable enzyme is on this accession

Analyte: {analyte}
printed concentration {vtext} {cue}
upper reference limit {rtext} {cue}
Sample ID: {sid}
Collection date: {date}
"""
    if kind == 6:
        return f"""PLAINFIELD WET CHEMISTRY
Method-blank pair for the wet-chemistry database, packet {stamp}
Enter the sample line into the wet-chemistry database. Leave the blank cup off the screen.

Blank cup: absorbance trace only, not a reportable concentration, kept on paper
Color of the sample cup: pale, no turbidity
Method sheet: nondetect posted as a zero figure

upper reference limit {rtext} {cue}
printed concentration {vtext} {cue}
Analyte: {analyte}
Collection date: {date}
Sample ID: {sid}
"""
    if kind == 7:
        return f"""METRO BLOOD GAS
Critical-care strip for the blood-gas database, packet {stamp}
Key the meter strip into the blood-gas database. Enter the sign exactly as the meter printed it.

Syringe: iced, no air bubble noted, analyzed promptly
Mode: blank-corrected meter print
Comment: no clot, no bubble

Sample ID: {sid}
Analyte: {analyte}
printed concentration {vtext} {cue}
Collection date: {date}
upper reference limit {rtext} {cue}
"""
    if kind == 8:
        return f"""ORCHARD IMMUNOASSAY
Study load packet {stamp}
Load the raw line into the study database. Wells with optical flags were dropped before this export, so this packet has a single accession.

Codebook
column A holds Sample ID
column B holds Collection date
column C holds Analyte and the analyte name
column D holds the printed concentration
column E holds the unit phrase
column F holds the upper reference limit

RAW
F upper reference limit {rtext}
E {cue}
D printed concentration {vtext}
C Analyte: {analyte}
B Collection date: {date}
A Sample ID: {sid}
"""
    return f"""LAKEVIEW DRAW STATION
Outpatient delivery log for the hematology database, packet {stamp}
Key this delivery-log line into the hematology database at shift end.

Chair: window side
Matrix: EDTA whole blood, inverted, not clotted
Slide review box: unchecked
Courier slip: no second result attached

printed concentration {vtext} {cue}
upper reference limit {rtext} {cue}
Analyte: {analyte}
Collection date: {date}
Sample ID: {sid}
"""


def build(seed, per_task):
    rows = []
    for index in range(per_task):
        kind = index % 10
        tag = f"565-{index}-"
        unit, cue, analyte = SPECS[kind]
        date = make_date(seed, tag + "date")
        sample_id = PREFIXES[kind] + str(avoid(seed, tag + "sid", 10000, 99999, set()))
        bad = blocked(date, sample_id)
        value, vtext, ref, rtext = choose_numbers(kind, seed, tag, bad)
        text = document(kind, stamp_for(index), sample_id, date, analyte, vtext, cue, rtext)
        digest = hashlib.sha256(f"{seed}-id-{index}".encode()).hexdigest()[:4]
        rows.append({
            "id": f"v-565-{index:02d}-{digest}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": {
                "sample_id": sample_id,
                "collection_date": date,
                "analyte": analyte,
                "value": value,
                "unit": unit,
                "reference_max": ref,
            },
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        print(json.dumps(row))


if __name__ == "__main__":
    main()
