import argparse
import hashlib
import json
import datetime

PRE = ["Harbor", "Cedar Ridge", "Northgate", "Willow Creek", "Ridgeview", "Lakeshore", "Pinecrest", "Summit", "Orchard", "Bayside", "Granite", "Maple Hollow", "Stonebridge", "Eastfield"]
MID = ["Biomedical", "Veterinary", "Research", "Comparative Medicine", "Animal Care", "Pharmacology", "Neuroscience", "Vivarium"]
SUF = ["Institute", "Center", "Laboratory", "Clinic", "Facility", "Unit", "Co"]
SPECIES = [("mouse", "mice"), ("rat", "rats"), ("rabbit", "rabbits"), ("guinea pig", "guinea pigs"), ("hamster", "hamsters"), ("ferret", "ferrets"), ("gerbil", "gerbils"), ("dog", "dogs"), ("cat", "cats"), ("pig", "pigs"), ("sheep", "sheep")]
FISH = ("zebrafish", "zebrafish")
NOTES = ["checked", "water refilled", "cage change due", "quarantine hold", "health check done", "feed restocked", "bedding changed", "no issues"]
TOTAL_LABELS = ["Total animals", "Grand total", "Census total", "Total headcount", "TOTAL ANIMALS ON HAND"]
COUNT_LABELS = ["Qty", "Animals", "Head count", "No. housed"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def r(self, m):
        self.k += 1
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        return int(h[:10], 16) % m

    def pick(self, lst):
        return lst[self.r(len(lst))]


def num(x, comma):
    return f"{x:,}" if comma and x >= 1000 else str(x)


def sp(s, c):
    return s[1] if c != 1 else s[0]


def make_rooms(g):
    nr = 2 + g.r(5)
    style = g.r(4)
    ids = []
    used = set()
    while len(ids) < nr:
        if style == 0:
            rid = f"Room {1 + g.r(9)}{'ABCDEF'[g.r(6)]}"
        elif style == 1:
            rid = f"Room {101 + g.r(320)}"
        elif style == 2:
            rid = f"Suite {1 + g.r(9)}{'ABCDEF'[g.r(6)]}"
        else:
            rid = f"Holding Room {1 + g.r(30)}"
        if rid in used:
            continue
        used.add(rid)
        ids.append(rid)
    big_fish = g.r(5) == 0
    rooms = []
    for i, rid in enumerate(ids):
        if i > 0 and g.r(9) == 0:
            rooms.append((rid, []))
            continue
        nsp = 1 + g.r(3)
        chosen = []
        pool = list(SPECIES)
        for j in range(nsp):
            s = pool.pop(g.r(len(pool)))
            chosen.append((s, 1 + g.r(45)))
        if big_fish and i == 0:
            chosen = [(FISH, 1000 + g.r(2200))] + chosen[:1]
        rooms.append((rid, chosen))
    return rooms


def table_cell(spl, comma):
    if not spl:
        return "none"
    return "; ".join(f"{sp(s, c)} {num(c, comma)}" for s, c in spl)


def prose_phrase(spl, comma):
    parts = [f"{num(c, comma)} {sp(s, c)}" for s, c in spl]
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def make_date(g):
    d = datetime.date(2023, 1, 1) + datetime.timedelta(days=g.r(700))
    if g.r(2):
        return d.isoformat()
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def build(seed, n):
    g = R(seed, n)
    fac = f"{g.pick(PRE)} {g.pick(MID)} {g.pick(SUF)}"
    rooms = make_rooms(g)
    comma = g.r(2) == 1
    subs = [sum(c for _, c in spl) for _, spl in rooms]
    total = sum(subs)
    date = make_date(g)
    code = f"AC-{100 + g.r(900)}"
    rec = f"CEN-{seed}{n:02d}{g.r(90) + 10}"
    tl = g.pick(TOTAL_LABELS)
    cl = g.pick(COUNT_LABELS)
    layout = (n + seed) % 3
    tech = g.pick(["M.R.", "T.K.", "J.L.", "S.P.", "A.D."])
    T = num(total, comma)
    lines = []
    if layout == 0:
        order = g.r(2)
        sep = " | " if g.r(2) else "\t"
        if g.r(2):
            lines.append(f"{fac} - daily room census sheet")
            lines.append(f"Site code {code}   Record {rec}")
        else:
            lines.append("DAILY ROOM CENSUS SHEET")
            lines.append(f"Facility: {fac}, site code {code}   Record {rec}")
        lines.append(f"Census date: {date}   Counted by: tech {tech}")
        lines.append("")
        if order == 0:
            lines.append(sep.join(["Room", "Species counts", cl, "Status"]))
        else:
            lines.append(sep.join(["Room", cl, "Remarks", "Species counts"]))
        for (rid, spl), sub in zip(rooms, subs):
            cell = table_cell(spl, comma)
            note = g.pick(NOTES)
            if order == 0:
                lines.append(sep.join([rid, cell, num(sub, comma), note]))
            else:
                lines.append(sep.join([rid, num(sub, comma), note, cell]))
        lines.append("")
        lines.append(f"{tl}: {T}")
        lines.append(f"Sheet reviewed by the attending veterinarian; next count due in {1 + g.r(14)} days.")
    elif layout == 1:
        v = g.r(3)
        if v == 0:
            intro = f"{fac} filed its animal census for {date}. The husbandry team walked every room (record {rec}, site code {code})."
        elif v == 1:
            intro = f"This is the {date} room-by-room animal census prepared by the husbandry team at {fac}, record {rec}, site code {code}."
        else:
            intro = f"Census note, {date}: the animal care staff at {fac} counted every room and logged the result under record {rec}."
        lines.append(intro)
        sents = []
        for (rid, spl), sub in zip(rooms, subs):
            if not spl:
                sents.append(g.pick([f"{rid} was empty this round, 0 animals.", f"Nothing was housed in {rid}, so its count is 0 animals."]))
                continue
            ph = prose_phrase(spl, comma)
            sc = num(sub, comma)
            t = g.r(3)
            if t == 0:
                sents.append(f"In {rid}, staff counted {ph}, which makes {sc} animals.")
            elif t == 1:
                sents.append(f"{rid} holds {ph}; the room total is {sc}.")
            else:
                sents.append(f"{rid} came to {sc} animals ({ph}).")
        lines.append(" ".join(sents))
        lines.append(f"Altogether the census lists {T} animals on hand across {len(rooms)} rooms ({tl.lower()}). Counts were taken by tech {tech}.")
    else:
        lines.append("=== DOCUMENT 1: Census cover note ===")
        lines.append("To: Attending veterinarian")
        lines.append("From: Animal care supervisor")
        lines.append(f"Re: census for {fac}, ref code {code}")
        lines.append(f"Date: {date}   File {rec}")
        lines.append("Room count slips are attached; please check the reconciliation before filing.")
        lines.append("")
        lines.append("=== DOCUMENT 2: Room count slips ===")
        for i, ((rid, spl), sub) in enumerate(zip(rooms, subs), 1):
            lines.append(f"Slip {i} | {rid} | {table_cell(spl, comma)} | {cl} {num(sub, comma)}")
        lines.append("")
        lines.append("=== DOCUMENT 3: Reconciliation ===")
        lines.append(f"{tl}: {T}. Slips initialed by tech {tech}.")
        lines.append("Forward the finished report to the research records office.")
    text = "\n".join(lines)
    facts = {"facility": fac, "total_animals": total,
             "rooms": [{"room": rid, "animal_count": s} for (rid, _), s in zip(rooms, subs)]}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        print(json.dumps({"id": f"d-s{a.seed}-t865-{n:02d}", "sample_no": 865, "input": text, "facts": facts}))


main()
