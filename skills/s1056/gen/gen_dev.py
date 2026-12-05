import argparse
import hashlib
import json


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def u(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], 'big') % m

    def pick(self, seq):
        return seq[self.u(len(seq))]

    def chance(self, pct):
        return self.u(100) < pct

    def shuffle(self, seq):
        a = list(seq)
        for i in range(len(a) - 1, 0, -1):
            j = self.u(i + 1)
            a[i], a[j] = a[j], a[i]
        return a


class C:
    commas = False
    dollar = False


CATS = ["office_supplies", "postage_shipping", "utilities", "rent", "repairs",
        "travel_meals", "software", "professional_fees", "equipment", "other"]
BIG = ("equipment", "software", "professional_fees")

DESC = {
    "office_supplies": ["Black toner cartridges", "A4 copy paper, five reams", "Ballpoint pens, box",
                        "Letter size file folders", "Heavy duty staples"],
    "postage_shipping": ["Bulk mail postage", "Same-day courier delivery", "Inbound freight charges",
                         "Outbound parcel delivery"],
    "utilities": ["Monthly electricity charge", "Quarterly water and sewer", "Business internet service",
                  "Winter natural gas"],
    "rent": ["Office rent for the period", "Forklift rental, weekly", "Storage unit lease",
             "Copier lease payment"],
    "repairs": ["Air conditioner repair", "Forklift maintenance contract", "Printer servicing visit",
                "Roof repair at loading dock"],
    "travel_meals": ["Return airfare to client", "Overnight hotel stay", "Taxi from airport",
                     "Client meals", "Reimbursed mileage"],
    "software": ["Annual accounting software license", "Monthly project tracker subscription",
                 "Design software seats"],
    "professional_fees": ["Outside legal fees", "Year-end audit fieldwork", "Process consulting hours"],
    "equipment": ["Business laptop", "Standard desktop computer", "Widescreen monitor",
                  "Adjustable standing desk"],
    "other": ["Miscellaneous charges", "Sundry items", "Miscellaneous small purchases", "Sundry fees"],
}

TITLES = {
    "invoice": ["VENDOR INVOICE", "TAX INVOICE"],
    "credit_memo": ["CREDIT MEMO", "CREDIT NOTE"],
    "expense_report": ["EXPENSE REPORT", "EXPENSE CLAIM"],
}
PREFIX = {
    "invoice": ["INV-", "VI-", "SI-", "BILL-"],
    "credit_memo": ["CM-", "CN-", "CRN-"],
    "expense_report": ["EXP-", "ER-", "EXC-"],
}
DEPTS = [("sales", "Sales"), ("operations", "Operations"), ("operations", "Ops"),
         ("administration", "Administration"), ("administration", "Admin"),
         ("warehouse", "Warehouse"), ("warehouse", "Whse")]

V1 = ["Harbor", "Northgate", "Birchwood", "Calder", "Summit", "Redfern", "Lakeside", "Ironbridge",
      "Brightwell", "Cobalt", "Westvale", "Tamarack", "Oakline", "Pinecrest", "Stonebrook",
      "Fairmont", "Granite Peak", "Kestrel", "Larkspur", "Meridian", "Quarry Hill", "Sable Creek"]
V2 = ["Supply Co", "Trading Ltd", "Partners LLP", "Industries", "Group", "Associates", "Wholesale",
      "Logistics Ltd", "Provisions Inc", "Office Furniture", "Distributors"]
E1 = ["Dana", "Marisol", "Teodor", "Imani", "Corwin", "Priya", "Lucan", "Odessa", "Hugo", "Selene",
      "Anwar", "Ilka"]
E2 = ["Whitfield", "Quade", "Lindqvist", "Okonkwo", "Varga", "Hollis", "Marsh", "Pellegrin", "Ashdown",
      "Kowalczyk", "Tran", "Mbeki"]
STREETS = ["Orchard Lane", "Quarry Road", "Elm Court", "Mill Street", "Harvest Way", "Ridge Avenue",
           "Beacon Drive"]
