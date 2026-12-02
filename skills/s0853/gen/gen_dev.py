import argparse
import hashlib
import json
import sys

FAMILY = "s0853"

PATIENTS = ["Maria Lopez", "James Okafor", "Priya Natarajan", "Tom Whitfield", "Aiko Tanaka", "Samuel Greene", "Fatima Haddad", "Robert Kim"]
DRUGS = ["Amoxicillin", "Lisinopril", "Metformin", "Hydrocortisone", "Insulin glargine", "Atorvastatin", "Clindamycin", "Ibuprofen"]
PRESCRIBERS = ["Dr. Ellen Park", "Dr. Victor Hale", "Dr. Nadia Brooks", "Dr. Omar Reyes", "Dr. Lin Zhao", "Dr. Grace Adeyemi"]
ROUTES = {
    "oral": ["by mouth", "oral", "PO", "tablet", "capsule"],
    "topical": ["apply", "topical", "cream", "ointment"],
    "injection": ["inject", "injection", "subcutaneous", "IM"],
    "other": ["other route"],
}


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def make_row(seed, n):
    idx = seed * 1000 + n
    route_keys = list(ROUTES.keys())
    route = route_keys[h(seed, n, "route") % len(route_keys)]
    cue = pick(ROUTES[route], seed, n, "cue")
    patient = pick(PATIENTS, seed, n, "pt")
    drug = pick(DRUGS, seed, n, "drug")
    prescriber = pick(PRESCRIBERS, seed, n, "pr")
    strength = (h(seed, n, "str") % 900) + 25
    quantity = (h(seed, n, "qty") % 1500) + 10
    if h(seed, n, "qfmt") % 2 == 0 and quantity >= 1000:
        qtext = f"{quantity:,}"
    else:
        qtext = str(quantity)
    refills = h(seed, n, "ref") % 6
    month = (h(seed, n, "m") % 12) + 1
    day = (h(seed, n, "d") % 28) + 1
    year = 2025 + (h(seed, n, "y") % 2)
    date = f"{year:04d}-{month:02d}-{day:02d}"
    abbrev = h(seed, n, "abbr") % 2 == 0
    qlabel = "qty" if abbrev else "quantity"
    rlabel = "RF" if abbrev else "refills"
    if h(seed, n, "order") % 2 == 0:
        head = f"{patient} - Rx for {drug} {strength} mg, {cue}."
    else:
        head = f"Rx for {drug} {strength} mg, {cue}, for {patient}."
    text = (
        f"{head} Written {date} by {prescriber}. "
        f"{qlabel} {qtext}, {rlabel} {refills}."
    )
    facts = {
        "patient_name": patient,
        "drug_name": drug,
        "strength_mg": strength,
        "quantity": quantity,
        "refills": refills,
        "prescriber_name": prescriber,
        "written_date": date,
        "route": route,
    }
    return text, facts, idx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts, _ = make_row(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t853-{n:02d}",
            "sample_no": 853,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
