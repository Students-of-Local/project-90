import argparse
import hashlib
import json

TITLES = [
    "Harlow Code Annotated",
    "Varen Consolidated Laws Annotated",
    "Ketta Legal Reference Digest",
    "Ostrava Title and Insurance Handbook",
    "Brannock Practice Reporter",
    "Dellmar Real Property Compendium",
    "Quillan Abstractors' Manual",
    "Tessaly Law Summaries",
]
JURIS = [
    "State of Varen", "Province of Ketta", "Commonwealth of Dellmar",
    "County of Ashby", "Territory of Oriel", "State of Quillan",
    "Province of Tessaly", "State of Brannock",
]
KINDS = ["statute", "case_law", "policy_clause"]
KP = {
    "statute": ["statute", "code section", "statutory section"],
    "case_law": ["case holding", "reported case", "court holding"],
    "policy_clause": ["policy clause", "coverage clause", "clause of the insured's policy"],
}
TOPICS = {
    "statute": [
        "before terminating a month-to-month tenancy",
        "before a lender records a notice of default",
        "before a utility disconnects residential service",
        "before a contractor files a mechanic's lien",
        "before a county sells a parcel for unpaid taxes",
        "before an employer closes a plant",
    ],
    "case_law": [
        "before an insurer denies a claim",
        "before a grantor revokes a recorded easement",
        "before a lessor re-enters leased premises",
        "before a trustee sells pledged property",
        "before a lender accelerates a mortgage note",
    ],
    "policy_clause": [
        "before the insured files a proof of loss",
        "before the insured starts repairs after a fire loss",
        "before the insured reports a stolen vehicle",
        "before the insured cancels a rider",
        "before the insured sues on a water damage loss",
    ],
}
CASE_A = ["Dunmore", "Alcott", "Pryce", "Vantongeren", "Marlowe", "Haskett", "Ibarra", "Quenby", "Sutter", "Lindqvist"]
CASE_B = ["Ostrava Mutual", "Harlow Savings Bank", "Kettering Title Company",
          "Brannock Utilities", "Oriel Casualty", "Ashby Trust", "Dellmar Fire Insurance"]
MATTERS = [
    "transfer of a commercial parcel on Alder Lane",
    "refinancing of a residential lot near Pell Creek",
    "a lapsed fire-loss claim on a warehouse",
    "a month-to-month rental of a duplex on Marsh Road",
    "release of a recorded lien on a farm parcel",
    "sale of a vacant lot for unpaid taxes",
    "a water damage loss at a retail unit",
]
PENS = [0, 500, 1000, 2500, 5000, 7500, 10000, 12500, 25000, 50000, 100000, 250000]
NOTICES = [7, 10, 14, 15, 20, 30, 45, 60, 90]
PW = ["maximum penalty", "penalty limit", "penalty cap", "fine ceiling"]
YES = [
    "This provision applies to the matter under examination.",
    "This provision governs the matter under examination.",
    "The provision covers the matter under examination.",
]
NO = [
    "This provision does not apply to the matter under examination.",
    "The matter under examination is excluded from this provision.",
    "This provision is inapplicable to the matter under examination.",
]
YES_S = ["applies to the matter", "governs the matter", "covers the matter"]
NO_S = ["does not apply", "excluded", "inapplicable"]
FILLER = [
    "Verified against the bound volume.",
    "Page flagged for the proof file.",
    "Copy kept for ready reference.",
    "Text checked twice by the searcher.",
    "Pulled for the examination packet.",
]


class S:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def r(self, k):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.i}".encode()).digest()
        self.i += 1
        return int.from_bytes(d[:8], "big") % k

    def pick(self, lst):
        return lst[self.r(len(lst))]


def money(v, comma):
    if v >= 1000 and comma:
        return "$" + f"{v:,}"
    return "$" + str(v)


def make_cit(s, kind):
    if kind == "statute":
        a = 1 + s.r(60)
        if s.r(2):
            return f"Sec. {a}.{1 + s.r(40)}"
        return f"Sec. {a}-{100 + s.r(900)}"
    if kind == "case_law":
        return f"{s.pick(CASE_A)} v. {s.pick(CASE_B)}"
    if s.r(2):
        return f"Clause {1 + s.r(20)}.{1 + s.r(9)}"
    return f"Clause {s.pick(['A', 'B', 'C', 'D', 'E'])}-{1 + s.r(30)}"


def sentence(p, t):
    d = dict(cit=p["citation"], kp=p["_kp"], juris=p["jurisdiction"], yv=p["_yv"],
             YV=p["_yv"].capitalize(), yr=p["effective_year"], nd=p["notice_days"],
             topic=p["_topic"], pw=p["_pw"], PW=p["_pw"].capitalize(), pen=p["_pen"])
    T = [
        "{cit} is a {kp}; jurisdiction {juris}, {yv} {yr}. It calls for {nd} days' notice {topic}, with a {pw} of {pen}.",
        "Under {juris}, {cit} ({kp}, {yv} {yr}) sets {nd} days of notice {topic}; the {pw} is {pen}.",
        "{cit} ({juris}; {kp}). {YV} {yr}. Notice period: {nd} days {topic}. {PW}: {pen}.",
        "The {kp} {cit} from {juris} ({yv} {yr}) states a {pw} of {pen} and requires {nd} days' notice {topic}.",
    ]
    return T[t].format(**d)


