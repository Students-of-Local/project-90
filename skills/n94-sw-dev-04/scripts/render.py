#!/usr/bin/env python3
"""Deterministic renderer for n94-sw-dev-04 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sw-java-pojo-to-record": ('class_name', 'fields'),
    "sw-js-cjs-to-esm-refactor": ('imports', 'has_default'),
    "sw-js-monorepo-peer-dep-audit": ('peers', 'mismatches'),
    "sw-js-node-deprecated-api-scan": ('apis', 'fix_avail'),
    "sw-js-phantom-dep-detector": ('used_pkgs', 'declared'),
    "sw-py-wheel-record-verify": ('files_cnt', 'bad_hash'),
    "sw-ts-alias-tsconfig-bundler-sync": ('ts_paths', 'bnd_paths'),
    "sw-ts-barrel-cycle-audit": ('exports', 'cycles'),
    "sw-ts-enum-to-as-const": ('enum_name', 'members'),
    "sw-ts-nodenext-import-ext-fix": ('specifiers', 'fixed_cnt'),
    "sw-ts-proptypes-to-interface": ('comp_name', 'prop_cnt'),
    "sw-ts-suppression-debt-audit": ('any_cnt', 'ignore_cnt'),
    "ts-interface-from-json": ('iface_name', 'keys'),
    "tsconfig-strict-audit": ('strict', 'no_impl_any'),
    "type-hints-add": ('fn_cnt', 'typed_cnt'),
    "wcag-contrast-fix": ('ratio_x10', 'is_large'),
    "zod-schema-gen": ('schema_name', 'req_keys'),
    "achievement-schema-lint": ('ach_id', 'title_len'),
    "game-crafting-dag-check": ('recipes', 'has_loop'),
    "game-dialogue-l10n-lint": ('line_len', 'max_len'),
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



def _r_pojo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cn, fs = f["class_name"], _plist(f["fields"])
    if not _ok_text(cn) or not fs: return _inv(wf)
    return {"task_id": wf, "status": "valid", "record": cn.strip(), "field_cnt": len(fs)}

def _r_cjs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    im, hd = _plist(f["imports"]), f["has_default"]
    if not im or type(hd) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "import_cnt": len(im), "esm_default": hd}

def _r_peer(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, mm = _plist(f["peers"]), f["mismatches"]
    if not ps or type(mm) is not int or mm < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "peer_cnt": len(ps), "clean": mm == 0}

def _r_ndep(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ap, fa = _plist(f["apis"]), f["fix_avail"]
    if not ap or type(fa) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "finding_cnt": len(ap), "fix_avail": fa}

def _r_phan(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us, dc = _plist(f["used_pkgs"]), _plist(f["declared"])
    if not us or not dc: return _inv(wf)
    miss = len(set(us) - set(dc))
    return {"task_id": wf, "status": "valid", "phantom_cnt": miss, "clean": miss == 0}

def _r_whl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fc, bh = f["files_cnt"], f["bad_hash"]
    if type(fc) is not int or type(bh) is not int or fc <= 0 or bh < 0 or bh > fc: return _inv(wf)
    return {"task_id": wf, "status": "valid", "files_cnt": fc, "verified": bh == 0}

def _r_alias(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, bp = _plist(f["ts_paths"]), _plist(f["bnd_paths"])
    if not tp or not bp: return _inv(wf)
    drift = len(set(tp) ^ set(bp))
    return {"task_id": wf, "status": "valid", "drift_cnt": drift, "synced": drift == 0}

def _r_bar(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ex, cy = _plist(f["exports"]), f["cycles"]
    if not ex or type(cy) is not int or cy < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "export_cnt": len(ex), "cycle_free": cy == 0}

def _r_enum(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    en, mb = f["enum_name"], _plist(f["members"])
    if not _ok_text(en) or not mb: return _inv(wf)
    return {"task_id": wf, "status": "valid", "const_name": en.strip(), "member_cnt": len(mb)}

def _r_nnext(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, fc = _plist(f["specifiers"]), f["fixed_cnt"]
    if not sp or type(fc) is not int or fc < 0 or fc > len(sp): return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_imp": len(sp), "fixed_cnt": fc}

def _r_prop(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cn, pc = f["comp_name"], f["prop_cnt"]
    if not _ok_text(cn) or type(pc) is not int or pc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "iface": f"{cn.strip()}Props", "prop_cnt": pc}

def _r_supp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, ic = f["any_cnt"], f["ignore_cnt"]
    if type(ac) is not int or type(ic) is not int or ac < 0 or ic < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "debt_total": ac + ic, "clean": ac == 0 and ic == 0}

def _r_tsi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nm, ks = f["iface_name"], _plist(f["keys"])
    if not _ok_text(nm) or not ks: return _inv(wf)
    return {"task_id": wf, "status": "valid", "iface_name": nm.strip(), "key_cnt": len(ks)}

def _r_tsc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, ni = f["strict"], f["no_impl_any"]
    if type(st) is not bool or type(ni) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "strict_ok": st and ni}

def _r_typ(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn, tc = f["fn_cnt"], f["typed_cnt"]
    if type(fn) is not int or type(tc) is not int or fn <= 0 or tc < 0 or tc > fn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cov_pct": (tc * 100) // fn}

def _r_wcag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rx, lg = f["ratio_x10"], f["is_large"]
    if type(rx) is not int or rx <= 0 or type(lg) is not bool: return _inv(wf)
    aa_min = 30 if lg else 45
    return {"task_id": wf, "status": "valid", "aa_pass": rx >= aa_min, "aaa_pass": rx >= (45 if lg else 70)}

def _r_zod(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, rk = f["schema_name"], _plist(f["req_keys"])
    if not _ok_text(sn) or not rk: return _inv(wf)
    return {"task_id": wf, "status": "valid", "schema_name": sn.strip(), "req_cnt": len(rk)}

def _r_ach(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ai, tl = f["ach_id"], f["title_len"]
    if not _ok_text(ai) or type(tl) is not int or tl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ach_id": ai.strip(), "len_ok": tl <= 32}

def _r_dag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, hl = f["recipes"], f["has_loop"]
    if type(rc) is not int or rc <= 0 or type(hl) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "recipes": rc, "safe_dag": not hl}

def _r_dlg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ll, ml = f["line_len"], f["max_len"]
    if type(ll) is not int or type(ml) is not int or ll < 0 or ml <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fits": ll <= ml, "overflow": max(0, ll - ml)}

HANDLERS = {
    "sw-java-pojo-to-record": _r_pojo,
    "sw-js-cjs-to-esm-refactor": _r_cjs,
    "sw-js-monorepo-peer-dep-audit": _r_peer,
    "sw-js-node-deprecated-api-scan": _r_ndep,
    "sw-js-phantom-dep-detector": _r_phan,
    "sw-py-wheel-record-verify": _r_whl,
    "sw-ts-alias-tsconfig-bundler-sync": _r_alias,
    "sw-ts-barrel-cycle-audit": _r_bar,
    "sw-ts-enum-to-as-const": _r_enum,
    "sw-ts-nodenext-import-ext-fix": _r_nnext,
    "sw-ts-proptypes-to-interface": _r_prop,
    "sw-ts-suppression-debt-audit": _r_supp,
    "ts-interface-from-json": _r_tsi,
    "tsconfig-strict-audit": _r_tsc,
    "type-hints-add": _r_typ,
    "wcag-contrast-fix": _r_wcag,
    "zod-schema-gen": _r_zod,
    "achievement-schema-lint": _r_ach,
    "game-crafting-dag-check": _r_dag,
    "game-dialogue-l10n-lint": _r_dlg,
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
