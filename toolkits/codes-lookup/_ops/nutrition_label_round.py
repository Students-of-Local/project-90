"""Pure-code deterministic solver for nutrition-label-rounding (21 CFR 101.9(c) & (d)(7)(ii))."""
from __future__ import annotations

import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402

REQUIRED_INPUTS = ["nutrients_per_serving", "population", "dv_basis"]

DRVS = {
    "total_fat_g": Decimal("78"),
    "saturated_fat_g": Decimal("20"),
    "cholesterol_mg": Decimal("300"),
    "sodium_mg": Decimal("2300"),
    "total_carbohydrate_g": Decimal("275"),
    "dietary_fiber_g": Decimal("28"),
    "added_sugars_g": Decimal("50"),
    "protein_g": Decimal("50"),
}


def _r_inc(x: Decimal, inc: Decimal) -> Decimal:
    return (x / inc).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * inc


def _num(d: Decimal) -> int | float:
    return int(d) if d == d.to_integral_value() else float(d)


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    raw = case_input["nutrients_per_serving"]
    d = {k: Decimal(str(v)) for k, v in raw.items()}

    def r_cal(x: Decimal) -> int:
        if x < Decimal("5"):
            return 0
        return int(_r_inc(x, Decimal("5") if x <= Decimal("50") else Decimal("10")))

    def r_fat(x: Decimal) -> int | float:
        if x < Decimal("0.5"):
            return 0
        if x < Decimal("5"):
            return _num(_r_inc(x, Decimal("0.5")))
        return int(_r_inc(x, Decimal("1")))

    def r_chol(x: Decimal) -> int | str:
        if x < Decimal("2"):
            return 0
        if x < Decimal("5"):
            return "<5"
        return int(_r_inc(x, Decimal("5")))

    def r_sod(x: Decimal) -> int:
        if x < Decimal("5"):
            return 0
        return int(_r_inc(x, Decimal("5") if x <= Decimal("140") else Decimal("10")))

    def r_g1(x: Decimal) -> int | str:
        if x < Decimal("0.5"):
            return 0
        if x < Decimal("1"):
            return "<1"
        return int(_r_inc(x, Decimal("1")))

    declared = {
        "calories": r_cal(d["calories"]),
        "total_fat_g": r_fat(d["total_fat_g"]),
        "saturated_fat_g": r_fat(d["saturated_fat_g"]),
        "trans_fat_g": r_fat(d["trans_fat_g"]),
        "cholesterol_mg": r_chol(d["cholesterol_mg"]),
        "sodium_mg": r_sod(d["sodium_mg"]),
        "total_carbohydrate_g": r_g1(d["total_carbohydrate_g"]),
        "dietary_fiber_g": r_g1(d["dietary_fiber_g"]),
        "total_sugars_g": r_g1(d["total_sugars_g"]),
        "added_sugars_g": r_g1(d["added_sugars_g"]),
        "protein_g": r_g1(d["protein_g"]),
    }
    percent_dv = {
        f"{k.rsplit('_', 1)[0]}_pct_dv": int(((d[k] / drv) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        for k, drv in DRVS.items()
    }
    return json.dumps({"declared": declared, "percent_dv": percent_dv}, sort_keys=True)
