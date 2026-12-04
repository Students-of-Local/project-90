#!/usr/bin/env python3
"""Two-layer checker for s0066 (compliance review of offering/marketing documents)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ["document_title", "document_type", "audience", "findings", "issue_count", "removal_count", "overall"]
DOC_TYPES = ["offering_document", "marketing_material"]
AUDIENCES = ["retail", "qualified_investors"]
OVERALL = ["approve_for_release", "release_after_changes", "do_not_release"]
ALLOWED = {
    "performance_presentation": ["approve", "revise", "remove"],
    "prohibited_claims": ["remove"],
    "substantiation": ["approve", "revise"],
    "testimonials": ["approve", "revise"],
    "risk_disclosure": ["approve", "revise", "remove"],
    "fees_disclosure": ["approve", "revise"],
    "investor_eligibility": ["approve", "revise"],
    "required_sections": ["approve", "add_section"],
}


def _load(output: str) -> Any:
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    data = _load(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be exactly one JSON object with no fences and no extra text."]
    for k in TOP_KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in data:
        if k not in TOP_KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    text = _text(case_input)
    title = data["document_title"]
    if not isinstance(title, str):
        fixes.append("FIX: document_title must be a string.")
    elif title not in text:
        fixes.append("FIX: document_title must be copied character for character from the input.")
    if data["document_type"] not in DOC_TYPES or not isinstance(data["document_type"], str):
        fixes.append("FIX: document_type must be offering_document or marketing_material.")
    if data["audience"] not in AUDIENCES or not isinstance(data["audience"], str):
        fixes.append("FIX: audience must be retail or qualified_investors.")
    if data["overall"] not in OVERALL or not isinstance(data["overall"], str):
        fixes.append("FIX: overall must be approve_for_release, release_after_changes or do_not_release.")
    findings = data["findings"]
    issues = 0
    removals = 0
    if not isinstance(findings, list) or not findings:
        fixes.append("FIX: findings must be a non-empty array, one entry per labeled item in input order.")
        findings = []
    seen = set()
    for i, f in enumerate(findings):
        tag = f"findings[{i}]"
        if not isinstance(f, dict) or sorted(f.keys()) != ["decision", "ref", "rule_area"]:
            fixes.append(f"FIX: {tag} must have exactly the keys ref, rule_area, decision.")
            continue
        ref, area, dec = f["ref"], f["rule_area"], f["decision"]
        if not isinstance(ref, str) or ref not in text:
            fixes.append(f"FIX: {tag}.ref must be an item label copied exactly from the input.")
        elif ref in seen:
            fixes.append(f"FIX: {tag}.ref '{ref}' is listed twice.")
        else:
            seen.add(ref)
        if not isinstance(area, str) or area not in ALLOWED:
            fixes.append(f"FIX: {tag}.rule_area is not an allowed value.")
            continue
        if not isinstance(dec, str) or dec not in ALLOWED[area]:
            fixes.append(f"FIX: {tag}.decision '{dec}' is not possible for rule_area '{area}'; allowed: {', '.join(ALLOWED[area])}.")
            continue
        if dec != "approve":
            issues += 1
        if dec == "remove":
            removals += 1
        if dec == "remove" and area == "risk_disclosure" and data["document_type"] == "marketing_material":
            fixes.append(f"FIX: {tag}: downplayed risk in a marketing_material is revise, not remove.")
        if dec == "remove" and area == "performance_presentation" and data["audience"] == "qualified_investors":
            fixes.append(f"FIX: {tag}: a hypothetical projection for qualified_investors is revise, not remove.")
        if dec == "revise" and area == "performance_presentation" and data["audience"] == "retail":
            pass
        if dec == "revise" and area == "risk_disclosure" and data["document_type"] == "offering_document":
            fixes.append(f"FIX: {tag}: downplayed risk in an offering_document is remove, not revise.")
    if not _is_int(data["issue_count"]) or data["issue_count"] != issues:
        fixes.append(f"FIX: issue_count must be the number of findings whose decision is not approve ({issues}).")
    if not _is_int(data["removal_count"]) or data["removal_count"] != removals:
        fixes.append(f"FIX: removal_count must be the number of findings whose decision is remove ({removals}).")
    if data["overall"] in OVERALL:
        want = "do_not_release" if removals else ("release_after_changes" if issues else "approve_for_release")
        if data["overall"] != want:
            fixes.append(f"FIX: overall must be {want} for these findings.")
    return fixes


def _cmp(path: str, exp: Any, got: Any, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} entries.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(f"{path}[{i}]", e, g, errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        for k in exp:
            if k not in got:
                errs.append(f"FAIL: {path}.{k} is missing.")
            else:
                _cmp(f"{path}.{k}", exp[k], got[k], errs)
        for k in got:
            if k not in exp:
                errs.append(f"FAIL: {path}.{k} is not expected.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    if isinstance(expected, dict) and "answer" in expected and "findings" not in expected:
        expected = expected["answer"]
    data = _load(output) if isinstance(output, str) else None
    if data is None:
        errors.append("FAIL: output is not valid JSON.")
        return errors
    _cmp("$", expected, data, errors)
    return errors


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
