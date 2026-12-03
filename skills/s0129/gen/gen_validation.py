import argparse
import hashlib
import json

SAMPLE_NO = 129
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

STATUS_CUES = {
    "single": "Single",
    "married_joint": "Married filing jointly",
    "head_of_household": "Head of household",
    "married_separate": "Married filing separately",
}

INCOME = {"business_pl", "rental_income"}
EXPENSE = {
    "mortgage_interest", "property_tax", "charity", "childcare",
    "tuition", "equipment", "not_reportable",
}

CLIENTS = [
    "Ellison Household",
    "Prieto Family",
    "Keller Family",
    "Adeyemi Household",
    "Brooks Family",
    "Sato Household",
    "Lindgren Family",
    "Okonkwo Household",
    "Hartley Family",
    "Ibarra Household",
    "Dalton Family",
    "Moreau Household",
    "Quintero Household",
    "Hassan Family",
    "Petrakis Household",
    "Okada Family",
]

POOLS = {
    "w2_wages": [
        "Redbird Logistics", "Summit Civic Hospital", "Lakeshore Schools",
        "Hale Manufacturing", "Northwind Transit", "Pellam Foods",
    ],
    "nec_income": [
        "Brightpath Consulting", "Orchard Design Studio", "Fieldnote Media",
        "Copperline Repairs",
    ],
    "business_pl": [
        "Elm Street Bakery", "Ridgeline Landscaping", "Harbor Lane Dental",
        "Lowell Auto Care",
    ],
    "rental_income": [
        "Maple Court Rentals", "Oak Terrace Units", "Cedar Row Properties",
    ],
    "interest": [
        "First Meridian Bank", "Prairie Trust", "Oak Elm Credit Union",
        "Summit Savings Bank",
    ],
    "dividends": [
        "Ash Mutual Funds", "Clearwater Investments", "Northline Dividend Desk",
    ],
    "stock_sale": [
        "Westbridge Securities", "Pinnacle Brokerage", "Lane Holt Brokers",
    ],
    "retirement_dist": [
        "State Teachers Plan", "Horizon Pension Fund", "Allied Annuity Co",
    ],
    "unemployment": [
        "State Workforce Agency", "Regional Employment Office",
        "Valley Jobless Benefits",
    ],
    "mortgage_interest": [
        "Triad Home Lending", "Foothill Mortgage", "Riverbend Servicing",
    ],
    "property_tax": [
        "Adams County Treasurer", "Polk County Treasurer", "Grant County Treasurer",
    ],
    "charity": [
        "Grace Chapel", "Food Shelf Alliance", "River City Library Fund",
    ],
    "childcare": [
        "Little Lantern Daycare", "Willow Room Child Care", "Sunny Block Preschool",
    ],
    "tuition": [
        "State College Bursar", "Lakeside Community College", "Westfield University",
    ],
    "equipment": [
        "Toolhouse Industrial", "Metro Office Machines", "Farm Fleet Supply",
    ],
}

PERSONAL = {
    "grocery receipt": ["Corner Market", "Hilltop Grocers", "Daily Basket"],
    "utility bill": ["City Water Works", "Valley Power Cooperative", "Metro Gas Service"],
    "personal credit card statement": [
        "Horizon Card Services", "Everyday Visa Desk", "Northline Card Co",
    ],
}

FLAVOR = {
    "w2_wages": "Wage slip for the year, one figure on the face.",
    "nec_income": "Nonemployee pay slip, one figure on the face.",
    "business_pl": "Sales, cost of goods, and operating costs are described in words above the bottom line.",
    "rental_income": "Gross rents and expenses are described in words above the net figure.",
    "interest": "Bank slip for the year, one figure on the face.",
    "dividends": "Dividend slip for the year, one figure on the face.",
    "stock_sale": "Broker slip for sales during the year, one figure on the face.",
    "retirement_dist": "Distribution slip for the year, one figure on the face.",
    "unemployment": "Benefit slip for the year, one figure on the face.",
    "mortgage_interest": "Lender bill for the year, one figure on the face.",
    "property_tax": "County bill for the year, one figure on the face.",
    "charity": "Gift letter for the year, one figure on the face.",
    "childcare": "Provider bill for the year, one figure on the face.",
    "tuition": "Bursar bill for the year, one figure on the face.",
    "equipment": "Vendor invoice for tools and machines, paid in full.",
    "not_reportable": "Personal paper that was mixed in with the tax papers.",
}

