import argparse
import hashlib
import json
import sys

SURN = ["Okafor", "Lindqvist", "Marchetti", "Delgado", "Brennan", "Nakamura", "Haldane", "Osei", "Petrov", "Vasquez",
        "Whitlock", "Abernathy", "Castellano", "Duarte", "Fairbanks", "Grunwald", "Hollis", "Ibarra", "Jankowski", "Kowalczyk",
        "Laurent", "Mbeki", "Navarro", "Oyelaran", "Pemberton", "Quintero", "Radcliffe", "Sorensen", "Tran", "Underhill",
        "Valdez", "Winslow", "Yamada", "Zielinski", "Aldridge", "Bastien"]
GIVEN = ["Dennis", "Marta", "Luis", "Carla", "Terrence", "Hiro", "Alma", "Kwame", "Irina", "Mateo", "Gwen", "Orlando", "Priya",
         "Nolan", "Esther", "Rafael", "Tamsin", "Bruno", "Odessa", "Wendell", "Sasha", "Lamar", "Noor", "Dmitri", "Joelle", "Cyrus"]
MID = ["Ray", "Lee", "Anne", "James", "Marie", "Allen", "Jo", "Edward", "Rose", "Paul"]

POOL = [
    ("PC 459.2", "Burglary in the Second Degree", "felony"),
    ("HS 11350", "Possession of a Controlled Substance", "felony"),
    ("PC 211", "Robbery in the First Degree", "felony"),
    ("PC 487", "Grand Theft", "felony"),
    ("PC 245(a)", "Assault with a Deadly Weapon", "felony"),
    ("VC 10851", "Unlawful Taking of a Vehicle", "felony"),
    ("PC 273.5", "Corporal Injury to a Spouse", "felony"),
    ("PC 496", "Receiving Stolen Property", "felony"),
    ("HS 11379", "Transportation of a Controlled Substance", "felony"),
    ("PC 29800", "Prohibited Person in Possession of a Firearm", "felony"),
    ("PC 470(d)", "Forgery of Official Documents", "felony"),
    ("PC 647(f)", "Public Intoxication", "misdemeanor"),
    ("PC 484", "Petty Theft", "misdemeanor"),
    ("PC 415", "Disturbing the Peace", "misdemeanor"),
    ("PC 242", "Simple Battery", "misdemeanor"),
    ("VC 14601.1", "Driving on a Suspended License", "misdemeanor"),
    ("PC 602", "Trespass on Private Property", "misdemeanor"),
    ("PC 148(a)", "Resisting an Officer", "misdemeanor"),
    ("VC 23152", "Driving Under the Influence", "misdemeanor"),
    ("PC 653m", "Harassing Telephone Calls", "misdemeanor"),
    ("HS 11357", "Possession of Marijuana", "misdemeanor"),
    ("PC 166", "Contempt of Court", "misdemeanor"),
    ("VC 21453", "Failure to Stop at Red Signal", "infraction"),
    ("VC 22350", "Unsafe Speed for Conditions", "infraction"),
    ("VC 4000", "Expired Vehicle Registration", "infraction"),
    ("VC 27150", "Defective Muffler", "infraction"),
    ("PC 374.4", "Littering in a Public Place", "infraction"),
    ("MC 9.12", "Open Container in a Park", "infraction"),
    ("VC 21650", "Driving on the Wrong Side of the Road", "infraction"),
    ("VC 26708", "Obstructed Windshield", "infraction"),
    ("VC 12500", "Unlicensed Driver", "infraction"),
    ("MC 12.4", "Camping in a Public Right of Way", "infraction"),
]

STATUSES = ["pending", "convicted", "dismissed"]
CUES = {
    "pending": ["pending", "hearing set", "awaiting trial"],
    "convicted": ["convicted", "pleaded guilty", "found guilty"],
    "dismissed": ["dismissed", "dropped", "nolle prosequi"],
}
EXTRAS = {
    "pending": ["", ", bail review next", " per the clerk"],
    "convicted": [" at arraignment", ", sentencing to follow", ""],
    "dismissed": [" on motion of the DA", ", DA declined", ""],
}
ABBR = {"felony": "FEL", "misdemeanor": "MISD", "infraction": "INF"}
PREFIX = ["BK", "JL", "CC", "MC", "DT", "RJ", "HV"]
FACS = ["Ridgemont County Detention Center", "Harlan Valley Jail", "Pinecrest Municipal Jail",
        "Eastbrook Regional Holding Facility", "Calloway County Jail", "Stonebridge Detention Annex"]
