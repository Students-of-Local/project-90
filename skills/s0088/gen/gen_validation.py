import argparse
import hashlib
import json
import sys

SAMPLE_NO = 88

ORGS = [
    ("Harbor Supply Co", "Merchandise operating fund"),
    ("Northline Civic Board", "Civic general fund"),
    ("Cedar Mill Utility", "Water enterprise fund"),
    ("Brightwater Credit Union", "Member operating fund"),
    ("Oakridge School District", "General education fund"),
    ("Pioneer Grain Exchange", "Settlement operating fund"),
    ("Lumen Parish Hospital", "Patient receipts fund"),
    ("Redcliff Housing Authority", "Housing operating fund"),
    ("Summit Valley Transit", "Transit operating fund"),
    ("Westford Mutual Insurance", "Claims operating fund"),
    ("Copperlane Water District", "Treatment operating fund"),
    ("Fairhaven Port Authority", "Harbor operating fund"),
    ("Meadowbrook Library System", "Library general fund"),
    ("Ironwood County Treasury", "County general fund"),
    ("Silverpine Electric Coop", "Electric operating fund"),
]

REGS = [
    "Reg 12-B",
    "Reg 4-C",
    "Reg 8-D",
    "Reg 3-A",
    "Reg 19-F",
    "Reg 7-E",
    "Reg 6-H",
    "Reg 2-K",
    "Reg 15-M",
    "Reg 11-P",
    "Reg 21-R",
    "Reg 9-T",
    "Reg 14-W",
    "Reg 5-Y",
    "Reg 16-S",
]

PERIODS = [
    "2023-01-31", "2023-02-28", "2023-03-31", "2023-04-30", "2023-05-31", "2023-06-30",
    "2023-07-31", "2023-08-31", "2023-09-30", "2023-10-31", "2023-11-30", "2023-12-31",
    "2024-01-31", "2024-02-29", "2024-03-31", "2024-04-30", "2024-05-31", "2024-06-30",
    "2024-07-31", "2024-08-31", "2024-09-30", "2024-10-31", "2024-11-30", "2024-12-31",
    "2025-01-31", "2025-02-28", "2025-03-31", "2025-04-30", "2025-05-31", "2025-06-30",
    "2025-07-31", "2025-08-31", "2025-09-30", "2025-10-31", "2025-11-30", "2025-12-31",
    "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30",
    "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30", "2026-12-31",
]

PREPARERS = [
    "C. Adelman",
    "M. Calder",
    "S. Duarte",
    "L. Fenwick",
    "P. Gopal",
    "A. Ibarra",
    "J. Kessler",
    "N. Okada",
    "T. Voss",
    "R. Shahidi",
    "E. Moreau",
    "H. Pell",
]

LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"


def block(items):
    return "\n".join(items)


def expand(seed, n):
    base = f"{seed}-{n}".encode()
    prev = hashlib.sha256(base).digest()
    parts = [prev]
    for _ in range(5):
        prev = hashlib.sha256(prev + base).digest()
        parts.append(prev)
    return b"".join(parts)


def u(buf, i):
    return int.from_bytes(buf[i:i + 4], "big")


def fmt_amount(n, style):
    neg = n < 0
    mag = abs(int(n))
    if style == 0:
        body = str(mag)
    else:
        body = f"{mag:,}"
    if neg:
        return "-" + body
    if style == 2:
        return "$" + body
    return body


def fmt_pct(p, word):
    if isinstance(p, float) and not p.is_integer():
        token = f"{p:.1f}"
    else:
        token = str(int(p))
    if word:
        return token + " percent"
    return token + "%"


def split3(total, h1, h2):
    mag = abs(int(total))
    a = 1 + (h1 % (mag - 2))
    rem = mag - a
    b = 1 + (h2 % (rem - 1))
    c = rem - b
    return a, b, c


def nudge(val, banned):
    x = abs(int(val))
    guard = 0
    while guard < 80:
        bad = x in banned or x in {2023, 2024, 2025, 2026}
        s = str(x)
        for b in banned:
            t = str(abs(int(b)))
            if len(t) >= 3 and (t in s or s in t):
                bad = True
                break
        if not bad and x != 0:
            return x
        x += 17
        guard += 1
    return x


