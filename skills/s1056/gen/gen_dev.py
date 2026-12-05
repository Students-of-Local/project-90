import argparse
import hashlib
import json
import sys

CATS = ["office_supplies", "travel", "software", "utilities"]

POOLS = {
    "office_supplies": [
        "Printer toner cartridges",
        "Copy paper reams",
        "Letterhead stationery order",
        "Refill toner for front office printer",
        "Recycled paper for warehouse printers",
        "Branded stationery and envelopes",
        "Spare color toner set",
        "Legal pad paper, bulk pack",
    ],
    "travel": [
        "Round-trip airfare to Denver",
        "Client site visit hotel stay",
        "Reimbursed mileage for audit visits",
        "Change fee on rebooked airfare",
        "Regional conference hotel, two nights",
        "Conference airfare, Chicago",
        "Branch inspection mileage claim",
        "Training trip hotel and parking",
    ],
    "software": [
        "Team license renewal",
        "Annual license for design tool",
        "Analytics subscription, monthly",
        "Project tracker saas fee",
        "CRM saas seats",
        "Cloud storage subscription",
        "Additional license seats",
        "Accounting plug-in subscription",
    ],
    "utilities": [
        "Main office electric bill",
        "Sewer and water charges",
        "Branch office internet service",
        "Warehouse electric service",
        "Upgrade to fiber internet",
        "Break room water delivery",
        "Parking garage electric charges",
        "Office internet circuit",
    ],
}

CREDIT = {
    "office_supplies": "Credit memo for returned paper reams",
    "travel": "Refund on cancelled airfare",
    "software": "Credit for unused license seats",
    "utilities": "Billing credit for overpaid electric",
}

VENDORS = {
    "office_supplies": ["Harbor Supply Co", "Pinecrest Office Depot", "Lumen Office Goods", "Tidewater Supply"],
    "travel": ["Skyline Travel Group", "Cobalt Journeys", "Meridian Trip Services", "Larkspur Travel"],
    "software": ["Brightwave Systems", "Quillon Cloud", "Nimbus Works", "Parallax Digital"],
    "utilities": ["Northgate Power and Light", "Clearwell Utilities", "Summit Telecom", "Pioneer Telecom"],
}

RANGES = {
    "office_supplies": (18, 900),
    "travel": (60, 4800),
    "software": (90, 9500),
    "utilities": (40, 3200),
}

PFX = ["VCH", "PV", "APV", "DOC"]
NAMES = ["R. Okafor", "M. Lindqvist", "T. Alvarez", "S. Nakamura", "J. Brennan", "P. Dlamini"]
ENTITIES = ["Cedar Ridge Distribution", "Blue Mesa Clinics", "Alder Point Logistics",
            "Fernhill Dental Group", "Oakmoor Builders", "Sable Creek Foods"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ORD = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def int(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], "big") % m

    def choice(self, seq):
        return seq[self.int(len(seq))]

    def shuffle(self, seq):
        seq = list(seq)
        for i in range(len(seq) - 1, 0, -1):
            j = self.int(i + 1)
            seq[i], seq[j] = seq[j], seq[i]
        return seq


def fmt(cents, comma, dollar, plainwhole):
    neg = cents < 0
    c = abs(cents)
    d, cc = divmod(c, 100)
    ds = f"{d:,}" if comma else str(d)
    s = f"{ds}.{cc:02d}"
    if cc == 0 and plainwhole:
        s = ds
    if neg:
        return "-" + s
    return ("$" + s) if dollar else s


def make_lines(r):
    nl = 2 + r.int(6)
    used = set()
    lines = []
    for _ in range(nl):
        cat = CATS[r.int(4)]
        pool = [d for d in POOLS[cat] if d not in used]
        desc = pool[r.int(len(pool))]
        used.add(desc)
        lo, hi = RANGES[cat]
        cents = lo * 100 + r.int((hi - lo) * 100)
        if r.int(3) == 0:
            cents -= cents % 100
            if cents <= 0:
                cents = lo * 100
        vendor = r.choice(VENDORS[cat])
        lines.append({"description": desc, "category": cat, "cents": cents, "vendor": vendor})
    if r.int(6) == 0:
        i = r.int(nl)
        cat = lines[i]["category"]
        lines[i]["description"] = CREDIT[cat]
        lines[i]["cents"] = -(2000 + r.int(30000))
    # make sure at least two categories appear
    if len(set(l["category"] for l in lines)) < 2:
        l = lines[-1]
        cat = CATS[(CATS.index(l["category"]) + 1 + r.int(3)) % 4]
        lo, hi = RANGES[cat]
        l["category"] = cat
        l["description"] = r.choice(POOLS[cat])
        l["cents"] = lo * 100 + r.int((hi - lo) * 100)
        l["vendor"] = r.choice(VENDORS[cat])
    return lines


