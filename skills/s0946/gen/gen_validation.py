import argparse
import datetime
import hashlib
import json


def sha(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed, start):
        self.seed = str(seed)
        self.n = start

    def take(self):
        digest = sha(self.seed, self.n)
        self.n += 1
        return int.from_bytes(digest, "big")

    def rint(self, low, high):
        return low + self.take() % (high - low + 1)

    def pick(self, seq):
        return seq[self.take() % len(seq)]


CUES = {
    "lameness": ["limping", "favoring a leg", "uneven gait"],
    "vomiting": ["vomited", "vomiting", "threw up"],
    "wound_check": ["wound check", "bandage changed", "scratch cleaned"],
    "vaccine_given": ["vaccine given", "booster given", "dewormer given"],
    "appetite_loss": ["refused food", "left the bowl untouched", "not interested in feed"],
    "diet_change": ["diet changed", "new feed started", "switched feed"],
    "supplement_added": ["supplement added", "started joint supplement", "vitamin added"],
    "aggression": ["lunged at", "growled at handler", "snapped at"],
    "fear_response": ["flinched", "backed away", "cowered"],
    "pacing": ["pacing along the fence", "repetitive circling", "weaving at the door"],
    "cue_response": ["sat on cue", "came on recall", "target touch correct"],
}

SENTENCES = {
    "limping": "{name} was limping on the near fore while walking the aisle",
    "favoring a leg": "{name} kept favoring a leg on the circle, so {keeper} stopped the work",
    "uneven gait": "{keeper} wrote up an uneven gait each time {name} trotted the rail",
    "vomited": "{name} vomited in the run and {keeper} washed the spot",
    "vomiting": "There was vomiting in the kennel before the session began",
    "threw up": "{name} threw up beside the water bucket and then stood quietly",
    "wound check": "{keeper} did a wound check on the hock and wrote it on this page",
    "bandage changed": "{keeper} had the bandage changed before turnout",
    "scratch cleaned": "{keeper} found the scratch cleaned and dry before work",
    "vaccine given": "The vaccine given this morning was logged by {keeper} before the pans were set",
    "booster given": "{keeper} confirmed the booster given and then led {name} back",
    "dewormer given": "{keeper} watched the dewormer given in a bit of mash",
    "refused food": "{name} refused food at the first pan and turned away from it",
    "left the bowl untouched": "{name} left the bowl untouched until {keeper} picked it up",
    "not interested in feed": "{name} was not interested in feed even after the pan was shifted",
    "diet changed": "The diet changed today after {keeper} swapped the sack on the cart",
    "new feed started": "A new feed started with the sunrise pan and {keeper} marked the sack",
    "switched feed": "{keeper} switched feed from the old sack to the fresh one at dawn",
    "supplement added": "A supplement added to the sunrise pan was stirred in by {keeper}",
    "started joint supplement": "{keeper} started joint supplement with the dusk pan",
    "vitamin added": "A vitamin added on top of the ration was taken by {name}",
    "lunged at": "{name} lunged at the gate when a cart rolled past",
    "growled at handler": "{name} growled at handler when the leash came out",
    "snapped at": "{name} snapped at the brush and {keeper} ended grooming",
    "flinched": "{name} flinched when the hose started and then settled",
    "backed away": "{name} backed away from the clippers and stood by the wall",
    "cowered": "{name} cowered during the loud noise and {keeper} waited",
    "pacing along the fence": "{name} was pacing along the fence for a long stretch before work",
    "repetitive circling": "{keeper} saw repetitive circling in the run before the session opened",
    "weaving at the door": "{name} was weaving at the door until it was opened",
    "sat on cue": "{name} sat on cue at the mat without a second ask",
    "came on recall": "{name} came on recall from the far end of the yard",
    "target touch correct": "The target touch correct on the first try was marked by {keeper}",
}

