"""Generate blind validation cases for O*NET sample 596 title search requests."""

import argparse
import hashlib
import json
import sys


SAMPLE_NO = 596

FIRST = [
    "Elena", "Marcus", "Priya", "Owen", "Helen", "Jonah", "Ruth", "Felix",
    "Adele", "Carl", "Nora", "Hugo", "Maren", "Ivan", "Celia", "Paul",
    "Leah", "Simon", "Edith", "Caleb",
]
LAST = [
    "Okafor", "Brennan", "Cho", "Ibarra", "Hale", "Petrov", "Singh", "Adler",
    "Kline", "Voss", "Okada", "Dalton", "Moreau", "Ellison", "Park", "Lind",
    "Soto", "Meyer", "Crowe", "Nash",
]
ORG_LEFT = [
    "Harbor", "Northline", "Redcedar", "Millwright", "Clearwater", "Ironbridge",
    "Lakeshore", "Pebble", "Brickyard", "Goldleaf", "Silverpine", "Roundbarn",
]
ORG_CO = ["Supply Co", "Lumber Co", "Grain Co", "Milling Co"]
ORG_LLC = ["Holdings LLC", "Properties LLC", "Ventures LLC"]
ORG_INC = ["Mortgage Inc", "Building Inc", "Wholesale Inc"]
ORG_BANK = ["Savings Bank", "State Bank"]
ORG_CU = ["Credit Union"]
ORG_POOL = {
    "org_co": ORG_CO,
    "org_llc": ORG_LLC,
    "org_inc": ORG_INC,
    "org_bank": ORG_BANK,
    "org_cu": ORG_CU,
}

ADDITIONS = [
    "Oakbend", "Fairmeadow", "Stonegate", "Willowbank", "Cedarhurst",
    "Hillcrest", "Brookshade", "Larkspur", "Windmere", "Copperfield",
]
COUNTIES = [
    "Cedar", "Huron", "Calumet", "Ashland", "Westford", "Pinehill",
    "Redstone", "Larch", "Monroe", "Dover",
]
STREETS = [
    "Market", "Canal", "Orchard", "Meadow", "Summit", "River", "Prairie",
    "Walnut", "Chestnut", "Highland",
]
STYPES = [
    "Street", "Avenue", "Road", "Drive", "Lane", "Boulevard", "Court",
    "Place", "Way", "Circle",
]
CITIES = [
    "Redford", "Millford", "Oakdale", "Harberton", "Clearfield", "Stoneburg",
    "Westfield", "Brookton", "Lindale", "Marlow",
]
STATES = ["Ohio", "Iowa", "Kansas", "Nevada", "Oregon"]
MATTERS = [
    "commercial conveyance",
    "home refinance",
    "estate distribution",
    "lot split",
    "construction loan",
    "cash purchase",
    "loan assumption",
    "quiet title action",
    "utility easement",
    "partition suit",
]
MONTHS = [
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October",
]

# shape, cue phrase, role. The cue is the wording that appears in the request.
PARTY_PLAN = [
    [("org_co", "seller", "grantor"), ("person", "buyer", "grantee")],
    [("person", "current owner", "owner"), ("org_llc", "mortgagee", "lender")],
    [("person_jr", "mortgagor", "borrower"), ("person_hyphen", "other", "other")],
    [
        ("org_inc", "grantor", "grantor"),
        ("org_cu", "lender", "lender"),
        ("person", "borrower", "borrower"),
    ],
    [
        ("person", "grantor", "grantor"),
        ("person", "grantee", "grantee"),
        ("person", "owner", "owner"),
    ],
    [("org_bank", "lender", "lender"), ("person", "borrower", "borrower")],
    [
        ("org_llc", "party", "other"),
        ("person", "seller", "grantor"),
        ("person", "buyer", "grantee"),
        ("org_co", "owner", "owner"),
    ],
    [("org_llc", "mortgagee", "lender"), ("person", "grantee", "grantee")],
    [
        ("person", "current owner", "owner"),
        ("person_jr", "mortgagor", "borrower"),
        ("org_inc", "grantor", "grantor"),
    ],
    [
        ("person", "borrower", "borrower"),
        ("org_bank", "lender", "lender"),
        ("org_co", "seller", "grantor"),
    ],
]

