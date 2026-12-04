import argparse
import hashlib
import json

A = ["Cedar Ridge", "Maple Hollow", "Lakeview", "Northgate", "Stonebridge", "Riverbend",
     "Alder Point", "Copper Mesa", "Willow Creek", "Harbor Light", "Pinecrest", "Summit Oak"]
B = ["Savings Bank", "Trust Company", "Community Bank", "Bank", "Trust"]
BORR = ["Ames Hardware", "K. Ortega", "Delta Freight", "Pell Dental Group", "R. Nakamura", "Birch Farms",
        "Tolliver Storage", "M. Lindqvist", "Quarry Street Cafe", "Novak Plumbing", "S. Adeyemi",
        "Greenway Nursery", "Fulton Auto Repair", "H. Brandt", "Oakley Bakery", "Ridge Logistics"]
TYPES = ["commercial", "auto", "mortgage", "agricultural", "line of credit"]


def build(seed, i):
    def R(k, m):
        return int(hashlib.sha256(f"{seed}-{i}-{k}".encode()).hexdigest(), 16) % m

    st = R(0, 3)

    def F(v):
        s = f"{abs(v):,}" if st else str(abs(v))
        if st == 2 and v >= 0:
            s = "$" + s
        return ("-" if v < 0 else "") + s

    inst = A[(i * 5 + seed * 3 + R(1, 12)) % 12] + " " + B[(i + seed + R(2, 5)) % 5]
    assets = (R(3, 90000) + 5000) * 1000
    if i % 7 == 3:
        equity = -(R(4, 300) + 10) * 1000
    else:
        equity = assets * (6 + R(4, 10)) // 100 // 1000 * 1000
    liab = assets - equity
    mismatch = (i % 4 == 1) or R(5, 5) == 0
    if mismatch:
        d = (R(6, 50) + 1) * 1000
        liab += d if R(7, 2) else -d
    income = (R(8, 4000) + 500) * 1000
    noi = (R(9, 900) - 250) * 1000
    exp = income - noi
    count = 4 + R(10, 11)
    missing = 0 if i % 3 == 0 else 1 + R(11, min(4, count - 1))
    doc = count - missing
    status = "complete" if missing == 0 else "incomplete"
    cue = (["all files complete", "complete"] if missing == 0 else ["files outstanding", "incomplete"])[R(12, 2)]
    year = 2021 + R(13, 4)

    la = ["Total assets", "TOTAL ASSETS", "Assets, total"][R(14, 3)]
    ll = ["Total liabilities", "Liabilities, total", "TOTAL LIABILITIES"][R(15, 3)]
    le = ["Total equity", "Total capital", "Equity, total"][R(16, 3)]
    ln = ["Net operating income", "Net operating income (NOI)", "Operating income less operating expenses"][R(17, 3)]
    cash = assets * 8 // 100 // 1000 * 1000
    nl = assets * 60 // 100 // 1000 * 1000
    dep = liab * 80 // 100 // 1000 * 1000

    order = sorted(range(count), key=lambda j: R(100 + j, 1000))
    miss = set(order[:missing])
    rows = []
    for j in range(count):
        lid = "LN-" + str(2000 + R(300 + j, 7000) + j * 13)
        who = BORR[(R(400 + j, 16) + j) % 16]
        ty = TYPES[R(500 + j, 5)]
        amt = (R(600 + j, 900) + 50) * 1000
        stt = (["missing", "pending"][R(700 + j, 2)]) if j in miss else "on file"
        rows.append((lid, who, ty, F(amt), stt))

    fv = R(18, 3)
    if fv == 0:
        foot = f"Files listed: {count} | on file: {doc} | missing: {missing}"
    elif fv == 1:
        foot = f"Loan files (qty) {count}; documented {doc}; missing or pending {missing}"
    else:
        foot = f"Total loan files {count}, of which {doc} are on file and {missing} are missing or pending"
    sline = ["Register footer status: ", "Overall documentation status: "][R(19, 2)] + cue

    layout = (i + seed) % 3
    if layout == 0:
        t = [f"{inst} - examination workpapers" if R(30, 2) else f"Examination workpapers, {inst}",
             f"BALANCE SHEET EXTRACT (as of {year}-12-31)",
             f"Cash and due from banks | {F(cash)}",
             f"Net loans | {F(nl)}",
             f"{la} | {F(assets)}",
             f"Deposits | {F(dep)}"]
        if R(31, 2):
            t += [f"{ll} | {F(liab)}", f"{le} | {F(equity)}"]
        else:
            t += [f"{le} | {F(equity)}", f"{ll} | {F(liab)}"]
        t += ["INCOME AND EXPENSE SCHEDULE (YTD)",
              f"Operating income | {F(income)}",
              f"Operating expenses | {F(exp)}",
              f"{ln} | {F(noi)}",
              "LOAN DOCUMENTATION REGISTER",
              "File | Borrower | Type | Principal | Documentation"]
        t += [" | ".join(r) for r in rows]
        t += [foot, sline]
        return "\n".join(t)
    if layout == 1:
        lst = "; ".join(f"{r[0]} {r[1]} ({r[2]}, {r[3]}) {r[4]}" for r in rows)
        return (f"Examiner's note on file: at {year}-12-31, {inst} reported {la.lower()} of {F(assets)} against "
                f"{ll.lower()} of {F(liab)}, with {le.lower()} at {F(equity)}; net loans were {F(nl)} and deposits {F(dep)}. "
                f"For the year to date (YTD), operating income came to {F(income)} and operating expenses to {F(exp)}, "
                f"so {ln.lower() if ln[0] != 'N' or True else ln} was {F(noi)}. "
                f"The loan documentation register reads as follows: {lst}. {foot}. {sline}.")
    t = [f"=== Document 1: Cover memo ===",
         f"Re: {inst}, examination cycle {year}. Scope: balance sheet, income and expense schedule, loan files.",
         f"=== Document 2: Balance sheet extract ({year}-12-31) ===",
         f"Cash and due from banks {F(cash)}", f"Net loans {F(nl)}", f"Deposits {F(dep)}",
         f"{ll}: {F(liab)}", f"{le}: {F(equity)}", f"{la}: {F(assets)}",
         "=== Document 3: Income and expense schedule (YTD) ===",
         f"Operating income: {F(income)}", f"Operating expenses: {F(exp)}", f"{ln}: {F(noi)}",
         "=== Document 4: Loan documentation register ==="]
    t += [f"{r[0]}, {r[1]}, {r[2]}, principal {r[3]}, documentation {r[4]}" for r in rows]
    t += [foot, sline]
    return "\n".join(t)


