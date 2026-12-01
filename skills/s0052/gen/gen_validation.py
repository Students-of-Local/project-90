#!/usr/bin/env python3
"""Validation case generator for family s0052.

Usage:
    python3 -I gen_validation.py --seed SEED --per-task N

The script prints N JSON lines, each representing a validation case for the
single task (sample_no 52) defined in the family description.  The output
conforms to the strict contract described in the problem statement.
"""

import argparse
import hashlib
import json
import sys
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# Helper deterministic pseudo‑random functions (no random module allowed)
# ---------------------------------------------------------------------------

def _hash_bytes(key: str) -> bytes:
    """Return SHA‑256 digest of the given key string."""
    return hashlib.sha256(key.encode()).digest()


def _choice(key: str, options: List[Any]) -> Any:
    """Deterministically choose an element from *options* using *key*.

    The function hashes *key* and selects an index modulo the length of the
    options list.  It is used throughout the generator to obtain reproducible
    selections without importing ``random``.
    """
    if not options:
        raise ValueError("empty options list")
    h = _hash_bytes(key)
    idx = int.from_bytes(h, "big") % len(options)
    return options[idx]


def _int_in_range(key: str, low: int, high: int) -> int:
    """Deterministically return an integer in the inclusive range [low, high]."""
    h = _hash_bytes(key)
    return low + (int.from_bytes(h, "big") % (high - low + 1))


# ---------------------------------------------------------------------------
# Data used for generation – synthetic but realistic
# ---------------------------------------------------------------------------

STUDY_NAMES = [
    "Alpha Study",
    "Beta Trial",
    "Gamma Investigation",
    "Delta Project",
    "Epsilon Research",
    "Zeta Initiative",
    "Eta Evaluation",
    "Theta Assessment",
]

CATEGORIES = ["personnel", "supplies", "travel", "overhead"]

CUES = {
    "personnel": ["personnel", "salary", "staff"],
    "supplies": ["supplies", "materials"],
    "travel": ["travel", "mileage"],
    "overhead": ["overhead", "indirect"],
}

# ---------------------------------------------------------------------------
# Input sentence builders – varied phrasing for each category
# ---------------------------------------------------------------------------

LINE_TEMPLATES = {
    "personnel": [
        "{cue} budgeted at ${amount}",
        "Allocated {cue} of ${amount}",
        "Set aside ${amount} for {cue}",
    ],
    "supplies": [
        "{cue} budgeted at ${amount}",
        "Allocated {cue} of ${amount}",
        "Set aside ${amount} for {cue}",
    ],
    "travel": [
        "{cue} budgeted at ${amount}",
        "Allocated {cue} of ${amount}",
        "Set aside ${amount} for {cue}",
    ],
    "overhead": [
        "{cue} budgeted at ${amount}",
        "Allocated {cue} of ${amount}",
        "Set aside ${amount} for {cue}",
    ],
}

DISBURSE_TEMPLATES = {
    "personnel": [
        "Disbursed {cue} of ${amount}",
        "Paid {cue} amounting to ${amount}",
        "Released ${amount} for {cue}",
    ],
    "supplies": [
        "Disbursed {cue} of ${amount}",
        "Paid {cue} amounting to ${amount}",
        "Released ${amount} for {cue}",
    ],
    "travel": [
        "Disbursed {cue} of ${amount}",
        "Paid {cue} amounting to ${amount}",
        "Released ${amount} for {cue}",
    ],
    "overhead": [
        "Disbursed {cue} of ${amount}",
        "Paid {cue} amounting to ${amount}",
        "Released ${amount} for {cue}",
    ],
}


def _format_amount(value: int) -> str:
    """Render a dollar amount with commas (e.g. 12000 -> '12,000')."""
    return f"{abs(value):,}" if value >= 0 else f"-{abs(value):,}"


def generate_row(seed: str, index: int, per_task: int) -> Dict[str, Any]:
    """Generate a single validation row.

    The function follows all constraints described in the problem statement.
    """
    # ---------- study name ----------
    study = _choice(f"{seed}-{index}-study", STUDY_NAMES)

    # ---------- budget lines ----------
    line_cnt = _int_in_range(f"{seed}-{index}-linecnt", 2, 4)
    remaining_cats = list(CATEGORIES)
    lines = []
    line_phrases = []
    for j in range(line_cnt):
        cat = _choice(f"{seed}-{index}-linecat-{j}", remaining_cats)
        remaining_cats.remove(cat)
        amount = _int_in_range(f"{seed}-{index}-lineamt-{j}", 1000, 20000) // 100 * 100
        cue = _choice(f"{seed}-{index}-linecue-{j}", CUES[cat])
        tmpl = _choice(f"{seed}-{index}-linetmpl-{j}", LINE_TEMPLATES[cat])
        phrase = tmpl.format(cue=cue, amount=_format_amount(amount))
        line_phrases.append(phrase)
        lines.append({"category": cat, "budgeted": amount})

    # ---------- disbursements ----------
    disb_cnt = _int_in_range(f"{seed}-{index}-disbcnt", 1, 3)
    # allow repetition of categories – they need not be distinct
    disburs = []
    disb_phrases = []
    for j in range(disb_cnt):
        cat = _choice(f"{seed}-{index}-disbcat-{j}", CATEGORIES)
        base_amt = _int_in_range(f"{seed}-{index}-disbamt-{j}", 500, 15000) // 100 * 100
        # introduce a negative amount on a deterministic subset of rows
        if index % 7 == 0 and j == 0:
            amount = -abs(base_amt)
        else:
            amount = base_amt
        cue = _choice(f"{seed}-{index}-disbcue-{j}", CUES[cat])
        tmpl = _choice(f"{seed}-{index}-disbtmpl-{j}", DISBURSE_TEMPLATES[cat])
        phrase = tmpl.format(cue=cue, amount=_format_amount(amount))
        disb_phrases.append(phrase)
        disburs.append({"category": cat, "amount": amount})

    # ---------- ordering of sections ----------
    order_flag = _int_in_range(f"{seed}-{index}-order", 0, 1)
    if order_flag == 0:
        # lines first, then disbursements
        body_parts = line_phrases + disb_phrases
    else:
        # disbursements first, then lines
        body_parts = disb_phrases + line_phrases

    # Build the free‑form input text.  Use varied punctuation and spacing.
    input_text = f"Study {study} has the following budget. "
    input_text += " ".join(body_parts) + "."

    # ---------- id ----------
    raw_id = _hash_bytes(f"{seed}-{index}-id").hex()[:12]
    case_id = f"v-{raw_id}"

    # ---------- final JSON object ----------
    row = {
        "id": case_id,
        "sample_no": 52,
        "input": input_text,
        "facts": {
            "study": study,
            "lines": lines,
            "disbursements": disburs,
        },
    }
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate validation cases.")
    parser.add_argument("--seed", required=True, help="Deterministic seed string")
    parser.add_argument("--per-task", type=int, required=True, help="Rows per task (N)")
    args = parser.parse_args()

    per = args.per_task
    for i in range(per):
        row = generate_row(args.seed, i, per)
        json.dump(row, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
