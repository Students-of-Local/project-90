import argparse
import hashlib
import json

NAMES = [
    "Chest CT with contrast", "Abdominal ultrasound", "CT-guided lung biopsy",
    "MRI brain without contrast", "Fluoroscopic barium swallow", "Right knee MRI",
    "Screening mammogram bilateral", "Ultrasound-guided thyroid FNA",
    "Lumbar spine X-ray 2 views", "IR drain placement", "PET/CT whole body",
    "Femoral angiogram", "Paracentesis, ultrasound guided", "CT abdomen and pelvis with contrast",
    "Cervical spine MRI", "Renal artery duplex ultrasound",
]
FIRST = ["Anika", "Marcus", "Elena", "Tobias", "Priya", "Lucas", "Ingrid", "Samuel", "Noor", "Felix", "Maren", "Idris"]
LAST = ["Solberg", "Okafor", "Whitlock", "Brandt", "Castellan", "Nakagawa", "Havel", "Moreau", "Lindqvist", "Abara", "Teague", "Rosales"]
TECHS = ["Marcus Lee", "Dana Pruitt", "Omar Haddad", "Gita Rao", "Ben Kowal", "Lena Voss", "Tariq Boone", "Mia Sorensen"]
ROOMS = ["CT 2", "IR Suite 3", "US Room 5", "MRI 1", "Fluoro 4", "Mammo 2", "X-ray 6"]
SITES = ["Northfield Imaging", "Harbor Medical Radiology", "Cedar Valley Imaging Center", "Lakeside Diagnostic Radiology"]
INDIC = ["persistent cough", "right upper quadrant pain", "recurrent headache", "thyroid nodule follow-up",
         "routine screening", "knee pain after a fall", "difficulty swallowing", "flank pain", "back pain with numbness"]
PERF = ["completed", "partial", "cancelled"]
INTERP = ["normal", "abnormal", "indeterminate"]
OUTC = ["no complication", "minor complication", "major complication"]
PCUES = {"completed": ["completed", "performed in full"],
         "partial": ["partially performed", "partial"],
         "cancelled": ["cancelled", "aborted"]}
ICUES = {"normal": ["interpretation normal", "unremarkable"],
         "abnormal": ["interpretation abnormal", "abnormal findings"],
         "indeterminate": ["indeterminate", "inconclusive"]}
OCUES = {"no complication": ["no complications", "uneventful"],
         "minor complication": ["minor complication"],
         "major complication": ["major complication", "serious adverse event"]}


