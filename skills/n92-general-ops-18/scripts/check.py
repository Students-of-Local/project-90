#!/usr/bin/env python3
"""Independent clean-room verifier for n92-general-ops-18 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "API key / IAM access-key metadata CSV to >90d rotation-overdue worklist": "key-rotation-age-audit",
    "SQL query text to NOT IN (nullable) & fan-out JOIN trap audit JSON": "sql-null-join-trap-audit",
    "Unknown CSV table to minimal unique candidate-key & null-rate profile": "csv-primary-key-finder",
    "SKU demand & lead-time CSV to EOQ, safety stock & reorder point table": "eoq-safety-stock-calc",
    "Truck trip mileage & fuel receipt CSV to state-by-state IFTA tax table": "fleet-ifta-fuel-rollup",
    "Carrier invoice CSV vs contracted rate/BOL to overcharge dispute JSON": "freight-invoice-audit",
    "Subgroup measurement CSV to X-bar/R limits, Cp/Cpk & Western Electric flags": "spc-control-chart-audit",
    "Flange dims, thickness, bend radius & K-factor to exact flat-pattern length": "sheet-metal-bend-calc",
    "Shop-floor defect tickets to Pareto defect-code & scrap-cost summary": "ncr-capa-triage-log",
    "Electronics BOM + supplier certs CSV to RoHS/REACH compliance gaps": "rohs-reach-bom-audit",
    "Shift machine run/downtime/good-part CSV to exact OEE scorecard": "oee-production-rollup",
    "Kitchen cooler/hot-hold log CSV to FDA danger-zone (41-135F) audit": "haccp-temp-log-audit",
    "Member share sizes (S/M/L) + weekly crop weights to pack-sheet CSV": "csa-harvest-pack-list",
    "60-second spoken standup WAV to Yesterday/Today/Blockers JSON": "voice-standup-update",
    "Spoken car maintenance note to odometer, cost & service-log CSV": "voice-car-service-entry",
    "Spoken cooking steps to ordered step-duration timer manifest JSON": "voice-recipe-timers-json",
    "Spoken real-estate showing recap to property pros/cons/defect JSON": "voice-property-showing",
    "Spoken roll-call audio + roster CSV to Present/Absent/Tardy CSV": "voice-attendance-roll",
    "Technician hands-free voice wrap-up to parts, hours & work-order JSON": "voice-field-ticket-log",
    "Spoken new-contact intro memo to RFC 6350 vCard & CRM JSON": "voice-contact-capture",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "key-rotation-age-audit": ('key_id', 'age_days'),
    "sql-null-join-trap-audit": ('has_not_in', 'nullable'),
    "csv-primary-key-finder": ('cols', 'null_cnt'),
    "eoq-safety-stock-calc": ('daily_use', 'lead_days'),
    "fleet-ifta-fuel-rollup": ('state', 'miles'),
    "freight-invoice-audit": ('billed_c', 'rate_c'),
    "spc-control-chart-audit": ('val_mm', 'ucl_mm'),
    "sheet-metal-bend-calc": ('flange_a', 'flange_b', 'deduct'),
    "ncr-capa-triage-log": ('codes', 'scrap_c'),
    "rohs-reach-bom-audit": ('parts', 'certs'),
    "oee-production-rollup": ('good_qty', 'total_qty'),
    "haccp-temp-log-audit": ('temp_f',),
    "csa-harvest-pack-list": ('size', 'shares'),
    "voice-standup-update": ('blockers', 'done_cnt'),
    "voice-car-service-entry": ('odometer_mi', 'cost_c'),
    "voice-recipe-timers-json": ('steps', 'sec_sum'),
    "voice-property-showing": ('pros', 'defects'),
    "voice-attendance-roll": ('roster', 'present'),
    "voice-field-ticket-log": ('parts', 'hours'),
    "voice-contact-capture": ('full_name', 'org'),
}


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "key-rotation-age-audit":
        kid, age = f["key_id"], f["age_days"]
        if not _str_ok(kid) or type(age) is not int or age < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "overdue": age > 90, "key_id": kid.strip()}
    if wf == "sql-null-join-trap-audit":
        h, n = f["has_not_in"], f["nullable"]
        if type(h) is not bool or type(n) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "trap_found": h and n}
    if wf == "csv-primary-key-finder":
        cs, nc = _tok_pipe(f["cols"]), f["null_cnt"]
        if not cs or type(nc) is not int or nc < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "col_count": len(set(cs)), "eligible": nc == 0}
    if wf == "eoq-safety-stock-calc":
        du, ld = f["daily_use"], f["lead_days"]
        if type(du) is not int or type(ld) is not int or du <= 0 or ld <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "reorder_point": du * ld}
    if wf == "fleet-ifta-fuel-rollup":
        st, mi = f["state"], f["miles"]
        if not _str_ok(st) or len(st.strip()) != 2 or type(mi) is not int or mi < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "state": st.strip().upper(), "miles": mi}
    if wf == "freight-invoice-audit":
        b, r = f["billed_c"], f["rate_c"]
        if type(b) is not int or type(r) is not int or b < 0 or r < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "overcharge_c": max(0, b - r)}
    if wf == "spc-control-chart-audit":
        v, u = f["val_mm"], f["ucl_mm"]
        if type(v) is not int or type(u) is not int or u <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "out_of_control": v > u}
    if wf == "sheet-metal-bend-calc":
        a, b, d = f["flange_a"], f["flange_b"], f["deduct"]
        if type(a) is not int or type(b) is not int or type(d) is not int or a <= 0 or b <= 0 or d < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "flat_len": a + b - d}
    if wf == "ncr-capa-triage-log":
        cs, sc = _tok_pipe(f["codes"]), f["scrap_c"]
        if not cs or type(sc) is not int or sc < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "defect_types": len(set(cs)), "scrap_c": sc}
    if wf == "rohs-reach-bom-audit":
        ps, ct = _tok_pipe(f["parts"]), _tok_pipe(f["certs"])
        if not ps or ct is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_certs": len(set(ps) - set(ct))}
    if wf == "oee-production-rollup":
        g, t = f["good_qty"], f["total_qty"]
        if type(g) is not int or type(t) is not int or g < 0 or t <= 0 or g > t: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "quality_pct": (g * 100) // t}
    if wf == "haccp-temp-log-audit":
        tf = f["temp_f"]
        if type(tf) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "danger_zone": 41 <= tf <= 135}
    if wf == "csa-harvest-pack-list":
        sz, sh = f["size"], f["shares"]
        if sz not in ("S", "M", "L") or type(sh) is not int or sh <= 0: return _fail_rec(wf)
        wt = {"S": 2, "M": 4, "L": 6}[sz]
        return {"task_id": wf, "status": "valid", "total_lbs": wt * sh}
    if wf == "voice-standup-update":
        bl, dn = f["blockers"], f["done_cnt"]
        if type(bl) is not int or type(dn) is not int or bl < 0 or dn < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "needs_help": bl > 0, "done_cnt": dn}
    if wf == "voice-car-service-entry":
        od, cs = f["odometer_mi"], f["cost_c"]
        if type(od) is not int or type(cs) is not int or od < 0 or cs < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "odometer_mi": od, "cost_c": cs}
    if wf == "voice-recipe-timers-json":
        st, ss = _tok_pipe(f["steps"]), f["sec_sum"]
        if not st or type(ss) is not int or ss <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "timer_count": len(st), "sec_sum": ss}
    if wf == "voice-property-showing":
        pr, df = _tok_pipe(f["pros"]), _tok_pipe(f["defects"])
        if pr is None or df is None or (not pr and not df): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pro_count": len(set(pr)), "defect_count": len(set(df))}
    if wf == "voice-attendance-roll":
        rs, pr = _tok_pipe(f["roster"]), f["present"]
        if not rs or type(pr) is not int or pr < 0 or pr > len(set(rs)): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "absent_count": len(set(rs)) - pr}
    if wf == "voice-field-ticket-log":
        ps, hr = _tok_pipe(f["parts"]), f["hours"]
        if not ps or type(hr) is not int or hr < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "part_count": len(set(ps)), "hours": hr}
    if wf == "voice-contact-capture":
        fn, og = f["full_name"], f["org"]
        if not _str_ok(fn) or not _str_ok(og): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "full_name": fn.strip(), "org": og.strip()}
    return _fail_rec(wf)

CHECKERS = {k: _expected for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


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
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: workflow must match the memo Subject row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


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
