#!/usr/bin/env python3
"""Two-layer checker for s0173 (gather investigation documents)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = ("gather", "already_held", "exclude")
SOURCES = ("bank", "vendor", "client_accounting", "tax_authority", "none")


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    if text.startswith("```"):
        return None, ["FIX: Remove the ``` fences; output only the JSON object."]
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output is not valid JSON; output only one JSON object."]
    return obj, []


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object with keys documents and gather_count."]
    for k in obj:
        if k not in ("documents", "gather_count"):
            fixes.append(f"FIX: Remove unknown key {k!r}.")
    docs = obj.get("documents")
    if not isinstance(docs, list):
        fixes.append("FIX: documents must be a list with one entry per tracker row.")
        docs = []
    gc = obj.get("gather_count")
    if "gather_count" not in obj:
        fixes.append("FIX: Add gather_count.")
    elif not _is_int(gc):
        fixes.append("FIX: gather_count must be a whole number.")
    n_gather = 0
    for i, d in enumerate(docs):
        if not isinstance(d, dict):
            fixes.append(f"FIX: documents[{i}] must be an object.")
            continue
        for k in d:
            if k not in ("doc_id", "action", "source"):
                fixes.append(f"FIX: documents[{i}] has unknown key {k!r}.")
        for k in ("doc_id", "action", "source"):
            if k not in d:
                fixes.append(f"FIX: documents[{i}] is missing {k}.")
            elif not isinstance(d[k], str):
                fixes.append(f"FIX: documents[{i}].{k} must be a string.")
        a, s = d.get("action"), d.get("source")
        if isinstance(a, str) and a not in ACTIONS:
            fixes.append(f"FIX: documents[{i}].action must be gather, already_held or exclude.")
        if isinstance(s, str) and s not in SOURCES:
            fixes.append(f"FIX: documents[{i}].source must be one of {', '.join(SOURCES)}.")
        if isinstance(a, str) and isinstance(s, str) and a in ACTIONS and s in SOURCES:
            if a == "gather":
                n_gather += 1
                if s == "none":
                    fixes.append(f"FIX: documents[{i}] is gather, so source cannot be none.")
            elif s != "none":
                fixes.append(f"FIX: documents[{i}] is not gather, so source must be none.")
    if _is_int(gc) and not fixes and int(gc) != n_gather:
        fixes.append(f"FIX: gather_count is {gc} but {n_gather} rows have action gather.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    fixes = _shape(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    pos = -1
    for i, d in enumerate(obj["documents"]):
        j = text.find(d["doc_id"]) if d["doc_id"] else -1
        if j < 0:
            fixes.append(f"FIX: documents[{i}].doc_id {d['doc_id']!r} is not in the tracker; copy ids exactly.")
        elif j < pos:
            fixes.append(f"FIX: documents[{i}] is out of tracker order; keep the tracker order.")
        else:
            pos = j
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    out: list[str] = []
    ed = exp["documents"]
    od = obj["documents"]
    if len(od) != len(ed):
        out.append(f"FAIL: expected {len(ed)} documents, got {len(od)}.")
        return out
    for i, (e, o) in enumerate(zip(ed, od)):
        for k in ("doc_id", "action", "source"):
            if o.get(k) != e[k]:
                out.append(f"FAIL: documents[{i}].{k} expected {e[k]!r}, got {o.get(k)!r}.")
    if int(obj["gather_count"]) != exp["gather_count"]:
        out.append(f"FAIL: gather_count expected {exp['gather_count']}, got {obj['gather_count']}.")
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
