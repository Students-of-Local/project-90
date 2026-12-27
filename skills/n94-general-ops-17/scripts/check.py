#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-17 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Legislative bill XML/HTML strike/underline tags to net statutory delta": "leg-bill-text-amendment-diff",
    "Municipal court citation, bail & disposition CSV to ledger reconciliation": "leg-municipal-bail-forfeit-tie",
    "Agency record series inventory CSV to NARA General Records Schedule map": "leg-nara-grs-retention-map",
    "Agency public-facing forms inventory to Paperwork Reduction Act OMB audit": "leg-pra-omb-control-expiry",
    "Test-case CSV/table to syntactically valid Gherkin .feature file": "gherkin-feature-gen",
    "Canary vs baseline metrics CSV + step thresholds to promote/rollback JSON": "sw-qa-canary-progression-gate",
    "Base vs PR OCI image layer size JSON to MB delta & unexpected-pkg gate": "sw-qa-container-image-bloat-gate",
    "Long-run soak test RSS/heap telemetry CSV to linear leak-slope verdict": "sw-qa-soak-memory-slope-audit",
    "Building capital-component CSV (useful life & cost) to 10-yr reserve plan": "hoa-reserve-study-rollup",
    "Open opportunities CSV to stale-stage, past-close-date & missing-field audit": "crm-pipeline-hygiene",
    "Program complex robotic systems, such as vision systems": "onet-16577-program-complex-robotic-vision",
    "Develop specialized computer software routines to customize and integrate image analysis": "onet-16984-develop-specialized-computer-software-routines",
    "Verify integrity and accuracy of data contained in remote sensing image analysis systems": "onet-16986-verify-integrity-accuracy-data-contained",
    "Adjust remotely sensed images for optimum presentation by using software to select image displays": "onet-16997-adjust-remotely-sensed-images-optimum",
    "Compile and format image data to increase its usefulness": "onet-18265-compile-format-image-data-increase",
    "Dry-bulb temp, RH% & pressure to Tetens/Buck dew-point & enthalpy": "std-psychrometric-dewpoint-rh",
    "Collect information from individuals to compile vital statistics about the general health of community members": "onet-19040-collect-individuals-compile-vital-statistics",
    "Develop plans or formal contracts for individuals, families, or community groups to improve overall health": "onet-19041-develop-plans-formal-contracts-individuals",
    "Report incidences of child or elder abuse, neglect, or threats of harm to authorities, as required": "onet-19042-report-incidences-child-elder-abuse",
    "Develop educational materials and programs for community agencies, local government, and state government": "onet-20235-develop-educational-programs-community-agencies",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "leg-bill-text-amendment-diff": ('bill_id', 'added_sec', 'struck_sec'),
    "leg-municipal-bail-forfeit-tie": ('docket', 'bail_in', 'forfeit_out', 'refund_out'),
    "leg-nara-grs-retention-map": ('grs_code', 'years'),
    "leg-pra-omb-control-expiry": ('omb_ok', 'days_left'),
    "gherkin-feature-gen": ('has_given', 'has_when', 'has_then'),
    "sw-qa-canary-progression-gate": ('svc', 'err_bp', 'max_bp'),
    "sw-qa-container-image-bloat-gate": ('img', 'base_mb', 'pr_mb'),
    "sw-qa-soak-memory-slope-audit": ('start_mb', 'end_mb', 'hours'),
    "hoa-reserve-study-rollup": ('cost_usd', 'life_yr'),
    "crm-pipeline-hygiene": ('age_days', 'has_owner'),
    "onet-16577-program-complex-robotic-vision": ('fps', 'latency_ms'),
    "onet-16984-develop-specialized-computer-software-routines": ('bands', 'tile_px'),
    "onet-16986-verify-integrity-accuracy-data-contained": ('total_px', 'bad_px'),
    "onet-16997-adjust-remotely-sensed-images-optimum": ('gamma_x10', 'gain_x10'),
    "onet-18265-compile-format-image-data-increase": ('fmt', 'layers'),
    "std-psychrometric-dewpoint-rh": ('temp_c', 'rh_pct'),
    "onet-19040-collect-individuals-compile-vital-statistics": ('births', 'deaths'),
    "onet-19041-develop-plans-formal-contracts-individuals": ('goals_cnt', 'signed'),
    "onet-19042-report-incidences-child-elder-abuse": ('urgent', 'filed_hr'),
    "onet-20235-develop-educational-programs-community-agencies": ('modules', 'audience'),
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



