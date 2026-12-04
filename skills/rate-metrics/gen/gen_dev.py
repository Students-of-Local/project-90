import argparse
import hashlib
import json
from datetime import date, timedelta

TASKS = [
    (159, "15902", ["on_time_rate", "fill_rate", "inventory_turns"]),
    (1435, "20303", ["defect_percent", "average_defects_per_lot"]),
]

CUES = {
    "on_time_rate": ["on-time delivery rate", "delivered on time", "on-time performance"],
    "fill_rate": ["fill rate", "order fulfillment rate", "orders fulfilled"],
    "inventory_turns": ["inventory turns", "inventory turnover", "stock turns"],
    "defect_percent": ["defect percentage", "percent defective", "defect rate"],
    "average_defects_per_lot": ["average defects per lot", "mean defects per lot", "average number of defects"],
}

REQ = {
    "on_time_rate": [
        "Please work out the {cue} for the deliveries listed here.",
        "Scorecard item for this supplier: {cue}. A delivery counts as on time when it is received on or before the promised date.",
        "Purchasing asks for the {cue} over the period covered by this log.",
        "Management wants the {cue} reported from the entries below.",
    ],
    "fill_rate": [
        "Please report the {cue} for these order lines.",
        "Customer service scorecard item: {cue}, based on units shipped against units ordered.",
        "Sales ops asks for the {cue} across the lines below.",
        "Management wants the {cue} for the period from this list.",
    ],
    "inventory_turns": [
        "Finance asks for the {cue} for the period covered by this ledger.",
        "Please compute the {cue}, using the average of the inventory counts.",
        "Quarter-end review item: {cue}.",
        "The controller wants the {cue} worked out from the figures below.",
    ],
    "defect_percent": [
        "Quality asks for the {cue} across all lots inspected.",
        "Please compute the {cue} for this inspection log.",
        "Monthly quality review item: {cue}, all lots combined.",
        "Report the {cue} from the sheets below.",
    ],
    "average_defects_per_lot": [
        "Quality asks for the {cue} for the lots inspected.",
        "Please compute the {cue} from this inspection log.",
        "Monthly review item: {cue}, over the lots listed.",
        "Report the {cue} from the sheets below.",
    ],
}

FIRST = ["Harbor", "Quillon", "Delta", "Maple", "Granite", "Cedar", "Summit", "Bluewater", "Ironwood",
         "Lantern", "Falcon", "Meridian", "Northgate", "Pioneer", "Redfern", "Sable", "Tamarack",
         "Vantage", "Willow", "Alder"]
SECOND = ["Supply", "Parts", "Plastics", "Metals", "Foods", "Textiles", "Components", "Packaging",
          "Tooling", "Logistics", "Fasteners", "Castings"]
SUFFIX = ["Co", "Ltd", "Inc", "LLC", "Corp", "Group", ""]
CARRIERS = ["Arden Freight", "Brisk Haulage", "Corvid Express", "Dunmore Cartage", "Eastlake Lines", "Fenwick Transport"]
MONTHS = [("Jan", 31), ("Feb", 28), ("Mar", 31), ("Apr", 30), ("May", 31), ("Jun", 30),
          ("Jul", 31), ("Aug", 31), ("Sep", 30), ("Oct", 31), ("Nov", 30), ("Dec", 31)]