EV_PLAN = [
    [("abstract of title", "abstract_of_title"), ("tax certificate", "tax_certificate")],
    [("title insurance", "title_insurance_commitment"), ("lien search", "lien_search")],
    [("chain of title", "chain_of_title"), ("other evidence", "other")],
    [("survey", "survey"), ("tax search", "tax_certificate")],
    [
        ("abstract", "abstract_of_title"),
        ("liens", "lien_search"),
        ("judgments", "judgment_search"),
    ],
    [("commitment", "title_insurance_commitment"), ("plat", "survey")],
    [("chain", "chain_of_title"), ("judgment search", "judgment_search")],
    [("lien search", "lien_search"), ("survey", "survey")],
    [("judgment search", "judgment_search"), ("tax certificate", "tax_certificate")],
    [
        ("title insurance", "title_insurance_commitment"),
        ("chain of title", "chain_of_title"),
        ("plat", "survey"),
    ],
]


class Deck:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def _word(self):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest, "big")

    def choice(self, options):
        return options[self._word() % len(options)]

    def num(self, lo, hi):
        return lo + self._word() % (hi - lo + 1)


def is_word_char(ch):
    return ch.isalnum() or ch == "_"


def embeds(text, snippet):
    if not snippet:
        return False
    start = 0
    while True:
        found = text.find(snippet, start)
        if found < 0:
            return False
        before_ok = found == 0 or not is_word_char(text[found - 1])
        end = found + len(snippet)
        after_ok = end == len(text) or not is_word_char(text[end])
        if before_ok and after_ok:
            return True
        start = found + 1


def make_name(deck, shape):
    if shape == "person":
        return deck.choice(FIRST) + " " + deck.choice(LAST)
    if shape == "person_jr":
        return deck.choice(FIRST) + " " + deck.choice(LAST) + " Jr"
    if shape == "person_hyphen":
        left = deck.choice(LAST)
        right = deck.choice(LAST)
        if right == left:
            right = LAST[(LAST.index(left) + 1) % len(LAST)]
        return deck.choice(FIRST) + " " + left + "-" + right
    return deck.choice(ORG_LEFT) + " " + deck.choice(ORG_POOL[shape])


def conflicts(name, used):
    return any(name == old or embeds(name, old) or embeds(old, name) for old in used)


def unique_name(deck, shape, used):
    name = make_name(deck, shape)
    tries = 0
    while tries < 40 and conflicts(name, used):
        name = make_name(deck, shape)
        tries += 1
    return name


def build_desc(deck, kind):
    addition = deck.choice(ADDITIONS)
    county = deck.choice(COUNTIES)
    street = deck.choice(STREETS)
    street_type = deck.choice(STYPES)
    city = deck.choice(CITIES)
    state = deck.choice(STATES)
    lot = deck.num(2, 40)
    block = deck.num(1, 12)
    number = deck.num(120, 980)
    section = deck.num(1, 36)
    township = deck.num(1, 16)
    range_no = deck.num(1, 14)
    zip_code = deck.num(43010, 45890)
    unit = deck.num(1, 80)
    building = deck.choice(["A", "B", "C", "D"])
    feet = deck.num(10, 40)
    lot2 = deck.num(2, 40)
    if lot2 == lot:
        lot2 = lot2 % 40 + 1
    if kind == 0:
        return f"Lot {lot}, Block {block}, replat of {addition} Addition, {county} County"
    if kind == 1:
        return f"{number} {street} {street_type}, {city}, {state} {zip_code}"
    if kind == 2:
        return (
            f"the east half of Section {section}, Township {township} North, "
            f"Range {range_no} West, {county} County"
        )
    if kind == 3:
        return f"Unit {unit}, Building {building}, {addition} Condominium, {city}"
    if kind == 4:
        return f"Parcel {lot} in the {addition} Subdivision, {county} County"
    if kind == 5:
        return f"Lots {lot} and {lot2}, Block {block}, {addition} Addition, {city}"
    if kind == 6:
        return (
            f"{number} {street} {street_type}, together with the south {feet} feet "
            f"of the vacated alley, {city}, {state}"
        )
    if kind == 7:
        return (
            f"Government Lot {lot}, Section {section}, Township {township} North, "
            f"Range {range_no} East, {county} County"
        )
    if kind == 8:
        return f"Tract {lot} of {addition} Industrial Park, {city}, {state} {zip_code}"
    return (
        f"the northwest corner of {addition} Addition fronting {street} {street_type}, "
        f"{county} County"
    )


def choose_desc(deck, kind, names):
    candidate = build_desc(deck, kind)
    tries = 0
    while tries < 20 and any(embeds(candidate, name) for name in names):
        candidate = build_desc(deck, kind)
        tries += 1
    return candidate


