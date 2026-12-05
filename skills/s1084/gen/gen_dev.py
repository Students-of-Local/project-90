import argparse
import hashlib
import json
import datetime

FIRST = ["Maria", "Tobias", "Priya", "Leon", "Amara", "Dmitri", "Chiara", "Wendell", "Noor", "Felix", "Ingrid", "Hector", "Sana", "Rowan", "Lucia", "Emeka"]
MIDDLE = ["Louise", "James", "Adele", "Marcus", "Rose", "Henry"]
LAST = ["Okonkwo", "Veldkamp", "Brannigan", "Castellane", "Duarte", "Fenwick", "Halloran", "Iyer", "Kowalczyk", "Lindqvist", "Mbeki", "Nakamura", "Pellegrino", "Quillfeather", "Rasmussen", "Tillbrook"]
STREETN = ["Larkspur", "Cinder Mill", "Heron", "Quarry", "Alder", "Bramble", "Foxglove", "Tamarack", "Willow Bend", "Granite", "Linden", "Saddler"]
SUF = ["Lane", "Road", "Street", "Court", "Avenue", "Way", "Drive"]
CITY = ["Harrowgate", "Winterbourne", "Pellham Cross", "Oakvale", "Brindlemere", "Tarnwick", "Eastmoor", "Lowfield", "Ketterham", "Saltmarsh"]
PFX = ["CHK-", "SAV-", "DDA-", "MM-"]
IPFX = ["UI-", "UP-", "RI-", "NSF-"]
DESC = ["duplicate debit card charge", "deposit posted to wrong account", "ATM deposit short against envelope count",
        "wire fee charged twice", "check cleared for wrong amount", "returned deposit item not credited",
        "overdraft fee after pending credit", "transfer posted twice", "service charge not reversed", "cash deposit keyed as smaller amount"]
NOISE = ["payroll deposit", "utility autopay", "grocery debit", "mortgage draft", "mobile deposit", "pharmacy debit", "interest credit"]
SOURCES = ["lockbox", "ACH", "teller line", "mail-in"]

MAIL = {
    "first class": "Mail by first class post on {d} from the branch mail room",
    "regular mail": "Drop it in regular mail on {d} with the daily batch",
    "certified": "Mail certified on {d} with the daily batch",
    "return receipt": "Mail on {d} with return receipt requested at the window",
}


def H(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest()[:12], 16)


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def r(self, m):
        self.k += 1
        return H(self.seed, self.n, self.k) % m

    def pick(self, lst):
        return lst[self.r(len(lst))]


def money(c, comma, dollar):
    neg = c < 0
    a = abs(c)
    whole = a // 100
    ws = f"{whole:,}" if comma else str(whole)
    s = f"{ws}.{a % 100:02d}"
    if neg:
        return "-" + s
    return ("$" if dollar else "") + s


