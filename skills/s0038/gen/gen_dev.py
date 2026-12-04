import argparse
import hashlib
import json
import datetime

FIRST = ["Marisol", "Tavian", "Odalys", "Henrik", "Priyanka", "Cassian", "Delphine", "Imran", "Yelena",
         "Bartholomew", "Ngozi", "Lucan", "Soledad", "Raffi", "Thandiwe", "Corwin", "Anneliese", "Jovan",
         "Mirela", "Dashiell", "Perpetua", "Kellan", "Zofia", "Emeric", "Rosalind", "Teodor", "Ines",
         "Gideon", "Alba", "Wendell"]
LAST = ["Quenby", "Brookmere", "Valdane", "Ostrand", "Pellham", "Tarrow", "Hollin", "Dunmore", "Sarkis",
        "Veltri", "Ashgrove", "Rennick", "Calloway", "Fenwick", "Lindqvist", "Marchetti", "Oyelaran",
        "Pruitt", "Stannard", "Whitcombe", "Yarrow", "Zeller", "Abernathy", "Bexley", "Corrigan",
        "Drummond", "Eastlake", "Fairbank", "Garrity", "Hargrove"]
EMP = ["Harlow Ridge Supply Co.", "Brightwater Logistics LLC", "Copperfield Dental Group",
       "Northgate Fabrication Inc.", "Larkspur Home Health", "Stonebridge Printing", "Alderwood Foods Inc.",
       "Meridian Freight Partners"]
DEPT = ["Shipping", "Assembly", "Front Office", "Maintenance", "Dispatch", "Kitchen", "Accounts", "Warehouse"]
RATES = [18.5, 21.0, 23.75, 26.0, 28.5, 31.0, 34.25, 40.0, 45.0]
HOURS = [80, 80, 80, 72, 76, 64, 40, 88]
OTH = [0, 0, 2, 4, 5.5, 8, 12.5]
RET_PCT = [3, 4, 5, 6, 8, 10, 12, 15, 4.5, 6.5, 7.5, 2]
HEALTH = [0.0, 45.0, 60.5, 95.0, 120.0, 150.25, 185.0, 210.0]
STATE = [0, 2, 3, 3.5, 4, 4.25, 4.95, 5, 5.75, 6]
GARN = [0.0, 0.0, 50.0, 75.0, 112.5, 180.4]
DUES = [0.0, 0.0, 18.0, 25.0, 32.5, 41.75]
BASES = [(168600.0, 2024), (160200.0, 2023), (147000.0, 2022), (142800.0, 2021), (176100.0, 2025)]
SS_CASES = ["full", "full", "partial", "none", "full", "partial", "full", "none", "full", "partial"]

LAB = {
    "reg": ["regular pay", "reg earnings", "base wages"],
    "ot": ["overtime pay", "OT pay", "overtime earnings"],
    "ytd": ["YTD SS wages", "Social Security wages paid year to date", "SS wages YTD"],
    "base": ["SS wage base", "Social Security wage base", "annual Social Security wage limit"],
    "health": ["health premium", "medical premium (Section 125)", "employee health insurance premium"],
    "garn": ["garnishment", "court-ordered wage garnishment", "wage garnishment (court order)"],
    "dues": ["union dues", "union membership dues", "dues for the union"],
    "state": ["state income tax rate", "state tax", "flat state withholding rate"],
    "filing": ["filing status", "W-4 filing status", "withholding status (W-4)"],
}
FILING_CUES = {"single": ["Single", "Single or Married filing separately"],
               "married": ["Married filing jointly", "Married"]}
RET_CUES = {"traditional": ["Traditional 401(k)", "pre-tax 401(k)"],
            "roth": ["Roth 401(k)", "after-tax 401(k)"]}


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def raw(self):
        h = hashlib.sha256("{}-{}-{}".format(self.seed, self.n, self.k).encode()).hexdigest()
        self.k += 1
        return int(h[:12], 16)

    def below(self, m):
        return self.raw() % m

    def choice(self, seq):
        return seq[self.below(len(seq))]

    def shuffle(self, seq):
        s = list(seq)
        for j in range(len(s) - 1, 0, -1):
            t = self.below(j + 1)
            s[j], s[t] = s[t], s[j]
        return s


