#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-10 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_env(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ks, ex = _plist(f["keys"]), f["has_export"]
    if not ks or type(ex) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "dup_keys": len(ks) - len(set(ks)), "has_export": ex}

def _r_edc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sz, nl, rt = f["indent_sz"], f["end_nl"], f["has_root"]
    if type(sz) is not int or sz <= 0 or type(nl) is not bool or type(rt) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "indent_sz": sz, "stops_cascade": rt}

def _r_fl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rp, pk = f["res_path"], f["pk_set"]
    if not _ok_text(rp) or type(pk) is not bool:
        return _inv(wf)
    trav = ".." in rp or rp.startswith("/")
    return {"task_id": wf, "status": "valid", "path_safe": not trav, "pk_set": pk}

def _r_geo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ot, rc = f["obj_type"], f["rs_count"]
    if ot not in ("Feature", "Point", "Polygon") or type(rc) is not int or rc < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "obj_type": ot, "framed": rc > 0}

def _r_gi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    m, n = f["matched"], f["negated"]
    if type(m) is not bool or type(n) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "ignored": m and (not n)}

def _r_gql(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rm, ad = f["removed_n"], f["added_n"]
    if type(rm) is not int or type(ad) is not int or rm < 0 or ad < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "breaking": rm > 0, "added_n": ad}

def _r_grpc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gc, bn = f["grpc_code"], f["is_bin"]
    mp = {0: 200, 3: 400, 5: 404, 7: 403, 13: 500, 14: 503, 16: 401}
    if type(gc) is not int or gc not in mp or type(bn) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "http_status": mp[gc], "retryable": gc == 14}

def _r_har(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    em, sm = f["entry_ms"], f["sum_ms"]
    if type(em) is not int or type(sm) is not int or em < 0 or sm < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta_ms": abs(em - sm), "timing_ok": abs(em - sm) <= 1}

def _r_md(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    it, pr = f["item_type"], _plist(f["props"])
    if not _ok_text(it) or not pr:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "item_type": it.strip(), "prop_n": len(pr)}

def _r_acc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    qa, qb = f["q_a"], f["q_b"]
    if type(qa) is not int or type(qb) is not int or not (0 <= qa <= 1000) or not (0 <= qb <= 1000):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "winner": "a" if qa >= qb else "b"}

def _r_age(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ma, ag = f["max_age"], f["age_sec"]
    if type(ma) is not int or type(ag) is not int or ma < 0 or ag < 0:
        return _inv(wf)
    rem = ma - ag
    return {"task_id": wf, "status": "valid", "rem_sec": max(0, rem), "fresh": rem > 0}

def _r_ct(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    md = f["media"]
    if not _ok_text(md) or "/" not in md:
        return _inv(wf)
    m = md.strip().lower().split(";")[0].strip()
    suf = m.split("+")[1] if "+" in m else "none"
    return {"task_id": wf, "status": "valid", "essence": m, "suffix": suf}

def _r_cors(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    og, ac = f["origin"], f["allow_creds"]
    if not _ok_text(og) or type(ac) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "cors_bad": og.strip() == "*" and ac}

def _r_csp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ss, hb = f["script_src"], f["has_base"]
    if not _ok_text(ss) or type(hb) is not bool:
        return _inv(wf)
    unsafe = "unsafe-inline" in ss or "unsafe-eval" in ss
    return {"task_id": wf, "status": "valid", "unsafe": unsafe, "csp_ok": (not unsafe) and hb}

def _r_dig(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    al, bo = f["algo"], f["b64_ok"]
    if al not in ("sha-256", "sha-512") or type(bo) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "algo": al, "verified": bo}

def _r_etag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    et, ct = f["etag"], f["client_tag"]
    if not _ok_text(et) or not _ok_text(ct):
        return _inv(wf)
    e0, c0 = et.strip().removeprefix("W/"), ct.strip().removeprefix("W/")
    return {"task_id": wf, "status": "valid", "http_code": 304 if e0 == c0 else 200}

def _r_fwd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, pr = _plist(f["hops"]), f["proto"]
    if not hs or pr not in ("http", "https"):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "client_ip": hs[0], "proto": pr}

def _r_ck(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nm, sc, hd = f["name"], f["secure"], f["has_domain"]
    if not _ok_text(nm) or type(sc) is not bool or type(hd) is not bool:
        return _inv(wf)
    n0 = nm.strip()
    ok = (not n0.startswith("__Host-") or (sc and not hd)) and (not n0.startswith("__Secure-") or sc)
    return {"task_id": wf, "status": "valid", "prefix_ok": ok}

def _r_sfv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kd, mn = f["sfv_kind"], f["members_n"]
    if kd not in ("list", "dict", "item") or type(mn) is not int or mn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "sfv_kind": kd, "members_n": mn}

def _r_vary(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vh = _plist(f["vary_hdrs"])
    if not vh:
        return _inv(wf)
    norm = sorted({x.lower() for x in vh})
    return {"task_id": wf, "status": "valid", "uncacheable": "*" in norm, "key_n": len(norm)}

HANDLERS = {
    "std-dotenv-rfc-escape-lint": _r_env,
    "std-editorconfig-ini-resolve": _r_edc,
    "std-frictionless-datapackage-lint": _r_fl,
    "std-geojson-seq-rfc8142": _r_geo,
    "std-gitignore-glob-eval": _r_gi,
    "std-graphql-sdl-schema-diff": _r_gql,
    "std-grpc-status-http-map": _r_grpc,
    "std-har-v12-waterfall-audit": _r_har,
    "std-html-microdata-rdfa-extract": _r_md,
    "std-http-accept-qvalue-negotiate": _r_acc,
    "std-http-age-freshness-rfc9111": _r_age,
    "std-http-content-type-parse": _r_ct,
    "std-http-cors-preflight-eval": _r_cors,
    "std-http-csp-policy-lint": _r_csp,
    "std-http-digest-rfc9530": _r_dig,
    "std-http-etag-if-none-match": _r_etag,
    "std-http-forwarded-rfc7239": _r_fwd,
    "std-http-set-cookie-rfc6265": _r_ck,
    "std-http-structured-fields-rfc9651": _r_sfv,
    "std-http-vary-cache-key": _r_vary,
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
