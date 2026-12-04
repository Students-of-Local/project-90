import argparse
import hashlib
import json
import datetime

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]

ENT_A = ["Harbor", "Pinecrest", "Redwood", "Summit", "Bluewater", "Ironbridge", "Maplewood",
         "Cedar Point", "Northgate", "Larkspur", "Brightfield", "Stonehaven", "Oakmont",
         "Silverline", "Eastvale", "Copperfield", "Windmere", "Fairhaven", "Granite Peak",
         "Lakeshore"]
ENT_B = ["Supply", "Logistics", "Foods", "Manufacturing", "Holdings", "Components",
         "Distribution", "Energy", "Textiles", "Medical", "Packaging", "Builders", "Printing",
         "Services", "Marine", "Plastics", "Hardware", "Wholesale", "Dairy"]
ENT_S = ["Co", "Ltd", "Inc", "LLC", "Group", "Corp"]

# prefix, area, condition with exceptions, condition when clean, criteria
POOL = [
    ("AP", "Accounts Payable", "Invoices paid without three-way match",
     "Invoices paid after three-way match was completed",
     "Procurement Policy 4.2 requires PO receipt and invoice match"),
    ("PR", "Payroll", "Terminated employees remained on payroll for one cycle",
     "Terminated employees removed before the next pay run",
     "HR Standard 7.1 requires removal before the next pay run"),
    ("IT", "Access Control", "User access reviews not completed for the quarter",
     "User access reviews completed each quarter",
     "IT Policy 9.3 requires quarterly access review"),
    ("CR", "Cash Receipts", "Receipts deposited more than 5 days after collection",
     "Receipts deposited within 2 business days",
     "Treasury Procedure 3.1 requires deposit within 2 business days"),
    ("JE", "General Ledger", "Manual journal entries posted without second approval",
     "Manual journal entries carried second approval",
     "Close Policy 2.5 requires independent approval of manual entries"),
    ("FA", "Fixed Assets", "Disposals removed from the register without approval",
     "Disposals supported by written approval",
     "Asset Policy 6.4 requires written disposal approval"),
    ("INV", "Inventory", "Count differences not investigated before adjustment",
     "Count differences investigated before adjustment",
     "Stock Control Procedure 5.2 requires investigation of count differences"),
    ("SR", "Sales Revenue", "Revenue recognised before shipment evidence was on file",
     "Revenue recognised only with shipment evidence on file",
     "Revenue Policy 8.1 requires shipping proof before recognition"),
    ("BR", "Bank Reconciliation", "Monthly reconciliations signed late or left unsigned",
     "Monthly reconciliations signed within 10 days of month end",
     "Finance Manual 3.8 requires sign-off within 10 days of month end"),
    ("EX", "Expense Claims", "Claims reimbursed without receipts attached",
     "Claims reimbursed with receipts attached",
     "Travel Policy 2.3 requires original receipts for all claims"),
    ("VM", "Vendor Master", "Vendor bank detail changes made without call-back verification",
     "Vendor bank detail changes verified by call-back",
     "Vendor Policy 1.6 requires call-back verification of bank changes"),
    ("PU", "Purchasing", "Purchase orders raised after the invoice date",
     "Purchase orders raised before the invoice date",
     "Procurement Policy 4.1 prohibits retrospective purchase orders"),
    ("TX", "Tax Compliance", "Sales tax returns filed after the due date",
     "Sales tax returns filed by the due date",
     "Tax Calendar Policy 6.2 requires filing by the statutory due date"),
    ("CC", "Credit Control", "Credit limits exceeded without approval",
     "Credit limits observed or approved in advance",
     "Credit Policy 4.4 requires approval before limits are exceeded"),
    ("CL", "Period Close", "Accrual schedules not reviewed before close",
     "Accrual schedules reviewed before close",
     "Close Policy 2.1 requires review of accrual schedules"),
]

CAUSE_KEYS = ["training", "system", "policy_gap", "oversight", "override"]
CAUSE_CUES = {
    "training": ["staff were not trained", "training gap"],
    "system": ["system does not enforce", "system allows"],
    "policy_gap": ["no written procedure", "policy does not address"],
    "oversight": ["no supervisory review", "reviewer did not sign off"],
    "override": ["management override", "bypassed by a manager"],
    "none_noted": ["no cause applicable"],
}
RESP_KEYS = ["agreed", "partially_agreed", "disagreed", "no_response"]
RESP_CUES = {
    "agreed": ["management agrees", "concurs with the finding"],
    "partially_agreed": ["management partially agrees", "agrees in part"],
    "disagreed": ["management disagrees", "does not concur"],
    "no_response": ["no response received", "response outstanding"],
}