def H(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(lst, seed, n, k):
    return lst[H(seed, n, k) % len(lst)]


def num(v, seed, n, k):
    if v >= 1000 and H(seed, n, k) % 2 == 0:
        return f"{v:,}"
    return str(v)


def date_for(seed, n):
    y = 2024 + H(seed, n, 1) % 3
    m = 1 + H(seed, n, 2) % 12
    d = 1 + H(seed, n, 3) % 28
    return f"{y:04d}-{m:02d}-{d:02d}"


def build(seed, n):
    name = pick(NAMES, seed, n, 10)
    date = date_for(seed, n)
    rad = "Dr. " + pick(FIRST, seed, n, 11) + " " + pick(LAST, seed, n, 12)
    perf = PERF[(n + seed) % 3]
    interp = "indeterminate" if perf == "cancelled" else INTERP[(n + n // 3 + seed) % 3]
    r = H(seed, n, 13) % 10
    outc = OUTC[0] if r < 5 else (OUTC[1] if r < 8 else OUTC[2])
    if perf == "cancelled":
        outc = OUTC[0]
    pc = pick(PCUES[perf], seed, n, 14)
    ic = pick(ICUES[interp], seed, n, 15)
    oc = pick(OCUES[outc], seed, n, 16)
    acc = 100000 + (H(seed, n, 17) % 9000) * 100 + seed * 10 + n
    tech = pick(TECHS, seed, n, 18)
    room = pick(ROOMS, seed, n, 19)
    site = pick(SITES, seed, n, 20)
    indic = pick(INDIC, seed, n, 21)
    ml = 20 + H(seed, n, 22) % 100
    dlp = num(300 + H(seed, n, 23) % 3500, seed, n, 24)
    age = 24 + H(seed, n, 25) % 60
    time = f"{8 + H(seed, n, 26) % 10:02d}:{(H(seed, n, 27) % 12) * 5:02d}"
    d = dict(name=name, date=date, rad=rad, pc=pc, ic=ic, oc=oc, acc=acc, tech=tech,
             room=room, site=site, indic=indic, ml=ml, dlp=dlp, age=age, time=time)
    facts = {"procedure": {"name": name, "date": date, "radiologist": rad,
                           "performed": perf, "interpretation": interp, "outcome": outc}}
    return d, facts


def layout_table(d, seed, n):
    cols = [
        (pick(["Acc", "Accession", "Acc#"], seed, n, 30), str(d["acc"])),
        (pick(["Date", "DOS", "Exam date"], seed, n, 31), d["date"]),
        (pick(["Exam", "Procedure", "Study"], seed, n, 32), d["name"]),
        (pick(["Radiologist", "Rad", "Read by"], seed, n, 33), d["rad"]),
        (pick(["Status", "Performance"], seed, n, 34), d["pc"]),
        (pick(["Impression", "Read", "Interpretation"], seed, n, 35), d["ic"]),
        (pick(["Outcome", "Course"], seed, n, 36), d["oc"]),
        ("Room", d["room"]),
        ("Contrast mL", str(d["ml"])),
        (pick(["DLP", "DLP mGy*cm"], seed, n, 37), d["dlp"]),
    ]
    order = sorted(range(len(cols)), key=lambda i: H(seed, n, 100 + i))
    cols = [cols[i] for i in order]
    head = "| " + " | ".join(c[0] for c in cols) + " |"
    row = "| " + " | ".join(c[1] for c in cols) + " |"
    return f"Radiology procedure log - {d['site']}\n{head}\n{row}\nLogged by {d['tech']} at {d['time']}."


def layout_prose(d, seed, n):
    return (f"On {d['date']}, {d['rad']} covered the {d['name']} for a {d['age']}-year-old patient "
            f"(accession {d['acc']}, {d['indic']}) at {d['site']}. The exam was {d['pc']} in {d['room']}, "
            f"with {d['ml']} mL of contrast on the record. Final read: {d['ic']}. "
            f"Post-procedure course: {d['oc']}.")


def layout_packet(d, seed, n):
    return (f"--- ORDER ---\nAccession {d['acc']}; {d['name']} requested for {d['indic']}; priority routine; "
            f"patient age {d['age']}.\n"
            f"--- TECH NOTE ---\n{d['date']} {d['time']}, {d['room']}. Tech {d['tech']}. "
            f"Contrast {d['ml']} mL. Study {d['pc']}. Dose length product {d['dlp']}.\n"
            f"--- REPORT ---\nSigned {d['rad']}. Conclusion: {d['ic']}. Outcome: {d['oc']}.")


def layout_mail(d, seed, n):
    return (f"From: reading room desk\nSubject: {d['name']} / acc {d['acc']}\n\n"
            f"Hi team, quick wrap-up for the log. {d['rad']} handled the {d['name']} on {d['date']} "
            f"in {d['room']}. Per tech {d['tech']}, the exam was {d['pc']}, with {d['ml']} mL contrast "
            f"and a dose length product of {d['dlp']}. Radiology read: {d['ic']}. "
            f"Afterwards: {d['oc']}. Thanks, front desk at {d['site']}.")


def layout_name_first(d, seed, n):
    return (f"{d['name']} (accession {d['acc']}) on {d['date']}. Radiologist of record: {d['rad']}. "
            f"Technologist {d['tech']} notes the study was {d['pc']}; DLP {d['dlp']}, {d['ml']} mL contrast. "
            f"Report conclusion: {d['ic']}. Outcome: {d['oc']}.")


def layout_slips(d, seed, n):
    return (f"[Scheduling] {d['name']}, {d['room']}, slot {d['time']}, referral reason {d['indic']}.\n"
            f"[Procedure note] Date {d['date']}. Operator {d['rad']}; assisted by {d['tech']}. "
            f"Status: {d['pc']}. Contrast volume {d['ml']} mL.\n"
            f"[Dictation] Accession {d['acc']}. Result: {d['ic']}. Patient course: {d['oc']}.\n"
            f"[Billing] Site {d['site']}, units 1.")


LAYOUTS = [layout_table, layout_prose, layout_packet, layout_mail, layout_name_first, layout_slips]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        d, facts = build(a.seed, n)
        li = (n + 3 * a.seed + n // 6) % len(LAYOUTS)
        text = LAYOUTS[li](d, a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text += f" Ref {a.seed}{n}."
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t794-{n:02d}", "sample_no": 794, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
