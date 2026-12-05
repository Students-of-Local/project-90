import argparse
import hashlib
import json
import datetime

EVENTS = [
    "patrol_completed", "visitor_logged", "delivery_received", "gate_check",
    "equipment_damage", "property_damage", "theft", "unauthorized_person",
    "unusual_occurrence",
]
ROUTINE = EVENTS[:4]
IRREG = EVENTS[4:]

CUES = {
    "patrol_completed": ["patrol completed", "rounds done", "walked the perimeter"],
    "visitor_logged": ["visitor signed in", "visitor badge issued"],
    "delivery_received": ["delivery received", "truck checked in"],
    "gate_check": ["gate locked", "door secured", "lock check done"],
    "equipment_damage": ["equipment damaged", "camera broken", "forklift damaged"],
    "property_damage": ["window broken", "fence damaged", "graffiti found"],
    "theft": ["theft", "stolen", "items missing"],
    "unauthorized_person": ["unauthorized person", "trespasser", "no badge, not on list"],
    "unusual_occurrence": ["unusual", "alarm triggered, no cause found", "strange noise reported"],
}
POLICE_CUES = {"yes": ["police called", "police notified"],
               "no": ["police not called", "no police contact"]}
POLICE_YES_PCT = {"equipment_damage": 20, "property_damage": 50, "theft": 70,
                  "unauthorized_person": 60, "unusual_occurrence": 30}

SITE_A = ["Harbor", "Quillon", "Brindle", "Marrow", "Tallis", "Corvane", "Elmstead",
          "Oakmere", "Ridgeway", "Fenwick", "Halden", "Pinecrest", "Wexley", "Dunmore"]
SITE_B = ["Supply Co", "Depot", "Logistics Yard", "Cold Storage", "Medical Plaza",
          "Distribution Center", "Business Park", "Storage Facility", "Mall", "Tech Campus",
          "Freight Terminal", "Office Tower"]
FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Lena", "Omar", "Greta", "Kofi", "Alina",
         "Rafael", "Mei", "Joren", "Sana", "Declan", "Ines", "Pavel"]
LAST = ["Whitfield", "Ode", "Raman", "Kessler", "Brandt", "Haddad", "Lindqvist", "Mensah",
        "Novak", "Castellan", "Okafor", "Verhoeven", "Tanaka", "Rourke", "Salcedo", "Imrie"]
LOCS = ["Main Gate", "Loading Dock B", "Warehouse 2", "Parking Lot C", "Office Annex",
        "Reception", "Server Room", "Roof Access", "Lobby", "Stairwell 3", "Garage Level 2",
        "Staff Entrance", "Yard East", "Cafeteria", "Mail Room", "Tool Crib", "Rear Alley",
        "Dock Office", "Lab Wing", "Maintenance Shed", "Guest Parking", "Perimeter Fence",
        "North Gate", "Warehouse 5"]
REMARKS = ["lights on", "dry weather", "checked twice", "handheld scanner ok", "radio test ok",
           "light rain", "no further action noted", "host informed", "tag 118", "area was quiet",
           "supervisor desk informed by radio", "photos saved to the shared drive"]
HANDOVER = ["next shift to review the lighting near the docks",
            "copy of this log goes to the operations desk",
            "keys returned to the lockbox at end of shift",
            "please file with the weekly binder",
            "supervisor to sign after reading"]
