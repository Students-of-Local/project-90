import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1223

FIRST = ["Nell", "Oscar", "Ruth", "Elena", "Jonah", "Ida", "Glen", "Nora", "Vera", "Seth", "Cora", "Leon", "Mina", "Theo", "Hugh", "Paul"]
LAST = ["Pell", "Drummond", "Vasquez", "Lind", "Abebe", "Keller", "Nwosu", "Hart", "Quinn", "Solano", "Okoye", "Brennan", "Ibarra", "Cho", "Cruz-Vega", "Nolan", "Bergstrom", "Padilla"]
BANKS = ["Northline Bank", "Cedar Mutual", "Lakeshore Trust", "Prairie Savings", "Ironwood Bank", "Maple Civic Bank", "Redcliff Trust", "Clearwater Savings", "Summit Depository", "Harrow Savings"]
BOSSES = ["Pat Ruiz", "Sam Doyle", "Kim Alvarez", "Robin Shah", "Evan Brooks", "Lou Parker", "Chris Nunez", "Jean Holt"]
DEPTS = ["dock operations", "accounts payable", "front office", "plant stores", "mail room", "clinic desk", "parts cage", "file room"]
TITLES = ["billing specialist", "shipping clerk", "records assistant", "maintenance helper", "reception clerk", "parts counter", "lab aide", "file clerk"]
HOURLY = [16, 17.5, 18.25, 19, 21.5, 22.75, 24, 26.5, 28, 31.25, 33, 36.5, 38, 42]
SALARY = [36400, 41250, 44800, 48600, 52300, 54750, 58200, 61500, 64000, 67250, 71800, 76400]
HOURS = [20, 24, 30, 32, 35, 36, 37.5, 38, 40]
ALLOW = [0, 1, 2, 3, 4, 5, 6]
RETIRE = [0, 1, 2, 3, 4, 5, 6, 8, 10, 3.5, 4.5, 6.5]
PAY_CUES = {"hourly": ["hourly", "per hour", "$/hr"], "salaried": ["salaried", "annual salary", "per year"]}
STATUS = ["single", "married", "head_of_household"]
STATUS_CUES = {"single": ["single"], "married": ["married"], "head_of_household": ["head of household"]}
HEALTH = ["none", "employee_only", "family"]
HEALTH_CUES = {"none": ["declined", "no coverage"], "employee_only": ["employee only"], "family": ["family coverage", "family plan"]}
WORDS = ["clover", "marble", "cinder", "lantern", "willow", "copper", "pebble", "quartz", "birch", "flint", "amber", "spruce", "cobalt", "linen", "yarrow", "thistle", "poppy", "kelp", "mosaic", "fiddle", "napkin", "bucket", "candle", "gravel", "indigo", "jasper", "kernel", "ladder", "meadow", "needle", "orchid", "parcel", "quarry", "ribbon", "saddle", "timber", "velvet", "walnut", "yellow", "zephyr"]
PREFIXES = ["NH-", "EE", "P-", "W", "T-"]
SITES = [
    ("Larkspur Foods", "Millford"),
    ("Hilltop Hardware", "Oak Bend"),
    ("Red Maple Clinic", "Harrow"),
    ("Cedar Dock Co", "Pine Dock"),
    ("Ironwood Bakery", "Glassford"),
    ("Prairie Glass", "Lowridge"),
    ("Northwind Library", "Kent Yard"),
    ("Brightline Transit", "Westmill"),
    ("Stonegate Mills", "Stonegate"),
    ("Civic Works", "Civic Lot"),
]
ROUTES = [
    "Payroll clerk action: process the new employee paperwork and enter the employee information into the payroll system.",
    "Desk instruction: process paperwork for the new employee, then enter the employee information into the payroll system.",
    "Routing slip: the new employee paperwork is ready to process. Enter the employee information into the payroll system.",
    "Packet note: process this new employee paperwork. Then enter the employee information into the payroll system.",
    "Use this packet to process the new employee paperwork and enter the employee information into the payroll system.",
    "Import note: process the new employee paperwork in this file and enter the employee information into the payroll system.",
    "Memo to the payroll desk: process the new employee paperwork and enter the employee information into the payroll system.",
    "Clerk queue: process the new employee paperwork in this packet and enter the employee information into the payroll system.",
    "Fax note to payroll: process the new employee paperwork and enter the employee information into the payroll system.",
    "Setup sheet: process the new employee paperwork printed below and enter the employee information into the payroll system.",
]
ORDERS = [
    ["id", "tax", "bank", "health", "retire", "wage", "hours", "date", "notes"],
    ["date", "wage", "hours", "id", "health", "retire", "tax", "bank", "notes"],
    ["health", "retire", "id", "date", "bank", "tax", "wage", "hours", "notes"],
    ["wage", "hours", "date", "tax", "bank", "health", "retire", "id", "notes"],
    ["bank", "hours", "id", "tax", "wage", "health", "retire", "date", "notes"],
    ["notes", "date", "bank", "retire", "health", "hours", "wage", "tax", "id"],
    ["tax", "id", "wage", "bank", "date", "hours", "retire", "health", "notes"],
    ["retire", "health", "tax", "bank", "wage", "hours", "date", "id", "notes"],
    ["hours", "wage", "bank", "date", "id", "tax", "health", "retire", "notes"],
    ["id", "date", "notes", "bank", "wage", "hours", "retire", "health", "tax"],
]
HEADS = ["Identity sheet", "Withholding sheet", "Deposit form", "Medical choice", "Deferral", "Offer", "Roster", "Schedule", "Notes"]
HEADS_B = ["I-9 block", "W-4 block", "ACH slip", "Benefit medical", "Benefit deferral", "Pay offer", "Weekly roster", "Report-in block", "Side notes"]
KEYS = ["id", "tax", "bank", "health", "retire", "wage", "hours", "date", "notes"]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def num(seed, n):
    return int.from_bytes(digest(seed, n)[:8], "big")


