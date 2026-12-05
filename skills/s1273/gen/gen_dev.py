import argparse
import calendar
import hashlib
import json
from datetime import date, timedelta

FIRST = ["Marta", "Devon", "Priya", "Tomas", "Lena", "Omar", "Chloe", "Idris", "Nadia", "Felix", "Rosa", "Hugo",
         "Yuki", "Carlos", "Ingrid", "Samir", "Tessa", "Boris", "Amara", "Leon", "Greta", "Ravi", "Mina", "Dario"]
LAST = ["Olsen", "Whitaker", "Nakamura", "Duarte", "Brandt", "Okafor", "Lindqvist", "Pereira", "Hollis", "Varga",
        "Mendez", "Quinn", "Rasmussen", "Teague", "Abbasi", "Kovacs", "Fontaine", "Sandoval", "Ellison", "Marsh",
        "Novak", "Castillo", "Barlow", "Hasegawa"]
W1 = ["Harbor", "Cedar", "Summit", "Maple", "Granite", "Willow", "Lakeside", "Northgate", "Prairie", "Copper",
      "Bluebird", "Ironwood", "Riverbend", "Falcon", "Juniper", "Meadow", "Silverline", "Redwood", "Quarry", "Beacon"]
W2 = ["Supply", "Logistics", "Dental", "Printing", "Machine", "Foods", "Builders", "Textile", "Freight", "Hardware",
      "Analytics", "Bakery", "Landscaping", "Electric", "Pharmacy", "Optical"]
SUF = ["Co", "LLC", "Inc", "Ltd", "Group", "Partners"]

QC = {"Q1": ["first quarter", "Q1", "Jan-Mar"], "Q2": ["second quarter", "Q2", "Apr-Jun"],
      "Q3": ["third quarter", "Q3", "Jul-Sep"], "Q4": ["fourth quarter", "Q4", "Oct-Dec"]}
QEND = {"Q1": 3, "Q2": 6, "Q3": 9, "Q4": 12}
DEP = {"monthly": ["monthly depositor", "monthly schedule"], "semiweekly": ["semiweekly depositor", "semiweekly schedule"]}

REQ = [
    "Please prepare the quarterly Form 941 and the state unemployment return from this, and file whichever is not already on file.",
    "Work request: complete the federal and state payroll tax returns for the period below and log the filing status of each.",
    "Task for payroll: prepare the returns, file whatever is still outstanding, and report each return's status.",
    "Need the 941 and the state UI contribution report prepared and filed for this quarter; confirm where each one stands.",
    "Prepare and file the payroll tax returns for this quarter; the register, rates and filing log are included.",
]


def H(seed, n, tag, mod):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return int.from_bytes(d[:8], "big") % mod


def pct(x, style):
    s = f"{x:.2f}".rstrip("0")
    if s.endswith("."):
        s += "0"
    return s + "%" if style == 0 else s + " percent"


def mk(cm, commas, dollar):
    def M(c):
        d = c // 100
        ds = f"{d:,}" if commas else str(d)
        s = f"{ds}.{c % 100:02d}" if cm else ds
        return ("$" if dollar else "") + s
    return M


def val(c):
    return c // 100 if c % 100 == 0 else round(c / 100, 2)