AGENCIES = ["Harlan PD", "County Sheriff patrol", "Eastbrook Highway Patrol", "Pinecrest PD", "State Park Rangers"]
BAILS = [500, 2500, 5000, 10000, 25000, 75000, 150000]

L_NAME = ["Name", "Inmate name", "Subject", "Full name"]
L_ID = ["Booking No.", "Inmate ID", "Booking number", "Book #", "Inmate #"]
L_DOB = ["DOB", "Date of birth", "Birth date", "Born"]
L_BOOK = ["Booked", "Booking date", "Date booked", "Admit date"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def int(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.i}".encode()).hexdigest()
        self.i += 1
        return int(d[:12], 16) % m

    def pick(self, lst):
        return lst[self.int(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            k = self.int(i + 1)
            lst[i], lst[k] = lst[k], lst[i]
        return lst


def mdy(m, d, y):
    return f"{m:02d}/{d:02d}/{y}"


def rdate(r, y0, y1):
    return mdy(1 + r.int(12), 1 + r.int(28), y0 + r.int(y1 - y0 + 1))


def money(v, comma):
    return "$" + (f"{v:,}" if comma else str(v))


def note_body(r, status, cue):
    if cue == "hearing set":
        return "hearing set for " + rdate(r, 2026, 2026)
    return cue + r.pick(EXTRAS[status])


def make_facts(r, j):
    name = r.pick(SURN) + ", " + r.pick(GIVEN)
    if r.int(3) > 0:
        name += " " + r.pick(MID)
    pre = r.pick(PREFIX)
    if r.int(2):
        digits = str(100000 + r.int(899999))
    else:
        digits = str(10000 + r.int(89999))
    k = 1 + r.int(5)
    if j == 6:
        k = 1
    if j == 3 and k < 2:
        k = 2
    idxs = []
    while len(idxs) < k:
        x = r.int(len(POOL))
        if x not in idxs:
            idxs.append(x)
    charges = []
    for x in idxs:
        st, ds, lv = POOL[x]
        status = "dismissed" if j == 3 else STATUSES[r.int(3)]
        charges.append({"statute": st, "description": ds, "level": lv, "status": status})
    if j == 7 and all(c["status"] == "dismissed" for c in charges):
        charges[0]["status"] = "pending"
    return {
        "inmate_name": name,
        "inmate_id": pre + "-" + digits,
        "birth_date": rdate(r, 1951, 2005),
        "booking_date": rdate(r, 2024, 2026),
        "charges": charges,
    }


def extras_fields(r, comma):
    fl = [
        ("Housing", f"Unit {r.pick('ABCD')}{1 + r.int(9)}, bunk {1 + r.int(40)}"),
        ("Arresting agency", r.pick(AGENCIES)),
        ("Ht/Wt", f"{5 + r.int(2)} ft {r.int(12)} in / {130 + r.int(100)} lb"),
        ("Bail total", money(r.pick(BAILS), comma)),
    ]
    sel = [e for e in fl if r.int(3) > 0]
    return sel or fl[:1]


def notes_lines(r, charges, cues, style_mix):
    order = list(range(len(charges)))
    if r.int(2):
        order = r.shuffle(order)
    lines = []
    style = r.int(3)
    sep = r.pick([": ", " - "])
    for i in order:
        c = charges[i]
        st = style if not style_mix else r.int(3)
        if st == 0:
            ref = f"Ct {i + 1}"
        elif st == 1:
            ref = c["statute"]
        else:
            ref = f"Ct {i + 1} ({c['statute']})"
        lines.append(ref + sep + note_body(r, c["status"], cues[i]))
    return lines


def layout_a(r, f, cues):
    comma = r.int(2) == 0
    abbr = r.int(2) == 0
    fac = r.pick(FACS)
    upper = r.int(5) == 0
    name = f["inmate_name"]
    name_first = r.int(2) == 0
    fields = [(r.pick(L_ID), f["inmate_id"]), (r.pick(L_DOB), f["birth_date"]),
              (r.pick(L_BOOK), f["booking_date"])]
    if not name_first:
        fields.append((r.pick(L_NAME), name))
    fields += extras_fields(r, comma)
    fields = r.shuffle(fields)
    lines = []
    if name_first:
        lines.append(f"{name} -- booking sheet, {fac}")
    else:
        lines.append(f"{fac.upper()} - BOOKING SHEET")
    if r.int(2):
        for a, b in fields:
            lines.append(f"{a}: {b}")
    else:
        for i in range(0, len(fields), 2):
            lines.append(" | ".join(f"{a}: {b}" for a, b in fields[i:i + 2]))
    lines.append("")
    cols = ["Ct", "Statute", "Charge", "Lvl" if abbr else "Level"]
    if r.int(2):
        cols = ["Ct", "Charge", "Statute", cols[3]]
    with_bail = r.int(2) == 0
    if with_bail:
        cols.append("Bail")
    lines.append(" | ".join(cols))
    for i, c in enumerate(f["charges"]):
        lv = ABBR[c["level"]] if abbr else c["level"]
        cell = {"Ct": str(i + 1), "Statute": c["statute"], "Charge": c["description"], cols[3]: lv}
        row = [cell[x] for x in cols[:4]]
        if with_bail:
            row.append(money(r.pick(BAILS), comma))
        lines.append(" | ".join(row))
    lines.append("")
    lines.append("Court notes:")
    lines += notes_lines(r, f["charges"], cues, r.int(2) == 0)
    return "\n".join(lines)


def layout_b(r, f, cues):
    comma = r.int(2) == 0
    fac = r.pick(FACS)
    name = f["inmate_name"]
    dob_l = r.pick(["date of birth", "DOB", "birth date"])
    bk_l = r.pick(["booking number", "inmate number", "booking no."])
    adm = r.pick(["booked into", "admitted to", "processed at"])
    if r.int(2):
        s1 = (f"{name} was {adm} {fac} on {f['booking_date']}; {dob_l} {f['birth_date']}, "
              f"{bk_l} {f['inmate_id']}.")
    else:
        s1 = (f"Intake summary for {name}; {bk_l} {f['inmate_id']}, {dob_l} {f['birth_date']}, "
              f"{adm} {fac} on {f['booking_date']}.")
    ex = extras_fields(r, comma)
    s2 = "Other intake entries: " + "; ".join(f"{a.lower()} {b}" for a, b in ex) + "."
    ch = f["charges"]
    parts = []
    for i, c in enumerate(ch):
        parts.append(f"count {i + 1}, {c['statute']} {c['description']}, listed as {c['level']}")
    s3 = (f"The sheet shows {len(ch)} charge{'s' if len(ch) != 1 else ''}: " + "; ".join(parts) + ".")
    nl = notes_lines(r, ch, cues, True)
    s4 = "The court notes read as follows. " + " ".join(x + "." for x in nl)
    segs = [s1, s2, s3, s4]
    if r.int(2):
        segs = [s1, s3, s2, s4]
    return " ".join(segs)


def layout_c(r, f, cues):
    comma = r.int(2) == 0
    abbr = r.int(2) == 0
    fac = r.pick(FACS)
    name = f["inmate_name"]
    name_first = r.int(2) == 0
    fields = [(r.pick(L_ID), f["inmate_id"]), (r.pick(L_DOB), f["birth_date"]),
              (r.pick(L_BOOK), f["booking_date"])]
    if not name_first:
        fields.append((r.pick(L_NAME), name))
    fields = r.shuffle(fields)
    out = []
    if name_first:
        out.append(f"{name} / face sheet / {fac}")
    else:
        out.append("[1] BOOKING FACE SHEET")
    for a, b in fields:
        out.append(f"{a}: {b}")
    out.append(f"Facility: {fac}")
    out.append("")
    out.append("[2] CHARGE SHEET")
    style = r.int(2)
    for i, c in enumerate(f["charges"]):
        lv = ABBR[c["level"]] if abbr else c["level"]
        if style == 0:
            out.append(f"{i + 1}. {c['statute']} | {c['description']} | {lv}")
        else:
            out.append(f"{i + 1}) {c['description']} ({c['statute']}) [{lv}]")
    out.append("")
    out.append("[3] CLERK NOTES")
    out += notes_lines(r, f["charges"], cues, r.int(2) == 0)
    out.append("")
    out.append("[4] HOUSING AND PROPERTY")
    for a, b in extras_fields(r, comma):
        out.append(f"{a}: {b}")
    out.append(f"Property bags: {1 + r.int(4)}")
    return "\n".join(out)


def build(seed, j, attempt):
    r = R(seed, j + 100 * attempt)
    f = make_facts(r, j)
    cues = [r.pick(CUES[c["status"]]) for c in f["charges"]]
    layout = (j + seed) % 3
    if layout == 0:
        text = layout_a(r, f, cues)
    elif layout == 1:
        text = layout_b(r, f, cues)
    else:
        text = layout_c(r, f, cues)
    return f, text


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for j in range(a.per_task):
        attempt = 0
        while True:
            f, text = build(a.seed, j, attempt)
            if norm(text) not in seen:
                break
            attempt += 1
        seen.add(norm(text))
        row = {"id": f"d-s{a.seed}-t880-{j:02d}", "sample_no": 880, "input": text, "facts": f}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
