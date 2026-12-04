import argparse
import hashlib
import json
import sys

FAMILY = "s1300"

NAMES = [
    "Maren Holloway", "Desmond Achebe", "Lucia Ferreira", "Tobias Lindqvist",
    "Priya Raman", "Gregor Vance", "Amara Okafor", "Elena Brandt",
    "Jonas Whitfield", "Soraya Haddad", "Ruben Calloway", "Hana Kobayashi",
]

LIMITS = {
    1: 24000, 2: 32400, 3: 40800, 4: 49200, 5: 57600, 6: 66000, 7: 74400, 8: 82800,
}

STYLES = ["register", "prose", "packet"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_money(v, n):
    if n % 2 == 0:
        return f"${v:,}"
    return f"${v}"


def build(seed, n):
    k = h(seed, n)
    name = NAMES[k % len(NAMES)]
    size = 1 + (h(seed, n, "size") % 6)
    limit = LIMITS[size]
    # alternate eligible / ineligible, varied percentages incl. boundary
    mode = h(seed, n, "mode") % 5
    if mode == 0:
        income = limit
    elif mode == 1:
        income = limit + 1 + (h(seed, n, "d") % 4000)
    else:
        income = int(limit * (0.35 + (h(seed, n, "f") % 60) / 100))
    style = STYLES[n % 3]
    fmt_m = n % 2
    inc_txt = fmt_money(income, fmt_m)
    lim_txt = fmt_money(limit, fmt_m + 1)
    if style == "register":
        text = (
            f"Intake register row: {name} | household persons: {size} | "
            f"current-year gross household income: {inc_txt} | "
            f"program limit table, size {size}: {lim_txt}"
        )
    elif style == "prose":
        text = (
            f"Participant {name} reports {size} persons in the home and gross annual "
            f"household income of {inc_txt} this year. The limit table lists {lim_txt} "
            f"for a household of {size}."
        )
    else:
        text = (
            f"Packet p.1: applicant {name}, persons in household {size}. "
            f"Packet p.2: income (current year, gross) {inc_txt}. "
            f"Packet p.3: program limit for {size} persons {lim_txt}."
        )
    facts = {
        "participant_name": name,
        "household_size": size,
        "annual_income": income,
        "income_limit": limit,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t1300-{n:02d}",
            "sample_no": 1300,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