def layout_table(r, docno, period, lines, F):
    dl = r.choice(["Voucher no.", "Doc #", "VCH ref", "Document No"])
    pl = r.choice(["Posting period", "Period", "Post to period"])
    head = [f"{dl}: {docno}", f"{pl}: {period}",
            f"Entity: {r.choice(ENTITIES)}", f"Prepared by: {r.choice(NAMES)}"]
    head = r.shuffle(head)
    out = []
    if r.int(3) > 0:
        out.append(r.choice(["Voucher register extract", "AP voucher packet - lines for coding",
                             "Accounts payable voucher detail"]))
    out.extend(head)
    out.append("")
    use_po = r.int(2) == 0
    ref_label = "PO" if use_po else r.choice(["Invoice ref", "Inv #"])
    desc_label = r.choice(["Description", "Item", "Memo"])
    amt_label = r.choice(["Amount", "Amt (USD)", "Charge", "Line total"])
    ven_label = r.choice(["Vendor", "Payee"])
    cols = [("Ln", lambda i, l, rf: str(i + 1))]
    mid = [(ven_label, lambda i, l, rf: l["vendor"]),
           (ref_label, lambda i, l, rf: rf[i])]
    cols.extend(r.shuffle(mid))
    da = [(desc_label, lambda i, l, rf: l["description"]),
          (amt_label, lambda i, l, rf: fmt(l["cents"], F["comma"], F["dollar"], F["plain"]))]
    if r.int(3) == 0:
        da = da[::-1]
    cols.extend(da)
    if r.int(2) == 0:
        qty_label = r.choice(["Qty", "Quantity"])
        pos = r.int(len(cols) + 1)
        qvals = [1 + r.int(12) for _ in lines]
        cols.insert(pos, (qty_label, lambda i, l, rf, qv=qvals: str(qv[i])))
    refs = []
    for _ in lines:
        if use_po:
            refs.append(str(10000 + r.int(89999)))
        else:
            refs.append(f"INV-{1000 + r.int(9000)}")
    out.append(" | ".join(c[0] for c in cols))
    for i, l in enumerate(lines):
        out.append(" | ".join(c[1](i, l, refs) for c in cols))
    out.append("")
    out.append(r.choice(["Code each line per the company coding procedure before posting.",
                         "Lines to be coded under the standard AP coding procedure.",
                         "Approved for coding; no tax lines on this voucher."]))
    return "\n".join(out)


def layout_prose(r, docno, period, lines, F):
    v = r.int(3)
    if v == 0:
        s = f"{docno} was routed to the AP desk this morning for posting in period {period}. "
    elif v == 1:
        s = f"Accounts payable passed along voucher {docno} with posting period {period}. "
    else:
        s = f"Please code the attached voucher, number {docno}, to period {period}. "
    s += f"It carries {len(lines)} lines from the vendor invoices. "
    parts = []
    for i, l in enumerate(lines):
        a = fmt(l["cents"], F["comma"], F["dollar"], F["plain"])
        o = ORD[i]
        d = l["description"]
        w = l["vendor"]
        t = r.int(3)
        if t == 0:
            parts.append(f'{o} is "{d}" from {w}, billed at {a} on its invoice.')
        elif t == 1:
            parts.append(f'{o}: {w} charged {a} on the invoice for "{d}".')
        else:
            parts.append(f'{o} line reads "{d}" ({w}) and comes to {a} in total on the invoice.')
    s += " ".join(parts)
    s += " " + r.choice(["Please follow the company coding procedure for each one.",
                         "Code them the way we always do under the AP procedure.",
                         f"Thanks, {r.choice(NAMES)}."])
    return s


def layout_packet(r, docno, period, lines, F):
    docs = []
    i = 0
    while i < len(lines):
        k = 1 + r.int(2)
        chunk = lines[i:i + k]
        i += k
        mo = r.choice(MONTHS)
        day = 1 + r.int(28)
        hd = f"INVOICE INV-{1000 + r.int(9000)} | {chunk[0]['vendor']} | dated {mo} {day}"
        style = r.int(2)
        body = []
        for l in chunk:
            a = fmt(l["cents"], F["comma"], F["dollar"], F["plain"])
            if style == 0:
                body.append(f"  {l['description']} ..... {a}")
            else:
                body.append(f"  Item: {l['description']} / charge {a}")
        docs.append(hd + "\n" + "\n".join(body))
    cv = r.int(3)
    if cv == 0:
        cover = (f"{docno} - VOUCHER COVER SHEET\nPosting period: {period}\n"
                 f"Invoices attached: {len(docs)}\nPrepared by: {r.choice(NAMES)}")
    elif cv == 1:
        cover = (f"VOUCHER COVER SHEET\nVoucher no: {docno}\nPeriod: {period}\n"
                 f"Entity: {r.choice(ENTITIES)}")
    else:
        cover = (f"Memo to AP clerk: please code the invoices below and post to {period}. "
                 f"Voucher number {docno}. Use the standard company coding procedure.")
    parts = [cover] + docs
    if r.int(2) == 0:
        parts = docs + [cover]
    return "\n\n---\n\n".join(parts)


def build(seed, n):
    r = R(seed, n)
    docno = f"{PFX[r.int(4)]}-{1000 + r.int(9000)}"
    period = f"{2025 + r.int(2)}-{1 + r.int(12):02d}"
    lines = make_lines(r)
    F = {"comma": r.int(2) == 0, "dollar": r.int(2) == 0, "plain": r.int(2) == 0}
    layout = (n + seed) % 3
    if layout == 0:
        text = layout_table(r, docno, period, lines, F)
    elif layout == 1:
        text = layout_prose(r, docno, period, lines, F)
    else:
        text = layout_packet(r, docno, period, lines, F)
    facts_lines = []
    for l in lines:
        c = l["cents"]
        amt = c // 100 if c % 100 == 0 else round(c / 100, 2)
        facts_lines.append({"description": l["description"], "category": l["category"], "amount": amt})
    facts = {"document_no": docno, "period": period, "lines": facts_lines}
    return {"id": f"d-s{seed}-t1056-{n:02d}", "sample_no": 1056, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
