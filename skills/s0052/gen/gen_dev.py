import argparse
import hashlib
import json
import datetime

NAMES = ["Site Payments", "Lab Services", "Patient Stipends", "Regulatory Fees", "Drug Supply",
         "Imaging Services", "Courier and Shipping", "Data Management", "Participant Travel",
         "IRB Fees", "Pharmacy Fees", "Records Archiving", "Monitoring Visits",
         "Recruitment Advertising", "Translation Services", "Equipment Rental",
         "Coordinator Salary", "Biostatistics Support", "Safety Reporting", "Training Costs"]
PAYEES = ["Northgate Clinic", "Halden Labs", "Brightwater Couriers", "Corvane Pharmacy",
          "Tolliver Imaging", "Meridian Review Board", "Oakfield Hospital", "Linden Print Co",
          "Ashby Medical Group", "Quillon Logistics", "Fernhill Research Unit", "Dovecote Services",
          "Marlow Diagnostics", "Pinecrest Health", "Wexley Analytics", "Harbor Point Clinic"]
CUES = {
    "within": ["on budget", "within budget", "as planned"],
    "over": ["overrun", "over budget", "exceeded"],
    "under": ["underspent", "under budget", "savings"],
}
BUDL = ["approved budget", "appropriation", "budget", "approved amount", "authorized amount"]
DISL = ["paid to date", "disbursed", "actual paid", "YTD disbursed", "total paid"]
PREFIXES = ["PRT", "ONC", "CRD", "NEU", "STUDY", "TRL"]
CURS = ["USD", "EUR", "GBP", "CAD", "AUD", "CHF"]


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def int(self, m):
        h = hashlib.sha256((str(self.seed) + "-" + str(self.n) + "-" + str(self.c)).encode()).digest()
        self.c += 1
        return int.from_bytes(h[:8], "big") % m

    def pick(self, seq):
        return seq[self.int(len(seq))]


def cap(s):
    return s[0].upper() + s[1:]


