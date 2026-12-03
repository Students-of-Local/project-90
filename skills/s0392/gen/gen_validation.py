import argparse
import hashlib
import json
import sys

SAMPLE_NO = 392

SIDES = ["North", "South", "East", "West", "Upper", "Lower"]
PLACES = [
    "Cedar", "Maple", "Quarry", "Lantern", "Redbud", "Millrace", "Stonegate",
    "Fairview", "Copper", "Prairie", "Oakmont", "Westline", "Pinehurst", "Granite",
    "Brookfield", "Hearth", "Lowell", "Summit", "Elmwood", "Cinder", "Ashland",
    "Ironwood", "Clearwater", "Northfield",
]
USES = [
    "Pump Station", "Maintenance Shop", "Bus Barn", "Water Plant", "Library Wing",
    "Fire Station", "Cold Storage", "Vehicle Bay", "Operations Building",
    "Classroom Wing", "Salt Shed", "Well House", "Equipment Shed", "Training Annex",
    "Service Garage", "Records Vault", "Crew Quarters",
]
ELEMENTS = ["footing", "slab", "wall", "grade_beam"]
MIXES = ["3000", "3500", "4000", "4500"]
COUNTS = [1, 2, 4, 8, 3, 5, 6, 2, 7, 3]
INCHES = [0, 2, 3, 4, 6, 8, 9, 10, 11]
GRIDS = list("ABCDEFGHJKLMNPQR")
ORDERS = [
    ("mark", "element", "quantity", "length", "width", "depth"),
    ("element", "mark", "depth", "width", "length", "quantity"),
    ("quantity", "length", "width", "depth", "element", "mark"),
    ("depth", "length", "width", "quantity", "mark", "element"),
    ("width", "depth", "length", "mark", "element", "quantity"),
    ("length", "depth", "quantity", "width", "element", "mark"),
    ("mark", "depth", "quantity", "width", "length", "element"),
    ("element", "quantity", "width", "length", "depth", "mark"),
    ("quantity", "element", "mark", "depth", "length", "width"),
    ("width", "mark", "length", "element", "depth", "quantity"),
]


def byte_source(seed, n):
    material = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    while True:
        for piece in material:
            yield piece
        material = hashlib.sha256(material).digest()


class Draw:
    def __init__(self, seed, n):
        self._stream = byte_source(seed, n)

    def uint(self):
        raw = bytes(next(self._stream) for _ in range(4))
        return int.from_bytes(raw, "big")

    def pick(self, options):
        return options[self.uint() % len(options)]

    def span(self, lo, hi):
        return lo + self.uint() % (hi - lo + 1)


def waste_text(value):
    if isinstance(value, float):
        return f"{value:.1f}"
    return str(value)


def choose_waste(i, draw):
    if i % 2 == 0:
        value = draw.pick([2.5, 5.5, 7.5, 10.5, 12.5])
    else:
        value = draw.pick([2, 3, 4, 5, 6, 7, 8, 10, 12, 15])
    if i == 5:
        return 0
    return value


def element_cue(element, i):
    if element == "footing":
        return "FTG" if i % 2 else "footing"
    if element == "grade_beam":
        return "grade beam"
    return element


