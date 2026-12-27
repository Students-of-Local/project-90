#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Multi-tenant table DDL + access matrix to Postgres RLS SQL policies": "sql-rls-policy-gen",
    "Cache key namespace specs + QPS to per-key TTL jitter & stale bounds": "sw-api-cache-stampede-ttl-jitter",
    "CDDL / binary CBOR payload specs to canonical tag & int-key audit": "sw-api-msgpack-cbor-schema-check",
    "OpenAPI 3.1 paths to unique camelCase/snake_case operationId audit": "sw-api-openapi-sdk-operationid",
    "Monthly finance & ops CSVs to verified executive KPI summary JSON": "board-kpi-packet-json",
    "Event spend CSV + attributed pipeline CSV to exact CPL & ROI scorecard": "conference-sponsor-roi",
    "Background screening vendor monthly orders CSV to turnaround & bill QA": "hr-biz-background-vendor-sla",
    "Annual L&D budget ledger + conference/course claims CSV to per-emp cap": "hr-biz-conference-l-and-d-roi",
    "RPO vendor monthly fee + req-fill SLA metrics CSV to penalty/bonus tie": "hr-biz-rpo-recruiter-sla-invoice",
    "Active staffing/consulting vendors + ACORD COI CSV to expiry & WC gate": "hr-biz-vendor-coi-staffing-audit",
    "Stock CSV to reorder purchase list": "inventory-reorder-alert",
    "Monitor operations to ensure that standards for sound and image projection quality are met": "onet-8030-monitor-operations-standards-sound-image",
    "Monthly client retainer cap + time-log CSV to rollover & overage invoice": "retainer-hours-burn-report",
    "Active user CSV vs contracted seat tiers to quarterly true-up invoice": "saas-seat-trueup-calc",
    "Use computer-aided design (CAD) software to prepare or evaluate network diagrams, floor plans": "onet-16067-use-computer-aided-design-cad",
    "Prepare detailed network specifications": "onet-18982-prepare-detailed-network-specifications-diagrams",
    "DynamoDB hourly RCU/WCU CSV to On-Demand vs Provisioned cost": "sec-aws-dynamodb-capacity",
    "Cloud service quota limits vs current usage CSV to >80% alerts": "sec-cloud-quota-headroom",
    "Hourly compute spend CSV + SP/RI rates to optimal $/hr commit": "sec-cloud-ri-savings-plan",
    "Custom metric tag schema CSV to high-cardinality explosion math": "sec-datadog-metric-cardinality",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "sql-rls-policy-gen": ('table_name', 'tenant_col', 'ops'),
    "sw-api-cache-stampede-ttl-jitter": ('ns', 'ttl_s', 'jitter_pct'),
    "sw-api-msgpack-cbor-schema-check": ('key_kind', 'sorted_ok'),
    "sw-api-openapi-sdk-operationid": ('op_ids',),
    "board-kpi-packet-json": ('cash', 'burn'),
    "conference-sponsor-roi": ('spend', 'leads', 'pipeline'),
    "hr-biz-background-vendor-sla": ('days_list', 'sla_max'),
    "hr-biz-conference-l-and-d-roi": ('claims', 'cap'),
    "hr-biz-rpo-recruiter-sla-invoice": ('hires', 'target', 'retainer'),
    "hr-biz-vendor-coi-staffing-audit": ('has_wc', 'has_gl', 'has_cyber'),
    "inventory-reorder-alert": ('on_hand', 'reorder_pt', 'order_qty'),
    "onet-8030-monitor-operations-standards-sound-image": ('lumen_ok', 'audio_db'),
    "retainer-hours-burn-report": ('cap_hr', 'logged_hr', 'rate'),
    "saas-seat-trueup-calc": ('active_seats', 'base_seats', 'unit_price'),
    "onet-16067-use-computer-aided-design-cad": ('nodes_n', 'links_n'),
    "onet-18982-prepare-detailed-network-specifications-diagrams": ('vlans', 'uplink_g'),
    "sec-aws-dynamodb-capacity": ('rcu', 'wcu'),
    "sec-cloud-quota-headroom": ('used', 'limit'),
    "sec-cloud-ri-savings-plan": ('min_hr', 'avg_hr'),
    "sec-datadog-metric-cardinality": ('cards',),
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
    if wf == "sql-rls-policy-gen":
        tn, tc, op = f["table_name"], f["tenant_col"], _tok_pipe(f["ops"])
        if not _str_ok(tn) or not _str_ok(tc) or not op:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "table_name": tn.strip(), "policy_n": len(op)}
    if wf == "sw-api-cache-stampede-ttl-jitter":
        ns, t, j = f["ns"], f["ttl_s"], f["jitter_pct"]
        if not _str_ok(ns) or type(t) is not int or type(j) is not int or t <= 0 or not (0 <= j <= 50):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ns": ns.strip(), "max_ttl": t + (t * j) // 100}
    if wf == "sw-api-msgpack-cbor-schema-check":
        kk, so = f["key_kind"], f["sorted_ok"]
        if kk not in ("int", "text") or type(so) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "canonical": kk == "int" and so}
    if wf == "sw-api-openapi-sdk-operationid":
        os_ = _tok_pipe(f["op_ids"])
        if not os_:
            return _fail_rec(wf)
        dn = len(os_) - len(set(os_))
        return {"task_id": wf, "status": "valid", "dup_n": dn, "unique_ok": dn == 0}
    if wf == "board-kpi-packet-json":
        c, b = f["cash"], f["burn"]
        if type(c) is not int or type(b) is not int or c < 0 or b <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "runway_mo": c // b}
    if wf == "conference-sponsor-roi":
        sp, ld, pl = f["spend"], f["leads"], f["pipeline"]
        if any(type(v) is not int or v < 0 for v in (sp, ld, pl)) or ld == 0 or sp == 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cpl": sp // ld, "roi_x": pl // sp}
    if wf == "hr-biz-background-vendor-sla":
        ds, mx = _num_pipe(f["days_list"]), f["sla_max"]
        if not ds or type(mx) is not int or mx <= 0:
            return _fail_rec(wf)
        ln = sum(1 for v in ds if v > mx)
        return {"task_id": wf, "status": "valid", "late_n": ln, "sla_ok": ln == 0}
    if wf == "hr-biz-conference-l-and-d-roi":
        cl, cp = _num_pipe(f["claims"]), f["cap"]
        if not cl or type(cp) is not int or cp <= 0:
            return _fail_rec(wf)
        s = sum(cl)
        return {"task_id": wf, "status": "valid", "total": s, "over_cap": s > cp}
    if wf == "hr-biz-rpo-recruiter-sla-invoice":
        h, t, r = f["hires"], f["target"], f["retainer"]
        if any(type(v) is not int or v < 0 for v in (h, t, r)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "net_fee": r + (1000 if h >= t else -1000)}
    if wf == "hr-biz-vendor-coi-staffing-audit":
        w, g, c = f["has_wc"], f["has_gl"], f["has_cyber"]
        if any(type(v) is not bool for v in (w, g, c)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "po_release": w and g and c}
    if wf == "inventory-reorder-alert":
        oh, rp, oq = f["on_hand"], f["reorder_pt"], f["order_qty"]
        if any(type(v) is not int or v < 0 for v in (oh, rp, oq)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "reorder": oh < rp, "qty": oq if oh < rp else 0}
    if wf == "onet-8030-monitor-operations-standards-sound-image":
        lm, db = f["lumen_ok"], f["audio_db"]
        if type(lm) is not bool or type(db) is not int:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "av_ok": lm and (-24 <= db <= -12)}
    if wf == "retainer-hours-burn-report":
        cp, lg, rt = f["cap_hr"], f["logged_hr"], f["rate"]
        if any(type(v) is not int or v < 0 for v in (cp, lg, rt)):
            return _fail_rec(wf)
        ov = max(0, lg - cp)
        return {"task_id": wf, "status": "valid", "overage_hr": ov, "overage_fee": ov * rt}
    if wf == "saas-seat-trueup-calc":
        ac, bs, up = f["active_seats"], f["base_seats"], f["unit_price"]
        if any(type(v) is not int or v < 0 for v in (ac, bs, up)):
            return _fail_rec(wf)
        ex = max(0, ac - bs)
        return {"task_id": wf, "status": "valid", "extra_seats": ex, "trueup_amt": ex * up}
    if wf == "onet-16067-use-computer-aided-design-cad":
        nn, ln = f["nodes_n"], f["links_n"]
        if type(nn) is not int or type(ln) is not int or nn <= 0 or ln < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "nodes_n": nn, "redundant": ln >= nn}
    if wf == "onet-18982-prepare-detailed-network-specifications-diagrams":
        vl, ug = _num_pipe(f["vlans"]), f["uplink_g"]
        if not vl or type(ug) is not int or ug <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "vlan_n": len(set(vl)), "uplink_g": ug}
    if wf == "sec-aws-dynamodb-capacity":
        r, w = f["rcu"], f["wcu"]
        if type(r) is not int or type(w) is not int or r < 0 or w < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "total_units": r + w}
    if wf == "sec-cloud-quota-headroom":
        u, lm = f["used"], f["limit"]
        if type(u) is not int or type(lm) is not int or u < 0 or lm <= 0:
            return _fail_rec(wf)
        p = (u * 100) // lm
        return {"task_id": wf, "status": "valid", "util_pct": p, "alert": p > 80}
    if wf == "sec-cloud-ri-savings-plan":
        mn, av = f["min_hr"], f["avg_hr"]
        if type(mn) is not int or type(av) is not int or mn < 0 or av < mn:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "safe_commit": mn, "headroom": av - mn}
    if wf == "sec-datadog-metric-cardinality":
        cs = _num_pipe(f["cards"])
        if not cs or any(c <= 0 for c in cs):
            return _fail_rec(wf)
        tot = 1
        for c in cs:
            tot *= c
        return {"task_id": wf, "status": "valid", "series_n": tot, "high_card": tot > 10000}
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
