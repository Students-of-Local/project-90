import argparse
import hashlib
import json

FIRST = ["Maria", "Sam", "Lee", "Priya", "Tomas", "Grace", "Omar", "Hana", "Dev", "Nora", "Ivan", "Lucia",
         "Kofi", "Mei", "Jonas", "Alma", "Rafi", "Tess", "Wen", "Carlos", "Ines", "Bruno", "Yara", "Felix",
         "Dana", "Arlo", "Zoe", "Mateo", "Nia", "Hugo"]
LAST = ["Ortiz", "Lund", "Park", "Patel", "Cole", "Ruiz", "Day", "Moon", "Nguyen", "Brandt", "Okafor", "Silva",
        "Haas", "Kerr", "Duarte", "Lindqvist", "Mbeki", "Tran", "Rossi", "Vance", "Whitlow", "Abara", "Ferrer",
        "Quill", "Sato", "Bell", "Novak", "Reyes", "Stone", "Hale"]
CATS = ["Food Cost", "Beverage Cost", "Supplies", "Equipment Repair", "Utilities", "Cleaning Chemicals",
        "Linen Service", "Smallwares", "Marketing", "Waste Removal", "Dining Room Decor", "Uniforms",
        "Delivery Fees", "Paper Goods", "Licenses and Fees", "Music and Entertainment"]
OUTCATS = ["Laundry", "Landscaping", "Consulting", "Signage", "Pest Control", "Software Subscriptions"]
VENDORS = ["Harbor Supply Co", "Quick Fix LLC", "Delta Paper", "Linen Works", "Blue Mesa Foods", "Cedar Gas",
           "Northfield Produce", "Ridgeway Dairy", "Summit Kitchen Equipment", "Pioneer Linen", "Brightside Cleaning",
           "Cascade Beverage", "Oakmont Meats", "Greenleaf Farms", "Atlas Exterminators", "Bayline Seafood",
           "Stonebridge Bakery", "Copperfield Electric", "Lakeshore Water", "Tidewater Packaging", "Redwood Spice Traders",
           "Metro Ice Co", "Sterling Uniforms", "Fairview Fryer Service"]