def cap(s):
    return s[0].upper() + s[1:]


def pct(x, pw):
    t = format(x, "g")
    return t + " percent" if pw else t + "%"


def build_table(rng, single):
    k = 4 + rng.below(4)
    rates = [0, 10, 12, 22, 24, 32, 35][:k]
    if single:
        first = 25 * (12 + rng.below(30))
    else:
        first = 50 * (12 + rng.below(30))
    overs = [0, first]
    for _ in range(2, k):
        overs.append(overs[-1] + 50 * (8 + rng.below(30)))
    rows = []
    base = 0.0
    for idx in range(k):
        if idx > 0:
            base = round(base + (overs[idx] - overs[idx - 1]) * rates[idx - 1] / 100.0, 2)
        rows.append({"over": overs[idx], "base": float(base), "rate_pct": rates[idx]})
    return rows


def render_table(rng, title, rows, style, comma, pw):
    def mt(x):
        return format(x, ",.2f") if comma else format(x, ".2f")

    def it(x):
        return format(x, ",") if comma else str(x)
    if style == 0:
        hdr = rng.choice(["Over | Base | Rate", "Wages over | Base tax | Percent on excess",
                          "Over | Tax base | Pct"])
        lines = [title, hdr]
        for r in rows:
            lines.append("{} | {} | {}".format(it(r["over"]), mt(r["base"]), pct(r["rate_pct"], pw)))
        return "\n".join(lines)
    if style == 1:
        lines = [title]
        for r in rows:
            lines.append("Over {o}: {b} plus {p} of the excess over {o}".format(
                o=it(r["over"]), b=mt(r["base"]), p=pct(r["rate_pct"], pw)))
        return "\n".join(lines)
    parts = ["over {} owe {} plus {}".format(it(r["over"]), mt(r["base"]), pct(r["rate_pct"], pw))
             for r in rows]
    return title + ": wages " + "; ".join(parts) + "."


