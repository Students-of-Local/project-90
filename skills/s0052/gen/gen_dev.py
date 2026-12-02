import argparse
import hashlib
import json
import sys

CURRENCIES = ["USD", "EUR", "GBP"]

CATEGORIES = [
    ["Patient recruitment", "Lab diagnostics", "Data management"],
    ["Investigator meetings", "Pharmacy dispensing", "Monitoring visits", "Safety reporting"],
    ["Site initiation", "Participant stipends", "Regulatory submissions"],
    ["Bioanalytical assays", "Translation services", "Courier logistics", "Auditing"],
    ["Informed consent printing", "Phlebotomy supplies", "Specimen shipping"],
    ["Sub-investigator time", "ECG analysis", "Storage freezers", "IRB renewal fees"],
    ["Screening procedures", "Travel reimbursements", "Archiving records"]
]

TEMPLATES = [
    "Clinical Trial Financial Overview ({curr}):\n{items}",
    "Protocol Budget Tracking Sheet (all amounts in {curr}):\n{items}",
    "Monthly Site Disbursement Report [{curr}]:\n{items}",
    "Grant Expenditure & Allocation Statement (Currency: {curr})\n{items}",
    "Study Accounting Audit Log ({curr}):\nLine item breakdown:\n{items}",
    "Research Project Financial Ledger [{curr}]:\n{items}",
    "Trial Budget Reconciliation Matrix. Unit: {curr}.\n{items}"
]

ITEM_FORMATS = [
    "- {cat}: planned {p}, disbursed {d}",
    "* {cat} | Planned allocation: {p} | Actual disbursement: {d}",
    "{cat} -> Planned: {p} ; Disbursed: {d}",
    "• {cat} (Budget: {p}, Disbursed: {d})",
    "[Item: {cat}] Planned amount: {p}, Disbursed amount: {d}"
]

def generate_case(seed: int, sample_no: int, idx: int):
    key = f"{seed}-{sample_no}-{idx}"
    h = hashlib.sha256(key.encode()).hexdigest()
    v = int(h, 16)

    case_id = f"d-s{seed}-t{sample_no}-{idx:02d}"
    
    curr = CURRENCIES[(v + idx + seed) % len(CURRENCIES)]
    
    cat_set = CATEGORIES[(v >> 4) % len(CATEGORIES)]
    tmpl = TEMPLATES[(v >> 8) % len(TEMPLATES)]
    item_fmt = ITEM_FORMATS[(v >> 12) % len(ITEM_FORMATS)]
    
    num_items = 2 + ((v >> 16) % (len(cat_set) - 1))
    selected_cats = cat_set[:num_items]
    
    line_items = []
    item_strings = []
    
    for i, cat in enumerate(selected_cats):
        sub_h = int(hashlib.sha256(f"{key}-item-{i}".encode()).hexdigest(), 16)
        planned = 1000 + (sub_h % 90) * 100
        disbursed = 100 + ((sub_h >> 8) % (planned // 100)) * 100
        
        line_items.append({
            "planned": planned,
            "disbursed": disbursed
        })
        
        line_str = item_fmt.format(cat=cat, p=planned, d=disbursed)
        item_strings.append(line_str)
        
    items_block = "\n".join(item_strings)
    text_input = tmpl.format(curr=curr, items=items_block)
    
    facts = {
        "currency": curr,
        "line_items": line_items
    }
    
    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": text_input,
        "facts": facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()

    sample_no = 52
    for i in range(args.per_task):
        case = generate_case(args.seed, sample_no, i)
        print(json.dumps(case))

if __name__ == "__main__":
    main()
