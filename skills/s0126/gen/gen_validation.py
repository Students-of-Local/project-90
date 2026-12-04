import argparse
import hashlib
import json

SAMPLE_NO = 126

NAMES = [
    "Cedar Ridge Savings Bank",
    "Northgate Commercial Bank",
    "Lakeshore Federal Savings Bank",
    "Maple Hollow Community Bank",
    "Stonebridge Trust Bank",
    "Willow Creek Savings Bank",
    "Harborview Mutual Bank",
    "Pinecrest National Bank",
    "Riverbend Cooperative Bank",
    "Summit Grove Savings Bank",
]

VAR_WORDS = ["Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf", "Hotel", "India", "Juliet"]

LOAN_TYPES = ["commercial", "residential", "consumer"]
DOCS = ["complete", "deficient"]
COLLS = ["perfected", "unperfected"]

CUES = {
    "loan_type": {
        "commercial": ["commercial", "C&I"],
        "residential": ["residential", "mortgage"],
        "consumer": ["consumer", "auto"],
    },
    "documentation_status": {
        "complete": ["documentation complete", "fully documented"],
        "deficient": ["documentation deficient", "missing items"],
    },
    "collateral_status": {
        "perfected": ["perfected", "recorded lien"],
        "unperfected": ["unperfected", "lien not recorded"],
    },
}

def h(seed, n, key):
    return int(hashlib.sha256(f"{seed}-{n}-{key}".encode()).hexdigest(), 16)

def pick(seed, n, key, seq):
    return seq[h(seed, n, key) % len(seq)]

def fmt(v):
    return f"{v:,}"

def gen_facts(seed, n):
    name = pick(seed, n, "name", NAMES)
    cash = 1000 + h(seed, n, "cash") % 9000
    sec = 5000 + h(seed, n, "sec") % 30000
    net_loans = 20000 + h(seed, n, "netloans") % 60000
    prem = 500 + h(seed, n, "prem") % 5000
    other_assets = 200 + h(seed, n, "otherassets") % 4000
    deposits = 20000 + h(seed, n, "deposits") % 80000
    borrow = 1000 + h(seed, n, "borrow") % 10000
    other_liab = 200 + h(seed, n, "otherliab") % 3000
    equity = 1000 + h(seed, n, "equity") % 8000
    delta_assets = (h(seed, n, "delta_assets") % 5 - 2) * 50
    total_assets = cash + sec + net_loans + prem + other_assets + delta_assets
    delta_liab = (h(seed, n, "delta_liab") % 5 - 2) * 50
    total_liab = deposits + borrow + other_liab + delta_liab
    count = 3 + h(seed, n, "count") % 7
    gross = net_loans + (h(seed, n, "gross_delta") % 5 - 2) * 100
    allowance = 200 + h(seed, n, "allowance") % 1500
    ii = 2000 + h(seed, n, "ii") % 5000
    ie = 500 + h(seed, n, "ie") % 2000
    nii = 100 + h(seed, n, "nii") % 1000
    nie = 500 + h(seed, n, "nie") % 3000
    delta_net = (h(seed, n, "delta_net") % 5 - 2) * 25
    net_inc = ii - ie + nii - nie + delta_net
    lt_off = h(seed, 0, "lt_off") % 3
    doc_off = h(seed, 0, "doc_off") % 2
    coll_off = h(seed, 0, "coll_off") % 2
    loan_type = LOAN_TYPES[(n + lt_off) % 3]
    doc = DOCS[(n + doc_off) % 2]
    coll = COLLS[(n + coll_off) % 2]
    return {
        "institution": {"name": name},
        "balance_sheet": {
            "cash_and_due": cash,
            "securities": sec,
            "net_loans_stated": net_loans,
            "premises": prem,
            "other_assets": other_assets,
            "deposits": deposits,
            "borrowings": borrow,
            "other_liabilities": other_liab,
            "equity_stated": equity,
            "total_assets_stated": total_assets,
            "total_liabilities_stated": total_liab,
        },
        "loans": {
            "loan_file_count": count,
            "loan_file_gross_total": gross,
            "allowance": allowance,
            "loan_type": loan_type,
            "documentation_status": doc,
            "collateral_status": coll,
        },
        "income_expense": {
            "interest_income": ii,
            "interest_expense": ie,
            "noninterest_income": nii,
            "noninterest_expense": nie,
            "net_income_stated": net_inc,
        },
    }

