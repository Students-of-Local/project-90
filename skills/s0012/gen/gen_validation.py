import argparse
import hashlib
import json
import sys
from itertools import cycle

def deterministic_choice(seq, seed_str):
    """Choose an element from seq deterministically based on seed_str."""
    h = hashlib.sha256(seed_str.encode()).digest()
    idx = int.from_bytes(h[:4], 'big') % len(seq)
    return seq[idx]

def deterministic_sample(seq, k, seed_str):
    """Sample k unique elements from seq deterministically."""
    # Shuffle deterministically
    indexed = [(hashlib.sha256(f'{seed_str}-{i}'.encode()).digest(), v) for i, v in enumerate(seq)]
    indexed.sort(key=lambda x: x[0])
    return [v for _, v in indexed[:k]]

def deterministic_int(seed_str, min_val, max_val):
    """Generate a deterministic integer in [min_val, max_val]."""
    h = hashlib.sha256(seed_str.encode()).digest()
    val = int.from_bytes(h[:4], 'big')
    return min_val + (val % (max_val - min_val + 1))

def format_amount(amount):
    """Format amount as currency string."""
    return f'${amount:,.2f}'

def generate_transaction_id(row_idx, txn_idx, seed):
    """Generate a transaction ID."""
    prefixes = ['TXN', 'TRX', 'TX', 'TRANS', 'REC']
    prefix = deterministic_choice(prefixes, f'{seed}-txnid-{row_idx}-{txn_idx}')
    num = deterministic_int(f'{seed}-txnnum-{row_idx}-{txn_idx}', 1000, 9999)
    return f'{prefix}-{num}'

def generate_category_cue(category, seed_str):
    """Get a cue phrase for a category."""
    cues = {
        'payroll': ['payroll', 'wages'],
        'supplies': ['supplies', 'food stock'],
        'equipment': ['equipment'],
        'utilities': ['utilities'],
        'other': ['miscellaneous', 'other']
    }
    return deterministic_choice(cues[category], seed_str)

def generate_authorized_cue(authorized, seed_str):
    """Get a cue phrase for authorized status."""
    cues = {
        'yes': ['authorized'],
        'no': ['not authorized', 'unauthorized']
    }
    return deterministic_choice(cues[authorized], seed_str)

