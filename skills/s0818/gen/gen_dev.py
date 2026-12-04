import argparse
import hashlib
import json
import datetime
import sys

FIRST = ["Dana", "Omar", "Priya", "Mateo", "Lena", "Tobias", "Aisha", "Callum", "Noor", "Hugo", "Ingrid", "Rafael", "Mei", "Dmitri", "Sofia", "Kwame", "Elise", "Arjun", "Tessa", "Leon", "Yara", "Bram", "Chloe", "Idris", "Maren", "Felix", "Nadia", "Owen", "Petra", "Silas"]
LAST = ["Whitfield", "Reyes", "Natarajan", "Okafor", "Lindqvist", "Brennan", "Haddad", "Moreau", "Castellano", "Vance", "Ito", "Abernathy", "Kowalczyk", "Duarte", "Fairbanks", "Osei", "Marchetti", "Thorne", "Quintero", "Hallam", "Sandoval", "Pruitt", "Ekström", "Banerjee", "Lockhart", "Nakamura", "Ostrowski", "Greer", "Valdez", "Winslow"]
PETS = ["Biscuit", "Juniper", "Mochi", "Bruno", "Pickles", "Luna", "Waffles", "Ziggy", "Olive", "Tank", "Pepper", "Maple", "Gus", "Nibbles", "Cleo", "Rocket", "Sage", "Toby", "Willow", "Ember", "Hazel", "Moose", "Fig", "Poppy", "Rufus", "Daisy", "Mango", "Bean", "Teddy", "Clover"]
PLACES = ["Harbor", "Maple Ridge", "Cedar Hollow", "Willow Creek", "Stonebridge", "Lakeview", "Pine Meadow", "Redwood", "Foxglove", "Brookside", "Summit", "Alder Grove"]
KINDS = ["Animal Clinic", "Veterinary Hospital", "Pet Care Center", "Animal Hospital", "Veterinary Clinic"]
STATUS_CUES = {"booked": ["booked", "scheduled"], "completed": ["completed", "seen"], "cancelled": ["cancelled", "canceled"]}
METHOD_CUES = {"card": ["card", "visa", "mastercard"], "cash": ["cash"], "check": ["check", "cheque"], "invoice": ["invoice", "billed"]}
A_LBL = {"client": ["Client", "Owner", "Client name"], "patient": ["Patient", "Pet", "Animal"], "date": ["Date", "Appt date", "Visit date"], "status": ["Status", "State", "Appt status"]}
P_LBL = {"client": ["Client", "Payer", "Paid by"], "amount": ["Amount", "Amt", "Total paid"], "method": ["Method", "Tender", "Pay type"]}
ALLOC_LBL = ["Allocated", "Budget cap", "Budget ceiling", "Allocated budget"]
SPENT_LBL = ["Spent", "Spent YTD", "Spent to date", "Total spent"]
NOTES = ["Reminder texts went out Friday afternoon.", "Vaccine fridge log signed by the lead tech.", "Front desk reconciled the till at close.", "Record corrections go to the practice manager.", "Walk-in requests were redirected to the next open slot.", "Client files were updated after each visit."]


class R:
    def __init__(self, key):
        self.key = key
        self.i = 0

    def n(self, k):
        self.i += 1
        d = hashlib.sha256(f"{self.key}-{self.i}".encode()).digest()
        return int.from_bytes(d[:8], "big") % k


def pick(r, lst):
    return lst[r.n(len(lst))]


def perm(r, lst):
    lst = list(lst)
    out = []
    while lst:
        out.append(lst.pop(r.n(len(lst))))
    return out


def money(c, comma, dollar):
    whole = c // 100
    cents = c % 100
    s = f"{whole:,}" if comma else str(whole)
    if cents:
        s += f".{cents:02d}"
    return ("$" if dollar else "") + s


def val(c):
    if c % 100 == 0:
        return c // 100
    return round(c / 100, 2)


