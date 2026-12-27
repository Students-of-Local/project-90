#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-14 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "push-payload-size-lint": ('byte_len', 'has_aps'),
    "release-notes-locale-lint": ('locale', 'char_len', 'store'),
    "sw-mob-push-rich-media-cap-audit": ('size_mb', 'platform', 'is_https'),
    "testflight-tester-sync": ('emails', 'cap'),
    "board-coi-disclosure-log": ('members_n', 'signed_n'),
    "church-tithe-batch-tieout": ('cash_c', 'checks_c', 'slip_c'),
    "civic-agenda-minutes-pack": ('aye', 'nay', 'abstain'),
    "civic-precinct-canvass-csv": ('house_nums',),
    "donor-501c3-receipt-batch": ('gift_c', 'fmv_c'),
    "event-sponsor-tier-ledger": ('gross_c', 'cost_c', 'fees_c'),
    "food-pantry-fifo-audit": ('lbs', 'expired_n'),
    "fund-accounting-rollup": ('restricted', 'unrestricted'),
    "gov-np-state-charity-reg-ics": ('gifts', 'threshold'),
    "pledge-fulfillment-tracker": ('pledged', 'paid'),
    "car-mpg-cost-per-mile": ('miles', 'gallons'),
    "contact-birthday-ics": ('contacts', 'feb29_n'),
    "moving-box-manifest": ('room', 'fragile', 'items_n'),
    "ops-home-photo-yearbook-select": ('months_n', 'selected_n'),
    "reading-tracker-normalize": ('pages_list',),
    "roadtrip-expense-split": ('total_c', 'riders'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_push(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bl, ha = f["byte_len"], f["has_aps"]
    if type(bl) is not int or bl < 0 or type(ha) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "push_ok": bl <= 4096 and ha}

def _r_rn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lc, cl, st = f["locale"], f["char_len"], f["store"]
    if not _ok_text(lc) or type(cl) is not int or cl < 0 or st not in ("play", "ios"):
        return _inv(wf)
    lim = 500 if st == "play" else 4000
    return {"task_id": wf, "status": "valid", "locale": lc.strip(), "within_cap": cl <= lim}

def _r_rm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sm, pf, ht = f["size_mb"], f["platform"], f["is_https"]
    if type(sm) is not int or sm < 0 or pf not in ("fcm", "apns") or type(ht) is not bool:
        return _inv(wf)
    cap = 1 if pf == "fcm" else 10
    return {"task_id": wf, "status": "valid", "media_ok": sm <= cap and ht}

def _r_tf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    em, cp = _plist(f["emails"]), f["cap"]
    if not em or type(cp) is not int or cp <= 0:
        return _inv(wf)
    uniq = len(set(x.lower() for x in em))
    return {"task_id": wf, "status": "valid", "uniq_n": uniq, "over_cap": uniq > cp}

def _r_coi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mn, sn = f["members_n"], f["signed_n"]
    if type(mn) is not int or type(sn) is not int or mn < 0 or sn < 0 or sn > mn:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_n": mn - sn, "form990_ok": mn == sn}

def _r_tithe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ca, ck, sl = f["cash_c"], f["checks_c"], f["slip_c"]
    if any(type(x) is not int or x < 0 for x in (ca, ck, sl)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "diff_c": sl - (ca + ck), "tied": (ca + ck) == sl}

def _r_vote(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, n, ab = f["aye"], f["nay"], f["abstain"]
    if any(type(x) is not int or x < 0 for x in (a, n, ab)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "passed": a > n, "total_votes": a + n + ab}

def _r_canv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hn = _pints(f["house_nums"])
    if not hn or any(x <= 0 for x in hn):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "odd_n": sum(1 for x in hn if x % 2 == 1), "even_n": sum(1 for x in hn if x % 2 == 0)}

def _r_don(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gc, fc = f["gift_c"], f["fmv_c"]
    if type(gc) is not int or type(fc) is not int or gc < 0 or fc < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "deductible_c": max(0, gc - fc), "irs_250_flag": gc >= 25000}

def _r_evt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g, c, fe = f["gross_c"], f["cost_c"], f["fees_c"]
    if any(type(x) is not int or x < 0 for x in (g, c, fe)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "net_c": g - c - fe}

def _r_fp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lb, ex = _pints(f["lbs"]), f["expired_n"]
    if not lb or type(ex) is not int or ex < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_lb": sum(lb), "remove_n": ex}

def _r_fund(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, un = f["restricted"], f["unrestricted"]
    if type(rs) is not int or type(un) is not int:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "net_assets": rs + un}

def _r_chreg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gf, th = f["gifts"], f["threshold"]
    if type(gf) is not int or type(th) is not int or gf < 0 or th <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "reg_required": gf >= th}

def _r_plg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pl, pd = f["pledged"], f["paid"]
    if type(pl) is not int or type(pd) is not int or pl < 0 or pd < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "remaining": max(0, pl - pd), "fulfilled": pd >= pl}

def _r_mpg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mi, ga = f["miles"], f["gallons"]
    if type(mi) is not int or type(ga) is not int or mi < 0 or ga <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "mpg": mi // ga}

def _r_bday(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ct, f29 = _plist(f["contacts"]), f["feb29_n"]
    if not ct or type(f29) is not int or f29 < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "events_n": len(ct), "feb29_n": f29}

def _r_box(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rm, fr, it = f["room"], f["fragile"], f["items_n"]
    if not _ok_text(rm) or type(fr) is not bool or type(it) is not int or it < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "room": rm.strip().upper(), "fragile": fr, "items_n": it}

def _r_yb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mn, sn = f["months_n"], f["selected_n"]
    if type(mn) is not int or type(sn) is not int or mn <= 0 or sn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "full_year": mn == 12, "per_month": sn // mn}

def _r_read(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pg = _pints(f["pages_list"])
    if not pg or any(p <= 0 for p in pg):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "books_n": len(pg), "total_pages": sum(pg)}

def _r_trip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tc, rd = f["total_c"], f["riders"]
    if type(tc) is not int or type(rd) is not int or tc < 0 or rd <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "per_person_c": tc // rd, "rem_c": tc % rd}

HANDLERS = {
    "push-payload-size-lint": _r_push,
    "release-notes-locale-lint": _r_rn,
    "sw-mob-push-rich-media-cap-audit": _r_rm,
    "testflight-tester-sync": _r_tf,
    "board-coi-disclosure-log": _r_coi,
    "church-tithe-batch-tieout": _r_tithe,
    "civic-agenda-minutes-pack": _r_vote,
    "civic-precinct-canvass-csv": _r_canv,
    "donor-501c3-receipt-batch": _r_don,
    "event-sponsor-tier-ledger": _r_evt,
    "food-pantry-fifo-audit": _r_fp,
    "fund-accounting-rollup": _r_fund,
    "gov-np-state-charity-reg-ics": _r_chreg,
    "pledge-fulfillment-tracker": _r_plg,
    "car-mpg-cost-per-mile": _r_mpg,
    "contact-birthday-ics": _r_bday,
    "moving-box-manifest": _r_box,
    "ops-home-photo-yearbook-select": _r_yb,
    "reading-tracker-normalize": _r_read,
    "roadtrip-expense-split": _r_trip,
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
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
