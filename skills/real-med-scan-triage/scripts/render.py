#!/usr/bin/env python3
"""Deterministic renderer for real-med-scan-triage."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from typing import Any

_META = {
    "chest_xray": ("thorax", "pa_ap"),
    "brain_mri": ("brain", "axial"),
}

def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf, f = payload["workflow"], payload["fields"]
    if type(wf) is not str or type(f) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    if wf == "unreadable-image":
        if len(f) != 0:
            return {"task_id": wf, "status": "invalid", "error": "bad_shape"}
        return {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}
    if wf != "real-med-scan-triage" or set(f.keys()) != {"modality"}:
        return {"task_id": wf, "status": "invalid", "error": "bad_shape"}
    m = f["modality"]
    if type(m) is not str or m not in _META:
        return {"task_id": wf, "status": "invalid", "error": "bad_input"}
    anatomy, plane = _META[m]
    return {"task_id": wf, "status": "valid", "modality": m, "anatomy": anatomy, "plane": plane, "non_diagnostic": True}

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=None)
    ap.add_argument("--output", default=None)
    args = ap.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8") if args.input else (Path(args.output).read_text(encoding="utf-8") if args.output else sys.stdin.read())
    except (OSError, UnicodeDecodeError):
        print("FIX: Could not read renderer input.")
        return 1
    if not raw.strip():
        print("FIX: Empty input.")
        return 1
    try:
        data = json.loads(raw)
    except Exception:
        print("FIX: Malformed JSON.")
        return 1
    res = render(data)
    if "error" in res:
        print("FIX: Use exact schema from SKILL.md.")
        return 1
    print(json.dumps(res, separators=(",", ":")))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
