import argparse
import hashlib
import json
import sys
from datetime import date, timedelta
from typing import Any, Dict, List


def derive_bytes(seed: str, n: int, idx: int) -> bytes:
    """Derive deterministic bytes from seed, case number, and index."""
    return hashlib.sha256(f"{seed}-{n}-{idx}".encode()).digest()


def derive_int(data: bytes, lo: int, hi: int) -> int:
    """Derive an integer in [lo, hi] from bytes."""
    val = int.from_bytes(data[:4], 'big')
    return lo + (val % (hi - lo + 1))


def derive_choice(data: bytes, choices: List[Any]) -> Any:
    """Derive a choice from a list."""
    val = int.from_bytes(data[:4], 'big')
    return choices[val % len(choices)]


def derive_bool(data: bytes, p: float = 0.5) -> bool:
    """Derive a boolean with probability p."""
    val = int.from_bytes(data[:4], 'big') / 0x100000000
    return val < p


def fmt_date(d: date) -> str:
    return d.isoformat()


def fmt_percent(n: float) -> str:
    """Format a percent value as 'N%' or 'N percent' randomly."""
    # This will be decided per-case using derived randomness
    pass


def generate_packet(case_num: int, seed: str) -> Dict[str, Any]:
    """Generate one validation case."""
    # Base seed for this case
    base = derive_bytes(seed, 315, case_num)
    
    # Project name variations
    project_adjectives = [
        "Aurora", "Meridian", "Nexus", "Apex", "Horizon", "Vertex",
        "Zenith", "Polaris", "Catalyst", "Vector", "Summit", "Beacon"
    ]
    project_nouns = [
        "Platform", "Framework", "System", "Portal", "Gateway", "Engine",
        "Suite", "Module", "Service", "Interface", "Pipeline", "Hub"
    ]
    proj_adj = derive_choice(derive_bytes(seed, 315, case_num * 100 + 1), project_adjectives)
    proj_noun = derive_choice(derive_bytes(seed, 315, case_num * 100 + 2), project_nouns)
    project_name = f"{proj_adj} {proj_noun}"
    
    # Submission date: within a reasonable range
    base_date = date(2024, 1, 15)
    day_offset = derive_int(derive_bytes(seed, 315, case_num * 100 + 3), 0, 180)
    submission_date = base_date + timedelta(days=day_offset)
    
    # Quality standards
    min_pass_rate = derive_int(derive_bytes(seed, 315, case_num * 100 + 4), 80, 98)
    max_major_defects = derive_int(derive_bytes(seed, 315, case_num * 100 + 5), 0, 5)
    
    # Number of deliverables: 2 to 5
    num_deliverables = derive_int(derive_bytes(seed, 315, case_num * 100 + 6), 2, 5)
    
    deliverable_names = [
        "User Authentication Module",
        "Payment Processing Service",
        "Reporting Dashboard",
        "API Gateway",
        "Data Migration Tool",
        "Notification Engine",
        "Search Indexer",
        "Cache Layer",
        "Audit Logger",
        "Configuration Manager",
        "Batch Processor",
        "Real-time Sync Service",
        "Export Utility",
        "Import Validator",
        "Workflow Orchestrator"
    ]
    
    signoff_values = ["signed", "pending", "rejected"]
    signoff_cues = {
        "signed": ["Signed off", "signed off"],
        "pending": ["Sign-off pending", "sign-off pending"],
        "rejected": ["Sign-off rejected", "sign-off rejected"]
    }
    
    deliverables = []
    used_names = set()
    
    for i in range(num_deliverables):
        d_base = derive_bytes(seed, 315, case_num * 1000 + i)
        
        # Pick unique name
        available = [n for n in deliverable_names if n not in used_names]
        if not available:
            name = f"Deliverable {i+1}"
        else:
            name = derive_choice(d_base, available)
            used_names.add(name)
        
        # Due date: around submission date
        due_offset = derive_int(derive_bytes(seed, 315, case_num * 1000 + i + 100), -30, 30)
        due_date = submission_date + timedelta(days=due_offset)
        
        # Defects
        critical_open = derive_int(derive_bytes(seed, 315, case_num * 1000 + i + 200), 0, 3)
        major_open = derive_int(derive_bytes(seed, 315, case_num * 1000 + i + 300), 0, 5)
        
        # Tests
        tests_total = derive_int(derive_bytes(seed, 315, case_num * 1000 + i + 400), 10, 200)
        # Pass rate varies around the min_pass_rate
        pass_rate_target = derive_int(derive_bytes(seed, 315, case_num * 1000 + i + 500), min_pass_rate - 10, 100)
        pass_rate_target = max(0, min(100, pass_rate_target))
        tests_passed = int(tests_total * pass_rate_target / 100)
        
        # Signoff
        signoff = derive_choice(derive_bytes(seed, 315, case_num * 1000 + i + 600), signoff_values)
        
        deliverables.append({
            "name": name,
            "due_date": fmt_date(due_date),
            "critical_open": critical_open,
            "major_open": major_open,
            "tests_passed": tests_passed,
            "tests_total": tests_total,
            "signoff": signoff
        })
    
    # Build facts dict
    facts = {
        "project_name": project_name,
        "submission_date": fmt_date(submission_date),
        "min_pass_rate_percent": float(min_pass_rate),
        "max_major_defects": max_major_defects,
        "deliverables": deliverables
    }
    
    # Now generate the input document text
    # We'll create a realistic submission packet format
    input_text = generate_input_document(facts, case_num, seed)
    
    # Generate unique ID
    id_suffix = hashlib.sha256(f"{seed}-315-{case_num}".encode()).hexdigest()[:8]
    case_id = f"v-t315-{id_suffix}"
    
    return {
        "id": case_id,
        "sample_no": 315,
        "input": input_text,
        "facts": facts
    }


