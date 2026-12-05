#!/usr/bin/env python3
"""Blind validation cases: electrical drawing sheets plus priced estimates."""

import argparse
import hashlib
import json
import sys
from decimal import Decimal

SAMPLE_NO = 467

PROJECTS = [
    "Ironwood School Addition",
    "Westmill Pump House",
    "Orchard Street Library",
    "Kestrel Hangar Bay",
    "Red Oak Fire Station",
    "Maple Court Apartments",
    "Quarry Road Treatment",
    "Sable Point Boathouse",
    "North Pier Substation",
    "Cedar Bluff Clinic",
]

DRAWINGS = [
    "EW-441",
    "ED-17",
    "E-2",
    "EP-305",
    "EL-88",
    "E-76",
    "E-510",
    "ED-90",
    "E-3",
    "EP-12",
]

PLACES = [
    "Yard",
    "Campus",
    "Wing",
    "Plant",
    "Depot",
    "Hall",
    "Pier",
    "Court",
    "Shop",
    "Barn",
]

TAGS = [
    "alpha",
    "bravo",
    "charlie",
    "delta",
    "echo",
    "foxtrot",
    "golf",
    "hotel",
    "india",
    "juliet",
    "kilo",
    "lima",
    "mike",
    "november",
    "oscar",
    "papa",
]

CUES = {
    "14": ("14 AWG", "#14"),
    "12": ("12 AWG", "#12"),
    "10": ("10 AWG", "#10"),
    "8": ("8 AWG", "#8"),
    "6": ("6 AWG", "#6"),
}

# style, circuits (id, breaker, awg, load), lines (item, draw, est, unit, stated), printed total
SCENARIOS = (
    (
        "awg",
        (
            ("LP-A", "15", "14", "8.0"),
            ("LP-B", "20", "12", "16.0"),
            ("LP-C", "30", "10", "18.5"),
        ),
        (
            ("Recessed Downlight", "6", "6", "12.50", "75.00"),
            ("Emergency Battery Pack", "4", "4", "8.25", "33.00"),
            ("Surface Raceway", "10", "10", "3.25", "32.50"),
        ),
        "140.50",
    ),
    (
        "hash",
        (
            ("H-1", "20", "14", "8.0"),
            ("H-2", "40", "8", "20.0"),
        ),
        (
            ("Disconnect Switch", "5", "5", "9.00", "45.00"),
            ("Photocell Control", "8", "8", "4.50", "36.00"),
        ),
        "81.00",
    ),
    (
        "awg",
        (
            ("M-4", "20", "12", "16.5"),
            ("M-5", "50", "6", "40.0"),
        ),
        (
            ("Exit Luminaire", "2", "2", "18.00", "36.00"),
            ("Panelboard Interior", "7", "7", "3.00", "21.00"),
        ),
        "57.00",
    ),
    (
        "hash",
        (
            ("R-2", "30", "12", "28.0"),
            ("R-3", "15", "14", "6.0"),
        ),
        (
            ("Ground Bar Kit", "11", "11", "6.00", "66.00"),
            ("Floor Box Cover", "3", "3", "14.00", "42.00"),
        ),
        "108.00",
    ),
    (
        "awg",
        (
            ("B-1", "15", "14", "9.0"),
            ("B-2", "40", "8", "24.0"),
        ),
        (
            ("Cable Tray Section", "8", "5", "10.00", "50.00"),
            ("Lighting Contactor", "3", "3", "15.00", "45.00"),
        ),
        "95.00",
    ),
    (
        "hash",
        (
            ("K-7", "55", "6", "30.0"),
            ("K-8", "20", "12", "10.0"),
        ),
        (
            ("Dimmer Module", "7", "4", "20.00", "140.00"),
            ("Weatherproof Cover", "2", "2", "6.50", "13.00"),
        ),
        "160.00",
    ),
    (
        "awg",
        (
            ("T-1", "30", "10", "12.0"),
            ("T-2", "15", "14", "11.5"),
        ),
        (
            ("Seismic Brace", "9", "9", "11.25", "111.25"),
            ("Fixture Whip", "4", "4", "2.50", "10.50"),
        ),
        "121.75",
    ),
    (
        "hash",
        (
            ("S-1", "60", "6", "20.0"),
            ("S-2", "40", "8", "33.0"),
        ),
        (
            ("Support Rod Assembly", "0", "4", "5.00", "20.00"),
            ("Allowance Credit", "2", "2", "-12.50", "-25.00"),
        ),
        "-5.00",
    ),
    (
        "awg",
        (
            ("G-3", "55", "6", "44.0"),
            ("G-4", "45", "8", "20.0"),
        ),
        (
            ("Pull Line Kit", "12", "12", "1250.50", "15006.00"),
            ("Nameplate Engraving", "1000", "1000", "2.25", "2250.00"),
        ),
        "17256.00",
    ),
    (
        "hash",
        (
            ("P2-1", "15", "14", "12.0"),
            ("P2-4", "20", "14", "18.0"),
            ("P2-6", "30", "10", "25.0"),
        ),
        (
            ("Raceway End Cap", "15", "15", "4.00", "60.00"),
            ("Relay Cabinet", "6", "9", "7.50", "67.50"),
            ("Key Switch Station", "2", "2", "100.00", "150.00"),
        ),
        "300.00",
    ),
)


