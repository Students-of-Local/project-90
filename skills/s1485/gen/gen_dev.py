import argparse
import hashlib
import json
import datetime

TOPICS = ["qualification", "operating_rule", "training", "testing"]
ELEM = {
    "qualification": ("qualification_guidelines", "qualification guidelines"),
    "operating_rule": ("operating_rules", "operating rules"),
    "training": ("training_program", "training program"),
    "testing": ("testing_program", "testing program"),
}
TOPIC_CUES = {
    "qualification": ["qualification", "qualify", "qualified status"],
    "operating_rule": ["operating rule", "rule"],
    "training": ["training", "trained staff", "course"],
    "testing": ["testing", "test", "examination"],
}

# (subject, regulation template, program template, kind, N choices, delta)
RULES = {
    "qualification": [
        ("operator recertification interval", "Certification must be renewed at least every {N} months; this is the maximum interval.", "Certification is renewed every {V} months.", "max", [24, 36, 48], 6),
        ("supervised hours before solo duty", "Employees must log no fewer than {N} supervised hours before solo duty.", "Employees log {V} supervised hours before solo duty.", "min", [40, 60, 80, 120], 20),
        ("medical fitness recheck", "Medical fitness must be re-checked at least every {N} years, a hard cap.", "Medical fitness is re-checked every {V} years.", "max", [2, 3, 4], 1),
        ("prior service for conductor candidates", "Candidates need at least {N} months of prior service.", "Candidates need {V} months of prior service.", "min", [6, 12, 18, 24], 3),
        ("driver record review", "Driver records must be reviewed within {N} days of hire, the limit.", "Driver records are reviewed within {V} days of hire.", "max", [15, 30, 45], 10),
    ],
    "operating_rule": [
        ("job briefing log retention", "Job briefing logs must be kept for at least {N} days.", "Job briefing logs are kept {V} days.", "min", [30, 90, 180, 365], 10),
        ("yard speed", "Speed within yard limits may not exceed {N} mph, the posted ceiling.", "Yard speed is capped at {V} mph.", "max", [10, 15, 20], 5),
        ("rest between duty periods", "At least {N} consecutive hours off duty must follow each duty period.", "Crews receive {V} consecutive hours off duty after each duty period.", "min", [8, 10, 12], 2),
        ("maximum duty period", "A duty period may not exceed {N} hours.", "The duty period limit is {V} hours.", "max", [12, 14, 16], 2),
        ("fatigue report response", "Supervisors must respond to a fatigue report within {N} hours at most.", "Supervisors respond to fatigue reports within {V} hours.", "max", [2, 4, 6], 2),
    ],
    "training": [
        ("initial classroom hours", "Initial classroom instruction must total at least {N} hours.", "Initial classroom instruction totals {V} hours.", "min", [16, 24, 40, 80], 8),
        ("refresher interval", "Refresher instruction must occur at least every {N} months, the maximum gap.", "Refresher instruction occurs every {V} months.", "max", [12, 24, 36], 6),
        ("on-the-job hours", "On-the-job instruction must run at least {N} hours.", "On-the-job instruction runs {V} hours.", "min", [40, 80, 120], 20),
        ("hazardous materials awareness", "Hazardous materials instruction must be completed within {N} days of hire, the cap.", "Hazardous materials instruction is completed within {V} days of hire.", "max", [30, 60, 90], 15),
        ("instructor experience", "Instructors need at least {N} years of field experience.", "Instructors need {V} years of field experience.", "min", [2, 3, 5], 1),
    ],
    "testing": [
        ("written passing score", "The written passing score must be at least {N} percent.", "The written passing score is set at {V} percent.", "min", [70, 80, 85], 10),
        ("random drug screening rate", "At least {N} percent of employees must be selected for random screening each year.", "The annual random selection rate is {V} percent.", "min", [10, 25, 50], 5),
        ("re-attempt window", "A re-attempt after a failed result must be offered within {N} days at the latest.", "Re-attempts are offered within {V} days.", "max", [14, 30, 60], 7),
        ("practical skills check frequency", "A practical skills check must occur at least every {N} months, the maximum gap.", "Practical skills checks occur every {V} months.", "max", [12, 24, 36], 6),
        ("records retention", "Records must be retained for at least {N} years.", "Records are retained for {V} years.", "min", [2, 3, 5], 1),
    ],
}

