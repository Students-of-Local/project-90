import argparse
import hashlib
import json
import datetime
import sys

SITE_A = ["Harbor", "Quillon", "Marlow", "Northgate", "Cedar Ridge", "Brightwater", "Tallis", "Ironbridge", "Westfield", "Kestrel"]
SITE_B = ["Supply Co", "Depot", "Medical Plaza", "Logistics Park", "Distribution Center", "Mall", "Tower", "Storage Yard", "Campus", "Warehouse"]
FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Lena", "Omar", "Greta", "Julian", "Noor", "Felix", "Rosa", "Hugo"]
LAST = ["Whitfield", "Odell", "Raman", "Kowalczyk", "Brandt", "Haddad", "Lindqvist", "Okafor", "Pereira", "Sandoval", "Treadwell", "Yamada"]
STARTS = ["18:00", "22:00", "06:00", "14:00", "07:30", "19:00", "23:00", "20:15", "08:00", "00:00", "21:30", "16:00"]
SPECIAL_DATES = ["2024-02-29", "2025-12-31", "2025-01-01", "2024-12-31", "2025-03-14"]
LOCS = ["Main Gate", "Dock 4", "Lobby", "Server Room", "Loading Bay", "Gate 1", "Reception", "Parking Level 2", "Stairwell B", "Warehouse Aisle 9", "Cage Room", "Roof Access", "East Fence Line", "Mailroom", "Generator Yard", "Break Room", "Fuel Island", "Control Room", "Dock 4 North Gate", "Records Annex"]

NOTES = {
    "patrol_round": [
        "Opening round of the lot completed, all gates locked",
        "Perimeter walk done, fence intact",
        "Interior rounds completed, lights and doors normal",
        "Second round finished, nothing to report",
        "Fire exits and stairwells walked, all clear",
        "Checked parked vehicles along the fence, all familiar",
        "Roof and plant area walked, hatches shut",
        "Late round of the upper floors, offices dark and locked",
    ],
    "visitor_log": [
        "Courier delivery received and signed for",
        "Contractor signed in for HVAC service, escorted to roof",
        "Visitor for accounting signed in and given a pass",
        "Linen supplier dropped pallets at the dock, count matched",
        "Cleaning crew arrived and signed the sheet",
        "Auditor arrived with appointment, badge issued at desk",
        "Food vendor sign-in for the cafeteria restock",
        "Inspector from the county checked the sprinkler tags and left",
    ],
    "system_check": [
        "Alarm test run, all zones responded",
        "Cameras checked, every feed live",
        "Doors locked and secured at the north entrance",
        "Access control panel tested, readers responding",
        "Fire panel checked, no faults showing",
        "Emergency lights tested in the corridor, all lit",
        "Gate motor cycled twice, working normally",
        "Intercom line tested with the front desk, clear",
    ],
    "equipment_damage": [
        "Door card reader cracked",
        "Forklift mirror snapped off in the aisle",
        "Camera housing smashed on the pole",
        "Radio charger dock broken, cable torn",
        "Barrier arm bent after truck contact",
        "Handheld scanner dropped from the shelf, screen shattered",
    ],
    "property_damage": [
        "Graffiti sprayed on the loading wall",
        "Window pane in the lobby cracked from outside",
        "Fence panel cut and bent back",
        "Planter smashed in the front plaza",
        "Dent and scrape on the delivery van door",
        "Glass door etched with a key along the frame",
    ],
    "theft": [
        "Two pallet jacks reported missing from cage",
        "Copper cable roll gone from the maintenance cage",
        "Laptop missing from an unlocked office",
        "Fuel card and tools taken from service truck",
        "Box of toner cartridges gone from supply closet",
        "Bicycle cut from the rack by the side door",
    ],
    "unauthorized_person": [
        "Man without badge found in stairwell, escorted out",
        "Person climbing the rear fence, left when lights came on",
        "Unfamiliar woman in the server hall said she was lost, escorted out",
        "Two teens inside the yard after closing, removed",
        "Stranger tailgated through the door, located and escorted out",
        "Man sleeping in the loading area, no pass, asked to leave",
    ],
    "unusual_occurrence": [
        "Loud banging heard from the empty warehouse, nothing found",
        "Water running from the ceiling in storage room",
        "Unknown van idling at the gate for an hour",
        "Smell of smoke near the dumpsters, source not found",
        "Lights found on in a closed wing",
        "Dog barking at the back lot for a long while, no cause seen",
    ],
}

