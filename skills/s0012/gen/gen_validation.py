import argparse
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP, ROUND_DOWN

CATS = ["food", "beverage", "supplies", "utilities", "repairs", "marketing"]
CUES = {
    "food": ["Food", "Food cost"],
    "beverage": ["Beverage", "Bar"],
    "supplies": ["Supplies", "Paper & cleaning"],
    "utilities": ["Utilities", "Gas & electric"],
    "repairs": ["Repairs", "Maintenance"],
    "marketing": ["Marketing", "Advertising"],
}
VENDORS = {
    "food": ["Harborlight Produce", "Prairie Meats", "Summit Dairy", "Greenfield Wholesale"],
    "beverage": ["Copperline Bottling", "Northwind Coffee", "Valley Keg Co", "Delta Bottling"],
    "supplies": ["Anchor Packaging", "BrightWash Goods", "City Linen Co", "Summit Wipers"],
    "utilities": ["Riverbend Power", "Clearwell Water", "Metro Steam Co", "Hillside Power"],
    "repairs": ["Ironside Mechanical", "Kestrel Hood Service", "Apex Coolers", "Oaklane Service"],
    "marketing": ["Northline Press", "Brightside Media", "Local Ledger Ads", "Lampblack Design"],
}
NOTES = {
    "food": "produce crate",
    "beverage": "keg delivery",
    "supplies": "napkins and liners",
    "utilities": "meter reading",
    "repairs": "cooler compressor",
    "marketing": "menu reprint",
}
RESTAURANTS = [
    "Red Lantern Kitchen", "North Pier Cafe", "Maple Court Diner", "Glassworks Tavern",
    "Iron Kettle House", "Blue Heron Grill", "Stonebridge Eatery", "Larkspur Room",
    "Copper Pot Cafe", "Hearthside Grill", "Orchard Row Supper", "Juniper Table",
]
MONTHS = ["March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
STATIONS = ["dining room", "patio", "lunch service", "private dining", "upstairs room"]
FIRST = ["Rosa", "Eli", "Priya", "Owen", "Nina", "Jonah", "Leah", "Maya", "Helen", "Derek", "Farah", "Willa"]
LAST = ["Nguyen", "Navarro", "Shah", "Blake", "Costa", "Keller", "Pellegrino", "Feldman", "Cho", "Soto", "Daley", "Varga"]
APPR_LAST = ["Singh", "Patel", "Okafor", "Brandt", "Ito", "Brooks", "Marsh", "Quill", "Huang", "Okoye"]
OUT_LAST = ["Moss", "Pell", "Voss", "Adelman", "Crowe", "Brennan", "Farouk", "Ibrahim"]
INITS = list("ABCDEFGHJKLMNPRSTW")
PREFS = ["BILL", "SLIP", "TKT", "CHK", "RCV", "DOCK", "AP", "VOUCH", "PUR", "REQ"]
STYLES = ["plain", "dollar", "comma", "dollarcomma"]
SEPS = [" // ", " :: ", " / ", " ~ ", " .. ", " | ", " ;; ", " + ", " <> ", " ** "]
LABELS = {
    "name": "name", "hours": "paid hours", "rate": "hourly", "sheet": "card",
    "ref": "reference", "vendor": "supplier", "note": "delivery", "cue": "class",
    "amount": "dollars", "signer": "signer",
}
SPECS = [
    {
        "banner": "House close folder, {month}, {station}",
        "intro": "Walk the supplier bills, the hourly cards, and the allowance sheet before the books close.",
        "sign_title": "Signature card",
        "sign_lead": "Names on the signature card",
        "allow_title": "Spend allowances",
        "allow_legend": "Class then the dollars follows",
        "wage_title": "Hourly payroll",
        "wage_line": "Hourly wages for {month}  dollars {wage}",
        "crew_title": "Punch card roster",
        "slip_title": "Supplier bill stack",
        "close": "End of house close folder",
        "order": ["sign", "allow", "wage", "crew", "slips"],
        "crew_order": ["name", "hours", "rate", "sheet"],
        "slip_order": ["ref", "vendor", "note", "cue", "amount", "signer"],
    },
    {
        "banner": "Night drop envelope, {month}, {station}",
        "intro": "The night manager left the wage cards, the clearance list, and the supplier stack for review.",
        "sign_title": "Clearance list",
        "sign_lead": "Bills are accepted only from these people",
        "allow_title": "What the house allowed",
        "allow_legend": "Each class and its dollars follows",
        "wage_title": "Crew wages",
        "wage_line": "Crew wages for {month}  dollars {wage}",
        "crew_title": "Hourly card roster",
        "slip_title": "Payables stack",
        "close": "End of night drop",
        "order": ["slips", "crew", "wage", "allow", "sign"],
        "crew_order": ["sheet", "name", "rate", "hours"],
        "slip_order": ["signer", "amount", "cue", "vendor", "note", "ref"],
    },
    {
        "banner": "District walk sheet, {month}, {station}",
        "intro": "District visit: compare each bill with the clearance list and the allowance sheet.",
        "sign_title": "Who may sign",
        "sign_lead": "Clearance is limited to these names",
        "allow_title": "Allowance sheet",
        "allow_legend": "Allowance by class follows",
        "wage_title": "Wage cards header",
        "wage_line": "Reserved wages for {month}  dollars {wage}",
        "crew_title": "Wage card roster",
        "slip_title": "Received bill stack",
        "close": "End of district walk sheet",
        "order": ["crew", "slips", "sign", "allow", "wage"],
        "crew_order": ["name", "sheet", "hours", "rate"],
        "slip_order": ["amount", "cue", "ref", "vendor", "note", "signer"],
    },
    {
        "banner": "Owner packet, {month}, {station}",
        "intro": "Ownership asked for the hourly cards and the supplier stack to be checked against the allowance.",
        "sign_title": "Signer roll",
        "sign_lead": "These names are on the office card",
        "allow_title": "Class allowances",
        "allow_legend": "Class beside its dollars follows",
        "wage_title": "Labor plan",
        "wage_line": "Wage pool for {month}  dollars {wage}",
        "crew_title": "Crew card roster",
        "slip_title": "Vendor slip stack",
        "close": "End of owner packet",
        "order": ["allow", "sign", "slips", "crew", "wage"],
        "crew_order": ["rate", "hours", "name", "sheet"],
        "slip_order": ["vendor", "note", "amount", "cue", "signer", "ref"],
    },
    {
        "banner": "Bookkeeper tape, {month}, {station}",
        "intro": "Tape from the bookkeeper: allowances, cards, and supplier slips for the period.",
        "sign_title": "Names with signing power",
        "sign_lead": "Payables will take a signature from these names only",
        "allow_title": "Allowed by class",
        "allow_legend": "One class on each line follows",
        "wage_title": "Hourly pool",
        "wage_line": "Wages held for {month}  dollars {wage}",
        "crew_title": "Time card roster",
        "slip_title": "Check request stack",
        "close": "End of bookkeeper tape",
        "order": ["wage", "crew", "slips", "allow", "sign"],
        "crew_order": ["hours", "name", "sheet", "rate"],
        "slip_order": ["cue", "amount", "signer", "ref", "vendor", "note"],
    },
    {
        "banner": "Weekly control binder, {month}, {station}",
        "intro": "Binder order for the week: bills first, then cards, then what the house allowed.",
        "sign_title": "Office signer card",
        "sign_lead": "The office card lists these names",
        "allow_title": "House allowances",
        "allow_legend": "Class lines with dollars follows",
        "wage_title": "Crew draw",
        "wage_line": "Hourly pool for {month}  dollars {wage}",
        "crew_title": "Staff card roster",
        "slip_title": "Delivery slip stack",
        "close": "End of weekly binder",
        "order": ["slips", "allow", "sign", "crew", "wage"],
        "crew_order": ["name", "rate", "sheet", "hours"],
        "slip_order": ["note", "vendor", "ref", "signer", "amount", "cue"],
    },
    {
        "banner": "Receiving clipboard, {month}, {station}",
        "intro": "Clipboard from receiving, with the signer card and the allowance copied behind the slips.",
        "sign_title": "Clearance card",
        "sign_lead": "A bill needs one of these names on it",
        "allow_title": "Allowance copy",
        "allow_legend": "Copied class dollars follows",
        "wage_title": "Wage reserve",
        "wage_line": "Staff wages for {month}  dollars {wage}",
        "crew_title": "Punch roster",
        "slip_title": "Dock bill stack",
        "close": "End of receiving clipboard",
        "order": ["crew", "sign", "wage", "slips", "allow"],
        "crew_order": ["sheet", "hours", "rate", "name"],
        "slip_order": ["ref", "cue", "amount", "signer", "vendor", "note"],
    },
    {
        "banner": "Labor and payables pack, {month}, {station}",
        "intro": "Pack for labor and payables. Start with the cards, then the slips, then the allowance.",
        "sign_title": "People who can sign",
        "sign_lead": "Clearance names for supplier bills",
        "allow_title": "Class caps",
        "allow_legend": "Caps by class follows",
        "wage_title": "Staff pool",
        "wage_line": "Crew pool for {month}  dollars {wage}",
        "crew_title": "Card roster",
        "slip_title": "Posted bill stack",
        "close": "End of labor pack",
        "order": ["sign", "slips", "crew", "allow", "wage"],
        "crew_order": ["name", "hours", "sheet", "rate"],
        "slip_order": ["vendor", "ref", "signer", "note", "cue", "amount"],
    },
    {
        "banner": "Saturday review packet, {month}, {station}",
        "intro": "Saturday packet: one card per person and one line per supplier slip.",
        "sign_title": "Signing power",
        "sign_lead": "These names can OK a supplier bill",
        "allow_title": "Allowance lines",
        "allow_legend": "Lines of class dollars follows",
        "wage_title": "Hourly plan",
        "wage_line": "Wage reserve for {month}  dollars {wage}",
        "crew_title": "Hourly roster",
        "slip_title": "Open bill stack",
        "close": "End of Saturday packet",
        "order": ["allow", "wage", "sign", "slips", "crew"],
        "crew_order": ["rate", "name", "hours", "sheet"],
        "slip_order": ["amount", "signer", "ref", "cue", "note", "vendor"],
    },
    {
        "banner": "Controller desk copy, {month}, {station}",
        "intro": "Desk copy for the controller. Allowances are last so the slips get read first.",
        "sign_title": "Posted clearance",
        "sign_lead": "Posted names for bill clearance",
        "allow_title": "Allowed amounts",
        "allow_legend": "Class figures follows",
        "wage_title": "Crew reserve",
        "wage_line": "Hourly draw for {month}  dollars {wage}",
        "crew_title": "Crew roster",
        "slip_title": "Controller bill stack",
        "close": "End of controller copy",
        "order": ["slips", "wage", "allow", "crew", "sign"],
        "crew_order": ["hours", "sheet", "name", "rate"],
        "slip_order": ["signer", "ref", "vendor", "amount", "note", "cue"],
    },
]


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def draw(self):
        seed, n = self.seed, self.n
        value = int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], "big")
        self.n = n + 1
        return value


