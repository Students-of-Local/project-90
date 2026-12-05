#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys


EMPLOYERS = [
    "Northline Bakery",
    "Cedar Ridge Clinic",
    "Maple Street Books",
    "Ironwood Transit",
    "Brightwater Laundry",
    "Red Clay Pottery",
    "Lark and Pine Market",
    "Westmill Cabinets",
    "Kindred Wool Studio",
    "Prairie Gate Diner",
    "Blue Heron Printing",
    "Stonebridge Veterinary",
    "Elm Court Pharmacy",
    "Copper Lantern Inn",
    "Fairhaven Hardware",
    "Moss and Timber Goods",
]

STAFF = [
    "Mara Pell",
    "Ned Ortiz",
    "Sonia Cho",
    "Ruth Adeyemi",
    "Helen Park",
    "Owen Blake",
    "Ida Frost",
    "Carl Nguyen",
    "Bea Kowalski",
    "Hugh Martel",
    "Nina Ibarra",
    "Paul Singh",
    "Vera Okonkwo",
    "Seth Berg",
    "Ada Sato",
    "Leon Novak",
]

WORDS = [
    "Amber", "Birch", "Cedar", "Drift", "Elm", "Fern", "Grove", "Hazel",
    "Ivy", "Juniper", "Kelp", "Lark", "Moss", "Nettle", "Oak", "Pine",
    "Quill", "Reed", "Sage", "Thorn", "Umber", "Violet", "Willow", "Yarrow",
]

QUARTERS = ["Q1", "Q2", "Q3", "Q4", "Q1", "Q2", "Q3", "Q4", "Q3", "Q4"]
CUES = {
    "Q1": ("Q1", "first quarter"),
    "Q2": ("Q2", "second quarter"),
    "Q3": ("Q3", "third quarter"),
    "Q4": ("Q4", "fourth quarter"),
}
RATES = [12.4, 10.6, 12.5, 12.5, 11.2, 15.3, 13.5, 9.8, 14.1, 10]


class Draws:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def integer(self, lo, hi):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        span = hi - lo + 1
        return lo + int.from_bytes(digest[:8], "big") % span

    def shuffle(self, items):
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.integer(0, i)
            out[i], out[j] = out[j], out[i]
        return out


def plain(n):
    return f"{n:,}"


def dol(n):
    if n < 0:
        return plain(n)
    return "$" + plain(n)


def fresh(draws, lo, hi, used):
    for _ in range(80):
        v = draws.integer(lo, hi)
        if v not in used:
            used.add(v)
            return v
    v = lo
    while v in used:
        v += 1
    used.add(v)
    return v


def fresh_neg(draws, lo, hi, used):
    for _ in range(80):
        v = -draws.integer(lo, hi)
        if v not in used:
            used.add(v)
            return v
    v = -lo
    while v in used:
        v -= 1
    used.add(v)
    return v


def place_threshold(draws, used, owe, want_yes):
    cands = [200, 350, 500, 750, 1200, 1800, 2400] if want_yes else [200000, 260000, 320000, 410000, 480000]
    start = draws.integer(0, len(cands) - 1)
    for step in range(len(cands)):
        v = cands[(start + step) % len(cands)]
        if v in used:
            continue
        if want_yes and owe > v + 1:
            used.add(v)
            return v
        if (not want_yes) and v > owe + 1:
            used.add(v)
            return v
    if want_yes:
        v = max(1, int(owe) - 50)
        while v in used:
            v += 1
    else:
        v = int(owe) + 10000
        while v in used:
            v += 1
    used.add(v)
    return v


