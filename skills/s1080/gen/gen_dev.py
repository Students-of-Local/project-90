import argparse
import hashlib
import json

FIRST = ["Maren", "Dalton", "Priya", "Tomas", "Lena", "Omar", "Greta", "Idris", "Noelle", "Bastian",
         "Yuki", "Carmen", "Felix", "Odette", "Raj", "Sunita", "Marcus", "Elin", "Tobias", "Amara",
         "Hollis", "Wren", "Dmitri", "Paloma", "Teodor", "Imani", "Callum", "Rosalind", "Kenji", "Beatrix"]
LAST = ["Oyelaran", "Whitcombe", "Banerjee", "Kowalczyk", "Ferreira", "Lindqvist", "Abernathy", "Takahashi",
        "Delacroix", "Mbeki", "Hartigan", "Sorensen", "Villanueva", "Okafor", "Brennan", "Castellano",
        "Yamada", "Pemberton", "Nakamura", "Fitzgerald", "Rahimi", "Dunleavy", "Zielinski", "Moreau",
        "Haverford", "Quispe", "Lamont", "Adeyemi", "Stroud", "Vasquez"]
INITIALS = "ABCDEFGHJKLMNPRSTW"
PRODUCTS = ["Auto loan", "Personal loan", "Home improvement loan", "Equipment loan", "Education loan"]
PREFIX = ["LN-", "LOAN-", "CL-", "LN"]
CUES = {
    "current": ["current", "in good standing"],
    "delinquent": ["delinquent", "past due"],
    "paid_off": ["paid off", "closed"],
}
STATES = ["current", "delinquent", "paid_off"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def r(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, lst):
        return lst[self.r(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.r(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def fixc(c):
    if c % 100 != 0 and c % 10 == 0:
        c += 1
    return c


def num(c):
    return c // 100 if c % 100 == 0 else c / 100


def mt(c, comma):
    s = f"{c // 100:,}" if comma else str(c // 100)
    if c % 100:
        s += f".{c % 100:02d}"
    return "$" + s


def rate_num(h):
    if h % 100 == 0:
        return h // 100
    return h / 100


def rate_str(h):
    if h % 100 == 0:
        return str(h // 100)
    if h % 10 == 0:
        return f"{h / 100:.1f}"
    return f"{h / 100:.2f}"


def build(seed, n):
    g = R(seed, n)
    layout = n % 3
    state = STATES[(n // 3 + n + seed) % 3]
    name_first = g.r(2) == 0

    first = g.pick(FIRST)
    last = g.pick(LAST)
    if g.r(2) == 0:
        name = f"{first} {g.pick(list(INITIALS))}. {last}"
    else:
        name = f"{first} {last}"
    pre = g.pick(PREFIX)
    idnum = 20000 + (seed * 100 + n) * 1500 + g.r(1500)
    loan_id = f"{pre}{idnum}"

    orig_c = (2000 + g.r(480) * 100) * 100
    if g.r(4) == 0:
        orig_c = fixc(orig_c + 1 + g.r(98))
    T = g.pick([12, 18, 24, 36, 48, 60])
    h = 399 + g.r(1100)
    r = h / 1200.0
    pay_f = (orig_c / 100.0) * r / (1 - (1 + r) ** (-T))
    pay_c = fixc(int(round(pay_f * 100)))

    if state == "paid_off":
        pm = T
        pp_c = orig_c
    else:
        pm = 1 + g.r(T - 1)
        bal = orig_c
        for _ in range(pm):
            interest = (bal * h + 60000) // 120000
            bal -= (pay_c - interest)
        pp_c = orig_c - bal
        if pp_c <= 0:
            pp_c = 100 + g.r(5000)
        pp_c = fixc(pp_c)

    y = 2022 + g.r(4)
    first_due = f"{y}-{1 + g.r(12):02d}-{1 + g.r(28):02d}"

    cue = g.pick(CUES[state])
    pct_word = g.r(2) == 0
    rate_text = rate_str(h) + (" percent" if pct_word else "%")
    orig_t = mt(orig_c, g.r(2) == 0)
    pay_t = mt(pay_c, g.r(2) == 0)
    pp_t = mt(pp_c, g.r(2) == 0)
    branch = f"BR-{100 + g.r(800)}"
    teller = f"T{10 + g.r(80)}"
    product = g.pick(PRODUCTS)

    if layout == 0:
        cols = [
            (g.pick(["Loan ID", "Loan No."]), loan_id),
            (g.pick(["Customer", "Borrower"]), name),
            (g.pick(["Orig. principal", "Amount financed"]), orig_t),
            (g.pick(["Rate", "APR"]), rate_text),
            (g.pick(["Pmts posted", "Payments made"]), str(pm)),
            (g.pick(["Pmt amt", "Scheduled payment"]), pay_t),
            (g.pick(["Principal repaid", "Prin. paid to date"]), pp_t),
            (g.pick(["First due", "1st payment date"]), first_due),
            (g.pick(["Status", "Standing"]), cue),
            ("Branch", branch),
            ("Product", product),
            ("Teller", teller),
        ]
        cols = g.shuffle(cols)
        title = g.pick(["LOAN LEDGER EXTRACT (one account)", "Loan ledger extract - single loan, amounts in USD"])
        foot = g.pick(["Extract pulled for teller review; update the loan record accordingly.",
                       "Pulled from the servicing system for record maintenance."])
        text = title + "\n" + " | ".join(c[0] for c in cols) + "\n" + " | ".join(c[1] for c in cols) + "\n" + foot
    elif layout == 1:
        v = g.r(3)
        if v == 0 and name_first:
            text = (f"{name} borrowed {orig_t} under loan {loan_id}, charged at {rate_text} annual interest. "
                    f"The scheduled payment is {pay_t} and {pm} payments have posted so far; the first payment fell due on {first_due}. "
                    f"Over those payments {pp_t} of principal has been repaid. The loan is {cue}. "
                    f"Handled at {branch} by teller {teller}; please update the record.")
        elif v == 1:
            text = (f"Teller note for loan {loan_id}: the customer, {name}, opened a {product.lower()} with an original principal of {orig_t} at {rate_text}. "
                    f"First installment due {first_due}. Per the ledger, {pm} scheduled payments are posted at {pay_t} each, "
                    f"and principal repaid to date totals {pp_t}. Account status reads {cue}. Logged by {teller} at {branch}.")
        elif name_first:
            text = (f"{name} (loan {loan_id}) was lent {orig_t} at {rate_text} interest per year. The payment schedule starts {first_due} "
                    f"with installments of {pay_t}; the ledger shows qty {pm} payments posted and {pp_t} principal paid so far. "
                    f"The loan state is {cue}. Branch {branch}, {product.lower()}.")
        else:
            text = (f"A customer asked about loan {loan_id} at {branch}. The borrower on file is {name}, who received {orig_t} with an interest rate of {rate_text}. "
                    f"The first payment date was {first_div(first_due)}, each payment is {pay_t}, {pm} payments have been posted, "
                    f"and {pp_t} of the principal has been repaid. Standing: {cue}. Teller {teller} pulled the file.")
    else:
        head = f"{name} - loan file packet\n\n" if name_first else "Loan file packet\n\n"
        who = "" if name_first else f" | Borrower {name}"
        name_line = f"Loan {loan_id}{who} | {product} | {branch}"
        doc1 = ("--- Origination ---\n" + name_line + "\n"
                f"{g.pick(['Principal lent', 'Amount financed'])} {orig_t}; interest {rate_text} per year; "
                f"first payment due {first_due}; installment {pay_t}")
        doc2 = ("--- Payment posting summary ---\n"
                f"{g.pick(['Payments posted to date', 'Pmts posted (qty)'])}: {pm}\n"
                f"{g.pick(['Principal portion repaid to date', 'Principal paid YTD+prior'])}: {pp_t}\n"
                f"Last posting by teller {teller}")
        doc3 = ("--- Servicing flag ---\n"
                f"{g.pick(['Status', 'Loan state'])}: {cue}")
        text = head + doc1 + "\n\n" + doc2 + "\n\n" + doc3
        if name_first:
            text = text.replace(f"Loan {loan_id} | ", f"Loan {loan_id} | ", 1)

    facts = {
        "loan_id": loan_id,
        "customer_name": name,
        "original_principal": num(orig_c),
        "payments_made": pm,
        "payment_amount": num(pay_c),
        "interest_rate": rate_num(h),
        "principal_paid": num(pp_c),
        "first_due_date": first_due,
        "loan_state": state,
    }
    return {"id": f"d-s{seed}-t1080-{n:02d}", "sample_no": 1080, "input": text, "facts": facts}


def first_div(d):
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = build(a.seed, n)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
