#!/usr/bin/env python3
"""Validation case generator for the *interest-fee-charges* family.

The script is executed as:

    python3 -I gen_validation.py --seed SEED --per-task N

It prints one JSON object per line, each describing a test case that the
skill must pass.  The implementation follows the strict restrictions described
in the task description – only the allowed standard‑library modules are used,
no network/file access beyond stdout, and determinism is achieved via
hashes of the supplied seed.
"""

import argparse
import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# Fixed data – the family definition (excerpted from the problem statement).
# ---------------------------------------------------------------------------
FAMILY = {
    "id": "interest-fee-charges",
    "title": "Interest, fees and balances on an account",
    "domain": "finance and billing",
    "tasks": [
        {
            "sample_no": 1058,
            "onet_soc": "43-3031.00",
            "task_id": "2497",
            "statement": "Perform financial calculations, such as amounts due, interest charges, balances, discounts, equity, and principal."
        },
        {
            "sample_no": 1083,
            "onet_soc": "43-3071.00",
            "task_id": "2570",
            "statement": "Compute financial fees, interest, and service charges."
        }
    ],
    "notes": "B3 pilot, the first family run with the validation split."
}

# ---------------------------------------------------------------------------
# Helper utilities – deterministic pseudo‑random values derived from SHA‑256.
# ---------------------------------------------------------------------------
def _hash_token(seed: str, *parts: Any) -> str:
    """Return a hex digest derived from the seed and additional parts.

    ``parts`` are stringified and concatenated with a ``-`` separator before the
    hash is computed.  The resulting digest is used for all deterministic
    selections (numeric values, identifiers, layout choices, …).
    """
    data = "-".join([seed] + [str(p) for p in parts])
    return hashlib.sha256(data.encode()).hexdigest()

def _int_from_hash(seed: str, *parts: Any, modulo: int) -> int:
    """Return a deterministic integer in ``range(modulo)`` derived from the hash."""
    h = _hash_token(seed, *parts)
    return int(h, 16) % modulo

def _amount_cents(seed: str, sample_no: int, idx: int, label: str, max_cents: int = 50000) -> int:
    """Generate a deterministic amount (in **cents**) for a given case.

    ``max_cents`` caps the value at $500.00 (i.e. 50000 cents) to keep numbers
    reasonable while still offering a wide range.
    """
    # Use different label per field to decorrelate the values.
    return _int_from_hash(seed, sample_no, idx, label, modulo=max_cents + 1)

def _format_amount(cents: int) -> str:
    """Convert an integer number of cents to the ``"-?.??"`` string format.

    The checker requires exactly two decimal places and a leading sign only if
    the value is negative.
    """
    sign = "-" if cents < 0 else ""
    abs_cents = abs(cents)
    dollars = abs_cents // 100
    cents_part = abs_cents % 100
    return f"{sign}{dollars}.{cents_part:02d}"

def _compute_balance(principal: int, interest: int, fees: int, service: int, discount: int, equity: int) -> str:
    """Return the balance_due string computed exactly as the checker expects.

    The checker quantises the sum to two decimals using ``ROUND_HALF_UP``; using
    integer cents avoids any floating‑point ambiguity.
    """
    total_cents = principal + interest + fees + service - discount - equity
    # Ensure the value is rounded to the nearest cent with HALF_UP – though we
    # already operate in cents, this mirrors the checker’s behaviour.
    dec = Decimal(total_cents) / Decimal(100)
    dec = dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    # Convert back to cents for formatting consistency.
    final_cents = int(dec * 100)
    return _format_amount(final_cents)

def _make_case_id(seed: str, unique_counter: int) -> str:
    """Create a unique identifier that satisfies the required pattern.

    The identifier starts with ``v-`` followed by 8 hexadecimal characters –
    letters and digits only – which complies with the 1‑40 character rule.
    """
    h = _hash_token(seed, "id", unique_counter)[:8]
    return f"v-{h}"

# ---------------------------------------------------------------------------
# Main generator logic.
# ---------------------------------------------------------------------------
def generate_cases(seed: str, per_task: int) -> List[Dict[str, Any]]:
    cases: List[Dict[str, Any]] = []
    uid = 0  # monotonically increasing counter for unique IDs
    for task in FAMILY["tasks"]:
        sample_no = task["sample_no"]
        for idx in range(per_task):
            # Deterministic amounts (in cents).
            principal = _amount_cents(seed, sample_no, idx, "principal", max_cents=90000)  # up to $900.00
            interest = _amount_cents(seed, sample_no, idx, "interest", max_cents=20000)
            fees = _amount_cents(seed, sample_no, idx, "fees", max_cents=15000)
            service = _amount_cents(seed, sample_no, idx, "service", max_cents=15000)
            discount = _amount_cents(seed, sample_no, idx, "discount", max_cents=20000)
            equity = _amount_cents(seed, sample_no, idx, "equity", max_cents=20000)

            balance = _compute_balance(principal, interest, fees, service, discount, equity)

            # Build the expected output dict (all values as strings).
            expected = {
                "interest_charge": _format_amount(interest),
                "fees": _format_amount(fees),
                "service_charge": _format_amount(service),
                "discount": _format_amount(discount),
                "principal": _format_amount(principal),
                "equity": _format_amount(equity),
                "balance_due": balance,
            }

            # Vary the input layout – single line vs multiline, extra whitespace.
            layout_choice = _int_from_hash(seed, sample_no, idx, "layout", modulo=2)
            if layout_choice == 0:
                # Compact single‑line description.
                input_text = (
                    f"Sample {sample_no} case {idx}: principal={expected['principal']}, "
                    f"interest={expected['interest_charge']}, fees={expected['fees']}, "
                    f"service={expected['service_charge']}, discount={expected['discount']}, "
                    f"equity={expected['equity']}"
                )
            else:
                # Multi‑line with irregular spacing.
                input_text = (
                    f"Sample {sample_no}\n"
                    f"  case {idx}\t:\n"
                    f"  principal = {expected['principal']}  \n"
                    f"  interest = {expected['interest_charge']}\n"
                    f"  fees = {expected['fees']}\n"
                    f"  service charge = {expected['service_charge']}\n"
                    f"  discount = {expected['discount']}\n"
                    f"  equity = {expected['equity']}"
                )

            case_obj = {
                "id": _make_case_id(seed, uid),
                "sample_no": sample_no,
                "input": input_text,
                "expected": expected,
            }
            cases.append(case_obj)
            uid += 1
    return cases


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for interest‑fee‑charges.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation.")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per task (N).")
    args = parser.parse_args()

    cases = generate_cases(args.seed, args.per_task)
    for case in cases:
        # Each line must be a single JSON object.
        json.dump(case, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
