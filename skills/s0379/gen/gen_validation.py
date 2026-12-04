import argparse
import hashlib
import json
import sys

NL = chr(10)


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def shuffled(seed, salt, items):
    keyed = []
    for i, item in enumerate(items):
        keyed.append((digest(seed, salt + i), i, item))
    keyed.sort()
    return [item for _, _, item in keyed]


RECORDS = [
    {
        "project_name": "Harbor Annex",
        "design_summary": "Two-storey civic block with a curved glass front",
        "structure_spec": "Steel moment frame",
        "color_scheme": "Slate grey with white trim",
    },
    {
        "project_name": "Maple Street Clinic",
        "design_summary": "Single-storey clinic wrapped around a planted court",
        "structure_spec": "Load-bearing masonry",
        "color_scheme": "Warm white and oak stain",
    },
    {
        "project_name": "North Yard Boathouse",
        "design_summary": "Timber boat store opening onto a service apron",
        "structure_spec": "Glulam post and beam",
        "color_scheme": "Charcoal metal and terracotta panels",
    },
    {
        "project_name": "Cedar Library Wing",
        "design_summary": "Reading room addition set behind a pierced screen",
        "structure_spec": "Reinforced concrete frame",
        "color_scheme": "Pale brick and bronze frames",
    },
    {
        "project_name": "River Gate Pavilion",
        "design_summary": "Open public shelter under a metal canopy",
        "structure_spec": "Light-gauge steel bearing walls",
        "color_scheme": "Deep green roof and cream walls",
    },
    {
        "project_name": "Oak Court Schoolhouse",
        "design_summary": "Classroom bar with a clerestory over the corridor",
        "structure_spec": "Mass timber on concrete piers",
        "color_scheme": "Natural concrete and blackened steel",
    },
    {
        "project_name": "West Pier Market",
        "design_summary": "Tall-bay hall with a public mezzanine",
        "structure_spec": "Braced steel frame",
        "color_scheme": "Sandstone courses and copper trim",
    },
    {
        "project_name": "Elm Parish Hall",
        "design_summary": "Community room with a low entry porch",
        "structure_spec": "Cast-in-place concrete shear walls",
        "color_scheme": "Navy accents on a white shell",
    },
    {
        "project_name": "South Field Depot",
        "design_summary": "Service building with a drive-through bay",
        "structure_spec": "Precast concrete frame",
        "color_scheme": "Galvanized metal and yellow doors",
    },
    {
        "project_name": "Birch Lane Firehouse",
        "design_summary": "Apparatus bays with an attached watch room",
        "structure_spec": "Masonry walls with steel joists",
        "color_scheme": "Red masonry and limestone sills",
    },
    {
        "project_name": "Quarry Road Studio",
        "design_summary": "North-lit workrooms for small shops",
        "structure_spec": "Timber frame and plywood diaphragms",
        "color_scheme": "Whitewashed pine and black hardware",
    },
    {
        "project_name": "Millrace Pump House",
        "design_summary": "Utility house set into the river bank",
        "structure_spec": "Reinforced block with a concrete roof",
        "color_scheme": "Buff block and dark bronze louvers",
    },
]

MATERIALS = [
    "Brick veneer",
    "Structural steel",
    "Cedar clapboard",
    "Standing-seam panels",
    "Gypsum board",
    "Insulated glazing units",
    "Dimension lumber",
    "Porcelain floor tile",
    "Acoustic ceiling panels",
    "Copper flashing",
    "Precast spandrel panels",
    "Cut limestone",
]

EQUIPMENT = [
    "Passenger elevator",
    "Rooftop HVAC unit",
    "Emergency generator",
    "Dock leveler",
    "Kitchen exhaust hood",
    "Radiant floor manifold",
    "Laboratory fume hood",
    "Fire pump set",
    "Hydraulic stage lift",
    "Platform lift",
    "Cooling tower",
    "Main switchgear",
]

PERCENTS = [6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5, 15.5, 16.5, 17.5]
WEEKS = [20, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60, 64, 72, 80]
MAT_COUNT = [2, 1, 3, 2, 4, 1, 3, 2, 3, 4]
EQ_COUNT = [2, 1, 2, 3, 2, 3, 1, 2, 3, 1]
PHRASES = [
    "prepare",
    "design",
    "structure specifications",
    "materials",
    "color",
    "equipment",
    "estimated costs",
    "construction time",
]


def bad_overlap(items):
    for i, left in enumerate(items):
        for j, right in enumerate(items):
            if i != j and left in right:
                return left, right
    return None


