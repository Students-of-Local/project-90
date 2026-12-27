#!/usr/bin/env python3
"""Clean-room verifier for real-med-scan-triage."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Any

META = {
    "chest_xray": ("thorax", "pa_ap"),
    "brain_mri": ("brain", "axial"),
}

def compute_expected(doc: Any) -> dict[str, Any]:
    if type(doc) is not dict or set(doc.keys()) != {"workflow", "fields"}:
        raise ValueError("bad_shape")
    wf, f = doc["workflow"], doc["fields"]
    if type(wf) is not str or type(f) is not dict:
        raise ValueError("bad_shape")
    if wf == "unreadable-image":
        if len(f) != 0:
            raise ValueError("bad_shape")
        return {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}
    if wf != "real-med-scan-triage" or set(f.keys()) != {"modality"}:
        raise ValueError("bad_shape")
    m = f["modality"]
    if type(m) is not str or m not in META:
        raise ValueError("bad_input")
    anatomy, plane = META[m]
    return {"task_id": wf, "status": "valid", "modality": m, "anatomy": anatomy, "plane": plane, "non_diagnostic": True}

def check_runtime(case: dict[str, Any], output: str) -> list[str]:
    del case
    s = (output or "").strip()
    if not s:
        return ["FIX: Empty output; emit minified JSON."]
    try:
        obj = json.loads(s)
    except Exception:
        return ["FIX: Malformed JSON."]
    if type(obj) is not dict:
        return ["FIX: Root must be a JSON object."]
    if "task_id" in obj and "status" in obj:
        if obj.get("task_id") == "unreadable-image":
            ok = obj.get("status") == "needs_more_data" and obj.get("reason") == "unreadable_image" and set(obj.keys()) == {"task_id", "status", "reason"}
            return [] if ok else ["FIX: Invalid unreadable-image payload."]
        ok = (
            obj.get("task_id") == "real-med-scan-triage"
            and obj.get("status") == "valid"
            and obj.get("modality") in META
            and obj.get("non_diagnostic") is True
            and set(obj.keys()) == {"task_id", "status", "modality", "anatomy", "plane", "non_diagnostic"}
            and (obj.get("anatomy"), obj.get("plane")) == META[obj["modality"]]
        )
        return [] if ok else ["FIX: Invalid output schema or non_diagnostic flag."]
    try:
        compute_expected(obj)
    except ValueError:
        return ["FIX: Use exact workflow and fields from SKILL.md."]
    return []

def check_grade(case: dict[str, Any], output: str) -> list[str]:
    rt = check_runtime(case, output)
    if rt:
        return rt
    obj = json.loads(output.strip())
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    if got != case.get("expected"):
        return ["FIX: Classification does not match expected."]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    ap.add_argument("--mode", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade.")
        return 1
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case, out) if phase == "runtime" else check_grade(case, out)
    if errs:
        for e in errs: print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
