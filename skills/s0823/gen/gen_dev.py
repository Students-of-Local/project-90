import argparse
import hashlib
import json

FIRST = ["Marisol", "Tobias", "Anneliese", "Dmitri", "Priya", "Lucan", "Odalys", "Henrik", "Thandiwe", "Corwin", "Yuki", "Benedikt", "Saoirse", "Ravi", "Imelda", "Casimir", "Noor", "Elias", "Fenella", "Joaquin", "Wanjiru", "Stellan", "Mireille", "Aurelio"]
LAST = ["Quenby", "Halvorsen", "Teixeira", "Okonkwo", "Brandvold", "Castellanos", "Varga", "Lindqvist", "Abernathy", "Nakagawa", "Delacroix", "Perumal", "Morrigan", "Szymanski", "Valdivia", "Ekstrom", "Rutherford", "Mbeki", "Calloway", "Ostrander", "Pellegrino", "Tamura", "Whitlock", "Zielinski"]
CLINICS = ["Eastgate Eye Clinic", "Lakeside Optical Center", "Northfield Vision Care", "Riverbend Ophthalmology"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MODELS = ["Alder 52", "Brisa 49", "Kestrel 54", "Modena 51", "Tarn 50", "Quill 53"]
FROMS = [10, 11, 12, 12.5, 13, 13.5, 14, 15, 16]
TOS = [10, 12, 13, 14, 15, 16, 17, 18]
AXES = [90, 180, 45, 135, 10, 170, 5, 175]


def hv(seed, i, tag):
    return int(hashlib.sha256(f"{seed}-{i}-{tag}".encode()).hexdigest(), 16)


def sg(x):
    return "0.00" if x == 0 else f"{x:+.2f}"


def fv(v, style):
    if v == int(v):
        return f"{int(v)}.0" if style else str(int(v))
    return f"{v:g}"


def build(seed, i):
    def h(tag):
        return hv(seed, i, tag)

    def pick(lst, tag):
        return lst[h(tag) % len(lst)]

    k = i + 10 * seed
    lay = k % 3
    eye = "OD" if k % 2 == 0 else "OS"
    name_first = (k // 2) % 2 == 0
    case = k % 10

    first = pick(FIRST, "fn")
    last = pick(LAST, "ln")
    if h("mi") % 4 == 0:
        patient = f"{first} {'ABCDEFGHJKLMNPRSTW'[h('mi2') % 18]} {last}"
    else:
        patient = f"{first} {last}"

    # sphere / cylinder
    sq = (h("s") % 49) - 24
    if case == 4:
        sq = -(32 + h("s") % 17)
    elif case == 5:
        sq = 20 + h("s") % 13
    if sq == 0:
        sq = -5
    cq = -(1 + h("c") % 14)
    if case == 0:
        cq = 0
    elif case == 2:
        cq = 2 + h("c") % 9
    sphere = round(sq / 4, 2)
    cyl = round(cq / 4, 2)
    if h("a") % 10 < 3:
        axis = pick(AXES, "a1")
    else:
        axis = 1 + h("a2") % 180

    # vertex
    f_mm = pick(FROMS, "vf")
    t_mm = pick(TOS, "vt")
    if case == 1:
        t_mm = f_mm
    elif case == 3:
        f_mm = pick([14, 15, 16], "vf3")
        t_mm = pick([10, 11, 12], "vt3")
    elif case == 6:
        t_mm = 0
    elif t_mm == f_mm:
        t_mm = f_mm + 2
    vs = h("vs") % 2
    f_s = fv(f_mm, vs)
    t_s = fv(t_mm, vs)
    contact = case == 6

    s, c, a = sg(sphere), sg(cyl), str(axis)
    cs = h("cue") % 2
    eyeP = eye if cs == 0 else ("right eye" if eye == "OD" else "left eye")
    eyeThe = eye if cs == 0 else "the " + eyeP
    eyeBare = eye if cs == 0 else eyeP.capitalize()

    date = f"{1 + h('d') % 28} {pick(MONTHS, 'm')} 2025"
    chart = 100000 + h("ch") % 900000
    clinic = pick(CLINICS, "cl")
    va = pick(["20/20", "20/25", "20/30", "20/40"], "va")
    init = "".join(pick("ABCDEFGHJKLMNPRSTW", "i" + str(j)) for j in range(2))
    model = pick(MODELS, "mod")

    ex_opts = [
        "",
        f"Pupillary distance {55 + h('pd') % 14} mm.",
        "Near add +2.00 is noted for reading glasses and is not part of this correction.",
        "Lens index 1.67 high-index plastic requested.",
        f"Frame eye size {48 + h('fe') % 8} mm.",
        "The fellow eye is handled on a separate ticket.",
    ]
    extra = ex_opts[h("ex") % len(ex_opts)]

    if contact:
        tosents = [f"Convert to a contact lens power at the corneal plane (target vertex distance {t_s} mm)."]
    else:
        tosents = [
            f"The new frame will sit at {t_s} mm; calculate the lens power at that vertex distance.",
            f"Target vertex distance is {t_s} mm. Please compute the corrected sphere, cylinder and axis.",
            f"Remake request: new frames with a vertex of {t_s} mm, so the power must be adjusted.",
            f"Convert to a vertex distance of {t_s} mm.",
        ]
    tosent = tosents[h("ts") % len(tosents)]

    if lay == 0:
        text = table_layout(h, patient, eye, eyeP, eyeThe, s, c, a, f_s, t_s, date, chart, clinic, va, extra, name_first, contact)
    elif lay == 1:
        text = prose_layout(h, patient, eyeThe, eyeBare, s, c, a, f_s, date, chart, extra, tosent, name_first)
    else:
        text = packet_layout(h, patient, eyeP, s, c, a, f_s, t_s, date, chart, va, init, model, extra, name_first, contact)

    facts = {
        "patient": patient,
        "eye": eye,
        "refraction": {"sphere": float(sphere), "cylinder": float(cyl), "axis": axis},
        "vertex": {"from_mm": float(f_mm), "to_mm": float(t_mm)},
    }
    return text, facts


def table_layout(h, patient, eye, eyeP, eyeThe, s, c, a, f_s, t_s, date, chart, clinic, va, extra, name_first, contact):
    heads = {
        "patient": ["Patient", "Pt name", "Name"],
        "eye": ["Eye", "Side"],
        "sph": ["SPH", "Sphere", "Sph (D)"],
        "cyl": ["CYL", "Cylinder", "Cyl (D)"],
        "ax": ["AX", "Axis"],
        "vd": ["VD mm", "Vertex distance (mm)", "Vertex dist mm"],
        "chart": ["MRN", "Chart #"],
        "date": ["Date", "Seen"],
        "va": ["VA", "Acuity"],
    }
    vals = {"patient": patient, "eye": eyeP, "sph": s, "cyl": c, "ax": a, "vd": f_s,
            "chart": str(chart), "date": date, "va": va}
    keys = ["patient", "eye", "sph", "cyl", "ax", "vd"]
    if h("x1") % 3 != 0:
        keys.append("chart")
    if h("x2") % 2 == 0:
        keys.append("date")
    if h("x3") % 2 == 0:
        keys.append("va")
    keys.sort(key=lambda x: h("ord" + x))
    header = " | ".join(heads[x][h("hd" + x) % len(heads[x])] for x in keys)
    row = " | ".join(vals[x] for x in keys)
    if name_first:
        top = f"{patient} - refraction register extract, {clinic}"
    else:
        top = f"Refraction register extract, {clinic}, printed {date}"
    if contact:
        foot = f"Order note: contact lens fitting for {eyeThe}, target vertex distance {t_s} mm (corneal plane); the VD column above is where the refraction was done."
    else:
        foots = [
            f"Lab request: remake the lenses for {eyeThe} to sit at a vertex distance of {t_s} mm and recalculate the power.",
            f"Target VD {t_s} mm (new frame). Compute corrected sphere, cylinder and axis.",
            f"Order note: new frame vertex {t_s} mm; the VD column above is where the refraction was done.",
        ]
        foot = foots[h("ft") % 3]
    parts = [top, header, row, foot]
    if extra:
        parts.append(extra)
    return "\n".join(parts)


def prose_layout(h, patient, eyeThe, eyeBare, s, c, a, f_s, date, chart, extra, tosent, name_first):
    rxs = [
        f"sphere {s} D, cylinder {c} D, axis {a}",
        f"SPH {s} CYL {c} AX {a}",
        f"{s} / {c} x {a} (sphere / cylinder x axis)",
        f"power {s} with {c} cylinder at axis {a}",
    ]
    rx = rxs[h("rx") % 4]
    vds = [
        f"measured at a vertex distance of {f_s} mm",
        f"refracted with the phoropter at VD {f_s} mm",
        f"BVD {f_s} mm at the time of refraction",
        f"vertex distance {f_s} mm",
    ]
    vd = vds[h("vd") % 4]
    if name_first:
        ts = [
            f"{patient} was refracted on {date} on {eyeThe}: {rx}, {vd}. {tosent}",
            f"{patient} came in for a glasses update. Refraction for {eyeThe}: {rx} ({vd}). {tosent}",
            f"{patient}, chart {chart}: {eyeBare} - {rx}; {vd}. {tosent}",
        ]
    else:
        ts = [
            f"Optical lab ticket {date}. The refraction on file for {patient} ({eyeThe}) reads {rx}, {vd}. {tosent}",
            f"Please review the record for {patient}: {eyeBare} {rx}; {vd}. {tosent}",
            f"Per the exam on {date}, patient {patient} has {rx} on {eyeThe}, {vd}. {tosent}",
        ]
    text = ts[h("pt") % 3]
    if extra:
        text += " " + extra
    return text


def packet_layout(h, patient, eyeP, s, c, a, f_s, t_s, date, chart, va, init, model, extra, name_first, contact):
    if name_first:
        intake = f"{patient} - intake note ({date}). Chart {chart}. Complaint: blurred distance vision with current glasses."
    else:
        intake = f"INTAKE NOTE ({date}). Patient: {patient}, chart {chart}. Complaint: blurred distance vision with current glasses."
    if extra:
        intake += " " + extra
    slips = [
        f"Refraction slip ({date}). Eye: {eyeP}. Subjective: sphere {s}, cylinder {c}, axis {a}. Phoropter vertex distance {f_s} mm. Examiner {init}.",
        f"REFRACTION SLIP | {eyeP} | Rx (sph / cyl x axis) {s} / {c} x {a} | VD {f_s} mm | exam by {init}, {date}",
        f"Slip {chart}: {eyeP} refracted to SPH {s} CYL {c} AX {a} with BVD {f_s} mm; VA {va} corrected.",
    ]
    slip = slips[h("sl") % 3]
    if contact:
        order = f"CONTACT LENS ORDER: {model} trial set, target vertex distance {t_s} mm (corneal plane). Please recompute the lens power for that vertex distance."
    else:
        orders = [
            f"Frame order: {model} frame, target vertex distance {t_s} mm. Please recompute the lens power for the new vertex distance.",
            f"FRAME ORDER | {model} | new VD {t_s} mm | lab to give corrected sphere, cylinder and axis.",
            f"Optical lab memo: frame {model} will be fitted at a vertex of {t_s} mm; adjust the lens power accordingly.",
        ]
        order = orders[h("or") % 3]
    if name_first:
        seqs = [[intake, slip, order], [intake, order, slip]]
    else:
        seqs = [[slip, intake, order], [order, slip, intake], [slip, order, intake]]
    seq = seqs[h("sq") % len(seqs)]
    return "\n---\n".join(seq)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for i in range(args.per_task):
        text, facts = build(args.seed, i)
        norm = " ".join(text.lower().split())
        n = 0
        while norm in seen:
            n += 1
            text = text + f" Ref {args.seed}{i}{n}."
            norm = " ".join(text.lower().split())
        seen.add(norm)
        row = {"id": f"d-s{args.seed}-t823-{i:02d}", "sample_no": 823, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
