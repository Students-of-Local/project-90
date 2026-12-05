import argparse
import hashlib
import json
import sys

FAMILY = "s1223"

FIRST = ["Maren", "Tobias", "Priya", "Lucas", "Ingrid", "Derek", "Amara", "Hector", "Yuki", "Owen"]
LAST = ["Holloway", "Okafor", "Brandt", "Castillo", "Lindqvist", "Mensah", "Ferreira", "Nakamura", "Dunleavy", "Ruiz"]
STREETS = ["218 Alder Street", "77 Quarry Road", "4102 Birch Lane", "9 Mill Court", "540 Ridge Avenue"]
CITIES = [("Brookfield", "OH", "44102"), ("Pinecrest", "TX", "75001"), ("Lakeview", "WA", "98101"), ("Harlow", "NC", "27510")]
BANKS = ["Harbor Savings Bank", "Northgate Credit Union", "Cedar Trust", "Bluepeak Bank"]
DEPTS = ["Fulfillment Operations", "Accounts Payable", "Facilities", "Customer Care"]
TITLES = ["Inventory Clerk", "Billing Specialist", "Maintenance Tech", "Support Agent"]
ETYPES = [("full-time", ["full-time", "full time", "FT"]), ("part-time", ["part-time", "part time", "PT"]), ("temporary", ["temporary", "temp", "seasonal"])]
FREQS = [("weekly", ["weekly"]), ("biweekly", ["biweekly", "every two weeks"]), ("semimonthly", ["semimonthly", "twice a month"]), ("monthly", ["monthly"])]
FILING = [("single", ["single"]), ("married", ["married"]), ("head_of_household", ["head of household", "HOH"])]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seed, n, k, seq):
    return seq[h(seed, n, k) % len(seq)]


def money(v, commas):
    if commas:
        return f"${v:,}"
    return f"${v}"


def build(seed, n):
    first = pick(seed, n, 1, FIRST)
    last = pick(seed, n, 2, LAST)
    street = pick(seed, n, 3, STREETS)
    city, state, zipc = pick(seed, n, 4, CITIES)
    bank = pick(seed, n, 5, BANKS)
    dept = pick(seed, n, 6, DEPTS)
    title = pick(seed, n, 7, TITLES)
    etype, ecues = pick(seed, n, 8, ETYPES)
    freq, fcues = pick(seed, n, 9, FREQS)
    fstat, scues = pick(seed, n, 10, FILING)
    method = "hourly" if h(seed, n, 11) % 2 == 0 else "salary"
    if method == "hourly":
        rate = 15 + h(seed, n, 12) % 30 + (h(seed, n, 13) % 100) / 100
        rate = round(rate, 2)
        mcue = ["hourly", "per hour"][h(seed, n, 14) % 2]
        rate_text = f"{rate:.2f} {mcue}"
    else:
        rate = 40000 + (h(seed, n, 12) % 80000)
        rate = int(rate // 100 * 100)
        mcue = ["salary", "annual"][h(seed, n, 14) % 2]
        rate_text = money(rate, h(seed, n, 15) % 2 == 0) + f" {mcue}"
    hours = 80 if freq in ("biweekly",) else (40 if freq == "weekly" else 86)
    ssn4 = f"{h(seed, n, 16) % 10000:04d}"
    acct4 = f"{h(seed, n, 17) % 10000:04d}"
    dob = f"{1960 + h(seed, n, 18) % 40}-{1 + h(seed, n, 19) % 12:02d}-{1 + h(seed, n, 20) % 28:02d}"
    start = f"2026-{1 + h(seed, n, 21) % 12:02d}-{1 + h(seed, n, 22) % 28:02d}"
    dd = h(seed, n, 23) % 2 == 0
    dd_text = "direct deposit: yes" if dd else "direct deposit: no"
    dd_val = "yes" if dd else "no"
    fn = f"{first} {last}"

    style = (seed + n) % 3
    if style == 0:
        text = (f"{fn} | SSN ending {ssn4} | DOB {dob} | {street}, {city}, {state} {zipc}\n"
                f"Start {start} | {dept} | {title} | {etype} ({ecues[0]})\n"
                f"Pay: {rate_text}, paid {fcues[0]}, standard {hours} hours per period\n"
                f"W-4: {scues[0]}, allowances {h(seed, n, 24) % 5}\n"
                f"Bank: {bank} acct ending {acct4}; {dd_text}")
        allow = h(seed, n, 24) % 5
    elif style == 1:
        allow = h(seed, n, 24) % 5
        text = (f"Onboarding packet. Employee {fn} (last 4 of SSN {ssn4}), born {dob}, lives at {street} in {city}, {state}, postal code {zipc}. "
                f"Joining {dept} as {title} on {start}; the role is {ecues[1]}. "
                f"Compensation {rate_text}, {fcues[0]} pay cycle, {hours} standard hours a cycle. "
                f"Tax form: {scues[0]} with {allow} allowance(s). Banking at {bank}, account ending {acct4}, {dd_text}.")
    else:
        allow = h(seed, n, 24) % 5
        text = (f"Document A - personal data\nName: {fn}\nSSN last four: {ssn4}\nDate of birth: {dob}\nAddress: {street}\n{city}, {state} {zipc}\n\n"
                f"Document B - job terms\nStart date: {start}\nDepartment: {dept}\nTitle: {title}\nType: {ecues[2]}\n"
                f"Rate: {rate_text}\nFrequency: {fcues[-1]}\nHours per period: {hours}\n\n"
                f"Document C - withholding and banking\nFilling status: {scues[0]}\nAllowances: {allow}\n"
                f"Bank: {bank}\nAccount ending: {acct4}\n{dd_text}")

    facts = {
        "employee": {
            "full_name": fn,
            "ssn_last4": ssn4,
            "date_of_birth": dob,
            "address_line": street,
            "city": city,
            "state": state,
            "postal_code": zipc,
        },
        "employment": {
            "start_date": start,
            "department": dept,
            "job_title": title,
            "employment_type": etype,
        },
        "pay": {
            "pay_method": method,
            "pay_rate": rate,
            "pay_frequency": freq,
            "standard_hours": hours,
        },
        "tax_setup": {
            "federal_filing_status": fstat,
            "federal_allowances": allow,
        },
        "bank": {
            "bank_name": bank,
            "account_last4": acct4,
            "direct_deposit": dd_val,
        },
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    seen = set()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{FAMILY}-{n:02d}",
            "sample_no": 1223,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
