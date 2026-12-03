import argparse
import hashlib
import json
import sys

SAMPLE_NO = 379

PROJECTS = [
    "Harbor Annex Library",
    "Meadow Ridge Clinic",
    "Cedar Point Transit Hub",
    "Northgate Learning Center",
    "Willow Bend Residence Hall",
    "Stonebridge Fire Station",
    "Fairview Community Pool",
    "Elm Street Courthouse Annex",
    "Granite Hollow Museum",
    "Riverton Bus Depot",
    "Maple Court Senior Center",
    "Aspen Grove Research Wing",
    "Brookfield Water Treatment Office",
    "Summit Pass Visitor Center",
]

DESIGNS = [
    "Terraced Courtyard",
    "Split-Level Atrium",
    "Linear Pavilion",
    "Clustered Wings",
    "Radial Spine",
    "Stacked Terraces",
    "Folded Plate",
    "Courtyard Ring",
    "Bar-and-Pavilion",
    "Zoned Atrium",
]

STRUCTURES = [
    "Steel Frame",
    "Reinforced Concrete",
    "Glulam Frame",
    "Masonry Bearing Wall",
    "Post-Tensioned Concrete",
    "Cross-Laminated Timber Frame",
    "Steel Truss",
    "Precast Concrete Frame",
]

MATERIALS = [
    "Cross-laminated timber, glass",
    "Brick, steel, aluminum",
    "Concrete, glass, zinc",
    "Limestone, copper, oak",
    "Steel, glass, terrazzo",
    "Timber, brick, slate",
]

COLORS = [
    "Warm Ochre",
    "Slate Gray",
    "Forest Green",
    "Chalk White",
    "Terracotta Red",
    "Sand Beige",
    "Deep Indigo",
    "Muted Sage",
]

EQUIPMENT = [
    "Rooftop HVAC unit",
    "Ground-source heat pump",
    "Variable refrigerant flow system",
    "Radiant floor system",
    "Air-cooled chiller",
    "Dedicated outdoor air system",
]

COSTS = [
    2330000,
    4150000,
    1875000,
    6200000,
    3480000,
    5120000,
    2760000,
    7340000,
    1990000,
    4890000,
    3050000,
    5670000,
]

WEEKS = [48, 62, 35, 74, 52, 90, 41, 66, 28, 58, 45, 81]

TEMPLATES = [
    "Design narrative for the {project}. The scheme on the table is the {design} concept, carried by a {structure}. We are proposing {materials} as the primary material list, with exposed surfaces held to {color}. The equipment package is a {equipment}. At this stage the opinion of probable construction cost is {cost}, and we are programming {weeks} on site.",
    "Minutes, concept design workshop. Attendees reviewed options for the {project} and settled on {design} as the organizing idea. The structure will be {structure}. Materials were narrowed to {materials}. Finish direction is {color}. For equipment the team carried forward the {equipment}. The cost target discussed was {cost}, and the superintendent noted the build should run {weeks}.",
    "Response to Section 3, Technical Approach. For the {project}, our team brings a {design} planning approach. The load path is resolved through a {structure}. We will source {materials}, finished in {color}. Building systems will use a {equipment}. Our current construction estimate is {cost}, delivered across {weeks}.",
    "Transmittal to the owner's representative. Enclosed is the updated basis of design for the {project}. The concept remains {design}. The structural system of record is {structure}. Specified materials are {materials}; the palette is {color}. The mechanical scope is a {equipment}. Reconciled cost is {cost}, with a construction duration of {weeks}.",
    "Project kickoff note. We are mobilizing for the {project}. Design direction locked: {design}. The building goes up on a {structure}. Procurement will focus on {materials} and a {color} finish. The equipment list leads with a {equipment}. Budget authority is {cost}, and the master schedule carries {weeks}.",
    "Excerpt, schematic design report. The {project} is organized around {design}. A {structure} spans the main volume. The material basis is {materials}, with a {color} finish throughout. Servicing is by a {equipment}. The cost model returns {cost}, and the delivery model assumes {weeks}.",
    "Value engineering review. Origin: {project}. We tested the {design} layout against alternatives and retained it. The {structure} was confirmed. Substitutions were considered for {materials}, but the base spec holds, as does {color}. The {equipment} remains in scope. Net estimate after review is {cost}. Duration is unchanged at {weeks}.",
    "Statement of design intent. The {project} expresses {design}. Gravity and lateral loads resolve in a {structure}. The palette pairs {materials} with {color}. Environmental comfort is delivered by a {equipment}. The funded estimate is {cost}, and {weeks} are allowed for the works.",
    "Owner's project requirements, extract. Facility: {project}. The selected concept is {design}. Structural criteria specify {structure}. Finishes call for {materials} in {color}. The required equipment package is a {equipment}. The approved budget line is {cost}, and the required completion window is {weeks}.",
    "Note to file from the client call. They are excited about the {project}. We confirmed {design} as the way forward. The engineer is designing to {structure}. The client wants {materials} and loves the {color} option. Equipment is set as a {equipment}. They have set aside {cost}, and they are planning for {weeks} of construction.",
]


def digest(seed, n):
    return hashlib.sha256(("%s-%s" % (seed, n)).encode()).digest()


def pick(seq, d, off):
    return seq[int.from_bytes(d[off:off + 4], "big") % len(seq)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()
    seed = args.seed
    n = args.per_task

    seen = set()
    out = sys.stdout
    for i in range(n):
        d = digest(seed, i)
        facts = {
            "project_name": pick(PROJECTS, d, 0),
            "design": pick(DESIGNS, d, 4),
            "structure": pick(STRUCTURES, d, 8),
            "materials": pick(MATERIALS, d, 12),
            "color": pick(COLORS, d, 16),
            "equipment": pick(EQUIPMENT, d, 20),
            "estimated_cost_usd": pick(COSTS, d, 24),
            "construction_weeks": pick(WEEKS, d, 28),
        }
        fields = {
            "project": facts["project_name"],
            "design": facts["design"],
            "structure": facts["structure"],
            "materials": facts["materials"],
            "color": facts["color"],
            "equipment": facts["equipment"],
            "cost": "${:,}".format(facts["estimated_cost_usd"]),
            "weeks": "%d weeks" % facts["construction_weeks"],
        }
        text = TEMPLATES[i % len(TEMPLATES)].format(**fields)
        base = text
        k = 0
        while text in seen:
            k += 1
            text = base + " (rev %d)" % k
        seen.add(text)
        rid = "v-%d-%02d-%s" % (SAMPLE_NO, i, digest(seed, 1000 + i).hex()[:6])
        row = {"id": rid, "sample_no": SAMPLE_NO, "input": text, "facts": facts}
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
