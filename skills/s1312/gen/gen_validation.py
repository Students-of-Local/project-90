import argparse
import hashlib
import json
import sys


KINDS = ["maintenance", "repair", "update"]

MAINT_DESC = [
    "Quarterly PM and calibration check",
    "Preventive inspection of drive belts",
    "Annual calibration and safety inspection",
    "Scheduled preventive maintenance visit",
    "Calibration of pressure sensors",
    "Preventive cleaning and inspection",
]
REPAIR_DESC = [
    "Replaced infusion pump motor",
    "Fixed loose power connector",
    "Replaced worn battery pack",
    "Repair of temperature regulator",
    "Fixed cracked display housing",
    "Replaced faulty flow valve",
]
UPDATE_DESC = [
    "Firmware 4.2 safety recall",
    "Software update to release 3.1",
    "Required update for alarm module",
    "Firmware patch for dose error",
    "Safety recall on pump firmware",
    "Required update to monitoring software",
]
DESC_BY_KIND = {
    "maintenance": MAINT_DESC,
    "repair": REPAIR_DESC,
    "update": UPDATE_DESC,
}

FACILITIES = [
    "Northgate Regional Clinic",
    "Lakeside Medical Center",
    "Harborview Diagnostics",
    "Cedar Grove Hospital",
    "Maple Street Family Practice",
    "Summit Orthopedic Clinic",
    "Riverbend Surgical Center",
    "Fairmont Health Pavilion",
    "Westbrook Imaging Suite",
    "Pinecrest Care Facility",
]
EQUIPMENT = [
    "Infusion pump, model IP-220",
    "Defibrillator, model DF-9",
    "Patient monitor, model PM-14",
    "Ventilator, model VT-500",
    "Ultrasound unit, model US-7",
    "Dialysis machine, model DM-3",
    "Anesthesia machine, model AM-11",
    "EKG cart, model EK-2",
    "Surgical laser, model SL-6",
    "Infusion pump, model IP-310",
]
TECHS = [
    "J. Alvarez", "R. Okafor", "M. Chen", "T. Novak", "S. Patel",
    "L. Romano", "K. Dubois", "A. Haddad", "P. Lindqvist", "D. Moreau",
]
PREFIXES = ["MED", "BIO", "AST", "DEV", "EQP"]
DONE_CUES = ["Completed", "Closed", "Done"]
OPEN_CUES = ["Pending", "Open", "Not yet performed"]


class Rng:
    def __init__(self, seed, *parts):
        self.seed = seed
        self.parts = parts
        self.counter = 0

    def _int(self):
        key = self.seed + "|" + "|".join(str(p) for p in self.parts) + "|" + str(self.counter)
        self.counter += 1
        return int.from_bytes(hashlib.sha256(key.encode()).digest(), "big")

    def pick(self, seq):
        return seq[self._int() % len(seq)]

    def randint(self, a, b):
        return a + self._int() % (b - a + 1)


def fmt_cost(c):
    if c == 0:
        return "$0"
    if float(c) == int(c):
        return "${:,}".format(int(c))
    return "${:,.2f}".format(c)


def fold(s):
    out = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c.isdigit():
            out.append("0")
            i += 1
            while i < n and s[i].isdigit():
                i += 1
        elif c.isspace():
            out.append(" ")
            i += 1
            while i < n and s[i].isspace():
                i += 1
        else:
            out.append(c.lower())
            i += 1
    return "".join(out)


def make_events(rng, i):
    e_count = 2 + (i % 3)
    events = []
    for j in range(e_count):
        kind = KINDS[(i + j) % 3]
        if kind == "update":
            status = "open" if (i % 2 == 0) else "done"
        else:
            status = "open" if ((i + j) % 4 == 0) else "done"
        if status == "done":
            cost = rng.pick([0, 0, 85.0, 120.5, 240.0, 412.5, 60.0, 1250.0, 33.33, 500.0])
        else:
            cost = 0
        year = rng.pick([2024, 2025])
        month = rng.randint(1, 12)
        day = rng.randint(1, 28)
        date = "{:04d}-{:02d}-{:02d}".format(year, month, day)
        desc = rng.pick(DESC_BY_KIND[kind])
        events.append({
            "date": date,
            "kind": kind,
            "cost": cost,
            "status": status,
            "description": desc,
        })
    return events


