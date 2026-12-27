#!/usr/bin/env python3
"""Independent clean-room verifier for n94-mixed-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Clinical trial stratified permuted-block randomization list balance check": "med-trial-block-randomization-audit",
    "21 CFR Part 11 EDC CRF audit-trail CSV to pre-lock change & reason check": "med-trial-edc-audit-trail-review",
    "Site regulatory binder Form FDA 1572 investigators vs medical license/CV": "med-trial-fda-1572-cv-expiry-audit",
    "Clinical trial IWRS/RTSM investigational drug kit expiry & site resupply": "med-trial-iwrs-kit-inventory-resupply",
    "Clinical trial central vs local lab numeric results to CTCAE/ULN ratio": "med-trial-lab-normal-range-shift",
    "Clinical trial returned-bottle pill count log to subject % adherence math": "med-trial-pill-count-adherence-pct",
    "Clinical trial protocol-deviation CSV to major/minor & IRB RNI SLA check": "med-trial-protocol-deviation-log",
    "Clinical trial SAE intake timestamps to 24h sponsor & 7/15d FDA IND clock": "med-trial-sae-24h-15day-clock-sla",
    "U-shaped manufacturing cell element times to 1..N operator staffing flex table": "mfg-u-cell-staffing-flex-table",
    "Precision wash-line conductivity, temp & surfactant CSV to bath-change log": "mfg-ultrasonic-wash-bath-audit",
    "Rotating machine RMS velocity mm/s CSV to ISO 10816/20816 zone alarm audit": "mfg-vibration-iso20816-alarm",
    "Value Stream Map process-box & inventory CSV to total lead-time & PCE % JSON": "mfg-vsm-leadtime-pce-rollup",
    "Part cut perimeter, alloy machinability & Q1..Q5 edge to waterjet cost JSON": "mfg-waterjet-garnet-qtier-cost",
    "Welder production weld-log CSV to AWS D1.1 / ASME IX 6-month continuity QA": "mfg-welder-6mo-continuity-log",
    "X-ray BGA ball-grid void-area CSV to IPC-A-610 <=25%/30% pass/fail log": "mfg-xray-bga-void-pct-audit",
    "Read blueprints, schematics, diagrams, or technical orders to determine methods and sequences of assembly": "onet-10893-read-blueprints-schematics-diagrams-technical",
    "Draft detail drawing or sketch for drafting room completion or to request parts fabrication by machine": "onet-1475-draft-detail-drawing-sketch-drafting",
    "Evaluate tool drawing designs by measuring drawing dimensions and comparing with original specifications": "onet-1483-evaluate-tool-drawing-designs-measuring",
    "Identify and document stones' clarity characteristics, using plot diagrams": "onet-15096-identify-document-stones-clarity-characteristics",
    "Active keycard badge CSV vs HR offboarding CSV to unrevoked badge alert": "ops-mailroom-badge-access-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "med-trial-block-randomization-audit": ('arm_a', 'arm_b'),
    "med-trial-edc-audit-trail-review": ('changes', 'missing_rsn'),
    "med-trial-fda-1572-cv-expiry-audit": ('inv_cnt', 'expired'),
    "med-trial-iwrs-kit-inventory-resupply": ('on_site', 'min_par'),
    "med-trial-lab-normal-range-shift": ('val_num', 'uln'),
    "med-trial-pill-count-adherence-pct": ('taken', 'expected'),
    "med-trial-protocol-deviation-log": ('severity', 'days_open'),
    "med-trial-sae-24h-15day-clock-sla": ('hrs_elap', 'is_fatal'),
    "mfg-u-cell-staffing-flex-table": ('work_sec', 'takt_sec'),
    "mfg-ultrasonic-wash-bath-audit": ('cond_us', 'max_us'),
    "mfg-vibration-iso20816-alarm": ('rms_x10', 'zone_lim'),
    "mfg-vsm-leadtime-pce-rollup": ('va_sec', 'lt_sec'),
    "mfg-waterjet-garnet-qtier-cost": ('perim_in', 'qtier'),
    "mfg-welder-6mo-continuity-log": ('days_since', 'welds'),
    "mfg-xray-bga-void-pct-audit": ('void_pct', 'class_no'),
    "onet-10893-read-blueprints-schematics-diagrams-technical": ('doc_type', 'steps'),
    "onet-1475-draft-detail-drawing-sketch-drafting": ('part_id', 'scale'),
    "onet-1483-evaluate-tool-drawing-designs-measuring": ('meas_mm', 'spec_mm'),
    "onet-15096-identify-document-stones-clarity-characteristics": ('grade', 'inclusions'),
    "ops-mailroom-badge-access-audit": ('active', 'offboard'),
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



def _expected(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    if slug == "med-trial-block-randomization-audit":
        a, b = data["arm_a"], data["arm_b"]
        if type(a) is not int or type(b) is not int or a < 0 or b < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "delta": abs(a - b), "balanced": a == b}
    if slug == "med-trial-edc-audit-trail-review":
        ch, mr = data["changes"], data["missing_rsn"]
        if type(ch) is not int or type(mr) is not int or ch < 0 or mr < 0 or mr > ch: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "changes": ch, "part11_ok": mr == 0}
    if slug == "med-trial-fda-1572-cv-expiry-audit":
        ic, ex = data["inv_cnt"], data["expired"]
        if type(ic) is not int or type(ex) is not int or ic < 1 or ex < 0 or ex > ic: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "inv_cnt": ic, "binder_ok": ex == 0}
    if slug == "med-trial-iwrs-kit-inventory-resupply":
        os_, mp = data["on_site"], data["min_par"]
        if type(os_) is not int or type(mp) is not int or os_ < 0 or mp < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "order_kits": max(0, mp - os_), "resupply": os_ < mp}
    if slug == "med-trial-lab-normal-range-shift":
        vn, ul = data["val_num"], data["uln"]
        if type(vn) is not int or type(ul) is not int or vn < 0 or ul < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "uln_x10": (vn * 10) // ul, "elevated": vn > ul}
    if slug == "med-trial-pill-count-adherence-pct":
        tk, ex = data["taken"], data["expected"]
        if type(tk) is not int or type(ex) is not int or tk < 0 or ex < 1: return _fail_rec(slug)
        p = (tk * 100) // ex
        return {"task_id": slug, "status": "valid", "adherence_pct": p, "in_range": 80 <= p <= 120}
    if slug == "med-trial-protocol-deviation-log":
        sv, do = data["severity"], data["days_open"]
        if sv not in {"major", "minor"} or type(do) is not int or do < 0: return _fail_rec(slug)
        cap = 5 if sv == "major" else 30
        return {"task_id": slug, "status": "valid", "severity": sv, "sla_breach": do > cap}
    if slug == "med-trial-sae-24h-15day-clock-sla":
        he, fl = data["hrs_elap"], data["is_fatal"]
        if type(he) is not int or he < 0 or type(fl) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "sponsor_24h_ok": he <= 24, "fda_7d": fl}
    if slug == "mfg-u-cell-staffing-flex-table":
        ws, ts = data["work_sec"], data["takt_sec"]
        if type(ws) is not int or type(ts) is not int or ws < 1 or ts < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "operators": (ws + ts - 1) // ts}
    if slug == "mfg-ultrasonic-wash-bath-audit":
        cu, mu = data["cond_us"], data["max_us"]
        if type(cu) is not int or type(mu) is not int or cu < 0 or mu < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "change_bath": cu > mu}
    if slug == "mfg-vibration-iso20816-alarm":
        rx, zl = data["rms_x10"], data["zone_lim"]
        if type(rx) is not int or type(zl) is not int or rx < 0 or zl < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "alarm": rx > zl, "margin_x10": zl - rx}
    if slug == "mfg-vsm-leadtime-pce-rollup":
        va, lt = data["va_sec"], data["lt_sec"]
        if type(va) is not int or type(lt) is not int or va < 0 or lt < 1 or va > lt: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "pce_pct": (va * 100) // lt}
    if slug == "mfg-waterjet-garnet-qtier-cost":
        pi, qt = data["perim_in"], data["qtier"]
        if type(pi) is not int or pi < 1 or qt not in {"Q1", "Q2", "Q3", "Q4", "Q5"}: return _fail_rec(slug)
        m = int(qt[1])
        return {"task_id": slug, "status": "valid", "est_usd": pi * m}
    if slug == "mfg-welder-6mo-continuity-log":
        ds, wl = data["days_since"], data["welds"]
        if type(ds) is not int or type(wl) is not int or ds < 0 or wl < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "continuous": (ds <= 180) and (wl >= 1)}
    if slug == "mfg-xray-bga-void-pct-audit":
        vp, cn = data["void_pct"], data["class_no"]
        if type(vp) is not int or vp < 0 or vp > 100 or cn not in {2, 3}: return _fail_rec(slug)
        lim = 30 if cn == 2 else 25
        return {"task_id": slug, "status": "valid", "ipc_pass": vp <= lim, "limit_pct": lim}
    if slug == "onet-10893-read-blueprints-schematics-diagrams-technical":
        dt, st = data["doc_type"], data["steps"]
        if dt not in {"blueprint", "schematic", "diagram"} or type(st) is not int or st < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "doc_type": dt, "steps": st}
    if slug == "onet-1475-draft-detail-drawing-sketch-drafting":
        pi, sc = data["part_id"], data["scale"]
        if not _str_ok(pi) or not _str_ok(sc): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "part_id": pi.strip().upper(), "scale": sc.strip()}
    if slug == "onet-1483-evaluate-tool-drawing-designs-measuring":
        mm, sm = data["meas_mm"], data["spec_mm"]
        if type(mm) is not int or type(sm) is not int or mm < 1 or sm < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "delta_mm": mm - sm, "exact": mm == sm}
    if slug == "onet-15096-identify-document-stones-clarity-characteristics":
        gr, ic = data["grade"], data["inclusions"]
        if gr not in {"IF", "VVS", "VS", "SI", "I"} or type(ic) is not int or ic < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "grade": gr, "clean_plot": ic == 0}
    if slug == "ops-mailroom-badge-access-audit":
        ac, ob = _tok_pipe(data["active"]), _tok_pipe(data["offboard"])
        if not ac or not ob: return _fail_rec(slug)
        h = len(set(ac) & set(ob))
        return {"task_id": slug, "status": "valid", "unrevoked_cnt": h, "alert": h > 0}
    return _fail_rec(slug)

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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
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
