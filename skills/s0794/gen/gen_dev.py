import argparse
import datetime
import hashlib
import json


class R:
    def __init__(self, seed, n, salt=0):
        self.k = f"{seed}-{n}-{salt}"
        self.c = 0

    def i(self, m):
        h = hashlib.sha256(f"{self.k}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(h[:8], 'big') % m

    def pick(self, lst):
        return lst[self.i(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for j in range(len(lst) - 1, 0, -1):
            k = self.i(j + 1)
            lst[j], lst[k] = lst[k], lst[j]
        return lst


PROCS = [
    ("Ultrasound-guided Thyroid FNA", False),
    ("CT-guided Lung Biopsy", True),
    ("Fluoroscopic Lumbar Puncture", True),
    ("US-guided Liver Biopsy", False),
    ("Diagnostic Paracentesis", False),
    ("PICC Line Placement", True),
    ("Nephrostomy Tube Placement", True),
    ("Transarterial Chemoembolization", True),
    ("Percutaneous Biliary Drainage", True),
    ("Stereotactic Breast Biopsy", False),
    ("MRI-guided Prostate Biopsy", False),
    ("Vertebroplasty", True),
    ("IVC Filter Placement", True),
    ("Uterine Artery Embolization", True),
    ("CT-guided Bone Marrow Biopsy", False),
    ("Lumbar Epidural Steroid Injection", True),
    ("Knee Arthrogram", True),
    ("Ultrasound-guided Breast Cyst Aspiration", False),
    ("Thoracentesis", False),
    ("Gastrostomy Tube Placement", True),
    ("US-guided renal biopsy", False),
    ("Hysterosalpingogram", True),
]

FLUORO_VALUES = [4.5, 12.0, 18.3, 22.7, 29.5, 29.9, 30.0, 30, 30.5, 31.5, 34.5,
                 41.2, 55.0, 8.0, 2.1, 0.5, 15, 45, 26.4, 38.8]
BOUNDARY = [29.9, 30, 30.0, 30.5, 29.5]

PCUES = {
    "completed_as_planned": ["completed as planned", "technically successful"],
    "completed_modified": ["completed with technique change", "completed with modified approach"],
    "not_completed": ["not completed", "aborted"],
}
ICUES = {
    "normal": ["no abnormality", "unremarkable"],
    "benign": ["benign-appearing", "consistent with benign"],
    "indeterminate": ["indeterminate", "cannot exclude neoplasm"],
    "suspicious": ["suspicious for malignancy", "highly suspicious"],
}
OCUES = {
    "no_complication": ["no immediate complication", "tolerated well, no complication"],
    "minor_complication": ["minor complication", "self-limited, observed only"],
    "major_complication": ["major complication", "required admission"],
}

PERF_W = ["completed_as_planned"] * 5 + ["completed_modified"] * 2 + ["not_completed"] * 2
INT_W = ["normal"] * 2 + ["benign"] * 3 + ["indeterminate"] * 3 + ["suspicious"] * 3
OUT_W = ["no_complication"] * 5 + ["minor_complication"] * 3 + ["major_complication"] * 2

SITES = ["Northgate Imaging Center", "Lakeview Interventional Suite", "Harbor Medical Radiology",
         "Fernhill Hospital IR", "Riverbend Diagnostic Imaging", "Cedar Park Radiology Group"]
OPS = ["Dr. Okafor", "Dr. Lindqvist", "Dr. Marchetti", "Dr. Tanaka", "Dr. Abernathy", "Dr. Velasquez"]
SEDS = ["local anesthesia", "moderate sedation", "no sedation"]


def num_text(v):
    return str(v)


def perf_text(r, p):
    c = p["pc"]
    t = r.pick(["Operator note: procedure {c}.", "Tech note: {c}.", "Technologist: case {c}.",
                "Per operator the procedure was {c}."]).format(c=c)
    ex = {
        "completed_as_planned": ["", " Images archived to PACS.", " Sterile dressing applied."],
        "completed_modified": [" Needle path adjusted after first pass.", " Switched to alternate access site."],
        "not_completed": [" Patient unable to hold still.", " Access could not be obtained."],
    }[p["performance"]]
    return t + r.pick(ex)


def interp_text(r, p):
    c = p["ic"]
    pre = r.pick(["", "", "Images reviewed on PACS. "])
    return pre + r.pick(["IMPRESSION: {c}.", "Dictation: {c}.", "Radiologist read - {c}.",
                         "Dictated impression: {c}."]).format(c=c)


def out_text(r, p):
    c = p["oc"]
    pre = r.pick(["Post-procedure", "Recovery note", "Outcome", "Post-procedure check"])
    o = p["outcome"]
    if c == "self-limited, observed only":
        return f"{pre}: {r.pick(['small pneumothorax', 'small access-site hematoma', 'transient hypotension'])}, {c}."
    if c == "required admission":
        return f"{pre}: {r.pick(['hemorrhage', 'tension pneumothorax', 'sepsis'])}, {c}."
    if o == "minor_complication":
        return f"{pre}: {c} ({r.pick(['small hematoma at access site', 'transient vasovagal episode'])})."
    if o == "major_complication":
        return f"{pre}: {c} ({r.pick(['hemorrhage', 'organ injury'])})."
    return f"{pre}: {c}."


def gen_log(seed, i, salt):
    r = R(seed, i, salt)
    npro = [1, 2, 3, 4, 5, 2, 3, 1, 4, 3][(i + seed * 3) % 10]
    layout = (i + seed) % 3
    y = 2024 + r.i(2)
    base = datetime.date(y, 1 + r.i(12), 1 + r.i(28))
    prefix = r.pick(["RAD-", "IR-", "US-", "ACC-", "CT-", "XR-"])
    accn = 1000 + r.i(80000)
    site = r.pick(SITES)
    procs = []
    for k in range(npro):
        accn += 1 + r.i(5)
        force = (i % 3 == 0 and k == 0)
        if force:
            name = r.pick([x for x in PROCS if x[1]])[0]
            fl = r.pick(BOUNDARY)
        else:
            name, cap = r.pick(PROCS)
            fl = r.pick(FLUORO_VALUES) if cap else 0
            if cap and r.i(10) == 0:
                fl = 0
        d = base + datetime.timedelta(days=r.i(3) if k else 0)
        perf = r.pick(PERF_W)
        interp = r.pick(INT_W)
        out = r.pick(OUT_W)
        p = {
            "accession": f"{prefix}{accn}",
            "procedure": name,
            "procedure_date": d.isoformat(),
            "performance": perf,
            "fluoro_minutes": fl,
            "interpretation": interp,
            "outcome": out,
        }
        procs.append(p)
    ext = []
    for p in procs:
        e = {
            "pc": r.pick(PCUES[p["performance"]]),
            "ic": r.pick(ICUES[p["interpretation"]]),
            "oc": r.pick(OCUES[p["outcome"]]),
            "room": r.pick(["Room ", "Suite ", "IR "]) + str(1 + r.i(6)),
            "op": r.pick(OPS),
            "sed": r.pick(SEDS),
            "con": r.pick(["no contrast", f"contrast {20 + r.i(130)} mL"]),
        }
        p.update(e)
    # text per procedure (needs p keys)
    for p in procs:
        p["tech"] = perf_text(r, p)
        p["dict"] = interp_text(r, p)
        p["post"] = out_text(r, p)
        p["ft"] = num_text(p["fluoro_minutes"])

    kerma = 500 + r.i(4000)
    kerma_txt = f"{kerma:,}" if r.i(2) else str(kerma)
    footer = ""
    if r.i(3) == 0:
        footer = r.pick(["Cumulative air kerma for the list: {k} mGy.", "Room dose log total {k} mGy."]).format(k=kerma_txt)
    sign = r.pick(["Reading radiologist sign-off pending.", "Prelim reads only; final report to follow.", ""])

    if layout == 0:
        text = build_table(r, procs, site, footer, sign)
    elif layout == 1:
        text = build_prose(r, procs, site, footer, sign)
    else:
        text = build_packet(r, procs, site, footer, sign)
    facts = {"procedures": [{k: p[k] for k in ("accession", "procedure", "procedure_date", "performance",
                                                 "fluoro_minutes", "interpretation", "outcome")} for p in procs]}
    return text, facts


def build_table(r, procs, site, footer, sign):
    cols = {
        "acc": (["Accession", "Acc #", "ACC"], lambda p: p["accession"]),
        "name": (["Procedure", "Exam", "Proc"], lambda p: p["procedure"]),
        "date": (["Date", "DOS", "Performed"], lambda p: p["procedure_date"]),
        "fl": (["Fluoro (min)", "FT min", "Fluoroscopy time (min)"], lambda p: p["ft"]),
        "tech": (["Tech note", "Operator note", "Technologist"], lambda p: p["tech"]),
        "dict": (["Dictation", "Radiologist read", "Impression"], lambda p: p["dict"]),
        "post": (["Post-procedure", "Recovery note", "Follow-on status"], lambda p: p["post"]),
        "room": (["Room", "Suite"], lambda p: p["room"]),
        "op": (["Operator", "Attending"], lambda p: p["op"]),
        "sed": (["Sedation", "Anesthesia"], lambda p: p["sed"]),
    }
    keys = ["acc", "name", "date", "fl", "tech", "dict", "post"]
    for x in ["room", "op", "sed"]:
        if r.i(2):
            keys.append(x)
    keys = r.shuffle(keys)
    sep = r.pick([" | ", " | ", "\t"])
    lines = [r.pick(["RADIOLOGY PROCEDURE LOG - {s}", "{s}: daily procedure worklist", "Procedure log, {s}"]).format(s=site)]
    lines.append(sep.join(r.pick(cols[k][0]) for k in keys))
    for p in procs:
        lines.append(sep.join(cols[k][1](p) for k in keys))
    if footer:
        lines.append(footer)
    if sign:
        lines.append(sign)
    return "\n".join(lines)


def build_prose(r, procs, site, footer, sign):
    paras = []
    for p in procs:
        v = r.i(4)
        acc, name, d = p["accession"], p["procedure"], p["procedure_date"]
        if v == 0:
            head = f"{acc}, {name}, performed {d} in {p['room']} by {p['op']}."
        elif v == 1:
            head = f"On {d} {p['op']} performed {name} (accession {acc}) in {p['room']}."
        elif v == 2:
            head = f"{name} ({acc}), {d}, {p['room']}, operator {p['op']}."
        else:
            head = f"{acc} {name} was done on {d} in {p['room']} ({p['sed']}, {p['con']}) by {p['op']}."
        fl = r.pick(["Fluoro time {f} min.", "Fluoroscopy time was {f} minutes.", "FT {f} min.",
                     "Total fluoro: {f} min."]).format(f=p["ft"])
        parts = r.shuffle([fl, p["tech"], p["dict"], p["post"]])
        paras.append(head + " " + " ".join(parts))
    out = []
    if r.i(2):
        out.append(r.pick(["Procedure log, {s}.", "{s} - end of day log."]).format(s=site))
    out.extend(paras)
    if footer:
        out.append(footer)
    if sign:
        out.append(sign)
    return r.pick(["\n\n", "\n"]).join(out)


def build_packet(r, procs, site, footer, sign):
    la = r.pick(["Accession", "Acc #", "ACC"])
    ln = r.pick(["Exam", "Procedure", "Proc"])
    ld = r.pick(["DOS", "Date", "Performed"])
    lf = r.pick(["Fluoro time", "FT", "Fluoroscopy time"])
    techdocs, dictdocs = [], []
    for k, p in enumerate(procs):
        hv = r.i(3)
        if hv == 0:
            h = f"{p['accession']} - technologist note"
        elif hv == 1:
            h = "--- TECH NOTE ---"
        else:
            h = f"[TECH NOTE {k + 1}]"
        body = r.shuffle([
            f"{la}: {p['accession']}",
            f"{ln}: {p['procedure']}",
            f"{ld}: {p['procedure_date']}",
            f"{lf}: {p['ft']} min",
            f"{p['room']}, {p['sed']}, {p['con']}",
        ])
        if hv == 0:
            body = [b for b in body]
        techdocs.append(h + "\n" + "\n".join(body) + "\n" + p["tech"] + "\n" + p["post"])
        dh = r.pick(["--- DICTATION ---", "[RADIOLOGIST DICTATION]", "Dictation line"])
        dictdocs.append(f"{dh}\nRe: {p['accession']} ({p['op']})\n{p['dict']}")
    docs = []
    if r.i(2):
        for a, b in zip(techdocs, dictdocs):
            docs.append(a)
            docs.append(b)
    else:
        docs = techdocs + dictdocs
    pre = [f"{site} packet"] if r.i(3) == 0 else []
    if footer:
        docs.append(footer)
    if sign:
        docs.append(sign)
    return "\n\n".join(pre + docs)


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        salt = 0
        while True:
            text, facts = gen_log(a.seed, i, salt)
            key = norm(text)
            if key not in seen:
                seen.add(key)
                break
            salt += 1
        row = {"id": f"d-s{a.seed}-t794-{i:02d}", "sample_no": 794, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
