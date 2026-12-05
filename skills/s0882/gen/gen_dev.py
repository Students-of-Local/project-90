import argparse
import datetime
import hashlib
import json
import sys

FIRST = ["Dana", "Priya", "Cole", "Marisol", "Tomasz", "Aiko", "Bram", "Léa", "Odalys", "Winston",
         "Keanu", "Sunita", "Gideon", "Ingrid", "Rafael", "Noor", "Hollis", "Tamsin", "Declan", "Yara",
         "Mei-Ling", "Corbin", "Fenella", "Joaquin", "Brynn", "Emeka", "Sofia", "Lyle", "Anneke", "Dmitri"]
LAST = ["Whitfield", "Nandakumar", "Merriweather", "Okafor", "Kowalczyk", "Tillery", "O'Rourke", "Van Der Meer",
        "Nguyen-Hale", "Castellanos", "Pruitt", "Abernathy", "Lindqvist", "Haddad", "Brightwater", "Quill",
        "Sandoval", "Thackeray", "Mbeki", "Ferreira", "Larkspur", "Dunmore", "Ishikawa", "Petrovic",
        "Gallagher", "Osei", "Redfern", "Calloway", "Vance", "Bellweather"]

CUES = {
    "license_kind": {
        "fishing": ["fishing license", "angling license", "freshwater fishing"],
        "small_game": ["small game license", "small-game hunting license", "small game hunting"],
        "deer_permit": ["deer permit", "deer hunting permit", "antlered deer permit"],
    },
    "term": {
        "annual": ["annual", "full year", "calendar year"],
        "three_day": ["3-day", "three-day", "short-term 3 day"],
    },
    "hunter_ed_card": {
        "yes": ["hunter education card shown", "hunter ed card presented", "hunter ed: yes"],
        "no": ["no hunter education card", "hunter ed card not shown", "hunter ed: none"],
    },
    "revocation_status": {
        "clear": ["no revocation on file", "privileges clear", "no active revocation"],
        "revoked": ["revocation active", "privileges revoked", "active revocation on file"],
    },
}

KINDS = ["fishing", "small_game", "deer_permit"]
EDGE_DATES = ["2025-12-31", "2026-02-28", "2025-03-01", "2025-06-30", "2026-01-01", "2028-02-29", "2025-02-28"]
POOLS = {
    "fishing": [5, 10, 15, 20, 30, 40, 50, 60, 100],
    "small_game": [5, 10, 15, 20, 25, 30, 50, 100],
    "deer_permit": [30, 50, 100, 150, 225, 250, 300],
}


class R:
    def __init__(self, seed, n):
        self.st = hashlib.sha256(f"{seed}-{n}".encode()).digest()

    def k(self, m):
        self.st = hashlib.sha256(self.st).digest()
        return int.from_bytes(self.st[:8], "big") % m

    def pick(self, lst):
        return lst[self.k(len(lst))]


def fmt_amt(val, style):
    whole = abs(val - round(val)) < 1e-9
    if whole and style == 2:
        return "$%d" % int(round(val))
    if style == 1:
        return "%.2f" % val
    return "$%.2f" % val


def layout_table(v, r):
    cols = [
        (r.pick(["Date", "Appl. date", "Taken on", "Application date"]), v["date"]),
        (r.pick(["Name", "Applicant", "Customer name"]), v["name"]),
        (r.pick(["Age", "Age (yrs)", "Age in years"]), str(v["age"])),
        (r.pick(["Months in state", "Residency (mos)", "Mo. resident", "Residence, months"]), str(v["res"])),
        (r.pick(["Document requested", "Request", "Wants"]), v["kindc"]),
        (r.pick(["Term", "Term requested", "Period"]), v["termc"]),
        (r.pick(["Tendered", "Cash tendered", "Amt tendered", "Paid at counter"]), v["amt"]),
        (r.pick(["Next form", "Form serial", "Blank form no.", "Book serial"]), v["serial"]),
        ("Clerk", v["clerk"]),
        ("Ctr", str(v["counter"])),
        (r.pick(["Checks", "Screening notes", "Card / database"]), v["hedc"] + "; " + v["revc"]),
    ]
    keyed = sorted(cols, key=lambda c: r.k(1000))
    sep = " | "
    title = r.pick(["Licensing counter intake sheet", "Counter application register", "Daily licensing log - walk-in entries"])
    lines = [title + " (counter %d)" % v["counter"]]
    lines.append(sep.join(c[0] for c in keyed))
    if r.k(2) == 0:
        lines.append(sep.join("---" for _ in keyed))
    lines.append(sep.join(c[1] for c in keyed))
    if r.k(2) == 0:
        lines.append("Receipt book page %d; cash drawer checked at open." % (10 + r.k(80)))
    return "\n".join(lines)