SHIFTS = [("day", 6), ("evening", 14), ("night", 22)]
COUNTS = [5, 3, 8, 12, 1, 6, 4, 9, 2, 7]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def int(self, k):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % k

    def pick(self, lst):
        return lst[self.int(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.int(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def remark(r):
    k = r.int(3)
    if k == 0:
        return r.pick(REMARKS)
    if k == 1:
        return f"ref {1000 + r.int(9000)}"
    return f"{r.pick(REMARKS)}, ref {1000 + r.int(9000)}"


def build_facts(r, seed, i):
    site = r.pick(SITE_A) + " " + r.pick(SITE_B)
    officer = r.pick(FIRST) + " " + r.pick(LAST)
    date = datetime.date(2025, 1, 1) + datetime.timedelta(days=r.int(900))
    shiftword, base = r.pick(SHIFTS)
    count = COUNTS[(i + seed * 3) % 10]
    all_routine = (i % 4 == 3)
    minutes = base * 60 + r.int(40)
    entries = []
    for j in range(count):
        if j > 0:
            minutes += 7 + r.int(44)
        if all_routine or r.int(100) >= 42:
            ev = r.pick(ROUTINE)
        else:
            ev = r.pick(IRREG)
        if ev in POLICE_YES_PCT and r.int(100) < POLICE_YES_PCT[ev]:
            pol = "yes"
        else:
            pol = "no"
        t = "%02d:%02d" % ((minutes // 60) % 24, minutes % 60)
        entries.append({"time": t, "location": r.pick(LOCS), "event": ev,
                        "police_notified": pol})
    facts = {"site": site, "officer": officer, "shift_date": date.isoformat(),
             "entries": entries}
    return facts, shiftword


def cues_for(r, e):
    return r.pick(CUES[e["event"]]), r.pick(POLICE_CUES[e["police_notified"]])


def render_table(r, facts, shiftword, ref):
    site, officer, date = facts["site"], facts["officer"], facts["shift_date"]
    hs = [(r.pick(["Site", "Premises", "Property", "Client site"]), site),
          (r.pick(["Officer", "Guard on duty", "Reporting officer", "Written by"]), officer),
          (r.pick(["Date", "Shift date", "Log date"]), date)]
    start = r.int(3)
    lines = []
    if start == 0:
        lines.append(f"SECURITY SHIFT LOG  (log ref {ref}, {shiftword} shift)")
    elif start == 1:
        lines.append(f"{site}, security shift log, ref {ref}, {shiftword} shift")
        hs = [h for h in hs if h[1] != site]
    else:
        lines.append(f"{officer}, handwritten shift log, ref {ref}, {shiftword} shift")
        hs = [h for h in hs if h[1] != officer]
    for lab, val in r.shuffle(hs):
        lines.append(f"{lab}: {val}")
    lines.append("")
    sep = r.pick([" | ", " ; ", " :: "])
    cols = r.shuffle(["loc", "ev", "pol", "rem"])
    labels = {"loc": r.pick(["Location", "Area", "Post"]),
              "ev": r.pick(["Entry", "Event", "Activity"]),
              "pol": r.pick(["Police", "PD contact"]),
              "rem": r.pick(["Remarks", "Notes"])}
    lines.append(sep.join([r.pick(["Time", "Logged"])] + [labels[c] for c in cols]))
    for e in facts["entries"]:
        ev, pol = cues_for(r, e)
        cells = {"loc": e["location"], "ev": ev, "pol": pol, "rem": remark(r)}
        lines.append(sep.join([e["time"]] + [cells[c] for c in cols]))
    lines.append("")
    lines.append("Handover: " + r.pick(HANDOVER))
    return "\n".join(lines)


def render_prose(r, facts, shiftword, ref):
    site, officer, date = facts["site"], facts["officer"], facts["shift_date"]
    k = r.int(3)
    if k == 0:
        intro = f"{officer} filed this log for {site} on {date}, {shiftword} shift (log ref {ref})."
    elif k == 1:
        intro = f"Shift log, {site}, {date}. Reporting officer {officer}, ref {ref}."
    else:
        intro = f"Notes from the {shiftword} shift at {site} on {date}, written by {officer}, ref {ref}."
    parts = []
    for e in facts["entries"]:
        ev, pol = cues_for(r, e)
        rem = remark(r)
        rem = rem[0].upper() + rem[1:]
        t = r.int(3)
        if t == 0:
            s = f"At {e['time']} at {e['location']} the log reads {ev}, {pol}. {rem}."
        elif t == 1:
            s = f"{e['time']} {e['location']}: {ev}; {pol}. {rem}."
        else:
            s = f"Around {e['time']}, in {e['location']}, I wrote down {ev} and {pol}. {rem}."
        parts.append(s)
    outro = "Handover note: " + r.pick(HANDOVER) + "."
    return intro + "\n\n" + " ".join(parts) + "\n\n" + outro


def render_packet(r, facts, shiftword, ref):
    site, officer, date = facts["site"], facts["officer"], facts["shift_date"]
    lines = ["--- MEMO 1: shift header ---", "To: operations desk"]
    head = [f"Re: {site}, {shiftword} shift, ref {ref}",
            r.pick([f"Prepared by {officer}", f"Officer on duty {officer}"]),
            r.pick([f"Date of shift: {date}", f"Shift date {date}"])]
    lines += r.shuffle(head)
    style = r.int(3)
    for k, e in enumerate(facts["entries"], 1):
        ev, pol = cues_for(r, e)
        rem = remark(r)
        lines.append("")
        lines.append(f"--- SLIP {k} ---")
        if style == 0:
            lines.append(f"{e['time']} at {e['location']}")
            lines.append(f"Note: {ev}. {pol}. {rem}.")
        elif style == 1:
            lines.append(f"{e['time']} | {e['location']} - {ev} ({pol}) - {rem}")
        else:
            lines.append(f"{e['time']} {e['location']}")
            lines.append(f"{pol}; {ev}; {rem}")
    lines.append("")
    lines.append("--- MEMO 2: handover ---")
    lines.append("Handover to the next shift: " + r.pick(HANDOVER) + ".")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        r = R(a.seed, i)
        facts, shiftword = build_facts(r, a.seed, i)
        ref = f"SL-{a.seed}{i:02d}{10 + r.int(90)}"
        layout = (i + a.seed) % 3
        if layout == 0:
            text = render_table(r, facts, shiftword, ref)
        elif layout == 1:
            text = render_prose(r, facts, shiftword, ref)
        else:
            text = render_packet(r, facts, shiftword, ref)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        print(json.dumps({"id": f"d-s{a.seed}-t881-{i:02d}", "sample_no": 881,
                          "input": text, "facts": facts}))


if __name__ == "__main__":
    main()
