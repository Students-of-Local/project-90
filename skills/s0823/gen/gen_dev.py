import argparse
import hashlib
import json

CLINICS = ["Larkfield Eye Clinic", "Brookhaven Vision Center", "Northgate Ophthalmology", "Cedar Row Eye Associates", "Marlow Street Eye Care", "Tidewater Optical Clinic", "Ashby Park Eye Institute"]
FIRST = ["Mara", "Tobias", "Lenka", "Oren", "Priya", "Dale", "Imogen", "Felix", "Noor", "Ruben", "Wen", "Sasha"]
LAST = ["Voss", "Aldridge", "Kowal", "Brandt", "Okafor", "Lindqvist", "Pemberton", "Sato", "Moreau", "Hale", "Dunmore", "Quast"]
TECHS = ["R. Ames", "T. Bello", "K. Ostrow", "J. Fenn", "M. Idris", "L. Parr"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
VERTS = ["10", "11", "12", "12", "13", "13.5", "14", "15", "12.5", "9", "16", "14"]
VAS = ["20/20", "20/25", "20/30", "20/40", "20/20-", "20/15", "20/50"]
REASONS = ["contact lens evaluation", "blurred distance vision", "annual exam, wants to try contacts", "headaches with near work"]
BRANDS = ["Aqualite", "Clearview", "Optima", "Softsight"]
EDGES = [(-4.0, 1.0), (-3.0, -1.0), (-3.75, -0.25), (-3.5, -0.25), (4.0, -0.5), (3.25, 0.75),
         (3.25, 0.5), (-5.5, 2.0), (-2.0, -2.0), (5.0, -3.0), (1.0, -0.75), (0.5, -1.25),
         (-0.75, -0.5), (6.5, 1.0), (-4.25, 0.25), (-1.5, -2.5), (2.75, 1.25), (-7.0, 1.5)]


def H(seed, n, tag, mod):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16) % mod


def fs(x, plus=True):
    if x > 0 and not plus:
        return f"{x:.2f}"
    return f"{x:+.2f}"


def rxs(rx, style, plus=True):
    s, c, a = rx
    if c is None:
        return f"sph {fs(s, plus)}" if style == 2 else f"{fs(s, plus)} DS"
    S = fs(s, plus)
    C = fs(c, True)
    if style == 0:
        return f"{S} {C} x {a}"
    if style == 1:
        return f"{S} / {C} x {a}"
    if style == 2:
        return f"sph {S} cyl {C} axis {a}"
    return f"{S} DS / {C} DC x {a}"


def eyew(e, style):
    if style == 0:
        return e
    return "right eye" if e == "OD" else "left eye"


def eyephr(e, style):
    return e if style == 0 else "the " + eyew(e, 1)


def make_rx(seed, n, tag, edge_ok):
    kind = H(seed, n, tag + "k", 3)
    if edge_ok and kind == 0:
        s, c = EDGES[H(seed, n, tag + "e", len(EDGES))]
        if H(seed, n, tag + "f", 2) == 1:
            s, c = -s, -c
    else:
        s = (H(seed, n, tag + "s", 69) - 40) * 0.25
        if s == 0:
            s = 0.25
        c = (H(seed, n, tag + "c", 16) + 1) * 0.25
        if H(seed, n, tag + "g", 2) == 1:
            c = -c
    ak = H(seed, n, tag + "ak", 10)
    if ak == 0:
        a = 180
    elif ak == 1:
        a = 90
    elif ak == 2:
        a = 1
    elif ak == 3:
        a = 5
    else:
        a = 1 + H(seed, n, tag + "a", 180)
    return (float(s), float(c), int(a))


def near(F, seed, n, tag):
    s, c, a = F
    s2 = s + (H(seed, n, tag + "s", 9) - 4) * 0.25
    if s2 == 0:
        s2 = 0.25
    c2 = c + (H(seed, n, tag + "c", 5) - 2) * 0.25
    if c2 == 0:
        c2 = -0.25
    a2 = min(180, max(1, a + (H(seed, n, tag + "a", 31) - 15) * 3))
    if (s2, c2, a2) == (s, c, a):
        s2 = s + 0.25 if s != -0.25 else s - 0.25
    return (s2, c2, a2)


