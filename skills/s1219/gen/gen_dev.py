import argparse
import datetime
import hashlib
import itertools
import json

SAMPLE_NO = 1219

FIRST = ["Harbor", "Cedar", "Northgate", "Bluewater", "Altamira", "Kestrel", "Ironbridge",
         "Sunvale", "Quillon", "Marrow", "Tidewell", "Oakmere", "Brightfen", "Delmora"]
SECOND = ["Freight Lines", "Cargo Services", "Logistics", "Shipping Co", "Marine Carriers",
          "Transport Ltd", "Forwarding Inc", "Express", "Carriers", "Haulage"]
PORTS = ["Karlsby", "Dovrane", "Port Almeda", "Tessaro", "Brannick", "Vell Harbor",
         "Ostrava Dock", "Kimball Quay", "Lunden", "Maresk Bay", "Pellham", "Rosario Point"]
PREFIX = ["SHP", "HBL", "FWD", "JOB"]
TYPES = ["freight", "insurance", "other"]
CUES = {
    "freight": ["freight charge", "ocean freight", "air freight", "linehaul"],
    "insurance": ["cargo insurance", "insurance premium", "insurance fee"],
    "other": ["handling fee", "documentation fee", "demurrage", "other charge"],
}
RANGES = {"freight": (60000, 2000000), "insurance": (3000, 90000), "other": (2500, 150000)}
TAXES = [0, 0, 5, 7.5, 8.25, 10, 12, 13, 6.5, 19, 0]
METHODS = ["wire", "ach", "check"]
MSENT = {
    "wire": ["Pay by wire.",
             "Settle this invoice by wire transfer before the due date.",
             "Remit through wire transfer to the bank details on file."],
    "ach": ["Pay by ACH.",
            "Settle this invoice with an ACH payment before the due date.",
            "Arrange an electronic debit from the operating account."],
    "check": ["Pay by check.",
              "Settle this invoice with a cheque mailed before the due date.",
              "Issue a check to the remit-to address."],
}
ILABELS = ["Payment instruction", "Settlement", "AP note", "Remit"]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()[:12], 16)


