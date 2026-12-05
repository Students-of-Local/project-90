import argparse
import hashlib
import json
import datetime

DOCS = ["damage_claim", "credit_inquiry", "billing_inquiry", "invoice", "service_complaint"]
SUBJ = ["damaged_goods", "duplicate_charge", "wrong_amount", "late_delivery", "missing_item"]
DOCCUES = {
    "damage_claim": ["damage claim", "damaged on arrival"],
    "credit_inquiry": ["credit inquiry", "credit request"],
    "billing_inquiry": ["billing inquiry", "billing question"],
    "invoice": ["invoice", "bill for"],
    "service_complaint": ["service complaint", "complaint about service"],
}
SUBCUES = {
    "damaged_goods": ["arrived damaged", "damaged goods"],
    "duplicate_charge": ["charged twice", "duplicate charge"],
    "wrong_amount": ["wrong amount", "incorrect total"],
    "late_delivery": ["arrived late", "late delivery"],
    "missing_item": ["missing item", "not received"],
}
PREF = {
    "damage_claim": "damaged_goods",
    "credit_inquiry": "wrong_amount",
    "billing_inquiry": "duplicate_charge",
    "invoice": "wrong_amount",
    "service_complaint": "late_delivery",
}
A = ["Harbor", "Cedar", "Northgate", "Brightwater", "Ironwood", "Maple", "Summit", "Redstone", "Lakeshore", "Pinecrest",
     "Silverline", "Granite", "Willow", "Eastbridge", "Copperfield", "Highland", "Marlow", "Stonebrook", "Oakridge",
     "Fairview", "Tidewater", "Alder", "Kestrel", "Juniper", "Bayside", "Crestline", "Hollis", "Dunmore", "Ravenel", "Westfield"]
B = ["Supply", "Freight", "Foods", "Textiles", "Hardware", "Printing", "Tools", "Packaging", "Electric", "Medical",
     "Furniture", "Paper", "Logistics", "Plastics", "Fabrication", "Garden", "Optical", "Auto Parts", "Office Products", "Chemical"]
C = ["Co", "LLC", "Inc", "Ltd", "Corp", "Company", "Group", "LP"]
FIRST = ["Dana", "Luis", "Priya", "Marcus", "Elena", "Tomas", "Hana", "Owen", "Nadia", "Felix"]
LAST = ["Whitfield", "Okafor", "Brandt", "Nakamura", "Larsen", "Mbeki", "Duval", "Castellano", "Reyes", "Hollander"]
REGIONS = ["Midwest", "Gulf Coast", "Northeast", "Mountain", "Pacific", "Southern"]
DESCS = ["steel brackets", "label printer", "copy paper cartons", "safety gloves", "toner cartridges", "desk lamps",
         "packing tape", "pallet shelving", "storage bins", "work benches"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PREFIXES = ["INV", "CLM", "CS", "BQ", "CR", "TKT"]


class R:
    def __init__(self, seed, n, att):
        self.seed = seed
        self.n = n
        self.att = att
        self.k = 0

    def i(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.att}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, L):
        return L[self.i(len(L))]

    def chance(self, a, b):
        return self.i(b) < a

    def shuffle(self, L):
        L = list(L)
        for j in range(len(L) - 1, 0, -1):
            k = self.i(j + 1)
            L[j], L[k] = L[k], L[j]
        return L


def money(cents, comma, sign):
    d, cn = divmod(cents, 100)
    ds = f"{d:,}" if comma else str(d)
    return f"{sign}{ds}.{cn:02d}"


def lay_table(c, r):
    cols = [(c["lab_ref"], c["ref"]), (c["lab_date"], c["date"]), (c["lab_billed"], c["billed"]),
            (c["lab_paid"], c["paid"]), (c["lab_win"], c["win_val"]), (c["acct_h"], c["acct"]), ("Rep", c["rep"])]
    if not c["name_first"]:
        cols.append((c["lab_cust"], c["name"]))
    cols = r.shuffle(cols)
    head = " | ".join(h for h, _ in cols)
    row = " | ".join(v for _, v in cols)
    if c["name_first"]:
        title = f"{c['name']} - customer account packet, {c['region']} desk"
    else:
        title = r.pick(["Customer account packet", "Correspondence work file", "Accounts receivable case sheet"]) + f", {c['region']} desk"
    lines = [title, head, row, f"Order lines ({c['po_w']} {c['po']}, shipped {c['ship']}):"]
    lines += ["  - " + it for it in c["items"]]
    tail = [f"{c['lab_type']}: {c['dtcue']}", f"{c['lab_sub']}: {c['subcue']}"]
    tail = r.shuffle(tail)
    lines += tail
    lines.append(f"Handled by {c['rep']}; letter goes out through the {c['region']} office.")
    return "\n".join(lines)


