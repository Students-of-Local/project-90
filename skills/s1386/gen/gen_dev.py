import argparse
import hashlib
import json

FEATS = [
    ("Bore A", "X", 12, 60), ("Bore B", "X", 8, 40), ("Slot width", "Y", 4, 20),
    ("Chamfer", "Z", 0.5, 2.5), ("Overall length", "X", 80, 240), ("Overall width", "Y", 40, 120),
    ("Flange thickness", "Z", 5, 18), ("Pocket depth", "Z", 3, 25), ("Hole pitch", "X", 20, 90),
    ("Counterbore dia", "X", 10, 30), ("Thread minor dia", "X", 5, 24), ("Boss height", "Z", 4, 15),
    ("Step height", "Z", 2, 12), ("Keyway width", "Y", 3, 12), ("Fillet radius", "R", 1, 8),
    ("Web thickness", "Z", 2, 9), ("Dowel hole", "X", 4, 12), ("Edge distance", "Y", 6, 30),
    ("Groove depth", "Z", 1, 6), ("Spigot dia", "X", 20, 80), ("Corner radius", "R", 2, 10),
    ("Rib height", "Z", 5, 28), ("Shoulder length", "X", 15, 70), ("Face offset", "Z", 0.5, 5),
    ("Pilot hole", "X", 3, 14), ("Plate length", "X", 950, 1800),
]
PREFIX = ["BRK", "HSG", "FLG", "MNT", "CLP", "PLT", "SHF", "GBX", "ADP", "COV"]
MATS = ["6061-T6 aluminium", "1018 steel", "304 stainless", "Ti-6Al-4V", "4140 pre-hard", "brass C360"]
PLABEL = ["Part no.", "P/N", "Part number", "Drawing no."]
H_NAME = ["Feature", "Characteristic", "Item", "Feat."]
H_NOM = ["Nominal", "Nom. (mm)", "Target mm", "Nominal mm"]
H_TOL = ["Tol \u00b1", "Tolerance \u00b1mm", "Max dev \u00b1", "Limit \u00b1"]
LEGENDS = [
    "Report each feature as one of: within (in tolerance), out (exceeds the limit), or absent (not programmed).",
    "Disposition key - within: commanded value is in tolerance; out: it exceeds the \u00b1 band; absent: feature not programmed. A value exactly at the \u00b1 limit counts as within.",
    "Mark every feature as in tolerance (within), exceeds (out) or not programmed (absent) against the maximum deviation shown.",
    "Verify the printout and sort the features into: within = in tolerance of the cap, out = value exceeds the cap, absent = not programmed. Exactly at the cap is still within.",
]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def i(self, m):
        self.k += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def pick(self, l):
        return l[self.i(len(l))]

    def shuffle(self, l):
        l = list(l)
        for j in range(len(l) - 1, 0, -1):
            t = self.i(j + 1)
            l[j], l[t] = l[t], l[j]
        return l


def fmt(u, strip, comma):
    whole, d = divmod(u, 100)
    s = f"{whole:,}" if comma else str(whole)
    frac = f"{d:02d}"
    if strip:
        frac = frac.rstrip("0") or "0"
    return s + "." + frac


def listing(r, part, prog, progfeats, upper, strip, comma):
    L = []
    st = {"ln": 10}

    def add(t):
        L.append(f"N{st['ln']} {t}")
        st["ln"] += 10

    L.append(f"O{prog} ({part})")
    add("G21 G90 G54")
    add("(WORK ZERO 0 0 0 AT DATUM A)")
    add("T01 M06 (FACE MILL 50)")
    add(f"S{1200 + 100 * r.i(20)} M03")
    info = []
    for f in progfeats:
        if r.i(2):
            c = r.i(4)
            if c == 0:
                add("G00 Z 5.0 (RAPID CLEAR)")
            elif c == 1:
                add(f"T{2 + r.i(8):02d} M06 (END MILL {4 + r.i(12)})")
            elif c == 2:
                add("M08 (COOLANT ON)")
            else:
                add("G00 X 150.0 Y 90.0 (PARK)")
        val = fmt(f["p"], strip, comma)
        label = f["name"].upper() if upper else f["name"]
        code = "G02" if f["ax"] == "R" else "G01"
        info.append((f, st["ln"], val))
        add(f"{code} {f['ax']} {val} F{60 + 10 * r.i(20)} ({label})")
    add("G00 Z 100.0 (RETRACT)")
    add("M30")
    return L, info


