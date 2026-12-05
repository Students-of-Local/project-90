import argparse
import hashlib
import json
import sys


def H(seed, i, tag):
    return int(hashlib.sha256(f"{seed}-{i}-{tag}".encode()).hexdigest()[:12], 16)


# (name, low in hundredths of mm, high in hundredths of mm)
POOL = [
    ("Bore A diameter", 800, 3200),
    ("Slot width", 400, 2000),
    ("Hole pitch circle diameter", 3000, 12000),
    ("Flange thickness", 500, 2500),
    ("Pocket depth", 300, 3000),
    ("Chamfer length", 100, 300),
    ("Thread major diameter", 600, 2400),
    ("Boss height", 400, 2000),
    ("Keyway width", 300, 1600),
    ("Counterbore depth", 300, 1500),
    ("Overall length", 90000, 240000),
    ("Fillet radius", 300, 800),
]

CUES = {
    "match": ["matches", "agrees", "conforms"],
    "mismatch": ["does not match", "differs", "out of tolerance"],
    "missing": ["not programmed", "absent", "no command"],
}

MACHINES = ["VMC-3", "HMC-1", "Lathe L4", "Mill 7", "Mill M2"]
PREFIXES = ["PN", "DWG", "HX", "BRK", "SHF"]
DELTAS_MM = [0.05, 0.1, 0.2, 0.5, 1.0]
TOL_MM = ["0.05", "0.1", "0.02", "0.25"]
TOL_IN = ["0.002", "0.005", "0.001", "0.010"]


def norm(x):
    x = round(x, 3)
    if x == int(x):
        return int(x)
    return x


def fmt(v, commas):
    if commas and abs(v) >= 1000:
        return f"{v:,}"
    return str(v)


def build(seed, i):
    unit = "in" if H(seed, i, "u") % 3 == 0 else "mm"
    commas = H(seed, i, "c") % 2 == 0
    start_pn = H(seed, i, "s") % 2 == 0
    num = 1000 + (seed * 100 + i) * 7 + H(seed, i, "pn") % 7
    suf = "-B" if H(seed, i, "suf") % 3 == 0 else ""
    pn = f"{PREFIXES[H(seed, i, 'pre') % len(PREFIXES)]}-{num}{suf}"
    k = 2 + H(seed, i, "k") % 5
    order = sorted(range(len(POOL)), key=lambda j: H(seed, i, "p" + POOL[j][0]))
    chosen = order[:k]
    ol = [j for j, p in enumerate(POOL) if p[0] == "Overall length"][0]
    if i % 3 == 0 and ol not in chosen:
        chosen[-1] = ol
    feats = []
    base_status = ["match", "mismatch", "missing"][(i + seed) % 3]
    for n, j in enumerate(chosen):
        name, lo, hi = POOL[j]
        kk = lo + H(seed, i, "v" + name) % (hi - lo)
        kk = kk - kk % 5
        if kk < lo:
            kk = lo
        mm = kk / 100.0
        if n == 0:
            status = base_status
        else:
            r = H(seed, i, "st" + name) % 10
            status = "match" if r < 5 else ("mismatch" if r < 8 else "missing")
        if unit == "in":
            spec = norm(mm / 25.4)
        else:
            spec = norm(mm)
        if status == "match":
            prog = spec
        elif status == "missing":
            prog = 0
        else:
            d = DELTAS_MM[H(seed, i, "d" + name) % len(DELTAS_MM)]
            sign = -1 if (mm > 3 and H(seed, i, "sg" + name) % 2 == 0) else 1
            if unit == "in":
                du = round(d / 25.4, 3)
            else:
                du = d
            prog = norm(spec + sign * du)
            if prog == spec:
                prog = norm(spec + du)
        tol = (TOL_IN if unit == "in" else TOL_MM)[H(seed, i, "t" + name) % 4]
        feats.append({"name": name, "spec": spec, "prog": prog, "status": status,
                      "cue": CUES[status][H(seed, i, "q" + name) % 3], "tol": tol})
    return {"pn": pn, "unit": unit, "commas": commas, "start_pn": start_pn, "feats": feats}


def layout_table(seed, i, c):
    pn, unit, cm = c["pn"], c["unit"], c["commas"]
    machine = MACHINES[H(seed, i, "m") % len(MACHINES)]
    job = f"JO-{4000 + H(seed, i, 'job') % 5000}"
    pno = f"O{1000 + H(seed, i, 'pno') % 9000}"
    if c["start_pn"]:
        first = f"{pn} | CNC first-article verification sheet"
    else:
        first = f"CNC FIRST-ARTICLE VERIFICATION SHEET for part {pn}"
    spec_l = ["Blueprint", "Dwg dim", "Nominal", "Spec"][H(seed, i, "l1") % 4]
    prog_l = ["Program", "Prgm value", "CNC cmd", "Programmed"][H(seed, i, "l2") % 4]
    rem_l = ["Remark", "Review", "Check result"][H(seed, i, "l3") % 3]
    cols = ["feat", "spec", "prog", "unit", "op", "tol", "rem"]
    mid = cols[1:6]
    mid = sorted(mid, key=lambda x: H(seed, i, "o" + x))
    cols = ["feat"] + mid + ["rem"]
    head = {"feat": "Feature", "spec": spec_l, "prog": prog_l, "unit": "Unit", "op": "Op",
            "tol": "Tol", "rem": rem_l}
    lines = [first,
             f"Job {job}, machine {machine}, program {pno}, drawing units {unit}.",
             "",
             " | ".join(head[x] for x in cols)]
    for n, f in enumerate(c["feats"]):
        cell = {"feat": f["name"], "spec": fmt(f["spec"], cm), "prog": fmt(f["prog"], cm),
                "unit": unit, "op": f"OP{10 * (1 + n % 4)}", "tol": f["tol"], "rem": f["cue"]}
        lines.append(" | ".join(cell[x] for x in cols))
    lines.append("")
    lines.append("Note: general tolerances per title block note 3; setup sheet revision C attached.")
    return "\n".join(lines)


