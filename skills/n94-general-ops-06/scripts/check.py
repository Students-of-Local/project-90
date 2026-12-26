#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-06 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "ZFS dataset list + RPO spec to sanoid.conf & syncoid cron": "sec-zfs-sanoid-syncoid",
    "PEM bundle metadata (subject/issuer/dates) to leaf->intermediate order check": "ssl-cert-chain-order",
    "Recurring Linux job spec to paired .timer & .service units": "systemd-timer-gen",
    "Terraform .tf module to synced variables.tf & outputs.tf": "terraform-vars-sync",
    "X.509 cert dump to expiry, SAN & chain health JSON": "tls-cert-san-audit",
    "Box LxWxH & actual weight CSV to billable DIM-weight table": "dim-weight-shipping",
    "Raw UPC/EAN/GTIN-14 list to check-digit verified & normalized CSV": "gtin-barcode-validate",
    "Raw product sheet to Shopify/Amazon/Etsy compliant upload CSV": "marketplace-csv-normalize",
    "Old vs new supplier wholesale CSV to margin & MAP-alert table": "supplier-price-diff",
    "Cross-border EU/UK order CSV to VAT rate & net/gross tie-out": "vat-invoice-reconcile",
    "Physical bin count CSV vs system stock to shrinkage variance report": "warehouse-cycle-count",
    "Study-guide concept dependency CSV to cycle-free topological study order JSON": "gov-edu-concept-graph-dag-check",
    "Conference abstract draft + submission rules to word/char cap & blind-leak QA": "gov-edu-conf-abstract-blind-lint",
    "Study-abroad consortium budget + home/host bills to financial-aid disbursement": "gov-edu-consortium-aid-disburse",
    "Faculty/staff Personnel Activity Report (PAR) CSV to 100% FTE & cost-share audit": "gov-edu-effort-par-100pct-audit",
    "Research international travel & foreign-collaborator log to EAR/ITAR screening": "gov-edu-export-control-travel-log",
    "FAFSA SAI, Cost of Attendance (COA) & outside aid to federal financial need": "gov-edu-fafsa-sai-coa-need-math",
    "Investigator Significant Financial Interest (SFI) CSV to PHS $5k FCOI gate": "gov-edu-fcoi-5k-disclosure-audit",
    "Student directory export CSV + FERPA privacy-flag table to safe redacted export": "gov-edu-ferpa-dir-optout-filter",
    "Education-record third-party release log CSV to 34 CFR 99.32 FERPA audit JSON": "gov-edu-ferpa-disclosure-log-qa",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "sec-zfs-sanoid-syncoid": ('datasets', 'rpo_hr'),
    "ssl-cert-chain-order": ('issuers', 'subjects', 'expired_n'),
    "systemd-timer-gen": ('job', 'on_cal', 'delay_s'),
    "terraform-vars-sync": ('used_vars', 'decl_vars'),
    "tls-cert-san-audit": ('days_left', 'san_list', 'weak_sig'),
    "dim-weight-shipping": ('l_in', 'w_in', 'h_in', 'actual_lb'),
    "gtin-barcode-validate": ('code',),
    "marketplace-csv-normalize": ('sku', 'title_len', 'price_c'),
    "supplier-price-diff": ('old_c', 'new_c', 'map_c'),
    "vat-invoice-reconcile": ('net_c', 'vat_c', 'gross_c'),
    "warehouse-cycle-count": ('sys_qty', 'phys_qty', 'unit_c'),
    "gov-edu-concept-graph-dag-check": ('edges',),
    "gov-edu-conf-abstract-blind-lint": ('words_n', 'max_words', 'has_leak'),
    "gov-edu-consortium-aid-disburse": ('coa', 'host_bill', 'aid'),
    "gov-edu-effort-par-100pct-audit": ('pcts',),
    "gov-edu-export-control-travel-log": ('country', 'sanctioned', 'loaner'),
    "gov-edu-fafsa-sai-coa-need-math": ('coa', 'sai', 'efa'),
    "gov-edu-fcoi-5k-disclosure-audit": ('days_old', 'amt', 'equity_pct'),
    "gov-edu-ferpa-dir-optout-filter": ('ids', 'optout'),
    "gov-edu-ferpa-disclosure-log-qa": ('has_req', 'has_code', 'has_date'),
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
    if wf == "sec-zfs-sanoid-syncoid":
        ds, rp = _tok_pipe(f["datasets"]), f["rpo_hr"]
        if not ds or type(rp) is not int or rp <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dataset_n": len(ds), "hourly": 24 if rp <= 1 else 6}
    if wf == "ssl-cert-chain-order":
        iss, sub, ex = _tok_pipe(f["issuers"]), _tok_pipe(f["subjects"]), f["expired_n"]
        if not iss or not sub or type(ex) is not int or ex < 0 or len(iss) != len(sub):
            return _fail_rec(wf)
        ok = all(iss[i] == sub[i + 1] for i in range(len(iss) - 1))
        return {"task_id": wf, "status": "valid", "chain_ok": ok and ex == 0}
    if wf == "systemd-timer-gen":
        jb, oc, dl = f["job"], f["on_cal"], f["delay_s"]
        if not _str_ok(jb) or not _str_ok(oc) or type(dl) is not int or dl < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "job": jb.strip(), "jitter_ok": dl > 0}
    if wf == "terraform-vars-sync":
        uv, dv = _tok_pipe(f["used_vars"]), _tok_pipe(f["decl_vars"])
        if not uv or dv is None:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "undef_n": len(set(uv) - set(dv)), "unused_n": len(set(dv) - set(uv))}
    if wf == "tls-cert-san-audit":
        dl, sn, ws = f["days_left"], _tok_pipe(f["san_list"]), f["weak_sig"]
        if type(dl) is not int or not sn or type(ws) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "san_n": len(sn), "healthy": dl > 14 and not ws}
    if wf == "dim-weight-shipping":
        l, w, h, a = f["l_in"], f["w_in"], f["h_in"], f["actual_lb"]
        if any(type(v) is not int or v <= 0 for v in (l, w, h, a)):
            return _fail_rec(wf)
        d = (l * w * h + 138) // 139
        return {"task_id": wf, "status": "valid", "dim_lb": d, "bill_lb": max(a, d)}
    if wf == "gtin-barcode-validate":
        cd = f["code"]
        if not _str_ok(cd):
            return _fail_rec(wf)
        s = cd.strip()
        ok = _ascii_int(s) and len(s) in (12, 13, 14)
        return {"task_id": wf, "status": "valid", "len_ok": ok, "gtin14": s.zfill(14) if ok else "invalid"}
    if wf == "marketplace-csv-normalize":
        sk, tl, pc = f["sku"], f["title_len"], f["price_c"]
        if not _str_ok(sk) or type(tl) is not int or type(pc) is not int or tl < 0 or pc < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sku": sk.strip(), "upload_ok": 1 <= tl <= 150 and pc > 0}
    if wf == "supplier-price-diff":
        oc, nc, mc = f["old_c"], f["new_c"], f["map_c"]
        if any(type(v) is not int or v <= 0 for v in (oc, nc, mc)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "delta_c": nc - oc, "map_breach": nc > mc}
    if wf == "vat-invoice-reconcile":
        n, v, g = f["net_c"], f["vat_c"], f["gross_c"]
        if any(type(v0) is not int or v0 < 0 for v0 in (n, v, g)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "diff_c": g - (n + v), "balanced": (n + v) == g}
    if wf == "warehouse-cycle-count":
        sq, pq, uc = f["sys_qty"], f["phys_qty"], f["unit_c"]
        if any(type(v) is not int or v < 0 for v in (sq, pq, uc)):
            return _fail_rec(wf)
        dv = pq - sq
        return {"task_id": wf, "status": "valid", "var_qty": dv, "var_c": dv * uc}
    if wf == "gov-edu-concept-graph-dag-check":
        es = _tok_pipe(f["edges"])
        if not es:
            return _fail_rec(wf)
        adj: dict[str, list[str]] = {}
        nd: set[str] = set()
        for ed in es:
            if ">" not in ed:
                return _fail_rec(wf)
            a, b = ed.split(">", 1)
            adj.setdefault(a, []).append(b)
            nd.add(a); nd.add(b)
        deg = {x: 0 for x in nd}
        for vs in adj.values():
            for b in vs:
                deg[b] += 1
        stk = [x for x, d in deg.items() if d == 0]
        cnt = 0
        while stk:
            cur = stk.pop()
            cnt += 1
            for nxt in adj.get(cur, []):
                deg[nxt] -= 1
                if deg[nxt] == 0:
                    stk.append(nxt)
        return {"task_id": wf, "status": "valid", "dag_ok": cnt == len(nd), "nodes_n": len(nd)}
    if wf == "gov-edu-conf-abstract-blind-lint":
        wn, mw, hl = f["words_n"], f["max_words"], f["has_leak"]
        if type(wn) is not int or type(mw) is not int or wn < 0 or mw <= 0 or type(hl) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "abs_ok": (wn <= mw) and (not hl)}
    if wf == "gov-edu-consortium-aid-disburse":
        coa, hb, ad = f["coa"], f["host_bill"], f["aid"]
        if any(type(v) is not int or v < 0 for v in (coa, hb, ad)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "refund": max(0, ad - hb), "within_coa": hb <= coa}
    if wf == "gov-edu-effort-par-100pct-audit":
        ps = _num_pipe(f["pcts"])
        if not ps or any(p < 0 for p in ps):
            return _fail_rec(wf)
        sm = sum(ps)
        return {"task_id": wf, "status": "valid", "sum_pct": sm, "fte_ok": sm == 100}
    if wf == "gov-edu-export-control-travel-log":
        co, sa, ln = f["country"], f["sanctioned"], f["loaner"]
        if not _str_ok(co) or type(sa) is not bool or type(ln) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "country": co.strip(), "cleared": (not sa) or ln}
    if wf == "gov-edu-fafsa-sai-coa-need-math":
        coa, sai, efa = f["coa"], f["sai"], f["efa"]
        if any(type(v) is not int for v in (coa, sai, efa)) or coa < 0 or efa < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "need_amt": max(0, coa - max(0, sai) - efa)}
    if wf == "gov-edu-fcoi-5k-disclosure-audit":
        do, am, ep = f["days_old"], f["amt"], f["equity_pct"]
        if any(type(v) is not int or v < 0 for v in (do, am, ep)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "current": do < 365, "sfi_flag": am >= 5000 or ep > 5}
    if wf == "gov-edu-ferpa-dir-optout-filter":
        ids, oo = _tok_pipe(f["ids"]), _tok_pipe(f["optout"])
        if not ids or oo is None:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "kept_n": len(set(ids) - set(oo)), "suppressed_n": len(set(ids) & set(oo))}
    if wf == "gov-edu-ferpa-disclosure-log-qa":
        rq, cd, dt = f["has_req"], f["has_code"], f["has_date"]
        if any(type(v) is not bool for v in (rq, cd, dt)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "log_ok": rq and cd and dt}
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
            if any(type(v) is str and '"' in v for v in obj.values()) and not any(type(v) is str and '"' in v for v in bullets.values()):
                return [f"FIX: Remove stray double-quote characters inside string values (NO backslash-escaped quotes). Emit ONLY bullet key(s): [{pkeys}]."]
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
