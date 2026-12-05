import argparse
import hashlib
import json
import datetime
import sys

FIRST = ["Marisol", "Doran", "Tobias", "Ilse", "Kwame", "Priya", "Lucan", "Odalys", "Henrik", "Saoirse",
         "Mateo", "Yara", "Bram", "Noor", "Evander", "Liesel", "Tomasz", "Anwen", "Rafael", "Imani"]
LAST = ["Vance", "Quist", "Okonkwo", "Brandvold", "Fenwick", "Aldana", "Petrakis", "Lindgren", "Marchetti",
        "Ashworth", "Delacroix", "Nakashima", "Whitlock", "Ferreira", "Haldane", "Osei", "Strand", "Kowalczyk",
        "Thorne", "Abara", "Villanueva", "Rasmussen", "Cobb", "Iyer"]
CONCERNS = ["persistent low mood", "difficulty sleeping since a job change", "panic attacks at work",
            "grief after the death of a parent", "trouble concentrating at school",
            "intrusive memories after a car accident", "worry about everyday decisions",
            "conflict with a spouse", "loss of interest in hobbies", "anger outbursts at home",
            "social avoidance", "fear of flying", "recurring nightmares", "burnout from caregiving",
            "adjustment to retirement", "compulsive hand washing", "feeling numb since a divorce",
            "constant fatigue and irritability", "stress over exam performance", "difficulty leaving the house"]
INSTR = [("PHQ-9", 9, 3), ("GAD-7", 7, 3), ("BDI-II", 21, 3), ("PCL-5", 20, 4)]
CLINICS = ["Harbor Lane Counseling", "Westbrook Behavioral Health", "Pine Ridge Psychology Group",
           "Cedar Court Clinic", "Northgate Wellness Associates"]
CLINICIANS = ["Dr. A. Rennick", "Dr. M. Thackeray", "Dr. S. Lovell", "Dr. P. Oyelaran", "Dr. K. Brandt"]
REFS = ["primary care", "a school counselor", "the employee assistance program", "self-referral",
        "a community health center", "a hospital social worker"]
POOL = ["Informed Consent", "Release of Information", "Treatment Plan", "HIPAA Privacy Notice",
        "Intake Questionnaire", "Insurance Authorization", "Safety Plan", "Financial Agreement",
        "Telehealth Consent", "Referral Letter", "Records Request", "Fee Disclosure"]
CUES = {
    "complete": ["signed", "filed", "complete"],
    "pending": ["awaiting", "pending"],
    "missing": ["not on file", "missing"],
}
RISK_CUES = {
    "low": ["risk low", "low risk"],
    "moderate": ["risk moderate", "moderate risk"],
    "high": ["risk high", "high risk"],
}
DATE_LABELS = ["Report date", "Date of report", "Prepared", "Report prepared on"]
CONCERN_LABELS = ["presenting concern", "presenting concern", "chief complaint", "reason for visit"]


def H(seed, n, tag, mod):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(d[:12], 16) % mod