def build(seed, n):
    g = R(seed, n)
    first = g.pick(FIRST)
    last = g.pick(LAST)
    if g.r(5) == 0:
        name = f"{first} {g.pick(MIDDLE)} {last}"
    else:
        name = f"{first} {last}"
    street = f"{100 + g.r(8900)} {g.pick(STREETN)} {g.pick(SUF)}"
    city = g.pick(CITY)
    num = g.pick(PFX) + str(10000 + g.r(90000))
    y = 2025 + g.r(2)
    m = 1 + g.r(12)
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    sd = datetime.date(ny, nm, 1) - datetime.timedelta(days=1)
    md = sd + datetime.timedelta(days=1 + g.r(7))
    comma = g.r(2) == 0
    dollar = g.r(2) == 0
    if g.r(6) == 0:
        bal_c = -(1000 + g.r(90000))
    else:
        bal_c = 10000 + g.r(2500000)
    kd = 1 + g.r(4)
    ku = 1 + g.r(4)
    start = g.r(len(DESC))
    disc = []
    for i in range(kd):
        dt = sd - datetime.timedelta(days=1 + g.r(27))
        c = 500 + g.r(95000)
        if g.r(4) == 0:
            c += 100000 + g.r(300000)
        disc.append({"date": dt.isoformat(), "description": DESC[(start + i * 3) % len(DESC)], "amount": c / 100})
    disc.sort(key=lambda x: x["date"])
    unpaid = []
    used = set()
    for i in range(ku):
        while True:
            no = g.pick(IPFX) + str(1000 + g.r(9000))
            if no not in used:
                used.add(no)
                break
        dt = sd - datetime.timedelta(days=5 + g.r(70))
        c = 2500 + g.r(400000)
        unpaid.append({"item_number": no, "date": dt.isoformat(), "amount": c / 100})
    unpaid.sort(key=lambda x: x["date"])
    status = ["current", "past_due"][(n + seed) % 2]
    method = ["first_class", "certified"][((n // 2) + seed) % 2]
    sphr = {"current": ["current", "up to date"], "past_due": ["past due", "overdue"]}[status][g.r(2)]
    mphr = {"first_class": ["first class", "regular mail"], "certified": ["certified", "return receipt"]}[method][g.r(2)]
    facts = {
        "customer": {"name": name, "street": street, "city": city},
        "account": {"number": num, "statement_date": sd.isoformat(), "ending_balance": bal_c / 100, "status": status},
        "discrepancies": disc,
        "unpaid_items": unpaid,
        "mailing": {"method": method, "mail_date": md.isoformat()},
    }

    def fm(x):
        return money(int(round(x * 100)), comma, dollar)

    bal = money(bal_c, comma, dollar)
    mailsent = MAIL[mphr].format(d=md.isoformat())
    sdi = sd.isoformat()
    branch = 100 + g.r(400)
    teller = "T-" + str(10 + g.r(80))
    layout = (n + seed) % 3
    if layout == 0:
        text = lay_a(g, name, street, city, num, sdi, bal, sphr, disc, unpaid, mailsent, fm, branch, teller, sd, comma, dollar)
    elif layout == 1:
        text = lay_b(g, name, street, city, num, sdi, bal, sphr, disc, unpaid, mailsent, fm, branch, teller)
    else:
        text = lay_c(g, name, street, city, num, sdi, bal, sphr, disc, unpaid, mailsent, fm, branch, teller)
    return text, facts


def lay_a(g, name, street, city, num, sdi, bal, sphr, disc, unpaid, mailsent, fm, branch, teller, sd, comma, dollar):
    lines = []
    head = g.pick(["ACCOUNT FILE EXTRACT", "CUSTOMER CORRESPONDENCE WORKSHEET", "TELLER LINE - ACCOUNT REVIEW"])
    if g.r(2) == 0:
        lines.append(f"{name} | {head} | branch {branch} | teller {teller}")
    else:
        lines.append(f"{head} | branch {branch} | teller {teller}")
        lines.append(f"Customer: {name}")
    addr = [f"{g.pick(['Mailing address', 'Address on file', 'Send to'])}: {street}, {city}"]
    al = g.pick(["Acct no.", "Account number", "Account"])
    sl = g.pick(["statement date", "stmt date", "cycle end"])
    bl = g.pick(["ending balance", "end bal", "closing balance"])
    if g.r(2):
        acct = [" | ".join([al, sl, bl]), " | ".join([num, sdi, bal])]
    else:
        acct = [f"{al}: {num} | {sl}: {sdi} | {bl}: {bal}"]
    stat = [g.pick(["Status: {p}", "Acct standing: {p}", "Collections view: {p}"]).format(p=sphr)]
    blocks = [addr, acct, stat]
    rot = g.r(3)
    blocks = blocks[rot:] + blocks[:rot]
    for b in blocks:
        lines.extend(b)
    lines.append("")
    lines.append("Items flagged in reconciliation")
    lines.append("Post date | Description | Amount | Recon flag")
    rows = []
    flag = g.pick(["VARIANCE", "DISPUTED"])
    for d in disc:
        rows.append((d["date"], f"{d['date']} | {d['description']} | {fm(d['amount'])} | {flag}"))
    for i in range(1 + g.r(3)):
        dt = sd - datetime.timedelta(days=1 + g.r(27))
        c = 1500 + g.r(300000)
        rows.append((dt.isoformat(), f"{dt.isoformat()} | {g.pick(NOISE)} | {money(c, comma, dollar)} | cleared"))
    rows.sort(key=lambda x: x[0])
    lines.extend(r[1] for r in rows)
    lines.append("")
    lines.append("Open receivables")
    lines.append("Item no | Item date | Unpaid amount | Source")
    for u in unpaid:
        lines.append(f"{u['item_number']} | {u['date']} | {fm(u['amount'])} | {g.pick(SOURCES)}")
    lines.append("")
    lines.append(f"Mailing: {mailsent}")
    return "\n".join(lines)


def lay_b(g, name, street, city, num, sdi, bal, sphr, disc, unpaid, mailsent, fm, branch, teller):
    if g.r(2):
        p1 = f"{name} lives at {street} in {city}, and the file for account {num} with us is the one under review at branch {branch}."
    else:
        p1 = f"Per the branch {branch} review by {teller}, {name} lives at {street} in {city} and holds account {num} with us."
    bl = g.pick(["ending balance", "closing balance", "end bal"])
    sl = g.pick(["statement dated", "stmt dated", "cycle ending"])
    p2 = f"The {sl} {sdi} shows an {bl} of {bal}, and the account is {sphr} according to the collections screen."
    ds = "; ".join(f"on {d['date']} the ledger shows {d['description']} for {fm(d['amount'])}" for d in disc)
    p3 = f"Reconciliation turned up {len(disc)} mismatch{'es' if len(disc) != 1 else ''}: {ds}; each needs an explanation in the letter."
    us = "; ".join(f"item {u['item_number']} dated {u['date']} for {fm(u['amount'])} remains open" for u in unpaid)
    p4 = f"Outstanding unpaid items are as follows: {us}, with no payment applied yet."
    p5 = mailsent + " so the customer receives the statement and letter together."
    return "\n\n".join([p1, p2, p3, p4, p5])


def lay_c(g, name, street, city, num, sdi, bal, sphr, disc, unpaid, mailsent, fm, branch, teller):
    out = []
    out.append("=== DOC 1 / CORE ACCOUNT HEADER ===")
    out.append(f"Branch {branch}, prepared by {teller}")
    out.append(f"Holder of record {name} ; addr {street} / {city}")
    out.append(f"{g.pick(['Acct', 'Account no', 'Acct number'])} {num} ; {g.pick(['stmt date', 'statement date'])} {sdi} ; {g.pick(['bal', 'ending balance'])} {bal}")
    out.append(f"Status {sphr}")
    out.append("")
    out.append("=== DOC 2 / TELLER RECON MEMO ===")
    out.append("Mismatches found between receipts and the ledger:")
    for d in disc:
        out.append(f"* {d['date']} | {d['description']} | {fm(d['amount'])}")
    out.append(f"Ref ticket {1000 + g.r(9000)}")
    out.append("")
    out.append("=== DOC 3 / COLLECTIONS SLIP ===")
    for u in unpaid:
        out.append(f"Open unpaid: {u['item_number']} ({u['date']}) {fm(u['amount'])}")
    out.append("")
    out.append("=== DOC 4 / MAIL ROOM REQUEST ===")
    out.append(mailsent)
    out.append(f"Envelope: window #10, {1 + g.r(3)} page letter")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        k = 0
        while key in seen:
            k += 1
            text += f"\nFile copy {k}"
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t1084-{n:02d}", "sample_no": 1084, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