CUES = {
    "patrol_round": ["PATROL", "rounds completed", "perimeter walk"],
    "visitor_log": ["VISITOR", "sign-in", "delivery received"],
    "system_check": ["CHECK", "alarm test", "doors locked and secured"],
    "equipment_damage": ["EQUIP DMG", "equipment damaged", "device broken"],
    "property_damage": ["PROP DMG", "property damaged", "vandalism"],
    "theft": ["THEFT", "stolen", "items missing"],
    "unauthorized_person": ["TRESPASS", "unauthorized person", "no badge"],
    "unusual_occurrence": ["UNUSUAL", "unexplained", "strange noise"],
}
ACUES = {
    "none": ["no action", "none", "n/a"],
    "supervisor_notified": ["supervisor notified", "called supervisor"],
    "police_called": ["police called", "PD called"],
    "facilities_called": ["facilities called", "maintenance called"],
}
DAILY = ["patrol_round", "visitor_log", "system_check"]
IRR = ["equipment_damage", "property_damage", "theft", "unauthorized_person", "unusual_occurrence"]
LOSSES = {
    "equipment_damage": [85, 120, 240.5, 460, 999.99, 1000, 1350.75, 2400],
    "property_damage": [150, 310, 725.25, 999, 1000, 1875, 3200],
    "theft": [0, 45, 380, 999.99, 1000, 1800, 4200.5, 12500],
    "unauthorized_person": [0, 0, 0, 60],
    "unusual_occurrence": [0, 0, 35, 500],
}
IRR_ACTS = {
    "equipment_damage": ["facilities_called", "supervisor_notified", "none", "facilities_called"],
    "property_damage": ["facilities_called", "supervisor_notified", "police_called", "none"],
    "theft": ["police_called", "supervisor_notified", "police_called", "none"],
    "unauthorized_person": ["supervisor_notified", "police_called", "none", "supervisor_notified"],
    "unusual_occurrence": ["none", "supervisor_notified", "police_called", "facilities_called"],
}

REQUESTS = [
    "Please write up the shift report from this log: a short narrative of the daily activities, then each irregularity (equipment or property damage, theft, unauthorized persons, unusual occurrences) in log order with date and time, category, priority and follow-up.",
    "Write the end-of-shift report for management from these entries. Cover the routine activities and every irregularity in the order logged, give each a priority and a follow-up, and total the losses.",
    "Turn this into my formal daily activity and incident report. Every entry goes in, in log order, with its date-time (watch the midnight rollover), category, priority and follow-up.",
    "I need the written report of my shift tonight. Describe the daily activities and the irregularities, say which ones need urgent attention, and what should happen next for each.",
    "Draft the shift report for the client file: activities first in plain language, then the incidents, each with time, what happened, loss, action taken and follow-up.",
    "Can you write this up as the shift report? Keep the log order, mark every irregularity, and note the follow-up the supervisor has to do.",
]

LABELS = [
    {"time": "Time", "loc": "Post", "code": "Code", "note": "Narrative", "loss": "Loss", "act": "Action", "ref": "Ref"},
    {"time": "Logged", "loc": "Location", "code": "Event", "note": "Remarks", "loss": "Est. loss (USD)", "act": "Response", "ref": "Seq"},
    {"time": "Hr", "loc": "Station", "code": "Type", "note": "Notes", "loss": "Loss $", "act": "Taken", "ref": "No."},
]
ORDERS = [
    ["ref", "time", "loc", "code", "note", "loss", "act"],
    ["time", "loc", "note", "code", "loss", "act", "ref"],
    ["ref", "time", "code", "loc", "note", "act", "loss"],
    ["time", "code", "loc", "note", "loss", "act"],
]


