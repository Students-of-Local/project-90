import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

CATS = ["food", "beverage", "paper_goods", "cleaning", "repairs", "utilities", "equipment", "marketing"]
CUES = {
    "food": ["Food Purchases", "Food Cost"],
    "beverage": ["Beverage Purchases", "Bar and Beverage"],
    "paper_goods": ["Paper Goods", "Disposables"],
    "cleaning": ["Cleaning Supplies", "Janitorial"],
    "repairs": ["Repairs & Maintenance", "Repair Service"],
    "utilities": ["Utilities", "Gas and Electric"],
    "equipment": ["Smallwares and Equipment", "New Equipment"],
    "marketing": ["Marketing", "Advertising"],
}
VENDORS = {
    "food": ["Harvest Row Produce", "Prairie Meat Co.", "Lakeside Provisions"],
    "beverage": ["Northfield Drink Dist.", "Summit Coffee Roasters", "Riverbend Drinks"],
    "paper_goods": ["Pioneer Packaging", "Greenleaf Supply"],
    "cleaning": ["BrightWay Chemical", "Spotless Supply House"],
    "repairs": ["Ironside Mechanical", "Quick Fix Appliance"],
    "utilities": ["Citywide Power", "Metro Gas Works"],
    "equipment": ["Restaurant Depot Direct", "Steelcraft Wares"],
    "marketing": ["Brightside Print", "Local Ledger Media"],
}
FIRST = ["Dana", "Lee", "Ana", "Ben", "Marta", "Omar", "Priya", "Tomas", "Keiko", "Sam", "Rosa", "Idris",
         "Nadia", "Hugo", "Mei", "Carlos", "Yara", "Felix", "Gina", "Victor"]
LAST = ["Ruiz", "Chao", "Torres", "Okafor", "Lindqvist", "Haddad", "Nair", "Kowalski", "Mori", "Bianchi",
        "Adeyemi", "Petrov", "Silva", "Novak", "Tran", "Fischer", "Mbeki", "Costa", "Larsen", "Duarte"]
RESTAURANTS = ["Harbor Light Grill", "Maple Street Bistro", "Copper Kettle Diner", "Blue Heron Cafe",
               "Juniper Table", "Old Mill Tavern", "Sunrise Kitchen", "Cedar & Stone Eatery",
               "Willow Creek Grill", "Marigold Cafe"]