def layout_prose(v, r):
    t = r.k(5)
    d = v
    if t == 0:
        return (f"{d['name']} came to counter {d['counter']} on {d['date']} and asked for {d['kindc']}, term: {d['termc']}. "
                f"The application lists age {d['age']} and {d['res']} months of residence in the state. "
                f"At the check, {d['hedc']}; {d['revc']}. The next blank form in the book is {d['serial']}. "
                f"The applicant handed over {d['amt']} at the window.")
    if t == 1:
        return (f"Clerk {d['clerk']} took an application on {d['date']}. Applicant: {d['name']}, {d['age']} years old, "
                f"living in the state {d['res']} months. Request: {d['kindc']} (term: {d['termc']}). "
                f"Screening notes: {d['revc']}, and {d['hedc']}. Tendered {d['amt']}; the next blank form in the book is {d['serial']}.")
    if t == 2:
        return (f"{d['name']}, age {d['age']}, stood at counter {d['counter']} on {d['date']} with {d['amt']} cash in hand, "
                f"requesting {d['kindc']}, term {d['termc']}. In-state residence is {d['res']} months per the application. "
                f"The licensing database shows {d['revc']}; {d['hedc']}. Serial on the next blank form: {d['serial']}.")
    if t == 3:
        return (f"Walk-in, {d['date']}, counter {d['counter']}. Name on form: {d['name']}. Wants {d['kindc']}; term {d['termc']}. "
                f"Reports {d['res']} months in state; stated age {d['age']}. Records check: {d['revc']}. "
                f"Card check: {d['hedc']}. Money: {d['amt']} tendered. Blank form to be used: {d['serial']}.")
    return (f"Application taken {d['date']} (clerk {d['clerk']}): {d['name']} is requesting {d['kindc']}, {d['termc']} term. "
            f"Age {d['age']}, {d['res']} mos in state. Counter observations: {d['hedc']}; {d['revc']}. "
            f"Payment: customer gave {d['amt']}. Form serial {d['serial']}.")


def layout_packet(v, r):
    d = v
    if r.k(2) == 0:
        head = f"{d['name']} - walk-in application, counter {d['counter']}"
    else:
        head = f"APPLICATION SLIP (counter {d['counter']})\nApplicant: {d['name']}"
    app = (head + f"\nTaken: {d['date']}\nRequested: {d['kindc']}, term {d['termc']}\n"
           + r.pick([f"Age: {d['age']} | In state: {d['res']} months | Taken by clerk {d['clerk']}",
                     f"Age in years {d['age']}; months resident in state {d['res']}; clerk {d['clerk']}",
                     f"Applicant age {d['age']}, residence {d['res']} mos, clerk {d['clerk']}"]))
    db = (f"LICENSING DATABASE CHECK (query {d['ref']})\nResult: {d['revc']}\n"
          f"Card review at counter: {d['hedc']}\nChecked by {d['clerk']}")
    pay = (f"PAYMENT RECEIPT R-{d['rec']}\nPayment type: cash\n"
           + r.pick([f"Cash tendered: {d['amt']}", f"Amt tendered {d['amt']}", f"Received from customer: {d['amt']}"]))
    book = (f"FORM BOOK LOG - book {1 + r.k(30)}\nNext blank form: {d['serial']}\nPages left in book: {5 + r.k(40)}")
    docs = [app, db, pay, book]
    docs.sort(key=lambda x: r.k(1000))
    return "\n\n".join(docs)


