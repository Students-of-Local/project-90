import argparse
import hashlib
import json
import sys
from typing import Dict, Any, List


def derive_seed(base_seed: str, index: int) -> bytes:
    """Derive a deterministic seed for a given row index."""
    return hashlib.sha256(f"{base_seed}-{index}".encode()).digest()

def choice(seed_bytes: bytes, options: List[Any], idx: int = 0) -> Any:
    """Pick an option deterministically from seed bytes."""
    h = hashlib.sha256(seed_bytes + bytes([idx])).digest()
    return options[int.from_bytes(h[:4], 'big') % len(options)]

def uniform_int(seed_bytes: bytes, lo: int, hi: int, idx: int = 0) -> int:
    """Uniform integer in [lo, hi] inclusive."""
    h = hashlib.sha256(seed_bytes + bytes([idx])).digest()
    return lo + (int.from_bytes(h[:4], 'big') % (hi - lo + 1))

def uniform_float(seed_bytes: bytes, lo: float, hi: float, idx: int = 0) -> float:
    """Uniform float in [lo, hi]."""
    h = hashlib.sha256(seed_bytes + bytes([idx])).digest()
    return lo + (int.from_bytes(h[:4], 'big') / 0xFFFFFFFF) * (hi - lo)

def format_percent(val: float) -> str:
    """Format a percent value as 'N%' or 'N percent' randomly."""
    # Will be decided per usage
    pass


def generate_segment_name(seed_bytes: bytes, idx: int) -> str:
    """Generate a realistic network segment name."""
    prefixes = [
        "Building", "Floor", "Wing", "Data Center", "Campus", "Branch",
        "Core", "Distribution", "Access", "Edge", "Aggregation", "Backbone"
    ]
    suffixes = [
        "Switch Block", "VLAN Group", "Link Bundle", "Port Channel",
        "Uplink Set", "Fabric Domain", "Pod", "Zone", "Cluster", "Ring"
    ]
    identifiers = [
        "A", "B", "C", "D", "E", "North", "South", "East", "West",
        "Primary", "Secondary", "Tertiary", "1", "2", "3", "4", "5"
    ]
    
    style = choice(seed_bytes, [0, 1, 2, 3], idx)
    if style == 0:
        return f"{choice(seed_bytes, prefixes, idx)} {choice(seed_bytes, identifiers, idx+1)} {choice(seed_bytes, suffixes, idx+2)}"
    elif style == 1:
        return f"{choice(seed_bytes, prefixes, idx)}-{choice(seed_bytes, identifiers, idx+1)}-{choice(seed_bytes, suffixes, idx+2)}"
    elif style == 2:
        return f"{choice(seed_bytes, prefixes, idx)} {choice(seed_bytes, identifiers, idx+1)} ({choice(seed_bytes, suffixes, idx+2)})"
    else:
        return f"{choice(seed_bytes, identifiers, idx)}-{choice(seed_bytes, prefixes, idx+1)}-{choice(seed_bytes, suffixes, idx+2)}"


def generate_document_template(seed_bytes: bytes, idx: int) -> Dict[str, Any]:
    """Select a document template style."""
    templates = [
        "capacity_planning_report",
        "network_assessment_memo",
        "upgrade_proposal",
        "utilization_analysis",
        "design_review_record",
        "bandwidth_forecast",
        "infrastructure_audit",
        "scaling_recommendation",
        "performance_baseline",
        "change_request_form"
    ]
    return choice(seed_bytes, templates, idx)


