#!/usr/bin/env python3
"""
Validation case generator for Financial Examiners task family.
Generates blind data based on hash seed to ensure determinism.
"""

import argparse
import hashlib
import json
import math
import string
import datetime
import decimal
import itertools
import collections
import sys

def generate_case(seed: str, n: int):
    """Generates one validation case based on seed index and task n."""
    # Hash generation based on prompt requirements
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    
    # Helper to get deterministic integers from hash bytes
    def get_int(start: int, count: int, min_val: int = 1, max_val: int = 10000000):
        slice_bytes = h[start:start + count]
        val = int.from_bytes(slice_bytes, byteorder='big', signed=False)
        # Rescale to range
        return (val % (max_val - min_val)) + min_val

    def get_rand_item(arr, start_idx):
        return arr[start_idx % len(arr)]
    
    # Constants for datasets
    prefixes = ["Green Valley", "Northstar", "Sunrise", "Metro Trust", "Blue Ridge", "Pacific River", "Urban Community", "First National", "Summit Savings", "Emerald State"]
    suffixes = ["Bankers Co-Op", "Financial Group", "Trust Co.", "Securities Inc.", "Capital Alliance", "Savings and Loan"]
    asset_labels = ["Cash and Equivalents", "Accounts Receivable", "Investments - Available for Sale", "Allowance for Loan Losses", "Loans Receivable", "Premises and Fixed Assets", "Other Operating Assets", "Accrued Interest Receivable"]
    liab_labels = ["Demand Deposits", "Certificates of Deposit", "Federal Funds Borrowed", "Accounts Payable", "Deferred Taxes Payable", "Long-Term Debt", "Other Liabilities", "Deposits from Employees"]
    
    # Generate Institution Name
    inst_name = f"{get_rand_item(prefixes, n)} {get_rand_item(suffixes, n*2)}"
    
    # Generate Assets (Allowing negative for Allowance/Provisions to satisfy formatting requirement)
    assets = []
    num_assets = 3
    # Shuffle order using hash
    asset_order = list(range(num_assets))
    # Simple deterministic shuffle
    for i in range(num_assets - 1, 0, -1):
        j = get_int(i, 1) % (i + 1)
        asset_order[i], asset_order[j] = asset_order[j], asset_order[i]
        
    for i in range(num_assets):
        label = asset_labels[asset_order[i] % len(asset_labels)]
        amount_raw = get_int(i*2, 4)
        # Ensure some assets/liabs have specific labels (e.g. loan loss) for variety/format
        if "Loss" in label:
            amount = -amount_raw # Negative number per requirements
        else:
            # Ensure assets are generally positive
            amount = amount_raw + 1000 
        assets.append({"label": label, "amount": amount})
    assets.sort(key=lambda x: x['amount'])
    
    # Generate Liabilities
    liabs = []
    num_liabs = 3
    # Determine if we need a negative number (e.g. Net Liabilities or Allowance) -> decided to use Allowance for Losses in assets.
    # Taking opportunities to use negative formatting: Accrued Expenses or Net Liabilities.
    # Let's add a "Net Liabilities" line.
    for i in range(num_liabs):
        # Use consistent order or varied?
        label = liab_labels[i % len(liab_labels)]
        amount_raw = get_int((i*3)+1, 4)
        if label.lower() == "net liabilities": # Fallback name if not in list
            label = "Net Liabilities"
            amount = -amount_raw
        else:
            amount = amount_raw + 5000
        
        liabs.append({"label": label, "amount": amount})
    
    # Generate Loans (At least 2 values for doc status: complete/incomplete)
    loans = []
    # At least one complete, one incomplete
    if n % 10 == 0: # Force variety
        loans.append({"loan_id": f"LN-{get_int(0,5)}", "documentation": "complete"})
        loans.append({"loan_id": f"LN-{get_int(5,5)}", "documentation": "incomplete"})
    else: # Random bipartition
        status1 = "complete" if (get_int(10, 1) % 2 == 0) else "incomplete"
        loans.append({"loan_id": f"LN-{get_int(0,7)}", "documentation": status1})
        loans.append({"loan_id": f"LN-{get_int(8,7)}", "documentation": status1})
    
    # --- Construct Input Text (The Document) ---
    # Format: Text block with headers, maintaining whitespace trails as single space.
    lines = []
    lines.append(f"Financial Statement Review | {inst_name}")
    lines.append(f"As of December 31, 2023")
    lines.append("")
    lines.append("ASSETS")
    for a in assets:
        lines.append(f"{a['label']:<30} {a['amount']:,}")
    lines.append("")
    lines.append("LIABILITIES & NET ASSETS")
    for l in liabs:
        lines.append(f"{l['label']:<30} {l['amount']:,}")
    lines.append("")
    lines.append("LOAN FILE VERIFICATION STATUS")
    for l in loans:
        cue = "All documents on file"
        if l['documentation'] == 'incomplete':
            cue = "Incomplete: Missing"
        lines.append(f"  {l['loan_id']}: {cue}")
    
    input_text = "\n".join(lines)
    
    facts = {
        "institution": inst_name,
        "assets": assets,
        "liabilities": liabs,
        "loans": loans
    }
    
    # Generate Unique ID
    # v- followed by hex of first 16 bytes of combined hash
    case_id = f"v-{(h[:16]).hex()}"
    
    return {
        "id": case_id,
        "sample_no": 126,
        "input": input_text,
        "facts": facts
    }

def main():
    parser = argparse.ArgumentParser(description="Generate validation cases for Financial Examiners.")
    parser.add_argument("--seed", type=str, required=True, help="Seed string for randomness.")
    parser.add_argument("--per-task", type=int, default=10, help="Number of rows per task.")
    args = parser.parse_args()
    
    for n in range(args.per_task):
        case = generate_case(args.seed, n)
        # Print JSON line
        print(json.dumps(case))
        sys.stdout.flush()

if __name__ == "__main__":
    main()
