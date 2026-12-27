#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-07 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "gov-edu-flashcard-media-manifest": ('refs', 'media'),
    "gov-edu-fws-award-timesheet-cap": ('award_usd', 'used_usd'),
    "gov-edu-iacuc-animal-headcount": ('approved', 'census'),
    "gov-edu-ibc-biosafety-training-qa": ('bsl', 'expired'),
    "gov-edu-incomplete-grade-revert": ('days_left', 'submitted'),
    "gov-edu-irb-continuing-review-ics": ('category', 'days_due'),
    "gov-edu-md-notes-to-cited-anki": ('cards', 'cited'),
    "gov-edu-mtdc-indirect-base-calc": ('direct_usd', 'excl_usd'),
    "gov-edu-nih-r01-budget-cap-tie": ('direct_usd', 'modular'),
    "gov-edu-nsf-2mo-salary-partic": ('months', 'partic_ok'),
    "gov-edu-overaward-coa-waterfall": ('coa_usd', 'aid_usd'),
    "ops-email-arc-chain-verify": ('hops', 'cv_state'),
    "ops-email-bounce-suppression-csv": ('dsn_codes', 'min_hard'),
    "ops-email-cold-sequence-throttle": ('prospects', 'daily_cap'),
    "ops-email-distribution-list-diff": ('hr_ids', 'grp_ids'),
    "ops-email-dkim-key-rotation-log": ('selector', 'age_days'),
    "ops-email-feedback-loop-fbl": ('reports', 'camp_id'),
    "ops-email-followup-sla-aging": ('wait_hrs', 'sla_hrs'),
    "ops-email-html-alt-text-lint": ('imgs', 'alts'),
    "ops-email-legal-hold-preserve": ('custodian', 'msg_cnt'),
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



def _r_fc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rf, md = _plist(f["refs"]), _plist(f["media"])
    if not rf or not md: return _inv(wf)
    miss = len(set(rf) - set(md))
    return {"task_id": wf, "status": "valid", "missing_cnt": miss, "deck_ok": miss == 0}

def _r_fws(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    aw, us = f["award_usd"], f["used_usd"]
    if type(aw) is not int or type(us) is not int or aw <= 0 or us < 0: return _inv(wf)
    rem = aw - us
    return {"task_id": wf, "status": "valid", "remain_usd": rem, "over_cap": rem < 0}

def _r_iac(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ap, cn = f["approved"], f["census"]
    if type(ap) is not int or type(cn) is not int or ap < 0 or cn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta": cn - ap, "overrun": cn > ap}

def _r_ibc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bs, ex = f["bsl"], f["expired"]
    if bs not in (1, 2, 3) or type(ex) is not int or ex < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bsl": bs, "compliant": ex == 0}

def _r_inc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl, sub = f["days_left"], f["submitted"]
    if type(dl) is not int or type(sub) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "revert_f": (not sub) and dl < 0}

def _r_irb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cat, dd = f["category"], f["days_due"]
    if cat not in ("exempt", "expedited", "full") or type(dd) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "category": cat, "urgent": dd <= 30}

