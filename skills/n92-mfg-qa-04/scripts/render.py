#!/usr/bin/env python3
"""Deterministic renderer for n92-mfg-qa-04 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "mfg-concrete-ff-fl-astm-e1155": ('slab_id', 'ff_val', 'fl_val'),
    "mfg-cad-layer-iso13567-lint": ('layers',),
    "mfg-arch-program-nsf-gsf-tie": ('dept', 'nsf_sqft', 'circ_pct'),
    "mfg-ibc-ch10-occupant-load": ('sqft', 'olf'),
    "mfg-ada-parking-ramp-turning-qa": ('run_in', 'rise_in'),
    "mfg-ada-assembly-seating-als": ('seats_n',),
    "mfg-zoning-far-setback-coverage": ('gfa_sqft', 'lot_sqft'),
    "mfg-wwr-skylight-daylight-ratio": ('win_sqft', 'wall_sqft'),
    "mfg-spec-to-drawing-tag-sync": ('spec_tags', 'dwg_tags'),
    "mfg-asce7-seismic-elf-base-shear": ('weight_k', 'cs_milli'),
    "mfg-aci318-rc-beam-flexure-mn": ('mn_kipft', 'mu_kipft'),
    "mfg-aci318-rebar-dev-length-ld": ('bar_num', 'epoxy'),
    "mfg-aisc360-steel-column-pn": ('col_id', 'phi_pn_k', 'pu_k'),
    "mfg-aisc360-beam-ltb-moment-mn": ('beam_id', 'lb_ft', 'lp_ft'),
    "mfg-aisc360-h1-biaxial-interact": ('p_ratio', 'm_ratio'),
    "mfg-aisc-dg1-baseplate-anchor": ('bearing_psi', 'limit_psi'),
    "mfg-aisc-eccentric-bolt-ic-calc": ('bolt_k', 'demand_k'),
    "mfg-clt-glulam-shear-analogy": ('span_in', 'defl_x100'),
    "mfg-aisc-dg11-floor-vibration": ('fn_hz_x10', 'accel_x100'),
    "mfg-aisi-s100-cfs-crippling-qa": ('kl_r', 'limit_r'),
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



def _r_ff(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sid, ff, fl = f["slab_id"], f["ff_val"], f["fl_val"]
    if not _ok_text(sid) or type(ff) is not int or type(fl) is not int or ff <= 0 or fl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "slab_id": sid.strip(), "spec_pass": ff >= 35 and fl >= 25}

def _r_cad(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls = _plist(f["layers"])
    if not ls: return _inv(wf)
    ok = sum(1 for x in ls if "-" in x)
    return {"task_id": wf, "status": "valid", "layer_count": len(ls), "iso_ok_n": ok}

def _r_nsf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, ns, cp = f["dept"], f["nsf_sqft"], f["circ_pct"]
    if not _ok_text(dp) or type(ns) is not int or type(cp) is not int or ns <= 0 or cp < 0 or cp > 100: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dept": dp.strip(), "gsf_sqft": (ns * (100 + cp)) // 100}

def _r_ibc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sq, ol = f["sqft"], f["olf"]
    if type(sq) is not int or type(ol) is not int or sq <= 0 or ol <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "occupants": (sq + ol - 1) // ol}

def _r_ada(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rn, rs = f["run_in"], f["rise_in"]
    if type(rn) is not int or type(rs) is not int or rn <= 0 or rs < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "slope_ok": rn >= rs * 12}

def _r_als(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st = f["seats_n"]
    if type(st) is not int or st <= 0: return _inv(wf)
    wc = 1 if st <= 25 else (2 if st <= 50 else (4 if st <= 100 else 4 + ((st - 100) + 49) // 50))
    return {"task_id": wf, "status": "valid", "wheelchair_qty": wc, "als_min": max(2, (st + 24) // 25)}

def _r_far(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gf, lt = f["gfa_sqft"], f["lot_sqft"]
    if type(gf) is not int or type(lt) is not int or gf <= 0 or lt <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "far_x100": (gf * 100) // lt}

def _r_wwr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wi, wa = f["win_sqft"], f["wall_sqft"]
    if type(wi) is not int or type(wa) is not int or wi < 0 or wa <= 0 or wi > wa: return _inv(wf)
    pct = (wi * 100) // wa
    return {"task_id": wf, "status": "valid", "wwr_pct": pct, "iecc_pass": pct <= 40}

def _r_tag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, dt = _plist(f["spec_tags"]), _plist(f["dwg_tags"])
    if not st or not dt: return _inv(wf)
    return {"task_id": wf, "status": "valid", "orphan_dwg_tags": len(set(dt) - set(st))}

def _r_elf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wt, cs = f["weight_k"], f["cs_milli"]
    if type(wt) is not int or type(cs) is not int or wt <= 0 or cs <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "base_shear_k": (wt * cs) // 1000}

def _r_aci_m(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mn, mu = f["mn_kipft"], f["mu_kipft"]
    if type(mn) is not int or type(mu) is not int or mn <= 0 or mu < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "flexure_ok": mn >= mu}

def _r_ld(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bn, ep = f["bar_num"], f["epoxy"]
    if type(bn) is not int or bn <= 0 or type(ep) is not bool: return _inv(wf)
    base = bn * 5
    return {"task_id": wf, "status": "valid", "ld_in": (base * 15) // 10 if ep else base}

def _r_col(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cid, pn, pu = f["col_id"], f["phi_pn_k"], f["pu_k"]
    if not _ok_text(cid) or type(pn) is not int or type(pu) is not int or pn <= 0 or pu < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "col_id": cid.strip(), "col_ok": pn >= pu, "util_pct": (pu * 100) // pn}

def _r_ltb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bid, lb, lp = f["beam_id"], f["lb_ft"], f["lp_ft"]
    if not _ok_text(bid) or type(lb) is not int or type(lp) is not int or lb <= 0 or lp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "beam_id": bid.strip(), "compact_zone": lb <= lp}

def _r_h1(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, mr = f["p_ratio"], f["m_ratio"]
    if type(pr) is not int or type(mr) is not int or pr < 0 or mr < 0: return _inv(wf)
    u = pr + (mr * 8) // 9 if pr >= 20 else pr // 2 + mr
    return {"task_id": wf, "status": "valid", "unity_pct": u, "h1_ok": u <= 100}

def _r_bp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    br, lm = f["bearing_psi"], f["limit_psi"]
    if type(br) is not int or type(lm) is not int or br < 0 or lm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bearing_ok": br <= lm}

def _r_blt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bk, dk = f["bolt_k"], f["demand_k"]
    if type(bk) is not int or type(dk) is not int or bk <= 0 or dk < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ic_ok": bk >= dk}

def _r_clt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, df = f["span_in"], f["defl_x100"]
    if type(sp) is not int or type(df) is not int or sp <= 0 or df < 0: return _inv(wf)
    lim = (sp * 100) // 360
    return {"task_id": wf, "status": "valid", "l360_ok": df <= lim, "lim_x100": lim}

def _r_vib(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn, ac = f["fn_hz_x10"], f["accel_x100"]
    if type(fn) is not int or type(ac) is not int or fn <= 0 or ac < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dg11_ok": ac <= 50}

def _r_cfs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kl, lm = f["kl_r"], f["limit_r"]
    if type(kl) is not int or type(lm) is not int or kl <= 0 or lm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "slender_ok": kl <= lm}

HANDLERS = {
    "mfg-concrete-ff-fl-astm-e1155": _r_ff,
    "mfg-cad-layer-iso13567-lint": _r_cad,
    "mfg-arch-program-nsf-gsf-tie": _r_nsf,
    "mfg-ibc-ch10-occupant-load": _r_ibc,
    "mfg-ada-parking-ramp-turning-qa": _r_ada,
    "mfg-ada-assembly-seating-als": _r_als,
    "mfg-zoning-far-setback-coverage": _r_far,
    "mfg-wwr-skylight-daylight-ratio": _r_wwr,
    "mfg-spec-to-drawing-tag-sync": _r_tag,
    "mfg-asce7-seismic-elf-base-shear": _r_elf,
    "mfg-aci318-rc-beam-flexure-mn": _r_aci_m,
    "mfg-aci318-rebar-dev-length-ld": _r_ld,
    "mfg-aisc360-steel-column-pn": _r_col,
    "mfg-aisc360-beam-ltb-moment-mn": _r_ltb,
    "mfg-aisc360-h1-biaxial-interact": _r_h1,
    "mfg-aisc-dg1-baseplate-anchor": _r_bp,
    "mfg-aisc-eccentric-bolt-ic-calc": _r_blt,
    "mfg-clt-glulam-shear-analogy": _r_clt,
    "mfg-aisc-dg11-floor-vibration": _r_vib,
    "mfg-aisi-s100-cfs-crippling-qa": _r_cfs,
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