REMARKS = [
    "Items were selected at random from the full-year listing.",
    "Selection used a monetary unit sampling method.",
    "Tests were reperformed by the staff accountant and reviewed by the senior.",
    "Supporting documents were obtained from the shared drive.",
    "A walkthrough was completed with the process owner before testing.",
    "The prior year result was reviewed for comparison.",
    "The control owner was interviewed and the procedure was observed.",
    "Evidence was inspected on screen and traced to source records.",
    "Tickmarks are explained on the lead schedule.",
    "Related items were cross-referenced to the walkthrough file.",
]
SCOPES = [
    "Scope covered the key controls over the main transaction cycles.",
    "Testing followed the approved audit programme and sampling plan.",
    "Workpapers were prepared by the audit team and are subject to manager review.",
    "Only controls relied on for the audit strategy were tested in this round.",
]
ASKS = [
    "Please write up the audit findings report from this packet.",
    "The partner needs the detailed findings report drafted from these workpapers.",
    "Draft the report on audit findings for the client file.",
]
LABELS = [
    ("sample size", "exceptions", "sample value", "error amount", "population value"),
    ("items tested", "deviations", "value tested", "errors found", "population total"),
    ("n", "exc", "sample $", "error $", "pop $"),
]
SIZES = [20, 25, 30, 40, 45, 50, 60, 75, 100, 120]
UNITS = [500, 800, 1200, 1500, 2000, 2500, 3200, 4000, 5000, 7500]


class R(object):
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def next(self, m):
        h = hashlib.sha256("{}-{}-{}".format(self.seed, self.n, self.c).encode()).hexdigest()
        self.c += 1
        return int(h, 16) % m

    def pick(self, lst):
        return lst[self.next(len(lst))]

    def shuffle(self, lst):
        a = list(lst)
        for j in range(len(a) - 1, 0, -1):
            k = self.next(j + 1)
            a[j], a[k] = a[k], a[j]
        return a