RESTS = ["Juniper Bay Grill", "Copper Kettle Diner", "Harvest Table Cafe", "Saltwater Bistro", "Maple Street Kitchen",
         "Red Door Tavern", "Lakeview Commissary", "Sunrise Cafeteria"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
TITLES = ["General Manager", "Kitchen Manager", "Assistant Manager", "Owner", "Regional Director",
          "Chef de Cuisine", "Bar Manager"]
ROLES = ["Line Cook", "Server", "Dishwasher", "Prep Cook", "Host", "Bartender", "Busser"]
MEMOS = ["weekly delivery", "standing order", "rush order for weekend", "replacement part", "monthly service",
         "event catering prep", "restock after inventory count", "quarterly maintenance"]


class R(object):
    def __init__(self, seed, n):
        self.k = "%s-%s" % (seed, n)
        self.c = 0

    def i(self, m):
        self.c += 1
        d = hashlib.sha256(("%s-%d" % (self.k, self.c)).encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def pick(self, xs):
        return xs[self.i(len(xs))]

    def pct(self, p):
        return self.i(100) < p

    def sample(self, xs, k):
        xs = list(xs)
        out = []
        for _ in range(k):
            out.append(xs.pop(self.i(len(xs))))
        return out

    def shuffle(self, xs):
        xs = list(xs)
        for j in range(len(xs) - 1, 0, -1):
            k = self.i(j + 1)
            xs[j], xs[k] = xs[k], xs[j]
        return xs


def mval(c):
    return c // 100 if c % 100 == 0 else c / 100.0


def norm(c):
    if c % 100 != 0 and c % 10 == 0:
        c += 1
    return c


def hval(h):
    return int(h) if h == int(h) else h


def mk_fmt(comma, dollar):
    def f(c):
        d = c // 100
        body = ("{:,}".format(d) if comma else str(d))
        if c % 100:
            body += ".%02d" % (c % 100)
        return ("$" if dollar else "") + body
    return f


def fh(h):
    return "%g" % h


def build_case(seed, n):
    r = R(seed, n)
    c = {}
    c["rest"] = r.pick(RESTS)
    mi = r.i(12)
    yr = r.pick([2023, 2024, 2025])
    c["mi"] = mi + 1
    c["yr"] = yr
    c["period"] = "%s %d" % (MONTHS[mi], yr)
    firsts = r.sample(FIRST, 12)
    lasts = r.sample(LAST, 12)
    pairs = [firsts[j] + " " + lasts[j] for j in range(12)]
    # budget lines
    nb = 3 + r.i(4)
    cats = r.sample(CATS, nb)
    bl = []
    for cat in cats:
        bd = r.pick([1500, 2000, 2500, 3000, 4000, 5000, 6500, 8000, 12000, 18000, 25000, 40000])
        b = bd * 100
        if r.pct(20):
            b += r.pick([25, 75, 95, 45])
        fr = r.pick([35, 55, 70, 82, 88, 93, 97, 100, 104, 112])
        sd = int(round(bd * fr / 100.0 / 25.0)) * 25
        s = sd * 100
        if r.pct(25):
            s += r.pick([25, 75, 95, 45])
        if fr == 100 and r.pct(50):
            s = b
        bl.append({"category": cat, "b": b, "s": s})
    c["bl"] = bl
    # approvers
    na = 2 + r.i(3)
    titles = r.sample(TITLES, na)
    aps = []
    for j in range(na):
        lim = r.pick([250, 500, 750, 1000, 2500, 5000, 10000]) * 100
        if r.pct(15):
            lim = r.pick([1500, 2000]) * 100 + 75
        aps.append({"name": pairs[j], "title": titles[j], "limit": lim})
    c["ap"] = aps
    # unlisted approver
    if r.pct(50):
        base = aps[r.i(na)]["name"]
        unl = base + "s"
    else:
        unl = pairs[11]
    # transactions
    nt = 5 + r.i(5)
    prefix = r.pick(["INV-", "V-", "PO-", "VCH-"])
    nums = set()
    while len(nums) < nt:
        nums.add(100 + r.i(9900))
    nums = list(nums)
    nums = r.shuffle(nums)
    vendors = r.sample(VENDORS, nt)
    days = sorted([1 + r.i(28) for _ in range(nt)])
    rem = {}
    for b in bl:
        rem[b["category"]] = b["b"] - b["s"]

    def under(lim):
        fr = r.pick([10, 25, 50, 80, 95])
        a = lim * fr // 100 // 100 * 100
        a = max(a, 1500)
        a = min(a, lim)
        if r.pct(30) and a + 45 <= lim:
            a += r.pick([25, 75, 95, 45])
        return a

    txs = []
    for j in range(nt):
        mode = r.i(12)
        cat = r.pick(cats)
        ap = r.pick(aps)
        who = ap["name"]
        lim = ap["limit"]
        if mode <= 3:
            amt = under(lim)
        elif mode == 4:
            amt = lim
        elif mode == 5:
            amt = lim + r.pick([100, 2500, 5000, 10000, 30000])
        elif mode == 6:
            who = "NONE"
            amt = 5000 + r.i(400000)
            amt = amt // 100 * 100 + r.pick([0, 25, 75])
        elif mode == 7:
            who = unl
            amt = 5000 + r.i(300000)
            amt = amt // 100 * 100 + r.pick([0, 25, 75])
        elif mode == 8:
            cat = r.pick(OUTCATS)
            amt = under(lim)
        elif mode == 9:
            cat = r.pick(OUTCATS)
            who = r.pick(["NONE", unl])
            amt = 5000 + r.i(200000)
            amt = amt // 100 * 100
        elif mode == 10:
            ap = max(aps, key=lambda a: a["limit"])
            who = ap["name"]
            amt = max(rem[cat], 0) + r.pick([5000, 10000, 25000])
        else:
            rm = rem[cat]
            if rm >= 2000:
                amt = rm
            else:
                amt = under(lim)
        amt = norm(max(amt, 100))
        txs.append({"ref": prefix + str(nums[j]), "vendor": vendors[j], "category": cat, "amount": amt,
                    "approved_by": who, "date": "%d-%02d-%02d" % (yr, c["mi"], days[j])})
    c["tx"] = txs
    # payroll
    npay = 3 + r.i(4)
    pay = []
    total = 0
    for j in range(npay):
        emp = pairs[4 + j]
        sch = r.pick([16, 20, 24, 28, 32, 36, 40])
        paid = sch + r.pick([-4, -2, -0.5, 0, 0, 0, 1, 2.5, 5.25, 8, 0.25])
        paid = max(paid, 4)
        rate = r.pick([1450, 1500, 1625, 1800, 2000, 2250, 2575])
        g = (int(paid * 4) * rate + 2) // 4
        g = norm(g)
        total += g
        pay.append({"employee": emp, "role": r.pick(ROLES), "paid": paid, "sched": sch, "gross": g})
    c["pay"] = pay
    f = r.pick([90, 95, 98, 100, 102, 105, 112])
    if f == 100:
        pb = norm(total)
    else:
        pb = int(round(total * f / 100.0 / 5000.0)) * 5000
        pb = max(pb, 5000)
    c["pb"] = pb
    return r, c


def tbl(r, cols, rows):
    cols = list(cols)
    if r.pct(60):
        cols = r.shuffle(cols)
    sep = r.pick([" | ", " | ", "\t"])
    lines = [sep.join(h for h, _ in cols)]
    if r.pct(40):
        lines.append("-" * 24)
    for i, row in enumerate(rows):
        lines.append(sep.join(g(row, i) for _, g in cols))
    return lines


def layout_a(r, c, F, abbr):
    L = []
    L.append(r.pick(["%s - month-end packet, %s", "%s: %s close-out packet", "%s | Month-End Review | %s"]) % (c["rest"], c["period"]))
    L.append("")
    L.append(r.pick(["BUDGET REPORT", "Budget Report (period to date)", "1. Budget report"]))
    spent_h = r.pick(["YTD Actual", "Actual YTD", "YTD"]) if abbr else r.pick(["Spent to Date", "Expended to Date", "Actual Spent"])
    cols = [(r.pick(["Category", "Budget Category", "Line Item", "Account"]), lambda b, i: b["category"]),
            (r.pick(["Budget", "Budgeted", "Approved Budget", "Period Budget"]), lambda b, i: F(b["b"])),
            (spent_h, lambda b, i: F(b["s"])),
            ("GL", lambda b, i: str(5000 + 100 * i))]
    L += tbl(r, cols, c["bl"])
    L.append("Note: spent-to-date figures do not include the register transactions below.")
    L.append("")
    L.append(r.pick(["APPROVAL LIMITS", "Spending authority", "2. Approvers and limits"]))
    cols = [(r.pick(["Approver", "Name", "Authorized Approver"]), lambda a, i: a["name"]),
            ("Title", lambda a, i: a["title"]),
            (r.pick(["Limit", "Approval Limit", "Max Single Purchase", "Single-Expenditure Cap"]), lambda a, i: F(a["limit"]))]
    L += tbl(r, cols, c["ap"])
    L.append("")
    L.append(r.pick(["EXPENDITURE REGISTER", "Expenditure register - month", "3. Invoices and vouchers"]))
    cols = [(r.pick(["Ref", "Invoice #", "Voucher", "PO/Inv"]), lambda t, i: t["ref"]),
            ("Date", lambda t, i: t["date"]),
            ("Vendor", lambda t, i: t["vendor"]),
            (r.pick(["Category", "Charged To", "GL Category"]), lambda t, i: t["category"]),
            (r.pick(["Amount", "Invoice Amt", "Total"]), lambda t, i: F(t["amount"])),
            (r.pick(["Approved By", "Signed Off By", "Approver"]), lambda t, i: t["approved_by"])]
    L += tbl(r, cols, c["tx"])
    L.append("NONE = no signature on file.")
    L.append("")
    L.append(r.pick(["PAYROLL REGISTER", "Payroll register - pay period", "4. Payroll"]))
    cols = [(r.pick(["Employee", "Name", "Staff Member"]), lambda p, i: p["employee"]),
            ("Role", lambda p, i: p["role"]),
            (r.pick(["Sched Hrs", "Scheduled Hours", "Approved Schedule (hrs)"]), lambda p, i: fh(p["sched"])),
            (r.pick(["Hours Paid", "Paid Hrs", "Hrs Paid"]), lambda p, i: fh(p["paid"])),
            (r.pick(["Gross Pay", "Gross", "Gross Wages"]), lambda p, i: F(p["gross"]))]
    L += tbl(r, cols, c["pay"])
    L.append(r.pick(["Total payroll (labor) budget for the period: %s", "Labor budget, period: %s approved"]) % F(c["pb"]))
    return L


def layout_b(r, c, F, abbr):
    start = r.i(3)
    # budget paragraph
    bstyles = [0, 2] if start == 2 else [0, 1, 2]
    bs = []
    st = r.pick(bstyles)
    for b in c["bl"]:
        if st == 0:
            bs.append("%s is budgeted at %s with %s spent to date" % (b["category"], F(b["b"]), F(b["s"])))
        elif st == 1:
            bs.append("For %s, the budget is %s and we have spent %s so far" % (b["category"], F(b["b"]), F(b["s"])))
        else:
            if abbr:
                bs.append("%s: %s budget, %s YTD actual" % (b["category"], F(b["b"]), F(b["s"])))
            else:
                bs.append("%s: %s budget, %s expended to date" % (b["category"], F(b["b"]), F(b["s"])))
    bpara = "Looking at the budget report, " if start == 0 else ""
    if start == 0 or st == 1:
        bpara = "Budget report for the period. " if start != 0 else bpara
    bpara += ". ".join(bs) + ". These spent-to-date figures were taken before the register transactions."
    if start == 0 and st != 1:
        pass
    # approvers
    astyle = 0 if start == 1 else r.i(2)
    asents = []
    for a in c["ap"]:
        if astyle == 0:
            asents.append("%s (%s) can approve a single expenditure up to %s" % (a["name"], a["title"], F(a["limit"])))
        else:
            asents.append("Anything signed by %s must stay under a per-purchase limit of %s" % (a["name"], F(a["limit"])))
    apara = "Approval policy: " if astyle == 1 and start != 1 else ""
    apara += ". ".join(asents) + ". Larger purchases need a higher-level signature."
    # transactions
    ts = []
    tst = r.i(3)
    for t in c["tx"]:
        if tst == 0:
            ts.append("%s is a %s invoice from %s charged to %s, approved by %s" % (t["ref"], F(t["amount"]), t["vendor"], t["category"], t["approved_by"]))
        elif tst == 1:
            ts.append("%s billed %s on %s against %s; approval: %s" % (t["vendor"], F(t["amount"]), t["ref"], t["category"], t["approved_by"]))
        else:
            ts.append("On %s we paid %s %s under %s for %s, signed off by %s" % (t["date"], t["vendor"], F(t["amount"]), t["ref"], t["category"], t["approved_by"]))
    tpara = "Expenditure register for the month. " + ". ".join(ts) + ". NONE means nobody signed."
    # payroll
    ps = []
    pst = r.i(2)
    for p in c["pay"]:
        if pst == 0:
            ps.append("%s was paid %s hours against %s scheduled hours, for gross pay of %s this period" % (p["employee"], fh(p["paid"]), fh(p["sched"]), F(p["gross"])))
        else:
            ps.append("%s: scheduled %s hrs, paid %s hrs, gross %s on the register" % (p["employee"], fh(p["sched"]), fh(p["paid"]), F(p["gross"])))
    ppara = r.pick(["The labor budget for the period is %s. ", "Total payroll budget: %s for this period. "]) % F(c["pb"])
    ppara += "Payroll register: " + ". ".join(ps) + ". All of these were paid through the weekly run."
    intro = "%s month-end notes for %s." % (c["rest"], c["period"])
    if start == 0:
        paras = [intro, bpara, apara, tpara, ppara]
    elif start == 1:
        paras = [apara, bpara, tpara, ppara]
    else:
        paras = [bpara, apara, tpara, ppara]
    return [x for p in paras for x in (p, "")][:-1]


def layout_c(r, c, F, abbr):
    L = []
    d = 1
    L.append("=== DOC %d: Budget report, %s (%s) ===" % (d, c["rest"], c["period"]))
    bst = r.i(2)
    for b in c["bl"]:
        if bst == 0 or not abbr:
            L.append("%s: budget %s; spent to date %s" % (b["category"], F(b["b"]), F(b["s"])))
        else:
            L.append("%s - budget %s - YTD %s" % (b["category"], F(b["b"]), F(b["s"])))
    L.append("(spent figures are before the vouchers in this packet)")
    d += 1
    L.append("")
    L.append("=== DOC %d: Memo, spending authority ===" % d)
    mst = r.i(2)
    for a in c["ap"]:
        if mst == 0:
            L.append("- %s (%s): up to %s per expenditure" % (a["name"], a["title"], F(a["limit"])))
        else:
            L.append("%s may approve any single expenditure of up to %s each" % (a["name"], F(a["limit"])))
    d += 1
    vst = r.i(2)
    for t in c["tx"]:
        L.append("")
        L.append("=== DOC %d: Voucher %s ===" % (d, t["ref"]))
        d += 1
        memo = r.pick(MEMOS)
        if vst == 0:
            parts = ["Vendor: %s   Date: %s" % (t["vendor"], t["date"]),
                     "Charge to: %s   Amount: %s" % (t["category"], F(t["amount"])),
                     "Memo: %s" % memo,
                     "Approved by: %s" % t["approved_by"]]
            L += r.shuffle(parts)
        else:
            L.append("Invoice from %s dated %s for %s, %s. Charge to %s. Approved by: %s" % (t["vendor"], t["date"], F(t["amount"]), memo, t["category"], t["approved_by"]))
    L.append("")
    L.append("=== DOC %d: Payroll summary ===" % d)
    L.append(r.pick(["Labor budget for the period: %s", "Approved labor budget %s for the pay period"]) % F(c["pb"]))
    qst = r.i(2)
    for p in c["pay"]:
        if qst == 0:
            L.append("%s | %s | sched %s h | paid %s h | gross %s" % (p["employee"], p["role"], fh(p["sched"]), fh(p["paid"]), F(p["gross"])))
        else:
            L.append("%s (%s): %s hours paid vs %s scheduled, gross pay %s" % (p["employee"], p["role"], fh(p["paid"]), fh(p["sched"]), F(p["gross"])))
    return L


def make_row(seed, i):
    n = 12 * 1000 + i
    r, c = build_case(seed, n)
    comma = r.pct(50)
    dollar = r.pct(40)
    abbr = r.pct(50)
    F = mk_fmt(comma, dollar)
    lay = (i + seed) % 3
    if lay == 0:
        lines = layout_a(r, c, F, abbr)
    elif lay == 1:
        lines = layout_b(r, c, F, abbr)
    else:
        lines = layout_c(r, c, F, abbr)
    text = "\n".join(lines)
    facts = {
        "budget_lines": [{"category": b["category"], "budget": mval(b["b"]), "spent_to_date": mval(b["s"])} for b in c["bl"]],
        "approvers": [{"name": a["name"], "limit": mval(a["limit"])} for a in c["ap"]],
        "transactions": [{"ref": t["ref"], "vendor": t["vendor"], "category": t["category"], "amount": mval(t["amount"]), "approved_by": t["approved_by"]} for t in c["tx"]],
        "payroll_budget": mval(c["pb"]),
        "payroll": [{"employee": p["employee"], "hours_paid": hval(p["paid"]), "scheduled_hours": hval(p["sched"]), "gross_pay": mval(p["gross"])} for p in c["pay"]],
    }
    return {"id": "d-s%d-t12-%02d" % (seed, i), "sample_no": 12, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(make_row(a.seed, i)))


if __name__ == "__main__":
    main()
