import argparse
import hashlib
import json
import sys

FAMILY = "s0379"
TASK_ID = "130"
SAMPLE_NO = 379

PROJECT_NAMES = [
    "Harbor Annex Library", "Riverside Community Clinic", "Oak Hollow School",
    "Northgate Transit Hall", "Cedar Point Housing", "Lakeview Arts Center",
    "Mill Street Fire Station", "Summit Ridge Offices", "Willow Bend Pavilion",
    "Eastfield Market Hall",
]
DESIGNS = ["Terraced Courtyard", "Linear Bar", "Stepped Atrium", "Pavilion Cluster",
           "Split Volume", "Courtyard Wing"]
STRUCTURES = ["Steel Frame", "Post and Beam", "Reinforced Concrete", "Mass Timber Frame",
              "Load-Bearing Masonry", "Steel Truss"]
MATERIAL_SETS = ["Cross-laminated timber, glass", "Brick, precast concrete",
                 "Weathering steel, glass", "Limestone, cast-in-place concrete",
                 "Zinc panel, cedar cladding", "Glulam beams, terracotta"]
COLORS = ["Warm Ochre", "Slate Grey", "Pale Sage", "Deep Teal", "Off White", "Terracotta Red"]
EQUIPMENT = ["Rooftop HVAC unit", "Geothermal heat pump", "Standby generator",
             "Modular elevator package", "Solar array with inverter", "Chilled water plant"]

COST_PHRASINGS = [
    "Estimated construction cost: ${cost}",
    "Budget estimate (hard cost) is ${cost}",
    "Construction estimate totals ${cost} all in",
]
WEEK_PHRASINGS = [
    "Schedule: {weeks} weeks from notice to proceed to substantial completion",
    "Construction duration estimated at {weeks} weeks",
    "Build time: {weeks} wk total",
]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_money(v, commas):
    return f"{v:,}" if commas else str(v)


def build(seed, n):
    pick = lambda lst, salt: lst[h(seed, n, salt) % len(lst)]
    name = pick(PROJECT_NAMES, "name")
    design = pick(DESIGNS, "design")
    structure = pick(STRUCTURES, "struct")
    materials = pick(MATERIAL_SETS, "mat")
    color = pick(COLORS, "color")
    equipment = pick(EQUIPMENT, "equip")
    cost = 250000 + (h(seed, n, "cost") % 9750000)
    weeks = 8 + (h(seed, n, "weeks") % 110)
    commas = h(seed, n, "commas") % 2 == 0
    name_first = h(seed, n, "namepos") % 2 == 0
    cost_phr = pick(COST_PHRASINGS, "cphr").format(cost=fmt_money(cost, commas))
    week_phr = pick(WEEK_PHRASINGS, "wphr").format(weeks=weeks)

    lines = []
    if name_first:
        lines.append(f"Project sheet: {name}")
        lines.append(f"Design concept: {design}")
    else:
        lines.append(f"Sheet for the project {name}.")
        lines.append(f"Design concept is {design}.")
    lines.append(f"Structural system: {structure}")
    lines.append(f"Primary materials: {materials}")
    lines.append(f"Specified color/finish: {color}")
    lines.append(f"Equipment package: {equipment}")
    lines.append(cost_phr + ".")
    lines.append(week_phr + ".")
    text = "\n".join(lines)

    facts = {
        "project_name": name,
        "design": design,
        "structure": structure,
        "materials": materials,
        "color": color,
        "equipment": equipment,
        "estimated_cost_usd": cost,
        "construction_weeks": weeks,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row, ensure_ascii=False))
    sys.stdout.write("\n".join(out) + ("\n" if out else ""))


if __name__ == "__main__":
    main()
