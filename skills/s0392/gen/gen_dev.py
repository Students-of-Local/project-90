import argparse
import hashlib
import json


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def i(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).hexdigest()
        self.c += 1
        return int(d[:12], 16) % m

    def ch(self, lst):
        return lst[self.i(len(lst))]


PLACES = ["Riverside", "Harbor", "Maple Grove", "Cedar Point", "Lakeview", "Stonebridge",
          "Northgate", "Pine Hollow", "Brookfield", "Eastport", "Granite Ridge", "Willow Creek"]
TYPES = ["Clinic Annex", "Warehouse", "Fire Station", "Community Center", "Pump Station",
         "Library Addition", "Transit Depot", "Water Plant Office", "Maintenance Garage",
         "Supply Co Warehouse", "Senior Center", "Boat House"]
SUFFIX = ["", "", "", " Phase 2", " Building B", " Expansion"]

PREFIX = {"footing": "F", "slab": "S", "wall": "W", "grade_beam": "GB"}
ELEMS = ["footing", "slab", "wall", "grade_beam"]
MIXES = ["3000", "3500", "4000", "4500"]
WASTE = ["2", "3", "5", "5", "7.5", "8", "10", "12", "2.5", "6", "4"]


def make_member(r, el, mark):
    q = 1
    if el == "footing":
        q = 1 + r.i(12)
        lf = 2 + r.i(7)
        li = r.ch([0, 0, 3, 6, 6, 9])
        if r.i(2):
            wf, wi = lf, li
        else:
            wf, wi = 2 + r.i(6), r.ch([0, 0, 6])
        d = r.ch([10, 12, 12, 14, 16, 18, 20, 24])
    elif el == "slab":
        q = 1 + r.i(3)
        lf = 10 + r.i(50)
        li = r.ch([0, 0, 6, 11, 4, 3, 8])
        wf = 8 + r.i(32)
        wi = r.ch([0, 0, 6, 9, 11, 2])
        d = r.ch([4, 5, 6, 6, 8])
    elif el == "wall":
        q = 1 + r.i(6)
        lf = 8 + r.i(43)
        li = r.ch([0, 0, 4, 6, 10, 11])
        t = r.ch([6, 8, 8, 10, 12])
        wf, wi = (1, 0) if t == 12 else (0, t)
        d = r.ch([72, 96, 96, 108, 120, 144])
    else:
        q = 1 + r.i(6)
        lf = 10 + r.i(31)
        li = r.ch([0, 0, 4, 6, 8, 11])
        wf = r.ch([0, 1, 1])
        wi = r.ch([4, 6, 8, 0, 2]) if wf == 1 else r.ch([12 - 12 + 8, 10, 6])
        d = r.ch([18, 24, 24, 30, 36])
    return {"mark": mark, "element": el, "quantity": q, "length_ft": lf, "length_inch": li,
            "width_ft": wf, "width_inch": wi, "depth_in": d, "mix_psi": r.ch(MIXES)}


def cue(r, el, ftg_style):
    if el == "footing":
        return "FTG" if ftg_style else "footing"
    if el == "grade_beam":
        return "grade beam"
    return el


def dim(style, ft, inch):
    if style == 0:
        return f"{ft}' {inch}\""
    if style == 1:
        return f"{ft} ft {inch} in"
    return f"{ft}'{inch}\""


def build(seed, n):
    r = R(seed, n)
    project = r.ch(PLACES) + " " + r.ch(TYPES) + r.ch(SUFFIX)
    wp = r.ch(WASTE)
    waste = float(wp) if "." in wp else int(wp)
    cnt = r.ch([1, 2, 3, 4, 4, 5, 6, 7, 8])
    counters = {e: 0 for e in ELEMS}
    members = []
    for k in range(cnt):
        el = ELEMS[(r.i(4) + (k if k < 4 and r.i(2) else 0)) % 4]
        counters[el] += 1
        members.append(make_member(r, el, f"{PREFIX[el]}{counters[el]}"))
    dstyle = r.i(3)
    ftg = r.i(2)
    layout = r.i(3)
    wstr = f"{wp}%" if r.i(2) else f"{wp} percent"
    notes_w = r.ch([
        f"Add a waste and overage allowance of {wstr} to every concrete order.",
        f"Concrete orders to include {wstr} waste.",
        f"GENERAL NOTE 4: Contractor shall allow {wstr} for waste and overage.",
    ])
    other_notes = [
        "Concrete strengths are 28-day values as listed in the schedule.",
        "Order ready-mix by the cubic yard, separately for each mix.",
        "Dimensions are nominal and shown in feet and inches unless noted.",
        "Verify all dimensions against the foundation plan before placing.",
    ]
    notes = [notes_w] + [other_notes[(r.i(4) + j) % 4] for j in range(2)]
    notes = list(dict.fromkeys(notes))
    if r.i(2):
        notes = notes[1:] + notes[:1]
    qh = r.ch(["QTY", "Qty", "Quantity"])
    mh = r.ch(["Mix", "Concrete", "f'c"])
    lines = []
    if layout == 0:
        lines.append(f"Mark | Element | {qh} | Length | Width | Depth (in) | {mh}")
        for m in members:
            lines.append(" | ".join([
                m["mark"], cue(r, m["element"], ftg), str(m["quantity"]),
                dim(dstyle, m["length_ft"], m["length_inch"]),
                dim(dstyle, m["width_ft"], m["width_inch"]),
                str(m["depth_in"]), m["mix_psi"] + " psi"]))
    elif layout == 1:
        for m in members:
            lines.append(
                f"{m['mark']} {cue(r, m['element'], ftg)}, {qh} {m['quantity']}: "
                f"length {dim(dstyle, m['length_ft'], m['length_inch'])}, "
                f"width {dim(dstyle, m['width_ft'], m['width_inch'])}, "
                f"depth {m['depth_in']} in, {m['mix_psi']} psi concrete.")
    else:
        for m in members:
            lines.append(
                f"Mark {m['mark']}; type: {cue(r, m['element'], ftg)}; {qh}: {m['quantity']}; "
                f"L {dim(dstyle, m['length_ft'], m['length_inch'])} x "
                f"W {dim(dstyle, m['width_ft'], m['width_inch'])} x "
                f"D {m['depth_in']} in; mix {m['mix_psi']} psi")
    sheet = r.ch(["S201", "S301", "S101", "S210"])
    if r.i(2):
        head = f"{project}\nStructural drawing {sheet}, concrete schedule. Rev B.\n"
    else:
        head = (f"Drawing title block\nProject: {project}\nSheet {sheet}, structural concrete schedule. "
                f"Rev {r.ch(['A', 'B', 'C'])}.\n")
    text = head + "\nSCHEDULE\n" + "\n".join(lines) + "\n\nGENERAL NOTES\n" + "\n".join(notes)
    facts = {"project": project, "waste_pct": waste, "members": members}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        k = n
        while True:
            text, facts = build(a.seed, k)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            k += 1000
        print(json.dumps({"id": f"d-s{a.seed}-t392-{n:02d}", "sample_no": 392,
                          "input": text, "facts": facts}))


main()
