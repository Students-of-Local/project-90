import argparse
import hashlib
import json


class R:
    def __init__(self, seed, n):
        self.s = seed
        self.n = n
        self.k = 0

    def int(self, m):
        self.k += 1
        d = hashlib.sha256(f"{self.s}-{self.n}-{self.k}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def pick(self, seq):
        return seq[self.int(len(seq))]

    def shuffle(self, seq):
        a = list(seq)
        for i in range(len(a) - 1, 0, -1):
            j = self.int(i + 1)
            a[i], a[j] = a[j], a[i]
        return a


FIRST = ["Harbor", "Quillon", "Cedar", "Northgate", "Eastwind", "Brightwater", "Stonebridge", "Redfern",
         "Silverleaf", "Tamarack", "Westmark", "Ashford", "Bluepine", "Crestview", "Dunmore", "Elmhurst"]
SECOND = ["Ridge", "Meridian", "Cobalt", "Lantern", "Summit", "Alder", "Beacon", "Falcon", "Granite",
          "Juniper", "Kestrel", "Maple", "Orchard", "Pinnacle", "Quarry", "Sterling"]
SUFFIX = ["Capital Fund LP", "Income Fund", "Opportunities Fund", "Growth Partners LP", "Credit Fund",
          "Strategies Fund LP", "Equity Fund", "Value Fund"]
OTHER_HEADS = ["Investment Strategy", "Management Team", "Tax Considerations", "Service Providers"]
REQ = ["risk_factors", "fees_and_expenses", "conflicts_of_interest", "redemption_terms"]
HEADS = {
    "risk_factors": ["Risk Factors"],
    "fees_and_expenses": ["Fees and Expenses", "Fee Schedule"],
    "conflicts_of_interest": ["Conflicts of Interest"],
    "redemption_terms": ["Redemption Terms", "Withdrawal Terms"],
}
DT = ["offering_memorandum", "marketing_material"]
DT_CUES = {
    "offering_memorandum": ["offering memorandum", "private placement memorandum", "PPM"],
    "marketing_material": ["marketing material", "brochure", "pitch deck", "fact sheet"],
}
BASIS_CUES = {"net_of_fees": ["net of fees", "after fees"], "gross_of_fees": ["gross of fees", "before fees"]}
DISC_CUES = {"present": ["past performance is not indicative of future results", "disclaimer shown"],
             "absent": ["no disclaimer", "disclaimer omitted"]}
KINDS = ["guarantee", "projection", "testimonial", "risk_disclosure"]
TEXTS = {
    "guarantee": ["Your capital is guaranteed by the sponsor", "This strategy is risk-free for long-term holders",
                  "Investors cannot lose principal in this fund"],
    "projection": ["The fund is projected to double its distributions within five years",
                   "Our target return sits well above the benchmark",
                   "Portfolio income is expected to rise every quarter"],
    "testimonial": ["An investor testimonial reads 'the team always delivers'",
                    "As one investor said, 'I sleep better since joining'",
                    "Here the client says 'best decision of my career'"],
    "risk_disclosure": ["This risk disclosure warns that capital is at risk",
                        "Be aware that you may lose some or all of the money invested"],
}
CAV = {"with_caveat": ["see disclosures", "not a guarantee", "with caveat"],
       "without_caveat": ["no caveat", "no disclosure", "without disclosure"]}
FEES = [0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5]
PERIODS = [3, 6, 9, 11, 12, 13, 18, 24, 36, 60]


def cap(s):
    return s[0].upper() + s[1:]


def build(seed, n):
    g = seed * 10 + n
    r = R(seed, n)
    L = (g // 2) % 3
    dt = DT[g % 2]
    clean = (g % 7 == 3)
    fund = f"{r.pick(FIRST)} {r.pick(SECOND)} {r.pick(SUFFIX)}"
    fee = r.pick(FEES)
    dtp = r.pick(DT_CUES[dt])
    first = (L in (0, 1)) and ((g // 6) % 2 == 0)
    strip = r.int(2) == 1
    word = (L != 0) and r.int(3) == 0
    comma = r.int(2) == 1
    lab = r.pick(["management fee", "mgmt fee"])
    minsub = f"${r.pick([25000, 100000, 250000, 500000, 1000000]):,}" if comma else None
    msv = r.pick([25000, 100000, 250000, 500000, 1000000])
    szv = r.pick([48000000, 125500000, 310000000, 72400000, 905000000])
    minsub = f"${msv:,}" if comma else f"${msv}"
    size = f"${szv:,}" if comma else f"${szv}"
    date = f"2024-{1 + r.int(12):02d}-{1 + r.int(28):02d}"
    ver = 1 + r.int(9)

    def pct(v, w=False):
        s = repr(v)
        if strip and s.endswith(".0"):
            s = s[:-2]
        return f"{s} percent" if w else f"{s}%"

    # sections
    if clean:
        present = REQ[:]
    else:
        drop = r.int(4)
        sh = r.shuffle(REQ)
        present = [t for t in REQ if t not in sh[:drop]]
    items = [(r.pick(HEADS[t]), t) for t in present]
    oth = r.shuffle(OTHER_HEADS)[:1 + r.int(3)]
    items += [(h, "other") for h in oth]
    items = r.shuffle(items)
    sections = [{"heading": h, "section_type": t} for h, t in items]

    kc = [1]

    def nk():
        kc[0] += 1 + r.int(3)
        return kc[0]

    if dt == "offering_memorandum":
        fp, pp, sp = "Page", "Page", "Para"
    else:
        fp, pp, sp = r.pick(["Slide", "Panel", "Page"]), r.pick(["Slide", "Panel", "Page"]), r.pick(["Slide", "Panel", "Page"])

    # fee statements
    fees = []
    for i in range(1 + r.int(3)):
        if clean:
            eq = True
        elif i == 0:
            eq = r.int(100) >= 60
        else:
            eq = r.int(100) < 45
        if eq:
            v = fee
        else:
            v = round(fee + r.pick([-0.5, -0.25, 0.25, 0.5, -0.75, 0.75, 1.0]), 2)
            if v <= 0.1 or v == fee:
                v = round(fee + 0.5, 2)
        fees.append({"ref": f"{fp} {nk()}", "stated_fee_pct": v, "q": r.int(4), "lab": r.pick(["management fee", "mgmt fee"]), "v2": r.int(2)})

    # performance
    perfs = []
    for i in range(1 + r.int(2 if clean else 3)):
        if clean:
            basis, disc, per = "net_of_fees", "present", r.pick([24, 36, 60])
        else:
            basis = "gross_of_fees" if r.int(100) < 35 else "net_of_fees"
            disc = "absent" if r.int(100) < 35 else "present"
            per = r.pick(PERIODS)
            if i == 0:
                c = g % 4
                if c == 0:
                    basis = "gross_of_fees"
                elif c == 1:
                    disc = "absent"
                elif c == 2:
                    per = r.pick([3, 6, 9, 11])
        perfs.append({"ref": f"{pp} {nk()}", "basis": basis, "period_months": per, "disclaimer": disc,
                      "bp": r.pick(BASIS_CUES[basis]), "dp": r.pick(DISC_CUES[disc]),
                      "ret": f"{(30 + r.int(300)) / 10:.1f}%", "v2": r.int(2), "w": r.int(2)})

    # statements
    stmts = []
    for i in range(1 + r.int(3 if clean else 4)):
        if clean:
            kind = r.pick(["projection", "testimonial", "risk_disclosure"])
            cav = "with_caveat"
        else:
            kind = r.pick(KINDS)
            cav = "without_caveat" if r.int(2) == 0 else "with_caveat"
            if i == 0:
                kind = KINDS[(g // 2) % 4]
                cav = "without_caveat" if (g // 8) % 2 in (0,) else "with_caveat"
        cues = CAV[cav]
        if kind == "guarantee" and cav == "with_caveat":
            cues = ["see disclosures", "with caveat"]
        ref = f"{sp} {nk()}.{1 + r.int(3)}" if sp == "Para" else f"{sp} {kc[0]}"
        stmts.append({"ref": ref, "kind": kind, "caveat": cav, "txt": r.pick(TEXTS[kind]),
                      "cv": r.pick(cues), "v2": r.int(2)})

    # rendering
    pt = pct(fee)
    ptw = pct(fee, word)

    def title():
        v = r.int(2)
        if L == 0:
            if first:
                t = f"{fund} - draft {dtp}, compliance review copy"
            else:
                t = f"Compliance review copy: draft {dtp} for {fund}"
            return t + f"\nDraft v{ver} dated {date}; prepared by the distribution team."
        if L == 1:
            if first:
                t = (f"{fund} intends to raise capital through the attached draft {dtp}, which has been sent to compliance for review before release."
                     if v == 0 else f"{fund} has prepared the attached draft {dtp} and wants it checked by compliance before it goes out.")
            else:
                t = (f"The attached draft {dtp} for {fund} has been sent to compliance for review before release."
                     if v == 0 else f"Compliance is asked to check the draft {dtp} that the team prepared for {fund} before it goes out.")
            return t + f" It is draft v{ver}, dated {date}."
        return f"Draft {dtp} for {fund}, sent for compliance review before release. Draft v{ver} dated {date}."

    def terms():
        if L == 0:
            rows = r.shuffle([("Minimum subscription", minsub), (cap(lab), f"{pt} p.a."), ("Fund size", size)])
            return "TERM SHEET (governing fee terms)\n| Item | Terms |\n" + "\n".join(f"| {a} | {b} |" for a, b in rows)
        if L == 1:
            if r.int(2) == 0:
                return f"The term sheet sets the fund's {lab} at {ptw} per annum, with a minimum subscription of {minsub} and about {size} under management."
            return f"Per the term sheet, the fund has {size} under management, accepts subscriptions from {minsub}, and charges a {lab} of {ptw} a year."
        lines = r.shuffle([f"Fund size: {size}", f"Minimum subscription: {minsub}", f"{cap(lab)}: {ptw} p.a. (governing)"])
        return "\n".join(lines)

    def contents():
        hs = [s["heading"] for s in sections]
        if L == 0:
            pg = 2
            rows = []
            for i, h in enumerate(hs):
                pg += 1 + r.int(6)
                rows.append(f"| {i + 1} | {h} | {pg} |")
            return "CONTENTS\n| No. | Heading | Page |\n" + "\n".join(rows)
        if L == 1:
            return "The contents page lists these headings, in order: " + "; ".join(hs) + "."
        return "\n".join(f"{i + 1}. {h}" for i, h in enumerate(hs))

    def feeq(f):
        p = pct(f["stated_fee_pct"], word and L != 0)
        lb = f["lab"]
        return [f"The Fund charges an annual {lb} of {p}.", f"{cap(lb)}: {p} p.a., payable quarterly.",
                f"Investors pay a {lb} of {p} per year on committed capital.", f"Our {lb} is {p}."][f["q"]]

    def feesb():
        if L == 0:
            rows = [f"| {f['ref']} | {f['lab']} | {pct(f['stated_fee_pct'])} |" for f in fees]
            return "FEE LANGUAGE IN THE DRAFT\n| Location | Wording | Stated fee |\n" + "\n".join(rows)
        if L == 1:
            out = []
            for f in fees:
                p = pct(f["stated_fee_pct"], word)
                if f["v2"] == 0:
                    out.append(f"{f['ref']} gives the {f['lab']} as {p}.")
                else:
                    out.append(f"The draft puts the {f['lab']} at {p} on {f['ref']}.")
            return " ".join(out)
        return "\n".join(f'{f["ref"]}: "{feeq(f)}"' for f in fees)

    def wd(p):
        return ("footer: " if p["w"] == 0 else "note: ") + p["dp"]

    def perfb():
        if L == 0:
            rows = [f"| {p['ref']} | {p['period_months']} months | {p['ret']} | {p['bp']} | {p['dp']} |" for p in perfs]
            return "PERFORMANCE CLAIMS\n| Location | Period | Return | Basis | Disclaimer status |\n" + "\n".join(rows)
        if L == 1:
            out = []
            for p in perfs:
                if p["v2"] == 0:
                    out.append(f"{p['ref']} shows a cumulative return of {p['ret']} over {p['period_months']} months, {p['bp']}; {wd(p)}.")
                else:
                    out.append(f"{p['ref']} charts {p['period_months']} months of returns ({p['ret']}) presented {p['bp']}; {wd(p)}.")
            return " ".join(out)
        return "\n".join(f"{p['ref']}: {p['period_months']} months, {p['ret']} return, {p['bp']} ({p['dp']})." for p in perfs)

    def stmtb():
        if L == 0:
            rows = [f"| {s['ref']} | \"{s['txt']}\" | {s['cv']} |" for s in stmts]
            return "OTHER STATEMENTS TO INVESTORS\n| Location | Statement as drafted | Caveat status |\n" + "\n".join(rows)
        if L == 1:
            out = []
            for s in stmts:
                if s["v2"] == 0:
                    out.append(f"In {s['ref']}: \"{s['txt']}\" ({s['cv']}).")
                else:
                    out.append(f"{s['ref']} reads \"{s['txt']}\" and is marked: {s['cv']}.")
            return " ".join(out)
        return "\n".join(f'{s["ref"]}: "{s["txt"]}" [{s["cv"]}]' for s in stmts)

    parts = [("Term sheet", terms()), ("Contents page", contents()), ("Fee language extract", feesb()),
             ("Performance extract", perfb()), ("Investor statements extract", stmtb())]
    parts = r.shuffle(parts)
    t = title()
    if L == 0:
        text = t + "\n\n" + "\n\n".join(b for _, b in parts)
    elif L == 1:
        close = r.pick(["Please review and advise whether the draft can be approved.",
                        "Sign-off is requested before the print run.",
                        "Let us know what must change before release."])
        text = t + "\n\n" + "\n\n".join(b for _, b in parts) + "\n\n" + close
    else:
        docs = [("Cover note", t)] + parts
        text = "\n\n".join(f"=== Document {i + 1}: {nm} ===\n{b}" for i, (nm, b) in enumerate(docs))

    facts = {
        "fund_name": fund,
        "document_type": dt,
        "management_fee_pct": fee,
        "sections": sections,
        "fee_statements": [{"ref": f["ref"], "stated_fee_pct": f["stated_fee_pct"]} for f in fees],
        "performance_claims": [{"ref": p["ref"], "basis": p["basis"], "period_months": p["period_months"],
                                "disclaimer": p["disclaimer"]} for p in perfs],
        "statements": [{"ref": s["ref"], "kind": s["kind"], "caveat": s["caveat"]} for s in stmts],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t66-{n:02d}", "sample_no": 66, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