def t_committee(c):
    return block([
        "Finance committee monitoring packet",
        c["entity"],
        f"Sheet {c['sheet']}",
        f"Assembler {c['preparer']}",
        f"Fund name {c['fund']}",
        f"Period end {c['period']}",
        f"Packet assembled {c['prepared']}",
        "Amounts are whole dollars.",
        "",
        "Cover note. This packet collects financial activities and the cash-flow detail the committee monitors, the reserve level, and the legal citation that carries the regulatory floor. Other cash accounts are listed so they stay out of the reserve.",
        "",
        "Accounts kept outside the operating reserve",
        f"Bank cash at opening  {c['beg']}",
        f"Capital fund transfer  {c['xfer']}",
        f"Customer deposits held  {c['dep']}",
        "",
        "Cash flow detail, operating receipts",
        f"Service billings  {c['in1']}",
        f"Permit and fee collections  {c['in2']}",
        f"Operating grant draws  {c['in3']}",
        f"Operating receipts total  {c['in_s']}",
        "",
        "Cash flow detail, operating payments",
        f"Payroll and benefits  {c['out1']}",
        f"Vendors and utilities  {c['out2']}",
        f"Operating debt service  {c['out3']}",
        f"Operating payments total  {c['out_s']}",
        "",
        "Reserve level",
        f"Operating reserve carried at period end  {c['res_s']}",
        "",
        "Legal requirement",
        c["reg"],
        "Regulatory requirement on the rule card",
        f"Minimum reserve ratio  {c['pct_s']}",
        f"Dollar minimum written on the card  {c['req_s']}",
        f"Account stamp {c['account']}",
    ])


def t_trustee(c):
    return block([
        "Bond trustee reserve certificate",
        f"Certificate sheet {c['sheet']}",
        c["entity"],
        f"Trustee clerk {c['preparer']}",
        f"Pledged fund {c['fund']}",
        "Dollars, no cents.",
        "",
        "Transmittal. The trustee file holds the financial activities pledged under the indenture, the cash flow of operations, the reserve level, and the legal requirement quoted below. The regulatory ratio and the dollar floor are copied from the indenture.",
        "",
        "Legal requirement cited for the trustee file",
        c["reg"],
        f"Regulatory ratio named in the indenture  {c['pct_s']}",
        f"Dollar floor demanded by the indenture  {c['req_s']}",
        "",
        f"Statement date {c['period']}",
        f"Certificate typed {c['prepared']}",
        "",
        "Reserve level presented to the trustee",
        f"Pledged operating reserve at the statement date  {c['res_s']}",
        "",
        "Cash flow, money paid for operations",
        f"Wages posted  {c['out1']}",
        f"Supply vendors  {c['out2']}",
        f"Operating interest  {c['out3']}",
        f"Cash paid for operations  {c['out_s']}",
        "",
        "Cash flow, money received for operations",
        f"Contract collections  {c['in1']}",
        f"Fee counter  {c['in2']}",
        f"Operating reimbursements  {c['in3']}",
        f"Cash received for operations  {c['in_s']}",
        "",
        "Balances that are not the pledged reserve",
        f"Opening bank book  {c['beg']}",
        f"Project fund sweep  {c['xfer']}",
        f"Unearned deposits  {c['dep']}",
        f"Trustee account {c['account']}",
    ])


