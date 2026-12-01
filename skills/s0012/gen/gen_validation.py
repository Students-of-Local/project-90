#!/usr/bin/env python3
"""gen_validation.py
Generates blind validation cases for the *Food Service Managers* family (sample_no 12).
The script is deterministic: the same ``--seed`` produces the same rows.
It does **not** import any third‑party modules and it does not perform any I/O except
writing the JSON lines to ``stdout``.

Usage::

    python3 -I gen_validation.py --seed SEED --per-task N

Where ``SEED`` is an arbitrary string and ``N`` defaults to ``10``.

The output consists of exactly ``N`` rows for ``sample_no`` 12. Each row is a JSON
object with the keys ``id``, ``sample_no``, ``input`` and ``facts``. No ``expected`` key is
present – the answer key will recompute the expected answer from ``facts``.
"""

import argparse
import hashlib
import json
import sys
from typing import List, Tuple

# ---------------------------------------------------------------------------
# Helper deterministic pseudo‑random functions (no ``random`` module allowed)
# ---------------------------------------------------------------------------

def _hash(seed: str) -> bytes:
    """Return a 32‑byte SHA‑256 digest of *seed*.

    The function is used as the sole source of deterministic entropy.
    """
    return hashlib.sha256(seed.encode()).digest()


def _rand_int(seed: str, modulo: int) -> int:
    """Derive a non‑negative integer in ``range(modulo)`` from *seed*.
    """
    h = _hash(seed)
    # Use the first 8 bytes as a big‑endian integer.
    return int.from_bytes(h[:8], "big") % modulo


def _choice(seed: str, options: List[str]) -> str:
    """Deterministically pick an element from *options* based on *seed*.
    """
    if not options:
        raise ValueError("options list must not be empty")
    idx = _rand_int(seed, len(options))
    return options[idx]

# ---------------------------------------------------------------------------
# Data used for generation – neutral names, roles and formats
# ---------------------------------------------------------------------------
EXPENDITURE_NAMES = [
    "kitchen supplies",
    "staff uniforms",
    "table linens",
    "cleaning service",
    "office stationery",
    "maintenance tools",
    "breakfast ingredients",
    "seasonal decorations",
    "software license",
    "security system",
]

AUTHORIZED_CUES = {
    "yes": ["authorized by manager", "approved by supervisor"],
    "no": ["not authorized", "no approval"]
}

ROLE_TITLES = ["manager", "supervisor", "director", "head chef", "owner"]

# Templates – each presents the four facts in a different order/format.
TEMPLATES = [
    # 0 – simple sentence, order: expenditure, amount, authorized, budget.
    "The {expenditure} cost {amount} and was {auth_phrase}. The remaining budget was {budget}.",
    # 1 – colon‑separated list.
    "Expenditure: {expenditure}. Amount spent: {amount}. Authorized: {auth_phrase}. Budget remaining: {budget}.",
    # 2 – mixed order, uses a role.
    "We recorded a {expenditure} of {amount} which is {auth_phrase}. Prior budget: {budget}.",
    # 3 – starts with budget, then purchase.
    "Budget before purchase: {budget}. Purchase: {expenditure} for {amount}. It was {auth_phrase}.",
    # 4 – dash‑separated, capitalised authorisation phrase.
    "Item: {expenditure} – Cost: {amount} – {auth_phrase_cap} – Remaining budget: {budget}."
]

# ---------------------------------------------------------------------------
# Formatting helpers for monetary values
# ---------------------------------------------------------------------------

def _format_money(value: int, *, commas: bool = True, currency: bool = True) -> str:
    """Return *value* as a string.

    * ``commas`` – insert thousands separators.
    * ``currency`` – prepend a ``$`` sign.
    The function never produces a leading ``+`` sign; a negative number is rendered
    with the minus sign directly before the digits (e.g. ``-5``).
    """
    if commas:
        body = f"{abs(value):,}"
    else:
        body = f"{abs(value)}"
    if value < 0:
        body = f"-{body}"
    if currency:
        return f"${body}"
    return body

# ---------------------------------------------------------------------------
# Core generator
# ---------------------------------------------------------------------------

def generate_rows(seed: str, per_task: int) -> List[dict]:
    rows = []
    for i in range(per_task):
        # -------------------------------------------------------------------
        # Derive deterministic choices for this row
        # -------------------------------------------------------------------
        row_seed = f"{seed}-{i}"
        exp_name = _choice(row_seed + "-exp", EXPENDITURE_NAMES)

        # Amount: between 100 and 9,999 inclusive.
        amount_val = _rand_int(row_seed + "-amt", 9900) + 100
        # Occasionally add a comma or a $ sign – deterministic flag.
        comma_flag = _rand_int(row_seed + "-c1", 2) == 0
        currency_flag = _rand_int(row_seed + "-c2", 2) == 0
        amount_str = _format_money(amount_val, commas=comma_flag, currency=currency_flag)

        # Budget remaining: ensure it is at least as large as amount.
        extra = _rand_int(row_seed + "-extra", 5000)
        budget_val = amount_val + extra
        # Formatting flags for budget – independent of amount.
        budget_comma = _rand_int(row_seed + "-b1", 2) == 0
        budget_currency = _rand_int(row_seed + "-b2", 2) == 0
        budget_str = _format_money(budget_val, commas=budget_comma, currency=budget_currency)

        # Authorized value – we alternate to guarantee both values appear.
        authorized_val = "yes" if i % 2 == 0 else "no"
        auth_phrase = _choice(row_seed + "-auth", AUTHORIZED_CUES[authorized_val])
        # For template 4 we need the phrase capitalised.
        auth_phrase_cap = auth_phrase.capitalize()

        # Pick a template.
        tmpl = _choice(row_seed + "-tmpl", TEMPLATES)
        input_text = tmpl.format(
            expenditure=exp_name,
            amount=amount_str,
            budget=budget_str,
            auth_phrase=auth_phrase,
            auth_phrase_cap=auth_phrase_cap
        )

        # Build the facts dictionary – numbers as plain JSON numbers (no formatting).
        facts = {
            "expenditure": exp_name,
            "amount": amount_val,
            "budget_remaining": budget_val,
            "authorized": authorized_val
        }

        # Generate a unique id – 12 hex characters are safe and within the 1‑40 limit.
        uid_hash = hashlib.sha256(f"{seed}-{i}-id".encode()).hexdigest()[:12]
        row_id = f"v-{uid_hash}"

        rows.append({
            "id": row_id,
            "sample_no": 12,
            "input": input_text,
            "facts": facts
        })
    return rows

# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate validation cases for the Food Service Managers family.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, default=10, help="Number of rows per sample_no (default 10)")
    args = parser.parse_args()

    rows = generate_rows(args.seed, args.per_task)
    for row in rows:
        json.dump(row, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")

if __name__ == "__main__":
    main()
