import argparse
import hashlib
import json
from datetime import date, timedelta

DRUGS = [
    ("Amoxicillin 500 mg capsule", "Penicillin"),
    ("Penicillin V potassium 250 mg tablet", "Penicillin"),
    ("Lisinopril 10 mg tablet", "ACE inhibitor"),
    ("Enalapril 5 mg tablet", "ACE inhibitor"),
    ("Ibuprofen 600 mg tablet", "NSAID"),
    ("Naproxen 500 mg tablet", "NSAID"),
    ("Celecoxib 200 mg capsule", "NSAID"),
    ("Metformin 500 mg tablet", "Biguanide"),
    ("Atorvastatin 20 mg tablet", "Statin"),
    ("Simvastatin 40 mg tablet", "Statin"),
    ("Sulfasalazine 500 mg tablet", "Sulfonamide"),
    ("Cephalexin 500 mg capsule", "Cephalosporin"),
    ("Cefuroxime 250 mg tablet", "Cephalosporin"),
    ("Amlodipine 5 mg tablet", "Calcium channel blocker"),
    ("Levothyroxine 50 mcg tablet", "Thyroid hormone"),
    ("Omeprazole 20 mg capsule", "Proton pump inhibitor"),
    ("Sertraline 50 mg tablet", "SSRI"),
    ("Albuterol 90 mcg inhaler", "Beta agonist"),
    ("Tramadol 50 mg tablet", "Opioid"),
    ("Oxycodone 5 mg tablet", "Opioid"),
    ("Metoprolol tartrate 25 mg tablet", "Beta blocker"),
    ("Losartan 50 mg tablet", "ARB"),
    ("Gabapentin 300 mg capsule", "Anticonvulsant"),
    ("Azithromycin 250 mg tablet", "Macrolide"),
    ("Prednisone 10 mg tablet", "Corticosteroid"),
    ("Hydrochlorothiazide 25 mg tablet", "Thiazide diuretic"),
]
OTHER_ALLERGENS = ["Latex", "Shellfish", "Peanuts", "Iodine contrast", "Eggs", "Adhesive tape"]
FIRST = ["Dana", "Omar", "Priya", "Marcus", "Elena", "Tomas", "Aiko", "Lena", "Jamal", "Ingrid",
         "Rafael", "Noor", "Colin", "Marisol", "Hugo", "Tamsin", "Bashir", "Odette", "Felix", "Yara",
         "Desmond", "Keiko", "Lucian", "Mireille", "Anselm", "Soraya"]
MIDDLE = ["Whitfield", "Anne", "Lee", "Marie", "James", "Rose", "Quinn", "Elliot", "Grace", "Paul"]
LAST = ["Reyes", "Teague", "Halvorsen", "Brightwater", "Castellano", "Odum", "Pellegrin", "Nakashima",
        "Fairbanks", "Quigley", "Abernathy", "Delacroix", "Montoya", "Strand", "Whitlock", "Kowalczyk",
        "Ramaswamy", "Lindgren", "Okonkwo", "Vasquez", "Thornbury", "Zeller"]
PRESCRIBERS = ["Alvarado", "Birch", "Chandra", "Dumont", "Esposito", "Farrow", "Gutierrez", "Hollis",
               "Iwata", "Jorgensen", "Kessler", "Lombardi"]
PHARMS = ["Harborview Community Pharmacy", "Maple Ridge Drug", "Riverbend Family Pharmacy",
          "Cedar Point Rx", "Lakeside Health Pharmacy", "Summit Valley Pharmacy"]
