import argparse
import hashlib
import json
import sys

PROJECTS = [
    "Northgate Substation",
    "Cedar Hollow Pump Station",
    "Maple Ridge Warehouse",
    "Harbor Point Office",
    "Stonebridge Clinic",
    "Willow Creek Depot",
    "Fairview Annex",
    "Lakeshore Workshop",
    "Pinecrest Garage",
    "Brookfield Lab",
]

STANDARDS = ["NEC-2020", "NEC-2017", "IEC-60364", "local-code"]

CUES = {
    "NEC-2020": ["NEC 2020", "NEC-2020"],
    "NEC-2017": ["NEC 2017", "NEC-2017"],
    "IEC-60364": ["IEC 60364", "IEC-60364"],
    "local-code": ["local code", "local amendments"],
}

ITEMS = [
    "Conduit",
    "Panelboard",
    "Wire",
    "Receptacles",
    "Lighting fixtures",
    "Grounding bus",
    "Transformer",
    "Switchgear",
]

TEMPLATES = [
    "Project {project} is governed by {standard}. The drawing set has {total} sheets, of which {nonconf} fail. Estimate lines: {lines}. Stated total: {totalcost}.",
    "For {project}, the governing standard is {standard}. There are {total} sheets in the set; {nonconf} are nonconforming. Cost estimate: {lines}. The estimate states a total of {totalcost}.",
    "{project}: standard {standard}; sheets total {total}; nonconforming sheets {nonconf}. Estimate line items: {lines}. Stated estimate total {totalcost}.",
    "Review record for {project}. Applicable standard: {standard}. Sheet count: {total}. Failing sheets: {nonconf}. Lines: {lines}. Total on estimate: {totalcost}.",
    "The set for {project} contains {total} sheets under {standard}, with {nonconf} sheets that fail. Estimate entries: {lines}. Stated total: {totalcost}.",
    "{project} construction documents use {standard}. Total sheets {total}; sheets not conforming {nonconf}. Estimate lines are {lines}. The stated total is {totalcost}.",
    "Document check: {project}. Standard {standard}. Sheets {total}. Nonconforming {nonconf}. Estimate: {lines}. Stated total {totalcost}.",
    "Project {project} has {total} drawing sheets reviewed against {standard}; {nonconf} sheets are nonconforming. Estimate lines: {lines}. Stated total: {totalcost}.",
    "For the {project} package, {standard} applies. The set includes {total} sheets, and {nonconf} sheets fail. Cost lines: {lines}. Estimate total stated: {totalcost}.",
    "{project} - standard: {standard}; total sheets: {total}; nonconforming sheets: {nonconf}. Estimate lines: {lines}. Stated total: {totalcost}.",
]

def format_lines(lines):
    return ", ".join(
        f"{line['item']}, {line['quantity']} units at ${line['unit_cost']:.2f}"
        for line in lines
    )

def make_row(seed, i):
    digest = hashlib.sha256(f"{seed}-{i}".encode()).digest()
    project = PROJECTS[digest[0] % len(PROJECTS)]
    standard = STANDARDS[(digest[1] + i) % len(STANDARDS)]
    total = 18 + digest[2] % 23
    nonconf = digest[3] % (total + 1)
    count = 2 + digest[4] % 2
    start = digest[5] % len(ITEMS)
    lines = []
    for j in range(count):
        item = ITEMS[(start + j) % len(ITEMS)]
        quantity = 1 + digest[6 + j] % 20
        unit_cost = round((digest[7 + j] % 50000) / 100.0 + 0.5, 2)
        lines.append({"item": item, "quantity": quantity, "unit_cost": unit_cost})
    stated_total = round(sum(line["quantity"] * line["unit_cost"] for line in lines), 2)
    facts = {
        "project_name": project,
        "standard": standard,
        "sheets_total": total,
        "sheets_nonconforming": nonconf,
        "estimate_lines": lines,
        "stated_total": stated_total,
    }
    cue = CUES[standard][digest[8] % len(CUES[standard])]
    text = TEMPLATES[i % len(TEMPLATES)].format(
        project=project,
        standard=cue,
        total=total,
        nonconf=nonconf,
        lines=format_lines(lines),
        totalcost=f"{stated_total:.2f}",
    )
    return {
        "id": f"v-467-{i:02d}",
        "sample_no": 467,
        "input": text,
        "facts": facts,
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        row = make_row(args.seed, i)
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")

if __name__ == "__main__":
    main()
