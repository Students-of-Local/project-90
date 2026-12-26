#!/usr/bin/env python3
"""Deterministic renderer for n93-hr-ops-03 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "hr-cobra-open-enrollment-rights": ('qb_ids', 'notified_ids'),
    "hr-cobra-ach-autopay-nsf-grace": ('due_c', 'paid_c'),
    "hr-ada-interactive-process-log": ('days_open', 'sla_days'),
    "hr-workers-comp-light-duty-pay": ('pre_c', 'curr_c'),
    "hr-ada-medical-privacy-segreg": ('med_docs', 'seg_docs'),
    "hr-vets-4212-contractor-rollup": ('headcounts',),
    "hr-ca-paydata-sb973-quartiles": ('wages_c',),
    "hr-il-eprc-pay-cert-audit": ('ee_count', 'filed'),
    "hr-safety-harassment-train-cad": ('req_ids', 'done_ids'),
    "hr-workers-comp-loss-run-tie": ('wc_ids', 'osha_ids'),
    "hr-perf-pip-30-60-90-tracker": ('check_days', 'cap_days'),
    "hr-perf-promotion-gate-audit": ('tenure_mo', 'rating'),
    "hr-comp-market-band-aging-geo": ('p50_c', 'age_pct'),
    "hr-perf-new-mgr-90d-upward-check": ('new_mgrs', 'trained'),
    "hr-comp-retention-bonus-tranche": ('total_c', 'tranches'),
    "hr-org-span-outlier-audit": ('spans',),
    "hr-org-matrix-dotted-cycle": ('edges',),
    "hr-org-inactive-mgr-orphans": ('mgr_refs', 'active_mgrs'),
    "hr-org-succession-bench-matrix": ('roles', 'covered'),
    "hr-analytics-90d-early-attrition": ('term_days',),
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



def _has_cycle(edges: list[str]) -> bool | None:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for e in edges:
        if ">" not in e or e.count(">") != 1:
            return None
        u, v = e.split(">", 1)
        u, v = u.strip(), v.strip()
        if not u or not v:
            return None
        adj.setdefault(u, []).append(v)
        nodes.add(u)
        nodes.add(v)
    color: dict[str, int] = {}
    for start in sorted(nodes):
        if color.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        color[start] = 1
        while stack:
            node, idx = stack[-1]
            nbrs = adj.get(node, [])
            if idx < len(nbrs):
                stack[-1] = (node, idx + 1)
                nb = nbrs[idx]
                st = color.get(nb, 0)
                if st == 1:
                    return True
                if st == 0:
                    color[nb] = 1
                    stack.append((nb, 0))
            else:
                color[node] = 2
                stack.pop()
    return False

def _r_oe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    q, n = _plist(f["qb_ids"]), _plist(f["notified_ids"])
    if q is None or n is None: return _inv(wf)
    ms = sorted(set(q) - set(n))
    return {"task_id": wf, "status": "valid", "missing": ms, "compliant": not ms}

def _r_nsf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    du, pd = f["due_c"], f["paid_c"]
    if type(du) is not int or type(pd) is not int or du <= 0 or pd < 0: return _inv(wf)
    sh = max(0, du - pd)
    insig = (sh <= 5000) or (sh * 10 <= du)
    return {"task_id": wf, "status": "valid", "shortfall_c": sh, "insignificant": insig}

def _r_ada(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    do, sd = _pints(f["days_open"]), f["sla_days"]
    if do is None or type(sd) is not int or sd <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "overdue": sum(1 for d in do if d > sd)}

def _r_wc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, cr = f["pre_c"], f["curr_c"]
    if type(pr) is not int or type(cr) is not int or pr < 0 or cr < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "diff_c": max(0, pr - cr)}

def _r_seg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    md, sd = _plist(f["med_docs"]), _plist(f["seg_docs"])
    if md is None or sd is None: return _inv(wf)
    ms = sorted(set(md) - set(sd))
    return {"task_id": wf, "status": "valid", "unsegregated": ms, "ok": not ms}

def _r_vets(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hc = _pints(f["headcounts"])
    if hc is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "total": sum(hc), "groups": len(hc)}

def _r_sb973(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wg = _pints(f["wages_c"])
    if wg is None: return _inv(wf)
    sw = sorted(wg)
    return {"task_id": wf, "status": "valid", "median_c": sw[len(sw) // 2], "count": len(sw)}

def _r_eprc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ec, fl = f["ee_count"], f["filed"]
    if type(ec) is not int or ec < 0 or type(fl) is not bool: return _inv(wf)
    req = ec >= 100
    return {"task_id": wf, "status": "valid", "required": req, "compliant": (not req) or fl}

def _r_tr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, dn = _plist(f["req_ids"]), _plist(f["done_ids"])
    if rq is None or dn is None: return _inv(wf)
    ms = sorted(set(rq) - set(dn))
    return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}

def _r_lr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wc, os_l = _plist(f["wc_ids"]), _plist(f["osha_ids"])
    if wc is None or os_l is None: return _inv(wf)
    ms = sorted(set(wc) - set(os_l))
    return {"task_id": wf, "status": "valid", "unreported": ms, "ok": not ms}

def _r_pip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd, cp = _pints(f["check_days"]), f["cap_days"]
    if cd is None or type(cp) is not int or cp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "overdue": sum(1 for d in cd if d > cp)}

def _r_pro(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tn, rt = f["tenure_mo"], f["rating"]
    if type(tn) is not int or type(rt) is not int or tn < 0 or not (1 <= rt <= 5): return _inv(wf)
    return {"task_id": wf, "status": "valid", "eligible": (tn >= 12 and rt >= 4)}

def _r_bnd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p5, ap = f["p50_c"], f["age_pct"]
    if type(p5) is not int or type(ap) is not int or p5 <= 0 or not (0 <= ap <= 25): return _inv(wf)
    return {"task_id": wf, "status": "valid", "new_p50_c": p5 + (p5 * ap) // 100}

def _r_nm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nm, tr = _plist(f["new_mgrs"]), _plist(f["trained"])
    if nm is None or tr is None: return _inv(wf)
    ms = sorted(set(nm) - set(tr))
    return {"task_id": wf, "status": "valid", "untrained": ms, "ok": not ms}

def _r_ret(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tc, tr = f["total_c"], f["tranches"]
    if type(tc) is not int or type(tr) is not int or tc < 0 or tr <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "per_tranche_c": tc // tr}

def _r_spn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp = _pints(f["spans"])
    if sp is None: return _inv(wf)
    out = sum(1 for x in sp if x < 3 or x > 12)
    return {"task_id": wf, "status": "valid", "outliers": out}

def _r_cyc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ed = _plist(f["edges"])
    if ed is None: return _inv(wf)
    hc = _has_cycle(ed)
    if hc is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "has_cycle": hc, "edge_count": len(ed)}

def _r_orp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mr, am = _plist(f["mgr_refs"]), _plist(f["active_mgrs"])
    if mr is None or am is None: return _inv(wf)
    bad = sorted(set(mr) - set(am))
    return {"task_id": wf, "status": "valid", "orphans": bad, "ok": not bad}

def _r_suc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rl, cv = _plist(f["roles"]), _plist(f["covered"])
    if rl is None or cv is None: return _inv(wf)
    ms = sorted(set(rl) - set(cv))
    return {"task_id": wf, "status": "valid", "gaps": ms, "ready": not ms}

def _r_att(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    td = _pints(f["term_days"])
    if td is None: return _inv(wf)
    e90 = sum(1 for d in td if d <= 90)
    return {"task_id": wf, "status": "valid", "early_90d": e90, "total": len(td)}

HANDLERS = {
    "hr-cobra-open-enrollment-rights": _r_oe,
    "hr-cobra-ach-autopay-nsf-grace": _r_nsf,
    "hr-ada-interactive-process-log": _r_ada,
    "hr-workers-comp-light-duty-pay": _r_wc,
    "hr-ada-medical-privacy-segreg": _r_seg,
    "hr-vets-4212-contractor-rollup": _r_vets,
    "hr-ca-paydata-sb973-quartiles": _r_sb973,
    "hr-il-eprc-pay-cert-audit": _r_eprc,
    "hr-safety-harassment-train-cad": _r_tr,
    "hr-workers-comp-loss-run-tie": _r_lr,
    "hr-perf-pip-30-60-90-tracker": _r_pip,
    "hr-perf-promotion-gate-audit": _r_pro,
    "hr-comp-market-band-aging-geo": _r_bnd,
    "hr-perf-new-mgr-90d-upward-check": _r_nm,
    "hr-comp-retention-bonus-tranche": _r_ret,
    "hr-org-span-outlier-audit": _r_spn,
    "hr-org-matrix-dotted-cycle": _r_cyc,
    "hr-org-inactive-mgr-orphans": _r_orp,
    "hr-org-succession-bench-matrix": _r_suc,
    "hr-analytics-90d-early-attrition": _r_att,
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
