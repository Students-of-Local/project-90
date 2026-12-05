import argparse
import hashlib
import json
import datetime

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_FULL = ["January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]


class R:
    def __init__(self, seed, n):
        self.k = f"{seed}-{n}"
        self.i = 0
        self.buf = b""

    def byte(self):
        if not self.buf:
            self.buf = hashlib.sha256(f"{self.k}-{self.i}".encode()).digest()
            self.i += 1
        b = self.buf[0]
        self.buf = self.buf[1:]
        return b

    def int(self, k):
        return ((self.byte() << 8) | self.byte()) % k

    def choice(self, lst):
        return lst[self.int(len(lst))]

    def chance(self, p):
        return self.int(100) < p

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.int(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


BIZ_FIRST = ["Harbor", "Pinecrest", "Tallgrass", "Cedar Hollow", "Brightwater", "Larkspur", "Northgate",
             "Summit Ridge", "Copperline", "Willow Bend", "Ironbridge", "Meadowlark", "Stonefield",
             "Redfern", "Lakeview", "Fairmont", "Alder Creek", "Quarry Hill"]
BIZ_NOUN = ["Supply", "Hauling", "Dental", "Dairy", "Machine", "Freight", "Roofing", "Orchards", "Print",
            "Clinic", "Textile", "Plumbing", "Bakery", "Logistics"]
BIZ_SUFFIX = ["Co", "LLC", "Inc", "Partners", "Ltd", "Group", "Associates"]
P_FIRST = ["Marisol", "Orrin", "Dana", "Tobias", "Imani", "Cyrus", "Nadia", "Wendell", "Priya", "Leopold",
           "Greta", "Anselm"]
P_LAST = ["Quade", "Whitlock", "Okafor", "Brandt", "Velasco", "Hartmann", "Lindqvist", "Mbeki", "Takahashi",
          "Fenwick", "Dubois", "Castellan"]
AGENCIES = ["Lakeshore Board", "State Fund", "Valley Agency", "Metro Compensation Board", "County Review Panel",
            "Department of Revenue", "Harbor Authority", "Regional Claims Office", "Housing Trust",
            "Transit Authority"]
REPORTERS = ["Adj. Dec.", "Bd. Dec.", "Admin. Rep."]

NATURE_B = ["loss of stock in a warehouse flood", "a wage-replacement supplement",
            "equipment damage during a state road project", "reimbursement of medical transport costs",
            "a lapsed disability benefit", "crop loss after a canal breach"]
NATURE_S = ["a disputed benefit overpayment", "a contested equipment-damage dispute",
            "a wage-supplement dispute", "a contested reimbursement dispute", "a crop-loss dispute"]

DEADLINES = [
    ("days from the incident to filing", "incident", "filing"),
    ("days from the notice of denial to appeal", "notice of denial", "appeal"),
    ("days from the date of injury to notice", "date of injury", "notice"),
    ("days from service of the determination to hearing request", "service", "hearing request"),
]
MIN_M = ["supporting documents", "witness statements", "signed affidavits", "months of payment records",
         "inspection reports", "itemized invoices"]
MAX_M = ["prior claims by this claimant", "prior continuances", "earlier settlement offers", "open appeals",
         "late-payment notices"]
KINDS = ["deadline_days", "minimum_count", "maximum_count"]

HOLD = {"allowed": ["claim allowed", "benefits awarded"], "denied": ["claim denied", "benefits denied"]}
COMP_SHORT = {"same_facts": ["same material facts", "on all fours"],
              "distinguishable": ["distinguishable", "different material facts"]}
COMP_SENT = {
    "same material facts": "staff counsel notes the precedent has the same material facts as this file",
    "on all fours": "staff counsel notes the precedent is on all fours with this file",
    "distinguishable": "staff counsel notes the precedent is distinguishable",
    "different material facts": "staff counsel notes the precedent turned on different material facts",
}


def dfmt(d, full):
    return f"{d.day} {(MONTHS_FULL if full else MONTHS)[d.month - 1]} {d.year}"


def money(n, comma, dollar):
    s = f"{n:,}" if comma else str(n)
    return "$" + s if dollar else s + " dollars"


def make_cit(r):
    t = r.int(4)
    if t == 0:
        return f"Adj. Code {10 + r.int(10)}-{100 + r.int(400)}({'abcd'[r.int(4)]})"
    if t == 1:
        return f"Reg. {2 + r.int(480)}.{1 + r.int(30)}"
    if t == 2:
        return f"Policy Manual {1 + r.int(12)}.{1 + r.int(9)}"
    return f"Admin. Rule {3 + r.int(40)}-{1 + r.int(90)}"


def rule_text(kind, limit, v):
    if kind == "deadline_days":
        return [f"must be filed within {limit} days",
                f"barred more than {limit} days after the triggering event"][v]
    if kind == "minimum_count":
        return [f"at least {limit}", f"a minimum of {limit}"][v]
    return [f"no more than {limit}", f"may not exceed {limit}"][v]


def make_record(r, kind, limit, met, edge):
    if kind == "deadline_days":
        if met:
            return limit if edge else limit - 1 - r.int(limit // 2)
        return limit + 1 if edge else limit + 1 + r.int(max(2, limit // 3))
    if kind == "minimum_count":
        if met:
            return limit if edge else limit + 1 + r.int(3)
        return limit - 1 if edge else r.int(limit)
    if met:
        return limit if edge else r.int(limit)
    return limit + 1 if edge else limit + 1 + r.int(3)


def filedesc(c, q):
    if q["kind"] == "deadline_days":
        d1 = c["base"] + datetime.timedelta(days=q["off"])
        d2 = d1 + datetime.timedelta(days=q["record"])
        return (f"{q['s_lab']} {dfmt(d1, c['full'])}, {q['e_lab']} {dfmt(d2, c['full'])}: "
                f"{q['record']} days elapsed")
    v = q["fv"]
    rec = q["record"]
    return [f"{rec} found", f"{rec} counted", f"qty {rec}", f"{rec} located in the file"][v]


def header(c, title):
    s = c["style"]
    if s == 0:
        return f"{c['claimant']} - {title}, file {c['num']}"
    if s == 1:
        return f"{c['num']} - {title} for {c['claimant']}"
    return f"{title}. File {c['num']}, claimant {c['claimant']}"


def prec_sentence(c, p):
    return (f"{p['citation']} - disposition: {p['hphr']}; {COMP_SENT[p['cphr']]}.")


def layout_a(c):
    r = c["r"]
    lines = [header(c, c["titleA"])]
    segs = [
        f"Matter: {c['mphr']} concerning {c['nature']}",
        f"{c['amt_lab'].capitalize()}: {c['amt_s']}",
        f"{c['cap_lab'].capitalize()}: {c['cap_s']}",
        f"Floor policy: {c['notless']} {c['pct_s']} of the {c['cap_lab']} ({c['scope']})",
        f"Consent: {c['cons']}",
        f"Intake logged {dfmt(c['intake'], c['full'])} ({c['pages']} pages)",
    ]
    segs = r.shuffle(segs)
    for i in range(0, len(segs), 2):
        lines.append(" | ".join(segs[i:i + 2]))
    lines.append("")
    cols = r.shuffle(["measure", "rule", "file"])
    names = {"measure": "Measure", "rule": "Rule text", "file": "File value"}
    lines.append("Tests - Citation | " + " | ".join(names[x] for x in cols))
    for q in c["reqs"]:
        vals = {"measure": q["measure"], "rule": rule_text(q["kind"], q["limit"], q["rv"]),
                "file": filedesc(c, q)}
        lines.append(f"{q['citation']} | " + " | ".join(vals[x] for x in cols))
    lines.append("")
    swap = r.chance(50)
    if swap:
        lines.append("Precedents cited - Citation | Counsel comparison | Disposition")
    else:
        lines.append("Precedents cited - Citation | Disposition | Counsel comparison")
    for p in c["precs"]:
        if swap:
            lines.append(f"{p['citation']} | {p['cphr']} | {p['hphr']}")
        else:
            lines.append(f"{p['citation']} | {p['hphr']} | {p['cphr']}")
    if c["ask"]:
        lines.append("")
        lines.append(c["ask"])
    return "\n".join(lines)


def layout_b(c):
    s = c["style"]
    art, mphr, claimant, num, nature = c["art"], c["mphr"], c["claimant"], c["num"], c["nature"]
    if s == 0:
        p1 = f"{claimant} is the claimant in file {num}, {art} {mphr} arising from {nature}."
    elif s == 1:
        p1 = f"{num} is {art} {mphr} brought by {claimant}, arising from {nature}."
    else:
        p1 = (f"The file before the reviewing officer, no. {num}, is {art} {mphr} by {claimant}, "
              f"arising from {nature}.")
    p1 += f" It was logged on {dfmt(c['intake'], c['full'])} and runs {c['pages']} pages."
    p2 = (f"The {c['amt_lab']} is {c['amt_s']}. The governing provision sets the {c['cap_lab']} at "
          f"{c['cap_s']}. Settlement floor policy: a compromise payment must be {c['notless']} "
          f"{c['pct_s']} of the {c['cap_lab']} ({c['scope']}).")
    p2 += f" On consent, the folder shows {c['cons']}."
    paras = [p1, p2]
    sents = []
    for q in c["reqs"]:
        rt = rule_text(q["kind"], q["limit"], q["rv"])
        fd = filedesc(c, q)
        if q["pv"] == 0:
            sents.append(f"Under {q['citation']}, the test is {q['measure']}; the rule text reads: {rt}. "
                         f"The file shows {fd}.")
        else:
            sents.append(f"{q['citation']} applies to {q['measure']}, and it provides {rt}. "
                         f"Staff measured the file as follows: {fd}.")
    paras.append(" ".join(sents))
    ps = [prec_sentence(c, p) for p in c["precs"]]
    paras.append("Precedents cited. " + " ".join(ps))
    if c["ask"]:
        paras.append(c["ask"])
    return "\n\n".join(paras)


def layout_c(c):
    r = c["r"]
    out = [header(c, c["titleC"]), ""]
    out.append("=== Document 1: Intake sheet ===")
    items = [
        f"Matter: {c['mphr']} concerning {c['nature']}.",
        f"{c['amt_lab'].capitalize()}: {c['amt_s']}.",
        f"Logged {dfmt(c['intake'], c['full'])}; {c['pages']} pages in the folder.",
    ]
    out.extend(r.shuffle(items))
    out.append("")
    out.append("=== Document 2: Governing provisions (excerpts) ===")
    for q in c["reqs"]:
        out.append(f"{q['citation']} ({q['measure']}): {rule_text(q['kind'], q['limit'], q['rv'])}.")
    out.append(f"Payment ceiling - {c['cap_lab']}: {c['cap_s']}.")
    out.append(f"Settlement floor policy: a compromise payment must be {c['notless']} {c['pct_s']} of the "
               f"{c['cap_lab']} ({c['scope']}).")
    out.append("")
    out.append("=== Document 3: Staff file-count memo ===")
    for q in c["reqs"]:
        out.append(f"Re {q['citation']}: {filedesc(c, q)}.")
    out.append("")
    out.append("=== Document 4: Precedent notes ===")
    for p in c["precs"]:
        out.append(prec_sentence(c, p))
    out.append("")
    out.append("=== Document 5: Consent note ===")
    out.append(f"Records clerk reports: {c['cons']}.")
    if c["ask"]:
        out.append("")
        out.append(c["ask"])
    return "\n".join(out)


def build(seed, n):
    r = R(seed, n)
    matter = "benefit_claim" if n % 2 == 0 else "compromise_settlement"
    mode = ((n // 2) + seed) % 5
    layout = (n + seed) % 3
    style = r.int(3)
    comma_amt = r.chance(50)
    comma_cap = r.chance(50)
    dollar = r.chance(60)
    full = r.chance(50)
    pct_word = r.chance(40)

    if r.chance(60):
        claimant = f"{r.choice(BIZ_FIRST)} {r.choice(BIZ_NOUN)} {r.choice(BIZ_SUFFIX)}"
    else:
        claimant = f"{r.choice(P_FIRST)} {r.choice(P_LAST)}"
    pre = r.choice(["CL", "CLM", "BEN", "FILE"] if matter == "benefit_claim" else ["SET", "CS", "CMP", "FILE"])
    num = f"{pre}-{2025 + r.int(2)}-{seed}{n:02d}{r.int(100):02d}"

    cap = r.choice([5000, 7500, 10000, 12000, 15000, 18500, 25000, 31200, 40000, 45000, 60000, 75000,
                    85000, 120000])
    pct = r.choice([50, 55, 60, 65, 70, 72, 75, 80, 85])
    floor = cap * pct // 100
    if matter == "benefit_claim":
        if mode == 0:
            amt = cap + 100 * (1 + r.int(60))
        elif mode == 1:
            amt = cap
        elif mode == 2:
            amt = max(500, (cap * (40 + r.int(55)) // 100) // 50 * 50)
        elif mode == 3:
            amt = cap - 100 * (1 + r.int(5))
        else:
            amt = cap + 1 + r.int(900)
    else:
        if mode == 0:
            amt = floor - 100 if r.chance(40) else (floor * (50 + r.int(45)) // 100) // 10 * 10
        elif mode == 1:
            amt = floor
        elif mode == 2:
            amt = floor + max(50, ((cap - floor) * (20 + r.int(61)) // 100) // 50 * 50)
        elif mode == 3:
            amt = cap
        else:
            amt = cap + 100 * (1 + r.int(30))

    consent = "yes" if r.chance(50 if matter == "benefit_claim" else 60) else "no"
    mphr = r.choice(["claim for benefits", "request for award"] if matter == "benefit_claim"
                    else ["proposed compromise settlement", "offer in compromise"])
    art = "an" if mphr.startswith("offer") else "a"
    cons = r.choice(["signed consent on file", "consent signed"] if consent == "yes"
                    else ["consent not on file", "no signed consent"])
    if cons == "no signed consent":
        cons = "no signed consent from the claimant"
    nature = r.choice(NATURE_B if matter == "benefit_claim" else NATURE_S)
    amt_lab = r.choice(["amount claimed", "requested award", "amt. claimed"] if matter == "benefit_claim"
                       else ["proposed payment", "compromise payment offered", "amt. offered"])
    cap_lab = r.choice(["award cap", "maximum payable", "statutory ceiling", "payment limit"])
    scope = "compromises only, not used for benefit awards" if matter == "benefit_claim" \
        else "applies to this file"

    # requirements
    nreq = 2 + r.int(3)
    ks = [KINDS[(n + seed) % 3]] + [r.choice(KINDS) for _ in range(nreq - 1)]
    allmet = r.chance(40)
    used_c, used_m = set(), set()
    reqs = []
    for k in ks:
        cit = make_cit(r)
        while cit in used_c:
            cit = make_cit(r)
        used_c.add(cit)
        s_lab = e_lab = ""
        if k == "deadline_days":
            m = r.choice(DEADLINES)
            while m[0] in used_m:
                m = r.choice(DEADLINES)
            measure, s_lab, e_lab = m
            limit = r.choice([30, 45, 60, 90, 120, 180, 365])
        else:
            pool = MIN_M if k == "minimum_count" else MAX_M
            measure = r.choice(pool)
            while measure in used_m:
                measure = r.choice(pool)
            limit = 1 + r.int(6) if k == "minimum_count" else 1 + r.int(4)
        used_m.add(measure)
        met = True if allmet else r.chance(65)
        edge = r.chance(30)
        record = make_record(r, k, limit, met, edge)
        reqs.append({"citation": cit, "measure": measure, "kind": k, "limit": limit, "record": record,
                     "s_lab": s_lab, "e_lab": e_lab, "off": r.int(120), "rv": r.int(2),
                     "fv": r.int(4), "pv": r.int(2)})

    # precedents
    nprec = 1 + r.int(2)
    precs = []
    used_s = set()
    for _ in range(nprec):
        sur = r.choice(P_LAST)
        while sur in used_s:
            sur = r.choice(P_LAST)
        used_s.add(sur)
        cit = f"{sur} v. {r.choice(AGENCIES)}, {1 + r.int(30)} {r.choice(REPORTERS)} {1 + r.int(400)}"
        holding = r.choice(["allowed", "denied"])
        comp = r.choice(["same_facts", "distinguishable"])
        precs.append({"citation": cit, "holding": holding, "comparison": comp,
                      "hphr": r.choice(HOLD[holding]), "cphr": r.choice(COMP_SHORT[comp])})

    base = datetime.date(2024, 1, 1) + datetime.timedelta(days=r.int(500))
    c = {
        "r": r, "style": style, "claimant": claimant, "num": num, "mphr": mphr, "art": art,
        "cons": cons, "nature": nature, "amt_lab": amt_lab, "cap_lab": cap_lab, "scope": scope,
        "amt_s": money(amt, comma_amt, dollar), "cap_s": money(cap, comma_cap, dollar),
        "pct_s": f"{pct} percent" if pct_word else f"{pct}%",
        "notless": r.choice(["not less than", "no lower than"]),
        "full": full, "base": base, "intake": base + datetime.timedelta(days=300 + r.int(60)),
        "pages": 12 + r.int(80), "reqs": reqs, "precs": precs,
        "titleA": r.choice(["Claim file review register", "Adjudication review register"]),
        "titleC": r.choice(["Claim file review packet", "Hearing officer review packet"]),
        "ask": r.choice(["Prepare the recommendation for the presiding officer.",
                         "Staff recommendation is due before the hearing calendar closes.", ""]),
    }
    text = [layout_a, layout_b, layout_c][layout](c)

    facts = {
        "claim_number": num,
        "claimant": claimant,
        "matter_type": matter,
        "amount_at_issue": amt,
        "award_cap": cap,
        "floor_percent": pct,
        "consent_on_file": consent,
        "requirements": [{"citation": q["citation"], "measure": q["measure"], "kind": q["kind"],
                          "limit": q["limit"], "record": q["record"]} for q in reqs],
        "precedents": [{"citation": p["citation"], "holding": p["holding"], "comparison": p["comparison"]}
                       for p in precs],
    }
    return {"id": f"d-s{seed}-t593-{n:02d}", "sample_no": 593, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
