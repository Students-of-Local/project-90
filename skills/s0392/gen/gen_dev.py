import argparse
import hashlib
import json


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def r(self, k):
        self.c += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        return int.from_bytes(d[:8], 'big') % k

    def pick(self, lst):
        return lst[self.r(len(lst))]

    def shuffled(self, lst):
        return sorted(lst, key=lambda _x: self.r(10 ** 6))


def fmt(x):
    x = float(x)
    if x == int(x):
        return str(int(x))
    return '%g' % x


def num(x):
    return int(x) if float(x) == int(x) else float(x)


FIRST = ["Quillon", "Harbor View", "Maple Ridge", "Cedar Point", "Alder Creek", "Brookfield",
         "Tamarack", "Northgate", "Willow Bend", "Sandstone", "Eastmoor", "Fernhill",
         "Gannet Cove", "Orchard Lane"]
SECOND = ["Depot Garage", "Annex", "Pump Station", "Community Center", "Storage Building",
          "Maintenance Shop", "Transit Shelter", "Water Plant Addition", "Warehouse",
          "Fire Station", "Equipment Barn", "Filter Building"]
CUES = {
    "footing": ["spread footing", "strip footing", "continuous footing"],
    "slab": ["slab on grade", "floor slab", "concrete slab"],
    "pier": ["pier pad", "column pad", "pedestal pad"],
}
KINDS = ["footing", "slab", "pier"]
PREFIX = {"footing": ["F", "FT"], "slab": ["SL", "SOG"], "pier": ["P", "PP"]}


def build(seed, n):
    g = R(seed, n)
    name = g.pick(FIRST) + " " + g.pick(SECOND)
    sheet = g.pick(["S-", "SD-", "ST-"]) + str(100 + g.r(400))
    mix = ["3000", "4000", "5000"][(n + 2 * seed) % 3]
    waste = g.pick([3, 5, 5, 6, 7.5, 8, 10, 12, 15])
    base = g.pick([3, 4, 4, 5, 6, 8])
    cap = g.pick([6, 8, 8.5, 9, 10, 10, 12])
    count = 2 + g.r(5)
    start = g.r(3)
    hy = g.r(2)
    counters = {}
    elems = []
    phrases = []
    for i in range(count):
        if i < 3:
            kind = KINDS[(start + i) % 3]
        else:
            kind = KINDS[g.r(3)]
        counters[kind] = counters.get(kind, 0) + 1
        mark = g.pick(PREFIX[kind]) + ("-" if hy else "") + str(counters[kind])
        ph = g.pick(CUES[kind])
        if kind == "footing":
            if ph != "spread footing" and g.r(2):
                L = (20 + g.r(61)) / 2.0
                W = (3 + g.r(4)) / 2.0
            else:
                L = (4 + g.r(10)) / 2.0
                W = (3 + g.r(8)) / 2.0
            T = 10 + g.r(15)
            Q = 1 + g.r(12)
        elif kind == "slab":
            L = (20 + g.r(101)) / 2.0
            W = (16 + g.r(65)) / 2.0
            T = 4 + g.r(5)
            Q = 1 + g.r(3)
        else:
            L = (4 + g.r(5)) / 2.0
            W = (4 + g.r(5)) / 2.0
            T = 8 + g.r(13)
            Q = 2 + g.r(15)
        elems.append({"mark": mark, "kind": kind, "length_ft": num(L), "width_ft": num(W),
                      "thickness_in": T, "quantity": Q})
        phrases.append(ph)
    facts = {"project_name": name, "sheet_no": sheet, "mix_psi": mix,
             "waste_percent": num(waste), "base_in": num(base),
             "truck_capacity_cy": num(cap), "elements": elems}
    return g, facts, phrases


def note_lines(g, facts, mixp, wp):
    b = fmt(facts["base_in"])
    c = fmt(facts["truck_capacity_cy"])
    mixn = g.pick(["Concrete: {mixp} at 28 days, all cast-in-place elements.",
                   "All structural concrete shall have f'c = {mixp}.",
                   "Mix design - {mixp} minimum compressive strength."]).format(mixp=mixp)
    wn = g.pick(["Allow {wp} waste and overage on concrete quantities.",
                 "Order concrete with {wp} added for waste.",
                 "Waste/overage allowance: {wp}."]).format(wp=wp)
    bn = g.pick(["Slabs on grade bear on {b} in. compacted crushed stone base.",
                 "Provide {b} in. compacted stone base under all slabs on grade.",
                 "Stone base thickness under slabs: {b} in., compacted."]).format(b=b)
    tn = g.pick(["Ready-mix truck capacity {c} cy per load.",
                 "Plan deliveries on {c} cubic yard trucks.",
                 "Each ready-mix load = {c} cy."]).format(c=c)
    return g.shuffled([mixn, wn, bn, tn])