def make_finding(r, pool_item, mode):
    prefix, area, bad, good, crit = pool_item
    ref = "{}-{:02d}".format(prefix, 1 + r.next(19))
    size = r.pick(SIZES)
    sv = size * r.pick(UNITS)
    k = 4 + r.next(22)
    pop = sv * k
    if mode == "clean":
        exc, err, cause = 0, 0, "none_noted"
        cond = good
    else:
        if mode == "low":
            lo, hi, bl, bh = 1, max(1, size // 20), 10, 150
        elif mode == "mid":
            lo = max(1, size // 15)
            hi = max(lo, size // 6)
            bl, bh = 100, 600
        else:
            lo = max(1, size // 5)
            hi = max(lo, size // 3)
            bl, bh = 500, 1500
        exc = min(size, lo + r.next(hi - lo + 1))
        bp = bl + r.next(bh - bl + 1)
        x = sv * bp // 10000
        err = max(1, (x // 10) * 10) if x >= 100 else max(1, x)
        cause = CAUSE_KEYS[r.next(5)]
        cond = bad
    resp = RESP_KEYS[r.next(4)]
    return {
        "control_ref": ref, "area": area, "condition": cond, "criteria": crit,
        "cause": cause, "sample_size": size, "exceptions": exc, "sample_value": sv,
        "error_amount": err, "population_value": pop, "management_response": resp,
    }, err * k


def below(r, total):
    if total == 0:
        return 25000
    if r.next(3) == 0:
        return total + 1
    t = total * (13 + r.next(20)) // 10
    m = -(-t // 1000) * 1000
    if m <= total:
        m = total + 1
    return m


def above(r, total):
    if r.next(3) == 0:
        return max(1, total - 1)
    t = total * (4 + r.next(5)) // 10
    m = t // 1000 * 1000
    if m <= 0 or m >= total:
        m = max(1, total // 2)
    return m


def modes_for(r, scen, nf):
    if scen == 3:
        ms = ["clean"] * nf
        if r.next(2):
            ms[r.next(nf)] = "low"
        return ms
    if scen == 4:
        opts = ["heavy", "mid", "heavy", "low", "clean"]
        ms = [opts[r.next(5)] for _ in range(nf)]
        ms[r.next(nf)] = "heavy"
        return ms
    opts = ["clean", "clean", "low", "low", "low", "mid", "mid", "heavy"]
    ms = [opts[r.next(8)] for _ in range(nf)]
    if all(m == "clean" for m in ms):
        ms[r.next(nf)] = "mid"
    return ms


def render(f, layout, r, comma, dollar, ent_first, ccue, rcue):
    def N(v):
        return "{:,}".format(v) if comma else str(v)

    def M(v):
        return ("$" if dollar else "") + N(v)

    fs = f["findings"]
    lab = LABELS[r.next(3)]
    ent = f["entity"]
    per = f["audit_period"]
    rd = f["report_date"]
    mat = M(f["materiality"])
    plab = r.pick(["Audit period", "Period under audit", "Period covered"])
    rlab = r.pick(["Report date", "Date of issue", "Report issue date"])
    mlab = r.pick(["overall materiality", "materiality threshold", "materiality limit", "materiality"])
    rem = [r.pick(REMARKS) for _ in fs]
    scope = r.pick(SCOPES)
    ask = r.pick(ASKS)
    out = []

    if layout == 0:
        if ent_first:
            out.append("{} - audit workpaper summary".format(ent))
        else:
            out.append("Workpaper summary prepared for client {}".format(ent))
        out.append("{}: {} | {}: {} | {}: {}".format(plab, per, rlab, rd, mlab.capitalize(), mat))
        out.append(scope)
        out.append("")
        keys = ["area", "cond", "crit", "n", "e", "sv", "err", "pop", "cause", "resp"]
        if r.next(2):
            keys.append("note")
        keys = ["ref"] + r.shuffle(keys)
        refh = r.pick(["Ref", "Control", "Control ref"])
        causeh = r.pick(["Cause", "Root cause"])
        resph = r.pick(["Mgmt response", "Management response"])
        heads = {"ref": refh, "area": "Area", "cond": "Condition", "crit": "Criteria",
                 "n": lab[0][:1].upper() + lab[0][1:], "e": lab[1][:1].upper() + lab[1][1:],
                 "sv": lab[2][:1].upper() + lab[2][1:], "err": lab[3][:1].upper() + lab[3][1:],
                 "pop": lab[4][:1].upper() + lab[4][1:], "cause": causeh, "resp": resph,
                 "note": "Auditor note"}
        out.append(" | ".join(heads[k] for k in keys))
        for j, g in enumerate(fs):
            cells = {"ref": g["control_ref"], "area": g["area"], "cond": g["condition"],
                     "crit": g["criteria"], "n": str(g["sample_size"]), "e": str(g["exceptions"]),
                     "sv": M(g["sample_value"]), "err": M(g["error_amount"]),
                     "pop": M(g["population_value"]), "cause": ccue[j], "resp": rcue[j],
                     "note": rem[j]}
            out.append(" | ".join(cells[k] for k in keys))
        out.append("")
        out.append(ask)
    elif layout == 1:
        if ent_first:
            out.append("{} is the client on this engagement. The {} is {}; the report will be dated {}. "
                       "The {} is set at {}.".format(ent, plab.lower(), per, rd, mlab, mat))
        else:
            out.append("Notes from the field team on the engagement with {}. The {} is {}; the {} is {}. "
                       "The {} is {}.".format(ent, plab.lower(), per, rlab.lower(), rd, mlab, mat))
        out.append(scope)
        for j, g in enumerate(fs):
            n, e = g["sample_size"], g["exceptions"]
            sv, er, pp = M(g["sample_value"]), M(g["error_amount"]), M(g["population_value"])
            if r.next(2):
                p = "Control {} covers {}. ".format(g["control_ref"], g["area"])
            else:
                p = "Finding {} - {}. ".format(g["control_ref"], g["area"])
            p += "Condition: {}. Criteria: {}. ".format(g["condition"], g["criteria"])
            s = r.next(3)
            if s == 0:
                p += ("The test covered a sample of {} items worth {} drawn from a population of {}; "
                      "{} exceptions were recorded and the errors in the sample totalled {}. ").format(n, sv, pp, e, er)
            elif s == 1:
                p += "{}: {}; {}: {}; {}: {}; {}: {}; {}: {}. ".format(
                    lab[0], n, lab[1], e, lab[2], sv, lab[3], er, lab[4], pp)
            else:
                p += ("Of a population valued at {}, {} items were tested with a combined value of {}; "
                      "{} failed the test and the dollar error found was {}. ").format(pp, n, sv, e, er)
            if r.next(2):
                p += "Root cause noted: {}. ".format(ccue[j])
            else:
                p += "Cause: {}. ".format(ccue[j])
            if r.next(2):
                p += "Management response: {}. ".format(rcue[j])
            else:
                p += "On the response log, {}. ".format(rcue[j])
            p += rem[j]
            out.append(p)
            out.append("")
        out.append(ask)
    else:
        if ent_first:
            out.append("{} - engagement file extract".format(ent))
            out.append("")
            d1 = ["DOC A - Engagement summary",
                  "{}: {}".format(plab, per),
                  "{}: {}".format(rlab, rd),
                  "{} {} {}".format(mlab.capitalize(), "of", mat),
                  scope]
        else:
            d1 = ["DOC A - Engagement summary",
                  "Client: {}".format(ent),
                  "{}: {}".format(plab, per),
                  "{}: {}".format(rlab, rd),
                  "{} {} {}".format(mlab.capitalize(), "of", mat),
                  scope]
        out.extend(d1)
        docs = []
        d2 = ["Sample results ledger"]
        for j, g in enumerate(fs):
            vals = [(lab[0], str(g["sample_size"])), (lab[1], str(g["exceptions"])),
                    (lab[2], M(g["sample_value"])), (lab[3], M(g["error_amount"])),
                    (lab[4], M(g["population_value"]))]
            vals = r.shuffle(vals)
            d2.append("{} {}: {}".format(g["control_ref"], g["area"], "; ".join("{} {}".format(a, b) for a, b in vals)))
        docs.append(d2)
        d3 = ["Finding notes"]
        for j, g in enumerate(fs):
            d3.append("{} - Condition: {}. Criteria: {}. Cause: {}. {}".format(
                g["control_ref"], g["condition"], g["criteria"], ccue[j], rem[j]))
        docs.append(d3)
        d4 = ["Management response log"]
        for j, g in enumerate(fs):
            d4.append("{} ({}) - {}.".format(g["control_ref"], g["area"], rcue[j]))
        docs.append(d4)
        docs = r.shuffle(docs)
        for q, d in enumerate(docs):
            out.append("")
            out.append("DOC {} - {}".format("BCD"[q], d[0]))
            out.extend(d[1:])
        out.append("")
        out.append(ask)
    return "\n".join(out)


def build(seed, i, n_per):
    idx = seed * n_per + i
    r = R(seed, idx)
    scen = idx % 5
    layout = idx % 3
    nf = 3 + (idx * 7 + r.next(3)) % 6
    entity = "{} {} {}".format(ENT_A[idx % len(ENT_A)],
                               ENT_B[(idx * 7 + (idx // len(ENT_A)) * 3) % len(ENT_B)],
                               r.pick(ENT_S))
    ends = [(3, 31), (6, 30), (9, 30), (12, 31)]
    m, d = ends[r.next(4)]
    y = 2024 + r.next(3)
    prefs = {3: ["Quarter ended", "Three months ended", "Year ended"],
             6: ["Six months ended", "Year ended", "Fiscal year ended"],
             9: ["Nine months ended", "Year ended", "Fiscal year ended"],
             12: ["Year ended", "Fiscal year ended", "Twelve months ended"]}
    period = "{} {} {} {}".format(r.pick(prefs[m]), d, MONTHS[m - 1], y)
    rep = datetime.date(y, m, d) + datetime.timedelta(days=30 + r.next(60))
    order = r.shuffle(list(range(len(POOL))))[:nf]
    ms = modes_for(r, scen, nf)
    findings = []
    total = 0
    for j in range(nf):
        g, p = make_finding(r, POOL[order[j]], ms[j])
        findings.append(g)
        total += p
    if scen == 0:
        mat = below(r, total)
    elif scen == 1:
        mat = total if total > 0 else 30000
    elif scen == 2:
        mat = above(r, total)
    elif scen == 3:
        mat = max(20000 + r.next(60) * 1000, -(-total * 5 // 1000) * 1000)
    else:
        mat = below(r, total) if r.next(3) == 0 else above(r, total)
    facts = {"entity": entity, "audit_period": period, "report_date": rep.isoformat(),
             "materiality": mat, "findings": findings}
    ccue = [r.pick(CAUSE_CUES[g["cause"]]) for g in findings]
    rcue = [r.pick(RESP_CUES[g["management_response"]]) for g in findings]
    comma = r.next(2) == 0
    dollar = r.next(2) == 0
    ent_first = r.next(2) == 0
    text = render(facts, layout, r, comma, dollar, ent_first, ccue, rcue)
    return {"id": "d-s{}-t221-{:02d}".format(seed, i), "sample_no": 221,
            "input": text, "facts": facts}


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
            continue
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
