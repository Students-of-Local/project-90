import argparse
import hashlib
import json
import sys

CATS = ["food", "beverage", "supplies", "utilities", "repairs", "marketing"]
CUES = {
    "food": ["Food", "Food cost"],
    "beverage": ["Beverage", "Bar"],
    "supplies": ["Supplies", "Paper & cleaning"],
    "utilities": ["Utilities", "Gas & electric"],
    "repairs": ["Repairs", "Maintenance"],
    "marketing": ["Marketing", "Advertising"],
}
TSC = {"signed": ["signed", "signed off"], "unsigned": ["unsigned", "not signed", "missing"]}
ITEMS = {
    "food": ["produce and dairy", "frozen proteins", "dry goods", "bakery order"],
    "beverage": ["draft kegs", "coffee beans", "bottled mixers", "wine case order"],
    "supplies": ["takeout containers", "sanitizer and towels", "napkins and liners"],
    "utilities": ["monthly gas bill", "electric service", "water and sewer"],
    "repairs": ["walk-in cooler service", "dish machine repair", "hood cleaning"],
    "marketing": ["menu printing", "social media ads", "flyer mailing"],
}
RANGE = {
    "food": (400, 6000), "beverage": (300, 3000), "supplies": (80, 1200),
    "utilities": (200, 1800), "repairs": (150, 3500), "marketing": (100, 1500),
}
GL = {"food": 5100, "beverage": 5200, "supplies": 6100, "utilities": 6200, "repairs": 6300, "marketing": 6400}
VENDORS = {
    "food": ["Harbor Supply Co", "Lakeside Produce", "Prairie Meats", "Summit Dairy", "Greenfield Wholesale"],
    "beverage": ["Delta Beverage", "Copperline Spirits", "Northwind Coffee", "Valley Brewing"],
    "supplies": ["Pine Paper Co", "BrightWash Supply", "Anchor Packaging"],
    "utilities": ["Metro Gas Works", "Riverbend Electric", "Clearwater Utilities"],
    "repairs": ["Ironside Repair", "Kestrel HVAC", "Apex Refrigeration Service"],
    "marketing": ["Northgate Print", "Brightside Media", "Local Ledger Ads"],
}
NA = ["Maple", "Copper", "Willow", "Harbor", "Juniper", "Saffron", "Larkspur", "Granite", "Amber", "Orchard", "Birch", "Tamarind"]
NB = ["Hollow", "Table", "Fork", "Ridge", "Lantern", "Pointe", "Court", "Crossing", "Row", "Square"]
NC = ["Bistro", "Grill", "Kitchen", "Cafe", "Tavern", "Diner", "Eatery"]
SURN = ["Okafor", "Brandt", "Nguyen", "Castellano", "Hartley", "Lindqvist", "Moreau", "Baptiste",
        "Ivanova", "Kowalski", "Delgado", "Takahashi", "Whitaker", "Osei", "Brennan", "Farouk"]
INITS = list("ABCDEFGHJKLMNPRSTW")
FIRST = ["Ana", "Tom", "Ivy", "Marcus", "Priya", "Leo", "Dana", "Omar", "Rosa", "Kenji", "Hannah", "Felix",
         "Nadia", "Pablo", "Grace", "Victor", "Mina", "Jonas", "Carla", "Eli"]
LAST = ["Duarte", "Weller", "Chen", "Rivera", "Patel", "Hughes", "Santos", "Bishop", "Novak", "Mercer", "Quinn",
        "Alvarez", "Tran", "Cole", "Ibrahim", "Fischer", "Okoye", "Lund", "Marsh", "Reyes"]