def get_cues(seed, n, facts):
    lt = facts["loans"]["loan_type"]
    ds = facts["loans"]["documentation_status"]
    cs = facts["loans"]["collateral_status"]
    return {
        "loan_type": pick(seed, n, "cue_lt", CUES["loan_type"][lt]),
        "documentation_status": pick(seed, n, "cue_ds", CUES["documentation_status"][ds]),
        "collateral_status": pick(seed, n, "cue_cs", CUES["collateral_status"][cs]),
    }

def header_section(f, style, word):
    name = f["institution"]["name"]
    if style == 0:
        return f"{name}\nEXAMINATION PACKET - FILE {word}\n"
    elif style == 1:
        return f"{name}\nFinancial Condition Review - {word}\n"
    else:
        return f"{name}\nWorkpaper File {word}\n"

def bs_section(f, style):
    b = f["balance_sheet"]
    if style == 0:
        return ("BALANCE SHEET (in thousands)\n"
                f"Cash and due from banks: {fmt(b['cash_and_due'])}\n"
                f"Investment securities: {fmt(b['securities'])}\n"
                f"Net loans: {fmt(b['net_loans_stated'])}\n"
                f"Premises and equipment, net: {fmt(b['premises'])}\n"
                f"Other assets: {fmt(b['other_assets'])}\n"
                f"Total assets: {fmt(b['total_assets_stated'])}\n"
                f"Total deposits: {fmt(b['deposits'])}\n"
                f"Borrowings and federal funds purchased: {fmt(b['borrowings'])}\n"
                f"Other liabilities: {fmt(b['other_liabilities'])}\n"
                f"Total liabilities: {fmt(b['total_liabilities_stated'])}\n"
                f"Total stockholders' equity: {fmt(b['equity_stated'])}\n")
    elif style == 1:
        return ("Balance Sheet Schedule\n"
                f"  Cash and due from banks .... {fmt(b['cash_and_due'])}\n"
                f"  Securities ................ {fmt(b['securities'])}\n"
                f"  Net loans ................. {fmt(b['net_loans_stated'])}\n"
                f"  Premises, net ............. {fmt(b['premises'])}\n"
                f"  Other assets .............. {fmt(b['other_assets'])}\n"
                f"  Total assets .............. {fmt(b['total_assets_stated'])}\n"
                f"  Deposits .................. {fmt(b['deposits'])}\n"
                f"  Borrowings ................ {fmt(b['borrowings'])}\n"
                f"  Other liabilities ......... {fmt(b['other_liabilities'])}\n"
                f"  Total liabilities ......... {fmt(b['total_liabilities_stated'])}\n"
                f"  Stockholders' equity ...... {fmt(b['equity_stated'])}\n")
    else:
        return ("Assets and liabilities (thousands)\n"
                f"Cash and due | {fmt(b['cash_and_due'])}\n"
                f"Securities | {fmt(b['securities'])}\n"
                f"Net loans | {fmt(b['net_loans_stated'])}\n"
                f"Premises | {fmt(b['premises'])}\n"
                f"Other assets | {fmt(b['other_assets'])}\n"
                f"Total assets | {fmt(b['total_assets_stated'])}\n"
                f"Deposits | {fmt(b['deposits'])}\n"
                f"Borrowings | {fmt(b['borrowings'])}\n"
                f"Other liabilities | {fmt(b['other_liabilities'])}\n"
                f"Total liabilities | {fmt(b['total_liabilities_stated'])}\n"
                f"Equity | {fmt(b['equity_stated'])}\n")

