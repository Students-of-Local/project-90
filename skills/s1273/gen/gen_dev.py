import argparse
import hashlib
import json
import sys

EMPLOYERS = [
    ("Harbor Supply Co", "Harbor Supply Co"),
    ("Northgate Freight LLC", "Northgate Freight LLC"),
    ("Bluebird Dental Group", "Bluebird Dental Group"),
    ("Summit Ridge Builders Inc", "Summit Ridge Builders Inc"),
    ("Olive Branch Bakery", "Olive Branch Bakery"),
    ("Keystone Print Works", "Keystone Print Works"),
]
NAMES = [
    "Ada Quill", "Tomas Reyes", "Mina Okafor", "Luca Brandt", "Priya Nandi",
    "Owen Halvorsen", "Sofia Marr", "Dev Kallur", "Irene Vos", "Marcus Teague",
    "Yuki Abara", "Felix Dorn",
]
RATE_SETS = [
    (6.2, 1.45, 0.6),
    (6.2, 1.45, 0.6),
    (6.2, 1.45, 0.8),
    (6.0, 1.45, 0.6),
]
PERIOD_ENDS = ["2026-03-31", "2026-06-30", "2026-09-30", "2026-12-31"]
DUE_DAYS = {"2026-03-31": "2026-04-30", "2026-06-30": "2026-07-31",
            "2026-09-30": "2026-10-31", "2026-12-31": "2027-01-31"}
DEPOSIT_DATES = ["2026-04-15", "2026-05-15", "2026-07-15", "2026-08-14",
                 "2026-10-15", "2027-01-15"]


def rnd(seed, n, tag, mod):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(h, 16) % mod


def money(v):
    return f"{v:,.0f}" if v >= 1000 else f"{v:.0f}"


def build(seed, n):
    emp_name, employer = EMPLOYERS[rnd(seed, n, "emp", len(EMPLOYERS))]
    ss, med, fui = RATE_SETS[rnd(seed, n, "rate", len(RATE_SETS))]
    period_end = PERIOD_ENDS[rnd(seed, n, "pe", len(PERIOD_ENDS))]
    filing_due = DUE_DAYS[period_end]
    count = 2 + rnd(seed, n, "count", 3)
    employees = []
    for i in range(count):
        name = NAMES[(rnd(seed, n, f"name{i}", len(NAMES)))]
        exempt = rnd(seed, n, f"ex{i}", 5) == 0
        gross = 800 + rnd(seed, n, f"g{i}", 220) * 100
        if exempt:
            fui_base = 0
        else:
            fui_base = min(gross, 7000 if rnd(seed, n, f"cap{i}", 2) else gross)
        wh = round(gross * (0.05 + rnd(seed, n, f"w{i}", 8) / 100), 0)
        employees.append({
            "name": name,
            "status": "exempt_from_fica" if exempt else "regular",
            "gross_wages": gross,
            "fui_wage_base": fui_base,
            "federal_withholding": wh,
        })
    ss_tax = sum(e["gross_wages"] for e in employees if e["status"] == "regular") * ss / 100
    fica_wages = sum(e["gross_wages"] for e in employees if e["status"] == "regular")
    total_wages = sum(e["gross_wages"] for e in employees)
    total_fui_wages = sum(e["fui_wage_base"] for e in employees)
    wh_total = sum(e["federal_withholding"] for e in employees)
    employee_fica = fica_wages * (ss + med) / 100
    employer_fica = employee_fica
    fui_tax = total_fui_wages * fui / 100
    liability = employee_fica + employer_fica + fui_tax + wh_total
    deposit_amounts = [round(liability * (0.5 + rnd(seed, n, f"d{j}", 40) / 100), 0)
                       for j in range(1 + rnd(seed, n, "nd", 2))]
    total_deposits = sum(deposit_amounts)
    balance = max(liability - total_deposits, 0)
    over = max(total_deposits - liability, 0)
    status = "balance_due" if balance > 0 else ("overpaid" if over > 0 else "settled")
    ddates = DEPOSIT_DATES[:len(deposit_amounts)]
    facts = {
        "employer": employer,
        "period_end": period_end,
        "filing_due": filing_due,
        "employees": employees,
        "deposits": [{"date": d, "amount": a} for d, a in zip(ddates, deposit_amounts)],
        "rates": {"ss_rate": ss, "medicare_rate": med, "fui_rate": fui},
    }
    lines = []
    if rnd(seed, n, "layout", 3) == 0:
        lines.append(f"{employer} payroll tax register, period ending {period_end}. Filing due {filing_due}.")
        lines.append(f"Rates: social security {ss}%, medicare {med}%, FUI {fui}%.")
        for e in employees:
            cue = "FICA exempt" if e["status"] == "exempt_from_fica" else "regular, FICA applies"
            lines.append(f"  {e['name']} | {cue} | gross {money(e['gross_wages'])} | FUI wages {money(e['fui_wage_base'])} | federal withholding {money(e['federal_withholding'])}")
        for d, a in zip(ddates, deposit_amounts):
            lines.append(f"Deposit {d}: {money(a)}")
    elif rnd(seed, n, "layout", 3) == 1:
        parts = [f"{employer}, quarter ending {period_end}, return due {filing_due}.",
                 f"Tax rates this period: social security {ss} percent, medicare {med} percent, federal unemployment {fui}%."]
        for e in employees:
            cue = "fica exempt" if e["status"] == "exempt_from_fica" else "regular"
            parts.append(f"{e['name']} ({cue}) earned {money(e['gross_wages'])} gross, {money(e['fui_wage_base'])} subject to FUI, with {money(e['federal_withholding'])} federal tax withheld.")
        dep = "; ".join(f"deposit on {d} of {money(a)}" for d, a in zip(ddates, deposit_amounts))
        parts.append(f"Deposits recorded: {dep}.")
        lines.append(" ".join(parts))
    else:
        lines.append(f"Packet for {employer}")
        lines.append(f"Return period ends {period_end}; due {filing_due}.")
        lines.append(f"Rate sheet: SS {ss}%, Medicare {med}%, FUI {fui}%.")
        lines.append("Wage statements:")
        for e in employees:
            cue = "FICA exempt" if e["status"] == "exempt_from_fica" else "regular"
            lines.append(f"- {e['name']}, {cue}: gross {e['gross_wages']}, FUI base {e['fui_wage_base']}, fed W/H {e['federal_withholding']}")
        lines.append("Deposit log:")
        for d, a in zip(ddates, deposit_amounts):
            lines.append(f"- {d} {a}")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t1273-{n:02d}",
            "sample_no": 1273,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
