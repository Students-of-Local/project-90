import argparse
import hashlib
import json

FORBID = ["ok", "over", "flag", "review", "clear", "within", "approv", "author", "budget", "signed", "exceed", "under"]


def clean(words):
    return [w for w in words if not any(f in w.lower() for f in FORBID)]


PLACES = clean(["Westfield", "Northgate", "Elm Park", "Lakeview", "Bayside", "Stonebridge", "Ridgemont", "Sunnydale", "Harbor Point", "Pinecrest", "Redwood", "Fairview", "Granite Hill", "Willow Bend", "Ashford", "Larkspur"])
DTYPES = clean(["Dining Services", "Campus Cafeteria", "Food Service Unit", "Kitchen Operations", "Hospital Nutrition Services", "Catering Division", "Student Dining Hall", "Meal Program"])
PFIRST = clean(["Riverside", "Oakgate", "Summit", "Harbor", "Maple", "Cedar", "Stonebridge", "Lakeshore", "Pinecrest", "Redwood", "Fairview", "Granite", "Willow", "Copperfield", "Ashford", "Meadowlark", "Larkspur", "Brightwater", "Highmark", "Tidewater"])
PSECOND = clean(["Produce", "Linens", "Dairy", "Provisions", "Seafood", "Bakery Supply", "Beverage Co", "Equipment Repair", "Paper Goods", "Pest Control", "Meats", "Wholesale Foods", "Uniform Service", "Dishware", "Janitorial Supply", "Fuel Depot"])
APPROVERS = clean(["R. Delgado", "T. Marsh", "S. Nguyen", "A. Patel", "M. Ortega", "J. Lindqvist", "K. Brandt", "L. Haddad", "D. Kowalski", "P. Whitcomb", "S. Okafor"])
ROLES = clean(["Servers", "Kitchen aides", "Prep staff", "Dishwashers", "Shift supervisors", "Catering crew", "Cashiers", "Bakers", "Dining room hosts", "Stock clerks"])

AUTH_YES = ["approved by {a}", "authorized", "signed off by {a}", "authorized by {a}"]
AUTH_NO = ["no approval on file", "not approved", "no approval"]
FIT_YES = ["within budget", "under line", "within line"]
FIT_NO = ["over budget", "exceeds line", "over line"]
ST_OK = ["ok", "cleared"]
ST_FLAG = ["flag", "review"]
CAPLABELS = ["cap", "limit", "ceiling", "maximum"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def r(self, m):
        self.c += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).hexdigest()
        return int(d[:12], 16) % m

    def pick(self, lst):
        return lst[self.r(len(lst))]


def money(v, st):
    s = f"{v:,}" if (st & 1 and v >= 1000) else str(v)
    if st & 2:
        s = "$" + s
    return s


