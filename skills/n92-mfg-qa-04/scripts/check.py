#!/usr/bin/env python3
"""Independent clean-room verifier for n92-mfg-qa-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Dipstick/laser slab elevation run CSV to ASTM E1155 composite FF/FL numbers": "mfg-concrete-ff-fl-astm-e1155",
    "DWG/DXF layer table CSV to AIA CAD Layer Guidelines / ISO 13567 audit": "mfg-cad-layer-iso13567-lint",
    "Architectural room schedule NSF CSV + circulation % to department GSF tie": "mfg-arch-program-nsf-gsf-tie",
    "Floor plan room sqft & use-group CSV to IBC Table 1004.5 occupant load": "mfg-ibc-ch10-occupant-load",
    "Site parking table + ramp run/rise + turning circles to ADA 2010 compliance": "mfg-ada-parking-ramp-turning-qa",
    "Auditorium/stadium seat counts to ADA Table 221 wheelchair & ALS receiver qty": "mfg-ada-assembly-seating-als",
    "Parcel lot area, setbacks, massing footprint & GFA to FAR & height-plane QA": "mfg-zoning-far-setback-coverage",
    "Building facade & window areas by orientation to IECC <=40% WWR & SRR audit": "mfg-wwr-skylight-daylight-ratio",
    "Project manual MasterFormat TOC vs BIM/schedule material tags to orphan audit": "mfg-spec-to-drawing-tag-sync",
    "Story weights, heights & SDC Ss/S1/R/Ie to ASCE 7 ELF base shear & Fx": "mfg-asce7-seismic-elf-base-shear",
    "Concrete beam b, d, f'c, fy & As rebar to ACI 318 Whitney block phi*Mn check": "mfg-aci318-rc-beam-flexure-mn",
    "Bar size, epoxy/top-bar/lightweight flags & cover to ACI 318 ld & ldh inches": "mfg-aci318-rebar-dev-length-ld",
    "W-shape steel column A, rx/ry, KxLx/KyLy & Fy to AISC 360 Ch.E phi*Pn": "mfg-aisc360-steel-column-pn",
    "W-shape steel beam Lb, Cb, Zx, Sx & Fy to AISC 360 Ch.F LTB phi*Mn & Vn": "mfg-aisc360-beam-ltb-moment-mn",
    "Steel beam-column (Pu, Mux, Muy) + member capacities to AISC H1-1a/1b unity": "mfg-aisc360-h1-biaxial-interact",
    "Steel column loads + concrete f'c & plate dims to AISC Design Guide 1 check": "mfg-aisc-dg1-baseplate-anchor",
    "Eccentric bracket/shear-tab bolt coordinates & load to AISC IC capacity": "mfg-aisc-eccentric-bolt-ic-calc",
    "Cross-Laminated Timber (CLT) layup E/G layers & span to PRG 320 EI_eff & defl": "mfg-clt-glulam-shear-analogy",
    "Steel-joist/beam bay dims, slab thickness & damping to AISC DG11 fn & %g": "mfg-aisc-dg11-floor-vibration",
    "Cold-formed C-stud section properties, brace length & loads to AISI S100 QA": "mfg-aisi-s100-cfs-crippling-qa",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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
    if wf == "mfg-concrete-ff-fl-astm-e1155":
        sid, ff, fl = f["slab_id"], f["ff_val"], f["fl_val"]
        if not _str_ok(sid) or type(ff) is not int or type(fl) is not int or ff <= 0 or fl <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "slab_id": sid.strip(), "spec_pass": ff >= 35 and fl >= 25}
    if wf == "mfg-cad-layer-iso13567-lint":
        ls = _tok_pipe(f["layers"])
        if not ls: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "layer_count": len(ls), "iso_ok_n": sum(1 for x in ls if "-" in x)}
    if wf == "mfg-arch-program-nsf-gsf-tie":
        dp, ns, cp = f["dept"], f["nsf_sqft"], f["circ_pct"]
        if not _str_ok(dp) or type(ns) is not int or type(cp) is not int or ns <= 0 or cp < 0 or cp > 100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dept": dp.strip(), "gsf_sqft": (ns * (100 + cp)) // 100}
    if wf == "mfg-ibc-ch10-occupant-load":
        sq, ol = f["sqft"], f["olf"]
        if type(sq) is not int or type(ol) is not int or sq <= 0 or ol <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "occupants": (sq + ol - 1) // ol}
    if wf == "mfg-ada-parking-ramp-turning-qa":
        rn, rs = f["run_in"], f["rise_in"]
        if type(rn) is not int or type(rs) is not int or rn <= 0 or rs < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "slope_ok": rn >= rs * 12}
    if wf == "mfg-ada-assembly-seating-als":
        st = f["seats_n"]
        if type(st) is not int or st <= 0: return _fail_rec(wf)
        wc = 1 if st <= 25 else (2 if st <= 50 else (4 if st <= 100 else 4 + ((st - 100) + 49) // 50))
        return {"task_id": wf, "status": "valid", "wheelchair_qty": wc, "als_min": max(2, (st + 24) // 25)}
    if wf == "mfg-zoning-far-setback-coverage":
        gf, lt = f["gfa_sqft"], f["lot_sqft"]
        if type(gf) is not int or type(lt) is not int or gf <= 0 or lt <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "far_x100": (gf * 100) // lt}
    if wf == "mfg-wwr-skylight-daylight-ratio":
        wi, wa = f["win_sqft"], f["wall_sqft"]
        if type(wi) is not int or type(wa) is not int or wi < 0 or wa <= 0 or wi > wa: return _fail_rec(wf)
        pct = (wi * 100) // wa
        return {"task_id": wf, "status": "valid", "wwr_pct": pct, "iecc_pass": pct <= 40}
    if wf == "mfg-spec-to-drawing-tag-sync":
        st, dt = _tok_pipe(f["spec_tags"]), _tok_pipe(f["dwg_tags"])
        if not st or not dt: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "orphan_dwg_tags": len(set(dt) - set(st))}
    if wf == "mfg-asce7-seismic-elf-base-shear":
        wt, cs = f["weight_k"], f["cs_milli"]
        if type(wt) is not int or type(cs) is not int or wt <= 0 or cs <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "base_shear_k": (wt * cs) // 1000}
    if wf == "mfg-aci318-rc-beam-flexure-mn":
        mn, mu = f["mn_kipft"], f["mu_kipft"]
        if type(mn) is not int or type(mu) is not int or mn <= 0 or mu < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "flexure_ok": mn >= mu}
    if wf == "mfg-aci318-rebar-dev-length-ld":
        bn, ep = f["bar_num"], f["epoxy"]
        if type(bn) is not int or bn <= 0 or type(ep) is not bool: return _fail_rec(wf)
        base = bn * 5
        return {"task_id": wf, "status": "valid", "ld_in": (base * 15) // 10 if ep else base}
    if wf == "mfg-aisc360-steel-column-pn":
        cid, pn, pu = f["col_id"], f["phi_pn_k"], f["pu_k"]
        if not _str_ok(cid) or type(pn) is not int or type(pu) is not int or pn <= 0 or pu < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "col_id": cid.strip(), "col_ok": pn >= pu, "util_pct": (pu * 100) // pn}
    if wf == "mfg-aisc360-beam-ltb-moment-mn":
        bid, lb, lp = f["beam_id"], f["lb_ft"], f["lp_ft"]
        if not _str_ok(bid) or type(lb) is not int or type(lp) is not int or lb <= 0 or lp <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "beam_id": bid.strip(), "compact_zone": lb <= lp}
    if wf == "mfg-aisc360-h1-biaxial-interact":
        pr, mr = f["p_ratio"], f["m_ratio"]
        if type(pr) is not int or type(mr) is not int or pr < 0 or mr < 0: return _fail_rec(wf)
        u = pr + (mr * 8) // 9 if pr >= 20 else pr // 2 + mr
        return {"task_id": wf, "status": "valid", "unity_pct": u, "h1_ok": u <= 100}
    if wf == "mfg-aisc-dg1-baseplate-anchor":
        br, lm = f["bearing_psi"], f["limit_psi"]
        if type(br) is not int or type(lm) is not int or br < 0 or lm <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "bearing_ok": br <= lm}
    if wf == "mfg-aisc-eccentric-bolt-ic-calc":
        bk, dk = f["bolt_k"], f["demand_k"]
        if type(bk) is not int or type(dk) is not int or bk <= 0 or dk < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ic_ok": bk >= dk}
    if wf == "mfg-clt-glulam-shear-analogy":
        sp, df = f["span_in"], f["defl_x100"]
        if type(sp) is not int or type(df) is not int or sp <= 0 or df < 0: return _fail_rec(wf)
        lim = (sp * 100) // 360
        return {"task_id": wf, "status": "valid", "l360_ok": df <= lim, "lim_x100": lim}
    if wf == "mfg-aisc-dg11-floor-vibration":
        fn, ac = f["fn_hz_x10"], f["accel_x100"]
        if type(fn) is not int or type(ac) is not int or fn <= 0 or ac < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dg11_ok": ac <= 50}
    kl, lm = f["kl_r"], f["limit_r"]
    if type(kl) is not int or type(lm) is not int or kl <= 0 or lm <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "slender_ok": kl <= lm}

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
        if s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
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
