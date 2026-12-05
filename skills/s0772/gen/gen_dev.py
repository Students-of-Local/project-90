import argparse
import hashlib
import json
from collections import Counter

FIRST = ["Maria", "Tomas", "Aisha", "Devon", "Priya", "Hiroshi", "Elena", "Marcus", "Linh", "Gareth",
         "Fatima", "Oskar", "Nadia", "Caleb", "Imani", "Rafael", "Sunita", "Leon", "Beatrix", "Kwame",
         "Yara", "Dmitri", "Colette", "Anselm", "Thandi", "Ivor", "Mireille", "Jonas", "Noor", "Pablo",
         "Greta", "Idris", "Soledad", "Wen", "Harlan", "Odette", "Emeka", "Tessa", "Viktor", "Lucia"]
LAST = ["Alvarado", "Brennan", "Castellano", "Dube", "Okonkwo", "Fairweather", "Gundersen", "Halloran",
        "Ibarra", "Jovanovic", "Kowalczyk", "Lindqvist", "Marchetti", "Nakamura", "Oyelaran", "Pemberton",
        "Quillen", "Rastogi", "Sandoval", "Thackeray", "Underhill", "Vasquez-Lowe", "Whitcombe", "Yamashiro",
        "Zielinski", "Abernathy", "Bhattacharya", "Calloway", "Delacroix", "Esposito", "Fontaine", "Grewal",
        "Hargrove", "Iwasaki", "Jorgensen", "Kaplan-Reyes", "Lombardi", "Mukherjee", "Novak", "Ostrander",
        "Prasad", "Rinaldi", "Stanhope", "Tran"]
MID = ["A", "J", "R", "M", "T", "L", "D"]
DRUGS = ["Lisinopril 10 mg tablet", "Metformin 500 mg tablet", "Atorvastatin 20 mg tablet",
         "Amoxicillin 500 mg capsule", "Albuterol 90 mcg inhaler", "Omeprazole 20 mg capsule",
         "Amlodipine 5 mg tablet", "Levothyroxine 75 mcg tablet", "Sertraline 50 mg tablet",
         "Gabapentin 300 mg capsule", "Losartan 50 mg tablet", "Metoprolol succinate 25 mg ER tablet",
         "Hydrochlorothiazide 25 mg tablet", "Simvastatin 40 mg tablet", "Prednisone 10 mg tablet",
         "Azithromycin 250 mg tablet", "Cetirizine 10 mg tablet", "Furosemide 20 mg tablet",
         "Warfarin 5 mg tablet", "Clopidogrel 75 mg tablet", "Insulin glargine 100 units/mL pen",
         "Fluticasone 50 mcg nasal spray", "Escitalopram 10 mg tablet", "Pantoprazole 40 mg DR tablet",
         "Tamsulosin 0.4 mg capsule", "Cephalexin 500 mg capsule", "Ibuprofen 600 mg tablet",
         "Montelukast 10 mg tablet", "Citalopram 20 mg tablet", "Carvedilol 6.25 mg tablet",
         "Glipizide 5 mg tablet", "Allopurinol 100 mg tablet", "Trazodone 50 mg tablet",
         "Methylprednisolone 4 mg dose pack", "Ciprofloxacin 500 mg tablet", "Doxycycline 100 mg capsule",
         "Lorazepam 0.5 mg tablet", "Tramadol 50 mg tablet", "Spironolactone 25 mg tablet",
         "Rosuvastatin 10 mg tablet"]
DOCS = ["Dr. Okafor", "Dr. Lindgren", "Dr. Banerjee", "Dr. Whitfield", "Dr. Castaneda", "Dr. Moreau",
        "Dr. Petrov", "Dr. Ng", "Dr. Abara", "Dr. Keller"]
PHARM = ["Elmwood Community Pharmacy", "Harbor Street Drug", "Pinecrest Family Pharmacy",
         "Lakeview Rx Center", "Marlow Hills Pharmacy", "Northgate Health Pharmacy", "Cedar Court Drug"]