def _r_anki(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd, ct = f["cards"], f["cited"]
    if type(cd) is not int or cd < 0 or type(ct) is not int or ct < 0 or ct > cd: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cards": cd, "all_cited": ct == cd}

def _r_mtdc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dr, ex = f["direct_usd"], f["excl_usd"]
    if type(dr) is not int or type(ex) is not int or dr < 0 or ex < 0 or ex > dr: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mtdc_base": dr - ex}

def _r_nih(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dr, md = f["direct_usd"], f["modular"]
    if type(dr) is not int or dr < 0 or type(md) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "modular_ok": (not md) or dr <= 250000}

def _r_nsf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mo, pk = f["months"], f["partic_ok"]
    if type(mo) is not int or mo < 0 or type(pk) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cap_ok": mo <= 2, "partic_ok": pk}

def _r_coa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ca, ai = f["coa_usd"], f["aid_usd"]
    if type(ca) is not int or type(ai) is not int or ca < 0 or ai < 0: return _inv(wf)
    ov = max(0, ai - ca)
    return {"task_id": wf, "status": "valid", "over_award": ov, "reduce_req": ov > 0}

def _r_arc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hp, cv = f["hops"], f["cv_state"]
    if type(hp) is not int or hp <= 0 or cv not in ("pass", "fail", "none"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "hops": hp, "arc_valid": cv == "pass"}

def _r_bnc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, mh = _pints(f["dsn_codes"]), f["min_hard"]
    if not ds or type(mh) is not int or mh < 0: return _inv(wf)
    hard = sum(1 for c in ds if c >= 500)
    return {"task_id": wf, "status": "valid", "hard_cnt": hard, "suppress": hard >= mh}

def _r_thr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, dc = f["prospects"], f["daily_cap"]
    if type(pr) is not int or type(dc) is not int or pr < 0 or dc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "days_needed": (pr + dc - 1) // dc if pr else 0}

def _r_dl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hr, gp = _plist(f["hr_ids"]), _plist(f["grp_ids"])
    if not hr or not gp: return _inv(wf)
    stale = len(set(gp) - set(hr))
    return {"task_id": wf, "status": "valid", "stale_cnt": stale, "clean": stale == 0}

def _r_dkim(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sel, ad = f["selector"], f["age_days"]
    if not _ok_text(sel) or type(ad) is not int or ad < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "selector": sel.strip().lower(), "rotate": ad > 180}

def _r_fbl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rp, cid = f["reports"], f["camp_id"]
    if type(rp) is not int or rp < 0 or not _ok_text(cid): return _inv(wf)
    return {"task_id": wf, "status": "valid", "campaign": cid.strip().lower(), "alert": rp >= 5}

def _r_sla(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wh, sh = f["wait_hrs"], f["sla_hrs"]
    if type(wh) is not int or type(sh) is not int or wh < 0 or sh <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "breached": wh > sh, "wait_hrs": wh}

def _r_alt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    im, al = f["imgs"], f["alts"]
    if type(im) is not int or type(al) is not int or im < 0 or al < 0 or al > im: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_alt": im - al, "a11y_ok": im == al}

def _r_lh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cu, mc = f["custodian"], f["msg_cnt"]
    if not _ok_text(cu) or type(mc) is not int or mc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "custodian": cu.strip().lower(), "preserved": mc}

HANDLERS = {
    "gov-edu-flashcard-media-manifest": _r_fc,
    "gov-edu-fws-award-timesheet-cap": _r_fws,
    "gov-edu-iacuc-animal-headcount": _r_iac,
    "gov-edu-ibc-biosafety-training-qa": _r_ibc,
    "gov-edu-incomplete-grade-revert": _r_inc,
    "gov-edu-irb-continuing-review-ics": _r_irb,
    "gov-edu-md-notes-to-cited-anki": _r_anki,
    "gov-edu-mtdc-indirect-base-calc": _r_mtdc,
    "gov-edu-nih-r01-budget-cap-tie": _r_nih,
    "gov-edu-nsf-2mo-salary-partic": _r_nsf,
    "gov-edu-overaward-coa-waterfall": _r_coa,
    "ops-email-arc-chain-verify": _r_arc,
    "ops-email-bounce-suppression-csv": _r_bnc,
    "ops-email-cold-sequence-throttle": _r_thr,
    "ops-email-distribution-list-diff": _r_dl,
    "ops-email-dkim-key-rotation-log": _r_dkim,
    "ops-email-feedback-loop-fbl": _r_fbl,
    "ops-email-followup-sla-aging": _r_sla,
    "ops-email-html-alt-text-lint": _r_alt,
    "ops-email-legal-hold-preserve": _r_lh,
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
