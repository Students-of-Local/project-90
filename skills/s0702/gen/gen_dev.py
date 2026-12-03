#!/usr/bin/env python3
"""Development case generator for family s0702.

Prints one JSON row per line: {"id", "sample_no", "input", "facts"}.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 702
TASK_STATEMENT = (
    "Prepare objectives, outlines, or other materials for courses of study, "
    "following curriculum guidelines or school or state requirements."
)

SCHOOLS = [
    "Maple Grove Elementary", "Harbor View Primary", "Cedar Hollow School",
    "Willow Creek Academy", "Riverbend Early Learning", "Oak Meadow Primary",
]
UNITS = [
    "Pattern Park", "Hands On Helpers", "Shape Safari", "Weather Watchers",
    "Garden Gang", "Color Explorers",
]
GUIDELINES = [
    "State Early Learning Standards", "District Kindergarten Framework",
    "Regional Pre-K Guidelines", "County Readiness Standards",
]
ACT_NAMES = [
    "Counting Bear Sort", "Rhyme Time Circle", "Feelings Check-In",
    "Bead Threading Station", "Show And Tell Turns", "Story Sequence Cards",
    "Morning Routine Walk", "Block Tower Count", "Letter Hunt",
    "Puppet Talk Time", "Tracing Table", "Calm Corner Chat",
]
CODE_PREFIXES = ["K.CC", "K.RF", "K.SE", "KM", "KC", "K.MD"]
DOMAINS = ["literacy", "math", "communication", "social_emotional", "motor"]
DOMAIN_CUE = {
    "literacy": "literacy", "math": "math", "communication": "communication",
    "social_emotional": "social emotional", "motor": "fine motor",
}
MEASURABLE = ["will identify", "will name", "will count", "will match",
              "will point to", "will trace"]
VAGUE = ["will understand", "will know", "will appreciate",
         "will learn about", "will be aware of"]
MATERIALS = ["picture_cards", "manipulatives", "visual_schedule", "no_materials"]
MAT_CUE = {
    "picture_cards": "picture cards",
    "manipulatives": "manipulatives",
    "visual_schedule": "visual schedule",
    "no_materials": "no materials needed",
}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def build(seed, n):
    school = pick(SCHOOLS, seed, n, "school")
    unit = pick(UNITS, seed, n, "unit")
    guideline = pick(GUIDELINES, seed, n, "guide")
    n_acts = 3 + h(seed, n, "nacts") % 3
    n_std = 3 + h(seed, n, "nstd") % 3

    # standards table
    standards = []
    used_codes = set()
    for i in range(n_std):
        prefix = pick(CODE_PREFIXES, seed, n, f"pre{i}")
        code = f"{prefix}.{1 + (h(seed, n, f'cnum{i}') % 9)}"
        if code in used_codes:
            code = f"{code}{chr(97 + i)}"
        used_codes.add(code)
        domain = DOMAINS[h(seed, n, f"dom{i}") % len(DOMAINS)]
        week = 1 + (h(seed, n, f"wk{i}") % 8)
        standards.append({"code": code, "domain": domain, "week": week})

    # activities
    activities = []
    for i in range(n_acts):
        name = pick(ACT_NAMES, seed, n, f"aname{i}")
        # make names unique within the unit
        if any(a["name"] == name for a in activities):
            name = f"{name} {i + 1}"
        use_match = h(seed, n, f"match{i}") % 3 != 0
        if use_match:
            code = standards[h(seed, n, f"pick{i}") % len(standards)]["code"]
        else:
            code = f"{pick(CODE_PREFIXES, seed, n, f'miss{i}')}.{9 + (h(seed, n, f'mnum{i}') % 5)}x"
        minutes = 10 + (h(seed, n, f"min{i}") % 8) * 5
        measurable = h(seed, n, f"obj{i}") % 2 == 0
        verb = pick(MEASURABLE if measurable else VAGUE, seed, n, f"verb{i}")
        objective_wording = "measurable" if measurable else "needs_rewrite"
        material = MATERIALS[h(seed, n, f"mat{i}") % len(MATERIALS)]
        activities.append({
            "name": name,
            "standard_code": code,
            "minutes": minutes,
            "objective_wording": objective_wording,
            "materials": material,
            "_verb": verb,
        })

    total = sum(a["minutes"] for a in activities)
    aligned = sum(a["minutes"] for a in activities
                  if any(s["code"] == a["standard_code"] for s in standards))
    required = max(10, (aligned + (h(seed, n, "req") % 31) - 15))
    required = max(10, min(required, total + 20))

    facts = {
        "school_name": school,
        "unit_title": unit,
        "guideline_name": guideline,
        "required_minutes": required,
        "standards": standards,
        "activities": [{k: v for k, v in a.items() if not k.startswith("_")}
                       for a in activities],
    }

    # render input document
    lines = []
    lines.append(f"Unit plan draft: {unit}")
    lines.append(f"School: {school}")
    lines.append(f"Guideline reference: {guideline}")
    if h(seed, n, "numfmt") % 2:
        lines.append(f"Required weekly minutes aligned to standards: {required}")
    else:
        lines.append(f"Required weekly minutes aligned to standards: {required} minutes")
    lines.append("")
    lines.append("Guideline standards table:")
    for s in standards:
        cue = DOMAIN_CUE[s["domain"]]
        lines.append(f"- {s['code']} | {cue} | pacing week {s['week']}")
    lines.append("")
    lines.append("Draft activities:")
    for i, a in enumerate(activities):
        mins = a["minutes"]
        mins_txt = f"{mins} min per week"
        mat_txt = MAT_CUE[a["materials"]]
        lines.append(
            f"{i + 1}. {a['name']} (code {a['standard_code']}, {mins_txt}): "
            f"objective: the child {a['_verb']} the target item; materials: {mat_txt}."
        )
    doc = "\n".join(lines)
    return doc, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    for n in range(args.per_task):
        doc, facts = build(seed, n)
        row = {
            "id": f"d-s{seed}-t773-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": doc,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
