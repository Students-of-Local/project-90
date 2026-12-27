#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sql-rls-policy-gen": ('table_name', 'tenant_col', 'ops'),
    "sw-api-cache-stampede-ttl-jitter": ('ns', 'ttl_s', 'jitter_pct'),
    "sw-api-msgpack-cbor-schema-check": ('key_kind', 'sorted_ok'),
    "sw-api-openapi-sdk-operationid": ('op_ids',),
    "board-kpi-packet-json": ('cash', 'burn'),
    "conference-sponsor-roi": ('spend', 'leads', 'pipeline'),
    "hr-biz-background-vendor-sla": ('days_list', 'sla_max'),
    "hr-biz-conference-l-and-d-roi": ('claims', 'cap'),
    "hr-biz-rpo-recruiter-sla-invoice": ('hires', 'target', 'retainer'),
    "hr-biz-vendor-coi-staffing-audit": ('has_wc', 'has_gl', 'has_cyber'),
    "inventory-reorder-alert": ('on_hand', 'reorder_pt', 'order_qty'),
    "onet-8030-monitor-operations-standards-sound-image": ('lumen_ok', 'audio_db'),
    "retainer-hours-burn-report": ('cap_hr', 'logged_hr', 'rate'),
    "saas-seat-trueup-calc": ('active_seats', 'base_seats', 'unit_price'),
    "onet-16067-use-computer-aided-design-cad": ('nodes_n', 'links_n'),
    "onet-18982-prepare-detailed-network-specifications-diagrams": ('vlans', 'uplink_g'),
    "sec-aws-dynamodb-capacity": ('rcu', 'wcu'),
    "sec-cloud-quota-headroom": ('used', 'limit'),
    "sec-cloud-ri-savings-plan": ('min_hr', 'avg_hr'),
    "sec-datadog-metric-cardinality": ('cards',),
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



def _r_rls(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tn, tc, op = f["table_name"], f["tenant_col"], _plist(f["ops"])
    if not _ok_text(tn) or not _ok_text(tc) or not op:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "table_name": tn.strip(), "policy_n": len(op)}

def _r_ttl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ns, t, j = f["ns"], f["ttl_s"], f["jitter_pct"]
    if not _ok_text(ns) or type(t) is not int or type(j) is not int or t <= 0 or not (0 <= j <= 50):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "ns": ns.strip(), "max_ttl": t + (t * j) // 100}

def _r_cbor(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kk, so = f["key_kind"], f["sorted_ok"]
    if kk not in ("int", "text") or type(so) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "canonical": kk == "int" and so}

def _r_op(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    os_ = _plist(f["op_ids"])
    if not os_:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "dup_n": len(os_) - len(set(os_)), "unique_ok": len(os_) == len(set(os_))}

def _r_kpi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    c, b = f["cash"], f["burn"]
    if type(c) is not int or type(b) is not int or c < 0 or b <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "runway_mo": c // b}

def _r_roi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, ld, pl = f["spend"], f["leads"], f["pipeline"]
    if any(type(x) is not int or x < 0 for x in (sp, ld, pl)) or ld == 0 or sp == 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "cpl": sp // ld, "roi_x": pl // sp}

def _r_bg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, mx = _pints(f["days_list"]), f["sla_max"]
    if not ds or type(mx) is not int or mx <= 0:
        return _inv(wf)
    late = sum(1 for d in ds if d > mx)
    return {"task_id": wf, "status": "valid", "late_n": late, "sla_ok": late == 0}

