import argparse
import hashlib
import json
import datetime


class R:
    def __init__(self, seed, tag):
        self.seed = seed
        self.tag = tag
        self.k = 0

    def u(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.tag}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], 'big') % m

    def bit(self):
        return self.u(2)

    def pick(self, seq):
        return seq[self.u(len(seq))]

    def sample(self, seq, k):
        pool = list(seq)
        out = []
        for _ in range(k):
            out.append(pool.pop(self.u(len(pool))))
        return out


N1 = ["Harbor", "Maple", "Cedar", "Lakeside", "Northgate", "Willow", "Granite", "Riverside",
      "Pinehurst", "Summit", "Aldergrove", "Copperfield", "Oakmere", "Stonebridge", "Brightwater",
      "Fairmont", "Ashford", "Kestrel", "Linden", "Marlow"]
N2 = ["Annex", "Library", "Pavilion", "Clinic", "Community Centre", "Residences", "Arts Hall",
      "Fire Station", "Primary School", "Market Hall", "Townhouses", "Research Lab", "Transit Hub",
      "Visitor Centre", "Office Block", "Gymnasium"]
SIZES = ["Single-storey", "Two-storey", "Three-storey", "Four-storey", "Five-storey", "Split-level"]
TYPES = ["civic annex", "teaching block", "public library", "medical clinic", "mixed-use residential block",
         "fire station", "community hall", "research laboratory", "bus terminal", "office building"]
FEATS = ["curved glass frontage", "a timber-clad atrium", "a green roof", "north-facing clerestory windows",
         "a double-height entrance hall", "a covered colonnade", "a central courtyard garden",
         "a cantilevered upper floor", "a stepped terrace roof"]
STRUCTS = ["Steel moment frame", "Load-bearing masonry", "Reinforced concrete flat slab",
           "Glulam timber post-and-beam", "Cross-laminated timber panels on concrete podium",
           "Braced steel frame", "Precast concrete panel system", "Light-gauge steel stud framing"]
COLORS = ["Slate grey with white trim", "Warm sand render with charcoal window frames",
          "Off-white walls and natural oak accents", "Brick red with black steel details",
          "Pale green cladding and zinc roof", "Deep blue panels with silver mullions",
          "Matte black frame with cedar soffits", "Cream and terracotta"]
MATS = [("Brick veneer", "sq m", 800, 9000, 50), ("Structural steel", "kg", 20000, 400000, 500),
        ("Ready-mix concrete", "cu m", 150, 6000, 10), ("Glulam beams", "pieces", 40, 600, 1),
        ("Curtain wall glazing", "sq m", 200, 3000, 10), ("Roof membrane", "sq m", 500, 6000, 25),
        ("Gypsum board", "sheets", 1000, 30000, 50), ("Ceramic floor tile", "sq m", 300, 5000, 10),
        ("Aluminium window frames", "units", 20, 400, 1), ("Rebar", "kg", 5000, 90000, 100),
        ("Standing seam roofing", "sq m", 400, 4500, 10), ("Oak veneer plywood", "sheets", 60, 1800, 2),
        ("Concrete masonry units", "blocks", 2000, 60000, 100), ("Rigid insulation", "sq m", 600, 8000, 20)]
EQUIP = ["Passenger elevator", "Rooftop HVAC unit", "Standby diesel generator", "Fire sprinkler system",
         "Solar PV array", "Tower crane", "Heat pump", "Commercial kitchen extraction hood",
         "Water treatment skid", "Backup battery bank", "Scissor lift", "Fire alarm panel", "Platform lift"]
ENOTES = ["supply and install", "owner-furnished", "provisional item", "temporary works"]
CONTS = [4, 5, 6.5, 7.5, 8, 8.5, 10, 12, 12.5, 15, 18]
FIRMS = ["Okafor & Lindqvist Architects", "Brennan Tsai Studio", "Delmar Partners",
         "Nakamura Reyes Architecture", "Halvorsen Design Group", "Petrov-Wells Architects"]
CONTACTS = ["Dana Whitlock", "Ibrahim Soto", "Mei Anderssen", "TomasReyes", "Priya Halloran", "Jonas Kimura"]
STREETS = ["Quarry Lane", "Mill Road", "Station Approach", "Elm Terrace", "Foundry Street", "Canal Way"]
SUPPLIERS = ["Calder Supply", "Norwood Materials", "Ketterly & Sons", "Brightline Trade", "Ostrand Merchants"]
STATUS = ["ordered", "quoted", "to be confirmed", "in stock"]


def cap1(s):
    return s[0].upper() + s[1:]


def low1(s):
    return s[0].lower() + s[1:]


