import argparse
import datetime
import hashlib
import json

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
FIRST = ["Dorn", "Mara", "Teo", "Lena", "Ivo", "Sana", "Kell", "Orin", "Petra", "Joss", "Nadia", "Bram",
         "Yara", "Cato", "Elin", "Hugo", "Reva", "Tomas", "Ilsa", "Davin", "Mirel", "Anders", "Zofia", "Perrin"]
LAST = ["Fielding", "Okafor", "Lindqvist", "Marsh", "Varga", "Tolliver", "Brandt", "Quill", "Ashby", "Navarro",
        "Kessler", "Odell", "Rask", "Whitlock", "Draper", "Sundaram", "Penhale", "Mercer", "Halloran", "Voss",
        "Ellery", "Castellan", "Thorne", "Abara"]
CTYPES = ["Medical Reimbursement", "Travel Expense Reimbursement", "Property Damage", "Lost Wages",
          "Equipment Replacement", "Relocation Assistance", "Funeral Expense", "Tuition Assistance",
          "Storm Damage", "Vehicle Repair"]
KEYFMT = ["{} Eligibility", "{} Documentation Standard", "Allowable {}", "{} Coverage Test"]
RPFX = ["Rule", "Section", "Policy", "Reg"]
CPFX = ["CLM", "HRG", "ADJ", "BEN"]
OFFICES = ["Northfield Benefits Hearing Office", "Ridgemont Claims Tribunal", "Lakeshore Appeals Bureau",
           "Eastgate Adjudication Unit", "Marlow County Review Board", "Hollis Valley Claims Office"]
VENDORS = ["Calder Supply Co.", "Pinewood Services", "Harlan Repair Works", "Alder Pharmacy", "Brightwater Clinic",
           "Tamsin Logistics", "Oakline Hardware", "Redfern Transit", "Gable & Sons", "Summit Care Group"]
EXAMINERS = ["R. Imani", "T. Calloway", "S. Petrov", "L. Hartigan", "M. Quiroz", "A. Lindgren"]
MISSING = ["pharmacy statement", "signed employer letter", "repair estimate", "payment confirmation", "itemized invoice"]

ELIG_CUES = {"eligible": ["eligible", "qualifies", "meets the criteria"],
             "ineligible": ["ineligible", "does not qualify", "excluded"]}
ELIG_PRED = {"eligible": "is eligible", "qualifies": "qualifies", "meets the criteria": "meets the criteria",
             "ineligible": "is ineligible", "does not qualify": "does not qualify", "excluded": "is excluded"}
EV_CUES = {"complete": ["all documents received", "file complete"],
           "incomplete": ["documents missing", "file incomplete"]}

COMBOS = [(e, s, d) for e in ("eligible", "ineligible") for s in ("complete", "incomplete")
          for d in ("above", "at", "below")]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self):
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        self.k += 1
        return int(h[:12], 16)

    def rng(self, a, b):
        return a + self.u() % (b - a + 1)

    def pick(self, lst):
        return lst[self.u() % len(lst)]

    def flag(self):
        return self.u() % 2 == 0


def money(n, comma, dollar):
    s = f"{n:,}" if (comma and n >= 1000) else str(n)
    return "$" + s if dollar else s


def fd(d, f):
    if f == 0:
        return d.isoformat()
    if f == 1:
        return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"
    return f"{d.day:02d} {MONTHS[d.month - 1][:3]} {d.year}"


