#!/usr/bin/env python3
"""Deterministic renderer for n94-mfg-qa-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "mfg-laser-pierce-assistgas-cost": ('gas', 'pierces', 'cut_in'),
    "mfg-lathe-g96-css-rpm-clamp": ('mat', 'sfm', 'min_dia_x10'),
    "mfg-light-curtain-safety-dist": ('stop_ms', 'res_mm'),
    "mfg-loto-isolation-audit-log": ('sources', 'locked_cnt'),
    "mfg-motor-vfd-amp-unbalance-qa": ('max_amp', 'min_amp', 'avg_amp'),
    "mfg-mrb-quarantine-aging-sla": ('lot_id', 'age_days', 'sla_days'),
    "mfg-mro-critical-spare-poisson": ('sku', 'lead_mo', 'fail_per_yr'),
    "mfg-mtr-en10204-31-heat-audit": ('heat_id', 'c_pct100', 'mn_pct100'),
    "mfg-ndt-ut-rt-mt-acceptance": ('ind_mm10', 'limit_mm10'),
    "mfg-nfpa110-gen-loadbank-audit": ('gen_id', 'load_pct', 'kw_rated'),
    "mfg-nfpa652-dust-vent-velocity": ('duct_fpm', 'min_fpm'),
    "mfg-nfpa70e-arcflash-ppe-audit": ('cal_cm2_x10',),
    "mfg-scar-escape-efficacy-audit": ('scar_id', 'repeat_cnt', 'lots_checked'),
    "mfg-spc-p-np-u-c-attr-charts": ('defects', 'units'),
    "mfg-spur-helical-gear-geom": ('z1', 'z2', 'mod_mm10'),
    "mfg-stamping-strip-tonnage-calc": ('perim_in', 'thick_mil'),
    "mfg-steam-trap-btu-loss-audit": ('failed_cnt', 'loss_lb_hr'),
    "mfg-thermography-neta-mts-qa": ('t_spot_c', 't_ref_c'),
    "mfg-torque-audit-residual-stats": ('torque_nm', 'lo_nm', 'hi_nm'),
    "mfg-tugger-waterspider-cadence": ('pitch_min', 'demand_hr'),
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



def _r_las(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gs, pr, ci = f["gas"], f["pierces"], f["cut_in"]
    if not _ok_text(gs) or type(pr) is not int or type(ci) is not int or pr < 0 or ci <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "gas": gs.strip().upper(), "est_sec": pr * 2 + ci}

def _r_lth(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, sf, md = f["mat"], f["sfm"], f["min_dia_x10"]
    if not _ok_text(mt) or type(sf) is not int or type(md) is not int or sf <= 0 or md <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mat": mt.strip().lower(), "rpm": (sf * 382) // md}

def _r_lc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sm, rm = f["stop_ms"], f["res_mm"]
    if type(sm) is not int or type(rm) is not int or sm <= 0 or rm <= 0: return _inv(wf)
    d = (sm * 16) // 10 + 8 * max(0, rm - 14)
    return {"task_id": wf, "status": "valid", "safe_dist_mm": d}

def _r_loto(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sr, lk = f["sources"], f["locked_cnt"]
    if type(sr) is not int or type(lk) is not int or sr <= 0 or lk < 0 or lk > sr: return _inv(wf)
    return {"task_id": wf, "status": "valid", "isolated_ok": sr == lk, "unlocked": sr - lk}

def _r_mot(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mx, mn, av = f["max_amp"], f["min_amp"], f["avg_amp"]
    if type(mx) is not int or type(mn) is not int or type(av) is not int or av <= 0 or mx < mn or mn < 0: return _inv(wf)
    unb = ((mx - mn) * 100) // av
    return {"task_id": wf, "status": "valid", "unbal_pct": unb, "derate": unb >= 5}

def _r_mrb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    li, ag, sl = f["lot_id"], f["age_days"], f["sla_days"]
    if not _ok_text(li) or type(ag) is not int or type(sl) is not int or ag < 0 or sl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lot_id": li.strip().upper(), "overdue": ag > sl, "over_days": max(0, ag - sl)}

def _r_mro(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sk, lm, fp = f["sku"], f["lead_mo"], f["fail_per_yr"]
    if not _ok_text(sk) or type(lm) is not int or type(fp) is not int or lm <= 0 or fp < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sku": sk.strip().upper(), "expected_lead_fails_x10": (lm * fp * 10) // 12}

def _r_mtr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hi, c, mn = f["heat_id"], f["c_pct100"], f["mn_pct100"]
    if not _ok_text(hi) or type(c) is not int or type(mn) is not int or c < 0 or mn < 0: return _inv(wf)
    cev = c + (mn // 6)
    return {"task_id": wf, "status": "valid", "heat_id": hi.strip().upper(), "cev_x100": cev, "weldable": cev <= 45}

def _r_ndt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    im, lm = f["ind_mm10"], f["limit_mm10"]
    if type(im) is not int or type(lm) is not int or im < 0 or lm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "accept": im <= lm}

def _r_n110(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gi, lp, kw = f["gen_id"], f["load_pct"], f["kw_rated"]
    if not _ok_text(gi) or type(lp) is not int or type(kw) is not int or not (0 <= lp <= 100) or kw <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "gen_id": gi.strip().upper(), "test_kw": (lp * kw) // 100, "step_pass": lp >= 30}

def _r_n652(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    df, mf = f["duct_fpm"], f["min_fpm"]
    if type(df) is not int or type(mf) is not int or df < 0 or mf <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "velocity_ok": df >= mf}

def _r_n70e(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ca = f["cal_cm2_x10"]
    if type(ca) is not int or ca < 0: return _inv(wf)
    cat = 1 if ca <= 40 else (2 if ca <= 80 else (3 if ca <= 250 else 4))
    return {"task_id": wf, "status": "valid", "ppe_cat": cat}

def _r_scar(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    si, rc, lc = f["scar_id"], f["repeat_cnt"], f["lots_checked"]
    if not _ok_text(si) or type(rc) is not int or type(lc) is not int or rc < 0 or lc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "scar_id": si.strip().upper(), "effective": rc == 0, "escape_pct": (rc * 100) // lc}

def _r_spc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    df, un = f["defects"], f["units"]
    if type(df) is not int or type(un) is not int or df < 0 or un <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "p_per_1000": (df * 1000) // un}

def _r_gear(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    z1, z2, md = f["z1"], f["z2"], f["mod_mm10"]
    if type(z1) is not int or type(z2) is not int or type(md) is not int or z1 <= 0 or z2 <= 0 or md <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "center_dist_mm10": ((z1 + z2) * md) // 2}

def _r_stmp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pm, th = f["perim_in"], f["thick_mil"]
    if type(pm) is not int or type(th) is not int or pm <= 0 or th <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "tons_est": (pm * th * 25) // 1000}

def _r_stm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fc, lb = f["failed_cnt"], f["loss_lb_hr"]
    if type(fc) is not int or type(lb) is not int or fc < 0 or lb < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_lb_hr": fc * lb}

def _r_thrm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts, tr = f["t_spot_c"], f["t_ref_c"]
    if type(ts) is not int or type(tr) is not int or ts < tr: return _inv(wf)
    dt = ts - tr
    tier = "critical" if dt >= 40 else ("major" if dt >= 15 else "normal")
    return {"task_id": wf, "status": "valid", "delta_c": dt, "neta_tier": tier}

def _r_trq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tq, lo, hi = f["torque_nm"], f["lo_nm"], f["hi_nm"]
    if type(tq) is not int or type(lo) is not int or type(hi) is not int or lo >= hi: return _inv(wf)
    return {"task_id": wf, "status": "valid", "in_spec": lo <= tq <= hi}

def _r_tug(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pm, dh = f["pitch_min"], f["demand_hr"]
    if type(pm) is not int or type(dh) is not int or pm <= 0 or dh <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "qty_per_trip": max(1, (pm * dh) // 60)}

HANDLERS = {
    "mfg-laser-pierce-assistgas-cost": _r_las, "mfg-lathe-g96-css-rpm-clamp": _r_lth,
    "mfg-light-curtain-safety-dist": _r_lc, "mfg-loto-isolation-audit-log": _r_loto,
    "mfg-motor-vfd-amp-unbalance-qa": _r_mot, "mfg-mrb-quarantine-aging-sla": _r_mrb,
    "mfg-mro-critical-spare-poisson": _r_mro, "mfg-mtr-en10204-31-heat-audit": _r_mtr,
    "mfg-ndt-ut-rt-mt-acceptance": _r_ndt, "mfg-nfpa110-gen-loadbank-audit": _r_n110,
    "mfg-nfpa652-dust-vent-velocity": _r_n652, "mfg-nfpa70e-arcflash-ppe-audit": _r_n70e,
    "mfg-scar-escape-efficacy-audit": _r_scar, "mfg-spc-p-np-u-c-attr-charts": _r_spc,
    "mfg-spur-helical-gear-geom": _r_gear, "mfg-stamping-strip-tonnage-calc": _r_stmp,
    "mfg-steam-trap-btu-loss-audit": _r_stm, "mfg-thermography-neta-mts-qa": _r_thrm,
    "mfg-torque-audit-residual-stats": _r_trq, "mfg-tugger-waterspider-cadence": _r_tug,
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