def t_examiner(c):
    return block([
        "State examiner cash and reserve workpaper",
        f"Workpaper {c['sheet']}",
        "Agency under review",
        c["entity"],
        f"Examiner {c['preparer']}",
        f"Fund examined {c['fund']}",
        "All money lines are whole dollars.",
        "",
        "Scope note. Pull financial activities for the exam: operating cash flow, the ending reserve level, and the legal and regulatory requirement that governs that reserve. Source lines only.",
        "",
        "Citation pulled from the legal file",
        c["reg"],
        f"Fieldwork date {c['prepared']}",
        f"Period end {c['period']}",
        "",
        "Regulatory extracts",
        f"Ratio the regulation names  {c['pct_s']}",
        f"Minimum dollars the regulation states  {c['req_s']}",
        "",
        "Reserve level on the examiner copy of the general ledger",
        f"Ending balance, operating reserve  {c['res_s']}",
        "",
        "Cash flow tie-out, receipts",
        f"Billed services  {c['in1']}",
        f"Counter fees  {c['in2']}",
        f"Grant cash for operations  {c['in3']}",
        f"Tied operating receipts  {c['in_s']}",
        "",
        "Cash flow tie-out, payments",
        f"Salary batch  {c['out1']}",
        f"Trade payables  {c['out2']}",
        f"Short-term operating interest  {c['out3']}",
        f"Tied operating payments  {c['out_s']}",
        "",
        "Ledger lines excluded from the operating reserve",
        f"Beginning depository cash  {c['beg']}",
        f"Capital transfer in  {c['xfer']}",
        f"Deposits held for others  {c['dep']}",
        f"Exam index {c['account']}",
    ])


def t_close(c):
    return block([
        "Controller month-end close schedule",
        f"Close sheet {c['sheet']}",
        f"Period end {c['period']}",
        f"Closed by {c['preparer']}",
        c["entity"],
        f"Fund on this schedule {c['fund']}",
        "Schedule in whole dollars.",
        "",
        "Close instruction. File the financial activities with the cash-flow totals beside the reserve level. Keep the legal citation and the regulatory amounts in the rule box for the monitoring file.",
        "",
        "Payments cleared through operations",
        f"Net payroll  {c['out1']}",
        f"Operating vendors  {c['out2']}",
        f"Equipment rent for operations  {c['out3']}",
        f"Cleared operating payments  {c['out_s']}",
        "",
        "Receipts cleared through operations",
        f"Account collections  {c['in1']}",
        f"License cash  {c['in2']}",
        f"Program reimbursements  {c['in3']}",
        f"Cleared operating receipts  {c['in_s']}",
        "",
        "Memorandum balances outside the reserve",
        f"Cash at the prior close  {c['beg']}",
        f"Interfund operating transfer  {c['xfer']}",
        f"Refundable deposits  {c['dep']}",
        "",
        f"Reserve level at close  {c['res_s']}",
        "",
        "Rule box",
        f"Dollar reserve the rule demands  {c['req_s']}",
        f"Reserve ratio printed on the rule  {c['pct_s']}",
        "Legal citation",
        c["reg"],
        f"Close binder tab {c['account']}",
        f"Binder assembled {c['prepared']}",
    ])


def t_council(c):
    return block([
        "Council treasury reading file",
        c["entity"],
        f"Reading {c['sheet']}",
        f"Reader copy prepared by {c['preparer']}",
        f"Period end {c['period']}",
        f"Reading night {c['prepared']}",
        "Reading file uses whole dollars.",
        "",
        f"Clerk note. The {c['fund']} reading gathers financial activities, cash flow, and the reserve level. The legal citation and the regulatory card travel with the reading so the council can monitor them together.",
        "",
        "Reserve level called in the reading",
        f"Reserve carrying amount  {c['res_s']}",
        "",
        "Legal citation read into the minutes packet",
        c["reg"],
        "Regulatory card",
        f"Card dollar minimum  {c['req_s']}",
        f"Card reserve ratio  {c['pct_s']}",
        "",
        "Operating cash flow, in",
        f"User charges  {c['in1']}",
        f"Fines and fees  {c['in2']}",
        f"Operating aid received  {c['in3']}",
        f"Operating cash in  {c['in_s']}",
        "",
        "Operating cash flow, out",
        f"Staff pay  {c['out1']}",
        f"Operating contracts  {c['out2']}",
        f"Fuel and utilities  {c['out3']}",
        f"Operating cash out  {c['out_s']}",
        "",
        "Figures the clerk marked as not the reserve",
        f"Cash brought forward  {c['beg']}",
        f"Bond fund transfer  {c['xfer']}",
        f"Builder deposits  {c['dep']}",
        f"Minutes index {c['account']}",
    ])


