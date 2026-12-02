import argparse
import hashlib
import json
import sys
from typing import List, Dict, Any, Tuple


def deterministic_choice(seed: str, n: int, choices: List[Any]) -> Any:
    """Choose from choices deterministically based on seed and n."""
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    idx = int.from_bytes(h[:4], 'big') % len(choices)
    return choices[idx]

def deterministic_int(seed: str, n: int, min_val: int, max_val: int) -> int:
    """Generate deterministic integer in range."""
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    val = int.from_bytes(h[:4], 'big')
    return min_val + (val % (max_val - min_val + 1))

def deterministic_bool(seed: str, n: int) -> bool:
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return (h[0] % 2) == 0

def shuffle_list(seed: str, n: int, lst: List[Any]) -> List[Any]:
    """Deterministically shuffle a list."""
    result = lst[:]
    for i in range(len(result) - 1, 0, -1):
        h = hashlib.sha256(f"{seed}-{n}-{i}".encode()).digest()
        j = int.from_bytes(h[:4], 'big') % (i + 1)
        result[i], result[j] = result[j], result[i]
    return result


def generate_carrier_name(seed: str, n: int) -> str:
    prefixes = ["Northern", "Southern", "Eastern", "Western", "Central", "Pacific", "Atlantic", "Midwest", "Great Lakes", "Gulf Coast"]
    suffixes = ["Railway", "Railroad", "Lines", "Freight", "Transport", "Logistics", "Corridor", "Express", "Connection", "Network"]
    prefix = deterministic_choice(seed, n * 100, prefixes)
    suffix = deterministic_choice(seed, n * 100 + 1, suffixes)
    return f"{prefix} {suffix}"

def generate_program_name(seed: str, n: int) -> str:
    types = ["Operating Rules", "Employee Qualification Guidelines", "Training and Testing Program", "Safety Compliance Manual", "Operating Procedures", "Qualification Standards", "Training Curriculum", "Rules and Instructions"]
    versions = ["2023 Edition", "2024 Revision", "Version 3.1", "Fourth Edition", "Release 2.0", "Annual Update 2024"]
    t = deterministic_choice(seed, n * 100 + 2, types)
    v = deterministic_choice(seed, n * 100 + 3, versions)
    return f"{t} - {v}"

def generate_standard_name(seed: str, n: int) -> str:
    standards = [
        "49 CFR Part 217 - Railroad Operating Rules",
        "49 CFR Part 219 - Control of Alcohol and Drug Use",
        "49 CFR Part 240 - Qualification and Certification of Locomotive Engineers",
        "49 CFR Part 242 - Qualification and Certification of Conductors",
        "49 CFR Part 239 - Passenger Train Emergency Preparedness",
        "FRA Safety Advisory 2023-01",
        "FRA Emergency Order No. 31",
        "49 CFR Part 228 - Hours of Service of Railroad Employees",
        "49 CFR Part 214 - Railroad Workplace Safety",
        "FRA Roadway Worker Protection Rule"
    ]
    return deterministic_choice(seed, n * 100 + 4, standards)