def lay_prose(c, r):
    nm = c["name"]
    rw = r.pick(["reference", "case number", "file number", "ticket"])
    if c["name_first"]:
        s0 = r.pick([
            f"{nm}, {c['acct_w']} {c['acct']}, has a file open under {rw} {c['ref']} that needs a letter out this week.",
            f"{nm} is on {c['acct_w']} {c['acct']}; the file is logged as {rw} {c['ref']} for the {c['region']} desk this week.",
        ])
    else:
        s0 = r.pick([
            f"The {c['region']} desk opened {rw} {c['ref']} for {nm}, {c['acct_w']} {c['acct']}, and a letter has to go out this week.",
            f"Today's mail file concerns {nm}, {c['acct_w']} {c['acct']}, logged under {rw} {c['ref']} by {c['rep']}.",
        ])
    pd = r.pick(c["date_words"])
    s_date = r.pick([
        f"The {pd} is {c['date']} per the ledger copy.",
        f"Per the ledger copy it was billed on {c['date']} and shipped {c['ship']}.",
    ])
    b, p = c["billed"], c["paid"]
    s_money = r.pick([
        f"The order was billed at {b} in total, and {p} has been paid so far.",
        f"Amount billed {b}; amount paid to date {p}; the balance is still unresolved.",
        f"Ledger: {b} billed, {p} paid, per the {c['po_w']} {c['po']} order.",
    ])
    d = c["days"]
    s_win = r.pick([
        f"Allow {d} days for a response from receipt of this packet.",
        f"The reply must go out within {d} days of receipt.",
        f"Response window is {d} days.",
    ])
    s_type = r.pick([
        f"Correspondence type: {c['dtcue']}, as tagged by the mailroom.",
        f"Please classify the letter as {c['dtcue']} when you file it.",
        f"The mailroom tag reads {c['dtcue']} for this one.",
    ])
    s_sub = r.pick([
        f"Issue noted by the customer: {c['subcue']}, per the intake note.",
        f"The intake note says the problem is {c['subcue']} on this order.",
        f"Reason logged: {c['subcue']}, so the letter should address that.",
    ])
    s_items = f"Lines: {'; '.join(c['items'])}, all on {c['po_w']} {c['po']}, shipped {c['ship']}."
    mid = r.shuffle([s_date, s_money, s_win, s_type, s_sub, s_items])
    return s0 + " " + " ".join(mid)


def lay_packet(c, r):
    nm = c["name"]
    if c["name_first"]:
        master = f"{nm} - customer master\n{c['acct_h']}: {c['acct']} | Region: {c['region']} | Rep: {c['rep']}"
    else:
        master = f"[Customer master]\n{c['lab_cust']}: {nm}\n{c['acct_h']}: {c['acct']}; region {c['region']}; rep {c['rep']}"
    billing = (f"[Order and billing copy]\n{c['lab_ref']}: {c['ref']}\n{c['lab_date']}: {c['date']}\n"
               f"{c['po_w']} {c['po']}, shipped {c['ship']}\n" + "\n".join(c["items"]) +
               f"\n{c['lab_billed']}: {c['billed']}")
    ledger = (f"[Payments ledger]\nPosted against {c['ref']}: {c['lab_paid']} {c['paid']} as of month end\n"
              f"Collections hold: none")
    email = (f"[Customer email]\nHi, {c['contact']} here. On the {c['po_w']} {c['po']} order we have this problem: "
             f"{c['subcue']} - please get back to us soon, thanks")
    slip = f"[Clerk work slip]\n{c['lab_type']}: {c['dtcue']}\n{c['lab_win']}: {c['win_val']}"
    others = r.shuffle([billing, ledger, email, slip])
    docs = [master] + others if c["name_first"] else r.shuffle([master] + others)
    return "\n---\n".join(docs)


