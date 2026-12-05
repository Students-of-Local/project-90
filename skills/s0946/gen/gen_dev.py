import argparse
import hashlib
import json
import datetime


class S:
    def __init__(self, tag):
        self.tag = tag
        self.n = 0

    def int(self, m):
        d = hashlib.sha256(f"{self.tag}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(d[:8], 'big') % m

    def pick(self, seq):
        return seq[self.int(len(seq))]


NAMES = [
    "Juniper", "Blue Moon", "Nina", "Biscuit", "Copper", "Willow", "Maple Leaf", "Tango", "Pepper",
    "Sunny", "Clover", "Ziggy", "Olive", "Rusty", "Dakota", "Misty Dawn", "Pippin", "Hazel",
    "Bruno", "Luna", "Fig", "Marlowe", "Echo", "Saffron", "Tilly", "Gus", "Red Fern", "Poppy",
    "Atlas", "Wren", "Moxie", "Basil", "Sable", "Cricket", "Mocha", "Orion", "Daisy Mae", "Pebble",
    "Ember", "Harbor", "Nutmeg", "Quincy", "Roo", "Silver Birch", "Thistle", "Waffles", "Yarrow",
    "Zephyr", "Cosmo", "Dune", "Finch", "Granite", "Honey Bear", "Indigo", "Jasper", "Kiwi",
    "Lark", "Mabel", "Neptune", "Opal",
]

# (species, wunit, wlo, whi, wdec, funit, flo, fhi, fdec)
PROFILES = [
    (["ferret", "hedgehog", "rat", "parrot"], "g", 350, 1250, 0, "g", 15, 60, 0),
    (["rabbit", "kitten"], "kg", 1, 5, 2, "g", 30, 120, 0),
    (["border collie", "beagle", "labrador"], "kg", 8, 38, 1, "g", 250, 1400, 0),
    (["spaniel", "terrier"], "lb", 18, 85, 1, "cups", 1, 4, 1),
    (["quarter horse", "pony"], "lb", 800, 1300, 0, "lb", 8, 22, 1),
    (["great dane", "shepherd"], "g", 22000, 42000, 0, "g", 600, 1800, 0),
    (["sea lion", "dolphin"], "kg", 90, 250, 1, "kg", 4, 12, 1),
    (["cat"], "oz", 80, 180, 1, "oz", 3, 9, 1),
]

PCTS = [0, 0, 0.5, -0.5, 1, -1, 2, -2, 3, -3, 5, -5, 8, -8, 12, -15, 2.5, -2.5, 4, -4]
RATIOS = [1.0, 1.0, 0.95, 0.9, 0.85, 0.8, 0.75, 0.7, 0.6, 0.5, 0.45, 0.3, 0.1, 0.0]
BRATIOS = [1.0, 0.9, 0.8, 0.8, 0.7, 0.6, 0.5, 0.5, 0.4, 0.3, 0.2, 0.0]
ATTS = [5, 8, 10, 10, 12, 15, 20, 25]
SKILLS = ["recall", "sit-stay", "target touch", "crate entry", "station", "heel work", "loading ramp"]
NOTES = [
    "relaxed and calm", "eager at the start", "tired near the end", "bowl cleaned afterwards",
    "no limping seen", "distracted by noise outside", "coat looks glossy", "handler switched halfway",
    "ears clean", "quiet morning", "weather mild", "slightly restless", "good focus", "bowl topped up",
    "alert and curious", "settled quickly",
]
HANDLERS = ["AB", "JT", "MK", "RS", "LP", "DW", "CH", "NV"]
TITLES = ["daily care register", "care and training log", "handler's daily log", "husbandry record sheet"]

CATS = ["health", "diet", "behavior"]


def num(x):
    x = round(x, 4)
    return int(x) if x == int(x) else x


def fmt(x, comma):
    x = num(x)
    return f"{x:,}" if comma else str(x)


def rng_val(s, lo, hi, dec):
    sc = 10 ** dec
    return (lo * sc + s.int((hi - lo) * sc + 1)) / sc


def detail(e, comma, unit):
    v = fmt(e['value'], comma)
    b = fmt(e['baseline'], comma)
    t = e['t']
    u = unit
    sk = e['skill']
    if e['category'] == 'health':
        return [
            f"weigh-in on the scale: {v} {u}, previous weigh-in {b} {u}",
            f"body weight {v} {u} (previous {b} {u})",
            f"weight check {v} {u}; prior reading {b} {u}",
            f"scale read {v} {u} vs {b} {u} at the previous weigh-in",
            f"weigh-in BW {v} {u}, prev BW {b} {u}",
        ][t]
    if e['category'] == 'diet':
        return [
            f"fed {b} {u} at the meal, ate {v} {u}",
            f"meal: ration of {b} {u} offered, {v} {u} eaten",
            f"ate {v} {u} of the {b} {u} ration",
            f"offered {b} {u}; qty eaten {v} {u}",
            f"meal of {b} {u} was offered and the animal ate {v} {u}",
        ][t]
    return [
        f"training session on {sk}: {v} correct responses in {b} trials",
        f"recall drill, {v} of {b} reps correct",
        f"{sk} session with {b} reps, {v} correct responses",
        f"trials {b}, correct responses {v} ({sk})",
        f"recall drill: {v}/{b} correct",
    ][t]


def cap(x):
    return x[0].upper() + x[1:]


def render_table(s, name, species, es, name_first, with_time):
    title = s.pick(TITLES)
    out = []
    out.append(f"{name} - {title}" if name_first else f"{cap(title)}, animal: {name}")
    if s.int(2):
        out.append(f"Species: {species}")
    o = s.int(3)
    lab = s.int(2)
    orders = [
        ['date', 'time', 'entry', 'by', 'note'],
        ['by', 'date', 'time', 'entry', 'note'],
        ['entry', 'note', 'date', 'time'],
    ]
    labs = [
        {'date': 'Date', 'time': 'Time', 'entry': 'Entry', 'by': 'Handler', 'note': 'Notes'},
        {'date': 'Day', 'time': 'At', 'entry': 'Observation', 'by': 'By', 'note': 'Remarks'},
    ][lab]
    keys = [k for k in orders[o] if with_time or k != 'time']
    out.append(" | ".join(labs[k] for k in keys))
    for e in es:
        c = {'date': e['date'], 'time': e['tm'], 'entry': e['detail'], 'by': e['by'], 'note': e['note']}
        out.append(" | ".join(c[k] for k in keys))
    out.append("Reviewed by the head keeper.")
    return "\n".join(out)


def render_prose(s, name, species, es, name_first, with_time):
    if name_first:
        intro = f"{name} is a {species} in my care, and this is what I wrote down over the last few days."
    else:
        intro = f"Here is what I wrote down over the last few days for {name}, a {species} in my care."
    sents = []
    for e in es:
        at = f" at {e['tm']}" if with_time else ""
        d = e['date']
        sv = e['sv']
        if sv == 0:
            sents.append(f"On {d}{at} I noted: {e['detail']}. {cap(e['note'])}.")
        elif sv == 1:
            sents.append(f"{d}{at} - {e['detail']}. {cap(e['note'])}.")
        else:
            sents.append(f"Then on {d}{at} ({e['by']} on duty) the entry reads: {e['detail']}. {cap(e['note'])}.")
    paras = [intro]
    for k in range(0, len(sents), 3):
        paras.append(" ".join(sents[k:k + 3]))
    return "\n\n".join(paras)


def render_packet(s, name, species, es, name_first, with_time):
    out = []
    out.append(f"{name}: care packet" if name_first else f"Care packet for {name} ({species})")
    o = s.int(3)
    titles = {
        'health': ["Vet-room sheet", "Handling-room sheet"],
        'diet': ["Kitchen card", "Feed-room card"],
        'behavior': ["Training notebook", "Field notebook page"],
    }
    for e in es:
        at = f" {e['tm']}" if with_time else ""
        ti = titles[e['category']][e['sv'] % 2]
        blk = [f"== {ti} =="]
        if o == 0:
            blk += [f"Date: {e['date']}{at}", f"Handler: {e['by']}", f"Result: {e['detail']}", f"Remarks: {e['note']}"]
        elif o == 1:
            blk += [f"Result: {e['detail']}", f"Remarks: {e['note']}", f"Logged {e['date']}{at} by {e['by']}"]
        else:
            blk += [f"{e['date']}{at} / {e['by']}", e['detail'], e['note']]
        out.append("\n".join(blk))
    return "\n\n".join(out)


def build(seed, i, n_per):
    s = S(f"{seed}-{i}")
    name = NAMES[(seed * n_per + i) % len(NAMES)]
    species_list, wunit, wlo, whi, wdec, funit, flo, fhi, fdec = s.pick(PROFILES)
    species = s.pick(species_list)
    sizes = [4, 6, 3, 5, 8, 2, 7, 4, 5, 1]
    n = sizes[(i + seed * 3) % 10]
    if n >= 3:
        perms = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]]
        cats = [CATS[k] for k in s.pick(perms)]
        cats += [s.pick(CATS) for _ in range(n - 3)]
        keyed = sorted(range(n), key=lambda k: (k >= 3) * s.int(1000) + (k < 3) * k)
        cats = [cats[k] for k in keyed]
    else:
        cats = [s.pick(CATS) for _ in range(n)]
    comma = s.int(2) == 1
    with_time = s.int(5) < 2
    name_first = s.int(2) == 0
    layout = (i + seed) % 3
    date = datetime.date(2025, 10, 1) + datetime.timedelta(days=s.int(240))
    prev_w = None
    es = []
    for c in cats:
        if c == 'health':
            if prev_w is None:
                base = rng_val(s, wlo, whi, wdec)
            else:
                base = prev_w
            p = s.pick(PCTS)
            val = round(base * (1 + p / 100.0), wdec)
            if val <= 0:
                val = base
            prev_w = val
            unit = wunit
        elif c == 'diet':
            base = rng_val(s, flo, fhi, fdec)
            val = min(round(base * s.pick(RATIOS), fdec), base)
            unit = funit
        else:
            base = s.pick(ATTS)
            val = min(int(round(base * s.pick(BRATIOS))), base)
            unit = ''
        e = {
            'date': date.isoformat(), 'category': c, 'value': num(val), 'baseline': num(base),
            't': s.int(5), 'skill': s.pick(SKILLS), 'tm': f"{6 + s.int(12):02d}:{s.pick(['00', '15', '30', '45'])}",
            'by': s.pick(HANDLERS), 'note': s.pick(NOTES), 'sv': s.int(3),
        }
        e['detail'] = detail(e, comma, unit)
        es.append(e)
        date = date + datetime.timedelta(days=1 + (s.int(5) > 2) * (1 + s.int(2)))
    if layout == 0:
        text = render_table(s, name, species, es, name_first, with_time)
    elif layout == 1:
        text = render_prose(s, name, species, es, name_first, with_time)
    else:
        text = render_packet(s, name, species, es, name_first, with_time)
    facts = {
        'animal_name': name,
        'entries': [
            {'date': e['date'], 'category': e['category'], 'value': e['value'], 'baseline': e['baseline']}
            for e in es
        ],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        text, facts = build(a.seed, i, a.per_task)
        row = {
            'id': f"d-s{a.seed}-t946-{i:02d}",
            'sample_no': 946,
            'input': text,
            'facts': facts,
        }
        print(json.dumps(row))


if __name__ == '__main__':
    main()
