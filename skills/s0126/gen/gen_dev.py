import argparse
import hashlib
import json
import sys

TASK_STATEMENT = "Review balance sheets, operating income and expense accounts, and loan documentation to confirm institution assets and liabilities."

NAMES = ["Harbor Savings Bank", "Pinecrest Trust", "Valley Federal Bank", "Oakridge Savings", "Cedar Lake Bank", "Northfield Trust", "Bluestem Savings Bank", "Granite Ridge Bank"]
STATUS = ["complete", "exceptions_noted", "incomplete"]
CUES = {
    "complete": ["fully documented", "complete file"],
    "exceptions_noted": ["exceptions noted", "minor exceptions"],
    "incomplete": ["documentation missing", "incomplete file"],
}


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seed, n, k, options):
    return options[h(seed, n, k) % len(options)]


def amt(seed, n, k, lo, hi):
    return lo + h(seed, n, k) % (hi - lo)


def fmt(v, commas):
    return f"{v:,}" if commas else str(v)


def make_case(seed, n):
    name = pick(seed, n, 0, NAMES)
    cash = amt(seed, n, 1, 1000000, 9000000)
    loans = amt(seed, n, 2, 10000000, 60000000)
    sec = amt(seed, n, 3, 2000000, 20000000)
    oth_a = amt(seed, n, 4, 200000, 3000000)
    deposits = amt(seed, n, 5, 20000000, 80000000)
    borrow = amt(seed, n, 6, 1000000, 10000000)
    oth_l = amt(seed, n, 7, 100000, 2000000)
    equity = amt(seed, n, 8, 1000000, 9000000)
    ii = amt(seed, n, 9, 500000, 5000000)
    ie = amt(seed, n, 10, 100000, 2000000)
    nii = amt(seed, n, 11, 100000, 1000000)
    nie = amt(seed, n, 12, 300000, 3000000)
    dloans = amt(seed, n, 13, 10, 200)
    dbal = amt(seed, n, 14, 500000, 20000000)
    status = pick(seed, n, 15, STATUS)
    commas = h(seed, n, 16) % 2 == 0
    cue = pick(seed, n, 17, CUES[status])
    layout = h(seed, n, 18) % 3
    f = lambda v: fmt(v, commas)

    if layout == 0:
        text = (f"Ledger extract for {name}. Cash and due from banks {f(cash)} dollars; net loans {f(loans)}; "
                f"securities {f(sec)}; other assets {f(oth_a)}. Deposits {f(deposits)}, borrowings {f(borrow)}, "
                f"other liabilities {f(oth_l)}, stockholders equity {f(equity)}. Income: interest income {f(ii)}, "
                f"interest expense {f(ie)}, noninterest income {f(nii)}, noninterest expense {f(nie)}. "
                f"Loan file: {dloans} loans documented totaling {f(dbal)} dollars, review {cue}.")
    elif layout == 1:
        text = (f"Packet for {name}\n"
                f"BS cash {f(cash)} | loans net {f(loans)} | securities {f(sec)} | other assets {f(oth_a)}\n"
                f"BS deposits {f(deposits)} | borrowings {f(borrow)} | other liab {f(oth_l)} | equity {f(equity)}\n"
                f"IS int inc {f(ii)} | int exp {f(ie)} | nonint inc {f(nii)} | nonint exp {f(nie)}\n"
                f"Loan file: documented loans {dloans}, documented balance {f(dbal)}, status {cue}")
    else:
        text = (f"Examiner notes for {name}. Assets: cash {f(cash)}, net loans {f(loans)}, securities {f(sec)}, "
                f"other {f(oth_a)}. Liabilities: deposits {f(deposits)}, borrowed funds {f(borrow)}, other {f(oth_l)}; "
                f"equity {f(equity)}. Period income {f(ii)} interest and {f(nii)} noninterest; period expense "
                f"{f(ie)} interest and {f(nie)} noninterest. Sampled loan file shows {dloans} documented loans, "
                f"balance {f(dbal)}; {cue}.")

    facts = {
        "institution": {"name": name},
        "balance_sheet": {"cash": cash, "loans_net": loans, "securities": sec, "other_assets": oth_a,
                          "deposits": deposits, "borrowings": borrow, "other_liabilities": oth_l, "equity": equity},
        "income_statement": {"interest_income": ii, "interest_expense": ie,
                             "noninterest_income": nii, "noninterest_expense": nie},
        "loan_file": {"documented_loans": dloans, "documented_balance": dbal, "review_status": status},
    }
    return text, facts


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--per-task", type=int, required=True)
    a = p.parse_args()
    sample_nos = [126]
    for sn in sample_nos:
        for n in range(a.per_task):
            text, facts = make_case(a.seed, sn * 1000 + n)
            row = {"id": f"d-s{a.seed}-t{sn}-{n:02d}", "sample_no": sn, "input": text, "facts": facts}
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
