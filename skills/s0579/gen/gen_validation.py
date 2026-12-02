import argparse
import hashlib
import json
import sys
from typing import Dict, Any, List


def derive_bytes(seed: str, n: int, context: str) -> bytes:
    """Derive deterministic bytes from seed, index, and context."""
    h = hashlib.sha256(f"{seed}-{n}-{context}".encode()).digest()
    return h

def derive_int(seed: str, n: int, context: str, lo: int, hi: int) -> int:
    """Derive deterministic integer in [lo, hi]."""
    b = derive_bytes(seed, n, context)
    val = int.from_bytes(b[:4], 'little')
    return lo + (val % (hi - lo + 1))

def derive_float(seed: str, n: int, context: str, lo: float, hi: float) -> float:
    """Derive deterministic float in [lo, hi]."""
    b = derive_bytes(seed, n, context)
    val = int.from_bytes(b[:4], 'little') / 0xffffffff
    return lo + val * (hi - lo)

def derive_choice(seed: str, n: int, context: str, choices: List[Any]) -> Any:
    """Derive deterministic choice from list."""
    b = derive_bytes(seed, n, context)
    val = int.from_bytes(b[:4], 'little')
    return choices[val % len(choices)]

def fmt_money(val: float) -> str:
    """Format money with varying styles."""
    styles = [
        lambda v: f"${v:,.2f}",
        lambda v: f"${v:,.0f}",
        lambda v: f"{v:,.2f} dollars",
        lambda v: f"{v:,.0f} dollars",
        lambda v: f"USD {v:,.2f}",
        lambda v: f"${v:,.2f}/mo",
    ]
    return styles[0](val)  # Will be overridden by template-specific choice


def generate_case(seed: str, case_idx: int, sample_no: int) -> Dict[str, Any]:
    """Generate a single validation case."""
    
    # Generate core facts
    household_size = derive_int(seed, case_idx, "hh_size", 1, 8)
    
    # Income limit based on household size (roughly 200% FPL monthly)
    # 2024 FPL monthly for 1 person ~ $1,255, for 8 ~ $4,355
    # Using 200% FPL as typical program limit
    fpl_base = [0, 1255, 1703, 2152, 2600, 3048, 3497, 3945, 4393]
    base_limit = fpl_base[household_size] * 2
    # Add some program variation
    income_limit = base_limit + derive_int(seed, case_idx, "limit_var", -200, 300)
    income_limit = round(income_limit / 50) * 50  # Round to nearest 50
    
    # Generate income - sometimes above, sometimes below limit
    # Bias toward interesting boundary cases
    boundary_bias = derive_int(seed, case_idx, "bias", 0, 9)
    if boundary_bias < 3:  # Near boundary
        offset = derive_int(seed, case_idx, "offset", -500, 500)
        monthly_gross_income = income_limit + offset
    elif boundary_bias < 6:  # Clearly eligible
        monthly_gross_income = derive_int(seed, case_idx, "income_low", 
                                           max(0, income_limit - 2000), income_limit)
    else:  # Clearly ineligible
        monthly_gross_income = derive_int(seed, case_idx, "income_high", 
                                           income_limit + 1, income_limit + 3000)
    
    monthly_gross_income = max(0, monthly_gross_income)
    
    facts = {
        "household_size": household_size,
        "monthly_gross_income": float(monthly_gross_income),
        "income_limit": float(income_limit)
    }
    
    # Select document template
    templates = [
        "intake_form",
        "eligibility_worksheet",
        "case_note",
        "application_packet",
        "benefits_screening",
        "financial_assessment",
        "referral_form",
        "budget_review",
        "program_determination",
        "household_survey"
    ]
    template = templates[case_idx % len(templates)]
    
    # Generate input text based on template
    input_text = generate_document(template, seed, case_idx, facts)
    
    # Generate unique ID
    id_suffix = hashlib.sha256(f"{seed}-{case_idx}-id".encode()).hexdigest()[:8]
    case_id = f"v-{sample_no}-{id_suffix}"
    
    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts
    }


