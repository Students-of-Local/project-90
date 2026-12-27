#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-03 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sec-elastic-shard-sizing": ('daily_gb', 'ret_days'),
    "sec-fly-toml-config-lint": ('int_port', 'has_hc'),
    "sec-gcp-gke-nodepool-binpack": ('pod_cpu', 'node_cpu'),
    "sec-gcp-org-policy-audit": ('policies', 'enforced'),
    "community-mod-log-rollup": ('actions', 'rule_code'),
    "event-run-of-show": ('durs_min', 'buffer_min'),
    "poll-results-tally": ('votes', 'quorum'),
    "rsvp-headcount-rollup": ('yes_cnt', 'diet_list'),
    "support-routing": ('sev', 'area'),
    "mfg-concrete-cylinder-aci318-qa": ('spec_psi', 'avg_psi'),
    "mfg-nec220-service-demand-load": ('va_total', 'volts'),
    "mfg-rfi-aging-cost-impact-log": ('open_days', 'sla_days'),
    "mfg-rpz-backflow-test-log-qa": ('diff_psi', 'asm_type'),
    "onet-875-issue-permits-construction-relocation-demolition": ('permit_type', 'fee_usd'),
    "onet-878-monitor-installation-plumbing-wiring-equipment": ('trade', 'pass_chk'),
    "onet-883-examine-orders-converse-equipment-detect": ('wo_id', 'fault_code'),
    "onet-892-maintain-equipment-logs-record-performance": ('unit_id', 'status_tag'),
    "onet-15228-maintain-archive-images-photos-previous": ('asset_cnt', 'tagged'),
    "onet-6883-create-two-dimensional-three-dimensional": ('dim_mode', 'frames'),
    "ops-docs-image-orphan-unused": ('refs', 'assets'),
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