def loans_section(f, style, cues):
    l = f["loans"]
    if style == 0:
        return ("LOAN DOCUMENTATION REGISTER\n"
                f"Dominant loan type: {cues['loan_type']}\n"
                f"Documentation status: {cues['documentation_status']}\n"
                f"Collateral status: {cues['collateral_status']}\n"
                f"Loan file rows listed: {l['loan_file_count']}\n"
                f"Gross principal total line: {fmt(l['loan_file_gross_total'])}\n"
                f"Allowance for loan and lease losses: {fmt(l['allowance'])}\n")
    elif style == 1:
        return ("Loan register\n"
                f"  Type: {cues['loan_type']}\n"
                f"  Documentation: {cues['documentation_status']}\n"
                f"  Collateral: {cues['collateral_status']}\n"
                f"  Files: {l['loan_file_count']}\n"
                f"  Gross total: {fmt(l['loan_file_gross_total'])}\n"
                f"  Allowance: {fmt(l['allowance'])}\n")
    else:
        return ("Loan file summary\n"
                f"Loan type | {cues['loan_type']}\n"
                f"Documentation | {cues['documentation_status']}\n"
                f"Collateral | {cues['collateral_status']}\n"
                f"Count | {l['loan_file_count']}\n"
                f"Gross total | {fmt(l['loan_file_gross_total'])}\n"
                f"Allowance | {fmt(l['allowance'])}\n")

def income_section(f, style):
    i = f["income_expense"]
    if style == 0:
        return ("INCOME AND EXPENSE (in thousands)\n"
                f"Total interest income: {fmt(i['interest_income'])}\n"
                f"Total interest expense: {fmt(i['interest_expense'])}\n"
                f"Total noninterest income: {fmt(i['noninterest_income'])}\n"
                f"Total noninterest expense: {fmt(i['noninterest_expense'])}\n"
                f"Net income: {fmt(i['net_income_stated'])}\n")
    elif style == 1:
        return ("Operating income and expense\n"
                f"  Interest income ........... {fmt(i['interest_income'])}\n"
                f"  Interest expense .......... {fmt(i['interest_expense'])}\n"
                f"  Noninterest income ........ {fmt(i['noninterest_income'])}\n"
                f"  Noninterest expense ....... {fmt(i['noninterest_expense'])}\n"
                f"  Net income ................ {fmt(i['net_income_stated'])}\n")
    else:
        return ("Income statement (thousands)\n"
                f"Interest income | {fmt(i['interest_income'])}\n"
                f"Interest expense | {fmt(i['interest_expense'])}\n"
                f"Noninterest income | {fmt(i['noninterest_income'])}\n"
                f"Noninterest expense | {fmt(i['noninterest_expense'])}\n"
                f"Net income | {fmt(i['net_income_stated'])}\n")

ORDERS = [
    [0, 1, 2],
    [1, 2, 0],
    [2, 0, 1],
    [0, 2, 1],
    [1, 0, 2],
    [2, 1, 0],
    [0, 1, 2],
    [1, 2, 0],
    [2, 0, 1],
    [0, 2, 1],
]

def build_input(f, seed, n, variant):
    cues = get_cues(seed, n, f)
    word = VAR_WORDS[variant]
    hstyle = variant % 3
    parts = [header_section(f, hstyle, word)]
    order = ORDERS[variant]
    for idx, sec in enumerate(order):
        style = (variant + idx) % 3
        if sec == 0:
            parts.append(bs_section(f, style))
        elif sec == 1:
            parts.append(loans_section(f, style, cues))
        else:
            parts.append(income_section(f, style))
    return "\n".join(parts)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()
    n_rows = args.per_task
    for n in range(n_rows):
        facts = gen_facts(args.seed, n)
        variant = n % 10
        inp = build_input(facts, args.seed, n, variant)
        row_id = "v-" + hashlib.sha256(f"{args.seed}-id-{n}".encode()).hexdigest()[:16]
        row = {
            "id": row_id,
            "sample_no": SAMPLE_NO,
            "input": inp,
            "facts": facts,
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
