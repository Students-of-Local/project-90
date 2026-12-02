#!/usr/bin/env python3
import argparse
import hashlib
import json

NAMES = [
    "Kora", "Tavi", "Juniper", "Nimbus", "Pip", "Mochi", "Sorrel", "Kelp",
    "Bramble", "Cinder", "Dune", "Ember", "Fennel", "Gale", "Hazel",
    "Iris", "Jasper", "Kite", "Lark", "Maple", "Nettle", "Onyx",
    "Pebble", "Quill", "Rune", "Sable", "Thistle", "Umber", "Vale", "Wren",
]

SPECIES = [
    "Red panda", "Green-winged macaw", "Fennec fox", "Bald eagle",
    "Harbor seal", "Snow leopard", "Bobcat", "California sea lion",
    "Ring-tailed lemur", "African penguin", "Giant tortoise", "Striped skunk",
]

DIETS = [
    "bamboo shoots", "romaine lettuce", "mealworms", "quail", "capelin",
    "pork", "chicken", "herring", "kale", "mice", "squash", "pellets",
]

AMOUNTS = [120, 175, 240, 300, 400, 520, 850, 1250, 2000, 3000]

HEALTH = ["healthy", "monitor", "concern"]

HEALTH_CUES = {
    "healthy": ["healthy", "normal", "no issues"],
    "monitor": ["monitor", "watch", "observe"],
    "concern": ["concern", "abnormal", "vet"],
}

BEHAVIOR = ["calm", "active", "agitated"]

BEHAVIOR_NOTES = {
    "calm": [
        ("calm", "calm and quiet in the corner"),
        ("relaxed", "relaxed during the morning feed"),
        ("settled", "settled in the shade after feeding"),
    ],
    "active": [
        ("active", "active swimming laps of the pool"),
        ("playful", "playful splashing at the pool edge"),
        ("energetic", "energetic wing-stretching on the perch"),
    ],
    "agitated": [
        ("agitated", "agitated pacing near the gate"),
        ("restless", "restless pacing along the fence line"),
        ("aggressive", "aggressive toward the night crate"),
    ],
}

DATES = [
    "2019-12-05", "2020-02-27", "2021-09-14", "2022-05-30",
    "2023-11-02", "2024-03-11", "2024-07-19", "2025-01-08",
    "2025-06-21", "2026-04-03",
]


def digest(seed, n, tag):
    return hashlib.sha256(("%s-%s-%s" % (seed, n, tag)).encode("utf-8")).digest()


def choose(seed, n, tag, seq):
    d = digest(seed, n, tag)
    return seq[int.from_bytes(d[:4], "big") % len(seq)]


def fmt_amount(a):
    if a >= 1000:
        return "{:,}".format(a)
    return str(a)


def t0(c):
    return (
        "DAILY ANIMAL CARE LOG\n"
        "Northgate Wildlife Annex - keeper copy\n"
        "Observation date: %s\n"
        "Animal: %s\n"
        "Species: %s\n"
        "Health check: %s\n"
        "Diet fed: %s, %s g\n"
        "Behavior: %s\n"
        "Initials: %s\n"
        % (c["date"], c["name"], c["species"], c["health"],
           c["diet"], c["amount"], c["note"], c["initials"])
    )


def t1(c):
    return (
        "FEEDING REGISTER - Cedar Hollow Sanctuary\n"
        "row 12 | %s\n"
        "food item: %s | amount: %s g\n"
        "animal ref: %s (%s)\n"
        "status flag: %s\n"
        "notes: %s\n"
        % (c["date"], c["diet"], c["amount"], c["name"],
           c["species"], c["health"], c["note"])
    )


def t2(c):
    return (
        "VETERINARY CHECK CARD\n"
        "Patient: %s    Species: %s\n"
        "Seen: %s\n"
        "Exam finding: %s\n"
        "Meal: %s - %s g\n"
        "Conduct: %s\n"
        % (c["name"], c["species"], c["date"], c["health"],
           c["diet"], c["amount"], c["note"])
    )


def t3(c):
    return (
        "SHIFT HANDOVER - Aviary 4\n"
        "From: R. Okafor   To: L. Mendez\n"
        "%s\n"
        "1. %s / %s / condition %s\n"
        "2. Fed: %s, %s g\n"
        "3. Observed: %s\n"
        % (c["date"], c["name"], c["species"], c["health"],
           c["diet"], c["amount"], c["note"])
    )


def t4(c):
    return (
        "Keeper notebook, entry for %s.\n"
        "%s, a %s, was %s during the morning feed and took %s g of %s; "
        "health recorded as %s.\n"
        % (c["date"], c["name"], c["species"], c["note"],
           c["amount"], c["diet"], c["health"])
    )


def t5(c):
    return (
        "CARE_SHEET export - %s\n"
        "id,animal,species,health,diet_g,food,behavior\n"
        "A-118,%s,%s,%s,%s,%s,%s\n"
        % (c["date"], c["name"], c["species"], c["health"],
           c["amount"], c["diet"], c["note"])
    )


def t6(c):
    return (
        "INTAKE RECORD - Willow Creek Rescue\n"
        "Logged %s by the intake desk\n"
        "Name: %s\n"
        "Species: %s\n"
        "Health on arrival: %s\n"
        "First meal: %s, %s g\n"
        "Reaction: %s\n"
        % (c["date"], c["name"], c["species"], c["health"],
           c["diet"], c["amount"], c["note"])
    )


def t7(c):
    return (
        "OBSERVATION SHEET\n"
        "Behavior noted first: %s\n"
        "Diet: %s g of %s\n"
        "Health: %s\n"
        "Date: %s\n"
        "Animal: %s\n"
        "Species: %s\n"
        % (c["note"], c["amount"], c["diet"], c["health"],
           c["date"], c["name"], c["species"])
    )


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    total = args.per_task
    rot = int.from_bytes(hashlib.sha256(seed.encode("utf-8")).digest()[:4], "big")
    hseed = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:6]
    out = []
    for i in range(total):
        n = i + 1
        t = (i + rot) % len(TEMPLATES)
        hv = (i + rot // 3) % 3
        bv = (i + rot // 7) % 3
        health = HEALTH[hv]
        health_phrase = choose(seed, n, "hc", HEALTH_CUES[health])
        bcat = BEHAVIOR[bv]
        cue, note_text = choose(seed, n, "bn", BEHAVIOR_NOTES[bcat])
        name = NAMES[(i + rot // 11) % len(NAMES)]
        species = choose(seed, n, "sp", SPECIES)
        diet = choose(seed, n, "dt", DIETS)
        amount = choose(seed, n, "am", AMOUNTS)
        date = DATES[(i + rot // 13) % len(DATES)]
        note = note_text if t == 4 else (note_text[0].upper() + note_text[1:])
        ctx = {
            "name": name,
            "species": species,
            "date": date,
            "health": health_phrase,
            "diet": diet,
            "amount": fmt_amount(amount),
            "note": note,
            "initials": choose(seed, n, "in", ["JM", "AR", "TK", "LP", "SD"]),
        }
        text = TEMPLATES[t](ctx)
        facts = {
            "animal_name": name,
            "species": species,
            "observation_date": date,
            "health_status": health,
            "diet_item": diet,
            "diet_amount_g": amount,
            "behavior_note": note,
            "behavior_category": bcat,
        }
        out.append({
            "id": "v-t%s-%02d" % (hseed, n),
            "sample_no": 946,
            "input": text,
            "facts": facts,
        })
    for row in out:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
