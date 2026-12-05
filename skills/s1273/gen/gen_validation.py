import argparse
import datetime
import hashlib
import json
import sys


EMPLOYERS = (
    "Harbor Supply Co",
    "Northline Freight LLC",
    "Cedar Mill Bakery Inc",
    "Brightwater Clinic PC",
    "Lark and Field Co",
    "Mesa Transit LLC",
    "Oakridge Lumber Co",
    "Pine Street Market Inc",
    "Red Barn Outfitters LLC",
    "Summit Glass Co",
    "Willow Creek Dairy Inc",
    "Easton Paper LLC",
    "Kestrel Plumbing Co",
    "Blue Heron Books LLC",
    "Fairview Janitorial Inc",
    "Copper Lantern Studio LLC",
)

FIRSTS = (
    "Ada", "Tomas", "Helen", "Marcus", "Priya", "Owen", "Ruth", "Samir",
    "Nina", "Joel", "Elena", "Carl", "Wendy", "Hugh", "Leah", "Omar",
    "Greta", "Felix", "Ivy", "Noah",
)

LASTS = (
    "Quill", "Reyes", "Cho", "Hale", "Nair", "Blake", "Keller", "Haddad",
    "Voss", "Park", "Brooks", "Ibarra", "Lang", "Okoye", "Petrov", "Singh",
    "Walsh", "Nguyen", "Adler", "Costa",
)

PERIODS = (
    ("2024-03-31", "2024-04-30"),
    ("2024-06-30", "2024-07-31"),
    ("2024-09-30", "2024-10-31"),
    ("2024-12-31", "2025-01-31"),
    ("2025-03-31", "2025-04-30"),
    ("2025-06-30", "2025-07-31"),
    ("2025-09-30", "2025-10-31"),
    ("2025-12-31", "2026-01-31"),
    ("2026-03-31", "2026-04-30"),
    ("2026-06-30", "2026-07-31"),
    ("2026-09-30", "2026-10-31"),
    ("2026-12-31", "2027-01-31"),
)

SS_RATES = ("6.2", "4.2", "6.0", "5.8", "5.5", "6.1", "4.8", "5.3", "6.4", "5.0")
MED_RATES = ("1.45", "1.35", "1.5", "2.35", "1.25", "1.55", "1.4", "2.9", "1.65", "1.3")
FUI_RATES = ("0.6", "0.8", "0.9", "6.0", "2.7", "0.7", "3.2", "0.5", "2.1", "1.2")

# status, gross kind, FUI kind, withholding kind
PROFILES = (
    (
        ("regular", "mid", "same", "some"),
        ("regular", "high", "cap", "some"),
        ("regular", "low", "same", "some"),
    ),
    (
        ("exempt_from_fica", "mid", "zero", "some"),
        ("regular", "mid", "same", "zero"),
        ("regular", "low", "half", "some"),
        ("exempt_from_fica", "high", "cap", "some"),
    ),
    (
        ("exempt_from_fica", "mid", "half", "some"),
        ("regular", "mid", "same", "some"),
    ),
    (
        ("regular", "low", "same", "zero"),
    ),
    (
        ("regular", "cap_gross", "cap", "some"),
        ("regular", "mid", "same", "some"),
        ("exempt_from_fica", "mid", "zero", "zero"),
        ("regular", "low", "same", "some"),
        ("regular", "high", "half", "some"),
    ),
    (
        ("regular", "mid", "same", "some"),
        ("exempt_from_fica", "low", "same", "some"),
    ),
    (
        ("regular", "zero", "zero", "zero"),
        ("exempt_from_fica", "mid", "half", "some"),
        ("regular", "low", "same", "some"),
    ),
    (
        ("exempt_from_fica", "mid", "same", "some"),
        ("exempt_from_fica", "high", "cap", "zero"),
        ("exempt_from_fica", "low", "zero", "some"),
    ),
    (
        ("exempt_from_fica", "mid", "zero", "zero"),
        ("regular", "high", "cap", "some"),
    ),
    (
        ("regular", "neg", "same", "neg"),
        ("regular", "mid", "same", "some"),
        ("exempt_from_fica", "low", "half", "some"),
        ("regular", "low", "zero", "zero"),
    ),
)