DEPTS = ["Line", "FOH", "BOH", "Bar", "Prep", "Host"]
NOTES = ["monthly", "standing order", "contract", "as needed", "seasonal", "per menu plan"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
HOURS = [1600, 2000, 2400, 2850, 3200, 3525, 3600, 3775, 3850, 4000, 4200, 4450]
RATES = [1450, 1500, 1625, 1700, 1725, 1800, 1950, 2075, 2150, 2250, 2400, 2800]


class R(object):
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self):
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        self.k += 1
        return int(h[:12], 16)

    def i(self, a, b):
        return a + self.u() % (b - a + 1)

    def c(self, seq):
        return seq[self.u() % len(seq)]

    def p(self, pct):
        return self.u() % 100 < pct

    def sample(self, seq, k):
        pool = list(seq)
        out = []
        for _ in range(k):
            out.append(pool.pop(self.u() % len(pool)))
        return out


def val(c):
    return c // 100 if c % 100 == 0 else c / 100


def mfmt(c, st):
    dol, rem = divmod(c, 100)
    s = f"{dol:,}" if st["comma"] else str(dol)
    if rem or st["dec"]:
        s += f".{rem:02d}"
    return ("$" if st["dollar"] else "") + s


def hfmt(h):
    whole, rem = divmod(h, 100)
    if rem == 0:
        return str(whole)
    if rem % 10 == 0:
        return f"{whole}.{rem // 10}"
    return f"{whole}.{rem:02d}"


def rfmt(c, dollar):
    return ("$" if dollar else "") + f"{c // 100}.{c % 100:02d}"


def join_names(a):
    if len(a) == 1:
        return a[0]
    return ", ".join(a[:-1]) + " and " + a[-1]


