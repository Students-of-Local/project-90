#!/usr/bin/env python3
"""Independent clean-room verifier for n91-cloud-sec-01 (zero AST dups with render.py)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
import sys
from pathlib import Path
from typing import Any

TITLE_MAP: dict[str, str] = {
    "Gitleaks JSON + rotation log CSV to active-leak worklist": "sec-git-history-secret-triage",
    "CVE + CVSS + EPSS + CISA KEV CSV to SLA priority tier table": "sec-cve-epss-prioritize",
    "VPC Flow Logs CSV to top REJECT source CIDRs & port scans": "sec-vpc-flowlog-reject-top",
    "Windows Security Log (4624/4625/4740) CSV to lockout timeline": "sec-windows-4625-lockout",
    "Kubernetes Ingress YAML to TLS host & backend service bijection": "sec-k8s-ingress-tls-host-map",
    "Gateway API Gateway + HTTPRoute YAML to listener & weight check": "sec-k8s-gwapi-httproute-lint",
    "Kubernetes Pod volumes & resources to ephemeral disk cap audit": "sec-k8s-ephemeral-storage-cap",
    "Kubernetes CronJob YAML to concurrency & history limit lint": "sec-k8s-cronjob-concurrency",
    "Kubernetes DaemonSet YAML to taint tolerations & limits lint": "sec-k8s-daemonset-toleration",
    "CiliumNetworkPolicy YAML to L7, CIDR & DNS egress audit": "sec-k8s-cilium-netpol-lint",
    "Istio VirtualService & DestinationRule to weight & timeout check": "sec-istio-virtualservice-lint",
    "Istio PeerAuthentication & AuthzPolicy YAML to mTLS strict lint": "sec-istio-peerauth-mtls",
    "Helm chart values.yaml + templates to missing/unused key diff": "sec-helm-template-val-parity",
    "Helm hook templates to event enum & weight-ordering audit": "sec-helm-hooks-weight-order",
    "Flux v2 Kustomization & GitRepository YAML to DAG & interval lint": "sec-flux-kustomization-dep",
    "K8s manifest YAML bundle + target cluster version to API migration": "sec-k8s-deprecated-api-audit",
    "Envoy clusters YAML to active health-check & circuit-breaker lint": "sec-envoy-cluster-hc-lint",
    "HAProxy backend stanzas to httpchk & check-interval audit": "sec-haproxy-healthcheck-lint",
    "Caller->gateway->service timeout table to deadline budget proof": "sec-grpc-envoy-timeout-budget",
    "IPAM subnet + leased IP CSV to headroom & exhaustion alert JSON": "sec-ipam-utilization-report"
}

REQ_KEYS: dict[str, tuple[str, ...]] = {
    "sec-git-history-secret-triage": ("leaks",),
    "sec-cve-epss-prioritize": ("cvss_x10", "epss_bp", "in_kev"),
    "sec-vpc-flowlog-reject-top": ("flows",),
    "sec-windows-4625-lockout": ("events",),
    "sec-k8s-ingress-tls-host-map": ("tls_hosts", "rule_hosts"),
    "sec-k8s-gwapi-httproute-lint": ("backends",),
    "sec-k8s-ephemeral-storage-cap": ("req_mib", "lim_mib"),
    "sec-k8s-cronjob-concurrency": ("policy", "succ_hist", "fail_hist"),
    "sec-k8s-daemonset-toleration": ("has_toleration", "has_limits"),
    "sec-k8s-cilium-netpol-lint": ("egress_modes",),
    "sec-istio-virtualservice-lint": ("routes",),
    "sec-istio-peerauth-mtls": ("namespaces",),
    "sec-helm-template-val-parity": ("val_keys", "tpl_keys"),
    "sec-helm-hooks-weight-order": ("hooks",),
    "sec-flux-kustomization-dep": ("deps",),
    "sec-k8s-deprecated-api-audit": ("api_versions",),
    "sec-envoy-cluster-hc-lint": ("has_hc", "max_conns"),
    "sec-haproxy-healthcheck-lint": ("backends",),
    "sec-grpc-envoy-timeout-budget": ("caller_ms", "gw_ms", "svc_ms"),
    "sec-ipam-utilization-report": ("subnet_ips", "leased_ips"),
}

IN_RX = re.compile(r"^-?[0-9]+$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _split_kv(raw: Any) -> list[tuple[str, str]] | None:
    if type(raw) is not str or not raw.strip() or any(ord(c) < 32 or ord(c) == 127 or unicodedata.category(c) in ("Cc", "Cf") for c in raw):
        return None
    out: list[tuple[str, str]] = []
    for chunk in raw.split("|"):
        c = chunk.strip()
        if not c:
            continue
        segs = [z.strip() for z in c.split(":")]
        if len(segs) != 2 or not segs[0] or not segs[1]:
            return None
        out.append((segs[0], segs[1]))
    return out if out else None


def _split_list(raw: Any) -> list[str] | None:
    if type(raw) is not str or not raw.strip() or any(ord(c) < 32 or ord(c) == 127 or unicodedata.category(c) in ("Cc", "Cf") for c in raw):
        return None
    toks = [z.strip() for z in raw.split(",") if z.strip()]
    return toks if toks else None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for pfx in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(pfx):
                wf = TITLE_MAP.get(s[len(pfx):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return wf, kv


def _err(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in REQ_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = REQ_KEYS[wf]
    if any(k not in req for k in f):
        return _err(wf)
    miss = sorted(k for k in req if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "sec-git-history-secret-triage":
        ps = _split_kv(f["leaks"])
        if ps is None or any(v not in ("rot", "open") for _, v in ps):
            return _err(wf)
        ac = sorted(k for k, v in ps if v == "open")
        return {"active_count": len(ac), "active_ids": ac, "clean": len(ac) == 0, "status": "valid", "task_id": wf}

    if wf == "sec-cve-epss-prioritize":
        cv, ep, kv = f["cvss_x10"], f["epss_bp"], f["in_kev"]
        if type(cv) is not int or type(ep) is not int or type(kv) is not bool or not (0 <= cv <= 100) or not (0 <= ep <= 10000):
            return _err(wf)
        tr = "p0" if (kv or cv >= 90) else ("p1" if (cv >= 70 or ep >= 5000) else "p2")
        return {"kev_flag": kv, "sla_days": 7 if tr == "p0" else (30 if tr == "p1" else 90), "status": "valid", "task_id": wf, "tier": tr}

    if wf == "sec-vpc-flowlog-reject-top":
        ps = _split_kv(f["flows"])
        if ps is None:
            return _err(wf)
        acc = []
        for k, v in ps:
            if not IN_RX.fullmatch(v) or int(v) < 0:
                return _err(wf)
            acc.append((int(v), k))
        acc.sort(key=lambda z: (-z[0], z[1]))
        return {"src_count": len(acc), "status": "valid", "task_id": wf, "top_rejects": acc[0][0], "top_src": acc[0][1]}

    if wf == "sec-windows-4625-lockout":
        xs = _split_list(f["events"])
        if xs is None or any(e not in ("4624", "4625", "4740") for e in xs):
            return _err(wf)
        lk = xs.count("4740")
        return {"fail_count": xs.count("4625"), "locked_out": lk > 0, "lockout_count": lk, "status": "valid", "task_id": wf}

    if wf == "sec-k8s-ingress-tls-host-map":
        th, rh = _split_list(f["tls_hosts"]), _split_list(f["rule_hosts"])
        if th is None or rh is None:
            return _err(wf)
        un = sorted(set(rh) - set(th))
        return {"status": "valid", "task_id": wf, "tls_ok": len(un) == 0, "uncovered_count": len(un), "uncovered_hosts": un}

    if wf == "sec-k8s-gwapi-httproute-lint":
        ps = _split_kv(f["backends"])
        if ps is None:
            return _err(wf)
        sm = 0
        for _, v in ps:
            if not IN_RX.fullmatch(v) or int(v) < 0:
                return _err(wf)
            sm += int(v)
        return {"backend_count": len(ps), "status": "valid", "task_id": wf, "weight_sum": sm, "weights_ok": sm == 100}

    if wf == "sec-k8s-ephemeral-storage-cap":
        rq, lm = f["req_mib"], f["lim_mib"]
        if type(rq) is not int or type(lm) is not int or rq < 0 or lm <= 0:
            return _err(wf)
        return {"bounded_ok": rq <= lm, "headroom_mib": lm - rq, "status": "valid", "task_id": wf, "util_bp": (rq * 10000) // lm}

    if wf == "sec-k8s-cronjob-concurrency":
        pl, sc, fl = f["policy"], f["succ_hist"], f["fail_hist"]
        if type(pl) is not str or pl not in ("Allow", "Forbid", "Replace") or type(sc) is not int or type(fl) is not int or sc < 0 or fl < 0:
            return _err(wf)
        return {"cron_ok": (pl != "Allow" and sc >= 1 and fl >= 1), "hist_total": sc + fl, "safe_policy": pl != "Allow", "status": "valid", "task_id": wf}

    if wf == "sec-k8s-daemonset-toleration":
        ht, hl = f["has_toleration"], f["has_limits"]
        if type(ht) is not bool or type(hl) is not bool:
            return _err(wf)
        return {"ds_ready": ht and hl, "missing_lim": not hl, "missing_tol": not ht, "status": "valid", "task_id": wf}

    if wf == "sec-k8s-cilium-netpol-lint":
        xs = _split_list(f["egress_modes"])
        if xs is None or any(x not in ("cidr", "dns", "l7", "any") for x in xs):
            return _err(wf)
        wc = xs.count("any")
        return {"cilium_ok": wc == 0, "rule_count": len(xs), "status": "valid", "task_id": wf, "wildcard_egress": wc}

    if wf == "sec-istio-virtualservice-lint":
        ps = _split_kv(f["routes"])
        if ps is None:
            return _err(wf)
        sm = 0
        for _, v in ps:
            if not IN_RX.fullmatch(v) or int(v) < 0:
                return _err(wf)
            sm += int(v)
        return {"route_count": len(ps), "status": "valid", "task_id": wf, "total_weight": sm, "valid_split": sm == 100}

    if wf == "sec-istio-peerauth-mtls":
        ps = _split_kv(f["namespaces"])
        if ps is None or any(v not in ("STRICT", "PERMISSIVE", "DISABLE") for _, v in ps):
            return _err(wf)
        ns = sorted(k for k, v in ps if v != "STRICT")
        return {"mtls_ok": len(ns) == 0, "non_strict_count": len(ns), "non_strict_ns": ns, "status": "valid", "task_id": wf}

    if wf == "sec-helm-template-val-parity":
        vk, tk = _split_list(f["val_keys"]), _split_list(f["tpl_keys"])
        if vk is None or tk is None:
            return _err(wf)
        vs, ts = set(vk), set(tk)
        return {"missing_in_vals": sorted(ts - vs), "parity_ok": len(ts - vs) == 0, "status": "valid", "task_id": wf, "unused_in_vals": sorted(vs - ts)}

    if wf == "sec-helm-hooks-weight-order":
        ps = _split_kv(f["hooks"])
        if ps is None:
            return _err(wf)
        arr = []
        for k, v in ps:
            if not IN_RX.fullmatch(v):
                return _err(wf)
            arr.append((int(v), k))
        arr.sort()
        return {"first_hook": arr[0][1], "hook_count": len(arr), "last_hook": arr[-1][1], "status": "valid", "task_id": wf}

    if wf == "sec-flux-kustomization-dep":
        ps = _split_kv(f["deps"])
        if ps is None:
            return _err(wf)
        sl = sum(1 for a, b in ps if a == b)
        return {"dag_clean": sl == 0, "edge_count": len(ps), "self_loops": sl, "status": "valid", "task_id": wf}

    if wf == "sec-k8s-deprecated-api-audit":
        xs = _split_list(f["api_versions"])
        if xs is None:
            return _err(wf)
        dp = {"extensions/v1beta1", "networking.k8s.io/v1beta1", "batch/v1beta1", "policy/v1beta1"}
        ht = sorted(set(xs) & dp)
        return {"deprecated_apis": ht, "deprecated_count": len(ht), "status": "valid", "task_id": wf, "upgrade_ready": len(ht) == 0}

    if wf == "sec-envoy-cluster-hc-lint":
        hc, mc = f["has_hc"], f["max_conns"]
        if type(hc) is not bool or type(mc) is not int or mc < 0:
            return _err(wf)
        return {"cb_enabled": mc > 0, "cluster_ok": hc and mc > 0, "hc_enabled": hc, "status": "valid", "task_id": wf}

    if wf == "sec-haproxy-healthcheck-lint":
        ps = _split_kv(f["backends"])
        if ps is None or any(v not in ("httpchk", "none") for _, v in ps):
            return _err(wf)
        ms = sorted(k for k, v in ps if v == "none")
        return {"haproxy_ok": len(ms) == 0, "missing_count": len(ms), "missing_httpchk": ms, "status": "valid", "task_id": wf}

    if wf == "sec-grpc-envoy-timeout-budget":
        ca, gw, sv = f["caller_ms"], f["gw_ms"], f["svc_ms"]
        if any(type(x) is not int or x <= 0 for x in (ca, gw, sv)):
            return _err(wf)
        return {"budget_ok": (ca >= gw and gw >= sv), "margin_ms": ca - sv, "status": "valid", "task_id": wf}

    if wf == "sec-ipam-utilization-report":
        cp, us = f["subnet_ips"], f["leased_ips"]
        if type(cp) is not int or type(us) is not int or cp <= 0 or us < 0 or us > cp:
            return _err(wf)
        ub = (us * 10000) // cp
        return {"alert_80": ub >= 8000, "free_ips": cp - us, "status": "valid", "task_id": wf, "util_bp": ub}

    return _err(wf, "bad_shape")


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key '{k}'."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: unexpected key '{k}' not listed in the input memo; omit absent keys completely."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}] with exact JSON types (str -> ONE pair of JSON quotes only, int -> bare number, bool -> true/false)."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and bullets:
                return [f"FIX: do NOT compute, rename, or add extra keys. Emit ONLY bullet key(s): [{pkeys}] verbatim (str -> ONE pair of JSON quotes even if digits-only, int -> bare number, bool -> true/false)."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
