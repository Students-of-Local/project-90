#!/usr/bin/env python3
"""Independent clean-room verifier for n94-mfg-qa-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Nested DXF pierce counts, cut perimeter & thickness to laser gas/time cost": "mfg-laser-pierce-assistgas-cost",
    "CNC turning ops (dia min/max, SFM, DOC, IPR) to G50 RPM clamp & HP load JSON": "mfg-lathe-g96-css-rpm-clamp",
    "Press/robot brake stop-time ms & curtain resolution to OSHA/ISO 13855 distance": "mfg-light-curtain-safety-dist",
    "Machine Lockout/Tagout energy-source placards & annual audit log to OSHA QA": "mfg-loto-isolation-audit-log",
    "3-phase motor nameplate + phase L1/L2/L3 amp/volt log to NEMA MG-1 derating": "mfg-motor-vfd-amp-unbalance-qa",
    "MRB nonconforming quarantine inventory CSV to aging SLA & scrap-value log": "mfg-mrb-quarantine-aging-sla",
    "Critical spare-part lead-time & failure rate CSV to Poisson min-stock level": "mfg-mro-critical-spare-poisson",
    "Steel Mill Test Report (EN 10204 3.1) chemistry & tensile to ASTM/CEV check": "mfg-mtr-en10204-31-heat-audit",
    "NDT ultrasonic/radiographic indication logs to ASME/AWS linear/rounded limits": "mfg-ndt-ut-rt-mt-acceptance",
    "Standby generator NFPA 110 monthly/load-bank CSV to 30%/50%/75% step pass QA": "mfg-nfpa110-gen-loadbank-audit",
    "Combustible dust Kst/Pmax + collector duct specs to NFPA 652 vent & FPM QA": "mfg-nfpa652-dust-vent-velocity",
    "Switchgear incident-energy (cal/cm2) study CSV to NFPA 70E PPE & boundary QA": "mfg-nfpa70e-arcflash-ppe-audit",
    "Closed CAPA/SCAR logs + subsequent lot defect CSV to recurrence-escape audit": "mfg-scar-escape-efficacy-audit",
    "Defect/unit inspection counts CSV to exact p, np, c & u attribute chart limits": "mfg-spc-p-np-u-c-attr-charts",
    "Gear teeth counts, module/DP & pressure angle to pitch, OD & center distance": "mfg-spur-helical-gear-geom",
    "Progressive-die blank perimeter, shear strength & strip width to press tons": "mfg-stamping-strip-tonnage-calc",
    "Plant steam-trap acoustic/IR survey CSV to blow-through lb/hr & fuel $ loss": "mfg-steam-trap-btu-loss-audit",
    "Infrared electrical panel inspection CSV (T_spot, T_ref, load %) to NETA tier": "mfg-thermography-neta-mts-qa",
    "Digital torque-wrench residual audit CSV to min/max window & Cpk compliance": "mfg-torque-audit-residual-stats",
    "Assembly cell part-consumption rates + tugger pitch to milk-run route plan": "mfg-tugger-waterspider-cadence",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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



def _exp_mq02(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    def parts(v: Any) -> list[str] | None:
        if not ok(v): return None
        ps = [p.strip() for p in v.split("|")]
        return ps if ps and all(ps) else None
    if wf == "mfg-laser-pierce-assistgas-cost":
        gs, pr, ci = f["gas"], f["pierces"], f["cut_in"]
        if not ok(gs) or type(pr) is not int or type(ci) is not int or pr < 0 or ci <= 0: return bad
        return {"task_id": wf, "status": "valid", "gas": gs.strip().upper(), "est_sec": pr * 2 + ci}
    if wf == "mfg-lathe-g96-css-rpm-clamp":
        mt, sf, md = f["mat"], f["sfm"], f["min_dia_x10"]
        if not ok(mt) or type(sf) is not int or type(md) is not int or sf <= 0 or md <= 0: return bad
        return {"task_id": wf, "status": "valid", "mat": mt.strip().lower(), "rpm": (sf * 382) // md}
    if wf == "mfg-light-curtain-safety-dist":
        sm, rm = f["stop_ms"], f["res_mm"]
        if type(sm) is not int or type(rm) is not int or sm <= 0 or rm <= 0: return bad
        return {"task_id": wf, "status": "valid", "safe_dist_mm": (sm * 16) // 10 + 8 * max(0, rm - 14)}
    if wf == "mfg-loto-isolation-audit-log":
        sr, lk = f["sources"], f["locked_cnt"]
        if type(sr) is not int or type(lk) is not int or sr <= 0 or lk < 0 or lk > sr: return bad
        return {"task_id": wf, "status": "valid", "isolated_ok": sr == lk, "unlocked": sr - lk}
    if wf == "mfg-motor-vfd-amp-unbalance-qa":
        mx, mn, av = f["max_amp"], f["min_amp"], f["avg_amp"]
        if type(mx) is not int or type(mn) is not int or type(av) is not int or av <= 0 or mx < mn or mn < 0: return bad
        unb = ((mx - mn) * 100) // av
        return {"task_id": wf, "status": "valid", "unbal_pct": unb, "derate": unb >= 5}
    if wf == "mfg-mrb-quarantine-aging-sla":
        li, ag, sl = f["lot_id"], f["age_days"], f["sla_days"]
        if not ok(li) or type(ag) is not int or type(sl) is not int or ag < 0 or sl <= 0: return bad
        return {"task_id": wf, "status": "valid", "lot_id": li.strip().upper(), "overdue": ag > sl, "over_days": max(0, ag - sl)}
    if wf == "mfg-mro-critical-spare-poisson":
        sk, lm, fp = f["sku"], f["lead_mo"], f["fail_per_yr"]
        if not ok(sk) or type(lm) is not int or type(fp) is not int or lm <= 0 or fp < 0: return bad
        return {"task_id": wf, "status": "valid", "sku": sk.strip().upper(), "expected_lead_fails_x10": (lm * fp * 10) // 12}
    if wf == "mfg-mtr-en10204-31-heat-audit":
        hi, c, mn = f["heat_id"], f["c_pct100"], f["mn_pct100"]
        if not ok(hi) or type(c) is not int or type(mn) is not int or c < 0 or mn < 0: return bad
        cev = c + (mn // 6)
        return {"task_id": wf, "status": "valid", "heat_id": hi.strip().upper(), "cev_x100": cev, "weldable": cev <= 45}
    if wf == "mfg-ndt-ut-rt-mt-acceptance":
        im, lm = f["ind_mm10"], f["limit_mm10"]
        if type(im) is not int or type(lm) is not int or im < 0 or lm <= 0: return bad
        return {"task_id": wf, "status": "valid", "accept": im <= lm}
    if wf == "mfg-nfpa110-gen-loadbank-audit":
        gi, lp, kw = f["gen_id"], f["load_pct"], f["kw_rated"]
        if not ok(gi) or type(lp) is not int or type(kw) is not int or not (0 <= lp <= 100) or kw <= 0: return bad
        return {"task_id": wf, "status": "valid", "gen_id": gi.strip().upper(), "test_kw": (lp * kw) // 100, "step_pass": lp >= 30}
    if wf == "mfg-nfpa652-dust-vent-velocity":
        df, mf = f["duct_fpm"], f["min_fpm"]
        if type(df) is not int or type(mf) is not int or df < 0 or mf <= 0: return bad
        return {"task_id": wf, "status": "valid", "velocity_ok": df >= mf}
    if wf == "mfg-nfpa70e-arcflash-ppe-audit":
        ca = f["cal_cm2_x10"]
        if type(ca) is not int or ca < 0: return bad
        return {"task_id": wf, "status": "valid", "ppe_cat": 1 if ca <= 40 else (2 if ca <= 80 else (3 if ca <= 250 else 4))}
    if wf == "mfg-scar-escape-efficacy-audit":
        si, rc, lc = f["scar_id"], f["repeat_cnt"], f["lots_checked"]
        if not ok(si) or type(rc) is not int or type(lc) is not int or rc < 0 or lc <= 0: return bad
        return {"task_id": wf, "status": "valid", "scar_id": si.strip().upper(), "effective": rc == 0, "escape_pct": (rc * 100) // lc}
    if wf == "mfg-spc-p-np-u-c-attr-charts":
        df, un = f["defects"], f["units"]
        if type(df) is not int or type(un) is not int or df < 0 or un <= 0: return bad
        return {"task_id": wf, "status": "valid", "p_per_1000": (df * 1000) // un}
    if wf == "mfg-spur-helical-gear-geom":
        z1, z2, md = f["z1"], f["z2"], f["mod_mm10"]
        if type(z1) is not int or type(z2) is not int or type(md) is not int or z1 <= 0 or z2 <= 0 or md <= 0: return bad
        return {"task_id": wf, "status": "valid", "center_dist_mm10": ((z1 + z2) * md) // 2}
    if wf == "mfg-stamping-strip-tonnage-calc":
        pm, th = f["perim_in"], f["thick_mil"]
        if type(pm) is not int or type(th) is not int or pm <= 0 or th <= 0: return bad
        return {"task_id": wf, "status": "valid", "tons_est": (pm * th * 25) // 1000}
    if wf == "mfg-steam-trap-btu-loss-audit":
        fc, lb = f["failed_cnt"], f["loss_lb_hr"]
        if type(fc) is not int or type(lb) is not int or fc < 0 or lb < 0: return bad
        return {"task_id": wf, "status": "valid", "total_lb_hr": fc * lb}
    if wf == "mfg-thermography-neta-mts-qa":
        ts, tr = f["t_spot_c"], f["t_ref_c"]
        if type(ts) is not int or type(tr) is not int or ts < tr: return bad
        dt = ts - tr
        return {"task_id": wf, "status": "valid", "delta_c": dt, "neta_tier": "critical" if dt >= 40 else ("major" if dt >= 15 else "normal")}
    if wf == "mfg-torque-audit-residual-stats":
        tq, lo, hi = f["torque_nm"], f["lo_nm"], f["hi_nm"]
        if type(tq) is not int or type(lo) is not int or type(hi) is not int or lo >= hi: return bad
        return {"task_id": wf, "status": "valid", "in_spec": lo <= tq <= hi}
    if wf == "mfg-tugger-waterspider-cadence":
        pm, dh = f["pitch_min"], f["demand_hr"]
        if type(pm) is not int or type(dh) is not int or pm <= 0 or dh <= 0: return bad
        return {"task_id": wf, "status": "valid", "qty_per_trip": max(1, (pm * dh) // 60)}
    return bad

CHECKERS = {k: _exp_mq02 for k in REQ_SCHEMA}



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
