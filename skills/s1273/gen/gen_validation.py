import argparse
import datetime
import hashlib
import json

NAMES = [
    "Oakmont Cold Storage",
    "Briar Hill Milling",
    "Westford Glassworks",
    "Cinder Lane Provisions",
    "Harrow and Pine Cabinets",
    "North Spool Weaving",
    "Kestrel Yard Care",
    "Dunlow Paper Works",
    "Amberline Transit",
    "Sable Fork Foundry",
    "Quinlan Tile Studio",
    "Bright Acre Dairy",
    "Elm Street Bindery",
    "Copper Kettle Catering",
    "Vesper Point Marina",
    "Hollow Reed Furniture",
    "Marlow Civic Laundry",
    "Tern and Thistle Books",
    "Red Lantern Staffing",
    "Fieldstone Grain Co",
]
DBAS = [
    "North Dock Cafe",
    "Little Elm Market",
    "Round Barn Coffee",
    "Glass Orchard Studio",
    "Paper Wharf Gifts",
    "Low Torch Welding",
    "Kindling Bread Shop",
    "Blue Wagon Repair",
    "Soft Harbor Laundry",
    "Mile Marker Books",
    "Open Gate Nursery",
    "Cedar Spoon Diner",
    "Quiet Anvil Studio",
    "River Lantern Goods",
    "Tall Hedge Nursery",
    "Copper Lantern Books",
    "Small Wharf Bakery",
    "Bright Loom Repair",
    "West Window Framing",
    "Kindred Torch Market",
]
CLERKS = [
    "Joan Keller",
    "Mark Adel",
    "Ruth Pena",
    "Owen Briggs",
    "Cora Nguyen",
    "Seth Adler",
    "Lila Cho",
    "Ned Marsh",
    "Vera Lang",
    "Paul Estes",
    "Nina Crowe",
    "Hugo Pell",
]
CITIES = [
    "Harrow Bend",
    "Cinder Falls",
    "West Quinlan",
    "Maple Crossing",
    "Red Lantern",
    "Sable Crossing",
    "Briar Landing",
    "Elm Wharf",
    "Quinlan Ridge",
    "Moss Harbor",
    "Lark Spur",
    "Dunlow Ferry",
]
QCUES = {
    "Q1": ["first quarter", "Q1", "Jan-Mar"],
    "Q2": ["second quarter", "Q2", "Apr-Jun"],
    "Q3": ["third quarter", "Q3", "Jul-Sep"],
    "Q4": ["fourth quarter", "Q4", "Oct-Dec"],
}
DCUES = {
    "monthly": ["monthly depositor", "monthly schedule"],
    "semiweekly": ["semiweekly depositor", "semiweekly schedule"],
}
VERBS = [
    "posted",
    "entered",
    "recorded",
    "carried",
    "listed",
    "printed",
    "noted",
    "transcribed",
    "typed",
    "placed",
]
TAILS = [
    "inside the bureau invoice column the clerk carries onto the return",
    "inside the numbered wage box the office transcribed onto the folder",
    "inside the general journal line the bookkeeper tied for the close",
    "inside the mainframe tape record the codebook names for the close",
    "inside the agreed column after the voided check left the tie",
    "across the department rollup the payroll office accepted for the close",
    "inside the message the tax desk quoted from the register page",
    "along the preparation worksheet source line left for the clerk",
    "along the enclosed letterhead summary the signer initialed for the close",
    "along the filing checklist source blank the clerk filled for the close",
]
BANNERS = [
    "ROWAN LEDGER SERVICES quarter invoice used to prepare and file payroll tax returns",
    "STATE CONTRIBUTION WORKSHEET UCQ source packet for preparing and filing payroll tax returns",
    "PAYROLL JOURNAL CLOSE packet for preparing and filing the federal return and the state return",
    "WAGE TAPE AND CODEBOOK\nCode WT marks a wage record, code RT marks a rate record, and code FL marks a filing record.\nDecode the lines below when preparing the payroll tax returns and when filing them.",
    "REGISTER TO LEDGER TIE OUT used to prepare the payroll tax returns and to file them",
    "DEPARTMENT WAGE ROLLUP used to prepare and file the quarterly payroll tax returns",
    "PAYROLL DESK MESSAGE\nFrom the payroll clerk to the tax desk.\nSubject: prepare the quarterly payroll tax returns and file the federal return and the state return.",
    "RETURN PREPARATION WORKSHEET\nEmployee social security tax line: blank for the clerk preparing the return.\nEmployer social security tax line: blank.\nEmployer medicare tax line: blank.\nFederal deposit line: blank.\nFUTA liability line: blank.\nState unemployment liability line: blank.\nQuarterly return due date line: blank, derive it from the quarter end date.",
    "LETTERHEAD ENCLOSURE from the payroll office, sent so the returns can be prepared and filed",
    "CLOSE CHECKLIST for preparing the payroll tax returns and for filing the federal return and the state return",
]
ACTIONS = [
    "Use this invoice to prepare Form 941, the quarterly FUTA figure, and the state unemployment contribution return, then file each return that is still open.",
    "Prepare the federal quarterly return, the FUTA figure, and the state unemployment return from the boxes on this worksheet, and file whichever return is still open.",
    "These journal lines are the source for preparing the payroll tax returns and for filing the federal return and the state return.",
    "Read the wage tape with the codebook, prepare the payroll tax returns, and file the federal return and the state unemployment return.",
    "Carry the agreed column onto the payroll tax returns being prepared, then file the federal return and the state return.",
    "Prepare this quarter's payroll tax returns from the department rollup, and file the federal return and the state return.",
    "Prepare the quarterly payroll tax returns from the figures in this message, and file the federal return and the state return.",
    "Fill the blank return lines while preparing Form 941, FUTA, and the state unemployment return, then file both returns.",
    "Prepare the payroll tax returns from the enclosed summary, and file the federal return and the state return as the transmittal shows.",
    "Work down this checklist to prepare the payroll tax returns and to file the federal return and the state return.",
]
NAME_LEADS = [
    "Bill-to legal name on the invoice:",
    "Box A employer of record:",
    "Journal entity header:",
    "Tape header employer field:",
    "Tie-out employer of record:",
    "Rollup header legal name:",
    "Employer named in the message:",
    "Worksheet employer legal name:",
    "Letterhead employer:",
    "Checklist employer:",
]
CUE_LEADS = [
    "Invoice service period:",
    "Box B reporting period:",
    "Journal period cue:",
    "Tape period field:",
    "Tie-out period cue:",
    "Rollup period cue:",
    "Message period cue:",
    "Worksheet period cue:",
    "Letter period cue:",
    "Checklist period cue:",
]
QE_LEADS = [
    "Invoice quarter end date:",
    "Box C quarter end date:",
    "Journal quarter end date:",
    "Tape quarter end field:",
    "Tie-out quarter end date:",
    "Rollup quarter end date:",
    "Message quarter end date:",
    "Worksheet quarter end date:",
    "Letter quarter end date:",
    "Checklist quarter end date:",
]
FED_LEADS = [
    "Federal quarterly payroll tax return acknowledgement, filed date",
    "Box F federal return filed date",
    "Journal filing block, federal return filed date",
    "Filing record FL federal return filed date",
    "Tie-out federal return filed date",
    "Rollup federal return filed date",
    "Message federal return filed date",
    "Transmittal federal return filed date",
    "Enclosure federal return filed date",
    "Checklist federal return filed date",
]
STATE_LEADS = [
    "State unemployment contribution return acknowledgement, filed date",
    "Box S state return filed date",
    "Journal filing block, state return filed date",
    "Filing record FL state return filed date",
    "Tie-out state return filed date",
    "Rollup state return filed date",
    "Message state return filed date",
    "Transmittal state return filed date",
    "Enclosure state return filed date",
    "Checklist state return filed date",
]
DEP_LEADS = [
    "The IRS deposit-frequency letter in the file states",
    "Deposit frequency recorded on the IRS letter states",
    "The letter from IRS about deposit frequency states",
    "IRS deposit-frequency determination states",
    "The employer deposit frequency letter states",
    "Deposit frequency per the IRS letter states",
    "The attached IRS deposit letter states",
    "IRS frequency letter in this packet states",
    "The deposit letter kept with the return states",
    "Deposit frequency confirmed by IRS states",
]
ENDS = [
    "End of Rowan Ledger Services invoice.",
    "End of state contribution worksheet.",
    "End of payroll journal close.",
    "End of wage tape and codebook.",
    "End of register to ledger tie out.",
    "End of department wage rollup.",
    "End of payroll desk message.",
    "End of return preparation worksheet.",
    "End of letterhead enclosure.",
    "End of close checklist.",
]
BOTH = [
    "The Social Security rate and the Medicare rate each apply once to the employee and once to the employer.",
    "Use the Social Security rate and the Medicare rate for the employee share and the matching employer share.",
    "Charge the employee and the employer once each at the Social Security rate and the Medicare rate.",
    "The codebook treats the Social Security rate and the Medicare rate as the employee share and the matching employer share.",
    "Apply the Social Security rate and the Medicare rate once on the employee side and once on the employer side.",
    "Department totals use the Social Security rate and the Medicare rate for the employee share and for the employer share.",
    "The tax desk should take the Social Security rate and the Medicare rate as both the employee share and the employer share.",
    "Leave the tax lines blank and apply the Social Security rate and the Medicare rate to the employee and to the employer.",
    "The signer confirms the Social Security rate and the Medicare rate are the employee share and the matching employer share.",
    "Check the Social Security rate and the Medicare rate once for the employee share and once for the employer share.",
]
LABELS = {
    "wsw": "Wages subject to withholding",
    "fica": "FICA wages",
    "fit": "Federal income tax withheld",
    "ss": "Social Security rate",
    "med": "Medicare rate",
    "base": "FUTA wage base",
    "ftw": "FUTA taxable wages",
    "fr": "FUTA rate",
    "sr": "State unemployment rate",
    "stw": "State taxable wages",
}
G1 = ["action", "name", "dba", "cue", "qe"]
G2 = ["pay", "head", "notes", "wsw", "gross", "fica", "differ", "fit", "ss", "med", "both"]
G3 = ["base", "ftw", "fr", "stw", "sr", "prior", "dep", "coupon", "void", "fed", "state", "clerk"]


