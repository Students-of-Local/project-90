import argparse
import hashlib
import json
import sys


COUNTIES_STATES = [
    ("Linn", "IA"),
    ("Hennepin", "MN"),
    ("Marion", "IN"),
    ("Polk", "FL"),
    ("Bexar", "TX"),
    ("Franklin", "OH"),
    ("Wake", "NC"),
    ("Cuyahoga", "OH"),
    ("Cook", "IL"),
    ("King", "WA"),
    ("Maricopa", "AZ"),
    ("Fulton", "GA"),
    ("Clark", "NV"),
    ("Pima", "AZ"),
    ("Travis", "TX"),
]

LEGAL_DESCRIPTIONS = [
    "Lot 12, Block 4, Meadowbrook Estates Unit 2",
    "The North 50 feet of Lot 7, Block 14, Highwood Addition",
    "Unit 402, Building B, Timberline Condominiums",
    "Parcel A of Parcel Map No. 14920, Book 88, Page 12",
    "Lot 9, Block C, Sunnyvale Ridge Phase 3",
    "The East 100 feet of SW 1/4 of Section 15, T4N, R2W",
    "Lot 33, Whispering Oaks Subdivision Plat No. 4",
    "Tract 105, Highland Hills Addition Number 2",
    "Lot 18, Block 2, Deer Valley Heights Sector 1",
    "Unit 10-A, Pinecrest Townhomes Phase 2",
    "Lot 4, Block 9, Oakridge Park Subdivision",
    "West Half of Lot 22, Block 6, Stonegate Estates",
]

EVIDENCE_TYPES = [
    ("full_abstract", ["full title abstract", "complete abstract of title", "standard 40-year abstract", "full title search"]),
    ("preliminary_title_report", ["preliminary report", "title commitment", "preliminary title report", "PR commitment"]),
    ("owners_policy", ["owner's title policy", "owner's policy commitment", "title policy for buyer", "owner policy"]),
    ("mortgagee_policy", ["lender's title policy", "mortgagee policy", "loan policy commitment", "lender policy"]),
    ("limited_search_report", ["limited search report", "two-owner search", "informational lien report", "bring-down title search"]),
    ("foreclosure_guarantee", ["foreclosure guarantee", "trustee sale guarantee", "foreclosure title report", "TSG report"]),
]

ROLE_CUES = {
    "buyer": ["buyer", "purchaser", "grantee"],
    "seller": ["seller", "vendor", "grantor"],
    "borrower": ["borrower", "mortgagor", "obligor"],
    "lender": ["lender", "mortgagee", "beneficiary"],
    "current_owner": ["current owner", "vested owner", "record owner", "titleholder"],
    "trustee": ["trustee", "foreclosing trustee", "substitute trustee"],
    "investor": ["investor", "assignee"],
}

PARTY_NAMES = [
    "Arthur Pendelton",
    "Gwendolyn Vance",
    "Jonathan Sterling",
    "Miriam Alvarez",
    "Raymond Higgins",
    "Eleanor Rostova",
    "David Chen",
    "Beatrice Thorne",
    "Walter Prescott",
    "Clara Danvers",
    "Apex Financial Lending LLC",
    "Keystone Mortgage Corp",
    "Summit Valley Holdings Inc",
    "First Horizon Bank NA",
    "Vanguard Capital Partners",
    "Western Heritage Title Escrow",
    "Clearwater Asset Trust",
    "Midland Regional Savings Bank",
]


def get_hash_int(seed: int, n: int, salt: str = "") -> int:
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode("utf-8")).hexdigest()
    return int(h, 16)


