import argparse
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP

SAMPLE_NO = 215

CUES = {
    "business_permit": ["business permit", "permit"],
    "professional_license": ["professional license", "professional"],
    "trade_license": ["trade license", "trade"],
    "alcohol_license": ["alcohol license", "liquor", "alcohol"],
}
TYPES = ["business_permit", "professional_license", "trade_license", "alcohol_license"]
RANGES = {
    "business_permit": (75, 600),
    "professional_license": (150, 900),
    "trade_license": (120, 700),
    "alcohol_license": (400, 2800),
}
DISTRACT = [
    ("HO", "home occupation certificate"),
    ("FT", "food truck registration"),
    ("SC", "sidewalk cafe authorization"),
    ("SE", "special event authorization"),
    ("SG", "signage registration"),
    ("MV", "mobile vendor registration"),
    ("ST", "short-term rental registration"),
]
PRE = ["Harbor", "Cedar", "Northgate", "Willow", "Bright", "Lakeview", "Summit", "Copperfield",
       "Ironwood", "Maple", "Redstone", "Alder", "Fairmont", "Stonebridge", "Kestrel", "Oakhurst"]
NOUN = ["Supply", "Bakery", "Plumbing", "Cafe", "Dental", "Electric", "Tavern", "Consulting",
        "Realty", "Roofing", "Bistro", "Accounting", "Florist", "Logistics", "Design", "Catering"]
SUF = ["Co", "LLC", "Inc", "Partners", "", "Group"]
FIRST = ["Marisol", "Tobias", "Priya", "Declan", "Yuki", "Amara", "Gideon", "Lucia", "Ravi", "Helena", "Mateo", "Ingrid"]
LAST = ["Vega", "Lindqvist", "Nair", "Okafor", "Tanaka", "Brennan", "Castellano", "Haddad", "Moreau", "Pruitt", "Sorensen", "Whitlock"]

BASE_L = ["Base fee", "Schedule fee", "Standard fee", "Filing fee"]
BASE_A = ["Base", "Sched. fee", "Std fee"]
SUR_L = ["Surcharge", "Late surcharge", "Processing surcharge", "Late/processing charge"]
SUR_A = ["Sur.", "Surch.", "Late sur."]
WAIV_L = ["Waiver", "Fee waiver", "Hardship waiver", "Waiver granted"]
WAIV_A = ["Wvr %", "Waiv. %", "Waiver %"]
PAID_L = ["Paid to date", "Amount paid", "Payments received", "Total paid"]
PAID_A = ["Amt paid", "Pd YTD", "Paid YTD", "Pd to date"]


def H(seed, n, salt):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(d[:12], 16)


def art(w):
    return "an" if w[0] in "aeiou" else "a"


def type_text(cue):
    if cue.endswith("license") or cue.endswith("permit"):
        return cue
    return cue + " license"


def money(v, c, words=False):
    if abs(v - round(v)) < 1e-9:
        iv = int(round(v))
        s = f"{iv:,}" if c["comma"] else str(iv)
        if c["cents"]:
            s += ".00"
    else:
        s = f"{v:,.2f}" if c["comma"] else f"{v:.2f}"
    if c["dollar"]:
        return "$" + s
    return s + " dollars" if words else s


def pct(w, c):
    return f"{w} percent" if c["pctword"] else f"{w}%"


def order(c, items, tag):
    return [it for _, it in sorted(((H(c["seed"], c["n"], tag + str(k)), it) for k, it in enumerate(items)), key=lambda x: x[0])]


def pk(c, salt, lst):
    return lst[H(c["seed"], c["n"], salt) % len(lst)]


def make_name(seed, n, salt):
    if H(seed, n, salt + "k") % 3 == 0:
        return pick_s(seed, n, salt + "f", FIRST) + " " + pick_s(seed, n, salt + "l", LAST)
    nm = pick_s(seed, n, salt + "p", PRE) + " " + pick_s(seed, n, salt + "n", NOUN)
    sf = pick_s(seed, n, salt + "s", SUF)
    return nm + (" " + sf if sf else "")


