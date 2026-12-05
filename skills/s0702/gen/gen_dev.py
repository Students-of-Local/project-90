import argparse
import hashlib
import json
import sys

STD_DOMAINS = ["literacy", "math", "communication", "social_emotional", "motor"]
DOMAIN_CUES = {
    "literacy": "Literacy",
    "math": "Math",
    "communication": "Communication",
    "social_emotional": "Social emotional",
    "motor": "Motor",
}
MAT_CUES = {
    "picture_cards": "picture cards",
    "manipulatives": "manipulatives",
    "visual_schedule": "visual schedule",
    "no_materials": "no materials needed",
}
MEAS = ["will identify", "will name", "will count", "will match", "will point to", "will trace"]
VAGUE = ["will understand", "will know", "will appreciate", "will learn about", "will be aware of"]
SCHOOLS = ["Maple Grove Elementary", "Harbor View Primary", "Cedar Hill School", "Riverside Early Learning", "Oak Point Academy"]
UNITS = ["Pattern Park", "Hands On Helpers", "Seasons Circle", "Garden Explorers", "Shape Town"]
GUIDES = ["State Early Learning Standards", "District Kindergarten Framework", "County Pacing Guide", "State Special Education Standards"]
ACT_NAMES = ["Counting Bear Sort", "Rhyme Time Circle", "Feelings Check-In", "Bead Threading Station", "Show And Tell Turns", "Story Sequence Cards", "Morning Routine Walk", "Block Tower Build", "Letter Hunt", "Calm Corner Talk", "Shape Sorting Table", "Puzzle Pairs"]
CODE_PREFIX = ["K.CC", "K.RF", "K.SE", "KM", "KC", "K.MD", "K.PS"]


def rnd(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[rnd(seed, n, tag) % len(seq)]


def build(seed, n):
    school = pick(SCHOOLS, seed, n, "school")
    unit = pick(UNITS, seed, n, "unit")
    guide = pick(GUIDES, seed, n, "guide")
    nstd = 3 + rnd(seed, n, "nstd") % 2
    nact = 3 + rnd(seed, n, "nact") % 3
    standards = []
    used = set()
    for i in range(nstd):
        code = f"{pick(CODE_PREFIX, seed, n, f'pre{i}')}.{i + 1}"
        while code in used:
            code += "x"
        used.add(code)
        dom = pick(STD_DOMAINS, seed, n, f"sdom{i}")
        week = 1 + (rnd(seed, n, f"wk{i}") % 6)
        standards.append({"code": code, "domain": dom, "week": week})
    activities = []
    for i in range(nact):
        name = pick(ACT_NAMES, seed, n, f"an{i}") + f" {i + 1}"
        if rnd(seed, n, f"match{i}") % 2 == 0:
            code = standards[i % nstd]["code"]
        else:
            code = f"{pick(CODE_PREFIX, seed, n, f'miss{i}')}.{90 + i}"
        minutes = 10 + rnd(seed, n, f"min{i}") % 40
        obj = "measurable" if rnd(seed, n, f"obj{i}") % 2 == 0 else "needs_rewrite"
        mat = pick(list(MAT_CUES.keys()), seed, n, f"mat{i}")
        activities.append({"name": name, "standard_code": code, "minutes": minutes,
                           "objective_wording": obj, "materials": mat})
    total = sum(a["minutes"] for a in activities)
    aligned = sum(a["minutes"] for a in activities if a["standard_code"] in {s["code"] for s in standards})
    required = max(10, aligned + (rnd(seed, n, "req") % 3 - 1) * 5)
    facts = {"school_name": school, "unit_title": unit, "guideline_name": guide,
             "required_minutes": required, "standards": standards, "activities": activities}
    return facts


def render(facts, seed, n):
    lines = []
    lines.append(f"{facts['school_name']} - Unit plan draft: {facts['unit_title']}")
    lines.append(f"Guideline: {facts['guideline_name']}. Minimum aligned minutes per week: {facts['required_minutes']} minutes.")
    lines.append("Guideline standards table:")
    for s in facts["standards"]:
        lines.append(f"  {s['code']} | {DOMAIN_CUES[s['domain']]} | week {s['week']}")
    lines.append("Draft activities:")
    for a in facts["activities"]:
        verb = "will identify" if a["objective_wording"] == "measurable" else "will understand"
        lines.append(f"- {a['name']} (code {a['standard_code']}, {a['minutes']} minutes): objective: students {verb} the target skill; materials: {MAT_CUES[a['materials']]}.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    for n in range(args.per_task):
        facts = build(seed, n)
        text = render(facts, seed, n)
        row = {"id": f"d-s{seed}-t702-{n:02d}", "sample_no": 702, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
