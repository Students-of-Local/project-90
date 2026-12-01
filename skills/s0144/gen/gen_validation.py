#!/usr/bin/env python3
"""Validation case generator for task s0144.

The script is invoked as:
    python3 -I gen_validation.py --seed SEED --per-task N
It prints exactly N JSON lines, each representing a test case for the only sample
number (144) in the family file.

The generator is deterministic – every call with the same seed and N yields the
same set of cases.  It uses only the allowed standard‑library modules and does not
touch the network or the file system.
"""

import argparse
import hashlib
import json
import sys
import datetime
from itertools import islice

# ---------------------------------------------------------------------------
# Deterministic pseudo‑random helpers
# ---------------------------------------------------------------------------

def _hash(seed: str, idx: int) -> bytes:
    """Return a SHA‑256 digest for the given seed and index.

    The digest is used as a source of entropy for all other deterministic
    choices (order id, email, amounts, dates, wording, etc.).
    """
    h = hashlib.sha256(f"{seed}-{idx}".encode())
    return h.digest()

def _int_from_hash(digest: bytes, offset: int = 0, length: int = 4) -> int:
    """Extract a non‑negative integer from *digest*.

    *offset* is the start byte, *length* is the number of bytes to interpret as a
    big‑endian integer.  The function guarantees the result fits in Python's
    unlimited‑precision int.
    """
    slice_ = digest[offset:offset + length]
    return int.from_bytes(slice_, "big")

# ---------------------------------------------------------------------------
# Case generator
# ---------------------------------------------------------------------------

def generate_cases(seed: str, per_task: int):
    """Yield *per_task* dictionaries, each ready to be JSON‑encoded.

    Every case contains the keys required by the evaluation harness:
        id, sample_no, input, expected
    The ``input`` field is a JSON‑compatible object that the skill will receive;
    the ``expected`` field is the exact JSON object the skill must output.
    """
    today = datetime.date.today()
    templates = [
        "Dear Customer,\n\nYour order {order_id} has been confirmed and shipped on {ship_date}. Total: ${amount:.2f}.\n\nThank you for shopping with us.\nOnline Store",
        "Hello,\n\nWe are pleased to inform you that order {order_id} was shipped on {ship_date}. Amount due: ${amount:.2f}.\n\nRegards,\nOnline Store",
        "Hi there,\n\nOrder {order_id} is on its way as of {ship_date}. The total charge is ${amount:.2f}.\n\nBest,\nOnline Store",
    ]

    for i in range(per_task):
        digest = _hash(seed, i)
        # Deterministic components derived from the digest
        num = _int_from_hash(digest, 0)
        order_id = f"ORD{num % 1_000_000:06d}"          # six‑digit numeric part
        email_user = f"user{(num // 1_000_000) % 10_000}"   # up to 4‑digit suffix
        email = f"{email_user}@example.com"
        amount_cents = _int_from_hash(digest, 4) % 100_000   # 0‑99999¢ → $0‑999.99
        amount = amount_cents / 100.0
        # Ship date: today + 0‑29 days
        ship_offset = _int_from_hash(digest, 8) % 30
        ship_date = today + datetime.timedelta(days=ship_offset)
        # Choose a body template based on the hash
        tmpl = templates[_int_from_hash(digest, 12) % len(templates)]
        body = tmpl.format(order_id=order_id, ship_date=ship_date.isoformat(), amount=amount)
        # Subject variation
        subj_variant = _int_from_hash(digest, 16) % 3
        if subj_variant == 0:
            subject = f"Order {order_id} Confirmation and Shipment Details"
        elif subj_variant == 1:
            subject = f"Your Order {order_id} – Confirmation & Shipping Info"
        else:
            subject = f"Confirmation: {order_id} – Shipped"
        # Assemble input – we deliberately vary the key order for a few cases
        input_obj = {
            "order_id": order_id,
            "customer_email": email,
            "amount": f"{amount:.2f}",
            "shipping_date": ship_date.isoformat(),
        }
        # Small deterministic shuffling of keys (does not affect JSON parsing)
        if _int_from_hash(digest, 20) % 2 == 1:
            # swap two keys
            keys = list(input_obj.keys())
            keys[0], keys[2] = keys[2], keys[0]
            input_obj = {k: input_obj[k] for k in keys}
        # Expected output object (order of keys is irrelevant but we keep a stable order)
        expected_obj = {
            "to": email,
            "subject": subject,
            "body": body,
        }
        # Generate a unique id – 8‑hex‑digit suffix, prefixed with "v-"
        case_id = f"v-{digest.hex()[:8]}"
        yield {
            "id": case_id,
            "sample_no": 144,
            "input": input_obj,
            "expected": expected_obj,
        }

# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Generate validation cases for s0144")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases to generate per sample_no")
    args = parser.parse_args()

    if args.per_task <= 0:
        sys.stderr.write("--per-task must be a positive integer\n")
        sys.exit(1)

    for case in generate_cases(args.seed, args.per_task):
        # Use separators to produce compact JSON; ensure ASCII characters only
        json_line = json.dumps(case, ensure_ascii=False, separators=(",", ":"))
        print(json_line)

if __name__ == "__main__":
    main()