def amounts(mode, draws, rate):
    used = set()
    if type(rate) is int:
        used.add(rate)
    if mode == 3:
        k = draws.integer(1, 6)
        return [8000 * k, 4000 * k], [250 * k, 125 * k], 240000 + k, 1875 * k
    if mode == 2:
        cap = fresh(draws, 95000, 125000, used)
        gross = [cap, fresh(draws, 2500, 12000, used)]
    elif mode == 1:
        cap = fresh(draws, 150000, 184000, used)
        gross = [fresh(draws, 4500, 24000, used) for _ in range(3)]
        gross.append(fresh(draws, cap + 3000, cap + 25000, used))
    elif mode == 6:
        cap = fresh(draws, 100000, 140000, used)
        used.add(0)
        gross = [0, fresh(draws, 3600, 18000, used), fresh(draws, cap + 4000, cap + 20000, used)]
    elif mode == 8:
        cap = fresh(draws, 70000, 90000, used)
        gross = [fresh(draws, 4000, 20000, used) for _ in range(4)]
        gross.append(fresh(draws, cap + 1500, cap + 12000, used))
        gross.append(fresh(draws, cap + 1500, cap + 12000, used))
    elif mode == 9:
        cap = fresh(draws, 160000, 184000, used)
        gross = [
            fresh_neg(draws, 120, 640, used),
            fresh(draws, 5000, 16000, used),
            fresh(draws, 7000, 22000, used),
        ]
    elif mode == 4:
        cap = fresh(draws, 150000, 184000, used)
        gross = [fresh(draws, 1600, 4200, used) for _ in range(3)]
    elif mode == 5:
        cap = fresh(draws, 150000, 184000, used)
        gross = [fresh(draws, 5000, 20000, used) for _ in range(3)]
    elif mode == 7:
        cap = fresh(draws, 150000, 184000, used)
        gross = [fresh(draws, 2800, 7600, used)]
    else:
        cap = fresh(draws, 160000, 184500, used)
        gross = [fresh(draws, 4200, 19000, used) for _ in range(3)]
    fed = []
    for idx, wage in enumerate(gross):
        if mode == 5 and idx == 0:
            fed.append(fresh_neg(draws, 40, 350, used))
            continue
        if wage > 20000:
            lo, hi = 1500, 12000
        elif wage > 8000:
            lo, hi = 400, 4000
        else:
            lo, hi = 60, 1800
        fed.append(fresh(draws, lo, hi, used))
    owe = sum(fed) + sum(min(w, cap) for w in gross) * float(rate) / 100.0
    thr = place_threshold(draws, used, owe, mode not in (4, 7))
    return gross, fed, cap, thr