TONES = [
    "Papers gathered for the preparer visit.",
    "Folder handed across the desk this morning.",
    "Copy set aside after the books were closed.",
    "Stack received at the front counter.",
    "Pages kept in the order they were handed over.",
    "Photocopies made before the originals went home.",
    "Workpapers opened for the appointment.",
    "Notes typed after the client left the office.",
]

TITLES = [
    "LARK BOOKKEEPING TRANSMITTAL",
    "LANDLORD YEAR PACK",
    "CLIENT INTERVIEW NOTES",
    "MESSAGE FROM THE SHOP BOOKKEEPER",
    "BROKERAGE JACKET INVENTORY",
    "PREPARER TAB WORKPAPER",
    "COPIED BINDER LOG",
    "FRONT DESK DROP-OFF CHECKLIST",
    "CARE AND SCHOOL FOLDER",
    "MIXED YEAR FOLDER",
]

FIN_LINE = [
    "These are the financial records for the return.",
    "Financial records handed over for the return.",
    "Financial records discussed in the interview.",
    "Financial records the shop sent for the return.",
    "Financial records found in the jacket.",
    "Financial records indexed on the workpaper.",
    "Financial records copied from the binder.",
    "Financial records left at the front desk.",
    "Financial records tied together for the return.",
    "Financial records in the order received.",
]

INC_LINE = [
    "An income statement sits in this packet.",
    "The packet includes an income statement.",
    "One page is an income statement.",
    "An income statement was copied into the file.",
    "There is an income statement in the stack.",
    "The file holds an income statement.",
    "An income statement came in with the other pages.",
    "Look for the income statement in this set.",
    "The income statement is the multi-line page.",
    "Included here is an income statement.",
]

EXP_LINE = [
    "Expenditure papers are clipped behind it.",
    "Expenditure papers came in the same folder.",
    "Expenditure papers are mixed through the notes.",
    "Expenditure papers are attached as files.",
    "Expenditure papers were stuck in the jacket.",
    "Expenditure papers are listed on the tabs.",
    "Expenditure papers were copied into the binder.",
    "Expenditure papers are checked off below.",
    "Expenditure papers are rubber-banded in this folder.",
    "Expenditure papers sit in folder order.",
]

CLOSINGS = [
    "Originals stay with the household after the appointment.",
    "The bills stay with the rent pages.",
    "End of the interview notes.",
    "Originals can come to the appointment.",
    "That was the whole jacket, stray slip included.",
    "End of the tab list.",
    "End of the binder log.",
    "The front desk initialed the checklist.",
    "The folder was rubber-banded.",
    "The stack was tied in the order above.",
]

PLACES = [
    "top", "bottom", "after-first", "top", "bottom",
    "top", "bottom", "top", "bottom", "middle",
]

