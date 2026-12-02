#!/usr/bin/env python3
"""Two-layer checker for s0221 (audit findings report)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TOP_KEYS = ["client", "period", "area", "materiality", "items_tested", "exception_count",
            "exception_rate_pct", "total_overstatement", "total_understatement",
            "conclusion", "item_results"]
ITEM_KEYS = ["ref", "condition", "direction", "misstatement", "significance", "recommendation"]
AREAS = ["accounts_payable", "accounts_receivable", "inventory", "payroll", "fixed_assets"]
CONCLUSIONS = ["no_exceptions", "exceptions_immaterial", "misstatement_material"]
REC = {
    "none": "none",
    "no_support": "obtain_support",
    "wrong_period": "correct_cutoff",
    "amount_mismatch": "correct_amount",
    "no_approval": "enforce_approval",
    "duplicate": "reverse_duplicate",
}
DIRS = ["none", "overstated", "understated"]
SIGS = ["none", "minor", "notable", "material"]


def _isint(v: Any) -> bool:
    return type(v) is int


def _isnum(v: Any) -> bool:
    return type(v) in (int, float) and math.isfinite(v)


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, ["FIX: Output is empty."]
    if s.startswith("```"):
        return None, ["FIX: Remove the ``` fences; output only the JSON object."]
    try:
        obj = json.loads(s)
    except Exception:
        return None, ["FIX: Output is not valid JSON (one object, nothing before or after it)."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be one JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    obj, errs = _parse(output)
    if errs:
        return errs
    if sorted(obj.keys()) != sorted(TOP_KEYS):
        return ["FIX: Top-level keys must be exactly: " + ", ".join(TOP_KEYS) + "."]
    for k in ("client", "period"):
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a string.")
        elif obj[k] not in text:
            fixes.append(f"FIX: {k} must be copied exactly as written in the input.")
    if obj["area"] not in AREAS:
        fixes.append("FIX: area must be one of " + ", ".join(AREAS) + ".")
    if obj["conclusion"] not in CONCLUSIONS:
        fixes.append("FIX: conclusion must be one of " + ", ".join(CONCLUSIONS) + ".")
    for k in ("materiality", "items_tested", "exception_count", "total_overstatement", "total_understatement"):
        if not _isint(obj[k]):
            fixes.append(f"FIX: {k} must be a whole number (no quotes, commas or $).")
    if not _isnum(obj["exception_rate_pct"]):
        fixes.append("FIX: exception_rate_pct must be a number.")
    if not isinstance(obj["item_results"], list):
        fixes.append("FIX: item_results must be an array.")
    if fixes:
        return fixes
    m = obj["materiality"]
    if m <= 0 or str(m) not in text.replace(",", ""):
        fixes.append("FIX: materiality must be the materiality threshold from the input, digits only.")
    rows = obj["item_results"]
    if not rows:
        return fixes + ["FIX: item_results must have one entry per schedule row."]
    over = under = exc = 0
    for i, r in enumerate(rows):
        tag = f"item_results[{i}]"
        if not isinstance(r, dict) or sorted(r.keys()) != sorted(ITEM_KEYS):
            fixes.append(f"FIX: {tag} must have exactly keys: " + ", ".join(ITEM_KEYS) + ".")
            continue
        if not isinstance(r["ref"], str) or r["ref"] not in text:
            fixes.append(f"FIX: {tag}.ref must be copied exactly from the input.")
        if r["condition"] not in REC:
            fixes.append(f"FIX: {tag}.condition must be one of " + ", ".join(REC) + ".")
            continue
        if r["direction"] not in DIRS:
            fixes.append(f"FIX: {tag}.direction must be one of " + ", ".join(DIRS) + ".")
            continue
        if r["significance"] not in SIGS:
            fixes.append(f"FIX: {tag}.significance must be one of " + ", ".join(SIGS) + ".")
            continue
        if not _isint(r["misstatement"]) or r["misstatement"] < 0:
            fixes.append(f"FIX: {tag}.misstatement must be a whole number >= 0 without sign.")
            continue
        if r["recommendation"] != REC[r["condition"]]:
            fixes.append(f"FIX: {tag}.recommendation for {r['condition']} must be {REC[r['condition']]}.")
        mis = r["misstatement"]
        if r["condition"] == "none":
            if r["direction"] != "none" or mis != 0 or r["significance"] != "none":
                fixes.append(f"FIX: {tag} has condition none, so direction none, misstatement 0, significance none.")
            continue
        exc += 1
        if r["direction"] == "overstated":
            over += mis
        elif r["direction"] == "understated":
            under += mis
        elif mis != 0:
            fixes.append(f"FIX: {tag} direction none requires misstatement 0.")
        if mis == 0 and r["direction"] != "none":
            fixes.append(f"FIX: {tag} misstatement 0 requires direction none.")
        sig = "material" if mis >= m else ("notable" if mis * 2 >= m else "minor")
        if r["significance"] != sig:
            fixes.append(f"FIX: {tag}.significance should be {sig} (misstatement {mis}, materiality {m}).")
    if fixes:
        return fixes
    n = len(rows)
    if obj["items_tested"] != n:
        fixes.append(f"FIX: items_tested must equal the number of item_results ({n}).")
    if obj["exception_count"] != exc:
        fixes.append(f"FIX: exception_count must be {exc} (rows whose condition is not none).")
    rate = float((Decimal(exc * 100) / Decimal(n)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    if abs(obj["exception_rate_pct"] - rate) > 0.001:
        fixes.append(f"FIX: exception_rate_pct should be {rate} (exceptions x 100 / items, 1 decimal).")
    if obj["total_overstatement"] != over:
        fixes.append(f"FIX: total_overstatement should be {over}.")
    if obj["total_understatement"] != under:
        fixes.append(f"FIX: total_understatement should be {under}.")
    if exc == 0:
        concl = "no_exceptions"
    elif over + under >= m:
        concl = "misstatement_material"
    else:
        concl = "exceptions_immaterial"
    if obj["conclusion"] != concl:
        fixes.append(f"FIX: conclusion should be {concl} (over + under = {over + under}, materiality {m}).")
    return fixes


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict) or sorted(exp) != sorted(got):
            out.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", out)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(exp) != len(got):
            out.append(f"FAIL: {path} list differs.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", out)
    elif isinstance(exp, bool):
        if got is not exp:
            out.append(f"FAIL: {path} differs.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append(f"FAIL: {path} differs.")
    elif type(exp) is int:
        if not _isint(got) or got != exp:
            out.append(f"FAIL: {path} differs.")
    elif isinstance(exp, float):
        if not _isnum(got) or abs(got - exp) > 0.001:
            out.append(f"FAIL: {path} differs.")
    else:
        if got != exp:
            out.append(f"FAIL: {path} differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer unreadable."]
    obj, errs = _parse(output)
    if errs:
        return errs
    out: list[str] = []
    _cmp(exp, obj, "answer", out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