NAMES = [
    "Bramble", "Nimbus", "Pebble", "Hickory", "Quill", "Tansy",
    "Fennel", "Vesper", "Cinder", "Lark", "Birch", "Pecan",
    "Sorrel", "Wicket", "Yarrow", "Soot", "Linnet", "Harlow",
    "Briar", "Moth",
]
KEEPERS = [
    "Hale", "Solano", "Priya", "Ellis", "Okada", "Maren",
    "Cho", "Ibarra", "Feld", "Nash", "Adeyemi", "Brooks",
]
PLACES = [
    "Cove Kennel", "Red Barn Aisle", "Willow Yard", "East Paddock",
    "Loft Aviary", "Lower Meadow", "North Run", "Cedar Shed",
    "Orchard Pen", "Hill Paddock", "Maple Court", "River Stall",
]

DOGS = [
    ("Belgian Malinois", 240, 360, 220, 520),
    ("English Setter", 180, 300, 200, 420),
    ("Great Pyrenees", 400, 560, 400, 750),
    ("Samoyed", 200, 320, 220, 450),
    ("Boxer", 250, 380, 280, 560),
]
HORSES = [
    ("Morgan Horse", 4200, 5400, 2000, 3400),
    ("Paint Horse", 4300, 5600, 2100, 3500),
    ("Haflinger", 3800, 4800, 1800, 3000),
    ("Icelandic Horse", 3300, 4100, 1700, 2800),
    ("Tennessee Walking Horse", 4500, 5600, 2200, 3600),
]
SMALL = [
    ("Holland Lop", 18, 32, 40, 90),
    ("Cornish Rex", 35, 58, 50, 110),
    ("Rex Rabbit", 16, 28, 40, 80),
]
MID = [
    ("Angora Goat", 400, 700, 600, 1200),
    ("Kiko Goat", 450, 780, 700, 1400),
    ("Miniature Donkey", 1600, 2500, 1200, 2200),
    ("Fell Pony", 2000, 2800, 1400, 2400),
    ("Llama", 1300, 1900, 1000, 1800),
    ("Potbellied Pig", 500, 900, 800, 1500),
    ("Sulcata Tortoise", 250, 480, 80, 220),
]

PLANS = [
    ("halfup", "loss", 1, ["lameness", "cue_response"], DOGS),
    ("zero", "stable", 1, ["fear_response", "appetite_loss", "vomiting"], SMALL),
    ("full", "gain", 3, ["diet_change", "wound_check", "pacing"], HORSES),
    ("full", "stable", 2, ["cue_response", "vaccine_given"], MID),
    ("p90", "edge_loss", 1, ["supplement_added", "aggression", "lameness"], DOGS),
    ("split50", "edge_gain", 2, ["wound_check", "fear_response"], MID),
    ("trap", "stable", 2, ["pacing", "vomiting"], MID),
    ("p89", "loss", 1, ["vaccine_given", "diet_change", "aggression"], HORSES),
    ("full", "stable", 2, ["cue_response", "supplement_added", "wound_check"], SMALL),
    ("p49", "gain", 1, ["appetite_loss", "lameness", "fear_response"], MID),
]


def fmt_g(n):
    if n >= 1000:
        return f"{n:,}"
    return str(n)


def fmt_w(tenths):
    return f"{tenths // 10}.{tenths % 10}"


