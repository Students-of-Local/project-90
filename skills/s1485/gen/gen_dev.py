import argparse
import datetime
import hashlib
import json

BANNED = ["meet", "compli", "satisf", "fail", "omit", "missing", "operating rules",
          "operating procedures", "qualification guidelines", "qualification standards",
          "training program", "testing program", "training and testing"]

OR_POOL = [
    ("Crew members must be on duty no more than 12 consecutive hours",
     "Rule book limits any tour of duty to 12 consecutive hours",
     "Rule book allows tours of duty up to 16 hours when freight is delayed"),
    ("Radio communications must be repeated back to the dispatcher",
     "Employees repeat every dispatcher radio message back word for word",
     "Repeat-back is optional when the line is clear"),
    ("Employees must stop and report any defective brake equipment",
     "Any defective brake equipment is tagged and reported before movement",
     "Crews may continue to the next terminal with defective brake equipment"),
    ("Alcohol and drug use is prohibited while on duty",
     "Use of alcohol or controlled substances while on duty is prohibited",
     "Alcohol is prohibited only during the first four hours of a shift"),
    ("Handbrakes must be tested before a train is left unattended",
     "Handbrake effectiveness is tested and logged before any unattended standing",
     "Handbrake tests are left to the conductor's judgment"),
    ("Speed restrictions must be announced to the whole crew before departure",
     "A job briefing covers all speed restrictions before departure",
     "Speed restrictions are posted in the yard office only"),
    ("Employees must wear high-visibility vests when working near moving equipment",
     "High-visibility vests are required within 25 feet of moving equipment",
     "Vests are suggested but not required in yard areas"),
    ("Fatigue reports must be accepted without penalty",
     "Employees may report fatigue and are removed from duty without discipline",
     "Employees reporting fatigue receive an attendance point"),
    ("Roadway workers must be given a job briefing before entering the track",
     "A documented job briefing is given to every roadway worker before track entry",
     "Roadway workers are briefed only when the foreman is on site"),
    ("Vehicle pre-trip inspections must be recorded each day",
     "Drivers complete and sign a pre-trip inspection report each day",
     "Pre-trip inspections are recorded only when a defect is found"),
    ("Hours of service records must be retained for six months",
     "Hours of service records are kept for six months",
     "Hours of service records are discarded after 30 days"),
    ("Accidents must be reported to the safety office within 24 hours",
     "Every accident is reported to the safety office within 24 hours",
     "Accidents are reported to the safety office at the end of the month"),
]

QG_POOL = [
    ("Drivers must hold a valid commercial driver's license for the vehicle class",
     "Applicants must show a current commercial driver's license in the correct class",
     "A regular driver's license is accepted for all vehicle classes"),
    ("Drivers must pass a medical examination at least every 24 months",
     "A medical examiner's certificate is required every 24 months",
     "Medical examinations are required every 5 years"),
    ("Applicants must be at least 21 years old for interstate operation",
     "Interstate drivers must be 21 years of age or older",
     "Interstate drivers must be 18 years of age or older"),
    ("Prior employer safety performance history must be requested",
     "Safety performance history is requested from all employers of the previous 3 years",
     "Prior employer history is requested only when an applicant volunteers it"),
    ("Applicants must read and speak English well enough to understand traffic signs",
     "Applicants are tested for English proficiency at hire",
     "English proficiency is assumed from the application form"),
    ("A pre-employment drug test must be negative before safety-sensitive duty",
     "Safety-sensitive duty starts only after a negative pre-employment drug result",
     "New hires may drive while the drug test result is pending"),
    ("A motor vehicle record check must be made every year",
     "A motor vehicle record is pulled for each driver every year",
     "Motor vehicle records are pulled at hire only"),
    ("Conductors must be recertified every 36 months",
     "Conductor certification is renewed every 36 months",
     "Conductor certification never expires once issued"),
    ("Personnel files must be kept for the length of employment plus 3 years",
     "Personnel files are kept for the length of employment plus 3 years",
     "Personnel files are purged when an employee resigns"),
    ("Employees must demonstrate knowledge of the physical characteristics of their territory",
     "Each employee completes a territory familiarization check before assignment",
     "Territory knowledge is gained informally on the job"),
    ("Eyesight and hearing must be tested before certification",
     "Vision and hearing screens are completed before certification is issued",
     "Vision and hearing screens are optional for experienced hires"),
    ("Employees returning after a long absence must be re-evaluated",
     "Anyone absent for more than 12 months is re-evaluated before returning to duty",
     "Returning employees resume duty on their previous certification"),
]

