#!/usr/bin/env python3
"""Blind validation case generator for family s0012, task 1081 (sample_no 12).

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
No expected key. Deterministic from --seed and --per-task.
"""

import argparse
import hashlib
import json
import sys


def norm(text):
    """Lowercase, fold whitespace, collapse every digit run to a single 0."""
    out = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            while i < len(text) and text[i].isdigit():
                i += 1
            out.append("0")
        else:
            out.append(text[i])
            i += 1
    folded = []
    spaced = False
    for ch in "".join(out):
        if ch.isspace():
            if not spaced:
                folded.append(" ")
            spaced = True
        else:
            folded.append(ch)
            spaced = False
    return "".join(folded).strip().lower()


class Rng(object):
    def __init__(self, seed, n, idx, salt):
        self.base = "%s-%s-%s-%s" % (seed, n, idx, salt)
        self.i = 0

    def word(self):
        d = hashlib.sha256(("%s-%d" % (self.base, self.i)).encode()).digest()
        self.i += 1
        return int.from_bytes(d, "big")

    def below(self, m):
        return self.word() % m

    def pick(self, seq):
        return seq[self.below(len(seq))]

    def shuffled(self, seq):
        a = list(seq)
        for i in range(len(a) - 1, 0, -1):
            j = self.below(i + 1)
            a[i], a[j] = a[j], a[i]
        return a

    def sample(self, seq, k):
        return self.shuffled(seq)[:k]

    def amount(self, lo, hi, cents):
        v = lo + self.below(hi - lo + 1)
        if cents and self.below(3) == 0:
            return v + 0.5
        return v


CATEGORIES = [
    "Food Cost",
    "Supplies",
    "Equipment Repair",
    "Utilities",
    "Laundry",
    "Dining Room Labor Supplies",
    "Smallwares",
    "Waste Removal",
    "Licensing",
    "Staff Travel",
]

VENDORS = [
    "Harbor Supply Co",
    "Quick Fix LLC",
    "Delta Paper",
    "Linen Works",
    "Blue Mesa Foods",
    "Cedar Gas",
    "Orchard Produce",
    "Tin Whistle Bakery",
    "Marrow Bay Seafood",
    "Pale Rock Dairy",
    "Granite Peak Ice",
    "Willow Creek Poultry",
]

APPROVERS = [
    "Maria Ortiz",
    "Sam Lund",
    "Lee Park",
    "Owen Bradley",
    "Priya Raman",
    "Tom Keller",
    "Rosa Ibarra",
    "Nils Haugen",
    "Ada Fenwick",
    "Dana Whitfield",
]

OUTSIDERS = [
    "Hugo Marchetti",
    "Petra Lindqvist",
    "Caleb Nkemelu",
    "Yara Solano",
    "Bram de Vries",
]

EMPLOYEES = [
    "Ann Cole",
    "Ben Ruiz",
    "Cy Day",
    "Tia Moon",
    "Raj Patel",
    "Elle Fontaine",
    "Marc Dube",
    "Ivy Nakamura",
    "Jonah Reed",
    "Kira Solberg",
    "Luis Arriaga",
    "Mina Okafor",
]

ORGS = [
    "Northgate Dining Services",
    "Cedar Hall Kitchens",
    "Two Rivers Catering Group",
    "Alder Bay Food Service",
    "Westmoor Campus Dining",
    "Pine Flats Hospitality",
]

SITES = [
    "Kitchen 2, 118 Alder Bay",
    "Cafeteria B, 40 Wexford Row",
    "Unit 7, 902 Saltmarsh Way",
    "Pavilion 3, 15 Quarry Bend",
    "Hall C, 260 Fenwick Street",
]

PERIODS = [
    "2-14 through 3-13",
    "period ending 4-30",
    "week 6 of the fiscal year",
    "cycle 3 of the quarter",
]

DATES = ["3-09", "3-16", "4-02", "4-18", "5-05"]

REF_PREFIX = ["INV", "V", "WO", "PC", "DR"]


def num(x):
    x = round(float(x), 2)
    if abs(x - round(x)) < 1e-9:
        return "%d" % int(round(x))
    return "%.2f" % x


def money(x):
    x = round(float(x), 2)
    if abs(x - round(x)) < 1e-9:
        return "{:,}".format(int(round(x)))
    return "{:,.2f}".format(x)


def dollar(x):
    return "$" + money(x)


