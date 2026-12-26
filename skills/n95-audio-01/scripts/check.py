#!/usr/bin/env python3
"""Clean-room independent verifier for n95-audio-01 (runtime_reads_input: false)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

_KNOWN_WFS = frozenset({
    "ops-omni-spoken-photo-caption-iptc",
    "ops-omni-spoken-retro-items",
    "voice-book-highlights-note",
    "voice-expense-log",
    "voice-invoice-line-capture",
    "voice-memo-actions",
    "voice-mileage-trip-log",
    "voice-shipping-manifest",
    "voice-symptom-timeline",
})


def _reject_dup_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for key, val in pairs:
        if key in seen:
            raise ValueError(f"duplicate key: {key}")
        seen[key] = val
    return seen


def _reject_nan(token: str) -> Any:
    raise ValueError(f"invalid constant: {token}")


def _strict_json(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_reject_dup_keys, parse_constant=_reject_nan)


def _exact_match(left: Any, right: Any) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_exact_match(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_exact_match(a, b) for a, b in zip(left, right))
    return left == right


def _is_iso_day(text: Any) -> bool:
    if type(text) is not str or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return False
    try:
        datetime.date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
        return True
    except ValueError:
        return False


def _is_hhmm(text: Any) -> bool:
    if type(text) is not str or not re.fullmatch(r"[0-9]{2}:[0-9]{2}", text):
        return False
    hh, mm = int(text[0:2]), int(text[3:5])
    return 0 <= hh <= 23 and 0 <= mm <= 59


def _nonempty_clean(text: Any, *, csv_safe: bool = False) -> bool:
    if type(text) is not str or not text or text != text.strip() or text != text.lower():
        return False
    if "," in text:
        return False
    for ch in text:
        if unicodedata.category(ch) in ("Cc", "Cf") or ch in ("\u2028", "\u2029"):
            return False
    if csv_safe and text[0] in ("=", "+", "-", "@"):
        return False
    return True


def _pos_int(v: Any) -> bool:
    return type(v) is int and v > 0


def _nonneg_int(v: Any) -> bool:
    return type(v) is int and v >= 0


def check_runtime(output_text: str) -> list[str]:
    stripped = output_text.strip()
    if not stripped:
        return ["FIX: Return compact single-line JSON matching the requested audio workflow."]
    try:
        obj = _strict_json(stripped)
    except (json.JSONDecodeError, ValueError) as exc:
        return [f"FIX: Invalid JSON ({exc}). Return compact single-line JSON only."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]

    # Handle rendered output check
    if "task_id" in obj:
        wf = obj.get("task_id")
        if type(wf) is not str or (wf not in _KNOWN_WFS and wf != "unknown"):
            return [f"FIX: Unknown task_id {wf!r}. Choose one of the 9 audio workflows or 'unknown'."]
        if obj.get("status") == "needs_more_data":
            if set(obj.keys()) == {"task_id", "status", "reason"} and obj.get("reason") == "unintelligible_audio":
                return []
            return ["FIX: Refusal must have exact keys task_id, status='needs_more_data', reason='unintelligible_audio'."]
        if obj.get("status") != "valid":
            err = str(obj.get("error") or "invalid fields")
            return [
                f"FIX: Extraction failed ({err}). Re-listen carefully and emit exact keys heard and quality "
                "('clear_speech' only when all fields are clear, or 'no_speech_silence', 'static_or_noise', 'cut_off_incomplete')."
            ]
        if wf not in _KNOWN_WFS:
            return [f"FIX: Unknown spoken workflow {wf!r}. Re-listen and include the exact spoken workflow phrase in heard."]

        if wf == "ops-omni-spoken-photo-caption-iptc":
            req = {"task_id", "status", "frame_id", "city", "date", "caption", "iptc_csv"}
            if set(obj.keys()) != req:
                return ["FIX: Expected frame_id, city, date, caption, iptc_csv."]
            fid, city, dt, cap, csv_row = obj["frame_id"], obj["city"], obj["date"], obj["caption"], obj["iptc_csv"]
            if not (type(fid) is str and re.fullmatch(r"IMG_[0-9]+", fid)):
                return ["FIX: frame_id must match IMG_<digits>."]
            if not (_nonempty_clean(city, csv_safe=True) and _is_iso_day(dt) and _nonempty_clean(cap, csv_safe=True)):
                return ["FIX: city, YYYY-MM-DD date, and caption must be clean non-empty values."]
            if csv_row != f"{fid},{city},{dt},{cap}":
                return ["FIX: iptc_csv does not match frame_id,city,date,caption."]
            return []

        if wf == "ops-omni-spoken-retro-items":
            req = {"task_id", "status", "column", "speaker", "owner", "note"}
            if set(obj.keys()) != req:
                return ["FIX: Expected column, speaker, owner, note."]
            if obj["column"] not in ("went_well", "improve", "action"):
                return ["FIX: column must be went_well, improve, or action."]
            if not all(_nonempty_clean(obj[k]) for k in ("speaker", "owner", "note")):
                return ["FIX: speaker, owner, and note must be clean lowercase strings."]
            return []

        if wf == "voice-book-highlights-note":
            req = {"task_id", "status", "title", "chapter", "page", "topic", "note"}
            if set(obj.keys()) != req:
                return ["FIX: Expected title, chapter, page, topic, note."]
            if obj["topic"] not in ("history", "nature", "science", "leadership", "faith"):
                return ["FIX: topic must be history, nature, science, leadership, or faith."]
            if not (_pos_int(obj["chapter"]) and _pos_int(obj["page"])):
                return ["FIX: chapter and page must be positive integers."]
            if not (_nonempty_clean(obj["title"]) and _nonempty_clean(obj["note"])):
                return ["FIX: title and note must be clean lowercase strings."]
            return []

        if wf == "voice-expense-log":
            req = {"task_id", "status", "date", "category", "amount_cents", "amount_usd", "vendor", "csv_row"}
            if set(obj.keys()) != req:
                return ["FIX: Expected date, category, amount_cents, amount_usd, vendor, csv_row."]
            dt, cat, ac, usd, vnd, row = obj["date"], obj["category"], obj["amount_cents"], obj["amount_usd"], obj["vendor"], obj["csv_row"]
            if not _is_iso_day(dt) or cat not in ("meals", "travel", "office", "software", "supplies") or not _nonneg_int(ac) or not _nonempty_clean(vnd, csv_safe=True):
                return ["FIX: Invalid expense date, category, amount_cents, or vendor."]
            exp_usd = f"{ac // 100}.{ac % 100:02d}"
            if usd != exp_usd or row != f"{dt},{cat},{exp_usd},{vnd}":
                return ["FIX: amount_usd or csv_row does not reconcile with amount_cents."]
            return []

        if wf == "voice-invoice-line-capture":
            req = {"task_id", "status", "client", "hours", "rate_usd", "labor_usd", "materials_usd", "total_usd"}
            if set(obj.keys()) != req:
                return ["FIX: Expected client, hours, rate_usd, labor_usd, materials_usd, total_usd."]
            cl, hr, rt, lb, mt, tot = obj["client"], obj["hours"], obj["rate_usd"], obj["labor_usd"], obj["materials_usd"], obj["total_usd"]
            if not (_nonempty_clean(cl) and _pos_int(hr) and _pos_int(rt) and _nonneg_int(mt)):
                return ["FIX: Invalid client, hours, rate_usd, or materials_usd."]
            if not (type(lb) is int and type(tot) is int and lb == hr * rt and tot == lb + mt):
                return ["FIX: labor_usd or total_usd arithmetic mismatch."]
            return []

        if wf == "voice-memo-actions":
            req = {"task_id", "status", "owner", "due_date", "task", "ics_summary"}
            if set(obj.keys()) != req:
                return ["FIX: Expected owner, due_date, task, ics_summary."]
            ow, dd, tk, sm = obj["owner"], obj["due_date"], obj["task"], obj["ics_summary"]
            if not (_nonempty_clean(ow) and _is_iso_day(dd) and _nonempty_clean(tk)):
                return ["FIX: Invalid owner, due_date, or task."]
            if sm != f"{tk} (due {dd})":
                return ["FIX: ics_summary must equal '<task> (due <due_date>)'. "]
            return []

        if wf == "voice-mileage-trip-log":
            req = {"task_id", "status", "date", "origin", "destination", "purpose", "start_odo", "end_odo", "miles", "csv_row"}
            if set(obj.keys()) != req:
                return ["FIX: Expected date, origin, destination, purpose, start_odo, end_odo, miles, csv_row."]
            dt, og, ds, pp, s0, e0, mi, row = obj["date"], obj["origin"], obj["destination"], obj["purpose"], obj["start_odo"], obj["end_odo"], obj["miles"], obj["csv_row"]
            if not (_is_iso_day(dt) and _nonempty_clean(og, csv_safe=True) and _nonempty_clean(ds, csv_safe=True) and pp in ("client", "delivery", "training", "site")):
                return ["FIX: Invalid mileage metadata."]
            if not (_nonneg_int(s0) and _nonneg_int(e0) and e0 > s0 and type(mi) is int and mi == e0 - s0):
                return ["FIX: end_odo must exceed start_odo and miles must equal end_odo - start_odo."]
            if row != f"{dt},{og},{ds},{pp},{mi}":
                return ["FIX: csv_row does not match mileage fields."]
            return []

        if wf == "voice-shipping-manifest":
            req = {"task_id", "status", "order_id", "boxes", "weight", "unit", "carrier", "csv_row"}
            if set(obj.keys()) != req:
                return ["FIX: Expected order_id, boxes, weight, unit, carrier, csv_row."]
            oid, bx, wt, un, cr, row = obj["order_id"], obj["boxes"], obj["weight"], obj["unit"], obj["carrier"], obj["csv_row"]
            if not (_pos_int(oid) and _pos_int(bx) and _pos_int(wt) and un in ("lb", "kg") and cr in ("UPS", "FedEx", "USPS", "DHL")):
                return ["FIX: Invalid shipping manifest values."]
            if row != f"{oid},{bx},{wt},{un},{cr}":
                return ["FIX: csv_row does not match shipping fields."]
            return []

        if wf == "voice-symptom-timeline":
            req = {"task_id", "status", "date", "time", "severity", "note", "csv_row"}
            if set(obj.keys()) != req:
                return ["FIX: Expected date, time, severity, note, csv_row."]
            dt, tm, sv, nt, row = obj["date"], obj["time"], obj["severity"], obj["note"], obj["csv_row"]
            if not (_is_iso_day(dt) and _is_hhmm(tm) and type(sv) is int and 1 <= sv <= 10 and _nonempty_clean(nt, csv_safe=True)):
                return ["FIX: Invalid symptom date, time (HH:MM), severity (1-10), or note."]
            if row != f"{dt},{tm},{sv},{nt}":
                return ["FIX: csv_row does not match symptom fields."]
            return []

    return ["FIX: Output must include rendered task_id and status."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(output_text)
    if errs:
        return errs
    out = _strict_json(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _exact_match(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
