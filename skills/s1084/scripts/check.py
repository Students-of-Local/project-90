#!/usr/bin/env python3
"""Two-layer checker for s1084 customer correspondence."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DIRECTIONS = {"customer_owes_bank", "bank_owes_customer", "none"}
ACTIONS = {"call_branch", "deposit_funds", "sign_affidavit", "no_action", "visit_branch"}
MAIL = {"first_class", "certified", "priority"}
STATUS = {"returned", "outstanding", "resolved"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_output(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output one JSON object only."]
    try:
        return json.loads(text), []
    except json.JSONDecodeError:
        return None, ["FIX: Output is not valid JSON."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse_output(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    fixes: list[str] = []
    for key in ("addressee", "subject", "body_paragraphs", "discrepancy_summary",
                "unpaid_items", "requested_action", "enclosures", "mailing"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if fixes:
        return fixes
    ds = obj["discrepancy_summary"]
    if not isinstance(ds, dict) or ds.get("direction") not in DIRECTIONS:
        fixes.append("FIX: direction must be customer_owes_bank, bank_owes_customer, or none.")
    if obj["requested_action"] not in ACTIONS:
        fixes.append("FIX: requested_action is not an allowed value.")
    mailing = obj["mailing"]
    if not isinstance(mailing, dict) or mailing.get("mail_class") not in MAIL:
        fixes.append("FIX: mail_class must be first_class, certified, or priority.")
    elif not DATE_RE.match(str(mailing.get("send_by", ""))):
        fixes.append("FIX: send_by must be YYYY-MM-DD.")
    for it in obj["unpaid_items"]:
        if not isinstance(it, dict):
            fixes.append("FIX: Each unpaid item must be an object.")
            continue
        if not DATE_RE.match(str(it.get("item_date", ""))):
            fixes.append("FIX: item_date must be YYYY-MM-DD.")
        if it.get("status") not in STATUS:
            fixes.append("FIX: unpaid item status must be returned, outstanding, or resolved.")
    return fixes


def _num_eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj["addressee"] != exp["addressee"]:
        errors.append("FAIL: addressee mismatch.")
    if obj["subject"] != exp["subject"]:
        errors.append("FAIL: subject mismatch.")
    if obj["body_paragraphs"] != exp["body_paragraphs"]:
        errors.append("FAIL: body_paragraphs mismatch.")
    eds, xds = obj["discrepancy_summary"], exp["discrepancy_summary"]
    for k in ("account_last4", "direction"):
        if type(eds.get(k)) is not type(xds[k]) or eds.get(k) != xds[k]:
            errors.append(f"FAIL: discrepancy_summary.{k} mismatch.")
    for k in ("statement_balance", "ledger_balance", "difference"):
        if not _num_eq(eds.get(k), xds[k]):
            errors.append(f"FAIL: discrepancy_summary.{k} mismatch.")
    if obj["unpaid_items"] != exp["unpaid_items"]:
        errors.append("FAIL: unpaid_items mismatch.")
    if obj["requested_action"] != exp["requested_action"]:
        errors.append("FAIL: requested_action mismatch.")
    if obj["enclosures"] != exp["enclosures"]:
        errors.append("FAIL: enclosures mismatch.")
    if obj["mailing"] != exp["mailing"]:
        errors.append("FAIL: mailing mismatch.")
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