def t_audit(c):
    return block([
        "Internal audit substantive test",
        f"Test {c['sheet']}",
        f"Tester {c['preparer']}",
        "Entity named on the trial balance",
        c["entity"],
        f"Fund sampled {c['fund']}",
        f"Period end {c['period']}",
        "Tickmarked amounts are whole dollars.",
        "",
        "Procedure. Trace financial activities from operating cash flow to the bank book, trace the reserve level to the reserve account, and attach the legal and regulatory requirement.",
        "",
        "Population, operating inflows",
        f"Customer cash posted  {c['in1']}",
        f"Ancillary fees  {c['in2']}",
        f"Operating subsidy  {c['in3']}",
        f"Population total, operating inflows  {c['in_s']}",
        "",
        "Population, operating outflows",
        f"Workforce cash  {c['out1']}",
        f"Field vendors  {c['out2']}",
        f"Occupancy of operations  {c['out3']}",
        f"Population total, operating outflows  {c['out_s']}",
        "",
        f"Sampled reserve level  {c['res_s']}",
        f"Regulatory percent copied from the citation  {c['pct_s']}",
        f"Regulatory dollars copied from the citation  {c['req_s']}",
        "Legal citation attached",
        c["reg"],
        "",
        "Unrelated balances left on the trial balance",
        f"Opening operating cash  {c['beg']}",
        f"Plant fund transfer  {c['xfer']}",
        f"Agency deposits  {c['dep']}",
        f"Audit tick {c['account']}",
        f"Test dated {c['prepared']}",
    ])


def t_liquidity(c):
    return block([
        "Liquidity desk sheet",
        f"Desk sheet {c['sheet']}",
        f"Desk lead {c['preparer']}",
        c["entity"],
        f"Watched fund {c['fund']}",
        "Desk sheet in whole dollars.",
        "",
        "Desk note. Watch financial activities through cash flow and the reserve level. The legal citation and the regulatory requirement sit on the card so the watch covers both.",
        "",
        "Column guide. Receipt lines are operating cash in. Payment lines are operating cash out. The reserve line is the operating reserve only. Opening bank cash, the sweep, and escrow are not that reserve.",
        "",
        f"Reserve level on the desk sheet  {c['res_s']}",
        f"Regulatory dollar requirement  {c['req_s']}",
        f"Regulatory ratio requirement  {c['pct_s']}",
        "Legal citation on the desk card",
        c["reg"],
        f"Period end {c['period']}",
        f"Desk date {c['prepared']}",
        "",
        "Watched operating cash flow",
        f"Lockbox receipts  {c['in1']}",
        f"Over-the-counter receipts  {c['in2']}",
        f"Wire receipts, operations  {c['in3']}",
        f"Operating inflow watched  {c['in_s']}",
        f"ACH payments, operations  {c['out1']}",
        f"Check payments, operations  {c['out2']}",
        f"Wire payments, operations  {c['out3']}",
        f"Operating outflow watched  {c['out_s']}",
        "",
        "Not the watched reserve",
        f"Prior day bank cash  {c['beg']}",
        f"Investment sweep  {c['xfer']}",
        f"Escrow deposits  {c['dep']}",
        f"Desk code {c['account']}",
    ])


def t_rollforward(c):
    return block([
        "Restricted reserve rollforward",
        c["entity"],
        f"Rollforward {c['sheet']}",
        f"Preparer {c['preparer']}",
        f"Fund rolled {c['fund']}",
        f"Period end {c['period']}",
        "Rollforward in whole dollars.",
        "",
        "Schedule note. Financial activities are rolled as operating cash flow. The reserve level is a separate ending line. The legal citation and the regulatory floor are printed at the foot for the monitoring file.",
        "",
        "Operating cash received during the rollforward",
        f"Recurring charges  {c['in1']}",
        f"One-time operating fees  {c['in2']}",
        f"Shared service reimbursements  {c['in3']}",
        f"Rollforward operating receipts  {c['in_s']}",
        "",
        "Operating cash paid during the rollforward",
        f"Salary and stipend payments  {c['out1']}",
        f"Materials for operations  {c['out2']}",
        f"Leased operating equipment  {c['out3']}",
        f"Rollforward operating payments  {c['out_s']}",
        "",
        "Memo lines that do not roll into the reserve",
        f"Starting cash in bank  {c['beg']}",
        f"Construction transfer  {c['xfer']}",
        f"Key deposits held  {c['dep']}",
        "",
        "Legal citation at the foot of the rollforward",
        c["reg"],
        f"Regulatory ratio at the foot  {c['pct_s']}",
        f"Ending operating reserve  {c['res_s']}",
        f"Dollar amount demanded for the reserve  {c['req_s']}",
        f"Rollforward id {c['account']}",
        f"Footed on {c['prepared']}",
    ])


