import argparse
import datetime
import hashlib
import json

NAMES = ["Juno", "Copper", "Biscuit", "Maple", "Scout", "Pepper", "Luna", "Bruno", "Ziggy", "Willow",
         "Atlas", "Mocha", "Nova", "Rusty", "Poppy", "Thor", "Hazel", "Echo", "Sable", "Finn",
         "Daisy", "Koda", "Ember", "Orion", "Clover", "Tango", "Mabel", "Rio", "Pixel", "Sunny",
         "Gizmo", "Juniper", "Domino", "Skye", "Moose", "Pearl", "Bandit"]

# species, weight low kg, weight high kg, offered low g, offered high g, step g
SPECIES = [
    ("Labrador Retriever", 25.0, 34.0, 300, 500, 10),
    ("Border Collie", 14.0, 22.0, 200, 350, 10),
    ("German Shepherd", 28.0, 38.0, 350, 550, 10),
    ("Quarter Horse", 450.0, 540.0, 2000, 3500, 50),
    ("Arabian Horse", 380.0, 460.0, 1800, 3000, 50),
    ("Shetland Pony", 150.0, 230.0, 1200, 2000, 50),
    ("Clydesdale", 700.0, 850.0, 3000, 5000, 50),
    ("Bottlenose Dolphin", 190.0, 230.0, 3000, 6000, 50),
    ("California Sea Lion", 90.0, 130.0, 2500, 4500, 50),
    ("African Grey Parrot", 0.4, 0.5, 30, 60, 5),
    ("Blue and Gold Macaw", 0.9, 1.2, 40, 80, 5),
    ("Domestic Shorthair Cat", 3.5, 5.5, 60, 100, 5),
    ("Ferret", 0.8, 1.4, 40, 70, 5),
    ("Alpaca", 55.0, 80.0, 800, 1500, 50),
    ("Nubian Goat", 50.0, 70.0, 700, 1200, 50),
    ("Beagle", 9.0, 13.0, 120, 220, 10),
    ("Standard Poodle", 20.0, 30.0, 250, 400, 10),
    ("Rottweiler", 40.0, 55.0, 500, 700, 10),
    ("Siberian Husky", 20.0, 27.0, 300, 450, 10),
    ("Welsh Cob", 300.0, 400.0, 1500, 2600, 50),
]

OBS = ["lameness", "vomiting", "wound_check", "vaccine_given", "appetite_loss", "diet_change",
       "supplement_added", "aggression", "fear_response", "pacing", "cue_response"]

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

TAILS = ["during the morning session", "in the exercise yard", "after transport", "on the lead walk",
         "before the evening round", "in the home stall", "at the training gate", "while loading",
         "after the midday rest"]

SITES = ["North Barn", "Kennel Block B", "Paddock Unit 3", "Aquatic Hall", "Stable Row 2", "Aviary Wing"]
MEAL_TIMES = ["06:30", "08:00", "11:45", "14:30", "17:00", "20:30"]
NOTE_TIMES = ["07:10", "08:40", "09:25", "10:50", "12:15", "13:30", "15:05", "16:20", "18:10", "19:45"]
WP = ["prior weight", "previous weight", "last recorded weight", "earlier weight", "prev wt"]
WC = ["weight today", "current weight", "today's weight", "scale reading today", "current wt"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def u(self):
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.i}".encode()).digest()
        self.i += 1
        return int.from_bytes(h[:8], "big")

    def pick(self, seq):
        return seq[self.u() % len(seq)]

    def rng(self, a, b):
        return a + self.u() % (b - a + 1)


def shuffle(r, seq):
    keys = [(r.u(), i) for i in range(len(seq))]
    keys.sort()
    return [seq[i] for _, i in keys]


def sample_sorted(r, seq, k):
    keys = sorted((r.u(), i) for i in range(len(seq)))[:k]
    idxs = sorted(i for _, i in keys)
    return [seq[i] for i in idxs]


def cap(s):
    return s[0].upper() + s[1:]


