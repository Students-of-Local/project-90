#!/usr/bin/env python3
"""Deterministic renderer for n90-general-ops-06 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

WF_COLS: dict[str, tuple[str, ...]] = {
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


def _ok_txt(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _plist(v: Any) -> list[str] | None:
    if not _ok_txt(v):
        return None
    ps = [x.strip() for x in v.split("|")]
    return ps if all(ps) else None


def _pints(v: Any) -> list[int] | None:
    ps = _plist(v)
    if ps is None:
        return None
    res: list[int] = []
    for p in ps:
        if re.fullmatch(r"[0-9]+", p) is None:
            return None
        res.append(int(p))
    return res


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _miss(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}


def _r_survey(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, mx = _pints(f["closures_mm"]), f["max_mm"]
    if cs is None or type(mx) is not int or mx <= 0:
        return _inv(wf)
    over = sum(1 for c in cs if c > mx)
    return {"task_id": wf, "status": "valid", "out_of_spec": over, "pass": over == 0}


def _r_qc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pc, mp, gp = f["point_count"], f["min_points"], f["gaps"]
    if type(pc) is not int or type(mp) is not int or type(gp) is not int or pc < 0 or mp <= 0 or gp < 0:
        return _inv(wf)
    need = pc < mp or gp > 0
    return {"task_id": wf, "status": "valid", "resurvey_needed": need}


def _r_orient(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    az = f["azimuth_deg"]
    if type(az) is not int or not (0 <= az < 360):
        return _inv(wf)
    dirs = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    idx = ((az + 22) % 360) // 45
    return {"task_id": wf, "status": "valid", "quadrant": dirs[idx]}


def _r_solar(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sw, iw = _pints(f["string_watts"]), f["inverter_w"]
    if sw is None or type(iw) is not int or iw <= 0:
        return _inv(wf)
    tot = sum(sw)
    return {"task_id": wf, "status": "valid", "array_watts": tot, "within_cap": tot <= iw}


def _r_sheets(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    si = _plist(f["sheet_ids"])
    if si is None:
        return _inv(wf)
    uniq = sorted(set(si))
    return {"task_id": wf, "status": "valid", "sheet_count": len(uniq), "dups": len(si) - len(uniq)}


def _r_site(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lc, cp = _pints(f["line_costs_c"]), f["contingency_pct"]
    if lc is None or type(cp) is not int or cp < 0 or cp > 100:
        return _inv(wf)
    sub = sum(lc)
    return {"task_id": wf, "status": "valid", "subtotal_c": sub, "total_c": sub + (sub * cp) // 100}


def _r_drain(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, md = _pints(f["slope_pcts"]), f["min_drain_pct"]
    if sp is None or type(md) is not int or md <= 0:
        return _inv(wf)
    low = sum(1 for s in sp if s < md)
    return {"task_id": wf, "status": "valid", "flat_zones": low, "drains_ok": low == 0}


def _r_concept(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vw, hs = _plist(f["views"]), f["has_scale"]
    if vw is None or type(hs) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "view_count": len(set(vw)), "ready": hs}


def _r_scale(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sd, sm = f["scale_denom"], f["sheet_mm"]
    if type(sd) is not int or type(sm) is not int or sd <= 0 or sm <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "real_mm": sd * sm}


def _r_3d(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tc, bt = _pints(f["tri_counts"]), f["budget_tris"]
    if tc is None or type(bt) is not int or bt <= 0:
        return _inv(wf)
    tot = sum(tc)
    return {"task_id": wf, "status": "valid", "total_tris": tot, "in_budget": tot <= bt}


def _r_cad(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pm, mx = _pints(f["parts_mm"]), f["max_mm"]
    if pm is None or type(mx) is not int or mx <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "max_part_mm": max(pm), "fits": max(pm) <= mx}


def _r_draft(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ly, rl = _plist(f["layers"]), _plist(f["req_layers"])
    if ly is None or rl is None:
        return _inv(wf)
    miss = sorted(set(rl) - set(ly))
    return {"task_id": wf, "status": "valid", "missing_layers": miss, "complete": not miss}


def _r_struct(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, ms = _pints(f["spans_cm"]), f["max_span_cm"]
    if sp is None or type(ms) is not int or ms <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "longest_cm": max(sp), "within_limit": max(sp) <= ms}


def _r_code(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sb, ms = f["setback_ft"], f["min_setback_ft"]
    if type(sb) is not int or type(ms) is not int or sb < 0 or ms <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "compliant": sb >= ms, "shortfall_ft": max(0, ms - sb)}


def _r_proc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st = _plist(f["steps"])
    if st is None:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "step_count": len(st), "unique_steps": len(set(st))}


def _r_mat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uq, uc = _pints(f["unit_qtys"]), _pints(f["unit_costs_c"])
    if uq is None or uc is None or len(uq) != len(uc):
        return _inv(wf)
    tot = sum(a * b for a, b in zip(uq, uc))
    return {"task_id": wf, "status": "valid", "total_cost_c": tot, "items": len(uq)}


def _r_letter(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    co, mc = _plist(f["callouts"]), f["min_callouts"]
    if co is None or type(mc) is not int or mc <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "callout_count": len(set(co)), "meets_min": len(set(co)) >= mc}


def _r_wire(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ci, mc = _plist(f["circuits"]), f["max_circuits"]
    if ci is None or type(mc) is not int or mc <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "circuit_count": len(ci), "within_cap": len(ci) <= mc}


def _r_pkg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dr, dq = _plist(f["docs_ready"]), _plist(f["docs_req"])
    if dr is None or dq is None:
        return _inv(wf)
    miss = sorted(set(dq) - set(dr))
    return {"task_id": wf, "status": "valid", "missing_docs": miss, "complete": not miss}


def _r_method(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, vc = f["method"], f["view_count"]
    if mt not in ("ortho", "iso", "section") or type(vc) is not int or vc <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "method": mt, "views": vc}


HANDLERS = {
    "onet-16299-analyze-control-survey-data-adherence": _r_survey,
    "onet-16300-assess-quality-control-data-need": _r_qc,
    "onet-16301-orientation-tracts-land-position-boundaries": _r_orient,
    "onet-16572-create-electrical-single-diagrams-panel": _r_solar,
    "onet-18470-prepare-graphic-representations-drawings-proposed": _r_sheets,
    "onet-20370-prepare-site-plans-specifications-cost": _r_site,
    "onet-20371-analyze-data-conditions-site-location": _r_drain,
    "onet-20381-prepare-conceptual-drawings-graphics-visual": _r_concept,
    "onet-20479-prepare-scale-drawings-architectural-designs": _r_scale,
    "onet-20488-create-three-dimensional-interactive-representati": _r_3d,
    "onet-20964-produce-three-dimensional-models-computer": _r_cad,
    "onet-21917-produce-drawings-computer-assisted-drafting": _r_draft,
    "onet-21918-draft-plans-detailed-drawings-structures": _r_struct,
    "onet-21920-analyze-building-codes-laws-space": _r_code,
    "onet-21929-instructions-followed-according-design-specificat": _r_proc,
    "onet-21933-quality-cost-strength-quantity-required": _r_mat,
    "onet-21935-create-freehand-drawings-lettering-accompany": _r_letter,
    "onet-21945-draft-working-drawings-wiring-diagrams": _r_wire,
    "onet-21946-assemble-documentation-packages-produce-drawing": _r_pkg,
    "onet-21964-order-method-presentation-orthographic-isometric": _r_method,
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
    allowed = set(WF_COLS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_COLS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _miss(wf, missing)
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
