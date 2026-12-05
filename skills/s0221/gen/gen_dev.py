import argparse
import hashlib
import json


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def r(self, k):
        if k <= 1:
            return 0
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).hexdigest()
        self.c += 1
        return int(h[:12], 16) % k

    def pick(self, seq):
        return seq[self.r(len(seq))]


CUES = {
    "cutoff_error": ["cutoff", "recorded in the wrong period"],
    "unrecorded_item": ["unrecorded", "not recorded"],
    "misclassification": ["misclassified", "reclass"],
    "valuation_error": ["valuation", "write-down", "impairment"],
    "no_cause_noted": ["agreed to support", "no cause noted", "no exception"],
}
FOUR = ["cutoff_error", "unrecorded_item", "misclassification", "valuation_error"]

GENERIC = ["{cue}", "{cue} per testing", "see tickmark: {cue}", "auditor note: {cue}",
           "difference due to {cue}", "{cue} on sample items"]
GENERIC_NC = ["{cue}", "{cue} per testing", "see tickmark: {cue}", "auditor note: {cue}",
              "{cue} on sample items"]

ACCOUNTS = [
    ("Cash", "C"), ("Accounts Receivable", "D"), ("Inventory", "E"),
    ("Prepaid Insurance", "G"), ("Fixed Assets", "H"), ("Accounts Payable", "K"),
    ("Accrued Liabilities", "L"), ("Notes Payable", "M"), ("Revenue", "R"),
    ("Deferred Revenue", "N"), ("Payroll Expense", "P"),
    ("Allowance for Doubtful Accounts", "F"), ("Customer deposits", "J"),
    ("Sales tax payable", "S"), ("Prepaid expenses", "B"), ("Intangible assets", "T"),
]

FIRST = ["Harbor", "Maple Ridge", "Cedar Point", "Bluewater", "Northgate", "Summit Hill",
         "Larkspur", "Ironwood", "Quarry Bend", "Tidewell", "Fernbrook", "Redstone"]
SECOND = ["Supply", "Logistics", "Foods", "Components", "Textiles", "Dental Group", "Marine",
          "Printing", "Builders", "Tools", "Packaging", "Outfitters"]
SUFFIX = ["Co", "Inc", "LLC", "Ltd", "Corp", ""]

MONTHS = [("March", 3, 31), ("June", 6, 30), ("September", 9, 30), ("December", 12, 31)]

MAT_LABELS = ["overall materiality", "materiality", "planning materiality (OM)", "overall materiality (OM)"]
TRIV_LABELS = ["clearly trivial threshold", "trivial threshold", "clearly trivial (CT) threshold",
               "clearly trivial amount"]
HEADERS = [
    ("Ref", "Account", "Per books", "Per audit", "Note"),
    ("W/P ref", "Account name", "Book balance", "Audited balance", "Auditor comment"),
    ("Ref.", "Caption", "GL balance", "Tested balance", "Remarks"),
    ("Ref", "Account", "Bk bal", "Aud bal", "Comment"),
]
PERIOD_LABELS = ["Period end:", "Period ended", "Year end:", "For the period ended"]
INITIALS = ["JM", "KR", "TL", "AP", "DS", "HN"]


def money(v, comma, dollar):
    s = f"{abs(v):,}" if comma else str(abs(v))
    if v < 0:
        return "-" + s
    return ("$" + s) if dollar else s


def make_period(rng):
    name, mnum, day = rng.pick(MONTHS)
    year = 2023 + rng.r(3)
    style = rng.r(4)
    if style == 0:
        return f"{name} {day}, {year}"
    if style == 1:
        return f"{day} {name} {year}"
    if style == 2:
        return f"{year}-{mnum:02d}-{day:02d}"
    return f"{mnum}/{day}/{year}"


def make_note(rng, cause):
    cue = rng.pick(CUES[cause])
    tpl = rng.pick(GENERIC_NC if cause == "no_cause_noted" else GENERIC)
    return tpl.format(cue=cue)


