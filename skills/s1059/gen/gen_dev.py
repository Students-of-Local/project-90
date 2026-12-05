import argparse
import datetime
import hashlib
import json

SAMPLE_NO = 1059
CATS = ["utility", "tax", "vendor"]
CUES = {
    "utility": ["utility", "electric", "water", "gas"],
    "tax": ["tax", "assessment", "levy"],
    "vendor": ["invoice", "vendor", "supplier"],
}
PU = ["Quillon", "Brannock", "Telmar", "Oakridge", "Fenwick", "Sorrel", "Halden", "Pinecrest", "Marlow", "Ashgrove", "Dunmore", "Calder", "Eastbrook", "Vireo"]
UT = [("Water Authority", "water"), ("Municipal Water District", "water"), ("Electric Cooperative", "electric"), ("Electric Light Department", "electric"), ("Gas Company", "gas"), ("Gas Works", "gas")]
PT = ["Marlow", "Calder", "Eastbrook", "Dunmore", "Sorrel", "Ashgrove", "Brannock", "Halden"]
TS = ["County Tax Collector", "Township Treasurer", "State Department of Revenue", "City Finance Department", "Regional Revenue Authority"]
PV = ["Harbor", "Kestrel", "Lumen", "Bright", "Cobalt", "Redwood", "Summit", "Ironwood", "Larkspur", "Vantage", "Pelham", "Granite"]
SV = ["Supply Co", "Office Products", "Janitorial Services", "Industrial Fasteners", "Printing LLC", "Equipment Rentals", "Packaging Group"]
GOODS = ["goods delivered", "services rendered", "a parts order", "a supplies order"]
TAXDESC = {"tax": "property tax", "assessment": "special assessment", "levy": "school levy"}
INVLAB = {
    "utility": ["Bill no", "Bill #", "Account bill ref"],
    "tax": ["Notice no", "Notice #", "Parcel notice ref"],
    "vendor": ["Invoice no", "Inv #", "Invoice number"],
}
TITLE1 = {
    "utility": ["Service bill", "Statement of charges"],
    "tax": ["Notice of amount owed", "Tax notice"],
    "vendor": ["Vendor invoice copy", "Supplier invoice"],
}
DAYS = [0, 0, 0, 0, 1, 2, 3, 5, 7, 10, 12, 15, 21, 30, 31, 45, 60, 90]
DISC = {"utility": [0, 0, 0, 1], "tax": [0, 0, 1, 2], "vendor": [0.5, 1, 1.5, 2, 2.5, 3, 2, 1]}
LATE = {"utility": [0, 1.5, 2, 5, 10, 5], "tax": [0, 0.5, 1, 1.5, 5, 10], "vendor": [0, 1, 1.5, 2, 3, 1.5]}


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def u(self):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big")

    def pick(self, seq):
        return seq[self.u() % len(seq)]

    def rint(self, a, b):
        return a + self.u() % (b - a + 1)

    def chance(self, p):
        return (self.u() % 1000) / 1000.0 < p

    def shuffle(self, seq):
        lst = list(seq)
        for i in range(len(lst) - 1, 0, -1):
            k = self.u() % (i + 1)
            lst[i], lst[k] = lst[k], lst[i]
        return lst


