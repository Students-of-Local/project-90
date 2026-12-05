#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s1273"
NAMES = ["Harbor Supply Co", "Ridgeway Foods LLC", "Alder Print Works", "Bluewater Tools Inc", "Summit Clinic Group", "Pinecrest Mill"]
QUARTERS = [("Q1", ["Q1", "first quarter"]), ("Q2", ["Q2", "second quarter"]), ("Q3", ["Q3", "third quarter"]), ("Q4", ["Q4", "fourth quarter"])]
EMPLOYEES = ["Ana Reyes", "Ben Okafor", "Chloe Lindqvist", "Dev Patel", "Elif Yildiz", "Farid Haddad", "Greta Holm"]


def h(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def pick(seq, digest, k):
    return seq[digest[k] % len(seq)]


def fmt_money(v, commas):
    if commas and abs(v) >= 1000:
        return f"{v:,}"
    return str(v)


def build(seed, n):
    d = h(seed, n)
    d2 = h(seed + 1000, n)
    name = pick(NAMES, d, 0)
    qcode, qcues = pick(QUARTERS, d, 1)
    qcue = qcues[d[2] % len(qcues)]
    count = 2 + d[3] % 4
    gross = []
    fed = []
    for i in range(count):
        g = 1500 + (d[(4 + i) % 32] * 97 + d2[i % 32] * 31) % 9000
        gross.append(g)
        fed.append(round(g * (8 + d2[(i + 5) % 32] % 10) / 100))
    rate_tenths = 62 + d[10] % 30  # e.g. 12.4 percent style
    rate = rate_tenths / 10.0
    cap = 160000 + d[11] * 300
    thresh = 300 + d[12] * 20
    commas = d[13] % 2 == 0
    prefix_name = d[14] % 2 == 0
    abbrev = d[15] % 2 == 0
    fields = {
        "employer_name": name,
        "quarter": qcode,
        "gross_wages": gross,
        "federal_withheld": fed,
        "social_security_rate": rate,
        "wage_base_cap": cap,
        "deposit_threshold": thresh,
    }
    lines = []
    lab_gross = "Gross wages (YTD qtr)" if abbrev else "Gross wages for the quarter"
    lab_fed = "Fed inc tax withheld" if abbrev else "Federal income tax withheld"
    rows = []
    for i in range(count):
        rows.append(f"  {EMPLOYEES[i % len(EMPLOYEES)]}: {lab_gross} {fmt_money(gross[i], commas)}; {lab_fed} {fmt_money(fed[i], commas)}")
    body_rows = "\n".join(rows)
    layout = d[16] % 3
    if layout == 0:
        text = (f"{name} payroll register, {qcue} of the year.\n"
                f"Employee detail:\n{body_rows}\n"
                f"Social security combined rate {rate}%. Annual wage base cap {fmt_money(cap, commas)}. "
                f"Deposit required when liability exceeds {fmt_money(thresh, commas)} dollars.")
    elif layout == 1:
        text = (f"Quarterly payroll summary for {name} covering the {qcue}.\n"
                f"Note the social security rate is {rate} percent and the per-employee wage cap is {fmt_money(cap, commas)}.\n"
                f"Deposit threshold: {fmt_money(thresh, commas)}.\n"
                f"{body_rows}")
    else:
        text = (f"Packet: [1] Payroll cover sheet - {name}, period {qcue}. "
                f"[2] Employee lines:\n{body_rows}\n"
                f"[3] Rates: SS combined {rate}%; wage base {fmt_money(cap, commas)}; deposit above {fmt_money(thresh, commas)}.")
    if prefix_name:
        text = f"{name}: " + text
    return text, fields


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t1273-{n:02d}",
            "sample_no": 1273,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