PLANS = ["Blue Ridge Health", "Cascade Mutual", "Northstar Plan", "Pioneer Care", "Medicaid", "Self pay"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
NOTES = [
    "Patient reports taking tablets with breakfast.",
    "Caregiver picks up refills on weekends.",
    "Patient asked about blister packaging at the last visit.",
    "Counseling offered at pickup; patient declined.",
    "Pharmacist review is pending before the profile is saved.",
    "Insurance card was scanned at the last visit.",
]

COLS = {
    "rx": ["Rx #", "RX no.", "Script"],
    "drug": ["Drug", "Medication", "Product"],
    "cls": ["Class", "Drug class", "Therapeutic class"],
    "fill": ["Last fill", "Last filled", "Fill date"],
    "days": ["Days", "DS", "Days supply"],
    "qty": ["Qty", "Quantity", "Qty disp"],
    "ref": ["Refills", "Refills left", "RF"],
    "doc": ["Prescriber", "Written by", "Prescriber"],
    "ord": ["Order", "Rx status", "Prescriber order"],
    "prof": ["Profile", "On file", "Profile entry"],
}
DATE_LABELS = ["Run date", "As of", "Printed", "Profile run"]
ALG_LABELS = ["Allergies", "Allergy line", "ALLERGY/ADR"]
NEW_CUES = ["Profile: NEW", "NEW PATIENT"]
EX_CUES = ["Profile: EXISTING", "EXISTING PATIENT"]
ORD_CELL = {"active_order": ["Status: ACTIVE", "active order"],
            "discontinued_by_prescriber": ["D/C by prescriber", "discontinued by prescriber"]}
PROF_CELL = {"listed": ["In profile", "already on profile"],
             "not_listed": ["Missing from profile", "not yet on profile"]}
ORD_PROSE = {"active_order": ["the order reads Status: ACTIVE", "it is an active order"],
             "discontinued_by_prescriber": ["the order reads D/C by prescriber", "it was discontinued by prescriber"]}
PROF_PROSE = {"listed": ["the profile check says In profile", "it is already on profile"],
              "not_listed": ["the profile check says Missing from profile", "it is not yet on profile"]}
SIGS = ["1 tab daily", "1 cap twice daily", "1 tab at bedtime", "2 puffs as needed", "1 tab every morning"]


class Rng:
    def __init__(self, seed, i):
        self.k = "%s-%s" % (seed, i)
        self.n = 0

    def r(self, m):
        d = hashlib.sha256(("%s-%d" % (self.k, self.n)).encode()).digest()
        self.n += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, lst):
        return lst[self.r(len(lst))]


def cap(s):
    return s[0].upper() + s[1:]