def pick(seed, n, seq):
    return seq[num(seed, n) % len(seq)]


def spread(seed, key, options, count):
    chosen = [pick(seed, f"{key}-{i}", options) for i in range(count)]
    if count < 2 or len(options) < 2:
        return chosen
    target = min(len(options), count)
    seen = []
    for value in chosen:
        if value not in seen:
            seen.append(value)
    missing = [value for value in options if value not in seen]
    while len(seen) < target and missing:
        want = missing.pop(0)
        for index, value in enumerate(chosen):
            if chosen.count(value) > 1:
                chosen[index] = want
                seen.append(want)
                break
        else:
            break
    if len(set(chosen)) < 2:
        for value in options:
            if value != chosen[0]:
                chosen[0] = value
                break
    return chosen


def bounded(text, phrase, ignore_case=False):
    if not phrase.strip():
        return False
    hay = text.casefold() if ignore_case else text
    needle = phrase.casefold() if ignore_case else phrase
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return False
        before = hay[at - 1] if at else ""
        after_at = at + len(needle)
        after = hay[after_at] if after_at < len(hay) else ""
        if not (before.isalnum() or before == "_") and not (after.isalnum() or after == "_"):
            return True
        start = at + 1


def qty(value):
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def money(value):
    if isinstance(value, int) or (isinstance(value, float) and value.is_integer()):
        return f"{int(value):,}"
    return f"{value:.2f}"