def tidy(text):
    lines = []
    for line in text.strip().split("\n"):
        lines.append(" ".join(line.split()))
    return "\n".join(lines)


def render0(d):
    n0, n1 = d["names"]
    c0, c1 = d["cues"]
    e0, e1 = d["ecues"]
    return f"""Attorney transmittal

Records desk to the plant

Regarding the {d["matter"]}, open a title search on the tract indexes and send the papers to our file room. The land is {d["desc"]}. On the instrument our client will record, the {c0} is {n0} and the {c1} is {n1}. We need an {e0} and a {e1}. Cover every warranty deed, mortgage, and release you find, and certify the search through the date of recording. Do not pull probate unless a break in the vesting forces it. Skip municipal ordinances. If a gap exceeds 30 days, flag it in the margin and keep going. Bill file {d["order"]} and place {d["copies"]} sets in the runner box by {d["due"]}. We will compare your sets with the payoff letter when it arrives. Stamp the back of this transmittal when the search is opened."""


def render1(d):
    n0, n1 = d["names"]
    c0, c1 = d["cues"]
    e0, e1 = d["ecues"]
    return f"""From: intake@westford-plant.example
To: exams@westford-plant.example
Subject: Funding file regarding the {d["matter"]}

Please open a title search from this note. Identify the {c0} {n0} and the {c1} {n1} before any policy is typed. The parcel is {d["desc"]}. The file cannot move without {e0} and a {e1}. Run both names through the general index and the tax index, and note unpaid items in the remarks. Our closer wants {d["copies"]} sets back by {d["due"]}. Reference order {d["order"]}. If a release is missing, say so at the top of the remarks rather than holding the file silent. The closing is already on the calendar. Do not type a policy until both products are in the folder."""


def render2(d):
    n0, n1 = d["names"]
    c0, c1 = d["cues"]
    e0, e1 = d["ecues"]
    return f"""Day book, afternoon window

A runner left a jacket regarding the {d["matter"]}. Open a title search on that jacket. Please build a {e0} and gather {e1} that is already clipped inside it. The land to examine is {d["desc"]}. The {c0} is {n0}. Put {n1} down as {c1} on the index. Stop at the last deed of trust and do not call the treasurer for printouts. Put {d["copies"]} sets on spike {d["order"]} by {d["due"]}. If a page is faint, recopy it before you file the jacket. The runner will return for the packet at the south cage. Limit the reading to instruments that touch the land or either indexed name."""


def render3(d):
    n0, n1, n2 = d["names"]
    c0, c1, c2 = d["cues"]
    e0, e1 = d["ecues"]
    return f"""Closing instructions regarding the {d["matter"]}

These instructions request a title search. The deed into the transaction will come from the {c0} {n0}. The {c1} {n1} is taking the new security instrument, and the {c2} {n2} will sign it. Obtain a {e0} and a {e1}, and attach both to the instruction copy. These instructions direct the exam of {d["desc"]}. We need {d["copies"]} sets returned by {d["due"]} under order {d["order"]}. Show easements, overlaps, and access on the drawing, and mark any delinquency found in the treasurer work. Do not draft the note. Send questions back on the instruction sheet rather than by phone. Keep the original drawing with the file and send the extra sets to the closer."""


def render4(d):
    n0, n1, n2 = d["names"]
    c0, c1, c2 = d["cues"]
    e0, e1, e2 = d["ecues"]
    return f"""Plant order {d["order"]}

Matter: {d["matter"]}
Return by: {d["due"]}
Sets: {d["copies"]}

Use this sheet for a title search of the tract indexes. Certify from the root deed to the present entry. Note every gap in the margin. Leave probate for a later order unless the root deed is a fiduciary deed. Invoice the monthly plant account and tie the invoice to this order. The examiner who finishes initials the bottom of the last page.

Land under exam
{d["desc"]}

Bring forward the {e0}, the {e1}, and the {e2}.

Index the {c0} {n0}, the {c1} {n1}, and the {c2} {n2}, and then stop. No further names belong on this order."""


def render5(d):
    n0, n1 = d["names"]
    c0, c1 = d["cues"]
    e0, e1 = d["ecues"]
    return f"""Underwriting desk note regarding the {d["matter"]}

This note orders a title search. Issue the {e0} on the standard form and attach the {e1}. Cover {d["desc"]}. Schedule A should carry the {c0} {n0} and the {c1} {n1}. Prepare {d["copies"]} sets for delivery by {d["due"]}, and mark them with order {d["order"]}. Exceptions should track the recorded instruments only. If the form needs a requirement for a release, type it in schedule B and leave schedule C empty. Return the package to the underwriting shelf, not to the sales floor. Do not add requirements that are not tied to a recorded instrument."""


