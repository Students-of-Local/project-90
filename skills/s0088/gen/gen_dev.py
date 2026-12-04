import argparse
import hashlib
import json

FIRST = ["Harbor", "Cedar", "Northgate", "Maple Ridge", "Bluewater", "Summit", "Ironwood", "Larkspur",
         "Granite", "Willow", "Redfern", "Copperline", "Aspen", "Brightwater", "Oakhaven", "Stonebridge",
         "Tidewell", "Pinecrest", "Silverton", "Marlow"]
NOUN = ["Supply", "Logistics", "Dental Group", "Foods", "Transit Authority", "Credit Union", "Textiles",
        "Health Partners", "Builders", "Energy", "Printing", "Community Fund", "Freight", "Hardware", "Analytics"]
SUFFIX = ["Co", "LLC", "Inc", "Ltd", "Cooperative", "Corp", ""]
REGP = ["Reg", "Rule", "Section", "Policy", "Regulation"]

IN_L = ["Total operating cash receipts", "Operating cash inflow (total)", "Cash received from operating activities",
        "Op cash in, total"]
OUT_L = ["Total operating cash disbursements", "Operating cash outflow (total)", "Cash paid for operating activities",
         "Op cash out, total"]
RES_L = ["Ending reserve balance", "Reserve account, closing balance", "Reserves on hand at period end",
         "Closing reserve fund balance", "Rsv bal (ending)"]
PCT_L = ["Minimum reserve ratio", "Reserve requirement", "Required reserve ratio", "Reserve floor ratio"]
REQ_L = ["Minimum dollar reserve", "Required reserve (dollars)", "Reserve floor in dollars", "Stated minimum reserve"]
REG_L = ["Governing regulation", "Authority cited", "Regulation cited", "Per rule"]

IN_P = ["total operating cash receipts", "operating cash inflow", "total cash received from operations"]
OUT_P = ["total operating cash disbursements", "operating cash outflow", "total cash paid for operations"]
RES_P = ["The reserve fund closed at", "Ending reserves stood at", "The closing reserve balance was"]

IN_ITEMS = ["Collections from customers", "Interest and other receipts", "Grant and transfer receipts"]
OUT_ITEMS = ["Payroll and benefits", "Vendor and supplier payments", "Taxes, rent and other operating payments"]

ASK = ["Please check cash flow and reserve levels against the requirement.",
       "Confirm whether the reserve meets the regulatory minimum.",
       "Flag anything that falls short of the legal requirement."]


def H(seed, i, tag):
    return int(hashlib.sha256(f"{seed}-{i}-{tag}".encode()).hexdigest(), 16)


def money(n, comma, dollar):
    s = f"{n:,}" if comma else str(n)
    return "$" + s if dollar else s