def layout_prose(seed, i, c):
    pn, unit, cm = c["pn"], c["unit"], c["commas"]
    machine = MACHINES[H(seed, i, "m") % len(MACHINES)]
    job = f"JO-{4000 + H(seed, i, 'job') % 5000}"
    pno = f"O{1000 + H(seed, i, 'pno') % 9000}"
    if c["start_pn"]:
        intro = (f"{pn} was pulled for first-article review on {machine}, job {job}, program {pno}. "
                 f"The printout was read line by line against the blueprint.")
    else:
        intro = (f"Review notes for part {pn}, job {job}, run on {machine} with program {pno}. "
                 f"The printout was read line by line against the blueprint.")
    t = H(seed, i, "tpl") % 2
    parts = []
    for f in c["feats"]:
        s, p = fmt(f["spec"], cm), fmt(f["prog"], cm)
        if t == 0:
            parts.append(f"On the blueprint the {f['name']} is called out at {s} {unit}. "
                         f"The program printout shows {p} {unit} for it, and the check result is: {f['cue']}.")
        else:
            parts.append(f"{f['name']}: drawing says {s} {unit}, tape shows {p} {unit}, result {f['cue']}.")
    outro = "The operator wants a go or no-go before the first cut."
    return intro + " " + " ".join(parts) + " " + outro


def layout_packet(seed, i, c):
    pn, unit, cm = c["pn"], c["unit"], c["commas"]
    machine = MACHINES[H(seed, i, "m") % len(MACHINES)]
    pno = 1000 + H(seed, i, "pno") % 9000
    g = "G20" if unit == "in" else "G21"
    h1 = ["BLUEPRINT TITLE BLOCK", "DRAWING HEADER"][H(seed, i, "h1") % 2]
    h2 = ["DIMENSION SCHEDULE", "SPEC SHEET"][H(seed, i, "h2") % 2]
    h3 = ["CNC PRINTOUT", "TAPE LISTING"][H(seed, i, "h3") % 2]
    h4 = ["REVIEW NOTES", "CHECKER REMARKS"][H(seed, i, "h4") % 2]
    lab = ["Part number", "Part no."][H(seed, i, "lab") % 2]
    L = []
    if c["start_pn"]:
        L.append(f"{pn} packet for first-article check")
        L.append(f"--- {h1} ---")
        L.append(f"{lab}: {pn}")
    else:
        L.append("Packet for first-article check")
        L.append(f"--- {h1} ---")
        L.append(f"{lab}: {pn}")
    L.append("Rev: B   Scale 1:1   Sheet 1 of 1   Material: 6061-T6")
    L.append(f"--- {h2} ---")
    for f in c["feats"]:
        L.append(f"{f['name']}: {fmt(f['spec'], cm)} {unit}, tol {f['tol']}")
    L.append(f"--- {h3} ({machine}) ---")
    L.append("%")
    L.append(f"O{pno}")
    L.append(f"N010 {g} G90 G54")
    for n, f in enumerate(c["feats"]):
        if f["status"] == "missing":
            continue
        L.append(f"N{20 + 10 * n:03d} #{101 + n} = {fmt(f['prog'], cm)} ; {f['name']}")
    L.append(f"N{20 + 10 * len(c['feats']):03d} M30")
    L.append("%")
    L.append(f"--- {h4} ---")
    for f in c["feats"]:
        L.append(f"{f['name']}: {f['cue']} (program value {fmt(f['prog'], cm)} {unit})")
    return "\n".join(L)


def make_row(seed, i):
    c = build(seed, i)
    lay = (i + seed) % 3
    if lay == 0:
        text = layout_table(seed, i, c)
    elif lay == 1:
        text = layout_prose(seed, i, c)
    else:
        text = layout_packet(seed, i, c)
    facts = {
        "part_number": c["pn"],
        "features": [
            {"feature_name": f["name"], "spec_value": f["spec"], "program_value": f["prog"],
             "unit": c["unit"], "status": f["status"]}
            for f in c["feats"]
        ],
    }
    return {"id": f"d-s{seed}-t1386-{i:02d}", "sample_no": 1386, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        sys.stdout.write(json.dumps(make_row(a.seed, i)) + "\n")


if __name__ == "__main__":
    main()
