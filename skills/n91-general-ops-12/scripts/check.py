#!/usr/bin/env python3
"""Independent clean-room verifier for n91-general-ops-12 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Route freshness table to exact RFC 9111 Cache-Control headers": "http-cache-header-gen",
    "GraphQL query + schema to exact nesting depth & complexity score": "graphql-depth-cost-audit",
    "Endpoint sunset schedule to RFC 8594 Sunset & Deprecation headers": "api-deprecation-headers",
    "Workload profile (read-heavy/write-heavy/embedded) to SQLite PRAGMAs": "sqlite-pragma-profile",
    "AWS/GCP/Azure CUR billing CSV to service & tag cost-spike JSON": "cloud-bill-anomaly-rollup",
    "Cloud resource inventory CSV to missing-tag (owner/env/cost-center) report": "cloud-tag-compliance-audit",
    "Unattached EBS/IP/snapshot CSV to monthly savings dry-run manifest": "idle-cloud-resource-audit",
    "Mixed DMS/DM/UTM survey coordinates to verified WGS84 decimal CSV": "coord-dms-to-decimal",
    "Resistor/capacitor/inductor specs to cutoff frequency, time-constant & E24 match": "rc-rlc-circuit-calc",
    "Fluid viscosity, flow rate & pipe ID to velocity, Reynolds & Darcy head-loss": "pipe-flow-reynolds-calc",
    "Municipal/well water lab CSV to EPA MCL/secondary-standard compliance JSON": "water-quality-epa-audit",
    "Fuel & kWh utility CSV + EPA eGRID factors to exact tCO2e inventory": "ghg-scope12-emissions",
    "Calibration standard absorbance CSV to linear regression & unknown conc JSON": "spectroscopy-beer-lambert",
    "Withheld email/doc metadata to FRCP 26(b)(5) privilege log CSV": "privilege-log-table",
    "Law-firm LEDES/UTBMS time-entry CSV to block-billing & math audit": "legal-billing-utbms-audit",
    "LLC/Corp state registrations CSV to annual-report & franchise-tax .ics": "entity-annual-report-ics",
    "FOIA/public-records filing log CSV to 20-business-day statutory SLA audit": "foia-request-tracker",
    "Draft HIPAA Business Associate Agreement to 45 CFR 164.504 checklist": "hipaa-baa-clause-check",
    "Topic list + total minutes to exact timeboxed meeting schedule": "meeting-agenda-timebox",
    "Subscription start/cancel CSV to monthly logo & MRR retention table": "cohort-churn-table",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "http-cache-header-gen": ('max_age_s', 'is_public'),
    "graphql-depth-cost-audit": ('depth', 'max_depth'),
    "api-deprecation-headers": ('days_left', 'has_link'),
    "sqlite-pragma-profile": ('profile',),
    "cloud-bill-anomaly-rollup": ('costs_c', 'cap_c'),
    "cloud-tag-compliance-audit": ('tags_seen',),
    "idle-cloud-resource-audit": ('item_costs_c',),
    "coord-dms-to-decimal": ('deg', 'min'),
    "rc-rlc-circuit-calc": ('r_ohm', 'c_uf'),
    "pipe-flow-reynolds-calc": ('re_num',),
    "water-quality-epa-audit": ('lead_ppb', 'limit_ppb'),
    "ghg-scope12-emissions": ('kwh', 'factor_g'),
    "spectroscopy-beer-lambert": ('abs_vals',),
    "privilege-log-table": ('doc_ids', 'priv_basis'),
    "legal-billing-utbms-audit": ('hrs_x10', 'rate_c'),
    "entity-annual-report-ics": ('states',),
    "foia-request-tracker": ('bus_days',),
    "hipaa-baa-clause-check": ('clauses',),
    "meeting-agenda-timebox": ('topic_mins', 'total_min'),
    "cohort-churn-table": ('start_n', 'end_n'),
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



def v_cache(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ma, pb = d["max_age_s"], d["is_public"]
    if type(ma) is not int or ma < 0 or type(pb) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "header": f"{'public' if pb else 'private'}, max-age={ma}"}

def v_gql(s: str, d: dict[str, Any]) -> dict[str, Any]:
    dp, md = d["depth"], d["max_depth"]
    if type(dp) is not int or type(md) is not int or dp < 0 or md <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "allowed": (dp <= md)}

def v_dep(s: str, d: dict[str, Any]) -> dict[str, Any]:
    dl, hl = d["days_left"], d["has_link"]
    if type(dl) is not int or type(hl) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "compliant": (dl >= 0 and hl)}

def v_sq(s: str, d: dict[str, Any]) -> dict[str, Any]:
    pr = d["profile"]
    if pr not in ("read_heavy", "write_heavy", "embedded"): return _fail_rec(s)
    return {"task_id": s, "status": "valid", "journal_mode": ("DELETE" if pr == "embedded" else "WAL")}

def v_cur(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cs, cp = _num_pipe(d["costs_c"]), d["cap_c"]
    if cs is None or type(cp) is not int or cp <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "spikes": len([x for x in cs if x > cp]), "total_c": sum(cs)}

def v_tag(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ts = _tok_pipe(d["tags_seen"])
    if ts is None: return _fail_rec(s)
    st = set(ts)
    ms = sorted(k for k in ("cost_center", "env", "owner") if k not in st)
    return {"task_id": s, "status": "valid", "missing": ms, "ok": len(ms) == 0}

def v_idle(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ic = _num_pipe(d["item_costs_c"])
    if ic is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "savings_c": sum(ic), "count": len(ic)}

def v_dms(s: str, d: dict[str, Any]) -> dict[str, Any]:
    dg, mn = d["deg"], d["min"]
    if type(dg) is not int or type(mn) is not int or dg < 0 or dg > 180 or mn < 0 or mn >= 60: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "dec_x100": dg * 100 + (mn * 100) // 60}

def v_rc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    r, c = d["r_ohm"], d["c_uf"]
    if type(r) is not int or type(c) is not int or r <= 0 or c <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "tau_us": c * r}

def v_re(s: str, d: dict[str, Any]) -> dict[str, Any]:
    rn = d["re_num"]
    if type(rn) is not int or rn < 0: return _fail_rec(s)
    rg = "laminar" if rn < 2300 else ("turbulent" if rn > 4000 else "transitional")
    return {"task_id": s, "status": "valid", "regime": rg}

def v_epa(s: str, d: dict[str, Any]) -> dict[str, Any]:
    pb, lm = d["lead_ppb"], d["limit_ppb"]
    if type(pb) is not int or type(lm) is not int or pb < 0 or lm <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "compliant": (pb <= lm)}

def v_ghg(s: str, d: dict[str, Any]) -> dict[str, Any]:
    kw, fg = d["kwh"], d["factor_g"]
    if type(kw) is not int or type(fg) is not int or kw < 0 or fg < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "kg_co2e": (kw * fg) // 1000}

def v_beer(s: str, d: dict[str, Any]) -> dict[str, Any]:
    av = _num_pipe(d["abs_vals"])
    if av is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "monotonic": (av == sorted(av)), "points": len(av)}

def v_priv(s: str, d: dict[str, Any]) -> dict[str, Any]:
    di, pb = _tok_pipe(d["doc_ids"]), d["priv_basis"]
    if di is None or pb not in ("ac", "wp", "jd"): return _fail_rec(s)
    return {"task_id": s, "status": "valid", "doc_count": len(set(di)), "basis": pb}

def v_utb(s: str, d: dict[str, Any]) -> dict[str, Any]:
    hx, rc = d["hrs_x10"], d["rate_c"]
    if type(hx) is not int or type(rc) is not int or hx < 0 or rc < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "fee_c": (hx * rc) // 10}

def v_ent(s: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _tok_pipe(d["states"])
    if st is None or any(len(x) != 2 or not x.isalpha() for x in st): return _fail_rec(s)
    return {"task_id": s, "status": "valid", "filing_count": len(set(st))}

def v_foia(s: str, d: dict[str, Any]) -> dict[str, Any]:
    bd = _num_pipe(d["bus_days"])
    if bd is None: return _fail_rec(s)
    ov = len([x for x in bd if x > 20])
    return {"task_id": s, "status": "valid", "overdue": ov, "ok": (ov == 0)}

def v_baa(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cl = _tok_pipe(d["clauses"])
    if cl is None: return _fail_rec(s)
    st = set(cl)
    ms = sorted(k for k in ("breach_notice", "permitted_uses", "safeguards") if k not in st)
    return {"task_id": s, "status": "valid", "missing": ms, "compliant": len(ms) == 0}

def v_mtg(s: str, d: dict[str, Any]) -> dict[str, Any]:
    tm, tot = _num_pipe(d["topic_mins"]), d["total_min"]
    if tm is None or type(tot) is not int or tot <= 0: return _fail_rec(s)
    sm = sum(tm)
    return {"task_id": s, "status": "valid", "scheduled_min": sm, "fits": (sm <= tot)}

def v_churn(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sn, en = d["start_n"], d["end_n"]
    if type(sn) is not int or type(en) is not int or sn <= 0 or en < 0 or en > sn: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "retention_bps": (en * 10000) // sn}

CHECKERS = {
    "http-cache-header-gen": v_cache,
    "graphql-depth-cost-audit": v_gql,
    "api-deprecation-headers": v_dep,
    "sqlite-pragma-profile": v_sq,
    "cloud-bill-anomaly-rollup": v_cur,
    "cloud-tag-compliance-audit": v_tag,
    "idle-cloud-resource-audit": v_idle,
    "coord-dms-to-decimal": v_dms,
    "rc-rlc-circuit-calc": v_rc,
    "pipe-flow-reynolds-calc": v_re,
    "water-quality-epa-audit": v_epa,
    "ghg-scope12-emissions": v_ghg,
    "spectroscopy-beer-lambert": v_beer,
    "privilege-log-table": v_priv,
    "legal-billing-utbms-audit": v_utb,
    "entity-annual-report-ics": v_ent,
    "foia-request-tracker": v_foia,
    "hipaa-baa-clause-check": v_baa,
    "meeting-agenda-timebox": v_mtg,
    "cohort-churn-table": v_churn,
}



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
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if wf is None:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
        elif s.startswith("- ") and ": " in s:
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
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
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