def tag_for(index):
    base = len(WORDS)
    first = WORDS[index % base]
    if index < base:
        return first
    second = WORDS[(index // base) % base]
    return f"{first}-{second}"


def choose_free(seed, n, seq, banned):
    for shift in range(len(seq)):
        value = seq[(num(seed, n) + shift) % len(seq)]
        if not any(bounded(value, item) or bounded(item, value) for item in banned if item):
            return value
    return seq[num(seed, n) % len(seq)]


def wage_cell(c):
    cue, shown = c["pay_cue"], c["money"]
    if cue == "hourly":
        return f"hourly ${shown}"
    if cue == "per hour":
        return f"${shown} per hour"
    if cue == "$/hr":
        return f"$/hr ${shown}"
    if cue == "salaried":
        return f"salaried ${shown}"
    if cue == "annual salary":
        return f"annual salary ${shown}"
    return f"${shown} per year"


def wage_line(c, style):
    cue, shown, where, title = c["pay_cue"], c["money"], c["where"], c["title"]
    if style == 0:
        if cue == "hourly":
            return f"The signed offer for the {title} seat at {where} is hourly, and the wage cell shows ${shown} for the day shift with no draw."
        if cue == "per hour":
            return f"The signed offer for the {title} seat at {where} shows ${shown} per hour for the day shift with no draw."
        if cue == "$/hr":
            return f"The wage grid for the {title} seat at {where} is marked $/hr and the wage cell shows ${shown} for the day shift."
        if cue == "salaried":
            return f"The signed offer for the {title} seat at {where} says the worker is salaried, and the pay cell shows ${shown} for the year-round seat."
        if cue == "annual salary":
            return f"The signed offer for the {title} seat at {where} lists an annual salary of ${shown} for the year-round seat with no draw."
        return f"The signed offer for the {title} seat at {where} sets pay at ${shown} per year for the year-round seat with no draw."
    if cue == "hourly":
        return f"Offer page for the {title} seat at {where} states hourly wages and shows ${shown} in the wage cell for the day shift."
    if cue == "per hour":
        return f"Offer page for the {title} seat at {where} shows ${shown} per hour in the wage cell for the day shift."
    if cue == "$/hr":
        return f"Offer page for the {title} seat at {where} is marked $/hr and shows ${shown} for the day shift."
    if cue == "salaried":
        return f"Offer page for the {title} seat at {where} records that the worker is salaried and shows ${shown} in the pay cell."
    if cue == "annual salary":
        return f"Offer page for the {title} seat at {where} records an annual salary of ${shown} for the year-round seat."
    return f"Offer page for the {title} seat at {where} sets the pay cell at ${shown} per year for the year-round seat."


def other_cues(group, chosen):
    found = []
    for values in group.values():
        for cue in values:
            if cue != chosen:
                found.append(cue)
    return found


def audit(text, facts, pay_cue, status_cue, health_cue, ctx):
    employee = facts["employee"]
    needed = [
        employee["first_name"], employee["last_name"], employee["employee_id"],
        facts["bank"]["bank_name"], facts["bank"]["account_last4"], facts["start_date"],
        ctx["money"], ctx["hours"], ctx["allow"], ctx["pct"],
    ]
    for phrase in needed:
        if not bounded(text, phrase):
            raise RuntimeError("missing phrase")
    for phrase, group in ((pay_cue, PAY_CUES), (status_cue, STATUS_CUES), (health_cue, HEALTH_CUES)):
        if not bounded(text, phrase, True):
            raise RuntimeError("missing cue")
        for other in other_cues(group, phrase):
            if bounded(text, other, True):
                raise RuntimeError("extra cue")


def prose(c, layout, company, city):
    style = layout % 2
    where, first, last, eid = c["where"], c["first"], c["last"], c["eid"]
    title, dept, bank, last4 = c["title"], c["dept"], c["bank"], c["last4"]
    if style == 0:
        parts = {
            "id": f"Legal given name {first} and legal family name {last} are on the identity sheet, and the HR file number is {eid}. Job title {title} in {dept}.",
            "tax": f"On the federal withholding sheet for {where}, the box checked is {c['status_cue']}, and the person is claiming {c['allow']} allowances.",
            "bank": f"The direct deposit form names {bank} as the depository, and the checking account last four are {last4}.",
            "health": f"The medical choice on the benefit sheet for {where} is {c['health_cue']}.",
            "retire": f"The paycheck deferral chosen on that benefit sheet is {c['pct']} of gross, sent to the retirement plan.",
            "wage": wage_line(c, 0),
            "hours": f"The posted roster in {dept} at {where} puts this {title} on duty for {c['hours']} hours across the week.",
            "date": f"The report-in day on the schedule is {c['date']}.",
            "notes": f"Supervisor {c['boss']} can be reached at extension {c['ext']}. Uniform cage hold $13 is refundable and is not wages. Parking stall {c['stall']} is assigned by facilities. Control tag {c['tag']}.",
        }
        heads = HEADS
    else:
        parts = {
            "id": f"Identity page for {where}: given name {first}; family name {last}; file {eid}. The seat is {title} in {dept}.",
            "tax": f"Federal box on the W-4 for {where} reads {c['status_cue']}. The allowances line shows the hire claiming {c['allow']} allowances.",
            "bank": f"Deposit slip for {where} lists {bank}. Checking account last four are {last4}.",
            "health": f"Medical line for {where} reads {c['health_cue']}.",
            "retire": f"Deferral line for {where} reads {c['pct']} of gross toward the retirement plan.",
            "wage": wage_line(c, 1),
            "hours": f"Roster for the {title} seat at {where} schedules this person for {c['hours']} hours in the week.",
            "date": f"Schedule block for {where} uses {c['date']} as the report-in day.",
            "notes": f"Supervisor {c['boss']} uses extension {c['ext']}. A refundable uniform hold of $13 sits outside wages. Facilities assigned parking stall {c['stall']}. Control tag {c['tag']}.",
        }
        heads = HEADS_B
    if layout == 4:
        parts["notes"] += " Voided scratch from an old requisition: skip 99, which is not pay, withholding, deferral, or the schedule."
    blocks = [f"{company} - {city} new-hire packet", ROUTES[layout], f"Control tag {c['tag']}."]
    labels = dict(zip(KEYS, heads))
    for key in ORDERS[layout]:
        blocks.append(labels[key])
        blocks.append(parts[key])
    return "\n".join(blocks)


def codebook(c, company, city):
    row = "|".join([
        c["first"], c["last"], c["eid"], wage_cell(c), c["hours"], c["status_cue"], c["allow"],
        c["health_cue"], c["pct"], c["bank"], c["last4"], c["date"], c["title"], c["dept"],
    ])
    return "\n".join([
        f"{company} - {city} payroll import",
        ROUTES[5],
        f"Control tag {c['tag']}.",
        "Codebook for the import row: A given name; B family name; C file number; D wage cell; E on-duty count; F federal box; G withholding count; H medical choice; I deferral; J depository; K last four; L report-in day; M seat; N department.",
        "Import row:",
        row,
        f"Supervisor {c['boss']} uses extension {c['ext']}. Uniform hold $13 is not wages. Parking stall {c['stall']}. Skip voided figure 99 from an old requisition.",
    ])


def screen(c, company, city):
    return "\n".join([
        f"{company} - {city} payroll master",
        ROUTES[9],
        f"Control tag {c['tag']}.",
        "Fields below were read off the signed new-hire forms.",
        f"report-in day: {c['date']}",
        f"depository: {c['bank']}",
        f"last four: {c['last4']}",
        f"medical choice: {c['health_cue']}",
        f"deferral: {c['pct']}",
        f"federal box: {c['status_cue']}",
        f"withholding count: {c['allow']}",
        f"wage cell: {wage_cell(c)}",
        f"on duty count: {c['hours']}",
        f"given name: {c['first']}",
        f"family name: {c['last']}",
        f"file number: {c['eid']}",
        f"seat: {c['title']}",
        f"department: {c['dept']}",
        f"supervisor: {c['boss']}",
        f"extension: {c['ext']}",
        f"parking stall: {c['stall']}",
        "Uniform hold $13 is outside wages.",
    ])


def build_case(seed, index, pay_type, status, health):
    first = pick(seed, f"first-{index}", FIRST)
    last = choose_free(seed, f"last-{index}", LAST, [first])
    boss = choose_free(seed, f"boss-{index}", BOSSES, [first, last])
    title = pick(seed, f"title-{index}", TITLES)
    dept = pick(seed, f"dept-{index}", DEPTS)
    layout = index % len(ORDERS)
    company, city = SITES[layout]
    banks = [item for item in BANKS if item.split()[0] != company.split()[0]]
    bank = choose_free(seed, f"bank-{index}", banks, [first, last, company, city])
    if pay_type == "hourly":
        rate = pick(seed, f"rate-{index}", HOURLY)
    else:
        rate = pick(seed, f"rate-{index}", SALARY)
    hours = pick(seed, f"hours-{index}", HOURS)
    allow = pick(seed, f"allow-{index}", ALLOW)
    retire = pick(seed, f"retire-{index}", RETIRE)
    if index % 10 == 0:
        hours, allow, retire = 20, 0, 0
    elif index % 10 == 1:
        hours = 37.5
    elif index % 10 == 2:
        retire = 6.5
    elif index % 10 == 3:
        allow = 6
    elif index % 10 == 4:
        hours = 24
    raw = num(seed, f"acct-{index}") % 10000
    if index % 3 == 1:
        raw = raw % 800
    last4 = f"{raw:04d}"
    if last4 == "2026":
        last4 = "0148"
    eid = pick(seed, f"pre-{index}", PREFIXES) + str(10000 + num(seed, f"eid-{index}") % 90000)
    pay_cue = pick(seed, f"pcue-{index}", PAY_CUES[pay_type])
    status_cue = pick(seed, f"scue-{index}", STATUS_CUES[status])
    health_cue = pick(seed, f"hcue-{index}", HEALTH_CUES[health])
    pct = f"{qty(retire)}%" if num(seed, f"pctstyle-{index}") % 2 == 0 else f"{qty(retire)} percent"
    ctx = {
        "first": first, "last": last, "eid": eid, "bank": bank, "last4": last4,
        "where": f"{company} in {city}", "title": title, "dept": dept, "boss": boss,
        "pay_cue": pay_cue, "money": money(rate), "hours": qty(hours),
        "status_cue": status_cue, "allow": qty(allow), "health_cue": health_cue,
        "pct": pct, "date": f"2026-{1 + num(seed, f'month-{index}') % 12:02d}-{1 + num(seed, f'day-{index}') % 28:02d}",
        "ext": str(400 + num(seed, f"ext-{index}") % 500),
        "stall": str(60 + num(seed, f"stall-{index}") % 30),
        "tag": tag_for(index),
    }
    if layout == 5:
        text = codebook(ctx, company, city)
    elif layout == 9:
        text = screen(ctx, company, city)
    else:
        text = prose(ctx, layout, company, city)
    facts = {
        "employee": {"first_name": first, "last_name": last, "employee_id": eid, "pay_type": pay_type},
        "pay": {"rate": rate, "hours_per_week": hours},
        "tax": {"filing_status": status, "allowances": allow},
        "deductions": {"health_plan": health, "retirement_pct": retire},
        "bank": {"account_last4": last4, "bank_name": bank},
        "start_date": ctx["date"],
    }
    audit(text, facts, pay_cue, status_cue, health_cue, ctx)
    return text, facts


def cases(seed, count):
    pay_types = spread(seed, "pay", ["hourly", "salaried"], count)
    statuses = spread(seed, "status", STATUS, count)
    healths = spread(seed, "health", HEALTH, count)
    rows = []
    seen = set()
    for index in range(count):
        text, facts = build_case(seed, index, pay_types[index], statuses[index], healths[index])
        folded = " ".join(text.split()).lower()
        if folded in seen:
            raise RuntimeError("duplicate input")
        seen.add(folded)
        rows.append({"id": f"v-s1223-{index:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in cases(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