def u32(seed, n, tag):
    base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    digest = hashlib.sha256(base + str(tag).encode()).digest()
    return int.from_bytes(digest[:8], "big")


def shuffled(seed, tag, seq):
    items = list(seq)
    for i in range(len(items) - 1, 0, -1):
        j = u32(seed, "plan", f"{tag}-{i}") % (i + 1)
        items[i], items[j] = items[j], items[i]
    return items


def rotated(seq, k):
    k %= len(seq)
    return seq[k:] + seq[:k]


def order_for(kind):
    mid = rotated(G1, kind) + rotated(G2, kind * 3) + rotated(G3, kind * 5)
    return ["banner"] + mid + ["end"]


def month_end(year, month):
    if month == 12:
        nxt = datetime.date(year + 1, 1, 1)
    else:
        nxt = datetime.date(year, month + 1, 1)
    return nxt - datetime.timedelta(days=1)


def quarter_end(year, quarter):
    month = {"Q1": 3, "Q2": 6, "Q3": 9, "Q4": 12}[quarter]
    return month_end(year, month)


def due_of(qe):
    year = qe.year + (1 if qe.month == 12 else 0)
    month = 1 if qe.month == 12 else qe.month + 1
    return month_end(year, month)


def filed_value(mode, qe, due, seed, i, tag):
    if mode == "none":
        return "none"
    if mode == "ontime":
        offset = [5, 8, 12, 16, 19][u32(seed, i, tag) % 5]
        return (qe + datetime.timedelta(days=offset)).isoformat()
    offset = 2 + (u32(seed, i, tag) % 12)
    return (due + datetime.timedelta(days=offset)).isoformat()


