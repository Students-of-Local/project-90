import argparse
import hashlib
import json
import sys

FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Lena", "Kwame", "Ingrid", "Hiro", "Solveig", "Ravi"]
LAST = ["Okafor", "Bellweather", "Nakamura", "Ferreira", "Lindqvist", "Adeyemi", "Ostrowski", "Chandra", "Moreau", "Halvorsen"]
BANKS = ["Harbor Supply Co", "Northfield Credit Union", "Pinecrest Savings", "Riverbend Bank", "Summit Federal"]
STATUS = [("single", ["single"]), ("married", ["married"]), ("head_of_household", ["head of household"])]
HEALTH = [("none", ["declined", "no coverage"]), ("employee_only", ["employee only"]), ("family", ["family coverage", "family plan"])]
PAYCUE = {"hourly": ["hourly", "per hour"], "salaried": ["salaried", "per year"]}

def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)

def pick(seed, n, k, lst):
    return lst[h(seed, n, k) % len(lst)]

def money(v):
    return f"{v:,}" if h(0, 0, 0) and False else str(v)

def build(seed, n):
    first = pick(seed, n, 1, FIRST)
    last = pick(seed, n, 2, LAST)
    eid = f"E-{40000 + h(seed, n, 3) % 9000}"
    pay_type = ["hourly", "salaried"][h(seed, n, 4) % 2]
    if pay_type == "hourly":
        rate = round(18 + (h(seed, n, 5) % 2000) / 100, 2)
        hours = pick(seed, n, 6, [30, 32, 35, 36, 38, 40])
    else:
        rate = 42000 + (h(seed, n, 5) % 90) * 1000
        hours = pick(seed, n, 6, [37.5, 40, 40])
    st_name, st_cues = STATUS[h(seed, n, 7) % 3]
    allow = h(seed, n, 8) % 5
    hp_name, hp_cues = HEALTH[h(seed, n, 9) % 3]
    ret = [0, 2, 3, 4, 5, 6, 8][h(seed, n, 10) % 7]
    last4 = f"{1000 + h(seed, n, 11) % 9000}"
    bank = pick(seed, n, 12, BANKS)
    month = 1 + h(seed, n, 13) % 12
    day = 1 + h(seed, n, 14) % 28
    date = f"2026-{month:02d}-{day:02d}"
    pcue = pick(seed, n, 15, PAYCUE[pay_type])
    scue = pick(seed, n, 16, st_cues)
    hcue = pick(seed, n, 17, hp_cues)
    rate_s = f"{rate:,}" if pay_type == "salaried" and h(seed, n, 18) % 2 else str(rate)
    if pay_type == "salaried":
        pay_line = f"Offer: {pcue} compensation ${rate_s} annual, {hours} hours per week scheduled."
    else:
        pay_line = f"Offer: ${rate} {pcue}, {hours} hours per week scheduled."
    if h(seed, n, 19) % 2:
        name_line = f"{first} {last} | ID {eid} | pay basis {pcue}"
    else:
        name_line = f"Hire record ({eid}): employee {first} {last}, pay basis {pcue}."
    text = (
        f"NEW HIRE PACKET\n{name_line}\n{pay_line}\n"
        f"W-4: filing status {scue}, allowances claimed {allow}.\n"
        f"Benefits: health election {hcue}; retirement deferral {ret}% of gross pay.\n"
        f"Direct deposit: {bank}, account ending {last4}.\n"
        f"First day of work: {date}."
    )
    facts = {
        "employee": {"first_name": first, "last_name": last, "employee_id": eid, "pay_type": pay_type},
        "pay": {"rate": rate, "hours_per_week": hours},
        "tax": {"filing_status": st_name, "allowances": allow},
        "deductions": {"health_plan": hp_name, "retirement_pct": ret},
        "bank": {"account_last4": last4, "bank_name": bank},
        "start_date": date,
    }
    return text, facts

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t1223-{n:02d}", "sample_no": 1223, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")

if __name__ == "__main__":
    main()
