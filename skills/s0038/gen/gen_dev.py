#!/usr/bin/env python3
# Dev case generator for family s0038: payroll deductions.
import argparse
import hashlib
import json
import sys

FAMILY = "s0038"
TASK_ID = "8873"

NAMES = ["Maria Quist", "Devon Aldana", "Priya Okonkwo", "Tomas Brenner", "Lila Haddad",
         "Owen Marsh", "Yuki Tanaka", "Ruth Fenwick", "Samir Dubois", "Ada Lindqvist"]

STATUS_CUES = {"single": ["Single", "Filing status: S"],
               "married": ["Married", "Filing status: M"]}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_money(x, commas, rnd=True):
    v = round(x, 2)
    if commas and abs(v) >= 1000:
        s = f"{v:,.2f}"
    else:
        s = f"{v:.2f}"
    return s


def make_facts(seed, n):
    k = h(seed, n, "f")
    name = NAMES[k % len(NAMES)]
    status = ["single", "married"][(k >> 3) % 2]
    reg = [36, 38, 40, 40, 32][(k >> 5) % 5]
    ot = [0, 2, 5, 8][(k >> 7) % 4]
    rate = [17.5, 19.25, 20.0, 23.4, 28.75][(k >> 9) % 5]
    ret = [0, 3, 4, 5, 6][(k >> 11) % 5]
    health = [0.0, 45.0, 60.0, 85.5][(k >> 13) % 4]
    ytd = [0.0, 50000.0, 120000.0, 167000.0, 168000.0][(k >> 15) % 5]
    dues = [0.0, 12.5, 18.0][(k >> 17) % 3]
    garn = [0.0, 25.0, 40.0][(k >> 19) % 3]
    return {
        "employee": name,
        "filing_status": status,
        "regular_hours": reg,
        "overtime_hours": ot,
        "hourly_rate": rate,
        "retirement_percent": ret,
        "health_premium": health,
        "ytd_ss_wages": ytd,
        "ss_wage_base": 168600.0,
        "ss_rate_percent": 6.2,
        "medicare_rate_percent": 1.45,
        "allowance_single": 150.0,
        "allowance_married": 300.0,
        "bracket_limit": 600.0,
        "rate_low_percent": 10,
        "rate_high_percent": 20,
        "union_dues": dues,
        "garnishment": garn,
    }


def money(x):
    return f"{round(x, 2):.2f}"


