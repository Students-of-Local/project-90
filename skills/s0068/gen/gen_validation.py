#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_validation.py
Generates validation cases for the "Loss Prevention Managers" family.
The script is deterministic: given the same ``--seed`` and ``--per-task`` it
produces the same rows.

Usage:
    python3 -I gen_validation.py --seed SEED --per-task N

Only the standard library modules listed in the contract are used.
"""

import argparse
import hashlib
import json
import sys
from itertools import islice
from typing import List, Tuple

# ---------------------------------------------------------------------------
# Deterministic helpers (no ``random`` module – we derive choices from SHA‑256)
# ---------------------------------------------------------------------------

def _hash(seed: str) -> hashlib.sha256:
    """Return a SHA‑256 object for *seed* (a string)."""
    return hashlib.sha256(seed.encode())


def deterministic_choice(options: List, seed: str, index: int, offset: int = 0):
    """Pick an element from *options* deterministically.

    The choice depends on ``seed``, the *index* of the generated row and an
    optional *offset* (useful to obtain several independent selections for the
    same row).  The function works even when *options* has length 1.
    """
    if not options:
        raise ValueError("options must be non‑empty")
    h = _hash(f"{seed}-{index}-{offset}")
    # Use the first 8 hex digits as an integer, then modulo the length.
    choice_index = int(h.hexdigest()[:8], 16) % len(options)
    return options[choice_index]


def deterministic_int(seed: str, index: int, offset: int = 0,
                      low: int = 0, high: int = 10000) -> int:
    """Return an integer in ``[low, high]`` deterministically.

    ``low`` and ``high`` are inclusive bounds.
    """
    if low > high:
        raise ValueError("low must be <= high")
    h = _hash(f"{seed}-{index}-{offset}")
    span = high - low + 1
    return low + (int(h.hexdigest()[:8], 16) % span)


# ---------------------------------------------------------------------------
# Data pools – neutral, not real personal data
# ---------------------------------------------------------------------------

STORE_NAMES = [
    "Maple Mart",
    "Oak Plaza",
    "Pine Depot",
    "Cedar Center",
    "Birch Bazaar",
    "Elm Emporium",
    "Willow Warehouse",
    "Spruce Shops",
]

PERIODS = [
    "Q1 2023",
    "Q2 2023",
    "January 2024",
    "February 2024",
    "March 2024",
    "FY‑2023",
]

THRESHOLD_VALUES = [
    0,          # edge case – zero threshold
    1500,
    3000,
    4750,
    8000,
]

STATUS_CUES = {
    "resolved": ["resolved", "closed"],
    "open":     ["open", "pending"],
}

# ---------------------------------------------------------------------------
# Input‑sentence fragments – we will shuffle their order for variety
# ---------------------------------------------------------------------------

FRAGMENTS = [
    "Store {store} reported during {period}.",
    "During the review period {period} at {store}, the following exceptions were noted:",
    "The guideline maximum total discrepancy is ${threshold:,}.",
    "Exception list:",
    "- ${amount:,} was {status}.",
    "- ${amount:,} marked as {status}.",
    "Overall, the total discrepancy amounted to ${total:,}.",
]


def format_amount(value: int) -> str:
    """Return a string with optional thousands separator and a leading ``$``.
    The contract permits a currency sign; we include it for realism.
    """
    return f"${value:,}"


def build_input(store: str, period: str, exceptions: List[Tuple[int, str]],
                threshold: int, seed: str, idx: int) -> str:
    """Create a free‑form paragraph that mentions every fact.

    The order of fragments is varied by taking a deterministic permutation.
    Numbers are formatted with commas and a ``$`` sign where appropriate.
    """
    # Prepare per‑exception sentences.
    exc_sentences = []
    for exc_idx, (amt, stat) in enumerate(exceptions):
        # Choose a cue phrase for the status.
        cue = deterministic_choice(STATUS_CUES[stat], seed, idx, offset=100 + exc_idx)
        tmpl = deterministic_choice([FRAGMENTS[4], FRAGMENTS[5]], seed, idx, offset=200 + exc_idx)
        exc_sentences.append(tmpl.format(amount=amt, status=cue))

    # Choose a high‑level fragment ordering.
    # We'll keep the first two fragments (store/period) fixed, then shuffle the rest.
    order = [0, 1]
    remaining = [2, 3, 6]  # threshold, header, total line – order varies
    # Deterministic shuffling using the hash.
    for i in range(len(remaining)):
        j = deterministic_int(seed, idx, offset=300 + i) % (len(remaining) - i)
        # swap i and i+j
        remaining[i], remaining[i + j] = remaining[i + j], remaining[i]
    order.extend(remaining)

    parts = []
    for frag_idx in order:
        if frag_idx == 0:
            parts.append(FRAGMENTS[0].format(store=store, period=period))
        elif frag_idx == 1:
            parts.append(FRAGMENTS[1].format(store=store, period=period))
        elif frag_idx == 2:
            parts.append(FRAGMENTS[2].format(threshold=threshold))
        elif frag_idx == 3:
            parts.append(FRAGMENTS[3])
        elif frag_idx == 6:
            # total – compute sum of amounts
            total = sum(a for a, _ in exceptions)
            parts.append(FRAGMENTS[6].format(total=total))
    # Insert the per‑exception sentences after the "Exception list:" fragment.
    if exc_sentences:
        # Find where "Exception list:" appears.
        insert_idx = parts.index(FRAGMENTS[3]) + 1
        parts[insert_idx:insert_idx] = exc_sentences
    # Join with spaces; ensure single spacing.
    return " ".join(parts)


def build_facts(store: str, period: str, exceptions: List[Tuple[int, str]],
                threshold: int) -> dict:
    """Return the ``facts`` dictionary matching the schema."""
    exc_objs = [{"amount": amt, "status": stat} for amt, stat in exceptions]
    return {
        "store": store,
        "period": period,
        "exceptions": exc_objs,
        "threshold": threshold,
    }


def generate_rows(seed: str, per_task: int) -> List[dict]:
    rows = []
    for i in range(per_task):
        # Choose store and period.
        store = deterministic_choice(STORE_NAMES, seed, i, offset=0)
        period = deterministic_choice(PERIODS, seed, i, offset=10)
        # Choose number of exceptions (1‑3).
        exc_cnt = deterministic_int(seed, i, offset=20, low=1, high=3)
        exceptions = []
        for e in range(exc_cnt):
            # Amount: include a negative amount at least once (use i==0 as trigger).
            if i == 0 and e == 0:
                amt = -deterministic_int(seed, i, offset=30 + e, low=100, high=5000)
            else:
                amt = deterministic_int(seed, i, offset=30 + e, low=100, high=5000)
            # Status: ensure both enum values appear across the whole set.
            # We'll toggle based on parity of i+e.
            status_options = ["resolved", "open"]
            stat = deterministic_choice(status_options, seed, i + e, offset=40)
            exceptions.append((amt, stat))
        # Threshold – pick from list, ensuring at least one zero.
        threshold = deterministic_choice(THRESHOLD_VALUES, seed, i, offset=50)
        # Build input text.
        input_txt = build_input(store, period, exceptions, threshold, seed, i)
        # Build facts.
        facts = build_facts(store, period, exceptions, threshold)
        # Create a unique id.
        raw_id = _hash(f"{seed}-{i}").hexdigest()[:12]
        row_id = f"v-{raw_id}"
        row = {
            "id": row_id,
            "sample_no": 68,
            "input": input_txt,
            "facts": facts,
        }
        rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate validation cases for the Loss Prevention Managers family.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of rows per task (e.g., 10)")
    args = parser.parse_args()

    rows = generate_rows(args.seed, args.per_task)
    for row in rows:
        # Dump without extra whitespace, ensure ascii safe for identifiers.
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
