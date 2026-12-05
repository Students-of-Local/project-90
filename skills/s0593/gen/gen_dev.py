import argparse
import hashlib
import json
import datetime


class Rng:
    def __init__(self, seed, n):
        self.base = f"{seed}-{n}"
        self.k = 0

    def u(self):
        self.k += 1
        h = hashlib.sha256(f"{self.base}-{self.k}".encode()).digest()
        return int.from_bytes(h[:8], "big")

    def rint(self, a, b):
        return a + self.u() % (b - a + 1)

    def pick(self, seq):
        return seq[self.u() % len(seq)]

    def shuffle(self, seq):
        seq = list(seq)
        for i in range(len(seq) - 1, 0, -1):
            j = self.u() % (i + 1)
            seq[i], seq[j] = seq[j], seq[i]
        return seq


AGENCIES = ["Harbor Valley Benefits Board", "Northgate Adjudication Tribunal",
            "Cedar County Compensation Office", "Lakeshore Relief Authority",
            "Ridgeway Hearing Unit", "Marlow Basin Review Panel",
            "Eastfield Resolution Bureau", "Quillon State Appeals Office"]
FIRST = ["Orla", "Tavian", "Meris", "Delphine", "Kasimir", "Oriel", "Bram", "Sunita",
         "Lorcan", "Wen", "Idris", "Maelle", "Jovan", "Petra", "Nell", "Haruto"]
LAST = ["Vantongeren", "Hallowell", "Okonjo", "Brightwater", "Castellane", "Dunmore",
        "Ibarrondo", "Fenwick", "Larkspur", "Mbeki-Ashdown", "Torvald", "Yarrow",
        "Quennell", "Soriano", "Ketterick", "Palmgren"]
LETTERS = "ABCDEFGHJKLMNPRSTVWXZ"

LABELS = {
    "filed": ["Date filed", "Filed on", "Lodged on", "Agency stamp date", "Dt filed"],
    "deadline": ["Filing deadline", "Last day to file", "File-by date", "Statutory deadline", "Filing dl"],
    "claimed": ["Amount claimed", "Claimant demand", "Amount demanded", "Amt claimed"],
    "cap": ["Benefit cap", "Maximum payable", "Regulatory ceiling", "Payment limit", "Cap"],
    "settle": ["Proposed settlement", "Settlement offer", "Offered in settlement", "Settl. offer"],
    "cn": ["Claim No.", "Case no.", "File no.", "Docket no."],
    "cov": ["Coverage review", "Schedule check", "Eligibility review"],
    "doc": ["Supporting papers", "Papers on file", "File status"],
    "item": ["File category", "Nature of file", "Type of request"],
}

ITEM_PH = {
    "claim": ["Request type: Claim", "benefit claim", "initial claim"],
    "compromise_settlement": ["Request type: Compromise settlement", "compromise settlement",
                              "offer in compromise"],
}
COV_PH = {
    "covered": ["covered benefit", "within the covered schedule", "coverage: covered"],
    "excluded": ["excluded", "coverage: excluded", "not within the covered schedule"],
}
DOC_PH = {
    "complete": ["all required documents received", "documentation complete"],
    "incomplete": ["required documents missing", "documentation incomplete"],
}
NOTES = ["Note: claimant appeared without counsel", "Note: interpreter requested for hearing",
         "Note: prior file closed without payment", "Note: claimant changed mailing address during review",
         "Note: counsel entered appearance after intake"]

# item, timing, coverage, documentation, settlement position, claim-amount mode
SCEN = [
    ("claim", "early", "covered", "complete", None, "over"),
    ("claim", "on_day", "covered", "complete", None, "under"),
    ("settle", "early", "covered", "complete", "low", None),
    ("settle", "early", "covered", "complete", "high", None),
    ("any", "late", "covered", "complete", "any", None),
    ("any", "early", "excluded", "complete", "any", None),
    ("any", "early", "covered", "incomplete", "any", None),
    ("settle", "early", "covered", "complete", "below", None),
    ("settle", "early", "covered", "complete", "above", None),
    ("settle", "on_day", "covered", "complete", "mid", None),
]


def r100(x):
    return (int(x) + 50) // 100 * 100


def kv(label, phrase):
    if ":" in phrase:
        return phrase
    return f"{label}: {phrase}"


