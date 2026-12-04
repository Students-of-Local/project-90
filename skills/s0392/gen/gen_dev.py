import argparse
import hashlib
import json

FIRST = ["Harbor", "Cedar Ridge", "Maple Hollow", "Granite", "Willow Creek", "Summit",
         "Riverbend", "Pine Terrace", "Copper Basin", "Lakeshore", "Falcon", "Juniper",
         "Stonebridge", "Alder", "Northgate", "Quarry Hill", "Sable", "Brookfield",
         "Ironwood", "Meadowlark"]
KIND = ["Pump Station", "Lab Annex", "Maintenance Garage", "Storage Building",
        "Transit Shelter", "Water Treatment Building", "Community Pavilion",
        "Equipment Shed", "Control House", "Apparatus Bay", "Recycling Depot",
        "Visitor Center", "Chemical Building", "Boathouse", "Generator Building"]
STR = [2500, 3000, 3500, 4000, 4500, 5000]
THICK = [4, 5, 6, 8, 10, 12]
WASTE = [3, 5, 5, 7.5, 8, 10]
SPACING = [12, 16, 18, 24]


def H(seed, n, k, m):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big") % m


def ftin(v):
    return str(v) + "'-0\""


def make_bays(seed, n, k):
    hh = lambda j, m: H(seed, n, j, m)
    cnt = [1, 2, 2, 3, 3, 3, 4, 4, 5][hh(10 + k, 9)]
    mode = hh(12 + k, 3)
    base = 10 + hh(14 + k, 13)
    if mode == 0:
        lst = [base] * cnt
    elif mode == 1:
        lst = [base] * cnt
        if cnt > 1:
            lst[-1] = max(8, base - 4)
    else:
        lst = [10 + hh(30 + k * 10 + i, 15) for i in range(cnt)]
    return lst


def bays_phrase(b):
    if len(b) == 1:
        return f"one bay of {b[0]} ft"
    return "bays of " + ", ".join(str(x) for x in b) + " ft in that order"


