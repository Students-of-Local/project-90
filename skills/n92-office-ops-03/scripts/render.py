#!/usr/bin/env python3
"""Deterministic renderer for n92-office-ops-03 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-comms-meeting-cost-rollup": ('hourly_c', 'minutes'),
    "ops-comms-zoom-attendee-join-sum": ('spans_min',),
    "ops-comms-outage-customer-tier": ('tenants', 'tier1'),
    "ops-comms-sms-segment-gsm7-check": ('text', 'gsm7'),
    "ops-comms-media-inquiry-log": ('hours_left', 'spokesperson'),
    "ops-comms-quarterly-biz-review": ('prev_val', 'curr_val'),
    "ops-comms-alumni-directory-optout": ('members', 'optouts'),
    "ops-comms-conference-cfp-assign": ('authors', 'cois'),
    "ops-comms-social-queue-cadence": ('chars', 'platform'),
    "ops-comms-vendor-incident-notify": ('elapsed_h', 'dpa_h'),
    "ops-comms-onboarding-buddy-match": ('hire_tz', 'buddy_tz'),
    "ops-comms-hackathon-team-check": ('team_sizes',),
    "ops-comms-beta-feedback-dedupe": ('tags',),
    "ops-comms-donor-thankyou-tier": ('gift_c',),
    "ops-comms-podcast-sponsor-reads": ('downloads', 'cpm_c'),
    "ops-comms-event-badge-print-qa": ('name', 'max_len'),
    "ops-comms-slack-retention-policy": ('policy_d', 'actual_d'),
    "ops-comms-volunteer-shift-sms": ('volunteers', 'opted_in'),
    "ops-comms-investor-update-metrics": ('cash_c', 'burn_c'),
    "ops-comms-forum-spam-domain-ban": ('domains', 'banned'),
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



def _r_mtg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, m = _pints(f["hourly_c"]), f["minutes"]
    if hs is None or type(m) is not int or m <= 0 or any(h < 0 for h in hs): return _inv(wf)
    cost = (sum(hs) * m + 30) // 60
    return {"task_id": wf, "status": "valid", "cost_c": cost, "attendees": len(hs)}

def _r_zoom(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp = _pints(f["spans_min"])
    if sp is None or any(x < 0 for x in sp): return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_min": sum(sp), "sessions": len(sp)}

def _r_out(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts, t1 = _plist(f["tenants"]), _plist(f["tier1"])
    if ts is None or t1 is None: return _inv(wf)
    hit = sorted(set(ts) & set(t1))
    return {"task_id": wf, "status": "valid", "tier1_hit": hit, "urgent": bool(hit)}

def _r_sms(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tx, g = f["text"], f["gsm7"]
    if type(tx) is not str or not tx or type(g) is not bool: return _inv(wf)
    n = len(tx)
    if g: segs = 1 if n <= 160 else (n + 152) // 153
    else: segs = 1 if n <= 70 else (n + 66) // 67
    return {"task_id": wf, "status": "valid", "chars": n, "segments": segs}

def _r_med(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h, sp = f["hours_left"], f["spokesperson"]
    if type(h) is not int or h < 0 or type(sp) is not str or not sp.strip(): return _inv(wf)
    return {"task_id": wf, "status": "valid", "urgent": h <= 4, "owner": sp.strip()}

def _r_qbr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, c = f["prev_val"], f["curr_val"]
    if type(p) is not int or type(c) is not int or p < 0 or c < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta": c - p, "grew": c > p}

def _r_alu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ms, oo = _plist(f["members"]), _plist(f["optouts"])
    if ms is None or oo is None: return _inv(wf)
    ok = sorted(set(ms) - set(oo))
    return {"task_id": wf, "status": "valid", "send_list": ok, "suppressed": len(set(ms) & set(oo))}

def _r_cfp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    au, ci = _plist(f["authors"]), _plist(f["cois"])
    if au is None or ci is None: return _inv(wf)
    bad = sorted(set(au) & set(ci))
    return {"task_id": wf, "status": "valid", "conflicts": bad, "ok": not bad}

def _r_soc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ch, pl = f["chars"], f["platform"]
    if type(ch) is not int or ch <= 0 or type(pl) is not str or pl not in ("X", "LINKEDIN"): return _inv(wf)
    cap = 280 if pl == "X" else 3000
    return {"task_id": wf, "status": "valid", "cap": cap, "ok": ch <= cap}

def _r_vin(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    el, dp = f["elapsed_h"], f["dpa_h"]
    if type(el) is not int or type(dp) is not int or el < 0 or dp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "rem_h": max(0, dp - el), "breach": el > dp}

def _r_bud(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ht, bt = f["hire_tz"], f["buddy_tz"]
    if type(ht) is not int or type(bt) is not int or abs(ht) > 14 or abs(bt) > 14: return _inv(wf)
    diff = abs(ht - bt)
    return {"task_id": wf, "status": "valid", "tz_diff": diff, "compatible": diff <= 3}

def _r_hak(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = _pints(f["team_sizes"])
    if ts is None or any(x <= 0 for x in ts): return _inv(wf)
    solo = sum(1 for x in ts if x == 1)
    over = sum(1 for x in ts if x > 5)
    return {"task_id": wf, "status": "valid", "orphans": solo, "oversized": over}

def _r_bet(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = _plist(f["tags"])
    if ts is None: return _inv(wf)
    norm = sorted({t.lower() for t in ts})
    return {"task_id": wf, "status": "valid", "unique": len(norm), "tags": norm}

def _r_don(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g = f["gift_c"]
    if type(g) is not int or g <= 0: return _inv(wf)
    tier = "PLATINUM" if g >= 100000 else ("GOLD" if g >= 25000 else "SUPPORTER")
    return {"task_id": wf, "status": "valid", "tier": tier, "receipt": g >= 25000}

def _r_pod(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl, cpm = f["downloads"], f["cpm_c"]
    if type(dl) is not int or type(cpm) is not int or dl < 0 or cpm < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "payout_c": (dl * cpm + 500) // 1000}

def _r_bdg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nm, mx = f["name"], f["max_len"]
    if type(nm) is not str or not nm or type(mx) is not int or mx <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "len": len(nm), "overflow": len(nm) > mx}

def _r_slk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pd, ad = f["policy_d"], f["actual_d"]
    if type(pd) is not int or type(ad) is not int or pd <= 0 or ad <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "drift": ad != pd, "delta_d": ad - pd}

def _r_vol(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vs, oi = _plist(f["volunteers"]), _plist(f["opted_in"])
    if vs is None or oi is None: return _inv(wf)
    ready = sorted(set(vs) & set(oi))
    return {"task_id": wf, "status": "valid", "send_count": len(ready), "skipped": len(set(vs) - set(oi))}

def _r_invu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    c, b = f["cash_c"], f["burn_c"]
    if type(c) is not int or type(b) is not int or c < 0 or b <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "runway_mo": c // b}

def _r_spm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, bn = _plist(f["domains"]), _plist(f["banned"])
    if ds is None or bn is None: return _inv(wf)
    bset = {b.lower() for b in bn}
    hits = sorted({d.lower() for d in ds if d.lower() in bset})
    return {"task_id": wf, "status": "valid", "blocked": hits, "count": len(hits)}

HANDLERS = {
    "ops-comms-meeting-cost-rollup": _r_mtg, "ops-comms-zoom-attendee-join-sum": _r_zoom,
    "ops-comms-outage-customer-tier": _r_out, "ops-comms-sms-segment-gsm7-check": _r_sms,
    "ops-comms-media-inquiry-log": _r_med, "ops-comms-quarterly-biz-review": _r_qbr,
    "ops-comms-alumni-directory-optout": _r_alu, "ops-comms-conference-cfp-assign": _r_cfp,
    "ops-comms-social-queue-cadence": _r_soc, "ops-comms-vendor-incident-notify": _r_vin,
    "ops-comms-onboarding-buddy-match": _r_bud, "ops-comms-hackathon-team-check": _r_hak,
    "ops-comms-beta-feedback-dedupe": _r_bet, "ops-comms-donor-thankyou-tier": _r_don,
    "ops-comms-podcast-sponsor-reads": _r_pod, "ops-comms-event-badge-print-qa": _r_bdg,
    "ops-comms-slack-retention-policy": _r_slk, "ops-comms-volunteer-shift-sms": _r_vol,
    "ops-comms-investor-update-metrics": _r_invu, "ops-comms-forum-spam-domain-ban": _r_spm,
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