def _r_ld(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cl, cp = _pints(f["claims"]), f["cap"]
    if not cl or type(cp) is not int or cp <= 0:
        return _inv(wf)
    tot = sum(cl)
    return {"task_id": wf, "status": "valid", "total": tot, "over_cap": tot > cp}

def _r_rpo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h, t, r = f["hires"], f["target"], f["retainer"]
    if any(type(x) is not int or x < 0 for x in (h, t, r)):
        return _inv(wf)
    adj = 1000 if h >= t else -1000
    return {"task_id": wf, "status": "valid", "net_fee": r + adj}

def _r_coi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, g, c = f["has_wc"], f["has_gl"], f["has_cyber"]
    if any(type(x) is not bool for x in (w, g, c)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "po_release": w and g and c}

def _r_invr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    oh, rp, oq = f["on_hand"], f["reorder_pt"], f["order_qty"]
    if any(type(x) is not int or x < 0 for x in (oh, rp, oq)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "reorder": oh < rp, "qty": oq if oh < rp else 0}

def _r_proj(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lm, db = f["lumen_ok"], f["audio_db"]
    if type(lm) is not bool or type(db) is not int:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "av_ok": lm and (-24 <= db <= -12)}

def _r_ret(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cp, lg, rt = f["cap_hr"], f["logged_hr"], f["rate"]
    if any(type(x) is not int or x < 0 for x in (cp, lg, rt)):
        return _inv(wf)
    ov = max(0, lg - cp)
    return {"task_id": wf, "status": "valid", "overage_hr": ov, "overage_fee": ov * rt}

def _r_seat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, bs, up = f["active_seats"], f["base_seats"], f["unit_price"]
    if any(type(x) is not int or x < 0 for x in (ac, bs, up)):
        return _inv(wf)
    ex = max(0, ac - bs)
    return {"task_id": wf, "status": "valid", "extra_seats": ex, "trueup_amt": ex * up}

def _r_cad(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nn, ln = f["nodes_n"], f["links_n"]
    if type(nn) is not int or type(ln) is not int or nn <= 0 or ln < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "nodes_n": nn, "redundant": ln >= nn}

def _r_net(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vl, ug = _pints(f["vlans"]), f["uplink_g"]
    if not vl or type(ug) is not int or ug <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "vlan_n": len(set(vl)), "uplink_g": ug}

def _r_ddb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    r, w = f["rcu"], f["wcu"]
    if type(r) is not int or type(w) is not int or r < 0 or w < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_units": r + w}

def _r_quo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    u, lm = f["used"], f["limit"]
    if type(u) is not int or type(lm) is not int or u < 0 or lm <= 0:
        return _inv(wf)
    pct = (u * 100) // lm
    return {"task_id": wf, "status": "valid", "util_pct": pct, "alert": pct > 80}

def _r_sp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mn, av = f["min_hr"], f["avg_hr"]
    if type(mn) is not int or type(av) is not int or mn < 0 or av < mn:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_commit": mn, "headroom": av - mn}

def _r_card(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _pints(f["cards"])
    if not cs or any(c <= 0 for c in cs):
        return _inv(wf)
    prod = 1
    for c in cs:
        prod *= c
    return {"task_id": wf, "status": "valid", "series_n": prod, "high_card": prod > 10000}

HANDLERS = {
    "sql-rls-policy-gen": _r_rls,
    "sw-api-cache-stampede-ttl-jitter": _r_ttl,
    "sw-api-msgpack-cbor-schema-check": _r_cbor,
    "sw-api-openapi-sdk-operationid": _r_op,
    "board-kpi-packet-json": _r_kpi,
    "conference-sponsor-roi": _r_roi,
    "hr-biz-background-vendor-sla": _r_bg,
    "hr-biz-conference-l-and-d-roi": _r_ld,
    "hr-biz-rpo-recruiter-sla-invoice": _r_rpo,
    "hr-biz-vendor-coi-staffing-audit": _r_coi,
    "inventory-reorder-alert": _r_invr,
    "onet-8030-monitor-operations-standards-sound-image": _r_proj,
    "retainer-hours-burn-report": _r_ret,
    "saas-seat-trueup-calc": _r_seat,
    "onet-16067-use-computer-aided-design-cad": _r_cad,
    "onet-18982-prepare-detailed-network-specifications-diagrams": _r_net,
    "sec-aws-dynamodb-capacity": _r_ddb,
    "sec-cloud-quota-headroom": _r_quo,
    "sec-cloud-ri-savings-plan": _r_sp,
    "sec-datadog-metric-cardinality": _r_card,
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
