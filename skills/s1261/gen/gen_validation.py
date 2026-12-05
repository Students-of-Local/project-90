import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1261

NAMES = [
    "Marguerite Vance", "Desmond Achebe", "Priya Raman", "Tobias Lindqvist",
    "Renata Solano", "Kwame Osei", "Ingrid Halvorsen", "Mateo Quintero",
    "Yuki Tanaka", "Fatima Zahra", "Owen Blackwood", "Svetlana Petrov",
    "Diego Marchetti", "Noor Haddad", "Beatrix Lund", "Samuel Okonkwo",
    "Camille Fontaine", "Ravi Chandrasekar", "Elke Vandermeer", "Jonas Bergstrom",
    "Amara Diallo", "Leo Castellano", "Hana Kobayashi", "Viktor Sorensen",
]

BUREAUS = [
    "Meridian Credit Bureau", "Northgate Consumer Data", "Atlas Reporting Group",
    "Pinnacle Risk Data", "Harborline Bureau", "Crestview Credit Reports",
]

PRODUCTS = [
    "revolving line increase", "new card account", "store-card application",
    "overdraft protection line", "purchasing card", "credit-limit review",
]

INITIALS = ["R.K.", "D.M.", "A.P.", "S.L.", "T.N.", "J.O.", "M.V.", "P.C."]

CUES = {
    "strict": ["strict standard", "strict criteria"],
    "standard": ["standard criteria", "standard policy"],
}

HEADERS = [
    "CONSUMER CREDIT REPORT \u2014 {bureau}",
    "{bureau} \u00b7 Consumer Credit File",
    "CREDIT DISCLOSURE \u2014 {bureau}",
    "Account Review Packet \u2014 {bureau}",
    "{bureau} Risk Summary",
    "Lending Pre-Screen Data Sheet ({bureau})",
]

LEADS = [
    "The following record was pulled for a {product} decision.",
    "Summary of the customer file for the pending {product}.",
    "Data compiled for underwriting on a {product} request.",
    "Extract prepared for the {product} review queue.",
]


class Picker:
    def __init__(self, seed, n, salt=0):
        self.key = f"{seed}-{n}-{salt}"
        self.block = 0
        self.buf = b""
        self.pos = 0

    def _byte(self):
        if self.pos >= len(self.buf):
            self.buf = hashlib.sha256(f"{self.key}-{self.block}".encode()).digest()
            self.block += 1
            self.pos = 0
        b = self.buf[self.pos]
        self.pos += 1
        return b

    def choice(self, seq):
        return seq[self._byte() % len(seq)]

    def randint(self, lo, hi):
        return lo + self._byte() % (hi - lo + 1)

    def chance(self, pct):
        return self._byte() % 100 < pct

    def shuffle(self, seq):
        seq = list(seq)
        for k in range(len(seq) - 1, 0, -1):
            j = self._byte() % (k + 1)
            seq[k], seq[j] = seq[j], seq[k]
        return seq


def numstr(x):
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)


def make_date(p):
    y = p.randint(2024, 2026)
    m = p.randint(1, 12)
    d = p.randint(1, 28)
    return f"{y:04d}-{m:02d}-{d:02d}"


def make_ref(p):
    return f"CR-{p.randint(1000, 9999)}-{p.randint(10, 99)}"


def s_name(p, v):
    return p.choice([
        f"Account holder of record: {v}.",
        f"Applicant on this file: {v}.",
        f"Name on the application: {v}.",
        f"Borrower of record \u2014 {v}.",
        f"Customer file opened for {v}.",
    ])


def s_util(p, v):
    val = p.choice([f"{v}%", f"{v} percent"])
    return p.choice([
        f"Revolving credit utilization across open cards is {val} of approved limits.",
        f"Aggregate revolving utilization reported at {val}.",
        f"Card utilization on file stands at {val}.",
        f"Total revolving balances run {val} of available credit.",
    ])


