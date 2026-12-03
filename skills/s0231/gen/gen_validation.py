import argparse
import hashlib
import json
import sys
from typing import Dict, Any, List


def derive_bytes(seed: str, n: int, extra: str = "") -> bytes:
    """Derive deterministic bytes from seed and index."""
    h = hashlib.sha256(f"{seed}-{n}-{extra}".encode())
    return h.digest()

def derive_int(seed: str, n: int, extra: str = "", max_val: int = 2**31) -> int:
    return int.from_bytes(derive_bytes(seed, n, extra)[:4], "big") % max_val

def derive_choice(seed: str, n: int, choices: List[Any], extra: str = "") -> Any:
    return choices[derive_int(seed, n, extra, len(choices))]

def derive_bool(seed: str, n: int, extra: str = "") -> bool:
    return derive_int(seed, n, extra, 2) == 1


def fmt_acres(val: float) -> str:
    """Format acreage as it would appear in a document."""
    if val == int(val):
        return f"{int(val)} acres"
    return f"{val:.2f} acres"

def fmt_acres_alt(val: float) -> str:
    """Alternative acreage formatting."""
    if val == int(val):
        return f"{int(val)} AC"
    return f"{val:.2f} AC"


def make_parcel_id(seed: str, n: int, style: int) -> str:
    """Generate varied parcel ID formats."""
    base = derive_int(seed, n, "parcel", 1000000)
    styles = [
        lambda x: f"{x:08d}",
        lambda x: f"{x//10000:02d}-{x%10000:04d}",
        lambda x: f"{x//1000:03d}-{x%1000:03d}",
        lambda x: f"{x//100000:02d}-{x//1000%100:02d}-{x%1000:03d}",
        lambda x: f"PAR-{x:06d}",
        lambda x: f"LOT-{x//1000:03d}-BLK-{x%1000:03d}",
    ]
    return styles[style % len(styles)](base)


def make_lot_block(seed: str, n: int, extra: str, is_lot: bool) -> str:
    """Generate lot or block identifiers."""
    val = derive_int(seed, n, extra, 9999)
    styles = [
        lambda x: str(x),
        lambda x: f"{x:03d}",
        lambda x: f"{x:04d}",
        lambda x: f"LOT {x}" if is_lot else f"BLK {x}",
        lambda x: f"Lot {x}" if is_lot else f"Block {x}",
        lambda x: f"#{x}",
    ]
    return styles[derive_int(seed, n, extra + "style", len(styles))](val)


def make_acres(seed: str, n: int, extra: str) -> float:
    """Generate acreage values."""
    # Mostly whole numbers, some with decimals
    if derive_bool(seed, n, extra + "whole"):
        return float(derive_int(seed, n, extra, 500) + 1)
    else:
        return round((derive_int(seed, n, extra, 50000) + 1) / 100.0, 2)


