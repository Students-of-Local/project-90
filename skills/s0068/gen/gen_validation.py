import argparse
import hashlib
import json
import sys
from typing import Any, Dict, List


def derive_bytes(seed: str, n: int, extra: str = "") -> bytes:
    """Derive deterministic bytes from seed, row number, and extra context."""
    return hashlib.sha256(f"{seed}-{n}-{extra}".encode()).digest()


def derive_int(seed: str, n: int, extra: str, lo: int, hi: int) -> int:
    """Derive a deterministic integer in [lo, hi]."""
    b = derive_bytes(seed, n, extra)
    val = int.from_bytes(b[:8], 'little')
    return lo + (val % (hi - lo + 1))


def derive_float(seed: str, n: int, extra: str, lo: float, hi: float, decimals: int = 2) -> float:
    """Derive a deterministic float in [lo, hi] with given decimals."""
    b = derive_bytes(seed, n, extra)
    val = int.from_bytes(b[:8], 'little')
    scale = 10 ** decimals
    lo_scaled = int(lo * scale)
    hi_scaled = int(hi * scale)
    return (lo_scaled + (val % (hi_scaled - lo_scaled + 1))) / scale


def derive_choice(seed: str, n: int, extra: str, choices: List[Any]) -> Any:
    """Derive a deterministic choice from a list."""
    b = derive_bytes(seed, n, extra)
    val = int.from_bytes(b[:4], 'little')
    return choices[val % len(choices)]


def derive_bool(seed: str, n: int, extra: str) -> bool:
    """Derive a deterministic boolean."""
    b = derive_bytes(seed, n, extra)
    return (b[0] & 1) == 1


def format_currency(val: float) -> str:
    """Format a dollar amount with optional $ sign and commas."""
    # Randomly choose format style
    return f"${val:,.2f}"


def format_number(val: float) -> str:
    """Format a number with commas for thousands."""
    if val == int(val):
        return f"{int(val):,}"
    return f"{val:,.2f}"


def make_store_name(seed: str, n: int) -> str:
    """Generate a store name."""
    prefixes = ["Northside", "Southgate", "Eastview", "Westfield", "Central", "Downtown", "Uptown", "Midtown",
                "Lakeside", "Riverside", "Hilltop", "Valley", "Meadow", "Parkway", "Broadway", "Main"]
    suffixes = ["Plaza", "Center", "Mart", "Store", "Outlet", "Shop", "Market", "Depot"]
    prefix = derive_choice(seed, n, "store_prefix", prefixes)
    suffix = derive_choice(seed, n, "store_suffix", suffixes)
    num = derive_int(seed, n, "store_num", 1, 99)
    return f"{prefix} {suffix} #{num}"


def make_register_id(seed: str, n: int) -> str:
    """Generate a register identifier."""
    styles = [
        lambda n: f"REG-{n:03d}",
        lambda n: f"Register {n}",
        lambda n: f"POS-{n:02d}",
        lambda n: f"Terminal {n:02d}",
        lambda n: f"Lane {n}",
        lambda n: f"Checkout {n}",
    ]
    style = derive_choice(seed, n, "reg_style", styles)
    num = derive_int(seed, n, "reg_num", 1, 20)
    return style(num)


exception_types = ["void", "refund", "no_sale", "discount_override"]
exception_cues = {
    "void": ["voided transactions", "voids"],
    "refund": ["refunds without receipt", "refunds"],
    "no_sale": ["no-sale drawer opens", "no-sale"],
    "discount_override": ["manual discount overrides", "discount overrides"],
}

