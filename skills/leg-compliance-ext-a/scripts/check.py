#!/usr/bin/env python3
"""Clean-room independent verifier for leg-compliance-ext-a."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

WF_SET = {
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

# mapping from full title to workflow slug
TITLE_TO_WF = {
    "Vendor DPA transfer list + DPF registry CSV to active-cert & fallback audit": "leg-dpf-active-cert-verify",
    "NYDFS 23 NYCRR 500 control evidence CSV to April-15 annual filing audit": "leg-nydfs-500-annual-cert",
    "Consumer loan Closing Disclosure CSV to Reg Z APR 1/8% tolerance check": "leg-tila-regz-apr-tolerance",
    "Custodian hold notice log CSV to overdue ack & 90d reminder escalation": "leg-litigation-hold-ack-ledger",
    "Deposition transcript + witness errata sheet CSV to 30-day & delta JSON": "leg-depo-errata-apply-diff",
    "Multi-witness deposition exhibit logs CSV to unified Bates master index": "leg-depo-exhibit-bates-xwalk",
    "Matter UTBMS L100-L500 budget CSV + WIP/billed CSV to accrual variance": "leg-matter-phase-budget-var",
    "Municipal tax-lien certificate CSV to per-diem interest & redemption": "leg-tax-lien-redemption-calc",
    "Parcel GIS buffer CSV (300ft) vs variance mailing list to abutter gap": "leg-zoning-abutter-notice-qa",
    "Public property surplus disposition CSV to reserve, bid & title transfer": "leg-gov-surplus-auction-audit",
    "Planned site layoff roster CSV to federal WARN 60d & state mini-WARN": "leg-warn-act-60d-headcount",
    "Forensic collection chain-of-custody CSV + E01 logs to SHA-256 parity": "leg-ediscovery-custody-hash-qa",
    "Employee equity trade requests CSV + MNPI blackout calendar to clear QA": "leg-insider-window-preclear-qa",
    "Litigation VDR audit log CSV to unauthorized download & AEO-tier check": "leg-litigation-vdr-access-audit",
    "Incident forensic timeline CSV + artifact store to evidence hash-chain QA": "leg-forensic-timeline-hash-link",
    "Trademark search hits CSV + target mark to DuPont confusion triage": "leg-trademark-dupont-triage",
    "Carta/Shareworks stock certificate ledger CSV to Rule 144 legend audit": "leg-stock-ledger-rule144-qa",
    "Pre-split stockholder CSV + split ratio + FMV to post-split & cash-in-lieu": "leg-stock-split-fractional-cash",
    "USPTO Patent Center bibliographic XML vs internal IPMS docket CSV": "leg-patent-center-xml-reconcile",
    "Registered US trademark reg dates CSV to Section 8, 9 & 15 filing .ics": "leg-uspto-tm-sec8-9-15-calc",
}


def _load_json_strict(text: str) -> Any:
    def _obj_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in pairs:
            if k in d:
                raise ValueError("duplicate key")
            d[k] = v
        return d

    def _bad_const(tok: str) -> Any:
        if tok == "NaN" or tok == "Infinity" or tok == "-Infinity":
            raise ValueError("bad const")
        raise ValueError("bad const")

    return json.loads(text, object_pairs_hook=_obj_hook, parse_constant=_bad_const)


def _deep_eq(x: Any, y: Any) -> bool:
    if type(x) is not type(y):
        return False
    if isinstance(x, dict):
        if x.keys() != y.keys():
            return False
        for k in x:
            if not _deep_eq(x[k], y[k]):
                return False
        return True
    if isinstance(x, list):
        if len(x) != len(y):
            return False
        for i in range(len(x)):
            if not _deep_eq(x[i], y[i]):
                return False
        return True
    return x == y


def _all_digits(s: str) -> bool:
    if len(s) == 0:
        return False
    for ch in s:
        if ch < "0" or ch > "9":
            return False
    return True


def _is_leap_year(y: int) -> bool:
    if y % 4 != 0:
        return False
    if y % 100 != 0:
        return True
    return y % 400 == 0


def _month_days(y: int, m: int) -> int:
    if m == 1 or m == 3 or m == 5 or m == 7 or m == 8 or m == 10 or m == 12:
        return 31
    if m == 4 or m == 6 or m == 9 or m == 11:
        return 30
    return 29 if _is_leap_year(y) else 28


def _parse_date(v: Any) -> tuple[int, int, int] | None:
    if type(v) is not str:
        return None
    if len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    ys, ms, ds = v[0:4], v[5:7], v[8:10]
    if not (_all_digits(ys) and _all_digits(ms) and _all_digits(ds)):
        return None
    y, m, d = int(ys), int(ms), int(ds)
    if y < 1900 or y > 2100 or m < 1 or m > 12:
        return None
    md = _month_days(y, m)
    if d < 1 or d > md:
        return None
    return (y, m, d)


def _ordinal_day(y: int, m: int, d: int) -> int:
    acc = 0
    for yy in range(1900, y):
        acc += 366 if _is_leap_year(yy) else 365
    for mm in range(1, m):
        acc += _month_days(y, mm)
    return acc + d


def _delta_days(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    return _ordinal_day(b[0], b[1], b[2]) - _ordinal_day(a[0], a[1], a[2])


def _plus_years(y: int, m: int, d: int, yrs: int) -> tuple[int, int, int]:
    ny = y + yrs
    nd = d
    maxd = _month_days(ny, m)
    if nd > maxd:
        nd = maxd
    return (ny, m, nd)


def _plus_months(y: int, m: int, d: int, mons: int) -> tuple[int, int, int]:
    idx = y * 12 + (m - 1) + mons
    ny = idx // 12
    nm = idx % 12 + 1
    nd = d
    maxd = _month_days(ny, nm)
    if nd > maxd:
        nd = maxd
    return (ny, nm, nd)


def _iso_date(t: tuple[int, int, int]) -> str:
    return f"{t[0]:04d}-{t[1]:02d}-{t[2]:02d}"


def _half_even_div(numer: int, denom: int) -> int:
    if denom == 0:
        raise ValueError("zero denom")
    negative = (numer < 0) ^ (denom < 0)
    n = numer if numer >= 0 else -numer
    d = denom if denom >= 0 else -denom
    q = n // d
    r = n % d
    twice = r * 2
    if twice > d or (twice == d and q % 2 == 1):
        q = q + 1
    return -q if negative else q


def _norm_token(s: str) -> str:
    out: list[str] = []
    for ch in s.lower():
        is_a = "a" <= ch <= "z"
        is_n = "0" <= ch <= "9"
        if is_a or is_n:
            out.append(ch)
    return "".join(out)


def _is_num(v: Any) -> bool:
    return type(v) is int


def _in_range(v: Any, lo: int, hi: int) -> bool:
    return _is_num(v) and lo <= v <= hi


def _is_text(v: Any, cap: int = 120) -> bool:
    return type(v) is str and len(v) > 0 and len(v) <= cap and v.strip() == v


def _missing_keys(obj: dict[str, Any], need: list[str]) -> list[str]:
    out = [k for k in need if k not in obj]
    out.sort()
    return out


def _same_keys(obj: dict[str, Any], need: list[str]) -> bool:
    return set(obj.keys()) == set(need)


# ---- independent verifiers (clean-room) ----

def _v_dpf(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["vendor_count","active_count","lapsed_count","fallback_scc_count","fallback_tia_count","review_date","next_review_date"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    vc = f["vendor_count"]; ac = f["active_count"]; lc = f["lapsed_count"]
    scc = f["fallback_scc_count"]; tia = f["fallback_tia_count"]
    rd = _parse_date(f["review_date"]); nd = _parse_date(f["next_review_date"])
    nums_ok = all(_in_range(x, 0, 10000) for x in [vc, ac, lc, scc, tia])
    if not nums_ok or rd is None or nd is None or vc != ac + lc:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    covered = scc + tia
    gap = lc - covered
    if gap < 0:
        gap = 0
    rev_ok = _ordinal_day(*nd) >= _ordinal_day(*rd)
    return {"task_id": task, "status": "valid", "vendor_count": vc, "active_count": ac, "lapsed_count": lc,
            "fallback_covered": covered, "missing_fallback": gap, "review_ok": rev_ok, "compliant": (gap == 0 and rev_ok)}


def _v_nydfs(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["reporting_year","board_minutes_date","cio_sign_date","filing_due_date","controls_total","controls_evidenced","pen_test_done","risk_assessment_done"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    ry = f["reporting_year"]; bmd = _parse_date(f["board_minutes_date"]); csd = _parse_date(f["cio_sign_date"]); fdd = _parse_date(f["filing_due_date"])
    ct = f["controls_total"]; ce = f["controls_evidenced"]; ptd = f["pen_test_done"]; rad = f["risk_assessment_done"]
    if not _in_range(ry, 2000, 2100) or bmd is None or csd is None or fdd is None:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if not _in_range(ct, 1, 1000) or not _in_range(ce, 0, ct):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if type(ptd) is not bool or type(rad) is not bool:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    gap = ct - ce
    pct = _half_even_div(10000 * ce, ct)
    dbd = _delta_days(csd, fdd)
    ready = (gap == 0 and ptd and rad and _ordinal_day(*bmd) <= _ordinal_day(*fdd) and _ordinal_day(*csd) <= _ordinal_day(*fdd))
    return {"task_id": task, "status": "valid", "reporting_year": ry, "controls_gap": gap, "evidenced_pct": pct, "days_before_due": dbd, "filing_ready": ready}


def _v_tila(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["loan_type","disclosed_apr_bps","actual_apr_bps","finance_charge_cents","tolerance_bps"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    lt = f["loan_type"]; da = f["disclosed_apr_bps"]; aa = f["actual_apr_bps"]; fc = f["finance_charge_cents"]; tol = f["tolerance_bps"]
    if lt not in ("regular", "irregular"):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if not _in_range(da, 0, 100000) or not _in_range(aa, 0, 100000) or not _in_range(fc, 0, 10**12) or not _in_range(tol, 0, 1000):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    delta = da - aa
    if delta < 0:
        delta = -delta
    within = delta <= tol
    return {"task_id": task, "status": "valid", "loan_type": lt, "apr_delta_bps": delta, "tolerance_bps": tol, "within_tolerance": within, "cure_required": (not within)}


def _v_hold(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["custodian_count","acked_count","overdue_count","reminder_days","notice_date","latest_ack_date"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    cc = f["custodian_count"]; ac = f["acked_count"]; oc = f["overdue_count"]; rd = f["reminder_days"]
    nd = _parse_date(f["notice_date"]); lad = _parse_date(f["latest_ack_date"])
    if not all(_in_range(x, 0, 100000) for x in [cc, ac, oc]) or not _in_range(rd, 0, 3650) or nd is None or lad is None:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if ac + oc > cc:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    pending = cc - ac
    rem_due = _delta_days(nd, lad) >= rd
    return {"task_id": task, "status": "valid", "custodian_count": cc, "pending_count": pending, "overdue_count": oc, "reminder_due": rem_due, "escalation_required": (oc > 0 or rem_due)}


def _v_errata(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["depo_date","errata_received_date","errata_deadline_days","changes_requested","changes_accepted","changes_rejected"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    dd = _parse_date(f["depo_date"]); erd = _parse_date(f["errata_received_date"]); edd = f["errata_deadline_days"]
    req = f["changes_requested"]; acc = f["changes_accepted"]; rej = f["changes_rejected"]
    if dd is None or erd is None or not _in_range(edd, 0, 365):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if not all(_in_range(x, 0, 10000) for x in [req, acc, rej]) or acc + rej > req:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    dsd = _delta_days(dd, erd)
    inside = (0 <= dsd <= edd)
    net = acc - rej
    rate = _half_even_div(10000 * acc, req) if req > 0 else 0
    return {"task_id": task, "status": "valid", "days_since_depo": dsd, "within_deadline": inside, "changes_net": net, "acceptance_rate_bps": rate, "review_complete": (acc + rej == req)}


def _v_bates(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["witness_count","exhibit_rows","unique_bates","missing_bates","duplicate_bates"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    wc = f["witness_count"]; er = f["exhibit_rows"]; ub = f["unique_bates"]; mb = f["missing_bates"]; db = f["duplicate_bates"]
    if not all(_in_range(x, 0, 100000) for x in [wc, er, ub, mb, db]) or ub > er:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    return {"task_id": task, "status": "valid", "witness_count": wc, "exhibit_rows": er, "unique_bates": ub, "gap_count": mb, "duplicate_bates": db, "index_clean": (mb == 0 and db == 0 and ub == er)}


def _v_budget(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["budget_cents","wip_cents","billed_cents","accrual_cents","phase_count"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    bc = f["budget_cents"]; wc = f["wip_cents"]; bl = f["billed_cents"]; ac = f["accrual_cents"]; pc = f["phase_count"]
    if not all(_in_range(x, 0, 10**12) for x in [bc, wc, bl, ac]) or not _in_range(pc, 1, 100):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    actual = wc + bl
    var = bc - actual
    vbps = _half_even_div(10000 * var, bc) if bc > 0 else 0
    return {"task_id": task, "status": "valid", "budget_cents": bc, "actual_cents": actual, "variance_cents": var, "variance_bps": vbps, "over_budget": (actual > bc), "phase_count": pc}


def _v_taxlien(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["face_cents","interest_rate_bps","holding_days","penalty_cents","costs_cents"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    face = f["face_cents"]; rate = f["interest_rate_bps"]; days = f["holding_days"]; pen = f["penalty_cents"]; cost = f["costs_cents"]
    if not _in_range(face, 0, 10**12) or not _in_range(rate, 0, 100000) or not _in_range(days, 0, 36500) or not _in_range(pen, 0, 10**12) or not _in_range(cost, 0, 10**12):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    interest = _half_even_div(face * rate * days, 3650000)
    per_diem = _half_even_div(face * rate, 3650000)
    total = face + interest + pen + cost
    return {"task_id": task, "status": "valid", "face_cents": face, "interest_cents": interest, "penalty_cents": pen, "costs_cents": cost, "redemption_total_cents": total, "per_diem_cents": per_diem}


def _v_zoning(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["buffer_parcels","mailed_parcels","returned_undeliverable","hearing_date","notice_mail_date","min_notice_days"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    bp = f["buffer_parcels"]; mp = f["mailed_parcels"]; ru = f["returned_undeliverable"]
    hd = _parse_date(f["hearing_date"]); nmd = _parse_date(f["notice_mail_date"]); mnd = f["min_notice_days"]
    if not all(_in_range(x, 0, 100000) for x in [bp, mp, ru]) or not _in_range(mnd, 0, 365) or hd is None or nmd is None:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if mp > bp or ru > mp:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    missing = bp - mp
    ndays = _delta_days(nmd, hd)
    timely = ndays >= mnd
    return {"task_id": task, "status": "valid", "buffer_parcels": bp, "mailed_parcels": mp, "missing_parcels": missing, "returned_undeliverable": ru, "notice_days": ndays, "notice_timely": timely, "mailing_complete": (missing == 0 and ru == 0 and timely)}


def _v_surplus(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["reserve_cents","high_bid_cents","bid_count","min_bidder_count","title_transfer_days","max_transfer_days"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    rc = f["reserve_cents"]; hbc = f["high_bid_cents"]; bc = f["bid_count"]; mbc = f["min_bidder_count"]; ttd = f["title_transfer_days"]; mtd = f["max_transfer_days"]
    if not _in_range(rc, 0, 10**12) or not _in_range(hbc, 0, 10**12):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if not all(_in_range(x, 0, 100000) for x in [bc, mbc]) or not _in_range(ttd, 0, 3650) or not _in_range(mtd, 0, 3650):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    reserve_met = (hbc >= rc and bc > 0)
    bidder_ok = bc >= mbc
    timely = ttd <= mtd
    return {"task_id": task, "status": "valid", "reserve_cents": rc, "high_bid_cents": hbc, "bid_count": bc, "reserve_met": reserve_met, "bidder_ok": bidder_ok, "transfer_timely": timely, "disposition_approved": (reserve_met and bidder_ok and timely)}


def _v_warn(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["site_headcount","layoffs_90d","planned_layoffs","notice_days","state_mini_warn_count"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    sh = f["site_headcount"]; l90 = f["layoffs_90d"]; pl = f["planned_layoffs"]; nd = f["notice_days"]; smw = f["state_mini_warn_count"]
    if not all(_in_range(x, 0, 1000000) for x in [sh, l90, pl]) or not _in_range(nd, 0, 365) or not _in_range(smw, 1, 100000):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    total = l90 + pl
    fed = (sh >= 100 and total >= 50 and (total * 100 >= sh * 33))
    state = total >= smw
    notice_ok = nd >= 60
    ok = ((not fed and not state) or notice_ok)
    return {"task_id": task, "status": "valid", "site_headcount": sh, "total_affected": total, "federal_warn_trigger": fed, "state_warn_trigger": state, "notice_ok": notice_ok, "compliant": ok}


def _v_custody(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["items_collected","items_hashed","hash_match_count","custody_gaps","e01_logs_present"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    ic = f["items_collected"]; ih = f["items_hashed"]; hmc = f["hash_match_count"]; cg = f["custody_gaps"]; e01 = f["e01_logs_present"]
    if not all(_in_range(x, 0, 100000) for x in [ic, ih, hmc, cg]) or type(e01) is not bool:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if not (hmc <= ih <= ic):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    mismatch = ih - hmc
    return {"task_id": task, "status": "valid", "items_collected": ic, "items_hashed": ih, "hash_match_count": hmc, "hash_mismatch_count": mismatch, "custody_gaps": cg, "qa_pass": (ic == ih and mismatch == 0 and cg == 0 and e01)}


def _v_insider(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["request_count","precleared_count","in_blackout_count","mnpi_flagged_count","window_open"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    rc = f["request_count"]; pc = f["precleared_count"]; ibc = f["in_blackout_count"]; mfc = f["mnpi_flagged_count"]; wo = f["window_open"]
    if not all(_in_range(x, 0, 100000) for x in [rc, pc, ibc, mfc]) or type(wo) is not bool:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if pc + ibc + mfc > rc * 2:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    blocked = ibc + mfc
    rate = _half_even_div(10000 * pc, rc) if rc > 0 else 0
    return {"task_id": task, "status": "valid", "request_count": rc, "precleared_count": pc, "blocked_count": blocked, "clear_rate_bps": rate, "all_cleared": (blocked == 0 and wo and pc == rc)}


def _v_vdr(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["users_total","aeo_users","download_events","unauthorized_downloads","aeo_violations","outside_counsel_users"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    ut = f["users_total"]; au = f["aeo_users"]; de = f["download_events"]; ud = f["unauthorized_downloads"]; av = f["aeo_violations"]; ocu = f["outside_counsel_users"]
    if not all(_in_range(x, 0, 100000) for x in [ut, au, de, ud, av, ocu]):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if au > ut or ud > de or av > de:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    return {"task_id": task, "status": "valid", "users_total": ut, "download_events": de, "unauthorized_downloads": ud, "aeo_violations": av, "outside_counsel_users": ocu, "audit_pass": (ud == 0 and av == 0)}


def _v_forensic(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["event_count","artifacts_hashed","chain_breaks","missing_sources","sha256_verified_count"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    ec = f["event_count"]; ah = f["artifacts_hashed"]; cb = f["chain_breaks"]; ms = f["missing_sources"]; sv = f["sha256_verified_count"]
    if not all(_in_range(x, 0, 100000) for x in [ec, ah, cb, ms, sv]):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if not (sv <= ah <= ec):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    intact = (cb == 0 and ms == 0 and sv == ah and ah == ec)
    return {"task_id": task, "status": "valid", "event_count": ec, "artifacts_hashed": ah, "sha256_verified_count": sv, "chain_breaks": cb, "missing_sources": ms, "chain_intact": intact}


def _v_tm_triage(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["hit_count","same_class_hits","similar_mark_hits","likelihood_high_count","goods_overlap_count"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    hc = f["hit_count"]; sch = f["same_class_hits"]; smh = f["similar_mark_hits"]; lhc = f["likelihood_high_count"]; goc = f["goods_overlap_count"]
    if not all(_in_range(x, 0, 100000) for x in [hc, sch, smh, lhc, goc]):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if sch > hc or smh > hc or lhc > smh or goc > sch:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if lhc > 0 and goc > 0:
        risk = "high"
    elif smh > 0 or goc > 0:
        risk = "medium"
    else:
        risk = "low"
    return {"task_id": task, "status": "valid", "hit_count": hc, "same_class_hits": sch, "similar_mark_hits": smh, "likelihood_high_count": lhc, "goods_overlap_count": goc, "triage_risk": risk}


def _v_stock_ledger(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["cert_count","restricted_count","legend_missing_count","affiliate_holding_count","tacking_ok_count"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    cc = f["cert_count"]; rc = f["restricted_count"]; lmc = f["legend_missing_count"]; ahc = f["affiliate_holding_count"]; toc = f["tacking_ok_count"]
    if not all(_in_range(x, 0, 100000) for x in [cc, rc, lmc, ahc, toc]):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    if rc > cc or lmc > rc or ahc > cc or toc > rc:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    gap = lmc > 0
    return {"task_id": task, "status": "valid", "cert_count": cc, "restricted_count": rc, "legend_missing_count": lmc, "affiliate_holding_count": ahc, "tacking_ok_count": toc, "legend_gap": gap, "qa_pass": (not gap)}


def _v_split(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["pre_split_shares","split_num","split_den","fmv_cents_per_share","holder_count"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    pss = f["pre_split_shares"]; sn = f["split_num"]; sd = f["split_den"]; fmv = f["fmv_cents_per_share"]; hc = f["holder_count"]
    if not _in_range(pss, 0, 10**12) or not _in_range(sn, 1, 100000) or not _in_range(sd, 1, 100000) or not _in_range(fmv, 0, 10**12) or not _in_range(hc, 1, 100000):
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    whole = (pss * sn) // sd
    frac = (pss * sn) % sd
    cash = _half_even_div(frac * fmv, sd)
    total = whole * fmv + cash
    return {"task_id": task, "status": "valid", "pre_split_shares": pss, "post_split_whole_shares": whole, "fractional_numerator": frac, "cash_in_lieu_cents": cash, "total_value_cents": total, "holder_count": hc}


def _v_patent_xml(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["xml_app_no","ipms_app_no","xml_filing_date","ipms_filing_date","xml_first_named","ipms_first_named","xml_title","ipms_title"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    for k in need:
        if not _is_text(f[k], 120):
            return {"task_id": task, "status": "invalid", "error": "bad_input"}
    xfd = _parse_date(f["xml_filing_date"]); ifd = _parse_date(f["ipms_filing_date"])
    if xfd is None or ifd is None:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    app_ok = _norm_token(f["xml_app_no"]) == _norm_token(f["ipms_app_no"])
    filing_ok = xfd == ifd
    inv_ok = _norm_token(f["xml_first_named"]) == _norm_token(f["ipms_first_named"])
    title_ok = _norm_token(f["xml_title"]) == _norm_token(f["ipms_title"])
    return {"task_id": task, "status": "valid", "app_no_match": app_ok, "filing_date_match": filing_ok, "inventor_match": inv_ok, "title_match": title_ok, "reconciled": (app_ok and filing_ok and inv_ok and title_ok)}


def _v_tm_sec(task: str, f: dict[str, Any]) -> dict[str, Any]:
    need = ["reg_date","sec8_due_years","sec9_due_years","sec15_due_years","grace_months","use_in_commerce"]
    miss = _missing_keys(f, need)
    if miss:
        return {"task_id": task, "status": "needs_more_data", "missing": miss}
    if not _same_keys(f, need):
        return {"task_id": task, "status": "invalid", "error": "bad_shape"}
    rd = _parse_date(f["reg_date"]); s8 = f["sec8_due_years"]; s9 = f["sec9_due_years"]; s15 = f["sec15_due_years"]; gm = f["grace_months"]; uic = f["use_in_commerce"]
    if rd is None or not all(_in_range(x, 1, 30) for x in [s8, s9, s15]) or not _in_range(gm, 0, 24) or type(uic) is not bool:
        return {"task_id": task, "status": "invalid", "error": "bad_input"}
    d8 = _plus_years(rd[0], rd[1], rd[2], s8)
    d9 = _plus_years(rd[0], rd[1], rd[2], s9)
    d15 = _plus_years(rd[0], rd[1], rd[2], s15)
    grace = _plus_months(d8[0], d8[1], d8[2], gm)
    return {"task_id": task, "status": "valid", "reg_date": _iso_date(rd), "sec8_due_date": _iso_date(d8), "sec9_due_date": _iso_date(d9), "sec15_due_date": _iso_date(d15), "grace_end_date": _iso_date(grace), "sec15_eligible": (uic and s15 <= 5)}


VERIFIERS = {
    "leg-dpf-active-cert-verify": _v_dpf,
    "leg-nydfs-500-annual-cert": _v_nydfs,
    "leg-tila-regz-apr-tolerance": _v_tila,
    "leg-litigation-hold-ack-ledger": _v_hold,
    "leg-depo-errata-apply-diff": _v_errata,
    "leg-depo-exhibit-bates-xwalk": _v_bates,
    "leg-matter-phase-budget-var": _v_budget,
    "leg-tax-lien-redemption-calc": _v_taxlien,
    "leg-zoning-abutter-notice-qa": _v_zoning,
    "leg-gov-surplus-auction-audit": _v_surplus,
    "leg-warn-act-60d-headcount": _v_warn,
    "leg-ediscovery-custody-hash-qa": _v_custody,
    "leg-insider-window-preclear-qa": _v_insider,
    "leg-litigation-vdr-access-audit": _v_vdr,
    "leg-forensic-timeline-hash-link": _v_forensic,
    "leg-trademark-dupont-triage": _v_tm_triage,
    "leg-stock-ledger-rule144-qa": _v_stock_ledger,
    "leg-stock-split-fractional-cash": _v_split,
    "leg-patent-center-xml-reconcile": _v_patent_xml,
    "leg-uspto-tm-sec8-9-15-calc": _v_tm_sec,
}


def _pick_title(memo: str) -> str | None:
    for line in memo.splitlines():
        for prefix in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
            if line.startswith(prefix):
                return line[len(prefix):].strip()
    return None


def _extract_bullets(memo: str) -> dict[str, Any] | None:
    # parse simple "- key: value" bullets; return None on parse issues
    out: dict[str, Any] = {}
    found = False
    for line in memo.splitlines():
        if not line.startswith("- "):
            continue
        found = True
        body = line[2:]
        if ": " not in body:
            return None
        key, raw = body.split(": ", 1)
        if key.strip() != key or key == "":
            return None
        if key in out:
            return None
        # parse scalar JSON-ish value
        try:
            val = _load_json_strict(raw)
        except Exception:
            # allow bare integers already handled; maybe unquoted string tokens
            # try to parse as JSON string by quoting? no - keep strict
            # handle unquoted plain identifiers not valid JSON: reject
            return None
        out[key] = val
    return out if found else {}


def _validate_runtime_extraction(case_input: str, output_text: str) -> list[str]:
    # Must be a single JSON object
    stripped = output_text.strip()
    if not stripped.startswith("{") or not stripped.endswith("}"):
        return ["FIX: output must be a single compact JSON object."]
    try:
        obj = _load_json_strict(stripped)
    except Exception:
        return ["FIX: output is not valid strict JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    # two accepted shapes: extraction {workflow,fields} OR rendered result {task_id,status,...}
    if set(obj.keys()) == {"workflow", "fields"}:
        wf = obj["workflow"]
        fields = obj["fields"]
        if type(wf) is not str or wf not in WF_SET:
            return ["FIX: choose the workflow slug that matches the title row in SKILL.md."]
        title = _pick_title(case_input)
        if title is None or title not in TITLE_TO_WF:
            return ["FIX: could not read the request title from the input."]
        expected_wf = TITLE_TO_WF[title]
        if wf != expected_wf:
            return ["FIX: workflow does not match the request title; copy the exact slug from the mapping row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        bullets = _extract_bullets(case_input)
        if bullets is None:
            return ["FIX: could not parse input bullets."]
        # keys must match exactly
        if set(fields.keys()) != set(bullets.keys()):
            return ["FIX: include every input bullet in fields with the same key spelling, and no extras."]
        # order check: compare insertion order
        if list(fields.keys()) != list(bullets.keys()):
            return ["FIX: keep field keys in the same order as the input bullets."]
        # values must match
        for k in bullets:
            if not _deep_eq(fields[k], bullets[k]):
                return ["FIX: field values must match the input bullet values verbatim (types and content)."]
        return []
    # rendered output shape: must match the deterministic result for the memo title and bullets
    if "task_id" not in obj or "status" not in obj:
        return ["FIX: output must contain workflow+fields or a valid rendered result object."]
    if type(obj["task_id"]) is not str or obj["task_id"] not in WF_SET:
        return ["FIX: task_id must be a known workflow slug."]
    status = obj.get("status")
    if status not in ("valid", "invalid", "needs_more_data"):
        return ["FIX: status must be valid, invalid, or needs_more_data."]
    title = _pick_title(case_input)
    expected_wf = TITLE_TO_WF.get(title) if title is not None else None
    if expected_wf is None:
        return ["FIX: request title does not match any row in SKILL.md."]
    if obj["task_id"] != expected_wf:
        return ["FIX: task_id does not match the request title row in SKILL.md."]
    bullets = _extract_bullets(case_input)
    if bullets is None:
        return ["FIX: could not parse input bullets."]
    expected = _compute_expected(case_input, {"workflow": expected_wf, "fields": bullets})
    if expected is None or not _deep_eq(obj, expected):
        return ["FIX: output does not match the deterministic result for this input. Copy every explicit '- key: value' bullet verbatim without splitting or changing quotes. Compact one-line JSON only."]
    return []


def _compute_expected(case_input: str, extracted: dict[str, Any]) -> dict[str, Any] | None:
    wf = extracted["workflow"]
    fields = extracted["fields"]
    fn = VERIFIERS.get(wf)
    if fn is None:
        return None
    return fn(wf, fields)


def check_runtime(case_input: str, output_text: str) -> list[str]:
    errs = _validate_runtime_extraction(case_input, output_text)
    if errs:
        return errs
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    case_input = case_obj.get("input", "")
    # First: runtime-level validation of the output format/extraction
    rt_errs = _validate_runtime_extraction(case_input, output_text)
    if rt_errs:
        return rt_errs
    stripped = output_text.strip()
    obj = _load_json_strict(stripped)
    expected = case_obj.get("expected")
    if type(expected) is not dict:
        return ["FIX: case is missing expected result."]
    # If output is extraction shape, compute rendered result and compare
    if set(obj.keys()) == {"workflow", "fields"}:
        computed = _compute_expected(case_input, obj)
        if computed is None:
            return ["FIX: could not verify this workflow."]
        if not _deep_eq(computed, expected):
            return ["FIX: extracted fields do not produce the expected verified result."]
        return []
    # Output is already a rendered result
    if not _deep_eq(obj, expected):
        return ["FIX: output does not match the expected verified result."]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