def art(w):
    return "an" if w[0] in "AEIOU" else "a"


def fmt(v, comma):
    return f"{v:,}" if comma else str(v)


def meal_phrase(form, o, e):
    if form == 0:
        return f"{o} g offered, {e} g eaten"
    if form == 1:
        return f"fed {o} g, consumed {e} g"
    if form == 2:
        return f"ration {o} g, finished {e} g"
    return f"{e} g eaten of {o} g offered"


def note_text(r, cue, t, style):
    tail = r.pick(TAILS)
    if style == 0:
        return f"{t} - {cue} {tail}"
    if style == 1:
        return f"{t} {cue}, {tail}"
    return f"{t}: {cue} {tail}"


def build(seed, n, total):
    idx = seed * total + n
    r = R(seed, n)
    name = NAMES[(idx * 5) % len(NAMES)]
    sp, wlo, whi, olo, ohi, step = r.pick(SPECIES)
    date = (datetime.date(2025, 1, 1) + datetime.timedelta(days=r.rng(0, 720))).isoformat()
    wc = idx % 3
    ic = (idx // 3) % 3
    lc = (idx + idx // 3 + idx // 9) % 3
    comma = r.u() % 2 == 0

    # weights
    dec = 1 if wlo >= 3 else 2
    scale = 10 ** dec
    pwi = r.rng(round(wlo * scale), round(whi * scale))
    if wc == 2:
        mx = max(1, pwi * 30 // 10000)
        delta = 0 if r.u() % 3 == 0 else r.rng(0, mx)
        sign = 1 if r.u() % 2 == 0 else -1
    else:
        delta = max(1, pwi * r.rng(50, 700) // 10000)
        sign = 1 if wc == 0 else -1
    cwi = pwi + sign * delta
    if cwi < 1:
        cwi = pwi
    pw_s = f"{pwi / scale:.{dec}f}"
    cw_s = f"{cwi / scale:.{dec}f}"
    pw_v = round(pwi / scale, dec)
    cw_v = round(cwi / scale, dec)

    # meals
    m = 1 + r.u() % 4
    mtimes = sample_sorted(r, MEAL_TIMES, m)
    base = max(step, (r.rng(olo, ohi) // step) * step)
    meals = []
    for _ in range(m):
        if r.u() % 2 == 0:
            o = base
        else:
            o = max(step, (r.rng(olo, ohi) // step) * step)
        if ic == 0:
            e = o if r.u() % 4 else o - o * r.rng(1, 4) // 100
        elif ic == 1:
            e = o * r.rng(55, 90) // 100
        else:
            e = 0 if r.u() % 4 == 0 else o * r.rng(0, 45) // 100
        e = max(0, min(o, e))
        meals.append((o, e))

    # notes
    k = 1 + r.u() % 4
    first = OBS[idx % len(OBS)]
    others = [o for o in OBS if o != first]
    chosen = [first] + sample_sorted(r, shuffle(r, others), k - 1)
    chosen = shuffle(r, chosen)
    ntimes = sample_sorted(r, NOTE_TIMES, len(chosen))
    nstyle = r.u() % 3
    note_lines = []
    for obs, t in zip(chosen, ntimes):
        cue = r.pick(CUES[obs])
        note_lines.append((t, cue, note_text(r, cue, t, nstyle)))

    pl = r.pick(WP)
    cl = r.pick(WC)
    site = r.pick(SITES)
    code = f"R-{r.rng(10, 99)}"
    mform = r.u() % 4

    if lc == 0:
        # register / table
        if r.u() % 2 == 0:
            head = f"{name} | {sp} | {date} | {site}\nDAILY CARE LOG"
        else:
            head = f"DAILY CARE LOG - {site}\nAnimal: {name}   Species: {sp}   Log date: {date}"
        if r.u() % 2 == 0:
            wl = f"Weights - {cap(pl)} (kg): {pw_s} | {cap(cl)} (kg): {cw_s} | scale 2, platform dry"
        else:
            wl = f"Weights - {cap(cl)} (kg): {cw_s} | {cap(pl)} (kg): {pw_s} | scale 2, platform dry"
        swap = r.u() % 2 == 0
        hdr = r.pick([["Meal", "Time", "Offered (g)", "Eaten (g)", "Ration"],
                      ["#", "Time", "Qty offered g", "Qty eaten g", "Ration"],
                      ["Feed", "Time", "Fed (g)", "Eaten (g)", "Ration"]])
        if swap:
            hdr = [hdr[0], hdr[1], hdr[3], hdr[2], hdr[4]]
        mlines = [" | ".join(hdr)]
        for i, ((o, e), t) in enumerate(zip(meals, mtimes), 1):
            a, b = fmt(o, comma), fmt(e, comma)
            if swap:
                a, b = b, a
            mlines.append(f"{i} | {t} | {a} | {b} | {code}")
        blocks = [wl, "\n".join(mlines)]
        if r.u() % 2 == 0:
            blocks = blocks[::-1]
        nh = r.pick(["Care notes:", "Notes:", "Observations and care notes:"])
        nb = nh + "\n" + "\n".join("- " + x[2] for x in note_lines)
        text = head + "\n\n" + "\n\n".join(blocks) + "\n\n" + nb
    elif lc == 1:
        # running prose
        v = r.u() % 3
        if v == 0:
            opening = (f"{name} is {art(sp)} {sp} in our {site} string. On {date} {name} was weighed at "
                       f"{cw_s} kg, compared with {pw_s} kg at the earlier weigh-in.")
        elif v == 1:
            opening = (f"Daily log for {date}. Today {name}, {art(sp)} {sp}, came in at {cw_s} kg, "
                       f"against {pw_s} kg at the previous weigh-in.")
        else:
            opening = (f"On {date} the {sp} called {name} stood on the scale at {site} and read {cw_s} kg; "
                       f"the last weight on file was {pw_s} kg.")
        ms = []
        for i, ((o, e), t) in enumerate(zip(meals, mtimes), 1):
            ms.append(f"Meal {i} at {t}: {meal_phrase(mform, fmt(o, comma), fmt(e, comma))}.")
        ns = []
        for t, cue, _ in note_lines:
            tail = r.pick(TAILS)
            ns.append(f"At {t}: {cue} {tail}.")
        text = opening + " " + " ".join(ms) + " Notes for the day. " + " ".join(ns)
    else:
        # packet of short documents
        slip = r.rng(1000, 9999)
        d1 = (f"SCALE SLIP {slip} - scale B, platform dry. Animal: {name} / {sp}, weighed {date}. "
              f"{cap(pl)} {pw_s} kg; {cl} {cw_s} kg.")
        fl = [f"FEED SHEET - lot {code}, dry ration, {site}."]
        for i, ((o, e), t) in enumerate(zip(meals, mtimes), 1):
            fl.append(f"Meal {i} at {t}: {meal_phrase(mform, fmt(o, comma), fmt(e, comma))}.")
        shift = r.pick(["AM", "PM", "day"])
        nl = [f"HANDLER NOTES ({shift} shift)"] + [x[2] for x in note_lines]
        text = d1 + "\n\n" + "\n".join(fl) + "\n\n" + "\n".join(nl)

    facts = {
        "animal_name": name,
        "species": sp,
        "record_date": date,
        "previous_weight_kg": pw_v,
        "current_weight_kg": cw_v,
        "meals": [{"offered_g": o, "eaten_g": e} for o, e in meals],
        "notes": [{"observation": o} for o in chosen],
    }
    return {"id": f"d-s{seed}-t946-{n:02d}", "sample_no": 946, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = build(a.seed, n, a.per_task)
        key = " ".join(row["input"].lower().split())
        bump = 0
        while key in seen:
            bump += 1
            row = build(a.seed, n, a.per_task)
            row["input"] += f"\nLog ref {a.seed}{n}{bump}"
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
