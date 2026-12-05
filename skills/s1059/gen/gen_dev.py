import argparse
import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal

PREFIX = ["Harbor", "Lakeview", "Pinecrest", "Ridgeway", "Cedar Falls", "Northgate", "Summit",
          "Bayside", "Maple Hollow", "Copperfield", "Stonebridge", "Willow Creek", "Eastmont",
          "Fairhaven", "Redwood", "Granite Point", "Silverton", "Oakdale", "Brookline", "Tamarack"]

KINDS = [("Water Utility", "water", "CCF"), ("Electric Co", "electric", "kWh"),
         ("Gas Co", "gas", "therms"), ("Sewer Utility", "sewer", "kgal"),
         ("Disposal Co", "trash", "tons"), ("Power Co", "power", "kWh"),
         ("Gas Utility", "gas", "therms"), ("Telecom Co", "phone", "minutes"),
         ("Steam Utility", "steam", "Mlb"), ("Fuel Co", "fuel", "gallons"),
         ("Propane Co", "propane", "gallons"), ("Electric Utility", "electric", "kWh")]

CLERKS = ["Dana", "Priya", "Marcus", "Lena", "Tomas", "Aiko", "Result", "Noor", "Felix", "Ines"]
BOSSES = ["R. Whitfield", "Office Manager", "Controller's desk", "J. Okafor", "Facilities"]
TAXES = ["3", "4.5", "5", "5.5", "6", "6.25", "6.5", "7", "7.25", "7.5", "8", "8.25",
         "8.5", "8.875", "9.25", "10"]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def make(seed, n, tag):
    def h(t):
        return H(seed, n, tag + t)
    pre = PREFIX[h("p") % len(PREFIX)]
    kind = KINDS[h("k") % len(KINDS)]
    payee = f"{pre} {kind[0]}"
    word = kind[1]
    n4 = 1000 + h("a") % 9000
    n5 = 10000 + h("b") % 90000
    n2 = 10 + h("c") % 90
    letters = "ABCDEFGHJKLMNPRSTW"
    l2 = letters[h("d") % len(letters)] + letters[h("e") % len(letters)]
    ms = h("ms") % 5
    if ms == 0:
        memo = f"Acct {n4} {word}"
    elif ms == 1:
        memo = f"Acct {n2}-{n4} {word}"
    elif ms == 2:
        memo = f"Cust {n5} {word}"
    elif ms == 3:
        memo = f"Ref {l2}-{n4} {word}"
    else:
        memo = f"Svc {n5} {word}"
    r = h("u") % 10
    if r < 4:
        usage = 40 + h("u2") % 900
    elif r < 9:
        usage = 1000 + h("u2") % 9000
    else:
        usage = 10000 + h("u2") % 90000
    if h("rd") % 2:
        c = 5 + h("r") % 295
        if c % 10 == 0:
            c += 1
        rate = Decimal(c) / Decimal(100)
    else:
        c = 5 + h("r") % 995
        if c % 10 == 0:
            c += 1
        rate = Decimal(c) / Decimal(1000)
    if h("fb") % 6 == 0:
        c = 100000 + h("f") % 200000
    else:
        c = 150 + h("f") % 5000
    if c % 10 == 0:
        c += 3
    fixed = Decimal(c) / Decimal(100)
    tax = TAXES[h("t") % len(TAXES)]
    due = date(2026, 1, 5) + timedelta(days=h("dd") % 600)
    prev = 1000 + h("pv") % 60000
    return dict(payee=payee, memo=memo, unit=kind[2], usage=usage, rate=rate, fixed=fixed,
                tax=tax, due=due, prev=prev)


def dec(d, comma):
    return format(d, ",f" if comma else "f")


def fmt(v, fl):
    comma = fl["comma"]
    U = f"{v['usage']:,}" if comma else str(v["usage"])
    pv = f"{v['prev']:,}" if comma else str(v["prev"])
    cu = v["prev"] + v["usage"]
    cur = f"{cu:,}" if comma else str(cu)
    R = dec(v["rate"], False)
    F = dec(v["fixed"], comma)
    if fl["dollar"]:
        R = "$" + R
        F = "$" + F
    T = f"{v['tax']} percent" if fl["pctword"] else f"{v['tax']}%"
    due = v["due"]
    return dict(P=v["payee"], M=v["memo"], unit=v["unit"], U=U, prev=pv, cur=cur, R=R, F=F,
                T=T, Tp=f"{v['tax']}%", D=due.isoformat(),
                bill=(due - timedelta(days=25)).isoformat())