def render6(d):
    n0, n1, n2, n3 = d["names"]
    c0, c1, c2, c3 = d["cues"]
    e0, e1 = d["ecues"]
    return f"""To the search unit

The court clerk forwarded work regarding the {d["matter"]} and asked for a title search with the names read together. Run the {e0} and complete a {e1} on {d["desc"]}. Index the {c0} {n0}, the {c1} {n1}, the {c2} {n2}, and the {c3} {n3}. Deliver {d["copies"]} certified sets by {d["due"]} under clerk number {d["order"]}. Limit the reading to instruments that name one of those 4. If one of them is marked satisfied, still list it and show the satisfaction book and page. Do not expand the job into treasurer work. The clerk will compare your sets with the docket sheet before the hearing."""


def render7(d):
    n0, n1 = d["names"]
    c0, c1 = d["cues"]
    e0, e1 = d["ecues"]
    return f"""Field sheet for examiners regarding the {d["matter"]}

This field sheet orders a title search. Start with a {e0} and a {e1}, then tie both to the land. Questions about the security instrument go to the {c0} {n0}. The {c1} {n1} will collect the finished sets. The land is {d["desc"]}. We want {d["copies"]} sets on {d["due"]}, filed under order {d["order"]}. Draw improvements and access, and list each open filing with its book and page. If you find a gap along the boundary, write the gap in a note under the drawing. Send the packet to the field shelf. Do not hold the packet for a missing page without a written note."""


def render8(d):
    n0, n1, n2 = d["names"]
    c0, c1, c2 = d["cues"]
    e0, e1 = d["ecues"]
    return f"""Escrow memo regarding the {d["matter"]}

Please update the title search before we release funds. The property to be searched is {d["desc"]}. Confirm vesting for the {c0} {n0}. The {c1} {n1} signed the existing note, and the {c2} {n2} gave the last deed. Produce a {e0} and a {e1}. Leave {d["copies"]} sets with the cashier by {d["due"]} and quote order {d["order"]} on the invoice. If either product shows an open item, stamp the memo in red and keep the funds on hold. Do not contact the persons named above. The escrow desk will do that after your sets are in. Hold the wire until both products are on the cashier desk."""


def render9(d):
    n0, n1, n2 = d["names"]
    c0, c1, c2 = d["cues"]
    e0, e1, e2 = d["ecues"]
    return f"""Broker order to the exam unit regarding the {d["matter"]}

This broker order is a title search. The land in this order is {d["desc"]}. Show the {c0} {n0}, the {c1} {n1}, and the {c2} {n2} on the first page of your report. We are asking for {e0}, a {e1}, and the {e2}. Return {d["copies"]} bound sets by {d["due"]} referencing order {d["order"]}. Keep the requirements short and tie each one to an instrument. If the drawing and the deed conflict, follow the deed and record the conflict in the report. Ship the sets to the branch cage. Do not call the office unless a requirement cannot be tied to an instrument."""


RENDER = [
    render0, render1, render2, render3, render4,
    render5, render6, render7, render8, render9,
]


def build_row(seed, index):
    kind = index % 10
    deck = Deck(seed, index * 400)
    names = []
    cues = []
    parties = []
    for shape, cue, role in PARTY_PLAN[kind]:
        name = unique_name(deck, shape, names)
        names.append(name)
        cues.append(cue)
        parties.append({"name": name, "role": role})
    desc = choose_desc(deck, kind, names)
    matter = deck.choice(MATTERS)
    order = deck.num(1000, 9999)
    copies = deck.num(2, 4)
    due = f"{MONTHS[kind]} {deck.num(2, 27)}, 2026"
    ecues = [cue for cue, _value in EV_PLAN[kind]]
    evidence = [value for _cue, value in EV_PLAN[kind]]
    text = tidy(RENDER[kind]({
        "matter": matter,
        "order": order,
        "copies": copies,
        "due": due,
        "desc": desc,
        "names": names,
        "cues": cues,
        "ecues": ecues,
    }))
    return {
        "id": f"v-596-{index:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "property": {"description": desc},
            "parties": parties,
            "evidence_requested": evidence,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True, dest="per_task")
    args = parser.parse_args()
    for index in range(args.per_task):
        print(json.dumps(build_row(args.seed, index), ensure_ascii=True))


if __name__ == "__main__":
    main()