def make(seed, n):
    r = R(seed, n)
    lay = (n + seed) % 3
    pf = (n % 2 == 0)
    part = r.pick(PREFIX) + "-" + str(1000 + r.i(9000))
    rev = "ABCDEF"[r.i(6)]
    k = 3 + r.i(5)
    idx = r.shuffle(range(len(FEATS)))[:k]
    cyc = ["within", "missing", "out", "boundary", "justout"]
    rot = (n + seed) % 5
    kinds = [cyc[(rot + j) % 5] for j in range(min(k, 5))]
    while len(kinds) < k:
        kinds.append(r.pick(["within", "within", "boundary", "out", "justout", "missing"]))
    if all(x == "missing" for x in kinds):
        kinds[0] = "within"
    strip = r.i(2)
    comma = r.i(2)
    upper = r.i(2)
    feats = []
    for j, fi in enumerate(idx):
        name, ax, lo, hi = FEATS[fi]
        lo_u = int(round(lo * 100))
        span = int(round((hi - lo) * 100)) // 5
        nu = lo_u + 5 * r.i(span + 1)
        tu = r.pick([1, 2, 3, 5, 8, 10, 15, 20, 25])
        sign = 1 if r.i(2) else -1
        kd = kinds[j]
        if kd == "within":
            dv = r.i(2 * tu + 1) - tu
        elif kd == "boundary":
            dv = sign * tu
        elif kd == "justout":
            dv = sign * (tu + 1)
        elif kd == "out":
            dv = sign * (tu + 1 + r.i(max(3, 2 * tu)))
        else:
            dv = 0
        p = nu + dv
        if p <= 0:
            p = nu - dv
            dv = -dv
        if kd == "missing":
            status = "missing"
            p = None
        else:
            status = "within" if abs(dv) <= tu else "out"
        feats.append({"name": name, "ax": ax, "nu": nu, "tu": tu, "p": p, "status": status})

    prog = 1000 + r.i(9000)
    mat = r.pick(MATS)
    plabel = r.pick(PLABEL)
    legend = r.pick(LEGENDS)
    progfeats = r.shuffle([f for f in feats if f["p"] is not None])
    L, info = listing(r, part, prog, progfeats, upper, strip, comma)
    nom = lambda f: fmt(f["nu"], strip, comma)
    tol = lambda f: fmt(f["tu"], strip, 0)

    if lay == 0:
        out = []
        if pf:
            out.append(f"{part} Rev {rev} - FIRST ARTICLE CHECK SHEET")
        else:
            out.append(f"FIRST ARTICLE CHECK SHEET / {plabel} {part} Rev {rev}")
        out.append(f"Material: {mat}   General tol: ISO 2768-m   Sheet 1 of 2")
        out.append("SPEC (mm)")
        cols = r.shuffle(["name", "nom", "tol"])
        hmap = {"name": r.pick(H_NAME), "nom": r.pick(H_NOM), "tol": r.pick(H_TOL)}
        extra = r.i(2)
        head = [hmap[c] for c in cols]
        head = (["Bal."] + head) if extra == 0 else (head + ["Zone"])
        out.append(" | ".join(head))
        for j, f in enumerate(feats):
            vals = {"name": f["name"], "nom": nom(f), "tol": tol(f)}
            row = [vals[c] for c in cols]
            if extra == 0:
                row = [str(j + 1)] + row
            else:
                row = row + ["ABCD"[r.i(4)] + str(1 + r.i(6))]
            out.append(" | ".join(row))
        out.append("")
        out.append("PROGRAM PRINTOUT")
        out += L
        out.append("")
        out.append("QA note: " + legend)
        text = "\n".join(out)
    elif lay == 1:
        if pf:
            s = f"{part} Rev {rev} is queued for first article and I need the program checked against the print. "
        else:
            s = r.pick(["Hi, here is the first-article package for ", "Need a second pair of eyes on ",
                        "Programmer handed me the printout for "]) + f"{part} Rev {rev} ({mat}). "
        sp = []
        for f in feats:
            t = r.i(3)
            if t == 0:
                sp.append(f"{f['name']} is dimensioned at {nom(f)} mm with a tolerance of \u00b1 {tol(f)} mm")
            elif t == 1:
                sp.append(f"{f['name']} nominal {nom(f)} mm, allowed deviation \u00b1 {tol(f)} mm")
            else:
                sp.append(f"the {f['name']} callout reads {nom(f)} mm plus or minus {tol(f)} mm")
        s += "The blueprint calls out: " + "; ".join(sp) + ". "
        pg = []
        for f, ln, val in info:
            t = r.i(3)
            if t == 0:
                pg.append(f"block N{ln} takes {f['name']} to {val} mm")
            elif t == 1:
                pg.append(f"{f['name']} is commanded at {val} mm on N{ln}")
            else:
                pg.append(f"N{ln} cuts {f['name']} at {val} mm")
        s += f"On the printout (program O{prog}, work zero 0, 0, 0 on datum A): " + "; ".join(pg) + ". "
        s += "The remaining blocks are tool changes, rapids and a Z 100.0 retract. "
        s += legend
        text = s
    else:
        v = r.i(4)
        sl = []
        for f in feats:
            if v == 0:
                sl.append(f"{f['name']}: {nom(f)} \u00b1 {tol(f)}")
            elif v == 1:
                sl.append(f"{f['name']} - nominal {nom(f)}, tol \u00b1{tol(f)}")
            elif v == 2:
                sl.append(f"{f['name']}  {nom(f)} mm  (\u00b1{tol(f)} mm)")
            else:
                sl.append(f"{f['name']} = {nom(f)} \u00b1 {tol(f)}")
        d1 = ["=== DOC 1 of 3: SPEC SHEET ===", f"{plabel} {part} Rev {rev}   Material {mat}   Sheet 1/2",
              "Feature list (mm):"] + sl
        d2 = ["=== DOC 2 of 3: CNC PROGRAM PRINTOUT ==="] + L
        d3 = ["=== DOC 3 of 3: QA REQUEST ===", "Please verify the printout against the spec sheet. " + legend]
        docs = [d1, d2, d3] if r.i(2) else [d3, d1, d2]
        out = []
        if pf:
            out.append(f"{part} Rev {rev} - inspection packet")
        for d in docs:
            out += d
            out.append("")
        text = "\n".join(out).strip()

    facts = {
        "part_no": part,
        "features": [
            {
                "name": f["name"],
                "nominal": round(f["nu"] / 100, 2),
                "tol": round(f["tu"] / 100, 2),
                "programmed": 0 if f["p"] is None else round(f["p"] / 100, 2),
                "status": f["status"],
            }
            for f in feats
        ],
    }
    return {"id": f"d-s{seed}-t1386-{n:02d}", "sample_no": 1386, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(make(a.seed, n), ensure_ascii=False))


main()