def build_facts(seed, i):
    draw = Draw(seed, i)
    project = f"{draw.pick(SIDES)} {draw.pick(PLACES)} {draw.pick(USES)}"
    waste = choose_waste(i, draw)
    count = COUNTS[i % len(COUNTS)]
    serial = {"F": 0, "S": 0, "W": 0, "GB": 0}
    prefix = {"footing": "F", "slab": "S", "wall": "W", "grade_beam": "GB"}
    members = []
    for j in range(count):
        element = ELEMENTS[(i + j) % 4]
        mix = MIXES[(i * 3 + j) % 4]
        pre = prefix[element]
        serial[pre] += 1
        mark = f"{pre}{serial[pre]}"
        if element == "footing":
            length_ft = draw.span(3, 12)
            width_ft = draw.span(2, 8)
            depth_in = draw.pick([10, 12, 14, 16, 18, 24])
            quantity = draw.span(1, 8)
            length_inch = 0 if i == 0 else draw.pick(INCHES)
            width_inch = 0 if i == 0 else draw.pick(INCHES)
        elif element == "slab":
            length_ft = draw.span(16, 72)
            width_ft = draw.span(10, 40)
            depth_in = draw.pick([4, 5, 6, 8])
            quantity = draw.pick([1, 1, 1, 2])
            length_inch = draw.pick(INCHES)
            width_inch = draw.pick(INCHES)
        elif element == "wall":
            length_ft = draw.span(8, 48)
            depth_in = draw.pick([48, 60, 72, 84, 96, 108, 120, 144])
            quantity = draw.span(1, 5)
            length_inch = draw.pick(INCHES)
            if (i + j) % 2 == 0:
                width_ft = 0
                width_inch = draw.pick([6, 8, 10, 12])
            else:
                width_ft = 1
                width_inch = draw.pick([0, 2, 4, 6, 8])
        else:
            length_ft = draw.span(10, 42)
            width_ft = draw.pick([1, 1, 2])
            depth_in = draw.pick([16, 18, 20, 24, 30, 36])
            quantity = draw.span(1, 6)
            length_inch = draw.pick(INCHES)
            width_inch = draw.pick(INCHES)
        members.append({
            "mark": mark,
            "element": element,
            "quantity": quantity,
            "length_ft": length_ft,
            "length_inch": length_inch,
            "width_ft": width_ft,
            "width_inch": width_inch,
            "depth_in": depth_in,
            "mix_psi": mix,
        })
    return {"project": project, "waste_pct": waste, "members": members}