def build(seed, n):
    idx = seed * 10 + n

    def g(tag, m):
        return H(seed, n, tag, m)

    name = FIRST[g("fn", len(FIRST))] + " " + LAST[g("ln", len(LAST))]
    concern = CONCERNS[g("cn", len(CONCERNS))]
    risk = ["low", "moderate", "high"][idx % 3]
    risk_cue = RISK_CUES[risk][g("rc", 2)]
    sessions = 1 + g("sc", 12)
    inst, ni, mi = INSTR[g("in", len(INSTR))]
    score = g("score", ni * mi + 1)
    items = [0] * ni
    rem = score
    c = 0
    while rem > 0:
        if c < 400:
            pos = g(f"it{c}", ni)
        else:
            pos = 0
            while items[pos] >= mi:
                pos += 1
        if items[pos] < mi:
            items[pos] += 1
            rem -= 1
        c += 1
    base = datetime.date(2024, 1, 15)
    report = base + datetime.timedelta(days=g("d", 1400))
    intake = report - datetime.timedelta(days=7 * sessions + 3 + g("gap", 10))
    sdates = [str(intake + datetime.timedelta(days=7 * k)) for k in range(1, sessions + 1)]
    mins = [45, 50, 53][g("mins", 3)]
    rate = [95, 120, 150, 185, 210, 240][g("rate", 6)]
    commas = g("commas", 2) == 0

    def money(x):
        return f"${x:,}" if commas else f"${x}"

    intake_fee = rate + 40
    total = intake_fee + rate * sessions
    caseno = 10000 + g("case", 80000)
    clinic = CLINICS[g("cl", len(CLINICS))]
    clin = CLINICIANS[g("cr", len(CLINICIANS))]
    ref = REFS[g("rf", len(REFS))]
    dl = DATE_LABELS[g("dl", len(DATE_LABELS))]
    cl = CONCERN_LABELS[g("cl2", len(CONCERN_LABELS))]
    rd = str(report)
    idt = str(intake)
    sw = "session" if sessions == 1 else "sessions"

    k = 3 + g("k", 4)
    order = sorted(range(len(POOL)), key=lambda i: H(seed, n, f"f{i}", 10 ** 6))[:k]
    forms = []
    for i in order:
        st = ["complete", "pending", "missing"][g(f"st{i}", 3)]
        cue = CUES[st][g(f"sq{i}", len(CUES[st]))]
        upd = str(intake + datetime.timedelta(days=g(f"up{i}", 7 * sessions + 1)))
        forms.append({"form_name": POOL[i], "status": st, "_cue": cue, "_upd": upd})

    sp = [f"Sessions logged: {sessions}", f"{sessions} {sw} on the log", f"Session count: {sessions}",
          f"No. of sessions held: {sessions}", f"Sess. logged = {sessions}"][g("sp", 5)]
    rng = f" (possible range 0 to {ni * mi})" if g("rg", 2) == 0 else ""
    scp = [f"{inst} total score: {score}{rng}", f"Total on the {inst}: {score}{rng}",
           f"{inst} total = {score}{rng}", f"Intake measure {inst}, summed total {score}{rng}"][g("scp", 4)]
    itemstr = "Item scores: " + ", ".join(str(x) for x in items)
    show_items = g("si", 2) == 0
    rp = [f"Risk screen outcome: {risk_cue}.", f"Clinician rating at this review: {risk_cue}.",
          f"Safety screen result - {risk_cue}.", f"The suicide and safety screen came back {risk_cue}."][g("rp", 4)]
    layout = (idx // 3) % 3
    name_first = g("nf", 2) == 0
    sep = [": ", " - "][g("sep", 2)]

    if layout == 0:
        head = f"{clinic} | case file extract"
        parts = [f"Case no. {caseno}", f"Clinician: {clin}", f"{dl}: {rd}"]
        if name_first:
            idline = f"{name} | " + " | ".join(parts)
            lines = [idline, head]
        else:
            idline = f"Client name: {name} | " + " | ".join(parts)
            lines = [head, idline]
        lines.append(f"Intake note ({idt}) - {cl}: \"{concern}\". Referred by {ref}.")
        lines.append(scp)
        if show_items:
            lines.append(itemstr)
        lines.append(rp)
        lines.append("Sess | Date | Min | CPT | Fee")
        lines.append(f"I | {idt} | 60 | 90791 | {money(intake_fee)}")
        for kk in range(sessions):
            lines.append(f"{kk + 1} | {sdates[kk]} | {mins} | 90837 | {money(rate)}")
        lines.append(sp)
        lines.append(f"Billed to date: {money(total)}")
        lines.append("Form | Status | Updated")
        for f in forms:
            u = f["_upd"] if f["status"] != "missing" else "none"
            lines.append(f"{f['form_name']} | {f['_cue']} | {u}")
        text = "\n".join(lines)
    elif layout == 1:
        if name_first:
            p1 = (f"{name} first came to {clinic} on {idt}, referred by {ref}. At intake the {cl} was "
                  f"recorded as \"{concern}\" (case {caseno}).")
        else:
            p1 = (f"At {clinic}, the file for {name} (case {caseno}) opens with an intake on {idt}, referred by "
                  f"{ref}; the {cl} was recorded as \"{concern}\".")
        p2 = f"{clin} scored the intake measure. {scp}."
        if show_items:
            p2 += f" {itemstr}."
        p3 = rp
        last = sdates[-1]
        p4 = f"{sp}; the most recent visit was on {last}. The ledger shows {money(total)} billed to date at {money(rate)} per session."
        p5 = [f"This report is dated {rd}.", f"{dl} {rd}.", f"The report date is {rd}."][g("rps", 3)]
        chk = "; ".join(f"{f['form_name']}{sep}{f['_cue']}" for f in forms)
        p6 = f"Paperwork checklist, in file order -> {chk}."
        text = " ".join([p1, p2, p3, p4, p5, p6])
    else:
        docs = []
        if name_first:
            intake_doc = (f"{name} - intake note, seen {idt}\n{cl.capitalize()}: \"{concern}\"\n"
                          f"Referral source: {ref}\nCase no. {caseno}")
        else:
            intake_doc = (f"INTAKE NOTE\nClient name: {name}\nDate seen: {idt}\n{cl.capitalize()}: \"{concern}\"\n"
                          f"Referral source: {ref}\nCase no. {caseno}")
        sheet = f"ASSESSMENT SCORE SHEET\nScored by {clin}\n" + (itemstr + "\n" if show_items else "") + scp
        slog = "SESSION LOG\n" + "\n".join(f"S{kk + 1}: {sdates[kk]}, {mins} min" for kk in range(sessions)) + "\n" + sp
        memo = f"CLINICIAN MEMO\nFrom: {clin} at {clinic}\n{rp}\n{dl}: {rd}"
        bill = (f"BILLING SLIP\nCPT 90791 intake {money(intake_fee)}\nCPT 90837 at {money(rate)} per session\n"
                f"Total billed: {money(total)}")
        chk = "DOCUMENT CHECKLIST\n" + "\n".join(f"{i + 1}. {f['form_name']}{sep}{f['_cue']}" for i, f in enumerate(forms))
        rest = [sheet, slog, memo, bill, chk]
        rest = [d for _, d in sorted(enumerate(rest), key=lambda t: H(seed, n, f"doc{t[0]}", 10 ** 6))]
        if name_first:
            docs = [intake_doc] + rest
        else:
            docs = rest[:1] + [intake_doc] + rest[1:]
            if g("dd", 2) == 0:
                docs = [intake_doc] + rest
        text = "\n\n---\n\n".join(docs)

    facts = {
        "client_name": name,
        "report_date": rd,
        "presenting_concern": concern,
        "assessment_score": score,
        "risk_level": risk,
        "session_count": sessions,
        "forms": [{"form_name": f["form_name"], "status": f["status"]} for f in forms],
    }
    return {"id": f"d-s{seed}-t571-{n:02d}", "sample_no": 571, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = build(a.seed, n)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row["input"] += f"\nFile ref {a.seed}{n}"
        seen.add(key)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