def make_input_text(facts: Dict[str, Any], seed: str, n: int) -> str:
    """Create natural language input text stating all facts."""
    store = facts["store"]
    register = facts["register"]
    exc_type = facts["exception_type"]
    exc_cue = derive_choice(seed, n, "exc_cue", exception_cues[exc_type])
    expected = facts["expected_cash"]
    counted = facts["counted_cash"]
    tolerance = facts["tolerance"]
    exc_count = facts["exception_count"]
    exc_limit = facts["exception_limit"]
    
    # Format numbers in various ways
    expected_str = format_currency(expected)
    counted_str = format_currency(counted)
    tolerance_str = format_currency(tolerance)
    
    # Choose a template style
    templates = [
        # Style 1: Formal report
        lambda: (f"Loss Prevention Exception Report\n"
                 f"Store: {store}\n"
                 f"Register: {register}\n"
                 f"Exception Type: {exc_cue.title()}\n"
                 f"Exception Count: {exc_count}\n"
                 f"Exception Limit: {exc_limit}\n"
                 f"Expected Cash: {expected_str}\n"
                 f"Counted Cash: {counted_str}\n"
                 f"Tolerance: {tolerance_str}"),
        
        # Style 2: Narrative
        lambda: (f"At {store}, register {register} showed {exc_count} {exc_cue} on the latest exception report, "
                 f"against a limit of {exc_limit}. The drawer was expected to hold {expected_str} but "
                 f"counted {counted_str}, with a tolerance of {tolerance_str}."),
        
        # Style 3: Bullet points
        lambda: (f"Review for {store} - {register}:\n"
                 f"- Exception category: {exc_cue}\n"
                 f"- Count: {exc_count} (limit: {exc_limit})\n"
                 f"- Cash expected: {expected_str}\n"
                 f"- Cash counted: {counted_str}\n"
                 f"- Allowed variance: {tolerance_str}"),
        
        # Style 4: Compact single line
        lambda: (f"{store} | {register} | {exc_cue}: {exc_count}/{exc_limit} | "
                 f"Cash: {expected_str} expected vs {counted_str} counted | Tolerance: {tolerance_str}"),
        
        # Style 5: Memo format
        lambda: (f"MEMO: Exception Review\n"
                 f"Location: {store}\n"
                 f"Terminal: {register}\n"
                 f"Type: {exc_cue} (count {exc_count}, max {exc_limit})\n"
                 f"Cash discrepancy check: expected {expected_str}, actual {counted_str}, "
                 f"threshold {tolerance_str}"),
        
        # Style 6: Email-like
        lambda: (f"Please review the exception report for {store}, register {register}.\n"
                 f"The report flags {exc_count} {exc_cue} (threshold: {exc_limit}).\n"
                 f"Cash count shows {counted_str} vs expected {expected_str}. "
                 f"Tolerance is {tolerance_str}."),
        
        # Style 7: Table-like
        lambda: (f"Store\tRegister\tException Type\tCount\tLimit\tExpected\tCounted\tTolerance\n"
                 f"{store}\t{register}\t{exc_cue}\t{exc_count}\t{exc_limit}\t{expected_str}\t{counted_str}\t{tolerance_str}"),
        
        # Style 8: Checklist
        lambda: (f"[ ] Store: {store}\n"
                 f"[ ] Register: {register}\n"
                 f"[ ] Exception: {exc_cue} - {exc_count} of {exc_limit}\n"
                 f"[ ] Cash: Expected {expected_str}, Counted {counted_str}, Tolerance {tolerance_str}"),
    ]
    
    template = derive_choice(seed, n, "template", templates)
    return template()


def generate_row(seed: str, n: int, sample_no: int) -> Dict[str, Any]:
    """Generate a single validation row."""
    # Ensure variety in exception types across rows
    # Use row number to distribute types
    exc_type_idx = n % len(exception_types)
    exc_type = exception_types[exc_type_idx]
    
    # But add some randomness so not strictly sequential
    if derive_bool(seed, n, "swap_exc"):
        exc_type = derive_choice(seed, n, "exc_type_alt", exception_types)
    
    store = make_store_name(seed, n)
    register = make_register_id(seed, n)
    
    # Cash amounts: expected 500-10000, counted within ±500, tolerance 10-100
    expected_cash = derive_float(seed, n, "expected_cash", 500.0, 10000.0, 2)
    # Counted cash: vary around expected, sometimes over, sometimes under
    offset = derive_float(seed, n, "cash_offset", -500.0, 500.0, 2)
    counted_cash = round(expected_cash + offset, 2)
    # Ensure non-negative
    if counted_cash < 0:
        counted_cash = 0.0
    tolerance = derive_float(seed, n, "tolerance", 10.0, 100.0, 2)
    
    # Exception counts: 0-50, limit 5-30
    exception_count = derive_int(seed, n, "exc_count", 0, 50)
    exception_limit = derive_int(seed, n, "exc_limit", 5, 30)
    
    facts = {
        "store": store,
        "register": register,
        "exception_type": exc_type,
        "expected_cash": expected_cash,
        "counted_cash": counted_cash,
        "tolerance": tolerance,
        "exception_count": exception_count,
        "exception_limit": exception_limit,
    }
    
    input_text = make_input_text(facts, seed, n)
    
    # Generate unique ID
    id_suffix = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:8]
    row_id = f"v-t{sample_no}-{id_suffix}"
    
    return {
        "id": row_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    # Family has only sample_no 68
    sample_no = 68
    
    # Track used inputs to ensure uniqueness (after lowercasing and folding whitespace)
    used_inputs = set()
    
    for n in range(per_task):
        max_attempts = 100
        for attempt in range(max_attempts):
            row = generate_row(seed, n * 1000 + attempt, sample_no)
            # Normalize input for uniqueness check
            normalized = ' '.join(row["input"].lower().split())
            if normalized not in used_inputs:
                used_inputs.add(normalized)
                print(json.dumps(row, ensure_ascii=False))
                break
        else:
            # Fallback: just use it anyway
            row = generate_row(seed, n * 1000, sample_no)
            print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