def hv(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()[:12], 16)


def money(v, comma, dollar):
    if v == int(v):
        s = f"{int(v):,}" if comma else str(int(v))
    else:
        s = f"{v:,.2f}" if comma else f"{v:.2f}"
    return ("$" if dollar else "") + s


def build(seed, i):
    def g(tag, m):
        return hv(seed, i, tag) % m

    site = SITE_A[g("sa", len(SITE_A))] + " " + SITE_B[g("sb", len(SITE_B))]
    officer = FIRST[g("of", len(FIRST))] + " " + LAST[g("ol", len(LAST))]
    if g("sp", 6) == 0:
        date = SPECIAL_DATES[g("sd", len(SPECIAL_DATES))]
    else:
        date = (datetime.date(2024, 1, 1) + datetime.timedelta(days=g("d", 900))).isoformat()
    start = STARTS[g("st", len(STARTS))]
    smin = int(start[:2]) * 60 + int(start[3:])

    ao = (i * 3 + seed) % 7 == 0
    n = 3 + g("n", 12)
    if ao:
        n = 3 + g("n", 6)
    cats = []
    for k in range(n):
        r = hv(seed, i, f"c{k}") % 100
        if ao or r >= 45:
            cats.append(DAILY[(hv(seed, i, f"dc{k}") + k) % 3])
        else:
            cats.append(IRR[(hv(seed, i, f"ic{k}") + k) % 5])
    if not ao and not any(c in IRR for c in cats):
        cats[g("fi", n)] = IRR[g("fc", 5)]

    span = max(12, 600 // n)
    cum = 5 + g("t0", 30)
    used = {}
    entries = []
    for k, cat in enumerate(cats):
        if k > 0:
            cum += 10 + hv(seed, i, f"gap{k}") % span
        tm = (smin + cum) % 1440
        t = f"{tm // 60:02d}:{tm % 60:02d}"
        pool = NOTES[cat]
        base = g("nb" + cat, len(pool))
        u = used.get(cat, 0)
        used[cat] = u + 1
        note = pool[(base + u) % len(pool)]
        loc = LOCS[hv(seed, i, f"l{k}") % len(LOCS)]
        if cat in DAILY:
            loss = 0
            act = "none"
        else:
            lp = LOSSES[cat]
            loss = lp[hv(seed, i, f"ls{k}") % len(lp)]
            ap = IRR_ACTS[cat]
            act = ap[hv(seed, i, f"ac{k}") % len(ap)]
        if loss != int(loss):
            loss = float(loss)
        else:
            loss = int(loss)
        entries.append({"time": t, "location": loc, "note": note, "category": cat,
                        "loss_usd": loss, "action": act})

    comma = g("cm", 2) == 0
    dollar = g("dl", 2) == 0
    layout = (i + seed) % 3
    req = REQUESTS[g("rq", len(REQUESTS))]
    ini = officer.split()[0][0] + officer.split()[1][0]

    def cue_of(k):
        c = CUES[entries[k]["category"]]
        return c[hv(seed, i, f"cu{k}") % len(c)]

    def act_of(k):
        c = ACUES[entries[k]["action"]]
        return c[hv(seed, i, f"au{k}") % len(c)]

    def loss_of(k):
        return money(entries[k]["loss_usd"], comma, dollar)

    if layout == 0:
        lab = LABELS[g("lab", 3)]
        order = ORDERS[g("ord", 4)]
        op = g("op", 4)
        if op == 0:
            head = f"{site} - Security Shift Log\nOfficer: {officer}   Shift date: {date}   Shift start: {start}\n\n"
        elif op == 1:
            head = f"SHIFT LOG\nSite: {site}\nReporting officer: {officer}\nDate on: {date} | Started {start}\n\n"
        elif op == 2:
            head = f"Handing over to the next shift. {officer} on duty at {site}, shift began {start} on {date}.\n\n"
        else:
            head = f"{officer}\n{site} security post log, shift of {date} from {start}\n\n"
        lines = [" | ".join(lab[c] for c in order)]
        for k, e in enumerate(entries):
            cell = {
                "ref": f"L-{(i + 1) * 10 + k:03d}",
                "time": e["time"],
                "loc": e["location"],
                "code": cue_of(k),
                "note": e["note"],
                "loss": loss_of(k),
                "act": act_of(k),
            }
            lines.append(" | ".join(cell[c] for c in order))
        foot = "\n\nRadio checks on the hour, keys returned to the cabinet, weather dry with light wind.\n\n"
        text = head + "\n".join(lines) + foot + req
    elif layout == 1:
        op = g("op", 3)
        if op == 0:
            intro = f"{officer} reporting for {site}. I came on at {start} on {date} and this is how the shift went."
        elif op == 1:
            intro = f"Notes from my shift at {site}. I am {officer}, shift date {date}, I started at {start}."
        else:
            intro = f"Shift of {date} at {site}, starting {start}, covered by Ofc. {officer}. Here is what I wrote in the book as I went."
        parts = [intro]
        for k, e in enumerate(entries):
            t, loc, note = e["time"], e["location"], e["note"]
            cue, ls, ac = cue_of(k), loss_of(k), act_of(k)
            tp = (k + g("tp", 4)) % 4
            if tp == 0:
                s = f'At {t}, {loc}: "{note}". Category as logged: {cue}. Loss {ls}. Action: {ac}.'
            elif tp == 1:
                s = f'Then at {t} at {loc} I wrote down {cue} - "{note}" - estimated loss {ls}, action: {ac}.'
            elif tp == 2:
                s = f'{t} ({loc}): "{note}". Code {cue}, loss figure {ls}, action column says {ac}.'
            else:
                s = f'Around {t} I was at {loc}. The entry reads "{note}" and I coded it {cue}; loss {ls}; action: {ac}.'
            parts.append(s)
        text = " ".join(parts[:1]) + "\n\n" + "\n".join(parts[1:]) + "\n\n" + req
    else:
        memo = f"POST ORDERS AND HANDOVER\nSite {site}. Officer on duty {officer}. Shift date {date}, on at {start}. Supervisor on call overnight, radio channel 3."
        if g("mo", 2) == 1:
            memo = f"HANDOVER SHEET\n{officer} takes the post at {site} on {date}, shift start {start}. Keys in the cabinet, radio channel 3."
        docs = [memo]
        for k, e in enumerate(entries):
            t, loc, note = e["time"], e["location"], e["note"]
            cue, ls, ac = cue_of(k), loss_of(k), act_of(k)
            if (k + g("sl", 2)) % 2 == 0:
                s = f"SLIP {k + 1}/{n} - {t} - {loc}\nCode: {cue}. Remarks: {note}. Loss est {ls}; response: {ac}. Init. {ini}"
            else:
                s = f'SLIP {k + 1} @ {t}\nPost {loc} / type {cue} / "{note}" / loss {ls} / {ac} / {ini}'
            docs.append(s)
        docs.append("NOTE FROM SUPERVISOR\n" + req)
        text = "\n\n---\n\n".join(docs)

    facts = {"site": site, "officer": officer, "shift_date": date, "shift_start": start, "entries": entries}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        text, facts = build(a.seed, i)
        key = " ".join(text.lower().split())
        j = 0
        while key in seen:
            j += 1
            text += " "
            key = " ".join((text + str(j)).lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t881-{i:02d}", "sample_no": 881, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
