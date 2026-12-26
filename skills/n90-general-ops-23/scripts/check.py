#!/usr/bin/env python3
"""Independent clean-room verifier for n90-general-ops-23 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {
    "Spoken capture memo to tagged Obsidian/Notion inbox Markdown note": "voice-bookmark-idea-inbox",
    "Spoken appointment note to valid RFC 5545 .ics invite (LFM3-Omni-2B)": "voice-calendar-ics",
    "Spoken shopping memo to aisle-grouped grocery JSON (LFM3-Omni-2B)": "voice-grocery-list",
    "Spoken lab/field observation to structured timestamped log row": "voice-lab-observation",
    "Spoken property/equipment walkthrough to pass/fail defect JSON": "voice-inspection-checklist",
    "Spoken study note dictation to clean Anki TSV flashcards": "voice-flashcard-anki",
    "Spoken QA bug note to Steps/Expected/Actual JSON (LFM3-Omni-2B)": "voice-bug-report",
    "Post-call voice recap to structured CRM activity JSON": "voice-crm-call-log",
    "Spoken gym/run log to structured sets/reps/weight CSV": "voice-workout-log",
    "Spoken work-block note to billable timesheet CSV row": "voice-time-entry",
    "Spoken stock/shelf count to SKU-validated cycle-count CSV": "voice-inventory-count",
    "Analyze and maintain data logs for audio-visual activities": "onet-18652-analyze-maintain-data-logs-audio",
    "Write and edit video and scripts for broadcasts": "onet-20889-write-edit-video-scripts-broadcasts",
    "Create sketches and diagrams, by hand or computer software, to depict crime scenes": "onet-21037-create-sketches-diagrams-hand-computer",
    "Review written, audio, or video copy, and correct errors in content, grammar, or punctuation": "onet-22638-review-written-audio-video-copy",
    "Organize and maintain compliance, license, and warranty information related to audio and video facilities": "onet-4004-organize-maintain-compliance-license-warranty",
    "Create musical instrument digital interface programs for music projects, commercials, or film postproduction": "onet-7731-create-musical-instrument-digital-interface",
    "Verify accuracy of transcripts": "onet-8662-verify-accuracy-transcripts-checking-copies",
    "Record symbols on computer storage media and use computer aided transcription to translate and display them as text": "onet-8663-record-symbols-computer-storage-media",
    "Develop set designs, based on evaluation of scripts, budgets, research information, and available locations": "onet-9289-develop-set-designs-evaluation-scripts"
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "voice-bookmark-idea-inbox": ("tags",),
    "voice-calendar-ics": ("dur_min", "start_min"),
    "voice-grocery-list": ("items",),
    "voice-lab-observation": ("max_val", "samples"),
    "voice-inspection-checklist": ("checks",),
    "voice-flashcard-anki": ("cards",),
    "voice-bug-report": ("has_actual", "has_expected", "has_steps"),
    "voice-crm-call-log": ("duration_min", "follow_up_set"),
    "voice-workout-log": ("sets",),
    "voice-time-entry": ("blocks",),
    "voice-inventory-count": ("counts",),
    "onet-18652-analyze-maintain-data-logs-audio": ("logs",),
    "onet-20889-write-edit-video-scripts-broadcasts": ("segments",),
    "onet-21037-create-sketches-diagrams-hand-computer": ("markers",),
    "onet-22638-review-written-audio-video-copy": ("issues",),
    "onet-4004-organize-maintain-compliance-license-warranty": ("assets",),
    "onet-7731-create-musical-instrument-digital-interface": ("tracks",),
    "onet-8662-verify-accuracy-transcripts-checking-copies": ("matches", "total_words"),
    "onet-8663-record-symbols-computer-storage-media": ("files",),
    "onet-9289-develop-set-designs-evaluation-scripts": ("budget_usd", "items"),
}

ID_RX = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
DG_RX = re.compile(r"^[0-9]+$")
IN_RX = re.compile(r"^-?[0-9]+$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _tbl(v: Any, nc: int) -> list[list[str]] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    if not ps:
        return None
    rs = [[c.strip() for c in p.split(":")] for p in ps]
    return rs if all(len(r) == nc and ID_RX.fullmatch(r[0]) for r in rs) else None


def _id_list(v: Any) -> list[str] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps and all(ID_RX.fullmatch(p) for p in ps) else None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = TITLE_INDEX.get(s[len(tag):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad_res(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in NEED_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = NEED_KEYS[wf]
    for k in f:
        if k not in req:
            return _bad_res(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "voice-bookmark-idea-inbox":
        tg = _id_list(f["tags"])
        if tg is None:
            return _bad_res(wf)
        return {"status": "valid", "tag_count": len(set(tg)), "task_id": wf, "valid_note": True}
    if wf == "voice-calendar-ics":
        sm, dm = f["start_min"], f["dur_min"]
        if type(sm) is not int or type(dm) is not int or sm < 0 or dm <= 0:
            return _bad_res(wf)
        return {"end_min": sm + dm, "status": "valid", "task_id": wf, "valid_event": sm + dm <= 1440}
    if wf == "voice-grocery-list":
        tb = _tbl(f["items"], 2)
        if tb is None:
            return _bad_res(wf)
        return {"dairy_count": sum(1 for r in tb if r[1].lower() == "dairy"), "item_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "voice-lab-observation":
        tb, mv = _tbl(f["samples"], 2), f["max_val"]
        if tb is None or type(mv) is not int or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"over_ids": sorted(r[0] for r in tb if int(r[1]) > mv), "sample_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "voice-inspection-checklist":
        tb = _tbl(f["checks"], 2)
        if tb is None or any(r[1].lower() not in ("pass", "fail") for r in tb):
            return _bad_res(wf)
        return {"check_count": len(tb), "defect_ids": sorted(r[0] for r in tb if r[1].lower() == "fail"), "status": "valid", "task_id": wf}
    if wf == "voice-flashcard-anki":
        tb = _tbl(f["cards"], 2)
        if tb is None or any(r[1].lower() not in ("ok", "empty") for r in tb):
            return _bad_res(wf)
        return {"card_count": len(tb), "status": "valid", "task_id": wf, "valid_count": sum(1 for r in tb if r[1].lower() == "ok")}
    if wf == "voice-bug-report":
        st, ex, ac = f["has_steps"], f["has_expected"], f["has_actual"]
        if type(st) is not bool or type(ex) is not bool or type(ac) is not bool:
            return _bad_res(wf)
        return {"complete": st and ex and ac, "status": "valid", "task_id": wf}
    if wf == "voice-crm-call-log":
        dm, fu = f["duration_min"], f["follow_up_set"]
        if type(dm) is not int or dm < 0 or type(fu) is not bool:
            return _bad_res(wf)
        return {"logged_ok": dm > 0 and fu, "status": "valid", "task_id": wf}
    if wf == "voice-workout-log":
        tb = _tbl(f["sets"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"set_count": len(tb), "status": "valid", "task_id": wf, "total_volume": sum(int(r[1]) * int(r[2]) for r in tb)}
    if wf == "voice-time-entry":
        tb = _tbl(f["blocks"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or r[2].lower() not in ("bill", "internal") for r in tb):
            return _bad_res(wf)
        return {"billable_min": sum(int(r[1]) for r in tb if r[2].lower() == "bill"), "block_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "voice-inventory-count":
        tb = _tbl(f["counts"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"sku_count": len(tb), "status": "valid", "task_id": wf, "variance_ids": sorted(r[0] for r in tb if int(r[1]) != int(r[2]))}
    if wf == "onet-18652-analyze-maintain-data-logs-audio":
        tb = _tbl(f["logs"], 2)
        if tb is None or any(r[1].lower() not in ("ok", "drop") for r in tb):
            return _bad_res(wf)
        return {"drop_ids": sorted(r[0] for r in tb if r[1].lower() == "drop"), "log_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "onet-20889-write-edit-video-scripts-broadcasts":
        tb = _tbl(f["segments"], 2)
        if tb is None or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"segment_count": len(tb), "status": "valid", "task_id": wf, "total_sec": sum(int(r[1]) for r in tb)}
    if wf == "onet-21037-create-sketches-diagrams-hand-computer":
        tb = _tbl(f["markers"], 2)
        if tb is None or any(r[1].lower() not in ("ok", "unlabeled") for r in tb):
            return _bad_res(wf)
        return {"marker_count": len(tb), "status": "valid", "task_id": wf, "unlabeled_ids": sorted(r[0] for r in tb if r[1].lower() != "ok")}
    if wf == "onet-22638-review-written-audio-video-copy":
        tb = _tbl(f["issues"], 2)
        if tb is None:
            return _bad_res(wf)
        return {"grammar_count": sum(1 for r in tb if r[1].lower() == "grammar"), "issue_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "onet-4004-organize-maintain-compliance-license-warranty":
        tb = _tbl(f["assets"], 2)
        if tb is None or any(r[1].lower() not in ("active", "expired") for r in tb):
            return _bad_res(wf)
        return {"asset_count": len(tb), "expired_ids": sorted(r[0] for r in tb if r[1].lower() == "expired"), "status": "valid", "task_id": wf}
    if wf == "onet-7731-create-musical-instrument-digital-interface":
        tb = _tbl(f["tracks"], 2)
        if tb is None or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"status": "valid", "synced": len({int(r[1]) for r in tb}) == 1, "task_id": wf, "track_count": len(tb)}
    if wf == "onet-8662-verify-accuracy-transcripts-checking-copies":
        mt, tw = f["matches"], f["total_words"]
        if type(mt) is not int or type(tw) is not int or mt < 0 or tw <= 0 or mt > tw:
            return _bad_res(wf)
        return {"accuracy_pct": (mt * 100) // tw, "status": "valid", "task_id": wf}
    if wf == "onet-8663-record-symbols-computer-storage-media":
        tb = _tbl(f["files"], 2)
        if tb is None or any(r[1].lower() not in ("saved", "pending") for r in tb):
            return _bad_res(wf)
        return {"file_count": len(tb), "pending_ids": sorted(r[0] for r in tb if r[1].lower() == "pending"), "status": "valid", "task_id": wf}
    if wf == "onet-9289-develop-set-designs-evaluation-scripts":
        tb, bg = _tbl(f["items"], 2), f["budget_usd"]
        if tb is None or type(bg) is not int or bg <= 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        tt = sum(int(r[1]) for r in tb)
        return {"status": "valid", "task_id": wf, "total_usd": tt, "within_budget": tt <= bg}
    return _bad_res(wf, "bad_shape")


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                return [f"FIX: fields must contain ONLY the input bullet key(s): [{pkeys}]. Omit all other keys; never emit empty strings or guessed values."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{pkeys}]. Copy each listed bullet verbatim with exact JSON types (quoted -> ONE pair of JSON quotes only, unquoted digits -> bare number, true/false -> boolean)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