def render(f, seed, n):
    layout = h(seed, n, "layout") % 3
    commas = (h(seed, n, "c") % 2) == 0
    cue = pick(STATUS_CUES[f["filing_status"]], seed, n, "cue")
    ret_txt = pick([f"{f['retirement_percent']}%", f"{f['retirement_percent']} percent"], seed, n, "rt")
    ss_txt = f"{f['ss_rate_percent']}%"
    med_txt = f"{f['medicare_rate_percent']}%"
    base = fmt_money(f["ss_wage_base"], commas)
    ytd = fmt_money(f["ytd_ss_wages"], commas)
    hp = fmt_money(f["health_premium"], commas)
    ud = fmt_money(f["union_dues"], commas)
    gn = fmt_money(f["garnishment"], commas)
    al_s = fmt_money(f["allowance_single"], commas)
    al_m = fmt_money(f["allowance_married"], commas)
    bl = fmt_money(f["bracket_limit"], commas)
    rate_name = pick(["hourly rate", "pay rate", "rate"], seed, n, "rn")
    if layout == 0:
        lines = [
            f"PAYROLL REGISTER - line for {f['employee']}",
            f"Hrs reg {f['regular_hours']} | OT hrs {f['overtime_hours']} | {rate_name} {f['hourly_rate']:.2f}",
            f"Elections: 401(k) {ret_txt} of gross; Sec.125 health {hp}/period; union dues {ud}; garnishment {gn}",
            f"W-4: {cue}",
            f"YTD SS wages before period {ytd}; SS base {base}; SS rate {ss_txt}; Medicare {med_txt}",
            f"Withholding table: allowance Single {al_s}, Married {al_m}; first bracket {bl} at {f['rate_low_percent']}%, above at {f['rate_high_percent']}%",
        ]
        return "\n".join(lines)
    if layout == 1:
        return (f"Pay stub for {f['employee']}. He/she worked {f['regular_hours']} regular hours and "
                f"{f['overtime_hours']} overtime hours at a {rate_name} of {f['hourly_rate']:.2f}. "
                f"Filing status on file: {cue}. Retirement election {ret_txt}; health premium {hp} per period, "
                f"union dues {ud}, garnishment {gn}. Year-to-date Social Security wages before this period "
                f"were {ytd}; the annual SS wage base is {base}, SS rate {ss_txt}, Medicare {med_txt}. "
                f"Withholding table: Single allowance {al_s}, Married allowance {al_m}, first bracket width {bl} "
                f"at {f['rate_low_percent']}%, excess at {f['rate_high_percent']}%.")
    return "\n".join([
        "Packet:",
        f"- Timecard: {f['employee']}, reg {f['regular_hours']}, OT {f['overtime_hours']}, {rate_name} {f['hourly_rate']:.2f}",
        f"- Benefit form: 401(k) {ret_txt}; health {hp}; dues {ud}; garnish {gn}",
        f"- W-4 summary: {cue}",
        f"- Tax YTD: SS wages {ytd} (base {base}, {ss_txt}); Medicare {med_txt}",
        f"- Table excerpt: allowance S {al_s} / M {al_m}; bracket {bl}; rates {f['rate_low_percent']}% and {f['rate_high_percent']}%",
    ])


def expected_answer(f):
    gross = f["regular_hours"] * f["hourly_rate"] + f["overtime_hours"] * f["hourly_rate"] * 1.5
    ret = gross * f["retirement_percent"] / 100.0
    hp = f["health_premium"]
    fed_wages = gross - ret - hp
    allowance = f["allowance_single"] if f["filing_status"] == "single" else f["allowance_married"]
    taxable = max(fed_wages - allowance, 0.0)
    low = min(taxable, f["bracket_limit"])
    high = max(taxable - f["bracket_limit"], 0.0)
    fed_tax = low * f["rate_low_percent"] / 100.0 + high * f["rate_high_percent"] / 100.0
    fica = gross - hp
    remaining = max(f["ss_wage_base"] - f["ytd_ss_wages"], 0.0)
    ss_base = min(fica, remaining)
    ss = ss_base * f["ss_rate_percent"] / 100.0
    status = "full" if ss_base >= fica else ("capped" if remaining <= 0 else "partial")
    med = fica * f["medicare_rate_percent"] / 100.0
    post = f["union_dues"] + f["garnishment"]
    total_ded = ret + hp + fed_tax + ss + med + post
    net = gross - total_ded
    deposit = 2 * (ss + med) + fed_tax
    return {
        "employee": f["employee"],
        "gross_pay": round(gross, 2),
        "retirement_deduction": round(ret, 2),
        "health_deduction": round(hp, 2),
        "fed_taxable_wages": round(fed_wages, 2),
        "fica_wages": round(fica, 2),
        "federal_tax": round(fed_tax, 2),
        "ss_status": status,
        "social_security": round(ss, 2),
        "medicare": round(med, 2),
        "post_tax_deductions": round(post, 2),
        "total_deductions": round(total_ded, 2),
        "net_pay": round(net, 2),
        "tax_deposit_due": round(deposit, 2),
    }


def build_row(seed, n, sample_no):
    f = make_facts(seed, n)
    text = render(f, seed, n)
    return {
        "id": f"d-s{seed}-t{TASK_ID}-{n:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": f,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_nos = [38]
    for sn in sample_nos:
        for n in range(args.per_task):
            row = build_row(args.seed, n, sn)
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
