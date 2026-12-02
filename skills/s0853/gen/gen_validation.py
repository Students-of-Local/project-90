import argparse
import datetime
import hashlib
import json
import sys


def dg(seed, key):
    return hashlib.sha256(("%s-%s" % (seed, key)).encode()).digest()


def num(seed, key, mod):
    return int.from_bytes(dg(seed, key)[:8], "big") % mod


def permutation(seed, salt, seq):
    order = sorted(range(len(seq)), key=lambda k: dg(seed, "perm-%s-%d" % (salt, k)))
    return [seq[k] for k in order]


PATIENTS = [
    "Marcus Elwood", "Diana Prescott", "Owen Fairbanks", "Nadia Solberg",
    "Peter Ashby", "Rosa Delgado", "Simon Ackerly", "Tessa Monroe",
    "Victor Hale", "Wendy Cho", "Xander Roy", "Yara Pike",
    "Zach Neff", "Amara Voss", "Bruno Kessler", "Cora Lin",
    "Dmitri Sokolov", "Esme Clarke", "Felix Braun", "Greta Holm",
]

PRESCRIBERS = [
    "Dr. Priya Nandakumar", "Dr. Alan Whitfield", "Dr. Sofia Marquez",
    "Dr. Henry Osei", "Dr. Lena Kowalski", "Dr. Ravi Deshmukh",
    "Dr. Grace Lindqvist", "Dr. Omar Haddad",
]

PHARMACIES = [
    "Northgate Community Pharmacy", "Lakeshore Drug Mart",
    "Maple Street Apothecary", "Harborview Pharmacy",
    "Elmwood Dispensing Chemist", "Summit Care Pharmacy",
]

CLINICS = [
    "Riverbend Family Practice", "Cedar Hollow Clinic",
    "Stonebridge Medical", "Fairview Health Center",
    "Pinecrest Physicians", "Brookfield Clinic",
]

DRUGS_BY_ROUTE = {
    "oral": ["Metformin", "Amoxicillin", "Lisinopril", "Atorvastatin",
             "Levothyroxine", "Omeprazole", "Gabapentin", "Sertraline",
             "Amlodipine", "Losartan"],
    "topical": ["Hydrocortisone", "Clotrimazole", "Diclofenac",
                "Lidocaine", "Betamethasone", "Mupirocin"],
    "injection": ["Enoxaparin", "Adalimumab", "Ceftriaxone",
                  "Ketorolac", "Hydromorphone"],
    "other": ["Nystatin", "Sodium Chloride"],
}

STRENGTHS = [0.5, 1.5, 5, 10, 12.5, 20, 25, 40, 50, 100, 200, 500, 875]
QUANTITIES = [7, 14, 30, 45, 60, 90, 100, 120, 180]
REFILLS = [0, 1, 2, 3, 5, 6, 11, 12]

SIGS = {
    "oral": [
        "Take 1 tablet by mouth twice daily",
        "Take 1 capsule by mouth every morning",
        "Take 1 tablet PO daily",
        "Take 1 tablet by mouth as needed",
    ],
    "topical": [
        "Apply cream to the affected area twice daily",
        "Apply ointment topically at bedtime",
        "Rub in the cream by topical application daily",
    ],
    "injection": [
        "Inject subcutaneously once daily",
        "Give by injection every 2 weeks",
        "Administer IM every shift",
    ],
    "other": [
        "Administer by other route once daily",
        "Use by other route as directed",
    ],
}

