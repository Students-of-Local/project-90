#!/usr/bin/env python3
"""Deterministic domain renderer for n90-prop-gov-04 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "gov-np-ubit-990t-silo-calc": ("gross_cents", "cost_cents"),
    "gov-np-sos-annual-report-log": ("due_days",),
    "gov-np-charitable-raffle-gaming": ("ticket_rev_cents", "prize_cents"),
    "gov-np-upmifa-endowment-spend": ("q_vals", "corpus_cents"),
    "gov-np-state-audit-750k-gate": ("rev_k", "fed_grant_k"),
    "gov-np-quid-pro-quo-75-letter": ("gift_cents", "meal_fmv_cents"),
    "gov-np-stock-gift-mean-price": ("shares", "high_cents", "low_cents"),
    "gov-np-cga-acga-payout-rate-chk": ("principal_cents", "rate_bps"),
    "gov-np-charity-auction-fmv-tie": ("bids", "fmvs"),
    "gov-np-texttogive-utm-deposit": ("logged_codes", "settled_codes"),
    "gov-np-sunday-ministry-rotation": ("role_slots",),
    "gov-np-clergy-housing-sec107-cap": ("designated_c", "receipts_c", "frv_c"),
    "gov-np-clergy-seca-w2-box-check": ("w2_box3_c", "w2_box5_c", "ordained"),
    "gov-np-sunday-school-fire-ratio": ("kids", "teachers", "room_cap"),
    "gov-np-ccli-onelicense-song-log": ("ccli_ids",),
    "gov-np-smallgroup-host-placement": ("signups", "host_caps"),
    "gov-np-cemetery-plot-perpetual": ("plot_sales", "trust_pct"),
    "gov-np-vbs-camper-allergy-tshirt": ("shirt_sizes",),
    "gov-np-shelter-bed-census-tieout": ("checkins", "bans", "beds"),
    "gov-np-tefap-usda-lot-temp-log": ("lot_temps",),
}


def _ok_text(val: Any) -> bool:
    if type(val) is not str or not val.strip():
        return False
    return not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in val)


def _pipe_list(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [p.strip() for p in val.split("|")]
    if any(not p for p in parts):
        return None
    return parts


def _pipe_ints(val: Any) -> list[int] | None:
    parts = _pipe_list(val)
    if parts is None:
        return None
    nums: list[int] = []
    for p in parts:
        if re.fullmatch(r"[0-9]+", p) is None:
            return None
        nums.append(int(p))
    return nums


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}


def _r_ubit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g, c = f["gross_cents"], f["cost_cents"]
    if type(g) is not int or type(c) is not int or g < 0 or c < 0:
        return _inv(wf)
    net = g - c - 100000
    taxable = net if net > 0 else 0
    return {"task_id": wf, "status": "valid", "taxable_cents": taxable, "file_990t": taxable > 0}


def _r_sos(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nums = _pipe_ints(f["due_days"])
    if nums is None:
        return _inv(wf)
    urgent = sum(1 for n in nums if n <= 30)
    return {"task_id": wf, "status": "valid", "urgent_count": urgent, "min_days": min(nums)}


def _r_raffle(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rev, pz = f["ticket_rev_cents"], f["prize_cents"]
    if type(rev) is not int or type(pz) is not int or rev <= 0 or pz < 0 or pz > rev:
        return _inv(wf)
    net = rev - pz
    return {"task_id": wf, "status": "valid", "net_cents": net, "payout_bps": (pz * 10000) // rev}


def _r_upmifa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    qs = _pipe_ints(f["q_vals"])
    corp = f["corpus_cents"]
    if qs is None or type(corp) is not int or corp <= 0:
        return _inv(wf)
    avg = sum(qs) // len(qs)
    draw = (avg * 4) // 100
    return {"task_id": wf, "status": "valid", "draw_cents": draw, "underwater": qs[-1] < corp}


def _r_audit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rk, fg = f["rev_k"], f["fed_grant_k"]
    if type(rk) is not int or type(fg) is not int or rk < 0 or fg < 0:
        return _inv(wf)
    cpa = rk >= 500
    single = fg >= 750
    return {"task_id": wf, "status": "valid", "cpa_audit": cpa, "single_audit": single}


def _r_qpq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g, m = f["gift_cents"], f["meal_fmv_cents"]
    if type(g) is not int or type(m) is not int or g <= 0 or m < 0 or m > g:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "deductible_cents": g - m, "notice_req": g >= 7500}


def _r_stock(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh, hi, lo = f["shares"], f["high_cents"], f["low_cents"]
    if type(sh) is not int or type(hi) is not int or type(lo) is not int or sh <= 0 or lo <= 0 or hi < lo:
        return _inv(wf)
    mean_c = (hi + lo) // 2
    return {"task_id": wf, "status": "valid", "mean_cents": mean_c, "total_cents": mean_c * sh}


def _r_cga(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, rb = f["principal_cents"], f["rate_bps"]
    if type(pr) is not int or type(rb) is not int or pr <= 0 or rb <= 0 or rb > 1500:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "annual_cents": (pr * rb) // 10000}


def _r_auction(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bs, fs = _pipe_ints(f["bids"]), _pipe_ints(f["fmvs"])
    if bs is None or fs is None or len(bs) != len(fs):
        return _inv(wf)
    ded = sum(b - m for b, m in zip(bs, fs) if b > m)
    return {"task_id": wf, "status": "valid", "total_bids": sum(bs), "deductible_total": ded}


def _r_t2g(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lg, st = _pipe_list(f["logged_codes"]), _pipe_list(f["settled_codes"])
    if lg is None or st is None:
        return _inv(wf)
    missing = sorted(set(lg) - set(st))
    return {"task_id": wf, "status": "valid", "unsettled": missing, "tied": not missing}


def _r_rotation(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    slots = _pipe_list(f["role_slots"])
    if slots is None:
        return _inv(wf)
    seen: dict[str, set[str]] = {}
    conflicts: list[str] = []
    for item in slots:
        if "=" not in item:
            return _inv(wf)
        role, person = item.split("=", 1)
        if not role.strip() or not person.strip():
            return _inv(wf)
        p = person.strip()
        seen.setdefault(p, set()).add(role.strip())
    for p, rs in sorted(seen.items()):
        if len(rs) > 1:
            conflicts.append(p)
    return {"task_id": wf, "status": "valid", "conflicts": conflicts, "clean": not conflicts}


def _r_housing(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    d, r, v = f["designated_c"], f["receipts_c"], f["frv_c"]
    if type(d) is not int or type(r) is not int or type(v) is not int or min(d, r, v) < 0:
        return _inv(wf)
    allow = min(d, r, v)
    return {"task_id": wf, "status": "valid", "excludable_cents": allow, "excess_cents": max(0, d - allow)}


def _r_seca(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b3, b5, ord_flag = f["w2_box3_c"], f["w2_box5_c"], f["ordained"]
    if type(b3) is not int or type(b5) is not int or type(ord_flag) is not bool or b3 < 0 or b5 < 0:
        return _inv(wf)
    ok = (b3 == 0 and b5 == 0) if ord_flag else True
    return {"task_id": wf, "status": "valid", "w2_compliant": ok}


def _r_ccd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    k, t, cap = f["kids"], f["teachers"], f["room_cap"]
    if type(k) is not int or type(t) is not int or type(cap) is not int or k < 0 or t < 0 or cap <= 0:
        return _inv(wf)
    ratio_ok = (t >= 2) if k > 0 else True
    cap_ok = (k + t) <= cap
    return {"task_id": wf, "status": "valid", "safe": ratio_ok and cap_ok, "headcount": k + t}


def _r_ccli(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ids = _pipe_list(f["ccli_ids"])
    if ids is None:
        return _inv(wf)
    for tok in ids:
        if re.fullmatch(r"[0-9]+", tok) is None:
            return _inv(wf)
    counts: dict[str, int] = {}
    for tok in ids:
        counts[tok] = counts.get(tok, 0) + 1
    top = sorted(counts.items(), key=lambda x: (-x[1], x[0]))[0]
    return {"task_id": wf, "status": "valid", "unique_songs": len(counts), "top_id": top[0]}


def _r_smallgroup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    su, hc = _pipe_ints(f["signups"]), _pipe_ints(f["host_caps"])
    if su is None or hc is None or len(su) != len(hc):
        return _inv(wf)
    over = sum(1 for s, c in zip(su, hc) if s > c)
    return {"task_id": wf, "status": "valid", "overflow_groups": over, "fits": over == 0}


def _r_cemetery(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sales = _pipe_ints(f["plot_sales"])
    tp = f["trust_pct"]
    if sales is None or type(tp) is not int or tp <= 0 or tp > 100:
        return _inv(wf)
    gross = sum(sales)
    return {"task_id": wf, "status": "valid", "gross_cents": gross, "trust_cents": (gross * tp) // 100}


def _r_vbs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    szs = _pipe_list(f["shirt_sizes"])
    if szs is None:
        return _inv(wf)
    allowed = {"YS", "YM", "YL", "AS", "AM", "AL", "AXL"}
    for s in szs:
        if s not in allowed:
            return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_shirts": len(szs), "unique_sizes": len(set(szs))}


def _r_shelter(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    chk, bans = _pipe_list(f["checkins"]), _pipe_list(f["bans"])
    beds = f["beds"]
    if chk is None or bans is None or type(beds) is not int or beds <= 0:
        return _inv(wf)
    ban_set = set(bans)
    admitted = [c for c in chk if c not in ban_set]
    ov = max(0, len(admitted) - beds)
    return {"task_id": wf, "status": "valid", "admitted": len(admitted), "vouchers_needed": ov}


def _r_tefap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pairs = _pipe_list(f["lot_temps"])
    if pairs is None:
        return _inv(wf)
    flagged: list[str] = []
    for p in pairs:
        if "=" not in p:
            return _inv(wf)
        lot, ts = p.split("=", 1)
        if not lot.strip() or re.fullmatch(r"-?[0-9]+", ts.strip()) is None:
            return _inv(wf)
        if int(ts.strip()) > 40:
            flagged.append(lot.strip())
    flagged.sort()
    return {"task_id": wf, "status": "valid", "flagged_lots": flagged, "safe": not flagged}


HANDLERS = {
    "gov-np-ubit-990t-silo-calc": _r_ubit,
    "gov-np-sos-annual-report-log": _r_sos,
    "gov-np-charitable-raffle-gaming": _r_raffle,
    "gov-np-upmifa-endowment-spend": _r_upmifa,
    "gov-np-state-audit-750k-gate": _r_audit,
    "gov-np-quid-pro-quo-75-letter": _r_qpq,
    "gov-np-stock-gift-mean-price": _r_stock,
    "gov-np-cga-acga-payout-rate-chk": _r_cga,
    "gov-np-charity-auction-fmv-tie": _r_auction,
    "gov-np-texttogive-utm-deposit": _r_t2g,
    "gov-np-sunday-ministry-rotation": _r_rotation,
    "gov-np-clergy-housing-sec107-cap": _r_housing,
    "gov-np-clergy-seca-w2-box-check": _r_seca,
    "gov-np-sunday-school-fire-ratio": _r_ccd,
    "gov-np-ccli-onelicense-song-log": _r_ccli,
    "gov-np-smallgroup-host-placement": _r_smallgroup,
    "gov-np-cemetery-plot-perpetual": _r_cemetery,
    "gov-np-vbs-camper-allergy-tshirt": _r_vbs,
    "gov-np-shelter-bed-census-tieout": _r_shelter,
    "gov-np-tefap-usda-lot-temp-log": _r_tefap,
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
    out = render(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