TT_POOL = [
    ("Annual written test on rulebook",
     "A written rulebook test is administered each calendar year",
     "The written rulebook test is given once at hire"),
    ("Refresher training after any rule violation",
     "Refresher training is assigned after every rule violation",
     "Refresher training is scheduled only at the supervisor's discretion"),
    ("Newly hired employees must complete classroom instruction before solo duty",
     "New hires complete 40 hours of classroom instruction before solo duty",
     "New hires start solo duty after a one-day orientation"),
    ("Practical skills tests must be observed by a qualified supervising officer",
     "A supervising officer observes and signs every practical skills test",
     "Practical skills are self-certified by the employee"),
    ("Employees who do not pass an examination must be retrained and retested",
     "Employees who do not pass are retrained and retested before returning to duty",
     "Employees who do not pass may return to duty and retest next year"),
    ("Training records must be kept for each employee",
     "A training record is maintained for every employee and kept 3 years",
     "Training records are kept only for supervisors"),
    ("Instructors must hold a current instructor certification",
     "Instructors hold a current instructor certification",
     "Any senior employee may teach without certification"),
    ("Hazardous materials training must be repeated every 3 years",
     "Hazardous materials training is repeated every 3 years",
     "Hazardous materials training is given once at hire"),
    ("Emergency drills must be run each year",
     "An emergency drill is run at every terminal each year",
     "Emergency drills are held when time allows"),
    ("Testing must include unannounced operational tests",
     "Unannounced operational tests are run each quarter",
     "All operational tests are announced a week in advance"),
    ("Fatigue awareness instruction must be provided to all crew",
     "All crew complete fatigue awareness instruction at hire and every 2 years",
     "Fatigue awareness is covered in a handout only"),
    ("Test results must be reviewed with the employee",
     "Each test result is reviewed with the employee and signed by both",
     "Test results are filed without review"),
]


def clean(pool):
    out = []
    for t in pool:
        if not any(b in s.lower() for s in t for b in BANNED):
            out.append(t)
    assert len(out) >= 8
    return out


DOCS = ["operating_rules", "qualification_guidelines", "training_testing_program"]
POOLS = {"operating_rules": clean(OR_POOL), "qualification_guidelines": clean(QG_POOL),
         "training_testing_program": clean(TT_POOL)}
PREFIX = {"operating_rules": ["OR", "OP", "RULE"],
          "qualification_guidelines": ["QG", "QS", "QUAL"],
          "training_testing_program": ["TT", "TR", "TRN"]}
CUES = {"operating_rules": ["operating rules", "operating procedures"],
        "qualification_guidelines": ["qualification guidelines", "qualification standards"],
        "training_testing_program": ["training program", "testing program", "training and testing"]}
REGS = {
    "operating_rules": ["49 CFR 217.9", "49 CFR 218.99", "49 CFR 392.2", "49 CFR 395.3", "49 CFR 220.21", "49 CFR 213.7"],
    "qualification_guidelines": ["49 CFR 391.11", "49 CFR 240.103", "49 CFR 242.101", "49 CFR 391.51", "49 CFR 382.301", "49 CFR 243.101"],
    "training_testing_program": ["49 CFR 242.101", "49 CFR 243.201", "49 CFR 217.11", "49 CFR 172.704", "49 CFR 240.123", "49 CFR 214.343"],
}
FIRST = ["Harbor", "Summit", "Cedar Ridge", "Blue Mesa", "Northgate", "Ironwood", "Larkspur", "Tidewater",
         "Granite Bay", "Prairie Line", "Copperfield", "Redwater", "Silverton", "Marlow", "Kestrel",
         "Oakhaven", "Pinecrest", "Westbrook"]
LAST = ["Supply Co", "Freight Lines", "Rail Services", "Motor Carriers LLC", "Transit Inc", "Logistics Ltd",
        "Bus Lines", "Haulage Co", "Short Line Railroad", "Transport Group"]
REVIEWERS = ["R. Okafor", "L. Brandt", "M. Tanaka", "S. Delgado", "P. Nowak", "A. Haddad", "J. Lindqvist", "T. Mbeki"]

YES_CELL = ["meets", "complies", "satisfies", "compliant"]
NO_CELL = ["does not meet", "fails", "omits required element", "required element missing"]
YES_CLAUSE = ["the carrier meets this requirement", "the practice complies with the standard",
              "this wording satisfies the regulation", "the entry is compliant"]