def take(bag, pool, k):
    pool = list(pool)
    out = []
    for _ in range(k):
        out.append(pool.pop(bag.draw() % len(pool)))
    return out


def pick(bag, seq):
    return seq[bag.draw() % len(seq)]


def qnum(q):
    whole, rem = divmod(int(q), 4)
    if rem == 0:
        return whole
    return whole + rem / 4.0


def plain(n):
    if isinstance(n, int):
        return str(n)
    quarters = round(n * 4)
    whole, rem = divmod(quarters, 4)
    if rem == 0:
        return str(whole)
    if rem == 1:
        return f"{whole}.25"
    if rem == 2:
        return f"{whole}.5"
    return f"{whole}.75"


def fancy(n, style):
    text = plain(n)
    if style in ("comma", "dollarcomma"):
        if "." in text:
            whole, frac = text.split(".")
            text = f"{int(whole):,}.{frac}"
        else:
            text = f"{int(text):,}"
    if style in ("dollar", "dollarcomma"):
        text = "$" + text
    return text


def dec_to_num(q):
    text = format(q, "f")
    if "." not in text:
        return int(text)
    whole, frac = text.split(".")
    frac = frac.rstrip("0")
    if not frac:
        return int(whole)
    return float(whole + "." + frac)


def sheet_word(timesheet, index):
    if timesheet == "signed":
        return "signed off" if index % 2 else "signed"
    return "missing" if index % 2 else "unsigned"