def fail(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def bits(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest, "big")


def shuffled(bag, seq):
    items = list(seq)
    for i in range(len(items) - 1, 0, -1):
        j = bag.bits() % (i + 1)
        items[i], items[j] = items[j], items[i]
    return items


def tag_for(i):
    if i < len(TAGS):
        return TAGS[i]
    return TAGS[i % len(TAGS)] + " " + TAGS[(i // len(TAGS)) % len(TAGS)]


def money_text(s):
    d = Decimal(s)
    body = f"{abs(d):,.2f}"
    if d < 0:
        return "-" + body
    return body


def int_text(s):
    return f"{int(Decimal(s)):,}"


def load_text(s):
    return f"{Decimal(s).quantize(Decimal('0.1')):.1f}"


def as_int(s):
    d = Decimal(s)
    if d != d.to_integral_value():
        fail("integer field is not integral")
    return int(d)


def as_money(s):
    d = Decimal(s)
    if d == d.to_integral_value():
        return int(d)
    return float(d)


def as_load(s):
    return float(Decimal(s))


def cue_text(awg, style):
    if style == "hash":
        return "#" + awg
    if style == "awg":
        return awg + " AWG"
    fail("cue style")


def stated(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        end = i + len(phrase)
        before = i == 0 or not text[i - 1].isalnum()
        after = end == len(text) or not text[end].isalnum()
        if before and after and phrase.strip():
            return True
        start = i + 1


def iter_numbers(text):
    i = 0
    n = len(text)
    while i < n:
        if i > 0 and text[i - 1] in "0123456789.":
            i += 1
            continue
        j = i
        sign = ""
        if text[j] == "-":
            prev_ok = j == 0 or not text[j - 1].isalnum()
            if prev_ok and j + 1 < n and text[j + 1].isdigit():
                sign = "-"
                j += 1
            else:
                i += 1
                continue
        if j >= n or not text[j].isdigit():
            i += 1
            continue
        k = j
        while k < n and text[k].isdigit():
            k += 1
        while (
            k < n
            and text[k] == ","
            and k + 4 <= n
            and text[k + 1 : k + 4].isdigit()
            and (k + 4 == n or not text[k + 4].isdigit())
        ):
            k += 4
        if k < n and text[k] == "." and k + 1 < n and text[k + 1].isdigit():
            k += 1
            while k < n and text[k].isdigit():
                k += 1
        tail_bad = False
        if k < n and text[k].isdigit():
            tail_bad = True
        if k < n and text[k] == "." and k + 1 < n and text[k + 1].isdigit():
            tail_bad = True
        if k < n and text[k] == "," and k + 4 <= n and text[k + 1 : k + 4].isdigit():
            tail_bad = True
        if tail_bad:
            i += 1
            continue
        yield sign, text[j:k].replace(",", "")
        i = k if k > i else i + 1


def has_number(text, raw):
    want = Decimal(raw)
    neg = want < 0
    mag = abs(want)
    for sign, digits in iter_numbers(text):
        if (sign == "-") != neg:
            continue
        if Decimal(digits) == mag:
            return True
    return False


def same_number(raw, got):
    return Decimal(str(got)) == Decimal(raw)


def pipe(rows, order):
    lines = []
    for row in rows:
        lines.append(" | ".join(row[key] for key in order))
    return "\n".join(lines)


def heading(banner, site, prose, legend, title_a, title_b, d):
    return "\n".join([
        banner,
        site + " " + d["place"],
        "Transmittal date 4 March 2026",
        prose,
        legend,
        "",
        title_a,
        d["project"],
        title_b,
        d["drawing"],
        "",
    ])


def lay_pipe(d, banner, site, prose, legend, title_a, title_b, first, panel_h, panel_o, money_h, money_o, foot):
    panel = panel_h + "\n" + pipe(d["circuits"], panel_o)
    money = money_h + "\n" + pipe(d["lines"], money_o) + "\n" + foot + " " + d["total"]
    body = money + "\n\n" + panel if first == "money" else panel + "\n\n" + money
    return heading(banner, site, prose, legend, title_a, title_b, d) + body + "\nFile tag " + d["tag"] + "\n"


def lay0(d):
    return lay_pipe(
        d,
        "ELECTRICAL TRANSMITTAL",
        "Site",
        "Completed construction drawing issued with its cost estimate. Read every device against the electrical regulations, and check each extension for accuracy.",
        "Plan count is the symbol tally on the sheet. Estimate quantity is the figure in the priced sheet.",
        "TITLE",
        "NUMBER",
        "panel",
        "Mark | Device | Copper | Connected amperes",
        ("id", "br", "cue", "ld"),
        "Description | Plan count | Estimate quantity | Each | Extension",
        ("item", "draw", "est", "unit", "amt"),
        "Closing figure",
    )


def lay1(d):
    return lay_pipe(
        d,
        "BID FORM COVER",
        "Job site",
        "The bid form prices the completed construction drawing. Conformity to the wiring regulations and accuracy of each extension are both open.",
        "The plan-count column is the drawing tally. The estimate-quantity column is the priced tally.",
        "WORK",
        "SHEET ID",
        "money",
        "Connected amperes | Copper | Device | Mark",
        ("ld", "cue", "br", "id"),
        "Extension | Each | Estimate quantity | Plan count | Description",
        ("amt", "unit", "est", "draw", "item"),
        "Sheet foot",
    )


def lay2(d):
    blocks = []
    for c in d["circuits"]:
        blocks.append(
            "Mark " + c["id"] + "\n"
            "Device " + c["br"] + "\n"
            "Copper " + c["cue"] + "\n"
            "Connected amperes " + c["ld"]
        )
    lines = []
    for ln in d["lines"]:
        lines.append(
            "Item " + ln["item"] + "\n"
            "Plan symbols " + ln["draw"] + "\n"
            "Priced quantity " + ln["est"] + "\n"
            "Each " + ln["unit"] + "\n"
            "Extension " + ln["amt"]
        )
    return heading(
        "FIELD REVIEW NOTES",
        "Table at",
        "Field notes from the completed construction drawing, with the cost estimate clipped behind it. Regulations review and accuracy review are both outstanding.",
        "Plan symbols are counted on the sheet. Priced quantity is the estimate figure.",
        "BUILDING",
        "DRAWING",
        d,
    ) + "DEVICES\n" + "\n\n".join(blocks) + "\n\nPRICED NOTES\n" + "\n\n".join(lines) + "\n\nMoney foot " + d["total"] + "\nFile tag " + d["tag"] + "\n"


def lay3(d):
    panel_rows = []
    for c in d["circuits"]:
        panel_rows.append(f"{c['id']:<8} {c['br']:<6} {c['cue']:<10} {c['ld']}")
    money_rows = []
    for ln in d["lines"]:
        money_rows.append(ln["item"] + " | " + ln["draw"] + " | " + ln["est"] + " | " + ln["unit"] + " | " + ln["amt"])
    return heading(
        "CAD PLOT STAMP",
        "Plot for",
        "CAD plot of the completed construction drawing. The cost estimate sits under the title block for an accuracy pass and a regulations pass.",
        "Plan count tallies symbols. Estimate quantity is the priced count.",
        "PROJECT",
        "DWG",
        d,
    ) + "MARK     DEVICE COPPER     CONNECTED\n" + "\n".join(panel_rows) + "\n\nDESCRIPTION | PLAN COUNT | ESTIMATE QUANTITY | EACH | EXTENSION\n" + "\n".join(money_rows) + "\nEnd figure " + d["total"] + "\nFile tag " + d["tag"] + "\n"


def lay4(d):
    circs = "\n".join(
        c["id"] + " uses device " + c["br"] + " on copper " + c["cue"] + " with connected amperes " + c["ld"]
        for c in d["circuits"]
    )
    lines = "\n".join(
        ln["item"] + " has plan symbols " + ln["draw"] + " and priced quantity " + ln["est"] + " at each " + ln["unit"] + " with extension " + ln["amt"]
        for ln in d["lines"]
    )
    return heading(
        "REVIEW MINUTES",
        "Room",
        "Minutes attach the completed construction drawing and the cost estimate. The room asked for accuracy of the money and conformity with the electrical regulations.",
        "Plan symbols are the sheet tally. Priced quantity is the estimate tally.",
        "JOB",
        "NUMBER",
        d,
    ) + "From the panel, in sheet order:\n" + circs + "\n\nFrom the priced lines, in sheet order:\n" + lines + "\n\nFinal figure " + d["total"] + "\nFile tag " + d["tag"] + "\n"


def lay5(d):
    panel = "\n".join(
        c["id"] + "; " + c["br"] + "; " + c["cue"] + "; " + c["ld"] for c in d["circuits"]
    )
    money = "\n".join(
        ln["item"] + "; " + ln["draw"] + "; " + ln["est"] + "; " + ln["unit"] + "; " + ln["amt"]
        for ln in d["lines"]
    )
    return heading(
        "SCHEDULE EXPORT",
        "Origin",
        "Export from the completed construction drawing model, plus the cost estimate workbook. Use the export for the regulations check and the accuracy check.",
        "In a priced row the second figure is the plan count and the third figure is the estimate quantity.",
        "JOB",
        "NUMBER",
        d,
    ) + "MARK; DEVICE; COPPER; CONNECTED AMPERES\n" + panel + "\n\nDESCRIPTION; PLAN COUNT; ESTIMATE QUANTITY; EACH; EXTENSION\n" + money + "\nBottom figure " + d["total"] + "\nFile tag " + d["tag"] + "\n"


def lay6(d):
    return lay_pipe(
        d,
        "BLOCK LETTER PACKET",
        "Location",
        "COMPLETED CONSTRUCTION DRAWING AND COST ESTIMATE. REGULATIONS AND ACCURACY BOTH APPLY.",
        "PLAN COUNT IS THE SHEET TALLY. ESTIMATE QUANTITY IS THE PRICED TALLY.",
        "PROJECT",
        "DRAWING",
        "panel",
        "DEVICE | CONNECTED AMPERES | MARK | COPPER",
        ("br", "ld", "id", "cue"),
        "PLAN COUNT | ESTIMATE QUANTITY | DESCRIPTION | EXTENSION | EACH",
        ("draw", "est", "item", "amt", "unit"),
        "Carried figure",
    )


def lay7(d):
    return lay_pipe(
        d,
        "SPLIT REVIEW SET",
        "Area",
        "One portion is the completed construction drawing. The other portion is the cost estimate. Review both for accuracy and for the electrical regulations.",
        "On the priced side, plan count is the sheet tally and estimate quantity is the priced tally.",
        "NAME",
        "SHEET NUMBER",
        "panel",
        "COPPER | MARK | CONNECTED AMPERES | DEVICE",
        ("cue", "id", "ld", "br"),
        "ESTIMATE QUANTITY | PLAN COUNT | EXTENSION | DESCRIPTION | EACH",
        ("est", "draw", "amt", "item", "unit"),
        "Priced foot",
    )


def lay8(d):
    circs = "\n".join(
        "Cloud on mark " + c["id"] + " shows copper " + c["cue"] + " and device " + c["br"] + " at connected amperes " + c["ld"]
        for c in d["circuits"]
    )
    lines = "\n".join(
        "Margin on " + ln["item"] + " shows plan symbols " + ln["draw"] + " and priced quantity " + ln["est"] + " at each " + ln["unit"] + " with extension " + ln["amt"]
        for ln in d["lines"]
    )
    return heading(
        "REDLINE COVER",
        "Bench",
        "Redlines sit on the completed construction drawing. The cost estimate is marked for accuracy. Electrical regulations still govern the conductors.",
        "Plan symbols are counted on the sheet. Priced quantity is what the estimate carries.",
        "PROJECT",
        "DRAWING",
        d,
    ) + circs + "\n\n" + lines + "\n\nWork foot " + d["total"] + "\nFile tag " + d["tag"] + "\n"


def lay9(d):
    return lay_pipe(
        d,
        "BUYING ATTACHMENT",
        "Desk",
        "Buying sheet tied to the completed construction drawing and its cost estimate. Accuracy of the extensions and conformity to the electrical regulations are both in play.",
        "Plan count is the tally from the sheet. Estimate quantity is the buying tally.",
        "PURCHASE FOR",
        "FROM DRAWING",
        "money",
        "MARK | CONNECTED AMPERES | DEVICE | COPPER",
        ("id", "ld", "br", "cue"),
        "DESCRIPTION | EXTENSION | EACH | PLAN COUNT | ESTIMATE QUANTITY",
        ("item", "amt", "unit", "draw", "est"),
        "Book foot",
    )


RENDERERS = (lay0, lay1, lay2, lay3, lay4, lay5, lay6, lay7, lay8, lay9)


def build(i, project, drawing, place):
    style, circuits, lines, total = SCENARIOS[i % len(SCENARIOS)]
    disp_c = []
    fact_c = []
    for cid, br, awg, ld in circuits:
        cue = cue_text(awg, style)
        if cue not in CUES[awg]:
            fail("cue not listed")
        disp_c.append({
            "id": cid,
            "br": int_text(br),
            "cue": cue,
            "ld": load_text(ld),
            "raw_br": br,
            "raw_ld": ld,
        })
        fact_c.append({
            "circuit_id": cid,
            "breaker_amps": as_int(br),
            "wire_awg": awg,
            "load_amps": as_load(ld),
        })
    disp_l = []
    fact_l = []
    for item, draw, est, unit, amt in lines:
        disp_l.append({
            "item": item,
            "draw": int_text(draw),
            "est": int_text(est),
            "unit": money_text(unit),
            "amt": money_text(amt),
            "raw_draw": draw,
            "raw_est": est,
            "raw_unit": unit,
            "raw_amt": amt,
        })
        fact_l.append({
            "item": item,
            "drawing_count": as_int(draw),
            "estimate_qty": as_int(est),
            "unit_cost": as_money(unit),
            "stated_amount": as_money(amt),
        })
    facts = {
        "project_name": project,
        "drawing_number": drawing,
        "circuits": fact_c,
        "estimate_lines": fact_l,
        "stated_total": as_money(total),
    }
    doc = {
        "project": project,
        "drawing": drawing,
        "place": place,
        "tag": tag_for(i),
        "circuits": disp_c,
        "lines": disp_l,
        "total": money_text(total),
    }
    text = RENDERERS[i % len(RENDERERS)](doc).strip()
    audit(text, facts, disp_c, disp_l, total)
    return {
        "id": f"v-m467-{i:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def audit(text, facts, disp_c, disp_l, total_raw):
    low = text.lower()
    for phrase in ("connected load", "grand total", "estimate qty", "takeoff", "breaker "):
        if phrase in low:
            fail("practice layout wording")
    if not stated(text, facts["project_name"]) or not stated(text, facts["drawing_number"]):
        fail("title block not stated")
    if not same_number(total_raw, facts["stated_total"]) or not has_number(text, total_raw):
        fail("printed total not stated")
    if len(disp_c) != len(facts["circuits"]) or len(disp_l) != len(facts["estimate_lines"]):
        fail("row count")
    for disp, fact in zip(disp_c, facts["circuits"]):
        if not stated(text, fact["circuit_id"]) or not stated(text, disp["cue"]):
            fail("circuit text")
        if not same_number(disp["raw_br"], fact["breaker_amps"]) or not has_number(text, disp["raw_br"]):
            fail("device rating")
        if not same_number(disp["raw_ld"], fact["load_amps"]) or not has_number(text, disp["raw_ld"]):
            fail("connected amperes")
        if fact["wire_awg"] not in CUES or disp["cue"] not in CUES[fact["wire_awg"]]:
            fail("wire")
    for disp, fact in zip(disp_l, facts["estimate_lines"]):
        if not stated(text, fact["item"]):
            fail("item")
        pairs = (
            ("raw_draw", "drawing_count"),
            ("raw_est", "estimate_qty"),
            ("raw_unit", "unit_cost"),
            ("raw_amt", "stated_amount"),
        )
        for raw_key, fact_key in pairs:
            if not same_number(disp[raw_key], fact[fact_key]) or not has_number(text, disp[raw_key]):
                fail("priced figure")


def fold_template(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append("0")
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(" ")
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def fold_input(text):
    return " ".join(text.split()).lower()


def check_set(rows):
    ids = set()
    inputs = set()
    templates = {}
    awgs = set()
    for row in rows:
        if row["id"] in ids or not row["id"].startswith("v-"):
            fail("id")
        ids.add(row["id"])
        folded = fold_input(row["input"])
        if folded in inputs:
            fail("duplicate input")
        inputs.add(folded)
        key = fold_template(row["input"])
        templates[key] = templates.get(key, 0) + 1
        for circuit in row["facts"]["circuits"]:
            awgs.add(circuit["wire_awg"])
        if set(row) != {"id", "sample_no", "input", "facts"}:
            fail("keys")
        if row["sample_no"] != SAMPLE_NO:
            fail("sample")
    if len(rows) >= 2:
        if max(templates.values()) > len(rows) // 2:
            fail("template")
        if len(awgs) < 2:
            fail("wire variety")


def rows_for(seed, per_task):
    bag = Bag(seed)
    projects = shuffled(bag, PROJECTS)
    drawings = shuffled(bag, DRAWINGS)
    rows = []
    for i in range(per_task):
        place = PLACES[bag.bits() % len(PLACES)]
        rows.append(build(i, projects[i % len(projects)], drawings[i % len(drawings)], place))
    check_set(rows)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    if args.per_task < 0:
        fail("per-task")
    for row in rows_for(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