def others(seed, n, main, fl, count):
    res = []
    used_p = {main["payee"]}
    used_m = {main["memo"]}
    k = 0
    while len(res) < count:
        k += 1
        o = make(seed, n, f"o{k}-")
        if o["payee"] in used_p or o["memo"] in used_m:
            continue
        used_p.add(o["payee"])
        used_m.add(o["memo"])
        res.append(o)
    return res


def perm(seed, n, tag, items):
    return sorted(items, key=lambda x: H(seed, n, tag + str(x[0])))


def t_ledger(seed, n, v, fl, s):
    h = lambda t: H(seed, n, t)
    heads = {"payee": ["Payee", "Vendor"], "memo": ["Memo", "Acct label"],
             "qty": ["Qty", "Units used"], "rate": ["Rate", "Unit price"],
             "fixed": ["Fixed chg", "Svc charge"], "tax": ["Tax %", "Sales tax"],
             "due": ["Due", "Pay by"], "status": ["Status"]}
    keys = [(k,) for k in heads]
    order = [x[0] for x in perm(seed, n, "lc", keys)]
    hv = h("hv") % 2
    rows = []
    for o in others(seed, n, v, fl, 2 + h("no") % 2):
        so = fmt(o, fl)
        rows.append({"payee": so["P"], "memo": so["M"], "qty": so["U"], "rate": so["R"],
                     "fixed": so["F"], "tax": so["Tp"], "due": so["D"],
                     "status": f"paid ck {20000 + h('ck' + o['memo']) % 9000}"})
    tgt = {"payee": s["P"], "memo": s["M"], "qty": s["U"], "rate": s["R"], "fixed": s["F"],
           "tax": s["Tp"], "due": s["D"], "status": ["open", "OPEN", "unpaid"][h("st") % 3]}
    rows.insert(h("pos") % (len(rows) + 1), tgt)
    lines = ["| " + " | ".join(heads[k][hv % len(heads[k])] for k in order) + " |",
             "|" + "---|" * len(order)]
    for r in rows:
        lines.append("| " + " | ".join(r[k] for k in order) + " |")
    pre = [f"AP ledger excerpt, week {1 + h('w') % 52}: prepare checks for the open lines only.",
           f"Open payables as of {s['bill']}. Cut checks for lines not yet paid; paid lines already went out.",
           "Payment ledger extract. Compute each open payment total (usage x rate + fixed charge, then tax) and prepare the check."][h("pre") % 3]
    post = f"Next check stock number: {20000 + h('nck') % 9000}."
    return pre + "\n\n" + "\n".join(lines) + "\n\n" + post


def t_prose_a(seed, n, v, fl, s):
    h = lambda t: H(seed, n, t)
    clerk = CLERKS[h("cl") % len(CLERKS)]
    boss = BOSSES[h("bs") % len(BOSSES)]
    if h("var") % 2 == 0:
        return (f"Hi {clerk}, please cut a check for {s['P']} before Friday's run. Their bill shows "
                f"{s['U']} {s['unit']} used this period, billed at {s['R']} per unit, plus a flat "
                f"service charge of {s['F']} per bill cycle. {s['T']} sales tax goes on top of the bill. "
                f"It has to reach them by {s['D']} at the latest. For the memo line use {s['M']}. "
                f"Thanks, {boss}")
    return (f"Note to {clerk}: the {s['P']} invoice came in today. Metered qty was {s['U']} {s['unit']} "
            f"at a rate of {s['R']} per unit, with a service charge of {s['F']} added, and the tax rate "
            f"is {s['T']} for this jurisdiction. Due {s['D']}, so schedule it for the next run. "
            f"The memo should say {s['M']} so the bank rec matches. - {boss}")


def t_prose_b(seed, n, v, fl, s):
    return (f"{s['P']} mailed its statement dated {s['bill']}. The meter went from {s['prev']} to "
            f"{s['cur']}, so {s['U']} {s['unit']} were used. The tariff sheet lists {s['R']} per unit "
            f"with a fixed monthly charge of {s['F']}, and a sales tax of {s['T']} applies to the bill. "
            f"The statement says payment is due by {s['D']}; the account reference to print in the "
            f"memo is {s['M']} and nothing else.")


