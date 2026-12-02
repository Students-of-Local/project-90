import argparse
import hashlib
import json

CLINICS = [
    "Cedar Hollow Veterinary Clinic",
    "Maple Row Animal Hospital",
    "Two Rivers Veterinary Practice",
    "Harrowgate Pet Care Center",
    "Sunfield Veterinary Group",
    "Alder Creek Animal Clinic",
    "Bright Meadow Veterinary",
    "Stonebridge Pet Hospital",
    "Willow Bend Veterinary Care",
    "Copper Kettle Animal Clinic",
    "Northgate Veterinary Center",
    "Larkspur Animal Hospital",
]

MONTHS = ["March", "April", "May", "June", "July", "August", "September"]


def dg(seed, n, tag):
    return hashlib.sha256(("%s|%d|%s" % (seed, n, tag)).encode()).digest()


def pick(seed, n, tag, seq):
    return seq[int.from_bytes(dg(seed, n, tag)[:4], "big") % len(seq)]


def rint(seed, n, tag, lo, hi):
    return lo + int.from_bytes(dg(seed, n, tag)[:4], "big") % (hi - lo + 1)


def money(cents):
    return "${:,.2f}".format(cents / 100.0)


def build(seed, i):
    clinic = pick(seed, i, "clinic", CLINICS)
    na = rint(seed, i, "na", 2, 4)
    start = rint(seed, i, "st", 0, 1)
    bword = pick(seed, i, "bw", ["booked", "scheduled"])
    cword = pick(seed, i, "cw", ["cancelled", "canceled"])
    doff = rint(seed, i, "do", 0, 5)
    appts = []
    for k in range(na):
        month = rint(seed, i, "am%d" % k, 3, 9)
        day = 1 + ((k * 6 + doff) % 28)
        date = "2024-%02d-%02d" % (month, day)
        if (k + start) % 2 == 0:
            appts.append((date, "booked", bword))
        else:
            appts.append((date, "cancelled", cword))
    methods = ["card", "cash", "check", "invoice"]
    moff = rint(seed, i, "mo", 0, 3)
    npay = rint(seed, i, "np", 2, 4)
    pays = []
    for k in range(npay):
        cents = rint(seed, i, "pa%d" % k, 1500, 45000)
        mv = methods[(k + moff) % 4]
        if mv == "card":
            w = pick(seed, i, "w1%d" % k, ["card", "visa"])
        elif mv == "cash":
            w = "cash"
        elif mv == "check":
            w = pick(seed, i, "w3%d" % k, ["check", "cheque"])
        else:
            w = pick(seed, i, "w4%d" % k, ["invoice", "billed"])
        pays.append((cents, mv, w))
    planned = rint(seed, i, "pl", 3000000, 9000000)
    actual = planned + rint(seed, i, "ac", -800000, 900000)
    if actual < 100000:
        actual = planned + 500000
    return {
        "clinic": clinic,
        "appts": appts,
        "pays": pays,
        "planned": planned,
        "actual": actual,
        "month": pick(seed, i, "mon", MONTHS),
        "page": rint(seed, i, "pg", 1, 40),
        "fy": "FY%d" % rint(seed, i, "fy", 21, 25),
    }


def t1(c):
    L = [c["clinic"], "Appointment book, page %d" % c["page"], ""]
    for d, s, w in c["appts"]:
        L.append("%s   %s" % (d, w))
    L.append("")
    L.append("Payments received at the front desk")
    for cents, m, w in c["pays"]:
        L.append("%s   %s" % (money(cents), w))
    L.append("")
    L.append("Operating budget, fiscal year to date")
    L.append("Appropriation %s" % money(c["planned"]))
    L.append("Disbursed %s" % money(c["actual"]))
    return "\n".join(L) + "\n"


def t2(c):
    L = [c["clinic"] + " \u2014 front desk shift report", "", "APPOINTMENTS", "DATE | STATUS"]
    for d, s, w in c["appts"]:
        L.append("%s | %s" % (d, w))
    L.append("")
    L.append("PAYMENTS")
    L.append("AMOUNT | METHOD")
    for cents, m, w in c["pays"]:
        L.append("%s | %s" % (money(cents), w))
    L.append("")
    L.append("BUDGET")
    L.append("PLANNED | ACTUAL")
    L.append("%s | %s" % (money(c["planned"]), money(c["actual"])))
    return "\n".join(L) + "\n"