def generate_requirements(seed: str, n: int, standard_name: str) -> List[Dict[str, Any]]:
    """Generate requirements based on the standard."""
    # Define requirement sets for different standards
    req_sets = {
        "49 CFR Part 217 - Railroad Operating Rules": [
            {"id": "217.7", "text": "Each railroad shall adopt and comply with a system of operating rules."},
            {"id": "217.9", "text": "Operating rules shall be written in clear and concise language."},
            {"id": "217.11", "text": "Each employee governed by operating rules shall have a current copy."},
            {"id": "217.13", "text": "Railroads shall provide initial and periodic training on operating rules."},
            {"id": "217.15", "text": "Compliance with operating rules shall be monitored and enforced."}
        ],
        "49 CFR Part 219 - Control of Alcohol and Drug Use": [
            {"id": "219.11", "text": "Each railroad shall have an anti-drug and alcohol misuse prevention program."},
            {"id": "219.101", "text": "Pre-employment drug testing required for all covered employees."},
            {"id": "219.201", "text": "Random testing rate shall be at least 25 percent for drugs and 10 percent for alcohol."},
            {"id": "219.301", "text": "Post-accident testing required for qualifying events."},
            {"id": "219.401", "text": "Reasonable suspicion testing procedures shall be documented."}
        ],
        "49 CFR Part 240 - Qualification and Certification of Locomotive Engineers": [
            {"id": "240.11", "text": "Each railroad shall have a program for qualification and certification of locomotive engineers."},
            {"id": "240.115", "text": "Certification program shall include knowledge and performance testing."},
            {"id": "240.117", "text": "Vision and hearing standards shall be met for certification."},
            {"id": "240.119", "text": "Motor vehicle driving record shall be reviewed."},
            {"id": "240.121", "text": "Recertification required at least once every 36 months."}
        ],
        "49 CFR Part 242 - Qualification and Certification of Conductors": [
            {"id": "242.11", "text": "Each railroad shall have a program for qualification and certification of conductors."},
            {"id": "242.115", "text": "Certification program shall include territory and physical characteristics qualifications."},
            {"id": "242.117", "text": "On-the-job training shall be documented for each trainee."},
            {"id": "242.119", "text": "Written examination on operating rules required."},
            {"id": "242.121", "text": "Recertification required at least once every 36 months."}
        ],
        "49 CFR Part 239 - Passenger Train Emergency Preparedness": [
            {"id": "239.11", "text": "Each passenger railroad shall have an emergency preparedness plan."},
            {"id": "239.51", "text": "Emergency plan shall address evacuation procedures."},
            {"id": "239.71", "text": "Crew members shall receive emergency training annually."},
            {"id": "239.91", "text": "Emergency equipment shall be inspected monthly."},
            {"id": "239.101", "text": "Coordination with emergency responders shall be documented."}
        ],
        "FRA Safety Advisory 2023-01": [
            {"id": "SA-1", "text": "Railroads shall review operating rules for clarity on hand brake requirements."},
            {"id": "SA-2", "text": "Job briefings shall include securement procedures for unattended equipment."},
            {"id": "SA-3", "text": "Mechanical department shall verify hand brake effectiveness."},
            {"id": "SA-4", "text": "Training shall include practical demonstration of securement."}
        ],
        "FRA Emergency Order No. 31": [
            {"id": "EO-1", "text": "Railroads transporting hazardous materials shall conduct route analysis."},
            {"id": "EO-2", "text": "Speed restrictions shall apply in high-threat urban areas."},
            {"id": "EO-3", "text": "Enhanced braking systems required for certain consists."},
            {"id": "EO-4", "text": "Real-time tracking of hazardous materials shipments."}
        ],
        "49 CFR Part 228 - Hours of Service of Railroad Employees": [
            {"id": "228.3", "text": "Maximum on-duty period shall not exceed 12 hours."},
            {"id": "228.5", "text": "Minimum off-duty period shall be 10 hours."},
            {"id": "228.7", "text": "Records of duty status shall be maintained for 6 months."},
            {"id": "228.9", "text": "Fatigue mitigation plan required for schedules exceeding thresholds."}
        ],
        "49 CFR Part 214 - Railroad Workplace Safety": [
            {"id": "214.1", "text": "Railroads shall adopt a roadway worker protection program."},
            {"id": "214.7", "text": "On-track safety procedures shall be documented."},
            {"id": "214.33", "text": "Job briefings required before on-track work begins."},
            {"id": "214.51", "text": "Watchman/lookout requirements shall be specified."}
        ],
        "FRA Roadway Worker Protection Rule": [
            {"id": "RWP-1", "text": "Each railroad shall have a written roadway worker protection program."},
            {"id": "RWP-2", "text": "Training program shall cover all on-track safety procedures."},
            {"id": "RWP-3", "text": "Qualification required for roadway workers and watchmen."},
            {"id": "RWP-4", "text": "Annual refresher training required for all roadway workers."}
        ]
    }
    
    base_reqs = req_sets.get(standard_name, req_sets["49 CFR Part 217 - Railroad Operating Rules"])
    
    # Determine number of requirements (3-5)
    num_reqs = deterministic_int(seed, n * 100 + 5, 3, min(5, len(base_reqs)))
    selected = base_reqs[:num_reqs]
    
    # Generate program status and text for each requirement
    statuses = ["addressed", "partially_addressed", "not_addressed"]
    cues = {
        "addressed": ["fully addressed", "meets requirement", "complies", "included"],
        "partially_addressed": ["partially addressed", "partly covered", "incomplete"],
        "not_addressed": ["not addressed", "missing", "absent", "not included"]
    }
    
    requirements = []
    for i, req in enumerate(selected):
        # Ensure variety: at least 2 different statuses across the 10 cases
        # Use seed to deterministically assign but ensure coverage
        status_idx = deterministic_int(seed, n * 1000 + i * 10 + 6, 0, 2)
        status = statuses[status_idx]
        cue = deterministic_choice(seed, n * 1000 + i * 10 + 7, cues[status])
        
        # Generate program text based on status
        if status == "addressed":
            texts = [
                f"Section {chr(65+i)}.1 of the program {cue} this requirement by specifying "
                f"that {req['text'].lower().replace('shall', '').replace('required', 'is required')}.",
                f"The manual {cue} the standard through paragraph {i+1}.{deterministic_int(seed, n+i, 1, 9)} "
                f"which states the requirement is met.",
                f"Compliance is {cue} in Chapter {i+1}, Section {deterministic_int(seed, n+i+1, 1, 5)}."
            ]
            program_text = deterministic_choice(seed, n * 1000 + i * 10 + 8, texts)
        elif status == "partially_addressed":
            texts = [
                f"Section {chr(65+i)}.2 {cue} this requirement; it covers "
                f"initial training but not periodic refresher.",
                f"The program {cue} the standard - paragraph {i+1}.{deterministic_int(seed, n+i, 1, 9)} "
                f"addresses qualification but not certification tracking.",
                f"Only partly {cue} in Chapter {i+1}; monitoring procedures are incomplete."
            ]
            program_text = deterministic_choice(seed, n * 1000 + i * 10 + 9, texts)
        else:  # not_addressed
            texts = [
                f"The requirement is {cue} from the program document.",
                f"No provision {cue} in the current edition.",
                f"Gap analysis shows this element is {cue}."
            ]
            program_text = deterministic_choice(seed, n * 1000 + i * 10 + 10, texts)
        
        requirements.append({
            "requirement_id": req["id"],
            "requirement_text": req["text"],
            "program_status": status,
            "program_text": program_text
        })
    
    return requirements

