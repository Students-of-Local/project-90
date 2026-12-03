import argparse
import hashlib
import json
import datetime
import string

FIRST = ["Maren", "Tobias", "Imelda", "Dario", "Winona", "Casper", "Leona", "Hollis", "Priya", "Anders",
         "Noreen", "Julian", "Tamsin", "Ramon", "Odalys", "Gideon", "Birgit", "Calvin", "Yusuf", "Marisol",
         "Edmund", "Sunniva", "Lyle", "Farah", "Desmond", "Greta", "Kenji", "Alma", "Rufus", "Thea"]
LAST = ["Ostby", "Greer", "Valdez", "Hartwell", "Kowalczyk", "Brannigan", "Nakamura", "Thibodeaux", "Lindqvist",
        "Okafor", "Pemberton", "Rasmussen", "Sandoval", "Whitcomb", "Yazzie", "Abernathy", "Delacroix", "Fenwick",
        "Galloway", "Hendricks", "Iverson", "Jorgensen", "Kincaid", "Larkin", "Mbeki", "Northcott", "O'Dell",
        "Prescott", "Quintero", "Tillman"]
OFFICES = ["Cedar Valley Field Office", "Lakeshore Region License Desk", "Granite Ridge District Office",
           "Marsh Creek Service Center", "Pine Hollow County Office", "Red Bluff Regional Counter"]
AGENTS = ["Pine Ridge Outfitters", "Harbor Bait & Tackle", "Northfork Feed & Supply", "Wilder's Sporting Goods",
          "Kettle Lake Marina"]
OFFICERS = ["Okonkwo", "Hallberg", "Reyes", "Tran", "Whitfield", "Marsh"]
CLERKS = ["Dunn", "Perez", "Voss", "Ingram", "Salazar"]
METHODS = ["cash", "debit card", "check", "credit card"]
TOWNS = ["Alder Falls", "Brookmont", "Cold Spring", "Dunmore", "Elk Ridge", "Fairhaven", "Gilead"]
STREETS = ["Alder Lane", "Mill Road", "Heron Court", "Quarry Street", "Birch Way"]
TYPES = ["fishing", "hunting", "combined"]
RESS = ["resident", "nonresident"]
LT_CUES = {"fishing": ["fishing license", "angling"], "hunting": ["hunting license", "big game"],
           "combined": ["combination", "combined"]}
RES_CUES = {"resident": ["resident of the state", "state resident"], "nonresident": ["nonresident", "out-of-state"]}
DEC_CUES = {"issue": ["approved", "issue"], "deny": ["denied", "reject"]}
LT_NP = {"fishing license": "a fishing license", "angling": "angling privileges",
         "hunting license": "a hunting license", "big game": "big game privileges",
         "combination": "a combination license", "combined": "a combined license"}
RES_NP = {"state resident": "a state resident", "resident of the state": "a resident of the state",
          "nonresident": "a nonresident", "out-of-state": "an out-of-state applicant"}
CODE = {"fishing": "FSH", "hunting": "HNT", "combined": "CMB"}
RCODE = {"resident": "RES", "nonresident": "NR"}
PREF = {"fishing": "FL", "hunting": "HL", "combined": "CL"}
FEES = {
    ("fishing", "resident"): [18, 22.5, 25, 30, 35.5],
    ("fishing", "nonresident"): [55, 60, 72.5, 85, 95],
    ("hunting", "resident"): [30, 40, 45.5, 52],
    ("hunting", "nonresident"): [150, 225, 310, 640, 1250],
    ("combined", "resident"): [50, 62.5, 70, 78],
    ("combined", "nonresident"): [210, 295, 480, 1100],
}


def hv(seed, idx, tag):
    return int(hashlib.sha256(f"{seed}-{idx}-{tag}".encode()).hexdigest()[:12], 16)


def money(x, comma, cents, dollar):
    s = f"{x:,.2f}" if comma else f"{x:.2f}"
    if not cents and s.endswith(".00"):
        s = s[:-3]
    return ("$" if dollar else "") + s


def dec_sent(cue, off):
    return {
        "approved": f"Officer {off} approved the application.",
        "issue": f"Officer {off} recorded the decision: issue.",
        "denied": f"Officer {off} denied the application.",
        "reject": f"Officer {off} recorded the decision: reject.",
    }[cue]


