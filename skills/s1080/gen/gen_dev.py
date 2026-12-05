import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1080
TASK_ID = "2567"

NAMES = ["Harbor Supply Co", "Maple Ridge Farms", "Northgate Dental LLC", "Pilar Okafor",
         "Redwood Tutoring", "Ilse Varga", "Summit Auto Body", "Chen and Park Bakery",
         "Delta Print Works", "Oren Lindqvist"]
STATUSES = [
    ("current", ["current", "up to date", "in good standing"]),
    ("late", ["late", "past due", "delinquent"]),
    ("paid_off", ["paid off", "fully repaid", "closed - paid"]),
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_money(x, commas):
    if commas:
        return f"{x:,}"
    return str(x)


def build(seed, n):
    k = h(seed, n)
    name = NAMES[k % len(NAMES)]
    principal = 2000 + (h(seed, n, "p") % 98) * 1000
    rate = [3, 4, 5, 6, 7, 8][h(seed, n, "r") % 6]
    term = [12, 24, 36, 48, 60][h(seed, n, "t") % 5]
    paid = h(seed, n, "m") % (term + 1)
    st_key, st_cues = STATUSES[h(seed, n, "s") % len(STATUSES)]
    if paid == term:
        st_key, st_cues = STATUSES[2]
    status_word = st_cues[h(seed, n, "w") % len(st_cues)]
    commas = (h(seed, n, "c") % 2) == 0
    layout = h(seed, n, "l") % 3
    p_str = fmt_money(principal, commas)
    if layout == 0:
        text = (f"Loan register extract. Borrower: {name}. Original principal {p_str} dollars at "
                f"{rate}% annual rate over {term} scheduled monthly payments. Payments made to date: "
                f"{paid}. Record status: {status_word}.")
    elif layout == 1:
        text = (f"| Account | Borrower | Principal | Rate | Term (mo) | Paid | Status |\n"
                f"| L-{n:04d} | {name} | {p_str} | {rate}% | {term} | {paid} | {status_word} |")
    else:
        text = (f"Packet: (1) cover note for servicing file L-{n:04d}. (2) Amortization inputs: "
                f"{name}, principal {p_str}, interest {rate} percent a year, {term} months, "
                f"{paid} payments received. (3) Servicing status line: {status_word}.")
    facts = {
        "customer": {"name": name},
        "loan": {
            "principal": principal,
            "annual_rate_percent": rate,
            "term_months": term,
            "payments_made": paid,
            "status_text": status_word,
        },
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for i in range(a.per_task):
        text, facts = build(a.seed, i)
        row = {
            "id": f"d-s{a.seed}-t{SAMPLE_NO}-{i:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
