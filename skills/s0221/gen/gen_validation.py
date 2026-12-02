import argparse
import hashlib
import json
import sys
from datetime import date, timedelta
from itertools import cycle

def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    return ap.parse_args()

def hash_bytes(seed: str, n: int) -> bytes:
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()

def pick(data, h, idx):
    return data[(h[idx] << 8 | h[idx+1]) % len(data)]

def pick_cue(h, idx, cues):
    return pick(cues, h, idx)

def make_date(h, idx, base_year=2022, span_years=4):
    day_offset = (h[idx] << 24 | h[idx+1] << 16 | h[idx+2] << 8 | h[idx+3]) % (span_years * 365)
    d = date(base_year, 1, 1) + timedelta(days=day_offset)
    return d.isoformat()

def make_amount(h, idx, min_val=1000, max_val=5000000):
    val = min_val + ((h[idx] << 24 | h[idx+1] << 16 | h[idx+2] << 8 | h[idx+3]) % (max_val - min_val + 1))
    return val

def fmt_amount(val, h, idx):
    style = h[idx] % 5
    if style == 0:
        return f"${val:,}"
    elif style == 1:
        return f"{val:,} dollars"
    elif style == 2:
        return f"USD {val:,}"
    elif style == 3:
        return f"${val:,}.00"
    else:
        return str(val)

def make_audit_id(h, idx):
    year = 2022 + (h[idx] % 5)
    num = (h[idx+1] << 16 | h[idx+2] << 8 | h[idx+3]) % 10000
    return f"AUD-{year}-{num:04d}"

def make_engagement_name(h, idx):
    units = [
        "Revenue Recognition",
        "Procurement Cycle",
        "Payroll Processing",
        "Inventory Management",
        "Fixed Assets",
        "Cash Disbursements",
        "Accounts Receivable",
        "Financial Close",
        "IT General Controls",
        "Vendor Master Data",
        "Expense Reimbursement",
        "Treasury Operations",
        "Tax Provision",
        "Intercompany Reconciliation",
        "Lease Accounting"
    ]
    return pick(units, h, idx)

def build_input(facts, h, row_idx):
    """Build varied input text stating all facts."""
    # Choose a template style
    style = h[row_idx % len(h)] % 8
    
    # Get cue phrases for enums
    control_cues = {
        "design_deficiency": ["design deficiency", "flaw in control design", "inadequately designed"],
        "operating_ineffectiveness": ["operating ineffectiveness", "failure in control operation", "operating defect"],
        "documentation_gap": ["documentation gap", "missing evidence", "lack of documentation"],
        "segregation_of_duties": ["segregation of duties", "incompatible duties", "sod conflict"]
    }
    remediation_cues = {
        "immediate_30_days": ["immediate 30 days", "within 30 days", "30-day corrective window"],
        "standard_60_days": ["standard 60 days", "within 60 days", "60-day corrective window"],
        "extended_90_days": ["extended 90 days", "within 90 days", "90-day corrective window"]
    }
    
    control_cue = pick_cue(h, (row_idx * 7 + 1) % len(h), control_cues[facts["control_deficiency_type"]])
    remediation_cue = pick_cue(h, (row_idx * 7 + 2) % len(h), remediation_cues[facts["remediation_window"]])
    
    rec_amt_str = fmt_amount(facts["recorded_amount"], h, (row_idx * 7 + 3) % len(h))
    aud_amt_str = fmt_amount(facts["audited_amount"], h, (row_idx * 7 + 4) % len(h))
    
    templates = [
        # Style 0: Formal report paragraph
        lambda: (
            f"Audit {facts['audit_id']} covering {facts['engagement_name']} identified a {control_cue} "
            f"finalized on {facts['finding_date']}. The recorded balance of {rec_amt_str} differed from "
            f"the audited amount of {aud_amt_str}. Remediation is required {remediation_cue}."
        ),
        # Style 1: Bullet-style findings
        lambda: (
            f"Finding Summary\n"
            f"Audit ID: {facts['audit_id']}\n"
            f"Engagement: {facts['engagement_name']}\n"
            f"Date: {facts['finding_date']}\n"
            f"Deficiency: {control_cue}\n"
            f"Recorded: {rec_amt_str}\n"
            f"Audited: {aud_amt_str}\n"
            f"Remediation Window: {remediation_cue}"
        ),
        # Style 2: Narrative with different order
        lambda: (
            f"On {facts['finding_date']}, the audit team finalized findings for {facts['engagement_name']} "
            f"(engagement {facts['audit_id']}). A {control_cue} was noted where the recorded amount "
            f"of {rec_amt_str} did not match the verified balance of {aud_amt_str}. Corrective action "
            f"must be completed {remediation_cue}."
        ),
        # Style 3: Tabular description
        lambda: (
            f"Engagement {facts['audit_id']} - {facts['engagement_name']}\n"
            f"Finding Date: {facts['finding_date']} | Deficiency Type: {control_cue}\n"
            f"Recorded Amount: {rec_amt_str} | Audited Amount: {aud_amt_str}\n"
            f"Remediation Timeline: {remediation_cue}"
        ),
        # Style 4: Memo format
        lambda: (
            f"MEMORANDUM\n"
            f"To: Audit File\n"
            f"From: Engagement Team\n"
            f"Re: {facts['audit_id']} - {facts['engagement_name']}\n"
            f"Date: {facts['finding_date']}\n"
            f"\n"
            f"A {control_cue} was identified during testing. The recorded balance of {rec_amt_str} "
            f"varied from the audited amount of {aud_amt_str}. Management must remediate {remediation_cue}."
        ),
        # Style 5: Concise finding statement
        lambda: (
            f"{facts['audit_id']}: {facts['engagement_name']} ({facts['finding_date']}) - {control_cue}. "
            f"Recorded {rec_amt_str} vs audited {aud_amt_str}. Remediation: {remediation_cue}."
        ),
        # Style 6: Detailed observation
        lambda: (
            f"Observation: During the audit of {facts['engagement_name']} ({facts['audit_id']}), "
            f"completed on {facts['finding_date']}, the team noted a {control_cue}. The recorded "
            f"balance of {rec_amt_str} was not supported; the audited amount is {aud_amt_str}. "
            f"Remediation window: {remediation_cue}."
        ),
        # Style 7: Executive summary style
        lambda: (
            f"Executive Summary - Audit Finding\n"
            f"Engagement: {facts['audit_id']} ({facts['engagement_name']})\n"
            f"Finding Date: {facts['finding_date']}\n"
            f"Control Deficiency: {control_cue}\n"
            f"Financial Impact: Recorded {rec_amt_str}; Audited {aud_amt_str}\n"
            f"Required Remediation: {remediation_cue}"
        )
    ]
    
    return templates[style]()