def mk_budget(r, sumc, mode):
    sd = sumc // 100
    if sumc == 0:
        return r.c([5, 8, 10, 15, 20, 25]) * 10000
    if mode == "eq":
        return sumc
    if mode == "below":
        m = r.i(1, max(1, sd // 4))
        return sumc - m * 100
    if mode == "above":
        m = r.i(1, max(2, sd // 3))
        return sumc + m * 100
    return ((sd // 250) + 1) * 250 * 100


def build(seed, n):
    r = R(seed, n)
    restaurant = r.c(NA) + " " + r.c(NB) + " " + r.c(NC)
    na = r.i(2, 4)
    sn = r.sample(SURN, na + 2)
    names = [r.c(INITS) + ". " + s for s in sn]
    approvers = names[:na]
    outsiders = names[na:]
    kb = r.i(3, 5)
    bcats = r.sample(CATS, kb)
    unb = [c for c in CATS if c not in bcats]
    nt = r.i(6, 9)
    prefix = r.c(["INV-", "PO-", "INV", "VND-"])
    num = r.i(1000, 8000)
    days = sorted([r.i(1, 28) for _ in range(nt)])
    month = r.i(1, 12)
    txns = []
    for i in range(nt):
        if unb and n % 4 != 3 and r.p(22):
            cat = r.c(unb)
        else:
            cat = r.c(bcats)
        lo, hi = RANGE[cat]
        dollars = r.i(lo, hi)
        if r.p(40):
            dollars = max(lo, dollars // 5 * 5)
        cents = 0 if r.p(60) else r.c([25, 50, 75, 99, 10, 40])
        amt = dollars * 100 + cents
        u = r.i(0, 99)
        if u < 14:
            appr = "none"
        elif u < 28:
            appr = r.c(outsiders)
        else:
            appr = r.c(approvers)
        num += r.i(1, 9)
        txns.append({
            "ref": f"{prefix}{num}", "vendor": r.c(VENDORS[cat]), "cat": cat, "amt": amt,
            "appr": appr, "date": f"{month:02d}/{days[i]:02d}", "item": r.c(ITEMS[cat]),
        })
    sums = {c: 0 for c in bcats}
    for t in txns:
        if t["cat"] in sums:
            sums[t["cat"]] += t["amt"]
    focus = None
    for c in bcats:
        if sums[c] > 0:
            focus = c
            break
    bud = []
    for c in bcats:
        if c == focus:
            mode = ["eq", "below", "above"][(n + seed) % 3]
        else:
            mode = r.c(["eq", "below", "above", "round", "round", "above"])
        bud.append((c, mk_budget(r, sums[c], mode)))
    # payroll
    pm = (n + seed) % 4
    ne = r.i(3, 7)
    fn = r.sample(FIRST, ne)
    ln = r.sample(LAST, ne)
    eid = r.i(100, 400)
    emps = []
    for i in range(ne):
        h = r.c(HOURS)
        rc = r.c(RATES)
        if pm == 0:
            h = (h // 50) * 50
            rc = (rc // 50) * 50
        ts = "unsigned" if r.p(25) else "signed"
        eid += r.i(1, 7)
        emps.append({"name": fn[i] + " " + ln[i], "h": h, "rate": rc, "ts": ts,
                     "eid": f"E-{eid}", "dept": r.c(DEPTS)})
    if n % 5 == 2:
        emps[0]["ts"] = "unsigned"
    if n % 5 == 4:
        for e in emps:
            e["ts"] = "signed"
    tot4 = sum(e["h"] * e["rate"] for e in emps)
    tot_d = tot4 // 10000
    if pm == 0 and tot4 % 100 == 0:
        pb = tot4 // 100
    elif pm == 0 or pm == 1:
        pb = (tot_d + r.i(20, 700)) * 100
    elif pm == 2:
        pb = (tot_d - r.i(20, min(600, tot_d // 3))) * 100
    else:
        base = (tot_d // 500) * 500
        if (n // 2) % 2 == 0 and base > 0 and tot4 - base * 10000 >= 10000:
            pb = base * 100
        else:
            pb = (tot_d // 500 + 1) * 500 * 100
    facts = {
        "restaurant": restaurant,
        "approvers": approvers,
        "budget_lines": [{"category": c, "budget": val(b)} for c, b in bud],
        "payroll_budget": val(pb),
        "payroll": [{"employee": e["name"], "hours": val(e["h"]), "rate": val(e["rate"]),
                     "timesheet": e["ts"]} for e in emps],
        "transactions": [{"ref": t["ref"], "vendor": t["vendor"], "category": t["cat"],
                          "amount": val(t["amt"]), "approved_by": t["appr"]} for t in txns],
    }
    mname = MONTHS[month - 1]
    period = r.c([f"{mname} 2024", f"month of {mname} 2024", f"period ending {mname} 28"])
    st = {
        "comma": r.p(50), "dollar": r.p(60), "dec": r.p(40), "sep": r.c(["pipe", "pad"]),
        "namefirst": r.p(50), "period": period, "unit": r.i(100, 999), "hw": r.c(["hours", "hrs"]),
    }
    lab = {
        "budget": r.c(["Budget", "Allocation", "Period budget"]),
        "cat": r.c(["Category", "Line", "Expense line"]),
        "emp": r.c(["Employee", "Name", "Staff member"]),
        "hours": r.c(["Hours", "Hrs", "Paid hrs"]),
        "rate": r.c(["Rate", "Hourly rate", "$/hr"]),
        "ts": r.c(["Timesheet", "Time card", "Timesheet status"]),
        "ref": r.c(["Ref", "Invoice #", "PO", "Inv no."]),
        "vendor": r.c(["Vendor", "Supplier", "Payee"]),
        "amount": r.c(["Amount", "Total", "Amt", "Invoice total"]),
        "appr": r.c(["Approved by", "Approver", "OK by"]),
        "pbud": r.c(["Payroll budget", "Labor budget", "Wage budget"]),
    }
    d = {"f": facts, "bud": bud, "pb": pb, "emps": emps, "txns": txns}
    return r, d, st, lab


def table(cols, r, st, keepfirst):
    if not keepfirst:
        cols = r.sample(cols, len(cols))
    cnt = len(cols[0][1])
    rows = [[h for h, _ in cols]] + [[c[1][i] for c in cols] for i in range(cnt)]
    if st["sep"] == "pad":
        w = [max(len(rw[j]) for rw in rows) for j in range(len(cols))]
        return ["  ".join(rw[j].ljust(w[j]) for j in range(len(cols))).rstrip() for rw in rows]
    return [" | ".join(rw) for rw in rows]


def layout_a(d, r, st, lab):
    f = d["f"]
    L = []
    title = r.c(["Cost control packet", "Weekly cost-control packet", "Expense and payroll review"])
    per = st["period"]
    if st["namefirst"]:
        L.append(f"{f['restaurant']} | {title} | {per}")
    else:
        L.append(f"{title} - {per} - {f['restaurant']}")
    L.append(f"Unit {st['unit']} | all figures in US dollars")
    L.append("")
    L.append(r.c(["Authorized approvers", "Approvers on file", "Spending approvers"]) + ": "
             + r.c(["; ", ", "]).join(f["approvers"]))
    L.append("")
    L.append("BUDGET BY CATEGORY")
    cols = [
        (lab["cat"], [r.c(CUES[c]) for c, _ in d["bud"]]),
        ("GL", [str(GL[c]) for c, _ in d["bud"]]),
        (lab["budget"], [mfmt(b, st) for _, b in d["bud"]]),
        ("Notes", [r.c(NOTES) for _ in d["bud"]]),
    ]
    L.extend(table(cols, r, st, r.p(60)))
    L.append("")
    L.append("PAYROLL REGISTER")
    L.append(f"{lab['pbud']}: {mfmt(d['pb'], st)}")
    rdol = st["dollar"] and lab["rate"] != "$/hr"
    cols = [
        ("ID", [e["eid"] for e in d["emps"]]),
        (lab["emp"], [e["name"] for e in d["emps"]]),
        ("Dept", [e["dept"] for e in d["emps"]]),
        (lab["hours"], [hfmt(e["h"]) for e in d["emps"]]),
        (lab["rate"], [rfmt(e["rate"], rdol) for e in d["emps"]]),
        (lab["ts"], [r.c(TSC[e["ts"]]) for e in d["emps"]]),
    ]
    keep = r.p(60)
    if keep:
        L.extend(table(cols, r, st, True))
    else:
        L.extend(table(cols, r, st, False))
    L.append("")
    L.append("EXPENSE REGISTER")
    cols = [
        (lab["ref"], [t["ref"] for t in d["txns"]]),
        ("Date", [t["date"] for t in d["txns"]]),
        (lab["vendor"], [t["vendor"] for t in d["txns"]]),
        (lab["cat"], [r.c(CUES[t["cat"]]) for t in d["txns"]]),
        (lab["amount"], [mfmt(t["amt"], st) for t in d["txns"]]),
        (lab["appr"], [t["appr"] for t in d["txns"]]),
    ]
    L.extend(table(cols, r, st, r.p(60)))
    return L


def layout_b(d, r, st, lab):
    f = d["f"]
    rn = f["restaurant"]
    per = st["period"]
    P = []
    if st["namefirst"]:
        P.append(r.c([
            f"{rn} is closing out {per}, and the manager is going through every bill and timesheet before anything else is paid.",
            f"{rn} needs its books checked for {per}; the manager is reviewing each bill and each timesheet.",
        ]))
    else:
        P.append(r.c([
            f"Before closing out {per}, the manager at {rn} is going through every bill and timesheet before anything else is paid.",
            f"For {per} at {rn}, the manager is reviewing each bill and each timesheet in unit {st['unit']}.",
        ]))
    P.append(f"Only {join_names(f['approvers'])} may approve a purchase.")
    parts = []
    for c, b in d["bud"]:
        parts.append(f"{r.c(CUES[c])} {r.c(['is budgeted at', 'has', 'is capped at'])} {mfmt(b, st)}")
    P.append("Budget lines for the period: " + "; ".join(parts) + ".")
    pbl = lab["pbud"].lower()
    P.append(f"The {pbl} for the period is {mfmt(d['pb'], st)}.")
    rdol = st["dollar"]
    sents = []
    for e in d["emps"]:
        cue = r.c(TSC[e["ts"]])
        if r.p(50):
            sents.append(f"{e['name']} was paid {hfmt(e['h'])} {st['hw']} at {rfmt(e['rate'], rdol)} an hour, timesheet {cue}.")
        else:
            sents.append(f"{e['name']} ({e['eid']}, {e['dept']}): {hfmt(e['h'])} {st['hw']} at {rfmt(e['rate'], rdol)}/hr, timesheet {cue}.")
    P.append("On the payroll side, " + " ".join(sents))
    sents = []
    for t in d["txns"]:
        cue = r.c(CUES[t["cat"]])
        if r.p(50):
            sents.append(f"{t['ref']} ({t['date']}) from {t['vendor']}, {t['item']}, came to {mfmt(t['amt'], st)} under {cue}, approved by {t['appr']}.")
        else:
            sents.append(f"On {t['date']}, {t['vendor']} billed {mfmt(t['amt'], st)} for {t['item']} coded {cue} ({lab['ref']} {t['ref']}); the approver is {t['appr']}.")
    P.append("Bills in the register: " + " ".join(sents))
    out = []
    for p in P:
        out.append(p)
        out.append("")
    return out[:-1]


def layout_c(d, r, st, lab):
    f = d["f"]
    rn = f["restaurant"]
    L = []
    title = r.c(["COST CONTROL PACKET", "MONTH-END PACKET"])
    if st["namefirst"]:
        L.append(f"{rn} - {title}, {st['period']}")
        L.append("")
        L.append("=== MEMO 1: Approval authority ===")
        L.append("To: kitchen and front-of-house leads")
    else:
        L.append(f"{title}, {st['period']}")
        L.append("")
        L.append("=== MEMO 1: Approval authority ===")
        L.append(f"Re: {rn} spending authority")
    L.append("Until further notice only the following people may approve spending: " + ", ".join(f["approvers"]) + ".")
    L.append("")
    L.append(f"=== BUDGET SHEET ({st['period']}, unit {st['unit']}) ===")
    for c, b in d["bud"]:
        cue = r.c(CUES[c])
        L.append(f"{cue} {'.' * (24 - len(cue))} {mfmt(b, st)}")
    L.append(f"{lab['pbud']}: {mfmt(d['pb'], st)}")
    L.append("")
    L.append("=== PAYROLL SUMMARY ===")
    rdol = st["dollar"]
    for e in d["emps"]:
        L.append(f"{e['eid']} {e['name']} | {e['dept']} | {hfmt(e['h'])} {st['hw']} | {rfmt(e['rate'], rdol)}/hr | {lab['ts']}: {r.c(TSC[e['ts']])}")
    for t in d["txns"]:
        L.append("")
        L.append(f"=== INVOICE {t['ref']} dated {t['date']} ===")
        L.append(f"{lab['vendor']}: {t['vendor']}")
        L.append(f"Items: {t['item']}, qty {r.i(2, 40)}")
        L.append(f"Charge to: {r.c(CUES[t['cat']])}")
        L.append(f"{lab['amount']}: {mfmt(t['amt'], st)}   Terms: Net {r.c([15, 30, 45])}")
        L.append(f"{lab['appr']}: {t['appr']}")
    return L


def render(seed, n):
    r, d, st, lab = build(seed, n)
    layout = (n + seed) % 3
    if layout == 0:
        L = layout_a(d, r, st, lab)
    elif layout == 1:
        L = layout_b(d, r, st, lab)
    else:
        L = layout_c(d, r, st, lab)
    return "\n".join(L), d["f"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = render(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text = text + "\nPacket copy " + str(n)
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t12-{n:02d}", "sample_no": 12, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
