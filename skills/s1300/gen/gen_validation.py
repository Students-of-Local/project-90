#!/usr/bin/env python3
"""Blind validation cases for weatherization income-eligibility files."""

import argparse
import hashlib
import json

SAMPLE_NO = 1300

FIRST = [
    "Helen", "Marcus", "Priya", "Owen", "Nadia", "Calvin", "Ruth", "Elliot",
    "Sable", "Jonas", "Freya", "Hector", "Lila", "Conrad", "Yara", "Micah",
    "Opal", "Felix", "Greta", "Nolan", "Edith", "Samson", "Clara", "Victor",
]
LAST = [
    "Bergstrom", "Okoye", "Vandermeer", "Cho", "Petrov", "Ibarra", "Langston",
    "Moreau", "Quill", "Haddad", "Svensson", "Abebe", "Kowalski", "Duval",
    "Nkrumah", "Ellison", "Farrow", "Okada", "Brennan", "Voss", "Pell",
    "Drummond", "Ashford", "Keene",
]
MIDDLE = [
    "Marie", "James", "Lee", "Ann", "Paul", "Grace", "Neil", "Hope",
    "Jean", "Cole", "May", "Hugh",
]
AGENCIES = [
    "Northwind Community Action Agency",
    "Red Cedar Weatherization Office",
    "Harbor and Prairie Community Services",
    "Iron Range Housing Energy Desk",
    "Blue Mesa County Action Program",
    "Lakeshore Public Energy Office",
    "Sandhill Community Action",
    "Owl Creek Weatherization Agency",
    "Fairmeadow Human Services Energy Unit",
    "Stonebridge Community Action",
]
CITIES = [
    "Cedar Ridge", "Port Elowen", "Millhaven", "Graylock", "Summervale",
    "Hightower Junction", "Little Marrow", "West Lantern", "Oak Switch",
    "Cold Harbor", "Pine Petition", "Amber Ford",
]
STREETS = [
    "Maple Court", "Birch Lane", "Cedar Street", "Alden Road", "River Street",
    "Quarry Drive", "Hill Street", "Orchard Way", "Union Avenue", "Depot Street",
]
FUELS = ["natural gas", "fuel oil", "propane", "electricity", "cord wood", "kerosene"]
DWELLINGS = ["single-family house", "manufactured home", "duplex", "row house", "small walk-up"]
MEASURES = [
    "attic insulation", "wall insulation", "air sealing", "furnace replacement",
    "duct sealing", "storm windows", "crawlspace ground cover", "water-heater wrap",
]
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
OFFICES = ["north desk", "east desk", "mobile crew", "audit room", "intake window"]
SLUGS = [
    "northwind", "redcedar", "harborprairie", "ironrange", "bluemesa",
    "lakeshore", "sandhill", "owlcreek", "fairmeadow", "stonebridge",
]
RELS = [
    "far_below", "below", "equal", "above", "far_above",
    "below_one", "above_one", "zero", "below", "above",
]
SIZES = [1, 2, 3, 4, 5, 6, 7, 8, 3, 6]


def u64(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], "big")


def pick(seed, n, seq):
    return seq[u64(seed, n) % len(seq)]


def commify(n):
    n = int(n)
    sign = "-" if n < 0 else ""
    digits = str(abs(n))
    groups = []
    while digits:
        groups.append(digits[-3:])
        digits = digits[:-3]
    return sign + ",".join(reversed(groups))


def money(n, style):
    n = int(n)
    plain = str(n)
    comma = commify(n)
    if style == "plain":
        return plain
    if style == "dollar":
        return "$" + plain
    if style == "comma":
        return comma
    if style == "dollar_comma":
        return "$" + comma
    raise RuntimeError(style)


def people(n):
    n = int(n)
    if n == 1:
        return "1 person"
    return str(n) + " persons"


def fresh(value, banned, step):
    value = int(value)
    while value in banned:
        value += step
    banned.add(value)
    return value


