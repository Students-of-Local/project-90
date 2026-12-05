import argparse
import hashlib
import json
import datetime

FIRST = ["Marisol", "Devon", "Ingrid", "Tomasz", "Aisha", "Rolando", "Priya", "Casimir", "Noelle", "Bartholomew", "Lucinda", "Hamza", "Odalys", "Gregor", "Yvette", "Ephraim", "Sunita", "Dmitri", "Carlota", "Waylon", "Thandiwe", "Everett", "Mirela", "Ansel", "Keiko", "Lorenzo", "Fatima", "Jasper", "Beatriz", "Cormac", "Rosalind", "Tobias", "Imani", "Leopold", "Nadia", "Quentin", "Adaeze", "Silas", "Paloma", "Rafferty"]
LAST = ["Quintero", "Halvorsen", "Okonkwo", "Petrovic", "Whitlock", "Delacroix", "Nakamura", "Birchfield", "Santangelo", "Abernathy", "Kowalczyk", "Mbeki", "Fairweather", "Castellanos", "Lindqvist", "Draycott", "Obregon", "Tanaka", "Hollingsworth", "Varga", "Pemberton", "Ruiz", "Gallagher", "Sorensen", "Achterberg", "Medina", "Thorne", "Basu", "Kellerman", "Ostrowski"]
CARRIERS = ["Ridgeline Freight", "Plainsway Carriers", "Cobalt Haul Co.", "Northgate Logistics", "Redbarn Transport", "Summit Lane Trucking", "Harbor Point Lines", "Tallgrass Express"]
CITIES = ["Tulsa", "Amarillo", "Wichita", "Omaha", "Duluth", "Fargo", "Boise", "Reno", "Laredo", "Macon", "Dayton", "Albany", "Yakima", "Provo", "Salina", "Roanoke"]
DEFECTS = ["left rear marker lamp inoperative", "air line chafing at tandem", "drive axle tire tread below minimum", "windshield wiper blade torn", "brake push-rod stroke out of adjustment, axle 3", "parking brake not holding on grade", "fifth wheel jaw lock sticking", "coolant seep at lower radiator hose", "steer axle tire sidewall bulge", "mirror bracket cracked, passenger side", "ABS warning lamp stays lit", "horn intermittent", "exhaust clamp loose at manifold", "cab door latch worn"]
CUES = {
    "serviceable": ["cleared for service", "serviceable"],
    "repair_pending": ["repair pending", "awaiting parts"],
    "out_of_service": ["out of service", "placed OOS"],
}
STATES = ["serviceable", "repair_pending", "out_of_service"]
INSTR = [
    "Update the driver's log of working hours and the vehicle service/repair status from these records, following federal hours-of-service rules.",
    "Please maintain the duty-hours log and the unit's service/repair status entry for this period under the FMCSA hours-of-service limits.",
    "Safety office request: bring the driver's hours log and the tractor's repair status log current, and mark any day over its driving limit.",
    "Post these records to the driver's log book and to the vehicle's service status sheet, applying the stated driving limits.",
]
DEF_LABELS = ["Open defect tickets", "Open defects", "Unresolved DVIR defects", "Defect tickets still open"]


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def u(self, m):
        self.c += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).hexdigest()
        return int(d[:12], 16) % m

    def pick(self, lst):
        return lst[self.u(len(lst))]

    def rng(self, a, b):
        return a + self.u(b - a + 1)

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.u(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def gen_day(r, L):
    t = r.u(100)
    rest = False
    if t < 8:
        rest = True
        drive = 0
        on = r.rng(0, 90)
    else:
        if t < 35:
            drive = L * 60
        elif t < 60:
            drive = L * 60 + (r.rng(1, 20) if r.u(2) else r.rng(21, 90))
        else:
            drive = L * 60 - (r.rng(1, 15) if r.u(3) == 0 else r.rng(16, 300))
        on = r.rng(15, 240)
    off = 1440 - drive - on
    return drive, on, off, rest


def build(seed, n):
    r = Rng(seed, n)
    layout = (n + seed) % 3
    namefirst = r.u(2) == 0
    commas = r.u(2) == 0

    def fn(x):
        return f"{x:,}" if (commas and x >= 1000) else str(x)

    name = r.pick(FIRST) + " " + r.pick(LAST)
    unit = r.pick(["Unit TR-{}", "Unit {}", "Tractor T-{}", "Truck TK-{}"]).format(r.rng(10, 899))
    carrier = r.pick(CARRIERS)
    home = r.pick(CITIES)
    state = STATES[r.u(3)]
    cue = r.pick(CUES[state])
    if state == "serviceable":
        defects = 0
    elif state == "repair_pending":
        defects = r.rng(1, 3)
    else:
        defects = r.rng(1, 4)
    k = r.rng(1, 7)
    start = datetime.date(2025, 1, 1) + datetime.timedelta(days=r.rng(0, 700))
    base = r.pick([11, 11, 11, 10, 13])
    days = []
    extra = []
    for i in range(k):
        L = base
        if r.u(5) == 0:
            L = r.pick([x for x in (10, 11, 13) if x != base])
        d, o, f, rest = gen_day(r, L)
        a = r.pick(CITIES)
        b = r.pick([c for c in CITIES if c != a])
        mi = d * r.rng(46, 58) // 60
        days.append({"date": (start + datetime.timedelta(days=i)).isoformat(), "driving_minutes": d,
                     "on_duty_minutes": o, "off_duty_minutes": f, "driving_limit_hours": L})
        extra.append({"a": a, "b": b, "mi": mi, "rest": rest, "bol": r.rng(10000, 99999)})
    last = (start - datetime.timedelta(days=r.rng(5, 60))).isoformat()
    odo = r.rng(80000, 899000)
    tbase = r.rng(3000, 9800)
    dl = r.pick(DEF_LABELS)
    instr = r.pick(INSTR)
    descs = r.shuffle(DEFECTS)[:defects]
    closed = [r.pick(DEFECTS) for _ in range(r.rng(0, 2))]

    def vehicle_lines(style):
        out = []
        if style == "table":
            out.append(f"VEHICLE SERVICE RECORD - {unit} (last PM service {last}, odometer {fn(odo)} mi)")
            out.append(f"{dl}: {defects}")
            out.append(f"Status: {cue}")
        for i, dsc in enumerate(descs):
            out.append(f"  DT-{tbase + i} open - {dsc}")
        for i, dsc in enumerate(closed):
            out.append(f"  DT-{tbase - 20 - i} closed - {dsc}")
        return out

    lines = []
    if layout == 0:
        keys = ["date", "drive", "ond", "off", "lim"]
        keys += r.shuffle(["miles", "start"])[:r.rng(1, 2)]
        keys = r.shuffle(keys)
        labels = {
            "date": r.pick(["Date", "Log date", "Duty date"]),
            "drive": r.pick(["Driving (min)", "Drive min", "DRV min"]),
            "ond": r.pick(["On-duty ND (min)", "On duty not driving min", "ODND min"]),
            "off": r.pick(["Off duty (min)", "OFF min", "Off-duty min"]),
            "lim": r.pick(["Drive limit (h)", "Max drive hrs", "Cap h"]),
            "miles": "Miles",
            "start": "Start city",
        }
        if namefirst:
            lines.append(f"{name} | {carrier} | daily log record, {unit} | home terminal {home}")
        else:
            lines.append(f"{carrier} DAILY LOG RECORD | Driver: {name} | Equipment: {unit} | Home terminal: {home}")
        lines.append("")
        lines.append(" | ".join(labels[c] for c in keys))
        for dd, ex in zip(days, extra):
            cell = {
                "date": dd["date"], "drive": fn(dd["driving_minutes"]), "ond": fn(dd["on_duty_minutes"]),
                "off": fn(dd["off_duty_minutes"]), "lim": str(dd["driving_limit_hours"]),
                "miles": str(ex["mi"]), "start": ex["a"],
            }
            lines.append(" | ".join(cell[c] for c in keys))
        lines.append("")
        lines += vehicle_lines("table")
        lines.append("")
        lines.append(instr)
    elif layout == 1:
        if namefirst:
            lines.append(f"{name} drove {unit} for {carrier} out of {home} this period.")
        else:
            lines.append(f"This period {carrier} dispatched {unit} out of {home} with {name} at the wheel.")
        for dd, ex in zip(days, extra):
            t = r.u(3)
            d, o, f, L = dd["driving_minutes"], dd["on_duty_minutes"], dd["off_duty_minutes"], dd["driving_limit_hours"]
            if t == 0:
                s = f"On {dd['date']}, the logbook shows {fn(d)} minutes of driving, {o} minutes on duty but not driving and {fn(f)} minutes off duty; the driving limit that day was {L} hours."
            elif t == 1:
                s = f"{dd['date']}: driving {fn(d)} min, on-duty (not driving) {o} min, off duty {fn(f)} min, with a driving cap of {L} hours. Route: {ex['a']} to {ex['b']}, BOL {ex['bol']}."
            else:
                s = f"For {dd['date']} the driver booked {fn(f)} minutes off duty, {o} minutes on duty not driving and {fn(d)} minutes driving (maximum {L} hours); {ex['mi']} miles on the odometer sheet."
            lines.append(s)
        lines.append("")
        lines.append(f"The shop record for {unit} (odometer {fn(odo)} mi, last preventive service on {last}) shows {defects} {dl.lower().replace('open defect tickets', 'open defect tickets')}. Current status: {cue}.")
        lines += vehicle_lines("prose")
        lines.append("")
        lines.append(instr)
    else:
        if namefirst:
            lines.append(f"{name}: weekly records packet for {carrier}")
        else:
            lines.append(f"Records packet - {carrier}, {home} terminal")
        lines.append("")
        lines.append("=== Document 1: ELD daily totals (minutes) ===" if namefirst else f"=== Document 1: ELD daily totals (minutes), driver {name}, {unit} ===")
        for dd, ex in zip(days, extra):
            route = "no movement" if ex["rest"] else f"{ex['a']}-{ex['b']} {ex['mi']} mi"
            lines.append(f"{dd['date']} ; drive {fn(dd['driving_minutes'])} ; on-duty ND {fn(dd['on_duty_minutes'])} ; off {fn(dd['off_duty_minutes'])} ; {route} ; BOL {ex['bol']}")
        lines.append("")
        lines.append("=== Document 2: Dispatch memo ===")
        if namefirst:
            lines.append(f"Driver on {unit} this week: {name}.")
        Ls = [dd["driving_limit_hours"] for dd in days]
        if len(set(Ls)) == 1:
            lines.append(f"Daily driving limit for every date in Document 1: {Ls[0]} hours.")
        else:
            lines.append("Driving ceilings by date: " + "; ".join(f"{dd['date']} limit {dd['driving_limit_hours']} hours" for dd in days) + ".")
        if r.u(3) == 0:
            lines.append("Cycle reminder: 70 hours on duty in 8 days.")
        lines.append("")
        lines.append(f"=== Document 3: Shop work order for {unit} ===")
        lines.append(f"Last PM service: {last}; odometer {fn(odo)} mi")
        lines.append(f"{dl}: {defects}")
        lines.append(f"Unit disposition: {cue}")
        lines += vehicle_lines("packet")
        lines.append("")
        lines.append("=== Document 4: Request ===")
        lines.append(instr)

    facts = {
        "driver": {"name": name},
        "vehicle": {"unit": unit, "defects_open": defects, "service_state": state},
        "days": days,
    }
    return "\n".join(lines), facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        print(json.dumps({"id": f"d-s{a.seed}-t1468-{n:02d}", "sample_no": 1468, "input": text, "facts": facts}))


if __name__ == "__main__":
    main()