def split(r, total, k):
    cuts = set()
    while len(cuts) < k - 1:
        cuts.add(5 * r.rng(1, total // 5 - 1))
    cuts = sorted(cuts)
    pts = [0] + cuts + [total]
    return [pts[j + 1] - pts[j] for j in range(k)]


def build(seed, i, per):
    g = seed * per + i
    r = R(seed, g)
    elig, status, dpos = COMBOS[g % 12]
    layout = (g % 3 + g // 3) % 3
    comma = r.flag()
    dollar = r.flag()
    datef = r.rng(0, 2)
    li = r.rng(0, 2)
    name_first = r.flag()
    swap = r.flag()
    pct_word = r.flag()

    name = r.pick(FIRST) + " " + r.pick(LAST)
    ctype = r.pick(CTYPES)
    cid = f"{r.pick(CPFX)}-{r.rng(1000, 99999)}"
    rid = f"{r.pick(RPFX)} {r.rng(1, 15)}.{r.rng(1, 9)}"
    if r.flag():
        rid += "(" + r.pick(list("abcdef")) + ")"
    rkey = r.pick(KEYFMT).format(ctype)
    mn = 500 + 50 * r.rng(0, 90)
    if dpos == "above":
        docs = mn + 5 * r.rng(2, 200)
    elif dpos == "at":
        docs = mn
    else:
        docs = mn - 5 * r.rng(2, 40)
    claimed = docs + 5 * r.rng(0, 300)
    bk = r.rng(0, 2)
    if bk == 0:
        base, note = docs, "the verified receipts total"
    elif bk == 1:
        base, note = claimed, "the amount originally claimed"
    else:
        base, note = docs - 5 * r.rng(1, 20), "the figure net of items the examiner disallowed"
    pct = 5 * r.rng(5, 19)
    ecue = r.pick(ELIG_CUES[elig])
    pred = ELIG_PRED[ecue]
    vcue = r.pick(EV_CUES[status])

    office = r.pick(OFFICES)
    examiner = r.pick(EXAMINERS)
    docket = f"{r.rng(20, 26)}-{r.rng(100, 9999)}"
    pages = r.rng(6, 48)
    d0 = datetime.date(2023, 1, 1) + datetime.timedelta(days=r.rng(0, 700))
    d1 = d0 + datetime.timedelta(days=r.rng(5, 40))
    d2 = d1 + datetime.timedelta(days=r.rng(3, 30))
    d3 = d2 + datetime.timedelta(days=r.rng(2, 20))
    D0, D1, D2, D3 = fd(d0, datef), fd(d1, datef), fd(d2, datef), fd(d3, datef)

    claimed_s = money(claimed, comma, dollar)
    docs_s = money(docs, comma, dollar)
    mn_s = money(mn, comma, dollar)
    base_s = money(base, comma, dollar)
    pct_s = f"{pct} percent" if pct_word else f"{pct}%"

    parts = split(r, docs, r.rng(2, 5))
    rc = []
    for p in parts:
        rc.append((f"R-{r.rng(100, 999)}", fd(d0 + datetime.timedelta(days=r.rng(0, 30)), datef),
                   r.pick(VENDORS), p))
    missing = r.pick(MISSING)

    ev_variants = [f"Intake status as of {D2}: {vcue}.", f"Records clerk entry ({D2}): {vcue}.",
                   f"Status line: {vcue} (checked {D2})."]
    ev_sent = r.pick(ev_variants)
    if status == "incomplete":
        ev_sent += f" Outstanding item: {missing}."
    el_variants = [f"Reviewer note on {rid}: the {ctype} claim {pred}.", f"Under {rid}, this claim {pred}.",
                   f"Rule reading: the claim {pred} under {rid}."]
    el_sent = el_variants[r.rng(0, 2)]
    mn_sent = [f"Receipts must total at least {mn_s}.", f"A minimum documented amount of {mn_s} is required.",
               f"The documentation floor for this category is {mn_s}."][li]
    st_sent = [f"Compromise authority: the office may offer {pct_s} of the base amount, {base_s}, being {note}.",
               f"Supervisor authorizes a settlement offer at {pct_s} on a base of {base_s} ({note}).",
               f"Any compromise is to be computed as {pct_s} of {base_s}, which is {note}."][r.rng(0, 2)]

    claimed_lbl = ["Amt claimed", "Claimed amount", "Total requested"][li]
    doc_lbl = ["Total of receipts logged", "Documented total", "Verified receipts sum"][li]
    min_lbl = ["Doc. minimum", "Minimum documented amount", "Documentation floor"][li]

    if layout == 0:
        head = [f"{office} - CLAIMS INTAKE REGISTER (docket {docket})",
                f"Received {D0}; assigned to examiner {examiner}; {pages} pages in the file.",
                f"Claim No | Claimant | Category | {claimed_lbl} | Filed",
                f"{cid} | {name} | {ctype} | {money(claimed, comma, False)} | {D0}"]
        rec = ["RECEIPT LOG", "Rcpt | Date | Vendor | Amt"]
        for a, b, c, p in rc:
            rec.append(f"{a} | {b} | {c} | {money(p, comma, False)}")
        rec.append(f"TOTAL | | {doc_lbl} | {money(docs, comma, False)}")
        rec.append(ev_sent)
        rule = ["RULE EXCERPT", f"Cite | Short name | {min_lbl}",
                f"{rid} | {rkey} | {money(mn, comma, False)}", mn_sent + " " + el_sent]
        setl = ["SETTLEMENT AUTHORITY", st_sent]
        secs = [rule, rec, setl] if swap else [rec, rule, setl]
        lines = head[:]
        for s in secs:
            lines.append("")
            lines.extend(s)
        text = "\n".join(lines)
    elif layout == 1:
        rl = "; ".join(f"{c} {money(p, comma, dollar)}" for a, b, c, p in rc)
        if name_first:
            p1 = (f"{name} filed {cid} on {D0} before the {office}, seeking {claimed_s} as a {ctype} claim. "
                  f"The matter was docketed as {docket} and assigned to examiner {examiner}.")
        else:
            p1 = (f"This memorandum concerns claim {cid}, a {ctype} claim for {claimed_s} brought by {name} "
                  f"before the {office} and received on {D0}. The matter was docketed as {docket} and "
                  f"assigned to examiner {examiner}.")
        p2 = (f"The file of {pages} pages holds {len(rc)} receipts ({rl}), which sum to {docs_s} in "
              f"documented expenses. {ev_sent}")
        p3 = f"The governing provision is {rid}, titled {rkey}. {mn_sent} {el_sent}"
        p4 = st_sent
        paras = [p1, p3, p2, p4] if swap else [p1, p2, p3, p4]
        text = "\n\n".join(paras)
    else:
        pre = f"{name} - appeal packet {docket}, {office}\n" if name_first else f"{office} - packet {docket}, examiner {examiner}\n"
        d1t = ["=== DOC 1: CLAIM FORM ===",
               (f"Claimant: {name}. Reference {cid}. Category: {ctype}. Filed {D0}." if name_first
                else f"Reference {cid}, filed {D0} by {name} under the category {ctype}."),
               f"Statement: I request payment of {claimed_s} for the above expenses incurred between {D0} and {D1}, "
               f"and I attach {len(rc)} receipts. Signed and dated {D1}."]
        rcl = [f"{a} dated {b}, {c}, amount {money(p, comma, dollar)}" for a, b, c, p in rc]
        d3t = ["=== DOC 3: EVIDENCE LOG ==="] + rcl + [
            f"Sum of receipts on file: {docs_s}.", ev_sent]
        d2t = [f"=== DOC 2: RULE EXCERPT ({rid}) ===", f"Short title: {rkey}.",
               f"Text: Claims of this category are reviewed on documentary support. {mn_sent} {el_sent}"]
        d4t = ["=== DOC 4: SUPERVISOR MEMO ===",
               f"Re {docket}, memo dated {D3}. " + st_sent + " The examiner should state the controlling provision and the fact that decided the matter."]
        docs_list = [d1t, d2t, d3t, d4t] if swap else [d1t, d3t, d2t, d4t]
        text = pre + "\n\n".join("\n".join(x) for x in docs_list)

    facts = {
        "claim": {"claim_id": cid, "claimant_name": name, "claim_type": ctype, "claimed_amount": claimed},
        "rule": {"rule_id": rid, "rule_text_key": rkey, "eligibility": elig, "min_documented_amount": mn},
        "evidence": {"documented_amount": docs, "evidence_status": status},
        "settlement": {"offer_percent": pct, "offered_base": base},
    }
    return {"id": f"d-s{seed}-t593-{i:02d}", "sample_no": 593, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = build(a.seed, i, a.per_task)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row["input"] += f"\nFile copy {i}."
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