def income_for(rel, limit, seed, i):
    h = u64(seed, f"{i}-inc")
    if rel == "equal":
        return limit
    if rel == "below_one":
        return limit - 1
    if rel == "above_one":
        return limit + 1
    if rel == "zero":
        return 0
    if rel == "far_below":
        pct = 5 + (h % 8)
        return max(1100, (limit * pct) // 100)
    if rel == "below":
        pct = 40 + (h % 35)
        return (limit * pct) // 100
    if rel == "above":
        pct = 115 + (h % 35)
        return (limit * pct) // 100
    if rel == "far_above":
        pct = 170 + (h % 50)
        return (limit * pct) // 100
    raise RuntimeError(rel)


def clear_income(income, limit, rel, ceilings):
    if rel in ("equal", "below_one", "above_one", "zero"):
        return int(income)
    banned = set(ceilings)
    banned.discard(limit)
    banned.add(2026)
    while income in banned or income == limit:
        income += 13
    return int(income)


def chart_rows(size, base, step):
    start = max(1, size - 1)
    end = min(8, size + 1)
    if end - start < 2:
        if start == 1:
            end = 3
        else:
            start = 6
            end = 8
    return [(s, base + (s - 1) * step) for s in range(start, end + 1)]


def chart_text(tpl, rows, style):
    lines = []
    for s, amount in rows:
        shown = money(amount, style)
        if tpl == 0:
            lines.append(f"Household class {s} ceiling {shown}.")
        elif tpl == 1:
            lines.append(f"{shown} sits on household class {s}.")
        elif tpl == 2:
            lines.append(f"Row mark {s} ceiling cell {shown}.")
        elif tpl == 3:
            lines.append(f"Class bucket {s} posted {shown}.")
        elif tpl == 4:
            lines.append(f"Ceiling cell {shown} (class {s}).")
        elif tpl == 5:
            lines.append(f"Grant band {s} posted {shown}.")
        elif tpl == 6:
            lines.append(f"Schedule line {s} carries {shown}.")
        elif tpl == 7:
            lines.append(f"Box {s} displays {shown}.")
        elif tpl == 8:
            lines.append(f"Line item {s} records {shown}.")
        else:
            lines.append(f"Tier {s} lists {shown}.")
    return "\n".join(lines)


def join(parts):
    return "\n".join(parts).strip()


def doc0(c):
    style = "dollar_comma"
    return join([
        "CLIENT JACKET",
        c["agency"],
        "Energy auditor packet for the publicly financed weatherization program.",
        f"Office: {c['office']}",
        f"Opened {c['month']} {c['day']}, {c['year']}.",
        f"Dwelling: {c['street']}, {c['city']}.",
        f"Building: {c['dwelling']}. Heat: {c['fuel']}.",
        f"Assessor card lists the construction year as {c['year_built']}.",
        f"Conditioned floor area is listed as {c['sqft']} square feet.",
        f"File mark {c['file_no']}.",
        "Application block. The application is signed by",
        c["name"],
        f"Composition form. Residents on the composition form came to {people(c['size'])}.",
        f"Affidavit block. Gross annual income on the signed affidavit shows {money(c['income'], style)}.",
        "Two wage letters are clipped behind the affidavit. The clerk did not stamp a decision.",
        "Clipped schedule from the publicly financed weatherization grant.",
        chart_text(0, c["rows"], style),
        f"Work write-up, still on hold: {c['measure']} and {c['measure2']}.",
        f"Price book for those measures shows {money(c['job'], style)}.",
        "That price-book figure is the job cost, not household income.",
        "The auditor still has to verify income eligibility.",
        "Hold the work order in the pending drawer until that review is signed.",
    ])


def doc1(c):
    style = "plain"
    return join([
        "MEMORANDUM",
        f"To: energy auditor, {c['office']}",
        f"From: intake desk, {c['agency']}",
        f"Date: {c['day']} {c['month']} {c['year']}",
        "Subject: participant file for weatherization financed with public funds",
        "Please verify income eligibility before any funds move.",
        "State energy office chart used for this file follows.",
        chart_text(1, c["rows"], style),
        "Participant named on the intake screen",
        c["name"],
        f"Service address {c['street']}, {c['city']}.",
        f"The household roster lists {people(c['size'])}.",
        f"The affidavit total for gross annual income lists {money(c['income'], style)}.",
        f"The home is a {c['dwelling']} heated with {c['fuel']}.",
        f"Construction year on the card lists {c['year_built']}.",
        f"Floor area lists {c['sqft']} square feet.",
        f"Requested work lists {c['measure']} and {c['measure2']}.",
        f"Crew estimate lists {money(c['job'], style)} and is only a job cost.",
        f"Jacket id lists {c['file_no']}.",
        "A sticky note says the second page of the wage packet was smudged and re-copied.",
        "Do not call the crew chief while this income review is open.",
    ])


def doc2(c):
    style = "dollar"
    return join([
        "AFFIDAVIT OF HOUSEHOLD INCOME",
        c["agency"],
        "Publicly financed weatherization assistance.",
        f"I, {c['name']}, ask for weatherization at {c['street']}, {c['city']}.",
        f"The place is a {c['dwelling']} and the heat is {c['fuel']}.",
        f"It was built in the year the card records {c['year_built']}.",
        f"The living area records {c['sqft']} square feet.",
        f"My gross annual income for the year, wages and benefits together, records {money(c['income'], style)}.",
        f"People in my home: I count {people(c['size'])}.",
        "Desk card copied from the public weatherization income schedule.",
        chart_text(2, c["rows"], style),
        f"I asked for {c['measure']} and {c['measure2']}.",
        f"The contractor figure records {money(c['job'], style)} and is not my income.",
        f"File stamp {c['file_no']}. Dated {c['month']} {c['day']}, {c['year']}.",
        "The notary line is still blank.",
        "I understand the auditor will verify income eligibility.",
        "File the affidavit behind the application once that review is done.",
    ])


def doc3(c):
    style = "comma"
    return join([
        "PARTICIPANT REGISTER PAGE",
        f"{c['agency']}  |  public grant for weatherization",
        f"Print batch {c['month']} {c['day']}, {c['year']}  |  {c['office']}",
        "One row was pulled for the energy auditor. Toner streaked the left margin.",
        "Register row, left to right: headcount, gross annual income, job cost, file, applicant.",
        (
            f"Headcount cell prints {people(c['size'])} | "
            f"receipts cell prints {money(c['income'], style)} | "
            f"job cost cell prints {money(c['job'], style)} | "
            f"file cell prints {c['file_no']}"
        ),
        "Name cell",
        c["name"],
        f"Address cell: {c['street']}, {c['city']}.",
        f"Dwelling cell: {c['dwelling']}. Fuel cell: {c['fuel']}.",
        f"Built cell prints {c['year_built']}. Area cell prints {c['sqft']} square feet.",
        f"Measures cell: {c['measure']}; {c['measure2']}.",
        "Eligibility desk has not yet verified income eligibility.",
        "Bulletin posted for the publicly financed weatherization program.",
        chart_text(3, c["rows"], style),
        "This page is the register, not the work order.",
        "Return the page to the auditor bin when the review is finished.",
    ])


def doc4(c):
    style = "dollar_comma"
    return join([
        "EMAIL TRANSCRIPT",
        f"From: intake desk <intake.{c['slug']}@weatherization.example>",
        f"To: energy auditor <audit.{c['slug']}@weatherization.example>",
        f"Date: {c['day']} {c['month']} {c['year']}",
        f"Subject: {c['file_no']} weatherization paid by public funds",
        f"The house is {c['street']}, {c['city']}, a {c['dwelling']} on {c['fuel']}.",
        f"Built year on the photo of the assessor card carries {c['year_built']}.",
        f"Square feet on that photo carries {c['sqft']}.",
        f"The figure I have for gross annual income carries {money(c['income'], style)}.",
        "The sender says the applicant is",
        c["name"],
        "Guideline sheet photographed sideways, transcribed below.",
        chart_text(4, c["rows"], style),
        f"The roster carries {people(c['size'])}.",
        f"They want {c['measure']} and {c['measure2']}.",
        f"Price-book total carries {money(c['job'], style)}, which is measure cost only.",
        "Can you verify income eligibility from this packet?",
        "I am sending the scan set, not a decision.",
    ])


def doc5(c):
    style = "plain"
    return join([
        "HOME VISIT FIELD SHEET",
        f"{c['agency']} energy auditor",
        f"Visit {c['month']} {c['day']}, {c['year']}. Publicly funded weatherization job {c['file_no']}.",
        "Sheet A. Measures the occupant asked about",
        f"First: {c['measure']}. Second: {c['measure2']}.",
        f"Price book displays {money(c['job'], style)} for that pair. Treat it as cost, not income.",
        f"Fuel displays {c['fuel']}. Dwelling type: {c['dwelling']}.",
        f"Address: {c['street']}, {c['city']}.",
        f"The card for year built displays {c['year_built']}.",
        f"Tape on the floor plan displays {c['sqft']} square feet.",
        f"Pay stubs and the award letter, taken together as gross annual income, display {money(c['income'], style)}.",
        "The dog was in the yard and the meter was behind a locked gate.",
        "Sheet B.",
        "Name written on the kitchen form",
        c["name"],
        "County grant band card, copied onto this sheet.",
        chart_text(5, c["rows"], style),
        f"Door tally displays {people(c['size'])}.",
        "Field visit left income eligibility for the auditor to verify.",
        "The blower-door visit stays unbooked while the income check is open.",
    ])


def doc6(c):
    style = "comma"
    return join([
        "LANDLORD PARTICIPATION PACKET",
        f"Program: public weatherization grant administered by {c['agency']}.",
        f"Date on the owner signature {c['month']} {c['day']}, {c['year']}.",
        f"Building {c['street']}, {c['city']}. {c['dwelling'].capitalize()} heated with {c['fuel']}.",
        f"Owner statement of year built shows {c['year_built']}.",
        f"Auditor sketch shows {c['sqft']} square feet.",
        f"Owner allows {c['measure']} and {c['measure2']} if the tenant qualifies.",
        f"Projected measure cost shows {money(c['job'], style)} and is not tenant income.",
        f"File {c['file_no']}. Office {c['office']}.",
        "The owner is not the income applicant. Rent rolls were not used.",
        "TENANT ATTACHMENT",
        "Tenant who signed",
        c["name"],
        f"Tenant roster shows {people(c['size'])}.",
        "Schedule excerpt the eligibility worker stapled to the tenant sheet.",
        chart_text(6, c["rows"], style),
        f"Gross annual income reported on the tenant affidavit shows {money(c['income'], style)}.",
        "The agency must verify income eligibility of the tenant.",
        "Leave the qualification line blank until that review is initialed.",
    ])


def doc7(c):
    style = "dollar"
    return join([
        "MONITORING FILE PULL",
        f"Grantee {c['agency']}. Publicly financed weatherization file.",
        f"Review set for {c['day']} {c['month']} {c['year']}. Office {c['office']}.",
        "The monitor did not decide eligibility on site. Papers quoted below are the local file.",
        f"Doc A, work-order draft. Address {c['street']}, {c['city']}.",
        f"Dwelling noted as {c['dwelling']} with {c['fuel']}.",
        f"Year-built quote displays {c['year_built']}. Area quote displays {c['sqft']} square feet.",
        f"Measures quoted: {c['measure']} and {c['measure2']}.",
        f"Measure-cost quote displays {money(c['job'], style)}. File id {c['file_no']}.",
        "Doc B, income summary. Gross annual income quote displays {income}.".format(
            income=money(c["income"], style)
        ),
        "Doc C, guideline excerpt transcribed from the public chart.",
        chart_text(7, c["rows"], style),
        "Doc D, composition sheet. Composition quote lists {counted}.".format(
            counted=people(c["size"])
        ),
        "Doc E, application name line.",
        c["name"],
        "Assigned task: verify income eligibility from the papers below.",
        "The blower-door printout was not in the jacket.",
    ])


def doc8(c):
    style = "dollar_comma"
    return join([
        "PRODUCTION HOLD LIST",
        f"{c['agency']} monthly production meeting, {c['month']} {c['day']}, {c['year']}.",
        "Public appropriation for weatherization. Jobs below are held for income, not for missing materials.",
        f"Held job {c['file_no']} at {c['street']}, {c['city']}.",
        f"Scope records {c['measure']} and {c['measure2']}.",
        f"Estimate records {money(c['job'], style)} as installed cost.",
        f"Fuel records {c['fuel']}. Structure records {c['dwelling']}.",
        f"Year built records {c['year_built']}. Floor area records {c['sqft']} square feet.",
        "Chart the meeting packet copied from the state schedule.",
        chart_text(8, c["rows"], style),
        f"Client income column, gross annual income, records {money(c['income'], style)}.",
        "Client column",
        c["name"],
        f"Roll call records {people(c['size'])}.",
        "Hold the job until staff verify income eligibility.",
        f"The {c['office']} crew is idle on this address until the hold lifts.",
    ])


def doc9(c):
    style = "plain"
    return join([
        "ENERGY BOARD PACKET",
        f"{c['city']} Energy Board, {c['day']} {c['month']} {c['year']}.",
        f"Administrator: {c['agency']}.",
        "Attachment, schedule the board adopted for publicly financed weatherization participants.",
        chart_text(9, c["rows"], style),
        "Application summarized for the file under review. No staff recommendation is written.",
        "Petition signed by",
        c["name"],
        f"Application line prints {people(c['size'])}.",
        f"Gross annual income line prints {money(c['income'], style)}.",
        f"Dwelling: {c['street']}, {c['city']}, {c['dwelling']}, {c['fuel']}.",
        f"Year built prints {c['year_built']}. Area prints {c['sqft']} square feet.",
        f"Request prints {c['measure']} and {c['measure2']}.",
        f"Separate measure budget prints {money(c['job'], style)}.",
        f"File prints {c['file_no']}.",
        "Staff are to verify income eligibility against the adopted schedule.",
        "The crew may not order materials for this address while the review is open.",
    ])


DOCS = [doc0, doc1, doc2, doc3, doc4, doc5, doc6, doc7, doc8, doc9]


def context(seed, i):
    rel = RELS[(i + (u64(seed, "rel-shift") % 10)) % 10]
    size = SIZES[(i + (u64(seed, "size-shift") % 10)) % 10]
    base = 22000 + (u64(seed, f"{i}-base") % 36) * 250
    step = 6000 + (u64(seed, f"{i}-step") % 12) * 250
    limit = base + (size - 1) * step
    ceilings = [base + (s - 1) * step for s in range(1, 9)]
    income = clear_income(income_for(rel, limit, seed, i), limit, rel, ceilings)
    first = pick(seed, f"{i}-first", FIRST)
    last = pick(seed, f"{i}-last", LAST)
    if u64(seed, f"{i}-midbit") % 2 == 0:
        name = first + " " + last
    else:
        mid = pick(seed, f"{i}-mid", MIDDLE)
        if mid == first:
            mid = MIDDLE[(MIDDLE.index(mid) + 1) % len(MIDDLE)]
        name = first + " " + mid + " " + last
    measure = pick(seed, f"{i}-mea", MEASURES)
    measure2 = pick(seed, f"{i}-mea2", MEASURES)
    if measure2 == measure:
        measure2 = MEASURES[(MEASURES.index(measure) + 1) % len(MEASURES)]
    day = 10 + (u64(seed, f"{i}-day") % 18)
    banned = set(ceilings)
    banned.add(income)
    banned.add(limit)
    banned.add(size)
    banned.add(2026)
    banned.add(day)
    year_built = fresh(1948 + (u64(seed, f"{i}-yb") % 40), banned, 1)
    sqft = fresh(900 + (u64(seed, f"{i}-sq") % 1400), banned, 10)
    street_no = fresh(100 + (u64(seed, f"{i}-stn") % 800), banned, 1)
    file_n = fresh(1000 + (u64(seed, f"{i}-file") % 8000), banned, 1)
    job = fresh(2500 + (u64(seed, f"{i}-job") % 9000), banned, 25)
    return {
        "name": name,
        "size": int(size),
        "income": int(income),
        "limit": int(limit),
        "rows": chart_rows(size, base, step),
        "agency": pick(seed, f"{i}-ag", AGENCIES),
        "city": pick(seed, f"{i}-city", CITIES),
        "street": str(street_no) + " " + pick(seed, f"{i}-street", STREETS),
        "fuel": pick(seed, f"{i}-fuel", FUELS),
        "dwelling": pick(seed, f"{i}-dw", DWELLINGS),
        "measure": measure,
        "measure2": measure2,
        "month": pick(seed, f"{i}-mo", MONTHS),
        "day": int(day),
        "year": 2026,
        "year_built": int(year_built),
        "sqft": int(sqft),
        "file_no": "WR-" + str(file_n),
        "job": int(job),
        "office": pick(seed, f"{i}-off", OFFICES),
        "slug": pick(seed, f"{i}-slug", SLUGS),
    }


def build_row(seed, i):
    tpl = (i + (u64(seed, "tpl-shift") % 10)) % 10
    c = context(seed, i)
    text = DOCS[tpl](c)
    if i >= 10:
        extras = [
            "This sheet is the auditor working copy.",
            "This sheet is the monitor carbon copy.",
            "This sheet is the agency file copy.",
            "This sheet is the crew hold copy.",
        ]
        text = text + "\n" + extras[(i // 10 - 1) % len(extras)]
    return {
        "id": f"v-1300-{i:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {
            "applicant_name": c["name"],
            "household_size": c["size"],
            "gross_annual_income": c["income"],
            "income_limit": c["limit"],
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build_row(args.seed, i), ensure_ascii=True))


if __name__ == "__main__":
    main()
