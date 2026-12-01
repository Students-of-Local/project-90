#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_validation.py

Generates blind validation cases for the *Wind Energy Operations Managers* family.
The script is deterministic – choices are derived from SHA‑256 hashes of the
provided seed and the row index – and conforms to the strict contract described
in the problem statement.

Usage:
    python3 -I gen_validation.py --seed SEED --per-task N

It prints exactly N JSON objects (one per line) for the single task with
``sample_no`` 71.  Each object contains:
    * ``id`` – a unique identifier beginning with ``v-``.
    * ``sample_no`` – the task’s sample number (71).
    * ``input`` – free‑form text that *states* every fact required by the schema.
    * ``facts`` – a JSON object matching the schema, with only the required keys.
"""

import argparse
import hashlib
import json
import sys
from itertools import islice

# ---------------------------------------------------------------------------
# Deterministic helper functions (no ``random`` module as per the contract)
# ---------------------------------------------------------------------------

def deterministic_hash(seed: str, index: int) -> str:
    """Return a hexadecimal SHA‑256 hash derived from ``seed`` and ``index``.

    The function is the only source of pseudo‑randomness – the hash is
    deterministic for a given seed and index.
    """
    h = hashlib.sha256(f"{seed}-{index}".encode()).hexdigest()
    return h

def deterministic_int(hash_hex: str, mod: int) -> int:
    """Convert the first eight hex digits of ``hash_hex`` to an int and take ``mod``.
    """
    return int(hash_hex[:8], 16) % mod

def format_cost(value: int) -> str:
    """Return ``value`` as a string, adding a thousands separator when appropriate.
    The output may be used directly inside the ``input`` sentence.
    """
    return f"{value:,}" if value >= 1000 else str(value)

# ---------------------------------------------------------------------------
# Main generation routine
# ---------------------------------------------------------------------------

def generate_rows(seed: str, per_task: int):
    """Yield one JSON‑serialisable dict for each validation row.

    The family contains a single task with ``sample_no`` 71.  For each row we
    create a distinct site name, two line items (one *repair* and one
    *preventive maintenance*), and a contingency percentage.  Layout, wording,
    and numeric formatting vary deterministically across rows.
    """
    # Fixed phrase pools – the ``x-cues`` values from the schema are respected.
    repair_phrases = ["repair", "repair work", "repair of"]
    preventive_phrases = ["preventive maintenance", "preventive"]
    contingency_phrases = ["contingency of", "contingency", "add a contingency of"]

    for i in range(per_task):
        h = deterministic_hash(seed, i)
        h_int = int(h[:8], 16)

        # ---- Facts ----------------------------------------------------------------
        # Unique site name – guarantees distinct ``input`` after normalisation.
        site = f"Wind Farm {i + 1}"

        # Quantities and costs – simple deterministic arithmetic to stay within
        # reasonable bounds while providing variety.
        qty_repair = (h_int // 3 % 9) + 1          # 1‑9 units
        qty_prevent = (h_int // 7 % 7) + 1          # 1‑7 units
        cost_repair = ((h_int // 11) % 4500) + 500   # $500‑$4999
        cost_prevent = ((h_int // 13) % 3500) + 300 # $300‑$3799

        contingency = ((h_int // 17) % 15) + 5       # 5‑19 percent

        items = [
            {
                "category": "repair",
                "quantity": qty_repair,
                "unit_cost": cost_repair,
            },
            {
                "category": "preventive_maintenance",
                "quantity": qty_prevent,
                "unit_cost": cost_prevent,
            },
        ]

        facts = {
            "site": site,
            "items": items,
            "contingency_percent": contingency,
        }

        # ---- Input text -----------------------------------------------------------
        # Choose phrasing variants based on the hash.
        rp = repair_phrases[h_int % len(repair_phrases)]
        pp = preventive_phrases[(h_int // 3) % len(preventive_phrases)]
        cp = contingency_phrases[(h_int // 9) % len(contingency_phrases)]

        # Build the two item fragments.
        repair_frag = f"{rp} {qty_repair} units at ${format_cost(cost_repair)} each"
        preventive_frag = f"{pp} {qty_prevent} units at ${format_cost(cost_prevent)} each"

        # Randomise the order of the two fragments.
        if (h_int // 5) % 2 == 0:
            items_sentence = f"{repair_frag} and {preventive_frag}"
        else:
            items_sentence = f"{preventive_frag} and {repair_frag}"

        # Contingency formatting – either "5%" or "5 percent".
        if "percent" in cp:
            cont_value = f"{contingency} percent"
        else:
            cont_value = f"{contingency}%"
        contingency_sentence = f"{cp} {cont_value}."

        # Assemble the complete free‑form input.  Vary the leading clause.
        if (h_int // 2) % 2 == 0:
            input_text = f"At {site}, we need to {items_sentence}. {contingency_sentence}"
        else:
            input_text = f"{site}: {items_sentence}. {contingency_sentence}"

        # ---- Identifier ------------------------------------------------------------
        # Build a short unique identifier that satisfies the regex constraints.
        uniq_suffix = h[:6]
        row_id = f"v-{i+1:02d}-{uniq_suffix}"

        yield {
            "id": row_id,
            "sample_no": 71,
            "input": input_text,
            "facts": facts,
        }


def main():
    parser = argparse.ArgumentParser(description="Generate blind validation cases.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of rows per task (N)")
    args = parser.parse_args()

    for row in generate_rows(args.seed, args.per_task):
        # Ensure each line is a single compact JSON object.
        json.dump(row, sys.stdout, separators=(",", ":"))
        sys.stdout.write("\n")

if __name__ == "__main__":
    main()