TEMPLATES = [
    "COMMUNITY DISPENSARY\nRx {rxnum}  |  written {date}\nPatient: {patient}\nPrescriber: {prescriber}\n\n{strength} mg {drug}\nSig: {sig}\nQty {qty}   Refills {refills}\n",
    "e-PRESCRIBE RECEIPT\n{prescriber}  NPI on file\nDate: {date}\nRx#: {rxnum}\n\nPt: {patient}\n  Rx: {drug} {strength} mg\n  Directions: {sig}\n  Dispense: {qty}\n  Renewals: {refills}\n",
    "Rx PAD - {clinic}\n\nSupersig: {prescriber}\nDate written: {date}\n\nPatient name: {patient}\n\n  {drug}  {strength} mg\n  {sig}\n  Disp: #{qty}\n  Refills authorized: {refills}\nRx serial {rxnum}\n",
    "PHARMACY LABEL {rxnum}\n{patient}\n{prescriber}\n{date}\n\n{drug} {strength}mg - {sig}\nQTY: {qty}\nRF: {refills}\n",
    "DISPENSING LOG ENTRY\nDate {date}   Rx {rxnum}\nPatient -> {patient}\nOrder: {drug}, strength {strength} mg\nInstructions: {sig}\nCount: {qty}   Repeats: {refills}\nPrescriber: {prescriber}\n",
    "{clinic} PRESCRIPTION\nRx no {rxnum}\n{patient} - DOB on file\nWritten {date} by {prescriber}\n\nRx  {drug} {strength} mg\n{sig}\nQuantity: {qty}\nRefills: {refills}\n",
    "NEW RX - {pharmacy}\nRx {rxnum} dated {date}\nDrug: {drug}\nStrength: {strength} mg\nPatient: {patient}\nSig: {sig}\nQty: {qty}\nRefills: {refills}\nMD: {prescriber}\n",
    "PRESCRIPTION RECORD\nserial {rxnum}\nprescriber {prescriber}\npatient {patient}\nwdate {date}\n---\n{drug}, {strength} mg\n{sig}\ndisp {qty}\nref {refills}\n",
    "{pharmacy}\nRx# {rxnum}   {date}\n\nPatient: {patient}\nRx: {drug} {strength} mg\nSig: {sig}\nDisp: {qty}  Refills: {refills}\nPrescriber: {prescriber}\n",
    "ORDER CONFIRMATION {rxnum}\nwritten on {date}\nfor {patient}\nfrom {prescriber}\n\nmed {drug} {strength} mg\n{sig}\nquantity {qty}\nrefills {refills}\n",
]


def fmt_strength(s):
    if float(s) == int(s):
        return str(int(s))
    return str(s)


def build_row(seed, key, patient, template, route):
    drug = DRUGS_BY_ROUTE[route][num(seed, "drug-%s" % key, len(DRUGS_BY_ROUTE[route]))]
    strength = STRENGTHS[num(seed, "str-%s" % key, len(STRENGTHS))]
    qty = QUANTITIES[num(seed, "qty-%s" % key, len(QUANTITIES))]
    refills = REFILLS[num(seed, "ref-%s" % key, len(REFILLS))]
    prescriber = PRESCRIBERS[num(seed, "presc-%s" % key, len(PRESCRIBERS))]
    sig = SIGS[route][num(seed, "sig-%s" % key, len(SIGS[route]))]
    base = datetime.date(2023, 1, 1)
    d = base + datetime.timedelta(days=num(seed, "date-%s" % key, 900))
    date_str = d.isoformat()
    rxnum = 1000 + num(seed, "rx-%s" % key, 9000)
    pharmacy = PHARMACIES[num(seed, "pharm-%s" % key, len(PHARMACIES))]
    clinic = CLINICS[num(seed, "clin-%s" % key, len(CLINICS))]
    vals = dict(patient=patient, drug=drug, strength=fmt_strength(strength),
                qty=qty, refills=refills, prescriber=prescriber, date=date_str,
                sig=sig, rxnum=rxnum, pharmacy=pharmacy, clinic=clinic)
    text = template.format(**vals)
    strength_fact = int(strength) if float(strength) == int(strength) else strength
    facts = {
        "patient_name": patient,
        "drug_name": drug,
        "strength_mg": strength_fact,
        "quantity": qty,
        "refills": refills,
        "prescriber_name": prescriber,
        "written_date": date_str,
        "route": route,
    }
    return text, facts


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n = args.per_task

    pats = permutation(seed, "pat", PATIENTS)
    tmpls = permutation(seed, "tmpl", TEMPLATES)
    rot = dg(seed, "rot")[0] % 4
    cycle = ["oral", "topical", "injection", "other"]
    cycle = cycle[rot:] + cycle[:rot]

    seen = set()
    rows = []
    for i in range(n):
        route = cycle[i % 4]
        patient = pats[i % len(pats)]
        template = tmpls[i % len(tmpls)]
        attempt = 0
        while True:
            key = "%d-%d" % (i, attempt)
            text, facts = build_row(seed, key, patient, template, route)
            nk = norm(text)
            if nk not in seen:
                seen.add(nk)
                break
            attempt += 1
        rid = "v-t853-%02d" % i
        rows.append({"id": rid, "sample_no": 853, "input": text, "facts": facts})

    w = sys.stdout.write
    for obj in rows:
        w(json.dumps(obj) + "\n")


if __name__ == "__main__":
    main()
