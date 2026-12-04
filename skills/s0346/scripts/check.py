#!/usr/bin/env python3
"""Two-layer checker for s0346 (network documentation updates)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DOC = ("create_entry", "update_entry", "retire_entry", "no_change")
FLD = ("all", "none", "ip_address", "vlan", "ip_address_and_vlan")
TOPO = ("required", "not_required")
TOP_KEYS = {"change_ticket", "entries", "entries_needing_work", "topology_diagram_update", "new_revision"}
ENT_KEYS = {"hostname", "doc_action", "fields_changed"}


def _parse(output: str) -> Any:
    t = output.strip()
    m = re.match(r"^```[a-zA-Z]*\s*(.*?)\s*```$", t, re.S)
    if m:
        t = m.group(1)
    return json.loads(t)


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        o = _parse(output)
    except Exception:
        return ["FIX: Output must be one valid JSON object and nothing else (no extra text)."]
    if not isinstance(o, dict):
        return ["FIX: Output must be a JSON object."]
    fx: list[str] = []
    if set(o) != TOP_KEYS:
        fx.append("FIX: Top-level keys must be exactly: " + ", ".join(sorted(TOP_KEYS)) + ".")
        return fx
    if not isinstance(o["change_ticket"], str) or o["change_ticket"] not in text:
        fx.append("FIX: change_ticket must be copied exactly from the input.")
    ents = o["entries"]
    if not isinstance(ents, list) or not ents:
        fx.append("FIX: entries must be a non-empty list, one item per device in the work log.")
        return fx
    work = 0
    topo = False
    for i, e in enumerate(ents):
        if not isinstance(e, dict) or set(e) != ENT_KEYS:
            fx.append(f"FIX: entries[{i}] must have exactly hostname, doc_action, fields_changed.")
            continue
        h, a, f = e["hostname"], e["doc_action"], e["fields_changed"]
        if not isinstance(h, str) or h not in text:
            fx.append(f"FIX: entries[{i}].hostname must be copied exactly from the input.")
        if a not in DOC:
            fx.append(f"FIX: entries[{i}].doc_action must be one of {', '.join(DOC)}.")
            continue
        if f not in FLD:
            fx.append(f"FIX: entries[{i}].fields_changed must be one of {', '.join(FLD)}.")
            continue
        if a in ("create_entry", "retire_entry") and f != "all":
            fx.append(f"FIX: entries[{i}] create_entry/retire_entry needs fields_changed all.")
        if a == "no_change" and f != "none":
            fx.append(f"FIX: entries[{i}] no_change needs fields_changed none.")
        if a == "update_entry" and f not in ("ip_address", "vlan", "ip_address_and_vlan"):
            fx.append(f"FIX: entries[{i}] update_entry needs ip_address, vlan or ip_address_and_vlan.")
        if a != "no_change":
            work += 1
        if a in ("create_entry", "retire_entry"):
            topo = True
    if not _isint(o["entries_needing_work"]) or o["entries_needing_work"] != work:
        fx.append(f"FIX: entries_needing_work must be the count of entries that are not no_change ({work}).")
    if o["topology_diagram_update"] not in TOPO:
        fx.append("FIX: topology_diagram_update must be required or not_required.")
    elif (o["topology_diagram_update"] == "required") != topo:
        fx.append("FIX: topology_diagram_update is required only if some entry is create_entry or retire_entry.")
    if not _isint(o["new_revision"]) or o["new_revision"] < 1:
        fx.append("FIX: new_revision must be a whole number.")
    return fx


def _eq(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append(f"FAIL: {path} keys differ from expected.")
            return
        for k in exp:
            _eq(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} list differs from expected.")
            return
        for i, (x, y) in enumerate(zip(exp, got)):
            _eq(x, y, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} wrong.")
    elif isinstance(exp, int):
        if not _isint(got) or int(got) != exp:
            errs.append(f"FAIL: {path} wrong number.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} wrong number.")
    else:
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} wrong text.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    _eq(exp, _parse(output), "answer", errors)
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