def build(seed, n):
    r = R(seed, n)
    dept = r.pick(PLACES) + " " + r.pick(DTYPES)
    appr = (180 + r.r(900)) * 500
    frac = 35 + r.r(75)
    total = appr * frac // 100
    k = 2 + r.r(4)
    ws = [1 + r.r(9) for _ in range(k)]
    sw = sum(ws)
    parts = [(total * w // sw) // 10 * 10 for w in ws[:-1]]
    parts.append(total - sum(parts))
    roles = []
    while len(roles) < k:
        x = r.pick(ROLES)
        if x not in roles:
            roles.append(x)

    ntx = 2 + r.r(5)
    if r.r(9) == 0:
        ntx = 1
    payees = []
    while len(payees) < ntx:
        x = r.pick(PFIRST) + " " + r.pick(PSECOND)
        if x not in payees:
            payees.append(x)

    style = r.r(4)
    datestyle = r.r(2)
    po_word = "PO" if r.r(2) else "purchase order"
    ytd = r.r(2)
    caplabel = r.pick(CAPLABELS)
    layout = r.r(3)
    ref = 1000 + r.r(9000)

    def date():
        m = 1 + r.r(12)
        d = 1 + r.r(28)
        if datestyle:
            return f"2024-{m:02d}-{d:02d}"
        return f"{m:02d}/{d:02d}"

    txs = []
    for p in payees:
        cap = (4 + r.r(180)) * 50
        mode = r.r(5)
        if mode < 2:
            amt = max(50, cap * (55 + r.r(40)) // 100)
        elif mode == 2:
            amt = cap
        else:
            amt = cap * (103 + r.r(45)) // 100
        fit = "within" if amt <= cap else "over"
        auth = "yes" if r.r(100) < 62 else "no"
        status = "flag" if (auth == "no" or fit == "over") else "ok"
        ap = r.pick(APPROVERS)
        if auth == "yes":
            aph = r.pick(AUTH_YES).format(a=ap)
        else:
            aph = r.pick(AUTH_NO)
        fph = r.pick(FIT_YES) if fit == "within" else r.pick(FIT_NO)
        sph = r.pick(ST_OK) if status == "ok" else r.pick(ST_FLAG)
        txs.append({"payee": p, "amount": amt, "authorized": auth, "budget_line": fit,
                    "status": status, "_cap": cap, "_aph": aph, "_fph": fph, "_sph": sph,
                    "_date": date(), "_po": 4000 + r.r(5000)})

    m = lambda v: money(v, style)
    aprlabel = r.pick(["Appropriation for the period", "Total budget appropriation", "Approp."])
    totlabel = "Total payroll YTD" if ytd else "Total payroll recorded to date"
    lines = []
    if layout == 0:
        lines.append(f"{dept} budget and payroll register REG-{ref}, period ending {txs[0]['_date']}")
        lines.append(f"{aprlabel}: {m(appr)}")
        lines.append("")
        lines.append("Payroll records")
        for ro, pv in zip(roles, parts):
            lines.append(f"  {ro}: {m(pv)}")
        lines.append(f"  {totlabel}: {m(total)}")
        lines.append("")
        lines.append("Transactions")
        for t in txs:
            lines.append(f"  {t['_date']}  {po_word} {t['_po']}  {t['payee']}  paid {m(t['amount'])}  {caplabel} {m(t['_cap'])}  {t['_aph']}; {t['_fph']}; status {t['_sph']}")
        lines.append("")
        lines.append("Manager to confirm each item before month-end close.")
    elif layout == 1:
        lines.append(f"Month-end packet REG-{ref} for {dept}, prepared by the unit manager.")
        lines.append("")
        lines.append(f"{aprlabel} {m(appr)}.")
        lines.append("")
        lines.append("Payroll register:")
        for ro, pv in zip(roles, parts):
            lines.append(f"{ro} | {m(pv)}")
        lines.append(f"{totlabel} | {m(total)}")
        lines.append("")
        lines.append("Transaction register:")
        lines.append(f"Date | {po_word} | Payee | Amount | {caplabel.capitalize()} | Sign-off | Fit | Status")
        for t in txs:
            lines.append(f"{t['_date']} | {t['_po']} | {t['payee']} | {m(t['amount'])} | {m(t['_cap'])} | {t['_aph']} | {t['_fph']} | {t['_sph']}")
    else:
        if r.r(2):
            lines.append(f"{dept}: audit of the spending file REG-{ref}.")
        else:
            lines.append(f"Re: audit of the spending file REG-{ref} for {dept}.")
        pr = "; ".join(f"{ro} {m(pv)}" for ro, pv in zip(roles, parts))
        lines.append(f"The {aprlabel.lower()} is {m(appr)}. Payroll records show {pr}. {totlabel} is {m(total)}.")
        lines.append("Transactions in register order:")
        for i, t in enumerate(txs, 1):
            lines.append(f"{i}. On {t['_date']}, {po_word} {t['_po']} to {t['payee']} for {m(t['amount'])} against a {caplabel} of {m(t['_cap'])}; {t['_aph']}; {t['_fph']}; register status {t['_sph']}.")
    text = "\n".join(lines)
    facts = {
        "department": dept,
        "appropriation": appr,
        "payroll_total": total,
        "transactions": [{k: t[k] for k in ("payee", "amount", "authorized", "budget_line", "status")} for t in txs],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t12-{n:02d}", "sample_no": 12, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