def s_late(p, v):
    return p.choice([
        f"Payments 90 or more days late in the last 24 months: {v}.",
        f"The 24-month ledger shows {v} payments 90+ days past due.",
        f"Within the trailing 24 months, {v} installments went 90 days or more delinquent.",
        f"Ninety-day-plus delinquencies on record (24-month window): {v}.",
    ])


def s_missed(p, v):
    return p.choice([
        f"Missed payments in the last 12 months: {v}.",
        f"{v} payments were missed across the trailing twelve months.",
        f"Twelve-month missed-payment tally: {v}.",
        f"Over the last 12 months the file logs {v} missed payments.",
    ])


def s_hist(p, v):
    return p.choice([
        f"Months of credit history on file: {v}.",
        f"The bureau file reflects {v} months of established history.",
        f"Length of credit history \u2014 {v} months.",
        f"Total seasoned history on file reaches {v} months.",
    ])


def s_derog(p, v):
    return p.choice([
        f"Derogatory public records or collections on file: {v}.",
        f"{v} derogatory marks (public records or collections) appear on the report.",
        f"Public-record and collection items counted: {v}.",
        f"The report carries {v} derogatory public-record or collection entries.",
    ])


def s_standard(p, cue):
    return p.choice([
        f"Underwriting note: this application is decided under the {cue} in force this cycle.",
        f"Decision basis: the {cue} govern approval for this file.",
        f"Reviewer applies the {cue} when scoring this request.",
        f"Per the policy desk, the {cue} apply to the pending decision.",
    ])


def build_input(p, facts, cue):
    meta = {
        "bureau": p.choice(BUREAUS),
        "product": p.choice(PRODUCTS),
        "initials": p.choice(INITIALS),
        "date": make_date(p),
        "ref": make_ref(p),
    }
    sents = [
        s_name(p, facts["customer_name"]),
        s_util(p, numstr(facts["utilization_pct"])),
        s_late(p, facts["late_payments_90d"]),
        s_missed(p, facts["missed_payments_12m"]),
        s_hist(p, facts["months_history"]),
        s_derog(p, facts["derogatory_marks"]),
    ]
    p.shuffle(sents)
    header = p.choice(HEADERS).format(**meta)
    metaline = "Ref {ref} \u00b7 Pulled {date} \u00b7 Product: {product} \u00b7 Reviewer {initials}".format(**meta)
    style = p.choice(["prose", "bullets", "log", "numbered"])
    if style == "prose":
        lead = p.choice(LEADS).format(**meta)
        parts = [header, metaline, lead + " " + " ".join(sents)]
    elif style == "bullets":
        mark = p.choice(["- ", "\u2022 ", "* "])
        parts = [header, metaline] + [mark + s for s in sents]
    elif style == "log":
        tags = ["file", "util", "late", "miss", "hist", "derog"]
        parts = [header, metaline] + [f"[{t}] {s}" for t, s in zip(tags, sents)]
    else:
        parts = [header, metaline] + [f"{i + 1}. {s}" for i, s in enumerate(sents)]
    parts.append(s_standard(p, cue))
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n_rows = args.per_task
    offset = int(hashlib.sha256(seed.encode()).hexdigest(), 16) % len(NAMES)
    seen = set()
    rows = []
    for n in range(n_rows):
        salt = 0
        while True:
            p = Picker(seed, n, salt)
            standard = "strict" if (n % 2 == 0) else "standard"
            cue = p.choice(CUES[standard])
            util = float(p.randint(8, 96))
            if p.chance(40):
                util += 0.5
            facts = {
                "customer_name": NAMES[(n + offset) % len(NAMES)],
                "late_payments_90d": p.randint(0, 4),
                "missed_payments_12m": p.randint(0, 3),
                "utilization_pct": util,
                "months_history": p.randint(6, 360),
                "derogatory_marks": p.randint(0, 3),
                "standard": standard,
            }
            inp = build_input(p, facts, cue)
            norm = " ".join(inp.lower().split())
            if norm in seen:
                salt += 1
                continue
            seen.add(norm)
            rows.append({
                "id": f"v-s1261-{n:02d}",
                "sample_no": SAMPLE_NO,
                "input": inp,
                "facts": facts,
            })
            break
    for row in rows:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
