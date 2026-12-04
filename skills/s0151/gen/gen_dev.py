import argparse
import hashlib
import json

FIRST = ["Harbor", "Juniper", "Cedar", "Maple", "Copper", "Willow", "Summit", "Birch", "Lantern", "Granite", "Meadow", "Saffron", "Tidewater", "Alder", "Kestrel", "Marlow"]
SECOND = ["Supply Co", "Lane Goods", "Trading Post", "Outfitters", "Crafts", "Mercantile", "Home Shop", "Wares LLC", "Provisions", "Market Co", "Essentials", "Studio Shop"]
PERIODS = [("March 2025", 2025, [3]), ("Q2 2025", 2025, [4, 5, 6]), ("October 2024", 2024, [10]), ("June 2025", 2025, [6]), ("Q1 2025", 2025, [1, 2, 3]), ("November 2024", 2024, [11]), ("September 2025", 2025, [9]), ("Q4 2024", 2024, [10, 11, 12]), ("February 2025", 2025, [2]), ("July 2025", 2025, [7])]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
RATES = [2.9, 3, 2.75, 3.5, 2.5, 3.25, 2.6, 2.35, 1.9, 4, 2.2]
CUSTOMERS = ["Dana", "Marcus", "Priya", "Tomas", "Elena", "Kofi", "Mina", "Jonas", "Rosa", "Ibrahim", "Wen", "Sofia"]
CATS = ["cost_of_goods", "shipping", "advertising", "software", "other"]
STATUS_CUES = {
    "shipped": ["shipped", "delivered", "fulfilled"],
    "refunded": ["refunded", "returned", "refund issued"],
    "cancelled": ["cancelled", "canceled", "voided"],
}
CAT_CUES = {
    "cost_of_goods": ["cost of goods", "COGS", "wholesale", "inventory purchase"],
    "shipping": ["shipping", "postage", "freight"],
    "advertising": ["advertising", "ads", "promotion"],
    "software": ["software", "subscription", "platform fee"],
    "other": ["other", "supplies", "office"],
}
DESCS = {
    "cost_of_goods": ["Wholesale restock", "Supplier invoice 8841", "Bulk stock order", "Product restock batch", "Manufacturer sample run", "Factory reorder"],
    "shipping": ["Postage labels", "Freight to warehouse", "Courier pickup fees", "Label printer rolls", "Parcel insurance", "Pallet delivery"],
    "advertising": ["Facebook ads", "Search ads", "Influencer promotion", "Instagram boost", "Email campaign promo", "Banner placement"],
    "software": ["Shop platform subscription", "Accounting tool", "Email tool monthly plan", "Theme license renewal", "Analytics add-on", "Helpdesk seat"],
    "other": ["Packing tape", "Printer ink", "Office chair mat", "Coworking day pass", "Box cutters", "Bank statement copy"],
}


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], "big") % m

    def ri(self, a, b):
        return a + self.u(b - a + 1)

    def ch(self, seq):
        return seq[self.u(len(seq))]

    def shuffle(self, seq):
        seq = list(seq)
        for j in range(len(seq) - 1, 0, -1):
            k = self.u(j + 1)
            seq[j], seq[k] = seq[k], seq[j]
        return seq


def fix(c):
    if c % 10 == 0:
        c += 1
    return c