def split(total_c, weights, U):
    tu = total_c // U
    sw = sum(weights)
    parts = [tu * w // sw for w in weights[:-1]]
    parts.append(tu - sum(parts))
    return [p * U for p in parts]


def last_day(y, m):
    return calendar.monthrange(y, m)[1]


def filed(scn, qe, due, h):
    if scn == 0:
        offs = [3, 8, 14, 20, 26, (due - qe).days]
        return str(qe + timedelta(days=offs[h % 6]))
    if scn == 1:
        offs = [1, 2, 6, 15, 29, 45]
        return str(due + timedelta(days=offs[h % 6]))
    return "none"


def build(seed, n):
    g = lambda tag, mod: H(seed, n, tag, mod)
    qi = (n + seed) % 4
    q = ["Q1", "Q2", "Q3", "Q4"][qi]
    qcue = QC[q][g("qc", 3)]
    year = 2023 + g("yr", 4)
    m = QEND[q]
    qe = date(year, m, last_day(year, m))
    dy, dm = (year + 1, 1) if m == 12 else (year, m + 1)
    due = date(dy, dm, last_day(dy, dm))
    fed_scn = (n + n // 3 + seed) % 3
    st_scn = (2 * n + n // 2 + seed) % 3
    fd = filed(fed_scn, qe, due, g("fh", 6))
    sd = filed(st_scn, qe, due, g("sh", 6))
    dep = "monthly" if (n // 2 + n + seed) % 2 == 0 else "semiweekly"
    depcue = DEP[dep][g("dc", 2)]
    layout = (n + seed) % 3

    name = f"{W1[g('n1', len(W1))]} {W2[g('n2', len(W2))]} {SUF[g('n3', len(SUF))]}"
    ab = g("ab", 2) == 0
    cm = g("cm", 3) == 0
    commas = g("cmm", 2) == 0
    dollar = g("dl", 3) == 0
    ps = g("ps", 2)
    nf = g("nf", 2) == 0
    M = mk(cm, commas, dollar)
    U = 1 if cm else 100

    E = 8 + g("E", 55)
    avg = 3000 + g("avg", 11000)
    fica_c = E * avg * 100 + ((1 + g("fc", 99)) if cm else 0)
    if g("df", 2) == 0:
        p = 2 + g("dp", 5)
        wsw_c = (fica_c - fica_c * p // 100) // U * U
    else:
        wsw_c = fica_c
    fit_c = (wsw_c * (8 + g("fp", 9)) // 100) // U * U
    ss = [6.2, 6.2, 6.2, 6.0, 4.2][g("ss", 5)]
    med = [1.45, 1.45, 1.45, 1.5][g("md", 4)]
    fr = [0.6, 0.6, 0.6, 0.9, 1.2, 1.5][g("fr", 6)]
    sr = round(0.5 + g("sr", 650) / 100, 2)
    if g("sr1", 2) == 0:
        sr = round(sr, 1)
    base = 7000
    fica_d = fica_c // 100
    lo, hi = {0: (85, 100), 1: (30, 60), 2: (5, 25), 3: (0, 8)}[qi]
    frac = lo + g("ff", hi - lo + 1)
    if qi == 3 and g("fz", 3) == 0:
        frac = 0
    ftw_d = min(fica_d, E * base) * frac // 100
    stb = [7000, 8000, 9000, 12000, 14000, 25000][g("sb", 6)]
    lo2, hi2 = {0: (80, 100), 1: (50, 90), 2: (25, 70), 3: (10, 50)}[qi]
    stw_d = min(fica_d, E * stb) * (lo2 + g("sf", hi2 - lo2 + 1)) // 100
    ftw_c, stw_c, base_c = ftw_d * 100, stw_d * 100, base * 100

    k = 3 + g("k", 3)
    fi, la = g("fi", len(FIRST)), g("la", len(LAST))
    emps = [f"{FIRST[(fi + i * 5) % len(FIRST)]} {LAST[(la + i * 7) % len(LAST)]}" for i in range(k)]
    weights = [10 + g(f"w{i}", 25) for i in range(k + 1)]
    rows_fica = split(fica_c, weights, U)
    rows_wsw = split(wsw_c, weights, U)
    rows_fit = split(fit_c, weights, U)

    if ab:
        L = dict(fica="FICA wages", wsw="taxable wages (W/H)", fit="FIT withheld", suta="SUTA", ss="SS")
    else:
        L = dict(fica="Social Security and Medicare wages", wsw="wages subject to withholding",
                 fit="federal income tax withheld", suta="State unemployment", ss="Social Security")
    qtxt = f"{qcue} {year}"
    req = REQ[g("rq", len(REQ))]
    req_top = (not nf) and g("rt", 2) == 0
    P = lambda x: pct(x, ps)
    fed_name = ["Form 941 (federal)", "Federal quarterly return"][g("fn", 2)]
    st_name = ["State unemployment report", "State UI contribution return"][g("sn", 2)]

    if layout == 0:
        if nf:
            head = f"{name} | Payroll register summary | {qtxt} | quarter ended {qe}"
        else:
            head = f"Payroll register summary prepared for {name} | {qtxt} | quarter ended {qe}"
        cols = [("fica", rows_fica, fica_c), ("wsw", rows_wsw, wsw_c), ("fit", rows_fit, fit_c)]
        perm = g("perm", 6)
        orders = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]]
        cols = [cols[i] for i in orders[perm]]
        lines = [head, "", "Employee | " + " | ".join(L[c[0]] for c in cols)]
        for i, e in enumerate(emps):
            lines.append(f"{e} | " + " | ".join(M(c[1][i]) for c in cols))
        lines.append(f"All other employees ({E - k}) | " + " | ".join(M(c[1][k]) for c in cols))
        lines.append(f"TOTAL ({E} employees) | " + " | ".join(M(c[2]) for c in cols))
        lines += ["", "Employer tax parameters", "Tax | Wage basis | Rate | Note",
                  f"{L['ss']} | {L['fica']} per register | {P(ss)} | employee share and employer share each",
                  f"Medicare | {L['fica']} per register | {P(med)} | employee share and employer share each",
                  f"FUTA | {M(ftw_c)} taxable | {P(fr)} net | base {M(base_c)} per employee",
                  f"{L['suta']} | {M(stw_c)} taxable | {P(sr)} | employer contribution",
                  "", f"Deposit status on file: {depcue}. Employees paid this quarter: {E}.", "",
                  "Filing log", "Return | Filed date | Method",
                  f"{fed_name} | {fd} | e-file", f"{st_name} | {sd} | state portal"]
        if req_top:
            lines = [req, ""] + lines
        else:
            lines += ["", req]
        return "\n".join(lines), dict(q=q, qe=qe, fd=fd, sd=sd, dep=dep), dict(
            fica=fica_c, wsw=wsw_c, fit=fit_c, ss=ss, med=med, fr=fr, sr=sr, base=base_c, ftw=ftw_c, stw=stw_c, name=name)

    if layout == 1:
        if nf:
            intro = f"{name} closed its {qtxt} payroll with the quarter ending {qe}."
        else:
            intro = f"For the quarter ending {qe} ({qtxt}), the payroll office is wrapping up the returns for {name}."
        if ab:
            reg = f"The register totals show FICA wages of {M(fica_c)}, wages subject to withholding of {M(wsw_c)} and FIT withheld of {M(fit_c)} across {E} employees."
        else:
            reg = f"Across {E} employees the register shows Social Security and Medicare wages of {M(fica_c)}, wages subject to withholding of {M(wsw_c)}, and federal income tax withheld of {M(fit_c)}."
        rate = f"{L['ss']} is charged at {P(ss)} and Medicare at {P(med)}, each to both the employee and the employer."
        futa = f"For FUTA the base is {M(base_c)} per employee, {M(ftw_c)} of wages was taxable this quarter, and the net rate is {P(fr)}."
        state = f"{L['suta']} is assessed at {P(sr)} on {M(stw_c)} of state taxable wages."
        if depcue.endswith("depositor"):
            depS = f"The company is a {depcue}."
        else:
            depS = f"The company deposits on the {depcue}."
        fill = f"{emps[0]} and {emps[1]} were the highest paid this quarter at {M(rows_fica[0])} and {M(rows_fica[1])} in FICA wages."
        mid = {"reg": reg, "rate": rate, "futa": futa, "state": state, "dep": depS, "fill": fill}
        keys = sorted(mid, key=lambda x: H(seed, n, "o" + x, 1000))
        fs = f"The Form 941 was filed on {fd}." if fd != "none" else "The Form 941 filed date is none, so nothing has gone to the IRS yet."
        ss2 = f"The state return was filed on {sd}." if sd != "none" else "The state return filed date is none."
        parts = [intro] + [mid[x] for x in keys] + [fs, ss2]
        if req_top:
            parts = [req] + parts
        else:
            parts = parts + [req]
        return " ".join(parts), dict(q=q, qe=qe, fd=fd, sd=sd, dep=dep), dict(
            fica=fica_c, wsw=wsw_c, fit=fit_c, ss=ss, med=med, fr=fr, sr=sr, base=base_c, ftw=ftw_c, stw=stw_c, name=name)

    # packet layout
    if nf:
        top = f"{name}\nPayroll tax return packet - {qtxt}"
    else:
        top = f"Payroll tax return packet for {name} - {qtxt}"
    d1 = ("=== Document 1: Payroll register summary ===\n"
          f"Period ending {qe}. Totals for {E} employees: {L['fica']} {M(fica_c)}; {L['wsw']} {M(wsw_c)}; {L['fit']} {M(fit_c)}.\n"
          f"Largest pay line: {emps[0]} at {M(rows_fica[0])} in FICA wages.")
    d2 = ("=== Document 2: Tax parameter sheet ===\n"
          f"{L['ss']} {P(ss)} and Medicare {P(med)}, employee and employer each. "
          f"FUTA net rate {P(fr)} on the first {M(base_c)} per employee; FUTA taxable wages this quarter {M(ftw_c)}. "
          f"{L['suta']} rate {P(sr)}, state taxable wages {M(stw_c)}.\n"
          f"Deposit schedule on file: {depcue}.")
    d3 = ("=== Document 3: Filing calendar extract ===\n"
          f"{fed_name}: filed date {fd}; transmitted by e-file.\n"
          f"{st_name}: filed date {sd}; state portal.")
    d4 = f"=== Document 4: Note from payroll supervisor ===\n{req} Headcount this quarter was {E}."
    return "\n\n".join([top, d1, d2, d3, d4]), dict(q=q, qe=qe, fd=fd, sd=sd, dep=dep), dict(
        fica=fica_c, wsw=wsw_c, fit=fit_c, ss=ss, med=med, fr=fr, sr=sr, base=base_c, ftw=ftw_c, stw=stw_c, name=name)


def row(seed, n):
    text, a, b = build(seed, n)
    facts = {
        "employer": {"legal_name": b["name"]},
        "quarter": a["q"],
        "wages_subject_to_withholding": val(b["wsw"]),
        "fica_wages": val(b["fica"]),
        "federal_income_tax_withheld": val(b["fit"]),
        "social_security_rate": b["ss"],
        "medicare_rate": b["med"],
        "futa_wage_base": val(b["base"]),
        "futa_taxable_wages": val(b["ftw"]),
        "futa_rate": b["fr"],
        "state_unemployment_rate": b["sr"],
        "state_taxable_wages": val(b["stw"]),
        "deposit_schedule": a["dep"],
        "quarter_end_date": str(a["qe"]),
        "federal_return_filed_date": a["fd"],
        "state_return_filed_date": a["sd"],
    }
    return {"id": f"d-s{seed}-t1273-{n:02d}", "sample_no": 1273, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        r = row(a.seed, n)
        key = " ".join(r["input"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        print(json.dumps(r))


if __name__ == "__main__":
    main()