def check_pools():
    for rec in RECORDS:
        fields = [
            rec["project_name"],
            rec["design_summary"],
            rec["structure_spec"],
            rec["color_scheme"],
        ]
        hit = bad_overlap(fields)
        if hit:
            raise ValueError("record overlap %r in %r" % hit)
        for extra in MATERIALS + EQUIPMENT:
            for field in fields:
                if extra in field or field in extra:
                    raise ValueError("pool overlap %r / %r" % (extra, field))
        for text in fields:
            if not text.strip() or text != text.strip() or NL in text or any(ch.isdigit() for ch in text):
                raise ValueError("bad record string %r" % text)
    hit = bad_overlap(MATERIALS)
    if hit:
        raise ValueError("material overlap %r in %r" % hit)
    hit = bad_overlap(EQUIPMENT)
    if hit:
        raise ValueError("equipment overlap %r in %r" % hit)
    for mat in MATERIALS:
        for eq in EQUIPMENT:
            if mat in eq or eq in mat:
                raise ValueError("cross overlap %r / %r" % (mat, eq))
    for text in MATERIALS + EQUIPMENT:
        if not text.strip() or text != text.strip() or any(ch.isdigit() for ch in text):
            raise ValueError("bad pool string %r" % text)


def material_lines(mats):
    return NL.join("%s: %s" % (m["item"], f"{m['quantity']:,}") for m in mats)


def material_sentences(mats):
    return " ".join("%s: %s." % (m["item"], f"{m['quantity']:,}") for m in mats)


def name_and_num_phrases(mats):
    names = [m["item"] for m in mats]
    nums = [f"{m['quantity']:,}" for m in mats]

    def join_words(parts):
        if len(parts) == 1:
            return parts[0]
        if len(parts) == 2:
            return "%s and %s" % (parts[0], parts[1])
        return ", ".join(parts[:-1]) + ", and " + parts[-1]

    if len(nums) == 1:
        num_s = nums[0]
    else:
        num_s = ", ".join(nums)
    return join_words(names), num_s


def equip_sentence(items):
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return "%s and %s" % (items[0], items[1])
    return ", ".join(items[:-1]) + ", and " + items[-1]


def money_text(cost, style):
    grouped = f"{cost:,}"
    if style == 0:
        return "$%s" % grouped
    if style == 1:
        return "USD %s" % grouped
    return "%s dollars" % grouped


def percent_text(pct, word):
    token = f"{pct:.1f}"
    if word:
        return "%s percent" % token
    return "%s%%" % token


def choose_names(seed, r, pool, count, blocked):
    for attempt in range(30):
        names = shuffled(seed, 50000 + r * 120 + attempt * 5, pool)[:count]
        if bad_overlap(list(blocked) + names) is None and len(set(names)) == len(names):
            return names
    raise ValueError("could not choose names")


def make_quantities(seed, r, count, small_first):
    found = []
    attempt = 0
    while len(found) < count:
        raw = int.from_bytes(digest(seed, 70000 + r * 90 + attempt)[:4], "big")
        attempt += 1
        if len(found) == 0 and small_first:
            n = 320 + (raw % 60) * 10
        else:
            n = 1200 + (raw % 4000) * 10
        if n in found:
            continue
        found.append(n)
        if attempt > 80:
            raise ValueError("quantities")
    return found