def lay_a(seed, n, d):
    v = d["vs"]
    st = d["style"]
    eyes = d["eyes"]
    var = H(seed, n, "va", 3)
    sph_h = ["Sph", "Sphere"][H(seed, n, "h1", 2)]
    cyl_h = ["Cyl", "Cylinder"][H(seed, n, "h2", 2)]
    ax_h = ["Axis", "Ax"][H(seed, n, "h3", 2)]
    stages = [("Lensometer (own specs)", "old"), ("Autorefractor", "auto")]
    if d["useinit"]:
        stages.append(("Subjective - initial", "init"))
    stages.append(("FINAL subjective", "final"))
    lines = [f"{d['clinic']}  Refraction worksheet  {d['date']}  MRN {d['mrn']}  Tech {d['tech']}"]
    vl = [f"Back vertex distance (BVD) for refraction: {v} mm",
          f"Phoropter vertex {v} mm   PD {d['pd']} mm",
          f"Refraction done at {v} mm vertex distance; room 2, chart ETDRS 4 m"][var]
    top = H(seed, n, "vtop", 2) == 0
    if top:
        lines.append(vl)
    lines.append(f"{'Step':<26}{'Eye':<11}{sph_h:>7}{cyl_h:>8}{ax_h:>6}   VA")
    for name, key in stages:
        for e in eyes:
            s, c, a = d[key][e]
            C = fs(c) if c is not None else "n/a"
            A = str(a) if c is not None else "n/a"
            va = VAS[H(seed, n, "va" + key + e, len(VAS))]
            lines.append(f"{name:<26}{eyew(e, st):<11}{fs(s):>7}{C:>8}{A:>6}   {va}")
    if not top:
        lines.append(vl)
    lines.append([f"Contact lens fit requested for: {eyew(d['eye'], st)}",
                  f"CL fit - eye: {eyew(d['eye'], st)}; calculate lens power",
                  f"Please calculate the contact lens for {eyew(d['eye'], st)}"][H(seed, n, "foot", 3)])
    return "\n".join(lines)


def lay_b(seed, n, d):
    st = d["style"]
    rs = d["rs"]
    plus = d["plus"]
    v = d["vs"]
    e = d["eye"]
    o = d["other"]
    X = eyephr(e, st)
    Y = eyephr(o, st) if o in d["eyes"] else None
    p = d["pat"]

    def R(key, ee):
        return rxs(d[key][ee], rs, plus)
    op = H(seed, n, "op", 3)
    if op == 2 and st == 0:
        s0 = f"{e} refraction summary for {p}, seen {d['date']} at {d['clinic']}."
    elif op == 1:
        s0 = f"At {d['clinic']} on {d['date']}, {p} (MRN {d['mrn']}) had a refraction as part of a contact lens work-up."
    else:
        s0 = f"{p} was seen on {d['date']} for a contact lens work-up at {d['clinic']}; PD measured {d['pd']} mm."
    sold = f"The habitual glasses for {X} read {R('old', e)}."
    if Y:
        sold += f" For {Y} they read {R('old', o)}."
    sauto = f"Autorefraction gave {R('auto', e)} for {X}."
    if Y:
        sauto += f" The autorefractor result for {Y} was {R('auto', o)}."
    fv = H(seed, n, "fv", 3)
    if fv == 0:
        sf = f"After refinement the final subjective refraction for {X} was {R('final', e)}, measured with the phoropter at a back vertex distance of {v} mm."
    elif fv == 1:
        sf = f"Final subjective Rx, {X}: {R('final', e)} (refracted at a vertex distance of {v} mm)."
    else:
        sf = f"The endpoint of the subjective refraction for {X} was {R('final', e)}; the phoropter vertex was set to {v} mm."
    parts = [s0]
    if H(seed, n, "swap", 2) == 0:
        parts += [sold, sauto]
    else:
        parts += [sauto, sold]
    if d["useinit"]:
        parts.append(f"An early subjective pass for {X} had given {R('init', e)} before the cylinder was refined.")
    parts.append(sf)
    if Y:
        parts.append(f"The final subjective for {Y} was {R('final', o)}.")
    parts.append([f"Please work out the contact lens for {X}.",
                  f"Calculate the corrections for {X} so the lens can be ordered.",
                  f"The fitter needs the contact lens power for {X}."][H(seed, n, "req", 3)])
    return " ".join(parts)


