#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-general-ops-02 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

FX_USD_CENTS = {"USD": 100, "EUR": 108, "GBP": 127, "CAD": 73, "INR": 1}


def _txt(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _nn(v: Any) -> bool:
    return type(v) is int and v >= 0


def _pipe(v: Any) -> list[str] | None:
    if not _txt(v): return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps else None


def _ints(v: Any) -> list[int] | None:
    ps = _pipe(v)
    if ps is None: return None
    out = []
    for p in ps:
        if not re.fullmatch(r"[0-9]+", p): return None
        out.append(int(p))
    return out


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}


def _r_vto(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, m = f.get("vto_hrs"), f.get("max_hrs")
    if not _nn(v) or not _pos(m): return _bad(wf)
    return {"task_id": wf, "status": "valid", "eligible_hrs": min(v, m), "over_cap": v > m}


def _r_gift(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g = f.get("gift_cents")
    if not _nn(g): return _bad(wf)
    return {"task_id": wf, "status": "valid", "within_25": g <= 2500, "within_75": g <= 7500}


def _r_lockers(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    t, a = _pipe(f.get("term_ids")), _pipe(f.get("assigned_ids"))
    if t is None or a is None: return _bad(wf)
    reclaim = sorted(set(t) & set(a))
    return {"task_id": wf, "status": "valid", "reclaim_ids": reclaim, "count": len(reclaim)}


def _r_fx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    c, u = f.get("currency"), f.get("amount_units")
    if not _txt(c) or not _nn(u): return _bad(wf)
    cu = c.strip().upper()
    if cu not in FX_USD_CENTS: return _bad(wf)
    return {"task_id": wf, "status": "valid", "usd_cents": u * FX_USD_CENTS[cu]}


def _r_shift_diff(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hc, dc = f.get("headcount"), f.get("diff_cents_hr")
    if not _nn(hc) or not _nn(dc): return _bad(wf)
    return {"task_id": wf, "status": "valid", "annual_cents": hc * dc * 2080}


def _r_escheat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, dm = f.get("age_days"), f.get("dormancy_days")
    if not _nn(ag) or not _pos(dm): return _bad(wf)
    return {"task_id": wf, "status": "valid", "stale_90d": ag > 90, "escheat_due": ag >= dm}


def _r_eib(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _pipe(f.get("ref_ids"))
    if rs is None: return _bad(wf)
    bad = sum(1 for x in rs if not re.fullmatch(r"[A-Z]{2,4}-[0-9]+", x))
    return {"task_id": wf, "status": "valid", "count": len(rs), "bad_count": bad}


def _r_piia(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, w = f.get("has_piia"), f.get("has_w9")
    if type(p) is not bool or type(w) is not bool: return _bad(wf)
    return {"task_id": wf, "status": "valid", "cleared": p and w}


def _r_dup_bank(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs = _pipe(f.get("acct_hashes"))
    if hs is None: return _bad(wf)
    dups = len(hs) - len(set(hs))
    return {"task_id": wf, "status": "valid", "dup_count": dups, "flagged": dups > 0}


def _r_karakeep(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _ints(f.get("status_codes"))
    if cs is None: return _bad(wf)
    dead = sum(1 for c in cs if c >= 400)
    return {"task_id": wf, "status": "valid", "total": len(cs), "dead_count": dead}


def _r_homelab_dag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es = _pipe(f.get("edges"))
    if es is None: return _bad(wf)
    adj: dict[str, list[str]] = {}
    for e in es:
        ps = e.split(":")
        if len(ps) != 2 or not ps[0].strip() or not ps[1].strip(): return _bad(wf)
        adj.setdefault(ps[0].strip(), []).append(ps[1].strip())
    state: dict[str, int] = {}
    def dfs(u: str) -> bool:
        state[u] = 1
        for v in adj.get(u, []):
            st = state.get(v, 0)
            if st == 1 or (st == 0 and dfs(v)): return True
        state[u] = 2
        return False
    cyc = any(state.get(k, 0) == 0 and dfs(k) for k in list(adj.keys()))
    return {"task_id": wf, "status": "valid", "edge_count": len(es), "has_cycle": cyc}


def _r_iot_fw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mac, port = f.get("mac_addr"), f.get("port")
    if not _txt(mac) or not _pos(port) or port > 65535: return _bad(wf)
    s = mac.strip().lower()
    if not re.fullmatch(r"([0-9a-f]{2}:){5}[0-9a-f]{2}", s): return _bad(wf)
    return {"task_id": wf, "status": "valid", "mac": s, "port": port, "lan_only": True}


def _r_power_seq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ws, mx = _ints(f.get("watts_list")), f.get("max_watts")
    if ws is None or not _pos(mx): return _bad(wf)
    tot = sum(ws)
    return {"task_id": wf, "status": "valid", "total_watts": tot, "stagger_needed": tot > mx}


def _r_dairy_tmr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    af, dm = f.get("as_fed_kg"), f.get("dm_pct")
    if not _nn(af) or not _nn(dm) or dm > 100: return _bad(wf)
    return {"task_id": wf, "status": "valid", "dm_kg_x10": af * dm // 10}


def _r_milk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lb, sc = f.get("lbs"), f.get("scc_k")
    if not _nn(lb) or not _nn(sc): return _bad(wf)
    return {"task_id": wf, "status": "valid", "cwt": lb // 100, "grade_a_ok": sc <= 750}


def _r_swine(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hc, ce = f.get("head_count"), f.get("cfm_each")
    if not _nn(hc) or not _pos(ce): return _bad(wf)
    return {"task_id": wf, "status": "valid", "min_cfm": hc * ce}


def _r_timber(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    db, lg = f.get("dbh_in"), f.get("logs")
    if not _pos(db) or not _pos(lg): return _bad(wf)
    return {"task_id": wf, "status": "valid", "est_bf": db * db * lg // 4}


def _r_wwtp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    inf, eff = f.get("inf_mg"), f.get("eff_mg")
    if not _pos(inf) or not _nn(eff) or eff > inf: return _bad(wf)
    rem_pct = (inf - eff) * 100 // inf
    return {"task_id": wf, "status": "valid", "removal_pct": rem_pct, "compliant": rem_pct >= 85}


def _r_msgp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    qv, lv = _ints(f.get("qtr_vals")), f.get("limit_val")
    if qv is None or len(qv) != 4 or not _pos(lv): return _bad(wf)
    avg = sum(qv) // 4
    return {"task_id": wf, "status": "valid", "avg": avg, "exceeds": avg > lv}


def _r_316b(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gp, sq = f.get("gpm"), f.get("open_sqft")
    if not _nn(gp) or not _pos(sq): return _bad(wf)
    # 1 cfs = 448.831 gpm; compare fps <= 0.5 using integer math: gpm * 1000 <= open_sqft * 224415
    ok = gp * 1000 <= sq * 224415
    return {"task_id": wf, "status": "valid", "compliant": ok}


REQUIRED: dict[str, list[str]] = {
    "hr-biz-corp-volunteer-pto-match": ["vto_hrs", "max_hrs"],
    "hr-biz-employee-gift-75-tax-cap": ["gift_cents"],
    "hr-biz-workplace-lockers-audit": ["term_ids", "assigned_ids"],
    "hr-biz-salary-band-currency-fx": ["currency", "amount_units"],
    "hr-biz-shift-differential-budget": ["headcount", "diff_cents_hr"],
    "hr-biz-unclaimed-paycheck-escheat": ["age_days", "dormancy_days"],
    "hr-biz-workday-hris-import-lint": ["ref_ids"],
    "hr-biz-contractor-ndas-ip-gate": ["has_piia", "has_w9"],
    "hr-biz-shared-bank-acct-payroll": ["acct_hashes"],
    "sec-karakeep-hoarder-export": ["status_codes"],
    "sec-homelab-runbook-recovery": ["edges"],
    "sec-home-iot-subnet-firewall": ["mac_addr", "port"],
    "sec-homelab-power-seq-boot": ["watts_list", "max_watts"],
    "mfg-dairy-tmr-ration-dm-nel-bal": ["as_fed_kg", "dm_pct"],
    "mfg-dairy-milk-check-component": ["lbs", "scc_k"],
    "mfg-swine-phase-lysine-vent-cfm": ["head_count", "cfm_each"],
    "mfg-timber-cruise-prism-bf-calc": ["dbh_in", "logs"],
    "mfg-wwtp-bod-tss-85pct-removal": ["inf_mg", "eff_mg"],
    "mfg-msgp-stormwater-benchmark-qa": ["qtr_vals", "limit_val"],
    "mfg-cwa-316b-intake-screen-fps": ["gpm", "open_sqft"],
}

HANDLERS = {
    "hr-biz-corp-volunteer-pto-match": _r_vto,
    "hr-biz-employee-gift-75-tax-cap": _r_gift,
    "hr-biz-workplace-lockers-audit": _r_lockers,
    "hr-biz-salary-band-currency-fx": _r_fx,
    "hr-biz-shift-differential-budget": _r_shift_diff,
    "hr-biz-unclaimed-paycheck-escheat": _r_escheat,
    "hr-biz-workday-hris-import-lint": _r_eib,
    "hr-biz-contractor-ndas-ip-gate": _r_piia,
    "hr-biz-shared-bank-acct-payroll": _r_dup_bank,
    "sec-karakeep-hoarder-export": _r_karakeep,
    "sec-homelab-runbook-recovery": _r_homelab_dag,
    "sec-home-iot-subnet-firewall": _r_iot_fw,
    "sec-homelab-power-seq-boot": _r_power_seq,
    "mfg-dairy-tmr-ration-dm-nel-bal": _r_dairy_tmr,
    "mfg-dairy-milk-check-component": _r_milk,
    "mfg-swine-phase-lysine-vent-cfm": _r_swine,
    "mfg-timber-cruise-prism-bf-calc": _r_timber,
    "mfg-wwtp-bod-tss-85pct-removal": _r_wwtp,
    "mfg-msgp-stormwater-benchmark-qa": _r_msgp,
    "mfg-cwa-316b-intake-screen-fps": _r_316b,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None or fields[k] == ""]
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
        print("FIX: empty input"); return 1
    try: obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON"); return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object"); return 1
    out = render_payload(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