def render(tid, c):
    project = c["project"]
    design = c["design"]
    structure = c["structure"]
    color = c["color"]
    mat_lines = c["mat_lines"]
    mat_sent = c["mat_sent"]
    mat_names = c["mat_names"]
    mat_nums = c["mat_nums"]
    equip = c["equip"]
    money = c["money"]
    pct = c["pct"]
    weeks = c["weeks"]
    if tid == 0:
        return f"""Memorandum for the building committee

The {project} booklet is ready to prepare. Carry this design forward without rewriting it: {design}.

We will keep the structure specifications as {structure}, based on the soils notes already in the file. Do not substitute a different system in the project manual.

Price only the materials listed here, which are the base scope from the takeoff:
{mat_lines}

The color selected for the public face is {color}. Interior rooms that the public never enters can wait.

Fixed equipment in this issue: {equip}. Movable pieces stay off the drawings.

Show estimated costs as a base of {money}. State the contingency as {pct} without folding it into that base. The construction time is {weeks} weeks through substantial completion.

Signage and loose furniture are excluded. This memorandum is an information issue, not a permit set."""
    if tid == 1:
        return f"""Meeting notes, confidential draft

Attendees walked the {project} program and were asked to prepare one clean record of the decisions. The construction time was confirmed first, at {weeks} weeks, so the grant calendar still closes.

The estimated costs discussed were a base of {money}. Contingency stays at {pct} for unforeseen site work. The base was not recalculated in the room.

The equipment choice is {equip}. The group then agreed the color text for the finish board: {color}.

On materials, the takeoff captain read each quantity once. {mat_sent}

The engineer restated the structure specifications as {structure}. For the cover sheet, the design stays this sentence: {design}.

Nobody reopened furniture. The next walk is on site, and planting remains outside this scope."""
    if tid == 2:
        return f"""Outline specification, documentation issue

The job is {project}. Use this outline to prepare the project manual. Section order may change; these decisions may not.

The structure specifications are {structure}. Shop drawings that depart from that system need a written answer before fabrication.

The materials and workmanship for the base bid use these quantities, and no alternates are priced here:
{mat_lines}

The design intent, which the cover sheet repeats, is {design}.

Finish language for color is {color}. Do not replace that wording with a trade name.

The equipment called for as fixed building equipment is {equip}. Appliances that plug in at a counter are owner furnished.

The construction time shall be {weeks} weeks. Damages, if any, will be written by counsel and are not set here.

The estimated costs to carry in the owner budget use a base of {money}. The contingency is {pct}. It is an owner allowance, not a contractor line, and it is not inside the base.

End of this excerpt. Later divisions are still in pencil."""
    if tid == 3:
        return f"""General notes placed on the cover sheet

These notes collect what the set must show so the team can prepare coordinated drawings for {project}. They are not a bid form.

Read the design as {design}. If a plan note conflicts with that sentence, ask before changing the plan.

The structure specifications shown on the structural sheets are {structure}. Architectural details assume that system and no other.

The color called out for the exterior elevations is {color}. Sample panels will be reviewed later against that same wording.

Notes on equipment, limited to items the builder installs: {equip}.

The materials and the quantities to schedule:
{mat_lines}

The estimated costs printed in the title block narrative use a base of {money}. Contingency of {pct} is identified separately. The construction time printed with those figures is {weeks} weeks.

Demolition of existing sheds, if required, is by others. Keynotes that are not on this list are blank on purpose."""
    if tid == 4:
        return f"""Budget letter to the awarding body

Please prepare the capital request for {project} from this letter and not from the earlier sketch. The estimated costs in this request use a base of {money}. Show the contingency at {pct} on its own line so the board can see it.

The construction time supporting that request is {weeks} weeks. It assumes one phase and a clear site.

The equipment behind the request is {equip}. The color the renderings must match is {color}.

The materials that support the base were recorded in this order: {mat_names}. The quantities in that same order are {mat_nums}.

The structure specifications the estimator assumed are {structure}. The design the estimator assumed is {design}.

Fees and testing are not in the base above. Send questions back before the board packet is copied."""
    if tid == 5:
        return f"""Staff summary for the planning hearing

Staff asks the commission to prepare its comments from this summary and not from the slide deck. The application is {project}.

What the drawings propose as the design is {design}. The color described in the application is {color}. Staff has no separate finish board.

The equipment the applicant shows as part of the building is {equip}. Comment from neighbors did not address those items.

The structure specifications filed with the application are {structure}.

The construction time stated by the applicant is {weeks} weeks. The estimated costs filed alongside the application use a base of {money}. The contingency filed with them is {pct}.

The materials named in the filing, which staff checked against the elevations:
{mat_lines}

Land-use findings are not in this note. Planting species are still open and are not part of the building scope."""
    if tid == 6:
        return f"""Exhibit to the owner agreement

This exhibit is the program the architect will prepare against for {project}. If a later sketch conflicts with this exhibit, this exhibit wins until both parties change it in writing.

The design to be achieved is {design}. The structure specifications to be used are {structure}. The color to be matched is {color}.

The materials and quantities in the program:
{mat_lines}

The equipment the builder furnishes and installs: {equip}.

The estimated costs serving as the planning budget use a base of {money}. The contingency on that budget is {pct}. The construction time serving as the planning duration is {weeks} weeks.

The owner supplies surveys and geotechnical reports. The architect does not warrant the budget. The contingency stays with the owner and is not a fee."""
    if tid == 7:
        return f"""Scope narrative at the front of the bid set

Bidders shall prepare the proposal for {project} from this narrative. Scope that is silent here is not an extra.

The construction time is {weeks} weeks from notice to proceed until substantial completion. Phasing is not offered.

Include these materials in the base bid:
{mat_lines}

Install this equipment in the base bid: {equip}. Match this color exactly: {color}.

The design the bid must deliver is {design}. The structure specifications the bid must deliver are {structure}.

The owner has published estimated costs for budgeting only, with a base of {money}. The published contingency is {pct}. Those figures are not a bid cap and they are not a unit price.

Alternates are not requested. Work beyond the building pad follows the civil drawings where they differ in extent."""
    if tid == 8:
        return f"""Coordination memo between disciplines

Architectural, structural, and mechanical leads need to prepare one shared record for {project} before the next model exchange. Mark up against this memo rather than against side notes.

Start with the construction time, which is {weeks} weeks, because long-lead gear has to fit inside it. The equipment that drives those lead times is {equip}.

The color that interiors and elevations both tag is {color}. Do not invent a second name for it.

The materials that architecture will schedule, and that structure should not recount under another name:
{mat_lines}

The estimated costs used in the last owner check were a base of {money}. The contingency used in that check was {pct}. If a discipline is about to pass that base, say so this week.

The structure specifications currently in the model are {structure}. The design currently in the model is {design}.

Energy modeling and acoustics are still open. Silence from those consultants is not agreement."""
    if tid == 9:
        return f"""Schedule narrative attached to the estimate

Scheduler note for {project}. Use this attachment when you prepare the owner update. The construction time the estimate assumes is {weeks} weeks, and it is not a wish date.

The estimated costs in the same estimate use a base of {money}. The contingency in that estimate is {pct}. The contingency is not spread into the line items.

The equipment the estimate carries is {equip}. The color assumption in the estimate is {color}.

Quantities of materials the estimate carries:
{mat_lines}

Those quantities sit on the structure specifications, which are {structure}, and on the design, which is {design}. If either sentence changes, the estimate is stale.

Weather days are inside the duration above. A separate early procurement package is not authorized by this note."""
    raise ValueError("template")


