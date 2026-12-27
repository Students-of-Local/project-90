#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-12 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_pb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ft, wt = f["field_tag"], f["wire_type"]
    if type(ft) is not int or type(wt) is not int or ft <= 0 or wt < 0 or wt > 5: return _inv(wf)
    wn = {0: "varint", 1: "i64", 2: "len", 3: "sgroup", 4: "egroup", 5: "i32"}[wt]
    return {"task_id": wf, "status": "valid", "wire_name": wn, "key_byte": (ft << 3) | wt}

def _r_purl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pu = f["purl"]
    if not _ok_text(pu) or not pu.strip().startswith("pkg:"): return _inv(wf)
    body = pu.strip()[4:]
    if "/" not in body: return _inv(wf)
    ptype, rest = body.split("/", 1)
    name_ver = rest.split("?", 1)[0]
    if "@" in name_ver: name, ver = name_ver.rsplit("@", 1)
    else: name, ver = name_ver, "none"
    return {"task_id": wf, "status": "valid", "pkg_type": ptype.lower(), "pkg_name": name, "pkg_ver": ver}

def _r_sip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    u = f["uri"]
    if not _ok_text(u): return _inv(wf)
    s = u.strip()
    if s.startswith("sips:"): sch, rest = "sips", s[5:]
    elif s.startswith("sip:"): sch, rest = "sip", s[4:]
    else: return _inv(wf)
    if "@" not in rest: return _inv(wf)
    user, host = rest.split("@", 1)
    return {"task_id": wf, "status": "valid", "scheme": sch, "user": user, "host": host.split(";", 1)[0]}

def _r_sm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uc, pr = f["url_count"], f["priority_pct"]
    if type(uc) is not int or type(pr) is not int or uc < 0 or pr < 0 or pr > 100: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sitemap_ok": uc <= 50000 and uc > 0, "priority_pct": pr}

def _r_spdx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sv, pn = f["spdx_ver"], f["pkg_n"]
    if not _ok_text(sv) or type(pn) is not int or pn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "is_v23": sv.strip() == "SPDX-2.3", "pkg_n": pn}

