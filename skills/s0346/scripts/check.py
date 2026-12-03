#!/usr/bin/env python3
"""Two-layer checker for s0346 (network documentation record)."""
from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

TOP = ["site", "ticket_id", "doc_mode", "new_revision", "review_due_date",
       "added_count", "updated_count", "retired_count", "entries"]
ENTRY = ["hostname", "mgmt_ip", "section", "doc_action", "diagram_change"]
MODES = ["new_document", "revision_update", "no_update_needed"]
SECTIONS = ["routing", "switching", "security", "wireless", "servers"]
ACTIONS = ["add_entry", "update_entry", "retire_entry", "no_change"]
MONTHS = {"new_document": 3, "revision_update": 6, "no_update_needed": 6}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_IN_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}")


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def _parse(output: str):
    t = output.strip()
    if not t:
        return None, "FIX: Output is empty."
    if t.startswith("```"):
        return None, "FIX: Do not wrap the output in ``` fences; output only the JSON object."
    try:
        return json.loads(t), None
    except Exception:
        return None, "FIX: Output must be exactly one valid JSON object with no text before or after it."


def check_runtime(case_input: Any, output: str) -> list[str]:
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    d, err = _parse(output)
    if err:
        return [err]
    if not isinstance(d, dict):
        return ["FIX: Top level must be a JSON object."]
    fixes: list[str] = []
    for k in TOP:
        if k not in d:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in d:
        if k not in TOP:
            fixes.append(f"FIX: Unknown key '{k}'; remove it.")
    if fixes:
        return fixes
    for k in ("site", "ticket_id", "doc_mode", "review_due_date"):
        if not isinstance(d[k], str):
            fixes.append(f"FIX: '{k}' must be a string.")
    for k in ("new_revision", "added_count", "updated_count", "retired_count"):
        if not _is_int(d[k]) or d[k] < 0:
            fixes.append(f"FIX: '{k}' must be a whole number >= 0 (not a string).")
    if not isinstance(d["entries"], list):
        fixes.append("FIX: 'entries' must be a list.")
    if fixes:
        return fixes
    if d["site"] not in text:
        fixes.append("FIX: 'site' must be copied exactly from the ticket.")
    if d["ticket_id"] not in text:
        fixes.append("FIX: 'ticket_id' must be copied exactly from the ticket.")
    if d["doc_mode"] not in MODES:
        fixes.append("FIX: 'doc_mode' must be new_document, revision_update or no_update_needed.")
    counts = {"add_entry": 0, "update_entry": 0, "retire_entry": 0, "no_change": 0}
    for i, e in enumerate(d["entries"]):
        tag = f"entries[{i}]"
        if not isinstance(e, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            continue
        miss = [k for k in ENTRY if k not in e]
        extra = [k for k in e if k not in ENTRY]
        if miss or extra:
            fixes.append(f"FIX: {tag} must have exactly keys {ENTRY}.")
            continue
        for k in ("hostname", "mgmt_ip", "section", "doc_action"):
            if not isinstance(e[k], str):
                fixes.append(f"FIX: {tag}.{k} must be a string.")
        if not isinstance(e["diagram_change"], bool):
            fixes.append(f"FIX: {tag}.diagram_change must be true or false.")
        if fixes:
            continue
        if e["hostname"] not in text:
            fixes.append(f"FIX: {tag}.hostname '{e['hostname']}' is not in the ticket; copy it exactly.")
        if e["mgmt_ip"] not in text:
            fixes.append(f"FIX: {tag}.mgmt_ip '{e['mgmt_ip']}' is not in the ticket; copy it exactly.")
        if e["section"] not in SECTIONS:
            fixes.append(f"FIX: {tag}.section must be one of {SECTIONS}.")
        if e["doc_action"] not in ACTIONS:
            fixes.append(f"FIX: {tag}.doc_action must be one of {ACTIONS}.")
        else:
            counts[e["doc_action"]] += 1
            want = e["doc_action"] in ("add_entry", "retire_entry")
            if e["diagram_change"] != want:
                fixes.append(f"FIX: {tag}.diagram_change must be {str(want).lower()} for {e['doc_action']}.")
    if fixes:
        return fixes
    if d["added_count"] != counts["add_entry"]:
        fixes.append(f"FIX: added_count must be {counts['add_entry']} (number of add_entry entries).")
    if d["updated_count"] != counts["update_entry"]:
        fixes.append(f"FIX: updated_count must be {counts['update_entry']} (number of update_entry entries).")
    if d["retired_count"] != counts["retire_entry"]:
        fixes.append(f"FIX: retired_count must be {counts['retire_entry']} (number of retire_entry entries).")
    changed = counts["add_entry"] + counts["update_entry"] + counts["retire_entry"]
    mode = d["doc_mode"]
    if mode in MODES:
        if changed == 0 and mode != "no_update_needed":
            fixes.append("FIX: No device changed, so doc_mode must be no_update_needed.")
        if changed > 0 and mode == "no_update_needed":
            fixes.append("FIX: Some device changed, so doc_mode cannot be no_update_needed.")
        if mode == "new_document" and d["new_revision"] != 1:
            fixes.append("FIX: new_document means new_revision must be 1.")
        if mode == "revision_update" and d["new_revision"] < 2:
            fixes.append("FIX: revision_update means new_revision is the revision on file plus 1 (at least 2).")
    if not DATE_RE.match(d["review_due_date"]):
        fixes.append("FIX: review_due_date must look like YYYY-MM-DD.")
    else:
        try:
            due = date.fromisoformat(d["review_due_date"])
        except ValueError:
            fixes.append("FIX: review_due_date is not a real calendar date.")
            due = None
        if due is not None and mode in MONTHS:
            cands = set()
            for s in DATE_IN_TEXT.findall(text):
                try:
                    cands.add(_add_months(date.fromisoformat(s), MONTHS[mode]))
                except ValueError:
                    pass
            if cands and due not in cands:
                fixes.append(f"FIX: review_due_date must be the completion date plus {MONTHS[mode]} months (last day of month if the day does not exist).")
    return fixes


def _diff(a: Any, b: Any, path: str, out: list[str]) -> None:
    if isinstance(b, bool) or isinstance(a, bool):
        if not (isinstance(a, bool) and isinstance(b, bool) and a == b):
            out.append(f"FAIL: {path} differs from the expected value.")
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a) != set(b):
            out.append(f"FAIL: {path} has the wrong keys.")
            return
        for k in b:
            _diff(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            out.append(f"FAIL: {path} has the wrong length.")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", out)
    elif isinstance(b, int):
        if not _is_int(a) or a != b:
            out.append(f"FAIL: {path} differs from the expected value.")
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            out.append(f"FAIL: {path} differs from the expected value.")
    else:
        if type(a) is not type(b) or a != b:
            out.append(f"FAIL: {path} differs from the expected value.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    d, err = _parse(output)
    if err:
        if not errors:
            errors.append("FAIL: output is not valid JSON.")
        return errors
    _diff(d, expected, "$", errors)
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
