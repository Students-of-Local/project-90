import argparse
import hashlib
import json

FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Leila", "Owen", "Marisol", "Idris", "Hana", "Callum",
         "Renata", "Jamal", "Sunita", "Declan", "Ingrid", "Rafael", "Mei", "Tobias", "Aisha", "Gideon",
         "Noor", "Felix", "Yara", "Bruno", "Odette", "Silas", "Keiko", "Andre", "Mara", "Lucan"]
LAST = ["Whitfield", "Odell", "Ranganathan", "Kowalczyk", "Barrow", "Nakamura", "Fenwick", "Okafor", "Lindqvist",
        "Castellano", "Dube", "Harrow", "Petrovic", "Ashby", "Moreau", "Tanaka", "Quill", "Bellamy", "Sorensen",
        "Varga", "Iyer", "Prescott", "Delacroix", "Mbeki", "Thorne", "Abara", "Linden", "Rooney", "Zielinski", "Hale"]
SITE_A = ["Harbor", "Pinecrest", "Alder", "Redwood", "Northgate", "Cedar Ridge", "Brightwater", "Stonebridge",
          "Maple Hollow", "Copperfield", "Larkspur", "Quarry Hill"]
SITE_B = ["Supply Co", "Medical Plaza", "Logistics Park", "Office Tower", "Distribution Center", "Apartments",
          "Shopping Mall", "Storage Yard", "Business Campus", "Cold Storage"]
