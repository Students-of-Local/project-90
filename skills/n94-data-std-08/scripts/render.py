#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-08 (20 workflows)."""
from __future__ import annotations

import datetime
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_idna(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm = f["domain"]
    if not _ok_text(dm) or " " in dm.strip(): return _inv(wf)
    d = dm.strip().lower()
    if d.startswith(".") or d.endswith(".") or ".." in d: return _inv(wf)
    if any(not lbl or len(lbl.encode("utf-8")) > 63 for lbl in d.split(".")): return _inv(wf)
    try:
        ace = d.encode("idna").decode("ascii")
    except UnicodeError:
        return _inv(wf)
    if any(not lbl or len(lbl) > 63 for lbl in ace.split(".")): return _inv(wf)
    return {"task_id": wf, "status": "valid", "ascii": ace, "is_puny": "xn--" in ace}

def _r_dt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = f["date_str"]
    if not _ok_text(ds): return _inv(wf)
    raw = ds.strip()
    if "-" in raw and "/" in raw: return _inv(wf)
    sep = "-" if "-" in raw else "/"
    ps = raw.split(sep)
    if len(ps) != 3 or not all(_is_digits(p) for p in ps): return _inv(wf)
    if len(ps[0]) == 4: y, m, d = int(ps[0]), int(ps[1]), int(ps[2])
    elif len(ps[2]) == 4: m, d, y = int(ps[0]), int(ps[1]), int(ps[2])
    else: return _inv(wf)
    try:
        dt = datetime.date(y, m, d)
    except ValueError:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "iso_date": dt.isoformat()}