def q(s):
    return s if s[0].islower() else '"%s"' % s


def join_and(xs):
    if len(xs) == 1:
        return xs[0]
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def fmt(v, commas):
    return f"{v:,}" if commas else str(v)


def money(v, commas, form):
    n = fmt(v, commas)
    return ["$" + n, "USD " + n, "US$" + n][form]


def commercial(r, cost_s, pct, w):
    wk = "wks" if r.u(100) < 35 else "weeks"
    wt = f"{w} {wk}"
    cl = r.pick(["base cost", "base estimate", "estimated base cost", "base construction cost", "base budget"])
    cp = r.pick([f"a contingency of {pct}", f"{pct} contingency", f"contingency allowance of {pct}",
                 f"contingency at {pct}", f"cont. {pct}"])
    t = r.u(4)
    if t == 0:
        return (f"Cost plan: {cl} {cost_s} excluding land, fees and furniture, with {cp} carried on top. "
                f"Construction time is {wt} from site possession.")
    if t == 1:
        return (f"The {cl} comes to {cost_s} (excl. taxes) and the contractor programme allows {wt} for "
                f"construction; the estimator has applied {cp}.")
    if t == 2:
        return f"Programme: construction duration {wt}. Budget: {cl} {cost_s}, plus {cp}."
    return f"Estimator's note - {cl} {cost_s}; {cp}; build period {wt}."


