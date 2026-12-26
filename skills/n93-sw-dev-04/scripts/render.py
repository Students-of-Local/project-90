#!/usr/bin/env python3
"""Deterministic renderer for n93-sw-dev-04 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sw-java-pom-dep-conflict": ('vers',),
    "sw-gradle-groovy-to-kts": ('deps',),
    "sw-swift-pm-target-dag-audit": ('edges',),
    "sw-swift-sendable-closure-audit": ('caps',),
    "sw-justfile-taskfile-dag-check": ('recipes', 'deps'),
    "sw-interface-segregation-split": ('methods', 'used'),
    "sw-public-api-doc-coverage": ('exports', 'docd'),
    "sw-go-internal-boundary-audit": ('imports',),
    "sw-java-jpms-module-info-audit": ('pkgs', 'exports'),
    "sw-ts-jsdoc-to-ts-signatures": ('tags',),
    "sw-js-treeshake-sideeffects-audit": ('files', 'side_fx'),
    "sw-go-table-driven-test-refactor": ('funcs',),
    "sw-ts-strict-null-check-migration": ('err_count', 'files_n'),
    "sw-api-openapi-discriminator-lint": ('variants', 'mapped'),
    "sw-api-etag-conditional-check": ('methods', 'has_etag'),
    "sw-api-multipart-upload-policy": ('size_mb', 'max_mb'),
    "sw-api-ietf-ratelimit-headers": ('limit', 'rem'),
    "sw-api-graphql-dataloader-audit": ('resolvers', 'batched'),
    "sw-api-graphql-breaking-diff": ('old_f', 'new_f'),
    "sw-api-graphql-federation-lint": ('entities', 'keyed'),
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



def _has_sw_cycle(edges: list[str]) -> bool | None:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for e in edges:
        if e.count(">") != 1: return None
        u, v = e.split(">", 1)
        u, v = u.strip(), v.strip()
        if not u or not v: return None
        adj.setdefault(u, []).append(v)
        nodes.add(u); nodes.add(v)
    col: dict[str, int] = {}
    for st in sorted(nodes):
        if col.get(st, 0): continue
        col[st] = 1
        stk = [(st, 0)]
        while stk:
            cur, idx = stk[-1]
            nbs = adj.get(cur, [])
            if idx < len(nbs):
                stk[-1] = (cur, idx + 1)
                nb = nbs[idx]
                if col.get(nb, 0) == 1: return True
                if col.get(nb, 0) == 0:
                    col[nb] = 1
                    stk.append((nb, 0))
            else:
                col[cur] = 2
                stk.pop()
    return False

def _r_pom(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vs = _plist(f["vers"])
    if vs is None: return _inv(wf)
    u = sorted(set(vs))
    return {"task_id": wf, "status": "valid", "versions": u, "conflict": len(u) > 1}

def _r_grd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _plist(f["deps"])
    if ds is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "kts": [f'implementation("{d}")' for d in ds]}

def _r_spm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es = _plist(f["edges"])
    if es is None: return _inv(wf)
    cy = _has_sw_cycle(es)
    if cy is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "has_cycle": cy, "count": len(es)}

def _r_snd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _plist(f["caps"])
    if cs is None: return _inv(wf)
    bad = sorted(c for c in set(cs) if c.startswith("var_"))
    return {"task_id": wf, "status": "valid", "unsafe": bad, "ok": not bad}

def _r_jst(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, dp = _plist(f["recipes"]), _plist(f["deps"])
    if rc is None or dp is None: return _inv(wf)
    ms = sorted(set(dp) - set(rc))
    return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}

def _r_isp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, us = _plist(f["methods"]), _plist(f["used"])
    if mt is None or us is None: return _inv(wf)
    un = sorted(set(mt) - set(us))
    return {"task_id": wf, "status": "valid", "unused": un, "split": len(un) > 0}

def _r_doc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ex, dc = _plist(f["exports"]), _plist(f["docd"])
    if ex is None or dc is None: return _inv(wf)
    ms = sorted(set(ex) - set(dc))
    return {"task_id": wf, "status": "valid", "undoc": ms, "pct": ((len(set(ex) & set(dc)) * 100) // len(set(ex)))}

def _r_goi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    im = _plist(f["imports"])
    if im is None: return _inv(wf)
    lk = sorted(x for x in set(im) if "/internal/" in x)
    return {"task_id": wf, "status": "valid", "leaks": lk, "ok": not lk}

def _r_jpms(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pk, ex = _plist(f["pkgs"]), _plist(f["exports"])
    if pk is None or ex is None: return _inv(wf)
    ms = sorted(set(pk) - set(ex))
    return {"task_id": wf, "status": "valid", "unexported": ms, "ok": not ms}

def _r_jsd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = _plist(f["tags"])
    if ts is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "params": sum(1 for t in ts if t == "@param"), "returns": "@returns" in ts}

def _r_tsfx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fs, fx = _plist(f["files"]), _plist(f["side_fx"])
    if fs is None or fx is None: return _inv(wf)
    pure = sorted(set(fs) - set(fx))
    return {"task_id": wf, "status": "valid", "pure": pure, "count": len(pure)}

def _r_got(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn = _plist(f["funcs"])
    if fn is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cases": len(fn), "refactor": len(fn) >= 2}

def _r_tsn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ec, fn = f["err_count"], f["files_n"]
    if type(ec) is not int or type(fn) is not int or ec < 0 or fn <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "per_file": (ec + fn - 1) // fn}

def _r_oap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vr, mp = _plist(f["variants"]), _plist(f["mapped"])
    if vr is None or mp is None: return _inv(wf)
    ms = sorted(set(vr) - set(mp))
    return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}

def _r_etg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, he = _plist(f["methods"]), f["has_etag"]
    if mt is None or type(he) is not bool: return _inv(wf)
    wr = any(m.upper() in ("PUT", "PATCH", "DELETE") for m in mt)
    return {"task_id": wf, "status": "valid", "ok": (not wr) or he}

def _r_up(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sz, mx = f["size_mb"], f["max_mb"]
    if type(sz) is not int or type(mx) is not int or sz <= 0 or mx <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ok": sz <= mx}

def _r_rlh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lm, rm = f["limit"], f["rem"]
    if type(lm) is not int or type(rm) is not int or lm <= 0 or rm < 0 or rm > lm: return _inv(wf)
    return {"task_id": wf, "status": "valid", "throttled": rm == 0, "used": lm - rm}

def _r_dl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, bt = _plist(f["resolvers"]), _plist(f["batched"])
    if rs is None or bt is None: return _inv(wf)
    ms = sorted(set(rs) - set(bt))
    return {"task_id": wf, "status": "valid", "n_plus_1": ms, "ok": not ms}

def _r_gql(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    of, nf = _plist(f["old_f"]), _plist(f["new_f"])
    if of is None or nf is None: return _inv(wf)
    rm = sorted(set(of) - set(nf))
    return {"task_id": wf, "status": "valid", "removed": rm, "compat": not rm}

def _r_fed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    en, ky = _plist(f["entities"]), _plist(f["keyed"])
    if en is None or ky is None: return _inv(wf)
    ms = sorted(set(en) - set(ky))
    return {"task_id": wf, "status": "valid", "unkeyed": ms, "ok": not ms}

HANDLERS = {
    "sw-java-pom-dep-conflict": _r_pom, "sw-gradle-groovy-to-kts": _r_grd,
    "sw-swift-pm-target-dag-audit": _r_spm, "sw-swift-sendable-closure-audit": _r_snd,
    "sw-justfile-taskfile-dag-check": _r_jst, "sw-interface-segregation-split": _r_isp,
    "sw-public-api-doc-coverage": _r_doc, "sw-go-internal-boundary-audit": _r_goi,
    "sw-java-jpms-module-info-audit": _r_jpms, "sw-ts-jsdoc-to-ts-signatures": _r_jsd,
    "sw-js-treeshake-sideeffects-audit": _r_tsfx, "sw-go-table-driven-test-refactor": _r_got,
    "sw-ts-strict-null-check-migration": _r_tsn, "sw-api-openapi-discriminator-lint": _r_oap,
    "sw-api-etag-conditional-check": _r_etg, "sw-api-multipart-upload-policy": _r_up,
    "sw-api-ietf-ratelimit-headers": _r_rlh, "sw-api-graphql-dataloader-audit": _r_dl,
    "sw-api-graphql-breaking-diff": _r_gql, "sw-api-graphql-federation-lint": _r_fed,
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