def pick_s(seed, n, salt, lst):
    return lst[H(seed, n, salt) % len(lst)]


def schedule_rows(c):
    rows = []
    codes = {"business_permit": "BP", "professional_license": "PL", "trade_license": "TL", "alcohol_license": "AL"}
    rows.append((codes[c["ty"]] + "-" + str(1 + H(c["seed"], c["n"], "cd") % 9), c["tt"], money(c["b"], c)))
    start = H(c["seed"], c["n"], "ds") % len(DISTRACT)
    for k in range(3):
        code, desc = DISTRACT[(start + k) % len(DISTRACT)]
        fee = 40 + 5 * (H(c["seed"], c["n"], "df" + str(k)) % 80)
        rows.append((code + "-" + str(1 + k), desc, money(float(fee), c)))
    rows = order(c, rows, "sr")
    return rows


def layout_table(c):
    abbr = c["abbr"]
    g = lambda s: H(c["seed"], c["n"], s)
    base_h = (BASE_A if abbr else BASE_L)[g("bh") % (3 if abbr else 4)]
    sur_h = (SUR_A if abbr else SUR_L)[g("sh") % (3 if abbr else 4)]
    wai_h = (WAIV_A if abbr else WAIV_L)[g("wh") % (3 if abbr else 4)]
    paid_h = (PAID_A if abbr else PAID_L)[g("ph") % 4 if not abbr else g("ph") % 4]
    titles = ["CITY LICENSING DIVISION - FEE COLLECTION WORKSHEET",
              "Licensing & Compliance Unit: fee reconciliation sheet",
              "County Compliance Office / license fee follow-up"]
    lines = [pk(c, "ti", titles)]
    lines.append(f"Fee schedule in force from {c['eff']} (USD):")
    lines.append(f"Code | License class | {base_h}")
    for code, desc, fee in schedule_rows(c):
        lines.append(f"{code} | {desc} | {fee}")
    lines.append(pk(c, "nt", [
        "Note: a waiver is a percentage taken off the total assessed, meaning the base fee plus any surcharge.",
        "Waivers are applied to the combined total of base fee and surcharge."]))
    lines.append("")
    lines.append("Application register")
    other = make_name(c["seed"], c["n"], "o2")
    if other == c["name"]:
        other = other + " Ltd"
    od = DISTRACT[(H(c["seed"], c["n"], "od")) % len(DISTRACT)][1]
    tgt = [("App no", c["appno"]), ("Applicant", c["name"]), ("Class", c["tt"]), ("Filed", c["filed"]),
           (sur_h, money(c["s"], c)), (wai_h, pct(c["w"], c)), (paid_h, money(c["p"], c)), ("Status", "OPEN")]
    dis = [("App no", "APP-" + str(10000 + H(c["seed"], c["n"], "oa") % 89999)), ("Applicant", other),
           ("Class", od), ("Filed", c["eff"]), (sur_h, money(0.0, c)), (wai_h, pct(0, c)),
           (paid_h, money(float(60 + 5 * (H(c["seed"], c["n"], "op") % 60)), c)), ("Status", "CLOSED")]
    idx = order(c, list(range(len(tgt))), "co")
    lines.append(" | ".join(tgt[i][0] for i in idx))
    rows = [" | ".join(tgt[i][1] for i in idx), " | ".join(dis[i][1] for i in idx)]
    if g("dr") % 2:
        rows.reverse()
    lines.extend(rows)
    lines.append(pk(c, "en", ["Collect on the OPEN line only; CLOSED lines are already settled.",
                              "Fee collection is needed for the OPEN application.",
                              "Work the OPEN row and record whether it is settled."]))
    return "\n".join(lines)


