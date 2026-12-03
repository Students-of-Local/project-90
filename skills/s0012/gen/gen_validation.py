import argparse
import hashlib
import json
import sys
from typing import Any, Dict, List


def sha256_choice(seed: str, n: int, choices: List[Any]) -> Any:
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    idx = int.from_bytes(h[:4], 'big') % len(choices)
    return choices[idx]


def sha256_int(seed: str, n: int, lo: int, hi: int) -> int:
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    val = int.from_bytes(h[:4], 'big')
    return lo + (val % (hi - lo + 1))


def sha256_bool(seed: str, n: int) -> bool:
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return (h[0] & 1) == 1


def format_currency(amount: int) -> str:
    return f"${amount:,}"


def gen_case(seed: str, sample_no: int, case_idx: int) -> Dict[str, Any]:
    n = case_idx
    
    # Department names
    departments = [
        "Central Kitchen - Main Campus",
        "North Dining Hall",
        "South Campus Food Court",
        "West Residential Dining",
        "East Campus Cafeteria",
        "University Hospital Food Services",
        "Athletic Center Concessions",
        "Student Union Food Operations",
        "Graduate Housing Dining",
        "Faculty Club Kitchen"
    ]
    department = sha256_choice(seed, n * 100 + 1, departments)
    
    # Budget appropriation: 500k to 5M
    appropriation = sha256_int(seed, n * 100 + 2, 500000, 5000000)
    
    # Payroll total: typically 30-60% of appropriation
    payroll_pct = sha256_int(seed, n * 100 + 3, 30, 60)
    payroll_total = (appropriation * payroll_pct) // 100
    
    # Number of transactions: 5-12
    num_txns = sha256_int(seed, n * 100 + 4, 5, 12)
    
    # Payee names
    payees_pool = [
        "Sysco Food Services",
        "US Foods",
        "Gordon Food Service",
        "Performance Food Group",
        "FreshPoint Produce",
        "Coca-Cola Bottling",
        "Pepsi Beverages",
        "Dean Foods",
        "Tyson Foods",
        "JBS USA",
        "Cargill Meat Solutions",
        "Dairy Farmers of America",
        "General Mills",
        "Kellogg Company",
        "Kraft Heinz",
        "Nestle USA",
        "Unilever Food Solutions",
        "Aramark Uniform Services",
        "Cintas Corporation",
        "Ecolab",
        "Waste Management",
        "Republic Services",
        "Local Farm Co-op",
        "Regional Bakery",
        "Specialty Coffee Roasters",
        "Equipment Maintenance Co",
        "Hood Cleaning Pros",
        "Fire Safety Systems",
        "Pest Control Services",
        "Linen Rental Co",
        "Office Supplies Plus"
    ]
    
    # Budget line categories
    budget_categories = [
        "Food Purchases",
        "Beverage Supplies",
        "Paper & Disposables",
        "Cleaning & Sanitation",
        "Equipment Maintenance",
        "Uniforms & Linens",
        "Office Supplies",
        "Waste Removal",
        "Pest Control",
        "Smallwares",
        "Training & Certification",
        "Marketing & Promotions"
    ]
    
    # Document format variants
    doc_formats = [
        "monthly_financial_register",
        "quarterly_budget_review",
        "weekly_transaction_log",
        "period_end_reconciliation",
        "budget_vs_actual_report",
        "expenditure_approval_packet",
        "payroll_and_ap_summary",
        "financial_operations_ledger",
        "cost_control_worksheet",
        "audit_trail_document"
    ]
    doc_format = sha256_choice(seed, n * 100 + 5, doc_formats)
    
    transactions = []
    txn_facts = []
    
    for i in range(num_txns):
        payee = sha256_choice(seed, n * 1000 + i * 10 + 10, payees_pool)
        
        # Amount: $500 to $50,000
        amount = sha256_int(seed, n * 1000 + i * 10 + 11, 500, 50000)
        
        # Authorized: yes/no - ensure variety
        authorized_val = "yes" if sha256_bool(seed, n * 1000 + i * 10 + 12) else "no"
        
        # Budget line: within/over - ensure variety
        budget_line_val = "within" if sha256_bool(seed, n * 1000 + i * 10 + 13) else "over"
        
        # Status: ok/flag - ensure variety
        status_val = "ok" if sha256_bool(seed, n * 1000 + i * 10 + 14) else "flag"
        
        # Budget category for this transaction
        budget_cat = sha256_choice(seed, n * 1000 + i * 10 + 15, budget_categories)
        
        txn_facts.append({
            "payee": payee,
            "amount": amount,
            "authorized": authorized_val,
            "budget_line": budget_line_val,
            "status": status_val
        })
    
    # Build document text based on format
    lines = []
    
    if doc_format == "monthly_financial_register":
        lines.append(f"MONTHLY FINANCIAL REGISTER")
        lines.append(f"Department: {department}")
        lines.append(f"Period: {sha256_choice(seed, n*100+20, ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'])} {sha256_int(seed, n*100+21, 2020, 2024)}")
        lines.append(f"Budget Appropriation: {format_currency(appropriation)}")
        lines.append(f"Total Payroll Recorded: {format_currency(payroll_total)}")
        lines.append(f"")
        lines.append(f"TRANSACTION REGISTER")
        lines.append(f"{'Date':<12} {'Payee':<30} {'Amount':>12} {'Auth':<10} {'Budget Line':<15} {'Status':<8}")
        lines.append(f"{'-'*12} {'-'*30} {'-'*12} {'-'*10} {'-'*15} {'-'*8}")
        
        for i, txn in enumerate(txn_facts):
            date = f"{sha256_int(seed, n*1000+i*10+30, 1, 28):02d}/{sha256_int(seed, n*1000+i*10+31, 1, 12):02d}"
            auth_cue = sha256_choice(seed, n*1000+i*10+32, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_cue = sha256_choice(seed, n*1000+i*10+33, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_cue = sha256_choice(seed, n*1000+i*10+34, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"{date:<12} {txn['payee']:<30} {format_currency(txn['amount']):>12} {auth_cue:<10} {budget_cue:<15} {status_cue:<8}")
    
    elif doc_format == "quarterly_budget_review":
        lines.append(f"QUARTERLY BUDGET REVIEW PACKET")
        lines.append(f"Food Service Unit: {department}")
        lines.append(f"Quarter: Q{sha256_int(seed, n*100+20, 1, 4)} FY{sha256_int(seed, n*100+21, 20, 24)}")
        lines.append(f"")
        lines.append(f"APPROPRIATION SUMMARY")
        lines.append(f"  Approved Budget: {format_currency(appropriation)}")
        lines.append(f"  Payroll Expenditures: {format_currency(payroll_total)}")
        lines.append(f"")
        lines.append(f"EXPENDITURE DETAIL")
        for i, txn in enumerate(txn_facts):
            auth_phrase = sha256_choice(seed, n*1000+i*10+30, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_phrase = sha256_choice(seed, n*1000+i*10+31, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_phrase = sha256_choice(seed, n*1000+i*10+32, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"  Vendor: {txn['payee']}")
            lines.append(f"    Amount: {format_currency(txn['amount'])}")
            lines.append(f"    Authorization: {auth_phrase}")
            lines.append(f"    Budget Status: {budget_phrase}")
            lines.append(f"    Review: {status_phrase}")
            lines.append(f"")
    
    elif doc_format == "weekly_transaction_log":
        lines.append(f"WEEKLY TRANSACTION LOG")
        lines.append(f"Location: {department}")
        lines.append(f"Week Ending: {sha256_int(seed, n*100+20, 1, 28):02d}/{sha256_int(seed, n*100+21, 1, 12):02d}/{sha256_int(seed, n*100+22, 20, 24)}")
        lines.append(f"Annual Appropriation: {format_currency(appropriation)}")
        lines.append(f"YTD Payroll: {format_currency(payroll_total)}")
        lines.append(f"")
        lines.append(f"Transactions:")
        for i, txn in enumerate(txn_facts):
            auth_cue = sha256_choice(seed, n*1000+i*10+30, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_cue = sha256_choice(seed, n*1000+i*10+31, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_cue = sha256_choice(seed, n*1000+i*10+32, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"  - {txn['payee']}: {format_currency(txn['amount'])} | {auth_cue} | {budget_cue} | {status_cue}")
    
    elif doc_format == "period_end_reconciliation":
        lines.append(f"PERIOD-END RECONCILIATION WORKSHEET")
        lines.append(f"Department: {department}")
        lines.append(f"Fiscal Period: P{sha256_int(seed, n*100+20, 1, 12)} FY{sha256_int(seed, n*100+21, 20, 24)}")
        lines.append(f"")
        lines.append(f"BUDGET AUTHORITY")
        lines.append(f"  Total Appropriation: {format_currency(appropriation)}")
        lines.append(f"  Payroll Posted: {format_currency(payroll_total)}")
        lines.append(f"")
        lines.append(f"ACCOUNTS PAYABLE TRANSACTIONS")
        for i, txn in enumerate(txn_facts):
            auth_cue = sha256_choice(seed, n*1000+i*10+30, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_cue = sha256_choice(seed, n*1000+i*10+31, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_cue = sha256_choice(seed, n*1000+i*10+32, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"  Payee: {txn['payee']}")
            lines.append(f"    Amount: {format_currency(txn['amount'])}")
            lines.append(f"    Auth: {auth_cue}")
            lines.append(f"    Line: {budget_cue}")
            lines.append(f"    Status: {status_cue}")
    
    elif doc_format == "budget_vs_actual_report":
        lines.append(f"BUDGET VS ACTUAL REPORT")
        lines.append(f"Cost Center: {department}")
        lines.append(f"Report Date: {sha256_int(seed, n*100+20, 1, 28):02d}/{sha256_int(seed, n*100+21, 1, 12):02d}/{sha256_int(seed, n*100+22, 20, 24)}")
        lines.append(f"")
        lines.append(f"SUMMARY")
        lines.append(f"  Appropriation: {format_currency(appropriation)}")
        lines.append(f"  Payroll Actual: {format_currency(payroll_total)}")
        lines.append(f"")
        lines.append(f"TRANSACTION DETAIL")
        for i, txn in enumerate(txn_facts):
            auth_cue = sha256_choice(seed, n*1000+i*10+30, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_cue = sha256_choice(seed, n*1000+i*10+31, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_cue = sha256_choice(seed, n*1000+i*10+32, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"  {txn['payee']}  |  {format_currency(txn['amount'])}  |  Auth: {auth_cue}  |  Budget: {budget_cue}  |  {status_cue}")
    
    elif doc_format == "expenditure_approval_packet":
        lines.append(f"EXPENDITURE APPROVAL PACKET")
        lines.append(f"Food Service Operation: {department}")
        lines.append(f"Budget Year: FY{sha256_int(seed, n*100+20, 20, 24)}")
        lines.append(f"Appropriation Authority: {format_currency(appropriation)}")
        lines.append(f"Payroll Commitment: {format_currency(payroll_total)}")
        lines.append(f"")
        lines.append(f"SUBMITTED TRANSACTIONS FOR REVIEW")
        for i, txn in enumerate(txn_facts):
            auth_cue = sha256_choice(seed, n*1000+i*10+30, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_cue = sha256_choice(seed, n*1000+i*10+31, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_cue = sha256_choice(seed, n*1000+i*10+32, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"  Transaction #{i+1}")
            lines.append(f"    Vendor: {txn['payee']}")
            lines.append(f"    Amount: {format_currency(txn['amount'])}")
            lines.append(f"    Authorization Status: {auth_cue}")
            lines.append(f"    Budget Line Compliance: {budget_cue}")
            lines.append(f"    Reviewer Disposition: {status_cue}")
    
    elif doc_format == "payroll_and_ap_summary":
        lines.append(f"PAYROLL & ACCOUNTS PAYABLE SUMMARY")
        lines.append(f"Unit: {department}")
        lines.append(f"Period: {sha256_choice(seed, n*100+20, ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])} {sha256_int(seed, n*100+21, 2020, 2024)}")
        lines.append(f"")
        lines.append(f"PAYROLL")
        lines.append(f"  Total Payroll: {format_currency(payroll_total)}")
        lines.append(f"")
        lines.append(f"ACCOUNTS PAYABLE")
        lines.append(f"  Budget Appropriation: {format_currency(appropriation)}")
        lines.append(f"  Transactions:")
        for i, txn in enumerate(txn_facts):
            auth_cue = sha256_choice(seed, n*1000+i*10+30, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_cue = sha256_choice(seed, n*1000+i*10+31, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_cue = sha256_choice(seed, n*1000+i*10+32, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"    {txn['payee']} - {format_currency(txn['amount'])} - {auth_cue} - {budget_cue} - {status_cue}")
    
    elif doc_format == "financial_operations_ledger":
        lines.append(f"FINANCIAL OPERATIONS LEDGER")
        lines.append(f"{department}")
        lines.append(f"Appropriation: {format_currency(appropriation)} | Payroll: {format_currency(payroll_total)}")
        lines.append(f"{'-'*60}")
        for i, txn in enumerate(txn_facts):
            auth_cue = sha256_choice(seed, n*1000+i*10+30, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_cue = sha256_choice(seed, n*1000+i*10+31, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_cue = sha256_choice(seed, n*1000+i*10+32, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"{txn['payee']:<35} {format_currency(txn['amount']):>12}  {auth_cue:<14}  {budget_cue:<14}  {status_cue}")
    
    elif doc_format == "cost_control_worksheet":
        lines.append(f"COST CONTROL WORKSHEET")
        lines.append(f"Food Service: {department}")
        lines.append(f"Budget: {format_currency(appropriation)}  Payroll: {format_currency(payroll_total)}")
        lines.append(f"")
        lines.append(f"Vendor Expenditures:")
        for i, txn in enumerate(txn_facts):
            auth_cue = sha256_choice(seed, n*1000+i*10+30, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_cue = sha256_choice(seed, n*1000+i*10+31, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_cue = sha256_choice(seed, n*1000+i*10+32, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"  {txn['payee']}: ${txn['amount']:,} ({auth_cue}, {budget_cue}, {status_cue})")
    
    elif doc_format == "audit_trail_document":
        lines.append(f"AUDIT TRAIL DOCUMENT")
        lines.append(f"Entity: {department}")
        lines.append(f"Fiscal Year: FY{sha256_int(seed, n*100+20, 20, 24)}")
        lines.append(f"Appropriation: {format_currency(appropriation)}")
        lines.append(f"Payroll Expended: {format_currency(payroll_total)}")
        lines.append(f"")
        lines.append(f"Transaction Audit Log:")
        for i, txn in enumerate(txn_facts):
            auth_cue = sha256_choice(seed, n*1000+i*10+30, ["approved by", "authorized", "signed off"] if txn["authorized"] == "yes" else ["no approval", "unauthorized", "not approved"])
            budget_cue = sha256_choice(seed, n*1000+i*10+31, ["within budget", "under line", "within line"] if txn["budget_line"] == "within" else ["over budget", "exceeds line", "over line"])
            status_cue = sha256_choice(seed, n*1000+i*10+32, ["ok", "cleared"] if txn["status"] == "ok" else ["flag", "review"])
            lines.append(f"  Entry {i+1}: {txn['payee']} | Amount: {format_currency(txn['amount'])} | Auth: {auth_cue} | Budget: {budget_cue} | Disposition: {status_cue}")
    
    input_text = "\n".join(lines)
    
    # Build facts
    facts = {
        "department": department,
        "appropriation": appropriation,
        "payroll_total": payroll_total,
        "transactions": txn_facts
    }
    
    # Generate unique ID
    id_suffix = hashlib.sha256(f"{seed}-{n}-id".encode()).hexdigest()[:8]
    case_id = f"v-t{sample_no}-{id_suffix}"
    
    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    if args.per_task != 10:
        print(f"Expected --per-task 10, got {args.per_task}", file=sys.stderr)
        sys.exit(1)
    
    # Only one task: sample_no = 12
    for i in range(args.per_task):
        case = gen_case(args.seed, 12, i)
        print(json.dumps(case, ensure_ascii=False))


if __name__ == "__main__":
    main()
