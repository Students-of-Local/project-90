#!/usr/bin/env python3
"""Independent clean-room verifier for n94-mixed-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Prose SOP/runbook Markdown to numbered role-owner verification CSV": "ops-sop-markdown-to-checklist",
    "Customer account CSV to canonicalized duplicate-entity review cluster CSV": "ops-spreadsheet-dup-fuzzy-rows",
    "Vendor master CSV + AP payout totals to W-9 & $600 1099-NEC audit": "ops-vendor-w9-tin-format-qa",
    "Campus/building permit CSV to lot-capacity & duplicate-plate audit": "parking-permit-roster-qa",
    "Project risk notes to Likelihood x Impact (1-5) scored register CSV": "project-risk-register-csv",
    "Country holiday calendar + date ranges to exact business-day count CSV": "quarterly-holiday-bizdays",
    "Slide deck prose numbers vs source CSV to exact figure-parity audit": "slide-chart-number-audit",
    "Multi-section financial table CSV to verified subtotal & grand-total audit": "spreadsheet-subtotal-verify",
    "Multi-response survey CSV to canonicalized categorical & 'Other' bucket CSV": "survey-open-text-dedupe",
    "Mixed-unit column CSV (kg/lbs, cm/in, MB/GB) to single canonical unit CSV": "table-unit-column-norm",
    "Submitted employee expense report CSV + policy caps to exception list": "travel-expense-policy-qa",
    "Account emails & contracts to unified Vendor-Owner-Support-Renewal CSV": "vendor-contact-matrix",
    "Monitor systems for intrusions or denial of service attacks, and report security breaches to appropriate personnel": "onet-14734-monitor-intrusions-denial-service-attacks",
    "Test issues such as system integration, performance": "onet-14750-test-issues-integration-performance-security",
    "Review sustainability program objectives, progress, or status to ensure compliance with policies, standards": "onet-15374-review-sustainability-program-objectives-progress",
    "OCI image digest + Cosign bundle JSON to Rekor identity audit": "sec-docker-cosign-verify",
    "Vehicle odometer & last-service CSV to overdue PM & DOT inspection list": "fleet-pm-maintenance-due",
    "Diagram supply chain models to help facilitate discussions with customers": "onet-15681-diagram-supply-chain-models-help",
    "Prepare graphs, charts, diagrams, or other aids to illustrate observations or conclusions": "onet-8645-prepare-graphs-charts-diagrams-aids",
    "CSS stylesheets to oversized inline data:image URI bundle bloat audit": "sw-ui-css-data-uri-bloat-scan",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "ops-sop-markdown-to-checklist": ('steps',),
    "ops-spreadsheet-dup-fuzzy-rows": ('names',),
    "ops-vendor-w9-tin-format-qa": ('payout', 'has_w9'),
    "parking-permit-roster-qa": ('plates', 'cap'),
    "project-risk-register-csv": ('like', 'impact'),
    "quarterly-holiday-bizdays": ('weekdays', 'holidays'),
    "slide-chart-number-audit": ('slide_n', 'csv_n'),
    "spreadsheet-subtotal-verify": ('parts', 'reported'),
    "survey-open-text-dedupe": ('vals', 'known'),
    "table-unit-column-norm": ('val', 'unit'),
    "travel-expense-policy-qa": ('amt', 'cap'),
    "vendor-contact-matrix": ('vendor', 'email'),
    "onet-14734-monitor-intrusions-denial-service-attacks": ('rps', 'limit'),
    "onet-14750-test-issues-integration-performance-security": ('tests_n', 'pass_n'),
    "onet-15374-review-sustainability-program-objectives-progress": ('target_pct', 'actual_pct'),
    "sec-docker-cosign-verify": ('digest', 'issuer'),
    "fleet-pm-maintenance-due": ('odo', 'last_pm', 'interval'),
    "onet-15681-diagram-supply-chain-models-help": ('nodes',),
    "onet-8645-prepare-graphs-charts-diagrams-aids": ('series',),
    "sw-ui-css-data-uri-bloat-scan": ('uri_kb', 'cap_kb'),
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
    if wf == "ops-sop-markdown-to-checklist":
        st = _tok_pipe(f["steps"])
        if not st: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "check_items": len(st)}
    if wf == "ops-spreadsheet-dup-fuzzy-rows":
        ns = _tok_pipe(f["names"])
        if not ns: return _fail_rec(wf)
        nm = [x.lower().replace(" ", "") for x in ns]
        return {"task_id": wf, "status": "valid", "dup_count": len(nm) - len(set(nm))}
    if wf == "ops-vendor-w9-tin-format-qa":
        py, w9 = f["payout"], f["has_w9"]
        if type(py) is not int or py < 0 or type(w9) is not bool: return _fail_rec(wf)
        nd = py >= 600
        return {"task_id": wf, "status": "valid", "needs_1099": nd, "w9_gap": nd and not w9}
    if wf == "parking-permit-roster-qa":
        pl, cp = _tok_pipe(f["plates"]), f["cap"]
        if not pl or type(cp) is not int or cp <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dup_plates": len(pl) - len(set(pl)), "over_cap": len(pl) > cp}
    if wf == "project-risk-register-csv":
        lk, im = f["like"], f["impact"]
        if type(lk) is not int or type(im) is not int or not (1 <= lk <= 5 and 1 <= im <= 5): return _fail_rec(wf)
        sc = lk * im
        return {"task_id": wf, "status": "valid", "score": sc, "tier": "high" if sc >= 15 else ("med" if sc >= 6 else "low")}
    if wf == "quarterly-holiday-bizdays":
        wd, ho = f["weekdays"], f["holidays"]
        if type(wd) is not int or type(ho) is not int or wd < 0 or ho < 0 or ho > wd: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "biz_days": wd - ho}
    if wf == "slide-chart-number-audit":
        sn, cn = f["slide_n"], f["csv_n"]
        if type(sn) is not int or type(cn) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "delta": sn - cn, "parity_ok": sn == cn}
    if wf == "spreadsheet-subtotal-verify":
        ps, rp = _num_pipe(f["parts"], signed=True), f["reported"]
        if not ps or type(rp) is not int: return _fail_rec(wf)
        s = sum(ps)
        return {"task_id": wf, "status": "valid", "calc_total": s, "tieout_ok": s == rp}
    if wf == "survey-open-text-dedupe":
        vl, kn = _tok_pipe(f["vals"]), _tok_pipe(f["known"])
        if not vl or kn is None: return _fail_rec(wf)
        ks = {x.lower() for x in kn}
        return {"task_id": wf, "status": "valid", "other_count": sum(1 for v in vl if v.lower() not in ks), "total_resp": len(vl)}
    if wf == "table-unit-column-norm":
        v, u = f["val"], f["unit"]
        if type(v) is not int or v < 0 or not _str_ok(u): return _fail_rec(wf)
        ul = u.strip().lower()
        if ul == "gb": return {"task_id": wf, "status": "valid", "mb_val": v * 1024}
        if ul == "mb": return {"task_id": wf, "status": "valid", "mb_val": v}
        return _fail_rec(wf)
    if wf == "travel-expense-policy-qa":
        am, cp = f["amt"], f["cap"]
        if type(am) is not int or type(cp) is not int or am < 0 or cp < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "over_policy": am > cp, "excess": max(0, am - cp)}
    if wf == "vendor-contact-matrix":
        vn, em = f["vendor"], f["email"]
        if not (_str_ok(vn) and _str_ok(em)) or "@" not in em: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "vendor": vn.strip(), "domain": em.strip().split("@", 1)[1].lower()}
    if wf == "onet-14734-monitor-intrusions-denial-service-attacks":
        rp, lm = f["rps"], f["limit"]
        if type(rp) is not int or type(lm) is not int or rp < 0 or lm <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ddos_alert": rp > lm}
    if wf == "onet-14750-test-issues-integration-performance-security":
        tn, pn = f["tests_n"], f["pass_n"]
        if type(tn) is not int or type(pn) is not int or tn <= 0 or pn < 0 or pn > tn: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "fail_n": tn - pn, "pass_pct": (pn * 100) // tn}
    if wf == "onet-15374-review-sustainability-program-objectives-progress":
        tp, ap = f["target_pct"], f["actual_pct"]
        if type(tp) is not int or type(ap) is not int or min(tp, ap) < 0 or max(tp, ap) > 100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "on_track": ap >= tp, "gap_pp": tp - ap}
    if wf == "sec-docker-cosign-verify":
        dg, is_ = f["digest"], f["issuer"]
        if not (_str_ok(dg) and _str_ok(is_)): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pinned": dg.strip().startswith("sha256:"), "issuer": is_.strip()}
    if wf == "fleet-pm-maintenance-due":
        od, lp, iv = f["odo"], f["last_pm"], f["interval"]
        if any(type(x) is not int or x < 0 for x in (od, lp, iv)) or iv == 0 or od < lp: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "miles_since": od - lp, "pm_due": (od - lp) >= iv}
    if wf == "onet-15681-diagram-supply-chain-models-help":
        nd = _tok_pipe(f["nodes"])
        if not nd: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "node_count": len(nd), "edge_count": max(0, len(nd) - 1)}
    if wf == "onet-8645-prepare-graphs-charts-diagrams-aids":
        sr = _num_pipe(f["series"], signed=True)
        if not sr: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "min_v": min(sr), "max_v": max(sr)}
    uk, ck = f["uri_kb"], f["cap_kb"]
    if type(uk) is not int or type(ck) is not int or uk < 0 or ck <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "bloat_flag": uk > ck, "excess_kb": max(0, uk - ck)}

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
            return [f"FIX: Wrong extraction for bullet key(s): [{pkeys}]. Strip any inner backslash quotes (write \"abc-xyz\" NOT \"\\\"abc-xyz\\\"\"), do NOT wrap in [...], keep exact spelling, emit bare ints without quotes and true/false as booleans."]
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