def make_case(seed, n):
    rng = R(seed, n)
    client = (rng.pick(FIRST) + " " + rng.pick(SECOND) + " " + rng.pick(SUFFIX)).strip()
    period = make_period(rng)
    m = rng.pick([25000, 40000, 50000, 75000, 120000, 150000, 250000])
    pct = rng.pick([3, 4, 5])
    t = (m * pct // 100) // 50 * 50
    comma = rng.r(2) == 0
    dollar = rng.r(2) == 0
    k = 3 + rng.r(6)
    pool = list(ACCOUNTS)
    chosen = []
    for _ in range(k):
        chosen.append(pool.pop(rng.r(len(pool))))
    used = set()
    rows = []
    for j, (aname, letter) in enumerate(chosen):
        while True:
            ref = f"{letter}-{1 + rng.r(9)}"
            if ref not in used:
                used.add(ref)
                break
        mode = (n % 6) if j == 0 else rng.r(6)
        if mode == 0:
            d = 0
        elif mode == 1:
            d = 10 * (1 + rng.r(max(1, t // 10 - 1)))
            d = min(d, t - 1)
        elif mode == 2:
            d = t
        elif mode == 3:
            span = (m - t) // 10
            d = t + 10 * (1 + rng.r(span - 1))
        elif mode == 4:
            d = m
        else:
            d = m + 10 * (1 + rng.r(m // 50))
        sign = 1 if rng.r(2) == 0 else -1
        base = (20 + rng.r(900)) * 1000 + 50 * rng.r(20)
        base = max(base, 2 * d + 1000)
        book = base
        if rng.r(12) == 0:
            book = -((5 + rng.r(50)) * 100)
        aud = book + sign * d
        if d == 0:
            cause = "no_cause_noted" if rng.r(10) else rng.pick(FOUR)
        else:
            if j == 0:
                cause = FOUR[n % 4]
            else:
                cause = rng.pick(FOUR) if rng.r(10) else "no_cause_noted"
        rows.append({"ref": ref, "account": aname, "book_balance": book,
                     "audited_balance": aud, "cause": cause})
    rows.sort(key=lambda r: r["ref"])
    notes = [make_note(rng, r["cause"]) for r in rows]
    mat_l = rng.pick(MAT_LABELS)
    tri_l = rng.pick(TRIV_LABELS)
    mS = money(m, comma, dollar)
    tS = money(t, comma, dollar)
    first = rng.r(2) == 0
    layout = n % 3 if rng.r(4) else rng.r(3)
    prep = rng.pick(INITIALS)
    rev = rng.pick(INITIALS)
    if layout == 0:
        hdr = rng.pick(HEADERS)
        pl = rng.pick(PERIOD_LABELS)
        title = (f"{client} - audit workpaper summary" if first
                 else f"Audit workpaper summary prepared for {client}")
        lines = [title, f"Prepared by {prep}; reviewed by {rev}.", f"{pl} {period}"]
        if rng.r(2):
            lines.append(f"Scope: {mat_l} is {mS} and the {tri_l} is {tS} for this engagement.")
        else:
            lines.append(f"Thresholds set at planning: the {tri_l} of {tS}, {mat_l} of {mS}.")
        lines.append("")
        lines.append(" | ".join(hdr))
        for r, nt in zip(rows, notes):
            lines.append(" | ".join([r["ref"], r["account"],
                                     money(r["book_balance"], comma, dollar),
                                     money(r["audited_balance"], comma, dollar), nt]))
        lines.append("")
        lines.append("Differences are to be evaluated against the thresholds above before the report is released.")
        text = "\n".join(lines)
    elif layout == 1:
        if first:
            intro = f"{client} audit workpaper summary. The period ended {period}."
        else:
            intro = f"This summary covers the audit of {client} for the period ended {period}."
        intro += f" We set the {mat_l} at {mS} and the {tri_l} at {tS}."
        sents = []
        for r, nt in zip(rows, notes):
            b = money(r["book_balance"], comma, dollar)
            a = money(r["audited_balance"], comma, dollar)
            tpl = rng.r(3)
            if tpl == 0:
                sents.append(f"Under {r['ref']}, {r['account']}, the client's books carry {b} while testing supports {a}; note: {nt}.")
            elif tpl == 1:
                sents.append(f"For {r['account']} ({r['ref']}) the ledger shows {b} and the audited figure is {a}; the working paper says {nt}.")
            else:
                sents.append(f"{r['ref']} {r['account']} stands at {b} per the books and {a} after audit work, with the comment {nt}.")
        text = intro + " " + " ".join(sents) + " Please draft the findings write-up for the partner."
    else:
        head = [client if first else f"AUDIT FILE MEMO"]
        memo = []
        if first:
            memo.append(client)
            memo.append(f"MEMO to the engagement partner from {prep}")
        else:
            memo.append("MEMO to the engagement partner")
            memo.append(f"Re: audit of {client}, from {prep}")
        memo.append(f"Period end {period}. The {mat_l} is {mS}; the {tri_l} is {tS}.")
        memo.append("Lead schedule and tickmark notes follow.")
        sched = ["SCHEDULE A - balances", "ref | account | per books | per audit"]
        for r in rows:
            sched.append(f"{r['ref']} | {r['account']} | {money(r['book_balance'], comma, dollar)} | {money(r['audited_balance'], comma, dollar)}")
        tick = ["SCHEDULE B - tickmark notes"]
        for r, nt in zip(rows, notes):
            tick.append(f"{r['ref']}: {nt}")
        text = "\n".join(memo) + "\n\n---\n" + "\n".join(sched) + "\n\n---\n" + "\n".join(tick)
    facts = {"client": client, "period_end": period, "materiality": m,
             "trivial_threshold": t, "accounts": rows}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        n = i
        bump = 0
        while True:
            text, facts = make_case(a.seed, n + bump * 1000)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            bump += 1
        row = {"id": f"d-s{a.seed}-t221-{i:02d}", "sample_no": 221,
               "input": text, "facts": facts}
        print(json.dumps(row))


main()