def _r_sri(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    alg, bl = f["alg"], f["b64_len"]
    if not _ok_text(alg) or type(bl) is not int or bl <= 0: return _inv(wf)
    req = {"sha256": 44, "sha384": 64, "sha512": 88}.get(alg.strip().lower(), 0)
    if req == 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sri_ok": bl == req, "expected_len": req}

def _r_ssh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kt, bt = f["key_type"], f["bits"]
    if not _ok_text(kt) or type(bt) is not int or bt <= 0: return _inv(wf)
    k = kt.strip().lower()
    weak = (k == "ssh-dss") or (k == "ssh-rsa" and bt < 2048)
    return {"task_id": wf, "status": "valid", "key_ok": not weak, "weak": weak}

def _r_tap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _plist(f["results"])
    if not rs: return _inv(wf)
    ok_n = sum(1 for x in rs if x == "ok")
    fail_n = sum(1 for x in rs if x == "notok")
    skip_n = sum(1 for x in rs if x == "skip")
    return {"task_id": wf, "status": "valid", "ok_n": ok_n, "fail_n": fail_n, "skip_n": skip_n}

def _r_toml(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ks = _plist(f["keys"])
    if not ks: return _inv(wf)
    dup = len(ks) != len(set(ks))
    return {"task_id": wf, "status": "valid", "unique_keys": len(set(ks)), "has_dup": dup}

def _r_urit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tm, vl = f["tmpl"], f["val"]
    if not _ok_text(tm) or not _ok_text(vl) or "{id}" not in tm: return _inv(wf)
    return {"task_id": wf, "status": "valid", "expanded": tm.replace("{id}", vl.strip())}

def _r_urlq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    q = f["query"]
    if not _ok_text(q): return _inv(wf)
    pairs = [p for p in q.strip().lstrip("?").split("&") if "=" in p]
    if not pairs: return _inv(wf)
    s_pairs = sorted(pairs, key=lambda x: x.split("=", 1)[0])
    return {"task_id": wf, "status": "valid", "sorted_q": "&".join(s_pairs), "param_n": len(s_pairs)}

def _r_urn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    u = f["urn"]
    if not _ok_text(u) or not u.strip().lower().startswith("urn:"): return _inv(wf)
    ps = u.strip().split(":", 2)
    if len(ps) != 3 or not ps[1] or not ps[2]: return _inv(wf)
    return {"task_id": wf, "status": "valid", "nid": ps[1].lower(), "nss": ps[2]}

def _r_vc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vr, hf = f["ver"], f["has_fn"]
    if not _ok_text(vr) or type(hf) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "vcard_ok": vr.strip() == "4.0" and hf}

def _r_sdp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls = _plist(f["lines"])
    if not ls: return _inv(wf)
    has_v = any(x.startswith("v=") for x in ls)
    media_n = sum(1 for x in ls if x.startswith("m="))
    return {"task_id": wf, "status": "valid", "has_v": has_v, "media_n": media_n}

def _r_xbrl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, tot = _pints(f["parts"], allow_neg=True), f["total"]
    if not ps or type(tot) is not int: return _inv(wf)
    s = sum(ps)
    return {"task_id": wf, "status": "valid", "calc_sum": s, "reconciled": s == tot}

def _r_xp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    xp, pf = f["xpath"], _plist(f["prefixes"])
    if not _ok_text(xp) or not pf: return _inv(wf)
    used = []
    for tok in xp.replace("/", " ").replace("@", " ").split():
        if ":" in tok: used.append(tok.split(":", 1)[0])
    miss = sorted(set(used) - set(pf))
    return {"task_id": wf, "status": "valid", "unbound_n": len(miss), "ns_ok": not miss}

def _r_xsd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    xt, vl = f["xsd_type"], f["val"]
    if not _ok_text(xt) or not _ok_text(vl): return _inv(wf)
    t, v = xt.strip(), vl.strip()
    if t == "xs:integer": ok = _is_digits(v, allow_neg=True)
    elif t == "xs:boolean": ok = v in ("true", "false", "1", "0")
    elif t == "xs:NMTOKEN": ok = all(c.isalnum() or c in "._-:" for c in v)
    else: return _inv(wf)
    return {"task_id": wf, "status": "valid", "type_ok": ok}

def _r_xslt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, rn = _plist(f["cols"]), f["rows_n"]
    if not cs or type(rn) is not int or rn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "col_count": len(cs), "cell_count": len(cs) * rn}

def _r_yaml(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    al, an = _plist(f["aliases"]), _plist(f["anchors"])
    if not al or an is None: return _inv(wf)
    miss = sorted(set(al) - set(an))
    return {"task_id": wf, "status": "valid", "unresolved_n": len(miss), "yaml_ok": not miss}

def _r_wa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rp, uv = f["rp_id"], f["uv"]
    if not _ok_text(rp) or not _ok_text(uv): return _inv(wf)
    ok = ("." in rp.strip()) and (uv.strip().lower() in ("required", "preferred", "discouraged"))
    return {"task_id": wf, "status": "valid", "webauthn_ok": ok, "uv_norm": uv.strip().lower()}

HANDLERS = {
    "std-protobuf-wire-decode": _r_pb,
    "std-purl-package-url-parse": _r_purl,
    "std-sip-uri-rfc3261-parse": _r_sip,
    "std-sitemap-xml-validate": _r_sm,
    "std-spdx-sbom-v23-validate": _r_spdx,
    "std-sri-hash-rfc-compute": _r_sri,
    "std-ssh-authorized-keys-lint": _r_ssh,
    "std-tap-v14-stream-parse": _r_tap,
    "std-toml-v1-datetime-lint": _r_toml,
    "std-uri-template-rfc6570": _r_urit,
    "std-url-query-percent-codec": _r_urlq,
    "std-urn-rfc8141-parse": _r_urn,
    "std-vcard-rfc6350-normalize": _r_vc,
    "std-webrtc-sdp-rfc8866-parse": _r_sdp,
    "std-xbrl-facts-unit-reconcile": _r_xbrl,
    "std-xml-xpath-ns-extract": _r_xp,
    "std-xml-xsd-datatype-check": _r_xsd,
    "std-xslt-csv-transform-verify": _r_xslt,
    "std-yaml-anchor-merge-resolve": _r_yaml,
    "webauthn-rp-config-lint": _r_wa,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