def build(seed, i):
    def r(tag, m):
        return H(seed, i, tag) % m

    def pick(lst, tag):
        return lst[r(tag, len(lst))]

    nm = pick(FIRST, "f1") + " " + pick(NOUN, "f2")
    suf = pick(SUFFIX, "f3")
    name = nm + (" " + suf if suf else "")

    year = 2023 + r("yr", 5)
    month = 1 + r("mo", 12)
    dm = [31, 29 if year % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    pe = f"{year}-{month:02d}-{dm[month - 1]:02d}"

    scale = [1, 1, 1, 3, 10][r("sc", 5)]
    out = (150 + r("out", 2000)) * 200 * scale
    pct2 = 10 + r("pct", 110)
    if r("half", 3) != 0:
        pct2 -= pct2 % 2
    req = pct2 * out // 200
    pct = pct2 // 2 if pct2 % 2 == 0 else pct2 / 2

    case = (i + 3 * seed) % 8
    if case in (0,):
        bal = req
    elif case == 1:
        bal = req + 1
    elif case == 2:
        bal = req - 1
    elif case == 3:
        bal = req * (105 + r("d", 25)) // 100
    elif case == 4:
        bal = req * (70 + r("d", 25)) // 100
    elif case == 5:
        bal = req * (140 + r("d", 60)) // 100
    elif case == 6:
        bal = req * (30 + r("d", 40)) // 100
    else:
        bal = req - 100

    factor = 70 + r("inf", 60)
    inflow = out * factor // 100 // 100 * 100
    in1 = inflow * 65 // 100 // 100 * 100
    in2 = inflow * 25 // 100 // 100 * 100
    in3 = inflow - in1 - in2
    o1 = out * 55 // 100 // 100 * 100
    o2 = out * 30 // 100 // 100 * 100
    o3 = out - o1 - o2

    used = {inflow, out, bal, req, in1, in2, in3, o1, o2, o3}

    def distract(tag, lo, span):
        v = (lo + r(tag, span)) * 100
        while v in used:
            v += 100
        used.add(v)
        return v

    capex = distract("cx", 50, 900)
    debt = distract("db", 30, 600)
    opbal = distract("ob", 50, 900)

    c = r("comma", 2) == 1
    d = r("dol", 2) == 1

    def m(n):
        return money(n, c, d)

    psuffix = "%" if r("ps", 2) == 0 else " percent"
    pstr = f"{pct}{psuffix}"
    regs = f"{pick(REGP, 'rp')} " + (f"{3 + r('rn', 60)}-{'ABCDEFGH'[r('rl', 8)]}" if r("rf", 2) == 0
                                      else f"{1 + r('rn', 30)}.{1 + r('rm', 9)}")

    lab_in, lab_out = pick(IN_L, "li"), pick(OUT_L, "lo")
    lab_res, lab_pct = pick(RES_L, "lr"), pick(PCT_L, "lp")
    lab_req, lab_reg = pick(REQ_L, "lq"), pick(REG_L, "lg")
    sep = pick([" | ", ": ", "\t"], "sep")
    name_first = r("np", 2) == 0
    ask = pick(ASK, "ask")
    ask_pos = r("askp", 3)  # 0 none, 1 start-of-end, 2 end

    def ln(a, b):
        return a + sep + b

    layout = (i + seed) % 3
    if layout == 0:
        if name_first:
            head = f"{name}\nTreasury compliance file, period ended {pe}"
        else:
            head = f"Treasury compliance file - {name} - period ended {pe}"
        cash = ["STATEMENT OF CASH FLOWS (operating section)",
                ln(IN_ITEMS[0], m(in1)), ln(IN_ITEMS[1], m(in2)), ln(IN_ITEMS[2], m(in3)),
                ln(lab_in, m(inflow)),
                ln(OUT_ITEMS[0], m(o1)), ln(OUT_ITEMS[1], m(o2)), ln(OUT_ITEMS[2], m(o3)),
                ln(lab_out, m(out)),
                "OTHER ACTIVITIES (not operating)",
                ln("Capital expenditures (investing)", m(capex)),
                ln("Principal repaid on notes (financing)", m(debt))]
        regl = [ln(lab_reg, regs),
                ln(lab_pct, pstr + " of operating cash outflow"),
                ln(lab_req, m(req))]
        k = r("rot", 3)
        regl = regl[k:] + regl[:k]
        res = ["RESERVE LEDGER", ln(lab_res, m(bal)), ln("Unrestricted operating account", m(opbal)),
               "REGULATORY REQUIREMENT"] + regl
        secs = [cash, res] if r("ord", 2) == 0 else [res, cash]
        parts = [head]
        if ask_pos == 1:
            parts.append(ask)
        for s in secs:
            parts.append("\n".join(s))
        if ask_pos == 2:
            parts.append(ask)
        text = "\n\n".join(parts)
    elif layout == 1:
        ip, op, rp = pick(IN_P, "pi"), pick(OUT_P, "po"), pick(RES_P, "pr")
        if name_first:
            intro = f"{name} submitted its treasury package for the period ended {pe} and asked for a compliance review."
        else:
            intro = f"Treasury package for the period ended {pe}, submitted by {name} for compliance monitoring."
        cashs = (f"{ip.capitalize()} were {m(inflow)} ({m(in1)} from customer collections, {m(in2)} interest and "
                 f"other receipts, {m(in3)} grants and transfers), against {op} of {m(out)} ({m(o1)} payroll and "
                 f"benefits, {m(o2)} vendor payments, {m(o3)} taxes, rent and other items). Outside operations "
                 f"there was capital spending of {m(capex)} and note principal repayments of {m(debt)}.")
        ress = f"{rp} {m(bal)}, with {m(opbal)} in the unrestricted operating account."
        if r("rv", 2) == 0:
            regs_s = (f"Under {regs} the reserve must be at least {pstr} of operating cash outflow, and the notice "
                      f"states a minimum of {m(req)} in dollars.")
        else:
            regs_s = (f"The governing rule, {regs} , sets a minimum reserve ratio of {pstr} of operating cash "
                      f"outflow, which the notice puts at a required reserve of {m(req)} for the period.")
            regs_s = regs_s.replace(regs + " ,", regs + ",")
        if r("ord", 2) == 0:
            body = [intro, cashs, ress, regs_s]
        else:
            body = [intro, regs_s, ress, cashs]
        if ask_pos:
            body.append(ask)
        text = " ".join(body)
    else:
        sep_line = pick(["====", "----", "* * *"], "dv")
        tag = pick(["DOC", "ATTACHMENT", "MEMO"], "dt")
        if name_first:
            h1 = f"{name} - cash flow statement for the period ended {pe}"
        else:
            h1 = f"{tag} 1 | {name} | Cash flow statement, period end {pe}"
        d1 = [h1,
              ln(IN_ITEMS[0], m(in1)), ln(IN_ITEMS[1], m(in2)), ln(IN_ITEMS[2], m(in3)), ln(lab_in, m(inflow)),
              ln(OUT_ITEMS[0], m(o1)), ln(OUT_ITEMS[1], m(o2)), ln(OUT_ITEMS[2], m(o3)), ln(lab_out, m(out)),
              ln("Capital expenditures (investing)", m(capex))]
        d2 = [f"{tag} 2 | Reserve ledger extract", ln(lab_res, m(bal)),
              ln("Unrestricted operating account", m(opbal)), ln("Note principal repaid (financing)", m(debt))]
        d3 = [f"{tag} 3 | Regulatory notice", ln(lab_reg, regs),
              ln(lab_pct, pstr + " of operating cash outflow"), ln(lab_req, m(req))]
        docs = [d1, d2, d3]
        if not name_first:
            k = r("rot", 3)
            docs = docs[k:] + docs[:k]
        blocks = ["\n".join(x) for x in docs]
        if ask_pos == 1:
            blocks.insert(1 if not name_first else 1, ask)
        elif ask_pos == 2:
            blocks.append(ask)
        text = ("\n" + sep_line + "\n").join(blocks)

    facts = {
        "entity_name": name,
        "period_end": pe,
        "operating_cash_inflow": inflow,
        "operating_cash_outflow": out,
        "reserve_balance": bal,
        "reserve_requirement_pct": pct,
        "required_reserve": req,
        "regulation_cited": regs,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        text, facts = build(a.seed, i)
        row = {"id": f"d-s{a.seed}-t88-{i:02d}", "sample_no": 88, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