def t_letter(c):
    return block([
        "Covenant compliance letter, schedules attached",
        f"Letter {c['sheet']}",
        c["entity"],
        f"From the controller office, {c['preparer']}",
        f"Regarding {c['fund']}",
        f"Period end {c['period']}",
        "Schedules in whole dollars.",
        "",
        "Body. Counsel asked for one file of financial activities: operating cash flow, the reserve level, and the legal citation. The regulatory ratio and the regulatory dollar amount are quoted from the covenant onto the schedules.",
        "",
        "Legal citation",
        c["reg"],
        f"Covenant dollar amount  {c['req_s']}",
        f"Pledged reserve account balance  {c['res_s']}",
        f"Letter date {c['prepared']}",
        f"Covenant ratio  {c['pct_s']}",
        "",
        "Attached cash flow, payments first",
        f"Operations payroll  {c['out1']}",
        f"Operations vendors  {c['out2']}",
        f"Operations insurance  {c['out3']}",
        f"Attached operating payments  {c['out_s']}",
        "",
        "Attached cash flow, receipts second",
        f"Program revenue  {c['in1']}",
        f"Service fees  {c['in2']}",
        f"Operating contributions  {c['in3']}",
        f"Attached operating receipts  {c['in_s']}",
        "",
        "Attached accounts excluded from the pledge",
        f"Beginning cash  {c['beg']}",
        f"Capital contribution transfer  {c['xfer']}",
        f"Tenant deposits  {c['dep']}",
        f"Letter file {c['account']}",
    ])


def t_blotter(c):
    return block([
        "Operating cash blotter",
        f"Blotter {c['sheet']}",
        f"Period end {c['period']}",
        f"Clerk {c['preparer']}",
        "Posting entity",
        c["entity"],
        f"Blotter fund {c['fund']}",
        "Blotter in whole dollars.",
        "",
        "Blotter note. Daily postings of financial activities roll to period cash-flow totals. The reserve level is a separate box. Legal and regulatory stamps come from the rule book so the treasurer can monitor the blotter against them.",
        "",
        "Code book. Window, mail, and electronic lines are operating receipts. Clearing lines are operating payments. The reserve box is the operating reserve. Opening drawer, the excluded transfer, and third-party deposits stay outside that box.",
        "",
        "Receipt postings, operations",
        f"Window collections  {c['in1']}",
        f"Mail collections  {c['in2']}",
        f"Electronic collections  {c['in3']}",
        f"Blotter receipts, operations  {c['in_s']}",
        "",
        "Payment postings, operations",
        f"Payroll clearing  {c['out1']}",
        f"Vendor clearing  {c['out2']}",
        f"Operating tax remittance  {c['out3']}",
        f"Blotter payments, operations  {c['out_s']}",
        "",
        f"Ratio stamp {c['pct_s']}",
        f"Reserve box ending balance  {c['res_s']}",
        "Legal stamp",
        c["reg"],
        f"Regulatory dollar stamp  {c['req_s']}",
        "",
        "Blotter lines parked outside the reserve box",
        f"Opening drawer and bank  {c['beg']}",
        f"Reserve-excluded transfer  {c['xfer']}",
        f"Third-party deposits  {c['dep']}",
        f"Blotter code {c['account']}",
        f"Stamped {c['prepared']}",
    ])


TEMPLATES = [
    t_committee,
    t_trustee,
    t_examiner,
    t_close,
    t_council,
    t_audit,
    t_liquidity,
    t_rollforward,
    t_letter,
    t_blotter,
]