def build_input_doc(template: str, facts: Dict[str, Any], seed_bytes: bytes, idx: int) -> str:
    """Build a realistic input document from template and facts."""
    segment = facts["segment"]
    current = facts["current_capacity_units"]
    demand = facts["demand_units"]
    target_util = facts["target_utilization_percent"]
    growth = facts["growth_headroom_percent"]
    
    # Vary wording for key terms
    util_terms = ["target utilization", "maximum utilization", "utilization ceiling", "utilization target", "max utilization threshold"]
    growth_terms = ["growth headroom", "growth reserve", "expansion buffer", "future growth margin", "capacity headroom"]
    capacity_terms = ["capacity units", "ports", "links", "hosts", "connection slots", "bandwidth units"]
    current_terms = ["current capacity", "existing capacity", "provisioned capacity", "installed capacity", "present capacity"]
    demand_terms = ["peak demand", "measured demand", "observed peak", "traffic peak", "load peak"]
    
    util_term = choice(seed_bytes, util_terms, idx)
    growth_term = choice(seed_bytes, growth_terms, idx+1)
    capacity_term = choice(seed_bytes, capacity_terms, idx+2)
    current_term = choice(seed_bytes, current_terms, idx+3)
    demand_term = choice(seed_bytes, demand_terms, idx+4)
    
    # Format percentages
    util_fmt = f"{target_util:g}%" if choice(seed_bytes, [True, False], idx+5) else f"{target_util:g} percent"
    growth_fmt = f"{growth:g}%" if choice(seed_bytes, [True, False], idx+6) else f"{growth:g} percent"
    
    lines = []
    
    if template == "capacity_planning_report":
        lines.append(f"NETWORK CAPACITY PLANNING REPORT")
        lines.append(f"Segment: {segment}")
        lines.append(f"Date: {2024 + (idx % 2)}-{1 + (idx % 12):02d}-{1 + (idx % 28):02d}")
        lines.append(f"")
        lines.append(f"1. {current_term.title()}: {current} {capacity_term}")
        lines.append(f"2. {demand_term.title()}: {demand} {capacity_term}")
        lines.append(f"3. {util_term.title()}: {util_fmt}")
        lines.append(f"4. {growth_term.title()}: {growth_fmt}")
        lines.append(f"")
        lines.append(f"Analysis: Segment {segment} currently provisions {current} {capacity_term} against a {demand_term} of {demand}.")
        lines.append(f"With a {util_term} of {util_fmt} and {growth_term} of {growth_fmt}, sizing adjustment may be required.")
    
    elif template == "network_assessment_memo":
        lines.append(f"MEMORANDUM")
        lines.append(f"To: Network Architecture Team")
        lines.append(f"From: Senior Network Architect")
        lines.append(f"Subject: Capacity Assessment - {segment}")
        lines.append(f"")
        lines.append(f"Current {capacity_term}: {current}")
        lines.append(f"{demand_term.capitalize()}: {demand} {capacity_term}")
        lines.append(f"{util_term.capitalize()}: {util_fmt}")
        lines.append(f"{growth_term.capitalize()}: {growth_fmt}")
        lines.append(f"")
        lines.append(f"Please review the above metrics for {segment} and recommend any capacity adjustments.")
    
    elif template == "upgrade_proposal":
        lines.append(f"PROPOSAL: Network Capacity Upgrade")
        lines.append(f"Segment Identifier: {segment}")
        lines.append(f"")
        lines.append(f"Existing {capacity_term}: {current}")
        lines.append(f"Peak {demand_term}: {demand} {capacity_term}")
        lines.append(f"Target Utilization Threshold: {util_fmt}")
        lines.append(f"Growth Reserve: {growth_fmt}")
        lines.append(f"")
        lines.append(f"Justification: The {segment} segment shows {demand} {capacity_term} of peak usage against {current} provisioned.")
        lines.append(f"Applying {util_fmt} {util_term} with {growth_fmt} {growth_term} drives the sizing calculation.")
    
    elif template == "utilization_analysis":
        lines.append(f"UTILIZATION ANALYSIS WORKSHEET")
        lines.append(f"Segment: {segment}")
        lines.append(f"Report Period: Q{1 + (idx % 4)} 202{4 + (idx % 2)}")
        lines.append(f"")
        lines.append(f"| Metric | Value |")
        lines.append(f"|--------|-------|")
        lines.append(f"| Provisioned {capacity_term} | {current} |")
        lines.append(f"| Peak {demand_term} | {demand} |")
        lines.append(f"| {util_term.capitalize()} | {util_fmt} |")
        lines.append(f"| {growth_term.capitalize()} | {growth_fmt} |")
        lines.append(f"")
        lines.append(f"Notes: Review {segment} for potential resize based on utilization policy.")
    
    elif template == "design_review_record":
        lines.append(f"DESIGN REVIEW RECORD")
        lines.append(f"Review ID: DR-{20240000 + idx}")
        lines.append(f"Component: {segment}")
        lines.append(f"Reviewer: Architect-{choice(seed_bytes, ['Alpha','Beta','Gamma','Delta','Epsilon'], idx)}")
        lines.append(f"")
        lines.append(f"Design Parameters:")
        lines.append(f"  - {current_term.capitalize()} ({capacity_term}): {current}")
        lines.append(f"  - {demand_term.capitalize()} ({capacity_term}): {demand}")
        lines.append(f"  - {util_term.capitalize()}: {util_fmt}")
        lines.append(f"  - {growth_term.capitalize()}: {growth_fmt}")
        lines.append(f"")
        lines.append(f"Action Required: Validate capacity sizing for {segment} against current demand profile.")
    
    elif template == "bandwidth_forecast":
        lines.append(f"BANDWIDTH FORECAST & SIZING")
        lines.append(f"Forecast ID: BF-{segment.replace(' ', '-').upper()}")
        lines.append(f"")
        lines.append(f"Segment: {segment}")
        lines.append(f"Baseline {current_term}: {current} {capacity_term}")
        lines.append(f"Forecasted Peak {demand_term}: {demand} {capacity_term}")
        lines.append(f"Policy - Max Utilization: {util_fmt}")
        lines.append(f"Policy - Growth Margin: {growth_fmt}")
        lines.append(f"")
        lines.append(f"Recommendation: Evaluate {segment} capacity against forecast using stated policy parameters.")
    
    elif template == "infrastructure_audit":
        lines.append(f"INFRASTRUCTURE AUDIT FINDINGS")
        lines.append(f"Audit Scope: {segment}")
        lines.append(f"Audit Date: 202{4 + (idx % 2)}-{1 + (idx % 12):02d}-{1 + (idx % 28):02d}")
        lines.append(f"")
        lines.append(f"Finding: Capacity Provisioning Review")
        lines.append(f"  Current Provision: {current} {capacity_term}")
        lines.append(f"  Observed Peak: {demand} {capacity_term}")
        lines.append(f"  Policy Utilization Limit: {util_fmt}")
        lines.append(f"  Policy Growth Buffer: {growth_fmt}")
        lines.append(f"")
        lines.append(f"Auditor Note: Verify if {segment} sizing aligns with policy given observed demand.")
    
    elif template == "scaling_recommendation":
        lines.append(f"SCALING RECOMMENDATION")
        lines.append(f"For: {segment}")
        lines.append(f"")
        lines.append(f"Inputs:")
        lines.append(f"  Installed {capacity_term}: {current}")
        lines.append(f"  Peak Load: {demand} {capacity_term}")
        lines.append(f"  Utilization Cap: {util_fmt}")
        lines.append(f"  Growth Allowance: {growth_fmt}")
        lines.append(f"")
        lines.append(f"Compute required capacity for {segment} using the above parameters.")
    
    elif template == "performance_baseline":
        lines.append(f"PERFORMANCE BASELINE RECORD")
        lines.append(f"Segment: {segment}")
        lines.append(f"Baseline ID: PB-{1000 + idx}")
        lines.append(f"")
        lines.append(f"Capacity Baseline: {current} {capacity_term}")
        lines.append(f"Demand Baseline: {demand} {capacity_term}")
        lines.append(f"Utilization Target: {util_fmt}")
        lines.append(f"Headroom Target: {growth_fmt}")
        lines.append(f"")
        lines.append(f"This baseline establishes the reference point for {segment} capacity planning.")
    
    elif template == "change_request_form":
        lines.append(f"CHANGE REQUEST FORM")
        lines.append(f"CR Number: CR-{202400000 + idx}")
        lines.append(f"Title: Capacity Adjustment for {segment}")
        lines.append(f"Type: Capacity Planning / Resize")
        lines.append(f"")
        lines.append(f"Current State:")
        lines.append(f"  {current_term.capitalize()}: {current} {capacity_term}")
        lines.append(f"  {demand_term.capitalize()}: {demand} {capacity_term}")
        lines.append(f"")
        lines.append(f"Policy Constraints:")
        lines.append(f"  {util_term.capitalize()}: {util_fmt}")
        lines.append(f"  {growth_term.capitalize()}: {growth_fmt}")
        lines.append(f"")
        lines.append(f"Requested Action: Review and adjust {segment} sizing per policy.")
    
    else:
        # Fallback
        lines.append(f"Segment: {segment}")
        lines.append(f"Current Capacity: {current}")
        lines.append(f"Demand: {demand}")
        lines.append(f"Target Utilization: {util_fmt}")
        lines.append(f"Growth Headroom: {growth_fmt}")
    
    return "\n".join(lines)