DEP_COUNTS = (2, 3, 1, 0, 4, 2, 1, 2, 3, 1)

ORDERS = (
    (0, 6, 5, 4, 1, 3, 2, 7),
    (1, 0, 4, 6, 2, 5, 7, 3),
    (0, 5, 2, 6, 1, 4, 3, 7),
    (3, 0, 6, 1, 5, 7, 4, 2),
    (0, 4, 1, 6, 5, 2, 7, 3),
    (4, 2, 1, 6, 0, 5, 3, 7),
    (5, 1, 4, 6, 7, 3, 2, 0),
    (2, 4, 3, 6, 1, 0, 5, 7),
    (1, 5, 2, 6, 4, 3, 0, 7),
    (3, 4, 6, 2, 1, 5, 7, 0),
)

INTROS = (
    "QUARTER CLOSE BINDER\nThe payroll desk will prepare Form 941 and Form 940 from the register, the rate clip, and the deposit log in this binder, then file those payroll tax returns.",
    "DEPOSIT AND WAGE PACKET\nFile Form 940 and Form 941 on time. Prepare both payroll tax returns from the tape and the wage lines that follow.",
    "SERVICE BUREAU EXPORT\nThis codebook and data file are what the clerk uses to prepare the payroll tax returns, Form 941 together with Form 940, and to file them.",
    "SIGN AND FILE TRANSMITTAL\nAfter you prepare the payroll tax returns, file Form 941 and file Form 940. The schedules in this transmittal are the support.",
    "CONTROLLER NOTE\nWe need payroll to prepare the payroll tax returns and file them. That means Form 941 for withheld income tax, social security, and medicare, plus Form 940 for federal unemployment. Figures are below.",
    "RATE CARD AND BOOKS\nUse the card and the books to prepare the payroll tax returns and file Form 941 along with Form 940.",
    "TIMEKEEPING CLOSE\nTimekeeping is handing payroll the wage dump so payroll can prepare the payroll tax returns and file Form 940 and Form 941.",
    "FILING CALENDAR CARD\nThe calendar says when to file. The attached lines are what you use to prepare Form 941 and Form 940, our payroll tax returns.",
    "CLIENT WAGE MEMO\nPlease prepare our payroll tax returns from the client wage memo and file Form 941 and Form 940.",
    "WAGE CORRECTION SHEET\nPrepare Form 940 and Form 941, the payroll tax returns, with the corrections on this sheet, and file both.",
)

EMPLOYER_LINES = (
    "Employer legal name: {employer}",
    "Name that must appear on the payroll tax returns: {employer}",
    "Client of record {employer}",
    "Printed employer {employer}",
    "Entity filing the payroll tax returns: {employer}",
    "Payroll account name {employer}",
    "Legal entity {employer}",
    "Taxpayer name {employer}",
    "Employer on the letterhead: {employer}",
    "File under the legal name {employer}",
)

PERIOD_LINES = (
    "{quarter} quarter. Period end {period_end}",
    "Last day of the {quarter} quarter is {period_end}",
    "Wages were paid on or before {period_end}, the end of the {quarter} quarter",
    "Close of the {quarter} quarter: {period_end}",
    "The {quarter} quarter reporting period ends {period_end}",
    "Pay cutoff for the {quarter} quarter is {period_end}",
    "The {quarter} quarter tax period ends on {period_end}",
    "{quarter} quarter close {period_end}",
    "These figures cover the {quarter} quarter through {period_end}",
    "Period ending {period_end} ({quarter} quarter)",
)

DUE_LINES = (
    "Filing due {filing_due}",
    "The payroll tax returns are due {filing_due}",
    "File on or before {filing_due}",
    "Due date {filing_due}",
    "Submit the filed returns by {filing_due}",
    "IRS filing date {filing_due}",
    "Deadline to file {filing_due}",
    "Returns must be filed by {filing_due}",
    "Filing date {filing_due}",
    "Hand the returns in for filing on {filing_due}",
)