def cat_word(cat, salt):
    return CUES[cat][salt % 2]


def legend(order):
    return "Columns run " + ", ".join(LABELS[key] for key in order) + " follows"


def join_row(order, row, sep):
    return sep.join(row[key] for key in order)


def payroll_figure(index, crew):
    total = Decimal(0)
    for person in crew:
        total += Decimal(str(person["hours"])) * Decimal(str(person["rate"]))
    total_r = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    whole = int(total_r.to_integral_value(rounding=ROUND_DOWN))
    mode = index % 3
    if mode == 0:
        budget = whole + 1
        if Decimal(budget) <= total_r:
            budget += 1
        return budget
    if mode == 1:
        budget = whole if total_r > Decimal(whole) else whole - 1
        return budget if budget >= 1 else 1
    return dec_to_num(total_r)


def build(seed, index):
    bag = Bag(f"{seed}#{index}")
    style = STYLES[index % 4]
    n_ap = 1 + index % 4
    n_emp = 2 + index % 3
    initials = take(bag, INITS, n_ap)
    lasts = take(bag, APPR_LAST, n_ap)
    approvers = [f"{ini}. {last}" for ini, last in zip(initials, lasts)]
    out_last = take(bag, OUT_LAST, 1)[0]
    out_ini = next(ch for ch in "ZYXWVUQP" if ch not in initials)
    outsider = f"{out_ini}. {out_last}"
    firsts = take(bag, FIRST, n_emp)
    elasts = take(bag, LAST, n_emp)
    rot = CATS[index % 6:] + CATS[:index % 6]
    cross_c, clean_c, exact_c, zero_c, unb_c, over_c = rot
    a = 400 + bag.draw() % 500
    b = 400 + bag.draw() % 500
    overshoot = 1 if index % 4 == 0 else 20 + bag.draw() % 60
    clean_budget = 5000 + bag.draw() % 3000
    clean_amt = 200 + bag.draw() % 600
    if index % 3 == 1:
        clean_amt += 0.25
    extra_amt = 200 + bag.draw() % 150
    if index % 3 == 2:
        extra_amt += 0.75
    exact_amt = 1500 + bag.draw() % 2000
    zero_budget = 200 + bag.draw() % 400
    over_budget = 500 + bag.draw() % 300
    over_amt = over_budget + (1 if index % 4 == 1 else 50 + bag.draw() % 400)
    unb_amt = 200 + bag.draw() % 900
    if index % 2:
        unb_amt += 0.5
    crew = []
    for i in range(n_emp):
        if i == 0:
            hours = pick(bag, [80, 88, 96, 104, 112, 120, 128, 136, 144, 152, 160])
            rate = qnum(pick(bag, [15, 16, 17, 18, 19, 20, 21, 22, 23]) * 4 + pick(bag, [1, 2, 3]))
        elif i == 1:
            hours = qnum(pick(bag, [80, 96, 112, 128, 144, 152]) * 4 + pick(bag, [1, 2, 3]))
            rate = pick(bag, [15, 16, 17, 18, 19, 20, 21, 22, 23, 24])
        else:
            hours = pick(bag, [80, 96, 112, 120, 136, 144, 160])
            rate = pick(bag, [15, 16, 18, 19, 20, 22, 24])
        if index % 2 == 0:
            timesheet = "signed" if i % 2 == 0 else "unsigned"
        else:
            timesheet = "unsigned" if i % 2 == 0 else "signed"
        crew.append({
            "name": firsts[i] + " " + elasts[i],
            "hours": hours,
            "rate": rate,
            "timesheet": timesheet,
        })
    kind = index % 5
    if kind == 1:
        bad = crew[0]["name"]
    elif kind == 2:
        bad = approvers[0].replace(". ", " ", 1)
    elif kind == 3:
        bad = outsider
    else:
        bad = "none"
    if bad in approvers:
        bad = "none"
    wage_num = payroll_figure(index, crew)
    pref = PREFS[index % 10]

    def slip(tag, cat, amt, signer):
        return {
            "tag": tag,
            "category": cat,
            "amount_num": amt,
            "signer": signer,
            "vendor": pick(bag, VENDORS[cat]),
            "note": NOTES[cat],
            "cue": cat_word(cat, index + 1),
        }

    slips = [
        slip("cross_a", cross_c, a, bad),
        slip("clean", clean_c, clean_amt, approvers[0]),
        slip("cross_b", cross_c, b, approvers[-1]),
        slip("exact", exact_c, exact_amt, approvers[-1]),
        slip("over", over_c, over_amt, approvers[0]),
        slip("unb", unb_c, unb_amt, approvers[0]),
        slip("extra", clean_c, extra_amt, "none"),
    ]
    if index % 5 == 0:
        clean_slip = next(item for item in slips if item["tag"] == "clean")
        extra_slip = next(item for item in slips if item["tag"] == "extra")
        extra_slip["vendor"] = clean_slip["vendor"]
    shift = index % len(slips)
    slips = slips[shift:] + slips[:shift]
    pos = {item["tag"]: at for at, item in enumerate(slips)}
    if pos["cross_a"] > pos["cross_b"]:
        ia, ib = pos["cross_a"], pos["cross_b"]
        slips[ia], slips[ib] = slips[ib], slips[ia]
    for k, item in enumerate(slips):
        item["ref"] = f"{pref}-{60011 + index * 17 + k}"
        item["amount"] = "dollars " + fancy(item["amount_num"], style)
    lines = [
        {"category": cross_c, "budget": a + b - overshoot, "cue": cat_word(cross_c, index)},
        {"category": clean_c, "budget": clean_budget, "cue": cat_word(clean_c, index)},
        {"category": exact_c, "budget": exact_amt, "cue": cat_word(exact_c, index)},
        {"category": zero_c, "budget": zero_budget, "cue": cat_word(zero_c, index)},
        {"category": over_c, "budget": over_budget, "cue": cat_word(over_c, index)},
    ]
    shift = index % len(lines)
    lines = lines[shift:] + lines[:shift]
    facts = {
        "restaurant": RESTAURANTS[index % len(RESTAURANTS)],
        "approvers": approvers,
        "budget_lines": [{"category": line["category"], "budget": line["budget"]} for line in lines],
        "payroll_budget": wage_num,
        "payroll": [
            {
                "employee": person["name"],
                "hours": person["hours"],
                "rate": person["rate"],
                "timesheet": person["timesheet"],
            }
            for person in crew
        ],
        "transactions": [
            {
                "ref": item["ref"],
                "vendor": item["vendor"],
                "category": item["category"],
                "amount": item["amount_num"],
                "approved_by": item["signer"],
            }
            for item in slips
        ],
    }
    view = {
        "restaurant": facts["restaurant"],
        "month": MONTHS[index % len(MONTHS)],
        "station": STATIONS[index % len(STATIONS)],
        "approvers": approvers,
        "allow": [(line["cue"], fancy(line["budget"], style)) for line in lines],
        "wage": fancy(wage_num, style),
        "crew": [
            {
                "name": person["name"],
                "hours": plain(person["hours"]) + " paid",
                "rate": fancy(person["rate"], style) + " hourly",
                "sheet": "card " + sheet_word(person["timesheet"], index),
            }
            for person in crew
        ],
        "slips": [
            {
                "ref": item["ref"],
                "vendor": item["vendor"],
                "note": item["note"],
                "cue": item["cue"],
                "amount": item["amount"],
                "signer": item["signer"],
            }
            for item in slips
        ],
    }
    return facts, view