TOWNS = ["Dunmore", "Fairhaven", "Ashgrove", "Linwood", "Marlow"]


def money(ctx, c):
    whole, frac = divmod(c, 100)
    s = f"{whole:,}" if ctx.commas else str(whole)
    s += f".{frac:02d}"
    return ("$" if ctx.dollar else "") + s


def gen_amount(rng, cat, expense):
    r = rng.u(100)
    if r < 12:
        return 1, rng.pick([100000, 99999, 100001, 100000, 99950, 100050])
    if r < 30 or (cat in BIG and r < 55):
        unit = 100000 + rng.u(700000)
        qty = 1
    elif expense:
        unit = 450 + rng.u(40000)
        qty = 1
    else:
        qty = 1 + rng.u(9)
        unit = 250 + rng.u(25000)
    if rng.chance(35):
        unit = max(100, unit - unit % 100)
    return qty, unit


def build_doc(rng, vendors, nums):
    r = rng.u(10)
    dtype = "invoice" if r < 4 else ("credit_memo" if r < 7 else "expense_report")
    title = rng.pick(TITLES[dtype])
    while True:
        if dtype == "expense_report":
            vendor = rng.pick(E1) + " " + rng.pick(E2)
        else:
            vendor = rng.pick(V1) + " " + rng.pick(V2)
        if vendor not in vendors:
            break
    vendors.add(vendor)
    while True:
        pre = rng.pick(PREFIX[dtype])
        width = 4 if dtype == "expense_report" else rng.pick([4, 5, 6])
        num = pre + str(rng.u(10 ** width)).zfill(width)
        if num not in nums:
            break
    nums.add(num)
    dkey, dcue = rng.pick(DEPTS)
    nl = 1 + rng.u(5)
    lines = []
    for i in range(nl):
        if dtype == "expense_report" and rng.chance(60):
            cat = "travel_meals"
        else:
            cat = rng.pick(CATS)
        desc = rng.pick(DESC[cat])
        qty, unit = gen_amount(rng, cat, dtype == "expense_report")
        md = f"{1 + rng.u(12):02d}-{1 + rng.u(28):02d}"
        lines.append({"cat": cat, "desc": desc, "qty": qty, "unit": unit, "total": qty * unit, "md": md})
    date = f"2024-{1 + rng.u(12):02d}-{1 + rng.u(28):02d}"
    ref = "INV-" + str(10000 + rng.u(89999))
    po = "PO-" + str(1000 + rng.u(8999)) if (dtype == "invoice" and rng.chance(30)) else None
    return {"dtype": dtype, "title": title, "vendor": vendor, "num": num, "dkey": dkey, "dept": dcue,
            "lines": lines, "date": date, "ref": ref, "po": po}


def extras(rng, d):
    ex = []
    if d["dtype"] == "credit_memo":
        ex.append(rng.pick([f"Applies to original invoice {d['ref']}", f"Credit against invoice {d['ref']}"]))
    if d["po"]:
        ex.append(rng.pick([f"Customer PO {d['po']}", f"Your order ref {d['po']}"]))
    if d["dtype"] == "invoice" and rng.chance(30):
        ex.append("Terms: Net 30 days")
    return ex


def footer(rng, ctx, d):
    tot = sum(l["total"] for l in d["lines"])
    if d["dtype"] == "invoice":
        if rng.chance(55):
            rate = rng.pick([5, 8, 10])
            tax = (tot * rate + 50) // 100
            nm = rng.pick(["VAT", "GST"])
            return [f"Subtotal: {money(ctx, tot)}", f"{nm} {rate}%: {money(ctx, tax)}",
                    f"Total due: {money(ctx, tot + tax)}"]
        return []
    if d["dtype"] == "credit_memo":
        return [f"Total credit: {money(ctx, tot)}"] if rng.chance(70) else []
    return [f"Total claimed: {money(ctx, tot)}"] if rng.chance(70) else []