def build(seed, n_total, i):
    rng = Rng(seed, i)
    filing = "single" if (i + seed) % 2 == 0 else "married"
    ret = "traditional" if ((i + seed) // 2) % 2 == 0 else "roth"
    layout = (i + seed) % 3
    name_first = ((i // 3) % 2 == 0)
    name = rng.choice(FIRST) + " " + rng.choice(LAST)
    emp = rng.choice(EMP)
    dept = rng.choice(DEPT)
    eid = "E-" + str(1000 + rng.below(8999))
    chk = str(40000 + rng.below(9999))
    case_no = str(20 + rng.below(5)) + "-CV-" + str(1000 + rng.below(8999))
    local_no = 100 + rng.below(800)
    rate = rng.choice(RATES)
    hours = rng.choice(HOURS)
    oth = rng.choice(OTH)
    if i == 7:
        hours = 24
        oth = 0
    reg = round(hours * rate, 2)
    ot = round(oth * rate * 1.5, 2)
    gross = reg + ot
    rpct = rng.choice(RET_PCT)
    health = rng.choice(HEALTH)
    spct = rng.choice(STATE)
    garn = rng.choice(GARN)
    dues = rng.choice(DUES)
    base, year = rng.choice(BASES)
    fica = gross - health
    case = SS_CASES[(i + 3 * seed) % 10]
    if case == "full":
        ytd = float(800 + rng.below(int(base * 0.8) - 800)) + rng.below(100) / 100.0
    elif case == "partial":
        frac = (1 + rng.below(9)) / 10.0
        ytd = base - fica * frac
    else:
        ytd = base if rng.below(3) != 0 else base + 100.0 * (1 + rng.below(30))
    ytd = round(ytd, 2)
    single_rows = build_table(rng, True)
    married_rows = build_table(rng, False)

    facts = {
        "employee_name": name,
        "filing_status": filing,
        "regular_pay": float(reg),
        "overtime_pay": float(ot),
        "retirement_type": ret,
        "retirement_pct": rpct,
        "health_premium": float(health),
        "state_rate_pct": spct,
        "ytd_ss_wages": float(ytd),
        "ss_wage_base": float(base),
        "garnishment": float(garn),
        "union_dues": float(dues),
        "single_brackets": single_rows,
        "married_brackets": married_rows,
    }

    comma = rng.below(2) == 0
    dollar = rng.below(3) == 0
    pw = rng.below(3) == 0
    L = {}
    for key in LAB:
        L[key] = rng.choice(LAB[key])
    fcue = rng.choice(FILING_CUES[filing])
    rcue = rng.choice(RET_CUES[ret])
    d0 = datetime.date(year, 1, 5) + datetime.timedelta(days=14 * rng.below(26))
    dfmt = rng.below(3)
    if dfmt == 0:
        date = d0.isoformat()
    elif dfmt == 1:
        date = d0.strftime("%m/%d/%Y")
    else:
        date = d0.strftime("%d %b %Y")

    def mt(x):
        return format(x, ",.2f") if comma else format(x, ".2f")

    def ms(x):
        return "$" + mt(x) if dollar else mt(x)

    def sent(key, val, suffix=""):
        l = L[key]
        t = rng.below(3)
        if t == 0:
            return "The {} is {}{}.".format(l, val, suffix)
        if t == 1:
            return "{}: {}{}.".format(cap(l), val, suffix)
        return "Payroll shows {} of {}{}.".format(l, val, suffix)

    ptxt = pct(rpct, pw)
    stxt = pct(spct, pw)
    tshuffle = rng.below(2)
    ttitle_s = rng.choice(["Single", "Single or Married filing separately"])
    ttitle_m = rng.choice(["Married", "Married filing jointly"])

    def tables(styles):
        st = rng.choice(styles)
        a = render_table(rng, "Federal withholding table - " + ttitle_s + " (per pay period)",
                         single_rows, st, comma, pw)
        b = render_table(rng, "Federal withholding table - " + ttitle_m + " (per pay period)",
                         married_rows, st, comma, pw)
        return [a, b] if tshuffle == 0 else [b, a]

    parts = []
    if layout == 0:
        if name_first:
            parts.append("{} - ID {} - payroll register extract, {}, pay period ending {}".format(
                name, eid, emp, date))
        else:
            parts.append("{} PAYROLL REGISTER EXTRACT - pay period ending {} - check {}".format(
                emp.upper(), date, chk))
        pairs = [("Reg hrs", format(hours, ".2f")), ("Rate", mt(rate)), (cap(L["reg"]), mt(reg)),
                 ("OT hrs", format(oth, ".2f")), (cap(L["ot"]), mt(ot)), (cap(L["ytd"]), mt(ytd))]
        pairs = rng.shuffle(pairs)
        head = " | ".join(["Emp ID", "Employee", "Dept"] + [p[0] for p in pairs])
        row = " | ".join([eid, name, dept] + [p[1] for p in pairs])
        parts.append(head + "\n" + row)
        drows = [
            ("D10", cap(L["health"]), mt(health) + " per pay period",
             "Section 125 plan" if health > 0 else "waived"),
            ("D20", cap(L["garn"]), mt(garn) + " per pay period",
             ("order " + case_no) if garn > 0 else "none on file"),
            ("D30", cap(L["dues"]), mt(dues) + " per pay period",
             ("Local " + str(local_no)) if dues > 0 else "not a member"),
            ("D40", "401(k) deferral", "{}, {} of gross pay".format(rcue, ptxt), "plan 7"),
            ("D50", cap(L["filing"]), fcue, "Form W-4 on file"),
            ("D60", cap(L["state"]), stxt + " of taxable wages", "flat rate"),
            ("D70", cap(L["base"]), mt(base), "tax year " + str(year)),
        ]
        drows = rng.shuffle(drows)
        dl = ["DEDUCTION ELECTIONS AND TAX PARAMETERS", "Code | Deduction | Election / amount | Notes"]
        for r in drows:
            dl.append(" | ".join(r))
        parts.append("\n".join(dl))
        parts.extend(tables([0, 1]))
    elif layout == 1:
        if oth > 0:
            ots = "The employee also logged {} overtime hours, which produced {} of {}.".format(
                format(oth, "g"), L["ot"], ms(ot))
        else:
            ots = "No overtime was worked, so {} is {}.".format(L["ot"], ms(0.0))
        if name_first:
            p1 = "{} (employee {}, {}) is in this payroll run for {}, period ending {}. The register shows {} regular hours at {} an hour, giving {} of {}. {}".format(
                name, eid, dept, emp, date, format(hours, "g"), ms(rate), L["reg"], ms(reg), ots)
        else:
            p1 = "Payroll note for {}, period ending {}: the register shows {} (employee {}, {}) with {} regular hours at {} an hour, giving {} of {}. {}".format(
                emp, date, name, eid, dept, format(hours, "g"), ms(rate), L["reg"], ms(reg), ots)
        p2 = "On the W-4 the employee's {} is {}. The retirement election on file is {} at {} of gross pay.".format(
            L["filing"], fcue, rcue, ptxt)
        p3 = " ".join([sent("health", ms(health), " per pay period"),
                       sent("garn", ms(garn), " per pay period"),
                       sent("dues", ms(dues), " per pay period")])
        p4 = " ".join([sent("state", stxt, " of taxable wages"),
                       sent("ytd", ms(ytd), " before this paycheck"),
                       sent("base", ms(base), " for " + str(year))])
        mid = rng.shuffle([p2, p3, p4])
        parts.append(p1)
        parts.extend(mid)
        parts.extend(tables([1, 2]))
    else:
        if name_first:
            parts.append("{} - pay period packet for {}, period ending {}, check {}".format(
                name, emp, date, chk))
        else:
            parts.append("PAY PERIOD PACKET - {} - period ending {} - check {}".format(emp, date, chk))
        pairs = [("Reg hrs", format(hours, ".2f")), ("Rate", mt(rate)), (cap(L["reg"]), mt(reg)),
                 ("OT hrs", format(oth, ".2f")), (cap(L["ot"]), mt(ot))]
        pairs = rng.shuffle(pairs)
        head = " | ".join(["Emp ID", "Employee", "Dept"] + [p[0] for p in pairs])
        row = " | ".join([eid, name, dept] + [p[1] for p in pairs])
        parts.append("DOCUMENT 1 of 5 - PAYROLL REGISTER LINE\n" + head + "\n" + row)
        parts.append("DOCUMENT 2 of 5 - BENEFITS ENROLLMENT CONFIRMATION\n"
                     "Confirmation for {emp}, plan year {yr}. Employee {nm}: {fl} {fc} per Form W-4. "
                     "Retirement: {rc}, {pt} of gross pay each period. {hl}: {ha} per pay period.".format(
                         emp=emp, yr=year, nm=name, fl=cap(L["filing"]), fc=fcue, rc=rcue, pt=ptxt,
                         hl=cap(L["health"]), ha=ms(health)))
        gn = "" if garn > 0 else " (no order on file)"
        dn = (" (Local " + str(local_no) + ")") if dues > 0 else " (not a member)"
        gl = ("{} (order {}): {} per pay period.".format(cap(L["garn"]), case_no, ms(garn))
              if garn > 0 else "{}: {} per pay period{}.".format(cap(L["garn"]), ms(garn), gn))
        parts.append("DOCUMENT 3 of 5 - DEDUCTION ORDERS AND LEDGER NOTES\n" + gl + "\n"
                     + "{}{}: {} per pay period, remitted monthly.".format(cap(L["dues"]), dn, ms(dues)))
        parts.append("DOCUMENT 4 of 5 - TAX PARAMETERS FOR {}\n".format(year)
                     + "{}: {} of taxable wages. {} through the prior check: {}. {}: {}.".format(
                         cap(L["state"]), stxt, cap(L["ytd"]), ms(ytd), cap(L["base"]), ms(base)))
        tb = tables([0, 2])
        parts.append("DOCUMENT 5 of 5 - FEDERAL WITHHOLDING TABLES\n" + tb[0] + "\n\n" + tb[1])
    return "\n\n".join(parts), facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        text, facts = build(a.seed, a.per_task, i)
        row = {"id": "d-s{}-t38-{:02d}".format(a.seed, i), "sample_no": 38,
               "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