def build(seed, i):
    g = Rng(seed, i)
    layout = i % 3
    name = g.pick(FIRST) + " "
    if g.r(3) == 0:
        name += g.pick(MIDDLE) + " "
    name += g.pick(LAST)
    if g.r(5) == 0:
        name = name.upper()
    new = g.r(10) < 4
    status = "new_patient" if new else "existing_patient"
    cue = g.pick(NEW_CUES if new else EX_CUES)
    as_of = date(2025, 3, 1) + timedelta(days=g.r(700))
    n_rx = 2 + g.r(5)
    order = sorted(range(len(DRUGS)), key=lambda k: hashlib.sha256(("%s-%s-p-%d" % (seed, i, k)).encode()).hexdigest())
    chosen = [DRUGS[k] for k in order[:n_rx]]
    classes = []
    for d, c in chosen:
        if c not in classes:
            classes.append(c)
    # allergies
    if g.r(4) == 0:
        allergies = ["NKDA"]
    else:
        allergies = []
        want = 1 + g.r(3)
        if g.r(10) < 7:
            allergies.append(g.pick(classes))
        while len(allergies) < want:
            if g.r(3) == 0:
                cand = g.pick(DRUGS)[1]
                if cand in classes:
                    continue
            else:
                cand = g.pick(OTHER_ALLERGENS)
            if cand not in allergies:
                allergies.append(cand)
        rot = g.r(len(allergies))
        allergies = allergies[rot:] + allergies[:rot]
    base = 100000 + g.r(800000)
    rxs = []
    num = base
    for idx, (drug, cls) in enumerate(chosen):
        num += 1 + g.r(4)
        days = g.pick([7, 10, 14, 28, 30, 30, 60, 90])
        opts = [0, max(days - 1, 0), days, days + 1, days + 30 + g.r(60), 1 + g.r(days), 5]
        delta = g.pick(opts)
        fill = as_of - timedelta(days=delta)
        ordst = "discontinued_by_prescriber" if g.r(4) == 0 else "active_order"
        if new:
            pe = "not_listed"
        else:
            pe = "listed" if g.r(3) > 0 else "not_listed"
        rxs.append({
            "rx_number": "RX-%d" % num,
            "drug": drug,
            "drug_class": cls,
            "last_fill_date": fill.isoformat(),
            "days_supply": days,
            "order_status": ordst,
            "profile_entry": pe,
        })
    extra = []
    for r in rxs:
        extra.append({"qty": r["days_supply"] * (1 + g.r(2)), "ref": g.r(6), "doc": g.pick(PRESCRIBERS), "sig": g.pick(SIGS)})
    pharm = g.pick(PHARMS)
    phone = "(555) 01%d-%04d" % (g.r(10), g.r(10000))
    plan = g.pick(PLANS)
    y, mo, dd = 1940 + g.r(65), 1 + g.r(12), 1 + g.r(28)
    f = g.r(2)
    dob = ("%02d/%02d/%d" % (mo, dd, y)) if f == 0 else ("%d %s %d" % (dd, MONTHS[mo - 1], y))
    init = "".join(chr(65 + g.r(26)) for _ in range(2))
    dlabel = g.pick(DATE_LABELS)
    alabel = g.pick(ALG_LABELS)
    asep = g.pick([", ", "; "])
    alg = asep.join(allergies)
    iso = as_of.isoformat()
    start_name = g.r(2) == 0

    def ordc(r):
        return g.pick(ORD_CELL[r["order_status"]])

    def profc(r):
        return g.pick(PROF_CELL[r["profile_entry"]])

    if layout == 0:
        lines = []
        if start_name:
            lines.append("%s - profile update run, %s (%s)" % (name, pharm, phone))
            lines.append("DOB %s | Plan %s" % (dob, plan))
        else:
            lines.append("%s (%s) profile update run" % (pharm, phone))
            lines.append("Patient: %s | DOB %s | Plan %s" % (name, dob, plan))
        lines.append("%s | %s %s | Tech %s" % (cue, dlabel, iso, init))
        lines.append("%s: %s" % (alabel, alg))
        v = {k: g.r(3) for k in COLS}
        if g.r(2) == 0:
            keys = ["rx", "drug", "cls", "fill", "days", "qty", "ref", "doc", "ord", "prof"]
        else:
            keys = ["rx", "drug", "cls", "ord", "prof", "fill", "days", "qty", "doc"]
        lines.append(" | ".join(COLS[k][v[k]] for k in keys))
        for r, e in zip(rxs, extra):
            cells = {
                "rx": r["rx_number"], "drug": r["drug"], "cls": r["drug_class"],
                "fill": r["last_fill_date"], "days": str(r["days_supply"]), "qty": str(e["qty"]),
                "ref": str(e["ref"]), "doc": "Dr. " + e["doc"], "ord": ordc(r), "prof": profc(r),
            }
            lines.append(" | ".join(cells[k] for k in keys))
        lines.append(g.pick(NOTES))
        text = "\n".join(lines)
    elif layout == 1:
        psent = "The intake screen reads %s." % cue
        if start_name:
            intro = "%s (DOB %s, plan %s) is on today's profile update at %s, run date %s. %s" % (name, dob, plan, pharm, iso, psent)
        else:
            intro = "The profile update run dated %s at %s covers %s, DOB %s, plan %s. %s" % (iso, pharm, name, dob, plan, psent)
        parts = [intro, "%s: %s." % (alabel, alg)]
        sents = []
        for r, e in zip(rxs, extra):
            ordp = g.pick(ORD_PROSE[r["order_status"]])
            profp = g.pick(PROF_PROSE[r["profile_entry"]])
            if g.r(2) == 0:
                s = "%s: %s (%s), last filled %s for %d days supply, qty %d, %d refills left, Dr. %s. %s, and %s." % (
                    r["rx_number"], r["drug"], r["drug_class"], r["last_fill_date"], r["days_supply"],
                    e["qty"], e["ref"], e["doc"], cap(ordp), profp)
            else:
                s = "On %s the pharmacy dispensed %d days of %s under %s (class: %s; qty %d; prescriber Dr. %s); %s; %s." % (
                    r["last_fill_date"], r["days_supply"], r["drug"], r["rx_number"], r["drug_class"],
                    e["qty"], e["doc"], ordp, profp)
            sents.append(s)
        parts.append(" ".join(sents))
        parts.append("Technician %s to verify with the pharmacist before the profile is saved. %s" % (init, g.pick(NOTES[:4])))
        text = "\n\n".join(parts)
    else:
        lines = []
        if start_name:
            lines.append("%s - profile packet" % name)
        lines.append("--- DOC 1: PATIENT HEADER ---")
        if start_name:
            lines.append("DOB %s. Plan: %s. %s on this run, %s %s at %s (%s)." % (dob, plan, cue, dlabel.lower(), iso, pharm, phone))
        else:
            lines.append("Patient %s, DOB %s. Plan: %s. %s on this run, %s %s at %s (%s)." % (name, dob, plan, cue, dlabel.lower(), iso, pharm, phone))
        lines.append("--- DOC 2: ALLERGY / ADR CHECK ---")
        lines.append("%s: %s. Reviewed at the counter by tech %s." % (alabel, alg, init))
        lines.append("--- DOC 3: FILL HISTORY EXPORT ---")
        for r, e in zip(rxs, extra):
            segs = [
                r["rx_number"],
                r["drug"],
                "class %s" % r["drug_class"],
                "filled %s x %d days" % (r["last_fill_date"], r["days_supply"]),
                "qty %d" % e["qty"],
                "%d refills left" % e["ref"],
                "Dr. %s" % e["doc"],
                ordc(r),
                profc(r),
            ]
            lines.append(" | ".join(segs))
        lines.append("--- DOC 4: TECH NOTE ---")
        lines.append(g.pick(NOTES))
        text = "\n".join(lines)
    facts = {
        "patient_name": name,
        "profile_status": status,
        "as_of_date": iso,
        "allergies": allergies,
        "prescriptions": rxs,
    }
    return {"id": "d-s%d-t772-%02d" % (seed, i), "sample_no": 772, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(build(a.seed, i), ensure_ascii=True))


if __name__ == "__main__":
    main()