VOICES = [
    {
        "banner": "TRANSMITTAL FROM THE STRUCTURAL DESK",
        "intro": "Read the foundation blueprint and read the structural specification, then review both documents. Determine the dimensions of each structure and the concrete material requirements from this issue only.",
        "plan": "BLUEPRINT SHEET SA, foundation plan. Member lines are in drawing order. Length and width are the plan dimensions. Depth is the vertical dimension.",
        "spec": "STRUCTURAL SPECIFICATION, cast in place concrete. Review this section for material requirements. Strength lines follow the same drawing order.",
        "note": "Curing compound is supplied with the concrete. Formwork stays until the specification allows stripping.",
        "closer": "No other concrete members are shown on this issue.",
        "prefix": "Callout near grid {grid}: ",
        "join": "; ",
        "style": 0,
        "waste_word": False,
    },
    {
        "banner": "SPECIFICATION-FORWARD REVIEW PACKET",
        "intro": "This packet is the project blueprint plus the structural specification. Review the plan for dimensions of the system and review the specification for material requirements.",
        "plan": "BLUEPRINT SHEET SB. The plan was read after the specification. Dimensions below were copied from the foundation plan in drawing order.",
        "spec": "STRUCTURAL SPECIFICATION opens this packet. Material requirements are the strength for each mark and the waste allowance in the general notes.",
        "note": "Reinforcement chairs are required under the top mat. Anchor bolts are by others.",
        "closer": "Struck revisions from the prior issue are omitted here.",
        "prefix": "Plan cloud {grid}: ",
        "join": " | ",
        "style": 1,
        "waste_word": True,
    },
    {
        "banner": "GRID REGISTER FOR THE FOUNDATION PLAN",
        "intro": "Field copy for the technician: the blueprint sheets and the structural specification. Read each, review the marks, and determine dimensions and material requirements before the pour.",
        "plan": "BLUEPRINT SHEET SC, partial foundation plan. Walk the grids in drawing order when reading dimensions of the structure.",
        "spec": "STRUCTURAL SPECIFICATION excerpt clipped to this register. Use it for material requirements only.",
        "note": "The vapor retarder is on the architectural sheet and is not a concrete member.",
        "closer": "Quantities repeat identical marks; do not invent extra marks.",
        "prefix": "Grid {grid} register: ",
        "join": "; ",
        "style": 2,
        "waste_word": False,
    },
    {
        "banner": "ADDENDUM TO THE STRUCTURAL SET",
        "intro": "Addendum issue. The blueprint and the structural specification replace the prior notes. Read them, review the schedule, and determine the structure dimensions and the material requirements.",
        "plan": "BLUEPRINT SHEET SD issued with this addendum. The foundation plan dimensions below govern.",
        "spec": "STRUCTURAL SPECIFICATION changes are limited to the strength list and the waste note in this addendum.",
        "note": "Hot weather placement rules remain in the full specification and do not change these sizes.",
        "closer": "This addendum is the complete concrete list for the issue.",
        "prefix": "Addendum member at grid {grid}: ",
        "join": " / ",
        "style": 0,
        "waste_word": True,
    },
    {
        "banner": "FIELD BLUEPRINT REVIEW WORKSHEET",
        "intro": "Worksheet for the structural technician. Source documents are the project blueprint and the structural specification. Determine dimensions of the structure and the material requirements after you review both.",
        "plan": "BLUEPRINT SHEET SE, worksheet copy of the foundation plan. Do not scale the sheet; use the written dimensions.",
        "spec": "STRUCTURAL SPECIFICATION checklist. Material requirements are recorded beside the plan, not instead of it.",
        "note": "Cylinder breaks are arranged by the testing agency for every strength on the list.",
        "closer": "Blank rows on the printed form were left unused.",
        "prefix": "Worksheet line, grid {grid}: ",
        "join": "; ",
        "style": 1,
        "waste_word": False,
    },
    {
        "banner": "PRE-BID BLUEPRINT AND SPECIFICATION SET",
        "intro": "Pre-bid set. Read the blueprint. Read the structural specification. Review dimensions of the system and review material requirements, including waste and specified strength.",
        "plan": "BLUEPRINT SHEET SF shown at the pre-bid walk. Member dimensions are in drawing order.",
        "spec": "STRUCTURAL SPECIFICATION page carried to the walk. The waste note is a general note, not a member size.",
        "note": "Superseded clouds are blank on this issue. Finishes are architectural.",
        "closer": "Estimators shall take off only the members written here.",
        "prefix": "Walkdown item grid {grid}: ",
        "join": " || ",
        "style": 2,
        "waste_word": True,
    },
    {
        "banner": "SHOP DRAWING STAMP SHEET",
        "intro": "Shop check packet. The blueprint gives the dimensions of the structure. The structural specification gives the material requirements. Read and review both before fabricating forms.",
        "plan": "BLUEPRINT SHEET SG, stamp copy. Formwork sizes come from these plan dimensions in drawing order.",
        "spec": "STRUCTURAL SPECIFICATION stamp. Mix requirements are checked against each plan mark.",
        "note": "Form oil must be compatible with the specified finish. No substitute member is approved.",
        "closer": "Return the stamp set with the takeoff.",
        "prefix": "Stamp callout {grid}: ",
        "join": "; ",
        "style": 0,
        "waste_word": False,
    },
    {
        "banner": "SHEET INDEX WITH PLAN NOTES",
        "intro": "Sheet index packet. Start with the blueprint, then the structural specification. Review every member. Determine dimensions and material requirements in drawing order.",
        "plan": "BLUEPRINT SHEET SH is the only foundation plan in this index. Notes below were read from that sheet.",
        "spec": "STRUCTURAL SPECIFICATION section filed behind the index. It holds the material requirements.",
        "note": "Placement is continuous between construction joints that are drawn but not scheduled as separate members.",
        "closer": "Index lines for architectural sheets were removed from this extract.",
        "prefix": "Index note grid {grid}: ",
        "join": " ~ ",
        "style": 1,
        "waste_word": True,
    },
    {
        "banner": "COORDINATION NOTE FOR ESTIMATING",
        "intro": "Coordination note. Estimators shall read the blueprint and the structural specification, review them against each other, and determine the dimensions of the system and the concrete material requirements.",
        "plan": "BLUEPRINT SHEET SJ coordination print. Dimensions of the system are the member sizes below, in drawing order.",
        "spec": "STRUCTURAL SPECIFICATION coordination excerpt. Material requirements stay on this side of the note.",
        "note": "A superseded scheme was crossed out on the paper copy and is not rewritten here.",
        "closer": "Do not borrow quantities from another project.",
        "prefix": "Coordination item {grid}: ",
        "join": "; ",
        "style": 2,
        "waste_word": False,
    },
    {
        "banner": "QUANTITY TAKEOFF REGISTER",
        "intro": "Takeoff register cover. The blueprint and the structural specification are the only sources. Read both, review both, and determine dimensions and material requirements.",
        "plan": "BLUEPRINT SHEET SK bound at the front of the register. The schedule follows drawing order.",
        "spec": "STRUCTURAL SPECIFICATION bound at the back. Waste and strength are material requirements.",
        "note": "The register does not include excavated earth or reinforcing steel weights.",
        "closer": "Each line is one scheduled concrete member.",
        "prefix": "Register entry grid {grid}: ",
        "join": " ;; ",
        "style": 0,
        "waste_word": True,
    },
]