ALLERGY = ["NKDA", "penicillin", "sulfa drugs", "latex", "none reported", "codeine"]
TECH = ["JM", "RT", "SK", "AL", "DP", "CV"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

CUES = {
    "status": {
        "new_patient": ["new patient", "first visit", "create new profile"],
        "existing_patient": ["existing patient", "established patient", "update profile"],
    },
    "on_profile": {
        "yes": ["on current profile", "already listed"],
        "no": ["missing from profile", "not yet listed"],
    },
    "activity": {
        "new_rx": ["new Rx", "new prescription", "refill filled"],
        "stop": ["discontinued", "D/C", "stopped by prescriber"],
        "no_change": ["no change", "no activity"],
    },
}
ALL_PHRASES = sorted({p.lower() for grp in CUES.values() for lst in grp.values() for p in lst})

COMBOS_EXISTING = [("yes", "new_rx"), ("yes", "stop"), ("yes", "no_change"),
                   ("no", "new_rx"), ("no", "stop"), ("no", "no_change")]
COMBOS_NEW = [("no", "new_rx")] * 4 + [("no", "stop"), ("no", "no_change")]

COLSETS = [
    (" | ", [("no", "Line"), ("drug", "Drug"), ("rx", "Rx"), ("qty", "Qty"), ("doc", "Prescriber"),
             ("onp", "Profile"), ("act", "Today")]),
    (" | ", [("rx", "Rx #"), ("drug", "Medication"), ("qty", "Quantity"), ("onp", "Profile check"),
             ("act", "Activity")]),
    ("\t", [("drug", "Item"), ("onp", "On list?"), ("act", "Status today"), ("rx", "Rx number"),
            ("qty", "Qty")]),
    (" ; ", [("no", "No."), ("rx", "Rx"), ("drug", "Drug name"), ("doc", "Prescriber"), ("act", "Fill activity"),
             ("onp", "Profile listing"), ("qty", "Qty")]),
]


def build(seed, n, att):
    def h(tag, mod):
        s = hashlib.sha256(f"{seed}-{n}-{att}-{tag}".encode()).hexdigest()
        return int(s[:12], 16) % mod

    first = FIRST[h("f", len(FIRST))]
    last = LAST[h("l", len(LAST))]
    if h("mi", 5) == 0:
        name = f"{first} {MID[h('mid', len(MID))]}. {last}"
    else:
        name = f"{first} {last}"
    dob = f"{1935 + h('y', 80):04d}-{1 + h('mo', 12):02d}-{1 + h('d', 28):02d}"
    status = "new_patient" if (n + seed) % 3 == 1 else "existing_patient"
    status_cue = CUES["status"][status][h("sc", 3)] if True else ""
    count = 2 + h("cnt", 7)
    pool = list(DRUGS)
    meds = []
    all_stop = status == "existing_patient" and n in (5, 9)
    for k in range(count):
        dn = pool.pop(h(f"drug{k}", len(pool)))
        if all_stop:
            onp, act = "yes", "stop"
        elif status == "new_patient":
            onp, act = COMBOS_NEW[h(f"cb{k}", 6)]
        else:
            onp, act = COMBOS_EXISTING[h(f"cb{k}", 6)]
        oc = CUES["on_profile"][onp]
        ac = CUES["activity"][act]
        meds.append({
            "name": dn, "on_profile": onp, "activity": act,
            "onp_cue": oc[h(f"oc{k}", len(oc))],
            "act_cue": ac[h(f"ac{k}", len(ac))],
            "rx": str(1000000 + h(f"rx{k}", 9000000)),
            "qty": [30, 60, 90, 28, 14, 10, 120, 180, 1][h(f"q{k}", 9)],
            "doc": DOCS[h(f"doc{k}", len(DOCS))],
        })
    pharm = PHARM[h("ph", len(PHARM))]
    ws = f"WS-{10000 + h('ws', 89999)}"
    day = 1 + h("dd", 28)
    mon = h("mm", 12)
    if h("df", 2) == 0:
        date = f"{day} {MONTHS[mon]} 2024"
    else:
        date = f"{mon + 1:02d}/{day:02d}/2024"
    allergy = ALLERGY[h("al", len(ALLERGY))]
    tech = TECH[h("te", len(TECH))]
    layout = (n + n // 3 + seed) % 3
    ctx = dict(h=h, name=name, dob=dob, sc=status_cue, meds=meds, pharm=pharm, ws=ws, date=date,
               allergy=allergy, tech=tech)
    if layout == 0:
        text = layout_a(ctx)
    elif layout == 1:
        text = layout_b(ctx)
    else:
        text = layout_c(ctx)
    facts = {
        "patient_name": name,
        "date_of_birth": dob,
        "profile_status": status,
        "medications": [{"name": m["name"], "on_profile": m["on_profile"], "activity": m["activity"]}
                        for m in meds],
    }
    expected = Counter()
    expected[status_cue.lower()] += 1
    for m in meds:
        expected[m["onp_cue"].lower()] += 1
        expected[m["act_cue"].lower()] += 1
    return facts, text, expected


def layout_a(c):
    h = c["h"]
    hv = h("hv", 3)
    if hv == 0:
        head = (f"{c['pharm']} - intake worksheet no. {c['ws']}\n"
                f"Patient: {c['name']} | DOB: {c['dob']} | {c['sc']}\nDate: {c['date']}\n\n")
    elif hv == 1:
        head = (f"{c['name']} (DOB {c['dob']}) - {c['sc']}\n"
                f"{c['pharm']}, worksheet {c['ws']}, {c['date']}\n\n")
    else:
        head = (f"Worksheet {c['ws']} / {c['pharm']}\n"
                f"Pt {c['name']}, born {c['dob']}. Visit type: {c['sc']}.\n"
                f"Processed {c['date']}. Allergies: {c['allergy']}.\n\n")
    sep, cols = COLSETS[h("cs", len(COLSETS))]
    lines = [sep.join(lbl for _, lbl in cols)]
    for i, m in enumerate(c["meds"]):
        vals = {"no": str(i + 1), "drug": m["name"], "rx": m["rx"], "qty": str(m["qty"]),
                "doc": m["doc"], "onp": m["onp_cue"], "act": m["act_cue"]}
        lines.append(sep.join(vals[k] for k, _ in cols))
    return head + "\n".join(lines) + f"\n\nChecked by: {c['tech']}"


def layout_b(c):
    h = c["h"]
    v = h("bv", 3)
    if v == 0:
        op = (f"{c['name']} (DOB {c['dob']}) is at the counter, and the front desk marked the visit as "
              f"\"{c['sc']}\". Worksheet {c['ws']} from {c['pharm']} lists these drugs.")
    elif v == 1:
        op = (f"At {c['pharm']} on {c['date']}, a technician reviewed the worksheet for {c['name']}, "
              f"born {c['dob']}. Registration reads \"{c['sc']}\". Allergies: {c['allergy']}.")
    else:
        op = (f"Worksheet {c['ws']} for patient {c['name']}, date of birth {c['dob']}; the intake flag "
              f"says {c['sc']}. Drugs reviewed on {c['date']} follow.")
    sents = []
    for i, m in enumerate(c["meds"]):
        sv = h(f"sv{i}", 3)
        if sv == 0:
            s = (f"{m['name']} (Rx {m['rx']}, qty {m['qty']}) is {m['onp_cue']}; today: {m['act_cue']}.")
        elif sv == 1:
            s = (f"Line {i + 1} is {m['name']}, prescribed by {m['doc']}, quantity {m['qty']}. "
                 f"Profile check: {m['onp_cue']}. Activity: {m['act_cue']}.")
        else:
            s = (f"For {m['name']} (Rx {m['rx']}) the pharmacy log says {m['act_cue']}, and the profile "
                 f"check says {m['onp_cue']}.")
        sents.append(s)
    return op + " " + " ".join(sents) + f" Checked by {c['tech']}."


def layout_c(c):
    h = c["h"]
    sv = h("slip", 3)
    seps = [("--- ", " ---"), ("=== ", " ==="), ("[", "]")]
    a, b = seps[h("sp", 3)]
    t1 = ["Registration slip", "Intake form", "Front desk slip"][h("t1", 3)]
    t2 = ["Profile lookup", "Medication list check", "Current list comparison"][h("t2", 3)]
    t3 = ["Prescriber and fill log", "Fill queue", "Dispensing log"][h("t3", 3)]
    if sv == 0:
        slip = (f"{c['name']}\nDOB {c['dob']}\nVisit: {c['sc']}\nPharmacy: {c['pharm']}\n"
                f"Allergies: {c['allergy']}\n")
    elif sv == 1:
        slip = (f"Patient name: {c['name']}\nDate of birth: {c['dob']}\nVisit: {c['sc']}\n"
                f"Worksheet: {c['ws']}\n")
    else:
        slip = (f"Patient: {c['name']} / DOB {c['dob']} / {c['sc']}\nPharmacy: {c['pharm']}, "
                f"worksheet {c['ws']}\n")
    lf = h("lf", 3)
    lf2 = h("lf2", 3)
    l2, l3 = [], []
    for i, m in enumerate(c["meds"]):
        if lf == 0:
            l2.append(f"{i + 1}. {m['name']}: {m['onp_cue']}")
        elif lf == 1:
            l2.append(f"{i + 1}. {m['name']} - {m['onp_cue']}")
        else:
            l2.append(f"{i + 1}. {m['name']} ({m['onp_cue']})")
        if lf2 == 0:
            l3.append(f"{i + 1}. {m['name']} | Rx {m['rx']} | qty {m['qty']} | {m['doc']} | {m['act_cue']}")
        elif lf2 == 1:
            l3.append(f"Rx {m['rx']} {m['name']} x{m['qty']} - {m['act_cue']} ({m['doc']})")
        else:
            l3.append(f"{i + 1}. {m['doc']}: {m['name']}, quantity {m['qty']}, {m['act_cue']}")
    return (f"{a}{t1}{b}\n{slip}\n{a}{t2}{b}\n" + "\n".join(l2) + f"\n\n{a}{t3} ({c['date']}){b}\n"
            + "\n".join(l3) + f"\n\nChecked by: {c['tech']}")


def verify(facts, text, expected):
    low = text.lower()
    if facts["patient_name"] not in text or facts["date_of_birth"] not in text:
        return False
    for m in facts["medications"]:
        if m["name"] not in text:
            return False
    for p in ALL_PHRASES:
        if low.count(p) != expected.get(p, 0):
            return False
    return True


def norm(t):
    return " ".join(t.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        row = None
        for att in range(60):
            facts, text, expected = build(args.seed, n, att)
            if verify(facts, text, expected) and norm(text) not in seen:
                seen.add(norm(text))
                row = {"id": f"d-s{args.seed}-t772-{n:02d}", "sample_no": 772, "input": text,
                       "facts": facts}
                break
        if row is None:
            raise SystemExit("could not build a valid row")
        print(json.dumps(row))


if __name__ == "__main__":
    main()
