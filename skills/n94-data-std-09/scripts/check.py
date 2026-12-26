#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-09 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "IEEE EUI-48/EUI-64 OUI prefix, multicast & LAA/UAA bit decoder": "std-arp-ndp-mac-oui-lookup",
    "Apache Arrow IPC Schema JSON validator for types, tz & decimals": "std-arrow-ipc-schema-map",
    "ASN.1 DER/BER hex TLV tree parser (OID, INTEGER, UTCTime, length)": "std-asn1-der-tlv-inspect",
    "AsyncAPI 3.0 YAML/JSON linter for channels, operations & $ref links": "std-asyncapi-channel-validate",
    "Apache Avro Parsing Canonical Form & Rabin-64/SHA-256 fingerprint": "std-avro-schema-canonical-fp",
    "Apache Avro reader/writer schema BACKWARD & FORWARD compat audit": "std-avro-schema-compat-check",
    "Rust Cargo SemVer requirement evaluator (0.x, 0.0.x & ~ bounds)": "std-cargo-semver-caret-eval",
    "RFC 8949 CBOR binary hex payload to diagnostic notation & CDE check": "std-cbor-rfc8949-diag",
    "ArcSight CEF & IBM QRadar LEEF SIEM log parser to JSONL": "std-cef-leef-siem-parse",
    "ISO 10962 6-letter CFI financial instrument classifier decoder": "std-cfi-iso10962-decode",
    "IPv4 & IPv6 CIDR prefix summarizer collapsing adjacent subnets": "std-cidr-aggregate-merge",
    "CNCF CloudEvents v1.0 structured JSON event & attribute validator": "std-cloudevents-v1-validate",
    "CycloneDX 1.5 JSON BOM validator (urn:uuid serial, purl & deps)": "std-cyclonedx-bom-v15-lint",
    "RFC 2397 data:[mediatype][;base64],data URI decoder & serializer": "std-data-uri-rfc2397-parse",
    "RFC 8659 DNS CAA record parser (flags, issue/issuewild/iodef)": "std-dns-caa-rfc8659-parse",
    "RFC 6698 / 7671 DANE TLSA DNS record validator & hex cert digest": "std-dns-dane-tlsa-rfc6698",
    "RFC 6376 DKIM public-key TXT tag-value parser & key-type audit": "std-dns-dkim-txt-parse",
    "RFC 7489 DMARC _dmarc TXT policy tag parser & rua/ruf URI audit": "std-dns-dmarc-txt-parse",
    "DNS MX & RFC 2782 SRV target selector sorted by priority/weight": "std-dns-mx-srv-priority-sort",
    "RFC 1035 BIND DNS zone file parser ($ORIGIN/$TTL/SOA/MX/TXT/CAA)": "std-dns-zonefile-rfc1035-parse",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "std-arp-ndp-mac-oui-lookup": ('first_hex', 'oui'),
    "std-arrow-ipc-schema-map": ('dtype', 'has_tz'),
    "std-asn1-der-tlv-inspect": ('tag_hex', 'len_bytes'),
    "std-asyncapi-channel-validate": ('ver', 'ref_ok'),
    "std-avro-schema-canonical-fp": ('rec_name', 'field_cnt'),
    "std-avro-schema-compat-check": ('mode', 'has_default'),
    "std-cargo-semver-caret-eval": ('req_major', 'cand_major', 'op'),
    "std-cbor-rfc8949-diag": ('major', 'byte_len'),
    "std-cef-leef-siem-parse": ('fmt', 'sev'),
    "std-cfi-iso10962-decode": ('cfi_code',),
    "std-cidr-aggregate-merge": ('prefix_a', 'prefix_b', 'plen'),
    "std-cloudevents-v1-validate": ('specver', 'has_id', 'has_src'),
    "std-cyclonedx-bom-v15-lint": ('bom_fmt', 'has_uuid', 'comp_cnt'),
    "std-data-uri-rfc2397-parse": ('mime', 'is_b64'),
    "std-dns-caa-rfc8659-parse": ('flags', 'tag', 'ca_val'),
    "std-dns-dane-tlsa-rfc6698": ('usage', 'selector', 'matching'),
    "std-dns-dkim-txt-parse": ('ktype', 'bits'),
    "std-dns-dmarc-txt-parse": ('policy', 'pct'),
    "std-dns-mx-srv-priority-sort": ('pri_a', 'pri_b', 'host_a', 'host_b'),
    "std-dns-zonefile-rfc1035-parse": ('origin', 'ttl', 'rr_type'),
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



