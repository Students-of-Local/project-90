"""Synthetic generator for budget-variance (promoted from f2f04a7b registry/tasks.json row)."""
from __future__ import annotations

import random
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "budget-variance"
STANDARD_REF = "Exact integer-cent budget variance arithmetic (ISO 4217 USD cents + Decimal ROUND_HALF_UP)"
SOURCE_URL = "https://www.iso.org/iso-4217-currency-codes.html"
SOURCE_VERSION = "Exact cent arithmetic (promoted from f2f04a7b registry row)"
LICENSE_STR = "MIT (synthetic monthly budget generator)"

PUB_CATS = ["Groceries", "Utilities", "Transit", "Dining", "Insurance", "Internet", "Supplies"]
SEAL_CATS = ["Housing", "Fuel", "Healthcare", "Childcare", "Telecom", "Repairs", "Subscriptions"]


def compute_variance(month: str, categories: list[dict[str, Any]]) -> dict[str, Any]:
    items = []
    tp = ta = 0
    for c in categories:
        p = int(c["planned_cents"])
        a = int(c["actual_cents"])
        v = a - p
        pct = float((Decimal(v) * Decimal(100) / Decimal(p)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        st = "over" if v > 0 else ("under" if v < 0 else "on_budget")
        items.append({"category": c["category"], "planned_cents": p, "actual_cents": a, "variance_cents": v, "variance_pct": pct, "status": st})
        tp += p
        ta += a
    tv = ta - tp
    tpct = float((Decimal(tv) * Decimal(100) / Decimal(tp)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return {
        "month": month,
        "items": items,
        "total_planned_cents": tp,
        "total_actual_cents": ta,
        "total_variance_cents": tv,
        "total_variance_pct": tpct,
    }


def generate_split(split: str, count: int, seed: int, exclude_norm_inputs: set[str] | None = None) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"
    cats_pool = SEAL_CATS if is_sealed else PUB_CATS
    yr = 2025 if is_sealed else 2026

    n_inc = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0
    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts")
        is_inc = len(rows) < n_inc
        month = f"{yr}-{rng.randint(1, 12):02d}"
        chosen = rng.sample(cats_pool, rng.randint(3, 5))
        cats = []
        for name in chosen:
            p = rng.randint(50, 1500) * 100
            delta = rng.choice([0, rng.randint(-12000, 15000)])
            a = max(100, p + delta)
            cats.append({"category": name, "planned_cents": p, "actual_cents": a})

        if is_inc:
            miss = rng.choice([["month"], ["categories"]])
            inp: dict[str, Any] = {
                "month": None if "month" in miss else month,
                "categories": [] if "categories" in miss else cats,
            }
            exp: Any = make_sendback_expected(miss)
            diff = "hard"
        else:
            inp = {"month": month, "categories": cats}
            exp = compute_variance(month, cats)
            diff = "medium"
        nk = normalize_input_key(inp)
        if nk in used:
            continue
        used.add(nk)
        idx += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID, split=split, idx=idx, inp=inp, expected=exp,
                incomplete=is_inc, difficulty=diff, standard_ref=STANDARD_REF,
                generator_path=Path(__file__), seed=seed, source_url=SOURCE_URL,
                source_version=SOURCE_VERSION, license_str=LICENSE_STR,
            )
        )
    return rows
