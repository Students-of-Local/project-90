#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-10 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    ".env dotenv parser handling quotes, escapes, exports & dup keys": "std-dotenv-rfc-escape-lint",
    ".editorconfig hierarchical glob resolver for target file properties": "std-editorconfig-ini-resolve",
    "Frictionless datapackage.json & Table Schema constraint validator": "std-frictionless-datapackage-lint",
    "RFC 8142 GeoJSON Text Sequences (RS \\x1e delimited) codec": "std-geojson-seq-rfc8142",
    ".gitignore rule engine (!negation, **, anchored /) path evaluator": "std-gitignore-glob-eval",
    "GraphQL SDL schema comparator classifying breaking vs safe deltas": "std-graphql-sdl-schema-diff",
    "gRPC status code (0..16) <-> HTTP status mapper & metadata lint": "std-grpc-status-http-map",
    "HTTP Archive (HAR 1.2) JSON parser & timing-phase sum validator": "std-har-v12-waterfall-audit",
    "HTML5 Microdata itemscope/itemprop & RDFa Lite to JSON-LD triples": "std-html-microdata-rdfa-extract",
    "RFC 9110 Accept / Accept-Language q-value content negotiator": "std-http-accept-qvalue-negotiate",
    "RFC 9111 HTTP response Age, Date, Expires & Cache-Control TTL calc": "std-http-age-freshness-rfc9111",
    "RFC 9110 Content-Type media type, +suffix & parameter parser": "std-http-content-type-parse",
    "W3C Fetch CORS preflight & credentialed-origin rule evaluator": "std-http-cors-preflight-eval",
    "W3C Content-Security-Policy parser & unsafe-directive security lint": "std-http-csp-policy-lint",
    "RFC 9530 Content-Digest / Repr-Digest header verify & generator": "std-http-digest-rfc9530",
    "RFC 9110 ETag (strong vs W/ weak) & conditional match evaluator": "std-http-etag-if-none-match",
    "RFC 7239 Forwarded vs X-Forwarded-* client IP & hop extractor": "std-http-forwarded-rfc7239",
    "RFC 6265bis Set-Cookie parser & __Host-/__Secure- prefix audit": "std-http-set-cookie-rfc6265",
    "RFC 9651 HTTP Structured Field Values parser & serializer": "std-http-structured-fields-rfc9651",
    "RFC 9111 Vary header normalizer & deterministic cache-key tuple": "std-http-vary-cache-key",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "std-dotenv-rfc-escape-lint": ('keys', 'has_export'),
    "std-editorconfig-ini-resolve": ('indent_sz', 'end_nl', 'has_root'),
    "std-frictionless-datapackage-lint": ('res_path', 'pk_set'),
    "std-geojson-seq-rfc8142": ('obj_type', 'rs_count'),
    "std-gitignore-glob-eval": ('matched', 'negated'),
    "std-graphql-sdl-schema-diff": ('removed_n', 'added_n'),
    "std-grpc-status-http-map": ('grpc_code', 'is_bin'),
    "std-har-v12-waterfall-audit": ('entry_ms', 'sum_ms'),
    "std-html-microdata-rdfa-extract": ('item_type', 'props'),
    "std-http-accept-qvalue-negotiate": ('q_a', 'q_b'),
    "std-http-age-freshness-rfc9111": ('max_age', 'age_sec'),
    "std-http-content-type-parse": ('media',),
    "std-http-cors-preflight-eval": ('origin', 'allow_creds'),
    "std-http-csp-policy-lint": ('script_src', 'has_base'),
    "std-http-digest-rfc9530": ('algo', 'b64_ok'),
    "std-http-etag-if-none-match": ('etag', 'client_tag'),
    "std-http-forwarded-rfc7239": ('hops', 'proto'),
    "std-http-set-cookie-rfc6265": ('name', 'secure', 'has_domain'),
    "std-http-structured-fields-rfc9651": ('sfv_kind', 'members_n'),
    "std-http-vary-cache-key": ('vary_hdrs',),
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
    if wf == "std-dotenv-rfc-escape-lint":
        ks, ex = _tok_pipe(f["keys"]), f["has_export"]
        if not ks or type(ex) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dup_keys": len(ks) - len(set(ks)), "has_export": ex}
    if wf == "std-editorconfig-ini-resolve":
        sz, nl, rt = f["indent_sz"], f["end_nl"], f["has_root"]
        if type(sz) is not int or sz <= 0 or type(nl) is not bool or type(rt) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "indent_sz": sz, "stops_cascade": rt}
    if wf == "std-frictionless-datapackage-lint":
        rp, pk = f["res_path"], f["pk_set"]
        if not _str_ok(rp) or type(pk) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "path_safe": (".." not in rp) and (not rp.startswith("/")), "pk_set": pk}
    if wf == "std-geojson-seq-rfc8142":
        ot, rc = f["obj_type"], f["rs_count"]
        if ot not in ("Feature", "Point", "Polygon") or type(rc) is not int or rc < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "obj_type": ot, "framed": rc > 0}
    if wf == "std-gitignore-glob-eval":
        m, n = f["matched"], f["negated"]
        if type(m) is not bool or type(n) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ignored": m and (not n)}
    if wf == "std-graphql-sdl-schema-diff":
        rm, ad = f["removed_n"], f["added_n"]
        if type(rm) is not int or type(ad) is not int or rm < 0 or ad < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "breaking": rm > 0, "added_n": ad}
    if wf == "std-grpc-status-http-map":
        gc, bn = f["grpc_code"], f["is_bin"]
        tbl = {0: 200, 3: 400, 5: 404, 7: 403, 13: 500, 14: 503, 16: 401}
        if type(gc) is not int or gc not in tbl or type(bn) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "http_status": tbl[gc], "retryable": gc == 14}
    if wf == "std-har-v12-waterfall-audit":
        em, sm = f["entry_ms"], f["sum_ms"]
        if type(em) is not int or type(sm) is not int or em < 0 or sm < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "delta_ms": abs(em - sm), "timing_ok": abs(em - sm) <= 1}
    if wf == "std-html-microdata-rdfa-extract":
        it, pr = f["item_type"], _tok_pipe(f["props"])
        if not _str_ok(it) or not pr:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "item_type": it.strip(), "prop_n": len(pr)}
    if wf == "std-http-accept-qvalue-negotiate":
        qa, qb = f["q_a"], f["q_b"]
        if type(qa) is not int or type(qb) is not int or not (0 <= qa <= 1000) or not (0 <= qb <= 1000):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "winner": "a" if qa >= qb else "b"}
    if wf == "std-http-age-freshness-rfc9111":
        ma, ag = f["max_age"], f["age_sec"]
        if type(ma) is not int or type(ag) is not int or ma < 0 or ag < 0:
            return _fail_rec(wf)
        d = ma - ag
        return {"task_id": wf, "status": "valid", "rem_sec": max(0, d), "fresh": d > 0}
    if wf == "std-http-content-type-parse":
        md = f["media"]
        if not _str_ok(md) or "/" not in md:
            return _fail_rec(wf)
        ess = md.strip().lower().split(";")[0].strip()
        return {"task_id": wf, "status": "valid", "essence": ess, "suffix": ess.split("+")[1] if "+" in ess else "none"}
    if wf == "std-http-cors-preflight-eval":
        og, ac = f["origin"], f["allow_creds"]
        if not _str_ok(og) or type(ac) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cors_bad": og.strip() == "*" and ac}
    if wf == "std-http-csp-policy-lint":
        ss, hb = f["script_src"], f["has_base"]
        if not _str_ok(ss) or type(hb) is not bool:
            return _fail_rec(wf)
        un = "unsafe-inline" in ss or "unsafe-eval" in ss
        return {"task_id": wf, "status": "valid", "unsafe": un, "csp_ok": (not un) and hb}
    if wf == "std-http-digest-rfc9530":
        al, bo = f["algo"], f["b64_ok"]
        if al not in ("sha-256", "sha-512") or type(bo) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "algo": al, "verified": bo}
    if wf == "std-http-etag-if-none-match":
        et, ct = f["etag"], f["client_tag"]
        if not _str_ok(et) or not _str_ok(ct):
            return _fail_rec(wf)
        a, b = et.strip().removeprefix("W/"), ct.strip().removeprefix("W/")
        return {"task_id": wf, "status": "valid", "http_code": 304 if a == b else 200}
    if wf == "std-http-forwarded-rfc7239":
        hs, pr = _tok_pipe(f["hops"]), f["proto"]
        if not hs or pr not in ("http", "https"):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "client_ip": hs[0], "proto": pr}
    if wf == "std-http-set-cookie-rfc6265":
        nm, sc, hd = f["name"], f["secure"], f["has_domain"]
        if not _str_ok(nm) or type(sc) is not bool or type(hd) is not bool:
            return _fail_rec(wf)
        k0 = nm.strip()
        ok = (not k0.startswith("__Host-") or (sc and not hd)) and (not k0.startswith("__Secure-") or sc)
        return {"task_id": wf, "status": "valid", "prefix_ok": ok}
    if wf == "std-http-structured-fields-rfc9651":
        kd, mn = f["sfv_kind"], f["members_n"]
        if kd not in ("list", "dict", "item") or type(mn) is not int or mn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sfv_kind": kd, "members_n": mn}
    if wf == "std-http-vary-cache-key":
        vh = _tok_pipe(f["vary_hdrs"])
        if not vh:
            return _fail_rec(wf)
        ns = sorted({v.lower() for v in vh})
        return {"task_id": wf, "status": "valid", "uncacheable": "*" in ns, "key_n": len(ns)}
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
            if any(type(v) is str and "|" in v for v in bullets.values()):
                return [f"FIX: Pipe-delimited string mismatch. Copy EVERY item inside quotes in exact order, keeping ALL duplicate tokens and exact uppercase/lowercase verbatim (do NOT deduplicate, sort, or lowercase). Emit ONLY bullet key(s): [{pkeys}]."]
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