def strip_thousands(text):
    chars = []
    for i, ch in enumerate(text):
        if (
            ch == ","
            and chars
            and chars[-1].isdigit()
            and i + 1 < len(text)
            and text[i + 1].isdigit()
        ):
            continue
        chars.append(ch)
    return "".join(chars)


def parse_numbers(text):
    cleaned = strip_thousands(text)
    nums = []
    i = 0
    while i < len(cleaned):
        ch = cleaned[i]
        if ch.isdigit() or (
            ch == "-"
            and i + 1 < len(cleaned)
            and cleaned[i + 1].isdigit()
            and (i == 0 or not cleaned[i - 1].isalnum())
        ):
            j = i + 1 if ch == "-" else i
            while j < len(cleaned) and cleaned[j].isdigit():
                j += 1
            if (
                j < len(cleaned)
                and cleaned[j] == "."
                and j + 1 < len(cleaned)
                and cleaned[j + 1].isdigit()
            ):
                j += 1
                while j < len(cleaned) and cleaned[j].isdigit():
                    j += 1
            nums.append(cleaned[i:j])
            i = j
        else:
            i += 1
    return nums


def has_phrase(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before_ok = i == 0 or not text[i - 1].isalnum()
        end = i + len(phrase)
        after_ok = end == len(text) or not text[end].isalnum()
        if before_ok and after_ok:
            return True
        start = i + 1


def wording_key(text):
    out = []
    in_digit = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digit:
                out.append("0")
            in_digit = True
            in_space = False
        elif ch.isspace():
            in_digit = False
            if not in_space:
                out.append(" ")
            in_space = True
        else:
            in_digit = False
            in_space = False
            out.append(ch)
    return "".join(out).strip()


def fold_input(text):
    return " ".join(text.lower().split())


def build(seed, n):
    check_pools()
    if n < 1:
        raise ValueError("n")
    records = shuffled(seed, 1000, RECORDS)
    templates = shuffled(seed, 2000, list(range(10)))
    percents = shuffled(seed, 3000, PERCENTS)
    weeks_list = shuffled(seed, 4000, WEEKS)
    tag = digest(seed, 99).hex()[:6]
    rows = []
    for r in range(n):
        rec = records[r % len(records)]
        tid = templates[r % len(templates)]
        pct = percents[r % len(percents)]
        weeks = weeks_list[r % len(weeks_list)]
        blocked = [
            rec["project_name"],
            rec["design_summary"],
            rec["structure_spec"],
            rec["color_scheme"],
        ]
        mat_names = choose_names(seed, r, MATERIALS, MAT_COUNT[tid], blocked)
        eq_names = choose_names(seed, r + 40, EQUIPMENT, EQ_COUNT[tid], blocked + mat_names)
        qtys = make_quantities(seed, r, MAT_COUNT[tid], tid in (1, 4))
        materials = [{"item": name, "quantity": qty} for name, qty in zip(mat_names, qtys)]
        cost = 500000 + (int.from_bytes(digest(seed, 80000 + r)[:4], "big") % 3200) * 1000
        names_s, nums_s = name_and_num_phrases(materials)
        ctx = {
            "project": rec["project_name"],
            "design": rec["design_summary"],
            "structure": rec["structure_spec"],
            "color": rec["color_scheme"],
            "mat_lines": material_lines(materials),
            "mat_sent": material_sentences(materials),
            "mat_names": names_s,
            "mat_nums": nums_s,
            "equip": equip_sentence(eq_names),
            "money": money_text(cost, tid % 3),
            "pct": percent_text(pct, tid % 2 == 1),
            "weeks": str(weeks),
        }
        text = render(tid, ctx).strip()
        facts = {
            "project_name": rec["project_name"],
            "design_summary": rec["design_summary"],
            "structure_spec": rec["structure_spec"],
            "materials": materials,
            "color_scheme": rec["color_scheme"],
            "equipment": list(eq_names),
            "base_cost_usd": cost,
            "contingency_percent": pct,
            "construction_weeks": weeks,
        }
        rows.append(
            {
                "id": "v-379-%s-%02d" % (tag, r),
                "sample_no": 379,
                "input": text,
                "facts": facts,
            }
        )
    return rows


def validate(rows):
    ids = set()
    folded = set()
    wordings = {}
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise ValueError("keys")
        ident = row["id"]
        if not ident.startswith("v-"):
            raise ValueError("id prefix")
        rest = ident[2:]
        if not 1 <= len(rest) <= 40:
            raise ValueError("id len")
        if any(not (ch.isalnum() or ch == "-") for ch in rest):
            raise ValueError("id chars")
        if ident in ids:
            raise ValueError("dup id")
        ids.add(ident)
        if row["sample_no"] != 379:
            raise ValueError("sample")
        text = row["input"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError("input")
        key = fold_input(text)
        if key in folded:
            raise ValueError("dup input")
        folded.add(key)
        wk = wording_key(text)
        wordings[wk] = wordings.get(wk, 0) + 1
        facts = row["facts"]
        if set(facts) != {
            "project_name",
            "design_summary",
            "structure_spec",
            "materials",
            "color_scheme",
            "equipment",
            "base_cost_usd",
            "contingency_percent",
            "construction_weeks",
        }:
            raise ValueError("fact keys")
        strings = [
            facts["project_name"],
            facts["design_summary"],
            facts["structure_spec"],
            facts["color_scheme"],
        ]
        for eq in facts["equipment"]:
            strings.append(eq)
        for mat in facts["materials"]:
            strings.append(mat["item"])
            if type(mat["quantity"]) is not int:
                raise ValueError("qty type")
            if set(mat) != {"item", "quantity"}:
                raise ValueError("mat keys")
        hit = bad_overlap(strings)
        if hit:
            raise ValueError("row overlap %r in %r" % hit)
        for phrase in strings:
            if not phrase.strip() or phrase != phrase.strip():
                raise ValueError("blank phrase")
            if not has_phrase(text, phrase):
                raise ValueError("missing phrase %r" % phrase)
        for phrase in PHRASES:
            if phrase not in text:
                raise ValueError("missing topic %r" % phrase)
        if type(facts["base_cost_usd"]) is not int:
            raise ValueError("cost type")
        if type(facts["construction_weeks"]) is not int:
            raise ValueError("weeks type")
        if type(facts["contingency_percent"]) is not float:
            raise ValueError("pct type")
        expect = [
            str(facts["base_cost_usd"]),
            f"{facts['contingency_percent']:.1f}",
            str(facts["construction_weeks"]),
        ]
        expect.extend(str(m["quantity"]) for m in facts["materials"])
        got = parse_numbers(text)
        if sorted(got) != sorted(expect):
            raise ValueError("numbers %s vs %s" % (got, expect))
        if json.dumps(facts["contingency_percent"]) != f"{facts['contingency_percent']:.1f}":
            raise ValueError("pct json")
    n = len(rows)
    top = max(wordings.values()) if wordings else 0
    if top * 2 > n:
        raise ValueError("wording %s" % top)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    rows = build(args.seed, args.per_task)
    validate(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == "__main__":
    main()
