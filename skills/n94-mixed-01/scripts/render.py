#!/usr/bin/env python3
"""Deterministic renderer for n94-mixed-01 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "fin-gl-manual-je-anomaly-audit": ('amts', 'is_weekend', 'sod_break'),
    "fin-gl-multiemployer-withdrawal": ('pmt', 'years', 'ibr_bps'),
    "fin-gl-overhead-absorption-true": ('applied', 'actual'),
    "fin-gl-retained-earnings-roll": ('prior_re', 'net_inc', 'div', 'adj'),
    "fin-gl-reversing-accrual-audit": ('accruals', 'reversals'),
    "fin-gl-rsu-forfeiture-trueup": ('booked', 'earned'),
    "fin-gl-sale-leaseback-asc842": ('proceeds', 'nbv', 'fv'),
    "fin-gl-sbc-black-scholes-asc718": ('grant_fv', 'months_n'),
    "fin-gl-sec174-rd-cap-amort": ('us_rd', 'nonus_rd'),
    "fin-gl-segment-asc280-10pct": ('seg_revs', 'total_rev'),
    "xliff-gettext-po-lint": ('src_fmt', 'dst_fmt', 'nplurals'),
    "med-lab-bloodbank-antibody-panel-grid": ('cells', 'rxn'),
    "med-lab-bloodgas-quality-bounds": ('ph_x100', 'pco2', 'hco3'),
    "med-lab-bsc-hood-cert-compliance": ('unit_id', 'fpm', 'cert_days', 'flush_ok'),
    "med-lab-cap-checklist-deficiency-log": ('item_codes', 'open_n', 'has_capa'),
    "med-lab-centrifuge-rpm-to-rcf-calc": ('rpm', 'max_rpm'),
    "med-meta-analysis-forest-weight-calc": ('q_x10', 'df'),
    "med-prisma-citation-dedup-kappa": ('agree_n', 'total_n'),
    "med-survival-km-followup-day-math": ('index_d', 'end_d', 'is_event'),
    "med-trial-blinding-code-break-audit": ('has_reason', 'notify_hr'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and len(body) <= 18 and all("0" <= ch <= "9" for ch in body)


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



def _r_je(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    am, wk, sb = _pints(f["amts"]), f["is_weekend"], f["sod_break"]
    if not am or any(x <= 0 for x in am) or type(wk) is not bool or type(sb) is not bool:
        return _inv(wf)
    rk = any((x % 1000) == 0 for x in am)
    return {"task_id": wf, "status": "valid", "flagged": wk or sb or rk, "round_k": rk}

def _r_pen(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pm, yr, ib = f["pmt"], f["years"], f["ibr_bps"]
    if any(type(x) is not int or x <= 0 for x in (pm, yr, ib)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "nom_total": pm * yr, "ibr_bps": ib}

def _r_oh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ap, ac = f["applied"], f["actual"]
    if type(ap) is not int or type(ac) is not int or ap < 0 or ac < 0:
        return _inv(wf)
    d = ap - ac
    return {"task_id": wf, "status": "valid", "var_amt": d, "status_oh": "over" if d > 0 else ("under" if d < 0 else "exact")}

def _r_re(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, ni, dv, ad = f["prior_re"], f["net_inc"], f["div"], f["adj"]
    if any(type(x) is not int for x in (pr, ni, dv, ad)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "ending_re": pr + ni - dv + ad}

def _r_rev(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, rv = _plist(f["accruals"]), _plist(f["reversals"])
    if not ac or rv is None:
        return _inv(wf)
    orph = len(set(ac) - set(rv))
    dups = len(rv) - len(set(rv))
    return {"task_id": wf, "status": "valid", "orphan_n": orph, "dup_n": dups}

def _r_rsu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bk, ea = f["booked"], f["earned"]
    if type(bk) is not int or type(ea) is not int or bk < 0 or ea < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "trueup_je": ea - bk}

def _r_slb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, nb, fv = f["proceeds"], f["nbv"], f["fv"]
    if any(type(x) is not int or x < 0 for x in (pr, nb, fv)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "gain_amt": pr - nb, "off_market": pr != fv}

def _r_sbc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gv, mn = f["grant_fv"], f["months_n"]
    if type(gv) is not int or type(mn) is not int or gv < 0 or mn <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "monthly_sbc": gv // mn}

def _r_174(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us, nu = f["us_rd"], f["nonus_rd"]
    if type(us) is not int or type(nu) is not int or us < 0 or nu < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "yr1_amort": (us // 10) + (nu // 30)}

def _r_seg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sr, tr = _pints(f["seg_revs"]), f["total_rev"]
    if not sr or any(x < 0 for x in sr) or type(tr) is not int or tr <= 0:
        return _inv(wf)
    rep = sum(1 for x in sr if (x * 10) >= tr)
    return {"task_id": wf, "status": "valid", "reportable_n": rep, "seg_n": len(sr)}

def _r_po(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sf, df, np = _plist(f["src_fmt"]), _plist(f["dst_fmt"]), f["nplurals"]
    if not sf or df is None or type(np) is not int or np <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "fmt_ok": sorted(sf) == sorted(df), "nplurals": np}

def _r_bb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, rx = _plist(f["cells"]), _pints(f["rxn"])
    if not cs or not rx or len(cs) != len(rx):
        return _inv(wf)
    ruled = sum(1 for r in rx if r == 0)
    return {"task_id": wf, "status": "valid", "ruled_out_n": ruled, "pos_n": len(rx) - ruled}

def _r_abg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ph, pc, hc = f["ph_x100"], f["pco2"], f["hco3"]
    if any(type(x) is not int or x <= 0 for x in (ph, pc, hc)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "acidemic": ph < 735, "alkalemic": ph > 745}

def _r_bsc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uid, fp, cd, fl = f["unit_id"], f["fpm"], f["cert_days"], f["flush_ok"]
    if not _ok_text(uid) or type(fp) is not int or type(cd) is not int or fp < 0 or cd < 0 or type(fl) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "unit_id": uid.strip(), "bsc_ok": (80 <= fp <= 120) and cd <= 365 and fl}

def _r_cap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ic, op, hc = _plist(f["item_codes"]), f["open_n"], f["has_capa"]
    if not ic or type(op) is not int or op < 0 or op > len(ic) or type(hc) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "items_n": len(ic), "cap_ok": op == 0 or hc}

def _r_rpm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    r, mr = f["rpm"], f["max_rpm"]
    if type(r) is not int or type(mr) is not int or r < 0 or mr <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_speed": r <= mr}

def _r_meta(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    qx, df = f["q_x10"], f["df"]
    if type(qx) is not int or type(df) is not int or qx < 0 or df <= 0:
        return _inv(wf)
    i2 = max(0, ((qx - df * 10) * 100) // qx) if qx > 0 else 0
    return {"task_id": wf, "status": "valid", "i2_pct": i2}

def _r_kap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, tt = f["agree_n"], f["total_n"]
    if type(ag) is not int or type(tt) is not int or ag < 0 or tt <= 0 or ag > tt:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "agree_pct": (ag * 100) // tt}

def _r_km(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ix, ed, ev = f["index_d"], f["end_d"], f["is_event"]
    if type(ix) is not int or type(ed) is not int or type(ev) is not bool:
        return _inv(wf)
    fu = ed - ix
    return {"task_id": wf, "status": "valid", "followup_d": fu, "event_flag": int(ev), "neg_flag": fu < 0}

def _r_ubl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hr, nh = f["has_reason"], f["notify_hr"]
    if type(hr) is not bool or type(nh) is not int or nh < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "audit_ok": hr and nh <= 24}

HANDLERS = {
    "fin-gl-manual-je-anomaly-audit": _r_je,
    "fin-gl-multiemployer-withdrawal": _r_pen,
    "fin-gl-overhead-absorption-true": _r_oh,
    "fin-gl-retained-earnings-roll": _r_re,
    "fin-gl-reversing-accrual-audit": _r_rev,
    "fin-gl-rsu-forfeiture-trueup": _r_rsu,
    "fin-gl-sale-leaseback-asc842": _r_slb,
    "fin-gl-sbc-black-scholes-asc718": _r_sbc,
    "fin-gl-sec174-rd-cap-amort": _r_174,
    "fin-gl-segment-asc280-10pct": _r_seg,
    "xliff-gettext-po-lint": _r_po,
    "med-lab-bloodbank-antibody-panel-grid": _r_bb,
    "med-lab-bloodgas-quality-bounds": _r_abg,
    "med-lab-bsc-hood-cert-compliance": _r_bsc,
    "med-lab-cap-checklist-deficiency-log": _r_cap,
    "med-lab-centrifuge-rpm-to-rcf-calc": _r_rpm,
    "med-meta-analysis-forest-weight-calc": _r_meta,
    "med-prisma-citation-dedup-kappa": _r_kap,
    "med-survival-km-followup-day-math": _r_km,
    "med-trial-blinding-code-break-audit": _r_ubl,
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


def _unique_obj(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup key {k}")
        out[k] = v
    return out


def _no_nonfinite(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 1 and args[0] == "--input":
        if len(args) < 2:
            print("FIX: missing --input path")
            return 1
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
        obj = json.loads(raw, object_pairs_hook=_unique_obj, parse_constant=_no_nonfinite)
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
