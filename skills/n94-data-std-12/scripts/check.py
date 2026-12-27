#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-12 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Protocol Buffers binary wire-format (varint/zigzag/LD) decoder": "std-protobuf-wire-decode",
    "Package URL (pkg:type/namespace/name@version) canonical parser": "std-purl-package-url-parse",
    "RFC 3261 SIP/SIPS URI parser (userinfo, hostport, params & headers)": "std-sip-uri-rfc3261-parse",
    "Sitemaps 0.9 XML validator (<loc> limits, W3C dates & priority)": "std-sitemap-xml-validate",
    "SPDX 2.3 JSON SBOM validator (SPDXID refs, checksums & relationships)": "std-spdx-sbom-v23-validate",
    "W3C Subresource Integrity sha256/384/512 generator & verifier": "std-sri-hash-rfc-compute",
    "OpenSSH authorized_keys syntax linter & weak-key/option auditor": "std-ssh-authorized-keys-lint",
    "TAP v13/v14 Test Anything Protocol parser (1..N plan, SKIP/TODO)": "std-tap-v14-stream-parse",
    "TOML v1.0.0 strict linter (datetimes, dotted keys & table reuse)": "std-toml-v1-datetime-lint",
    "RFC 6570 URI Template Level 1-4 variable expander & verifier": "std-uri-template-rfc6570",
    "URL query string x-www-form-urlencoded vs RFC 3986 sorter & codec": "std-url-query-percent-codec",
    "RFC 8141 Uniform Resource Name (NID, NSS, r/q/f-components) parser": "std-urn-rfc8141-parse",
    "RFC 6350 vCard 4.0 parser, 75-octet unfolder & property normalizer": "std-vcard-rfc6350-normalize",
    "RFC 8866 SDP session description parser & RTP payload codec table": "std-webrtc-sdp-rfc8866-parse",
    "XBRL / iXBRL JSON facts validator for contexts, units & rollups": "std-xbrl-facts-unit-reconcile",
    "Namespaced XML + XPath query extractor with strict prefix map": "std-xml-xpath-ns-extract",
    "W3C XML Schema Part 2 datatype validator (xs:dateTime/decimal/NMTOKEN)": "std-xml-xsd-datatype-check",
    "XML record stream + deterministic XPath-to-CSV column spec verifier": "std-xslt-csv-transform-verify",
    "YAML 1.2 anchor/alias & merge-key (<<) flattener with cycle guard": "std-yaml-anchor-merge-resolve",
    "Passkey/WebAuthn creation/request options JSON to W3C spec validator": "webauthn-rp-config-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "std-protobuf-wire-decode": ('field_tag', 'wire_type'),
    "std-purl-package-url-parse": ('purl',),
    "std-sip-uri-rfc3261-parse": ('uri',),
    "std-sitemap-xml-validate": ('url_count', 'priority_pct'),
    "std-spdx-sbom-v23-validate": ('spdx_ver', 'pkg_n'),
    "std-sri-hash-rfc-compute": ('alg', 'b64_len'),
    "std-ssh-authorized-keys-lint": ('key_type', 'bits'),
    "std-tap-v14-stream-parse": ('results',),
    "std-toml-v1-datetime-lint": ('keys',),
    "std-uri-template-rfc6570": ('tmpl', 'val'),
    "std-url-query-percent-codec": ('query',),
    "std-urn-rfc8141-parse": ('urn',),
    "std-vcard-rfc6350-normalize": ('ver', 'has_fn'),
    "std-webrtc-sdp-rfc8866-parse": ('lines',),
    "std-xbrl-facts-unit-reconcile": ('parts', 'total'),
    "std-xml-xpath-ns-extract": ('xpath', 'prefixes'),
    "std-xml-xsd-datatype-check": ('xsd_type', 'val'),
    "std-xslt-csv-transform-verify": ('cols', 'rows_n'),
    "std-yaml-anchor-merge-resolve": ('aliases', 'anchors'),
    "webauthn-rp-config-lint": ('rp_id', 'uv'),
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
    if wf == "std-protobuf-wire-decode":
        ft, wt = f["field_tag"], f["wire_type"]
        if type(ft) is not int or type(wt) is not int or ft <= 0 or wt < 0 or wt > 5: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "wire_name": ("varint", "i64", "len", "sgroup", "egroup", "i32")[wt], "key_byte": (ft << 3) | wt}
    if wf == "std-purl-package-url-parse":
        pu = f["purl"]
        if not _str_ok(pu) or not pu.strip().startswith("pkg:"): return _fail_rec(wf)
        bd = pu.strip()[4:]
        if "/" not in bd: return _fail_rec(wf)
        pt, rst = bd.split("/", 1); nv = rst.split("?", 1)[0]
        nm, vr = nv.rsplit("@", 1) if "@" in nv else (nv, "none")
        return {"task_id": wf, "status": "valid", "pkg_type": pt.lower(), "pkg_name": nm, "pkg_ver": vr}
    if wf == "std-sip-uri-rfc3261-parse":
        u = f["uri"]
        if not _str_ok(u): return _fail_rec(wf)
        s = u.strip()
        if s.startswith("sips:"): sch, rst = "sips", s[5:]
        elif s.startswith("sip:"): sch, rst = "sip", s[4:]
        else: return _fail_rec(wf)
        if "@" not in rst: return _fail_rec(wf)
        us, ho = rst.split("@", 1)
        return {"task_id": wf, "status": "valid", "scheme": sch, "user": us, "host": ho.split(";", 1)[0]}
    if wf == "std-sitemap-xml-validate":
        uc, pr = f["url_count"], f["priority_pct"]
        if type(uc) is not int or type(pr) is not int or uc < 0 or pr < 0 or pr > 100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sitemap_ok": 0 < uc <= 50000, "priority_pct": pr}
    if wf == "std-spdx-sbom-v23-validate":
        sv, pn = f["spdx_ver"], f["pkg_n"]
        if not _str_ok(sv) or type(pn) is not int or pn < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "is_v23": sv.strip() == "SPDX-2.3", "pkg_n": pn}
    if wf == "std-sri-hash-rfc-compute":
        alg, bl = f["alg"], f["b64_len"]
        if not _str_ok(alg) or type(bl) is not int or bl <= 0: return _fail_rec(wf)
        rq = {"sha256": 44, "sha384": 64, "sha512": 88}.get(alg.strip().lower(), 0)
        if rq == 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sri_ok": bl == rq, "expected_len": rq}
    if wf == "std-ssh-authorized-keys-lint":
        kt, bt = f["key_type"], f["bits"]
        if not _str_ok(kt) or type(bt) is not int or bt <= 0: return _fail_rec(wf)
        k = kt.strip().lower()
        wk = (k == "ssh-dss") or (k == "ssh-rsa" and bt < 2048)
        return {"task_id": wf, "status": "valid", "key_ok": not wk, "weak": wk}
    if wf == "std-tap-v14-stream-parse":
        rs = _tok_pipe(f["results"])
        if not rs: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ok_n": rs.count("ok"), "fail_n": rs.count("notok"), "skip_n": rs.count("skip")}
    if wf == "std-toml-v1-datetime-lint":
        ks = _tok_pipe(f["keys"])
        if not ks: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unique_keys": len(set(ks)), "has_dup": len(ks) != len(set(ks))}
    if wf == "std-uri-template-rfc6570":
        tm, vl = f["tmpl"], f["val"]
        if not _str_ok(tm) or not _str_ok(vl) or "{id}" not in tm: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "expanded": tm.replace("{id}", vl.strip())}
    if wf == "std-url-query-percent-codec":
        q = f["query"]
        if not _str_ok(q): return _fail_rec(wf)
        ps = [p for p in q.strip().lstrip("?").split("&") if "=" in p]
        if not ps: return _fail_rec(wf)
        sp = sorted(ps, key=lambda x: x.split("=", 1)[0])
        return {"task_id": wf, "status": "valid", "sorted_q": "&".join(sp), "param_n": len(sp)}
    if wf == "std-urn-rfc8141-parse":
        u = f["urn"]
        if not _str_ok(u) or not u.strip().lower().startswith("urn:"): return _fail_rec(wf)
        ps = u.strip().split(":", 2)
        if len(ps) != 3 or not ps[1] or not ps[2]: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "nid": ps[1].lower(), "nss": ps[2]}
    if wf == "std-vcard-rfc6350-normalize":
        vr, hf = f["ver"], f["has_fn"]
        if not _str_ok(vr) or type(hf) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "vcard_ok": vr.strip() == "4.0" and hf}
    if wf == "std-webrtc-sdp-rfc8866-parse":
        ls = _tok_pipe(f["lines"])
        if not ls: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "has_v": any(x.startswith("v=") for x in ls), "media_n": sum(1 for x in ls if x.startswith("m="))}
    if wf == "std-xbrl-facts-unit-reconcile":
        ps, tot = _num_pipe(f["parts"], signed=True), f["total"]
        if not ps or type(tot) is not int: return _fail_rec(wf)
        s = sum(ps)
        return {"task_id": wf, "status": "valid", "calc_sum": s, "reconciled": s == tot}
    if wf == "std-xml-xpath-ns-extract":
        xp, pf = f["xpath"], _tok_pipe(f["prefixes"])
        if not _str_ok(xp) or not pf: return _fail_rec(wf)
        us = [t.split(":", 1)[0] for t in xp.replace("/", " ").replace("@", " ").split() if ":" in t]
        ms = set(us) - set(pf)
        return {"task_id": wf, "status": "valid", "unbound_n": len(ms), "ns_ok": not ms}
    if wf == "std-xml-xsd-datatype-check":
        xt, vl = f["xsd_type"], f["val"]
        if not _str_ok(xt) or not _str_ok(vl): return _fail_rec(wf)
        t, v = xt.strip(), vl.strip()
        if t == "xs:integer": ok = _ascii_int(v, signed=True)
        elif t == "xs:boolean": ok = v in ("true", "false", "1", "0")
        elif t == "xs:NMTOKEN": ok = all(c.isalnum() or c in "._-:" for c in v)
        else: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "type_ok": ok}
    if wf == "std-xslt-csv-transform-verify":
        cs, rn = _tok_pipe(f["cols"]), f["rows_n"]
        if not cs or type(rn) is not int or rn < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "col_count": len(cs), "cell_count": len(cs) * rn}
    if wf == "std-yaml-anchor-merge-resolve":
        al, an = _tok_pipe(f["aliases"]), _tok_pipe(f["anchors"])
        if not al or an is None: return _fail_rec(wf)
        ms = set(al) - set(an)
        return {"task_id": wf, "status": "valid", "unresolved_n": len(ms), "yaml_ok": not ms}
    rp, uv = f["rp_id"], f["uv"]
    if not _str_ok(rp) or not _str_ok(uv): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "webauthn_ok": ("." in rp.strip()) and uv.strip().lower() in ("required", "preferred", "discouraged"), "uv_norm": uv.strip().lower()}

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
                return [f'FIX: The memo has ZERO "- " bullet lines! Delete "{k}" and emit empty fields: {{}}.'] if not bullets else [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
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