def fmt_money(n, style):
    if style == 0:
        return str(n)
    if style == 1:
        return f"{n:,}"
    if style == 2:
        return f"${n:,}"
    if style == 3:
        return f"${n}"
    if style == 4:
        return f"{n:,.2f}"
    return f"${n:,.2f}"


def fmt_pct(n, words):
    text = f"{n:.2f}".rstrip("0").rstrip(".")
    if words:
        return text + " percent"
    return text + "%"


def pick_money(seed, n, tag, lo, hi, used):
    if lo > hi:
        lo, hi = hi, lo
    start = u32(seed, n, tag)
    span = hi - lo + 1
    for k in range(span):
        v = lo + (start + k) % span
        if v not in used and v != 0:
            used.add(v)
            return v
    v = hi + 1
    while v in used or v == 0:
        v += 1
    used.add(v)
    return v


def make_plan(seed, n):
    quarters = (["Q1", "Q2", "Q3", "Q4"] * ((n + 3) // 4))[:n]
    deps = (["monthly", "semiweekly"] * ((n + 1) // 2))[:n]
    years = ([2023, 2024, 2025, 2026] * ((n + 3) // 4))[:n]
    edges = [
        "match",
        "pretax",
        "ss_cap",
        "fit_zero",
        "futa_zero",
        "small",
        "large",
        "fit_high",
        "credit",
        "state_low",
    ]
    edges = (edges * ((n + len(edges) - 1) // len(edges)))[:n]
    modes = ["ontime", "late", "none"]
    pairs = [(a, b) for a in modes for b in modes]
    while len(pairs) < n:
        pairs.append(("late", "ontime"))
    pairs = pairs[:n]
    kinds = list(range(10))
    while len(kinds) < n:
        kinds.append(len(kinds) % 10)
    kinds = kinds[:n]
    return {
        "quarter": shuffled(seed, "quarter", quarters),
        "dep": shuffled(seed, "dep", deps),
        "year": shuffled(seed, "year", years),
        "edge": shuffled(seed, "edge", edges),
        "pair": shuffled(seed, "pair", pairs),
        "kind": shuffled(seed, "kind", kinds),
        "name": shuffled(seed, "name", NAMES)[:n],
        "dba": shuffled(seed, "dba", DBAS)[:n],
        "clerk": shuffled(seed, "clerk", CLERKS),
        "city": shuffled(seed, "city", CITIES),
    }


def amounts(seed, i, edge, quarter, emps, base, used):
    if edge == "small":
        lo, hi = 9000, 28000
    elif edge == "large":
        lo, hi = 480000, 1500000
    else:
        lo, hi = 42000, 380000
    if edge == "ss_cap":
        wsw = pick_money(seed, i, "wsw", lo, hi, used)
        fica = pick_money(seed, i, "fica", max(8000, (wsw * 62) // 100), max(8001, (wsw * 88) // 100), used)
    else:
        fica = pick_money(seed, i, "fica", lo, hi, used)
        if edge == "pretax":
            wsw = pick_money(seed, i, "wsw", max(8000, (fica * 70) // 100), max(8001, fica - 40), used)
        else:
            wsw = fica
    if edge == "fit_zero":
        fit = 0
        used.add(0)
    elif edge == "fit_high":
        fit = pick_money(seed, i, "fit", max(2500, wsw // 3), max(2501, (wsw * 4) // 5), used)
    else:
        fit = pick_money(seed, i, "fit", max(2500, wsw // 12), max(2501, wsw // 5), used)
    cap = min(wsw, fica, emps * base)
    if edge == "futa_zero":
        ftw = 0
        used.add(0)
    else:
        if quarter == "Q4":
            hi_f = max(2500, cap // 6)
        elif quarter == "Q1":
            hi_f = max(2500, cap)
        else:
            hi_f = max(2500, (cap * 2) // 3)
        lo_f = 2500 if hi_f > 2500 else hi_f
        ftw = pick_money(seed, i, "ftw", lo_f, hi_f, used)
    if edge == "state_low":
        stw = pick_money(seed, i, "stw", 2500, min(7000, max(2500, fica // 4)), used)
    elif quarter == "Q1" and u32(seed, i, "stsame") % 2 == 0:
        stw = min(fica, wsw)
    else:
        stw = pick_money(seed, i, "stw", max(2500, min(fica, wsw) // 4), max(2501, min(fica, wsw)), used)
    return wsw, fica, fit, ftw, stw


def rates(seed, i, edge):
    ss = [6.2, 6.0, 4.2][u32(seed, i, "ss") % 3]
    med = [1.45, 1.5][u32(seed, i, "med") % 2]
    fr = [0.6, 0.9, 1.8, 2.4][u32(seed, i, "fr") % 4]
    sr = [0.5, 0.8, 2.1, 2.7, 3.2, 3.5, 4.5, 5.4, 7.5, 8.5][u32(seed, i, "sr") % 10]
    if edge == "credit":
        ss, med, fr = 6.2, 1.45, 6.0
    if edge == "state_low":
        sr = 0.5
    return ss, med, fr, sr


def build_row(seed, i, plan):
    kind = plan["kind"][i] % 10
    quarter = plan["quarter"][i]
    year = plan["year"][i]
    edge = plan["edge"][i]
    dep = plan["dep"][i]
    fed_mode, state_mode = plan["pair"][i]
    name = plan["name"][i]
    dba = plan["dba"][i]
    if dba == name:
        dba = DBAS[(i + 3) % len(DBAS)]
    qe = quarter_end(year, quarter)
    due = due_of(qe)
    fed = filed_value(fed_mode, qe, due, seed, i, "fed")
    state = filed_value(state_mode, qe, due, seed, i, "state")
    cue = QCUES[quarter][u32(seed, i, "cue") % 3]
    dep_cue = DCUES[dep][u32(seed, i, "dcue") % 2]
    if edge == "small":
        emps = 3 + (u32(seed, i, "emps") % 4)
        base = 7000
    elif edge == "large":
        emps = 40 + (u32(seed, i, "emps") % 45)
        base = [7000, 9000, 10000][u32(seed, i, "base") % 3]
    else:
        emps = 8 + (u32(seed, i, "emps") % 20)
        base = [7000, 7000, 8000, 9000][u32(seed, i, "base") % 4]
    used = {year, year + 1, 940, 941, base}
    wsw, fica, fit, ftw, stw = amounts(seed, i, edge, quarter, emps, base, used)
    ss, med, fr, sr = rates(seed, i, edge)
    prior = pick_money(seed, i, "prior", 11000, 90000, used)
    void_amt = pick_money(seed, i, "void", 220, 880, used)
    gross = wsw + 300 + (u32(seed, i, "gross") % 1700)
    while gross in used:
        gross += 17
    used.add(gross)
    style = kind % 6
    words = kind % 2 == 1
    money = lambda n: fmt_money(n, style)
    pct = lambda n: fmt_pct(n, words)
    freq = "weekly" if u32(seed, i, "freq") % 2 == 0 else "biweekly"
    if wsw == fica:
        differ = "FICA wages and wages subject to withholding match on this register."
    else:
        differ = "FICA wages and wages subject to withholding differ on this register because pretax deferrals or the annual social security ceiling apply."
    notes = ["Source columns already reflect voids and manual checks."]
    if fit == 0:
        notes.append("Federal income tax withheld is zero because the withholding certificates claim exemption.")
    if ftw == 0:
        notes.append("FUTA taxable wages are zero because the wage base was already met earlier in the year.")
    if edge == "credit":
        notes.append("The FUTA credit is reduced, so use the net FUTA rate printed in this packet.")
    b = {
        "banner": BANNERS[kind],
        "action": ACTIONS[kind],
        "name": f"{NAME_LEADS[kind]} {name}.",
        "dba": f"Trade name {dba} is separate from the register header legal name {name}.",
        "cue": f"{CUE_LEADS[kind]} {cue}.",
        "qe": f"{QE_LEADS[kind]} {qe.isoformat()}.",
        "pay": f"Pay frequency on the time cards is {freq}.",
        "head": f"Headcount on this register is {emps} people.",
        "notes": " ".join(notes),
        "differ": differ,
        "both": BOTH[kind],
        "dep": f"{DEP_LEADS[kind]} {dep_cue}.",
        "coupon": f"A deposit coupon dated {datetime.date(due.year, due.month, 3).isoformat()} is a deposit only and is not the quarterly return due date.",
        "void": f"Voided manual check {VERBS[kind]} {money(void_amt)} was removed before these totals were agreed.",
        "fed": f"{FED_LEADS[kind]} {fed}.",
        "state": f"{STATE_LEADS[kind]} {state}.",
        "clerk": f"Clerk {plan['clerk'][i % len(plan['clerk'])]} in {plan['city'][i % len(plan['city'])]} assembled the packet for {name}.",
        "end": ENDS[kind],
        "gross": f"Gross pay including nontaxable reimbursements {VERBS[kind]} {money(gross)} and is not the withholding wage column.",
        "prior": f"Prior quarter wage total {VERBS[kind]} {money(prior)} and stays outside this return.",
        "verb": VERBS[kind],
        "tail": TAILS[kind],
        "wsw": money(wsw),
        "fica": money(fica),
        "fit": money(fit),
        "ss": pct(ss),
        "med": pct(med),
        "base": money(base),
        "ftw": money(ftw),
        "fr": pct(fr),
        "sr": pct(sr),
        "stw": money(stw),
    }
    lines = []
    for key in order_for(kind):
        if key in LABELS:
            lines.append(f"{LABELS[key]} {b['verb']} {b[key]} {b['tail']}.")
        else:
            lines.append(b[key])
    facts = {
        "employer": {"legal_name": name},
        "quarter": quarter,
        "wages_subject_to_withholding": wsw,
        "fica_wages": fica,
        "federal_income_tax_withheld": fit,
        "social_security_rate": ss,
        "medicare_rate": med,
        "futa_wage_base": base,
        "futa_taxable_wages": ftw,
        "futa_rate": fr,
        "state_unemployment_rate": sr,
        "state_taxable_wages": stw,
        "deposit_schedule": dep,
        "quarter_end_date": qe.isoformat(),
        "federal_return_filed_date": fed,
        "state_return_filed_date": state,
    }
    return {
        "id": f"v-1273-{i:02d}",
        "sample_no": 1273,
        "input": "\n".join(lines),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    plan = make_plan(args.seed, args.per_task)
    for i in range(args.per_task):
        print(json.dumps(build_row(args.seed, i, plan)))


if __name__ == "__main__":
    main()