SCOPES = ["new hires", "main-line crews", "day-shift employees", "one terminal", "the northern division", "full-time staff"]
PPREF = ["Harbor", "Ridgeline", "Copperleaf", "Summit", "Lakeshore", "Prairie", "Cascade", "Bayview", "Ironwood", "Meridian", "Tidewater", "Granite"]
PMODE = ["Freight Rail", "Transit", "Motor Carrier", "Intermodal", "Barge", "Passenger Rail"]
PDOC = ["Crew Standards Manual", "Operations Compliance Handbook", "Employee Safety Program", "Workforce Standards Manual", "Safety Management Plan", "Crew Safety Handbook"]
CPREF = ["Northline", "Redfern", "Altamont", "Kestrel", "Brightwater", "Oakridge", "Falcon Ridge", "Stonebridge", "Larchmont", "Eastgate"]
CMODE = ["Rail", "Motor Lines", "Transit", "Bus Lines", "Barge Co", "Freight Lines"]
INSPECTORS = ["M. Alvarez", "T. Okoye", "J. Lindqvist", "R. Banerjee", "S. Whitcomb", "D. Marchetti"]


def hv(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def build(seed, n):
    R = lambda tag, k: hv(seed, n, tag) % k
    c = {}
    c["progname"] = f"{PPREF[R('pp', len(PPREF))]} {PMODE[R('pm', len(PMODE))]} {PDOC[R('pd', len(PDOC))]}"
    c["carrier"] = f"{CPREF[R('cp', len(CPREF))]} {CMODE[R('cm', len(CMODE))]}"
    suffix = [", Inc.", ", LLC", ""][R("suf", 3)]
    c["carrierfull"] = c["carrier"] + suffix
    rv = R("rev", 3)
    if rv == 0:
        rev = f"Rev. {1 + R('rk', 9)}"
    elif rv == 1:
        rev = "Revision " + "ABCDEFGH"[R("rk", 8)]
    else:
        rev = f"v{1 + R('rk', 4)}.{R('rm', 10)}"
    c["progfull"] = f"{c['progname']} {rev}"
    d = datetime.date(2023, 1, 1) + datetime.timedelta(days=R("date", 900))
    c["date"] = [d.isoformat(), d.strftime("%d %b %Y"), d.strftime("%B %d, %Y")][R("datef", 3)]
    c["audit"] = f"AUD-{seed}{n:02d}-{100 + R('aud', 900)}"
    roster = 300 + R("roster", 29000)
    c["roster"] = f"{roster:,}" if R("comma", 2) else str(roster)
    c["insp"] = INSPECTORS[R("insp", len(INSPECTORS))]
    c["secw"] = ["Sec.", "Section", "\u00a7"][R("secw", 3)]
    nreq = 2 + R("nreq", 5)
    style = R("idstyle", 2)
    t0 = R("t0", 4)
    r1 = R("r1", 5)
    used = set()
    reqs = []
    for j in range(nreq):
        topic = TOPICS[(t0 + j) % 4]
        rule = RULES[topic][(r1 + j // 4) % 5]
        subject, regt, progt, kind, Ns, dl = rule
        N = Ns[R(f"N{j}", len(Ns))]
        roll = R(f"cov{j}", 20)
        cov = "present" if roll < 9 else ("absent" if roll < 14 else "partial")
        if cov == "present":
            meets = "yes" if R(f"m{j}", 10) < 6 else "no"
        else:
            meets = "no"
        okflag = R(f"ok{j}", 3)
        if kind == "min":
            okV = N + dl if okflag == 1 else N
            badV = N - dl
        else:
            okV = N - dl if (okflag == 1 and N - dl > 0) else N
            badV = N + dl
        if cov == "present":
            V = okV if meets == "yes" else badV
        elif cov == "partial":
            V = okV if R(f"pv{j}", 2) else badV
        else:
            V = None
        while True:
            if style == 0:
                rid = f"R-{1 + R(f'ra{j}', 9)}.{1 + R(f'rb{j}', 9)}"
                if rid in used:
                    rid = f"R-{1 + R(f'rc{j}', 9)}.{1 + j}"
            else:
                part = [213, 214, 217, 218, 219, 240, 242, 391, 392, 395, 396][R(f"rp{j}", 11)]
                rid = f"49 CFR {part}.{100 + R(f'rs{j}', 400)}"
            if rid not in used:
                break
            rid = rid + "0" if False else rid
            used.add(rid + "x")
            rid = f"R-{10 + j}.{R(f'rz{j}', 9) + 1}"
            if rid not in used:
                break
        used.add(rid)
        cue = TOPIC_CUES[topic][R(f"tc{j}", len(TOPIC_CUES[topic]))]
        elem_key, elem_ph = ELEM[topic]
        if cov == "absent":
            elem_key, elem_ph = "absent", "absent"
            prog = "No matching provision was located."
        else:
            prog = progt.format(V=V)
        scope = SCOPES[R(f"sc{j}", len(SCOPES))]
        covw = R(f"cw{j}", 2)
        mw = R(f"mw{j}", 2)
        reqs.append({
            "rid": rid, "topic": topic, "cov": cov, "elem": elem_key, "elem_ph": elem_ph,
            "meets": meets, "cue": cue, "subject": subject, "reg": regt.format(N=N),
            "prog": prog, "scope": scope, "covw": covw, "mw": mw,
            "sec": f"{c['secw']} {1 + R(f's1{j}', 12)}.{1 + R(f's2{j}', 9)}",
        })
    c["reqs"] = reqs
    c["R"] = R
    return c


def cov_cell(r):
    if r["cov"] == "present":
        return ["present", "addressed"][r["covw"]]
    if r["cov"] == "absent":
        return ["missing", "not covered"][r["covw"]]
    return "partially (" + r["scope"] + ")" if r["covw"] == 0 else "limited to " + r["scope"]


def cov_sent(r):
    if r["cov"] == "present":
        return "the topic is " + ["present", "addressed"][r["covw"]]
    if r["cov"] == "absent":
        return "the topic is " + ["missing", "not covered"][r["covw"]]
    if r["covw"] == 0:
        return "the topic is handled only partially (" + r["scope"] + ")"
    return "coverage is limited to " + r["scope"]


def meets_cell(r):
    if r["meets"] == "yes":
        return ["meets", "conforms"][r["mw"]]
    return ["does not meet", "falls short"][r["mw"]]


def meets_pred(r):
    if r["meets"] == "yes":
        return ["meets", "conforms to"][r["mw"]]
    return ["does not meet", "falls short of"][r["mw"]]


def where(r):
    if r["elem"] == "absent":
        return "program element: absent (no matching section located)"
    return f"the {r['elem_ph']}, {r['sec']}"


def roster_line(c):
    if c["R"]("rl", 2):
        return f"HC (headcount): {c['roster']}"
    return f"Roster: {c['roster']} employees on the payroll"


def layout_a(c):
    R = c["R"]
    labels = {
        "cite": ["Cite", "Req ID", "Section", "Citation"],
        "area": ["Area", "Subject", "Topic"],
        "reg": ["Regulation requires", "Standard text", "Requirement"],
        "elem": ["Program element", "Where in program", "Carrier document"],
        "prog": ["Program says", "Carrier text", "Excerpt"],
        "cov": ["Coverage", "Status of topic", "Treatment"],
        "meets": ["Standard check", "Finding", "Result vs standard"],
    }
    keys = sorted(labels, key=lambda k: hv(0, 0, "x") * 0 + R("col" + k, 1000))
    head = " | ".join(labels[k][R("lab" + k, len(labels[k]))] for k in keys)
    rows = []
    for r in c["reqs"]:
        cells = {
            "cite": r["rid"],
            "area": f"{r['subject']} ({r['cue']})",
            "reg": r["reg"],
            "elem": "absent" if r["elem"] == "absent" else f"{r['elem_ph']} {r['sec']}",
            "prog": r["prog"],
            "cov": cov_cell(r),
            "meets": meets_cell(r),
        }
        rows.append(" | ".join(cells[k] for k in keys))
    if R("nf", 2):
        intro = [f"{c['progfull']} - requirement crosswalk", f"Carrier: {c['carrierfull']}", f"Audit ref {c['audit']}, dated {c['date']}"]
    else:
        intro = ["Carrier compliance audit worksheet", f"Audit ref {c['audit']}   Date {c['date']}", f"Carrier: {c['carrierfull']}", f"Program under review: {c['progfull']}"]
    intro.append(roster_line(c))
    tail = f"Inspector: {c['insp']}. Findings above go to the audit file once signed."
    return "\n".join(intro) + "\n\n" + head + "\n" + "\n".join(rows) + "\n\n" + tail


def layout_b(c):
    R = c["R"]
    if R("nf", 2):
        intro = f"{c['progfull']} was reviewed for {c['carrierfull']} on {c['date']} under {c['audit']}. The carrier reports {c['roster']} employees on its roster, and inspector {c['insp']} compared each regulation requirement below with the program text."
    else:
        intro = f"On {c['date']}, inspector {c['insp']} opened audit {c['audit']} for {c['carrierfull']}, which has {c['roster']} employees. The program under review is {c['progfull']}, and each regulation requirement was compared with what the program actually says."
    paras = []
    for i, r in enumerate(c["reqs"]):
        if R(f"pt{i}", 2) == 0:
            p = (f"{r['rid']} - {r['subject']} (topic: {r['cue']}). The regulation states: {r['reg']} "
                 f"In the carrier's documents this is found at {where(r)}. {r['prog']} "
                 f"Review result: {cov_sent(r)}; the program {meets_pred(r)} the standard.")
        else:
            p = (f"Item {r['rid']} ({r['subject']}; topic: {r['cue']}). Required by regulation: {r['reg']} "
                 f"Program check: {where(r)}. {r['prog']} "
                 f"Finding notes: {cov_sent(r)}, and the program {meets_pred(r)} the requirement.")
        paras.append(p)
    return intro + "\n\n" + "\n\n".join(paras) + f"\n\nNext scheduled audit follows in {6 + R('nx', 18)} months."


def layout_c(c):
    R = c["R"]
    d1 = ["=== DOCUMENT 1: Audit assignment ===",
          f"Audit {c['audit']} dated {c['date']}; inspector {c['insp']}.",
          f"Carrier: {c['carrierfull']} ({roster_line(c)}).",
          f"Program submitted: {c['progfull']}.",
          "Task: compare each regulation item with the carrier program excerpt and record findings."]
    d2 = ["=== DOCUMENT 2: Regulation excerpt ==="]
    for r in c["reqs"]:
        d2.append(f"{r['rid']} | topic: {r['cue']} | {r['subject']}: {r['reg']}")
    d3 = ["=== DOCUMENT 3: Carrier program excerpt ==="]
    for r in c["reqs"]:
        if r["elem"] == "absent":
            d3.append(f"Cross-ref {r['rid']}: no matching section located; program element absent.")
        else:
            d3.append(f"{r['sec']}, {r['elem_ph']} (cross-ref {r['rid']}): {r['prog']}")
    d4 = ["=== DOCUMENT 4: Inspector field notes ==="]
    for r in c["reqs"]:
        d4.append(f"{r['rid']}: {cov_sent(r)}; the program {meets_pred(r)} the standard.")
    docs = [d1, d2, d3, d4]
    return "\n\n".join("\n".join(d) for d in docs)


def make_row(seed, n, seen):
    c = build(seed, n)
    lay = (n + seed) % 3
    text = [layout_a, layout_b, layout_c][lay](c)
    key = " ".join(text.lower().split())
    if key in seen:
        text += f"\nControl no. {seed}{n}"
    seen.add(" ".join(text.lower().split()))
    facts = {
        "program": {"name": c["progname"], "carrier": c["carrier"]},
        "requirements": [
            {"requirement_id": r["rid"], "topic": r["topic"], "program_coverage": r["cov"],
             "program_element": r["elem"], "meets_standard": r["meets"]}
            for r in c["reqs"]
        ],
    }
    return {"id": f"d-s{seed}-t1485-{n:02d}", "sample_no": 1485, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        print(json.dumps(make_row(a.seed, n, seen)))


if __name__ == "__main__":
    main()
