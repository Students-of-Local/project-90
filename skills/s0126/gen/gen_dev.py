import argparse
import hashlib
import json


class Rng:
    def __init__(self, key):
        self.key = key
        self.i = 0

    def u(self):
        h = hashlib.sha256((self.key + "-" + str(self.i)).encode()).digest()
        self.i += 1
        return int.from_bytes(h[:8], "big")

    def r(self, a, b):
        return a + self.u() % (b - a + 1)

    def ch(self, seq):
        return seq[self.u() % len(seq)]

    def p(self, pct):
        return self.u() % 100 < pct


def shuf(R, lst):
    l = list(lst)
    for i in range(len(l) - 1, 0, -1):
        j = R.u() % (i + 1)
        l[i], l[j] = l[j], l[i]
    return l


def split(R, total, k):
    ws = [R.r(2, 10) for _ in range(k)]
    s = sum(ws)
    parts = [total * w // s for w in ws[:-1]]
    parts.append(total - sum(parts))
    return parts


def fmt(v, comma, usd):
    s = "{:,}".format(abs(v)) if comma else str(abs(v))
    if v < 0:
        return "-" + s
    return ("$" + s) if usd else s


PREF = ["Harbor", "Cedar Valley", "Maple Grove", "Riverbend", "Summit Ridge", "Lakeshore",
        "Pinecrest", "Granite Falls", "Oak Hollow", "Prairie Wind", "Copper Basin",
        "Willow Creek", "Stonebridge", "Eastgate", "Meadowbrook", "Juniper Point", "Fairmount"]
SUF = ["Savings Bank", "Trust Co.", "National Bank", "Community Bank", "Bank & Trust",
       "Farmers Bank", "Federal Savings Bank"]
DATES = ["December 31, 2022", "June 30, 2023", "March 31, 2024", "September 30, 2023",
         "December 31, 2023", "June 30, 2024"]
B1 = ["Alder Ridge", "Bluff Point", "Cinder Mill", "Dunmore", "Elm Street", "Fallow Creek", "Garnet", "Hollis"]
B2 = ["Farms LLC", "Supply Inc.", "Logistics Co.", "Machining LLC", "Foods Inc.", "Builders LLC"]
PRODS = {
    "commercial": ["term loan", "revolving line of credit", "equipment note",
                   "owner-occupied real estate note", "working capital line"],
    "residential": ["1-4 family first lien", "home equity line", "1-4 family second lien",
                    "construction-to-permanent"],
    "consumer": ["new vehicle note", "used vehicle note", "installment loan", "personal line"],
}
CUES = {
    "loan_type": {"commercial": ["commercial", "C&I"], "residential": ["residential", "mortgage"],
                  "consumer": ["consumer", "auto"]},
    "doc": {"complete": ["documentation complete", "fully documented"],
            "deficient": ["documentation deficient", "missing items"]},
    "coll": {"perfected": ["perfected", "recorded lien"],
             "unperfected": ["unperfected", "lien not recorded"]},
}
MISS = ["appraisal", "insurance certificate", "financial statements", "guaranty", "title search"]
LBL = {
    "cash": ["Cash and due from banks", "Cash & due from banks", "Cash and balances due from depository institutions"],
    "sec": ["Investment securities", "Investment securities, carrying value", "Securities held, carrying value"],
    "nl": ["Net loans", "Loans, net of allowance", "Net loans and leases"],
    "prem": ["Premises and equipment, net", "Premises & equipment (net)", "Bank premises and fixed assets, net"],
    "oa": ["Other assets", "All other assets"],
    "dep": ["Total deposits", "Deposits"],
    "bor": ["Borrowings and fed funds purchased", "Borrowed funds and federal funds purchased", "Borrowings"],
    "ol": ["Other liabilities", "Accrued interest and other liabilities"],
    "eq": ["Total stockholders' equity", "Total equity capital", "Stockholders' equity"],
    "ta": ["Total assets", "TOTAL ASSETS"],
    "tl": ["Total liabilities", "TOTAL LIABILITIES"],
    "ii": ["Total interest income", "Interest income, total"],
    "ie": ["Total interest expense", "Interest expense, total"],
    "nii": ["Total noninterest income", "Total non-interest income"],
    "nie": ["Total noninterest expense", "Total non-interest expense"],
    "ni": ["Net income", "Net income (as reported)", "Net income per statement"],
    "cnt": ["Files sampled", "Number of loan files", "Loan files listed (qty)"],
    "gross": ["Total gross principal", "Register total, gross balances", "Gross loan file total"],
    "allow": ["Allowance for loan and lease losses", "ALLL", "Allowance for loan and lease losses (ALLL)"],
}


def build(seed, n):
    R = Rng("%d-%d" % (seed, n))
    layout = (n + seed) % 3
    name = R.ch(PREF) + " " + R.ch(SUF)
    date = R.ch(DATES)
    comma = R.p(50)
    usd = (layout != 0) and R.p(40)
    name_first = R.p(50)
    ltype = R.ch(["commercial", "residential", "consumer"])
    doc = R.ch(["complete", "deficient"])
    coll = R.ch(["perfected", "unperfected"])
    tcue = R.ch(CUES["loan_type"][ltype])
    dcue = R.ch(CUES["doc"][doc])
    ccue = R.ch(CUES["coll"][coll])
    F = lambda v: fmt(v, comma, usd)
    sg = lambda: 1 if R.p(50) else -1
    L = {k: R.ch(v) for k, v in LBL.items()}
    ytd = R.ch(["YTD", "year to date", "12 months"])

    # loan register
    nl = R.r(4, 9)
    bals = [R.r(300, 9000) for _ in range(nl)]
    G = sum(bals)
    allow = max(1, round(G * R.r(8, 22) / 1000))
    net_true = G - allow
    loan_ok = R.p(50)
    if loan_ok:
        nls = net_true
    else:
        nls = net_true + sg() * R.ch([1, 5, 40, 180, 450, 1200, 2600])
    kd = R.r(0, nl - 1)
    kc = R.r(0, nl - 1)
    loans = []
    for i in range(nl):
        if ltype == "commercial":
            bor_name = R.ch(B1) + " " + R.ch(B2)
        else:
            bor_name = "Obligor " + str(R.r(1000, 9999))
        orig = "%d-%02d-%02d" % (R.r(2016, 2023), R.r(1, 12), R.r(1, 28))
        if doc == "deficient" and i == kd:
            chk = "5/7 no " + R.ch(MISS)
        else:
            chk = "7/7"
        if coll == "unperfected" and i == kc:
            cf = "not filed"
        else:
            cf = "filed " + orig[:4] + "-" + "%02d-%02d" % (R.r(1, 12), R.r(1, 28))
        loans.append({"id": "LN-%d" % R.r(1000, 9999), "b": bor_name, "prod": R.ch(PRODS[ltype]),
                      "orig": orig, "mat": R.r(2025, 2046), "bal": bals[i], "chk": chk, "cf": cf})

    # balance sheet
    cash = max(1, round(net_true * R.r(4, 12) / 100))
    sec = max(2, round(net_true * R.r(15, 50) / 100))
    prem = max(1, round(net_true * R.r(2, 5) / 100))
    oa = max(1, round(net_true * R.r(1, 5) / 100))
    TAt = cash + sec + nls + prem + oa
    dep = round(TAt * R.r(78, 88) / 100)
    bor = round(TAt * R.r(2, 8) / 100)
    ol = round(TAt * R.r(1, 2) / 100)
    TLt = dep + bor + ol
    Et = TAt - TLt
    tot_bad = R.p(35)
    if tot_bad:
        abad = R.p(60)
        lbad = (not abad) or R.p(40)
        TAs = TAt + (sg() * R.r(5, 900) if abad else 0)
        TLs = TLt + (sg() * R.r(5, 900) if lbad else 0)
        Es = Et + sg() * R.ch([1, 3, 25, 140, 380, 700])
        if TAs - TLs - Es == 0:
            Es += 2
    else:
        TAs, TLs = TAt, TLt
        if R.p(50):
            Es = Et
        else:
            Es = Et + sg() * R.ch([1, 3, 25, 140, 380, 700])
    # income
    ii = max(20, round(TAt * R.r(38, 62) / 1000))
    ie = round(ii * R.r(20, 45) / 100)
    nii = max(5, round(TAt * R.r(4, 9) / 1000))
    if R.p(12):
        nie = ii - ie + nii + R.r(50, 600)
    else:
        nie = max(5, round(TAt * R.r(18, 28) / 1000))
    ni_true = ii - ie + nii - nie
    if R.p(60):
        ni = ni_true
    else:
        ni = ni_true + sg() * R.ch([1, 10, 45, 130, 320])
    if ni == 0:
        ni = 7

    # sub-components
    afs, htm = split(R, sec, 2)
    d1, d2 = split(R, dep, 2)
    e1, e2 = split(R, max(Es, 2), 2)
    i1, i2, i3 = split(R, ii, 3)
    ie1, ie2 = split(R, ie, 2) if ie >= 2 else (ie, 0)
    n1, n2 = split(R, nii, 2) if nii >= 2 else (nii, 0)
    x1, x2, x3 = split(R, nie, 3)

    facts = {
        "institution": {"name": name},
        "balance_sheet": {
            "cash_and_due": cash, "securities": sec, "net_loans_stated": nls, "premises": prem,
            "other_assets": oa, "deposits": dep, "borrowings": bor, "other_liabilities": ol,
            "equity_stated": Es, "total_assets_stated": TAs, "total_liabilities_stated": TLs},
        "loans": {"loan_file_count": nl, "loan_file_gross_total": G, "allowance": allow,
                  "loan_type": ltype, "documentation_status": doc, "collateral_status": coll},
        "income_expense": {"interest_income": ii, "interest_expense": ie, "noninterest_income": nii,
                           "noninterest_expense": nie, "net_income_stated": ni},
    }

    low = lambda k: L[k].lower()

    if layout == 0:
        out = []
        if name_first:
            out.append(name + " - examination workpaper 3B: statement of condition, income and expense accounts, loan file review")
        else:
            out.append("EXAMINATION WORKPAPER 3B - statement of condition, income and expense accounts, loan file review")
            out.append("Institution examined: " + name)
        out.append("Balance sheet date " + date + ". Dollar amounts in thousands.")
        out.append("")

        def row(label, v, ind=0):
            return (" " * ind + label).ljust(56) + F(v).rjust(12)

        def block(items, tl, tv, top):
            body = []
            for lb, v, subs in items:
                body.append(row(lb, v))
                for sl, sv in subs:
                    body.append(row(sl, sv, 4))
            t = row(tl, tv)
            return [t] + body if top else body + [t]

        aitems = [(L["cash"], cash, []), (L["sec"], sec, [("- available for sale", afs), ("- held to maturity", htm)]),
                  (L["nl"], nls, []), (L["prem"], prem, []), (L["oa"], oa, [])]
        if R.p(35):
            aitems = shuf(R, aitems)
        out.append("A. STATEMENT OF CONDITION - ASSETS")
        out += block(aitems, L["ta"], TAs, R.p(30))
        out.append("")
        out.append("B. LIABILITIES AND CAPITAL")
        litems = [(L["dep"], dep, [("- demand deposits", d1), ("- savings and time deposits", d2)]),
                  (L["bor"], bor, []), (L["ol"], ol, [])]
        out += block(litems, L["tl"], TLs, R.p(30))
        out += block([(L["eq"], Es, [("- common stock and surplus", e1), ("- retained earnings", e2)])],
                     "Memo: capital accounts" if False else L["eq"] + " (see detail)", Es, True)[1:]
        out.append("")
        out.append("C. INCOME AND EXPENSE ACCOUNTS (" + ytd + ")")
        out.append(row("Interest and fees on loans", i1, 4))
        out.append(row("Interest on securities", i2, 4))
        out.append(row("Other interest income", i3, 4))
        out.append(row(L["ii"], ii))
        out.append(row("Interest on deposits", ie1, 4))
        out.append(row("Interest on borrowings", ie2, 4))
        out.append(row(L["ie"], ie))
        out.append(row("Service charges on deposit accounts", n1, 4))
        out.append(row("Other fee income", n2, 4))
        out.append(row(L["nii"], nii))
        out.append(row("Salaries and employee benefits", x1, 4))
        out.append(row("Occupancy and equipment", x2, 4))
        out.append(row("Other operating expense", x3, 4))
        out.append(row(L["nie"], nie))
        out.append(row(L["ni"], ni))
        out.append("")
        out.append("D. LOAN DOCUMENTATION REGISTER - register type: " + tcue)
        out.append("Loan no  Obligor                   Product                       Opened      Mat.  Gross prin.  Checklist                Collateral filing")
        for ln in loans:
            out.append(ln["id"].ljust(9) + ln["b"].ljust(26) + ln["prod"].ljust(30) + ln["orig"].ljust(12)
                       + str(ln["mat"]).ljust(6) + F(ln["bal"]).rjust(10) + "  " + ln["chk"].ljust(24) + ln["cf"])
        out.append(row(L["cnt"], nl))
        out.append(row(L["gross"] + " (register total line)", G))
        out.append(row(L["allow"], allow))
        out.append("File review result: " + dcue)
        out.append("Collateral review result: " + ccue)
        out.append("Loans held for sale: none. Off-balance-sheet commitments are outside this schedule.")
        text = "\n".join(out)

    elif layout == 1:
        if name_first:
            p1 = name + " was examined as of " + date + "; every amount below is in thousands of dollars. "
        else:
            p1 = "For this examination of " + name + " as of " + date + ", every amount below is in thousands of dollars. "
        p1 += ("The statement of condition lists " + low("cash") + " of " + F(cash) + ", " + low("sec") + " of " + F(sec)
               + " (available for sale " + F(afs) + ", held to maturity " + F(htm) + "), " + low("nl") + " of " + F(nls)
               + ", " + low("prem") + " of " + F(prem) + " and " + low("oa") + " of " + F(oa) + ". "
               + L["ta"].capitalize() + " is printed as " + F(TAs) + ". On the funding side, " + low("dep") + " are " + F(dep)
               + " (demand " + F(d1) + ", savings and time " + F(d2) + "), " + low("bor") + " are " + F(bor)
               + " and " + low("ol") + " are " + F(ol) + "; " + low("tl") + " are printed as " + F(TLs) + " and "
               + low("eq") + " as printed is " + F(Es) + " (common stock and surplus " + F(e1) + ", retained earnings " + F(e2) + ").")
        p2 = ("The income and expense listing (" + ytd + ") shows interest and fees on loans of " + F(i1)
              + ", interest on securities of " + F(i2) + " and other interest income of " + F(i3) + ", which the listing totals as "
              + low("ii") + " " + F(ii) + ". Interest on deposits was " + F(ie1) + " and interest on borrowings " + F(ie2)
              + ", for " + low("ie") + " of " + F(ie) + ". Service charges of " + F(n1) + " and other fee income of " + F(n2)
              + " are carried as " + low("nii") + " of " + F(nii) + ", against " + low("nie") + " of " + F(nie)
              + " (salaries and benefits " + F(x1) + ", occupancy and equipment " + F(x2) + ", other operating expense " + F(x3)
              + "). " + L["ni"] + " is stated at " + F(ni) + ".")
        lr = "; ".join(ln["id"] + " (" + ln["b"] + ", " + ln["prod"] + ", opened " + ln["orig"] + ", matures " + str(ln["mat"])
                        + ", principal " + F(ln["bal"]) + ", checklist " + ln["chk"] + ", collateral " + ln["cf"] + ")" for ln in loans)
        p3 = ("The " + tcue + " loan documentation register lists " + str(nl) + " loan files: " + lr + ". The register total line prints gross principal of "
              + F(G) + ", and the allowance for loan and lease losses is " + F(allow) + ". File review result: " + dcue
              + ". Collateral status: " + ccue + ". Loans held for sale were not part of the sample.")
        text = p1 + "\n\n" + p2 + "\n\n" + p3

    else:
        out = []
        if name_first:
            out.append(name + " - supervisory examination packet (4 documents)")
        else:
            out.append("SUPERVISORY EXAMINATION PACKET (4 documents)")
        out.append("")
        out.append("=== DOC 1 of 4: TRANSMITTAL MEMO ===")
        if name_first:
            out.append("Re: examination file, as of " + date + ". Amounts in the schedules are in thousands.")
        else:
            out.append("Re: " + name + ", examination file as of " + date + ". Amounts in the schedules are in thousands.")
        out.append("The loan sample is a " + tcue + " register. The field team recorded: " + dcue + "; collateral: " + ccue + ".")
        out.append("Please recompute the schedules and tie the loan register to the balance sheet.")
        out.append("")
        out.append("=== DOC 2 of 4: CONDITION REPORT EXTRACT (SCHEDULE RC) ===")

        def dl(code, label, v):
            return (code + "  " + label + " ").ljust(62, ".") + " " + F(v)

        out.append(dl("RC-01", L["cash"], cash))
        out.append(dl("RC-02", L["sec"], sec))
        out.append(dl("RC-03", L["nl"], nls))
        out.append(dl("RC-04", L["prem"], prem))
        out.append(dl("RC-05", L["oa"], oa))
        out.append(dl("RC-06", L["ta"], TAs))
        out.append(dl("RC-07", L["dep"], dep))
        out.append(dl("RC-08", L["bor"], bor))
        out.append(dl("RC-09", L["ol"], ol))
        out.append(dl("RC-10", L["tl"], TLs))
        out.append(dl("RC-11", L["eq"], Es))
        out.append("Detail: securities AFS " + F(afs) + " / HTM " + F(htm) + "; demand deposits " + F(d1) + " / savings and time " + F(d2) + ".")
        out.append("")
        out.append("=== DOC 3 of 4: INCOME AND EXPENSE LISTING (SCHEDULE RI, " + ytd + ") ===")
        out.append(dl("RI-01", "Loan interest and fees", i1))
        out.append(dl("RI-02", "Securities interest", i2))
        out.append(dl("RI-03", "Other interest income", i3))
        out.append(dl("RI-04", L["ii"], ii))
        out.append(dl("RI-05", "Deposit interest", ie1))
        out.append(dl("RI-06", "Borrowing interest", ie2))
        out.append(dl("RI-07", L["ie"], ie))
        out.append(dl("RI-08", "Service charges", n1))
        out.append(dl("RI-09", "Other fee income", n2))
        out.append(dl("RI-10", L["nii"], nii))
        out.append(dl("RI-11", "Salaries and benefits", x1))
        out.append(dl("RI-12", "Occupancy and equipment", x2))
        out.append(dl("RI-13", "Other operating expense", x3))
        out.append(dl("RI-14", L["nie"], nie))
        out.append(dl("RI-15", L["ni"], ni))
        out.append("")
        out.append("=== DOC 4 of 4: LOAN DOCUMENTATION REGISTER (extract) ===")
        out.append("loan | obligor | product | opened | maturity | gross principal | checklist | collateral filing")
        for ln in loans:
            out.append(" | ".join([ln["id"], ln["b"], ln["prod"], ln["orig"], str(ln["mat"]), F(ln["bal"]), ln["chk"], ln["cf"]]))
        out.append("Register total line: " + L["gross"].lower() + " " + F(G) + " over " + str(nl) + " files.")
        out.append(L["allow"] + ": " + F(allow))
        out.append("Examiner sign-off pending recomputation of all schedules.")
        text = "\n".join(out)

    return {"id": "d-s%d-t126-%02d" % (seed, n), "sample_no": 126, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