def build_row(seed, i):
    buf = expand(seed, i)
    anchor = expand(seed, 0)
    entity, fund = ORGS[(u(anchor, 0) + i) % len(ORGS)]
    reg = REGS[(u(anchor, 4) + i) % len(REGS)]
    pidx = (u(anchor, 8) + i) % len(PERIODS)
    period = PERIODS[pidx]
    prepared = PERIODS[(pidx + 11) % len(PERIODS)]
    preparer = PREPARERS[(u(anchor, 12) + i) % len(PREPARERS)]
    layout = (u(anchor, 120) + i) % len(TEMPLATES)
    kind = i % 10
    inflow = 25000 + (u(buf, 4) % 900000)
    outflow = 20000 + (u(buf, 8) % 850000)
    reserve = 10000 + (u(buf, 12) % 500000)
    required = 8000 + (u(buf, 16) % 400000)
    pct = 5 + (u(buf, 20) % 71)
    if kind == 1:
        gap = 250 + (u(buf, 24) % 20000)
        if required > gap + 100:
            reserve = required - gap
        else:
            reserve = max(100, required // 3)
        if reserve >= required:
            reserve = required - 1
    elif kind == 2:
        reserve = required
    elif kind == 3:
        if outflow <= inflow:
            outflow = inflow + 1000 + (u(buf, 28) % 50000)
    elif kind == 4:
        pct = (8 + (u(buf, 20) % 60)) + 0.5
    elif kind == 5:
        pct = 100
    elif kind == 6:
        inflow = 3000 + (u(buf, 36) % 5000)
        outflow = 3000 + (u(buf, 40) % 4500)
        required = 1500 + (u(buf, 44) % 2500)
        reserve = 800 + (u(buf, 48) % 3200)
        pct = (5 + (u(buf, 20) % 40)) + 0.5
    elif kind == 7:
        reserve = -(400 + (u(buf, 52) % 25000))
    elif kind == 8:
        inflow = 1200000 + (u(buf, 56) % 4000000)
        outflow = 800000 + (u(buf, 60) % 3000000)
        reserve = 300000 + (u(buf, 64) % 2000000)
        required = 250000 + (u(buf, 68) % 1500000)
    elif kind == 9:
        reserve = required + 10000 + (u(buf, 72) % 200000)
    style = i % 3
    word = (i % 2 == 1) or (kind == 4)
    in_parts = split3(inflow, u(buf, 80), u(buf, 84))
    out_parts = split3(outflow, u(buf, 88), u(buf, 92))
    banned = {inflow, outflow, abs(reserve), required}
    beg = nudge(4000 + (u(buf, 96) % 250000), banned)
    xfer = nudge(2500 + (u(buf, 100) % 180000), banned | {beg})
    dep = nudge(900 + (u(buf, 104) % 90000), banned | {beg, xfer})
    acct = "RV-" + "".join(LETTERS[buf[160 + k] % len(LETTERS)] for k in range(4))
    c = {
        "entity": entity,
        "fund": fund,
        "reg": reg,
        "period": period,
        "prepared": prepared,
        "preparer": preparer,
        "sheet": str(i + 1),
        "account": acct,
        "pct_s": fmt_pct(pct, word),
        "in_s": fmt_amount(inflow, style),
        "out_s": fmt_amount(outflow, style),
        "res_s": fmt_amount(reserve, style),
        "req_s": fmt_amount(required, style),
        "in1": fmt_amount(in_parts[0], style),
        "in2": fmt_amount(in_parts[1], style),
        "in3": fmt_amount(in_parts[2], style),
        "out1": fmt_amount(out_parts[0], style),
        "out2": fmt_amount(out_parts[1], style),
        "out3": fmt_amount(out_parts[2], style),
        "beg": fmt_amount(beg, style),
        "xfer": fmt_amount(xfer, style),
        "dep": fmt_amount(dep, style),
    }
    text = TEMPLATES[layout](c)
    if isinstance(pct, float) and pct.is_integer():
        pct = int(pct)
    facts = {
        "entity_name": entity,
        "period_end": period,
        "operating_cash_inflow": inflow,
        "operating_cash_outflow": outflow,
        "reserve_balance": reserve,
        "reserve_requirement_pct": pct,
        "required_reserve": required,
        "regulation_cited": reg,
    }
    return {
        "id": f"v-t88-{i:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        row = build_row(args.seed, i)
        sys.stdout.write(json.dumps(row, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