def facts_for(seed, i, text):
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        text, facts = build2(a.seed, i)
        print(json.dumps({"id": f"d-s{a.seed}-t126-{i:02d}", "sample_no": 126,
                          "input": text, "facts": facts}))


def build2(seed, i):
    # recompute the facts with the same derivations as build()
    def R(k, m):
        return int(hashlib.sha256(f"{seed}-{i}-{k}".encode()).hexdigest(), 16) % m
    inst = A[(i * 5 + seed * 3 + R(1, 12)) % 12] + " " + B[(i + seed + R(2, 5)) % 5]
    assets = (R(3, 90000) + 5000) * 1000
    if i % 7 == 3:
        equity = -(R(4, 300) + 10) * 1000
    else:
        equity = assets * (6 + R(4, 10)) // 100 // 1000 * 1000
    liab = assets - equity
    if (i % 4 == 1) or R(5, 5) == 0:
        d = (R(6, 50) + 1) * 1000
        liab += d if R(7, 2) else -d
    noi = (R(9, 900) - 250) * 1000
    count = 4 + R(10, 11)
    missing = 0 if i % 3 == 0 else 1 + R(11, min(4, count - 1))
    facts = {"institution": inst, "total_assets": assets, "total_liabilities": liab,
             "total_equity": equity, "net_operating_income": noi, "loan_count": count,
             "loans_documented": count - missing, "loans_missing_documentation": missing,
             "documentation_status": "complete" if missing == 0 else "incomplete"}
    return build(seed, i), facts


if __name__ == "__main__":
    main()