def vlabel(rng, d):
    if d["dtype"] == "expense_report":
        return rng.pick(["Employee", "Claimant", "Submitted by", "Name"])
    return rng.pick(["Vendor", "Supplier", "Payee", "From"])


def render_table(rng, ctx, docs, pre):
    parts = []
    for d in docs:
        nol = rng.pick(["No.", "Doc No.", "Document No."])
        title_seg = f"{d['title']}   {nol} {d['num']}"
        if rng.chance(60):
            title_seg += f"   Date {d['date']}"
        dlab = rng.pick(["Department", "Dept", "Charge to", "Cost dept"])
        dept_seg = f"{dlab}: {d['dept']}"
        letter = d["dtype"] != "expense_report" and rng.chance(40)
        if letter:
            vseg = f"{d['vendor']}\n{1 + rng.u(98)} {rng.pick(STREETS)}, {rng.pick(TOWNS)}"
            rest = rng.shuffle([title_seg, dept_seg])
            segs = [vseg] + rest
        else:
            vseg = f"{vlabel(rng, d)}: {d['vendor']}"
            segs = rng.shuffle([title_seg, vseg, dept_seg])
        segs = segs + extras(rng, d)
        sep = rng.pick([" | ", "\t"])
        if d["dtype"] == "expense_report":
            if rng.chance(50):
                head = ["Date", "Description", "Amount"]
                rows = [[l["md"], l["desc"], money(ctx, l["total"])] for l in d["lines"]]
            else:
                head = ["Date", "Description", "Receipt", "Amt"]
                rows = [[l["md"], l["desc"], "R" + str(100 + rng.u(900)), money(ctx, l["total"])]
                        for l in d["lines"]]
        else:
            v = rng.u(3)
            if v == 0:
                head = ["Ln", "Description", "Qty", "Unit price", "Amount"]
                rows = [[str(i + 1), l["desc"], str(l["qty"]), money(ctx, l["unit"]), money(ctx, l["total"])]
                        for i, l in enumerate(d["lines"])]
            elif v == 1:
                head = ["Item", "Description", "Quantity", "Rate", "Line total"]
                rows = [[str(i + 1), l["desc"], str(l["qty"]), money(ctx, l["unit"]), money(ctx, l["total"])]
                        for i, l in enumerate(d["lines"])]
            else:
                head = ["Description", "Amt"]
                rows = [[l["desc"], money(ctx, l["total"])] for l in d["lines"]]
        out = segs + ["", sep.join(head)] + [sep.join(r) for r in rows] + footer(rng, ctx, d)
        parts.append("\n".join(out))
    body = "\n\n".join(parts)
    return (pre + "\n\n" + body) if pre else body


def art(d):
    return "an" if d["dtype"] == "expense_report" else "a"


def item_phrase(ctx, d, l):
    if d["dtype"] == "expense_report":
        return f"{l['desc']} on {l['md']} for {money(ctx, l['total'])}"
    if l["qty"] == 1:
        return f"{l['desc']} for {money(ctx, l['total'])}"
    return f"{l['desc']} ({l['qty']} at {money(ctx, l['unit'])} each) totalling {money(ctx, l['total'])}"


def render_prose(rng, ctx, docs, pre):
    paras = []
    for k, d in enumerate(docs):
        a = art(d)
        verb = {"invoice": "sent", "credit_memo": "issued", "expense_report": "submitted"}[d["dtype"]]
        if k == 0 and pre is None and rng.chance(65):
            dp = f" dated {d['date']}" if rng.chance(50) else ""
            intro = (f"{d['vendor']} {verb} {a} {d['title']} No. {d['num']}{dp}, "
                     f"charged to the {d['dept']} department.")
        else:
            t = rng.u(2)
            if t == 0:
                ordw = rng.pick(["First", "Next", "Then"]) if k == 0 else rng.pick(["Next", "Then", "Last"])
                intro = (f"{ordw} is {a} {d['title']} No. {d['num']} from {d['vendor']}, "
                         f"to be charged to the {d['dept']} department.")
            else:
                intro = (f"The {d['dept']} department is charged under {a} {d['title']} "
                         f"(No. {d['num']}) from {d['vendor']}.")
        items = "; ".join(f"Line {i + 1}: {item_phrase(ctx, d, l)}" for i, l in enumerate(d["lines"]))
        txt = f"{intro} {items}."
        if d["dtype"] == "credit_memo":
            txt += f" It reverses original invoice {d['ref']}."
        if d["po"]:
            txt += f" Our PO is {d['po']}."
        if rng.chance(40):
            tot = sum(l["total"] for l in d["lines"])
            txt += f" The document total is {money(ctx, tot)}."
        paras.append(txt)
    body = "\n\n".join(paras)
    return (pre + "\n\n" + body) if pre else body