def generate_case(seed: int, index: int, sample_no: int):
    # deterministic seed-based pseudorandom selection
    h_val = get_hash_int(seed, index)
    
    req_num = 10000 + (h_val % 89999)
    req_id = f"TSR-{req_num}"
    
    ev_idx = (index + seed) % len(EVIDENCE_TYPES)
    ev_type, ev_cue_list = EVIDENCE_TYPES[ev_idx]
    ev_cue = ev_cue_list[(h_val // 7) % len(ev_cue_list)]
    
    # search period (years)
    period_options = [10, 20, 25, 30, 40, 50, 60]
    search_period = period_options[(h_val // 13) % len(period_options)]
    
    # parcel id
    p1 = 100 + ((h_val // 17) % 899)
    p2 = 100 + ((h_val // 23) % 899)
    p3 = 10 + ((h_val // 29) % 89)
    parcel_id = f"APN-{p1}-{p2}-{p3}"
    
    # legal description
    legal_desc = LEGAL_DESCRIPTIONS[(h_val // 31) % len(LEGAL_DESCRIPTIONS)]
    
    # county and state
    county, state = COUNTIES_STATES[(h_val // 37) % len(COUNTIES_STATES)]
    
    # Select parties and roles based on evidence type
    if ev_type in ["full_abstract", "owners_policy", "preliminary_title_report"]:
        party_pool = [
            (PARTY_NAMES[(h_val // 41) % 9], "seller"),
            (PARTY_NAMES[9 + (h_val // 43) % 9], "buyer"),
        ]
        if (h_val % 2) == 1:
            party_pool.append(("Apex Financial Lending LLC", "lender"))
    elif ev_type == "mortgagee_policy":
        party_pool = [
            (PARTY_NAMES[(h_val // 41) % 9], "borrower"),
            (PARTY_NAMES[9 + (h_val // 43) % 9], "lender"),
        ]
    elif ev_type == "foreclosure_guarantee":
        party_pool = [
            (PARTY_NAMES[(h_val // 41) % 9], "current_owner"),
            ("Western Heritage Title Escrow", "trustee"),
            (PARTY_NAMES[9 + (h_val // 43) % 9], "investor"),
        ]
    else:  # limited_search_report
        party_pool = [
            (PARTY_NAMES[(h_val // 41) % 9], "current_owner"),
            (PARTY_NAMES[9 + (h_val // 43) % 9], "buyer"),
        ]
    
    parties = []
    parties_cue_info = []
    for p_name, p_role in party_pool:
        cues = ROLE_CUES[p_role]
        chosen_cue = cues[(h_val // 47) % len(cues)]
        parties.append({"party_name": p_name, "role": p_role})
        parties_cue_info.append((p_name, p_role, chosen_cue))
        
    # Avoid duplicate held-out row matching exact format by diversifying layout
    layout_mode = (index + seed) % 3
    
    # Format numbers: thousands comma or plain digits if applicable
    if layout_mode == 0:
        # Form/Register style layout
        input_text = (
            f"TITLE EXAMINATION WORK REQUISITION\n"
            f"==================================================\n"
            f"Requisition Ref: {req_id}\n"
            f"Jurisdiction: County of {county}, State of {state}\n"
            f"Assessor Tax Parcel: {parcel_id}\n"
            f"Legal Tract Description: {legal_desc}\n"
            f"Service Requested: Order for {ev_cue}\n"
            f"Mandatory Examination Scope: {search_period} years lookback\n"
            f"--------------------------------------------------\n"
            f"INTERESTED PARTIES RECORD:\n"
        )
        for p_name, _, cue in parties_cue_info:
            input_text += f" - {cue.upper()}: {p_name}\n"
        input_text += "==================================================\n"
        input_text += "Instructions: Examine all recorded conveyances, deeds of trust, liens, and encumbrances."
        
    elif layout_mode == 1:
        # Running prose style layout
        p_desc = ", ".join([f"{p_name} ({cue})" for p_name, _, cue in parties_cue_info])
        input_text = (
            f"{req_id} Title Search Order\n\n"
            f"Please perform an examination of real property records in {county} County, {state}. "
            f"The work order specifies a requirement for a {ev_cue} covering a title history of {search_period} years. "
            f"The parcel being analyzed is identified under parcel id {parcel_id}, legally described as follows: "
            f"{legal_desc}. "
            f"The designated transaction participants include: {p_desc}. "
            f"Please certify any outstanding judgments, tax assessments, or cloud on title upon completion."
        )
    else:
        # Packet / Memo with multiple sections
        input_text = (
            f"MEMORANDUM OF SEARCH REQUEST\n"
            f"Tracking ID: {req_id}\n"
            f"To: Examining Abstractor / Title Department\n"
            f"Subject: Title Evidence Work Requisition\n\n"
            f"1. PROPERTY SPECIFICATIONS\n"
            f"Location: {county} County, {state}\n"
            f"Tax APN: {parcel_id}\n"
            f"Legal Description: {legal_desc}\n\n"
            f"2. REQUISITION REQUIREMENTS\n"
            f"Product Type: Delivery of a {ev_cue}\n"
            f"Period of Search: statutory period of {search_period} years\n\n"
            f"3. INVOLVED PARTIES SCHEDULE\n"
        )
        for p_name, _, cue in parties_cue_info:
            input_text += f"Name: {p_name} | Capacity: {cue}\n"
        input_text += f"\nEnd of request record {req_id}."

    case_id = f"d-s{seed}-t596-{index:02d}"
    
    facts = {
        "request_id": req_id,
        "evidence_type": ev_type,
        "search_period_years": search_period,
        "parcel_id": parcel_id,
        "legal_description": legal_desc,
        "county": county,
        "state": state,
        "parties": parties,
    }
    
    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    sample_no = 596
    for i in range(args.per_task):
        case = generate_case(args.seed, i, sample_no)
        print(json.dumps(case, ensure_ascii=False))


if __name__ == "__main__":
    main()