def generate_document(template: str, seed: str, idx: int, facts: Dict) -> str:
    """Generate a realistic document text for the given template."""
    hh = facts["household_size"]
    income = facts["monthly_gross_income"]
    limit = facts["income_limit"]
    
    # Derive variation parameters
    money_style = derive_int(seed, idx, "money_style", 0, 5)
    date_style = derive_int(seed, idx, "date_style", 0, 3)
    name = derive_choice(seed, idx, "name", [
        "Maria Gonzalez", "James Wilson", "Aisha Patel", "Robert Chen",
        "Linda Thompson", "David Okonkwo", "Sarah Miller", "Carlos Rodriguez",
        "Jennifer Kim", "Michael Okafor"
    ])
    case_num = derive_int(seed, idx, "case_num", 10000, 99999)
    worker = derive_choice(seed, idx, "worker", [
        "K. Anderson, LSW", "J. Martinez, MSW", "T. Nguyen, LCSW",
        "R. Brooks, CSW", "S. Patel, LSW", "M. Johnson, MSW"
    ])
    agency = derive_choice(seed, idx, "agency", [
        "County Department of Social Services",
        "Community Action Partnership",
        "Family Support Services Division",
        "Human Services Agency",
        "Neighborhood Resource Center",
        "Metro Assistance Programs"
    ])
    program = derive_choice(seed, idx, "program", [
        "Emergency Assistance Program",
        "Temporary Cash Assistance",
        "Family Stabilization Fund",
        "Housing Support Grant",
        "Utility Relief Program",
        "General Relief"
    ])
    
    def fmt_money_val(v: float) -> str:
        styles = [
            lambda x: f"${x:,.2f}",
            lambda x: f"${x:,.0f}",
            lambda x: f"{x:,.2f} dollars",
            lambda x: f"{x:,.0f} dollars",
            lambda x: f"USD {x:,.2f}",
            lambda x: f"${x:,.2f}/month",
        ]
        return styles[money_style](v)
    
    def fmt_date() -> str:
        month = derive_int(seed, idx, "month", 1, 12)
        day = derive_int(seed, idx, "day", 1, 28)
        year = 2024
        styles = [
            f"{month}/{day}/{year}",
            f"{year}-{month:02d}-{day:02d}",
            f"{['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][month-1]} {day}, {year}",
            f"{day} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][month-1]} {year}"
        ]
        return styles[date_style]
    
    if template == "intake_form":
        return f"""{agency.upper()}
CLIENT INTAKE FORM - {program}
Case #: {case_num}    Date: {fmt_date()}
Worker: {worker}

SECTION A: HOUSEHOLD COMPOSITION
Applicant Name: {name}
Total Household Members: {hh}

SECTION B: INCOME INFORMATION
Reported Monthly Gross Income: {fmt_money_val(income)}
Income Source: {derive_choice(seed, idx, "income_src", ["Employment wages", "Self-employment", "Social Security", "Mixed sources", "Unemployment benefits"])}

SECTION C: PROGRAM ELIGIBILITY CRITERIA
Program: {program}
Household Size: {hh}
Monthly Gross Income Limit: {fmt_money_val(limit)}

SECTION D: WORKER NOTES
Client presented documentation for income verification. Household size confirmed at {hh} members.
Income limit for this household size is {fmt_money_val(limit)} per program guidelines.
"""
    
    elif template == "eligibility_worksheet":
        return f"""ELIGIBILITY DETERMINATION WORKSHEET
{agency}
{program} - Case #{case_num}
Date Completed: {fmt_date()}
Assigned Worker: {worker}

APPLICANT: {name}

PART 1: HOUSEHOLD SIZE DETERMINATION
Number of individuals in household: {hh}

PART 2: INCOME CALCULATION
Total monthly gross household income: {fmt_money_val(income)}
(Includes all earned and unearned income for all household members)

PART 3: INCOME LIMIT COMPARISON
Income limit for household of {hh}: {fmt_money_val(limit)}
Applicant income: {fmt_money_val(income)}
Difference: {fmt_money_val(income - limit)}

PART 4: PRELIMINARY DETERMINATION
[  ] Income at or below limit - potentially eligible
[  ] Income exceeds limit - potentially ineligible

Worker signature: _________________________
"""
    
    elif template == "case_note":
        return f"""CASE NOTE
{agency}
Client: {name} | Case #: {case_num} | Date: {fmt_date()}
Worker: {worker}
Program: {program}

--- Narrative ---
Met with client to complete financial assessment for {program}. Client reports household of {hh} persons.

Income verification: Client provided pay stubs and benefit letters showing total monthly gross income of {fmt_money_val(income)}.

Per program guidelines, the monthly gross income limit for a household of {hh} is {fmt_money_val(limit)}.

Client's income is {fmt_money_val(income)} compared to limit of {fmt_money_val(limit)}.

Will complete eligibility determination worksheet and forward to supervisor for review.

Next steps: Verify all income documentation; confirm household composition.
"""
    
    elif template == "application_packet":
        return f"""{program} APPLICATION PACKET
{agency}

APPLICANT INFORMATION
Name: {name}
Case Number: {case_num}
Application Date: {fmt_date()}
Intake Worker: {worker}

HOUSEHOLD COMPOSITION
List all household members:
Total count: {hh}

FINANCIAL INFORMATION
Monthly Gross Income (all sources):
  Applicant: {fmt_money_val(income * 0.7) if hh > 1 else fmt_money_val(income)}
  Other household members: {fmt_money_val(income * 0.3) if hh > 1 else "N/A"}
  TOTAL: {fmt_money_val(income)}

ELIGIBILITY REFERENCE
For office use only:
Household size: {hh}
Applicable income limit: {fmt_money_val(limit)}
Income to limit ratio: {(income/limit*100):.1f}%

CERTIFICATION
I certify the above information is true and complete.
Applicant signature: _________________________  Date: ___________
"""
    
    elif template == "benefits_screening":
        return f"""BENEFITS ELIGIBILITY SCREENING FORM
{agency}
Screening Date: {fmt_date()} | Screener: {worker}
Client: {name} | Case #: {case_num}

PROGRAM SCREENED: {program}

HOUSEHOLD SIZE: {hh} person{'s' if hh != 1 else ''}

INCOME ASSESSMENT
Monthly Gross Income: {fmt_money_val(income)}

INCOME GUIDELINES (Monthly Gross)
Household of 1: $2,510    Household of 2: $3,407    Household of 3: $4,303
Household of 4: $5,200    Household of 5: $6,097    Household of 6: $6,993
Household of 7: $7,890    Household of 8: $8,787

Limit for household of {hh}: {fmt_money_val(limit)}

SCREENING RESULT
Client income: {fmt_money_val(income)}
Guideline limit: {fmt_money_val(limit)}
Status: {'APPEARS ELIGIBLE' if income <= limit else 'APPEARS INELIGIBLE'} - Full determination required

Notes: Refer for full eligibility determination.
"""
    
    elif template == "financial_assessment":
        return f"""FINANCIAL ASSESSMENT REPORT
{agency} - {program}
Report Date: {fmt_date()}
Case #: {case_num}
Prepared by: {worker}

CLIENT: {name}

HOUSEHOLD DEMOGRAPHICS
Household Size: {hh}

INCOME ANALYSIS
Source                    | Monthly Amount
--------------------------|----------------
Primary employment        | {fmt_money_val(income * 0.6)}
Secondary income          | {fmt_money_val(income * 0.25)}
Other benefits            | {fmt_money_val(income * 0.15)}
--------------------------|----------------
TOTAL MONTHLY GROSS       | {fmt_money_val(income)}

PROGRAM INCOME STANDARD
Monthly gross income limit for household of {hh}: {fmt_money_val(limit)}

COMPARISON
Client total: {fmt_money_val(income)}
Standard:     {fmt_money_val(limit)}
Variance:     {fmt_money_val(income - limit)} ({'under' if income <= limit else 'over'} limit)

ASSESSMENT CONCLUSION
Based on income alone, client appears {'eligible' if income <= limit else 'ineligible'} for {program}.
Final determination pending verification of all reported income and household composition.
"""
    
    elif template == "referral_form":
        return f"""INTERAGENCY REFERRAL FORM
Referring Agency: {agency}
Referred To: {program} Unit
Date: {fmt_date()}
Referral #: {case_num}

CLIENT INFORMATION
Name: {name}
Household Size: {hh}

FINANCIAL SUMMARY (for eligibility screening)
Total Monthly Gross Household Income: {fmt_money_val(income)}

PROGRAM ELIGIBILITY THRESHOLD
Income limit for household of {hh}: {fmt_money_val(limit)}

REFERRAL NOTES
Client referred for {program} assistance. Preliminary income screening indicates
client income of {fmt_money_val(income)} against program limit of {fmt_money_val(limit)} for
household size {hh}. {'Income within guidelines.' if income <= limit else 'Income exceeds guidelines.'}

Please conduct full eligibility determination.
Referring Worker: {worker}
"""
    
    elif template == "budget_review":
        return f"""MONTHLY BUDGET REVIEW - {program}
{agency}
Review Period: {fmt_date()}
Case #: {case_num}
Client: {name}
Worker: {worker}

HOUSEHOLD: {hh} members

INCOME SUMMARY
Gross monthly income (all sources): {fmt_money_val(income)}

ELIGIBILITY BENCHMARK
Program income limit (household of {hh}): {fmt_money_val(limit)}

BUDGET ANALYSIS
Income as % of limit: {(income/limit*100):.1f}%
Monthly surplus/(deficit) vs limit: {fmt_money_val(limit - income)}

REVIEW OUTCOME
[ ] Income within limit - continue eligibility
[ ] Income exceeds limit - review for closure/denial
[ ] Near limit ({abs(income-limit)/limit*100:.1f}% margin) - monitor closely

Supervisor review: _________________________  Date: ___________
"""
    
    elif template == "program_determination":
        return f"""PROGRAM ELIGIBILITY DETERMINATION
{agency}
{program} - Determination Record
Case #: {case_num} | Date: {fmt_date()} | Worker: {worker}

APPLICANT: {name}

FINDINGS OF FACT
1. Household Composition: The applicant's household consists of {hh} individual{'s' if hh != 1 else ''}.
2. Income: Total monthly gross household income is documented at {fmt_money_val(income)}.
3. Applicable Standard: The monthly gross income limit for a household of {hh} under {program}
   is {fmt_money_val(limit)}.

ANALYSIS
The applicant's income of {fmt_money_val(income)} is {'at or below' if income <= limit else 'above'} the
applicable limit of {fmt_money_val(limit)} for a household of {hh}.

DETERMINATION
Based on income eligibility criteria, the applicant is:
[  ] ELIGIBLE - Income within program limits
[  ] INELIGIBLE - Income exceeds program limits

Authorized Signature: _________________________
Date: ___________
"""
    
    elif template == "household_survey":
        return f"""HOUSEHOLD ECONOMIC SURVEY
{agency}
Survey Date: {fmt_date()}
Surveyor: {worker}
Case Reference: {case_num}

RESPONDENT: {name}

HOUSEHOLD ROSTER
Total persons in household: {hh}

EMPLOYMENT & INCOME
Primary earner monthly gross: {fmt_money_val(income * 0.7)}
Additional household income: {fmt_money_val(income * 0.3)}
TOTAL MONTHLY GROSS INCOME: {fmt_money_val(income)}

PROGRAM ELIGIBILITY CHECK
Program: {program}
Income limit for {hh}-person household: {fmt_money_val(limit)}

Surveyor Notes:
Household income reported at {fmt_money_val(income)}. Limit for household size {hh} is {fmt_money_val(limit)}.
Client {'meets' if income <= limit else 'exceeds'} income guideline.

Referred for: {'Full application processing' if income <= limit else 'Alternative resources / Appeal rights explanation'}
"""
    
    return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per task (N=10)")
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    sample_no = 579  # From family file
    
    if per_task != 10:
        print(f"Error: per-task must be 10, got {per_task}", file=sys.stderr)
        sys.exit(1)
    
    # Generate cases
    cases = []
    seen_inputs = set()
    
    for i in range(per_task):
        case = generate_case(seed, i, sample_no)
        
        # Normalize input for uniqueness check
        normalized = ' '.join(case["input"].lower().split())
        if normalized in seen_inputs:
            # This shouldn't happen with our templates, but safeguard
            print(f"Warning: duplicate input detected for case {i}", file=sys.stderr)
        seen_inputs.add(normalized)
        
        cases.append(case)
    
    # Output as JSONL
    for case in cases:
        print(json.dumps(case, ensure_ascii=False))


if __name__ == "__main__":
    main()
