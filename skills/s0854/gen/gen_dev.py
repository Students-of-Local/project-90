import argparse
import hashlib
import json

REGIONS = ["brain", "cervical_spine", "lumbar_spine", "knee", "shoulder", "abdomen"]
CONTRASTS = ["none", "post_only", "pre_and_post"]
BASE = {
    "brain": {"none": "70551", "post_only": "70552", "pre_and_post": "70553"},
    "cervical_spine": {"none": "72141", "post_only": "72142", "pre_and_post": "72156"},
    "lumbar_spine": {"none": "72148", "post_only": "72149", "pre_and_post": "72158"},
    "knee": {"none": "73721", "post_only": "73722", "pre_and_post": "73723"},
    "shoulder": {"none": "73221", "post_only": "73222", "pre_and_post": "73223"},
    "abdomen": {"none": "74181", "post_only": "74182", "pre_and_post": "74183"},
}
SIDED = ("knee", "shoulder")
SUF = {"left": "-LT", "right": "-RT", "bilateral": "-BL"}
REG_ORDER = {
    "brain": ["MRI brain", "MRI head"],
    "cervical_spine": ["cervical spine", "C-spine"],
    "lumbar_spine": ["lumbar spine", "L-spine"],
    "knee": ["knee"],
    "shoulder": ["shoulder"],
    "abdomen": ["abdomen"],
}
REG_CAT = {
    "brain": ["brain", "head"],
    "cervical_spine": ["cervical spine", "C-spine"],
    "lumbar_spine": ["lumbar spine", "L-spine"],
    "knee": ["knee"],
    "shoulder": ["shoulder"],
    "abdomen": ["abdomen"],
}
CONCUE = {
    "none": ["without contrast", "non-contrast"],
    "post_only": ["with contrast only", "post-contrast only"],
    "pre_and_post": ["pre and post contrast", "without and with contrast"],
}
LATCUE = {
    "left": ["left", "LT"],
    "right": ["right", "RT"],
    "bilateral": ["bilateral"],
    "not_applicable": ["N/A", "midline"],
}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FIRST = ["Tavish", "Marisol", "Odalys", "Henrik", "Ines", "Bartholomew", "Yusuf", "Corinne",
         "Dmitri", "Lucinda", "Kwame", "Saoirse", "Anil", "Petra", "Ronan"]
LAST = ["Ormerod", "Valcourt", "Nakamura-Fell", "Ellsworth", "Quinlan", "Adeyemi", "Halvorsen",
        "Pellegrin", "Brightwater", "Sorensen", "Maddox", "Iyer", "Castellane", "Thorne", "Lindgren"]
DOCS = ["Okafor", "Lindqvist", "Ramanathan", "Delacroix", "Whitcombe", "Haddad", "Petrovic"]
FACS = ["Riverbend Imaging Center", "St. Aldric Regional Medical Center", "Northgate Outpatient Radiology",
        "Cedar Hollow Community Hospital", "Lakeshore Diagnostic Imaging"]
SCANNERS = ["MR-1 (1.5T)", "MR-2 (3T)", "Open MR (1.2T)", "MR-4 (3T wide bore)"]
INDIC = {
    "brain": "new onset seizures, rule out mass lesion",
    "cervical_spine": "neck pain with arm numbness, evaluate radiculopathy",
    "lumbar_spine": "low back pain with sciatica, evaluate disc herniation",
    "knee": "mechanical locking after twisting injury, suspected meniscal tear",
    "shoulder": "pain with overhead motion, suspected rotator cuff tear",
    "abdomen": "indeterminate hepatic lesion on ultrasound",
}
CDEV = ["implanted neurostimulator", "cardiac loop recorder", "orthopedic fixation plate", "programmable shunt valve"]
UDEV = ["retained intraorbital metal fragment", "older ferromagnetic aneurysm clip", "cochlear processor of unknown model"]
EGFR_POOL = [30, 31, 44, 45, 59, 60, 72, 88, 95, 104, 118, 66]


def latp(lat, cue):
    if lat == "not_applicable":
        return "midline" if cue == "midline" else "laterality N/A"
    return cue


