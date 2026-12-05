#!/usr/bin/env python3
"""Development case generator for family s1202.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
Inputs are realistic receiving reports, shipping manifests and production logs
(documents with several material lines), with every needed fact stated in the
document. No expected answers are emitted.
"""
import argparse
import hashlib
import json
import sys

TASK_ID = "11380"
SAMPLE_NO = 1202

PARTIES = [
    "Harbor Supply Co", "Northwind Metals", "Riverbend Plastics", "Summit Fasteners",
    "Lakeside Packaging", "Granite Components", "Bayview Textiles", "Ironvale Castings",
    "Cedar Point Logistics", "Maple Ridge Foods",
]
LINE_NAMES = ["Line 3 Extrusion", "Line 1 Molding", "Cell B Assembly", "Press Shop 2"]
ITEMS = [
    ("FS-2210", "Hex bolt M10 x 40"),
    ("RM-0417", "Steel coil 2mm"),
    ("PK-0093", "Carton 12x12"),
    ("AL-6063", "Aluminum extrusion 40mm"),
    ("PK-0210", "Shrink wrap roll"),
    ("CP-1180", "Control bracket assembly"),
    ("RM-0932", "Nylon resin pellets"),
    ("FG-3305", "Pump housing finished"),
    ("CP-0724", "Gear shaft 18T"),
    ("PK-0444", "Pallet strap 19mm"),
]
MATERIAL_CUES = {
    "raw_material": "raw material",
    "component": "component",
    "finished_goods": "finished goods",
    "packaging": "packaging",
}
GRADE_CUES = {"grade_a": "Grade A", "grade_b": "Grade B", "grade_c": "Grade C"}
RECORD_CUES = {
    "receiving": ("Receiving Report", "received at dock"),
    "shipping": ("Shipping Manifest", "shipped to"),
    "production": ("Production Log", "produced on line"),
}
UNIT_CUES = {"kg": "kg", "lb": "lb"}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_int(v, commas):
    return f"{v:,}" if commas and v >= 1000 else str(v)