def build(seed, idx):
    H = lambda t: hv(seed, idx, t)
    P = lambda t, o: o[H(t) % len(o)]
    first = P("fn", FIRST)
    last = P("ln", LAST)
    if H("mid") % 4 == 0:
        name = f"{first} {string.ascii_uppercase[H('mi') % 26]}. {last}"
    else:
        name = f"{first} {last}"
    lt = TYPES[(idx + seed) % 3]
    res = RESS[(idx + idx // 3 + seed) % 2]
    sc = (idx * 5 + seed) % 6
    sched = {}
    for t in TYPES:
        for r in RESS:
            sched[(t, r)] = P(f"fee{t}{r}", FEES[(t, r)])
    req = float(sched[(lt, res)])
    if sc == 1:
        paid = req + P("over", [5, 10, 20, 25])
    elif sc == 2:
        paid = req - P("short", [2.5, 5, 10, 15, 25])
        if paid <= 0:
            paid = req / 2
    else:
        paid = req
    paid = float(paid)
    if sc == 3:
        viol = 3 + H("v") % 4
    elif sc == 5:
        viol = 1 + H("v") % 2
    else:
        viol = H("v") % 3
    if sc == 4:
        age = 10 + H("age") % 2
    else:
        age = 13 + H("age") % 65
    deny = paid < req or viol >= 3 or (lt != "fishing" and age < 12)
    dec = "deny" if deny else "issue"
    lt_cue = P("ltc", LT_CUES[lt])
    res_cue = P("rsc", RES_CUES[res])
    dec_cue = P("dc", DEC_CUES[dec])
    n = H("docn") % 9000 + 100
    yr = 2023 + H("yr") % 3
    doc = P("docf", [f"{PREF[lt]}-{n:04d}", f"{yr}-{PREF[lt]}-{n:05d}", f"{PREF[lt]}{n:06d}"])
    date = datetime.date(2023, 1, 1) + datetime.timedelta(days=H("date") % 900)
    date_s = date.strftime(P("datef", ["%Y-%m-%d", "%b %d, %Y", "%d %b %Y"]))
    comma = H("comma") % 2 == 0
    cents = H("cents") % 2 == 0
    dollar = H("dollar") % 2 == 0
    m = lambda x, d=None: money(x, comma, cents, dollar if d is None else d)
    office = P("off", OFFICES)
    agent = P("agent", AGENTS)
    officer = P("officer", OFFICERS)
    clerk = P("clerk", CLERKS)
    method = P("meth", METHODS)
    rcpt = str(10000 + H("rcpt") % 89999)
    town = P("town", TOWNS)
    street = f"{100 + H('hn') % 800} {P('street', STREETS)}"
    name_first = H("nf") % 2 == 0
    ctx = dict(H=H, P=P, m=m, name=name, lt=lt, res=res, req=req, paid=paid, viol=viol, age=age, dec=dec,
               lt_cue=lt_cue, res_cue=res_cue, dec_cue=dec_cue, doc=doc, date=date_s, office=office,
               agent=agent, officer=officer, clerk=clerk, method=method, rcpt=rcpt, town=town,
               street=street, name_first=name_first, sched=sched)
    layout = (idx + idx // 3 + seed * 2) % 3
    text = [layout_a, layout_b, layout_c][layout](ctx)
    facts = {
        "applicant_name": name,
        "license_type": lt,
        "residency": res,
        "age": age,
        "fee_paid_dollars": paid,
        "fee_required_dollars": req,
        "prior_violations": viol,
        "document_number": doc,
        "decision": dec,
    }
    return text, facts


def layout_a(c):
    H, P, m = c["H"], c["P"], c["m"]
    fields = [
        (P("a_name", ["Applicant", "Name", "Customer", "Applicant name"]), c["name"]),
        (P("a_cls", ["Class", "License type", "Requested", "Privilege"]), c["lt_cue"]),
        (P("a_res", ["Residency", "Status", "Res. status"]), c["res_cue"]),
        (P("a_age", ["Age", "Age (yrs)", "Yrs"]), str(c["age"])),
        (P("a_viol", ["Prior viol.", "Violations (last 5 yrs)", "Prior violations", "Priors"]), str(c["viol"])),
        (P("a_doc", ["Doc no.", "Document #", "Permit no.", "Control no."]), c["doc"]),
        (P("a_paid", ["Paid", "Fee paid", "Amt tendered", "Collected"]), m(c["paid"], False)),
        (P("a_dec", ["Officer action", "Decision", "Disposition"]), c["dec_cue"]),
        (P("a_rc", ["Rcpt", "Receipt no.", "Txn"]), c["rcpt"]),
        (P("a_dt", ["Date", "Sale date"]), c["date"]),
    ]
    if H("a_due") % 5 < 3:
        fields.append((P("a_duel", ["Fee due", "Required fee", "Sched. fee", "Fee req'd"]), m(c["req"], False)))
    else:
        fields.append((P("a_fc", ["Fee class", "Schedule class"]), f"{CODE[c['lt']]}-{RCODE[c['res']]}"))
    order = sorted(range(len(fields)), key=lambda i: H(f"a_ord{i}"))
    header = "| " + " | ".join(fields[i][0] for i in order) + " |"
    row = "| " + " | ".join(fields[i][1] for i in order) + " |"
    lines = []
    if c["name_first"]:
        lines.append(f"{c['name']} - application logged at the {c['office']} counter, {c['date']}.")
    else:
        lines.append(f"Counter register extract - {c['office']} - {c['date']}")
    lines.append(header)
    lines.append(row)
    lines.append("")
    lines.append("FEE SCHEDULE (USD)      RES        NR")
    for t in TYPES:
        a = m(c["sched"][(t, "resident")], False)
        b = m(c["sched"][(t, "nonresident")], False)
        lines.append(f"{CODE[t]:<4}{a:>22}{b:>11}")
    lines.append("")
    lines.append(f"Sales agent: {c['agent']}. Payment by {c['method']}. Photo ID checked at the counter. Clerk {c['clerk']}.")
    return "\n".join(lines)


def layout_b(c):
    H, P, m = c["H"], c["P"], c["m"]
    lic = LT_NP[c["lt_cue"]]
    if c["name_first"]:
        s0 = f"{c['name']} applied at the {c['office']} counter on {c['date']} for {lic}."
    else:
        s0 = f"On {c['date']} the clerk at the {c['office']} counter took an application for {lic} from {c['name']}."
    res_s = P("b_res", ["The applicant is {}.", "On the form the applicant is {}."]).format(RES_NP[c["res_cue"]])
    age_s = P("b_age", ["The applicant is {a} years old.", "Age on the form: {a}.",
                        "The birth date on the ID gives an age of {a}."]).format(a=c["age"])
    viol_s = P("b_viol", ["The history search found {v} prior violations of game or fish rules in the look-back window.",
                          "Prior violations on file: {v}.",
                          "Records show {v} prior game or fish violations."]).format(v=c["viol"])
    fee_s = P("b_fee", ["The fee due for that class is {r}, and the applicant paid {p}.",
                        "Required fee {r}; amount received at the counter {p}.",
                        "The schedule amount is {r}. Payment collected: {p}."]).format(r=m(c["req"]), p=m(c["paid"]))
    doc_s = P("b_doc", ["The system had pre-assigned document number {d}.",
                        "Pre-assigned permit no. {d} is on the draft."]).format(d=c["doc"])
    fill_s = f"Clerk {c['clerk']} handled the sale and filed receipt {c['rcpt']} in the daily batch."
    mid = [res_s, age_s, viol_s, fee_s, doc_s, fill_s, "Photo ID was checked at the counter."]
    order = sorted(range(len(mid)), key=lambda i: H(f"b_ord{i}"))
    parts = [s0] + [mid[i] for i in order] + [dec_sent(c["dec_cue"], c["officer"])]
    return " ".join(parts)


def layout_c(c):
    H, P, m = c["H"], c["P"], c["m"]
    out = []
    if c["name_first"]:
        out.append(f"{c['name']} - licensing packet, {c['office']}, {c['date']}.")
    else:
        out.append(f"LICENSING PACKET - {c['office']}, {c['date']}")
    items = [
        f"{P('c_n', ['Applicant', 'Name', 'Customer'])}: {c['name']}",
        f"{P('c_t', ['Requested', 'License type', 'Privilege sought'])}: {c['lt_cue']}",
        f"{P('c_r', ['Residency', 'Applicant status'])}: {c['res_cue']}",
        f"{P('c_a', ['Age', 'Age (yrs)'])}: {c['age']}",
        f"Mailing address: {c['street']}, {c['town']}",
    ]
    order = sorted(range(len(items)), key=lambda i: H(f"c_o1{i}"))
    out.append("[1] LICENSE APPLICATION")
    out.append("; ".join(items[i] for i in order) + ".")
    items2 = [
        f"Receipt {c['rcpt']}",
        f"{P('c_p', ['Tendered', 'Amount paid', 'Collected'])}: {m(c['paid'])} by {c['method']}",
        f"{P('c_d', ['Fee due', 'Schedule amount', 'Required fee'])}: {m(c['req'])}",
        f"Agent: {c['agent']}",
    ]
    order = sorted(range(len(items2)), key=lambda i: H(f"c_o2{i}"))
    out.append("[2] PAYMENT RECEIPT")
    out.append(" | ".join(items2[i] for i in order))
    out.append("[3] VIOLATION HISTORY CHECK")
    out.append(f"Query on {c['name']}: {c['viol']} prior violations in the look-back window. "
               f"{P('c_dn', ['Pre-assigned document no.', 'Document number assigned by system', 'Permit no. on draft'])} {c['doc']}.")
    out.append("[4] OFFICER ACTION")
    out.append(f"{dec_sent(c['dec_cue'], c['officer'])} Entered by clerk {c['clerk']}.")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for idx in range(a.per_task):
        text, facts = build(a.seed, idx)
        row = {"id": f"d-s{a.seed}-t882-{idx:02d}", "sample_no": 882, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