def layout_prose(c):
    B, S, W, P = money(c["b"], c, True), money(c["s"], c, True), pct(c["w"], c), money(c["p"], c, True)
    tt = c["tt"]
    if c["nf"]:
        intro = f"{c['name']} applied on {c['filed']} for {art(tt)} {tt} ({c['appno']})."
    else:
        intro = pk(c, "in", [
            f"Application {c['appno']}, filed {c['filed']}, is for {art(tt)} {tt} in the name of {c['name']}.",
            f"Re {c['appno']}: the {tt} application from {c['name']} came in on {c['filed']}.",
            f"Dana, can you check the {tt} file for {c['name']}? It was submitted {c['filed']} as {c['appno']}."])
    base_s = pk(c, "bs", [f"The fee schedule sets a base fee of {B} for this class.",
                          f"Schedule fee for the class is {B}.",
                          f"Per the current fee schedule the standard fee is {B}."])
    if c["s"] == 0:
        sur_s = pk(c, "ss", [f"No late or processing surcharge was assessed (surcharge {S}).",
                             f"Surcharges: none, so {S} gets added to the base fee."])
    else:
        sur_s = pk(c, "ss", [f"A late-filing surcharge of {S} was added.",
                             f"A processing surcharge of {S} applies on top of the base fee.",
                             f"The file also carries a late fee of {S}."])
    if c["w"] == 0:
        wai_s = pk(c, "ws", [f"No fee waiver was granted ({W} waiver).",
                             f"The applicant did not qualify for a waiver, so the waiver is {W}."])
    else:
        wai_s = pk(c, "ws", [f"The board approved a hardship waiver of {W}.",
                             f"A fee waiver of {W} was granted.",
                             f"The applicant qualified for a {W} reduction."])
    if c["p"] == 0:
        pay_s = pk(c, "ps", [f"Nothing has been received yet ({P} paid to date).",
                             f"The cashier shows {P} received so far."])
    else:
        pay_s = pk(c, "ps", [f"Payments received to date total {P}.",
                             f"The cashier's ledger shows {P} paid so far.",
                             f"So far the applicant has paid {P}."])
    rule = pk(c, "ru", ["Waivers are applied to the total of base fee plus surcharge.",
                        "Reminder: any waiver comes off the base fee and surcharge combined."])
    ask = pk(c, "as", ["Please work out the fee that must be collected and whether the account is paid in full, partly paid or unpaid.",
                       "Can you tell me what the license fee comes to and where the payment stands?",
                       "I need the amount to collect and the payment status for the file."])
    mid = order(c, [base_s, sur_s, wai_s, pay_s], "pm")
    return " ".join([intro] + mid + [rule, ask])