def generate_input_document(facts: Dict[str, Any], case_num: int, seed: str) -> str:
    """Generate a realistic deliverable submission packet document."""
    # Use derived randomness for formatting choices
    fmt_seed = derive_bytes(seed, 315, case_num * 100 + 999)
    
    # Document style variations
    styles = ["formal", "technical", "executive", "checklist"]
    style = derive_choice(fmt_seed, styles)
    
    # Percent format choice
    use_percent_sign = derive_bool(derive_bytes(seed, 315, case_num * 100 + 998), 0.6)
    
    lines = []
    
    if style == "formal":
        lines.append("=" * 60)
        lines.append(f"PROJECT DELIVERABLE SUBMISSION PACKET")
        lines.append("=" * 60)
        lines.append(f"")
        lines.append(f"Project: {facts['project_name']}")
        lines.append(f"Submission Date: {facts['submission_date']}")
        lines.append(f"")
        lines.append(f"QUALITY STANDARDS")
        lines.append(f"-" * 20)
        if use_percent_sign:
            lines.append(f"Minimum Test Pass Rate: {int(facts['min_pass_rate_percent'])}%")
        else:
            lines.append(f"Minimum Test Pass Rate: {int(facts['min_pass_rate_percent'])} percent")
        lines.append(f"Maximum Open Major Defects: {facts['max_major_defects']}")
        lines.append(f"")
        lines.append(f"DELIVERABLE REGISTER")
        lines.append(f"-" * 20)
        lines.append(f"")
        
        for idx, d in enumerate(facts['deliverables'], 1):
            lines.append(f"{idx}. {d['name']}")
            lines.append(f"   Contract Due Date: {d['due_date']}")
            lines.append(f"   Open Critical Defects: {d['critical_open']}")
            lines.append(f"   Open Major Defects: {d['major_open']}")
            lines.append(f"   Test Results: {d['tests_passed']} of {d['tests_total']} passed")
            # Use the cue phrase for signoff
            cues = {
                "signed": ["Signed off", "signed off"],
                "pending": ["Sign-off pending", "sign-off pending"],
                "rejected": ["Sign-off rejected", "sign-off rejected"]
            }[d['signoff']]
            cue = derive_choice(derive_bytes(seed, 315, case_num * 10000 + idx), cues)
            lines.append(f"   Sponsor Sign-off: {cue}")
            lines.append(f"")
    
    elif style == "technical":
        lines.append(f"# Submission Packet: {facts['project_name']}")
        lines.append(f"# Date: {facts['submission_date']}")
        lines.append(f"")
        lines.append(f"## Quality Gates")
        if use_percent_sign:
            lines.append(f"- Pass Rate Threshold: {int(facts['min_pass_rate_percent'])}%")
        else:
            lines.append(f"- Pass Rate Threshold: {int(facts['min_pass_rate_percent'])} percent")
        lines.append(f"- Max Major Defects: {facts['max_major_defects']}")
        lines.append(f"")
        lines.append(f"## Deliverables")
        lines.append(f"")
        
        for idx, d in enumerate(facts['deliverables'], 1):
            lines.append(f"### {d['name']}")
            lines.append(f"- Due: {d['due_date']}")
            lines.append(f"- Critical Open: {d['critical_open']}")
            lines.append(f"- Major Open: {d['major_open']}")
            lines.append(f"- Tests: {d['tests_passed']}/{d['tests_total']}")
            cues = {
                "signed": ["Signed off", "signed off"],
                "pending": ["Sign-off pending", "sign-off pending"],
                "rejected": ["Sign-off rejected", "sign-off rejected"]
            }[d['signoff']]
            cue = derive_choice(derive_bytes(seed, 315, case_num * 10000 + idx), cues)
            lines.append(f"- Sign-off: {cue}")
            lines.append(f"")
    
    elif style == "executive":
        lines.append(f"EXECUTIVE SUMMARY - DELIVERABLE SUBMISSION")
        lines.append(f"Project: {facts['project_name']} | Submission: {facts['submission_date']}")
        lines.append(f"")
        lines.append(f"Quality Requirements:")
        if use_percent_sign:
            lines.append(f"  * Test pass rate ≥ {int(facts['min_pass_rate_percent'])}%")
        else:
            lines.append(f"  * Test pass rate ≥ {int(facts['min_pass_rate_percent'])} percent")
        lines.append(f"  * Open major defects ≤ {facts['max_major_defects']}")
        lines.append(f"")
        lines.append(f"Deliverable Status:")
        lines.append(f"")
        
        for idx, d in enumerate(facts['deliverables'], 1):
            cues = {
                "signed": ["Signed off", "signed off"],
                "pending": ["Sign-off pending", "sign-off pending"],
                "rejected": ["Sign-off rejected", "sign-off rejected"]
            }[d['signoff']]
            cue = derive_choice(derive_bytes(seed, 315, case_num * 10000 + idx), cues)
            lines.append(f"  {d['name']} (Due: {d['due_date']})")
            lines.append(f"    Defects: {d['critical_open']} critical, {d['major_open']} major open")
            lines.append(f"    Test Pass: {d['tests_passed']}/{d['tests_total']}")
            lines.append(f"    Status: {cue}")
            lines.append(f"")
    
    else:  # checklist
        lines.append(f"DELIVERABLE SUBMISSION CHECKLIST")
        lines.append(f"Project: {facts['project_name']}")
        lines.append(f"Submission Date: {facts['submission_date']}")
        lines.append(f"")
        lines.append(f"QUALITY CRITERIA")
        lines.append(f"[ ] Test Pass Rate ≥ {int(facts['min_pass_rate_percent'])}%" if use_percent_sign else f"[ ] Test Pass Rate ≥ {int(facts['min_pass_rate_percent'])} percent")
        lines.append(f"[ ] Open Major Defects ≤ {facts['max_major_defects']}")
        lines.append(f"")
        lines.append(f"DELIVERABLES")
        lines.append(f"")
        
        for idx, d in enumerate(facts['deliverables'], 1):
            cues = {
                "signed": ["Signed off", "signed off"],
                "pending": ["Sign-off pending", "sign-off pending"],
                "rejected": ["Sign-off rejected", "sign-off rejected"]
            }[d['signoff']]
            cue = derive_choice(derive_bytes(seed, 315, case_num * 10000 + idx), cues)
            lines.append(f"{idx}. {d['name']}")
            lines.append(f"   Due: {d['due_date']} | Critical: {d['critical_open']} | Major: {d['major_open']}")
            lines.append(f"   Tests: {d['tests_passed']}/{d['tests_total']} | Sign-off: {cue}")
            lines.append(f"")
    
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per task")
    args = parser.parse_args()
    
    if args.per_task != 10:
        print(f"Error: --per-task must be 10", file=sys.stderr)
        sys.exit(1)
    
    seed = args.seed
    per_task = args.per_task
    
    # Generate cases for sample_no 315
    for i in range(per_task):
        case = generate_packet(i, seed)
        print(json.dumps(case, separators=(',', ':')))

if __name__ == "__main__":
    main()
