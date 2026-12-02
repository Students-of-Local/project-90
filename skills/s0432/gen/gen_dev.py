import argparse
import hashlib
import json
import sys

FAMILY = "s0432"
SAMPLE_NO = 432
TASK_ID = "16573"

NAMES = [
    "Harbor Field Array", "Cedar Ridge Solar", "North Meadow Plant",
    "Quarry Hill Rooftop", "Lakeside Carport", "Pine Flat Array",
    "Willow Creek Farm", "Summit Depot Roof", "Orchard Lane PV",
    "Redstone Lot Array", "Bayview School Roof", "Eastgate Warehouse",
]

GROUND_PHRASES = {
    "yes": ["grounding verified", "grounding passed"],
    "no": ["grounding not verified", "grounding failed"],
}

TEMPLATES = [
    "Project {name}: {count} panels installed. {g}.",
    "Completed site report for {name}. Panel count {count}. Inspection note: {g}.",
    "{name} is finished with {count} modules on the racking. {g}, per the field crew.",
    "Install record - {name} - total panels: {count}; {g}",
    "Final walkthrough of {name} covered {count} panels. Status: {g}.",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def build(seed, n):
    name = NAMES[h(seed, n, "name") % len(NAMES)]
    count = 8 + h(seed, n, "count") % 490
    grounding = "yes" if h(seed, n, "g") % 2 == 0 else "no"
    phrase_idx = h(seed, n, "phrase") % 2
    g_text = GROUND_PHRASES[grounding][phrase_idx]
    tpl = TEMPLATES[h(seed, n, "tpl") % len(TEMPLATES)]
    if h(seed, n, "comma") % 3 == 0 and count >= 1000:
        count_str = f"{count:,}"
    else:
        count_str = str(count)
    text = tpl.format(name=name, count=count_str, g=g_text)
    if g_text[0].islower():
        text = text[0].upper() + text[1:] if False else text
    facts = {
        "project_name": name,
        "panel_count": count,
        "grounding_verified": grounding,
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
        tries = 0
        while key in seen and tries < 50:
            tries += 1
            text, facts = build(args.seed, n * 1000 + tries)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{TASK_ID}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
