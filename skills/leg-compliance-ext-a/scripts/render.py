#!/usr/bin/env python3
"""Deterministic renderer for leg-compliance-ext-a."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

WORKFLOWS = {
    "leg-dpf-active-cert-verify",
    "leg-nydfs-500-annual-cert",
    "leg-tila-regz-apr-tolerance",
    "leg-litigation-hold-ack-ledger",
    "leg-depo-errata-apply-diff",
    "leg-depo-exhibit-bates-xwalk",
    "leg-matter-phase-budget-var",
    "leg-tax-lien-redemption-calc",
    "leg-zoning-abutter-notice-qa",
    "leg-gov-surplus-auction-audit",
    "leg-warn-act-60d-headcount",
    "leg-ediscovery-custody-hash-qa",
    "leg-insider-window-preclear-qa",
    "leg-litigation-vdr-access-audit",
    "leg-forensic-timeline-hash-link",
    "leg-trademark-dupont-triage",
    "leg-stock-ledger-rule144-qa",
    "leg-stock-split-fractional-cash",
    "leg-patent-center-xml-reconcile",
    "leg-uspto-tm-sec8-9-15-calc",
}


def _reject_dupes(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _reject_const(tok: str) -> Any:
    raise ValueError("bad const")


def _jload(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_reject_dupes, parse_constant=_reject_const)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _digits(s: str) -> bool:
    return len(s) > 0 and all("0" <= ch <= "9" for ch in s)


def _int_range(v: Any, lo: int, hi: int) -> bool:
    return _is_int(v) and lo <= v <= hi


def _text(v: Any, max_len: int = 120) -> bool:
    return type(v) is str and 0 < len(v) <= max_len and v == v.strip()


def _norm_name(s: str) -> str:
    chars: list[str] = []
    for ch in s.lower():
        if ("a" <= ch <= "z") or ("0" <= ch <= "9"):
            chars.append(ch)
    return "".join(chars)


def _parse_iso_date(v: Any) -> tuple[int, int, int] | None:
    if not isinstance(v, str) or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    y, m, d = v[0:4], v[5:7], v[8:10]
    if not (_digits(y) and _digits(m) and _digits(d)):
        return None
    yi, mi, di = int(y), int(m), int(d)
    if yi < 1900 or yi > 2100 or mi < 1 or mi > 12:
        return None
    dim = _days_in_month(yi, mi)
    if di < 1 or di > dim:
        return None
    return (yi, mi, di)


def _is_leap(y: int) -> bool:
    return (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)


def _days_in_month(y: int, m: int) -> int:
    if m in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if m in (4, 6, 9, 11):
        return 30
    return 29 if _is_leap(y) else 28


def _day_number(y: int, m: int, d: int) -> int:
    days = d
    for mm in range(1, m):
        days += _days_in_month(y, mm)
    # days since year 0-03-01 style not needed; simple absolute from 1900
    total = 0
    for yy in range(1900, y):
        total += 366 if _is_leap(yy) else 365
    return total + days


def _days_between(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    return _day_number(b[0], b[1], b[2]) - _day_number(a[0], a[1], a[2])


def _add_years(y: int, m: int, d: int, years: int) -> tuple[int, int, int]:
    ny = y + years
    dim = _days_in_month(ny, m)
    nd = d if d <= dim else dim
    return (ny, m, nd)


def _add_months(y: int, m: int, d: int, months: int) -> tuple[int, int, int]:
    total = (y * 12 + (m - 1)) + months
    ny = total // 12
    nm = total % 12 + 1
    dim = _days_in_month(ny, nm)
    nd = d if d <= dim else dim
    return (ny, nm, nd)


def _iso(y: int, m: int, d: int) -> str:
    return f"{y:04d}-{m:02d}-{d:02d}"


def _div_he(numer: int, denom: int) -> int:
    # half-even rounding for integer numerator/denominator, denom > 0
    if denom == 0:
        raise ValueError("denom zero")
    neg = (numer < 0) != (denom < 0)
    n = abs(numer)
    d = abs(denom)
    q = n // d
    r = n % d
    doubled = r * 2
    if doubled > d or (doubled == d and (q % 2 == 1)):
        q += 1
    return -q if neg else q


def _need(fields: dict[str, Any], keys: list[str]) -> list[str]:
    miss = [k for k in keys if k not in fields]
    miss.sort()
    return miss


def _bad_shape_or_missing(task_id: str, fields: Any, keys: list[str]) -> dict[str, Any] | None:
    if not isinstance(fields, dict):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    miss = _need(fields, keys)
    if miss:
        return {"task_id": task_id, "status": "needs_more_data", "missing": miss}
    return None


def _exact_keys(fields: dict[str, Any], allowed: list[str]) -> bool:
    return set(fields.keys()) == set(allowed)


def _r_dpf(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["vendor_count","active_count","lapsed_count","fallback_scc_count","fallback_tia_count","review_date","next_review_date"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    vc, ac, lc, scc, tia = fields["vendor_count"], fields["active_count"], fields["lapsed_count"], fields["fallback_scc_count"], fields["fallback_tia_count"]
    rd = _parse_iso_date(fields["review_date"])
    nd = _parse_iso_date(fields["next_review_date"])
    if not all(_int_range(v, 0, 10000) for v in (vc, ac, lc, scc, tia)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if vc != ac + lc or rd is None or nd is None:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    fallback_covered = scc + tia
    missing_fallback = lc - fallback_covered
    if missing_fallback < 0:
        missing_fallback = 0
    review_ok = _day_number(*nd) >= _day_number(*rd)
    return {
        "task_id": task_id, "status": "valid",
        "vendor_count": vc, "active_count": ac, "lapsed_count": lc,
        "fallback_covered": fallback_covered, "missing_fallback": missing_fallback,
        "review_ok": review_ok, "compliant": (missing_fallback == 0 and review_ok),
    }


def _r_nydfs(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["reporting_year","board_minutes_date","cio_sign_date","filing_due_date","controls_total","controls_evidenced","pen_test_done","risk_assessment_done"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    ry = fields["reporting_year"]
    bmd = _parse_iso_date(fields["board_minutes_date"])
    csd = _parse_iso_date(fields["cio_sign_date"])
    fdd = _parse_iso_date(fields["filing_due_date"])
    ct = fields["controls_total"]
    ce = fields["controls_evidenced"]
    ptd = fields["pen_test_done"]
    rad = fields["risk_assessment_done"]
    if not _int_range(ry, 2000, 2100) or bmd is None or csd is None or fdd is None:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(ct, 1, 1000) or not _int_range(ce, 0, ct):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if type(ptd) is not bool or type(rad) is not bool:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    controls_gap = ct - ce
    evidenced_pct = _div_he(10000 * ce, ct)
    days_before_due = _days_between(csd, fdd)
    filing_ready = (controls_gap == 0 and ptd and rad and _day_number(*bmd) <= _day_number(*fdd) and _day_number(*csd) <= _day_number(*fdd))
    return {
        "task_id": task_id, "status": "valid",
        "reporting_year": ry, "controls_gap": controls_gap,
        "evidenced_pct": evidenced_pct, "days_before_due": days_before_due,
        "filing_ready": filing_ready,
    }


def _r_tila(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["loan_type","disclosed_apr_bps","actual_apr_bps","finance_charge_cents","tolerance_bps"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    loan_type = fields["loan_type"]
    dapr = fields["disclosed_apr_bps"]
    aapr = fields["actual_apr_bps"]
    fcc = fields["finance_charge_cents"]
    tol = fields["tolerance_bps"]
    if loan_type not in ("regular", "irregular"):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(dapr, 0, 100000) or not _int_range(aapr, 0, 100000):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(fcc, 0, 10**12) or not _int_range(tol, 0, 1000):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    apr_delta = abs(dapr - aapr)
    within = apr_delta <= tol
    return {
        "task_id": task_id, "status": "valid",
        "loan_type": loan_type, "apr_delta_bps": apr_delta,
        "tolerance_bps": tol, "within_tolerance": within, "cure_required": (not within),
    }


def _r_hold(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["custodian_count","acked_count","overdue_count","reminder_days","notice_date","latest_ack_date"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    cc = fields["custodian_count"]
    ac = fields["acked_count"]
    oc = fields["overdue_count"]
    rd = fields["reminder_days"]
    nd = _parse_iso_date(fields["notice_date"])
    lad = _parse_iso_date(fields["latest_ack_date"])
    if not all(_int_range(v, 0, 100000) for v in (cc, ac, oc)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(rd, 0, 3650) or nd is None or lad is None:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if ac + oc > cc:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    pending = cc - ac
    reminder_due = _days_between(nd, lad) >= rd
    return {
        "task_id": task_id, "status": "valid",
        "custodian_count": cc, "pending_count": pending, "overdue_count": oc,
        "reminder_due": reminder_due, "escalation_required": (oc > 0 or reminder_due),
    }


def _r_errata(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["depo_date","errata_received_date","errata_deadline_days","changes_requested","changes_accepted","changes_rejected"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    dd = _parse_iso_date(fields["depo_date"])
    erd = _parse_iso_date(fields["errata_received_date"])
    edd = fields["errata_deadline_days"]
    req = fields["changes_requested"]
    acc = fields["changes_accepted"]
    rej = fields["changes_rejected"]
    if dd is None or erd is None or not _int_range(edd, 0, 365):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not all(_int_range(v, 0, 10000) for v in (req, acc, rej)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if acc + rej > req:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    days_since = _days_between(dd, erd)
    within = 0 <= days_since <= edd
    net = acc - rej
    rate = _div_he(10000 * acc, req) if req > 0 else 0
    return {
        "task_id": task_id, "status": "valid",
        "days_since_depo": days_since, "within_deadline": within,
        "changes_net": net, "acceptance_rate_bps": rate,
        "review_complete": (acc + rej == req),
    }


def _r_bates(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["witness_count","exhibit_rows","unique_bates","missing_bates","duplicate_bates"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    wc = fields["witness_count"]
    er = fields["exhibit_rows"]
    ub = fields["unique_bates"]
    mb = fields["missing_bates"]
    db = fields["duplicate_bates"]
    if not all(_int_range(v, 0, 100000) for v in (wc, er, ub, mb, db)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if ub > er:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    return {
        "task_id": task_id, "status": "valid",
        "witness_count": wc, "exhibit_rows": er, "unique_bates": ub,
        "gap_count": mb, "duplicate_bates": db,
        "index_clean": (mb == 0 and db == 0 and ub == er),
    }


def _r_budget(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["budget_cents","wip_cents","billed_cents","accrual_cents","phase_count"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    bc = fields["budget_cents"]
    wc = fields["wip_cents"]
    blc = fields["billed_cents"]
    ac = fields["accrual_cents"]
    pc = fields["phase_count"]
    if not all(_int_range(v, 0, 10**12) for v in (bc, wc, blc, ac)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(pc, 1, 100):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    actual = wc + blc
    variance = bc - actual
    variance_bps = _div_he(10000 * variance, bc) if bc > 0 else 0
    return {
        "task_id": task_id, "status": "valid",
        "budget_cents": bc, "actual_cents": actual,
        "variance_cents": variance, "variance_bps": variance_bps,
        "over_budget": (actual > bc), "phase_count": pc,
    }


def _r_taxlien(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["face_cents","interest_rate_bps","holding_days","penalty_cents","costs_cents"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    face = fields["face_cents"]
    rate = fields["interest_rate_bps"]
    days = fields["holding_days"]
    pen = fields["penalty_cents"]
    costs = fields["costs_cents"]
    if not _int_range(face, 0, 10**12) or not _int_range(rate, 0, 100000):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(days, 0, 36500) or not _int_range(pen, 0, 10**12) or not _int_range(costs, 0, 10**12):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    interest = _div_he(face * rate * days, 3650000)
    per_diem = _div_he(face * rate, 3650000)
    total = face + interest + pen + costs
    return {
        "task_id": task_id, "status": "valid",
        "face_cents": face, "interest_cents": interest,
        "penalty_cents": pen, "costs_cents": costs,
        "redemption_total_cents": total, "per_diem_cents": per_diem,
    }


def _r_zoning(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["buffer_parcels","mailed_parcels","returned_undeliverable","hearing_date","notice_mail_date","min_notice_days"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    bp = fields["buffer_parcels"]
    mp = fields["mailed_parcels"]
    ru = fields["returned_undeliverable"]
    hd = _parse_iso_date(fields["hearing_date"])
    nmd = _parse_iso_date(fields["notice_mail_date"])
    mnd = fields["min_notice_days"]
    if not all(_int_range(v, 0, 100000) for v in (bp, mp, ru)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(mnd, 0, 365) or hd is None or nmd is None:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if mp > bp or ru > mp:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    missing = bp - mp
    notice_days = _days_between(nmd, hd)
    timely = notice_days >= mnd
    return {
        "task_id": task_id, "status": "valid",
        "buffer_parcels": bp, "mailed_parcels": mp, "missing_parcels": missing,
        "returned_undeliverable": ru, "notice_days": notice_days,
        "notice_timely": timely, "mailing_complete": (missing == 0 and ru == 0 and timely),
    }


def _r_surplus(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["reserve_cents","high_bid_cents","bid_count","min_bidder_count","title_transfer_days","max_transfer_days"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    rc = fields["reserve_cents"]
    hbc = fields["high_bid_cents"]
    bcnt = fields["bid_count"]
    mbc = fields["min_bidder_count"]
    ttd = fields["title_transfer_days"]
    mtd = fields["max_transfer_days"]
    if not _int_range(rc, 0, 10**12) or not _int_range(hbc, 0, 10**12):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not all(_int_range(v, 0, 100000) for v in (bcnt, mbc)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(ttd, 0, 3650) or not _int_range(mtd, 0, 3650):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    reserve_met = (hbc >= rc and bcnt > 0)
    bidder_ok = bcnt >= mbc
    transfer_timely = ttd <= mtd
    return {
        "task_id": task_id, "status": "valid",
        "reserve_cents": rc, "high_bid_cents": hbc, "bid_count": bcnt,
        "reserve_met": reserve_met, "bidder_ok": bidder_ok,
        "transfer_timely": transfer_timely,
        "disposition_approved": (reserve_met and bidder_ok and transfer_timely),
    }


def _r_warn(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["site_headcount","layoffs_90d","planned_layoffs","notice_days","state_mini_warn_count"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    sh = fields["site_headcount"]
    l90 = fields["layoffs_90d"]
    pl = fields["planned_layoffs"]
    nd = fields["notice_days"]
    smw = fields["state_mini_warn_count"]
    if not all(_int_range(v, 0, 1000000) for v in (sh, l90, pl)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(nd, 0, 365) or not _int_range(smw, 1, 100000):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    total_affected = l90 + pl
    federal_trigger = (sh >= 100 and total_affected >= 50 and (total_affected * 100 >= sh * 33))
    state_trigger = total_affected >= smw
    notice_ok = nd >= 60
    compliant = ((not federal_trigger and not state_trigger) or notice_ok)
    return {
        "task_id": task_id, "status": "valid",
        "site_headcount": sh, "total_affected": total_affected,
        "federal_warn_trigger": federal_trigger, "state_warn_trigger": state_trigger,
        "notice_ok": notice_ok, "compliant": compliant,
    }


def _r_custody(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["items_collected","items_hashed","hash_match_count","custody_gaps","e01_logs_present"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    ic = fields["items_collected"]
    ih = fields["items_hashed"]
    hmc = fields["hash_match_count"]
    cg = fields["custody_gaps"]
    e01 = fields["e01_logs_present"]
    if not all(_int_range(v, 0, 100000) for v in (ic, ih, hmc, cg)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if type(e01) is not bool:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not (hmc <= ih <= ic):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    mismatch = ih - hmc
    qa_pass = (ic == ih and mismatch == 0 and cg == 0 and e01)
    return {
        "task_id": task_id, "status": "valid",
        "items_collected": ic, "items_hashed": ih, "hash_match_count": hmc,
        "hash_mismatch_count": mismatch, "custody_gaps": cg, "qa_pass": qa_pass,
    }


def _r_insider(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["request_count","precleared_count","in_blackout_count","mnpi_flagged_count","window_open"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    rc = fields["request_count"]
    pc = fields["precleared_count"]
    ibc = fields["in_blackout_count"]
    mfc = fields["mnpi_flagged_count"]
    wo = fields["window_open"]
    if not all(_int_range(v, 0, 100000) for v in (rc, pc, ibc, mfc)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if type(wo) is not bool:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if pc + ibc + mfc > rc * 2:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    blocked = ibc + mfc
    clear_rate = _div_he(10000 * pc, rc) if rc > 0 else 0
    return {
        "task_id": task_id, "status": "valid",
        "request_count": rc, "precleared_count": pc, "blocked_count": blocked,
        "clear_rate_bps": clear_rate,
        "all_cleared": (blocked == 0 and wo and pc == rc),
    }


def _r_vdr(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["users_total","aeo_users","download_events","unauthorized_downloads","aeo_violations","outside_counsel_users"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    ut = fields["users_total"]
    au = fields["aeo_users"]
    de = fields["download_events"]
    ud = fields["unauthorized_downloads"]
    av = fields["aeo_violations"]
    ocu = fields["outside_counsel_users"]
    if not all(_int_range(v, 0, 100000) for v in (ut, au, de, ud, av, ocu)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if au > ut or ud > de or av > de:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    return {
        "task_id": task_id, "status": "valid",
        "users_total": ut, "download_events": de,
        "unauthorized_downloads": ud, "aeo_violations": av,
        "outside_counsel_users": ocu,
        "audit_pass": (ud == 0 and av == 0),
    }


def _r_forensic(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["event_count","artifacts_hashed","chain_breaks","missing_sources","sha256_verified_count"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    ec = fields["event_count"]
    ah = fields["artifacts_hashed"]
    cb = fields["chain_breaks"]
    ms = fields["missing_sources"]
    svc = fields["sha256_verified_count"]
    if not all(_int_range(v, 0, 100000) for v in (ec, ah, cb, ms, svc)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not (svc <= ah <= ec):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    return {
        "task_id": task_id, "status": "valid",
        "event_count": ec, "artifacts_hashed": ah,
        "sha256_verified_count": svc, "chain_breaks": cb, "missing_sources": ms,
        "chain_intact": (cb == 0 and ms == 0 and svc == ah and ah == ec),
    }


def _r_tm_triage(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["hit_count","same_class_hits","similar_mark_hits","likelihood_high_count","goods_overlap_count"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    hc = fields["hit_count"]
    sch = fields["same_class_hits"]
    smh = fields["similar_mark_hits"]
    lhc = fields["likelihood_high_count"]
    goc = fields["goods_overlap_count"]
    if not all(_int_range(v, 0, 100000) for v in (hc, sch, smh, lhc, goc)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if sch > hc or smh > hc or lhc > smh or goc > sch:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if lhc > 0 and goc > 0:
        risk = "high"
    elif smh > 0 or goc > 0:
        risk = "medium"
    else:
        risk = "low"
    return {
        "task_id": task_id, "status": "valid",
        "hit_count": hc, "same_class_hits": sch, "similar_mark_hits": smh,
        "likelihood_high_count": lhc, "goods_overlap_count": goc,
        "triage_risk": risk,
    }


def _r_stock_ledger(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["cert_count","restricted_count","legend_missing_count","affiliate_holding_count","tacking_ok_count"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    cc = fields["cert_count"]
    rc = fields["restricted_count"]
    lmc = fields["legend_missing_count"]
    ahc = fields["affiliate_holding_count"]
    toc = fields["tacking_ok_count"]
    if not all(_int_range(v, 0, 100000) for v in (cc, rc, lmc, ahc, toc)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if rc > cc or lmc > rc or ahc > cc or toc > rc:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    legend_gap = lmc > 0
    return {
        "task_id": task_id, "status": "valid",
        "cert_count": cc, "restricted_count": rc,
        "legend_missing_count": lmc, "affiliate_holding_count": ahc,
        "tacking_ok_count": toc, "legend_gap": legend_gap, "qa_pass": (not legend_gap),
    }


def _r_split(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["pre_split_shares","split_num","split_den","fmv_cents_per_share","holder_count"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    pss = fields["pre_split_shares"]
    sn = fields["split_num"]
    sd = fields["split_den"]
    fmv = fields["fmv_cents_per_share"]
    hc = fields["holder_count"]
    if not _int_range(pss, 0, 10**12) or not _int_range(sn, 1, 100000) or not _int_range(sd, 1, 100000):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(fmv, 0, 10**12) or not _int_range(hc, 1, 100000):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    whole = (pss * sn) // sd
    frac_num = (pss * sn) % sd
    cash = _div_he(frac_num * fmv, sd)
    total_val = whole * fmv + cash
    return {
        "task_id": task_id, "status": "valid",
        "pre_split_shares": pss, "post_split_whole_shares": whole,
        "fractional_numerator": frac_num, "cash_in_lieu_cents": cash,
        "total_value_cents": total_val, "holder_count": hc,
    }


def _r_patent_xml(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["xml_app_no","ipms_app_no","xml_filing_date","ipms_filing_date","xml_first_named","ipms_first_named","xml_title","ipms_title"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    vals = [fields[k] for k in keys]
    for v in vals:
        if not _text(v, 120):
            return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    xfd = _parse_iso_date(fields["xml_filing_date"])
    ifd = _parse_iso_date(fields["ipms_filing_date"])
    if xfd is None or ifd is None:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    app_match = _norm_name(fields["xml_app_no"]) == _norm_name(fields["ipms_app_no"])
    filing_match = xfd == ifd
    inv_match = _norm_name(fields["xml_first_named"]) == _norm_name(fields["ipms_first_named"])
    title_match = _norm_name(fields["xml_title"]) == _norm_name(fields["ipms_title"])
    return {
        "task_id": task_id, "status": "valid",
        "app_no_match": app_match, "filing_date_match": filing_match,
        "inventor_match": inv_match, "title_match": title_match,
        "reconciled": (app_match and filing_match and inv_match and title_match),
    }


def _r_tm_sec(task_id: str, fields: Any) -> dict[str, Any]:
    keys = ["reg_date","sec8_due_years","sec9_due_years","sec15_due_years","grace_months","use_in_commerce"]
    pre = _bad_shape_or_missing(task_id, fields, keys)
    if pre:
        return pre
    if not _exact_keys(fields, keys):
        return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}
    rd = _parse_iso_date(fields["reg_date"])
    s8 = fields["sec8_due_years"]
    s9 = fields["sec9_due_years"]
    s15 = fields["sec15_due_years"]
    gm = fields["grace_months"]
    uic = fields["use_in_commerce"]
    if rd is None:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not all(_int_range(v, 1, 30) for v in (s8, s9, s15)):
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    if not _int_range(gm, 0, 24) or type(uic) is not bool:
        return {"task_id": task_id, "status": "invalid", "error": "bad_input"}
    sec8 = _add_years(rd[0], rd[1], rd[2], s8)
    sec9 = _add_years(rd[0], rd[1], rd[2], s9)
    sec15 = _add_years(rd[0], rd[1], rd[2], s15)
    grace_end = _add_months(sec8[0], sec8[1], sec8[2], gm)
    return {
        "task_id": task_id, "status": "valid",
        "reg_date": _iso(*rd),
        "sec8_due_date": _iso(*sec8),
        "sec9_due_date": _iso(*sec9),
        "sec15_due_date": _iso(*sec15),
        "grace_end_date": _iso(*grace_end),
        "sec15_eligible": (uic and s15 <= 5),
    }


HANDLERS = {
    "leg-dpf-active-cert-verify": _r_dpf,
    "leg-nydfs-500-annual-cert": _r_nydfs,
    "leg-tila-regz-apr-tolerance": _r_tila,
    "leg-litigation-hold-ack-ledger": _r_hold,
    "leg-depo-errata-apply-diff": _r_errata,
    "leg-depo-exhibit-bates-xwalk": _r_bates,
    "leg-matter-phase-budget-var": _r_budget,
    "leg-tax-lien-redemption-calc": _r_taxlien,
    "leg-zoning-abutter-notice-qa": _r_zoning,
    "leg-gov-surplus-auction-audit": _r_surplus,
    "leg-warn-act-60d-headcount": _r_warn,
    "leg-ediscovery-custody-hash-qa": _r_custody,
    "leg-insider-window-preclear-qa": _r_insider,
    "leg-litigation-vdr-access-audit": _r_vdr,
    "leg-forensic-timeline-hash-link": _r_forensic,
    "leg-trademark-dupont-triage": _r_tm_triage,
    "leg-stock-ledger-rule144-qa": _r_stock_ledger,
    "leg-stock-split-fractional-cash": _r_split,
    "leg-patent-center-xml-reconcile": _r_patent_xml,
    "leg-uspto-tm-sec8-9-15-calc": _r_tm_sec,
}


def render(text: str) -> str:
    obj = _jload(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("bad_shape")
    wf = obj["workflow"]
    fields = obj["fields"]
    if type(wf) is not str or wf not in HANDLERS:
        # unknown workflow: if we can return invalid with task_id unknown, but spec says bad_shape/bad_input
        # Use a generic task_id fallback when wf is string-like
        tid = wf if type(wf) is str and wf else "unknown"
        return json.dumps({"task_id": tid, "status": "invalid", "error": "bad_shape"}, separators=(",", ":"), sort_keys=True)
    out = HANDLERS[wf](wf, fields)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