def build(seed, n):
    r = Rng(seed, n)
    idx = (n + 3 * seed) % 10
    item, timing, cov, doc, pos, cmode = SCEN[idx]
    if item == "any":
        item = r.pick(["claim", "settle"])
    if idx == 4:
        timing = r.pick(["late1", "late_many"])
        x = r.u() % 10
        if x < 2:
            cov = "excluded"
        elif x < 4:
            doc = "incomplete"
        elif x < 5:
            cov, doc = "excluded", "incomplete"
    if idx == 5:
        x = r.u() % 10
        if x < 3:
            doc = "incomplete"
        elif x < 5:
            timing = r.pick(["late1", "late_many"])
    if idx == 6 and r.u() % 10 < 2:
        timing = "late1"
    if idx in (7, 8) and r.u() % 5 == 0:
        doc = "incomplete"
    if item == "settle" and pos == "any":
        pos = r.pick(["low", "high", "below", "above", "mid"])
    if item == "claim" and cmode is None:
        cmode = r.pick(["over", "under", "equal"])
    if idx == 1 and r.u() % 3 == 0:
        cmode = "equal"
    item_type = "claim" if item == "claim" else "compromise_settlement"

    cap = r.rint(12, 121) * 500
    low = r100(cap * r.rint(20, 40) / 100)
    high = r100(cap * r.rint(50, 80) / 100)
    if high - low < 1000:
        high = low + 1000
    settle = 0
    if item_type == "compromise_settlement":
        if pos == "low":
            settle = low
        elif pos == "high":
            settle = high
        elif pos == "below":
            settle = low - r.pick([1, 50, 100, 400, 900])
        elif pos == "above":
            settle = high + min(r.pick([1, 50, 100, 400, 800]), cap - high)
        else:
            settle = low + (high - low) * r.rint(25, 75) // 100 // 10 * 10
            if settle <= low:
                settle = low + 10
            if settle >= high:
                settle = high - 10
        claimed = r100(cap * r.rint(70, 140) / 100)
        if claimed < settle:
            claimed = ((settle + 99) // 100) * 100 + r.rint(1, 10) * 100
    else:
        if cmode == "over":
            claimed = cap + r.rint(3, 40) * 100
        elif cmode == "equal":
            claimed = cap
        else:
            claimed = r100(cap * r.rint(35, 95) / 100)

    mids = []
    for _ in range(r.rint(1, 3)):
        v = low + (high - low) * r.rint(10, 90) // 100 // 50 * 50
        if low < v < high and v not in mids:
            mids.append(v)
    awards = r.shuffle([low, high] + mids)

    deadline = datetime.date(r.rint(2026, 2034), r.rint(1, 12), r.rint(1, 28))
    if timing == "early":
        off = -r.rint(1, 120)
    elif timing == "on_day":
        off = 0
    elif timing == "late1":
        off = 1
    else:
        off = r.rint(2, 60)
    filed = deadline + datetime.timedelta(days=off)
    loss = filed - datetime.timedelta(days=r.rint(15, 240))
    hearing = filed + datetime.timedelta(days=r.rint(40, 150))

    p = r.pick(LETTERS)
    fmt = r.u() % 3
    if fmt == 0:
        cn = f"{p}{r.pick(LETTERS)}-{r.rint(2026, 2034)}-{r.rint(10000, 99999)}"
    elif fmt == 1:
        cn = f"{p}{r.pick(LETTERS)}-{r.rint(11, 99)}-{r.rint(1000, 9999)}"
    else:
        cn = f"{p}{r.pick(LETTERS)}{r.pick(LETTERS)}-{r.rint(100000, 999999)}"

    c = {
        "seed": seed, "n": n, "cn": cn, "item_type": item_type,
        "filed": filed.isoformat(), "deadline": deadline.isoformat(),
        "loss": loss.isoformat(), "hearing": hearing.isoformat(),
        "cov": cov, "doc": doc, "claimed": claimed, "cap": cap, "settle": settle,
        "low": low, "high": high, "awards": awards,
        "agency": r.pick(AGENCIES),
        "claimant": f"{r.pick(FIRST)} {r.pick(LAST)}",
        "officer": f"{r.pick(FIRST)[0]}. {r.pick(LAST)}",
        "clerk": f"{r.pick(LETTERS)}{r.pick(LETTERS)}",
        "pages": r.rint(6, 64), "exhibits": r.rint(1, 12),
        "item_ph": r.pick(ITEM_PH[item_type]),
        "cov_ph": r.pick(COV_PH[cov]),
        "doc_ph": r.pick(DOC_PH[doc]),
    }
    style_comma = r.u() % 2 == 0
    dollar = r.u() % 2 == 0

    def m(v):
        s = f"{v:,}" if (style_comma and v >= 1000) else str(v)
        return ("$" if dollar else "") + s

    layout = (n + seed) % 3
    lead = r.u() % 3 == 0
    if layout == 0:
        text = form(r, c, lead, m) if r.u() % 2 == 0 else register(r, c, lead, m)
    elif layout == 1:
        text = prose(r, c, lead, m)
    else:
        text = packet(r, c, lead, m)

    facts = {
        "claim_number": cn, "item_type": item_type,
        "date_filed": c["filed"], "filing_deadline": c["deadline"],
        "coverage": cov, "documentation": doc,
        "amount_claimed": claimed, "benefit_cap": cap,
        "settlement_amount": settle, "precedent_low": low, "precedent_high": high,
    }
    return text, facts


def settle_text(c, m):
    if c["item_type"] == "claim":
        return "none, $0"
    return m(c["settle"])


def prec_lines(r, c, m):
    out = []
    used = set()
    for a in c["awards"]:
        while True:
            d = f"Decision {r.rint(10, 99)}-{r.rint(100, 999)}"
            if d not in used:
                used.add(d)
                break
        out.append((d, m(a)))
    return out


def form(r, c, lead, m):
    def L(k):
        return r.pick(LABELS[k])
    body = [
        f"{L('filed')}: {c['filed']}",
        f"{L('deadline')}: {c['deadline']}",
        kv(L("item"), c["item_ph"]),
        kv(L("cov"), c["cov_ph"]),
        kv(L("doc"), c["doc_ph"]),
        f"{L('claimed')}: {m(c['claimed'])}",
        f"{L('cap')}: {m(c['cap'])}",
        f"{L('settle')}: {settle_text(c, m)}",
        f"Claimant: {c['claimant']}",
        f"Hearing officer: {c['officer']}",
        f"Pages in file: {c['pages']}",
        r.pick(NOTES),
    ]
    if r.u() % 2 == 0:
        body.append(f"Date of loss: {c['loss']}")
    if r.u() % 2 == 0:
        body.append(f"Hearing set for: {c['hearing']}")
    body = r.shuffle(body)
    if lead:
        head = [f"{c['cn']} - adjudication intake form", c["agency"]]
    else:
        head = [f"{c['agency']} - adjudication intake form", f"{L('cn')}: {c['cn']}"]
    pl = [f"  {d}: {a}" for d, a in prec_lines(r, c, m)]
    tail = ["Precedent awards on file (same kind of claim):"] + pl
    tail.append(f"Prepared by clerk {c['clerk']}, {c['exhibits']} exhibits attached")
    return "\n".join(head + body + tail)


def register(r, c, lead, m):
    def L(k):
        return r.pick(LABELS[k])
    cols = [
        (r.pick(["Claim No", "Case no", "File no"]), c["cn"]),
        (r.pick(["Type", "Request", "Category"]), c["item_ph"]),
        (L("filed"), c["filed"]),
        (L("deadline"), c["deadline"]),
        (r.pick(["Coverage", "Schedule check"]), c["cov_ph"]),
        (r.pick(["Docs", "Papers", "File status"]), c["doc_ph"]),
        (L("claimed"), m(c["claimed"])),
        (L("cap"), m(c["cap"])),
        (L("settle"), settle_text(c, m)),
        ("Clerk", c["clerk"]),
        ("Pages", str(c["pages"])),
        ("Claimant", c["claimant"]),
    ]
    first = cols[0]
    rest = r.shuffle(cols[1:])
    if lead:
        cols = [first] + rest
    else:
        cols = r.shuffle(cols)
    lines = []
    if lead:
        lines.append(f"{c['cn']} (register extract, {c['agency']})")
    else:
        lines.append(f"Intake register extract - {c['agency']}")
    lines.append(" | ".join(h for h, _ in cols))
    lines.append(" | ".join(v for _, v in cols))
    lines.append("")
    lines.append("Precedent register (same kind of claim):")
    lines.append("Decision | Award")
    for d, a in prec_lines(r, c, m):
        lines.append(f"{d} | {a}")
    lines.append("")
    lines.append(f"Hearing officer {c['officer']}; {c['exhibits']} exhibits attached")
    if r.u() % 2 == 0:
        lines.append(f"Date of loss: {c['loss']}")
    return "\n".join(lines)


def prose(r, c, lead, m):
    cn, ag, cl, ip = c["cn"], c["agency"], c["claimant"], c["item_ph"]
    if lead:
        op = f"{cn} was opened by {cl} with the {ag} ({ip})"
    else:
        op = r.pick([
            f"Intake summary from the {ag}: file {cn} was opened by {cl} ({ip})",
            f"{cl} approached the {ag}, and the matter was logged as file {cn} ({ip})",
        ])
    f, d = c["filed"], c["deadline"]
    dates = r.pick([
        f"The agency date-stamped it on {f}; the last day allowed under the regulation was {d}, as the intake log shows",
        f"It was filed on {f} against a filing deadline of {d} set by statute",
        f"Under the statute the last day to file was {d}, and the intake stamp reads {f} on the cover sheet",
    ])
    if r.u() % 2 == 0:
        dates += f". The loss itself occurred on {c['loss']}, according to the claimant"
    cl_, cp = m(c["claimed"]), m(c["cap"])
    amts = r.pick([
        f"{cl} demands {cl_}; the regulation limits payment on this kind of claim to {cp} per claimant",
        f"Amount claimed is {cl_} and the maximum payable is {cp}, according to the schedule",
        f"The demand is for {cl_} against a payment ceiling of {cp} under the regulation",
    ])
    covs = r.pick([
        f"The loss was checked against the regulation schedule ({c['cov_ph']})",
        f"The examiner's review of the loss against the schedule reads: {c['cov_ph']}",
    ])
    docs = r.pick([
        f"The supporting papers were checked at intake ({c['doc_ph']})",
        f"File status after the paper check: {c['doc_ph']}",
    ])
    if c["item_type"] == "claim":
        st = r.pick(["No settlement is proposed (none, $0)",
                     "Proposed settlement: none, $0, because nothing has been offered"])
    else:
        s = m(c["settle"])
        st = r.pick([
            f"The proposed settlement is {s}, offered by agency counsel",
            f"Offered in settlement: {s} (see counsel's letter)",
            f"Agency counsel has offered {s} to resolve the matter",
        ])
    pa = ", ".join(m(a) for a in c["awards"])
    prec = (f"Precedent awards on file for this kind of claim: {pa}; "
            f"the file runs {c['pages']} pages")
    close = f"Hearing officer {c['officer']} has the file"
    mid = r.shuffle([dates, amts, covs + ". " + docs, st])
    return ". ".join([op] + mid + [prec, close]) + "."


def packet(r, c, lead, m):
    def L(k):
        return r.pick(LABELS[k])
    if lead:
        intake = [f"{c['cn']} [INTAKE SLIP]"]
    else:
        intake = ["[INTAKE SLIP]", f"{L('cn')}: {c['cn']}"]
    intake += [f"Claimant: {c['claimant']}", kv(L("item"), c["item_ph"]),
               f"{L('filed')}: {c['filed']}", f"Pages: {c['pages']}"]
    sec = f"{r.rint(2, 40)}({r.pick(['a', 'b', 'c', 'd'])})"
    reg = ["[REGULATION EXCERPT]",
           r.pick([f"Sec. {sec}: a request of this kind must be filed no later than {c['deadline']} to be considered",
                   f"Sec. {sec}: the last day to file is {c['deadline']} under this rule"]),
           r.pick([f"Payment may not exceed {m(c['cap'])} per claimant",
                   f"Maximum payable under this section is {m(c['cap'])} for the claimant"])]
    ex = ["[EXAMINER WORKSHEET]", kv(L("cov"), c["cov_ph"]), kv(L("doc"), c["doc_ph"]),
          f"{L('claimed')}: {m(c['claimed'])}",
          f"{L('settle')}: {settle_text(c, m)}", r.pick(NOTES)]
    ex = [ex[0]] + r.shuffle(ex[1:])
    pr = ["[PRECEDENT DIGEST]", "Awards in decisions of the same kind:"]
    for d, a in prec_lines(r, c, m):
        pr.append(f"{d}, award {a}")
    docs = [reg, ex, pr]
    if r.u() % 2 == 0:
        tr = ["[TRANSMITTAL]", f"From the {c['agency']} to hearing officer {c['officer']}",
              f"Date of loss: {c['loss']}; hearing set for {c['hearing']}",
              f"{c['exhibits']} exhibits enclosed"]
        docs.append(tr)
    docs = r.shuffle(docs)
    docs = [intake] + docs
    return "\n\n".join("\n".join(d) for d in docs)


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
            text += " "
            key = " ".join((text + str(k)).lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t593-{n:02d}", "sample_no": 593,
               "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