NO_CLAUSE = ["the carrier does not meet this requirement", "the practice fails the standard",
             "this wording omits what the regulation requires", "the required element is missing"]
YES_NOTE = ["meets the cited text", "complies with the cited text", "satisfies the cited text", "compliant with the cited text"]
NO_NOTE = ["does not meet the cited text", "fails the cited text", "omits the required element", "required element missing"]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n

    def i(self, tag, m):
        return H(self.seed, self.n, tag) % m

    def pick(self, tag, lst):
        return lst[self.i(tag, len(lst))]

    def shuffle(self, tag, lst):
        return sorted(lst, key=lambda x: H(self.seed, self.n, tag + repr(x)))


def fmt_date(r):
    d = datetime.date(2022, 1, 3) + datetime.timedelta(days=r.i("dt", 900))
    k = r.i("df", 3)
    return [d.isoformat(), d.strftime("%d %b %Y"), d.strftime("%B %d, %Y")][k]


def table_layout(r, d, first):
    car, doc, reg, items = d["carrier"], d["doc"], d["reg"], d["items"]
    labs = {
        "id": r.pick("hid", ["Item", "Ref", "Rule ID", "Item ID"]),
        "req": r.pick("hrq", ["Regulation requires", "Required by standard", "Requirement", "Standard text"]),
        "prac": r.pick("hpr", ["Carrier document states", "Carrier practice", "Carrier text", "As written by carrier"]),
        "fin": r.pick("hfi", ["Finding", "Result", "Reviewer finding", "Status"]),
        "pg": r.pick("hpg", ["Page", "Pg", "Sheet"]),
    }
    order = ["req", "prac", "fin"]
    if r.i("ord", 2):
        order = r.shuffle("ords", order)
    order = ["id"] + order
    if r.i("pg", 2):
        order.insert(r.i("pgp", 4) + 1, "pg")
    lab_car = r.pick("lc", ["Carrier", "Operator", "Company under review"])
    lab_reg = r.pick("lr", ["Standard applied", "Regulation", "Citation", "Governing rule"])
    lab_doc = r.pick("ld", ["Document reviewed", "Submission", "Material received"])
    hdr = [f"{lab_doc}: {doc} ({10 + r.i('pgs', 80)} pages, revised {fmt_date(R(r.seed, r.n + 5000))})",
           f"{lab_reg}: {reg}",
           f"Inspector: {d['reviewer']}   Date: {d['date']}"]
    if first:
        lines = [f"{car} - inspection worksheet, file {d['ref']}"] + r.shuffle("hs", hdr)
    else:
        lines = [f"Inspection worksheet, file {d['ref']}"] + r.shuffle("hs", hdr + [f"{lab_car}: {car}"])
    lines.append("")
    lines.append("| " + " | ".join(labs[c] for c in order) + " |")
    lines.append("|" + "|".join("---" for _ in order) + "|")
    for k, it in enumerate(items):
        fin = (YES_CELL if it["v"] == "yes" else NO_CELL)[r.i(f"cell{k}", 4)]
        cells = {"id": it["id"], "req": it["req"], "prac": it["prac"], "fin": fin, "pg": str(2 + k * 2 + r.i(f"pgn{k}", 2))}
        lines.append("| " + " | ".join(cells[c] for c in order) + " |")
    lines.append("")
    lines.append(f"Signed {d['reviewer']}. Sections of the submission outside this table were not examined.")
    return "\n".join(lines)


def prose_layout(r, d, first):
    car, doc, reg, items = d["carrier"], d["doc"], d["reg"], d["items"]
    if first:
        intros = [
            f"{car} filed its {doc} with the regional office on {d['date']}, and inspector {d['reviewer']} (file {d['ref']}) read it against {reg}, one item at a time.",
            f"{car} was selected for a records review on {d['date']}. Under file {d['ref']}, the {doc} it submitted was set against {reg}.",
        ]
    else:
        intros = [
            f"On {d['date']} inspector {d['reviewer']} opened file {d['ref']} to examine the {doc} of {car} against {reg}. The review went item by item.",
            f"File {d['ref']}: review of the {doc} submitted by {car}, read against {reg} on {d['date']}.",
        ]
    parts = [r.pick("intro", intros)]
    for k, it in enumerate(items):
        cl = (YES_CLAUSE if it["v"] == "yes" else NO_CLAUSE)[r.i(f"cl{k}", 4)]
        v = r.i(f"sv{k}", 3)
        if v == 0:
            s = f'{it["id"]}: the regulation requires "{it["req"]}". The carrier\'s document states "{it["prac"]}". Reviewer note: {cl}.'
        elif v == 1:
            s = f'For {it["id"]} the carrier wrote "{it["prac"]}", set against the requirement "{it["req"]}"; {cl}.'
        else:
            s = f'Item {it["id"]}. Required: "{it["req"]}". Carrier text: "{it["prac"]}". Assessment: {cl}.'
        parts.append(s)
    parts.append(f"No other sections of the {doc} were examined. - {d['reviewer']}")
    return "\n\n".join(parts)


