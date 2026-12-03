#!/usr/bin/env python3
# Development case generator for family s1300.
# Prints JSON lines with input and facts; the answer key computes expected output.
import argparse
import hashlib
import json
import sys

FAMILY = "s1300"

FIRST = ["Maria", "Tomas", "Aisha", "Kenji", "Priya", "Lucas", "Grace", "Omar", "Helena", "Dmitri", "Ruth", "Samuel"]
LAST = ["Lindqvist", "Okafor", "Nakamura", "Petrova", "Alvarez", "Brennan", "Haddad", "Kowalski", "Mensah", "Duarte", "Fischer", "Oyelaran"]

SIZE_LIMITS = {
    1: 30000, 2: 39000, 3: 49000, 4: 58000,
    5: 67000, 6: 76000, 7: 85000, 8: 94000,
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_money(v, commas):
    return f"${v:,}" if commas else f"${v}"


def build(seed, n):
    k = h(seed, n)
    name = f"{FIRST[k % len(FIRST)]} {LAST[(k // 7) % len(LAST)]}"
    size = 1 + (k // 13) % 8
    limit = SIZE_LIMITS[size]
    # Alternate eligible / not eligible, with varied margins, boundary included.
    mode = (k // 97) % 5
    if mode == 0:
        income = limit  # exactly at limit -> eligible
    elif mode == 1:
        income = limit + 1 + (k // 3) % 4000  # just over -> not eligible
    elif mode == 2:
        income = max(0, limit - 1 - (k // 5) % 15000)
    elif mode == 3:
        income = limit + 500 + (k // 11) % 20000
    else:
        income = max(0, limit - 200 - (k // 17) % 8000)
    income = int(income)
    commas = (k // 19) % 2 == 0
    name_first = (k // 23) % 2 == 0
    abbrev = (k // 29) % 2 == 0
    layout = (k // 31) % 3
    cue = (k // 37) % 2

    inc_s = fmt_money(income, commas)
    lim_s = fmt_money(limit, commas)

    if layout == 0:
        text = (
            f"Program intake register, row {n}.\n"
            f"Applicant: {name} | Household members: {size} | "
            f"Gross annual household income: {inc_s} | "
            f"Program income limit for household of {size}: {lim_s}\n"
        )
    elif layout == 1:
        text = (
            f"Applicant {name} submitted a weatherization application. "
            f"The household has {size} persons, reporting gross annual income of {inc_s}. "
            f"The posted income limit for a household of {size} is {lim_s}."
        )
    else:
        text = (
            f"Packet item A: application cover sheet, applicant {name}.\n"
            f"Packet item B: household roster lists {size} persons.\n"
            f"Packet item C: income worksheet, gross annual income {inc_s} "
            f"(annualized from {'YTD' if abbrev else 'year-to-date'} figures).\n"
            f"Packet item D: program limit table, household of {size}: {lim_s}."
        )
    if name_first:
        text = f"{name}. " + text
    if abbrev and layout != 2:
        text = text.replace("Gross annual household income", "Gross annual HH income")

    if cue:
        status = "eligible" if income <= limit else "not_eligible"
    else:
        status = "eligible" if income <= limit else "not_eligible"

    facts = {
        "applicant_name": name,
        "household_size": size,
        "gross_annual_income": income,
        "income_limit": limit,
    }
    return {
        "id": f"d-s{seed}-t1300-{n:02d}",
        "sample_no": 1300,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = build(args.seed, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
