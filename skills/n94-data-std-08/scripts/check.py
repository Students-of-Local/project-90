#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-08 (20 workflows)."""
from __future__ import annotations

import argparse
import datetime
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Unicode domain names to IDNA2008 / RFC 5891 Punycode ACE labels": "idna-to-ascii",
    "Heterogeneous date formats to strict extended ISO 8601 YYYY-MM-DD": "iso8601-date-normalize",
    "ISO 8601 PnYnMnDTnHnMnS duration parser & arithmetic normalizer": "iso8601-duration",
    "Mixed duration strings to RFC 3339 / ISO 8601 P...T... & exact seconds": "iso8601-duration-conv",
    "RFC 7396 JSON Merge Patch apply & minimal null-deletion diff": "json-merge-patch",
    "Apply and verify RFC 6902 JSON Patch ops (test/move/copy/replace)": "json-patch-diff",
    "Before & after JSON documents to minimal verified RFC 6902 JSON Patch": "json-patch-rfc6902-gen",
    "JSON instance vs Draft 2020-12 Schema validator & pointer report": "json-schema-validate-report",
    "JSON-RPC 2.0 / AsyncAPI 3.0 message specs to strict protocol lint JSON": "jsonrpc-asyncapi-lint",
    "RFC 7519 JWT compact base64url decoder to header & claim timestamps": "jwt-decode-claims",
    "MARC21/MODS library metadata dump to normalized Dublin Core JSON": "marc21-dublincore-map",
    "Markdown document to AsciiDoc or reStructuredText preserving structure": "markdown-to-adoc-rst",
    "OIDC .well-known/openid-configuration JSON to RFC 8414 compliance audit": "oidc-discovery-lint",
    "REST route template & params to strict OpenAPI 3.1 Path Item spec": "openapi-path-item",
    "Payment card PAN Luhn Mod-10 check, IIN brand & PCI-DSS last-4 mask": "pan-luhn-validate-mask",
    "Dirty international phone/country/currency CSV to E.164 & ISO 3166/4217": "phone-country-iso-norm",
    "Timestamp strings to strict RFC 3339 validator & offset repair": "rfc3339-validate-repair",
    "RSS 2.0 / Atom 1.0 / JSON Feed 1.1 lossless feed format conversion": "rss-atom-jsonfeed-conv",
    "SAML 2.0 IdP/SP metadata XML to cert-expiry, ACS URL & binding audit": "saml-metadata-xml-audit",
    "AMQP 0-9-1 topic exchange routing key (* and #) binding matcher": "std-amqp-routing-key-match",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "idna-to-ascii": ('domain',),
    "iso8601-date-normalize": ('date_str',),
    "iso8601-duration": ('hours', 'mins', 'secs'),
    "iso8601-duration-conv": ('total_secs',),
    "json-merge-patch": ('base', 'patch'),
    "json-patch-diff": ('ops',),
    "json-patch-rfc6902-gen": ('before', 'after'),
    "json-schema-validate-report": ('req_keys', 'got_keys'),
    "jsonrpc-asyncapi-lint": ('ver', 'has_method', 'has_id'),
    "jwt-decode-claims": ('iat', 'exp', 'now'),
    "marc21-dublincore-map": ('tag', 'value'),
    "markdown-to-adoc-rst": ('heading', 'target'),
    "oidc-discovery-lint": ('issuer', 'jwks_uri'),
    "openapi-path-item": ('method', 'path'),
    "pan-luhn-validate-mask": ('pan',),
    "phone-country-iso-norm": ('cc', 'num'),
    "rfc3339-validate-repair": ('ts',),
    "rss-atom-jsonfeed-conv": ('src_fmt', 'items_n'),
    "saml-metadata-xml-audit": ('acs_url', 'days_left'),
    "std-amqp-routing-key-match": ('pattern', 'key'),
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
    if wf == "idna-to-ascii":
        dm = f["domain"]
        if not _str_ok(dm) or " " in dm.strip(): return _fail_rec(wf)
        dn = dm.strip().lower()
        if dn.startswith(".") or dn.endswith(".") or ".." in dn: return _fail_rec(wf)
        if any(not lb or len(lb.encode("utf-8")) > 63 for lb in dn.split(".")): return _fail_rec(wf)
        try:
            ace = dn.encode("idna").decode("ascii")
        except UnicodeError:
            return _fail_rec(wf)
        if any(not lb or len(lb) > 63 for lb in ace.split(".")): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ascii": ace, "is_puny": "xn--" in ace}
    if wf == "iso8601-date-normalize":
        ds = f["date_str"]
        if not _str_ok(ds): return _fail_rec(wf)
        raw = ds.strip()
        if "-" in raw and "/" in raw: return _fail_rec(wf)
        ps = raw.split("-" if "-" in raw else "/")
        if len(ps) != 3 or not all(_ascii_int(p) for p in ps): return _fail_rec(wf)
        if len(ps[0]) == 4: y, m, d = int(ps[0]), int(ps[1]), int(ps[2])
        elif len(ps[2]) == 4: m, d, y = int(ps[0]), int(ps[1]), int(ps[2])
        else: return _fail_rec(wf)
        try:
            dt = datetime.date(y, m, d)
        except ValueError:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "iso_date": dt.isoformat()}
    if wf == "iso8601-duration":
        h, m, s = f["hours"], f["mins"], f["secs"]
        if type(h) is not int or type(m) is not int or type(s) is not int or h < 0 or m < 0 or s < 0: return _fail_rec(wf)
        tot = h * 3600 + m * 60 + s
        return {"task_id": wf, "status": "valid", "total_secs": tot, "iso": f"PT{tot // 3600}H{(tot % 3600) // 60}M{tot % 60}S"}
    if wf == "iso8601-duration-conv":
        ts = f["total_secs"]
        if type(ts) is not int or ts < 0: return _fail_rec(wf)
        d, rem = divmod(ts, 86400); h, rem = divmod(rem, 3600); m, s = divmod(rem, 60)
        return {"task_id": wf, "status": "valid", "rfc_dur": f"P{d}DT{h}H{m}M{s}S", "days": d}
    if wf == "json-merge-patch":
        bs, pt = _tok_pipe(f["base"]), _tok_pipe(f["patch"])
        if not bs or not pt: return _fail_rec(wf)
        bd, pd = {}, {}
        for x in bs:
            if ":" not in x: return _fail_rec(wf)
            k, v = x.split(":", 1); bd[k.strip()] = v.strip()
        for x in pt:
            if ":" not in x: return _fail_rec(wf)
            k, v = x.split(":", 1); pd[k.strip()] = v.strip()
        ds = sum(1 for k, v in pd.items() if v == "null" and k in bd)
        for k, v in pd.items():
            if v == "null": bd.pop(k, None)
            else: bd[k] = v
        return {"task_id": wf, "status": "valid", "result_keys": len(bd), "deleted_n": ds}
    if wf == "json-patch-diff":
        ops = _tok_pipe(f["ops"])
        if not ops or any(o.lower() not in {"add", "remove", "replace", "move", "copy", "test"} for o in ops): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "op_count": len(ops), "has_test": "test" in {o.lower() for o in ops}}
    if wf == "json-patch-rfc6902-gen":
        bf, af = _tok_pipe(f["before"]), _tok_pipe(f["after"])
        if not bf or not af: return _fail_rec(wf)
        bd, ad = {}, {}
        for x in bf:
            if ":" not in x: return _fail_rec(wf)
            k, v = x.split(":", 1); bd[k.strip()] = v.strip()
        for x in af:
            if ":" not in x: return _fail_rec(wf)
            k, v = x.split(":", 1); ad[k.strip()] = v.strip()
        return {"task_id": wf, "status": "valid", "patch_ops": sum(1 for k in (set(bd) | set(ad)) if bd.get(k) != ad.get(k))}
    if wf == "json-schema-validate-report":
        rq, gt = _tok_pipe(f["req_keys"]), _tok_pipe(f["got_keys"])
        if not rq or gt is None: return _fail_rec(wf)
        ms = set(rq) - set(gt)
        return {"task_id": wf, "status": "valid", "schema_ok": not ms, "missing_n": len(ms)}
    if wf == "jsonrpc-asyncapi-lint":
        v, hm, hi = f["ver"], f["has_method"], f["has_id"]
        if not _str_ok(v) or type(hm) is not bool or type(hi) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rpc_ok": v.strip() == "2.0" and hm and hi}
    if wf == "jwt-decode-claims":
        i, e, n = f["iat"], f["exp"], f["now"]
        if type(i) is not int or type(e) is not int or type(n) is not int or e < i: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ttl_secs": e - i, "expired": n >= e}
    if wf == "marc21-dublincore-map":
        tg, vl = f["tag"], f["value"]
        if not _str_ok(tg) or not _str_ok(vl): return _fail_rec(wf)
        dm = {"100": "dc:creator", "245": "dc:title", "260": "dc:date", "020": "dc:identifier"}
        return {"task_id": wf, "status": "valid", "dc_field": dm.get(tg.strip(), "dc:other"), "dc_value": vl.strip()}
    if wf == "markdown-to-adoc-rst":
        hd, tg = f["heading"], f["target"]
        if not _str_ok(hd) or not _str_ok(tg): return _fail_rec(wf)
        t = tg.strip().lower()
        if t not in ("adoc", "rst"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "target": t, "rendered": f"= {hd.strip()}" if t == "adoc" else hd.strip()}
    if wf == "oidc-discovery-lint":
        iss, jw = f["issuer"], f["jwks_uri"]
        if not _str_ok(iss) or not _str_ok(jw): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "https_ok": iss.strip().startswith("https://") and jw.strip().startswith("https://")}
    if wf == "openapi-path-item":
        mt, pt = f["method"], f["path"]
        if not _str_ok(mt) or not _str_ok(pt) or not pt.strip().startswith("/"): return _fail_rec(wf)
        m = mt.strip().lower()
        if m not in ("get", "post", "put", "delete", "patch"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "op_key": f"{m} {pt.strip()}"}
    if wf == "pan-luhn-validate-mask":
        pn = f["pan"]
        if not _str_ok(pn) or not _ascii_int(pn.strip()) or len(pn.strip()) < 13: return _fail_rec(wf)
        s = pn.strip(); tot = 0
        for ix, ch in enumerate(reversed(s)):
            d = int(ch)
            if ix % 2 == 1:
                d *= 2
                if d > 9: d -= 9
            tot += d
        return {"task_id": wf, "status": "valid", "luhn_ok": tot % 10 == 0, "brand": "visa" if s.startswith("4") else ("mc" if s.startswith("5") else "other"), "masked": f"****{s[-4:]}"}
    if wf == "phone-country-iso-norm":
        cc, nm = f["cc"], f["num"]
        if not _str_ok(cc) or not _str_ok(nm): return _fail_rec(wf)
        dg = "".join(c for c in nm if "0" <= c <= "9")
        if not dg: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "e164": f"+{cc.strip().lstrip('+')}{dg}"}
    if wf == "rfc3339-validate-repair":
        ts = f["ts"]
        if not _str_ok(ts): return _fail_rec(wf)
        s = ts.strip().replace(" ", "T")
        ok = "T" in s and (s.endswith("Z") or "+" in s[10:] or "-" in s[11:])
        return {"task_id": wf, "status": "valid", "rfc_ok": ok, "norm_ts": s if ok else f"{s}Z"}
    if wf == "rss-atom-jsonfeed-conv":
        sf, n = f["src_fmt"], f["items_n"]
        if not _str_ok(sf) or type(n) is not int or n < 0 or sf.strip().lower() not in ("rss", "atom", "jsonfeed"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "lossless": True, "item_count": n}
    if wf == "saml-metadata-xml-audit":
        au, dl = f["acs_url"], f["days_left"]
        if not _str_ok(au) or type(dl) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "acs_https": au.strip().startswith("https://"), "cert_warn": dl <= 30}
    pat, key = f["pattern"], f["key"]
    if not _str_ok(pat) or not _str_ok(key): return _fail_rec(wf)
    ps, ks = pat.strip(), key.strip()
    if len(ps.encode("utf-8")) > 255 or len(ks.encode("utf-8")) > 255: return _fail_rec(wf)
    p, k = ps.split("."), ks.split(".")
    dp = [[False] * (len(k) + 1) for _ in range(len(p) + 1)]
    dp[0][0] = True
    for i in range(1, len(p) + 1):
        if p[i - 1] == "#": dp[i][0] = dp[i - 1][0]
        for j in range(1, len(k) + 1):
            if p[i - 1] == "#": dp[i][j] = dp[i - 1][j] or dp[i][j - 1]
            elif p[i - 1] == "*" or p[i - 1] == k[j - 1]: dp[i][j] = dp[i - 1][j - 1]
    return {"task_id": wf, "status": "valid", "matched": dp[len(p)][len(k)]}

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