def blocked_weight(tenths, banned):
    return tenths % 10 == 0 and (tenths // 10) in banned


def choose_weights(bag, low, high, mode, banned):
    for _ in range(800):
        prev = bag.rint(low, high)
        if mode == "edge_loss":
            if prev % 20 != 0:
                continue
            curr = prev - (prev // 20)
        elif mode == "edge_gain":
            if prev % 20 != 0:
                continue
            curr = prev + (prev // 20)
        elif mode == "loss":
            step = (prev + 19) // 20
            curr = prev - step - bag.rint(0, step)
        elif mode == "gain":
            step = (prev + 19) // 20
            curr = prev + step + bag.rint(0, step)
        else:
            room = (prev - 1) // 20
            delta = bag.rint(-room, room) if room else 0
            curr = prev + delta
        if curr <= 0:
            continue
        if blocked_weight(prev, banned) or blocked_weight(curr, banned):
            continue
        return prev, curr
    raise SystemExit("weights")


def ok_gram(n, banned):
    return n >= 0 and n not in banned


def meal_pairs(low, high, banned, kind):
    found = []
    for offered in range(max(low, 1), high + 1):
        eaten = None
        if kind == "full":
            eaten = offered
        elif kind == "zero":
            eaten = 0
        elif kind == "p90":
            if offered % 10 == 0:
                eaten = offered * 9 // 10
        elif kind == "p89":
            if offered % 100 == 0:
                eaten = offered * 89 // 100
        elif kind == "p49":
            if offered % 100 == 0:
                eaten = offered * 49 // 100
        elif kind == "halfup":
            if offered % 2 == 0 and ok_gram(offered, banned):
                for eaten_try in range(0, offered + 1):
                    if (100 * eaten_try) % offered != offered // 2:
                        continue
                    pct = (200 * eaten_try + offered) // (2 * offered)
                    if pct in (50, 90) and ok_gram(eaten_try, banned):
                        found.append((offered, eaten_try))
            continue
        if eaten is None:
            continue
        if ok_gram(offered, banned) and ok_gram(eaten, banned) and eaten <= offered:
            found.append((offered, eaten))
    return found


def choose_meals(bag, kind, count, low, high, banned):
    if kind == "trap":
        found = []
        for offered in range(max(low, 2), high + 1):
            if offered % 2:
                continue
            half = offered // 2
            if ok_gram(offered, banned) and ok_gram(half, banned):
                found.append(offered)
        if not found:
            for offered in range(2, high + 2501):
                if offered % 2:
                    continue
                half = offered // 2
                if ok_gram(offered, banned) and ok_gram(half, banned):
                    found.append(offered)
        offered = bag.pick(found)
        return [(offered, offered // 2), (offered, offered)]
    if kind == "split50":
        found = [n for n in range(max(low, 1), high + 1) if ok_gram(n, banned)]
        if not found:
            found = [n for n in range(1, high + 2501) if ok_gram(n, banned)]
        offered = bag.pick(found)
        return [(offered, offered), (offered, 0)]
    found = meal_pairs(low, high, banned, kind)
    if not found:
        found = meal_pairs(1, high + 2500, banned, kind)
    pool = list(found)
    chosen = []
    for _ in range(count):
        if not pool:
            pool = list(found)
        item = bag.pick(pool)
        chosen.append(item)
        pool = [pair for pair in pool if pair != item]
    return chosen


def cap_sentence(line):
    return line[0].upper() + line[1:] + "."


def meal_line(name, label, offered, eaten, pattern):
    shown_o = fmt_g(offered)
    shown_e = fmt_g(eaten)
    if pattern == 0:
        return f"For the {label} feeding the offered portion was set at {shown_o} g, and {name} ate {shown_e} g."
    if pattern == 1:
        return f"{label} pan: offered scoop poured to {shown_o} g, and {name} ate {shown_e} g."
    if pattern == 2:
        return f"For the {label} bowl the offered feed was placed at {shown_o} g, and {name} ate {shown_e} g."
    if pattern == 3:
        return f"The bowl {label} held an offered serving of {shown_o} g and {name} ate {shown_e} g."
    if pattern == 4:
        return f"The {label} ration card lists an offered fill of {shown_o} g and {name} ate {shown_e} g."
    if pattern == 5:
        return f"{label} bowl on the card: the offered amount was poured at {shown_o} g and {name} ate {shown_e} g."
    if pattern == 6:
        return f"{label} the offered portion went into the pan at {shown_o} g and {name} ate {shown_e} g."
    if pattern == 7:
        return f"On {label} the offered fill was marked {shown_o} g and {name} ate {shown_e} g."
    if pattern == 8:
        return f"The {label} pan had the offered amount of {shown_o} g and {name} ate {shown_e} g."
    return f"{label} pan, offered heap tipped in at {shown_o} g, and {name} ate {shown_e} g."


def render(index, info):
    name = info["name"]
    species = info["species"]
    date = info["date"]
    keeper = info["keeper"]
    place = info["place"]
    pw = info["pw"]
    cw = info["cw"]
    meals = info["meals"]
    lines = info["lines"]
    notes = " ".join(cap_sentence(line) for line in lines)
    if index == 0:
        labels = ["sunrise", "midday", "afternoon", "evening"]
        body = [meal_line(name, labels[i], o, e, 0) for i, (o, e) in enumerate(meals)]
        return " ".join([
            f"Night handover filed by {keeper} at {place}.",
            f"This page records {name}, the {species}, for {date}.",
            "The handover keeps the health, diet, and behavior notes from the shift.",
            notes,
            f"On the earlier visit the aisle scale read {pw} kg, and the scale tonight read {cw} kg.",
            " ".join(body),
            "The page was filed in the day book before lights-out.",
        ])
    if index == 1:
        labels = ["Sunrise", "Midday", "Afternoon", "Evening"]
        body = [meal_line(name, labels[i], o, e, 1) for i, (o, e) in enumerate(meals)]
        yard = " ".join("Note from the yard: " + cap_sentence(line) for line in lines)
        return "\n".join([
            f"WHITEBOARD COPY from the feed room at {place}.",
            f"Animal chalked on the board: {name}.",
            f"Breed chalked under the name: {species}.",
            f"Day stamp: {date}.",
            f"Copied by {keeper} into the day book.",
            "The board holds health, diet, and behavior for the day.",
            *body,
            yard,
            f"Scale column, earlier reading {pw} kg, reading just taken {cw} kg.",
            "Chalk wiped after the copy was filed.",
        ])
    if index == 2:
        labels = ["first", "second", "third", "fourth"]
        body = [meal_line(name, labels[i], o, e, 2) for i, (o, e) in enumerate(meals)]
        return " ".join([
            f"Boarding file letter from {place}.",
            f"{keeper} writing to the file for {date}.",
            f"The animal this letter covers is {name}, listed as {species}, on this yard.",
            "I am writing up health, diet, and behavior so the file stays complete.",
            " ".join(body),
            f"The figure from the earlier weigh-in read {pw} kg, and the figure taken today read {cw} kg.",
            notes,
            "Please file this letter with the other day pages.",
        ])
    if index == 3:
        labels = ["before work", "at the break", "after the lesson", "at shutdown"]
        body = [meal_line(name, labels[i], o, e, 3) for i, (o, e) in enumerate(meals)]
        return " ".join([
            f"Session card, {place}. Trainer {keeper}.",
            f"Subject {name}. Kind {species}. Session day {date}.",
            "Work notes come first, then the bowls, then the scale.",
            notes,
            " ".join(body),
            f"The scale at the end of the session read {cw} kg. The earlier card read {pw} kg.",
            "Card filed with the other health, diet, and behavior pages.",
        ])
    if index == 4:
        labels = ["morning", "noon", "afternoon", "night"]
        body = [meal_line(name, labels[i], o, e, 4) for i, (o, e) in enumerate(meals)]
        return " ".join([
            f"Rehab clipboard at {place}.",
            f"Attendant {keeper} filed the sheet for {name}, the {species}, dated {date}.",
            f"Scale box: the earlier day read {pw} kg and this morning read {cw} kg, platform dry.",
            " ".join(body),
            notes,
            "Clipboard page keeps health, diet, and behavior for the rehab file.",
        ])
    if index == 5:
        labels = ["First", "Second", "Third", "Fourth"]
        body = [meal_line(name, labels[i], o, e, 5) for i, (o, e) in enumerate(meals)]
        return "\n\n".join([
            f"Stapled yard packet, {place}, filed by {keeper}.",
            f"Slip one, scale room. {name} stood on the scale on {date}. Breed on the slip: {species}. The earlier mark read {pw} kg. The mark taken today read {cw} kg.",
            "Slip two, bowl card for the same animal. " + " ".join(body),
            "Slip three, pencil from the yard. " + notes,
            "The packet keeps health, diet, and behavior together for the file.",
        ])
    if index == 6:
        labels = ["At sunrise", "At midday", "In the afternoon", "In the evening"]
        bits = [
            f"Diary page kept at {place}.",
            f"{keeper} kept the page for {name}, the {species}, on {date}.",
            "The diary is where health, diet, and behavior get written in the order they happened.",
        ]
        meal_i = 0
        note_i = 0
        turn = 0
        while meal_i < len(meals) or note_i < len(lines):
            if turn % 2 == 0 and meal_i < len(meals):
                offered, eaten = meals[meal_i]
                bits.append(meal_line(name, labels[meal_i], offered, eaten, 6))
                meal_i += 1
            elif note_i < len(lines):
                bits.append(cap_sentence(lines[note_i]))
                note_i += 1
            else:
                offered, eaten = meals[meal_i]
                bits.append(meal_line(name, labels[meal_i], offered, eaten, 6))
                meal_i += 1
            turn += 1
        bits.append(f"Before the page closed, the earlier scale read {pw} kg and the evening scale read {cw} kg.")
        return " ".join(bits)
    if index == 7:
        labels = ["row one", "row two", "row three", "row four"]
        body = [meal_line(name, labels[i], o, e, 7) for i, (o, e) in enumerate(meals)]
        return " ".join([
            f"Ruled sheet from {place}, filled by {keeper} with the columns scrambled.",
            f"Kind column: {species}.",
            " ".join(body),
            notes,
            f"Name column, filled last: {name}.",
            f"Day column: {date}.",
            f"Earlier scale column read {pw} kg and the column for today read {cw} kg.",
            "The sheet is the health, diet, and behavior record for the file.",
        ])
    if index == 8:
        labels = ["morning", "noon", "afternoon", "night"]
        body = [meal_line(name, labels[i], o, e, 8) for i, (o, e) in enumerate(meals)]
        return " ".join([
            f"Addendum filed after the yard visit at {place}.",
            notes,
            f"The animal on the addendum is {name}, the {species}, and the day is {date}.",
            f"Writer {keeper} signed the bottom.",
            " ".join(body),
            f"Walking back, the earlier book figure read {pw} kg and the stand on the scale today read {cw} kg.",
            "Filed so health, diet, and behavior stay on one page.",
        ])
    labels = ["Dawn", "Noon", "Later", "Last"]
    body = [meal_line(name, labels[i], o, e, 9) for i, (o, e) in enumerate(meals)]
    penciled = " ".join("Pencil: " + cap_sentence(line) for line in lines)
    return " ".join([
        f"Week board at {place}, cell dated {date}, pencil by {keeper}.",
        penciled,
        f"Hook scale, earlier day read {pw} kg, cell for today read {cw} kg.",
        " ".join(body),
        f"Under the cell: {name}, {species}.",
        "Copied onto the permanent card so health, diet, and behavior are not lost.",
    ])


def build(seed, index):
    bag = Bag(seed, index * 20000)
    kind, mode, count, note_kinds, pool = PLANS[index % len(PLANS)]
    species, wlo, whi, glo, ghi = bag.pick(pool)
    name = bag.pick([item for item in NAMES if item.casefold() not in species.casefold()])
    keeper = bag.pick(KEEPERS)
    place = bag.pick(PLACES)
    when = datetime.date(2024, 3, 4) + datetime.timedelta(days=bag.rint(0, 600))
    banned = {when.year, when.month, when.day}
    prev_t, curr_t = choose_weights(bag, wlo, whi, mode, banned)
    banned.add(prev_t // 10)
    banned.add(curr_t // 10)
    meals = choose_meals(bag, kind, count, glo, ghi, banned)
    lines = []
    for note_kind in note_kinds:
        cue = bag.pick(CUES[note_kind])
        lines.append(SENTENCES[cue].format(name=name, keeper=keeper))
    pw = fmt_w(prev_t)
    cw = fmt_w(curr_t)
    text = render(index % 10, {
        "name": name,
        "species": species,
        "date": when.isoformat(),
        "keeper": keeper,
        "place": place,
        "pw": pw,
        "cw": cw,
        "meals": meals,
        "lines": lines,
    })
    return {
        "id": f"v-946-{index:02d}",
        "sample_no": 946,
        "input": text,
        "facts": {
            "animal_name": name,
            "species": species,
            "record_date": when.isoformat(),
            "previous_weight_kg": json.loads(pw),
            "current_weight_kg": json.loads(cw),
            "meals": [{"offered_g": offered, "eaten_g": eaten} for offered, eaten in meals],
            "notes": [{"observation": note_kind} for note_kind in note_kinds],
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        print(json.dumps(build(args.seed, index), ensure_ascii=False))


if __name__ == "__main__":
    main()
