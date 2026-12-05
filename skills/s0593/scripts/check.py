#!/usr/bin/env python3
"""Two-layer checker for s0593 (recommend acceptance/rejection of claims or settlements).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime plus exact comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "claim_number", "matter_type", "requirement_findings", "precedent_effects",
    "consent_on_file", "within_cap", "meets_floor", "floor_amount",
    "recommendation", "recommended_amount",
]
MATTERS = ("benefit_claim", "compromise_settlement")
RESULTS = ("met", "not_met")
EFFECTS = ("supports_acceptance", "supports_rejection", "not_controlling")
YN = ("yes", "no")
RECS = ("accept", "accept_reduced_to_cap", "reject", "approve_settlement", "disapprove_settlement")
CLAIM_RECS = ("accept", "accept_reduced_to_cap", "reject")
SETTLE_RECS = ("approve_settlement", "disapprove_settlement")


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(case_input)


def _numbers(text: str) -> set:
    out = set()
    for m in re.findall(r"\d[\d,]*", text):
        m = m.rstrip(",").replace(",", "")
        if m.isdigit():
            out.add(int(m))
    return out


def _percents(text: str) -> set:
    out = set()
    for m in re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", text):
        f = float(m)
        if f.is_integer():
            out.add(int(f))
    return out


def _parse(output: str):
    text = output.strip() if isinstance(output, str) else ""
    if not text:
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    if text.startswith("```"):
        return None, ["FIX: Remove the ``` fences; output only the JSON object."]
    try:
        obj = json.loads(text)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Output exactly one JSON object and no other text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object with the required keys."]
    return obj, []


def _shape(obj: dict) -> list:
    fx: list = []
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fx.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fx.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if missing:
        return fx
    if not isinstance(obj["claim_number"], str):
        fx.append("FIX: claim_number must be a string.")
    for key, allowed in (("matter_type", MATTERS), ("consent_on_file", YN), ("within_cap", YN),
                         ("meets_floor", YN), ("recommendation", RECS)):
        v = obj[key]
        if not isinstance(v, str) or v not in allowed:
            fx.append("FIX: %s must be one of %s." % (key, ", ".join(allowed)))
    for key in ("floor_amount", "recommended_amount"):
        v = obj[key]
        if not _is_int(v) or v < 0:
            fx.append("FIX: %s must be a whole number (no quotes, commas or $), 0 or more." % key)
    for key, sub, allowed in (("requirement_findings", "result", RESULTS),
                              ("precedent_effects", "effect", EFFECTS)):
        arr = obj[key]
        if not isinstance(arr, list):
            fx.append("FIX: %s must be a list." % key)
            continue
        for i, item in enumerate(arr):
            if not isinstance(item, dict) or set(item.keys()) != {"citation", sub}:
                fx.append("FIX: %s item %d must have exactly the keys citation and %s." % (key, i + 1, sub))
                continue
            if not isinstance(item["citation"], str):
                fx.append("FIX: %s item %d citation must be a string." % (key, i + 1))
            if not isinstance(item[sub], str) or item[sub] not in allowed:
                fx.append("FIX: %s item %d %s must be one of %s." % (key, i + 1, sub, ", ".join(allowed)))
    return fx


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fx = _parse(output)
    if obj is None:
        return fx
    fx = _shape(obj)
    if fx:
        return fx
    text = _text(case_input)
    nums = _numbers(text)

    if obj["claim_number"] not in text:
        fx.append("FIX: claim_number must be copied exactly as written in the file.")
    if not obj["requirement_findings"]:
        fx.append("FIX: requirement_findings must list every legal test in the file.")
    if not obj["precedent_effects"]:
        fx.append("FIX: precedent_effects must list every precedent decision in the file.")
    for key in ("requirement_findings", "precedent_effects"):
        for item in obj[key]:
            if item["citation"] not in text:
                fx.append("FIX: citation '%s' is not copied exactly from the file." % item["citation"])

    mt = obj["matter_type"]
    rec = obj["recommendation"]
    amt = int(obj["recommended_amount"])
    floor = int(obj["floor_amount"])
    all_met = all(f["result"] == "met" for f in obj["requirement_findings"])
    rejecting = any(e["effect"] == "supports_rejection" for e in obj["precedent_effects"])
    within = obj["within_cap"] == "yes"
    floor_ok = obj["meets_floor"] == "yes"

    if mt == "benefit_claim":
        if rec not in CLAIM_RECS:
            fx.append("FIX: a benefit_claim recommendation must be accept, accept_reduced_to_cap or reject.")
        else:
            if not all_met or rejecting:
                want = "reject"
            elif not within:
                want = "accept_reduced_to_cap"
            else:
                want = "accept"
            if rec != want:
                fx.append("FIX: from your own findings the recommendation should be %s (any not_met test or supports_rejection -> reject; else within_cap no -> accept_reduced_to_cap; else accept)." % want)
    else:
        if rec not in SETTLE_RECS:
            fx.append("FIX: a compromise_settlement recommendation must be approve_settlement or disapprove_settlement.")
        else:
            ok = all_met and not rejecting and obj["consent_on_file"] == "yes" and within and floor_ok
            want = "approve_settlement" if ok else "disapprove_settlement"
            if rec != want:
                fx.append("FIX: from your own findings the recommendation should be %s (approve only if every test met, no supports_rejection, consent yes, within_cap yes, meets_floor yes)." % want)

    if rec in ("reject", "disapprove_settlement"):
        if amt != 0:
            fx.append("FIX: recommended_amount must be 0 when the recommendation is %s." % rec)
    else:
        if amt <= 0:
            fx.append("FIX: recommended_amount must be the dollars to pay (above 0) when the recommendation is %s." % rec)
        elif amt not in nums:
            fx.append("FIX: recommended_amount %d is not a figure in the file; use the amount at issue, or the cap for accept_reduced_to_cap (no commas)." % amt)
        if rec in ("accept", "approve_settlement"):
            if not within:
                fx.append("FIX: within_cap is no, so the amount cannot be accepted in full.")
            if (amt >= floor) != floor_ok:
                fx.append("FIX: meets_floor must be yes exactly when the amount at issue >= floor_amount.")

    pcts = _percents(text)
    if pcts and nums:
        if not any(cap * p == floor * 100 for cap in nums for p in pcts):
            fx.append("FIX: floor_amount must equal award cap x floor percent / 100 (for example 25000 x 60 / 100 = 15000).")
    return fx


def _same(exp: Any, got: Any, path: str, diffs: list) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            diffs.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            diffs.append("FAIL: %s has the wrong keys." % path)
            return
        for k in exp:
            _same(exp[k], got[k], path + "." + k, diffs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            diffs.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _same(e, g, "%s[%d]" % (path, i), diffs)
    elif isinstance(exp, bool):
        if got is not exp:
            diffs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            diffs.append("FAIL: %s has the wrong type." % path)
        elif isinstance(exp, int) and not _is_int(got):
            diffs.append("FAIL: %s must be a whole number." % path)
        elif abs(float(exp) - float(got)) > 1e-9:
            diffs.append("FAIL: %s is %s, expected %s." % (path, got, exp))
    else:
        if not isinstance(got, str) or got != exp:
            diffs.append("FAIL: %s is %r, expected %r." % (path, got, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, perr = _parse(output)
    if obj is None:
        return errors or perr
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    diffs: list = []
    _same(expected, obj, "answer", diffs)
    return errors + diffs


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