def build_facts(r):
    cats = r.sample(CATEGORIES, 3 + r.below(2))
    budget_lines = []
    for c in cats:
        b = r.amount(600, 15000, True)
        frac = r.pick([0.35, 0.5, 0.62, 0.78, 0.9, 1.0, 1.12])
        budget_lines.append({
            "category": c,
            "budget": b,
            "spent_to_date": round(b * frac, 2),
        })
    names = r.sample(APPROVERS, 1 + r.below(3))
    approvers = []
    for nm in names:
        approvers.append({
            "name": nm,
            "limit": r.pick([500, 750, 1500.75, 2500, 5000, 10000]),
        })
    spare_cats = [c for c in CATEGORIES if c not in cats]
    outsiders = [o for o in OUTSIDERS if o not in names]
    nt = 3 + r.below(3)
    transactions = []
    used_vendors = r.sample(VENDORS, nt)
    for i in range(nt):
        roll = r.below(10)
        if roll < 5:
            signer = r.pick([a["name"] for a in approvers])
        elif roll < 8:
            signer = "NONE"
        else:
            signer = r.pick(outsiders)
        if spare_cats and r.below(4) == 0:
            cat = r.pick(spare_cats)
        else:
            cat = r.pick(cats)
        transactions.append({
            "ref": "%s-%d" % (r.pick(REF_PREFIX), 2000 + i * 13 + r.below(9)),
            "vendor": used_vendors[i],
            "category": cat,
            "amount": r.amount(120, 6500, True),
            "approved_by": signer,
        })
    payroll = []
    for nm in r.sample(EMPLOYEES, 2 + r.below(3)):
        hp = r.pick([20, 20.5, 30, 32, 36, 38, 40, 42.5, 45])
        sh = r.pick([20, 24, 32, 36, 40])
        rate = r.pick([15, 17.5, 18, 21, 24])
        payroll.append({
            "employee": nm,
            "hours_paid": hp,
            "scheduled_hours": sh,
            "gross_pay": round(hp * rate, 2),
        })
    return {
        "budget_lines": budget_lines,
        "approvers": approvers,
        "transactions": transactions,
        "payroll_budget": r.amount(800, 4200, True),
        "payroll": payroll,
    }


def layout_packet(d, r):
    L = []
    L.append("%s - MONTHLY OPERATING CLOSE PACKET" % r.pick(ORGS))
    L.append("Site: %s    Reporting period: %s" % (r.pick(SITES), r.pick(PERIODS)))
    L.append("")
    L.append("PART 1 - BUDGET REPORT AS APPROVED")
    L.append("category | budget | spent to date")
    for b in d["budget_lines"]:
        L.append("%s | %s | %s" % (b["category"], dollar(b["budget"]), dollar(b["spent_to_date"])))
    L.append("")
    L.append("PART 2 - SIGNATURE AUTHORITY MEMO")
    L.append("Managers cleared to sign for spending; the largest single item each may approve is shown.")
    for a in d["approvers"]:
        L.append("limit %s - %s" % (dollar(a["limit"]), a["name"]))
    L.append("")
    L.append("PART 3 - EXPENDITURE REGISTER (vouchers received, in order)")
    L.append("ref | vendor | charged to | amount | signed by")
    for t in d["transactions"]:
        L.append("%s | %s | %s | %s | %s" % (t["ref"], t["vendor"], t["category"], dollar(t["amount"]), t["approved_by"]))
    L.append("")
    L.append("PART 4 - LABOR")
    L.append("Total payroll (labor) budget for the period: %s" % dollar(d["payroll_budget"]))
    L.append("employee | hours paid | scheduled hours | gross pay")
    for p in d["payroll"]:
        L.append("%s | %s | %s | %s" % (p["employee"], num(p["hours_paid"]), num(p["scheduled_hours"]), dollar(p["gross_pay"])))
    return "\n".join(L)


def layout_codebook(d, r):
    L = []
    L.append("RAW EXTRACT close_%d.dat   CODEBOOK rev %d" % (1000 + r.below(8999), 1 + r.below(5)))
    L.append("")
    L.append("record layouts (fields separated by single spaces):")
    L.append("  B  budget line ....... category, budget, spent_to_date")
    L.append("  A  authority record .. name, limit")
    L.append("  T  register row ...... ref, vendor, category, amount, approved_by")
    L.append("  J  labor budget ...... total_payroll_budget")
    L.append("  P  pay row ........... employee, hours_paid, scheduled_hours, gross_pay")
    L.append("")
    L.append("records:")
    for b in d["budget_lines"]:
        L.append("B %s %s %s" % (b["category"], num(b["budget"]), num(b["spent_to_date"])))
    for a in d["approvers"]:
        L.append("A %s %s" % (a["name"], num(a["limit"])))
    for t in d["transactions"]:
        L.append("T %s %s %s %s %s" % (t["ref"], t["vendor"], t["category"], num(t["amount"]), t["approved_by"]))
    L.append("J %s" % num(d["payroll_budget"]))
    for p in d["payroll"]:
        L.append("P %s %s %s %s" % (p["employee"], num(p["hours_paid"]), num(p["scheduled_hours"]), num(p["gross_pay"])))
    return "\n".join(L)


