import argparse
import hashlib
import json

EV = [
    ("full_abstract", "full title abstract"),
    ("preliminary_title_report", "preliminary report"),
    ("owners_policy", "owner's title policy"),
    ("mortgagee_policy", "lender's title policy"),
    ("limited_search_report", "limited search report"),
    ("foreclosure_guarantee", "foreclosure guarantee"),
]

YEARS = [40, 30, 60, 25, 20, 50, 15, 35, 45, 10]

PARCELS = [
    "APN-091-230-04",
    "APN 12-345-006",
    "Tax Parcel 55-8821-19",
    "APN-44-102-77",
    "Parcel ID 78-330-12",
    "APN 63-771-08",
    "Tax ID 21-456-33",
    "APN-08-119-52",
    "Parcel 90-224-61",
    "APN 37-602-15",
]

LEGALS = [
    "Lot 12, Block 4, Meadowbrook Estates Unit 2",
    "Lot 7, Block 2, Cedar Hollow Estates Unit 3",
    "Tract 18 of the Northline Survey, Phase 1",
    "Lot 33, Block 9, Harborview Addition",
    "Parcel A of the Stonebridge Subdivision",
    "Lot 5, Block 1, Pine Hollow Estates",
    "Tract 22, Map Book 14, Page 8",
    "Lot 41, Block 6, Clearwater Village Unit 4",
    "Parcel B, Redwood Mutual Addition",
    "Lot 9, Block 3, Wrenfield Estates Unit 1",
]

COUNTIES = [
    ("Linn", "IA"),
    ("Cedar", "IA"),
    ("Johnson", "IA"),
    ("Polk", "IA"),
    ("Story", "IA"),
    ("Dallas", "IA"),
    ("Marion", "IA"),
    ("Warren", "IA"),
    ("Jasper", "IA"),
    ("Benton", "IA"),
]

FIRST = ["Mara", "Ellis", "Nadia", "Owen", "Priya", "Caleb", "Ruth", "Simon", "Tessa", "Hugo", "Lena", "Miles", "Iris", "Jonah", "Clara", "Felix"]
LAST = ["Ellison", "Vance", "Mercer", "Hale", "Briar", "Quinn", "Sable", "Orchard", "Finch", "Marsh", "Ridge", "Calder", "Wren", "Ashby", "Pike", "Dale"]
ENTITIES = ["Dovetail Holdings LLC", "Cedar Ridge Partners", "Northline Credit Union", "Harborview Trust", "Bluegrass Title Co", "Stonebridge Capital", "Meadow Lark Investments", "Pine Hollow Bank", "Clearwater Escrow", "Redwood Mutual"]
ROLES = [
    ("buyer", "buyer"),
    ("seller", "seller"),
    ("borrower", "borrower"),
    ("lender", "lender"),
    ("current_owner", "current owner"),
    ("trustee", "trustee"),
    ("investor", "investor"),
]

def make_parties(i, digest):
    count = 2 + (digest[1] % 2)
    parties = []
    used = set()
    for j in range(count):
        b = digest[2 + j]
        if (i + j) % 4 == 0:
            name = ENTITIES[(i * 3 + j + b) % len(ENTITIES)]
        else:
            name = FIRST[(i * 5 + j * 2 + b) % len(FIRST)] + " " + LAST[(i * 7 + j * 3 + digest[0]) % len(LAST)]
        k = 0
        while name in used:
            k += 1
            name = FIRST[(i * 5 + j * 2 + b + k) % len(FIRST)] + " " + LAST[(i * 7 + j * 3 + digest[0] + k) % len(LAST)]
        used.add(name)
        role, cue = ROLES[(i + j + digest[3]) % len(ROLES)]
        parties.append((name, role, cue))
    return parties

def p0(rid, ev, years, parcel, legal, county, state, parties):
    lines = "\n".join(f'- {cue}: "{name}"' for name, role, cue in parties)
    return f"""From: Escrow Desk <escrow@northline.example>
To: Title Search Unit
Subject: Search request {rid}

Please open a title file for the following requisition.

Requisition: {rid}
Evidence requested: {ev}
Search period: {years} years
Parcel: {parcel}
Legal: "{legal}"
County: {county}
State: {state}

Parties:
{lines}

Please confirm receipt."""

def p1(rid, ev, years, parcel, legal, county, state, parties):
    lines = "\n".join(f"Role: {cue} | Name: {name}" for name, role, cue in parties)
    return f"""TITLE SEARCH WORK ORDER
Order No. {rid}
Type of evidence: {ev}
Examination period: {years} years
Assessor parcel: {parcel}
Property description: {legal}
County: {county}
State: {state}
Parties involved:
{lines}

Prepared by: Requisitions Desk"""

