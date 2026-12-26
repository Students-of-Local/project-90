#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-general-ops-07 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

_ID_PAT = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
_NUM_PAT = re.compile(r"^[0-9]+$")
_SGN_PAT = re.compile(r"^-?[0-9]+$")


def _inv(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _miss(wf: str, keys: list[str]) -> dict[str, Any]:
    return {"missing": sorted(keys), "status": "needs_more_data", "task_id": wf}


def _ok_str(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in val)


def _rows(val: Any, width: int) -> list[list[str]] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts:
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != width or not _ID_PAT.fullmatch(cols[0]):
            return None
        out.append(cols)
    return out


def _ids(val: Any) -> list[str] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts or any(not _ID_PAT.fullmatch(p) for p in parts):
        return None
    return parts


def _pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _nn(v: Any) -> bool:
    return type(v) is int and v >= 0


def _r_blue(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["sheets"], 2)
    if rs is None or any(r[1].lower() not in ("ok", "missing") for r in rs):
        return _inv(wf)
    return {"missing_ids": sorted(r[0] for r in rs if r[1].lower() == "missing"), "sheet_count": len(rs), "status": "valid", "task_id": wf}


def _r_draw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, tol = _rows(f["dims"], 3), f["tol"]
    if rs is None or not _nn(tol) or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    bad = sorted(r[0] for r in rs if abs(int(r[2]) - int(r[1])) > tol)
    return {"dim_count": len(rs), "out_of_tol_ids": bad, "status": "valid", "task_id": wf}


def _r_tech(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["orders"], 3)
    if rs is None:
        return _inv(wf)
    st = sorted(r[0] for r in rs if r[1].lower() != r[2].lower())
    return {"order_count": len(rs), "stale_ids": st, "status": "valid", "task_id": wf}


def _r_econ(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ben, cost = f["benefit_usd"], f["cost_usd"]
    if not _nn(ben) or not _nn(cost):
        return _inv(wf)
    return {"net_usd": ben - cost, "status": "valid", "task_id": wf, "viable": ben > cost}


def _r_prop(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["items"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    return {"item_count": len(rs), "status": "valid", "task_id": wf, "total_labor_usd": sum(int(r[1]) * int(r[2]) for r in rs)}


def _r_mat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["materials"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or r[2].lower() not in ("pass", "fail") for r in rs):
        return _inv(wf)
    ap = sorted(r[0] for r in rs if r[2].lower() == "pass")
    return {"approved_ids": ap, "material_count": len(rs), "status": "valid", "task_id": wf}


def _r_muni(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["projects"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    ov = sorted(r[0] for r in rs if int(r[1]) > int(r[2]))
    return {"over_budget_ids": ov, "project_count": len(rs), "status": "valid", "task_id": wf}


def _r_permits(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["apps"], 2)
    if rs is None or any(r[1].lower() not in ("approve", "deny", "modify") for r in rs):
        return _inv(wf)
    return {"app_count": len(rs), "approved_count": sum(1 for r in rs if r[1].lower() == "approve"), "denied_count": sum(1 for r in rs if r[1].lower() == "deny"), "status": "valid", "task_id": wf}


def _r_soil(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, mx = _rows(f["samples"], 2), f["max_ppm"]
    if rs is None or not _nn(mx) or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    ex = sorted(r[0] for r in rs if int(r[1]) > mx)
    return {"exceed_ids": ex, "sample_count": len(rs), "status": "valid", "task_id": wf}


def _r_hydro(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["stations"], 2)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    return {"min_depth_cm": min(int(r[1]) for r in rs), "station_count": len(rs), "status": "valid", "task_id": wf}


def _r_merge(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, pr = _ids(f["required_cols"]), _ids(f["present_cols"])
    if rq is None or pr is None:
        return _inv(wf)
    ms = sorted(set(rq) - set(pr))
    return {"missing_cols": ms, "status": "valid", "task_id": wf, "valid": not ms}


def _r_serial(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["serials"], 2)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    return {"max_serial": max(int(r[1]) for r in rs), "row_count": len(rs), "status": "valid", "task_id": wf}


def _r_curr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["amounts"], 2)
    if rs is None or any(not _SGN_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    return {"amount_count": len(rs), "status": "valid", "task_id": wf, "total_cents": sum(int(r[1]) for r in rs)}


def _r_vlookup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lk, rk = _ids(f["left_keys"]), _ids(f["right_keys"])
    if lk is None or rk is None:
        return _inv(wf)
    orph = sorted(set(lk) - set(rk))
    return {"matched": not orph, "orphan_keys": orph, "status": "valid", "task_id": wf}


def _r_dedupe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["subs"], 2)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    uniq = {r[0] for r in rs}
    return {"dup_count": len(rs) - len(uniq), "status": "valid", "task_id": wf, "unique_count": len(uniq)}


def _r_desk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bk, cap = f["booked"], f["capacity"]
    if not _nn(bk) or not _pos(cap):
        return _inv(wf)
    return {"available": max(0, cap - bk), "overbooked": bk > cap, "status": "valid", "task_id": wf}


def _r_bill(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["subs"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    return {"monthly_usd": sum(int(r[1]) * int(r[2]) for r in rs), "status": "valid", "sub_count": len(rs), "task_id": wf}


def _r_ceu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, mh = _rows(f["attendees"], 2), f["min_hrs"]
    if rs is None or not _nn(mh) or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    el = sorted(r[0] for r in rs if int(r[1]) >= mh)
    return {"attendee_count": len(rs), "eligible_ids": el, "status": "valid", "task_id": wf}


def _r_name(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["names"], 2)
    if rs is None or any(r[1].lower() not in ("ok", "missing_last") for r in rs):
        return _inv(wf)
    bd = sorted(r[0] for r in rs if r[1].lower() != "ok")
    return {"bad_ids": bd, "name_count": len(rs), "status": "valid", "task_id": wf}


def _r_usps(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["addrs"], 2)
    if rs is None or any(r[1].lower() not in ("std", "raw") for r in rs):
        return _inv(wf)
    ns = sorted(r[0] for r in rs if r[1].lower() != "std")
    return {"addr_count": len(rs), "nonstd_ids": ns, "status": "valid", "task_id": wf}


SPECS: dict[str, tuple[tuple[str, ...], Any]] = {
    "onet-21978-read-blueprints-wiring-diagrams-schematic": (("sheets",), _r_blue),
    "onet-22028-create-interpret-engineering-drawings-schematic": (("dims", "tol"), _r_draw),
    "onet-22099-read-blueprints-schematics-diagrams-technical": (("orders",), _r_tech),
    "onet-9005-evaluate-technical-specifications-economic-factors": (("benefit_usd", "cost_usd"), _r_econ),
    "onet-9007-perform-managerial-functions-preparing-proposals": (("items",), _r_prop),
    "onet-9010-review-new-product-plans-make": (("materials",), _r_mat),
    "onet-9113-evaluate-data-provide-recommendations-regarding": (("projects",), _r_muni),
    "onet-9118-review-applications-site-plans-permits": (("apps",), _r_permits),
    "onet-9119-evaluate-research-data-terms-its": (("max_ppm", "samples"), _r_soil),
    "onet-9122-compile-evaluate-hydrologic-prepare-navigational": (("stations",), _r_hydro),
    "mail-merge-csv-qa": (("present_cols", "required_cols"), _r_merge),
    "excel-date-serial-fix": (("serials",), _r_serial),
    "csv-currency-symbol-norm": (("amounts",), _r_curr),
    "spreadsheet-vlookup-audit": (("left_keys", "right_keys"), _r_vlookup),
    "form-response-dedupe": (("subs",), _r_dedupe),
    "office-hotdesk-booking": (("booked", "capacity"), _r_desk),
    "recurring-billing-calendar": (("subs",), _r_bill),
    "sign-in-sheet-tally": (("attendees", "min_hrs"), _r_ceu),
    "name-split-normalize": (("names",), _r_name),
    "usps-address-standardize": (("addrs",), _r_usps),
}


def render_output(payload: dict[str, Any]) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        return _inv("unknown", "bad_shape")
    wf, f = payload.get("workflow"), payload.get("fields")
    if type(wf) is not str or wf not in SPECS or type(f) is not dict:
        return _inv("unknown", "bad_shape")
    req, fn = SPECS[wf]
    for k in f:
        if k not in req:
            return _inv(wf)
    missing = [k for k in req if k not in f or f[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(wf, f)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    raw = open(args[1], "r", encoding="utf-8").read() if (len(args) >= 2 and args[0] == "--input") else sys.stdin.read()
    raw = raw.strip()
    if not raw:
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
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