def make(seed, n):
    s = S(seed, n)
    title = s.pick(TITLES)
    ed = 2012 + s.r(13)
    matter = s.pick(MATTERS)
    nprov = 1 + s.r(4)
    base = s.r(3)
    first_apply = s.r(2)
    provs = []
    used = set()
    for j in range(nprov):
        kind = KINDS[(base + j) % 3]
        cit = make_cit(s, kind)
        tries = 0
        while cit in used and tries < 50:
            cit = make_cit(s, kind)
            tries += 1
        if cit in used:
            cit = cit + "(" + chr(97 + j) + ")"
        used.add(cit)
        juris = s.pick(JURIS)
        eff = 1985 + s.r(ed - 1985 + 1)
        pen = s.pick(PENS)
        nd = s.pick(NOTICES)
        comma = s.r(2)
        applies = "yes" if ((first_apply + j * (1 + s.r(2))) % 2 == 0) else "no"
        if j == 0:
            applies = "yes" if first_apply == 0 else "no"
        p = {
            "citation": cit, "kind": kind, "jurisdiction": juris,
            "effective_year": eff, "penalty_amount": pen, "notice_days": nd,
            "applies": applies,
            "_kp": s.pick(KP[kind]), "_topic": s.pick(TOPICS[kind]),
            "_pw": s.pick(PW), "_pen": money(pen, comma),
            "_yv": "decided" if kind == "case_law" else s.pick(["effective", "in force from", "enacted"]) if kind == "statute" else "effective",
            "_t": s.r(4), "_ai": s.r(3), "_pg": 40 + s.r(860), "_f": s.pick(FILLER),
        }
        provs.append(p)

    def app(p):
        return (YES if p["applies"] == "yes" else NO)[p["_ai"]]

    def app_s(p):
        return (YES_S if p["applies"] == "yes" else NO_S)[p["_ai"]]

    layout = (n + seed) % 3
    if layout == 0:
        if s.r(2):
            head = f"{title} ({ed} edition) is the reference book for this abstract. Matter under examination: {matter}."
        else:
            head = f"Abstract prepared from the {title}, {ed} edition, for the file on {matter}."
        paras = [head]
        for p in provs:
            paras.append(sentence(p, p["_t"]) + " " + app(p) + (" " + p["_f"] if p["_ai"] == 0 else ""))
        paras.append("Prepared as ready reference for the examination file.")
        text = "\n\n".join(paras)
    elif layout == 1:
        if s.r(2):
            lines = [f"Abstract register extract, source: {title}, ed. {ed}"]
        else:
            lines = [f"{title} - {ed} edition - register extract"]
        lines.append(f"Matter under examination: {matter}")
        yh = s.pick(["Eff. year", "In force"])
        ph = s.pick(["Max penalty", "Penalty cap"])
        order = s.r(2)
        cols_a = [("Pg", lambda p: str(p["_pg"])), ("Citation", lambda p: p["citation"]),
                  ("Authority", lambda p: p["_kp"]), ("Jurisdiction", lambda p: p["jurisdiction"]),
                  (yh, lambda p: str(p["effective_year"])), ("Notice", lambda p: f"{p['notice_days']} days"),
                  (ph, lambda p: p["_pen"]), ("Synopsis", lambda p: "notice " + p["_topic"]),
                  ("Examiner note", app_s)]
        idx = [0, 1, 2, 3, 4, 5, 6, 7, 8] if order == 0 else [1, 3, 2, 4, 6, 5, 8, 7, 0]
        cols = [cols_a[i] for i in idx]
        lines.append(" | ".join(c[0] for c in cols))
        for p in provs:
            lines.append(" | ".join(c[1](p) for c in cols))
        lines.append("Register compiled for ready reference.")
        text = "\n".join(lines)
    else:
        parts = [f"MEMO\nTo: Examiner on duty\nRe: {matter}\nSource volume: {title}, {ed} edition.\nThe following slips were pulled for the file."]
        for j, p in enumerate(provs):
            parts.append(f"[Slip {j + 1}] " + sentence(p, p["_t"]) + "\n" + app(p) + " " + p["_f"])
        text = "\n\n".join(parts)

    facts = {
        "reference": {"source_title": title, "edition_year": ed},
        "provisions": [{k: v for k, v in p.items() if not k.startswith("_")} for p in provs],
    }
    return {"id": f"d-s{seed}-t599-{n:02d}", "sample_no": 599, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = make(a.seed, n)
        k = 0
        while " ".join(row["input"].lower().split()) in seen and k < 20:
            k += 1
            row = make(a.seed, n + 1000 * k)
            row["id"] = f"d-s{a.seed}-t599-{n:02d}"
        seen.add(" ".join(row["input"].lower().split()))
        print(json.dumps(row))


if __name__ == "__main__":
    main()