def layout_table(g, facts, phrases, mixp, wp):
    name, sheet = facts["project_name"], facts["sheet_no"]
    t = g.r(3)
    if t == 0:
        title = f"{name} - Sheet {sheet} - Concrete Element Schedule"
    elif t == 1:
        title = f"DRAWING {sheet} | Foundation and Slab Schedule | {name}"
    else:
        title = f"Title block: {name}, sheet no. {sheet}, drawn by TKR, checked MLP, rev B"
    lines = [title, "", "GENERAL NOTES"]
    for i, s in enumerate(note_lines(g, facts, mixp, wp)):
        lines.append(f"{i + 1}. {s}")
    lines.append("")
    keys = ["mark", "type", "L", "W", "T", "Q", "X"]
    if g.r(2):
        order = g.shuffled(keys)
    else:
        order = ["mark"] + g.shuffled(keys[1:])
    if g.r(3) == 0:
        order.remove("X")
    heads = {"mark": g.pick(["Mark", "Elem", "Mk"]),
             "type": g.pick(["Type", "Description", "Element type"]),
             "L": g.pick(["L (ft)", "Length ft", "Length (ft)"]),
             "W": g.pick(["W (ft)", "Width ft", "Width (ft)"]),
             "T": g.pick(["Thk (in)", "Thickness in", "Depth (in)"]),
             "Q": g.pick(["Qty", "Quantity", "No. req'd"]),
             "X": g.pick(["Rebar", "Grid", "Remarks"])}
    lines.append(" | ".join(heads[k] for k in order))
    for e, ph in zip(facts["elements"], phrases):
        xv = {"Rebar": g.pick(["#4 @ 12 o.c.", "#5 @ 16 o.c.", "#4 @ 18 o.c. each way"]),
              "Grid": g.pick(["B/2", "C-4", "A/1", "D/6"]),
              "Remarks": g.pick(["see detail 3", "verify in field", "cold joint at grid", "none"])}[heads["X"]]
        vals = {"mark": e["mark"], "type": ph, "L": fmt(e["length_ft"]), "W": fmt(e["width_ft"]),
                "T": str(e["thickness_in"]), "Q": str(e["quantity"]), "X": xv}
        lines.append(" | ".join(vals[k] for k in order))
    return "\n".join(lines)


def layout_prose(g, facts, phrases, mixp, wp):
    name, sheet = facts["project_name"], facts["sheet_no"]
    b = fmt(facts["base_in"])
    c = fmt(facts["truck_capacity_cy"])
    intro = g.pick([
        f"{name} (sheet {sheet}) needs a concrete takeoff from the structural notes.",
        f"For sheet {sheet} of the {name} job, the structural notes read as follows.",
        f"Structural drawing {sheet}, {name}: the notes below govern the foundation pour.",
        f"{name} is covered by sheet {sheet}; here is what the notes and schedule say."])
    parts = [
        g.pick([f"Concrete is specified at {mixp}.", f"All concrete must reach {mixp} at 28 days."]),
        g.pick([f"The notes allow {wp} for waste and overage.", f"Waste allowance is {wp}."]),
        g.pick([f"Slabs sit on a compacted stone base {b} in. thick.",
                f"Under slabs on grade, place {b} in. of compacted stone."]),
        g.pick([f"Trucks are {c} cy per load.", f"Ready-mix trucks hold {c} cubic yards each."]),
    ]
    parts = g.shuffled(parts)
    ts = g.r(3)
    sents = []
    for e, ph in zip(facts["elements"], phrases):
        m, L, W = e["mark"], fmt(e["length_ft"]), fmt(e["width_ft"])
        T, Q = e["thickness_in"], e["quantity"]
        if ts == 0:
            sents.append(f"{m} is a {ph}, {L} ft long by {W} ft wide and {T} in. thick, quantity {Q}.")
        elif ts == 1:
            sents.append(f"Mark {m} ({ph}): {L} ft x {W} ft x {T} in. deep, {Q} required.")
        else:
            sents.append(f"The schedule shows {Q} of {m}, each a {ph} at {L} ft by {W} ft, {T} in. thick.")
    return intro + " " + " ".join(parts) + "\n\nSchedule: " + " ".join(sents)


def layout_packet(g, facts, phrases, mixp, wp):
    name, sheet = facts["project_name"], facts["sheet_no"]
    first = g.pick([f"{name} / sheet {sheet} - drawing packet",
                    f"Drawing packet for {name}, sheet {sheet}"])
    lines = [first, "", "--- Document 1: Title block ---",
             g.pick([f"Project: {name}", f"Job: {name}"]),
             g.pick([f"Sheet: {sheet}", f"Drawing no. {sheet}"]),
             g.pick(["Issued for permit, rev C, 2024-05-09", "Issued for construction, rev 2, 2023-11-27"]),
             "", "--- Document 2: General notes ---"]
    for i, s in enumerate(note_lines(g, facts, mixp, wp)):
        lines.append(f"Note {i + 1}: {s}")
    lines += ["", "--- Document 3: Concrete schedule ---"]
    ts = g.r(3)
    for e, ph in zip(facts["elements"], phrases):
        m, L, W = e["mark"], fmt(e["length_ft"]), fmt(e["width_ft"])
        T, Q = e["thickness_in"], e["quantity"]
        if ts == 0:
            lines.append(f"{m} | {ph} | {L} x {W} ft | {T} in thick | qty {Q}")
        elif ts == 1:
            lines.append(f"{m}: {Q} x {ph}, {L} ft by {W} ft, {T} in")
        else:
            lines.append(f"Element {m} - {ph} - plan {L} ft x {W} ft - thk {T} in - {Q} total")
    lines += ["", "--- Document 4: Estimator's cover note ---",
              g.pick(["Please take off footprint areas and concrete from the schedule above; supplier is Redline Ready-Mix.",
                      "Takeoff requested for the pour; confirm quantities against the notes before ordering."])]
    return "\n".join(lines)


def make(seed, n):
    g, facts, phrases = build(seed, n)
    comma = g.r(2)
    mixp = (f"{int(facts['mix_psi']):,} psi" if comma else f"{facts['mix_psi']} psi")
    w = fmt(facts["waste_percent"])
    wp = f"{w}%" if g.r(2) else f"{w} percent"
    lay = (n + seed) % 3
    if lay == 0:
        text = layout_table(g, facts, phrases, mixp, wp)
    elif lay == 1:
        text = layout_prose(g, facts, phrases, mixp, wp)
    else:
        text = layout_packet(g, facts, phrases, mixp, wp)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = make(a.seed, n)
        row = {"id": f"d-s{a.seed}-t392-{n:02d}", "sample_no": 392,
               "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