def generate_facts(seed_bytes: bytes, idx: int) -> Dict[str, Any]:
    """Generate a set of facts for one validation case."""
    segment = generate_segment_name(seed_bytes, idx)
    
    # Generate realistic ranges
    # Current capacity: 24 to 1000
    current_capacity = uniform_int(seed_bytes, 24, 1000, idx)
    
    # Demand: can be less than, equal to, or greater than current
    # Let's make it varied: 0.2x to 1.5x of current
    demand_ratio = uniform_float(seed_bytes, 0.2, 1.5, idx+10)
    demand = max(1, int(round(current_capacity * demand_ratio)))
    
    # Target utilization: 50%, 60%, 65%, 70%, 75%, 80%, 85%
    util_options = [50.0, 60.0, 65.0, 70.0, 75.0, 80.0, 85.0]
    target_util = choice(seed_bytes, util_options, idx+20)
    
    # Growth headroom: 0%, 5%, 10%, 15%, 20%, 25%
    growth_options = [0.0, 5.0, 10.0, 15.0, 20.0, 25.0]
    growth = choice(seed_bytes, growth_options, idx+30)
    
    return {
        "segment": segment,
        "current_capacity_units": current_capacity,
        "demand_units": demand,
        "target_utilization_percent": target_util,
        "growth_headroom_percent": growth
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    if args.per_task != 10:
        print(f"Error: per-task must be 10", file=sys.stderr)
        sys.exit(1)
    
    seed = args.seed
    per_task = args.per_task
    
    for i in range(per_task):
        row_seed = derive_seed(seed, i)
        facts = generate_facts(row_seed, i)
        template = generate_document_template(row_seed, i)
        input_doc = build_input_doc(template, facts, row_seed, i)
        
        # Ensure uniqueness of input (after lowercasing and folding whitespace)
        # This is handled by the deterministic generation with different seeds
        
        row = {
            "id": f"v-{seed[:8]}-{i:02d}",
            "sample_no": 333,
            "input": input_doc,
            "facts": facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