def money(cents, commas, dollar):
    s = f"{cents // 100:,}" if commas else str(cents // 100)
    s += f".{cents % 100:02d}"
    return s, (("$" + s) if dollar else s)


def pctstr(p, style, dec):
    num = f"{p:g}"
    if dec and float(p).is_integer():
        num = f"{p:.1f}"
    return num + "%" if style == 0 else num + " percent"


def make_inv(r, pre):
    s = r.u() % 3
    if s == 0:
        return f"{pre}-{r.rint(1000, 99999)}"
    if s == 1:
        return f"{pre}-{r.pick([2025, 2026])}-{r.rint(100, 9999):04d}"
    return f"{pre}{r.rint(10000, 999999)}"


def entity(r, cat):
    if cat == "utility":
        suf, sc = r.pick(UT)
        payee = f"{r.pick(PU)} {suf}"
        cue = sc if r.chance(0.7) else "utility"
        pre = {"water": "WA", "electric": "EL", "gas": "GS"}[sc] if r.chance(0.7) else r.pick(["BL", "UT"])
        desc = f"{cue} service"
    elif cat == "tax":
        payee = f"{r.pick(PT)} {r.pick(TS)}"
        cue = r.pick(CUES["tax"])
        pre = r.pick(["TX", "PT", "SA", "LV", "NTC"])
        desc = TAXDESC[cue]
    else:
        payee = f"{r.pick(PV)} {r.pick(SV)}"
        cue = r.pick(CUES["vendor"])
        pre = r.pick(["INV", "SI", "VB", "IN"])
        art = "an" if cue == "invoice" else "a"
        desc = f"{art} {cue} payment for {r.pick(GOODS)}"
    return {"payee": payee, "cue": cue, "inv": make_inv(r, pre), "desc": desc}


def layout_table(r, c):
    cat = c["cat"]
    H = {
        "payee": r.pick(["Payee", "Pay to", "Remit to"]),
        "inv": r.pick(INVLAB[cat]),
        "type": r.pick(["Type", "Category", "Class"]),
        "amt": r.pick(["Billed", "Gross amt", "Amount billed", "Current charges"]),
        "disc": r.pick(["Disc", "Early-pay disc", "Prompt-pay discount"]),
        "late": r.pick(["Late fee", "Late chg", "Penalty rate"]),
        "days": r.pick(["Days late", "DPD", "Days past due"]),
        "chk": r.pick(["Check date", "Chk date", "Cut check on"]),
        "acct": r.pick(["Acct", "Account", "Acct no"]),
        "due": r.pick(["Due", "Due date", "Net due"]),
        "status": r.pick(["Status", "Stat"]),
    }

    def row_for(e, amt, dp, lp, days, chk, due, acct, status):
        return {"payee": e["payee"], "inv": e["inv"], "type": e["cue"], "amt": amt, "disc": dp,
                "late": lp, "days": str(days), "chk": chk, "acct": str(acct), "due": due, "status": status}

    target = row_for(c["e"], c["amt"], c["dp"], c["lp"], c["days"], c["chk"], c["due"], c["acct"], "OPEN")
    rows = []
    for _ in range(r.rint(1, 2)):
        e = entity(r, cat)
        tries = 0
        while (e["inv"] == c["e"]["inv"] or e["payee"] == c["e"]["payee"]) and tries < 8:
            e = entity(r, cat)
            tries += 1
        d = r.pick(DAYS)
        dd = datetime.date.fromisoformat(c["chk"]) - datetime.timedelta(days=r.rint(3, 30))
        due = (dd - datetime.timedelta(days=d)).isoformat()
        dpv = r.pick(DISC[cat]) if d == 0 else 0
        rows.append(row_for(e, money(r.rint(3000, 200000), c["commas"], c["dollar"])[1],
                            pctstr(dpv, c["pstyle"], c["pdec"]), pctstr(r.pick(LATE[cat]), c["pstyle"], c["pdec"]),
                            d, dd.isoformat(), due, r.rint(100000, 999999), "PAID"))
    rows.append(target)
    rows = r.shuffle(rows)
    cols = ["payee", "inv", "type", "amt", "disc", "late", "days", "chk", "status"]
    for x in ["acct", "due"]:
        if r.chance(0.6):
            cols.append(x)
    cols = r.shuffle(cols)
    bars = r.chance(0.5)
    sep = " | "

    def line(vals):
        s = sep.join(vals)
        return ("| " + s + " |") if bars else s

    out = [line([H[k] for k in cols])]
    out.append("-" * 40)
    for rw in rows:
        out.append(line([rw[k] for k in cols]))
    pre = r.pick(["AP remittance register, week {w}", "Payment batch {w} - open items", "Remittance register extract, run {w}"]).format(w=r.rint(2, 52))
    post = r.pick(["Prepare the check for the OPEN line only", "PAID lines are already cleared, do not re-issue", "The open line needs a check today"])
    if r.chance(0.5):
        return pre + "\n" + "\n".join(out) + "\n" + post
    return pre + "\n" + post + "\n" + "\n".join(out)


INTRO_FIRST = [
    "{P} sent {L} for {D}, with gross charges of {A} on the statement",
    "{P} is owed on {L}, which covers {D} and shows a billed amount of {A} before adjustments",
]
INTRO_MID = [
    "Accounts payable needs a check for {D} payable to {P}, reference {L}, gross {A} on the statement",
    "Today's run includes {L} from {P} covering {D}; the amount billed is {A} before any adjustment",
    "Please cut a check to {P} for {D} against {L}, base amount {A} as billed",
    "Desk note: {L} came in from {P} for {D} at {A} gross",
]
DISC_T = ["Early-payment discount is {dp} if paid by the discount date", "Terms give a {dp} discount for early payment", "Prompt-pay discount rate: {dp} on the base"]
LATE_T = ["The late fee is {lp} of the base amount once past due", "Late charge of {lp} of the base applies to overdue items", "Late fee rate: {lp} of base"]
DAYS_T = ["The payment is {n} {dw} late at the check date", "Days past due: {n} as of today's run", "It is running {n} {dw} late"]
CHK_T = ["The check will be dated {chk} per the batch calendar", "Check date: {chk} on the run sheet", "We are preparing the check on {chk} for mailing"]
DUE_T = ["Original due date {due} per the statement", "The statement printed a due date of {due} for this item"]
FILL = {
    "utility": ["Account {acct} is on the standard billing cycle for this service address", "Usage this cycle was {use} units according to the meter"],
    "tax": ["Parcel account {acct} is on the county rolls", "Remit by mail to the collector lockbox listed on the notice"],
    "vendor": ["PO {po} was matched to the receiving report", "The account manager confirmed the remittance address on file"],
}


def layout_prose(r, c):
    cat = c["cat"]
    lab = r.pick(INVLAB[cat]).lower()
    L = f"{lab} {c['inv']}"
    first = r.chance(0.45)
    m = dict(P=c["payee"], L=L, D=c["desc"], A=c["amt"], dp=c["dp"], lp=c["lp"], n=c["days"],
             dw="day" if c["days"] == 1 else "days", chk=c["chk"], due=c["due"], acct=c["acct"],
             use=c["use"], po=c["po"])
    intro = r.pick(INTRO_FIRST if first else INTRO_MID).format(**m)
    others = [r.pick(DISC_T).format(**m), r.pick(LATE_T).format(**m), r.pick(DAYS_T).format(**m), r.pick(CHK_T).format(**m)]
    if r.chance(0.75):
        others.append(r.pick(DUE_T).format(**m))
    if r.chance(0.7):
        others.append(r.pick(FILL[cat]).format(**m))
    others = r.shuffle(others)
    sep = r.pick([". ", ".\n"])
    return intro + sep + sep.join(others) + "."


def layout_packet(r, c):
    cat = c["cat"]
    lab = r.pick(INVLAB[cat])
    dw = "day" if c["days"] == 1 else "days"
    n = c["days"]
    t1 = r.pick(TITLE1[cat])
    if r.chance(0.5):
        d1 = (f"From {c['payee']}\n{lab}: {c['inv']} - {c['desc']}, gross charges for the period {c['amt']}; due {c['due']}\n"
              f"Remit to PO Box {c['box']}, account {c['acct']}")
    else:
        d1 = (f"Statement from {c['payee']}\n{lab} {c['inv']} for {c['desc']}\nAmount billed {c['amt']} (ref {c['box']}); payment due {c['due']}")
    v = r.u() % 3
    if v == 0:
        d2 = f"Terms on file: {c['dp']} early-pay discount if paid by the discount date; late fee {c['lp']} of the base amount after the due date"
    elif v == 1:
        d2 = f"Late fee schedule: {c['lp']} of base amount. Early-payment discount schedule: {c['dp']} of base amount. Net payment is due by the date shown on the statement"
    else:
        d2 = f"Discount rate {c['dp']}, penalty rate {c['lp']}; both apply to the base amount per the posted terms"
    v = r.u() % 3
    if v == 0:
        d3 = f"Batch {c['b']}: cut the check on {c['chk']}; days late: {n}; clerk {c['ini']}"
    elif v == 1:
        d3 = f"Clerk memo from {c['ini']}: as of the check date {c['chk']} this item is {n} {dw} past due"
    else:
        d3 = f"AP slip. Check date {c['chk']}. {n} {dw} late. Batch {c['b']}"
    docs = [(t1, d1), (r.pick(["Payment terms", "Terms and late-fee schedule"]), d2), (r.pick(["AP routing slip", "Clerk memo"]), d3)]
    if r.chance(0.4):
        docs.append(("Note", "Reminder: the remittance cutoff is 3 pm, so please confirm the mailing address before sealing"))
    if r.chance(0.3):
        docs = r.shuffle(docs)
    total = len(docs)
    hs = r.u() % 3
    parts = []
    for i, (t, body) in enumerate(docs):
        if hs == 0:
            h = f"=== Document {i + 1} of {total}: {t} ==="
        elif hs == 1:
            h = f"[{i + 1}/{total}] {t}"
        else:
            h = f"--- {t} ---"
        parts.append(h + "\n" + body)
    return "\n\n".join(parts)


def build(seed, j, attempt):
    r = R(seed, j * 100 + attempt)
    cat = CATS[(j + seed) % 3]
    e = entity(r, cat)
    days = r.pick(DAYS)
    chk = (datetime.date(2025, 1, 1) + datetime.timedelta(days=r.rint(0, 700)))
    if days > 0:
        due = chk - datetime.timedelta(days=days)
    else:
        due = chk + datetime.timedelta(days=r.rint(0, 20))
    if cat == "utility":
        cents = r.rint(3500, 260000)
    elif cat == "tax":
        cents = r.rint(20000, 4800000)
    else:
        cents = r.rint(12000, 1500000)
    disc = float(r.pick(DISC[cat])) if days == 0 else 0.0
    late = float(r.pick(LATE[cat]))
    commas = r.chance(0.5)
    dollar = r.chance(0.6)
    pstyle = r.u() % 2
    pdec = r.chance(0.3)
    amtnum, amt = money(cents, commas, dollar)
    c = {
        "cat": cat, "e": e, "payee": e["payee"], "inv": e["inv"], "cue": e["cue"], "desc": e["desc"],
        "amt": amt, "amtnum": amtnum, "dp": pctstr(disc, pstyle, pdec), "lp": pctstr(late, pstyle, pdec),
        "days": days, "chk": chk.isoformat(), "due": due.isoformat(), "acct": r.rint(100000, 999999),
        "box": r.rint(1000, 9999), "b": r.rint(2, 99), "ini": r.pick("ABCDEFGHJKLMNPRSTW") + r.pick("ABCDEFGHJKLMNPRSTW"),
        "po": r.rint(10000, 99999), "use": r.rint(120, 980), "commas": commas, "dollar": dollar,
        "pstyle": pstyle, "pdec": pdec,
    }
    lay = r.u() % 3
    text = [layout_table, layout_prose, layout_packet][lay](r, c)
    facts = {
        "payee": e["payee"],
        "payment_category": cat,
        "invoice_number": e["inv"],
        "base_amount": round(cents / 100.0, 2),
        "discount_rate_percent": disc,
        "late_fee_percent": late,
        "days_late": days,
        "check_date": c["chk"],
    }
    return facts, text, c


def valid(facts, text, c):
    cat = c["cat"]
    low = text.lower()
    for s in [c["payee"], c["inv"], c["chk"], c["amtnum"], c["dp"], c["lp"], str(c["days"])]:
        if s not in text:
            return False
    if not any(k in low for k in CUES[cat]):
        return False
    for oc in CATS:
        if oc != cat:
            for k in CUES[oc]:
                if k in low:
                    return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for j in range(a.per_task):
        chosen = None
        for attempt in range(60):
            facts, text, c = build(a.seed, j, attempt)
            norm = " ".join(text.lower().split())
            if valid(facts, text, c) and norm not in seen:
                chosen = (facts, text)
                seen.add(norm)
                break
            chosen = (facts, text)
        facts, text = chosen
        row = {"id": f"d-s{a.seed}-t{SAMPLE_NO}-{j:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