def packet_layout(r, d, first):
    car, doc, reg, items = d["carrier"], d["doc"], d["reg"], d["items"]
    sty = r.i("sty", 3)

    def f(it, text):
        if sty == 0:
            return f"{it['id']}  {text}"
        if sty == 1:
            return f"{it['id']}. {text}"
        return f"[{it['id']}] {text}"

    top = f"{car} - inspection packet {d['ref']}" if first else f"INSPECTION PACKET {d['ref']} - {d['date']}"
    m1 = ["MEMO 1 - ASSIGNMENT",
          f"Inspector {d['reviewer']} to review the {doc} submitted by {car} against {reg}. Due {d['date']}. Items are cited by their own ids below."]
    m2 = [f"MEMO 2 - EXCERPT OF {reg}"] + [f(it, it["req"]) for it in items]
    m3 = [f"MEMO 3 - CARRIER EXTRACT ({doc})"] + [f(it, it["prac"]) for it in items]
    notes_items = list(items)
    if r.i("nr", 2):
        notes_items = list(reversed(items))
    m4 = [f"MEMO 4 - FIELD NOTES ({d['reviewer']}, {d['date']})"]
    for k, it in enumerate(notes_items):
        kk = items.index(it)
        cl = (YES_NOTE if it["v"] == "yes" else NO_NOTE)[r.i(f"nt{kk}", 4)]
        m4.append(f"{it['id']}: {cl}")
    m4.append("Photos taken at terminal 3; see attachment.")
    mid = [m2, m3] if r.i("mo", 2) == 0 else [m3, m2]
    memos = [m1] + mid + [m4]
    out = [top]
    for m in memos:
        out.append("----")
        out.append("\n".join(m))
    return "\n".join(out)


def build(seed, n):
    r = R(seed, n)
    dt = DOCS[(n + seed) % 3]
    layout = (n + n // 3 + seed) % 3
    first = r.i("cf", 2) == 0
    carrier = r.pick("c1", FIRST) + " " + r.pick("c2", LAST)
    reg = r.pick("reg", REGS[dt])
    cue = r.pick("cue", CUES[dt])
    doc = cue + (" program" if cue == "training and testing" else "")
    pool = r.shuffle("pool", POOLS[dt])
    cnt = min(len(pool), 3 + r.i("cnt", 4))
    chosen = pool[:cnt]
    mode = r.i("mode", 8)
    if mode == 0:
        vs = [1] * cnt
    elif mode == 1:
        vs = [0] * cnt
    else:
        vs = [r.i(f"v{k}", 2) for k in range(cnt)]
        if len(set(vs)) == 1:
            vs[-1] = 1 - vs[-1]
    prefix = r.pick("pf", PREFIX[dt])
    num = 1 + r.i("n0", 8)
    fm = r.i("idf", 3)
    items = []
    for k, (req, good, bad) in enumerate(chosen):
        if k > 0:
            num += 1 + r.i(f"st{k}", 3)
        if fm == 0:
            iid = f"{prefix}-{num:02d}"
        elif fm == 1:
            iid = f"{prefix}{num:02d}"
        else:
            iid = f"{prefix}-{num}"
        v = "yes" if vs[k] else "no"
        items.append({"id": iid, "req": req, "prac": good if vs[k] else bad, "v": v})
    d = {"carrier": carrier, "doc": doc, "reg": reg, "items": items,
         "reviewer": r.pick("rv", REVIEWERS), "date": fmt_date(r),
         "ref": f"{seed}{n:02d}{r.i('ref', 900) + 100}"}
    if layout == 0:
        text = table_layout(r, d, first)
    elif layout == 1:
        text = prose_layout(r, d, first)
    else:
        text = packet_layout(r, d, first)
    facts = {
        "carrier": carrier,
        "document_type": dt,
        "regulation": reg,
        "requirements": [{"item_id": it["id"], "requirement": it["req"],
                          "carrier_practice": it["prac"], "meets_standard": it["v"]} for it in items],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t1485-{n:02d}", "sample_no": 1485, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
