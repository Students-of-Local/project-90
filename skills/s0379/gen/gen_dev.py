import argparse
import hashlib
import json
import sys

TASK_STATEMENT = ("Prepare information regarding design, structure specifications, materials, color, "
                  "equipment, estimated costs, or construction time.")
SAMPLE_NO = 379
TASK_ID = "130"

PROJECTS = ["Harbor Annex Library", "Cedar Ridge Clinic", "Lantern Street School", "Mill Yard Housing",
            "Northgate Transit Hall", "Willow Creek Pavilion", "Quarry Lane Studios", "Summit Court Offices"]
DESIGNS = ["Terraced Courtyard", "Linear Pavilion", "Split-Level Atrium", "Stacked Volumes", "Cantilevered Wing"]
STRUCTURES = ["Steel Frame", "Cross-Laminated Timber", "Reinforced Concrete", "Post-and-Beam Timber", "Masonry Bearing Wall"]
MATERIALS = ["Cross-laminated timber, glass", "Brick, steel, zinc panel", "Precast concrete, glazing",
             "Terracotta, oak, glass", "Corten steel, cast stone"]
COLORS = ["Warm Ochre", "Slate Grey", "Sage Green", "Charcoal Matte", "Ivory Satin"]
EQUIPMENT = ["Rooftop HVAC unit", "Passenger elevator pair", "Geothermal heat pump array", "Backup generator set",
             "Solar inverter package"]
LAYOUTS = ["register", "prose", "packet"]


def draw(seed, n, label, options):
    h = hashlib.sha256(f"{seed}-{n}-{label}".encode()).hexdigest()
    return options[int(h[:8], 16) % len(options)]


def draw_int(seed, n, label, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{label}".encode()).hexdigest()
    return lo + int(h[:12], 16) % (hi - lo + 1)


def fmt_money(v, commas):
    return f"${v:,}" if commas else f"${v}"


def build(seed, n):
    project = draw(seed, n, "proj", PROJECTS)
    design = draw(seed, n, "design", DESIGNS)
    structure = draw(seed, n, "struct", STRUCTURES)
    materials = draw(seed, n, "mat", MATERIALS)
    color = draw(seed, n, "color", COLORS)
    equipment = draw(seed, n, "equip", EQUIPMENT)
    cost = draw_int(seed, n, "cost", 150000, 9000000)
    weeks = draw_int(seed, n, "weeks", 12, 120)
    layout = draw(seed, n, "layout", LAYOUTS)
    commas = draw_int(seed, n, "commas", 0, 1) == 1
    cost_txt = fmt_money(cost, commas)
    cost_alt = f"{cost:,} dollars" if commas else f"{cost} dollars"

    if layout == "register":
        text = (f"Project register, row {n}\n"
                f"Name | {project} | Concept | {design} | Structure | {structure}\n"
                f"Finish schedule: materials {materials}; color {color}; equipment package {equipment}.\n"
                f"Budget line: est. construction cost {cost_txt}; schedule {weeks} weeks total.")
    elif layout == "prose":
        text = (f"Design memo. The team is progressing {project}. The concept is {design} and the structural "
                f"system is {structure}. Primary materials: {materials}. Specified color {color}, with "
                f"equipment {equipment}. Estimated construction cost is {cost_alt}, over {weeks} weeks.")
    else:
        text = (f"Packet item A: specifications sheet for {project}.\n"
                f"Concept name: {design}. Structural system: {structure}.\n"
                f"Item B: finishes list. Materials {materials}; color {color}.\n"
                f"Item C: services and cost summary. Equipment {equipment}. Total estimate {cost_txt}; "
                f"duration {weeks} weeks.")

    facts = {
        "project_name": project,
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
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
