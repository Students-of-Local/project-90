#!/usr/bin/env python3
"""Development case generator for the cms1500-claim skill.

Usage: python3 -I gen_dev.py --seed S --per-task N
Prints one JSON object per line: {"id", "sample_no", "input", "expected"}.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_UP

SAMPLE_NOS = [773, 861]

FIRST_NAMES = ["Alder", "Brin", "Corra", "Delno", "Elsa", "Fenn", "Garo", "Hesk", "Ilka", "Jorn", "Kasi", "Lumen"]
LAST_NAMES = ["Varga", "Thorne", "Okafor", "Mendels", "Quill", "Rasmi", "Sandoval", "Teller", "Uyen", "Wendt"]
PAYERS = ["Northwind Health Plan", "Harbor Mutual", "Pinecrest Medicare Advantage", "Stonebridge PPO", "Riverbend Assurance"]
CPT_CODES = ["99213", "99214", "99203", "36415", "85025", "80053", "93000", "71046", "97110", "90471"]
COPAY_RATES = ["0.10", "0.15", "0.20", "0.25", "0.05"]


def _h(seed: int, n: int, salt: str) -> int:
    digest = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(digest, 16)


def _pick(seq, seed, n, salt):
    return seq[_h(seed, n, salt) % len(seq)]


def _money(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def _date(seed: int, n: int) -> str:
    year = 2023 + _h(seed, n, "y") % 3
    month = 1 + _h(seed, n, "m") % 12
    day = 1 + _h(seed, n, "d") % 28
    return f"{year:04d}-{month:02d}-{day:02d}"


def _build_case(seed: int, sample_no: int, n: int) -> dict:
    tag = f"{seed}-{sample_no}-{n}"
    first = _pick(FIRST_NAMES, seed, n, "fn" + tag)
    last = _pick(LAST_NAMES, seed, n, "ln" + tag)
    patient = f"{last}, {first}"
    payer = _pick(PAYERS, seed, n, "payer" + tag)
    dos = _date(seed, n)
    num_lines = 1 + _h(seed, n, "nl" + tag) % 4
    lines = []
    total_cents = 0
    for i in range(num_lines):
        cpt = _pick(CPT_CODES, seed, n, f"cpt{i}" + tag)
        cents = 2000 + _h(seed, n, f"chg{i}" + tag) % 30000
        total_cents += cents
        lines.append({"cpt": cpt, "charge": _money(cents)})
    rate = Decimal(_pick(COPAY_RATES, seed, n, "rate" + tag))
    copay = (Decimal(total_cents) / 100 * rate).quantize(Decimal("0.01"), ROUND_HALF_UP)
    copay_s = f"{copay:.2f}"
    total_s = _money(total_cents)
    case_input = {
        "patient": patient,
        "payer": payer,
        "date_of_service": dos,
        "copay_rate": str(rate),
        "procedures": [{"cpt": l["cpt"], "charge": l["charge"]} for l in lines],
    }
    expected = {
        "patient": patient,
        "payer": payer,
        "date_of_service": dos,
        "lines": lines,
        "total_charge": total_s,
        "patient_copay": copay_s,
    }
    return {"input": case_input, "expected": expected}


def generate(seed: int, per_task: int) -> list[dict]:
    rows = []
    seen = set()
    for sample_no in SAMPLE_NOS:
        produced = 0
        n = 0
        while produced < per_task:
            built = _build_case(seed, sample_no, n)
            key = json.dumps(built["input"], sort_keys=True).lower()
            n += 1
            if key in seen:
                continue
            seen.add(key)
            rows.append({
                "id": f"d-s{seed}-t{sample_no}-{produced:02d}",
                "sample_no": sample_no,
                "input": built["input"],
                "expected": built["expected"],
            })
            produced += 1
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