def _exp_go17(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    def parts(v: Any) -> list[str] | None:
        if not ok(v): return None
        ps = [p.strip() for p in v.split("|")]
        return ps if ps and all(ps) else None
    if wf == "leg-bill-text-amendment-diff":
        a, s = f["added_sec"], f["struck_sec"]
        if not ok(f["bill_id"]) or type(a) is not int or type(s) is not int or a < 0 or s < 0: return bad
        return {"task_id": wf, "status": "valid", "bill_id": f["bill_id"].strip().upper(), "net_sections": a - s}
    if wf == "leg-municipal-bail-forfeit-tie":
        bi, fo, ro = f["bail_in"], f["forfeit_out"], f["refund_out"]
        if not ok(f["docket"]) or type(bi) is not int or type(fo) is not int or type(ro) is not int or bi < 0 or fo < 0 or ro < 0: return bad
        return {"task_id": wf, "status": "valid", "docket": f["docket"].strip().upper(), "reconciled": bi == (fo + ro), "variance": bi - (fo + ro)}
    if wf == "leg-nara-grs-retention-map":
        if not ok(f["grs_code"]) or type(f["years"]) is not int or f["years"] < 0: return bad
        return {"task_id": wf, "status": "valid", "grs_code": f["grs_code"].strip().upper(), "permanent": f["years"] == 0}
    if wf == "leg-pra-omb-control-expiry":
        if type(f["omb_ok"]) is not bool or type(f["days_left"]) is not int: return bad
        return {"task_id": wf, "status": "valid", "compliant": f["omb_ok"] and f["days_left"] > 0, "renew_soon": 0 < f["days_left"] <= 60}
    if wf == "gherkin-feature-gen":
        if type(f["has_given"]) is not bool or type(f["has_when"]) is not bool or type(f["has_then"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "gherkin_ok": f["has_given"] and f["has_when"] and f["has_then"]}
    if wf == "sw-qa-canary-progression-gate":
        eb, mb = f["err_bp"], f["max_bp"]
        if not ok(f["svc"]) or type(eb) is not int or type(mb) is not int or eb < 0 or mb <= 0: return bad
        return {"task_id": wf, "status": "valid", "svc": f["svc"].strip().lower(), "action": "promote" if eb <= mb else "rollback"}
    if wf == "sw-qa-container-image-bloat-gate":
        bm, pm = f["base_mb"], f["pr_mb"]
        if not ok(f["img"]) or type(bm) is not int or type(pm) is not int or bm <= 0 or pm <= 0: return bad
        return {"task_id": wf, "status": "valid", "img": f["img"].strip().lower(), "delta_mb": pm - bm, "bloat_warn": (pm - bm) > 50}
    if wf == "sw-qa-soak-memory-slope-audit":
        sm, em, hr = f["start_mb"], f["end_mb"], f["hours"]
        if type(sm) is not int or type(em) is not int or type(hr) is not int or sm < 0 or em < 0 or hr <= 0: return bad
        sl = (em - sm) // hr
        return {"task_id": wf, "status": "valid", "mb_per_hr": sl, "leak_flag": sl >= 5}
    if wf == "hoa-reserve-study-rollup":
        cu, ly = f["cost_usd"], f["life_yr"]
        if type(cu) is not int or type(ly) is not int or cu <= 0 or ly <= 0: return bad
        return {"task_id": wf, "status": "valid", "annual_reserve": cu // ly}
    if wf == "crm-pipeline-hygiene":
        if type(f["age_days"]) is not int or f["age_days"] < 0 or type(f["has_owner"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "stale": f["age_days"] > 30, "hygiene_ok": f["age_days"] <= 30 and f["has_owner"]}
    if wf == "onet-16577-program-complex-robotic-vision":
        if type(f["fps"]) is not int or type(f["latency_ms"]) is not int or f["fps"] <= 0 or f["latency_ms"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "realtime_ok": f["fps"] >= 30 and f["latency_ms"] <= 50}
    if wf == "onet-16984-develop-specialized-computer-software-routines":
        if type(f["bands"]) is not int or type(f["tile_px"]) is not int or f["bands"] <= 0 or f["tile_px"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "multispectral": f["bands"] >= 4, "tile_px": f["tile_px"]}
    if wf == "onet-16986-verify-integrity-accuracy-data-contained":
        tp, bp = f["total_px"], f["bad_px"]
        if type(tp) is not int or type(bp) is not int or tp <= 0 or bp < 0 or bp > tp: return bad
        return {"task_id": wf, "status": "valid", "valid_pct": ((tp - bp) * 100) // tp}
    if wf == "onet-16997-adjust-remotely-sensed-images-optimum":
        if type(f["gamma_x10"]) is not int or type(f["gain_x10"]) is not int or f["gamma_x10"] <= 0 or f["gain_x10"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "brighten": f["gamma_x10"] > 10 or f["gain_x10"] > 10}
    if wf == "onet-18265-compile-format-image-data-increase":
        if f["fmt"] not in ("geotiff", "cog", "netcdf") or type(f["layers"]) is not int or f["layers"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "fmt": f["fmt"], "cloud_ready": f["fmt"] == "cog"}
    if wf == "std-psychrometric-dewpoint-rh":
        tc, rh = f["temp_c"], f["rh_pct"]
        if type(tc) is not int or type(rh) is not int or not (-40 <= tc <= 60) or not (1 <= rh <= 100): return bad
        dp = tc - ((100 - rh) // 5)
        return {"task_id": wf, "status": "valid", "dewpoint_c_approx": dp, "condense_risk": (tc - dp) <= 2}
    if wf == "onet-19040-collect-individuals-compile-vital-statistics":
        if type(f["births"]) is not int or type(f["deaths"]) is not int or f["births"] < 0 or f["deaths"] < 0: return bad
        return {"task_id": wf, "status": "valid", "natural_change": f["births"] - f["deaths"]}
    if wf == "onet-19041-develop-plans-formal-contracts-individuals":
        if type(f["goals_cnt"]) is not int or f["goals_cnt"] <= 0 or type(f["signed"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "active_plan": f["signed"] and f["goals_cnt"] >= 1}
    if wf == "onet-19042-report-incidences-child-elder-abuse":
        if type(f["urgent"]) is not bool or type(f["filed_hr"]) is not int or f["filed_hr"] < 0: return bad
        return {"task_id": wf, "status": "valid", "sla_ok": f["filed_hr"] <= (24 if f["urgent"] else 72)}
    if wf == "onet-20235-develop-educational-programs-community-agencies":
        if type(f["modules"]) is not int or f["modules"] <= 0 or f["audience"] not in ("agency", "local", "state"): return bad
        return {"task_id": wf, "status": "valid", "modules": f["modules"], "audience": f["audience"]}
    return bad

CHECKERS = {k: _exp_go17 for k in REQ_SCHEMA}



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
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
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