def _r_es(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gb, rd = f["daily_gb"], f["ret_days"]
    if type(gb) is not int or type(rd) is not int or gb <= 0 or rd <= 0: return _inv(wf)
    tot = gb * rd
    return {"task_id": wf, "status": "valid", "total_gb": tot, "shards": max(1, (tot + 29) // 30)}

def _r_fly(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pt, hc = f["int_port"], f["has_hc"]
    if type(pt) is not int or not (1 <= pt <= 65535) or type(hc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "int_port": pt, "ready": hc}

def _r_gke(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pc, nc = f["pod_cpu"], f["node_cpu"]
    if type(pc) is not int or type(nc) is not int or pc <= 0 or nc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "nodes_min": max(1, (pc + nc - 1) // nc)}

def _r_gcp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, ef = _plist(f["policies"]), f["enforced"]
    if not ps or type(ef) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "policy_cnt": len(ps), "baseline_ok": ef}

def _r_mod(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, rc = _plist(f["actions"]), f["rule_code"]
    if not ac or not _ok_text(rc): return _inv(wf)
    return {"task_id": wf, "status": "valid", "action_cnt": len(ac), "rule": rc.strip().upper()}

def _r_ros(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, bf = _pints(f["durs_min"]), f["buffer_min"]
    if not ds or type(bf) is not int or bf < 0 or any(d <= 0 for d in ds): return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_min": sum(ds) + bf * max(0, len(ds) - 1), "cues": len(ds)}

def _r_poll(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vs, q = _pints(f["votes"]), f["quorum"]
    if not vs or type(q) is not int or q <= 0: return _inv(wf)
    tot = sum(vs)
    return {"task_id": wf, "status": "valid", "total_votes": tot, "quorum_met": tot >= q}

def _r_rsvp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    yc, dl = f["yes_cnt"], _plist(f["diet_list"])
    if type(yc) is not int or yc < 0 or not dl: return _inv(wf)
    return {"task_id": wf, "status": "valid", "attending": yc, "diet_cnt": len(dl)}

def _r_sup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sv, ar = f["sev"], f["area"]
    if sv not in ("P1", "P2", "P3") or not _ok_text(ar): return _inv(wf)
    sla = {"P1": 1, "P2": 4, "P3": 24}[sv]
    return {"task_id": wf, "status": "valid", "queue": ar.strip().lower(), "sla_hrs": sla}

def _r_aci(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, ap = f["spec_psi"], f["avg_psi"]
    if type(sp) is not int or type(ap) is not int or sp <= 0 or ap <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "margin_psi": ap - sp, "pass_aci": ap >= sp}

def _r_nec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    va, v = f["va_total"], f["volts"]
    if type(va) is not int or type(v) is not int or va < 0 or v <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "amps": (va + v - 1) // v}

def _r_rfi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    od, sd = f["open_days"], f["sla_days"]
    if type(od) is not int or type(sd) is not int or od < 0 or sd <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "overdue": od > sd, "over_days": max(0, od - sd)}

def _r_rpz(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, at = f["diff_psi"], f["asm_type"]
    if type(dp) is not int or dp < 0 or at not in ("RPZ", "DCVA"): return _inv(wf)
    thresh = 5 if at == "RPZ" else 1
    return {"task_id": wf, "status": "valid", "asm_type": at, "pass_test": dp >= thresh}

def _r_perm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pt, fu = f["permit_type"], f["fee_usd"]
    if pt not in ("build", "demo", "occ") or type(fu) is not int or fu < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "permit_type": pt, "fee_usd": fu}

def _r_mon(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tr, pc = f["trade"], f["pass_chk"]
    if tr not in ("plumb", "elec", "mech") or type(pc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "trade": tr, "approved": pc}

def _r_wo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wi, fc = f["wo_id"], f["fault_code"]
    if not _ok_text(wi) or not _ok_text(fc): return _inv(wf)
    return {"task_id": wf, "status": "valid", "wo_id": wi.strip().upper(), "fault": fc.strip().upper()}

def _r_eq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ui, st = f["unit_id"], f["status_tag"]
    if not _ok_text(ui) or st not in ("ok", "repair", "cal"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "unit": ui.strip().upper(), "needs_action": st != "ok"}

def _r_arc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, tg = f["asset_cnt"], f["tagged"]
    if type(ac) is not int or ac < 0 or type(tg) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "asset_cnt": ac, "indexed": tg}

def _r_dim(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, fr = f["dim_mode"], f["frames"]
    if dm not in ("2D", "3D") or type(fr) is not int or fr <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dim_mode": dm, "frames": fr}

def _r_img(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rf, as_ = _plist(f["refs"]), _plist(f["assets"])
    if not rf or not as_: return _inv(wf)
    rset, aset = set(rf), set(as_)
    return {"task_id": wf, "status": "valid", "broken_cnt": len(rset - aset), "orphan_cnt": len(aset - rset)}

HANDLERS = {
    "sec-elastic-shard-sizing": _r_es,
    "sec-fly-toml-config-lint": _r_fly,
    "sec-gcp-gke-nodepool-binpack": _r_gke,
    "sec-gcp-org-policy-audit": _r_gcp,
    "community-mod-log-rollup": _r_mod,
    "event-run-of-show": _r_ros,
    "poll-results-tally": _r_poll,
    "rsvp-headcount-rollup": _r_rsvp,
    "support-routing": _r_sup,
    "mfg-concrete-cylinder-aci318-qa": _r_aci,
    "mfg-nec220-service-demand-load": _r_nec,
    "mfg-rfi-aging-cost-impact-log": _r_rfi,
    "mfg-rpz-backflow-test-log-qa": _r_rpz,
    "onet-875-issue-permits-construction-relocation-demolition": _r_perm,
    "onet-878-monitor-installation-plumbing-wiring-equipment": _r_mon,
    "onet-883-examine-orders-converse-equipment-detect": _r_wo,
    "onet-892-maintain-equipment-logs-record-performance": _r_eq,
    "onet-15228-maintain-archive-images-photos-previous": _r_arc,
    "onet-6883-create-two-dimensional-three-dimensional": _r_dim,
    "ops-docs-image-orphan-unused": _r_img,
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