RATE_TEXT = (
    "Social security rate for the employee and the same rate for the employer, each {ss}. Medicare rate for the employee and the same rate for the employer, each {med}. Federal unemployment rate on wages subject to FUI {fui}.",
    "Employer federal unemployment rate {fui}, applied only to wages subject to FUI. Employee and employer social security rate, each {ss}. Employee and employer medicare rate, each {med}.",
    "Medicare employee and employer rate, each {med}. Employer federal unemployment rate {fui} on wages subject to FUI. Social security employee and employer rate, each {ss}.",
    "Each side pays the social security rate {ss}. The employer federal unemployment rate is {fui} on wages subject to FUI. Each side pays the medicare rate {med}.",
    "Medicare rate, employee and employer each {med}. Social security rate, employee and employer each {ss}. Federal unemployment employer rate {fui} on wages subject to FUI.",
    "Federal unemployment employer rate {fui} on wages subject to FUI. Medicare rate charged to the employee and also charged to the employer, each {med}. Social security rate charged to the employee and also charged to the employer, each {ss}.",
    "The worker social security rate and the employer social security rate are each {ss}. The worker medicare rate and the employer medicare rate are each {med}. The employer federal unemployment rate on wages subject to FUI is {fui}.",
    "Medicare, employee and employer each {med}. Social security, employee and employer each {ss}. Federal unemployment, employer only, {fui} on wages subject to FUI.",
    "Employer federal unemployment rate {fui} on wages subject to FUI. Social security, each of employee and employer {ss}. Medicare, each of employee and employer {med}.",
    "Social security each for the employee and for the employer {ss}. Federal unemployment employer rate {fui} on wages subject to FUI. Medicare each for the employee and for the employer {med}.",
)

EMP_HEADERS = (
    "Wage register in dollars. Each line is name, tax class, gross wages, wages subject to FUI, and federal income tax withheld.",
    "Wage lines in dollars, written out for the person preparing the returns.",
    "Codebook. Each data line lists the employee, the tax class, gross wages in dollars, wages subject to FUI in dollars, and federal income tax withheld in dollars.",
    "Payroll grid in dollars. Line order is name, federal income tax withheld, wages subject to FUI, gross wages, tax class.",
    "Five-field grid in dollars. Line order is tax class, name, wages subject to FUI, gross wages, federal income tax withheld.",
    "Pay list in dollars.",
    "Timekeeping wage dump in dollars.",
    "Support schedule in dollars. Line order is wages subject to FUI, federal income tax withheld, name, gross wages, tax class.",
    "Memo schedule in dollars. Line order is tax class, gross wages, worker, wages subject to FUI, federal income tax withheld.",
    "Correction register in dollars. A leading minus reverses a prior amount. Line order is federal income tax withheld, wages subject to FUI, tax class, name, gross wages.",
)

EMP_PATTERNS = (
    "{name} | {cue} | gross wages {g} | wages subject to FUI {f} | federal income tax withheld {w}",
    "{name} has gross wages {g}, federal income tax withheld {w}, and wages subject to FUI {f}. Tax class {cue}.",
    "{name} ~ {cue} ~ gross wages {g} ~ wages subject to FUI {f} ~ federal income tax withheld {w}",
    "{name} | federal income tax withheld {w} | wages subject to FUI {f} | gross wages {g} | {cue}",
    "{cue} | {name} | wages subject to FUI {f} | gross wages {g} | federal income tax withheld {w}",
    "gross wages {g} for {name}, tax class {cue}, federal income tax withheld {w}, wages subject to FUI {f}",
    "{name} / federal income tax withheld {w} / {cue} / gross wages {g} / wages subject to FUI {f}",
    "wages subject to FUI {f} | federal income tax withheld {w} | {name} | gross wages {g} | {cue}",
    "{cue} | gross wages {g} | {name} | wages subject to FUI {f} | federal income tax withheld {w}",
    "federal income tax withheld {w} | wages subject to FUI {f} | {cue} | {name} | gross wages {g}",
)