def build(seed, i):
    def g(tag, mod):
        return H(seed, i, tag) % mod

    def pick(tag, seq):
        return seq[g(tag, len(seq))]

    payee = pick("p1", FIRST) + " " + pick("p2", SECOND)
    ref = pick("pre", PREFIX) + "-" + str(10000 + g("refn", 89999))
    inv = pick("invp", ["INV-", "CI-", "BIL-"]) + str(100000 + g("invn", 899999))
    a = pick("pa", PORTS)
    b = pick("pb", PORTS)
    if a == b:
        b = PORTS[(PORTS.index(a) + 1) % len(PORTS)]
    d0 = datetime.date(2024, 1, 5) + datetime.timedelta(days=g("date", 400))
    dstyle = g("dstyle", 2)

    def ds(off):
        d = d0 + datetime.timedelta(days=off)
        return d.isoformat() if dstyle == 0 else d.strftime("%d %b %Y")

    terms = pick("terms", [30, 45, 60])
    weight = 800 + g("wt", 24000)
    acct = ""
    if g("acct", 3) == 0:
        acct = pick("acctf", [" (acct ", " acct "])
        num = str(1000000 + g("acctn", 8999999))
        acct = acct + num + (")" if acct.endswith("(acct ") else "")

    comma = g("comma", 2) == 0
    dollar = g("dollar", 3) != 0
    dec = g("dec", 2) == 0
    pw = g("pw", 2) == 0

    def money(c):
        s = f"{c // 100:,}" if comma else str(c // 100)
        if c % 100 or dec:
            s += f".{c % 100:02d}"
        return ("$" if dollar else "") + s

    def pct(t):
        s = str(t)
        return f"{s} percent" if pw else f"{s}%"

    method = METHODS[(i + seed + i // 3) % 3]
    msent = MSENT[method][g("ms", 3)]
    ilabel = pick("il", ILABELS)

    # charges
    rot = g("rot", 3)
    order = [TYPES[(rot + k) % 3] for k in range(3)]
    count = [2, 3, 1, 4, 2, 3][g("cnt", 6)]
    types = order[:count] if count <= 3 else order + ["other"]
    used = set()
    charges = []
    cues = []
    for k, t in enumerate(types):
        lst = CUES[t]
        j = g(f"cue{k}", len(lst))
        while lst[j] in used:
            j = (j + 1) % len(lst)
        used.add(lst[j])
        cue = lst[j]
        lo, hi = RANGES[t]
        base = lo + g(f"b{k}", hi - lo)
        if g(f"w{k}", 3) == 0:
            base = base // 100 * 100
        tax = TAXES[g(f"t{k}", len(TAXES))]
        mode = g(f"pp{k}", 7)
        if mode <= 2:
            pp = 0
        elif mode == 3:
            pp = base // 4
        elif mode == 4:
            pp = base // 2
        elif mode == 5:
            pp = base if tax == 0 else base // 10
        else:
            pp = 0
        charges.append({"charge_type": t, "base_amount": base / 100.0,
                        "tax_rate_percent": tax, "prepaid_amount": pp / 100.0})
        cues.append((cue, base, tax, pp))

    layout = (i + seed) % 3
    if layout == 0:
        ref_label = pick("rl", ["Shipment ref", "Shipment", "Job ref", "SHP ref", "File no."])
        pay_label = pick("pl", ["Payee", "Pay to", "Vendor", "Remit to", "Carrier"])
        perm = list(itertools.permutations(["amt", "tax", "pp"]))[g("perm", 6)]
        names = {"amt": pick("na", ["Amount", "Base amt", "Net amount"]),
                 "tax": pick("nt", ["Tax", "Tax rate", "VAT"]),
                 "pp": pick("np", ["Prepaid", "Paid to date", "Deposit paid"])}
        meta = f"Invoice date {ds(0)}; terms Net {terms}; gross weight {weight:,} kg" if comma else \
            f"Invoice date {ds(0)}; terms Net {terms}; gross weight {weight} kg"
        h_inv = f"CARRIER INVOICE {inv}"
        h_ref = f"{ref_label}: {ref}"
        h_pay = f"{pay_label}: {payee}{acct}"
        s = g("first", 3)
        if s == 0:
            heads = [h_pay, h_inv, h_ref, meta]
        elif s == 1:
            heads = [h_inv, h_ref, h_pay, meta]
        else:
            heads = [h_inv, h_pay, h_ref, meta]
        lines = list(heads)
        lines.append("")
        lines.append("Line | Description | " + " | ".join(names[c] for c in perm))
        for k, (cue, base, tax, pp) in enumerate(cues):
            desc = f"{cue}, {a} to {b}" if charges[k]["charge_type"] == "freight" else cue
            cell = {"amt": money(base), "tax": pct(tax), "pp": money(pp)}
            lines.append(f"{k + 1} | {desc} | " + " | ".join(cell[c] for c in perm))
        lines.append("")
        if not dollar:
            lines.append("All amounts in USD.")
        lines.append(f"{ilabel}: {msent}")
        text = "\n".join(lines)
    elif layout == 1:
        def csent(k, c):
            cue, base, tax, pp = c
            v = g(f"v{k}", 3)
            if v == 0:
                return f"a {cue} of {money(base)} plus {pct(tax)} tax, with {money(pp)} already paid"
            if v == 1:
                return f"{cue} {money(base)} before tax (tax rate {pct(tax)}), prepaid {money(pp)}"
            return f"{money(base)} for {cue} at {pct(tax)} tax, of which {money(pp)} was paid in advance"
        body = "; ".join(csent(k, c) for k, c in enumerate(cues))
        o = g("open", 3)
        if o == 0:
            opener = f"{payee} has billed shipment {ref} on invoice {inv} dated {ds(0)}, payment terms Net {terms}."
        elif o == 1:
            wt = f"{weight:,}" if comma else str(weight)
            opener = (f"Shipment {ref} (lane {a} to {b}, {wt} kg) was invoiced by {payee}"
                      f" on {ds(0)}, invoice {inv}.")
        else:
            opener = f"For job {ref}, the carrier {payee} sent invoice {inv} on {ds(0)} with terms Net {terms}."
        text = f"{opener} The statement lists {body}. {msent}"
    else:
        docs = []
        letter = g("letter", 2) == 0
        wt = f"{weight:,}" if comma else str(weight)
        d1 = f"BOOKING NOTE\nRef: {ref}\nRoute: {a} to {b}; gross weight {wt} kg; booked {ds(-9)}"
        head = f"{payee}\nCARRIER INVOICE {inv}" if letter else f"CARRIER INVOICE {inv}\nFrom: {payee}{acct}"
        if letter and acct:
            head = f"{payee}{acct}\nCARRIER INVOICE {inv}"
        l2 = [head, f"Terms: Net {terms}; issued {ds(0)}"]
        for k, (cue, base, tax, pp) in enumerate(cues):
            v = g(f"v{k}", 2)
            if v == 0:
                l2.append(f"- {cue}: {money(base)} + {pct(tax)} tax")
            else:
                l2.append(f"- {cue} {money(base)}, tax {pct(tax)}")
        d2 = "\n".join(l2)
        l3 = ["PAYMENTS RECEIVED"]
        for k, (cue, base, tax, pp) in enumerate(cues):
            l3.append(f"{ds(-3 - k)}: {cue} - {money(pp)} received")
        d3 = "\n".join(l3)
        d4 = f"AP INSTRUCTION\n{msent}"
        if letter:
            docs = [d2, d1, d3, d4]
        elif g("ord", 2) == 0:
            docs = [d1, d2, d3, d4]
        else:
            docs = [d1, d2, d4, d3]
        text = "\n---\n".join(docs)

    facts = {"shipment_ref": ref, "payee": payee, "charges": charges, "payment_method": method}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for i in range(args.per_task):
        text, facts = build(args.seed, i)
        key = " ".join(text.lower().split())
        bump = 0
        while key in seen:
            bump += 1
            text, facts = build(args.seed * 1000 + bump, i)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{args.seed}-t{SAMPLE_NO}-{i:02d}", "sample_no": SAMPLE_NO,
               "input": text, "facts": facts}
        print(json.dumps(row))


main()