def build(seed, i):
    def H(tag, mod):
        return int(hashlib.sha256(f"{seed}-{i}-{tag}".encode()).hexdigest(), 16) % mod

    def P(lst, tag):
        return lst[H(tag, len(lst))]

    def dstr(tag):
        return f"{1 + H(tag + 'd', 28):02d} {MONTHS[H(tag + 'm', 12)]} 2025"

    m = seed * 10 + i
    kind = i % 10
    region = REGIONS[m % 6]
    contrast = P(CONTRASTS, "con")
    lat = P(["left", "right", "bilateral"], "lat") if region in SIDED else "not_applicable"

    # eGFR
    if kind == 8:
        if contrast == "none":
            contrast = "pre_and_post" if H("c8", 2) else "post_only"
        egfr = [29, 18, 24][seed % 3]
    elif kind == 9:
        contrast = "none"
        egfr = [22, 29, 15][seed % 3]
    elif kind == 6 and contrast != "none" and H("r6", 2) == 0:
        egfr = 20 + H("e6", 9)
    else:
        egfr = P(EGFR_POOL, "egfr")

    unsigned = kind == 5 or (kind in (1, 2, 6, 7, 8) and H("sg", 5) == 0)
    if kind == 6:
        implant = "mri_unsafe"
    elif kind == 7:
        implant = "mri_conditional"
    elif kind == 8 and H("im8", 3) == 0:
        implant = "mri_conditional"
    elif kind in (1, 2) and H("im", 5) == 0:
        implant = "mri_conditional"
    else:
        implant = "none"

    mrn_mis = kind == 3
    dob_mis = kind == 4
    if kind >= 5 and H("id", 6) == 0:
        if H("idw", 2):
            mrn_mis = True
        else:
            dob_mis = True

    if kind == 1:
        cmode = "conflicts"
    elif kind == 2:
        cmode = "nomatch"
    elif kind >= 3:
        v = H("cm", 5)
        cmode = "conflicts" if v == 0 else ("nomatch" if v == 1 else "agrees")
    else:
        cmode = "agrees"

    # catalog
    def code_of(r, c, l):
        return BASE[r][c] + SUF.get(l, "")

    pool = []
    for r in REGIONS:
        lats = ["left", "right", "bilateral"] if r in SIDED else ["not_applicable"]
        for c in CONTRASTS:
            for l in lats:
                pool.append((code_of(r, c, l), r, c, l))
    T = (code_of(region, contrast, lat), region, contrast, lat)

    def key(e, tag):
        return H(tag + e[0], 1 << 30)

    size = 4 + H("sz", 4)
    excluded = set()
    must = []
    if cmode == "agrees":
        must = [T]
        ordered = T[0]
    elif cmode == "conflicts":
        cands = sorted([e for e in pool if e[1] == region and e != T], key=lambda e: key(e, "cf"))
        C = cands[0]
        must = [C]
        if H("inT", 2):
            must.append(T)
        else:
            excluded.add(T)
        ordered = C[0]
    else:
        excluded.add(T)
        ordered = T[0] if H("nm", 2) else "77" + str(100 + H("nmc", 900))
    chosen = list(must)
    near = sorted([e for e in pool if e[1] == region and e not in chosen and e not in excluded],
                  key=lambda e: key(e, "nr"))
    chosen += near[:1 + H("nn", 2)]
    others = sorted([e for e in pool if e not in chosen and e not in excluded and e[1] != region],
                    key=lambda e: key(e, "ot"))
    for e in others:
        if len(chosen) >= size:
            break
        chosen.append(e)
    chosen = sorted(chosen, key=lambda e: key(e, "od"))

    # identity
    om = str(1000000 + H("mrn", 8999999))
    wm = om
    if mrn_mis:
        pos = H("pos", 7)
        d = om[pos]
        nd = str((int(d) + 1 + H("dd", 8)) % 10)
        if pos == 0 and nd == "0":
            nd = "1" if d != "1" else "2"
        wm = om[:pos] + nd + om[pos + 1:]
    y = 1938 + H("y", 67)
    mo = 1 + H("mo", 12)
    dd = 1 + H("d", 28)
    od = f"{y}-{mo:02d}-{dd:02d}"
    wd = od
    if dob_mis:
        v = H("dv", 3)
        if v == 0:
            wd = f"{y}-{mo:02d}-{dd % 28 + 1:02d}"
        elif v == 1:
            wd = f"{y}-{mo % 12 + 1:02d}-{dd:02d}"
        else:
            wd = f"{y + 1}-{mo:02d}-{dd:02d}"

    name = P(FIRST, "fn") + " " + P(LAST, "ln")
    doc = P(DOCS, "doc")
    fac = P(FACS, "fac")
    scanner = P(SCANNERS, "scn")
    acc = "ACC" + str(100000 + H("acc", 899999))
    ext = 2000 + H("ext", 7999)
    wt = 48 + H("wt", 70)
    prio = P(["routine", "urgent", "outpatient"], "prio")
    ind = INDIC[region]
    slot = f"{dstr('ap')} at {8 + H('hh', 9):02d}:{P(['00', '15', '30', '45'], 'mm')}"
    room = P(["Rm A", "Rm B", "Rm C", "Suite 2"], "room")
    cr = round(max(0.5, 90.0 / egfr), 1)
    labdate = dstr("lab")
    orderdate = dstr("ord")

    # wording on the order
    reg_cue = P(REG_ORDER[region], "orc")
    reg_text = reg_cue if region == "brain" else "MRI " + reg_cue
    con = P(CONCUE[contrast], "occ")
    lcue = P(LATCUE[lat], "olc")
    lp = latp(lat, lcue)
    ev = H("ev", 3)
    if ev == 0:
        exam = f"{reg_text} {con}, {lp}"
    elif ev == 1:
        exam = f"{reg_text}, {con}; side: {lcue}"
    else:
        exam = f"{reg_text} {con} ({lp})"
    exam_label = P(["Exam requested", "Procedure ordered", "Study requested"], "exl")
    code_label = P(["Code on order", "Order code", "CPT on order"], "cdl")

    mrn_lab = P(["MRN", "MRN", "medical record number", "Med Rec #"], "ml1")
    wmrn_lab = P(["MRN", "medical record number", "Med Rec #"], "ml2")
    dob_lab = P(["DOB", "DOB", "date of birth"], "dl1")
    wdob_lab = P(["DOB", "date of birth"], "dl2")

    # signature
    if unsigned:
        sig = P(["Signature line: UNSIGNED", "Ordering physician signature missing at review",
                 "Order was not signed when it reached the queue"], "sig")
    else:
        sd = dstr("sd")
        sig = P([f"Electronically signed by Dr. {doc} on {sd}", f"Order signed by Dr. {doc} on {sd}"], "sig")

    # safety
    if implant == "none":
        safety = "Safety screening result: " + P(["implant screen negative", "no implants"], "ic")
    elif implant == "mri_conditional":
        safety = f"Safety screening result: {P(CDEV, 'cd')}, {P(['MRI conditional', 'MR-conditional device'], 'cc')}"
    else:
        if H("uc", 2):
            safety = f"Safety screening result: {P(UDEV, 'ud')}, MRI unsafe"
        else:
            safety = "Safety screening result: patient has a non-conditional pacemaker"

    # egfr text
    ev2 = H("lab", 3)
    if ev2 == 0:
        lab = f"Labs: creatinine {cr} mg/dL, eGFR {egfr} mL/min/1.73m2 (drawn {labdate})"
    elif ev2 == 1:
        lab = f"estimated GFR {egfr} mL/min/1.73m2 from the {labdate} draw, creatinine {cr} mg/dL"
    else:
        lab = f"Renal function: eGFR {egfr} mL/min/1.73m2"

    # catalog rendering
    fr, fc, fl = H("fr", 2), H("fc", 2), H("fl", 2)
    commas = H("cm2", 2)

    def cells(e):
        reg = REG_CAT[e[1]][fr % len(REG_CAT[e[1]])]
        con_ = CONCUE[e[2]][fc % len(CONCUE[e[2]])]
        lat_ = LATCUE[e[3]][fl % len(LATCUE[e[3]])]
        p = (700 + H("ch" + e[0], 1800)) // 5 * 5
        charge = f"${p:,}" if commas else f"${p}"
        mins = 30 + 15 * H("mn" + e[0], 4)
        return reg, con_, lat_, charge, mins

    catalog_facts = [{"code": e[0], "body_region": e[1], "contrast": e[2], "laterality": e[3]} for e in chosen]

    def cat_table():
        hdr = ["Code", "Region", "Contrast", P(["Side", "Laterality"], "sh"), "Charge", "Duration"]
        rows = [" | ".join(hdr)]
        for e in chosen:
            reg, con_, lat_, charge, mins = cells(e)
            rows.append(f"{e[0]} | {reg} | {con_} | {lat_} | {charge} | {mins} min")
        return rows

    def cat_prose():
        parts = []
        for e in chosen:
            reg, con_, lat_, charge, mins = cells(e)
            parts.append(f"{e[0]} ({reg}, {con_}, {latp(e[3], lat_)}; {mins} min, {charge})")
        return "; ".join(parts)

    def cat_bullets():
        rows = []
        for e in chosen:
            reg, con_, lat_, charge, mins = cells(e)
            rows.append(f"* {e[0]}: {reg}; {con_}; {lat_}; {mins} min; fee {charge}")
        return rows

    layout = (m // 6 + m) % 3
    lines = []
    if layout == 0:
        lines.append(f"{fac} - MRI order review queue")
        lines.append(f"Accession {acc} | received {orderdate} | scanner {scanner}")
        lines.append("PHYSICIAN ORDER")
        lines.append(f"Patient {name} | {mrn_lab} {om} | {dob_lab} {od}")
        chunks = [
            ("a", f"Ordering provider Dr. {doc} (ext {ext})"),
            ("b", f"{exam_label}: {exam}"),
            ("c", f"{code_label}: {ordered}"),
            ("d", f"Indication: {ind}"),
            ("e", lab),
            ("f", safety),
            ("g", sig),
            ("h", f"Order date {orderdate} | priority {prio} | weight {wt} kg"),
        ]
        chunks.sort(key=lambda c: H("cs" + c[0], 1 << 20))
        for j in range(0, len(chunks), 2):
            lines.append(" | ".join(c[1] for c in chunks[j:j + 2]))
        lines.append("")
        lines.append("SCHEDULING WORKLIST")
        lines.append(f"Slot | Patient | {wmrn_lab} | {wdob_lab} | Room | Status")
        lines.append(f"{slot} | {name} | {wm} | {wd} | {room} | booked")
        lines.append("")
        lines.append("SITE MRI EXAM CATALOG")
        lines += cat_table()
    elif layout == 1:
        lines.append(
            f"{fac} radiology scheduling note, accession {acc}. {name} ({mrn_lab} {om}, {dob_lab} {od}, "
            f"{wt} kg) has an MRI order from Dr. {doc} (ext {ext}), received {orderdate} with {prio} priority.")
        lines.append(
            f"The order asks for the following: {exam}. The {code_label.lower()} is {ordered}. "
            f"Clinical indication given: {ind}. {lab}. {safety}. Signature status: {sig}.")
        lines.append(
            f"On the scheduling worklist the same patient is booked on {scanner} for {slot} ({room}), "
            f"listed with {wmrn_lab} {wm} and {wdob_lab} {wd}.")
        lines.append("Our site exam catalog currently lists: " + cat_prose() + ".")
    else:
        lines.append("--- DOCUMENT 1: Physician order ---")
        lines.append(f"From {fac}, accession {acc}, dated {orderdate}. Patient {name}, {mrn_lab} {om}, {dob_lab} {od}.")
        lines.append(f"{exam_label}: {exam}. {code_label}: {ordered}. Priority {prio}.")
        lines.append(f"Indication: {ind}. {lab}.")
        lines.append(f"{sig}. Ordering provider Dr. {doc}, ext {ext}.")
        lines.append("")
        lines.append("--- DOCUMENT 2: Scheduling worklist entry ---")
        lines.append(f"Booked {slot} on {scanner}, {room}. Patient {name}, {wmrn_lab} {wm}, {wdob_lab} {wd}. Status booked.")
        lines.append("")
        lines.append("--- DOCUMENT 3: MRI safety screening form ---")
        lines.append(f"Screened {dstr('ss')} for {name}, weight {wt} kg. {safety}.")
        lines.append("")
        lines.append("--- DOCUMENT 4: Site MRI exam catalog ---")
        lines += cat_bullets()

    text = "\n".join(lines)
    facts = {
        "order_mrn": om,
        "worklist_mrn": wm,
        "order_dob": od,
        "worklist_dob": wd,
        "signature": "unsigned" if unsigned else "signed",
        "ordered_code": ordered,
        "body_region": region,
        "contrast": contrast,
        "laterality": lat,
        "implant": implant,
        "egfr": egfr,
        "catalog": catalog_facts,
    }
    return {"id": f"d-s{seed}-t854-{i:02d}", "sample_no": 854, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(build(a.seed, i)))


if __name__ == "__main__":
    main()