def fmt_num(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s else "0"


def build_line(seed, n, idx, record_type, weight_unit, material, grade, commas):
    code, desc = ITEMS[h(seed, n, f"item{idx}") % len(ITEMS)]
    counted = 20 + h(seed, n, f"cnt{idx}") % 1800
    if h(seed, n, f"rej{idx}") % 4 == 0:
        rejected = 0
    elif h(seed, n, f"rej2{idx}") % 7 == 0:
        rejected = counted
    else:
        rejected = h(seed, n, f"rej3{idx}") % max(1, counted // 4)
    uw_base = 0.02 + (h(seed, n, f"uw{idx}") % 4000) / 100.0
    unit_weight = round(uw_base if weight_unit == "kg" else uw_base * 2.2046, 2)
    unit_value = round(0.1 + (h(seed, n, f"uv{idx}") % 30000) / 100.0, 2)
    spec_min = round(1 + (h(seed, n, f"smin{idx}") % 900) / 10.0, 1)
    spec_max = round(spec_min + 0.5 + (h(seed, n, f"span{idx}") % 80) / 10.0, 1)
    mode = h(seed, n, f"tr{idx}") % 5
    if mode == 0:
        reading = round(spec_min - 0.4 - (h(seed, n, f"d{idx}") % 10) / 10.0, 1)
    elif mode == 1:
        reading = round(spec_max + 0.3 + (h(seed, n, f"e{idx}") % 10) / 10.0, 1)
    elif mode == 2:
        reading = spec_min
    elif mode == 3:
        reading = spec_max
    else:
        reading = round((spec_min + spec_max) / 2, 1)
    return {
        "item_code": code,
        "description": desc,
        "material_type": material,
        "quantity_counted": counted,
        "quantity_rejected": rejected,
        "unit_weight": unit_weight,
        "unit_value": unit_value,
        "quality_grade": grade,
        "test_reading": reading,
        "spec_min": spec_min,
        "spec_max": spec_max,
    }


def build_facts(seed, n):
    record_type = pick(["receiving", "shipping", "production"], seed, n, "rt")
    weight_unit = pick(["kg", "lb"], seed, n, "wu")
    nlines = 2 + h(seed, n, "nl") % 4
    materials = ["raw_material", "component", "finished_goods", "packaging"]
    grades = ["grade_a", "grade_b", "grade_c"]
    lines = []
    for i in range(nlines):
        lines.append(build_line(
            seed, n, i, record_type, weight_unit,
            materials[(h(seed, n, f"m{i}") + i) % 4],
            grades[h(seed, n, f"g{i}") % 3], commas=(n % 2 == 0)))
    if record_type == "receiving":
        party = pick(PARTIES, seed, n, "p")
        prefix = "RR"
    elif record_type == "shipping":
        party = pick(PARTIES, seed, n, "p")
        prefix = "SM"
    else:
        party = pick(LINE_NAMES, seed, n, "p")
        prefix = "PR"
    docno = f"{prefix}-{1000 + h(seed, n, 'doc') % 89000}"
    return {
        "record_type": record_type,
        "document_number": docno,
        "party": party,
        "weight_unit": weight_unit,
        "lines": lines,
    }


def render_line_prose(line, facts, n, seed, idx, commas):
    cnt = fmt_int(line["quantity_counted"], commas)
    rej = fmt_int(line["quantity_rejected"], commas)
    unit = facts["weight_unit"]
    mat = MATERIAL_CUES[line["material_type"]]
    grade = GRADE_CUES[line["quality_grade"]]
    uv = fmt_num(line["unit_value"])
    uw = fmt_num(line["unit_weight"])
    tr = fmt_num(line["test_reading"])
    smin = fmt_num(line["spec_min"])
    smax = fmt_num(line["spec_max"])
    style = h(seed, n, f"style{idx}") % 3
    if style == 0:
        return (f"{line['description']} ({line['item_code']}), {mat}: {cnt} units counted, "
                f"{rej} rejected; each unit weighs {uw} {UNIT_CUES[unit]} and is valued at "
                f"${uv}. Inspection graded it {grade}. Test reading {tr}, spec {smin} to {smax}.")
    if style == 1:
        return (f"Line {idx + 1}: code {line['item_code']} {line['description']}; "
                f"type {mat}; qty {cnt} counted, {rej} rejected; unit wt {uw} {UNIT_CUES[unit]}; "
                f"unit value ${uv}; {grade}; test {tr} (limits {smin}-{smax}).")
    return (f"We took in {cnt} pieces of {line['description']} ({line['item_code']}), a {mat}. "
            f"Of these {rej} were turned away. Each piece is {uw} {UNIT_CUES[unit]} at ${uv}, "
            f"graded {grade}, with a reading of {tr} against a {smin}-{smax} spec.")


def render_register(facts, n, seed, commas):
    rt_title, rt_cue = RECORD_CUES[facts["record_type"]]
    unit = facts["weight_unit"]
    head = (f"{rt_title} {facts['document_number']}\n"
            f"Party: {facts['party']}\nWeight unit: {UNIT_CUES[unit]}\n"
            f"Record: {facts['record_type']} ({rt_cue})\n")
    rows = ["Item | Description | Type | Counted | Rejected | Unit wt | Unit $ | Grade | Test | Spec"]
    for line in facts["lines"]:
        rows.append(" | ".join([
            line["item_code"], line["description"], MATERIAL_CUES[line["material_type"]],
            fmt_int(line["quantity_counted"], commas), fmt_int(line["quantity_rejected"], commas),
            fmt_num(line["unit_weight"]), fmt_num(line["unit_value"]),
            GRADE_CUES[line["quality_grade"]], fmt_num(line["test_reading"]),
            f"{fmt_num(line['spec_min'])}-{fmt_num(line['spec_max'])}"]))
    return head + "\n".join(rows) + "\n"


def render_prose(facts, n, seed, commas):
    rt_title, rt_cue = RECORD_CUES[facts["record_type"]]
    parts = [f"{facts['party']} {rt_cue} on file {facts['document_number']} ({rt_title})."]
    for i, line in enumerate(facts["lines"]):
        parts.append(render_line_prose(line, facts, n, seed, i, commas))
    parts.append(f"Weights are in {UNIT_CUES[facts['weight_unit']]}.")
    return " ".join(parts) + "\n"


def render_packet(facts, n, seed, commas):
    rt_title, rt_cue = RECORD_CUES[facts["record_type"]]
    unit = facts["weight_unit"]
    out = [f"--- Cover sheet ---\n{rt_title} no. {facts['document_number']}\nName: {facts['party']}\n"
           f"Status: {rt_cue}\n"]
    out.append("--- Line detail ---")
    for i, line in enumerate(facts["lines"]):
        out.append(f"Entry {i + 1}")
        out.append(f"Code: {line['item_code']}")
        out.append(f"Desc: {line['description']}")
        out.append(f"Category: {MATERIAL_CUES[line['material_type']]}")
        out.append(f"Count {fmt_int(line['quantity_counted'], commas)} ; reject {fmt_int(line['quantity_rejected'], commas)}")
        out.append(f"Weight per unit {fmt_num(line['unit_weight'])} {UNIT_CUES[unit]}; value per unit ${fmt_num(line['unit_value'])}")
        out.append(f"Inspection: {GRADE_CUES[line['quality_grade']]}")
        out.append(f"Lab reading {fmt_num(line['test_reading'])} (spec {fmt_num(line['spec_min'])} to {fmt_num(line['spec_max'])})")
    return "\n".join(out) + "\n"


def render(facts, n, seed):
    layout = h(seed, n, "layout") % 3
    commas = (n % 2 == 0)
    if layout == 0:
        return render_register(facts, n, seed, commas)
    if layout == 1:
        return render_prose(facts, n, seed, commas)
    return render_packet(facts, n, seed, commas)


def make_rows(seed, per_task):
    rows = []
    for n in range(per_task):
        facts = build_facts(seed, n)
        text = render(facts, n, seed)
        rows.append({
            "id": f"d-s{seed}-t{TASK_ID}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in make_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
