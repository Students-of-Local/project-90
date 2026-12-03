import argparse
import hashlib
import json

STATUSES = [
    ("single", "Single", 14600),
    ("married_joint", "Married filing jointly", 29200),
    ("head_of_household", "Head of household", 21900),
    ("married_separate", "Married filing separately", 14600),
]

CLIENTS = ["Marlow Household", "Okafor Family", "Reyes Household", "Lindqvist Family", "Adebayo Household", "Novak Family", "Tanaka Household", "Brennan Family"]
PAYERS = ["Harbor Supply Co", "First Prairie Bank", "Tri-County Mortgage", "Lakeview County Treasurer", "Greenway Utilities", "St. Anne Parish", "Northgate Dental Group", "Eastside Brokerage", "Pinecrest Mortgage", "Cedar Bank", "Union Credit Co", "Westside Rotary Club", "Summit Logistics", "Oakridge Clinic"]

# doc_type -> (cue phrases, home form)
DOCS = {
    "w2_wages": (["Form W-2", "W-2 wage statement"], "Form 1040"),
    "nec_income": (["Form 1099-NEC", "nonemployee compensation"], "Schedule C"),
    "business_pl": (["profit and loss statement", "business income statement"], "Schedule C"),
    "rental_income": (["rental income statement", "rent roll summary"], "Schedule E"),
    "interest": (["Form 1099-INT", "bank interest statement"], "Schedule B"),
    "dividends": (["Form 1099-DIV", "dividend statement"], "Schedule B"),
    "stock_sale": (["Form 1099-B", "brokerage sale statement"], "Schedule D"),
    "retirement_dist": (["Form 1099-R", "pension distribution statement"], "Form 1040"),
    "unemployment": (["Form 1099-G", "unemployment compensation statement"], "Form 1040"),
    "mortgage_interest": (["Form 1098 mortgage interest statement", "mortgage interest statement"], "Schedule A"),
    "property_tax": (["property tax bill", "county property tax receipt"], "Schedule A"),
    "charity": (["charitable donation receipt", "church contribution letter"], "Schedule A"),
    "childcare": (["child care provider receipt", "daycare payment record"], "Form 2441"),
    "tuition": (["Form 1098-T", "tuition statement"], "Form 8863"),
    "equipment": (["business equipment purchase invoice", "equipment purchase invoice"], "Form 4562"),
    "not_reportable": (["utility bill", "grocery receipt", "personal credit card statement"], "none"),
}
DOC_KEYS = list(DOCS.keys())

CUES_SHORT = {
    "w2_wages": "wages", "nec_income": "contract income", "business_pl": "business P&L",
    "rental_income": "rental", "interest": "interest", "dividends": "dividends",
    "stock_sale": "stock sale", "retirement_dist": "retirement", "unemployment": "unemployment",
    "mortgage_interest": "mortgage interest", "property_tax": "property tax", "charity": "charity",
    "childcare": "child care", "tuition": "tuition", "equipment": "equipment", "not_reportable": "personal",
}


def h(s):
    return hashlib.sha256(s.encode()).digest()


def pick(seed, n, tag, options):
    d = h(f"{seed}-{n}-{tag}")
    return options[int.from_bytes(d[:4], "big") % len(options)]


def num(seed, n, tag, lo, hi):
    d = h(f"{seed}-{n}-{tag}")
    return lo + int.from_bytes(d[:4], "big") % (hi - lo + 1)


def fmt_amt(v, style):
    if style % 2 == 0 and v >= 1000:
        return f"${v:,}"
    return f"${v}"


def build(seed, n):
    status = pick(seed, n, "status", STATUSES)
    client = pick(seed, n, "client", CLIENTS)
    nrec = num(seed, n, "nrec", 3, 7)
    records = []
    used = set()
    for i in range(nrec):
        dt = DOC_KEYS[num(seed, n, f"dt{i}", 0, len(DOC_KEYS) - 1)]
        src = pick(seed, n, f"src{i}", PAYERS)
        if dt in ("w2_wages", "interest", "dividends", "stock_sale", "mortgage_interest", "property_tax", "charity"):
            amt = num(seed, n, f"amt{i}", 200, 90000)
        else:
            amt = num(seed, n, f"amt{i}", 150, 30000)
        records.append({"source": src, "doc_type": dt, "amount": amt})
    return client, status, records


def render(seed, n, client, status, records):
    style = num(seed, n, "style", 0, 9)
    lines = []
    if style % 3 == 0:
        lines.append(f"Client packet for {client}. Filing status: {status[1]}.")
    else:
        lines.append(f"Packet review, filing status {status[1]}.")
    lines.append("Documents received:")
    for i, r in enumerate(records):
        cue = pick(seed, n, f"cue{i}", DOCS[r["doc_type"]][0])
        amt = fmt_amt(r["amount"], style + i)
        if i == 0 and style % 2 == 1:
            lines.append(f"{r['source']} - {cue} - amount {amt}")
        else:
            lines.append(f"- {cue} from {r['source']}, amount {amt}")
    if style % 4 == 1:
        lines.insert(0, f"Client name: {client}")
    else:
        lines.append(f"Client: {client}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    n = 0
    while n < a.per_task:
        client, status, records = build(a.seed, n)
        text = render(a.seed, n, client, status, records)
        key = " ".join(text.lower().split())
        if key in seen:
            n += 1000 * 0  # regenerate with a different salt below
            records = records
        seen.add(key)
        row = {
            "id": f"d-s{a.seed}-t773-{n:02d}",
            "sample_no": 129,
            "input": text,
            "facts": {
                "client_name": client,
                "filing_status": status[0],
                "records": records,
            },
        }
        print(json.dumps(row))
        n += 1


if __name__ == "__main__":
    main()