LOCS = ["Loading Dock 4", "North Lot", "Gate B", "Warehouse 2", "Lobby", "Parking Deck level 2", "Pharmacy corridor",
        "Bay 6 loading door", "east stairwell", "Main Entrance", "South Fence Line", "Receiving Office", "Roof Access",
        "Server Room", "Cafeteria", "Gate A", "Tower 3 lobby", "West Lot", "Mail Room", "Fuel Island",
        "Loading Dock 1", "Rear Exit", "Stockroom", "Elevator Bank", "Visitor Lot", "Maintenance Shop", "Garage level 1",
        "Dock Office", "Conference Wing", "Back Alley", "Trailer Yard", "Cooler Room", "Courtyard", "North Fence",
        "staff entrance", "Lab Corridor", "Lot C", "Records Room", "Gatehouse", "Chemical Store"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

ROUTINE = ["patrol", "visitor_sign_in", "equipment_check"]
IRR = ["equipment_damage", "property_damage", "theft", "unauthorized_person", "unusual_occurrence"]

CUES = {
    "patrol": ["rounds completed", "perimeter walk", "patrol completed, all quiet"],
    "visitor_sign_in": ["visitor signed in", "contractor badge issued", "delivery logged"],
    "equipment_check": ["cameras checked, working", "radio tested", "alarm panel tested, normal"],
    "equipment_damage": ["gate arm snapped", "camera lens smashed", "light fixture broken", "alarm panel damaged"],
    "property_damage": ["window broken", "fence cut", "graffiti on wall", "door frame damaged"],
    "theft": ["stolen", "theft reported", "went missing", "taken without permission"],
    "unauthorized_person": ["trespasser", "unauthorized person", "found inside after hours", "no badge"],
    "unusual_occurrence": ["suspicious vehicle", "unexplained noise", "unusual odor", "water leak",
                           "alarm with no cause found"],
}

PRE = {
    "patrol": ["", "hourly: ", "routine - ", ""],
    "visitor_sign_in": ["", "front desk: ", "logged - "],
    "equipment_check": ["", "shift check: ", "routine: "],
    "equipment_damage": ["", "found ", "reported: ", "discovered "],
    "property_damage": ["", "found ", "reported: ", "discovered "],
    "unusual_occurrence": ["", "reported ", "noted ", "observed "],
}
PRE_UNAUTH = {
    "trespasser": ["", "report of ", "challenged "],
    "unauthorized person": ["", "report of ", "challenged "],
    "found inside after hours": ["unknown male ", "individual ", "person "],
    "no badge": ["male with ", "person at the door with ", "individual with "],
}
POST = {
    "patrol": ["", ", doors secure", ", lights normal", " per schedule"],
    "visitor_sign_in": ["", ", ID checked", ", host notified", ", escorted to work area"],
    "equipment_check": ["", ", no faults", ", nothing to report"],
    "equipment_damage": ["", ", photos taken", ", maintenance called", ", area coned off", ", likely vehicle strike"],
    "property_damage": ["", ", photos taken", ", facilities notified", ", area taped off"],
    "theft": ["", ", supervisor called", ", camera footage saved", ", tenant informed"],
    "unauthorized_person": ["", ", escorted out", ", police notified", ", photographed and removed", ", verbal warning given"],
    "unusual_occurrence": ["", ", checked the area", ", supervisor informed", ", monitoring", ", logged for follow up"],
}
ITEMS = ["bicycle", "toolbox", "two copper spools", "laptop bag", "pallet jack", "fire extinguisher", "box of cables",
         "delivery parcel", "backpack", "cordless drill"]

OFF_L = ["Officer", "Ofc", "Reporting officer", "Guard on duty", "Prepared by", "Security officer"]
SITE_L = ["Site", "Client", "Property", "Post site"]
DATE_L = ["Date", "Shift date", "Log date", "Date of shift", "Dt"]
ROLES = ["Security Officer", "night patrol", "officer on post"]
TITLES = ["SECURITY SHIFT LOG", "Nightly activity log", "DAILY OBSERVATION LOG", "Raw shift notes"]
EXTRA = ["Shift: night", "Weather: dry and cold", "Post orders: standard", "Vehicle: Unit 7", "Shift: overnight"]
T_COL = ["Time", "Tm"]
L_COL = ["Location", "Loc", "Area"]
N_COL = ["Entry", "Notes", "Remarks"]
DOC3 = [
    "HANDOVER NOTE\nNext shift: please restock the sign-in clipboards and keep the gate keys in the lockbox.",
    "POST ORDERS (excerpt)\nKeep gates closed between rounds. Log every entry in the book. Call the supervisor for anything out of the ordinary.",
    "SUPERVISOR MEMO\nSend the written shift report to the site manager at the end of the shift.",
]


class R:
    def __init__(self, seed, n):
        self.base = "%s-%s" % (seed, n)
        self.c = 0

    def r(self, m):
        d = hashlib.sha256(("%s-%d" % (self.base, self.c)).encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, l):
        return l[self.r(len(l))]


def perm(rng, l):
    l = list(l)
    for i in range(len(l) - 1, 0, -1):
        j = rng.r(i + 1)
        l[i], l[j] = l[j], l[i]
    return l


def fmt_time(m, compact):
    h = (m // 60) % 24
    mi = m % 60
    return "%02d%02d" % (h, mi) if compact else "%02d:%02d" % (h, mi)


def fmt_date(rng):
    d = 1 + rng.r(28)
    mo = rng.r(12)
    y = 2024 + rng.r(2)
    f = rng.r(4)
    if f == 0:
        return "%d-%02d-%02d" % (y, mo + 1, d)
    if f == 1:
        return "%d %s %d" % (d, MONTHS[mo], y)
    if f == 2:
        return "%02d/%02d/%d" % (mo + 1, d, y)
    return "%02d-%s-%d" % (d, MONTHS[mo], y)


def build_note(rng, typ, cue, cap):
    if typ == "theft":
        item = rng.pick(ITEMS)
        if cap:
            item = item[0].upper() + item[1:]
        if cue == "theft reported":
            core = "%s: %s" % (cue, item)
        else:
            core = "%s %s" % (item, cue)
        return core + rng.pick(POST[typ])
    if typ == "unauthorized_person":
        pre = rng.pick(PRE_UNAUTH[cue])
    else:
        pre = rng.pick(PRE[typ])
    if pre and cap:
        pre = pre[0].upper() + pre[1:]
    return pre + cue + rng.pick(POST[typ])


def header_block(rng, officer, site, date, officer_first):
    lines = []
    if officer_first:
        lines.append("%s - %s" % (officer, rng.pick(ROLES)))
        items = [(rng.pick(SITE_L), site), (rng.pick(DATE_L), date)]
    else:
        items = [(rng.pick(OFF_L), officer), (rng.pick(SITE_L), site), (rng.pick(DATE_L), date)]
    for lab, val in perm(rng, items):
        lines.append("%s: %s" % (lab, val))
    return lines


def entry_line(style, order, cols, t, loc, note, idx):
    if style == 0:
        d = {"t": t, "l": loc, "n": note}
        return "| " + " | ".join(d[k] for k in order) + " |"
    if style == 1:
        return "%s %s - %s" % (t, loc, note)
    if style == 2:
        return "%s @ %s - %s" % (loc, t, note)
    if style == 3:
        return "%s hrs / %s / %s" % (t, loc, note)
    return "Entry %d: %s %s - %s" % (idx + 1, t, loc, note)


def log_lines(rng, entries, style, cap, compact_unused=None):
    order = perm(rng, ["t", "l", "n"])
    cols = {"t": rng.pick(T_COL), "l": rng.pick(L_COL), "n": rng.pick(N_COL)}
    lines = []
    if style == 0:
        lines.append("| " + " | ".join(cols[k] for k in order) + " |")
        lines.append("| " + " | ".join("---" for _ in order) + " |")
    for idx, (t, loc, typ, cue) in enumerate(entries):
        note = build_note(rng, typ, cue, cap)
        lines.append(entry_line(style, order, cols, t, loc, note, idx))
    return lines


def prose(rng, officer, site, date, entries):
    v = rng.r(3)
    if v == 0:
        intro = "%s on duty at %s for the %s shift - going through my notes in order. " % (officer, site, date)
    elif v == 1:
        intro = "Notes for the %s shift at %s written by %s for the overnight report. " % (date, site, officer)
    else:
        intro = "This is the shift summary from officer %s covering %s at %s - everything below is from my pocket notebook. " % (officer, date, site)
    parts = [intro]
    first = True
    for (t, loc, typ, cue) in entries:
        note = build_note(rng, typ, cue, False)
        s = rng.r(4)
        if s == 0:
            sent = "At %s at %s I logged: %s." % (t, loc, note)
        elif s == 1:
            sent = "Then at %s while at %s I wrote down: %s." % (t, loc, note)
        elif s == 2:
            sent = "By %s I was at %s and noted: %s." % (t, loc, note)
        else:
            sent = "Around %s near %s I recorded: %s." % (t, loc, note)
        parts.append(sent)
    return " ".join(parts)


def make_row(seed, i, n_per):
    g = seed * n_per + i
    rng = R(seed, i)
    officer = rng.pick(FIRST) + " " + rng.pick(LAST)
    site = rng.pick(SITE_A) + " " + rng.pick(SITE_B)
    date = fmt_date(rng)
    k = 3 + rng.r(8)
    routine_only = (i % 5 == 4)
    types = []
    forced = rng.r(k)
    for j in range(k):
        if routine_only:
            types.append(rng.pick(ROUTINE))
        elif j == forced:
            types.append(IRR[g % 5])
        elif rng.r(10) < 6:
            types.append(ROUTINE[(g + j) % 3] if rng.r(2) == 0 else rng.pick(ROUTINE))
        else:
            types.append(rng.pick(IRR))
    # times
    compact = rng.r(2) == 0
    start = rng.pick([18, 19, 20, 21, 22, 23, 6, 7, 8, 14]) * 60 + rng.r(50)
    cur = start
    times = []
    for j in range(k):
        times.append(fmt_time(cur, compact))
        cur += 8 + rng.r(68)
    # locations
    idx = rng.r(len(LOCS))
    step = rng.pick([7, 11, 13, 17, 19])
    used = []
    for j in range(k):
        idx = (idx + step) % len(LOCS)
        while LOCS[idx] in used:
            idx = (idx + 1) % len(LOCS)
        used.append(LOCS[idx])
    entries = []
    for j in range(k):
        cue = rng.pick(CUES[types[j]])
        entries.append((times[j], used[j], types[j], cue))

    layout = (i + seed) % 3
    cap = rng.r(2) == 0
    style = rng.r(5)
    officer_first = rng.r(3) == 0
    if layout == 0:
        lines = []
        hb = header_block(rng, officer, site, date, officer_first)
        if not officer_first:
            lines.append(rng.pick(TITLES))
        lines.extend(hb)
        if rng.r(2) == 0:
            lines.append(rng.pick(EXTRA))
        lines.append("")
        lines.extend(log_lines(rng, entries, style, cap))
        text = "\n".join(lines)
    elif layout == 1:
        text = prose(rng, officer, site, date, entries)
    else:
        hdr = [rng.pick(["SHIFT HEADER", "Header sheet", "Shift cover sheet"])]
        hdr.extend(header_block(rng, officer, site, date, officer_first))
        log = [rng.pick(["ACTIVITY LOG", "Timed notes", "Log entries"])]
        log.extend(log_lines(rng, entries, style, cap))
        extra = rng.pick(DOC3)
        docs = ["\n".join(hdr), "\n".join(log), extra]
        if rng.r(2) == 0:
            docs = [extra, docs[0], docs[1]]
        text = "\n\n".join(docs)

    facts = {
        "officer": officer,
        "site": site,
        "shift_date": date,
        "entries": [{"time": t, "location": loc, "event_type": typ} for (t, loc, typ, cue) in entries],
    }
    return {"id": "d-s%d-t881-%02d" % (seed, i), "sample_no": 881, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = make_row(a.seed, i, a.per_task)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row["input"] += "\nLog reference %d-%d" % (a.seed, i)
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