ROLES = ["General Manager", "Kitchen Manager", "Shift Lead", "Owner", "Assistant Manager"]
DEPTS = ["Kitchen", "Front of house", "Dishroom", "Prep"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def r(self, m):
        self.k += 1
        m = max(1, int(m))
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def pick(self, seq):
        return seq[self.r(len(seq))]

    def shuffle(self, seq):
        a = list(seq)
        for i in range(len(a) - 1, 0, -1):
            j = self.r(i + 1)
            a[i], a[j] = a[j], a[i]
        return a


def tidy(x):
    if isinstance(x, float) and x == int(x):
        return int(x)
    return x


def ns(x, comma=False):
    x = tidy(x)
    if isinstance(x, int):
        return f"{x:,}" if comma else str(x)
    s = f"{x:,.2f}" if comma else f"{x:.2f}"
    return s.rstrip("0").rstrip(".")


def gen_names(r, count, used):
    out = []
    while len(out) < count:
        nm = r.pick(FIRST) + " " + r.pick(LAST)
        if nm in used:
            continue
        used.add(nm)
        out.append(nm)
    return out


def gen_facts(r):
    order = r.shuffle(CATS)
    k = 3 + r.r(5)
    lc = order[:k]
    oc = order[k:]
    bases = [400, 600, 800, 1200, 1500, 2000, 2500, 3000, 4500, 6000, 9000, 12000]
    budget = {}
    spent = {}
    lines = []
    for c in lc:
        b = r.pick(bases)
        s = 0 if r.r(6) == 0 else (r.r(86) * b // 100) // 10 * 10
        budget[c] = b
        spent[c] = s
        lines.append({"category": c, "budget": b, "spent_before": s})

    used = set()
    na = 2 + r.r(3)
    anames = gen_names(r, na, used)
    limits = [r.pick([2500, 3000, 5000])]
    pool = [250, 300, 500, 750, 1000, 1500]
    pool = r.shuffle(pool)
    limits += pool[:na - 1]
    limits = r.shuffle(limits)
    approvers = [(anames[i], limits[i]) for i in range(na)]

    running = dict(spent)

    def rem(c):
        return budget[c] - running[c]

    def try_intent(it):
        if it in ("ok", "atlimit", "unnone"):
            cs = [c for c in r.shuffle(lc) if rem(c) >= 40]
            for c in cs:
                if it == "ok":
                    aps = [a for a in r.shuffle(approvers) if min(a[1], rem(c)) >= 40]
                    if aps:
                        a = aps[0]
                        up = min(a[1], rem(c))
                        return c, 5 * (8 + r.r(up // 5 - 7)), a[0]
                elif it == "atlimit":
                    aps = [a for a in r.shuffle(approvers) if a[1] <= rem(c)]
                    if aps:
                        return c, aps[0][1], aps[0][0]
                else:
                    up = min(rem(c), 3500)
                    return c, 5 * (8 + r.r(up // 5 - 7)), "None"
            return None
        if it == "unlim":
            for c in r.shuffle(lc):
                aps = [a for a in r.shuffle(approvers) if rem(c) - a[1] >= 5]
                if aps:
                    a = aps[0]
                    smax = (rem(c) - a[1]) // 5
                    steps = 1 + r.r(min(40, smax))
                    return c, a[1] + 5 * steps, a[0]
            return None
        if it == "unbud":
            if not oc:
                return None
            c = r.pick(oc)
            a = r.pick(approvers)
            return c, 5 * (8 + r.r(a[1] // 5 - 7)), a[0]
        if it == "over":
            for c in r.shuffle(lc):
                base = max(rem(c), 0)
                aps = [a for a in approvers if a[1] - base >= 5]
                if aps:
                    a = r.pick(aps)
                    smax = (a[1] - base) // 5
                    steps = 1 + r.r(min(30, smax))
                    return c, base + 5 * steps, a[0]
            return None
        return None

    deck = r.shuffle(["ok", "atlimit", "unlim", "unnone", "unbud", "over", "ok", "ok", "ok", "unbud"])
    weighted = ["ok"] * 4 + ["atlimit"] + ["unlim"] * 2 + ["unnone"] * 2 + ["unbud"] * 2 + ["over"] * 2
    nt = 5 + r.r(6)
    prefix = r.pick(["INV-", "CHK-", "INV-", "AP-"])
    refno = 100 + r.r(800)
    tx = []
    for j in range(nt):
        it = deck[j] if j < len(deck) else r.pick(weighted)
        if r.r(4) == 0:
            it = r.pick(weighted)
        res = None
        for t in [it, "unbud", "ok", "unnone"]:
            res = try_intent(t)
            if res:
                break
        if not res:
            res = (r.pick(lc), 5 * (10 + r.r(60)), "None")
        c, amt, ap = res
        if c in running:
            running[c] += amt
        tx.append({"ref": f"{prefix}{refno}", "category": c, "amount": amt, "approver": ap})
        refno += 1 + r.r(3)

    ot_hours = r.pick([40, 40, 40, 40, 35])
    mult = r.pick([1.5, 1.5, 1.5, 2])
    mult = tidy(mult)
    ne = 3 + r.r(5)
    enames = gen_names(r, ne, used)
    payroll = []
    total = 0.0
    for nm in enames:
        rate = 12 + r.r(17) + r.pick([0, 0.5])
        kind = r.r(8)
        if kind == 0:
            h = ot_hours
        elif kind <= 3:
            h = ot_hours + 1 + r.r(12)
        else:
            h = 16 + r.r(ot_hours - 16)
        exp = round(rate * min(h, ot_hours) + rate * mult * max(0, h - ot_hours), 2)
        pk = r.r(10)
        if pk <= 5:
            paid = exp
        elif pk == 6:
            paid = exp + 5 * (1 + r.r(12))
        elif pk == 7:
            if h > ot_hours:
                paid = rate * h
            else:
                paid = exp - 5 * (1 + r.r(8))
        elif pk == 8:
            paid = exp * (1 + (2 + r.r(6)) / 100.0)
        else:
            paid = exp * (1 - (2 + r.r(6)) / 100.0)
        paid = round(paid, 2)
        total += paid
        payroll.append({"employee": nm, "hours": tidy(h), "rate": tidy(float(rate)), "paid": tidy(paid)})
    total = round(total, 2)
    bk = r.r(6)
    if bk == 0:
        pb = int(total) if total == int(total) else int(total) + 1
    else:
        ratio = r.pick([0.92, 0.97, 1.0, 1.03, 1.08, 1.15])
        pb = int(round(total * ratio / 10.0)) * 10
    pb = max(pb, 100)

    return {
        "budget_lines": lines,
        "approvers": [{"name": a[0], "limit": a[1]} for a in approvers],
        "transactions": tx,
        "overtime_after_hours": ot_hours,
        "overtime_multiplier": mult,
        "payroll_budget": pb,
        "payroll": payroll,
    }


def table(r, cols, rows, sep):
    idx = list(range(len(cols)))
    if r.r(2):
        idx = r.shuffle(idx)
    out = [sep.join(cols[i][0] for i in idx)]
    for row in rows:
        out.append(sep.join(cols[i][1](row) for i in idx))
    return "\n".join(out)


def render(r, f, layout):
    comma = r.r(2) == 1
    dol = r.r(2) == 1
    abbr = r.r(2) == 1
    lead = r.r(3) == 0
    tabsep = r.r(2) == 1
    sep = "\t" if tabsep else " | "
    style = r.r(2)

    def M(x):
        return ("$" if dol else "") + ns(x, comma)

    def RT(x):
        return ("$" if dol else "") + ns(x, False)

    def cue(c):
        idx = style
        if r.r(5) == 0:
            idx = 1 - idx
        return CUES[c][idx]

    L = {
        "budget": r.pick(["Budget", "Approved budget", "Allocation", "Weekly budget"]),
        "spent": r.pick(["Spent YTD", "YTD spend"]) if abbr else r.pick(["Spent so far", "Spent to date", "Already spent"]),
        "limit": r.pick(["Limit", "Approval limit", "Max per invoice", "Cap"]),
        "ref": r.pick(["Ref", "Invoice no", "Doc ref", "Check/Inv"]),
        "cat": r.pick(["Category", "Expense type", "GL line", "Coded to"]),
        "amount": r.pick(["Amount", "Total due", "Invoice total"]),
        "approver": r.pick(["Approved by", "Approver", "Authorized by", "Sign-off"]),
        "emp": r.pick(["Employee", "Name", "Staff member"]),
        "hours": "Hrs" if abbr else r.pick(["Hours", "Hours worked"]),
        "rate": r.pick(["Rate", "Hourly rate", "Wage"]),
        "paid": r.pick(["Paid", "Gross paid", "Gross pay", "Pay issued"]),
    }
    hrs_word = "hrs" if abbr else "hours"
    rest = r.pick(RESTAURANTS)
    base = date(2024, 1, 1) + timedelta(days=r.r(300))
    wk = base + timedelta(days=6)
    aps = f["approvers"]
    n0 = aps[0]["name"]
    oh = ns(f["overtime_after_hours"])
    ml = ns(f["overtime_multiplier"])
    ot_kind = r.r(3)
    if ot_kind == 0:
        ot_text = f"Overtime rule: hours over {oh} in a week are paid at {ml} times the regular rate."
    elif ot_kind == 1:
        if abbr:
            ot_text = f"OT threshold: {oh} hrs per week; OT multiplier: {ml}."
        else:
            ot_text = f"Overtime starts after {oh} hours in a week and is paid at a multiplier of {ml}."
    else:
        ot_text = f"A premium applies after {oh} hours worked in a week, paid at {ml} times base pay."
    pb_kind = r.r(3)
    pbm = M(f["payroll_budget"])
    if pb_kind == 0:
        pb_text = f"Payroll budget for the week: {pbm}."
    elif pb_kind == 1:
        pb_text = f"Weekly labor budget (payroll) is set at {pbm}."
    else:
        pb_text = f"The payroll cap this period is {pbm}."

    for t in f["transactions"]:
        t["_vendor"] = r.pick(VENDORS[t["category"]])
        t["_date"] = (base + timedelta(days=r.r(7))).isoformat()

    def auth_phrase(a):
        k = r.r(3)
        if k == 0:
            return f"{a['name']} up to {M(a['limit'])}"
        if k == 1:
            return f"{a['name']} (maximum {M(a['limit'])})"
        return f"{a['name']} with a cap of {M(a['limit'])}"

    parts = []
    if layout == 0:
        if lead:
            header = f"{n0} requested this review for {rest}, week ending {wk.isoformat()}."
        else:
            header = f"{rest} - weekly cost-control packet, week ending {wk.isoformat()}."
        period = r.pick(["Weekly", "Monthly"])
        sec = {}
        bt = table(r, [
            (L["cat"], lambda x: cue(x["category"])),
            (L["budget"], lambda x: M(x["budget"])),
            (L["spent"], lambda x: M(x["spent_before"])),
            ("Period", lambda x: period),
        ], f["budget_lines"], sep)
        sec["b"] = r.pick(["BUDGET SCHEDULE", "Budget lines", "Budget by line"]) + "\n" + bt + \
            "\nNote: the spent figures are what was already spent before the invoices listed below."
        roles = {a["name"]: r.pick(ROLES) for a in aps}
        at = table(r, [
            ("Name", lambda x: x["name"]),
            (L["limit"], lambda x: M(x["limit"])),
            ("Role", lambda x: roles[x["name"]]),
        ], aps, sep)
        sec["a"] = r.pick(["APPROVAL AUTHORITY", "Who may approve invoices"]) + "\n" + at
        it = table(r, [
            (L["ref"], lambda x: x["ref"]),
            ("Date", lambda x: x["_date"]),
            ("Vendor", lambda x: x["_vendor"]),
            (L["cat"], lambda x: cue(x["category"])),
            (L["amount"], lambda x: M(x["amount"])),
            (L["approver"], lambda x: x["approver"]),
        ], f["transactions"], sep)
        sec["i"] = r.pick(["INVOICE REGISTER", "Invoices received this week", "Check and invoice register"]) + "\n" + it
        depts = {p["employee"]: r.pick(DEPTS) for p in f["payroll"]}
        pt = table(r, [
            (L["emp"], lambda x: x["employee"]),
            ("Dept", lambda x: depts[x["employee"]]),
            (L["hours"], lambda x: ns(x["hours"])),
            (L["rate"], lambda x: ns(x["rate"])),
            (L["paid"], lambda x: M(x["paid"])),
        ], f["payroll"], sep)
        sec["p"] = r.pick(["PAYROLL REGISTER", "Payroll for the week"]) + "\n" + ot_text + "\n" + pb_text + "\n" + pt
        keys = r.shuffle(["b", "a", "i", "p"])
        parts = [header] + [sec[k] for k in keys]
    elif layout == 1:
        paras = {}
        sps = "YTD spend" if abbr else "spending so far"
        sents = []
        for b in f["budget_lines"]:
            c = cue(b["category"])
            k = r.r(3)
            if k == 0:
                sents.append(f"{c} has a budget of {M(b['budget'])} and {M(b['spent_before'])} has been spent so far.")
            elif k == 1:
                sents.append(f"The {c} line is budgeted at {M(b['budget'])} with {M(b['spent_before'])} already spent before this week's invoices.")
            else:
                sents.append(f"For {c}, the budget is {M(b['budget'])} and {sps} stands at {M(b['spent_before'])}.")
        paras["b"] = f"Budget schedule for {rest} (week ending {wk.isoformat()}): " + " ".join(sents)
        phr = [auth_phrase(a) for a in aps]
        if lead:
            paras["a"] = "; ".join(phr) + " per invoice. Nobody else may sign off on spending."
        else:
            paras["a"] = "Invoice sign-off authority is limited per invoice as follows: " + "; ".join(phr) + "."
        sents = []
        for t in f["transactions"]:
            c = cue(t["category"])
            k = r.r(3)
            if k == 0:
                sents.append(f"{t['ref']} ({t['_vendor']}, dated {t['_date']}) is coded to {c} for {M(t['amount'])}; approver: {t['approver']}.")
            elif k == 1:
                sents.append(f"{t['_vendor']} billed {M(t['amount'])} on {t['_date']} under {c}, reference {t['ref']}, approval: {t['approver']}.")
            else:
                sents.append(f"On {t['_date']} {t['_vendor']} sent {t['ref']}, a {c} invoice totaling {M(t['amount'])}, approver {t['approver']}.")
        paras["i"] = "This week's invoices: " + " ".join(sents)
        sents = []
        for p in f["payroll"]:
            k = r.r(3)
            if k == 0:
                sents.append(f"{p['employee']} worked {ns(p['hours'])} {hrs_word} at {RT(p['rate'])} per hour and was paid {M(p['paid'])}.")
            elif k == 1:
                sents.append(f"{p['employee']}: {ns(p['hours'])} {hrs_word} at a rate of {RT(p['rate'])}, gross pay recorded {M(p['paid'])}.")
            else:
                sents.append(f"The register shows {p['employee']} with {ns(p['hours'])} {hrs_word}, a rate of {RT(p['rate'])} an hour and gross paid of {M(p['paid'])}.")
        paras["p"] = ot_text + " " + pb_text + " Timecards: " + " ".join(sents)
        if lead:
            keys = ["a"] + r.shuffle(["b", "i", "p"])
        else:
            keys = r.shuffle(["b", "a", "i", "p"])
        parts = [paras[k] for k in keys]
    else:
        docs = {}
        if lead:
            opener = f"{n0} here. "
        else:
            opener = "To the kitchen office: "
        phr = [auth_phrase(a) for a in aps]
        docs["m"] = "=== MEMO ===\n" + opener + "For this week's review of " + rest + ", approval limits per invoice are " + \
            "; ".join(phr) + ". " + ot_text + " " + pb_text
        lines = []
        for b in f["budget_lines"]:
            lines.append(f"- {cue(b['category'])} | {L['budget']} {M(b['budget'])} | {L['spent']} {M(b['spent_before'])}")
        docs["b"] = "=== BUDGET SCHEDULE (spent figures are before this batch of invoices) ===\n" + "\n".join(lines)
        stubs = []
        for t in f["transactions"]:
            stubs.append(f"Invoice {t['ref']} - {t['_vendor']} - {t['_date']}\n   {L['cat']}: {cue(t['category'])} | {L['amount']}: {M(t['amount'])} | {L['approver']}: {t['approver']}")
        docs["i"] = "=== INVOICE STUBS ===\n" + "\n".join(stubs)
        rows = []
        for p in f["payroll"]:
            rows.append(f"{p['employee']} - {ns(p['hours'])} {hrs_word} at {ns(p['rate'])} per hr - {L['paid']} {M(p['paid'])}")
        docs["p"] = "=== PAYROLL REGISTER EXTRACT ===\n" + "\n".join(rows)
        if lead:
            keys = ["m"] + r.shuffle(["b", "i", "p"])
        else:
            keys = r.shuffle(["m", "b", "i", "p"])
        parts = [docs[k] for k in keys]
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        r = R(a.seed, i)
        f = gen_facts(r)
        text = render(r, f, (i + a.seed) % 3)
        for t in f["transactions"]:
            t.pop("_vendor", None)
            t.pop("_date", None)
        row = {"id": f"d-s{a.seed}-t12-{i:02d}", "sample_no": 12, "input": text, "facts": f}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
