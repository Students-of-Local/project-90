#!/usr/bin/env python3
"""Validation case generator for s0151.

Runs as:
    python3 -I gen_validation.py --seed SEED --per-task N

It prints exactly N JSON lines for the single sample_no (151) defined in the
family file. The generator is deterministic – the same seed produces the same
set of cases – and it only uses the allowed std‑lib modules.

Each case contains:
    - a unique id starting with "v-"
    - sample_no (151)
    - input (a multiline string of records)
    - expected (the correct output according to the checker logic)

The layout of the input lines varies (different ordering, extra spaces,
blank lines and ignored record kinds) to mimic real‑world variability.
"""

import argparse
import hashlib
import json
import sys
from decimal import Decimal
from itertools import accumulate
import string

# ---------------------------------------------------------------------------
# Deterministic helpers – we cannot use random, so we derive pseudo‑randomness
# from SHA‑256 hashes of the seed and the case index.
# ---------------------------------------------------------------------------

def hash_hex(seed: str, idx: int) -> str:
    """Return a hex digest for a given seed and case index."""
    return hashlib.sha256(f"{seed}-{idx}".encode()).hexdigest()

def int_from_hex(hex_str: str) -> int:
    """Convert a hex substring to an integer.

    Empty string returns 0.
    """
    return int(hex_str, 16) if hex_str else 0

def pick_char(hex_digit: str, alphabet: str) -> str:
    """Map a single hex digit to a character from *alphabet* deterministically."""
    return alphabet[int(hex_digit, 16) % len(alphabet)]

def gen_id(seed: str, idx: int) -> str:
    """Generate a unique id like 'v-xxxxx' where the suffix is 8 chars.

    The suffix consists of lower‑case letters, digits and hyphens.
    """
    alphabet = string.ascii_lowercase + string.digits + '-'
    h = hash_hex(f"id-{seed}", idx)
    suffix = ''.join(pick_char(c, alphabet) for c in h[:8])
    return f"v-{suffix}"

# ---------------------------------------------------------------------------
# Functions to build a single case.
# ---------------------------------------------------------------------------

def gen_amount(base: int, variation: int, max_val: int = 2000) -> Decimal:
    """Create a Decimal amount in the range [base, base+max_val)."""
    amount = (variation % max_val) + base
    # Two decimal places are enough for financial data.
    return Decimal(amount) / Decimal('1')

def build_input(seed: str, idx: int) -> str:
    """Create the multiline input string.

    The input contains a mixture of recognised record kinds ('sale',
    'refund', 'expense') and some ignored ones. Layout (order, spaces, blank
    lines) is varied using the hash.
    """
    h = hash_hex(seed, idx)
    # Determine the core amounts.
    sale_amt = gen_amount(100, int_from_hex(h[0:4]))
    expense_amt = gen_amount(50, int_from_hex(h[4:8]))
    # Optional refund.
    include_refund = (int_from_hex(h[8]) % 2) == 0
    refund_amt = gen_amount(20, int_from_hex(h[9:13])) if include_refund else None
    # Optional extra ignored line.
    include_other = (int_from_hex(h[13]) % 3) == 0
    other_amt = gen_amount(5, int_from_hex(h[14:18])) if include_other else None

    # Build record tuples (kind, amount, hash_fragment) – the fragment is used
    # later to give a deterministic ordering.
    records = []
    # At least one sale and one expense are mandatory.
    records.append(('sale', sale_amt, h[20:24]))
    records.append(('expense', expense_amt, h[24:28]))
    if include_refund:
        records.append(('refund', refund_amt, h[28:32]))
    if include_other:
        records.append(('other', other_amt, h[32:36]))

    # Deterministic ordering: sort by the accompanying hash fragment.
    records.sort(key=lambda x: x[2])

    lines = []
    for i, (kind, amount, frag) in enumerate(records):
        # Random leading spaces (0‑2) and between‑word spaces (1‑2).
        lead = ' ' * (int_from_hex(frag[0]) % 3)
        between = ' ' * (1 + (int_from_hex(frag[1]) % 2))
        line = f"{lead}{kind}{between}{amount}"
        lines.append(line)
        # Occasionally insert a blank line after a record.
        if (int_from_hex(frag[2]) % 5) == 0:
            lines.append('')
    return "\n".join(lines)

def compute_expected(input_text: str) -> dict:
    """Run the same logic as the official checker to obtain the expected result."""
    # Re‑implement parse_records from the checker.
    recs = []
    for raw in input_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        kind = parts[0].lower()
        try:
            amt = Decimal(parts[1])
        except Exception:
            continue
        recs.append((kind, amt))

    revenue = sum((a for k, a in recs if k == 'sale'), Decimal(0))
    revenue -= sum((a for k, a in recs if k == 'refund'), Decimal(0))
    sales_count = sum(1 for k, _ in recs if k == 'sale')
    expenses = sum((a for k, a in recs if k == 'expense'), Decimal(0))
    net = revenue - expenses
    # Convert Decimals to plain numbers (float) for JSON output.
    # The checker tolerates a small rounding error.
    return {
        "revenue": float(revenue),
        "sales_count": sales_count,
        "expenses": float(expenses),
        "net": float(net),
    }

# ---------------------------------------------------------------------------
# Main driver.
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0151")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per sample_no")
    args = parser.parse_args()

    SAMPLE_NO = 151
    per_task = args.per_task
    for idx in range(per_task):
        case_id = gen_id(args.seed, idx)
        case_input = build_input(args.seed, idx)
        expected = compute_expected(case_input)
        case_obj = {
            "id": case_id,
            "sample_no": SAMPLE_NO,
            "input": case_input,
            "expected": expected,
        }
        # One JSON object per line, no extra whitespace.
        json.dump(case_obj, sys.stdout, separators=(",", ":"))
        sys.stdout.write("\n")
    return 0

if __name__ == "__main__":
    sys.exit(main())