def build(seed, n, per):
    idx = seed * per + n
    r = R(seed, n)
    kind = KINDS[idx % 3]
    sc = idx % 10
    layout = (idx // 3) % 3

    first = r.pick(FIRST)
    last = r.pick(LAST)
    mid = r.k(6)
    initial = "ABCDEFGHJKLMNPRSTW"[r.k(18)]
    upper = r.k(8) == 4
    name = f"{first} {initial}. {last}" if mid == 0 else f"{first} {last}"
    if upper:
        name = name.upper()

    prefix = r.pick(["WL", "GL", "HF", "LC"])
    serial = f"{prefix}-{4000 + idx * 37 + r.k(30):06d}"

    if r.k(5) == 0:
        date = r.pick(EDGE_DATES)
    else:
        date = (datetime.date(2025, 1, 1) + datetime.timedelta(days=r.k(800))).isoformat()

    age = 18 + r.k(47)
    res = r.pick([14, 18, 24, 36, 48, 60, 96, 120, 240, 300])
    term = "annual" if r.k(2) == 0 else "three_day"
    if kind == "deer_permit":
        term = "annual"
    hed_rand = r.pick(["yes", "no"])
    hed = "yes" if kind != "fishing" else hed_rand
    rev = "clear"
    pool = POOLS[kind]
    amtpick = r.pick(pool)
    amt_hi = r.pick(pool[-3:])
    amt_lo = r.pick(pool[:3])
    half = r.k(4) == 0
    free_age = 8 + r.k(70)
    free_res = r.pick([0, 1, 3, 6, 11, 12, 24, 60, 200])
    free_rev = r.k(6) == 0
    under = r.pick([9, 11, 12, 13, 14, 15, 16, 17])
    senior = r.pick([64, 65, 66, 70, 71, 75, 82])
    nonres = r.pick([0, 1, 2, 3, 5])
    unhed = r.pick([16, 17, 19, 22, 25, 31])
    bound = r.pick([5, 6, 7, 11, 12, 13])

    amount = float(amtpick)
    if sc == 1:
        amount = float(amt_hi)
    elif sc == 2:
        amount = float(amt_lo)
    elif sc == 3:
        rev = "revoked"
    elif sc == 4:
        age = under
    elif sc == 5:
        age = senior
    elif sc == 6:
        res = nonres
    elif sc == 7:
        hed = "no"
        age = unhed
    elif sc == 8:
        res = bound
    elif sc == 9:
        age = free_age
        res = free_res
        hed = hed_rand
        if free_rev:
            rev = "revoked"
    if half and sc not in (0,):
        amount += 0.5
    amount = round(amount, 2)

    style = r.k(3)
    v = {
        "name": name,
        "serial": serial,
        "date": date,
        "age": age,
        "res": res,
        "kindc": r.pick(CUES["license_kind"][kind]),
        "termc": r.pick(CUES["term"][term]),
        "hedc": r.pick(CUES["hunter_ed_card"][hed]),
        "revc": r.pick(CUES["revocation_status"][rev]),
        "amt": fmt_amt(amount, style),
        "clerk": r.pick(["JT", "MB", "KO", "LR", "AS", "PV"]),
        "counter": 1 + r.k(8),
        "ref": "Q-%d" % (1000 + r.k(9000)),
        "rec": 20000 + r.k(9000),
    }
    if layout == 0:
        text = layout_table(v, r)
    elif layout == 1:
        text = layout_prose(v, r)
    else:
        text = layout_packet(v, r)

    facts = {
        "applicant_name": name,
        "form_serial": serial,
        "application_date": date,
        "age_years": age,
        "residence_months": res,
        "license_kind": kind,
        "term": term,
        "hunter_ed_card": hed,
        "revocation_status": rev,
        "amount_tendered": amount,
    }
    return {"id": f"d-s{seed}-t882-{n:02d}", "sample_no": 882, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n, a.per_task)) + "\n")


if __name__ == "__main__":
    main()