def t_packet(seed, n, v, fl, s):
    h = lambda t: H(seed, n, t)
    clerk = CLERKS[h("cl") % len(CLERKS)]
    d1 = (f"=== Document 1: vendor statement ===\nFrom: {s['P']}\nStatement date: {s['bill']}\n"
          f"Account label: {s['M']}\nPayment due: {s['D']}\nRemit to PO Box {1000 + h('bx') % 8000}")
    d2 = (f"=== Document 2: meter sheet ===\nMeter {100 + h('mt') % 900}, route {1 + h('rt') % 30}: the "
          f"previous reading was {s['prev']} and the current reading is {s['cur']}, a consumption of "
          f"{s['U']} {s['unit']} for the period.")
    d3 = (f"=== Document 3: rate schedule excerpt ===\nSchedule GS-{1 + h('gs') % 9} (general service): "
          f"commodity charge of {s['R']} per unit consumed; a monthly service charge of {s['F']} applies "
          f"to every account; sales tax at {s['T']} is added to the bill total.")
    d4 = (f"=== Document 4: AP note ===\n{clerk}: next check no. {20000 + h('ck') % 9000}, drawn on the "
          f"operating account. Hold the check until the due date on the statement is close.")
    docs = [d1, d2, d3, d4]
    first = docs[0]
    rest = sorted(docs[1:], key=lambda d: H(seed, n, "pk" + d[:20]))
    return "\n\n".join([first] + rest)


def t_bill(seed, n, v, fl, s):
    h = lambda t: H(seed, n, t)
    return (f"{s['P']}\nCustomer statement | statement date {s['bill']}\nAccount label: {s['M']}\n"
            f"Meter reads: previous {s['prev']} and current {s['cur']}; usage this period {s['U']} {s['unit']}\n"
            f"Billed at {s['R']} per unit with a {s['F']} fixed monthly charge; sales tax rate {s['T']}\n"
            f"Please pay by {s['D']} to avoid a disconnection notice.\n"
            f"Questions: call 555-01{10 + h('ph') % 90}.")


def t_export(seed, n, v, fl, s):
    h = lambda t: H(seed, n, t)
    names = {"payee": "payee", "memo": "memo", "prev": "prev read", "cur": "curr read",
             "usage": "usage", "rate": "rate", "fixed": "service chg", "tax": "tax",
             "due": "due", "status": "status"}
    if h("alt") % 2:
        names.update({"memo": "acct label", "usage": "units", "rate": "unit price",
                      "fixed": "flat fee", "tax": "tax pct", "due": "pay by"})
    order = [x[0] for x in perm(seed, n, "ex", [(k,) for k in names])]

    def cells(sx, status):
        return {"payee": sx["P"], "memo": sx["M"], "prev": sx["prev"], "cur": sx["cur"],
                "usage": sx["U"], "rate": sx["R"], "fixed": sx["F"], "tax": sx["Tp"],
                "due": sx["D"], "status": status}
    rows = []
    for o in others(seed, n, v, fl, 1 + h("no") % 2):
        rows.append(cells(fmt(o, fl), "PAID"))
    rows.insert(h("pos") % (len(rows) + 1), cells(s, "OPEN"))
    legend = "Fields: " + "; ".join(names[k] for k in order)
    body = "\n".join("; ".join(r[k] for k in order) for r in rows)
    return (f"Export from the AP module, run {s['bill']}\n{legend}\n{body}\n"
            f"Issue checks for OPEN rows only; usage is current read minus previous read.")


TEMPLATES = [t_ledger, t_prose_a, t_prose_b, t_packet, t_bill, t_export]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        seed = a.seed
        v = make(seed, n, "m-")
        fl = {"comma": H(seed, n, "fc") % 2 == 0, "dollar": H(seed, n, "fd") % 2 == 0,
              "pctword": H(seed, n, "fp") % 2 == 0}
        s = fmt(v, fl)
        idx = (seed * a.per_task + n) % len(TEMPLATES)
        text = TEMPLATES[idx](seed, n, v, fl, s)
        key = " ".join(text.lower().split())
        if key in seen:
            text += f"\nRef batch {seed}-{n}."
        seen.add(" ".join(text.lower().split()))
        facts = {"payee": v["payee"], "usage_units": v["usage"], "rate_per_unit": float(v["rate"]),
                 "fixed_charge": float(v["fixed"]), "tax_rate_percent": float(v["tax"]),
                 "due_date": v["due"].isoformat(), "memo_label": v["memo"]}
        row = {"id": f"d-s{seed}-t1059-{n:02d}", "sample_no": 1059, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
