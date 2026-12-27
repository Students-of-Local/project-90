#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-11 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "RFC 9110 WWW-Authenticate challenge & auth-param parser": "std-http-www-auth-challenge",
    "RFC 5545 VTIMEZONE STANDARD/DAYLIGHT offset & RRULE TZID resolver": "std-ical-vtimezone-rfc5545",
    "INI config dialect comparator (Win32 vs systemd vs Python ConfigParser)": "std-ini-windows-systemd-diff",
    "Legacy octal/hex/32-bit integer IPv4 literals to strict dotted-quad": "std-ipv4-dotted-quad-validate",
    "RFC 3987 Internationalized Resource Identifier (IRI) to ASCII URI": "std-iri-rfc3987-to-uri",
    "RFC 8785 JSON Canonicalization Scheme (JCS) UTF-16 sorter": "std-jcs-rfc8785-canonicalize",
    "JSONL records to Draft 2020-12 JSON Schema inference & validation": "std-json-lines-schema-infer",
    "RFC 6901 JSON Pointer (~0/~1 escaping) evaluator & path enumerator": "std-json-pointer-rfc6901",
    "JSON-LD Schema.org embedded script extractor & @type field lint": "std-jsonld-schemaorg-lint",
    "RFC 7517 JWK / JWKS validator & RFC 7638 SHA-256 thumbprint calc": "std-jwk-rfc7517-validate",
    "RFC 7519 JWT claims evaluator for exp, nbf, iat, skew & aud/iss": "std-jwt-claims-temporal-check",
    "npm SemVer range (^, ~, hyphen, x-range, ||) max-version resolver": "std-npm-semver-range-resolve",
    "RFC 5905 64-bit NTP timestamps <-> Unix epoch & RFC 3339 UTC": "std-ntp-era-timestamp-conv",
    "RFC 7636 PKCE S256 verifier-challenge proof & OAuth2 scope check": "std-oauth2-scope-pkce-check",
    "OPDS 1.2 Atom XML catalog validator for acquisition & rel links": "std-opds-atom-feed-validate",
    "OpenTelemetry OTLP trace JSON validator (IDs, DAG & ns spans)": "std-otel-trace-span-tree",
    "Parquet footer metadata JSON audit (row groups, codecs & min/max)": "std-parquet-thrift-meta-read",
    "RFC 7468 PEM bundle splitter, label validator & base64 check": "std-pem-x509-headers-audit",
    "Python PEP 440 version parser, comparator & ~= specifier evaluator": "std-pep440-version-sort",
    "Prometheus / OpenMetrics text exposition parser & label syntax check": "std-prometheus-openmetrics-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "std-http-www-auth-challenge": ('scheme', 'realm'),
    "std-ical-vtimezone-rfc5545": ('tzid', 'std_off'),
    "std-ini-windows-systemd-diff": ('dialect', 'dup_keys'),
    "std-ipv4-dotted-quad-validate": ('ip_str', 'is_legacy'),
    "std-iri-rfc3987-to-uri": ('host', 'ascii_only'),
    "std-jcs-rfc8785-canonicalize": ('keys_csv', 'sorted_ok'),
    "std-json-lines-schema-infer": ('rows', 'nullable'),
    "std-json-pointer-rfc6901": ('pointer', 'depth'),
    "std-jsonld-schemaorg-lint": ('ld_type', 'has_ctx'),
    "std-jwk-rfc7517-validate": ('kty', 'has_kid'),
    "std-jwt-claims-temporal-check": ('now_ts', 'exp_ts'),
    "std-npm-semver-range-resolve": ('op', 'ver'),
    "std-ntp-era-timestamp-conv": ('ntp_sec', 'era'),
    "std-oauth2-scope-pkce-check": ('method', 'scopes'),
    "std-opds-atom-feed-validate": ('entries', 'has_rel'),
    "std-otel-trace-span-tree": ('span_cnt', 'root_ok'),
    "std-parquet-thrift-meta-read": ('row_groups', 'codec'),
    "std-pem-x509-headers-audit": ('label', 'b64_ok'),
    "std-pep440-version-sort": ('vers', 'pre_ok'),
    "std-prometheus-openmetrics-lint": ('metric', 'label_cnt'),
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
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf", "Cs") for c in val)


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
    if slug == "std-http-www-auth-challenge":
        sc, rm = data["scheme"], data["realm"]
        if sc not in ("Bearer", "Basic", "Digest") or not _str_ok(rm): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "scheme": sc, "realm": rm.strip()}
    if slug == "std-ical-vtimezone-rfc5545":
        tz, off = data["tzid"], data["std_off"]
        if not _str_ok(tz) or not _str_ok(off): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "tzid": tz.strip(), "std_off": off.strip()}
    if slug == "std-ini-windows-systemd-diff":
        dl, dk = data["dialect"], data["dup_keys"]
        if dl not in ("win32", "systemd", "python") or type(dk) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "dialect": dl, "dup_allowed": dl == "systemd"}
    if slug == "std-ipv4-dotted-quad-validate":
        ip, lg = data["ip_str"], data["is_legacy"]
        if not _str_ok(ip) or type(lg) is not bool: return _fail_rec(slug)
        pts = ip.strip().split(".")
        ok = len(pts) == 4 and all(_ascii_int(p) and len(p) <= 3 and (p == "0" or not p.startswith("0")) and 0 <= int(p) <= 255 for p in pts)
        return {"task_id": slug, "status": "valid", "strict_v4": ok, "needs_norm": lg or (not ok)}
    if slug == "std-iri-rfc3987-to-uri":
        ht, ao = data["host"], data["ascii_only"]
        if not _str_ok(ht) or type(ao) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "host": ht.strip().lower(), "needs_punycode": not ao}
    if slug == "std-jcs-rfc8785-canonicalize":
        ks, ok = _tok_pipe(data["keys_csv"]), data["sorted_ok"]
        if not ks or type(ok) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "key_cnt": len(ks), "is_sorted": ks == sorted(ks, key=lambda s: s.encode("utf-16-be"))}
    if slug == "std-json-lines-schema-infer":
        rn, nb = data["rows"], data["nullable"]
        if type(rn) is not int or rn < 1 or type(nb) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "rows": rn, "draft": "2020-12", "nullable": nb}
    if slug == "std-json-pointer-rfc6901":
        pt, dp = data["pointer"], data["depth"]
        if not _str_ok(pt) or not pt.strip().startswith("/") or type(dp) is not int or dp < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "escaped": ("~0" in pt) or ("~1" in pt), "depth": dp}
    if slug == "std-jsonld-schemaorg-lint":
        lt, hc = data["ld_type"], data["has_ctx"]
        if not _str_ok(lt) or type(hc) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "ld_type": lt.strip(), "ctx_ok": hc}
    if slug == "std-jwk-rfc7517-validate":
        kt, hk = data["kty"], data["has_kid"]
        if kt not in ("RSA", "EC", "OKP") or type(hk) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "kty": kt, "kid_ok": hk}
    if slug == "std-jwt-claims-temporal-check":
        nw, ex = data["now_ts"], data["exp_ts"]
        if type(nw) is not int or type(ex) is not int or nw < 0 or ex < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "expired": nw >= ex, "ttl_sec": max(0, ex - nw)}
    if slug == "std-npm-semver-range-resolve":
        op, v = data["op"], data["ver"]
        if op not in ("^", "~", ">=", "=") or not _str_ok(v): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "op": op, "ver": v.strip()}
    if slug == "std-ntp-era-timestamp-conv":
        ns, er = data["ntp_sec"], data["era"]
        if type(ns) is not int or type(er) is not int or ns < 0 or ns >= 4294967296 or er < 0: return _fail_rec(slug)
        val = er * 4294967296 + ns - 2208988800
        return {"task_id": slug, "status": "valid", "unix_sec": val, "era": er}
    if slug == "std-oauth2-scope-pkce-check":
        mt, sc = data["method"], _tok_pipe(data["scopes"])
        if mt not in ("S256", "plain") or not sc: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "pkce_strong": mt == "S256", "scope_cnt": len(sc)}
    if slug == "std-opds-atom-feed-validate":
        en, hr = data["entries"], data["has_rel"]
        if type(en) is not int or en < 0 or type(hr) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "entries": en, "opds_ok": hr}
    if slug == "std-otel-trace-span-tree":
        sc, ro = data["span_cnt"], data["root_ok"]
        if type(sc) is not int or sc < 1 or type(ro) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "span_cnt": sc, "dag_ok": ro}
    if slug == "std-parquet-thrift-meta-read":
        rg, cd = data["row_groups"], data["codec"]
        if type(rg) is not int or rg < 1 or cd not in ("SNAPPY", "ZSTD", "GZIP"): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "row_groups": rg, "codec": cd}
    if slug == "std-pem-x509-headers-audit":
        lb, b6 = data["label"], data["b64_ok"]
        if not _str_ok(lb) or type(b6) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "label": lb.strip().upper(), "valid_pem": b6}
    if slug == "std-pep440-version-sort":
        vs, po = _tok_pipe(data["vers"]), data["pre_ok"]
        if not vs or type(po) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "ver_cnt": len(vs), "pre_ok": po}
    if slug == "std-prometheus-openmetrics-lint":
        mt, lc = data["metric"], data["label_cnt"]
        if not _str_ok(mt) or type(lc) is not int or lc < 0: return _fail_rec(slug)
        s = mt.strip()
        good = (
            bool(s)
            and (("a" <= s[0] <= "z") or ("A" <= s[0] <= "Z") or s[0] in ("_", ":"))
            and all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in ("_", ":") for c in s)
        )
        return {"task_id": slug, "status": "valid", "metric_ok": good, "label_cnt": lc}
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
            elif _ascii_int(rv, signed=True) and len(rv.lstrip("-")) <= 18:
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
    if type(case_obj) is not dict:
        return ["FIX: case object must be a JSON object."]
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
    try:
        case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
        out_text = Path(args.output).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FIX: cannot read case/output ({type(exc).__name__})")
        return 1
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