def t3(c):
    L = [c["clinic"], "LEDGER \u2014 %s" % c["month"], "", "Appointments"]
    for d, s, w in c["appts"]:
        L.append("%s  %s" % (d, w))
    L.append("")
    L.append("Client payments")
    for cents, m, w in c["pays"]:
        L.append("%s  %s" % (money(cents), w))
    L.append("")
    L.append("Budget line: appropriation %s; spend to date %s" % (money(c["planned"]), money(c["actual"])))
    return "\n".join(L) + "\n"


def t4(c):
    L = ["MEMO \u2014 %s" % c["clinic"], "To: practice manager", "Re: %s desk log" % c["month"], "", "Appointments on the books:"]
    for d, s, w in c["appts"]:
        L.append("- %s: %s" % (d, w))
    L.append("")
    L.append("Money taken in:")
    for cents, m, w in c["pays"]:
        L.append("- %s by %s" % (money(cents), w))
    L.append("")
    L.append("Budget: we planned %s and have spent %s so far." % (money(c["planned"]), money(c["actual"])))
    return "\n".join(L) + "\n"


def t5(c):
    L = ["%s\t%s" % (c["clinic"], c["month"]), "", "date\tstatus"]
    for d, s, w in c["appts"]:
        L.append("%s\t%s" % (d, w))
    L.append("")
    L.append("amount\tmethod")
    for cents, m, w in c["pays"]:
        L.append("%s\t%s" % (money(cents), w))
    L.append("")
    L.append("budget_planned\tbudget_actual")
    L.append("%s\t%s" % (money(c["planned"]), money(c["actual"])))
    return "\n".join(L) + "\n"


def t6(c):
    L = ["%s \u2014 day book for %s" % (c["clinic"], c["month"]), ""]
    for d, s, w in c["appts"]:
        L.append("%s: %s." % (d, w))
    L.append("")
    for cents, m, w in c["pays"]:
        L.append("Took %s by %s." % (money(cents), w))
    L.append("")
    L.append("Budgeted %s; spent %s to date." % (money(c["planned"]), money(c["actual"])))
    return "\n".join(L) + "\n"


def t7(c):
    L = [c["clinic"], "Statement of account \u2014 %s" % c["month"], "", "Appointments on the schedule"]
    for d, s, w in c["appts"]:
        L.append("%s  %s" % (d, w))
    L.append("")
    L.append("Receipts")
    for cents, m, w in c["pays"]:
        L.append("%s  %s" % (money(cents), w))
    L.append("")
    L.append("Budget appropriation %s; actual disbursements %s" % (money(c["planned"]), money(c["actual"])))
    return "\n".join(L) + "\n"


def t8(c):
    L = [c["clinic"], "APPROPRIATION SHEET %s" % c["fy"], "Planned %s" % money(c["planned"]), "Actual %s" % money(c["actual"]), "", "REGISTER"]
    for d, s, w in c["appts"]:
        L.append("%s %s" % (d, w))
    for cents, m, w in c["pays"]:
        L.append("%s %s" % (money(cents), w))
    return "\n".join(L) + "\n"


def t9(c):
    L = ["%s \u2014 %s running sheet" % (c["clinic"], c["month"]), ""]
    for d, s, w in c["appts"]:
        L.append("%s | %s" % (d, w))
    L.append("")
    for cents, m, w in c["pays"]:
        L.append("%s | %s" % (money(cents), w))
    L.append("")
    L.append("Budget plan %s; actual outlay %s" % (money(c["planned"]), money(c["actual"])))
    return "\n".join(L) + "\n"


def t10(c):
    L = [c["clinic"], ""]
    for i, (d, s, w) in enumerate(c["appts"]):
        L.append("CARD %d: %s \u2014 %s" % (i + 1, d, w))
    L.append("")
    for i, (cents, m, w) in enumerate(c["pays"]):
        L.append("STUB %d: %s \u2014 %s" % (i + 1, money(cents), w))
    L.append("")
    L.append("Budget card: planned %s, actual %s" % (money(c["planned"]), money(c["actual"])))
    return "\n".join(L) + "\n"


TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]


def make_facts(c):
    return {
        "clinic": c["clinic"],
        "appointments": [{"date": d, "status": s} for d, s, w in c["appts"]],
        "payments": [{"amount": round(cents / 100.0, 2), "method": m} for cents, m, w in c["pays"]],
        "budget_planned": round(c["planned"] / 100.0, 2),
        "budget_actual": round(c["actual"] / 100.0, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        c = build(a.seed, i)
        tpl = TEMPLATES[i % len(TEMPLATES)]
        rid = "v-%s-%02d" % (hashlib.sha256(("%s|%d" % (a.seed, i)).encode()).hexdigest()[:8], i)
        row = {
            "id": rid,
            "sample_no": 818,
            "input": tpl(c),
            "facts": make_facts(c),
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