def generate_case_1(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """Property Record Card vs Deed Legal Description."""
    county_choices = ["Franklin", "Madison", "Jefferson", "Washington", "Lincoln", "Clayton", "Monroe"]
    county = derive_choice(seed, n, county_choices, "county")
    
    record_fmt = derive_choice(seed, n, [
        "PROPERTY RECORD CARD",
        "ASSESSOR'S PROPERTY RECORD",
        "COUNTY PROPERTY RECORD",
        "REAL PROPERTY RECORD",
    ], "recfmt")
    
    deed_fmt = derive_choice(seed, n, [
        "LEGAL DESCRIPTION FROM DEED",
        "DEED LEGAL DESCRIPTION",
        "LEGAL DESCRIPTION (WARRANTY DEED)",
        "PROPERTY LEGAL DESCRIPTION",
    ], "deedfmt")
    
    acres_fmt = derive_choice(seed, n, [fmt_acres, fmt_acres_alt], "acfmt")
    
    lines = [
        f"{record_fmt}",
        f"County: {county} County Assessor's Office",
        f"Parcel ID: {facts['parcel_id']}",
        f"Lot: {facts['record_lot']}",
        f"Block: {facts['record_block']}",
        f"Acreage: {acres_fmt(facts['record_acres'])}",
        "",
        f"{deed_fmt}",
        f"Recorded in {county} County Deed Records",
        f"Parcel Reference: {facts['parcel_id']}",
        f"Lot: {facts['cert_lot']}",
        f"Block: {facts['cert_block']}",
        f"Area: {acres_fmt(facts['cert_acres'])}",
    ]
    return "\n".join(lines)


def generate_case_2(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """Tax Assessment Notice vs Certification of Value."""
    year = 2020 + derive_int(seed, n, "year", 5)
    
    lines = [
        f"TAX ASSESSMENT NOTICE - TAX YEAR {year}",
        f"Property ID: {facts['parcel_id']}",
        f"Legal Description: Lot {facts['record_lot']}, Block {facts['record_block']}",
        f"Assessed Acreage: {facts['record_acres']:.2f} AC",
        "",
        f"CERTIFICATION OF VALUE",
        f"Certification No: CERT-{derive_int(seed, n, "certno", 100000):06d}",
        f"Property: {facts['parcel_id']}",
        f"Certified Legal: Lot {facts['cert_lot']}, Block {facts['cert_block']}",
        f"Certified Area: {facts['cert_acres']:.2f} acres",
        f"Certified by: {derive_choice(seed, n, ['County Appraiser', 'State Certified Appraiser', 'MAI Appraiser', 'Licensed Assessor'], 'certby')}",
    ]
    return "\n".join(lines)


def generate_case_3(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """Survey Plat vs Title Commitment Legal Description."""
    surveyor = derive_choice(seed, n, [
        "Riverside Surveying", "Metro Land Surveyors", "Precision Survey Co.",
        "Apex Surveying", "Cardinal Survey Group", "Meridian Land Surveyors"
    ], "surveyor")
    
    title_co = derive_choice(seed, n, [
        "First American Title", "Chicago Title", "Fidelity National Title",
        "Old Republic Title", "Stewart Title", "WFG National Title"
    ], "titleco")
    
    lines = [
        f"SURVEY PLAT - {surveyor}",
        f"Job No: SVY-{derive_int(seed, n, "jobno", 10000):05d}",
        f"Parcel: {facts['parcel_id']}",
        f"Lot {facts['record_lot']}, Block {facts['record_block']}",
        f"Surveyed Area: {facts['record_acres']} acres",
        "",
        f"TITLE COMMITMENT - {title_co}",
        f"Commitment No: TC-{derive_int(seed, n, "tcno", 100000):06d}",
        f"Schedule A - Legal Description",
        f"Parcel ID: {facts['parcel_id']}",
        f"Lot {facts['cert_lot']}, Block {facts['cert_block']}",
        f"Land Area: {facts['cert_acres']} acres",
    ]
    return "\n".join(lines)


def generate_case_4(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """County GIS Record vs Recorded Subdivision Plat."""
    lines = [
        f"COUNTY GIS PARCEL RECORD",
        f"Parcel Number: {facts['parcel_id']}",
        f"Subdivision Lot: {facts['record_lot']}",
        f"Subdivision Block: {facts['record_block']}",
        f"GIS Acreage: {facts['record_acres']:.3f} ac",
        "",
        f"RECORDED SUBDIVISION PLAT",
        f"Plat Book {derive_int(seed, n, "platbook", 50) + 1}, Page {derive_int(seed, n, "platpage", 200) + 1}",
        f"Parcel Reference: {facts['parcel_id']}",
        f"Lot {facts['cert_lot']}, Block {facts['cert_block']}",
        f"Platted Area: {facts['cert_acres']:.3f} acres",
    ]
    return "\n".join(lines)


def generate_case_5(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """Appraisal Worksheet vs Legal Description Certificate."""
    appraiser = derive_choice(seed, n, [
        "James R. Henderson, MAI", "Patricia L. Kowalski, SRA",
        "Michael T. O'Brien, AI-GRS", "Sarah J. Chen, MAI",
        "David K. Williams, SRA", "Lisa M. Rodriguez, AI-RRS"
    ], "appraiser")
    
    lines = [
        f"APPRaisal WORKSHEET",
        f"Appraiser: {appraiser}",
        f"Subject Property: {facts['parcel_id']}",
        f"Legal Desc (Record): Lot {facts['record_lot']}, Block {facts['record_block']}",
        f"Site Area (Record): {facts['record_acres']} ac",
        "",
        f"LEGAL DESCRIPTION CERTIFICATE",
        f"Certificate No: LDC-{derive_int(seed, n, "ldcno", 10000):05d}",
        f"Property: {facts['parcel_id']}",
        f"Certified Legal: Lot {facts['cert_lot']}, Block {facts['cert_block']}",
        f"Certified Area: {facts['cert_acres']} acres",
        f"Issued: {derive_int(seed, n, "day", 28)+1:02d}/{derive_int(seed, n, "month", 12)+1:02d}/{2020+derive_int(seed, n, "certyear", 5)}",
    ]
    return "\n".join(lines)


def generate_case_6(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """Property Tax Bill vs Assessor's Certification."""
    lines = [
        f"PROPERTY TAX STATEMENT",
        f"Parcel ID: {facts['parcel_id']}",
        f"Legal: Lot {facts['record_lot']} Block {facts['record_block']}",
        f"Acres: {facts['record_acres']}",
        "",
        f"ASSESSOR'S CERTIFICATION OF LEGAL DESCRIPTION",
        f"Parcel: {facts['parcel_id']}",
        f"Lot: {facts['cert_lot']}",
        f"Block: {facts['cert_block']}",
        f"Acreage: {facts['cert_acres']}",
    ]
    return "\n".join(lines)


def generate_case_7(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """Field Inspection Report vs Recorded Deed."""
    inspector = derive_choice(seed, n, [
        "Field Inspector #" + str(derive_int(seed, n, "inid", 100) + 1),
        "Appraisal Tech " + chr(65 + derive_int(seed, n, "inid", 26)),
        "Senior Appraiser " + str(derive_int(seed, n, "inid", 50) + 1),
    ], "inspector")
    
    lines = [
        f"FIELD INSPECTION REPORT",
        f"Inspector: {inspector}",
        f"Parcel: {facts['parcel_id']}",
        f"Observed Lot/Block: {facts['record_lot']} / {facts['record_block']}",
        f"Measured Area: {facts['record_acres']} acres",
        "",
        f"RECORDED DEED - LEGAL DESCRIPTION",
        f"Deed Book {derive_int(seed, n, "deedbook", 5000) + 100}, Page {derive_int(seed, n, "deedpage", 500) + 1}",
        f"Parcel ID: {facts['parcel_id']}",
        f"Lot {facts['cert_lot']}, Block {facts['cert_block']}",
        f"Containing {facts['cert_acres']} acres, more or less",
    ]
    return "\n".join(lines)


def generate_case_8(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """Mortgage Appraisal vs Title Policy Legal."""
    lender = derive_choice(seed, n, [
        "First National Bank", "Community Credit Union", "Metro Mortgage",
        "State Savings Bank", "Regional Home Loans", "Capital Funding Corp."
    ], "lender")
    
    lines = [
        f"MORTGAGE APPRAISAL REPORT",
        f"Lender: {lender}",
        f"Property ID: {facts['parcel_id']}",
        f"Legal Description per County Records: Lot {facts['record_lot']}, Block {facts['record_block']}",
        f"Site Size: {facts['record_acres']} acres",
        "",
        f"OWNER'S TITLE POLICY - SCHEDULE A",
        f"Policy No: OTP-{derive_int(seed, n, "polno", 1000000):07d}",
        f"Property: {facts['parcel_id']}",
        f"Legal Description: Lot {facts['cert_lot']}, Block {facts['cert_block']}",
        f"Land Area: {facts['cert_acres']} acres",
    ]
    return "\n".join(lines)


def generate_case_9(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """Condemnation Appraisal vs Court Order Legal Description."""
    agency = derive_choice(seed, n, [
        "State Dept of Transportation", "County Public Works", "City Redevelopment Agency",
        "Water District", "School District", "Transit Authority"
    ], "agency")
    
    lines = [
        f"CONDEMNATION APPRAISAL - {agency}",
        f"Parcel No: {facts['parcel_id']}",
        f"Assessor's Record: Lot {facts['record_lot']}, Block {facts['record_block']}",
        f"Recorded Acreage: {facts['record_acres']} ac",
        "",
        f"COURT ORDER - LEGAL DESCRIPTION",
        f"Case No: CV-{derive_int(seed, n, "caseno", 100000):06d}",
        f"Property: {facts['parcel_id']}",
        f"Legal: Lot {facts['cert_lot']}, Block {facts['cert_block']}",
        f"Area: {facts['cert_acres']} acres",
    ]
    return "\n".join(lines)


def generate_case_10(seed: str, n: int, facts: Dict[str, Any]) -> str:
    """Insurance Appraisal vs Policy Legal Description."""
    insurer = derive_choice(seed, n, [
        "Allied Insurance", "State Farm", "Nationwide", "Liberty Mutual",
        "Travelers", "Chubb", "Zurich North America"
    ], "insurer")
    
    lines = [
        f"INSURANCE APPRAISAL - {insurer}",
        f"Claim/Ref: {facts['parcel_id']}",
        f"Property Record Legal: Lot {facts['record_lot']}, Block {facts['record_block']}",
        f"Recorded Area: {facts['record_acres']} acres",
        "",
        f"POLICY LEGAL DESCRIPTION ENDORSEMENT",
        f"Policy No: POL-{derive_int(seed, n, "polno", 1000000):07d}",
        f"Property: {facts['parcel_id']}",
        f"Endorsed Legal: Lot {facts['cert_lot']}, Block {facts['cert_block']}",
        f"Endorsed Area: {facts['cert_acres']} acres",
    ]
    return "\n".join(lines)


def generate_facts(seed: str, n: int) -> Dict[str, Any]:
    """Generate a complete set of facts for one case."""
    # Determine match/mismatch patterns
    # We want variety: some match, some don't
    lot_match = derive_bool(seed, n, "lotmatch")
    block_match = derive_bool(seed, n, "blockmatch")
    acres_match = derive_bool(seed, n, "acresmatch")
    
    parcel_id = make_parcel_id(seed, n, derive_int(seed, n, "pidstyle", 6))
    
    record_lot = make_lot_block(seed, n, "reclot", True)
    cert_lot = record_lot if lot_match else make_lot_block(seed, n, "certlot", True)
    
    record_block = make_lot_block(seed, n, "recblk", False)
    cert_block = record_block if block_match else make_lot_block(seed, n, "certblk", False)
    
    record_acres = make_acres(seed, n, "recacres")
    cert_acres = record_acres if acres_match else make_acres(seed, n, "certacres")
    
    return {
        "parcel_id": parcel_id,
        "record_lot": record_lot,
        "cert_lot": cert_lot,
        "record_block": record_block,
        "cert_block": cert_block,
        "record_acres": record_acres,
        "cert_acres": cert_acres,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    if per_task != 10:
        print(f"Expected --per-task 10, got {per_task}", file=sys.stderr)
        sys.exit(1)
    
    generators = [
        generate_case_1,
        generate_case_2,
        generate_case_3,
        generate_case_4,
        generate_case_5,
        generate_case_6,
        generate_case_7,
        generate_case_8,
        generate_case_9,
        generate_case_10,
    ]
    
    seen_inputs = set()
    
    for i in range(per_task):
        # Generate facts
        facts = generate_facts(seed, i)
        
        # Pick a document template
        gen = generators[i % len(generators)]
        input_text = gen(seed, i, facts)
        
        # Normalize for uniqueness check
        normalized = " ".join(input_text.lower().split())
        if normalized in seen_inputs:
            # This shouldn't happen with our design, but guard anyway
            print(f"Duplicate input detected at index {i}", file=sys.stderr)
            sys.exit(1)
        seen_inputs.add(normalized)
        
        # Create ID
        case_id = f"v-{seed[:8]}-{i:02d}"
        if len(case_id) > 42:  # v- + up to 40 chars
            case_id = case_id[:42]
        
        row = {
            "id": case_id,
            "sample_no": 231,
            "input": input_text,
            "facts": facts
        }
        
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