def p2(rid, ev, years, parcel, legal, county, state, parties):
    lines = "\n".join(f"{cue}: {name}" for name, role, cue in parties)
    return f"""MEMORANDUM
To: Abstractor on duty
From: Requisitions
Re: {rid}

The customer needs "{ev}". The search should cover {years} years. The property is "{parcel}", described as "{legal}", in {county} County, state "{state}". Involved parties are listed below.

{lines}

Please route to the search desk."""

def p3(rid, ev, years, parcel, legal, county, state, parties):
    lines = "\n".join(f"{cue} - {name}" for name, role, cue in parties)
    return f"""VENDOR REQUISITION
Req ID: {rid}
Service: {ev}
Term: {years} years
APN: {parcel}
Tract: {legal}
Jurisdiction: "{county}", "{state}"
Parties:
{lines}

Billing code: 23-2093"""

def p4(rid, ev, years, parcel, legal, county, state, parties):
    lines = "\n".join(f"- {cue}: {name}" for name, role, cue in parties)
    return f"""Ticket {rid}
Category: {ev}
Lookback: {years} years
Parcel ID: {parcel}
Legal description: {legal}
County: {county}
State: {state}
People/entities:
{lines}

Status: open"""

def p5(rid, ev, years, parcel, legal, county, state, parties):
    lines = "\n".join(f"{cue}: {name}" for name, role, cue in parties)
    return f"""Requisition {rid}

Dear Searcher,

Please furnish {ev} covering {years} years for the parcel identified as "{parcel}". The tract is described as "{legal}". It lies in {county} County, state "{state}".

The parties to be named are:
{lines}

Sincerely,
Requisitions Office"""

def p6(rid, ev, years, parcel, legal, county, state, parties):
    prow = " | ".join([rid, ev, f"{years} years", parcel, legal, county, state])
    lines = "\n".join(f"{cue} | {name}" for name, role, cue in parties)
    return f"""SEARCH REQUEST LOG
ID | Evidence | Period | Parcel | Legal | County | State
{prow}

Parties:
{lines}

End of log"""

def p7(rid, ev, years, parcel, legal, county, state, parties):
    lines = "; ".join(f"{cue} {name}" for name, role, cue in parties)
    return f"""Channel: title-requests
"{rid}" needs "{ev}", {years}-year period. Parcel "{parcel}". Legal: "{legal}". County "{county}", state "{state}". Parties: {lines}.

Please pick up."""

def p8(rid, ev, years, parcel, legal, county, state, parties):
    lines = "\n".join(f"{cue}: {name}" for name, role, cue in parties)
    return f"""FAX COVER
Requisition: {rid}
Evidence: {ev}
Search period: {years} years
Parcel: {parcel}
Legal: {legal}
County: {county}
State: {state}
Parties:
{lines}

Pages: 1"""

def p9(rid, ev, years, parcel, legal, county, state, parties):
    lines = "\n".join(f"- {cue}: {name}" for name, role, cue in parties)
    return f"""RECORDER'S OFFICE REQUEST
Tracking: {rid}
Required evidence: {ev}
Examination window: {years} years
Assessor parcel no.: {parcel}
Legal description: {legal}
County: {county}
State: {state}
Parties:
{lines}

Submitted by: Title Unit"""

TEMPLATES = [p0, p1, p2, p3, p4, p5, p6, p7, p8, p9]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    for i in range(n):
        digest = hashlib.sha256(f"{args.seed}-{i}".encode()).digest()
        ev = EV[i % len(EV)]
        years = YEARS[digest[4] % len(YEARS)]
        parcel = PARCELS[digest[5] % len(PARCELS)]
        legal = LEGALS[digest[6] % len(LEGALS)]
        county, state = COUNTIES[digest[7] % len(COUNTIES)]
        rid = f"TSR-{10000 + i * 1000 + digest[8]}"
        parties = make_parties(i, digest)
        text = TEMPLATES[i % len(TEMPLATES)](rid, ev[1], years, parcel, legal, county, state, parties)
        facts = {
            "request_id": rid,
            "evidence_type": ev[0],
            "search_period_years": years,
            "parcel_id": parcel,
            "legal_description": legal,
            "county": county,
            "state": state,
            "parties": [{"party_name": name, "role": role} for name, role, cue in parties],
        }
        row = {"id": f"v-s0596-{i:02d}", "sample_no": 596, "input": text, "facts": facts}
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