def split(r, D):
    k = 1 + r.int(4)
    if D < 100:
        k = 1
    parts = []
    rem = D
    for _ in range(k - 1):
        p = (rem * (20 + r.int(45)) // 100) // 10 * 10
        if p < 10 or rem - p < 10:
            break
        parts.append(p)
        rem -= p
    parts.append(rem)
    credit = 0
    if len(parts) >= 2 and D >= 500 and r.int(6) == 0:
        credit = 10 * (1 + r.int(30))
        parts[0] += credit
    return parts, credit


def code_for(name, idx):
    ini = "".join(w[0].upper() for w in name.split() if w.lower() != "and")
    return ini + "-" + str(idx + 1).zfill(2)


def build(seed, i):
    r = Rng(seed, i)
    layout = (i + seed) % 3
    ncat = 3 + r.int(3)
    pool = NAMES[:]
    names = []
    for _ in range(ncat):
        names.append(pool.pop(r.int(len(pool))))
    sid = r.pick(PREFIXES) + "-" + str(r.int(10000)).zfill(4)
    cur = r.pick(CURS)
    comma = r.int(2) == 0
    front = r.int(2) == 0
    bracket = r.int(2) == 0
    order = r.int(2)
    budl = r.pick(BUDL)
    disl = r.pick(DISL)
    datefmt = r.int(2)

    def fm(n):
        return "{:,}".format(n) if comma else str(n)

    def fd(d):
        return d.isoformat() if datefmt == 0 else d.strftime("%d %b %Y")

    cats = []
    entries = []
    base_date = datetime.date(2023, 1, 1) + datetime.timedelta(days=r.int(300))
    for idx, name in enumerate(names):
        x = r.int(10)
        status = "within" if x < 2 else ("over" if x < 6 else "under")
        unit = r.pick([50, 100, 250, 500, 1000])
        b = unit * (4 + r.int(300))
        pct = 3 + r.int(23)
        delta = max(10, (b * pct // 100) // 10 * 10)
        if delta >= b:
            delta = 10
        if status == "within":
            d = b
        elif status == "over":
            d = b + delta
        else:
            d = b - delta
        cue = r.pick(CUES[status])
        code = code_for(name, idx)
        cats.append({"name": name, "code": code, "budgeted": b, "disbursed": d,
                     "status_cue": status, "cue": cue})
        parts, credit = split(r, d)
        payee = r.pick(PAYEES)
        cur_date = base_date + datetime.timedelta(days=r.int(30))
        for p in parts:
            cur_date = cur_date + datetime.timedelta(days=1 + r.int(40))
            entries.append({"cat": idx, "date": cur_date, "amt": p, "state": "paid",
                            "payee": payee})
        if credit:
            cur_date = cur_date + datetime.timedelta(days=1 + r.int(30))
            entries.append({"cat": idx, "date": cur_date, "amt": -credit, "state": "paid",
                            "payee": payee + " (refund)"})
        if r.int(4) == 0:
            cur_date = cur_date + datetime.timedelta(days=5 + r.int(40))
            entries.append({"cat": idx, "date": cur_date, "amt": 10 * (5 + r.int(250)),
                            "state": "scheduled", "payee": r.pick(PAYEES)})
    entries.sort(key=lambda e: (e["date"], e["cat"], e["amt"]))
    pre = r.pick(["L", "PMT", "CHK"])
    base = 100 + r.int(800)
    for pos, e in enumerate(entries):
        e["ref"] = pre + "-" + str(base + pos)
    has_sched = any(e["state"] == "scheduled" for e in entries)

    curline = r.pick([
        "Currency: " + cur + ", whole units",
        "All amounts are in " + cur,
        "Amounts in " + cur + ", rounded to whole units",
    ])
    lines = []

    if layout == 0:
        if front:
            lines.append(sid + " budget reconciliation worksheet")
        else:
            lines.append(r.pick(["Budget reconciliation worksheet for study " + sid,
                                 "Worksheet: spend against approved budget, study " + sid]))
        lines.append("Prepared by: clinical research coordinator office. " + curline)
        lines.append("")
        lines.append("BUDGET LINES")
        if bracket:
            cols = ["Category", cap(budl), "Reviewer flag"]
        else:
            cols = ["Code", "Category", cap(budl), "Reviewer flag"]
        if order == 1:
            cols[-1], cols[-2] = cols[-2], cols[-1]
        lines.append(" | ".join(cols))
        for c in cats:
            cell = {"Category": (c["name"] + " [" + c["code"] + "]") if bracket else c["name"],
                    "Code": c["code"], cap(budl): fm(c["budgeted"]), "Reviewer flag": c["cue"]}
            lines.append(" | ".join(cell[k] for k in cols))
        lines.append("")
        lines.append("DISBURSEMENT LEDGER (by category code)")
        if order == 0:
            lcols = ["Ref", "Date", "Code", "Payee", "Amount", "State"]
        else:
            lcols = ["Date", "Ref", "Payee", "Code", "State", "Amount"]
        lines.append(" | ".join(lcols))
        for idx, c in enumerate(cats):
            for e in entries:
                if e["cat"] != idx:
                    continue
                cell = {"Ref": e["ref"], "Date": fd(e["date"]), "Code": c["code"],
                        "Payee": e["payee"], "Amount": fm(e["amt"]), "State": e["state"]}
                lines.append(" | ".join(cell[k] for k in lcols))
            lines.append(cap(disl) + " subtotal, " + c["code"] + ": " + fm(c["disbursed"]))
        if has_sched:
            lines.append("Scheduled items are not yet paid and are left out of the subtotals.")
    elif layout == 1:
        if front:
            lines.append(sid + " closeout review. " + curline + ".")
        else:
            lines.append("Notes from the spend review on study " + sid + ". " + curline + ".")
        lines.append("")
        for c in cats:
            ents = [e for e in entries if e["cat"] == cats.index(c)]
            paid = "; ".join(fm(e["amt"]) for e in ents if e["state"] == "paid")
            sch = [fm(e["amt"]) for e in ents if e["state"] == "scheduled"]
            t = r.int(2)
            if t == 0:
                s = (c["name"] + ": the " + budl + " is " + fm(c["budgeted"]) + " " + cur +
                     ". Payments on the ledger were " + paid + "; " + disl + " comes to " +
                     fm(c["disbursed"]) + ".")
            else:
                s = ("Against " + c["name"] + " (" + budl + " " + fm(c["budgeted"]) +
                     "), the ledger lists " + paid + ", which totals " + fm(c["disbursed"]) + ".")
            if sch:
                s += " Still scheduled and not yet paid: " + sch[0] + "."
            s += " The reviewer's flag reads \"" + c["cue"] + "\"."
            lines.append(s)
            lines.append("")
    else:
        if front:
            lines.append(sid + " - document packet")
        else:
            lines.append("Document packet for study " + sid)
        lines.append("")
        lines.append("DOC 1 - Budget appropriation memo")
        lines.append("The sponsor approved the following lines. " + curline + ".")
        for c in cats:
            lines.append("- " + c["name"] + " [" + c["code"] + "]: " + budl + " " +
                         fm(c["budgeted"]))
        lines.append("")
        lines.append("DOC 2 - Disbursement ledger extract (chronological)")
        for e in entries:
            lines.append(" | ".join([fd(e["date"]), e["ref"], cats[e["cat"]]["code"], e["payee"],
                                     fm(e["amt"]), e["state"]]))
        lines.append("Totals of paid entries by category (scheduled items excluded):")
        for c in cats:
            lines.append("- " + c["name"] + " (" + c["code"] + "): " + disl + " " +
                         fm(c["disbursed"]))
        lines.append("")
        lines.append("DOC 3 - Email from the study monitor")
        lines.append("Hi, I went through the ledger against the memo. My read on each line:")
        for c in cats:
            lines.append("My read on " + c["name"] + ": " + c["cue"] + ".")
        lines.append("Please confirm before the next sponsor invoice goes out.")

    text = "\n".join(lines).strip()
    facts = {
        "study_id": sid,
        "currency": cur,
        "categories": [{"name": c["name"], "budgeted": c["budgeted"], "disbursed": c["disbursed"],
                        "status_cue": c["status_cue"]} for c in cats],
    }
    return {"id": "d-s" + str(seed) + "-t52-" + str(i).zfill(2), "sample_no": 52,
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(build(a.seed, i)))


if __name__ == "__main__":
    main()
