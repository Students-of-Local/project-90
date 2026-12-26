#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-general-ops-23 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

_ID_PAT = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
_NUM_PAT = re.compile(r"^[0-9]+$")


def _inv(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _miss(wf: str, keys: list[str]) -> dict[str, Any]:
    return {"missing": sorted(keys), "status": "needs_more_data", "task_id": wf}


def _ok_str(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in val)


def _rows(val: Any, width: int) -> list[list[str]] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts:
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != width or not _ID_PAT.fullmatch(cols[0]):
            return None
        out.append(cols)
    return out


def _ids(val: Any) -> list[str] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts or any(not _ID_PAT.fullmatch(p) for p in parts):
        return None
    return parts


def _pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _nn(v: Any) -> bool:
    return type(v) is int and v >= 0


def _r_inbox(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg = _ids(f["tags"])
    if tg is None:
        return _inv(wf)
    return {"status": "valid", "tag_count": len(set(tg)), "task_id": wf, "valid_note": True}


def _r_ics(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sm, dm = f["start_min"], f["dur_min"]
    if not _nn(sm) or not _pos(dm):
        return _inv(wf)
    return {"end_min": sm + dm, "status": "valid", "task_id": wf, "valid_event": sm + dm <= 1440}


def _r_groc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["items"], 2)
    if rs is None:
        return _inv(wf)
    return {"dairy_count": sum(1 for r in rs if r[1].lower() == "dairy"), "item_count": len(rs), "status": "valid", "task_id": wf}


def _r_lab(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, mv = _rows(f["samples"], 2), f["max_val"]
    if rs is None or type(mv) is not int or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    return {"over_ids": sorted(r[0] for r in rs if int(r[1]) > mv), "sample_count": len(rs), "status": "valid", "task_id": wf}


def _r_insp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["checks"], 2)
    if rs is None or any(r[1].lower() not in ("pass", "fail") for r in rs):
        return _inv(wf)
    return {"check_count": len(rs), "defect_ids": sorted(r[0] for r in rs if r[1].lower() == "fail"), "status": "valid", "task_id": wf}


def _r_anki(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["cards"], 2)
    if rs is None or any(r[1].lower() not in ("ok", "empty") for r in rs):
        return _inv(wf)
    return {"card_count": len(rs), "status": "valid", "task_id": wf, "valid_count": sum(1 for r in rs if r[1].lower() == "ok")}


def _r_bug(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, ex, ac = f["has_steps"], f["has_expected"], f["has_actual"]
    if type(st) is not bool or type(ex) is not bool or type(ac) is not bool:
        return _inv(wf)
    return {"complete": st and ex and ac, "status": "valid", "task_id": wf}


def _r_crm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, fu = f["duration_min"], f["follow_up_set"]
    if not _nn(dm) or type(fu) is not bool:
        return _inv(wf)
    return {"logged_ok": dm > 0 and fu, "status": "valid", "task_id": wf}


def _r_workout(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["sets"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    return {"set_count": len(rs), "status": "valid", "task_id": wf, "total_volume": sum(int(r[1]) * int(r[2]) for r in rs)}


def _r_time(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["blocks"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or r[2].lower() not in ("bill", "internal") for r in rs):
        return _inv(wf)
    return {"billable_min": sum(int(r[1]) for r in rs if r[2].lower() == "bill"), "block_count": len(rs), "status": "valid", "task_id": wf}


def _r_inv_cnt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["counts"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    return {"sku_count": len(rs), "status": "valid", "task_id": wf, "variance_ids": sorted(r[0] for r in rs if int(r[1]) != int(r[2]))}


def _r_avlog(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["logs"], 2)
    if rs is None or any(r[1].lower() not in ("ok", "drop") for r in rs):
        return _inv(wf)
    return {"drop_ids": sorted(r[0] for r in rs if r[1].lower() == "drop"), "log_count": len(rs), "status": "valid", "task_id": wf}


def _r_script(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["segments"], 2)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    return {"segment_count": len(rs), "status": "valid", "task_id": wf, "total_sec": sum(int(r[1]) for r in rs)}


def _r_sketch(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["markers"], 2)
    if rs is None or any(r[1].lower() not in ("ok", "unlabeled") for r in rs):
        return _inv(wf)
    return {"marker_count": len(rs), "status": "valid", "task_id": wf, "unlabeled_ids": sorted(r[0] for r in rs if r[1].lower() != "ok")}


def _r_copy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["issues"], 2)
    if rs is None:
        return _inv(wf)
    return {"grammar_count": sum(1 for r in rs if r[1].lower() == "grammar"), "issue_count": len(rs), "status": "valid", "task_id": wf}


def _r_lic(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["assets"], 2)
    if rs is None or any(r[1].lower() not in ("active", "expired") for r in rs):
        return _inv(wf)
    return {"asset_count": len(rs), "expired_ids": sorted(r[0] for r in rs if r[1].lower() == "expired"), "status": "valid", "task_id": wf}


def _r_midi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["tracks"], 2)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    bpms = {int(r[1]) for r in rs}
    return {"status": "valid", "synced": len(bpms) == 1, "task_id": wf, "track_count": len(rs)}


def _r_trans(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, tw = f["matches"], f["total_words"]
    if not _nn(mt) or not _pos(tw) or mt > tw:
        return _inv(wf)
    return {"accuracy_pct": (mt * 100) // tw, "status": "valid", "task_id": wf}


def _r_sym(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["files"], 2)
    if rs is None or any(r[1].lower() not in ("saved", "pending") for r in rs):
        return _inv(wf)
    return {"file_count": len(rs), "pending_ids": sorted(r[0] for r in rs if r[1].lower() == "pending"), "status": "valid", "task_id": wf}


def _r_set(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, bg = _rows(f["items"], 2), f["budget_usd"]
    if rs is None or not _pos(bg) or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    tot = sum(int(r[1]) for r in rs)
    return {"status": "valid", "task_id": wf, "total_usd": tot, "within_budget": tot <= bg}


SPECS: dict[str, tuple[tuple[str, ...], Any]] = {
    "voice-bookmark-idea-inbox": (("tags",), _r_inbox),
    "voice-calendar-ics": (("dur_min", "start_min"), _r_ics),
    "voice-grocery-list": (("items",), _r_groc),
    "voice-lab-observation": (("max_val", "samples"), _r_lab),
    "voice-inspection-checklist": (("checks",), _r_insp),
    "voice-flashcard-anki": (("cards",), _r_anki),
    "voice-bug-report": (("has_actual", "has_expected", "has_steps"), _r_bug),
    "voice-crm-call-log": (("duration_min", "follow_up_set"), _r_crm),
    "voice-workout-log": (("sets",), _r_workout),
    "voice-time-entry": (("blocks",), _r_time),
    "voice-inventory-count": (("counts",), _r_inv_cnt),
    "onet-18652-analyze-maintain-data-logs-audio": (("logs",), _r_avlog),
    "onet-20889-write-edit-video-scripts-broadcasts": (("segments",), _r_script),
    "onet-21037-create-sketches-diagrams-hand-computer": (("markers",), _r_sketch),
    "onet-22638-review-written-audio-video-copy": (("issues",), _r_copy),
    "onet-4004-organize-maintain-compliance-license-warranty": (("assets",), _r_lic),
    "onet-7731-create-musical-instrument-digital-interface": (("tracks",), _r_midi),
    "onet-8662-verify-accuracy-transcripts-checking-copies": (("matches", "total_words"), _r_trans),
    "onet-8663-record-symbols-computer-storage-media": (("files",), _r_sym),
    "onet-9289-develop-set-designs-evaluation-scripts": (("budget_usd", "items"), _r_set),
}


def render_output(payload: dict[str, Any]) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        return _inv("unknown", "bad_shape")
    wf, f = payload.get("workflow"), payload.get("fields")
    if type(wf) is not str or wf not in SPECS or type(f) is not dict:
        return _inv("unknown", "bad_shape")
    req, fn = SPECS[wf]
    for k in f:
        if k not in req:
            return _inv(wf)
    missing = [k for k in req if k not in f or f[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(wf, f)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    raw = open(args[1], "r", encoding="utf-8").read() if (len(args) >= 2 and args[0] == "--input") else sys.stdin.read()
    raw = raw.strip()
    if not raw:
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
