import argparse, hashlib, json, sys

BODY = {
    "brain": {"order": ["MRI brain", "MRI head"], "catalog": ["brain", "head"]},
    "cervical_spine": {"order": ["cervical spine", "C-spine"], "catalog": ["cervical spine", "C-spine"]},
    "lumbar_spine": {"order": ["lumbar spine", "L-spine"], "catalog": ["lumbar spine", "L-spine"]},
    "knee": {"order": ["knee"], "catalog": ["knee"]},
    "shoulder": {"order": ["shoulder"], "catalog": ["shoulder"]},
    "abdomen": {"order": ["abdomen"], "catalog": ["abdomen"]},
}

CONTRAST = {
    "none": ["without contrast", "non-contrast"],
    "post_only": ["with contrast only", "post-contrast only"],
    "pre_and_post": ["pre and post contrast", "without and with contrast"],
}

LAT = {
    "left": ["left", "LT"],
    "right": ["right", "RT"],
    "bilateral": ["bilateral"],
    "not_applicable": ["N/A", "midline"],
}

IMPLANT = {
    "none": ["implant screen negative", "no implants"],
    "mri_conditional": ["MRI conditional", "MR-conditional device"],
    "mri_unsafe": ["MRI unsafe", "non-conditional pacemaker"],
}

SIG = {
    "signed": ["Electronically signed by", "signed by Dr."],
    "unsigned": ["UNSIGNED", "signature missing", "not signed"],
}

BASE = {
    "brain": {"none": "70551", "post_only": "70552", "pre_and_post": "70553"},
    "cervical_spine": {"none": "72141", "post_only": "72142", "pre_and_post": "72156"},
    "lumbar_spine": {"none": "72148", "post_only": "72149", "pre_and_post": "72158"},
    "knee": {"none": "73721", "post_only": "73722", "pre_and_post": "73723"},
    "shoulder": {"none": "73221", "post_only": "73222", "pre_and_post": "73223"},
    "abdomen": {"none": "74183", "post_only": "74184", "pre_and_post": "74187"},
}

NAMES = ["A. N. Other", "B. Q. Sample", "C. D. Placeholder", "E. F. Neutral", "G. H. Example"]
FAC = ["Northside Imaging Center", "Riverside MRI Suite", "Central Radiology Group", "Lakeshore Medical Center"]

def digest(seed, n, salt=0):
    return hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()

def pick(seq, b, i):
    return seq[b[i % len(b)] % len(seq)]

def render(t, c):
    if t == 0:
        return f"""RADIOLOGY ORDER PACKET
Ordering physician: {c['sig']}
Patient MRN {c['mrn']}  DOB {c['dob']}
{c['exam']}
Order code: {c['code']}
{c['imp']}
{c['eg']}

SCHEDULING WORKLIST
{c['wl']}

SITE MRI EXAM CATALOG
{c['cat']}
"""
    if t == 1:
        return f"""SITE MRI EXAM CATALOG - {c['fac']}
{c['cat']}

WORKLIST ENTRY
{c['wl']}

PHYSICIAN ORDER
{c['sig']}
MRN {c['mrn']} / DOB {c['dob']}
{c['exam']}
Order code: {c['code']}
{c['imp']}
{c['eg']}
"""
    if t == 2:
        return f"""ORDER REVIEW SHEET | {c['fac']} | {c['date']}
MRN {c['mrn']} | DOB {c['dob']} | {c['sig']}
{c['exam']} | Order code {c['code']}
{c['imp']} | {c['eg']}
WORKLIST: {c['wl']}
CATALOG ROWS:
{c['cat']}
"""
    if t == 3:
        return f"""1. Physician order for MRN {c['mrn']}, DOB {c['dob']}.
2. {c['sig']}.
3. {c['exam']}.
4. Order code {c['code']}.
5. {c['imp']}.
6. {c['eg']}.
7. Scheduling worklist: {c['wl']}.
8. Site catalog:
{c['cat']}
"""
    if t == 4:
        return f"""MEMORANDUM - MRI ORDER CONFIRMATION
Facility: {c['fac']}
{c['sig']}
Patient identifiers on order: MRN {c['mrn']}, DOB {c['dob']}
{c['exam']}
Order code: {c['code']}
{c['imp']}
{c['eg']}
Scheduling worklist entry: {c['wl']}
Catalog reference lines:
{c['cat']}
"""
    if t == 5:
        return f"""ORDER SIDE / WORKLIST SIDE - {c['fac']}
ORDER SIDE: {c['sig']} | MRN {c['mrn']} | DOB {c['dob']} | {c['exam']} | code {c['code']} | {c['imp']} | {c['eg']}
WORKLIST SIDE: {c['wl']}
CATALOG:
{c['cat']}
"""
    if t == 6:
        return f"""FAX COVER - {c['fac']} - {c['date']}
TO: MRI Scheduling
FROM: Ordering Provider
{c['sig']}
Patient: MRN {c['mrn']} DOB {c['dob']}
{c['exam']}
Order code {c['code']}
{c['imp']}
{c['eg']}
Worklist line: {c['wl']}
Catalog extract:
{c['cat']}
"""
    if t == 7:
        return f"""EHR PRINTOUT - {c['fac']}
{c['sig']}
MRN {c['mrn']}  DOB {c['dob']}
{c['exam']}
Order code: {c['code']}
{c['imp']}
{c['eg']}
Scheduling worklist row: {c['wl']}
Site catalog table:
{c['cat']}
"""
    if t == 8:
        return f"""ORDER SET REVIEW - {c['fac']}
{c['sig']}
Patient MRN {c['mrn']} / DOB {c['dob']}
{c['exam']}
Code on order {c['code']}
{c['imp']}
{c['eg']}
Worklist: {c['wl']}
Catalog lines in printed order:
{c['cat']}
"""
    return f"""SHIFT HANDOFF - {c['fac']} - {c['date']}
{c['sig']}
MRN {c['mrn']} DOB {c['dob']}
{c['exam']}
Order code {c['code']}
{c['imp']}
{c['eg']}
Worklist entry {c['wl']}
Catalog:
{c['cat']}
"""