def gen_amount(r):
    mode = r.n(6)
    if mode == 0:
        return (1000 + r.n(2500)) * 100
    if mode in (1, 2):
        return (12 + r.n(440)) * 100
    if mode == 3:
        c = 100000 + r.n(250000)
    else:
        c = 1500 + r.n(45000)
    if c % 100 != 0 and c % 10 == 0:
        c += 7
    if c % 100 == 0:
        c += 3
    return c


def gen(seed, i, attempt):
    r = R(f"{seed}-{i}-{attempt}")
    layout = (i + seed) % 3
    comma = r.n(2) == 0
    dollar = r.n(2) == 0
    name_first = r.n(2) == 0
    clinic = pick(r, PLACES) + " " + pick(r, KINDS)
    bm = r.n(4)
    code = "BR-%02d" % (1 + r.n(30))
    br = "" if bm == 0 else (" (" + code + ")" if bm == 1 else " " + code)
    # appointments
    na = 1 + r.n(6)
    clients = []
    while len(clients) < na:
        nm = pick(r, FIRST) + " " + pick(r, LAST)
        if nm not in clients:
            clients.append(nm)
    base = datetime.date(2025, 1, 6) + datetime.timedelta(days=r.n(500))
    appts = []
    status_words = []
    for cl in clients:
        st = pick(r, ["booked", "completed", "cancelled"])
        d = (base + datetime.timedelta(days=r.n(40))).isoformat()
        appts.append({"client": cl, "patient": pick(r, PETS), "date": d, "status": st})
    if r.n(2) == 0:
        appts.sort(key=lambda a: a["date"])
    for a in appts:
        status_words.append(pick(r, STATUS_CUES[a["status"]]))
    # payments
    npay = 1 + r.n(6)
    pclients = []
    tries = 0
    while len(pclients) < npay and tries < 100:
        tries += 1
        if r.n(10) < 7:
            nm = pick(r, clients)
        else:
            nm = pick(r, FIRST) + " " + pick(r, LAST)
        if nm not in pclients:
            pclients.append(nm)
    pays = []
    pcents = []
    method_words = []
    for cl in pclients:
        c = gen_amount(r)
        m = pick(r, ["card", "cash", "check", "invoice"])
        pays.append({"client": cl, "amount": val(c), "method": m})
        pcents.append(c)
        method_words.append(pick(r, METHOD_CUES[m]))
    # budget
    alloc_c = (2000 + 250 * r.n(300)) * 100
    mode = (i + seed) % 5
    if mode == 0:
        spent_c = alloc_c
    elif mode == 1:
        spent_c = alloc_c + (50 + r.n(900)) * 100 + 11 + r.n(80)
        if spent_c % 10 == 0:
            spent_c += 3
    else:
        pct = 20 + r.n(76)
        spent_c = alloc_c * pct // 100
        if spent_c % 100 != 0 and spent_c % 10 == 0:
            spent_c += 3
    budget = {"allocated": val(alloc_c), "spent": val(spent_c)}

    al = {k: pick(r, v) for k, v in A_LBL.items()}
    pl = {k: pick(r, v) for k, v in P_LBL.items()}
    alloc_l = pick(r, ALLOC_LBL)
    spent_l = pick(r, SPENT_LBL)
    note = pick(r, NOTES)
    A = money(alloc_c, comma, dollar or layout == 1)
    S = money(spent_c, comma, dollar or layout == 1)

    def aval(a, k, w):
        return w if k == "status" else a[k]

    def pval(k, idx):
        if k == "client":
            return pays[idx]["client"]
        if k == "amount":
            return money(pcents[idx], comma, dollar)
        return method_words[idx]

    lines = []
    if layout == 0:
        if name_first:
            lines.append(clinic + br + " - front desk ledger")
        else:
            lines.append(pick(r, ["Front desk ledger for ", "Daily ledger extract, "]) + clinic + br)
        lines.append("")
        lines.append(pick(r, ["APPOINTMENTS", "Appt log", "Schedule"]))
        sep = pick(r, [" | ", "; "])
        ak = perm(r, ["client", "patient", "date", "status"])
        lines.append(sep.join(al[k] for k in ak))
        for a, w in zip(appts, status_words):
            lines.append(sep.join(aval(a, k, w) for k in ak))
        lines.append("")
        lines.append(pick(r, ["PAYMENTS TAKEN", "Payments", "Counter receipts"]))
        pk = perm(r, ["client", "amount", "method"])
        hdr = []
        for k in pk:
            hdr.append(pl[k] + (" ($)" if (k == "amount" and not dollar) else ""))
        lines.append(sep.join(hdr))
        for idx in range(len(pays)):
            lines.append(sep.join(pval(k, idx) for k in pk))
        lines.append("")
        lines.append(pick(r, ["BUDGET", "Budget position"]))
        bk = perm(r, ["a", "s"])
        lines.append(sep.join(["Budget line"] + [alloc_l if k == "a" else spent_l for k in bk]))
        lines.append(sep.join(["Clinic operating"] + [A if k == "a" else S for k in bk]))
        lines.append("")
        lines.append("Note: " + note)
    elif layout == 1:
        if name_first:
            lines.append(clinic + br + " front desk summary for the period.")
        else:
            lines.append("Front desk summary prepared for " + clinic + br + ".")
        sents = []
        for a, w in zip(appts, status_words):
            t = r.n(4)
            if t == 0:
                sents.append(f"{a['client']} brought {a['patient']} on {a['date']}, status: {w}.")
            elif t == 1:
                sents.append(f"On {a['date']}, {a['patient']} (owner {a['client']}) is listed as {w}.")
            elif t == 2:
                sents.append(f"{a['patient']} belongs to {a['client']}; the visit dated {a['date']} is marked {w}.")
            else:
                sents.append(f"{a['client']} has {a['patient']} down for {a['date']} and the entry reads {w}.")
        lines.append(" ".join(sents))
        sents = []
        for idx, p in enumerate(pays):
            amt = money(pcents[idx], comma, True)
            w = method_words[idx]
            t = r.n(3)
            if t == 0:
                sents.append(f"{p['client']} paid {amt} ({w}).")
            elif t == 1:
                sents.append(f"A payment of {amt} came from {p['client']}, method {w}.")
            else:
                sents.append(f"{p['client']} settled {amt} at the desk, tender type {w}.")
        lines.append(" ".join(sents))
        if r.n(2) == 0:
            lines.append(f"The {alloc_l.lower()} is {A} and {spent_l.lower()} is {S}.")
        else:
            lines.append(f"Spending so far ({spent_l.lower()}) stands at {S} against an {alloc_l.lower()} of {A}.")
        lines.append(note)
    else:
        if name_first:
            lines.append(clinic + br + " - administrative packet")
        else:
            lines.append("Administrative packet forwarded to the practice manager at " + clinic + br)
        lines.append("---")
        lines.append("Booking extract")
        ak = perm(r, ["client", "patient", "date", "status"])
        for a, w in zip(appts, status_words):
            lines.append("Booking note: " + "; ".join(f"{al[k]}: {aval(a, k, w)}" for k in ak))
        lines.append("---")
        lines.append("Payment slips")
        pk = perm(r, ["client", "amount", "method"])
        for idx in range(len(pays)):
            lines.append("Slip: " + "; ".join(f"{pl[k]}: {pval(k, idx)}" for k in pk))
        lines.append("---")
        lines.append("Budget memo")
        if r.n(2) == 0:
            lines.append(f"{alloc_l}: {A} for the period, {spent_l}: {S}. {note}")
        else:
            lines.append(f"Please note the {spent_l.lower()} figure is {S}, measured against the {alloc_l.lower()} amount of {A}. {note}")
    text = "\n".join(lines)
    facts = {"clinic_name": clinic, "appointments": appts, "payments": pays, "budget": budget}
    return text, facts


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for i in range(args.per_task):
        for attempt in range(50):
            text, facts = gen(args.seed, i, attempt)
            k = norm(text)
            if k not in seen:
                seen.add(k)
                break
        row = {"id": f"d-s{args.seed}-t818-{i:02d}", "sample_no": 818, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