def generate_rows(seed: str, per_task: int):
    rows = []
    
    # Enum values for this task
    control_types = ["design_deficiency", "operating_ineffectiveness", "documentation_gap", "segregation_of_duties"]
    remediation_windows = ["immediate_30_days", "standard_60_days", "extended_90_days"]
    
    # Ensure variety: cycle through enum values
    control_cycle = cycle(control_types)
    remediation_cycle = cycle(remediation_windows)
    
    for i in range(per_task):
        h = hash_bytes(seed, i)
        
        # Deterministic but varied facts
        audit_id = make_audit_id(h, 0)
        engagement_name = make_engagement_name(h, 4)
        finding_date = make_date(h, 8)
        recorded_amount = make_amount(h, 12)
        audited_amount = make_amount(h, 16, min_val=max(0, recorded_amount - 500000), max_val=recorded_amount + 500000)
        
        # Pick enum values ensuring variety
        control_type = next(control_cycle)
        remediation_window = next(remediation_cycle)
        
        facts = {
            "audit_id": audit_id,
            "engagement_name": engagement_name,
            "finding_date": finding_date,
            "recorded_amount": recorded_amount,
            "audited_amount": audited_amount,
            "control_deficiency_type": control_type,
            "remediation_window": remediation_window
        }
        
        input_text = build_input(facts, h, i)
        
        # Generate unique ID
        id_suffix = hashlib.sha256(f"{seed}-{i}".encode()).hexdigest()[:12]
        row_id = f"v-{id_suffix}"
        
        rows.append({
            "id": row_id,
            "sample_no": 221,
            "input": input_text,
            "facts": facts
        })
    
    return rows

def main():
    args = parse_args()
    rows = generate_rows(args.seed, args.per_task)
    
    # Verify uniqueness of inputs (case-insensitive, whitespace-folded)
    seen = set()
    for row in rows:
        normalized = ' '.join(row['input'].lower().split())
        if normalized in seen:
            sys.stderr.write(f"Duplicate input detected: {row['id']}\n")
            sys.exit(1)
        seen.add(normalized)
    
    for row in rows:
        print(json.dumps(row, separators=(',', ':')))

if __name__ == "__main__":
    main()
