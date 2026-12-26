#!/usr/bin/env python3
"""Independent clean-room verifier for n90-general-ops-06 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_INDEX: dict[str, str] = {
    "Analyze control or survey data to ensure adherence to project specifications or land survey standards": "onet-16299-analyze-control-survey-data-adherence",
    "Assess the quality of control data to determine the need for additional survey data for engineering, construction": "onet-16300-assess-quality-control-data-need",
    "Determine orientation of tracts of land": "onet-16301-orientation-tracts-land-position-boundaries",
    "Create electrical single-line diagrams, panel schedules, or connection diagrams for solar electric systems": "onet-16572-create-electrical-single-diagrams-panel",
    "Prepare graphic representations or drawings of proposed plans or designs": "onet-18470-prepare-graphic-representations-drawings-proposed",
    "Prepare site plans, specifications, or cost estimates for land development": "onet-20370-prepare-site-plans-specifications-cost",
    "Analyze data on conditions such as site location, drainage": "onet-20371-analyze-data-conditions-site-location",
    "Prepare conceptual drawings, graphics": "onet-20381-prepare-conceptual-drawings-graphics-visual",
    "Prepare scale drawings or architectural designs, using computer-aided design or other tools": "onet-20479-prepare-scale-drawings-architectural-designs",
    "Create three-dimensional or interactive representations of designs, using computer-assisted design software": "onet-20488-create-three-dimensional-interactive-representati",
    "Produce three-dimensional models, using computer-aided design (CAD) software": "onet-20964-produce-three-dimensional-models-computer",
    "Produce drawings, using computer-assisted drafting systems (CAD) or drafting machines, or by hand": "onet-21917-produce-drawings-computer-assisted-drafting",
    "Draft plans and detailed drawings for structures, installations, and construction projects": "onet-21918-draft-plans-detailed-drawings-structures",
    "Analyze building codes, by-laws, space and site requirements": "onet-21920-analyze-building-codes-laws-space",
    "Determine procedures and instructions to be followed": "onet-21929-instructions-followed-according-design-specificat",
    "Determine quality, cost, strength, and quantity of required materials, and enter figures on materials lists": "onet-21933-quality-cost-strength-quantity-required",
    "Create freehand drawings and lettering to accompany drawings": "onet-21935-create-freehand-drawings-lettering-accompany",
    "Draft working drawings, wiring diagrams, wiring connection specifications": "onet-21945-draft-working-drawings-wiring-diagrams",
    "Assemble documentation packages and produce drawing sets to be checked by an engineer or an architect": "onet-21946-assemble-documentation-packages-produce-drawing",
    "Determine the order of work and the method of presentation, such as orthographic or isometric drawing": "onet-21964-order-method-presentation-orthographic-isometric",
}

SPEC_COLS: dict[str, tuple[str, ...]] = {
    "onet-16299-analyze-control-survey-data-adherence": ('closures_mm', 'max_mm'),
    "onet-16300-assess-quality-control-data-need": ('point_count', 'min_points', 'gaps'),
    "onet-16301-orientation-tracts-land-position-boundaries": ('azimuth_deg',),
    "onet-16572-create-electrical-single-diagrams-panel": ('string_watts', 'inverter_w'),
    "onet-18470-prepare-graphic-representations-drawings-proposed": ('sheet_ids',),
    "onet-20370-prepare-site-plans-specifications-cost": ('line_costs_c', 'contingency_pct'),
    "onet-20371-analyze-data-conditions-site-location": ('slope_pcts', 'min_drain_pct'),
    "onet-20381-prepare-conceptual-drawings-graphics-visual": ('views', 'has_scale'),
    "onet-20479-prepare-scale-drawings-architectural-designs": ('scale_denom', 'sheet_mm'),
    "onet-20488-create-three-dimensional-interactive-representati": ('tri_counts', 'budget_tris'),
    "onet-20964-produce-three-dimensional-models-computer": ('parts_mm', 'max_mm'),
    "onet-21917-produce-drawings-computer-assisted-drafting": ('layers', 'req_layers'),
    "onet-21918-draft-plans-detailed-drawings-structures": ('spans_cm', 'max_span_cm'),
    "onet-21920-analyze-building-codes-laws-space": ('setback_ft', 'min_setback_ft'),
    "onet-21929-instructions-followed-according-design-specificat": ('steps',),
    "onet-21933-quality-cost-strength-quantity-required": ('unit_qtys', 'unit_costs_c'),
    "onet-21935-create-freehand-drawings-lettering-accompany": ('callouts', 'min_callouts'),
    "onet-21945-draft-working-drawings-wiring-diagrams": ('circuits', 'max_circuits'),
    "onet-21946-assemble-documentation-packages-produce-drawing": ('docs_ready', 'docs_req'),
    "onet-21964-order-method-presentation-orthographic-isometric": ('method', 'view_count'),
}


def str_clean(x: Any) -> bool:
    return type(x) is str and len(x.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in x)


def tok_list(x: Any) -> list[str] | None:
    if not str_clean(x):
        return None
    ps = [p.strip() for p in x.split("|")]
    return ps if all(ps) else None


def uint_list(x: Any) -> list[int] | None:
    ps = tok_list(x)
    if ps is None:
        return None
    out: list[int] = []
    for p in ps:
        if not re.fullmatch(r"[0-9]+", p):
            return None
        out.append(int(p))
    return out


def bad_out(slug: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": err}


def need_out(slug: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(ks)}


def c_survey(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cs, mx = uint_list(d["closures_mm"]), d["max_mm"]
    if cs is None or type(mx) is not int or mx <= 0:
        return bad_out(s)
    ov = len([c for c in cs if c > mx])
    return {"task_id": s, "status": "valid", "out_of_spec": ov, "pass": ov == 0}


def c_qc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    pc, mp, gp = d["point_count"], d["min_points"], d["gaps"]
    if type(pc) is not int or type(mp) is not int or type(gp) is not int or pc < 0 or mp <= 0 or gp < 0:
        return bad_out(s)
    return {"task_id": s, "status": "valid", "resurvey_needed": (pc < mp or gp > 0)}


def c_orient(s: str, d: dict[str, Any]) -> dict[str, Any]:
    az = d["azimuth_deg"]
    if type(az) is not int or az < 0 or az >= 360:
        return bad_out(s)
    q = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    return {"task_id": s, "status": "valid", "quadrant": q[((az + 22) % 360) // 45]}


def c_solar(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sw, iw = uint_list(d["string_watts"]), d["inverter_w"]
    if sw is None or type(iw) is not int or iw <= 0:
        return bad_out(s)
    tot = sum(sw)
    return {"task_id": s, "status": "valid", "array_watts": tot, "within_cap": tot <= iw}


def c_sheets(s: str, d: dict[str, Any]) -> dict[str, Any]:
    si = tok_list(d["sheet_ids"])
    if si is None:
        return bad_out(s)
    u = len(set(si))
    return {"task_id": s, "status": "valid", "sheet_count": u, "dups": len(si) - u}


def c_site(s: str, d: dict[str, Any]) -> dict[str, Any]:
    lc, cp = uint_list(d["line_costs_c"]), d["contingency_pct"]
    if lc is None or type(cp) is not int or cp < 0 or cp > 100:
        return bad_out(s)
    sub = sum(lc)
    return {"task_id": s, "status": "valid", "subtotal_c": sub, "total_c": sub + (sub * cp) // 100}


def c_drain(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sp, md = uint_list(d["slope_pcts"]), d["min_drain_pct"]
    if sp is None or type(md) is not int or md <= 0:
        return bad_out(s)
    fl = len([x for x in sp if x < md])
    return {"task_id": s, "status": "valid", "flat_zones": fl, "drains_ok": fl == 0}


def c_concept(s: str, d: dict[str, Any]) -> dict[str, Any]:
    vw, hs = tok_list(d["views"]), d["has_scale"]
    if vw is None or type(hs) is not bool:
        return bad_out(s)
    return {"task_id": s, "status": "valid", "view_count": len(set(vw)), "ready": hs}


def c_scale(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sd, sm = d["scale_denom"], d["sheet_mm"]
    if type(sd) is not int or type(sm) is not int or sd <= 0 or sm <= 0:
        return bad_out(s)
    return {"task_id": s, "status": "valid", "real_mm": sm * sd}


def c_3d(s: str, d: dict[str, Any]) -> dict[str, Any]:
    tc, bt = uint_list(d["tri_counts"]), d["budget_tris"]
    if tc is None or type(bt) is not int or bt <= 0:
        return bad_out(s)
    tot = sum(tc)
    return {"task_id": s, "status": "valid", "total_tris": tot, "in_budget": tot <= bt}


def c_cad(s: str, d: dict[str, Any]) -> dict[str, Any]:
    pm, mx = uint_list(d["parts_mm"]), d["max_mm"]
    if pm is None or type(mx) is not int or mx <= 0:
        return bad_out(s)
    m = max(pm)
    return {"task_id": s, "status": "valid", "max_part_mm": m, "fits": m <= mx}


def c_draft(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ly, rl = tok_list(d["layers"]), tok_list(d["req_layers"])
    if ly is None or rl is None:
        return bad_out(s)
    m = sorted(set(rl).difference(ly))
    return {"task_id": s, "status": "valid", "missing_layers": m, "complete": len(m) == 0}


def c_struct(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sp, ms = uint_list(d["spans_cm"]), d["max_span_cm"]
    if sp is None or type(ms) is not int or ms <= 0:
        return bad_out(s)
    m = max(sp)
    return {"task_id": s, "status": "valid", "longest_cm": m, "within_limit": m <= ms}


def c_code(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sb, ms = d["setback_ft"], d["min_setback_ft"]
    if type(sb) is not int or type(ms) is not int or sb < 0 or ms <= 0:
        return bad_out(s)
    return {"task_id": s, "status": "valid", "compliant": sb >= ms, "shortfall_ft": max(0, ms - sb)}


def c_proc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    st = tok_list(d["steps"])
    if st is None:
        return bad_out(s)
    return {"task_id": s, "status": "valid", "step_count": len(st), "unique_steps": len(set(st))}


def c_mat(s: str, d: dict[str, Any]) -> dict[str, Any]:
    uq, uc = uint_list(d["unit_qtys"]), uint_list(d["unit_costs_c"])
    if uq is None or uc is None or len(uq) != len(uc):
        return bad_out(s)
    return {"task_id": s, "status": "valid", "total_cost_c": sum(x * y for x, y in zip(uq, uc)), "items": len(uq)}


def c_letter(s: str, d: dict[str, Any]) -> dict[str, Any]:
    co, mc = tok_list(d["callouts"]), d["min_callouts"]
    if co is None or type(mc) is not int or mc <= 0:
        return bad_out(s)
    u = len(set(co))
    return {"task_id": s, "status": "valid", "callout_count": u, "meets_min": u >= mc}


def c_wire(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ci, mc = tok_list(d["circuits"]), d["max_circuits"]
    if ci is None or type(mc) is not int or mc <= 0:
        return bad_out(s)
    return {"task_id": s, "status": "valid", "circuit_count": len(ci), "within_cap": len(ci) <= mc}


def c_pkg(s: str, d: dict[str, Any]) -> dict[str, Any]:
    dr, dq = tok_list(d["docs_ready"]), tok_list(d["docs_req"])
    if dr is None or dq is None:
        return bad_out(s)
    m = sorted(set(dq).difference(dr))
    return {"task_id": s, "status": "valid", "missing_docs": m, "complete": len(m) == 0}


def c_method(s: str, d: dict[str, Any]) -> dict[str, Any]:
    mt, vc = d["method"], d["view_count"]
    if mt not in ("ortho", "iso", "section") or type(vc) is not int or vc <= 0:
        return bad_out(s)
    return {"task_id": s, "status": "valid", "method": mt, "views": vc}


CHK_TBL = {
    "onet-16299-analyze-control-survey-data-adherence": c_survey,
    "onet-16300-assess-quality-control-data-need": c_qc,
    "onet-16301-orientation-tracts-land-position-boundaries": c_orient,
    "onet-16572-create-electrical-single-diagrams-panel": c_solar,
    "onet-18470-prepare-graphic-representations-drawings-proposed": c_sheets,
    "onet-20370-prepare-site-plans-specifications-cost": c_site,
    "onet-20371-analyze-data-conditions-site-location": c_drain,
    "onet-20381-prepare-conceptual-drawings-graphics-visual": c_concept,
    "onet-20479-prepare-scale-drawings-architectural-designs": c_scale,
    "onet-20488-create-three-dimensional-interactive-representati": c_3d,
    "onet-20964-produce-three-dimensional-models-computer": c_cad,
    "onet-21917-produce-drawings-computer-assisted-drafting": c_draft,
    "onet-21918-draft-plans-detailed-drawings-structures": c_struct,
    "onet-21920-analyze-building-codes-laws-space": c_code,
    "onet-21929-instructions-followed-according-design-specificat": c_proc,
    "onet-21933-quality-cost-strength-quantity-required": c_mat,
    "onet-21935-create-freehand-drawings-lettering-accompany": c_letter,
    "onet-21945-draft-working-drawings-wiring-diagrams": c_wire,
    "onet-21946-assemble-documentation-packages-produce-drawing": c_pkg,
    "onet-21964-order-method-presentation-orthographic-isometric": c_method,
}


def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHK_TBL:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return bad_out(slug, "bad_shape")
    allowed = set(SPEC_COLS[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return bad_out(slug, "bad_input")
    absent = [key for key in SPEC_COLS[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return need_out(slug, absent)
    return CHK_TBL[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if wf is None:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    wf = SUBJECT_INDEX.get(s[len(pfx):].strip())
                    break
        elif s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif re.fullmatch(r"-?[0-9]+", rv):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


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
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in SPEC_COLS:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None:
            return ["FIX: memo Subject line does not match any workflow row in SKILL.md."]
        if slug != wf_exp:
            return [f"FIX: workflow must match the memo Subject row ({wf_exp})."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        if wf_exp is not None:
            for k in bullets:
                if k not in fields:
                    return [f"FIX: include explicit input bullet key {k}."]
            allowed = set(SPEC_COLS[slug])
            for k in fields:
                if k not in allowed:
                    return [f"FIX: omit unknown key {k} not in the workflow schema."]
                if k not in bullets:
                    pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
                    return [f"FIX: DELETE unrequested key \"{k}\" (not a bullet in the memo). Emit ONLY these keys: [{pkeys}]."]
            for k in bullets:
                if type(fields[k]) is not type(bullets[k]) or fields[k] != bullets[k]:
                    if type(bullets[k]) is str and type(fields[k]) is not str:
                        return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                    if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                        return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                    return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: memo Subject line does not match any workflow row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        if wf_exp is not None and not _eq_strict(obj, compute_expected({"workflow": wf_exp, "fields": bullets})):
            pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
            exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY these exact key(s) with exact JSON types: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy quoted text as ONE string keeping '|' (never [...]), unquoted digits as bare numbers, true/false as booleans."]
        return []
    return ["FIX: output exactly {\"workflow\":\"<slug>\",\"fields\":{...}}."]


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