def _exp_ds09(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    def is_hex2(v: Any) -> bool:
        return ok(v) and len(v) == 2 and all(c in "0123456789abcdefABCDEF" for c in v)
    if wf == "std-arp-ndp-mac-oui-lookup":
        if not is_hex2(f["first_hex"]) or not ok(f["oui"]): return bad
        b = int(f["first_hex"], 16)
        return {"task_id": wf, "status": "valid", "oui": f["oui"].strip().upper(), "multicast": bool(b & 1), "local_admin": bool(b & 2)}
    if wf == "std-arrow-ipc-schema-map":
        if f["dtype"] not in ("int64", "utf8", "timestamp", "decimal128") or type(f["has_tz"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "dtype": f["dtype"], "tz_aware": f["has_tz"] if f["dtype"] == "timestamp" else False}
    if wf == "std-asn1-der-tlv-inspect":
        if not is_hex2(f["tag_hex"]) or type(f["len_bytes"]) is not int or f["len_bytes"] < 0: return bad
        return {"task_id": wf, "status": "valid", "constructed": bool(int(f["tag_hex"], 16) & 32), "len_bytes": f["len_bytes"]}
    if wf == "std-asyncapi-channel-validate":
        if not ok(f["ver"]) or type(f["ref_ok"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "v3_ok": f["ver"].startswith("3.") and f["ref_ok"]}
    if wf == "std-avro-schema-canonical-fp":
        if not ok(f["rec_name"]) or type(f["field_cnt"]) is not int or f["field_cnt"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "record": f["rec_name"].strip(), "field_cnt": f["field_cnt"]}
    if wf == "std-avro-schema-compat-check":
        if f["mode"] not in ("BACKWARD", "FORWARD") or type(f["has_default"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "mode": f["mode"], "compat_ok": f["has_default"]}
    if wf == "std-cargo-semver-caret-eval":
        rm, cm, op = f["req_major"], f["cand_major"], f["op"]
        if type(rm) is not int or type(cm) is not int or rm < 0 or cm < 0 or op not in ("caret", "tilde", "exact"): return bad
        return {"task_id": wf, "status": "valid", "major_match": rm == cm, "op": op}
    if wf == "std-cbor-rfc8949-diag":
        mj, bl = f["major"], f["byte_len"]
        if type(mj) is not int or type(bl) is not int or not (0 <= mj <= 7) or bl < 0: return bad
        return {"task_id": wf, "status": "valid", "major": mj, "cde_short": bl <= 23}
    if wf == "std-cef-leef-siem-parse":
        if f["fmt"] not in ("CEF", "LEEF") or type(f["sev"]) is not int or not (0 <= f["sev"] <= 10): return bad
        return {"task_id": wf, "status": "valid", "fmt": f["fmt"], "high_sev": f["sev"] >= 7}
    if wf == "std-cfi-iso10962-decode":
        cc = f["cfi_code"]
        if not ok(cc) or len(cc.strip()) != 6 or not cc.strip().isalpha(): return bad
        cu = cc.strip().upper()
        return {"task_id": wf, "status": "valid", "category": cu[0], "group": cu[1], "cfi": cu}
    if wf == "std-cidr-aggregate-merge":
        if not ok(f["prefix_a"]) or not ok(f["prefix_b"]) or type(f["plen"]) is not int or not (1 <= f["plen"] <= 32): return bad
        return {"task_id": wf, "status": "valid", "merged_plen": f["plen"] - 1, "same_base": f["prefix_a"].strip() == f["prefix_b"].strip()}
    if wf == "std-cloudevents-v1-validate":
        if not ok(f["specver"]) or type(f["has_id"]) is not bool or type(f["has_src"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "ce_valid": f["specver"].strip() == "1.0" and f["has_id"] and f["has_src"]}
    if wf == "std-cyclonedx-bom-v15-lint":
        if not ok(f["bom_fmt"]) or type(f["has_uuid"]) is not bool or type(f["comp_cnt"]) is not int or f["comp_cnt"] < 0: return bad
        return {"task_id": wf, "status": "valid", "cdx_ok": f["bom_fmt"].strip() == "CycloneDX" and f["has_uuid"], "comp_cnt": f["comp_cnt"]}
    if wf == "std-data-uri-rfc2397-parse":
        if not ok(f["mime"]) or "/" not in f["mime"] or type(f["is_b64"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "mime": f["mime"].strip().lower(), "is_b64": f["is_b64"]}
    if wf == "std-dns-caa-rfc8659-parse":
        fl, tg, cv = f["flags"], f["tag"], f["ca_val"]
        if type(fl) is not int or not (0 <= fl <= 255) or tg not in ("issue", "issuewild", "iodef") or not ok(cv): return bad
        return {"task_id": wf, "status": "valid", "critical": bool(fl & 128), "tag": tg, "ca": cv.strip().lower()}
    if wf == "std-dns-dane-tlsa-rfc6698":
        us, sl, mt = f["usage"], f["selector"], f["matching"]
        if type(us) is not int or type(sl) is not int or type(mt) is not int: return bad
        if not (0 <= us <= 3 and 0 <= sl <= 1 and 0 <= mt <= 2): return bad
        return {"task_id": wf, "status": "valid", "dane_ta": us in (2, 3), "matching": mt}
    if wf == "std-dns-dkim-txt-parse":
        if f["ktype"] not in ("rsa", "ed25519") or type(f["bits"]) is not int or f["bits"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "ktype": f["ktype"], "strong_key": f["ktype"] == "ed25519" or f["bits"] >= 2048}
    if wf == "std-dns-dmarc-txt-parse":
        if f["policy"] not in ("none", "quarantine", "reject") or type(f["pct"]) is not int or not (0 <= f["pct"] <= 100): return bad
        return {"task_id": wf, "status": "valid", "enforced": f["policy"] != "none" and f["pct"] > 0, "policy": f["policy"]}
    if wf == "std-dns-mx-srv-priority-sort":
        pa, pb, ha, hb = f["pri_a"], f["pri_b"], f["host_a"], f["host_b"]
        if type(pa) is not int or type(pb) is not int or pa < 0 or pb < 0 or not ok(ha) or not ok(hb): return bad
        return {"task_id": wf, "status": "valid", "primary": ha.strip().lower() if pa <= pb else hb.strip().lower(), "best_pri": min(pa, pb)}
    if wf == "std-dns-zonefile-rfc1035-parse":
        if not ok(f["origin"]) or type(f["ttl"]) is not int or f["ttl"] <= 0 or f["rr_type"] not in ("SOA", "MX", "TXT", "CAA", "A"): return bad
        return {"task_id": wf, "status": "valid", "origin": f["origin"].strip().lower(), "ttl": f["ttl"], "rr_type": f["rr_type"]}
    return bad

CHECKERS = {k: _exp_ds09 for k in REQ_SCHEMA}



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
            return ["FIX: Wrong workflow slug; re-read every word of the memo Subject line and pick the exact matching row in SKILL.md."]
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
