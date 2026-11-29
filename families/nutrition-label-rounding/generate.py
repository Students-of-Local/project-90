"""Deterministic generator for nutrition-label-rounding (21 CFR 101.9(c) & (d)(7)(ii)).

Exact normative citations verified from eCFR Title 21 §101.9 (up_to_date_as_of 2026-11-25):
- Calories — 21 CFR 101.9(c)(1): <5 -> 0; 5..50 -> nearest 5; >50 -> nearest 10.
- Total fat — 21 CFR 101.9(c)(2): <0.5g -> 0; 0.5..<5g -> nearest 0.5g; >=5g -> nearest 1g. DRV=78g (§101.9(c)(9)).
- Saturated fat — 21 CFR 101.9(c)(2)(i): <0.5g -> 0; 0.5..<5g -> nearest 0.5g; >=5g -> nearest 1g. DRV=20g (§101.9(c)(9)).
- Trans fat — 21 CFR 101.9(c)(2)(ii): <0.5g -> 0; 0.5..<5g -> nearest 0.5g; >=5g -> nearest 1g. No DRV.
- Cholesterol — 21 CFR 101.9(c)(3): <2mg -> 0; 2..<5mg -> '<5'; >=5mg -> nearest 5mg. DRV=300mg (§101.9(c)(9)).
- Sodium — 21 CFR 101.9(c)(4): <5mg -> 0; 5..140mg -> nearest 5mg; >140mg -> nearest 10mg. DRV=2300mg (§101.9(c)(9)).
- Total carbohydrate — 21 CFR 101.9(c)(6): <0.5g -> 0; 0.5..<1g -> '<1'; >=1g -> nearest 1g. DRV=275g (§101.9(c)(9)).
- Dietary fiber — 21 CFR 101.9(c)(6)(i): <0.5g -> 0; 0.5..<1g -> '<1'; >=1g -> nearest 1g. DRV=28g (§101.9(c)(9)).
- Total sugars — 21 CFR 101.9(c)(6)(ii): <0.5g -> 0; 0.5..<1g -> '<1'; >=1g -> nearest 1g. No DRV.
- Added sugars — 21 CFR 101.9(c)(6)(iii): <0.5g -> 0; 0.5..<1g -> '<1'; >=1g -> nearest 1g. DRV=50g (§101.9(c)(9)).
- Protein — 21 CFR 101.9(c)(7): <0.5g -> 0; 0.5..<1g -> '<1'; >=1g -> nearest 1g. DRV=50g (§101.9(c)(7)(iii)/(c)(9)).
- %DV — 21 CFR 101.9(d)(7)(ii): nearest whole percent from unrounded actual / DRV * 100 (ROUND_HALF_UP).
"""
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

FAMILY_ID = "nutrition-label-rounding"
STANDARD_REF = "21 CFR 101.9(c)(1)-(9) and (d)(7)(ii) Nutrition Labeling Rounding Rules"
SOURCE_URL = "https://www.ecfr.gov/current/title-21/chapter-I/subchapter-B/part-101/subpart-A/section-101.9"
SOURCE_VERSION = "eCFR Title 21 §101.9 up_to_date_as_of 2026-11-25"
LICENSE_STR = "Public Domain (17 U.S.C. 105, U.S. Code of Federal Regulations via eCFR)"

DRVS_ADULTS = {
    "total_fat_g": Decimal("78"),
    "saturated_fat_g": Decimal("20"),
    "cholesterol_mg": Decimal("300"),
    "sodium_mg": Decimal("2300"),
    "total_carbohydrate_g": Decimal("275"),
    "dietary_fiber_g": Decimal("28"),
    "added_sugars_g": Decimal("50"),
    "protein_g": Decimal("50"),
}


def _r_inc(val: Decimal, inc: Decimal) -> Decimal:
    return (val / inc).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * inc


def _num(d: Decimal) -> int | float:
    return int(d) if d == d.to_integral_value() else float(d)


def round_calories(x: Decimal) -> int:
    # 21 CFR 101.9(c)(1)
    if x < Decimal("5"):
        return 0
    if x <= Decimal("50"):
        return int(_r_inc(x, Decimal("5")))
    return int(_r_inc(x, Decimal("10")))


def round_fat(x: Decimal) -> int | float:
    # 21 CFR 101.9(c)(2), (c)(2)(i), (c)(2)(ii)
    if x < Decimal("0.5"):
        return 0
    if x < Decimal("5"):
        return _num(_r_inc(x, Decimal("0.5")))
    return int(_r_inc(x, Decimal("1")))


def round_cholesterol(x: Decimal) -> int | str:
    # 21 CFR 101.9(c)(3)
    if x < Decimal("2"):
        return 0
    if x < Decimal("5"):
        return "<5"
    return int(_r_inc(x, Decimal("5")))