def render_packet(rng, ctx, docs, pre):
    blocks = []
    n = len(docs)
    for k, d in enumerate(docs):
        nol = rng.pick(["No.", "Doc No."])
        typ = rng.pick(["Type", "Document", "Form"])
        dlab = rng.pick(["Dept", "Department", "Charged to"])
        fields = [f"{typ}: {d['title']}", f"{nol} {d['num']}", f"{vlabel(rng, d)}: {d['vendor']}",
                  f"{dlab}: {d['dept']}"]
        fields = rng.shuffle(fields)
        if rng.chance(60):
            fields.append(f"Date: {d['date']}")
        fields += extras(rng, d)
        style = rng.u(2)
        items = []
        for i, l in enumerate(d["lines"]):
            if d["dtype"] == "expense_report":
                items.append(f"  {i + 1}. {l['md']} {l['desc']}   {money(ctx, l['total'])}")
            elif style == 0:
                items.append(f"  {i + 1}. {l['desc']} - {l['qty']} x {money(ctx, l['unit'])} = {money(ctx, l['total'])}")
            else:
                items.append(f"  {i + 1}) {l['desc']}   qty {l['qty']} @ {money(ctx, l['unit'])}   {money(ctx, l['total'])}")
        tot = sum(l["total"] for l in d["lines"])
        ft = [f"  Doc total: {money(ctx, tot)}"] if rng.chance(60) else []
        blocks.append("\n".join([f"=== Document {k + 1} of {n} ==="] + fields + ["Items:"] + items + ft))
    body = "\n\n".join(blocks)
    return (pre + "\n\n" + body) if pre else body


def make_pre(rng, seed, n):
    opts = [
        f"Batch B-{1000 + rng.u(8999)} received 2024-03-05 via the mailroom. Code each document per the standard procedure.",
        "AP inbox for the week of 2024-03-11. Please code the documents below.",
        "Forwarded from reception: documents to be coded before the 2024-03-29 close.",
        f"Coding queue item Q{100 + rng.u(900)}, entered 2024-04-02. Journal, cost center and accounts needed for each.",
    ]
    return rng.pick(opts)


def make(seed, n):
    rng = R(seed, n)
    ctx = C()
    ctx.commas = rng.chance(50)
    ctx.dollar = rng.chance(35)
    nd = [1, 1, 1, 2, 2, 2, 2, 3, 3, 3][rng.u(10)]
    vendors, nums = set(), set()
    docs = [build_doc(rng, vendors, nums) for _ in range(nd)]
    layout = (n + seed) % 3
    pre = make_pre(rng, seed, n) if rng.chance(55) else None
    if layout == 0:
        text = render_table(rng, ctx, docs, pre)
    elif layout == 1:
        text = render_prose(rng, ctx, docs, pre)
    else:
        text = render_packet(rng, ctx, docs, pre)
    facts = {"documents": []}
    for d in docs:
        facts["documents"].append({
            "doc_number": d["num"],
            "vendor": d["vendor"],
            "doc_type": d["dtype"],
            "department": d["dkey"],
            "lines": [{"category": l["cat"], "amount": round(l["total"] / 100, 2)} for l in d["lines"]],
        })
    return {"id": f"d-s{seed}-t1056-{n:02d}", "sample_no": 1056, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(make(a.seed, n)))


if __name__ == "__main__":
    main()