DEP_HEADERS = (
    "Federal tax deposits in dollars already paid toward the payroll tax returns.",
    "Treasury deposits in dollars already sent for these payroll tax returns.",
    "Deposit section in dollars. Each amount was already deposited for the payroll tax returns.",
    "Deposits in dollars already made for the payroll tax returns, amount before date.",
    "EFTPS lines in dollars already paid on the payroll tax returns.",
    "Deposit slips in dollars already paid on the payroll tax returns. A leading minus is a reversal of a deposit.",
    "Deposits in dollars already paid with the wage dump toward the payroll tax returns.",
    "Deposit dates and dollar amounts already paid toward the payroll tax returns.",
    "Client deposits in dollars already paid toward the payroll tax returns.",
    "Deposits in dollars already paid toward the payroll tax returns for this period.",
)

DEP_PATTERNS = (
    "{date} amount {amt}",
    "amount {amt} on {date}",
    "{date} :: {amt}",
    "amount {amt} dated {date}",
    "{date} / {amt}",
    "slip {date} amount {amt}",
    "{amt} deposited {date}",
    "date {date} amount {amt}",
    "posted {date} for {amt}",
    "on {date} the deposit is {amt}",
)

DEP_EMPTY = (
    "Federal tax deposits: none were made toward the payroll tax returns for this period.",
    "Treasury deposit log: nothing was posted toward the payroll tax returns.",
    "Deposit section: no federal tax deposit is on the export.",
    "Deposit schedule: no amount was deposited toward the payroll tax returns.",
    "EFTPS activity: there is no deposit toward the payroll tax returns.",
    "No deposit slip is in the packet.",
    "Deposits to report: there are none toward the payroll tax returns.",
    "The deposit column has no entries.",
    "No payment was deposited toward these payroll tax returns.",
    "Deposit register: no entries toward the payroll tax returns.",
)

CLOSES = (
    "Figure the payroll tax returns from this binder. A computed balance is not printed here. Sign after the register is tied to the deposits.",
    "Figure the payroll tax returns from the tape. No computed balance is printed here. E-file when the tape matches the wage lines.",
    "Figure the payroll tax returns from the export. No computed balance is printed here. Keep the codebook with the filed copy.",
    "Figure the payroll tax returns from the schedules. No computed balance is printed here. The officer signs the filing copy.",
    "Figure the payroll tax returns from the note and the schedules. No computed balance is printed here. Send the filing acknowledgement to the controller.",
    "Figure the payroll tax returns from the books. No computed balance is printed here. A leading minus on a deposit is a reversal.",
    "Figure the payroll tax returns from the wage dump. No computed balance is printed here. The timekeeping lead initials the dump.",
    "Figure the payroll tax returns from the calendar packet. No computed balance is printed here. Mark the calendar once the filing is accepted.",
    "Figure the payroll tax returns from the memo. No computed balance is printed here. Tell the client when the filing is accepted.",
    "Figure the payroll tax returns from the correction sheet. No computed balance is printed here. A leading minus on a wage or a deposit is a reversal.",
)


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def below(self, limit):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        if limit <= 1:
            return 0
        return int.from_bytes(digest[:8], "big") % limit


def shuffled(draw, items):
    pool = list(items)
    index = len(pool) - 1
    while index > 0:
        swap = draw.below(index + 1)
        pool[index], pool[swap] = pool[swap], pool[index]
        index -= 1
    return pool


def num_text(token):
    value = float(token)
    return value, json.dumps(value)


def fmt_amt(amount, commas):
    amount = int(amount)
    sign = "-" if amount < 0 else ""
    body = abs(amount)
    text = f"{body:,}" if commas else str(body)
    return sign + text


def quarter_name(period_end):
    return {"03": "first", "06": "second", "09": "third", "12": "fourth"}[period_end[5:7]]


def gross_of(draw, kind):
    if kind == "zero":
        return 0
    if kind == "neg":
        return -(120 + draw.below(2400))
    if kind == "low":
        return 180 + draw.below(700)
    if kind == "high":
        return 8600 + draw.below(15000)
    if kind == "cap_gross":
        return 9100 + draw.below(12000)
    return 1600 + draw.below(4800)