def round_sodium(x: Decimal) -> int:
    # 21 CFR 101.9(c)(4)
    if x < Decimal("5"):
        return 0
    if x <= Decimal("140"):
        return int(_r_inc(x, Decimal("5")))
    return int(_r_inc(x, Decimal("10")))


def round_gram_1(x: Decimal) -> int | str:
    # 21 CFR 101.9(c)(6), (c)(6)(i)-(iii), (c)(7)
    if x < Decimal("0.5"):
        return 0
    if x < Decimal("1"):
        return "<1"
    return int(_r_inc(x, Decimal("1")))


def compute_nutrition(raw: dict[str, float]) -> dict[str, Any]:
    d = {k: Decimal(str(v)) for k, v in raw.items()}
    declared = {
        "calories": round_calories(d["calories"]),
        "total_fat_g": round_fat(d["total_fat_g"]),
        "saturated_fat_g": round_fat(d["saturated_fat_g"]),
        "trans_fat_g": round_fat(d["trans_fat_g"]),
        "cholesterol_mg": round_cholesterol(d["cholesterol_mg"]),
        "sodium_mg": round_sodium(d["sodium_mg"]),
        "total_carbohydrate_g": round_gram_1(d["total_carbohydrate_g"]),
        "dietary_fiber_g": round_gram_1(d["dietary_fiber_g"]),
        "total_sugars_g": round_gram_1(d["total_sugars_g"]),
        "added_sugars_g": round_gram_1(d["added_sugars_g"]),
        "protein_g": round_gram_1(d["protein_g"]),
    }
    percent_dv = {}
    for k, drv in DRVS_ADULTS.items():
        base = k.rsplit("_", 1)[0]
        pct = int(((d[k] / drv) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        percent_dv[f"{base}_pct_dv"] = pct
    return {"declared": declared, "percent_dv": percent_dv}


def _sample_val(rng: random.Random, buckets: list[tuple[float, float]]) -> float:
    lo, hi = rng.choice(buckets)
    return round(rng.uniform(lo, hi), 2)


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"

    n_incomplete = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0

    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts for {split}")

        is_inc = len(rows) < n_incomplete
        # Cover all 21 CFR 101.9(c) threshold buckets explicitly
        raw = {
            "calories": _sample_val(rng, [(0.0, 4.9), (5.0, 50.0), (50.1, 480.0)]),
            "total_fat_g": _sample_val(rng, [(0.0, 0.49), (0.5, 4.99), (5.0, 32.0)]),
            "saturated_fat_g": _sample_val(rng, [(0.0, 0.49), (0.5, 4.99), (5.0, 14.0)]),
            "trans_fat_g": _sample_val(rng, [(0.0, 0.49), (0.5, 2.8)]),
            "cholesterol_mg": _sample_val(rng, [(0.0, 1.99), (2.0, 4.99), (5.0, 135.0)]),
            "sodium_mg": _sample_val(rng, [(0.0, 4.99), (5.0, 140.0), (140.1, 1250.0)]),
            "total_carbohydrate_g": _sample_val(rng, [(0.0, 0.49), (0.5, 0.99), (1.0, 75.0)]),
            "dietary_fiber_g": _sample_val(rng, [(0.0, 0.49), (0.5, 0.99), (1.0, 14.0)]),
            "total_sugars_g": _sample_val(rng, [(0.0, 0.49), (0.5, 0.99), (1.0, 36.0)]),
            "added_sugars_g": _sample_val(rng, [(0.0, 0.49), (0.5, 0.99), (1.0, 28.0)]),
            "protein_g": _sample_val(rng, [(0.0, 0.49), (0.5, 0.99), (1.0, 34.0)]),
        }

        if is_inc:
            miss = rng.choice([["population"], ["dv_basis"], ["nutrients_per_serving"]])
            inp: dict[str, Any] = {
                "nutrients_per_serving": None if "nutrients_per_serving" in miss else raw,
                "population": None if "population" in miss else "adults_and_children_4_plus",
                "dv_basis": None if "dv_basis" in miss else "unrounded_actual",
                "batch_id": f"{'LAB-S' if is_sealed else 'LAB-P'}-{rng.randint(1000,9999)}",
            }
            expected: Any = make_sendback_expected(miss)
            diff = "hard"
        else:
            inp = {
                "nutrients_per_serving": raw,
                "population": "adults_and_children_4_plus",
                "dv_basis": "unrounded_actual",
                "batch_id": f"{'LAB-S' if is_sealed else 'LAB-P'}-{rng.randint(1000,9999)}",
            }
            expected = compute_nutrition(raw)
            has_threshold = (
                raw["calories"] < 5 or raw["cholesterol_mg"] < 5 or raw["total_fat_g"] < 5 or raw["sodium_mg"] <= 140
            )
            diff = "hard" if has_threshold else "medium"

        nk = normalize_input_key(inp)
        if nk in used:
            continue
        used.add(nk)
        idx += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=idx,
                inp=inp,
                expected=expected,
                incomplete=is_inc,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=Path(__file__),
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )
    return rows