def plan_phrase(ft, inch, style):
    if style == 0:
        return f"{ft} ft {inch} in"
    if style == 1:
        return f"{ft} feet {inch} inches"
    return f"{ft}' {inch} in"


def depth_phrase(depth, style):
    if style == 1:
        return f"{depth} inches"
    return f"{depth} in"


def member_parts(member, cue, style, order):
    fields = {
        "mark": f"mark {member['mark']}",
        "element": f"element {cue}",
        "quantity": f"quantity, {member['quantity']}",
        "length": f"length, {plan_phrase(member['length_ft'], member['length_inch'], style)}",
        "width": f"width, {plan_phrase(member['width_ft'], member['width_inch'], style)}",
        "depth": f"depth, {depth_phrase(member['depth_in'], style)}",
    }
    return [fields[key] for key in order]


def render(i, facts):
    voice = VOICES[i % len(VOICES)]
    order = ORDERS[i % len(ORDERS)]
    plan_lines = []
    spec_lines = []
    for j, member in enumerate(facts["members"]):
        cue = element_cue(member["element"], i)
        parts = member_parts(member, cue, voice["style"], order)
        plan_lines.append(voice["prefix"].format(grid=GRIDS[j]) + voice["join"].join(parts) + ".")
        spec_lines.append(f"Strength line: mark {member['mark']} uses {member['mix_psi']} psi.")
    waste = waste_text(facts["waste_pct"])
    if voice["waste_word"]:
        waste_line = f"General note. Concrete waste allowance, {waste} percent, is added above the neat volume when the material is ordered."
    else:
        waste_line = f"General note. Concrete waste allowance, {waste}%, is added above the neat volume when the material is ordered."
    spec_first = i % 2 == 1
    plan_block = "\n".join([voice["plan"], *plan_lines])
    spec_block = "\n".join([voice["spec"], waste_line, *spec_lines])
    body = [voice["banner"], f"Project title: {facts['project']}", voice["intro"], voice["note"]]
    if spec_first:
        body.extend([spec_block, plan_block])
    else:
        body.extend([plan_block, spec_block])
    body.append(voice["closer"])
    body.append(f"End of extract for {facts['project']}.")
    return "\n".join(body)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for i in range(args.per_task):
        facts = build_facts(args.seed, i)
        row = {
            "id": f"v-t1464-{i:02d}",
            "sample_no": SAMPLE_NO,
            "input": render(i, facts),
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
