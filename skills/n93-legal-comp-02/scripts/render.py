#!/usr/bin/env python3
"""Deterministic renderer for n93-legal-comp-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "leg-gsa-naspo-price-ceiling": ('po_c', 'ceil_c'),
    "leg-byrd-lobbying-cert-check": ('award_c', 'sflll'),
    "leg-dbe-sdvosb-goal-reconcile": ('sub_c', 'tot_c', 'goal_pct'),
    "leg-municipal-franchise-fee": ('gross_c', 'rate_pct'),
    "leg-procurement-coi-coolingoff": ('bidders', 'former'),
    "leg-grant-single-audit-screen": ('exp_c',),
    "leg-municipal-cba-step-pay": ('years', 'base_c'),
    "leg-gov-tax-exempt-cert-audit": ('inv_ids', 'cert_ids'),
    "leg-dcaa-unallowable-cost-flag": ('cats',),
    "leg-bid-protest-gao-clock": ('days_since',),
    "leg-municipal-rfp-responsiveness": ('items', 'req_items'),
    "leg-municipal-tax-abatement-kpi": ('actual_hc', 'min_hc'),
    "leg-gdpr-dsar-extension-calc": ('days_open', 'extended'),
    "leg-cpra-dsar-clock-audit": ('ack_d', 'close_d'),
    "leg-dsar-legal-hold-filter": ('req_ids', 'hold_ids'),
    "leg-spi-limit-use-propagate": ('optouts', 'synced'),
    "leg-dark-pattern-consent-audit": ('accept_px', 'reject_px'),
    "leg-preference-center-merge": ('channels', 'opted_in'),
    "leg-ropa-art30-controller-lint": ('attrs',),
    "leg-s3-retention-lifecycle-sync": ('pol_d', 'tf_d'),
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



_UNALLOW = {"alcohol", "entertainment", "lobbying", "fines"}

def _r_gsa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    po, cl = f["po_c"], f["ceil_c"]
    if type(po) is not int or type(cl) is not int or po < 0 or cl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "over_c": max(0, po - cl), "ok": po <= cl}

def _r_byrd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    aw, sf = f["award_c"], f["sflll"]
    if type(aw) is not int or aw < 0 or type(sf) is not bool: return _inv(wf)
    req = aw >= 10000000
    return {"task_id": wf, "status": "valid", "required": req, "ok": (not req) or sf}

def _r_dbe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sb, tt, gp = f["sub_c"], f["tot_c"], f["goal_pct"]
    if any(type(x) is not int for x in (sb, tt, gp)) or tt <= 0 or sb < 0 or gp < 0 or gp > 100: return _inv(wf)
    att = (sb * 100) // tt
    return {"task_id": wf, "status": "valid", "att_pct": att, "met": att >= gp}

def _r_fran(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gr, rt = f["gross_c"], f["rate_pct"]
    if type(gr) is not int or type(rt) is not int or gr < 0 or rt < 0 or rt > 20: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fee_c": (gr * rt + 50) // 100}

def _r_coi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bd, fm = _plist(f["bidders"]), _plist(f["former"])
    if bd is None or fm is None: return _inv(wf)
    hit = sorted(set(bd) & set(fm))
    return {"task_id": wf, "status": "valid", "conflicts": hit, "ok": not hit}

def _r_sa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ex = _pints(f["exp_c"])
    if ex is None or any(x < 0 for x in ex): return _inv(wf)
    tot = sum(ex)
    return {"task_id": wf, "status": "valid", "total_c": tot, "single_audit": tot >= 100000000}

def _r_cba(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    yr, bs = f["years"], f["base_c"]
    if type(yr) is not int or type(bs) is not int or yr < 0 or bs <= 0: return _inv(wf)
    steps = min(yr, 10)
    return {"task_id": wf, "status": "valid", "step": steps, "pay_c": bs + steps * 200000}

def _r_taxe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    iv, ct = _plist(f["inv_ids"]), _plist(f["cert_ids"])
    if iv is None or ct is None: return _inv(wf)
    ms = sorted(set(iv) - set(ct))
    return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}

def _r_dcaa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _plist(f["cats"])
    if cs is None: return _inv(wf)
    bad = sorted({c.lower() for c in cs if c.lower() in _UNALLOW})
    return {"task_id": wf, "status": "valid", "unallowable": bad, "ok": not bad}

def _r_gao(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dy = f["days_since"]
    if type(dy) is not int or dy < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "stay_ok": dy <= 5, "timely": dy <= 10}

def _r_rfp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    it, rq = _plist(f["items"]), _plist(f["req_items"])
    if it is None or rq is None: return _inv(wf)
    ms = sorted(set(rq) - set(it))
    return {"task_id": wf, "status": "valid", "missing": ms, "responsive": not ms}

def _r_plt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, mn = f["actual_hc"], f["min_hc"]
    if type(ac) is not int or type(mn) is not int or ac < 0 or mn <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "shortfall": max(0, mn - ac), "clawback": ac < mn}

def _r_gdpr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    do, ex = f["days_open"], f["extended"]
    if type(do) is not int or do < 0 or type(ex) is not bool: return _inv(wf)
    cap = 90 if ex else 30
    return {"task_id": wf, "status": "valid", "cap_d": cap, "overdue": do > cap}

def _r_cpra(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ak, cl = f["ack_d"], f["close_d"]
    if type(ak) is not int or type(cl) is not int or ak < 0 or cl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ack_ok": ak <= 10, "close_ok": cl <= 45}

def _r_lh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, hl = _plist(f["req_ids"]), _plist(f["hold_ids"])
    if rq is None or hl is None: return _inv(wf)
    pg = sorted(set(rq) - set(hl))
    return {"task_id": wf, "status": "valid", "purge": pg, "held": len(set(rq) & set(hl))}

def _r_spi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, sy = _plist(f["optouts"]), _plist(f["synced"])
    if op is None or sy is None: return _inv(wf)
    ms = sorted(set(op) - set(sy))
    return {"task_id": wf, "status": "valid", "unsynced": ms, "ok": not ms}

def _r_dp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ap, rp = f["accept_px"], f["reject_px"]
    if type(ap) is not int or type(rp) is not int or ap <= 0 or rp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "symmetric": ap == rp, "diff_px": ap - rp}

def _r_pref(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ch, oi = _plist(f["channels"]), _plist(f["opted_in"])
    if ch is None or oi is None: return _inv(wf)
    off = sorted(set(ch) - set(oi))
    return {"task_id": wf, "status": "valid", "opted_out": off, "active_n": len(set(ch) & set(oi))}

def _r_ropa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    at = _plist(f["attrs"])
    if at is None: return _inv(wf)
    ms = sorted({"purpose", "categories", "retention"} - set(at))
    return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}

def _r_s3(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pd, td = f["pol_d"], f["tf_d"]
    if type(pd) is not int or type(td) is not int or pd <= 0 or td <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "drift": pd != td, "delta_d": td - pd}

HANDLERS = {
    "leg-gsa-naspo-price-ceiling": _r_gsa, "leg-byrd-lobbying-cert-check": _r_byrd,
    "leg-dbe-sdvosb-goal-reconcile": _r_dbe, "leg-municipal-franchise-fee": _r_fran,
    "leg-procurement-coi-coolingoff": _r_coi, "leg-grant-single-audit-screen": _r_sa,
    "leg-municipal-cba-step-pay": _r_cba, "leg-gov-tax-exempt-cert-audit": _r_taxe,
    "leg-dcaa-unallowable-cost-flag": _r_dcaa, "leg-bid-protest-gao-clock": _r_gao,
    "leg-municipal-rfp-responsiveness": _r_rfp, "leg-municipal-tax-abatement-kpi": _r_plt,
    "leg-gdpr-dsar-extension-calc": _r_gdpr, "leg-cpra-dsar-clock-audit": _r_cpra,
    "leg-dsar-legal-hold-filter": _r_lh, "leg-spi-limit-use-propagate": _r_spi,
    "leg-dark-pattern-consent-audit": _r_dp, "leg-preference-center-merge": _r_pref,
    "leg-ropa-art30-controller-lint": _r_ropa, "leg-s3-retention-lifecycle-sync": _r_s3,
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