def employer_at(employers, i):
    if i < len(employers):
        return employers[i]
    return WORDS[i % len(WORDS)] + " " + WORDS[(i // 3) % len(WORDS)] + " Supply"


def staff_at(staff, i, count):
    start = (i * 2) % len(staff)
    return [staff[(start + k) % len(staff)] for k in range(count)]


def rate_text(rate, as_word):
    body = json.dumps(rate)
    if as_word:
        return body + " percent"
    return body + "%"


def table(people, order, money):
    lines = []
    if order == "wage-tax":
        lines.append("Employee | Gross wages | Federal income tax withheld")
        for person, wage, tax in people:
            lines.append(f"{person} | {money(wage)} | {money(tax)}")
    elif order == "tax-wage":
        lines.append("Employee | Federal income tax withheld | Gross wages")
        for person, wage, tax in people:
            lines.append(f"{person} | {money(tax)} | {money(wage)}")
    else:
        lines.append("Gross wages | Federal income tax withheld | Employee")
        for person, wage, tax in people:
            lines.append(f"{money(wage)} | {money(tax)} | {person}")
    return "\n".join(lines)


def render_0(v):
    return "\n".join([
        "WAGE BOOK FOR THE QUARTERLY RETURN",
        "Register header",
        v["name"],
        f"Period on the book: {v['cue']}.",
        "The return in this book is Form 941.",
        "The Tuesday timesheet arrived late and was keyed from the supervisor slip.",
        "Duty on this packet: prepare payroll tax returns and file payroll tax returns.",
        "Prepare the payroll tax return from the columns below, then file the payroll tax return.",
        table(v["people"], "wage-tax", plain),
        f"The SSA card on the inside cover reads {v['rate']} for employee and employer social security together.",
        f"The annual per-employee social security wage ceiling reaches {plain(v['cap'])}.",
        f"The filing calendar marks the deposit line at {plain(v['thr'])}.",
    ])


def render_1(v):
    return "\n".join([
        "E-FILE JACKET",
        "Taxpayer block on the jacket header",
        v["name"],
        f"Transmission period {v['cue']}.",
        "This jacket is the Form 941 e-file.",
        "The e-file batch was rejected once for a blank signature and sent back.",
        "Jacket purpose: prepare payroll tax returns, then file payroll tax returns.",
        "The clerk prepares the payroll tax return from the lines below before the desk files it.",
        table(v["people"], "tax-wage", dol),
        f"Combined employee-plus-employer social security on the jacket card reads {v['rate']}.",
        f"Yearly social security wage ceiling reaches {dol(v['cap'])}.",
        f"Deposit line marked on the e-file screen sits at {dol(v['thr'])}.",
    ])


def render_2(v):
    pay = [f"{person} came in at {plain(wage)} for gross wages." for person, wage, tax in v["people"]]
    tax = [f"{person} came in at {plain(tax)} for federal income tax withheld." for person, wage, tax in v["people"]]
    return "\n".join([
        "MEMO FROM THE PAYROLL DESK",
        f"Subject line is Form 941 for the {v['cue']}.",
        "The controller crossed out an old draft and left this copy.",
        "Please prepare payroll tax returns and file payroll tax returns before the due stamp.",
        "Register header",
        v["name"],
        "Gross wages booked this quarter, in register order:",
        *pay,
        "Federal income tax withheld, same people and same order:",
        *tax,
        f"The rate card in the memo folder reads {v['rate']}.",
        f"Social security wage ceiling reaches {plain(v['cap'])}.",
        f"Deposit line at {plain(v['thr'])} is stamped on the filing copy.",
    ])


def render_3(v):
    return "\n".join([
        "QUARTER BINDER",
        "Tab A is the SSA sheet for Form 941.",
        "Tab C has a coffee stain and a paperclip on the top sheet.",
        f"The wage ceiling reaches {plain(v['cap'])}.",
        f"The sheet reads {v['rate']} where employee and employer social security are combined.",
        f"Tab B is the {v['cue']} deposit slip.",
        f"The deposit line at {plain(v['thr'])} is what we check when we file payroll tax returns.",
        "Tab C register header",
        v["name"],
        "We prepare payroll tax returns from tab C.",
        table(v["people"], "numbers-first", plain),
    ])


def render_4(v):
    lines = [f"{person}: income tax side {dol(tax)}; pay side {dol(wage)}" for person, wage, tax in v["people"]]
    return "\n".join([
        "DEPOSIT FOLDER",
        f"Seal this folder for the {v['cue']} after you file payroll tax returns.",
        "Prepare payroll tax returns before the folder is sealed. The form inside is Form 941.",
        "The folder flap was torn and taped before filing.",
        "Register header",
        v["name"],
        *lines,
        f"Rate card reads {v['rate']}.",
        f"Wage ceiling reaches {dol(v['cap'])}.",
        f"The deposit line at {dol(v['thr'])} is printed on the folder flap.",
    ])


def render_5(v):
    rows = [f"{person}    {plain(wage)}    {plain(tax)}" for person, wage, tax in v["people"]]
    return "\n".join([
        "TIMEKEEPING EXPORT",
        "Codebook for the file used to prepare payroll tax returns and to file payroll tax returns.",
        "Column person is the employee.",
        "Column pay is gross wages.",
        "Column tax is federal income tax withheld.",
        "The export was rerun after a missing punch was filled in by hand.",
        "Form 941 is the return this export feeds.",
        "Employer on the export header",
        v["name"],
        f"Period token: {v['cue']}.",
        "person    pay    tax",
        *rows,
        f"Agency card stored with the export reads {v['rate']}.",
        f"Wage ceiling reaches {plain(v['cap'])}.",
        f"Deposit line at {plain(v['thr'])} is the last codebook note.",
    ])


def render_6(v):
    pay = [f"{person}    {plain(wage)}" for person, wage, tax in v["people"]]
    tax = [f"{person}    {plain(tax)}" for person, wage, tax in v["people"]]
    return "\n".join([
        "SSA EXCERPT AND WAGE BOOK",
        f"Excerpt reads {v['rate']} for combined employee and employer social security.",
        f"Excerpt: the wage ceiling reaches {plain(v['cap'])}.",
        "Page two was photocopied crooked and is still readable.",
        f"The book covers the {v['cue']}.",
        "Register header on page two",
        v["name"],
        "Prepare payroll tax returns from the book and the excerpt.",
        "File payroll tax returns with the voucher. The voucher names Form 941.",
        "Pay lines, register order, gross wages",
        *pay,
        "Tax lines, same order, federal income tax withheld",
        *tax,
        f"Voucher deposit line at {plain(v['thr'])}.",
    ])


def render_7(v):
    bits = []
    for person, wage, tax in v["people"]:
        bits.append(f"{person} was discussed as coming in at {plain(wage)} for gross wages.")
        bits.append(f"Income tax for {person} was discussed as coming in at {plain(tax)}.")
    return "\n".join([
        "CLOSE NOTES",
        "The notes were taken in a hurry during close.",
        f"The {v['cue']} close is still open. Form 941 is not out the door.",
        "Register header in the book they passed around",
        v["name"],
        "They still have to prepare payroll tax returns.",
        "They still have to file payroll tax returns.",
        *bits,
        f"The controller read the SSA card aloud and it reads {v['rate']}.",
        f"The ceiling reaches {plain(v['cap'])} for the year.",
        f"Someone circled the deposit line at {plain(v['thr'])}.",
    ])


def render_8(v):
    staff = [f"{person} -- {dol(wage)} -- {dol(tax)}" for person, wage, tax in v["people"]]
    return "\n".join([
        "FILING CHECKLIST",
        "Two boxes were checked, then one was cleared and checked again.",
        f"[ ] Source card reads {v['rate']}",
        f"[ ] Deposit line at {dol(v['thr'])}",
        "[ ] Register header",
        v["name"],
        "[ ] Prepare payroll tax returns",
        "[ ] File payroll tax returns",
        f"[ ] Period {v['cue']}",
        "[ ] Form 941 staff lines, pay then federal income tax withheld",
        *staff,
        f"[ ] Wage ceiling reaches {dol(v['cap'])}",
    ])


def render_9(v):
    bits = [f"Entered {person} at pay {plain(wage)} and tax {plain(tax)}." for person, wage, tax in v["people"]]
    return "\n".join([
        "HAND LOG",
        f"Clerk on duty will prepare payroll tax returns for the {v['cue']} and file payroll tax returns the same afternoon.",
        "The log skips a blank line where a name was erased.",
        "The log is the source for Form 941.",
        "Header copied from the book",
        v["name"],
        *bits,
        "Pay figures above are gross wages. Tax figures are federal income tax withheld.",
        f"Card in the drawer reads {v['rate']} for employee and employer social security together.",
        f"Ceiling reaches {plain(v['cap'])}.",
        f"Deposit line at {plain(v['thr'])} was copied beside the date stamp.",
    ])


RENDER = [render_0, render_1, render_2, render_3, render_4, render_5, render_6, render_7, render_8, render_9]


def extra_line(i):
    a = WORDS[i % len(WORDS)]
    b = WORDS[(i // 5) % len(WORDS)]
    c = WORDS[(i // 11) % len(WORDS)]
    return f"Clerk note from {a} {b} {c}: keep this copy with the signed return."


def build_rows(seed, count):
    draws = Draws(seed)
    employers = draws.shuffle(EMPLOYERS)
    staff = draws.shuffle(STAFF)
    flip = draws.integer(0, 1)
    rows = []
    for i in range(count):
        mode = i % 10
        quarter = QUARTERS[mode]
        short, long = CUES[quarter]
        as_word = (i + flip) % 2 == 0
        cue = long if (i + flip) % 2 else short
        rate = RATES[mode]
        gross, fed, cap, thr = amounts(mode, draws, rate)
        people = list(zip(staff_at(staff, i, len(gross)), gross, fed))
        view = {
            "name": employer_at(employers, i),
            "cue": cue,
            "rate": rate_text(rate, as_word),
            "cap": cap,
            "thr": thr,
            "people": people,
        }
        text = RENDER[mode](view)
        if i >= 10:
            text = text + "\n" + extra_line(i)
        facts = {
            "employer_name": view["name"],
            "quarter": quarter,
            "gross_wages": gross,
            "federal_withheld": fed,
            "social_security_rate": rate,
            "wage_base_cap": cap,
            "deposit_threshold": thr,
        }
        rows.append({
            "id": f"v-t1273-{i:02d}",
            "sample_no": 1273,
            "input": text,
            "facts": facts,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    count = args.per_task
    if count < 0:
        count = 0
    for row in build_rows(args.seed, count):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
