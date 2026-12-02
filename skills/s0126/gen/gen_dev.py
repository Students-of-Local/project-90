import argparse
import hashlib
import json
import sys

INSTITUTIONS = [
    "Harbor Savings Bank",
    "Pinecrest Federal Credit Union",
    "Lakeside Trust Company",
    "Northgate Community Bank",
    "Cedar Ridge Savings",
    "Bluewater National Bank",
    "Ironwood Thrift",
    "Maple Hollow Bank",
]

ASSET_LABELS = [
    "Cash and due from banks",
    "Loans receivable",
    "Investment securities",
    "Premises and equipment",
    "Accrued interest receivable",
    "Other real estate owned",
]

LIAB_LABELS = [
    "Deposits",
    "Borrowings",
    "Accrued interest payable",
    "Subordinated debentures",
    "Other liabilities",
]

INCOME_LABELS = ["Interest income on loans", "Service charges", "Investment income"]
EXPENSE_LABELS = ["Salaries and benefits", "Occupancy expense", "Interest expense on deposits"]

DOC_CUES = {
    "complete": ["all documents on file", "complete"],
    "incomplete": ["missing", "incomplete"],
}


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def fmt_amount(v, style):
    if style % 2 == 0:
        return f"{v:,}"
    return str(v)


def build(seed, n):
    inst = INSTITUTIONS[h(seed, n, "inst") % len(INSTITUTIONS)]
    n_assets = 2 + h(seed, n, "na") % 3
    n_liab = 2 + h(seed, n, "nl") % 3
    n_loans = 1 + h(seed, n, "nloan") % 4
    style = h(seed, n, "style")

    assets = []
    for i in range(n_assets):
        label = ASSET_LABELS[(h(seed, n, f"al{i}") + i) % len(ASSET_LABELS)]
        amount = 10000 + (h(seed, n, f"aa{i}") % 900000)
        assets.append({"label": label, "amount": amount})

    liabilities = []
    for i in range(n_liab):
        label = LIAB_LABELS[(h(seed, n, f"ll{i}") + i) % len(LIAB_LABELS)]
        amount = 5000 + (h(seed, n, f"la{i}") % 800000)
        liabilities.append({"label": label, "amount": amount})

    loans = []
    for i in range(n_loans):
        loan_id = f"LN-{1000 + (h(seed, n, f'lid{i}') % 9000)}"
        doc = "complete" if h(seed, n, f"ld{i}") % 2 == 0 else "incomplete"
        loans.append({"loan_id": loan_id, "documentation": doc})

    facts = {
        "institution": inst,
        "assets": assets,
        "liabilities": liabilities,
        "loans": loans,
    }

    lines = []
    if style % 3 == 0:
        lines.append(f"{inst} - Statement of Condition extract")
    else:
        lines.append(f"Balance sheet extract for {inst}")
    lines.append("Assets:")
    for a in assets:
        lines.append(f"  {a['label']}: ${fmt_amount(a['amount'], style)}")
    lines.append("Liabilities:")
    for l in liabilities:
        lines.append(f"  {l['label']}: ${fmt_amount(l['amount'], style + 1)}")
    lines.append("Income and expense accounts (for reference, not part of the totals):")
    lines.append(f"  {INCOME_LABELS[n % len(INCOME_LABELS)]}: ${fmt_amount(4000 + h(seed, n, 'inc') % 50000, style)}")
    lines.append(f"  {EXPENSE_LABELS[n % len(EXPENSE_LABELS)]}: ${fmt_amount(3000 + h(seed, n, 'exp') % 40000, style)}")
    lines.append("Loan documentation review:")
    for ln in loans:
        cue = DOC_CUES[ln["documentation"]][h(seed, n, 'cue' + ln['loan_id']) % 2]
        if h(seed, n, 'pre') % 2 == 0:
            lines.append(f"  File {ln['loan_id']}: {cue}")
        else:
            lines.append(f"  {ln['loan_id']} review status - {cue}")

    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    for n in range(args.per_task):
        text, facts = build(seed, n)
        row = {
            "id": f"d-s{seed}-t126-{n:02d}",
            "sample_no": 126,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
