import argparse
import hashlib
import json
import sys

TASK_STATEMENT = (
    "Decrease value of policy when risk is substandard and specify applicable endorsements or apply rating "
    "to ensure safe, profitable distribution of risks, using reference materials."
)

CONSTRUCTIONS = [
    ("masonry", ["masonry", "brick and block"]),
    ("frame", ["wood frame", "frame construction"]),
    ("metal", ["metal building", "steel panel"]),
]
OCCUPANCIES = [
    ("office", ["office", "professional offices"]),
    ("retail", ["retail", "retail store"]),
    ("warehouse", ["warehouse", "storage"]),
    ("restaurant", ["restaurant", "full-service cooking"]),
]
FLOOD = [
    ("in_flood_zone", ["Flood zone: Yes", "inside the special flood hazard area"]),
    ("not_in_flood_zone", ["Flood zone: No", "outside the special flood hazard area"]),
]
NAMES = ["Harbor Supply Co", "Northgate Diner LLC", "Pinecrest Dental Group", "Bayview Hardware Inc",
         "Eastfield Textiles", "Maple Row Bakery", "Ridgeline Storage LP", "Corvin Auto Parts"]


def draw(seed, n, tag, mod):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(h, 16) % mod


def make_facts(seed, n):
    constr = CONSTRUCTIONS[draw(seed, n, "c", 3)][0]
    occ = OCCUPANCIES[draw(seed, n, "o", 4)][0]
    flood = FLOOD[draw(seed, n, "f", 2)][0]
    pc = 1 + draw(seed, n, "p", 10)
    losses = draw(seed, n, "l", 6)
    limit = 100000 + 50000 * draw(seed, n, "lim", 15)
    prem = round(2000 + 37.5 * draw(seed, n, "pr", 200), 2)
    name = NAMES[draw(seed, n, "name", len(NAMES))]
    policy = f"CP-{10000 + draw(seed, n, 'pol', 89999)}"
    return {
        "policy_no": policy,
        "insured": name,
        "construction": constr,
        "occupancy": occ,
        "protection_class": pc,
        "loss_count": losses,
        "flood_zone": flood,
        "coverage_limit": limit,
        "base_premium": prem,
    }


def cue_for(table, value, n):
    for k, cues in table:
        if k == value:
            return cues[n % len(cues)]
    return value


def render(facts, seed, n):
    style = draw(seed, n, "style", 3)
    limit_txt = f"{facts['coverage_limit']:,}" if (n % 2 == 0) else str(facts["coverage_limit"])
    prem_txt = f"{facts['base_premium']:.2f}"
    constr = cue_for(CONSTRUCTIONS, facts["construction"], n)
    occ = cue_for(OCCUPANCIES, facts["occupancy"], n + 1)
    flood = cue_for(FLOOD, facts["flood_zone"], n)
    lines = [
        f"Commercial property underwriting worksheet. Policy {facts['policy_no']}.",
        f"Insured: {facts['insured']}." if style != 1 else f"Submission for {facts['insured']}.",
        f"Construction: {constr}. Occupancy: {occ}.",
        f"Public protection class: {facts['protection_class']}.",
        f"Loss runs show {facts['loss_count']} claims in the last 5 years.",
        f"{flood}.",
        f"Requested building coverage limit ${limit_txt}.",
        f"Base annual premium ${prem_txt} before surcharge.",
    ]
    if style == 2:
        lines.insert(0, "Underwriting file, YTD review.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        facts = make_facts(args.seed, n)
        text = render(facts, args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t116-{n:02d}",
            "sample_no": 116,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