def lay_c(seed, n, d):
    st = d["style"]
    rs = d["rs"]
    eyes = d["eyes"]
    v = d["vs"]

    def ew(x):
        return eyew(x, st)

    def R(key, ee):
        return rxs(d[key][ee], rs, True)
    reason = REASONS[H(seed, n, "rea", len(REASONS))]
    intake = ["--- Front desk note ---", f"Patient: {d['pat']}  MRN {d['mrn']}  Seen {d['date']}",
              f"Reason: {reason}", f"Clinic: {d['clinic']}, tech {d['tech']}, PD {d['pd']} mm"]
    lens = ["--- Lensometer slip ---"]
    for e in eyes:
        lens.append(f"{ew(e)}: {R('old', e)}  (VA {VAS[H(seed, n, 'lv' + e, len(VAS))]})")
    auto = ["--- Autorefractor printout ---"]
    for e in eyes:
        auto.append(f"{ew(e)}  {R('auto', e)}  confidence {5 + H(seed, n, 'cf' + e, 5)}")
    rec = ["--- Refraction record ---"]
    for e in eyes:
        rec.append(f"{ew(e)} final subjective: {R('final', e)}  VA {VAS[H(seed, n, 'fv' + e, len(VAS))]}")
    if d["useinit"]:
        rec.append(f"{ew(d['eye'])} first subjective pass: {R('init', d['eye'])} (superseded)")
    rec.append(f"Phoropter 2, ETDRS chart at 4 m, back vertex distance {v} mm, no cycloplegia.")
    order = ["--- Contact lens order ---", f"Calculate contact lens parameters for {ew(d['eye'])}.",
             f"Trial brand: {BRANDS[H(seed, n, 'br', 4)]}"]
    pre = [(H(seed, n, "o1", 100), intake), (H(seed, n, "o2", 100), lens), (H(seed, n, "o3", 100), auto)]
    pre.sort(key=lambda t: t[0])
    blocks = [b for _, b in pre] + [rec, order]
    return "\n\n".join("\n".join(b) for b in blocks)


def build(seed, n):
    eye = "OD" if H(seed, n, "eye", 2) == 0 else "OS"
    other = "OS" if eye == "OD" else "OD"
    both = H(seed, n, "both", 3) != 0
    eyes = ["OD", "OS"] if both else [eye]
    final = {eye: make_rx(seed, n, "f", True)}
    if both:
        final[other] = make_rx(seed, n, "o", False)
    d = {"eye": eye, "other": other, "eyes": eyes, "final": final}
    d["old"], d["auto"], d["init"] = {}, {}, {}
    for e in eyes:
        base = final[e]
        old = near(base, seed, n, "old" + e)
        if H(seed, n, "oc" + e, 5) == 0:
            old = (old[0], None, None)
        d["old"][e] = old
        d["auto"][e] = near(base, seed, n, "au" + e)
        d["init"][e] = near(base, seed, n, "in" + e)
    d["useinit"] = H(seed, n, "ui", 2) == 0
    d["style"] = H(seed, n, "est", 2)
    d["rs"] = H(seed, n, "rs", 4)
    d["plus"] = H(seed, n, "plus", 3) != 0
    vs = VERTS[H(seed, n, "vert", len(VERTS))]
    d["vs"] = vs
    d["pat"] = FIRST[H(seed, n, "fn", len(FIRST))] + " " + LAST[H(seed, n, "ln", len(LAST))]
    d["clinic"] = CLINICS[H(seed, n, "cl", len(CLINICS))]
    d["tech"] = TECHS[H(seed, n, "te", len(TECHS))]
    d["mrn"] = str(10000 + H(seed, n, "mrn", 89999))
    d["pd"] = str(56 + H(seed, n, "pd", 15))
    mm = H(seed, n, "mo", 12)
    dd = 1 + H(seed, n, "dy", 28)
    d["date"] = [f"{dd} {MONTHS[mm]} 2025", f"2025-{mm + 1:02d}-{dd:02d}", f"{MONTHS[mm]} {dd}, 2025"][H(seed, n, "df", 3)]
    lay = (n + seed) % 3
    if lay == 0:
        text = lay_a(seed, n, d)
    elif lay == 1:
        text = lay_b(seed, n, d)
    else:
        text = lay_c(seed, n, d)
    s, c, a = final[eye]
    vf = float(vs)
    if vf == int(vf):
        vf = int(vf)
    facts = {"eye": eye, "sphere": s, "cylinder": c, "axis": a, "vertex_mm": vf}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text = text + f"\nRef {args.seed}-{n}"
        seen.add(key)
        row = {"id": f"d-s{args.seed}-t823-{n:02d}", "sample_no": 823, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