def build_input_text(budget_limit, transactions, row_idx, seed):
    """Build natural language input text stating all facts."""
    layouts = [
        'budget_first',
        'transactions_first',
        'mixed_narrative',
        'tabular_style',
        'memo_style'
    ]
    layout = deterministic_choice(layouts, f'{seed}-layout-{row_idx}')
    
    budget_str = format_amount(budget_limit)
    
    if layout == 'budget_first':
        parts = [f'The approved budget limit for the period is {budget_str}.']
        parts.append('The following financial transactions were recorded:')
        for i, txn in enumerate(transactions):
            cat_cue = generate_category_cue(txn['category'], f'{seed}-catcue-{row_idx}-{i}')
            auth_cue = generate_authorized_cue(txn['authorized'], f'{seed}-authcue-{row_idx}-{i}')
            amt_str = format_amount(txn['amount'])
            parts.append(f'  Transaction {txn["id"]}: {cat_cue} expenditure of {amt_str}, {auth_cue}.')
        return ' '.join(parts)
    
    elif layout == 'transactions_first':
        parts = ['Financial transactions for the period:']
        for i, txn in enumerate(transactions):
            cat_cue = generate_category_cue(txn['category'], f'{seed}-catcue-{row_idx}-{i}')
            auth_cue = generate_authorized_cue(txn['authorized'], f'{seed}-authcue-{row_idx}-{i}')
            amt_str = format_amount(txn['amount'])
            parts.append(f'{txn["id"]} - {cat_cue}: {amt_str} ({auth_cue})')
        parts.append(f'Budget limit set at {budget_str}.')
        return '; '.join(parts)
    
    elif layout == 'mixed_narrative':
        parts = [f'Budget review shows an approved limit of {budget_str} for this period.']
        for i, txn in enumerate(transactions):
            cat_cue = generate_category_cue(txn['category'], f'{seed}-catcue-{row_idx}-{i}')
            auth_cue = generate_authorized_cue(txn['authorized'], f'{seed}-authcue-{row_idx}-{i}')
            amt_str = format_amount(txn['amount'])
            if i == 0:
                parts.append(f'First, {txn["id"]} records a {cat_cue} cost of {amt_str} which was {auth_cue}.')
            elif i == len(transactions) - 1:
                parts.append(f'Finally, {txn["id"]} shows {amt_str} for {cat_cue}, {auth_cue}.')
            else:
                parts.append(f'Next, {txn["id"]} reflects a {cat_cue} charge of {amt_str}, {auth_cue}.')
        return ' '.join(parts)
    
    elif layout == 'tabular_style':
        lines = ['Period Budget Review', f'Approved Limit: {budget_str}', '', 'Transactions:']
        for i, txn in enumerate(transactions):
            cat_cue = generate_category_cue(txn['category'], f'{seed}-catcue-{row_idx}-{i}')
            auth_cue = generate_authorized_cue(txn['authorized'], f'{seed}-authcue-{row_idx}-{i}')
            amt_str = format_amount(txn['amount'])
            lines.append(f'  {txn["id"]} | {cat_cue:12s} | {amt_str:>10s} | {auth_cue}')
        return '\n'.join(lines)
    
    else:  # memo_style
        parts = [f'MEMORANDUM\nTo: Budget File\nRe: Period Expenditures vs Budget ({budget_str})\n']
        for i, txn in enumerate(transactions):
            cat_cue = generate_category_cue(txn['category'], f'{seed}-catcue-{row_idx}-{i}')
            auth_cue = generate_authorized_cue(txn['authorized'], f'{seed}-authcue-{row_idx}-{i}')
            amt_str = format_amount(txn['amount'])
            parts.append(f'- {txn["id"]}: {amt_str} for {cat_cue} ({auth_cue})')
        return '\n'.join(parts)

def generate_row(sample_no, row_idx, seed, per_task):
    """Generate a single validation row."""
    # Deterministic budget limit: vary between 50k and 500k
    budget_limit = deterministic_int(f'{seed}-budget-{row_idx}', 50000, 500000)
    # Round to nearest 1000 for cleaner numbers
    budget_limit = round(budget_limit / 1000) * 1000
    
    # Number of transactions: 3 to 6
    num_txns = deterministic_int(f'{seed}-numtxn-{row_idx}', 3, 6)
    
    categories = ['payroll', 'supplies', 'equipment', 'utilities', 'other']
    
    transactions = []
    for txn_idx in range(num_txns):
        txn_id = generate_transaction_id(row_idx, txn_idx, seed)
        
        # Choose category - ensure variety across row
        cat_seed = f'{seed}-cat-{row_idx}-{txn_idx}'
        category = deterministic_choice(categories, cat_seed)
        
        # Amount: vary between 500 and 50000
        amount = deterministic_int(f'{seed}-amt-{row_idx}-{txn_idx}', 500, 50000)
        amount = round(amount / 100) * 100  # Round to nearest 100
        
        # Authorized: bias toward yes but include nos
        auth_seed = f'{seed}-auth-{row_idx}-{txn_idx}'
        authorized = deterministic_choice(['yes', 'yes', 'yes', 'no'], auth_seed)
        
        transactions.append({
            'id': txn_id,
            'category': category,
            'amount': amount,
            'authorized': authorized
        })
    
    # Build input text
    input_text = build_input_text(budget_limit, transactions, row_idx, seed)
    
    # Build facts
    facts = {
        'budget_limit': budget_limit,
        'transactions': transactions
    }
    
    # Generate unique ID
    id_suffix = hashlib.sha256(f'{seed}-id-{row_idx}'.encode()).hexdigest()[:8]
    row_id = f'v-{id_suffix}'
    
    return {
        'id': row_id,
        'sample_no': sample_no,
        'input': input_text,
        'facts': facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    # Family has only sample_no 12
    sample_nos = [12]
    
    for sample_no in sample_nos:
        for row_idx in range(per_task):
            row = generate_row(sample_no, row_idx, seed, per_task)
            print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
