#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-prop-gov-05 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

_ID_PAT = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
_NUM_PAT = re.compile(r"^[0-9]+$")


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


def _r_garden(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, mh = _rows(f["plots"], 3), f["min_hrs"]
    if rs is None or not _nn(mh) or any(r[1].lower() not in ("paid", "due") or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    dl = sorted(r[0] for r in rs if r[1].lower() == "due" or int(r[2]) < mh)
    return {"delinquent_ids": dl, "plot_count": len(rs), "status": "valid", "task_id": wf}


def _r_probono(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["logs"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    tot = sum(int(r[1]) * int(r[2]) for r in rs)
    return {"log_count": len(rs), "status": "valid", "task_id": wf, "total_inkind_usd": tot}


def _r_camp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["campers"], 3)
    if rs is None or any(r[1].lower() not in ("ok", "missing") or r[2].lower() not in ("deep", "shallow") for r in rs):
        return _inv(wf)
    ms = sorted(r[0] for r in rs if r[1].lower() == "missing")
    dp = sum(1 for r in rs if r[2].lower() == "deep")
    return {"camper_count": len(rs), "deep_count": dp, "missing_med_ids": ms, "status": "valid", "task_id": wf}


def _r_thrift(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["batches"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    tot = sum(int(r[1]) + int(r[2]) for r in rs)
    return {"batch_count": len(rs), "status": "valid", "task_id": wf, "total_cents": tot}


def _r_clt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    base, appr, pct = f["base_usd"], f["appr_usd"], f["share_pct"]
    if not _pos(base) or not _nn(appr) or not _nn(pct) or pct > 100:
        return _inv(wf)
    return {"max_resale_usd": base + (appr * pct) // 100, "status": "valid", "task_id": wf}


def _r_cowork(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["members"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    return {"member_count": len(rs), "status": "valid", "task_id": wf, "total_usd": sum(int(r[1]) + int(r[2]) for r in rs)}


def _r_union_dues(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    co, ro = _ids(f["checkoff"]), _ids(f["roster"])
    if co is None or ro is None:
        return _inv(wf)
    cs, rs = set(co), set(ro)
    return {"matched": cs == rs, "missing": sorted(rs - cs), "status": "valid", "task_id": wf, "unmatched": sorted(cs - rs)}


def _r_grievance(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fd, s1, s2 = f["filing_day"], f["step1_days"], f["step2_days"]
    if not _nn(fd) or not _pos(s1) or not _pos(s2):
        return _inv(wf)
    return {"status": "valid", "step1_due": fd + s1, "step2_due": fd + s1 + s2, "task_id": wf}


def _r_proxy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, mx = _rows(f["ballots"], 2), f["max_proxy"]
    if rs is None or not _nn(mx) or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    cp = sorted(r[0] for r in rs if int(r[1]) > mx)
    return {"ballot_count": len(rs), "capped_ids": cp, "status": "valid", "task_id": wf}


def _r_chamber(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["members"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    sh = sorted(r[0] for r in rs if int(r[1]) < int(r[2]))
    return {"member_count": len(rs), "short_ids": sh, "status": "valid", "task_id": wf}


def _r_theater(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["seats"], 2)
    if rs is None:
        return _inv(wf)
    seen: set[str] = set()
    col: set[str] = set()
    for _, st in rs:
        su = st.upper()
        if su in seen:
            col.add(su)
        seen.add(su)
    return {"collision_seats": sorted(col), "seat_count": len(rs), "status": "valid", "task_id": wf}


def _r_festival(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, mx = _rows(f["booths"], 2), f["max_amps"]
    if rs is None or not _pos(mx) or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    ov = sorted(r[0] for r in rs if int(r[1]) > mx)
    return {"booth_count": len(rs), "overload_ids": ov, "status": "valid", "task_id": wf}


def _r_scholar(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["scores"], 2)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    vals = [(r[0], int(r[1])) for r in rs]
    top = sorted(vals, key=lambda kv: (-kv[1], kv[0]))[0][0]
    mn = sum(v for _, v in vals) // len(vals)
    return {"applicant_count": len(rs), "mean_score": mn, "status": "valid", "task_id": wf, "top_id": top}


def _r_scout(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["scouts"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    el = sorted(r[0] for r in rs if int(r[1]) >= 21 and int(r[2]) >= 20)
    return {"eligible_ids": el, "scout_count": len(rs), "status": "valid", "task_id": wf}


def _r_c3c4(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tot, pct = f["total_cents"], f["c3_pct"]
    if not _nn(tot) or not _nn(pct) or pct > 100:
        return _inv(wf)
    c3 = (tot * pct) // 100
    return {"c3_cents": c3, "c4_cents": tot - c3, "status": "valid", "task_id": wf}


def _r_found(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["funds"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    fee = sum((int(r[1]) * int(r[2])) // 10000 for r in rs)
    return {"fee_cents": fee, "fund_count": len(rs), "status": "valid", "task_id": wf}


def _r_voter(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["voters"], 3)
    if rs is None:
        return _inv(wf)
    mm = sorted(r[0] for r in rs if r[1].lower() != r[2].lower())
    return {"mismatch_ids": mm, "status": "valid", "task_id": wf, "voter_count": len(rs)}


def _r_zoning(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fl, lt, mx = f["floor_sqft"], f["lot_sqft"], f["max_far_pct"]
    if not _nn(fl) or not _pos(lt) or not _pos(mx):
        return _inv(wf)
    fp = (fl * 100) // lt
    return {"compliant": fp <= mx, "far_pct": fp, "status": "valid", "task_id": wf}


def _r_escheat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, dm = _rows(f["checks"], 2), f["dormancy_months"]
    if rs is None or not _pos(dm) or any(not _NUM_PAT.fullmatch(r[1]) for r in rs):
        return _inv(wf)
    es = sorted(r[0] for r in rs if int(r[1]) >= dm)
    return {"check_count": len(rs), "escheat_ids": es, "status": "valid", "task_id": wf}


def _r_vital(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["orders"], 3)
    if rs is None or any(not _NUM_PAT.fullmatch(r[1]) or not _NUM_PAT.fullmatch(r[2]) for r in rs):
        return _inv(wf)
    return {"order_count": len(rs), "status": "valid", "task_id": wf, "total_cents": sum(int(r[1]) * int(r[2]) for r in rs)}


SPECS: dict[str, tuple[tuple[str, ...], Any]] = {
    "gov-np-community-garden-plot-log": (("min_hrs", "plots"), _r_garden),
    "gov-np-probono-inkind-gaap-val": (("logs",), _r_probono),
    "gov-np-summer-camp-med-swim-qa": (("campers",), _r_camp),
    "gov-np-thrift-store-pos-batch": (("batches",), _r_thrift),
    "gov-np-clt-resale-equity-cap": (("appr_usd", "base_usd", "share_pct"), _r_clt),
    "gov-np-cowork-desk-member-tie": (("members",), _r_cowork),
    "gov-np-union-dues-checkoff-tie": (("checkoff", "roster"), _r_union_dues),
    "gov-np-union-grievance-step-ics": (("filing_day", "step1_days", "step2_days"), _r_grievance),
    "gov-np-club-election-proxy-cap": (("ballots", "max_proxy"), _r_proxy),
    "gov-np-chamber-tier-perks-audit": (("members",), _r_chamber),
    "gov-np-community-theater-seats": (("seats",), _r_theater),
    "gov-np-street-festival-booth-map": (("booths", "max_amps"), _r_festival),
    "gov-np-scholarship-blind-zscore": (("scores",), _r_scholar),
    "gov-np-scouting-4h-advancement": (("scouts",), _r_scout),
    "gov-np-c3-c4-cost-share-alloc": (("c3_pct", "total_cents"), _r_c3c4),
    "gov-np-comm-foundation-admin-fee": (("funds",), _r_found),
    "gov-pub-voter-roll-precinct-chk": (("voters",), _r_voter),
    "gov-pub-zoning-far-setback-audit": (("floor_sqft", "lot_sqft", "max_far_pct"), _r_zoning),
    "gov-pub-unclaimed-prop-escheat": (("checks", "dormancy_months"), _r_escheat),
    "gov-pub-vital-records-fee-batch": (("orders",), _r_vital),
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
