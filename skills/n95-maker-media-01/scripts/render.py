#!/usr/bin/env python3
"""Deterministic renderer for n95-maker-media-01 (2 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "parametric-3d-part": ('shape', 'dims_mm', 'wall_mm'),
    "short-documentary": ('title', 'clip_secs', 'fps'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_part(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh, ds, wl = f["shape"], _pints(f["dims_mm"]), f["wall_mm"]
    if sh not in ("box", "cyl", "bracket") or not ds or len(ds) != 3 or any(x <= 0 or x > 300 for x in ds):
        return _inv(wf, "invalid_dims")
    if type(wl) is not int or not (1 <= wl <= 20):
        return _inv(wf, "invalid_wall")
    x, y, z = ds
    if min(x, y, z) <= wl * 2 and sh == "box":
        return _inv(wf, "wall_exceeds_dim")
    vol_cm3 = (x * y * z) // 1000
    scad = f"cube([{x},{y},{z}]);" if sh == "box" else (f"cylinder(h={z},d={x});" if sh == "cyl" else f"union(){{cube([{x},{wl},{z}]);cube([{wl},{y},{z}]);}}")
    return {
        "task_id": wf, "status": "valid",
        "shape": sh, "wall_mm": wl, "bbox_mm": f"{x}x{y}x{z}",
        "vol_cm3": vol_cm3, "scad": scad,
    }

def _r_doc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ti, cs, fps = f["title"], _pints(f["clip_secs"]), f["fps"]
    if not _ok_text(ti) or not cs or any(s <= 0 or s > 120 for s in cs):
        return _inv(wf, "invalid_clips")
    if type(fps) is not int or fps not in (24, 30, 60):
        return _inv(wf, "invalid_fps")
    total_s = sum(cs)
    total_frames = total_s * fps
    return {
        "task_id": wf, "status": "valid",
        "title": ti.strip(), "shots": len(cs), "total_s": total_s,
        "fps": fps, "total_frames": total_frames, "aspect": "9:16",
    }

HANDLERS = {
    "parametric-3d-part": _r_part,
    "short-documentary": _r_doc,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate key: {k}")
        out[k] = v
    return out


def _reject_const(tok: str) -> Any:
    raise ValueError(f"invalid JSON constant: {tok}")


def _strict_loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_const)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        with open(args[1], "r", encoding="utf-8") as fh:
            raw = fh.read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = _strict_loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
