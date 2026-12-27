#!/usr/bin/env python3
"""Independent clean-room verifier for n94-mfg-qa-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Partition TL spectrum + masking sound octave dB to Articulation Index & PI%": "mfg-acoustic-privacy-ai-pi-calc",
    "Spur/helical gear power, RPM, teeth, face width & HB to AGMA bending/contact SF": "mfg-agma-gear-bending-pitting-sf",
    "AHU mixed-air state, leaving-coil target & CFM to sensible/latent tons & GPM": "mfg-ahu-coil-sensible-latent-gpm",
    "Vessel MAWP, fire wetted-area / blocked flow & MW/Z to API 520 PSV orifice": "mfg-api520-prv-orifice-sizing",
    "Closed survey traverse bearings & distances to Bowditch compass-rule adjust": "mfg-bowditch-traverse-closure",
    "Gas/steam turbine pressure ratio, TIT, ambient C & steam conditions to heat rate": "mfg-brayton-rankine-heatrate",
    "Campus hourly electric/thermal demand + CHP turbine specs to EU PES & ROI": "mfg-chp-cogeneration-pes-calc",
    "Sensor-grid annual daylight illuminance CSV to LEED sDA >=55% & ASE <=10%": "mfg-daylight-sda-ase-zone-audit",
    "Clay stratigraphy (e0, Cc, Cr, OCR, Cv, Hdr) + fill load to settlement & t90": "mfg-soil-consolidation-settle",
    "Paving/sidewalk spot-grade XYZ points CSV to longitudinal & <=2% cross-slope QA": "mfg-tin-grade-ada-cross-slope",
    "Prepare progress or technical reports": "onet-16294-prepare-progress-technical-reports",
    "Maintain databases of geodetic and related information": "onet-16295-maintain-databases-geodetic-coordinate-descriptiv",
    "Compute, retrace, or adjust existing surveys of features such as highway alignments, property boundaries": "onet-16296-compute-retrace-adjust-existing-surveys",
    "Compute horizontal and vertical coordinates of control networks": "onet-16297-compute-horizontal-vertical-coordinates-control",
    "CMM CSV actual XYZ/IJK measurements vs nominal CAD to out-of-tol report": "mfg-cmm-deviation-report-audit",
    "CMMS work-order breakdown timestamps to asset MTBF, MTTR & availability %": "mfg-cmms-mtbf-mttr-avail",
    "Raw-material/resin Certificate of Analysis values vs ASTM limits to CoA pass": "mfg-coa-astm-spec-compliance",
    "2^k full-factorial or Taguchi L9 experiment CSV to effects & ANOVA F-table": "mfg-doe-factorial-anova-calc",
    "Appraiser x Part x Trial measurement CSV to AIAG %GRR & ndc ANOVA scorecard": "mfg-gauge-rr-msa-anova-calc",
    "Drawing GD&T feature-control-frame table to datum DOF & modifier syntax QA": "mfg-gdt-datum-dof-frame-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "mfg-acoustic-privacy-ai-pi-calc": ('tl_db', 'mask_db'),
    "mfg-agma-gear-bending-pitting-sf": ('allow_mpa', 'stress_mpa'),
    "mfg-ahu-coil-sensible-latent-gpm": ('cfm', 'delta_t'),
    "mfg-api520-prv-orifice-sizing": ('req_area', 'orif_area'),
    "mfg-bowditch-traverse-closure": ('dn', 'de'),
    "mfg-brayton-rankine-heatrate": ('fuel_kw', 'elec_kw'),
    "mfg-chp-cogeneration-pes-calc": ('elec_kw', 'heat_kw', 'fuel_kw'),
    "mfg-daylight-sda-ase-zone-audit": ('zone_pcts',),
    "mfg-soil-consolidation-settle": ('hdr_mm', 'tv_x100'),
    "mfg-tin-grade-ada-cross-slope": ('rise_mm', 'run_mm'),
    "onet-16294-prepare-progress-technical-reports": ('done_n', 'total_n'),
    "onet-16295-maintain-databases-geodetic-coordinate-descriptiv": ('stations', 'datum'),
    "onet-16296-compute-retrace-adjust-existing-surveys": ('legs', 'err_mm'),
    "onet-16297-compute-horizontal-vertical-coordinates-control": ('dx', 'dy', 'dz'),
    "mfg-cmm-deviation-report-audit": ('actual', 'nominal', 'tol'),
    "mfg-cmms-mtbf-mttr-avail": ('mtbf_hr', 'mttr_hr'),
    "mfg-coa-astm-spec-compliance": ('val', 'lo', 'hi'),
    "mfg-doe-factorial-anova-calc": ('hi_vals', 'lo_vals'),
    "mfg-gauge-rr-msa-anova-calc": ('grr_pct', 'ndc'),
    "mfg-gdt-datum-dof-frame-lint": ('datums', 'symbol'),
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



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "mfg-acoustic-privacy-ai-pi-calc":
        tl, mk = f["tl_db"], f["mask_db"]
        if type(tl) is not int or type(mk) is not int or tl < 0 or mk < 0: return _fail_rec(wf)
        ef = tl + mk
        return {"task_id": wf, "status": "valid", "effective_db": ef, "private": ef >= 75}
    if wf == "mfg-agma-gear-bending-pitting-sf":
        al, st = f["allow_mpa"], f["stress_mpa"]
        if type(al) is not int or type(st) is not int or al <= 0 or st <= 0: return _fail_rec(wf)
        sf = (al * 10) // st
        return {"task_id": wf, "status": "valid", "sf_x10": sf, "gear_ok": sf >= 12}
    if wf == "mfg-ahu-coil-sensible-latent-gpm":
        cf, dt = f["cfm"], f["delta_t"]
        if type(cf) is not int or type(dt) is not int or cf <= 0 or dt < 0: return _fail_rec(wf)
        bt = cf * dt
        return {"task_id": wf, "status": "valid", "sens_index": bt, "tons_floor": bt // 12000}
    if wf == "mfg-api520-prv-orifice-sizing":
        rq, oa = f["req_area"], f["orif_area"]
        if type(rq) is not int or type(oa) is not int or rq <= 0 or oa <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "orifice_ok": oa >= rq, "margin": oa - rq}
    if wf == "mfg-bowditch-traverse-closure":
        dn, de = f["dn"], f["de"]
        if type(dn) is not int or type(de) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "l1_misclosure": abs(dn) + abs(de)}
    if wf == "mfg-brayton-rankine-heatrate":
        fk, ek = f["fuel_kw"], f["elec_kw"]
        if type(fk) is not int or type(ek) is not int or fk <= 0 or ek <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "eff_pct": (ek * 100) // fk}
    if wf == "mfg-chp-cogeneration-pes-calc":
        ek, hk, fk = f["elec_kw"], f["heat_kw"], f["fuel_kw"]
        if type(ek) is not int or type(hk) is not int or type(fk) is not int or min(ek, hk) < 0 or fk <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "total_eff_pct": ((ek + hk) * 100) // fk}
    if wf == "mfg-daylight-sda-ase-zone-audit":
        ps = _num_pipe(f["zone_pcts"], signed=False)
        if not ps or len(ps) != 2 or max(ps) > 100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "leed_pass": ps[0] >= 55 and ps[1] <= 10, "sda_pct": ps[0]}
    if wf == "mfg-soil-consolidation-settle":
        hd, tv = f["hdr_mm"], f["tv_x100"]
        if type(hd) is not int or type(tv) is not int or hd <= 0 or tv <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "t_factor": hd * tv}
    if wf == "mfg-tin-grade-ada-cross-slope":
        rs, rn = f["rise_mm"], f["run_mm"]
        if type(rs) is not int or type(rn) is not int or rs < 0 or rn <= 0: return _fail_rec(wf)
        sl = (rs * 1000) // rn
        return {"task_id": wf, "status": "valid", "slope_x10pct": sl, "ada_ok": sl <= 20}
    if wf == "onet-16294-prepare-progress-technical-reports":
        dn, tn = f["done_n"], f["total_n"]
        if type(dn) is not int or type(tn) is not int or tn <= 0 or dn < 0 or dn > tn: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pct_complete": (dn * 100) // tn}
    if wf == "onet-16295-maintain-databases-geodetic-coordinate-descriptiv":
        st, dt = _tok_pipe(f["stations"]), f["datum"]
        if not st or not _str_ok(dt): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "station_n": len(set(st)), "datum": dt.strip().upper()}
    if wf == "onet-16296-compute-retrace-adjust-existing-surveys":
        lg, er = f["legs"], f["err_mm"]
        if type(lg) is not int or type(er) is not int or lg <= 0 or er < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "adj_per_leg_mm": er // lg}
    if wf == "onet-16297-compute-horizontal-vertical-coordinates-control":
        dx, dy, dz = f["dx"], f["dy"], f["dz"]
        if any(type(x) is not int for x in (dx, dy, dz)): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "coord_sum": dx + dy + dz}
    if wf == "mfg-cmm-deviation-report-audit":
        ac, nm, tl = f["actual"], f["nominal"], f["tol"]
        if any(type(x) is not int for x in (ac, nm, tl)) or tl < 0: return _fail_rec(wf)
        dv = abs(ac - nm)
        return {"task_id": wf, "status": "valid", "deviation": dv, "in_tol": dv <= tl}
    if wf == "mfg-cmms-mtbf-mttr-avail":
        bf, tr = f["mtbf_hr"], f["mttr_hr"]
        if type(bf) is not int or type(tr) is not int or bf < 0 or tr < 0 or (bf + tr) == 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "avail_pct": (bf * 100) // (bf + tr)}
    if wf == "mfg-coa-astm-spec-compliance":
        v, lo, hi = f["val"], f["lo"], f["hi"]
        if any(type(x) is not int for x in (v, lo, hi)) or lo > hi: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "coa_pass": lo <= v <= hi}
    if wf == "mfg-doe-factorial-anova-calc":
        hi, lo = _num_pipe(f["hi_vals"], signed=True), _num_pipe(f["lo_vals"], signed=True)
        if not hi or not lo: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "main_effect": (sum(hi) // len(hi)) - (sum(lo) // len(lo))}
    if wf == "mfg-gauge-rr-msa-anova-calc":
        gr, nd = f["grr_pct"], f["ndc"]
        if type(gr) is not int or type(nd) is not int or gr < 0 or nd < 0: return _fail_rec(wf)
        tr = "accept" if (gr <= 10 and nd >= 5) else ("marginal" if gr <= 30 else "reject")
        return {"task_id": wf, "status": "valid", "msa_tier": tr}
    dt, sy = _tok_pipe(f["datums"]), f["symbol"]
    if not dt or not _str_ok(sy): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "datum_n": len(dt), "fcf_ok": len(dt) <= 3 and sy.strip().upper() in ("POS", "FLAT", "PERP", "PAR", "PROF")}

CHECKERS = {k: _expected for k in REQ_SCHEMA}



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