def build(seed, i, att):
    r = R(seed, i, att)
    dt = DOCS[(i + 2 * seed) % 5]
    dtcue = r.pick(DOCCUES[dt])
    sj = PREF[dt] if r.chance(1, 2) else r.pick(SUBJ)
    subcue = r.pick(SUBCUES[sj])
    name = r.pick(A) + " " + (r.pick(B) + " " if r.chance(3, 4) else "") + r.pick(C)
    pre = r.pick(PREFIXES)
    shape = r.i(3)
    if shape == 0:
        ref = f"{pre}-{10000 + r.i(89999)}"
    elif shape == 1:
        ref = f"{pre}-{25 + r.i(2)}-{r.i(9000) + 100:04d}"
    else:
        ref = f"{pre}-{r.i(9000) + 100:05d}"
    lo, hi = [(8000, 99999), (100000, 499999), (500000, 1499999), (1000000, 4500000)][r.i(4)]
    billed_c = lo + r.i(hi - lo)
    if r.chance(1, 4):
        billed_c -= billed_c % 100
    elif r.chance(1, 4):
        billed_c -= billed_c % 50
    mode = r.i(6)
    if mode in (0, 1):
        paid_c = billed_c
    elif mode == 2:
        paid_c = 0
    elif mode == 3:
        paid_c = billed_c * (30 + r.i(60)) // 100
    elif mode == 4:
        paid_c = 2 * billed_c if sj == "duplicate_charge" else billed_c // 2
    else:
        paid_c = max(0, billed_c - 100 * (1 + r.i(20)))
    comma = r.chance(1, 2)
    sign = r.pick(["$", "$", "", "USD "])
    billed = money(billed_c, comma, sign)
    paid = money(paid_c, comma, sign)
    base = datetime.date(2025, 1, 1) + datetime.timedelta(days=r.i(700))
    date = base.isoformat()
    sd = base - datetime.timedelta(days=2 + r.i(8))
    ship = f"{sd.day} {MON[sd.month - 1]}"
    days = r.pick([5, 7, 10, 14, 15, 21, 30, 45, 60])
    # line items summing to billed
    k = 2 + r.i(2)
    if k == 2:
        a = billed_c * (25 + r.i(50)) // 100
        parts = [a, billed_c - a]
    else:
        a = billed_c * (15 + r.i(30)) // 100
        b = (billed_c - a) * (25 + r.i(50)) // 100
        parts = [a, b, billed_c - a - b]
    descs = r.shuffle(DESCS)[:k]
    qty_w = r.pick(["qty", "quantity"])
    style = r.i(2)
    items = []
    for d, p in zip(descs, parts):
        q = 1 + r.i(24)
        m = money(p, comma, sign)
        items.append(f"{q} x {d} {m}" if style == 0 else f"{d}, {qty_w} {q}, {m}")
    first = r.pick(FIRST)
    contact = first + " " + r.pick(LAST)
    rep = r.pick(FIRST)[0] + ". " + r.pick(LAST)
    inv = dt == "invoice"
    date_labs = ["Inv date", "Billed on", "Date billed", "Billing date"] + (["Invoice date"] if inv else [])
    date_words = ["billing date", "date billed"] + (["invoice date"] if inv else [])
    ref_labs = ["Ref", "Reference no.", "Case #", "File ref", "Ticket"] + (["Invoice no."] if inv else [])
    billed_labs = ["Billed", "Amount billed", "Total billed", "Charged"] + (["Invoice total"] if inv else [])
    paid_labs = ["Paid", "Amount paid", "Payments received", "Remitted to date"]
    win_opts = [("Response window", f"{days} days"), ("Reply within", f"{days} days"),
                ("Response window (days)", f"{days}")]
    lab_win, win_val = r.pick(win_opts)
    c = {
        "name": name, "ref": ref, "dtcue": dtcue, "subcue": subcue, "billed": billed, "paid": paid,
        "date": date, "days": days, "ship": ship, "items": items, "contact": contact, "rep": rep,
        "region": r.pick(REGIONS), "acct": str(20000 + r.i(79999)), "po": f"PO-{1000 + r.i(8999)}",
        "acct_w": r.pick(["acct", "account"]), "acct_h": r.pick(["Acct", "Account no."]),
        "po_w": r.pick(["PO", "purchase order"]),
        "name_first": r.chance(2, 5),
        "lab_ref": r.pick(ref_labs), "lab_date": r.pick(date_labs), "date_words": date_words,
        "lab_billed": r.pick(billed_labs), "lab_paid": r.pick(paid_labs),
        "lab_win": lab_win, "win_val": win_val,
        "lab_cust": r.pick(["Customer", "Bill-to", "Account name", "Sold-to"]),
        "lab_type": r.pick(["Correspondence type", "Letter type", "Filed under"]),
        "lab_sub": r.pick(["Issue noted", "Reported problem", "Reason logged"]),
    }
    lay = (i + seed) % 3
    if lay == 0:
        text = lay_table(c, r)
    elif lay == 1:
        text = lay_prose(c, r)
    else:
        text = lay_packet(c, r)
    facts = {
        "reference_number": ref,
        "customer_name": name,
        "document_type": dt,
        "subject": sj,
        "amount_billed": round(billed_c / 100, 2),
        "amount_paid": round(paid_c / 100, 2),
        "invoice_date": date,
        "response_window_days": days,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        att = 0
        while True:
            text, facts = build(a.seed, i, att)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            att += 1
        row = {"id": f"d-s{a.seed}-t1184-{i:02d}", "sample_no": 1184, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