def status_word(rng, status):
    return rng.pick(DONE_CUES) if status == "done" else rng.pick(OPEN_CUES)


def render(rng, i, facility, device_id, equip, tech, events):
    st = [status_word(rng, e["status"]) for e in events]
    cost = [fmt_cost(e["cost"]) for e in events]
    typ = i % 5
    if typ == 0:
        lines = [
            "BIOMEDICAL EQUIPMENT SERVICE LOG",
            "Facility: " + facility,
            "Asset tag: " + device_id,
            "Item: " + equip,
            "",
        ]
        for k, e in enumerate(events):
            lines.append("{} - {}. {}. Charge {}.".format(e["date"], e["description"], st[k], cost[k]))
        lines.append("")
        lines.append("Technician: " + tech)
        return "\n".join(lines)
    if typ == 1:
        lines = [
            "Preventive Maintenance and Repair Record",
            "Facility {} - Asset {} ({})".format(facility, device_id, equip),
            "",
            "Date | Work performed | Status | Charge",
        ]
        for k, e in enumerate(events):
            lines.append("{} | {} | {} | {}".format(e["date"], e["description"], st[k], cost[k]))
        lines.append("")
        lines.append("Logged by " + tech)
        return "\n".join(lines)
    if typ == 2:
        lines = [
            "WORK ORDER PACKET",
            "Site: " + facility,
            "Equipment asset: " + device_id,
            "Model line: " + equip,
            "",
            "Work order list:",
        ]
        for k, e in enumerate(events):
            wo = 4000 + rng.randint(0, 5000)
            lines.append("- WO-{} dated {}: {} - {}, {}".format(wo, e["date"], e["description"], st[k], cost[k]))
        lines.append("")
        lines.append("Prepared by " + tech)
        return "\n".join(lines)
    if typ == 3:
        lines = [
            "Biomedical Service Register",
            "{} / asset {} / {}".format(facility, device_id, equip),
            "DATE        WORK DONE                                   STATE      COST",
        ]
        for k, e in enumerate(events):
            lines.append("{}   {}   {}   {}".format(e["date"], e["description"], st[k], cost[k]))
        lines.append("- " + tech + ", biomed dept")
        return "\n".join(lines)
    lines = [
        "SERVICE HISTORY MEMO",
        "To: Biomed file, " + facility,
        "Re: {} ({})".format(device_id, equip),
        "The following work has been recorded for this asset:",
    ]
    for k, e in enumerate(events):
        lines.append("{}) {}: {}. {}. {}.".format(k + 1, e["date"], e["description"], st[k], cost[k]))
    lines.append("")
    lines.append("Regards, " + tech)
    return "\n".join(lines)


def build(rng, i):
    facility = rng.pick(FACILITIES)
    equip = rng.pick(EQUIPMENT)
    tech = rng.pick(TECHS)
    prefix = rng.pick(PREFIXES)
    device_id = "{}-{:04d}".format(prefix, rng.randint(1, 9999))
    events = make_events(rng, i)
    input_text = render(rng, i, facility, device_id, equip, tech, events)
    open_updates = [e["description"] for e in events if e["kind"] == "update" and e["status"] == "open"]
    facts = {
        "device": {"id": device_id},
        "events": events,
        "open_updates": open_updates,
    }
    return input_text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    n = args.per_task
    used = set()
    rows = []
    for i in range(n):
        salt = 0
        while True:
            rng = Rng(args.seed, i, salt)
            input_text, facts = build(rng, i)
            key = fold(input_text)
            if key not in used:
                used.add(key)
                break
            salt += 1
        h = hashlib.sha256((args.seed + "-id-" + str(i)).encode()).hexdigest()[:6]
        rid = "v-{}-{:02d}".format(h, i)
        rows.append({"id": rid, "sample_no": 1312, "input": input_text, "facts": facts})
    for row in rows:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