def make(seed, i):
    r = R(seed, f"379-{i}")
    layout = (i + seed) % 3
    lower = r.u(100) < (65 if layout == 1 else 20)
    adj = low1 if lower else (lambda s: s)

    name = r.pick(N1) + " " + r.pick(N2)
    suffixes = [" Rev C", " (Rev B)", f" - PRJ-{1000 + r.u(9000)}", " [issue 3]", " / DD-02", " rev 2"]
    suffix = r.pick(suffixes) if r.u(100) < 45 else ""
    nf = name + suffix

    design = adj(f"{r.pick(SIZES)} {r.pick(TYPES)} with {r.pick(FEATS)}")
    structure = adj(r.pick(STRUCTS))
    color = adj(r.pick(COLORS))
    qc = bool(r.bit())
    mats = []
    for (item, unit, lo, hi, step) in r.sample(MATS, 2 + r.u(4)):
        qty = lo + r.u((hi - lo) // step + 1) * step
        mats.append({"item": adj(item), "qty": qty, "qs": fmt(qty, qc), "unit": unit})
    equip = [adj(e) for e in r.sample(EQUIP, 1 + r.u(4))]

    if r.bit():
        base = (150 + r.u(47000)) * 1000
    else:
        base = (r.u(9000) + 500) * 100
    cc = bool(r.bit())
    cost_s = money(base, cc, r.u(3))
    cont = r.pick(CONTS)
    pct = f"{cont}%" if r.bit() else f"{cont} percent"
    weeks = 10 + r.u(131)

    firm = r.pick(FIRMS)
    contact = r.pick(CONTACTS)
    addr = f"{10 + r.u(190)} {r.pick(STREETS)}"
    d = datetime.date(2023, 1, 1) + datetime.timedelta(days=r.u(700))
    date = d.isoformat() if r.bit() else d.strftime("%d %B %Y")
    permit = f"BP-{23 + r.u(3)}-{r.u(9000) + 100:04d}"
    gfa = fmt(1200 + r.u(20000), bool(r.bit()))
    com = commercial(r, cost_s, pct, weeks)
    start_name = bool(r.bit())

    design_lbl = r.pick(["Design intent", "Design description", "Concept", "Design summary"])
    struct_lbl = r.pick(["Structural system", "Structure", "Structural frame", "Structure spec"])
    color_lbl = r.pick(["Colour scheme", "Color / finish", "Finishes and colour", "Colour palette"])
    qh = r.pick(["Qty", "Quantity", "Amount req'd"])

    def eq_lines():
        out = []
        for e in equip:
            out.append(e + (f" ({r.pick(ENOTES)})" if r.u(100) < 40 else ""))
        return out

    if layout == 0:
        if start_name:
            head = f"{nf} - PROJECT BRIEF"
        else:
            head = f"PROJECT BRIEF\nProject: {nf}"
        meta = f"Architect: {firm} | Site: {addr} | Issued: {date} | Permit ref: {permit}"
        if r.bit():
            meta += f" | GFA {gfa} sq m"
        dl = [f"{design_lbl}: {design}", f"{struct_lbl}: {structure}", f"{color_lbl}: {color}"]
        order = r.sample(dl, 3)
        s_design = "DESIGN AND FINISHES\n" + "\n".join(order)
        v = r.u(3)
        lines = [r.pick(["MATERIALS SCHEDULE", "Materials schedule", "Material take-off"])]
        if v == 0:
            lines.append(f"Ref | Item | {qh} | Unit | Supplier")
            for k, m in enumerate(mats):
                lines.append(f"M-{k + 1:02d} | {m['item']} | {m['qs']} | {m['unit']} | {r.pick(SUPPLIERS)}")
        elif v == 1:
            lines.append(f"Item | Unit | {qh} | Status")
            for m in mats:
                lines.append(f"{m['item']} | {m['unit']} | {m['qs']} | {r.pick(STATUS)}")
        else:
            lines.append(f"Ref | Item | Unit | {qh} | Status")
            for k, m in enumerate(mats):
                lines.append(f"MT{k + 1} | {m['item']} | {m['unit']} | {m['qs']} | {r.pick(STATUS)}")
        s_mats = "\n".join(lines)
        el = eq_lines()
        ev = r.u(3)
        if ev == 0:
            s_eq = "EQUIPMENT\n" + "\n".join("- " + e for e in el)
        elif ev == 1:
            s_eq = "Equipment list\n" + "\n".join(f"{k + 1}. {e}" for k, e in enumerate(el))
        else:
            s_eq = "Equipment on site: " + "; ".join(el)
        s_com = "COST AND PROGRAMME\n" + com + "\nNotes: planning consent granted; glazing and fire strategy to be coordinated before tender."
        secs = r.sample([s_design, s_mats, s_eq, s_com], 4)
        text = head + "\n" + meta + "\n\n" + "\n\n".join(secs)
    elif layout == 1:
        if design[0].islower():
            dc = f"a {design}"
        else:
            dc = f'"{design}"'
        if start_name:
            p1 = f"{nf} is {dc}." if design[0].islower() else f"{nf} is described as {dc}."
        else:
            p1 = f"{firm} issued the brief for {nf}, which describes {dc}."
        if r.bit():
            p2 = f"The structural system is {q(structure)} and the colour scheme is {q(color)}."
        else:
            p2 = f"Structure: {q(structure)}. Finishes: {q(color)}."
        sty = r.u(3)
        parts = []
        for m in mats:
            it = q(m['item'])
            if sty == 0:
                parts.append(f"{it} at {m['qs']} {m['unit']}")
            elif sty == 1:
                parts.append(f"{it} (qty {m['qs']} {m['unit']})")
            else:
                parts.append(f"{m['qs']} {m['unit']} of {it}")
        p3 = "Take-off quantities: " + "; ".join(parts) + "."
        p4 = "Plant and equipment to be provided: " + join_and([q(e) for e in equip]) + "."
        p5 = com
        p6 = f"The site is at {addr}; permit ref {permit} was lodged on {date}."
        if r.bit():
            p6 += f" Gross floor area is about {gfa} sq m."
        rest = r.sample([p2, p3, p4, p5, p6], 5)
        text = p1 + " " + " ".join(rest)
    else:
        dc = f"a {design}" if design[0].islower() else f'"{design}"'
        d1 = (f"Email\nFrom: {contact}, {firm}\nSubject: {nf} - brief for pricing\n\n"
              f"Hi all,\nFor {name}, the design is {dc}. The structure will be {q(structure)}, "
              f"with {q(color)} as the colour scheme.\nRegards,\n{contact}")
        tl = ["Quantity take-off (extract)"]
        for k, m in enumerate(mats):
            tl.append(f"T{k + 1}  {m['item']}  {m['qs']} {m['unit']}  ({r.pick(STATUS)})")
        d2 = "\n".join(tl)
        d3 = "Plant list\n" + "\n".join("* " + e for e in eq_lines())
        d4 = "Cost plan note\n" + com
        d5 = f"Site memo\nSite at {addr}. Permit ref {permit}, drawings issued {date}. Neighbours notified by letter."
        docs = r.sample([d1, d2, d3, d4, d5], 5)
        text = "\n\n".join(f"[Document {k + 1} of {len(docs)}]\n{dd}" for k, dd in enumerate(docs))

    facts = {
        "project_name": name,
        "design_summary": design,
        "structure_spec": structure,
        "materials": [{"item": m["item"], "quantity": m["qty"]} for m in mats],
        "color_scheme": color,
        "equipment": equip,
        "base_cost_usd": base,
        "contingency_percent": cont,
        "construction_weeks": weeks,
    }
    return {"id": f"d-s{seed}-t379-{i:02d}", "sample_no": 379, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(make(a.seed, i)))


if __name__ == "__main__":
    main()
