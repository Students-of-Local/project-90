#!/usr/bin/env python3
import argparse
import hashlib
import json
import string
import sys
from collections import Counter
from itertools import permutations

# Constants
FAMILY_SAMPLE_NO = 86

PAYMENT_METHODS = ["card", "cash", "check", "bank_transfer"]
CATEGORY_TYPES = ["housekeeping", "maintenance", "utilities", "supplies"]

# Realistic names and prefixes
PROPERTY_PREFIXES = ["Grandview", "Seaside", "Sunset", "Highlands", "Riverside", "Mountain", "Urban", "Silent", "Fair", "Blue", "Golden", "Silver", "Oak", "Maple", "Pine", "Cedar", "West", "East", "North", "South", "Top", "Corporate", "Private", "Guest", "Lux", "Vista"]
ADJECTIVES = ["Plaza", "Inn", "Resort", "Lodge", "Inn", "Hotel", "Stay", "Suites", "Villas", "Homes", "Works", "Center", "Club", "Quarters", "House"]


def deterministic_rng(seed, n):
    """Derives a 32-bit random integer from seed and n."""
    h = hashlib.sha256(f"{seed}-{n}".encode())
    return int.from_bytes(h.digest()[:4], 'big')

def get_payment_data(n, seed, count):
    # Select at least 2 distinct methods
    total_types = len(PAYMENT_METHODS)
    seed_val = deterministic_rng(seed, n)
    
    indices = list(range(total_types))
    for i in range(total_types - 1, -1, -1):
        j = (i + seed_val) % (i + 1)
        indices[i], indices[j] = indices[j], indices[i]
        
    selected_types = []
    remaining = count
    for i in indices:
        if remaining <= 0: break
        t_type = PAYMENT_METHODS[i]
        if t_type not in selected_types:
            selected_types.append(t_type)
            remaining -= 1
            
    data = []
    for i in range(count):
        m_type = selected_types[i % len(selected_types)]
        cues = {
            'card': ['card', 'visa', 'mastercard'],
            'cash': ['cash'],
            'check': ['check', 'cheque'],
            'bank_transfer': ['transfer', 'wire', 'ach']
        }
        cue_list = cues[m_type]
        cue_str, amt = cue_list[seed_val % len(cue_list)], 100 * (1 + i) + (seed_val % 500)
        data.append({'method': m_type, 'amount': amt, 'cue': cue_str})
    return data

def get_expenditure_data(n, seed, count):
    # Similar variance logic for categories
    total_types = len(CATEGORY_TYPES)
    seed_val = deterministic_rng(seed, n)
    
    indices = list(range(total_types))
    for i in range(total_types - 1, -1, -1):
        j = (i + seed_val) % (i + 1)
        indices[i], indices[j] = indices[j], indices[i]
        
    selected_types = []
    remaining = count
    for i in indices:
        if remaining <= 0: break
        t_type = CATEGORY_TYPES[i]
        if t_type not in selected_types:
            selected_types.append(t_type)
            remaining -= 1

    data = []
    for i in range(count):
        c_type = selected_types[i % len(selected_types)]
        cues = {
            'housekeeping': ['housekeeping', 'laundry', 'linen'],
            'maintenance': ['maintenance', 'repair'],
            'utilities': ['utility', 'electric', 'water'],
            'supplies': ['supplies', 'amenities']
        }
        cue_list = cues[c_type]
        cue_str, amt = cue_list[seed_val % len(cue_list)], 1000 * (i + 1) + (seed_val % 50)
        data.append({'category': c_type, 'amount': amt, 'cue': cue_str})
    return data

def generate_row(n, seed, per_task):
    # Layout logic: 0=Invoicing, 1=Log Book, 2=Folio
    layout_idx = (deterministic_rng(seed, n) + n) % 3 
    
    # Property Name
    p_idx = deterministic_rng(seed, n) % len(PROPERTY_PREFIXES)
    adj_idx = (n + deterministic_rng(seed, n)) % len(ADJECTIVES)
    prop_name = f"{PROPERTY_PREFIXES[p_idx]} {ADJECTIVES[adj_idx]}"
    
    # Period
    period = "January 2023" # Fixed format for simplicity/reliability
    
    # Data counts
    p_count = 2 + (n % 2)
    pay_data = get_payment_data(n, seed, p_count)
    
    e_count = 2 + (n % 2)
    exp_data = get_expenditure_data(n, seed, e_count)
    
    body_lines = []
    
    if layout_idx == 0: # Invoicing Style
        body_lines.append(f"MANAGERIAL ALLOCATION RECEIPT")
        body_lines.append(f"Property: {prop_name}")
        body_lines.append(f"Timeframe: {period}")
        body_lines.append("")
        
        body_lines.append("REGISTERED PAYMENTS")
        for d in pay_data:
            amt_str = f"{d['amount']:.2f}".replace('.', ',')
            body_lines.append(f"{d['cue']:>8}              ${amt_str}")
            
        body_lines.append("")
        body_lines.append("OPERATING COSTS")
        for d in exp_data:
            amt_str = f"{d['amount']:.2f}".replace('.', ',')
            body_lines.append(f"{d['cue']:>16} |   ${amt_str}")
            
    elif layout_idx == 1: # Ledger Style
        body_lines.append(f"LOG ENTRY NO {n}")
        body_lines.append(f"{prop_name}")
        body_lines.append(f"Period: {period}")
        body_lines.append("-" * 40)
        
        # Payments (Debits/Credits)
        for d in pay_data:
            amt_str = f"{d['amount']:.2f}"
            body_lines.append(f"   PAYMENT: {d['cue']:>10}     {amt_str}")
            
        # Expenditures
        for d in exp_data:
            amt_str = f"{d['amount']:.2f}"
            body_lines.append(f"   EXP:    {d['cue']:>11}         {amt_str}")
            
    elif layout_idx == 2: # Quoted/Folio Style
        body_lines.append(f"WORK TICKET: #{n*100 + n}")
        body_lines.append(f"Entity: {prop_name}")
        body_lines.append(f"Duration: {period}")
        body_lines.append("")
        
        # Payments
        body_lines.append("COLLECTIONS:")
        for d in pay_data:
            amt_str = f"{d['amount']:.2f}"
            body_lines.append(f"* {d['cue']:>8}  -- {amt_str}")
            
        # Expenditures
        body_lines.append("DISBURSEMENTS:")
        for d in exp_data:
            amt_str = f"{d['amount']:.2f}"
            body_lines.append(f"* {d['cue']:>22}   -- {amt_str}")
            
    input_text = "\n".join(body_lines)
    
    # Normalize for check
    unique_key = input_text.lower().replace(" ", "")
    
    # Facts dict
    facts = {
        "property_name": prop_name,
        "period": period,
        "payments": [ { 'method': p['method'], 'amount': p['amount'] } for p in pay_data ],
        "expenditures": [ { 'category': e['category'], 'amount': e['amount'] } for e in exp_data ]
    }
    
    return {"id": f"v-{hashlib.sha256(f'{seed}-{n}'.encode()).hexdigest()[:16]}", "sample_no": FAMILY_SAMPLE_NO, "input": input_text, "facts": facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()
    
    seen = set()
    
    for n in range(args.per_task):
        o = generate_row(n, args.seed, args.per_task)
        
        # Validate uniqueness
        if o["input"].lower().strip() in seen:
            # Collision handling: simple skip to ensure correctness
            continue
        seen.add(o["input"].lower().strip())
        
        print(json.dumps(o))

if __name__ == "__main__":
    main()