def render(spec, view, sep):
    parts = [
        view["restaurant"],
        spec["banner"].format(month=view["month"], station=view["station"]),
        spec["intro"],
        "",
    ]
    blocks = {
        "sign": lambda: [spec["sign_title"], spec["sign_lead"], *view["approvers"]],
        "allow": lambda: [
            spec["allow_title"],
            spec["allow_legend"],
            *[f"{cue}  dollars {amt}" for cue, amt in view["allow"]],
        ],
        "wage": lambda: [spec["wage_title"], spec["wage_line"].format(month=view["month"], wage=view["wage"])],
        "crew": lambda: [
            spec["crew_title"],
            legend(spec["crew_order"]),
            *[join_row(spec["crew_order"], row, sep) for row in view["crew"]],
        ],
        "slips": lambda: [
            spec["slip_title"],
            legend(spec["slip_order"]),
            *[join_row(spec["slip_order"], row, sep) for row in view["slips"]],
        ],
    }
    for key in spec["order"]:
        parts.extend(blocks[key]())
        parts.append("")
    parts.append(spec["close"])
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        facts, view = build(args.seed, index)
        text = render(SPECS[index % len(SPECS)], view, SEPS[index % len(SEPS)])
        row = {"id": f"v-t1081-{index:02d}", "sample_no": 12, "input": text, "facts": facts}
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
