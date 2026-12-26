#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n91-cloud-sec-01 (20 K8s/mesh/SecOps workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

INT_RE = re.compile(r"^-?[0-9]+$")


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_txt(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not any(ord(c) < 32 or ord(c) == 127 or unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _rows(s: Any) -> list[list[str]] | None:
    if not _is_txt(s):
        return None
    out = []
    for p in s.split("|"):
        p = p.strip()
        if p:
            cols = [c.strip() for c in p.split(":")]
            if any(not c for c in cols):
                return None
            out.append(cols)
    return out if out else None


def _csv(s: Any) -> list[str] | None:
    if not _is_txt(s):
        return None
    xs = [p.strip() for p in s.split(",") if p.strip()]
    return xs if xs else None


def _pint(s: str) -> int | None:
    s = s.strip()
    return int(s) if INT_RE.fullmatch(s) else None


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}


def _r_gitleaks(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("leaks"))
    if rs is None or any(len(r) != 2 or r[1] not in ("rot", "open") for r in rs):
        return _bad(wf)
    act = sorted(r[0] for r in rs if r[1] == "open")
    return {"task_id": wf, "status": "valid", "active_count": len(act), "active_ids": act, "clean": len(act) == 0}


def _r_cve(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cvss, epss, kev = f.get("cvss_x10"), f.get("epss_bp"), f.get("in_kev")
    if not _is_int(cvss) or not _is_int(epss) or type(kev) is not bool or cvss < 0 or cvss > 100 or epss < 0 or epss > 10000:
        return _bad(wf)
    tier = "p0" if (kev or cvss >= 90) else ("p1" if (cvss >= 70 or epss >= 5000) else "p2")
    return {"task_id": wf, "status": "valid", "tier": tier, "kev_flag": kev, "sla_days": 7 if tier == "p0" else (30 if tier == "p1" else 90)}


def _r_flow(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("flows"))
    if rs is None:
        return _bad(wf)
    rej = []
    for r in rs:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        cnt = _pint(r[1])
        if cnt is None or cnt < 0:
            return _bad(wf)
        rej.append((cnt, r[0]))
    rej.sort(key=lambda x: (-x[0], x[1]))
    return {"task_id": wf, "status": "valid", "src_count": len(rej), "top_src": rej[0][1], "top_rejects": rej[0][0]}


def _r_win4625(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ev = _csv(f.get("events"))
    if ev is None or any(e not in ("4624", "4625", "4740") for e in ev):
        return _bad(wf)
    fails = ev.count("4625")
    locks = ev.count("4740")
    return {"task_id": wf, "status": "valid", "fail_count": fails, "lockout_count": locks, "locked_out": locks > 0}


def _r_ingress(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    th = _csv(f.get("tls_hosts"))
    rh = _csv(f.get("rule_hosts"))
    if th is None or rh is None:
        return _bad(wf)
    unc = sorted(set(rh) - set(th))
    return {"task_id": wf, "status": "valid", "uncovered_hosts": unc, "uncovered_count": len(unc), "tls_ok": len(unc) == 0}


def _r_gwapi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("backends"))
    if rs is None:
        return _bad(wf)
    tot = 0
    for r in rs:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        w = _pint(r[1])
        if w is None or w < 0:
            return _bad(wf)
        tot += w
    return {"task_id": wf, "status": "valid", "backend_count": len(rs), "weight_sum": tot, "weights_ok": tot == 100}


def _r_ephem(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req, lim = f.get("req_mib"), f.get("lim_mib")
    if not _is_int(req) or not _is_int(lim) or req < 0 or lim <= 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "headroom_mib": lim - req, "bounded_ok": req <= lim, "util_bp": (req * 10000) // lim}


def _r_cron(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pol, succ, fail = f.get("policy"), f.get("succ_hist"), f.get("fail_hist")
    if not _is_txt(pol) or pol not in ("Allow", "Forbid", "Replace") or not _is_int(succ) or not _is_int(fail) or succ < 0 or fail < 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "safe_policy": pol != "Allow", "hist_total": succ + fail, "cron_ok": (pol != "Allow" and succ >= 1 and fail >= 1)}


def _r_ds(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    has_tol, has_lim = f.get("has_toleration"), f.get("has_limits")
    if type(has_tol) is not bool or type(has_lim) is not bool:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "ds_ready": has_tol and has_lim, "missing_tol": not has_tol, "missing_lim": not has_lim}


def _r_cilium(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    eg = _csv(f.get("egress_modes"))
    if eg is None or any(x not in ("cidr", "dns", "l7", "any") for x in eg):
        return _bad(wf)
    wild = eg.count("any")
    return {"task_id": wf, "status": "valid", "rule_count": len(eg), "wildcard_egress": wild, "cilium_ok": wild == 0}


def _r_istio_vs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("routes"))
    if rs is None:
        return _bad(wf)
    wsum = 0
    for r in rs:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        w = _pint(r[1])
        if w is None or w < 0:
            return _bad(wf)
        wsum += w
    return {"task_id": wf, "status": "valid", "route_count": len(rs), "total_weight": wsum, "valid_split": wsum == 100}


def _r_istio_mtls(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("namespaces"))
    if rs is None or any(len(r) != 2 or r[1] not in ("STRICT", "PERMISSIVE", "DISABLE") for r in rs):
        return _bad(wf)
    non_strict = sorted(r[0] for r in rs if r[1] != "STRICT")
    return {"task_id": wf, "status": "valid", "non_strict_ns": non_strict, "non_strict_count": len(non_strict), "mtls_ok": len(non_strict) == 0}


def _r_helm_vals(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vkeys = _csv(f.get("val_keys"))
    tkeys = _csv(f.get("tpl_keys"))
    if vkeys is None or tkeys is None:
        return _bad(wf)
    vs, ts = set(vkeys), set(tkeys)
    return {"task_id": wf, "status": "valid", "missing_in_vals": sorted(ts - vs), "unused_in_vals": sorted(vs - ts), "parity_ok": len(ts - vs) == 0}


def _r_helm_hooks(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("hooks"))
    if rs is None:
        return _bad(wf)
    wts = []
    for r in rs:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        w = _pint(r[1])
        if w is None:
            return _bad(wf)
        wts.append((w, r[0]))
    wts.sort()
    return {"task_id": wf, "status": "valid", "hook_count": len(wts), "first_hook": wts[0][1], "last_hook": wts[-1][1]}


def _r_flux(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("deps"))
    if rs is None or any(len(r) != 2 or not r[0] or not r[1] for r in rs):
        return _bad(wf)
    self_cyc = sum(1 for r in rs if r[0] == r[1])
    return {"task_id": wf, "status": "valid", "edge_count": len(rs), "self_loops": self_cyc, "dag_clean": self_cyc == 0}


def _r_k8s_depr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    apis = _csv(f.get("api_versions"))
    if apis is None:
        return _bad(wf)
    depr = {"extensions/v1beta1", "networking.k8s.io/v1beta1", "batch/v1beta1", "policy/v1beta1"}
    hits = sorted(set(apis) & depr)
    return {"task_id": wf, "status": "valid", "deprecated_apis": hits, "deprecated_count": len(hits), "upgrade_ready": len(hits) == 0}


def _r_envoy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hc, cb = f.get("has_hc"), f.get("max_conns")
    if type(hc) is not bool or not _is_int(cb) or cb < 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "hc_enabled": hc, "cb_enabled": cb > 0, "cluster_ok": hc and cb > 0}


def _r_haproxy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("backends"))
    if rs is None or any(len(r) != 2 or r[1] not in ("httpchk", "none") for r in rs):
        return _bad(wf)
    miss = sorted(r[0] for r in rs if r[1] == "none")
    return {"task_id": wf, "status": "valid", "missing_httpchk": miss, "missing_count": len(miss), "haproxy_ok": len(miss) == 0}


def _r_grpc_to(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    caller, gw, svc = f.get("caller_ms"), f.get("gw_ms"), f.get("svc_ms")
    if not all(_is_int(x) and x > 0 for x in (caller, gw, svc)):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "budget_ok": (caller >= gw and gw >= svc), "margin_ms": caller - svc}


def _r_ipam(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cap, used = f.get("subnet_ips"), f.get("leased_ips")
    if not _is_int(cap) or not _is_int(used) or cap <= 0 or used < 0 or used > cap:
        return _bad(wf)
    ubp = (used * 10000) // cap
    return {"task_id": wf, "status": "valid", "free_ips": cap - used, "util_bp": ubp, "alert_80": ubp >= 8000}


REQUIRED: dict[str, list[str]] = {
    "sec-git-history-secret-triage": ["leaks"],
    "sec-cve-epss-prioritize": ["cvss_x10", "epss_bp", "in_kev"],
    "sec-vpc-flowlog-reject-top": ["flows"],
    "sec-windows-4625-lockout": ["events"],
    "sec-k8s-ingress-tls-host-map": ["tls_hosts", "rule_hosts"],
    "sec-k8s-gwapi-httproute-lint": ["backends"],
    "sec-k8s-ephemeral-storage-cap": ["req_mib", "lim_mib"],
    "sec-k8s-cronjob-concurrency": ["policy", "succ_hist", "fail_hist"],
    "sec-k8s-daemonset-toleration": ["has_toleration", "has_limits"],
    "sec-k8s-cilium-netpol-lint": ["egress_modes"],
    "sec-istio-virtualservice-lint": ["routes"],
    "sec-istio-peerauth-mtls": ["namespaces"],
    "sec-helm-template-val-parity": ["val_keys", "tpl_keys"],
    "sec-helm-hooks-weight-order": ["hooks"],
    "sec-flux-kustomization-dep": ["deps"],
    "sec-k8s-deprecated-api-audit": ["api_versions"],
    "sec-envoy-cluster-hc-lint": ["has_hc", "max_conns"],
    "sec-haproxy-healthcheck-lint": ["backends"],
    "sec-grpc-envoy-timeout-budget": ["caller_ms", "gw_ms", "svc_ms"],
    "sec-ipam-utilization-report": ["subnet_ips", "leased_ips"],
}

HANDLERS = {
    "sec-git-history-secret-triage": _r_gitleaks,
    "sec-cve-epss-prioritize": _r_cve,
    "sec-vpc-flowlog-reject-top": _r_flow,
    "sec-windows-4625-lockout": _r_win4625,
    "sec-k8s-ingress-tls-host-map": _r_ingress,
    "sec-k8s-gwapi-httproute-lint": _r_gwapi,
    "sec-k8s-ephemeral-storage-cap": _r_ephem,
    "sec-k8s-cronjob-concurrency": _r_cron,
    "sec-k8s-daemonset-toleration": _r_ds,
    "sec-k8s-cilium-netpol-lint": _r_cilium,
    "sec-istio-virtualservice-lint": _r_istio_vs,
    "sec-istio-peerauth-mtls": _r_istio_mtls,
    "sec-helm-template-val-parity": _r_helm_vals,
    "sec-helm-hooks-weight-order": _r_helm_hooks,
    "sec-flux-kustomization-dep": _r_flux,
    "sec-k8s-deprecated-api-audit": _r_k8s_depr,
    "sec-envoy-cluster-hc-lint": _r_envoy,
    "sec-haproxy-healthcheck-lint": _r_haproxy,
    "sec-grpc-envoy-timeout-budget": _r_grpc_to,
    "sec-ipam-utilization-report": _r_ipam,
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
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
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
    print(json.dumps(render_payload(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
