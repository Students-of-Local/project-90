import argparse
import hashlib
import json
import datetime

FIRST = ["Mara", "Teo", "Lena", "Omar", "Priya", "Jonas", "Ada", "Felix", "Noor", "Ivy",
         "Caleb", "Rosa", "Mateo", "Hana", "Leif", "Sana", "Tobin", "Elsie", "Davi", "Wren"]
LAST = ["Velden", "Okafor", "Brandt", "Castellan", "Idowu", "Marlow", "Quist", "Tamura", "Lindqvist",
        "Haddad", "Penrose", "Ruiz", "Sorensen", "Whitlock", "Anand", "Doyle", "Ferrante", "Kowal", "Nakamura", "Ostrov"]
STAFF = ["Ms. Alder", "Mr. Beckett", "Ms. Chowdhury", "Mr. Delacroix", "Ms. Eriksen", "Mr. Fairweather",
         "Ms. Gallo", "Mr. Hosseini"]
PREFIX = ["PS-", "PK-", "SE-", "EC-"]
PROGRAMS = ["the Room 4 preschool special education class", "the Sunrise Early Learning self-contained preschool room",
            "the Maple Street integrated preschool program", "the district early childhood special education classroom"]
SERVICES = ["speech-language therapy", "occupational therapy", "specialized instruction", "physical therapy"]
PROVIDERS = ["SLP", "OT", "SpEd teacher", "PT"]
TITLES = ["Student Record Audit Sheet", "Preschool Special Education File Review", "Records Compliance Worksheet",
          "Early Childhood SPED Record Check"]

IEP_CUES = {"present": ["iep date on file", "iep dated"], "absent": ["no iep date", "iep date missing"]}
SIG_CUES = {"present": ["signed by parent", "parent signature on file"], "absent": ["unsigned", "no parent signature"]}
EV_CUES = {"present": ["evaluation report on file"], "absent": ["no evaluation report"]}

REQ_LABELS = ["Required service minutes per week", "Weekly minutes required by the IEP", "Mandated mins/wk",
              "IEP service frequency (minutes per week)"]
TOT_LABELS = ["Total minutes logged", "Logged total, sum of all entries", "Minutes delivered so far",
              "Running total of service minutes"]
REQ_OPTS = [30, 45, 60, 75, 90, 120, 150, 180, 240, 300]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(lst, seed, n, tag):
    return lst[H(seed, n, tag) % len(lst)]


