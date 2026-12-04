import argparse
import hashlib
import json
import sys

FAMILY_ID = "s1171"
TASK_ID = "9715"
SAMPLE_NO = 1171

ACCOUNTS = [
    "Harbor Supply Co", "Northfield Parts LLC", "Maple Ridge Dental", "Bluewater Freight",
    "Cedar Point Books", "Summit Print Works", "Riverbend Farms", "Lakeside Medical Supply",
    "Orchard Lane Bakery", "Iron Gate Hardware", "Pinecrest Realty", "Westfield Office Goods",
]
DATES = ["2026-01-04", "2026-01-09", "2026-01-15", "2026-02-02", "2026-02-11", "2026-03-03", "2026-03-20"]
DEBIT_CUES = ["debit", "dr", "charge", "withdrawal"]
CREDIT_CUES = ["credit", "cr", "deposit", "payment"]


def h(seed, n, tag):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def money(x):
    s = f"{x:.2f}"
    if s.endswith(".00"):
        s = s[:-3]
    return s


def fmt_int(v, commas, seed, n):
    if commas:
        return f"{v:,}"
    return str(v)


def build(seed, n):
    account = pick(ACCOUNTS, seed, n, "acct")
    opening_cents = (h(seed, n, "open") % 900000) + 10000  # 100.00 .. 9999.99
    opening = opening_cents / 100.0
    if h(seed, n, "negsign") % 5 == 0:
        opening = -opening
    k = 2 + (h(seed, n, "k") % 4)
    txns = []
    for i in range(k):
        kind = "debit" if (h(seed, n, f"kind{i}") % 2 == 0) else "credit"
        amt_cents = (h(seed, n, f"amt{i}") % 60000) + 500
        txns.append({
            "date": pick(DATES, seed, n, f"date{i}"),
            "kind": kind,
            "amount": amt_cents / 100.0,
        })
    rate_tenths = 10 + (h(seed, n, "rate") % 150)
    rate = rate_tenths / 10.0
    sales = (h(seed, n, "sales") % 900000) + 1000
    facts = {
        "account_name": account,
        "opening_balance": opening,
        "transactions": txns,
        "commission_rate_percent": rate,
        "sales_total": float(sales),
    }

    layout = h(seed, n, "layout") % 3
    commas = h(seed, n, "commas") % 2 == 0
    abbrev = h(seed, n, "abbr") % 2 == 0
    name_first = h(seed, n, "namefirst") % 2 == 0

    def cue_word(kind):
        cues = DEBIT_CUES if kind == "debit" else CREDIT_CUES
        return cues[h(seed, n, "cue" + kind) % len(cues)]

    lines = []
    if layout == 0:
        # register table
        head = f"Ledger excerpt - {account}" if name_first else f"Monthly statement for the books; account {account}"
        lines.append(head)
        lines.append(f"Opening balance {'-' if opening < 0 else ''}{money(abs(opening))} dollars")
        lines.append("Date | Type | Amount")
        for t in txns:
            lines.append(f"{t['date']} | {cue_word(t['kind'])} | {money(t['amount'])}")
        lines.append(f"Commission rate {money(rate)}%")
        lines.append(f"Gross sales {fmt_int(sales, commas, seed, n)} dollars")
    elif layout == 1:
        # running prose
        parts = []
        if name_first:
            parts.append(f"{account} opened the period with a balance of {'-' if opening < 0 else ''}{money(abs(opening))} dollars.")
        else:
            parts.append(f"The period opened at {'-' if opening < 0 else ''}{money(abs(opening))} dollars for {account}.")
        for t in txns:
            parts.append(f"On {t['date']} there was a {cue_word(t['kind'])} of {money(t['amount'])} dollars.")
        parts.append(f"The commission rate is {money(rate)} percent.")
        parts.append(f"Gross sales came to {fmt_int(sales, commas, seed, n)} dollars.")
        if not name_first:
            parts.append(f"Account: {account}.")
        lines.append(" ".join(parts))
    else:
        # packet of short documents
        lines.append(f"Doc 1 - header: {account}" if name_first else f"Cover sheet for {account}")
        lines.append(f"Doc 2 - opening: {'-' if opening < 0 else ''}{money(abs(opening))} dollars")
        for idx, t in enumerate(txns):
            tag = "PO" if abbrev else "Entry"
            lines.append(f"Doc 3.{idx + 1} - {tag} {t['date']}: {cue_word(t['kind'])} {money(t['amount'])}")
        lines.append(f"Doc 4 - rate: {money(rate)}%")
        lines.append(f"Doc 5 - sales YTD {fmt_int(sales, commas, seed, n)}" if abbrev else f"Doc 5 - gross sales {fmt_int(sales, commas, seed, n)}")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{TASK_ID}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