def fui_of(gross, kind):
    if kind == "zero":
        return 0
    if kind == "same":
        return gross
    if kind == "cap":
        return 7000
    if gross <= 1:
        return 0 if gross <= 0 else 1
    return max(1, gross // 2)


def wh_of(draw, kind, gross):
    if kind == "zero":
        return 0
    if kind == "neg":
        return -(10 + draw.below(500))
    span = gross // 5 if gross > 50 else 40
    if span < 1:
        span = 1
    return 15 + draw.below(span)


def choose_cue(slot, status, draw):
    if status == "regular":
        if slot in (2, 3):
            return "regular"
        if slot == 0:
            return "fica applies"
        if draw.below(2) == 0:
            return "regular"
        return "fica applies"
    if slot == 2:
        return "exempt from fica"
    if slot == 4:
        return "fica exempt"
    if draw.below(2) == 0:
        return "fica exempt"
    return "exempt from fica"


def pick_names(draw, count):
    firsts = shuffled(draw, FIRSTS)
    lasts = shuffled(draw, LASTS)
    names = []
    index = 0
    while index < count:
        names.append(firsts[index] + " " + lasts[index])
        index += 1
    return names


def choose_dates(draw, period_end, filing_due, count):
    if count <= 0:
        return []
    end = datetime.datetime.strptime(period_end, "%Y-%m-%d")
    due = datetime.datetime.strptime(filing_due, "%Y-%m-%d")
    cursor = end - datetime.timedelta(days=75)
    stop = due - datetime.timedelta(days=1)
    days = []
    while cursor <= stop:
        stamp = cursor.strftime("%Y-%m-%d")
        if stamp != period_end:
            days.append(stamp)
        cursor += datetime.timedelta(days=1)
    chosen = []
    guard = 0
    while len(chosen) < count and guard < 400:
        guard += 1
        stamp = days[draw.below(len(days))]
        if stamp not in chosen:
            chosen.append(stamp)
    chosen.sort()
    if len(chosen) != count:
        raise RuntimeError("deposit dates")
    return chosen


def build_pack(index, draw, employer, period):
    slot = index % 10
    period_end, filing_due = period
    ss_val, ss_text = num_text(SS_RATES[slot])
    med_val, med_text = num_text(MED_RATES[slot])
    fui_val, fui_text = num_text(FUI_RATES[slot])
    profile = PROFILES[slot]
    names = pick_names(draw, len(profile))
    employees = []
    emp_index = 0
    while emp_index < len(profile):
        status, gross_kind, fui_kind, wh_kind = profile[emp_index]
        gross = gross_of(draw, gross_kind)
        if fui_kind == "cap" and gross <= 7000:
            gross = 7600 + draw.below(8000)
        fui = fui_of(gross, fui_kind)
        wh = wh_of(draw, wh_kind, gross)
        employees.append({
            "name": names[emp_index],
            "status": status,
            "cue": choose_cue(slot, status, draw),
            "gross_wages": int(gross),
            "fui_wage_base": int(fui),
            "federal_withholding": int(wh),
        })
        emp_index += 1
    if slot % 2 == 1:
        employees.reverse()
    dates = choose_dates(draw, period_end, filing_due, DEP_COUNTS[slot])
    deposits = []
    dep_index = 0
    while dep_index < len(dates):
        if slot == 5 and dep_index == len(dates) - 1:
            amount = -(40 + draw.below(1500))
        else:
            amount = 75 + draw.below(12000)
        deposits.append({"date": dates[dep_index], "amount": int(amount)})
        dep_index += 1
    if slot % 3 == 0 and deposits:
        deposits.reverse()
    return {
        "employer": employer,
        "period_end": period_end,
        "filing_due": filing_due,
        "ss_val": ss_val,
        "ss_text": ss_text,
        "med_val": med_val,
        "med_text": med_text,
        "fui_val": fui_val,
        "fui_text": fui_text,
        "employees": employees,
        "deposits": deposits,
    }


def ensure_statuses(packs):
    seen = set()
    for pack in packs:
        for emp in pack["employees"]:
            seen.add(emp["status"])
    if "exempt_from_fica" not in seen:
        for pack in packs:
            if len(pack["employees"]) >= 2:
                pack["employees"][-1]["status"] = "exempt_from_fica"
                pack["employees"][-1]["cue"] = "fica exempt"
                break
    if "regular" not in seen:
        for pack in packs:
            if pack["employees"]:
                pack["employees"][0]["status"] = "regular"
                pack["employees"][0]["cue"] = "fica applies"
                break


def use_commas(slot):
    return slot % 3 == 0


def show_rate(slot, raw):
    if slot % 2 == 0:
        return raw + "%"
    return raw + " percent"


def employees_block(slot, pack):
    commas = use_commas(slot)
    lines = [EMP_HEADERS[slot]]
    for emp in pack["employees"]:
        lines.append(EMP_PATTERNS[slot].format(
            name=emp["name"],
            cue=emp["cue"],
            g=fmt_amt(emp["gross_wages"], commas),
            f=fmt_amt(emp["fui_wage_base"], commas),
            w=fmt_amt(emp["federal_withholding"], commas),
        ))
    return "\n".join(lines)


def deposits_block(slot, pack):
    if not pack["deposits"]:
        return DEP_EMPTY[slot]
    commas = use_commas(slot)
    lines = [DEP_HEADERS[slot]]
    for dep in pack["deposits"]:
        lines.append(DEP_PATTERNS[slot].format(
            date=dep["date"],
            amt=fmt_amt(dep["amount"], commas),
        ))
    return "\n".join(lines)


def render(index, pack):
    slot = index % 10
    blocks = (
        INTROS[slot],
        EMPLOYER_LINES[slot].format(employer=pack["employer"]),
        PERIOD_LINES[slot].format(
            quarter=quarter_name(pack["period_end"]),
            period_end=pack["period_end"],
        ),
        DUE_LINES[slot].format(filing_due=pack["filing_due"]),
        RATE_TEXT[slot].format(
            ss=show_rate(slot, pack["ss_text"]),
            med=show_rate(slot, pack["med_text"]),
            fui=show_rate(slot, pack["fui_text"]),
        ),
        employees_block(slot, pack),
        deposits_block(slot, pack),
        CLOSES[slot],
    )
    parts = []
    for key in ORDERS[slot]:
        parts.append(blocks[key])
    return "\n\n".join(parts)


def facts_of(pack):
    employees = []
    for emp in pack["employees"]:
        employees.append({
            "name": emp["name"],
            "status": emp["status"],
            "gross_wages": emp["gross_wages"],
            "fui_wage_base": emp["fui_wage_base"],
            "federal_withholding": emp["federal_withholding"],
        })
    deposits = []
    for dep in pack["deposits"]:
        deposits.append({"date": dep["date"], "amount": dep["amount"]})
    return {
        "employer": pack["employer"],
        "period_end": pack["period_end"],
        "filing_due": pack["filing_due"],
        "employees": employees,
        "deposits": deposits,
        "rates": {
            "ss_rate": pack["ss_val"],
            "medicare_rate": pack["med_val"],
            "fui_rate": pack["fui_val"],
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    draw = Draw(args.seed)
    employers = shuffled(draw, EMPLOYERS)
    periods = shuffled(draw, PERIODS)
    packs = []
    index = 0
    while index < args.per_task:
        packs.append(build_pack(
            index,
            draw,
            employers[index % len(employers)],
            periods[index % len(periods)],
        ))
        index += 1
    ensure_statuses(packs)
    index = 0
    while index < args.per_task:
        pack = packs[index]
        row = {
            "id": "v-1273-" + f"{index:02d}",
            "sample_no": 1273,
            "input": render(index, pack),
            "facts": facts_of(pack),
        }
        sys.stdout.write(json.dumps(row) + "\n")
        index += 1


if __name__ == "__main__":
    main()