def generate_document(seed: str, n: int, carrier_name: str, program_name: str, 
                       standard_name: str, requirements: List[Dict[str, Any]]) -> str:
    """Generate a realistic compliance review document."""
    doc_types = [
        "COMPLIANCE REVIEW CHECKLIST",
        "SAFETY AUDIT REPORT",
        "REGULATORY COMPLIANCE ASSESSMENT",
        "PROGRAM EVALUATION FORM",
        "GAP ANALYSIS REPORT",
        "INSPECTION FINDINGS SUMMARY",
        "QUALIFICATION PROGRAM REVIEW",
        "OPERATING RULES COMPLIANCE MATRIX"
    ]
    doc_type = deterministic_choice(seed, n * 100 + 11, doc_types)
    
    review_dates = ["January 15, 2024", "February 28, 2024", "March 10, 2024", "April 5, 2024",
                    "May 20, 2024", "June 12, 2024", "July 8, 2024", "August 22, 2024",
                    "September 14, 2024", "October 30, 2024"]
    review_date = deterministic_choice(seed, n * 100 + 12, review_dates)
    
    reviewers = ["J. Martinez, FRA Inspector", "K. Thompson, Safety Auditor", "L. Chen, Compliance Officer",
                 "M. Rodriguez, Regional Inspector", "N. Patel, Senior Auditor", "P. Williams, Safety Specialist"]
    reviewer = deterministic_choice(seed, n * 100 + 13, reviewers)
    
    # Build document
    lines = []
    lines.append(f"{doc_type}")
    lines.append(f"Carrier: {carrier_name}")
    lines.append(f"Program Under Review: {program_name}")
    lines.append(f"Standard Referenced: {standard_name}")
    lines.append(f"Review Date: {review_date}")
    lines.append(f"Reviewer: {reviewer}")
    lines.append("")
    lines.append("=" * 60)
    lines.append("DETAILED REQUIREMENT-BY-REQUIREMENT ANALYSIS")
    lines.append("=" * 60)
    lines.append("")
    
    for i, req in enumerate(requirements):
        lines.append(f"Requirement {req['requirement_id']}: {req['requirement_text']}")
        lines.append(f"  Carrier Program Status: {req['program_text']}")
        lines.append("")
    
    # Add summary section
    lines.append("=" * 60)
    lines.append("SUMMARY OF FINDINGS")
    lines.append("=" * 60)
    lines.append("")
    
    addressed = sum(1 for r in requirements if r['program_status'] == 'addressed')
    partial = sum(1 for r in requirements if r['program_status'] == 'partially_addressed')
    not_addr = sum(1 for r in requirements if r['program_status'] == 'not_addressed')
    
    lines.append(f"Total Requirements Reviewed: {len(requirements)}")
    lines.append(f"  Fully Addressed: {addressed}")
    lines.append(f"  Partially Addressed: {partial}")
    lines.append(f"  Not Addressed: {not_addr}")
    lines.append("")
    
    # Add recommendation
    if not_addr > 0:
        lines.append("RECOMMENDATION: Program requires revision to address missing elements.")
    elif partial > 0:
        lines.append("RECOMMENDATION: Program should be enhanced to fully address all requirements.")
    else:
        lines.append("RECOMMENDATION: Program meets all reviewed requirements.")
    
    return "\n".join(lines)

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
    
    sample_no = 1485
    
    for i in range(per_task):
        # Generate unique ID
        case_id = f"v-{sample_no}-{i:02d}"
        
        # Generate components
        carrier_name = generate_carrier_name(seed, i)
        program_name = generate_program_name(seed, i)
        standard_name = generate_standard_name(seed, i)
        requirements = generate_requirements(seed, i, standard_name)
        
        # Generate document
        input_doc = generate_document(seed, i, carrier_name, program_name, standard_name, requirements)
        
        # Build facts
        facts = {
            "carrier_name": carrier_name,
            "program_name": program_name,
            "standard_name": standard_name,
            "requirements": requirements
        }
        
        # Output JSON line
        row = {
            "id": case_id,
            "sample_no": sample_no,
            "input": input_doc,
            "facts": facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