def build(seed, i):
    n = i
    name = pick(FIRST, seed, n, "f") + " " + pick(LAST, seed, n, "l")
    sid = pick(PREFIX, seed, n, "p") + str(10000 + H(seed, n, "id") % 90000)
    ref = f"R{seed}{i:02d}-{100 + H(seed, n, 'ref') % 900}"
    states = {}
    for tag in ("iep", "sig", "ev"):
        states[tag] = "present" if H(seed, n, tag) % 3 != 0 else "absent"
    if i % 5 == 0:
        states = {"iep": "present", "sig": "present", "ev": "present"}
    if i % 7 == 3:
        states = {"iep": "absent", "sig": "absent", "ev": "absent"}
    req = pick(REQ_OPTS, seed, n, "req")
    w = 2 + H(seed, n, "w") % 5
    scen = H(seed, n, "scen") % 4
    start = datetime.date(2024, 9, 2) + datetime.timedelta(days=7 * (H(seed, n, "st") % 10))
    usfmt = H(seed, n, "df") % 2 == 0

    def fd(d):
        return d.strftime("%m/%d/%Y") if usfmt else d.isoformat()

    entries = []
    skip = (1 + H(seed, n, "skip") % (w - 1)) if (scen == 3 and w > 2) else -1
    for j in range(w):
        if j == skip:
            continue
        target = req
        if scen == 1 and H(seed, n, f"sh{j}") % 3 == 0:
            target = max(15, req - 30)
        if scen == 2 and H(seed, n, f"ov{j}") % 2 == 0:
            target = req + 15
        s = 1 + H(seed, n, f"s{j}") % 3
        base = (target // s // 5) * 5
        parts = [base] * (s - 1) + [target - base * (s - 1)]
        days = [0, 2, 4][:s]
        for d, m in zip(days, parts):
            entries.append((start + datetime.timedelta(days=7 * j + d), m))
    tot = sum(m for _, m in entries)
    tot_str = f"{tot:,}" if (tot >= 1000 and H(seed, n, "comma") % 2 == 0) else str(tot)

    iepdate = start - datetime.timedelta(days=30 + H(seed, n, "iepd") % 200)
    iep_cue = pick(IEP_CUES[states["iep"]], seed, n, "ic")
    if iep_cue == "iep dated":
        iep_cue = f"iep dated {fd(iepdate)}"
    sig_cue = pick(SIG_CUES[states["sig"]], seed, n, "sc")
    ev_cue = pick(EV_CUES[states["ev"]], seed, n, "ec")
    req_label = pick(REQ_LABELS, seed, n, "rl")
    tot_label = pick(TOT_LABELS, seed, n, "tl")
    program = pick(PROGRAMS, seed, n, "pg")
    svc = pick(SERVICES, seed, n, "sv")
    prov = pick(PROVIDERS, seed, n, "pv")
    staff = pick(STAFF, seed, n, "stf")
    title = pick(TITLES, seed, n, "ti")
    start_name = H(seed, n, "sn") % 2 == 0
    layout = (i + seed) % 3
    review = fd(start + datetime.timedelta(days=7 * w + 3))

    if layout == 0:
        L = []
        if start_name:
            L.append(f"{name} - {title} (ref {ref})")
            L.append(f"Student ID: {sid} | Placement: {program} | Teacher: {staff}")
        else:
            L.append(f"{title} (ref {ref})")
            if H(seed, n, "ord") % 2 == 0:
                L.append(f"Student: {name} | Student ID: {sid} | Teacher: {staff}")
            else:
                L.append(f"Student ID: {sid} | Student: {name} | Placement: {program}")
        L.append(f"Review date: {review}")
        L.append("District rule: each file needs an IEP date, a parent signature and an evaluation report; "
                 "logged service minutes must meet the IEP requirement.")
        L.append("| Record | Finding |")
        L.append(f"| IEP | {iep_cue} |")
        L.append(f"| Consent page | {sig_cue} |")
        L.append(f"| Evaluation | {ev_cue} |")
        L.append(f"Service: {svc} | {req_label}: {req}")
        L.append("| Date | Provider | Minutes |")
        for d, m in entries:
            L.append(f"| {fd(d)} | {prov} | {m} |")
        L.append(f"{tot_label}: {tot_str}")
        text = "\n".join(L)
    elif layout == 1:
        if start_name:
            a = f"{name} (student ID {sid}) is enrolled in {program}. "
        else:
            a = f"This audit covers the file of {name}, student ID {sid}, placed in {program}. "
        b = (f"File reference {ref}, reviewed on {review} with {staff}. The district rule is that each file needs an "
             f"IEP date, a parent signature and an evaluation report, and that logged service minutes meet the IEP "
             f"requirement. Going through the folder, the reviewer wrote: {iep_cue}, {sig_cue}, {ev_cue}. ")
        mins = ", ".join(str(m) for _, m in entries)
        c = (f"The IEP calls for {req} minutes of {svc} each week. Over a {w}-week period the {prov} log shows "
             f"sessions of {mins} minutes, and the log footer gives a total of {tot_str} minutes delivered.")
        text = a + b + c
    else:
        L = [f"=== Packet {ref} ==="]
        L.append("[Doc 1: Face sheet]")
        if start_name:
            L.append(f"{name} is the student named on this sheet. Student number {sid}. Class: {program}.")
        else:
            L.append(f"Student number {sid}. Name on enrollment form: {name}. Class: {program}.")
        L.append(f"[Doc 2: Front office checklist, completed {review}]")
        L.append("Rule: IEP date, parent signature and evaluation report are all required in the file.")
        L.append(f"Item 1 - {iep_cue}")
        L.append(f"Item 2 - {sig_cue}")
        L.append(f"Item 3 - {ev_cue}")
        L.append("[Doc 3: IEP service page]")
        L.append(f"{svc.capitalize()} with {staff}. {req_label}: {req}")
        L.append("[Doc 4: Provider log]")
        for d, m in entries:
            L.append(f"{fd(d)} {prov} session, {m} min")
        L.append(f"{tot_label}: {tot_str}")
        text = "\n".join(L)

    facts = {
        "student": {"student_id": sid, "name": name},
        "required_items": {"iep_date": states["iep"], "parent_signature": states["sig"],
                           "evaluation_report": states["ev"]},
        "service_minutes": {"required_per_week": req, "logged_total": tot},
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        text, facts = build(a.seed, i)
        key = " ".join(text.lower().split())
        k = 0
        while key in seen:
            k += 1
            text = text + f"\nNote {k}"
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t699-{i:02d}", "sample_no": 699, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
