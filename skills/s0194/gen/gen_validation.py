import argparse
import hashlib
import json
import sys
from datetime import datetime, timedelta
from typing import Any, Dict, List


def derive_bytes(seed: str, n: int, length: int = 32) -> bytes:
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()[:length]

def derive_int(seed: str, n: int, max_val: int) -> int:
    b = derive_bytes(seed, n, 8)
    return int.from_bytes(b, 'big') % max_val

def derive_choice(seed: str, n: int, choices: List[Any]) -> Any:
    return choices[derive_int(seed, n, len(choices))]

def derive_bool(seed: str, n: int) -> bool:
    return derive_int(seed, n, 2) == 1

def format_currency(amount: float) -> str:
    if amount >= 1000:
        return f"${amount:,.2f}"
    return f"${amount:.2f}"

def format_date(date_str: str) -> str:
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    formats = [
        "%B %d, %Y",
        "%m/%d/%Y",
        "%d %B %Y",
        "%Y-%m-%d",
        "%b %d, %Y",
    ]
    return dt.strftime(derive_choice("fmt", 0, formats))


def generate_case(seed: str, case_num: int) -> Dict[str, Any]:
    n = case_num
    
    # Donor names
    first_names = ["James", "Maria", "Robert", "Jennifer", "Michael", "Lisa", "David", "Sarah", "Christopher", "Amanda", "Daniel", "Michelle", "Matthew", "Emily", "Anthony"]
    last_names = ["Anderson", "Thompson", "Garcia", "Martinez", "Robinson", "Clark", "Rodriguez", "Lewis", "Lee", "Walker", "Hall", "Allen", "Young", "King", "Wright"]
    
    # Organization names
    org_names = [
        "Greenfield Community Foundation",
        "Meridian University",
        "Harbor Health Initiative",
        "Summit Arts Council",
        "Pine Ridge Educational Trust",
        "Valley Food Bank Network",
        "Coastal Conservation Society",
        "Metropolitan Museum of History",
        "Blue Ridge Wildlife Preserve",
        "Horizon Youth Services",
    ]
    
    # Sender names and titles
    sender_first = ["Patricia", "Jonathan", "Katherine", "Steven", "Laura", "Brian", "Nancy", "Kevin", "Susan", "Mark"]
    sender_last = ["Bennett", "Caldwell", "Donovan", "Ellis", "Foster", "Grant", "Hayes", "Irving", "Jenkins", "Klein"]
    titles = [
        "Director of Development",
        "Vice President for Advancement",
        "Chief Development Officer",
        "Annual Giving Manager",
        "Major Gifts Officer",
        "Donor Relations Director",
        "Development Coordinator",
        "Executive Director",
        "Associate Vice President, Development",
        "Campaign Director",
    ]
    
    # Designation cues from schema
    designation_options = [
        ("general_fund", ["general fund", "unrestricted"]),
        ("capital_campaign", ["capital campaign", "building"]),
        ("scholarship", ["scholarship", "student aid"]),
        ("program", ["program", "initiative"]),
    ]
    
    # Salutation styles
    salutation_options = [
        ("formal", ["formal", "Dear Mr", "Dear Ms"]),
        ("informal", ["informal", "first name"]),
    ]
    
    # Derive all choices deterministically
    donor_first = derive_choice(seed, n * 10 + 1, first_names)
    donor_last = derive_choice(seed, n * 10 + 2, last_names)
    donor_name = f"{donor_first} {donor_last}"
    
    sal_style, sal_cues = derive_choice(seed, n * 10 + 3, salutation_options)
    sal_cue = derive_choice(seed, n * 10 + 4, sal_cues)
    
    org = derive_choice(seed, n * 10 + 5, org_names)
    
    sender_fn = derive_choice(seed, n * 10 + 6, sender_first)
    sender_ln = derive_choice(seed, n * 10 + 7, sender_last)
    sender_name = f"{sender_fn} {sender_ln}"
    sender_title = derive_choice(seed, n * 10 + 8, titles)
    
    desig_key, desig_cues = derive_choice(seed, n * 10 + 9, designation_options)
    desig_cue = derive_choice(seed, n * 10 + 10, desig_cues)
    
    # Gift amount: $25 to $500,000
    amount_raw = derive_int(seed, n * 10 + 11, 499976) + 25
    amount = round(amount_raw / 100) * 100  # Round to nearest 100 for realism
    if amount < 100:
        amount = derive_int(seed, n * 10 + 12, 75) + 25  # $25-$100
    
    # Gift date: within last 18 months
    days_ago = derive_int(seed, n * 10 + 13, 540)
    gift_date = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")
    
    # Build facts
    facts = {
        "donor": {
            "name": donor_name,
            "salutation_style": sal_style
        },
        "gift": {
            "amount": amount,
            "date": gift_date,
            "designation": desig_key
        },
        "organization": org,
        "sender": {
            "name": sender_name,
            "title": sender_title
        }
    }
    
    # Generate input document - vary format by case
    doc_type = derive_int(seed, n * 10 + 14, 6)
    
    if doc_type == 0:
        # Gift transmittal sheet
        input_text = f"GIFT TRANSMITTAL SHEET\n"
        input_text += f"Organization: {org}\n"
        input_text += f"Date Prepared: {format_date((datetime.now() - timedelta(days=derive_int(seed, n*10+15, 30))).strftime('%Y-%m-%d'))}\n"
        input_text += f"\nDonor Information:\n"
        input_text += f"  Name: {donor_name}\n"
        input_text += f"  Salutation Preference: {sal_cue}\n"
        input_text += f"\nGift Details:\n"
        input_text += f"  Amount: {format_currency(amount)}\n"
        input_text += f"  Date Received: {format_date(gift_date)}\n"
        input_text += f"  Designation: {desig_cue}\n"
        input_text += f"\nLetter Signatory:\n"
        input_text += f"  Name: {sender_name}\n"
        input_text += f"  Title: {sender_title}\n"
        input_text += f"\nAction Required: Prepare and mail acknowledgment letter."
    
    elif doc_type == 1:
        # Donor database export record
        input_text = f"DONOR RECORD EXPORT\n"
        input_text += f"Record ID: DR-{derive_int(seed, n*10+15, 90000)+10000}\n"
        input_text += f"Org: {org}\n"
        input_text += f"Donor: {donor_name}\n"
        input_text += f"Salutation: {sal_cue}\n"
        input_text += f"Last Gift: {format_currency(amount)} on {format_date(gift_date)}\n"
        input_text += f"Fund: {desig_cue}\n"
        input_text += f"Acknowledgment Signer: {sender_name}, {sender_title}\n"
        input_text += f"Status: Pending thank-you letter"
    
    elif doc_type == 2:
        # Gift acknowledgment worksheet
        input_text = f"GIFT ACKNOWLEDGMENT WORKSHEET\n"
        input_text += f"{org}\n"
        input_text += f"\nPlease prepare a thank-you letter for the following gift:\n"
        input_text += f"\nDonor: {donor_name}\n"
        input_text += f"Preferred Address: {sal_cue}\n"
        input_text += f"Gift Amount: {format_currency(amount)}\n"
        input_text += f"Gift Date: {format_date(gift_date)}\n"
        input_text += f"Designated to: {desig_cue}\n"
        input_text += f"\nLetter to be signed by: {sender_name}\n"
        input_text += f"Title: {sender_title}\n"
        input_text += f"\nWorksheet ID: ACK-{derive_int(seed, n*10+15, 9000)+1000}"
    
    elif doc_type == 3:
        # Development office gift log entry
        input_text = f"DEVELOPMENT OFFICE - GIFT LOG ENTRY\n"
        input_text += f"Entry #: {derive_int(seed, n*10+15, 99999):05d}\n"
        input_text += f"Organization: {org}\n"
        input_text += f"\nDonor Name: {donor_name}\n"
        input_text += f"Salutation Style: {sal_cue}\n"
        input_text += f"\nGift Amount: {format_currency(amount)}\n"
        input_text += f"Date of Gift: {format_date(gift_date)}\n"
        input_text += f"Designation: {desig_cue}\n"
        input_text += f"\nAcknowledgment Assigned To: {sender_name} ({sender_title})\n"
        input_text += f"Letter Due: {(datetime.strptime(gift_date, '%Y-%m-%d') + timedelta(days=derive_int(seed, n*10+16, 14)+7)).strftime('%B %d, %Y')}"
    
    elif doc_type == 4:
        # Donor stewardship form
        input_text = f"DONOR STEWARDSHIP FORM\n"
        input_text += f"Organization: {org}\n"
        input_text += f"\nDONOR:\n"
        input_text += f"  Full Name: {donor_name}\n"
        input_text += f"  Salutation: {sal_cue}\n"
        input_text += f"\nGIFT:\n"
        input_text += f"  Amount: {format_currency(amount)}\n"
        input_text += f"  Received: {format_date(gift_date)}\n"
        input_text += f"  Purpose: {desig_cue}\n"
        input_text += f"\nACKNOWLEDGMENT:\n"
        input_text += f"  Signer: {sender_name}\n"
        input_text += f"  Title: {sender_title}\n"
        input_text += f"  Form Completed: {format_date((datetime.now() - timedelta(days=derive_int(seed, n*10+15, 10))).strftime('%Y-%m-%d'))}"
    
    else:
        # Thank-you letter request memo
        input_text = f"MEMORANDUM\n"
        input_text += f"TO: {sender_name}, {sender_title}\n"
        input_text += f"FROM: Development Operations\n"
        input_text += f"DATE: {format_date((datetime.now() - timedelta(days=derive_int(seed, n*10+15, 5))).strftime('%Y-%m-%d'))}\n"
        input_text += f"RE: Thank-You Letter Request - {donor_name}\n"
        input_text += f"\nPlease write and send a letter of thanks to {donor_name} for their gift of {format_currency(amount)} received on {format_date(gift_date)}.\n"
        input_text += f"The gift is designated for the {desig_cue}.\n"
        input_text += f"Use {sal_cue} salutation.\n"
        input_text += f"\nOrganization: {org}\n"
        input_text += f"Request ID: TYR-{derive_int(seed, n*10+15, 9999):04d}"
    
    # Generate unique ID
    id_suffix = f"{derive_int(seed, n, 1000000):06d}"
    case_id = f"v-t194-{id_suffix}"
    
    return {
        "id": case_id,
        "sample_no": 194,
        "input": input_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    if args.per_task != 10:
        print(f"Error: --per-task must be 10", file=sys.stderr)
        sys.exit(1)
    
    for i in range(args.per_task):
        case = generate_case(args.seed, i)
        print(json.dumps(case, ensure_ascii=False))


if __name__ == "__main__":
    main()