def layout_packet(c):
    g = lambda s: H(c["seed"], c["n"], s)
    abbr = c["abbr"]
    base_h = (BASE_A if abbr else BASE_L)[g("bh") % 3]
    lines = []
    if c["nf"]:
        lines.append(f"{c['name']} - licensing file packet")
    lines.append(f"=== DOCUMENT 1: FEE SCHEDULE EXCERPT (effective {c['eff']}) ===")
    for code, desc, fee in schedule_rows(c):
        lines.append(f"{code} {desc}: {base_h.lower()} {fee}")
    lines.append("Waivers reduce the total assessed, which is the base fee plus any surcharge.")
    lines.append(f"=== DOCUMENT 2: APPLICATION RECORD {c['appno']} ===")
    sur_l = pk(c, "sl", SUR_L)
    wai_l = pk(c, "wl", WAIV_L)
    fields = [("Applicant", c["name"]), (pk(c, "lc", ["License applied for", "Class requested", "Type"]), c["tt"]),
              ("Filed", c["filed"]), ("Deadline", c["dead"]),
              (sur_l, money(c["s"], c)), (wai_l, pct(c["w"], c))]
    fo = order(c, fields, "fo")
    if not c["nf"] and fo[0][0] != "Applicant":
        fo = [f for f in fo if f[0] == "Applicant"] + [f for f in fo if f[0] != "Applicant"]
    for k, v in fo:
        lines.append(f"{k}: {v}")
    lines.append("=== DOCUMENT 3: CASHIER RECEIPT LOG ===")
    rid = 4000 + g("rid") % 5000
    if c["p"] == 0:
        lines.append(f"No receipts posted against {c['appno']}.")
    else:
        if abs(c["p"] - round(c["p"])) < 1e-9 and c["p"] >= 3:
            p1 = float(int(c["p"]) // 3)
            p2 = c["p"] - p1
            lines.append(f"RCPT-{rid} {c['filed']} counter payment {money(p1, c)}")
            lines.append(f"RCPT-{rid + 7} {c['dead']} mail-in payment {money(p2, c)}")
        else:
            lines.append(f"RCPT-{rid} {c['filed']} counter payment {money(c['p'], c)}")
    paid_l = pk(c, "tl", ["Total received on this application", "Paid to date", "Payments received to date"])
    lines.append(f"{paid_l}: {money(c['p'], c)}")
    lines.append("Prepared for the collections desk: determine the fee owed and the payment position.")
    return "\n".join(lines)


def q2(x):
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def build(seed, i):
    n = i
    g = lambda s: H(seed, n, s)
    ty = TYPES[(i + seed) % 4]
    cue = CUES[ty][g("cue") % len(CUES[ty])]
    lo, hi = RANGES[ty]
    b = lo + 5 * (g("b") % ((hi - lo) // 5))
    s = 0 if g("s") % 5 < 2 else [15, 25, 40, 50, 75, 100, 150][g("s2") % 7]
    w = [0, 0, 0, 5, 10, 10, 15, 20, 25, 50][g("w") % 10]
    if g("w100") % 15 == 0:
        w = 100
    fee = q2(Decimal(b + s) * Decimal(100 - w) / Decimal(100))
    kind = (i + 2 * seed) % 5
    if fee == 0 or kind == 0:
        p = Decimal(0)
    elif kind == 2:
        p = fee
    elif kind == 3:
        p = fee + Decimal([5, 10, 25, 40][g("ov") % 4])
    else:
        frac = Decimal("0.5") if kind == 1 else [Decimal("0.25"), Decimal("0.75")][g("fr") % 2]
        p = Decimal(int(fee * frac))
        if p < 1:
            p = Decimal(1)
        if p >= fee:
            p = fee - 1
    c = {
        "seed": seed, "n": n, "ty": ty, "cue": cue, "tt": type_text(cue),
        "b": float(b), "s": float(s), "w": w, "p": float(p),
        "comma": g("cm") % 2 == 0, "dollar": g("dl") % 3 != 0, "cents": g("ce") % 3 == 0,
        "pctword": g("pw") % 3 == 0, "abbr": g("ab") % 2 == 0, "nf": g("nf") % 2 == 0,
        "appno": "APP-" + str(10000 + g("an") % 89999),
        "name": make_name(seed, n, "nm"),
    }
    mm = 1 + g("m1") % 12
    dd = 1 + g("d1") % 28
    c["filed"] = f"2024-{mm:02d}-{dd:02d}"
    c["dead"] = f"2024-{1 + g('m2') % 12:02d}-{1 + g('d2') % 28:02d}"
    c["eff"] = f"2024-{1 + g('m3') % 12:02d}-01"
    layout = i % 3
    if layout == 0:
        text = layout_table(c)
    elif layout == 1:
        text = layout_prose(c)
    else:
        text = layout_packet(c)
    facts = {
        "applicant": c["name"],
        "license_type": ty,
        "base_fee": c["b"],
        "surcharge": c["s"],
        "waiver_percent": w,
        "amount_paid": c["p"],
    }
    assert c["name"] in text
    assert cue in text.lower()
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{i:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = build(a.seed, i)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