SCENARIOS = [
    ("single", [
        ("w2_wages", 62400, "W-2 wage statement"),
        ("w2_wages", 18750, "Form W-2"),
        ("business_pl", 41850, "profit and loss statement"),
        ("equipment", 6750, "business equipment purchase invoice"),
    ]),
    ("married_joint", [
        ("rental_income", 18600, "rental income statement"),
        ("mortgage_interest", 18400, "Form 1098 mortgage interest statement"),
        ("property_tax", 8100, "property tax bill"),
        ("charity", 2701, "charitable donation receipt"),
    ]),
    ("head_of_household", [
        ("w2_wages", 51200, "Form W-2"),
        ("childcare", 6400, "child care provider receipt"),
        ("tuition", 3900, "Form 1098-T"),
        ("charity", 800, "church contribution letter"),
    ]),
    ("married_separate", [
        ("nec_income", 22750, "nonemployee compensation"),
        ("business_pl", -8400, "business income statement"),
        ("equipment", 3100, "equipment purchase invoice"),
    ]),
    ("single", [
        ("w2_wages", 44800, "Form W-2"),
        ("interest", 900, "Form 1099-INT"),
        ("dividends", 600, "Form 1099-DIV"),
        ("stock_sale", 7300, "brokerage sale statement"),
        ("not_reportable", 186, "grocery receipt"),
    ]),
    ("married_joint", [
        ("unemployment", 9800, "unemployment compensation statement"),
        ("interest", 4200, "bank interest statement"),
        ("interest", 0, "Form 1099-INT"),
        ("dividends", 1800, "dividend statement"),
        ("property_tax", 2400, "county property tax receipt"),
    ]),
    ("head_of_household", [
        ("rental_income", 15400, "rent roll summary"),
        ("mortgage_interest", 15000, "mortgage interest statement"),
        ("property_tax", 6900, "property tax bill"),
    ]),
    ("single", [
        ("w2_wages", 38900, "W-2 wage statement"),
        ("mortgage_interest", 10000, "mortgage interest statement"),
        ("charity", 4601, "charitable donation receipt"),
        ("not_reportable", 240, "utility bill"),
    ]),
    ("married_separate", [
        ("dividends", 2000, "Form 1099-DIV"),
        ("interest", -600, "bank interest statement"),
        ("childcare", 4200, "daycare payment record"),
        ("tuition", 8600, "tuition statement"),
    ]),
    ("married_joint", [
        ("not_reportable", 320, "personal credit card statement"),
        ("w2_wages", 71200, "Form W-2"),
        ("mortgage_interest", 16000, "Form 1098 mortgage interest statement"),
        ("business_pl", 33400, "profit and loss statement"),
        ("interest", 701, "Form 1099-INT"),
        ("childcare", 5100, "daycare payment record"),
        ("stock_sale", 5400, "Form 1099-B"),
        ("rental_income", 22100, "rental income statement"),
        ("charity", 5000, "church contribution letter"),
        ("dividends", 800, "dividend statement"),
        ("tuition", 7400, "tuition statement"),
        ("nec_income", 15600, "Form 1099-NEC"),
        ("equipment", 2800, "equipment purchase invoice"),
        ("property_tax", 9000, "county property tax receipt"),
        ("unemployment", 4300, "Form 1099-G"),
        ("retirement_dist", 12000, "pension distribution statement"),
    ]),
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def roll(seed, n):
    return int.from_bytes(digest(seed, n)[:4], "big")


def shuffled(seed, items):
    seq = list(items)
    n = 0
    last = len(seq) - 1
    while last > 0:
        j = roll(seed, n) % (last + 1)
        n += 1
        seq[last], seq[j] = seq[j], seq[last]
        last -= 1
    return seq


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        value = roll(self.seed, self.n)
        self.n += 1
        return value


def money(value, commas):
    if value < 0:
        body = f"{-value:,}" if commas and -value >= 1000 else str(-value)
        return "$-" + body
    if value == 0:
        return "$0"
    if commas and value >= 1000:
        return f"${value:,}"
    return f"${value}"


def client_line(kind, client):
    lines = [
        f"Prepared for {client}.",
        f"Owner folder: {client}.",
        f"Household interviewed: {client}.",
        f"Subject line names {client}.",
        f"Name on the jacket: {client}.",
        f"Taxpayer on the tab: {client}.",
        f"Binder belongs to {client}.",
        f"Who dropped the stack: {client}.",
        f"Name on the label: {client}.",
        f"Cover name: {client}.",
    ]
    return lines[kind]


def status_line(kind, status):
    lines = [
        f"Organizer filing-status box is checked {status}.",
        f"Status election written on the cover sheet: {status}.",
        f"During the interview they said {status}.",
        f"They told us they are filing {status}.",
        f"Jacket note names the filing choice {status}.",
        f"Questionnaire answer for filing status reads {status}.",
        f"The binder spine is marked {status}.",
        f"How they file: {status}.",
        f"Filing choice on the label: {status}.",
        f"Intake card clipped to the stack reads {status}.",
    ]
    return lines[kind]


def section(kind, letter, item):
    src = item["source"]
    cue = item["cue"]
    shown = item["money"]
    flavor = FLAVOR[item["doc_type"]]
    if item["amount"] < 0:
        flavor = flavor + " The figure is signed negative."
    if item["amount"] == 0:
        flavor = flavor + " The account posted a zero balance."
    if kind == 0:
        return (
            f"Enclosure {letter}\n{flavor}\n"
            f"Party named on the paper: {src}\n"
            f"Document title: {cue}\n"
            f"Shown on the face {shown}"
        )
    if kind == 1:
        return (
            f"Part {letter}\n{flavor}\n"
            f"Report name: {cue}\n"
            f"Collected figure {shown}\n"
            f"Office or payer: {src}"
        )
    if kind == 2:
        return (
            f"Note {letter}. {flavor} They handed in the {cue} from {src}. "
            f"The figure on that page prints {shown}."
        )
    if kind == 3:
        return (
            f"Attached file {letter}\n{flavor}\n"
            f"The books of {src} include the {cue}.\n"
            f"Listed {shown}"
        )
    if kind == 4:
        return f"Line {letter}: {flavor} Party {src}. Paper {cue}. Posted {shown}."
    if kind == 5:
        return (
            f"Tab {letter}\n{flavor}\n"
            f"Enclosed paper {cue}\n"
            f"Posted {shown}\n"
            f"Payer {src}\n"
            f"The scan was faint on the left edge."
        )
    if kind == 6:
        return (
            f"Binder page {letter} was copied from the {cue}. {flavor} "
            f"The name at the top of that page is {src}. "
            f"Carry-forward figure {shown}."
        )
    if kind == 7:
        return f"[x] {cue}\n{flavor}\nPrints {shown}\nWho: {src}"
    if kind == 8:
        return f"{src} sent the {cue}. {flavor} Line to carry reads {shown}."
    return (
        f"Slot {letter}\n{flavor}\n"
        f"Payer or vendor: {src}\n"
        f"Paper: {cue}\n"
        f"Figure reported {shown}"
    )


def render(kind, client, status, items, tone):
    parts = [
        TITLES[kind],
        tone,
        client_line(kind, client),
        FIN_LINE[kind],
    ]
    if any(item["doc_type"] in INCOME for item in items):
        parts.append(INC_LINE[kind])
    if any(item["doc_type"] in EXPENSE for item in items):
        parts.append(EXP_LINE[kind])
    blocks = []
    place = PLACES[kind]
    if place == "top":
        blocks.append(status_line(kind, status))
    for index, item in enumerate(items):
        if place == "after-first" and index == 1:
            blocks.append(status_line(kind, status))
        if place == "middle" and index == len(items) // 2:
            blocks.append(status_line(kind, status))
        blocks.append(section(kind, LETTERS[index], item))
    if place == "bottom":
        blocks.append(status_line(kind, status))
    parts.extend(blocks)
    parts.append(CLOSINGS[kind])
    return "\n\n".join(parts)


def guard(text):
    low = text.lower()
    if "amount" in low:
        raise RuntimeError("labeled figure word in input")
    for bad in (" of $", " is $", " was $"):
        if bad in low:
            raise RuntimeError(bad)


def one_row(seed, i, client):
    status_key, spec = SCENARIOS[i % len(SCENARIOS)]
    status = STATUS_CUES[status_key]
    bag = Bag(f"{seed}#row{i}")
    commas = bag.take() % 2 == 0
    tone = TONES[bag.take() % len(TONES)]
    used = set()
    items = []
    records = []
    for doc, amt, cue in spec:
        pool = PERSONAL[cue] if doc == "not_reportable" else POOLS[doc]
        avail = [name for name in pool if name not in used]
        src = avail[bag.take() % len(avail)]
        used.add(src)
        shown = money(amt, commas)
        items.append({
            "source": src,
            "cue": cue,
            "money": shown,
            "doc_type": doc,
            "amount": amt,
        })
        records.append({"source": src, "doc_type": doc, "amount": amt})
    text = render(i % 10, client, status, items, tone)
    guard(text)
    if client not in text or status not in text:
        raise RuntimeError("party missing")
    for item in items:
        if item["source"] not in text or item["cue"] not in text or item["money"] not in text:
            raise RuntimeError("record missing")
    tail = digest(seed, i).hex()[:6]
    return {
        "id": f"v-7362-{i:02d}-{tail}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "client_name": client,
            "filing_status": status_key,
            "records": records,
        },
    }


def rows_for(seed, per_task):
    clients = shuffled(f"{seed}#clients", CLIENTS)
    return [one_row(seed, i, clients[i % len(clients)]) for i in range(per_task)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in rows_for(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