def render(seed, n):
    g = seed * 10 + n
    hh = lambda k, m: H(seed, n, k, m)
    name = FIRST[(g * 3 + seed) % len(FIRST)] + " " + KIND[(g * 5 + hh(1, 15)) % len(KIND)]
    b1 = make_bays(seed, n, 0)
    b2 = make_bays(seed, n, 1)
    thick = THICK[hh(2, len(THICK))]
    s = hh(62, 4)
    m = hh(60, 5)
    if m < 2:
        notes_s, spec_s = STR[s], STR[s + 1 + hh(63, 2)]
    elif m < 4:
        spec_s, notes_s = STR[s], STR[s + 1 + hh(63, 2)]
    else:
        notes_s = spec_s = STR[s + hh(63, 2)]
    waste = WASTE[hh(3, len(WASTE))]
    k = [3, 4, 5, 6][(g + g // 4) % 4]
    sp = SPACING[hh(4, 4)]
    facts = {
        "project_name": name,
        "direction_1_bays_ft": b1,
        "direction_2_bays_ft": b2,
        "thickness_in": thick,
        "notes_strength_psi": notes_s,
        "spec_strength_psi": spec_s,
        "waste_pct": waste,
        "bar_size": f"#{k}",
        "bar_spacing_in": sp,
    }
    cf = hh(40, 2) == 0
    num = (lambda v: f"{v:,}") if cf else (lambda v: str(v))
    psi = "PSI" if hh(41, 3) == 0 else "psi"
    S = num(notes_s)
    S2 = num(spec_s)
    bf = hh(42, 3)
    tail = [f"{sp} in o.c. each way", f"{sp} in. on centers each way", f"{sp} in o.c. EW"][hh(43, 3)]
    if bf == 2:
        barph = f"#{k} at {tail}"
    elif bf == 1:
        barph = f"No. {k} bars at {tail}"
    else:
        barph = f"#{k} bars at {tail}"
    wp = f"{waste}%" if hh(44, 2) == 0 else f"{waste} percent"
    tt = [f"{thick} in", f"{thick} in.", f"{thick}-inch"][hh(45, 3)]
    notes_ph = [
        f"Concrete f'c = {S} {psi} at 28 days unless noted otherwise.",
        f"Concrete compressive strength: {S} {psi} (28-day).",
        f"All structural concrete shall be {S} {psi} minimum.",
    ][hh(46, 3)]
    spec_ph = [
        f"Compressive strength at 28 days: {S2} {psi}.",
        f"Mix shall develop {S2} {psi} minimum at 28 days.",
        f"Design strength {S2} {psi}.",
    ][hh(47, 3)]
    waste_ph = [
        f"Allow {wp} waste on the concrete order quantity.",
        f"Concrete waste factor: {wp}.",
        f"Order concrete with a {wp} overage for waste and spillage.",
    ][hh(48, 3)]
    swap = hh(54, 2)
    kind1, kind2 = ("lettered", "numbered") if swap == 0 else ("numbered", "lettered")

    def lab(kind, i):
        return chr(65 + i) if kind == "lettered" else str(i + 1)

    dl = [("Dir 1", "Dir 2"), ("Direction 1", "Direction 2"), ("First direction", "Second direction")][hh(55, 3)]
    day = 1 + hh(53, 28)
    rev = hh(56, 5)
    sheet_no = 101 + hh(57, 4)
    layout = g % 3
    name_first = hh(52, 2) == 0
    perm_i = hh(49, 6)
    perms = [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)]
    perm = perms[perm_i]

    if layout == 0:
        if name_first:
            title = f"{name} | Foundation Plan | Sheet S{sheet_no} | Rev {rev} | Issued {day} Mar 2024"
        else:
            title = f"Sheet S{sheet_no} Foundation Plan | Project: {name} | Rev {rev} | Checked by JKT"
        rows = ["FOUNDATION PLAN - GRID BAY DIMENSIONS (centerline to centerline)",
                "Direction | Grid lines | Bay dimension"]
        for i, b in enumerate(b1):
            rows.append(f"{dl[0]} | {lab(kind1, i)} to {lab(kind1, i + 1)} | {ftin(b)}")
        for i, b in enumerate(b2):
            rows.append(f"{dl[1]} | {lab(kind2, i)} to {lab(kind2, i + 1)} | {ftin(b)}")
        rows.append(f"({dl[0]} runs along the {kind1} lines, {dl[1]} along the {kind2} lines.)")
        plan = "\n".join(rows)
        notes = "\n".join([
            "GENERAL NOTES",
            "1. Verify all dimensions and grades in the field before placing concrete.",
            "2. " + notes_ph,
            "3. Vapor retarder and subgrade preparation per geotechnical report.",
            "4. Slab thickness and reinforcing per specification section.",
        ])
        spec = "\n".join([
            "SPECIFICATION SECTION 03 30 00 - CAST-IN-PLACE CONCRETE (excerpt)",
            f"2.1 Slab-on-grade: {tt} thick. {spec_ph}",
            f"2.2 Reinforcement: ASTM A615 Grade 60 deformed bars. Slab mat: {barph}.",
            "3.4 Estimating: " + waste_ph,
        ])
        blocks = [plan, notes, spec]
        text = title + "\n\n" + "\n\n".join(blocks[i] for i in perm)
    elif layout == 1:
        d1 = f"the first grid direction ({kind1} lines)"
        d2 = f"the second grid direction ({kind2} lines)"
        bp1 = bays_phrase(b1)
        bp2 = bays_phrase(b2)
        t = hh(50, 3)
        if t == 0:
            text = (f"{name} slab-on-grade takeoff. On the foundation plan, {d1} has {bp1} and {d2} has {bp2}. "
                    f"The general notes give concrete at {S} {psi}; the specification section on cast-in-place "
                    f"concrete gives {S2} {psi}. The spec calls for a slab {tt} thick reinforced with {barph}, "
                    f"and the estimating guide adds {wp} waste to the concrete.")
        elif t == 1:
            text = (f"Please run the takeoff for the {name} slab. Foundation plan grid: {d1} shows {bp1}; "
                    f"{d2} shows {bp2}. Per the spec the slab is {tt} thick with {barph}. "
                    f"Strength is called out twice: {S} {psi} in the general notes and {S2} {psi} in the "
                    f"specification section. Use a {wp} waste allowance on the order.")
        else:
            text = (f"Email from the project engineer re {name}: the plan sheet lists {d2} with {bp2}, and "
                    f"{d1} with {bp1}. Spec section: {tt} slab, {barph}, strength {S2} {psi}. "
                    f"General notes on the sheet say {S} {psi}. Waste allowance for the concrete order is {wp}.")
    else:
        pk = 100 + hh(58, 800)
        if name_first:
            head = f"{name} - bid packet {pk}"
            trans_proj = "Subject: slab takeoff for the project named above."
        else:
            head = f"BID PACKET {pk}"
            trans_proj = f"Project: {name}"
        trans = "\n".join([
            "Transmittal",
            trans_proj,
            "To: civil engineering technician. From: estimating.",
            f"Due {day} Mar 2024. Task: read the plan and spec, then give slab dimensions, concrete and rebar.",
            "Estimator note: " + waste_ph,
        ])
        plan = "\n".join([
            f"Sheet S{sheet_no} - Foundation plan, grid callouts (centerline to centerline)",
            f"{dl[0]} ({kind1} lines), bays in order: " + ", ".join(ftin(x) for x in b1),
            f"{dl[1]} ({kind2} lines), bays in order: " + ", ".join(ftin(x) for x in b2),
            f"Revision {rev}. Slab edge thickening per detail sheet.",
        ])
        notes = "\n".join([
            "Sheet S001 - General notes",
            "A. Contractor to verify dimensions in the field.",
            "B. " + notes_ph,
            "C. Provide vapor retarder under slab.",
        ])
        spec = "\n".join([
            "Specification 03 30 00, Cast-in-place concrete (excerpt)",
            f"Part 2 Products. Slab-on-grade thickness: {tt}. {spec_ph}",
            f"Reinforcement: ASTM A615 Grade 60, single slab mat of {barph}.",
        ])
        docs = [plan, notes, spec]
        parts = [trans] + [docs[i] for i in perm]
        out = []
        for i, p in enumerate(parts):
            out.append(f"[Doc {i + 1}]\n{p}")
        text = head + "\n\n" + "\n\n".join(out)
    return facts, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        facts, text = render(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text += f"\nFile ref {a.seed}{n}."
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t392-{n:02d}", "sample_no": 392, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