def layout_resolution(d, r):
    L = []
    L.append("RESOLUTION %d-A OF THE %s BOARD" % (r.below(90) + 10, r.pick(ORGS)))
    L.append("Appropriation for %s, by line:" % r.pick(PERIODS))
    for b in d["budget_lines"]:
        L.append("  %s - budgeted %s; expended to date %s" % (b["category"], dollar(b["budget"]), dollar(b["spent_to_date"])))
    L.append("")
    L.append("AUTHORITY SCHEDULE - single signature limits")
    for a in d["approvers"]:
        L.append("  %s ... may approve any one expenditure up to %s" % (a["name"], dollar(a["limit"])))
    L.append("")
    L.append("VENDOR INVOICE PACKET (in the order received) - %s" % r.pick(SITES))
    for i, t in enumerate(d["transactions"]):
        L.append("  packet item %d: reference %s, from %s, posted to %s, amount %s, approval signature %s"
                 % (i + 1, t["ref"], t["vendor"], t["category"], dollar(t["amount"]), t["approved_by"]))
    L.append("")
    L.append("LABOR APPROPRIATION (total for the period) %s" % dollar(d["payroll_budget"]))
    L.append("TIMEKEEPING EXPORT")
    for p in d["payroll"]:
        L.append("  %s: hours paid %s, hours on the approved schedule %s, gross pay %s"
                 % (p["employee"], num(p["hours_paid"]), num(p["scheduled_hours"]), dollar(p["gross_pay"])))
    return "\n".join(L)


def layout_register(d, r):
    L = []
    L.append("%s PURCHASING REGISTER AND BUDGET SHEET" % r.pick(SITES))
    L.append("week ending %s" % r.pick(DATES))
    L.append("")
    L.append("BUDGET SHEET (period to date)")
    for b in d["budget_lines"]:
        L.append("  spent %s of %s ... %s" % (dollar(b["spent_to_date"]), dollar(b["budget"]), b["category"]))
    L.append("")
    L.append("APPROVED SIGNERS")
    for a in d["approvers"]:
        L.append("  %s - ceiling %s" % (a["name"], dollar(a["limit"])))
    L.append("")
    L.append("REGISTER (newest last)")
    for i, t in enumerate(d["transactions"]):
        L.append("  %d. %s | %s | %s | %s | signer: %s"
                 % (i + 1, t["vendor"], t["ref"], dollar(t["amount"]), t["category"], t["approved_by"]))
    L.append("")
    L.append("PAYROLL REGISTER - approved budget %s" % dollar(d["payroll_budget"]))
    for p in d["payroll"]:
        L.append("  %s | sched %s | paid %s | gross %s"
                 % (p["employee"], num(p["scheduled_hours"]), num(p["hours_paid"]), dollar(p["gross_pay"])))
    return "\n".join(L)


def layout_delivery(d, r):
    L = []
    L.append("DELIVERY AND RECEIVING LOG - %s, %s" % (r.pick(ORGS), r.pick(SITES)))
    L.append("budget book (approved):")
    for i, b in enumerate(d["budget_lines"]):
        L.append("  line %d: %s ... allocation %s ... used %s"
                 % (i + 1, b["category"], dollar(b["budget"]), dollar(b["spent_to_date"])))
    L.append("who may sign (limit per single delivery):")
    for a in d["approvers"]:
        L.append("  %s - %s" % (a["name"], dollar(a["limit"])))
    L.append("deliveries booked this period:")
    for t in d["transactions"]:
        L.append("  %s %s %s %s signed %s"
                 % (t["ref"], t["vendor"], t["category"], dollar(t["amount"]), t["approved_by"]))
    L.append("labor:")
    L.append("  approved payroll budget %s" % dollar(d["payroll_budget"]))
    for p in d["payroll"]:
        L.append("  %s scheduled %s h paid %s h gross %s"
                 % (p["employee"], num(p["scheduled_hours"]), num(p["hours_paid"]), dollar(p["gross_pay"])))
    return "\n".join(L)


LAYOUTS = [layout_packet, layout_codebook, layout_resolution, layout_register, layout_delivery]


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args(argv)
    n = args.per_task
    rows = []
    seen = set()
    idx = 0
    salt = 0
    guard = 0
    while len(rows) < n and guard < 5000:
        guard += 1
        r = Rng(args.seed, n, idx, salt)
        d = build_facts(r)
        text = LAYOUTS[(idx + r.below(len(LAYOUTS))) % len(LAYOUTS)](d, r)
        key = norm(text)
        if key in seen:
            salt += 1
            continue
        seen.add(key)
        rows.append((idx, d, text))
        idx += 1
    out = sys.stdout
    for idx, d, text in rows:
        hid = hashlib.sha256(("%s-%d" % (args.seed, idx)).encode()).hexdigest()[:6]
        rid = "v-s0012-%s-%02d" % (hid, idx)
        out.write(json.dumps({"id": rid, "sample_no": 12, "input": text, "facts": d}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
