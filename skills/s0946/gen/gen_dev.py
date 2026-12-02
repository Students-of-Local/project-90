import argparse
import hashlib
import json

TASK = {"sample_no": 946, "task_id": "7995"}

ANIMALS = [
    ("Juniper", "African grey parrot"),
    ("Biscuit", "border collie"),
    ("Olive", "ferret"),
    ("Mango", "green iguana"),
    ("Pepper", "ball python"),
    ("Clover", "guinea pig"),
    ("Atlas", "bearded dragon"),
    ("Nova", "rescue greyhound"),
    ("Sable", "Siamese cat"),
    ("Tuck", "sulcata tortoise"),
]
FOODS = [
    "pelleted mix",
    "raw chicken",
    "fresh greens",
    "mealworms",
    "timothy hay",
    "fruit blend",
    "kibble",
    "boiled egg",
]
HEALTH = {
    "healthy": ["healthy", "normal", "no issues"],
    "monitor": ["monitor", "watch", "observe"],
    "concern": ["concern", "abnormal", "vet"],
}
BEHAV = {
    "calm": ["calm", "relaxed", "settled"],
    "active": ["active", "playful", "energetic"],
    "agitated": ["agitated", "restless", "aggressive"],
}
HEALTH_SENT = {
    "healthy": ["Overall the animal looked {c}.", "Exam was {c} today."],
    "monitor": ["Staff asked to {c} appetite closely.", "Plan: {c} the weight."],
    "concern": ["Flagged as a {c} for the vet.", "Note shows {c} around the gait."],
}
BEHAV_SENT = {
    "calm": ["Session went {c} throughout.", "Animal stayed {c} during handling."],
    "active": ["Was {c} and kept moving.", "Very {c} this session."],
    "agitated": ["Became {c} near the door.", "Looked {c} when approached."],
}


def pick(seed, n, label, options):
    h = hashlib.sha256(f"{seed}-{n}-{label}".encode()).hexdigest()
    return options[int(h, 16) % len(options)]


def num(seed, n, label, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{label}".encode()).hexdigest()
    return lo + int(h, 16) % (hi - lo + 1)


def build(seed, n):
    name, species = pick(seed, n, "animal", ANIMALS)
    food = pick(seed, n, "food", FOODS)
    grams = num(seed, n, "grams", 5, 2400)
    month = num(seed, n, "month", 1, 12)
    day = num(seed, n, "day", 1, 28)
    date = f"2026-{month:02d}-{day:02d}"
    hs = pick(seed, n, "health", list(HEALTH))
    bc = pick(seed, n, "behav", list(BEHAV))
    hcue = pick(seed, n, "hcue", HEALTH[hs])
    bcue = pick(seed, n, "bcue", BEHAV[bc])
    hsent = pick(seed, n, "hsent", HEALTH_SENT[hs]).format(c=hcue)
    bsent = pick(seed, n, "bsent", BEHAV_SENT[bc]).format(c=bcue)
    gfmt = f"{grams:,}" if (grams >= 1000 and n % 2) else str(grams)
    if n % 3 == 0:
        text = (f"Log entry {date}. {name} ({species}). {hsent} "
                f"Fed {food}, {gfmt} g. {bsent}")
    else:
        text = (f"{bsent} Notes for {name}, a {species}, on {date}: "
                f"{hsent} Diet: {food} at {gfmt} grams.")
    facts = {
        "animal_name": name,
        "species": species,
        "observation_date": date,
        "health_status": hs,
        "diet_item": food,
        "diet_amount_g": grams,
        "behavior_note": bsent,
        "behavior_category": bc,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK['sample_no']}-{n:02d}",
            "sample_no": TASK["sample_no"],
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