class Rnd:
    def __init__(self, seed, sample, n):
        self.k = f"{seed}-{sample}-{n}"
        self.c = 0

    def int(self, m):
        self.c += 1
        d = hashlib.sha256(f"{self.k}-{self.c}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def rng(self, a, b):
        return a + self.int(b - a + 1)

    def pick(self, s):
        return s[self.int(len(s))]

    def chance(self, pct):
        return self.int(100) < pct

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.int(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def N(v, comma):
    return f"{v:,}" if comma and v >= 1000 else str(v)


def M(v, comma, dollar):
    return ("$" if dollar else "") + N(v, comma)


def request(r, metric, cue):
    return r.pick(["", "", "Request: ", "Note: "]) + r.pick(REQ[metric]).format(cue=cue)


def intro_line(r, company, cfirst, title):
    if cfirst:
        return r.pick([f"{company} - {title}", f"{company}: {title}", f"{company}. {title}"])
    return r.pick([f"{title} - {company}", f"{title} for {company}", f"{title}\nCompany: {company}",
                   f"{title} / {company}"])


def compose_table(r, head, extra, cols, k, req, top):
    sep = r.pick([" | ", "\t"])
    header = sep.join(c[0] for c in cols)
    body = [sep.join(c[1][i] for c in cols) for i in range(k)]
    parts = [head, extra]
    if top:
        parts.append(req)
    parts.append(header)
    parts.extend(body)
    if not top:
        parts.append(req)
    return "\n".join(parts)


def packet(r, head, docs):
    out = [head]
    for i, (title, lines) in enumerate(docs, 1):
        out.append(f"--- Document {i} of {len(docs)}: {title} ---\n" + "\n".join(lines))
    return "\n\n".join(out)


# ---------------------------------------------------------------- on time
def build_ontime(r, layout, company, cue, F):
    k = r.rng(6, 13)
    prefix = r.pick(["PO-", "DN-", "ASN-", "RCV-"])
    base = r.rng(1000, 8800)
    d = date(2026, 1, 1) + timedelta(days=r.rng(0, 180))
    rows = []
    offs = []
    for i in range(k):
        d = d + timedelta(days=r.rng(1, 4))
        off = r.pick([-2, -1, 0, 0, 0, 0, 0, 1, 1, 2, 3, 5, 7])
        offs.append(off)
        rows.append([f"{prefix}{base + i * 3 + r.rng(0, 2)}", d, d + timedelta(days=off),
                     r.rng(20, 3000), r.pick(CARRIERS)])
    if not any(o > 0 for o in offs):
        rows[-1][2] = rows[-1][1] + timedelta(days=2)
    facts = [{"ref": x[0], "promised": x[1].isoformat(), "delivered": x[2].isoformat()} for x in rows]
    comma, abbr = F["comma"], F["abbr"]
    req = request(r, "on_time_rate", cue)
    qw = "qty" if abbr else "units"
    if layout == 0:
        refl = "PO" if (prefix == "PO-" and abbr) else r.pick(["Reference", "Doc no", "Delivery ref"])
        pl = r.pick(["Promised", "Due date", "Scheduled"])
        dl = r.pick(["Delivered", "Received", "Actual receipt"])
        ql = "Qty" if abbr else "Quantity"
        cols = r.shuffle([(pl, [x[1].isoformat() for x in rows]),
                          (dl, [x[2].isoformat() for x in rows]),
                          ("Carrier", [x[4] for x in rows]),
                          (ql, [N(x[3], comma) for x in rows])])
        cols = [(refl, [x[0] for x in rows])] + cols
        head = intro_line(r, company, F["cfirst"], "Supplier delivery log")
        extra = r.pick(["Dock: receiving bay 2", "Exported from the receiving system", "Source: dock receipts"])
        return compose_table(r, head, extra, cols, k, req, F["top"]), facts
    if layout == 1:
        T = ["{ref} was promised for {p} and arrived on {d}.",
             "{ref}: due {p}, received {d}.",
             "Delivery {ref} had a promised date of {p}; the dock logged it on {d}.",
             "For {ref} the supplier committed to {p} and the truck was unloaded {d}."]
        sents = []
        for x in rows:
            s = r.pick(T).format(ref=x[0], p=x[1].isoformat(), d=x[2].isoformat())
            if r.chance(30):
                s += f" Carrier was {x[4]}."
            sents.append(s)
        head = intro_line(r, company, F["cfirst"], "Receiving desk notes")
        text = head + "\n" + " ".join(sents)
        return (req + "\n" + text if False else (text + "\n" + req)), facts
    memo = ("Memo from purchasing", [req, "Use the promise schedule and the receiving log below and match them on the reference number."])
    sched = ("Promise schedule", [f"{x[0]}  due {x[1].isoformat()}  carrier {x[4]}" for x in rows])
    rec_rows = rows if r.chance(50) else r.shuffle(rows)
    recv = ("Receiving log", [f"{x[2].isoformat()} | {x[0]} | {qw} {N(x[3], comma)}" for x in rec_rows])
    docs = [memo, sched, recv] if r.chance(50) else [sched, recv, memo]
    return packet(r, intro_line(r, company, F["cfirst"], "Supplier delivery packet"), docs), facts


# ---------------------------------------------------------------- fill rate
def build_fill(r, layout, company, cue, F):
    prefix = r.pick(["SO-", "ORD-"])
    so = r.rng(100, 900)
    rows = []
    for o in range(r.rng(2, 4)):
        for ln in range(1, r.rng(2, 4) + 1):
            ordered = r.rng(5, 300) * r.pick([1, 1, 2, 5, 10])
            m = r.int(10)
            if m < 5:
                shipped = ordered
            elif m < 8:
                shipped = ordered - r.rng(1, max(1, ordered // 4))
            elif m == 8:
                shipped = 0
            else:
                shipped = ordered - r.rng(1, max(1, ordered // 2))
            shipped = max(0, shipped)
            status = "complete" if shipped == ordered else ("backordered" if shipped == 0 else "short")
            rows.append([f"{prefix}{so + o * 7}-{ln}", ordered, shipped, f"SKU-{r.rng(1000, 9999)}", status])
    if all(x[1] == x[2] for x in rows):
        rows[-1][2] = rows[-1][1] - 1
        rows[-1][4] = "short"
    facts = [{"ref": x[0], "ordered": x[1], "shipped": x[2]} for x in rows]
    k = len(rows)
    comma, abbr = F["comma"], F["abbr"]
    req = request(r, "fill_rate", cue)
    if layout == 0:
        ol = r.pick(["Ordered", "Qty ordered", "Order qty"])
        sl = r.pick(["Shipped", "Qty shipped", "Sent"])
        cols = r.shuffle([("SKU", [x[3] for x in rows]), (ol, [N(x[1], comma) for x in rows]),
                          (sl, [N(x[2], comma) for x in rows]), ("Status", [x[4] for x in rows])])
        cols = [(r.pick(["Line", "Order line", "Line no"]), [x[0] for x in rows])] + cols
        head = intro_line(r, company, F["cfirst"], "Open order line report")
        extra = r.pick(["Warehouse: main distribution center", "Extract from the order system", "Source: sales order lines"])
        return compose_table(r, head, extra, cols, k, req, F["top"]), facts
    uw = "qty" if abbr else "units"
    if layout == 1:
        T = ["Line {ref} ({sku}) called for {o} {u} and {s} went out on the truck.",
             "{ref}: customer ordered {o}; warehouse shipped {s}.",
             "On {ref} we received an order for {o} {u} and shipped {s}."]
        sents = [r.pick(T).format(ref=x[0], sku=x[3], o=N(x[1], comma), s=N(x[2], comma), u="units") for x in rows]
        head = intro_line(r, company, F["cfirst"], "Warehouse shipping notes")
        return head + "\n" + " ".join(sents) + "\n" + req, facts
    memo = ("Memo from sales operations", [req, "Compare the order confirmation with the shipping confirmation, line by line."])
    oc = ("Order confirmation", [f"{x[0]}  {x[3]}  {uw} ordered {N(x[1], comma)}" for x in rows])
    sc = ("Shipping confirmation", [f"{x[0]} | {uw} shipped {N(x[2], comma)} | {x[4]}" for x in (rows if r.chance(50) else r.shuffle(rows))])
    docs = [memo, oc, sc] if r.chance(50) else [oc, sc, memo]
    return packet(r, intro_line(r, company, F["cfirst"], "Order fulfillment packet"), docs), facts


# ---------------------------------------------------------------- inventory turns
def build_inv(r, layout, company, cue, F):
    k = r.rng(3, 6)
    sm = r.rng(0, 12 - k)
    months = MONTHS[sm:sm + k]
    cogs = [r.rng(1800, 9500) * 10 for _ in range(k)]
    inv = [r.rng(1500, 6500) * 10 for _ in range(k)]
    cf = [{"ref": m[0], "amount": cogs[i]} for i, m in enumerate(months)]
    inf = [{"ref": f"{m[0]} {m[1]}", "amount": inv[i]} for i, m in enumerate(months)]
    facts_extra = (cf, inf)
    comma, abbr, dollar = F["comma"], F["abbr"], F["dollar"]
    req = request(r, "inventory_turns", cue)
    cw = "COGS" if abbr else r.pick(["Cost of goods sold", "Cost of sales"])
    if layout == 0:
        cogs_col = (cw, [M(v, comma, dollar) for v in cogs])
        count_block = [(r.pick(["Count date", "Counted on", "As of"]), [f"{m[0]} {m[1]}" for m in months]),
                       (r.pick(["Inventory", "Ending inventory", "On-hand inventory"]), [M(v, comma, dollar) for v in inv])]
        cols = [("Period", [m[0] for m in months])]
        cols += ([cogs_col] + count_block) if r.chance(50) else (count_block + [cogs_col])
        head = intro_line(r, company, F["cfirst"], "Cost and inventory ledger, fiscal 2026")
        extra = r.pick(["Prepared by cost accounting", "Ledger extract, all amounts in dollars", "Source: general ledger"])
        return compose_table(r, head, extra, cols, k, req, F["top"]), facts_extra
    if layout == 1:
        if abbr:
            CT = ["{m} COGS: {a}.", "COGS for {m} was {a}."]
        else:
            CT = ["Cost of goods sold for {m} was {a}.", "In {m} the cost of goods sold came to {a}."]
        IT = ["The {ref} count showed {a} on hand.", "Inventory counted on {ref} was valued at {a}.",
              "{ref}: {a} in stock."]
        cs = " ".join(r.pick(CT).format(m=m[0], a=M(cogs[i], comma, dollar)) for i, m in enumerate(months))
        ins = " ".join(r.pick(IT).format(ref=f"{m[0]} {m[1]}", a=M(inv[i], comma, dollar)) for i, m in enumerate(months))
        head = intro_line(r, company, F["cfirst"], "Finance close notes")
        return head + "\n" + cs + "\n" + ins + "\n" + req, facts_extra
    memo = ("Memo from finance", [req, "Cost figures come from the income statement extract; the stockroom sheet gives month-end counts."])
    inc = ("Income statement extract", [f"{m[0]}  {cw}  {M(cogs[i], comma, dollar)}" for i, m in enumerate(months)])
    cnt = ("Stockroom count sheet", [f"{m[0]} {m[1]}  on hand {M(inv[i], comma, dollar)}" for i, m in enumerate(months)])
    docs = [memo, inc, cnt] if r.chance(50) else [inc, cnt, memo]
    return packet(r, intro_line(r, company, F["cfirst"], "Inventory review packet"), docs), facts_extra


# ---------------------------------------------------------------- defects
def build_defects(r, layout, metric, company, cue, F):
    k = r.rng(5, 12)
    prefix = r.pick(["L-", "LT-", "LOT-"])
    base = r.rng(10, 480)
    rows = []
    for i in range(k):
        insp = r.rng(5, 250) * r.pick([2, 5, 10])
        defe = 0 if r.int(6) == 0 else r.rng(0, max(1, insp // 20))
        disp = "release" if defe * 100 <= 3 * insp else "hold for review"
        rows.append([f"{prefix}{base + i}", insp, defe, f"Line {r.rng(1, 6)}", disp])
    facts = [{"ref": x[0], "inspected": x[1], "defective": x[2]} for x in rows]
    comma, abbr = F["comma"], F["abbr"]
    req = request(r, metric, cue)
    if layout == 0:
        il = r.pick(["Inspected", "Units checked", "Sample qty"])
        dl = r.pick(["Defective", "Rejects", "Nonconforming"])
        cols = r.shuffle([("Station", [x[3] for x in rows]), (il, [N(x[1], comma) for x in rows]),
                          (dl, [N(x[2], comma) for x in rows]), ("Disposition", [x[4] for x in rows])])
        cols = [(r.pick(["Lot", "Lot no", "Lot number"]), [x[0] for x in rows])] + cols
        head = intro_line(r, company, F["cfirst"], "Final inspection log")
        extra = r.pick(["Inspection plan: random sample per lot", "Exported from the quality system", "Source: QC bench sheets"])
        return compose_table(r, head, extra, cols, k, req, F["top"]), facts
    uw = "qty" if abbr else "units"
    if layout == 1:
        T = ["Lot {ref}: {i} units inspected, {d} defective.",
             "{ref} came off {st} and {i} pieces were checked; {d} failed.",
             "Inspectors pulled {i} units from {ref} and found {d} defective."]
        sents = [r.pick(T).format(ref=x[0], i=N(x[1], comma), d=N(x[2], comma), st=x[3]) for x in rows]
        head = intro_line(r, company, F["cfirst"], "Quality inspection notes")
        return head + "\n" + " ".join(sents) + "\n" + req, facts
    memo = ("Memo from quality", [req, "Inspected counts are on the lot sheet and the defective counts are on the reject tally."])
    ls = ("Lot sheet", [f"{x[0]}  {x[3]}  {uw} inspected {N(x[1], comma)}" for x in rows])
    rt = ("Reject tally", [f"{x[0]} - {N(x[2], comma)} defective - {x[4]}" for x in (rows if r.chance(50) else r.shuffle(rows))])
    docs = [memo, ls, rt] if r.chance(50) else [ls, rt, memo]
    return packet(r, intro_line(r, company, F["cfirst"], "Inspection packet"), docs), facts


def make(seed, ti, n, per):
    sample, tid, metrics = TASKS[ti]
    g = seed * per + n
    c = g % len(metrics)
    k = g // len(metrics)
    metric = metrics[c]
    layout = (k + c) % 3
    r = Rnd(seed, sample, n)
    suffix = r.pick(SUFFIX)
    company = r.pick(FIRST) + " " + r.pick(SECOND) + ((" " + suffix) if suffix else "")
    F = {"comma": r.chance(50), "cfirst": r.chance(40), "abbr": r.chance(50),
         "top": r.chance(40), "dollar": r.chance(70)}
    cue = r.pick(CUES[metric])
    facts = {"company": company, "metric": metric, "deliveries": [], "order_lines": [],
             "cogs_entries": [], "inventory_counts": [], "inspections": []}
    if metric == "on_time_rate":
        text, rows = build_ontime(r, layout, company, cue, F)
        facts["deliveries"] = rows
    elif metric == "fill_rate":
        text, rows = build_fill(r, layout, company, cue, F)
        facts["order_lines"] = rows
    elif metric == "inventory_turns":
        text, rows = build_inv(r, layout, company, cue, F)
        facts["cogs_entries"], facts["inventory_counts"] = rows
    else:
        text, rows = build_defects(r, layout, metric, company, cue, F)
        facts["inspections"] = rows
    return {"id": f"d-s{seed}-t{sample}-{n:02d}", "sample_no": sample, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=5)
    a = ap.parse_args()
    for ti in range(len(TASKS)):
        for n in range(a.per_task):
            print(json.dumps(make(a.seed, ti, n, a.per_task)))


if __name__ == "__main__":
    main()