def _r_dur(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h, m, s = f["hours"], f["mins"], f["secs"]
    if type(h) is not int or type(m) is not int or type(s) is not int or h < 0 or m < 0 or s < 0: return _inv(wf)
    tot = h * 3600 + m * 60 + s
    return {"task_id": wf, "status": "valid", "total_secs": tot, "iso": f"PT{tot // 3600}H{(tot % 3600) // 60}M{tot % 60}S"}

def _r_dcv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = f["total_secs"]
    if type(ts) is not int or ts < 0: return _inv(wf)
    d, rem = divmod(ts, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    return {"task_id": wf, "status": "valid", "rfc_dur": f"P{d}DT{h}H{m}M{s}S", "days": d}

def _r_jmp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bs, pt = _plist(f["base"]), _plist(f["patch"])
    if not bs or not pt: return _inv(wf)
    bd, pd = {}, {}
    for x in bs:
        if ":" not in x: return _inv(wf)
        k, v = x.split(":", 1); bd[k.strip()] = v.strip()
    for x in pt:
        if ":" not in x: return _inv(wf)
        k, v = x.split(":", 1); pd[k.strip()] = v.strip()
    dels = sum(1 for k, v in pd.items() if v == "null" and k in bd)
    for k, v in pd.items():
        if v == "null": bd.pop(k, None)
        else: bd[k] = v
    return {"task_id": wf, "status": "valid", "result_keys": len(bd), "deleted_n": dels}

def _r_jpo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ops = _plist(f["ops"])
    if not ops: return _inv(wf)
    valid = {"add", "remove", "replace", "move", "copy", "test"}
    if any(o.lower() not in valid for o in ops): return _inv(wf)
    return {"task_id": wf, "status": "valid", "op_count": len(ops), "has_test": "test" in {o.lower() for o in ops}}

def _r_jpg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bf, af = _plist(f["before"]), _plist(f["after"])
    if not bf or not af: return _inv(wf)
    bd, ad = {}, {}
    for x in bf:
        if ":" not in x: return _inv(wf)
        k, v = x.split(":", 1); bd[k.strip()] = v.strip()
    for x in af:
        if ":" not in x: return _inv(wf)
        k, v = x.split(":", 1); ad[k.strip()] = v.strip()
    chg = sum(1 for k in (set(bd) | set(ad)) if bd.get(k) != ad.get(k))
    return {"task_id": wf, "status": "valid", "patch_ops": chg}

def _r_jsv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, gt = _plist(f["req_keys"]), _plist(f["got_keys"])
    if not rq or gt is None: return _inv(wf)
    ms = sorted(set(rq) - set(gt))
    return {"task_id": wf, "status": "valid", "schema_ok": not ms, "missing_n": len(ms)}

def _r_rpc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, hm, hi = f["ver"], f["has_method"], f["has_id"]
    if not _ok_text(v) or type(hm) is not bool or type(hi) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "rpc_ok": v.strip() == "2.0" and hm and hi}

def _r_jwt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    i, e, n = f["iat"], f["exp"], f["now"]
    if type(i) is not int or type(e) is not int or type(n) is not int or e < i: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ttl_secs": e - i, "expired": n >= e}

def _r_mc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, vl = f["tag"], f["value"]
    if not _ok_text(tg) or not _ok_text(vl): return _inv(wf)
    dmap = {"100": "dc:creator", "245": "dc:title", "260": "dc:date", "020": "dc:identifier"}
    return {"task_id": wf, "status": "valid", "dc_field": dmap.get(tg.strip(), "dc:other"), "dc_value": vl.strip()}

def _r_md(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hd, tg = f["heading"], f["target"]
    if not _ok_text(hd) or not _ok_text(tg): return _inv(wf)
    t = tg.strip().lower()
    if t not in ("adoc", "rst"): return _inv(wf)
    out = f"= {hd.strip()}" if t == "adoc" else f"{hd.strip()}"
    return {"task_id": wf, "status": "valid", "target": t, "rendered": out}

def _r_oidc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    iss, jw = f["issuer"], f["jwks_uri"]
    if not _ok_text(iss) or not _ok_text(jw): return _inv(wf)
    return {"task_id": wf, "status": "valid", "https_ok": iss.strip().startswith("https://") and jw.strip().startswith("https://")}

def _r_oa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, pt = f["method"], f["path"]
    if not _ok_text(mt) or not _ok_text(pt) or not pt.strip().startswith("/"): return _inv(wf)
    m = mt.strip().lower()
    if m not in ("get", "post", "put", "delete", "patch"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "op_key": f"{m} {pt.strip()}"}

def _r_pan(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pn = f["pan"]
    if not _ok_text(pn) or not _is_digits(pn.strip()) or len(pn.strip()) < 13: return _inv(wf)
    s = pn.strip()
    tot = 0
    for idx, ch in enumerate(reversed(s)):
        d = int(ch)
        if idx % 2 == 1:
            d *= 2
            if d > 9: d -= 9
        tot += d
    br = "visa" if s.startswith("4") else ("mc" if s.startswith("5") else "other")
    return {"task_id": wf, "status": "valid", "luhn_ok": (tot % 10) == 0, "brand": br, "masked": f"****{s[-4:]}"}

def _r_ph(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cc, nm = f["cc"], f["num"]
    if not _ok_text(cc) or not _ok_text(nm): return _inv(wf)
    digs = "".join(c for c in nm if "0" <= c <= "9")
    if not digs: return _inv(wf)
    return {"task_id": wf, "status": "valid", "e164": f"+{cc.strip().lstrip('+')}{digs}"}

def _r_r33(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = f["ts"]
    if not _ok_text(ts): return _inv(wf)
    s = ts.strip().replace(" ", "T")
    ok = ("T" in s) and (s.endswith("Z") or "+" in s[10:] or "-" in s[11:])
    return {"task_id": wf, "status": "valid", "rfc_ok": ok, "norm_ts": s if ok else f"{s}Z"}

def _r_rss(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sf, n = f["src_fmt"], f["items_n"]
    if not _ok_text(sf) or type(n) is not int or n < 0: return _inv(wf)
    if sf.strip().lower() not in ("rss", "atom", "jsonfeed"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "lossless": True, "item_count": n}

def _r_sam(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    au, dl = f["acs_url"], f["days_left"]
    if not _ok_text(au) or type(dl) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "acs_https": au.strip().startswith("https://"), "cert_warn": dl <= 30}

def _r_amqp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pat, key = f["pattern"], f["key"]
    if not _ok_text(pat) or not _ok_text(key): return _inv(wf)
    ps, ks = pat.strip(), key.strip()
    if len(ps.encode("utf-8")) > 255 or len(ks.encode("utf-8")) > 255: return _inv(wf)
    p, k = ps.split("."), ks.split(".")
    dp = [[False] * (len(k) + 1) for _ in range(len(p) + 1)]
    dp[0][0] = True
    for i in range(1, len(p) + 1):
        if p[i - 1] == "#":
            dp[i][0] = dp[i - 1][0]
        for j in range(1, len(k) + 1):
            if p[i - 1] == "#":
                dp[i][j] = dp[i - 1][j] or dp[i][j - 1]
            elif p[i - 1] == "*" or p[i - 1] == k[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
    return {"task_id": wf, "status": "valid", "matched": dp[len(p)][len(k)]}

HANDLERS = {
    "idna-to-ascii": _r_idna,
    "iso8601-date-normalize": _r_dt,
    "iso8601-duration": _r_dur,
    "iso8601-duration-conv": _r_dcv,
    "json-merge-patch": _r_jmp,
    "json-patch-diff": _r_jpo,
    "json-patch-rfc6902-gen": _r_jpg,
    "json-schema-validate-report": _r_jsv,
    "jsonrpc-asyncapi-lint": _r_rpc,
    "jwt-decode-claims": _r_jwt,
    "marc21-dublincore-map": _r_mc,
    "markdown-to-adoc-rst": _r_md,
    "oidc-discovery-lint": _r_oidc,
    "openapi-path-item": _r_oa,
    "pan-luhn-validate-mask": _r_pan,
    "phone-country-iso-norm": _r_ph,
    "rfc3339-validate-repair": _r_r33,
    "rss-atom-jsonfeed-conv": _r_rss,
    "saml-metadata-xml-audit": _r_sam,
    "std-amqp-routing-key-match": _r_amqp,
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
        try:
            raw = Path(args[1]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            print("FIX: cannot read input file")
            return 1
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