def gen_row(seed, i):
    r = R(seed, i)
    first = r.ch(FIRST)
    second = r.ch(SECOND)
    name = f"{first} {second}"
    pref = (first[0] + second[0]).upper()
    period, year, months = r.ch(PERIODS)
    rate = r.ch(RATES)
    if rate == int(rate):
        rate = int(rate)
    comma = r.u(2) == 0
    dollar = r.u(2) == 0
    dstyle = r.u(3)
    tier = r.u(3)
    pct_pct = r.u(2) == 0
    rate_txt = f"{rate} percent" if pct_pct else f"{rate}%"
    layout = (i + seed) % 3
    namefirst = ((i // 3) + seed) % 2 == 0

    def money(c):
        s = f"{c // 100:,}" if comma else str(c // 100)
        s += f".{c % 100:02d}"
        return "$" + s if dollar else s

    def ds(m, d):
        if dstyle == 0:
            return f"{year}-{m:02d}-{d:02d}"
        if dstyle == 1:
            return f"{m:02d}/{d:02d}/{year}"
        return f"{MON[m - 1]} {d}"

    # orders
    n_o = r.ri(4, 12)
    oid = r.ri(100, 8900)
    orders = []
    meta = []
    for k in range(n_o):
        oid += r.ri(1, 3)
        if tier == 0:
            c = r.ri(300, 4500)
            q = r.ri(1, 10)
        elif tier == 1:
            c = r.ri(900, 20000)
            q = r.ri(1, 8)
        else:
            c = r.ri(10000, 185000)
            q = r.ri(1, 4)
        if r.u(8) == 0 and tier < 2:
            q = r.ri(12, 60)
        c = fix(c)
        s = r.u(10)
        st = "shipped" if s < 6 else ("refunded" if s < 8 else "cancelled")
        orders.append({"order_id": f"{pref}-{oid}", "quantity": q, "unit_price": round(c / 100, 2), "status": st})
        meta.append({"c": c, "date": ds(r.ch(months), r.ri(1, 28)), "sku": f"SKU-{r.ch('ABCDEFGH')}{r.ri(10, 99)}", "cust": r.ch(CUSTOMERS)})
    if not any(o["status"] == "shipped" for o in orders):
        orders[0]["status"] = "shipped"
    for o in orders:
        o["_cue"] = r.ch(STATUS_CUES[o["status"]])
    gross = sum(o["quantity"] * m["c"] for o, m in zip(orders, meta) if o["status"] != "cancelled")

    # expenses
    n_e = r.ri(4, 10)
    start = r.u(5)
    cats = [CATS[(start + j) % 5] for j in range(3)]
    while len(cats) < n_e:
        cats.append(r.ch(CATS))
    cats = r.shuffle(cats)
    mult = 22 if r.u(5) == 0 else 10
    used = set()
    expenses = []
    emeta = []
    for cat in cats:
        pool = DESCS[cat]
        d = pool[r.u(len(pool))]
        tries = 0
        while d in used and tries < 12:
            d = pool[r.u(len(pool))]
            tries += 1
        if d in used:
            d = f"{d} batch {r.ri(2, 9)}"
        used.add(d)
        if cat == "cost_of_goods":
            f = r.ri(50, 300)
        else:
            f = r.ri(5, 80)
        c = max(250, gross * f * mult // 10000)
        c = fix(c)
        expenses.append({"description": d, "amount": round(c / 100, 2), "category": cat, "_cue": r.ch(CAT_CUES[cat])})
        emeta.append({"c": c, "date": ds(r.ch(months), r.ri(1, 28))})

    # ---- render ----
    fee_sent = r.ch([
        f"Card processing fee: {rate_txt} of gross sales (fees are not in the expense register).",
        f"Payment processor charges {rate_txt} on gross sales.",
        f"Our card processor takes {rate_txt} of gross sales each period.",
    ])

    if layout == 0:
        sep = r.ch([" | ", "\t"])
        ocols = ["id", "qty", "price", "status"] + [x for x in ["date", "sku", "cust"] if r.u(2) == 0]
        ocols = r.shuffle(ocols)
        olab = {"id": r.ch(["Order", "Order no.", "Ref", "Sale"]), "qty": r.ch(["Qty", "Quantity", "Units"]),
                "price": r.ch(["Unit price", "Price each", "Price/unit"]), "status": r.ch(["Status", "Fulfillment", "State"]),
                "date": "Date", "sku": "SKU", "cust": "Customer"}
        ecols = ["memo", "amount", "cat"] + (["date"] if r.u(2) == 0 else [])
        ecols = r.shuffle(ecols)
        elab = {"memo": r.ch(["Memo", "Description", "Item"]), "amount": r.ch(["Amount", "Cost", "Paid"]),
                "cat": r.ch(["Category", "Account", "Type"]), "date": "Date"}
        lines = []
        if namefirst:
            lines.append(f"{name} - ledger export, {period}")
        else:
            lines.append(f"Ledger export\nStore: {name}\nPeriod: {period}")
        lines.append("")
        lines.append("SALES EXPORT")
        lines.append(sep.join(olab[c] for c in ocols))
        for o, m in zip(orders, meta):
            cell = {"id": o["order_id"], "qty": str(o["quantity"]), "price": money(m["c"]), "status": o["_cue"],
                    "date": m["date"], "sku": m["sku"], "cust": m["cust"]}
            lines.append(sep.join(cell[c] for c in ocols))
        lines.append("")
        lines.append("EXPENSE REGISTER")
        lines.append(sep.join(elab[c] for c in ecols))
        for e, m in zip(expenses, emeta):
            cell = {"memo": e["description"], "amount": money(m["c"]), "cat": e["_cue"], "date": m["date"]}
            lines.append(sep.join(cell[c] for c in ecols))
        lines.append("")
        lines.append(fee_sent)
        text = "\n".join(lines)
    elif layout == 1:
        if namefirst:
            intro = f"{name} here, closing the books for {period}."
        else:
            intro = f"Closing the books for {period} on my online shop {name}, here is what I have."
        qph = r.ch(["{q} units", "qty {q}", "{q} pieces"])
        tpl = r.u(3)
        lab = r.ch(["order", "sale", "ref"])
        parts = []
        for o, m in zip(orders, meta):
            qs = qph.format(q=o["quantity"])
            p = money(m["c"])
            if tpl == 0:
                parts.append(f"{lab} {o['order_id']} on {m['date']} was {qs} at {p} each, marked {o['_cue']}")
            elif tpl == 1:
                parts.append(f"on {m['date']} {o['order_id']}: {qs} x {p}, {o['_cue']}")
            else:
                parts.append(f"{o['order_id']} ({o['_cue']}) {qs} for {p} per unit on {m['date']}")
        eparts = []
        for e, m in zip(expenses, emeta):
            eparts.append(f"{e['description']} for {money(m['c'])} on {m['date']} (booked under {e['_cue']})")
        text = (intro + "\n\nSales export: " + "; ".join(parts) + ".\n\nExpenses I paid: " + "; ".join(eparts)
                + ".\n\n" + fee_sent)
    else:
        ot = r.u(3)
        et = r.u(3)
        d1 = []
        for o, m in zip(orders, meta):
            p = money(m["c"])
            if ot == 0:
                d1.append(f"{o['order_id']}  qty {o['quantity']} @ {p}  {o['_cue']}  ({m['date']})")
            elif ot == 1:
                d1.append(f"{o['_cue']}: {o['order_id']}, {o['quantity']} units, {p} per unit, {m['date']}")
            else:
                d1.append(f"{m['date']} {o['order_id']} {o['quantity']} x {p} [{o['_cue']}]")
        d2 = []
        for e, m in zip(expenses, emeta):
            a = money(m["c"])
            if et == 0:
                d2.append(f"{m['date']} | {e['description']} | {a} | {e['_cue']}")
            elif et == 1:
                d2.append(f"{e['description']}: {a} ({e['_cue']})")
            else:
                d2.append(f"{e['_cue']} | {e['description']} | paid {a} | {m['date']}")
        if namefirst:
            head1 = f"{name}\nOrder export for {period}"
            pre = ""
        else:
            head1 = f"Order export for {period}"
            pre = f"Month-end packet: order export, expense register, processor statement for {name}\n\n"
        doc1 = f"[Document 1] {head1}\n" + "\n".join(d1)
        doc2 = "[Document 2] Expense register\n" + "\n".join(d2)
        doc3 = ("[Document 3] Payment processor statement\n"
                f"Card processing fee rate on gross sales: {rate_txt}\n"
                "Payout schedule: daily\nChargebacks this period: none")
        text = pre + doc1 + "\n\n" + doc2 + "\n\n" + doc3

    facts_orders = [{k: v for k, v in o.items() if not k.startswith("_")} for o in orders]
    facts_exp = [{k: v for k, v in e.items() if not k.startswith("_")} for e in expenses]
    facts = {"store_name": name, "period": period, "processing_fee_rate_percent": rate,
             "orders": facts_orders, "expenses": facts_exp}
    return {"id": f"d-s{seed}-t151-{i:02d}", "sample_no": 151, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(gen_row(a.seed, i)))


if __name__ == "__main__":
    main()