def make_row(seed, n, used):
    b = digest(seed, n)
    br = list(BODY)[(n + b[0]) % len(BODY)]
    co = list(CONTRAST)[(n + b[1]) % len(CONTRAST)]
    la = list(LAT)[(n + b[2]) % len(LAT)]
    im = list(IMPLANT)[(n + b[3]) % len(IMPLANT)]
    sg = list(SIG)[(n + b[4]) % len(SIG)]
    mrn = str(1000000 + (int.from_bytes(b[:4], "big") + n * 7919) % 9000000)
    while mrn in used:
        mrn = str(int(mrn) + 1)
    used.add(mrn)
    wmrn = mrn
    if b[5] % 3 == 0:
        pos = b[6] % 7
        wmrn = mrn[:pos] + str((int(mrn[pos]) + 1) % 10) + mrn[pos + 1:]
    y = 1940 + b[7] % 66
    mo = 1 + b[8] % 12
    da = 1 + b[9] % 28
    dob = f"{y:04d}-{mo:02d}-{da:02d}"
    wdob = dob
    if b[10] % 4 == 0:
        da2 = da % 28 + 1
        wdob = f"{y:04d}-{mo:02d}-{da2:02d}"
    egfr = 20 + b[11] % 80
    code = BASE[br][co]
    if la == "left":
        code += "-LT"
    elif la == "right":
        code += "-RT"
    cat = [{"code": code, "body_region": br, "contrast": co, "laterality": la}]
    pool = []
    for r in BODY:
        for c in CONTRAST:
            for l in LAT:
                if r == br and c == co and l == la:
                    continue
                pool.append((r, c, l))
    extra = 2 + b[12] % 3
    for i in range(extra):
        idx = (b[13 + i] + i * 7 + n) % len(pool)
        r, c, l = pool.pop(idx)
        cd = BASE[r][c]
        if l == "left":
            cd += "-LT"
        elif l == "right":
            cd += "-RT"
        cat.append({"code": cd, "body_region": r, "contrast": c, "laterality": l})
    ob = pick(BODY[br]["order"], b, 14)
    oc = pick(CONTRAST[co], b, 15)
    ol = pick(LAT[la], b, 16)
    oi = pick(IMPLANT[im], b, 17)
    os = pick(SIG[sg], b, 18)
    name = pick(NAMES, b, 19)
    fac = pick(FAC, b, 20)
    date = f"{y + 30:04d}-{mo:02d}-{da:02d}"
    cat_lines = []
    for i, it in enumerate(cat):
        cb = pick(BODY[it["body_region"]]["catalog"], b, 21 + i * 3)
        cc = pick(CONTRAST[it["contrast"]], b, 22 + i * 3)
        cl = pick(LAT[it["laterality"]], b, 23 + i * 3)
        cat_lines.append(f"{it['code']} | {cb} | {cc} | {cl}")
    exam = f"Exam requested: {ob} {oc} ({ol})"
    if sg == "signed":
        sig = f"{os} {name}"
    else:
        sig = f"Order signature: {os}"
    imp = f"MRI safety implant screen: {oi}"
    eg = f"Lab: eGFR {egfr} mL/min/1.73m2"
    wl = f"Worklist MRN {wmrn} | DOB {wdob}"
    c = {
        "mrn": mrn, "wmrn": wmrn, "dob": dob, "wdob": wdob,
        "sig": sig, "exam": exam, "code": code, "imp": imp,
        "eg": eg, "wl": wl, "cat": "\n".join(cat_lines),
        "fac": fac, "date": date,
    }
    inp = render(n % 10, c)
    facts = {
        "order_mrn": mrn,
        "worklist_mrn": wmrn,
        "order_dob": dob,
        "worklist_dob": wdob,
        "signature": sg,
        "ordered_code": code,
        "body_region": br,
        "contrast": co,
        "laterality": la,
        "implant": im,
        "egfr": egfr,
        "catalog": cat,
    }
    return {"id": f"v-854-{n:02d}", "sample_no": 854, "input": inp, "facts": facts}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    used = set()
    for n in range(args.per_task):
        row = make_row(args.seed, n, used)
        print(json.dumps(row, separators=(",", ":")))

if __name__ == "__main__":
    main()
