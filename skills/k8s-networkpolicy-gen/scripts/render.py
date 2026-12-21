#!/usr/bin/env python3
"""Deterministic renderer for k8s-networkpolicy-gen."""
from __future__ import annotations
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "k8s-networkpolicy-gen": "k8s-networkpolicy-gen",
  "k8s-resource-quota-calc": "k8s-resource-quota-calc",
  "mfg-om-warranty-closeout-audit": "mfg-om-warranty-closeout-audit",
  "mfg-p6-schedule-dcma14-audit": "mfg-p6-schedule-dcma14-audit",
  "mfg-panelboard-phase-balance-qa": "mfg-panelboard-phase-balance-qa",
  "mfg-pool-gunite-turnover-nec680": "mfg-pool-gunite-turnover-nec680",
  "mfg-post-tension-tendon-elongate": "mfg-post-tension-tendon-elongate",
  "s3-bucket-public-audit": "s3-bucket-public-audit",
  "s3-lifecycle-policy-json": "s3-lifecycle-policy-json",
  "sec-ansible-playbook-lint": "sec-ansible-playbook-lint",
  "sec-argocd-app-sync-policy": "sec-argocd-app-sync-policy",
  "sec-aws-alb-listener-rules": "sec-aws-alb-listener-rules",
  "sec-aws-backup-vault-lock": "sec-aws-backup-vault-lock",
  "sec-aws-cdk-nag-suppression": "sec-aws-cdk-nag-suppression",
  "sec-aws-cloudfront-oac-lint": "sec-aws-cloudfront-oac-lint",
  "sec-aws-rds-backup-window": "sec-aws-rds-backup-window",
  "sec-aws-route-table-audit": "sec-aws-route-table-audit",
  "sec-azure-aks-subnet-ips": "sec-azure-aks-subnet-ips",
  "sec-bgp-aspath-community-lint": "sec-bgp-aspath-community-lint",
  "sec-bgp-rpki-roa-audit": "sec-bgp-rpki-roa-audit"
}
REQ_FIELDS = {
  "k8s-networkpolicy-gen": [
    "namespace",
    "edges"
  ],
  "k8s-resource-quota-calc": [
    "namespace",
    "deployments",
    "headroom_pct"
  ],
  "mfg-om-warranty-closeout-audit": [
    "project"
  ],
  "mfg-p6-schedule-dcma14-audit": [
    "project",
    "tasks"
  ],
  "mfg-panelboard-phase-balance-qa": [
    "project",
    "spaces",
    "main_amps"
  ],
  "mfg-pool-gunite-turnover-nec680": [
    "project",
    "length_ft",
    "width_ft",
    "depth_in",
    "bathers",
    "drains",
    "drain_rating_gpm",
    "bond_awg"
  ],
  "mfg-post-tension-tendon-elongate": [
    "project",
    "length_ft",
    "force_lb",
    "area_mils2",
    "e_ksi",
    "wobble_pct",
    "field_elong_mil"
  ],
  "s3-bucket-public-audit": [
    "bucket",
    "acl",
    "block_public_access",
    "statements"
  ],
  "s3-lifecycle-policy-json": [
    "bucket",
    "prefix",
    "rules"
  ],
  "sec-ansible-playbook-lint": [
    "playbook",
    "tasks"
  ],
  "sec-argocd-app-sync-policy": [
    "env",
    "target_revision",
    "retry_limit",
    "app_namespace",
    "dest_cluster",
    "allowed_namespaces",
    "allowed_clusters"
  ],
  "sec-aws-alb-listener-rules": [
    "listener_port",
    "redirect_port",
    "redirect_permanent",
    "rule_priorities",
    "hc_interval",
    "hc_timeout",
    "dereg_delay"
  ],
  "sec-aws-backup-vault-lock": [
    "lock_mode",
    "min_retention",
    "max_retention",
    "lifecycle_days",
    "copy_targets",
    "source_region"
  ],
  "sec-aws-cdk-nag-suppression": [
    "rule",
    "applies_to",
    "reason",
    "stack_wide"
  ],
  "sec-aws-cloudfront-oac-lint": [
    "origin_access",
    "viewer_protocol",
    "min_protocol"
  ],
  "sec-aws-rds-backup-window": [
    "instances"
  ],
  "sec-aws-route-table-audit": [
    "rt",
    "sn"
  ],
  "sec-azure-aks-subnet-ips": [
    "nodes",
    "max_pods",
    "surge",
    "subnet_cidr"
  ],
  "sec-bgp-aspath-community-lint": [
    "communities",
    "as_path_regex",
    "local_pref",
    "med"
  ],
  "sec-bgp-rpki-roa-audit": [
    "ann",
    "roas"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "k8s-networkpolicy-gen": [
    "edges",
    "namespace"
  ],
  "k8s-resource-quota-calc": [
    "deployments",
    "headroom_pct",
    "namespace"
  ],
  "mfg-om-warranty-closeout-audit": [
    "items",
    "items_csv",
    "project"
  ],
  "mfg-p6-schedule-dcma14-audit": [
    "project",
    "tasks"
  ],
  "mfg-panelboard-phase-balance-qa": [
    "loads",
    "loads_csv",
    "main_amps",
    "project",
    "spaces"
  ],
  "mfg-pool-gunite-turnover-nec680": [
    "bathers",
    "bond_awg",
    "depth_in",
    "drain_rating_gpm",
    "drains",
    "length_ft",
    "project",
    "width_ft"
  ],
  "mfg-post-tension-tendon-elongate": [
    "area_mils2",
    "e_ksi",
    "field_elong_mil",
    "force_lb",
    "length_ft",
    "project",
    "wobble_pct"
  ],
  "s3-bucket-public-audit": [
    "acl",
    "block_public_access",
    "bucket",
    "statements"
  ],
  "s3-lifecycle-policy-json": [
    "bucket",
    "prefix",
    "rules"
  ],
  "sec-ansible-playbook-lint": [
    "playbook",
    "tasks"
  ],
  "sec-argocd-app-sync-policy": [
    "allowed_clusters",
    "allowed_namespaces",
    "app_namespace",
    "dest_cluster",
    "env",
    "retry_limit",
    "target_revision"
  ],
  "sec-aws-alb-listener-rules": [
    "dereg_delay",
    "hc_interval",
    "hc_timeout",
    "listener_port",
    "redirect_permanent",
    "redirect_port",
    "rule_priorities"
  ],
  "sec-aws-backup-vault-lock": [
    "copy_targets",
    "lifecycle_days",
    "lock_mode",
    "max_retention",
    "min_retention",
    "source_region"
  ],
  "sec-aws-cdk-nag-suppression": [
    "applies_to",
    "reason",
    "rule",
    "stack_wide"
  ],
  "sec-aws-cloudfront-oac-lint": [
    "min_protocol",
    "origin_access",
    "viewer_protocol"
  ],
  "sec-aws-rds-backup-window": [
    "instances"
  ],
  "sec-aws-route-table-audit": [
    "rt",
    "sn"
  ],
  "sec-azure-aks-subnet-ips": [
    "max_pods",
    "nodes",
    "subnet_cidr",
    "surge"
  ],
  "sec-bgp-aspath-community-lint": [
    "as_path_regex",
    "communities",
    "local_pref",
    "med"
  ],
  "sec-bgp-rpki-roa-audit": [
    "ann",
    "roas"
  ]
}.items()}
CSV_MODES = {
  "mfg-om-warranty-closeout-audit": [
    "items",
    "items_csv"
  ],
  "mfg-panelboard-phase-balance-qa": [
    "loads",
    "loads_csv"
  ]
}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def _is_dns1123(s):
        if type(s) is not str or not (1 <= len(s) <= 63):
            return False
        lo = "abcdefghijklmnopqrstuvwxyz0123456789"
        if s[0] not in lo or s[-1] not in lo:
            return False
        ok = lo + "-"
        return all(ch in ok for ch in s)

    def _is_k8s_label(s):
        if type(s) is not str or not (1 <= len(s) <= 63):
            return False
        al = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
        if s[0] not in al or s[-1] not in al:
            return False
        ok = al + "-_."
        return all(ch in ok for ch in s)

    def fn_render_netpol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("namespace", "edges") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ns = u.str_id(d.get("namespace"))
        if not isinstance(ns, str) or not _is_dns1123(ns):
            return u.inv(tid, "invalid_input")
        edges = d.get("edges")
        if not isinstance(edges, list) or len(edges) > 100:
            return u.inv(tid, "invalid_input")
        rows = []
        seen = set()
        for e in edges:
            if not isinstance(e, dict):
                return u.inv(tid, "invalid_input")
            src = u.str_id(e.get("from"))
            dst = u.str_id(e.get("to"))
            port = u.int_in(e.get("port"), 1, 65535)
            if not isinstance(src, str) or not isinstance(dst, str) or not isinstance(port, int):
                return u.inv(tid, "invalid_input")
            if not _is_k8s_label(src) or not _is_k8s_label(dst):
                return u.inv(tid, "invalid_input")
            key = (src, dst, port)
            if key in seen:
                return u.inv(tid, "invalid_input")
            seen.add(key)
            rows.append(key)
        rows.sort()
        docs = []
        for i, row in enumerate(rows, 1):
            src, dst, port = row
            docs.append("apiVersion: networking.k8s.io/v1\nkind: NetworkPolicy\nmetadata:\n  name: allow-%d\n  namespace: %s\nspec:\n  podSelector:\n    matchLabels:\n      app: %s\n  policyTypes: [Ingress]\n  ingress:\n  - from:\n    - podSelector:\n        matchLabels:\n          app: %s\n    ports:\n    - port: %d" % (i, ns, dst, src, port))
        return {"task_id": tid, "status": "valid", "namespace": ns, "policy_count": len(rows), "yaml": "\n---\n".join(docs)}

    def fn_render_quota(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("namespace", "deployments", "headroom_pct") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ns = u.str_id(d.get("namespace"))
        if not isinstance(ns, str) or not _is_dns1123(ns):
            return u.inv(tid, "invalid_input")
        head = u.int_in(d.get("headroom_pct"), 0, 100)
        if not isinstance(head, int):
            return u.inv(tid, "invalid_input")
        deps = d.get("deployments")
        if not isinstance(deps, list) or len(deps) > 100:
            return u.inv(tid, "invalid_input")
        cpu = 0
        mem = 0
        sto = 0
        names = set()
        for e in deps:
            if not isinstance(e, dict):
                return u.inv(tid, "invalid_input")
            nm = u.str_id(e.get("name"))
            rep = u.int_in(e.get("replicas"), 0, 10000)
            cm = u.int_in(e.get("cpu_m"), 0, 10000000)
            mm = u.int_in(e.get("mem_mib"), 0, 1000000000)
            sg = u.int_in(e.get("storage_gib"), 0, 1000000000)
            if not isinstance(nm, str) or not isinstance(rep, int) or not isinstance(cm, int) or not isinstance(mm, int) or not isinstance(sg, int):
                return u.inv(tid, "invalid_input")
            if nm in names:
                return u.inv(tid, "invalid_input")
            names.add(nm)
            cpu += rep * cm
            mem += rep * mm
            sto += rep * sg
        lm_cpu = u.div_he(cpu * (100 + head), 100)
        lm_mem = u.div_he(mem * (100 + head), 100)
        lm_sto = u.div_he(sto * (100 + head), 100)
        y = "apiVersion: v1\nkind: ResourceQuota\nmetadata:\n  name: %s-quota\n  namespace: %s\nspec:\n  hard:\n    requests.cpu: %dm\n    limits.cpu: %dm\n    requests.memory: %dMi\n    limits.memory: %dMi\n    requests.storage: %dGi\n    limits.storage: %dGi" % (ns, ns, cpu, lm_cpu, mem, lm_mem, sto, lm_sto)
        return {"task_id": tid, "status": "valid", "namespace": ns, "cpu_request_m": cpu, "cpu_limit_m": lm_cpu, "mem_request_mib": mem, "mem_limit_mib": lm_mem, "storage_request_gib": sto, "storage_limit_gib": lm_sto, "yaml": y}

    def fn_render_s3audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("bucket", "acl", "block_public_access", "statements") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        bucket = u.str_id(d.get("bucket"))
        acl = u.str_id(d.get("acl"))
        bpa = d.get("block_public_access")
        if not isinstance(bucket, str) or not isinstance(acl, str) or type(bpa) is not bool:
            return u.inv(tid, "invalid_input")
        if acl not in ("private", "private-read", "public-read", "public-read-write"):
            return u.inv(tid, "invalid_input")
        stmts = d.get("statements")
        if not isinstance(stmts, list) or len(stmts) > 100:
            return u.inv(tid, "invalid_input")
        pstar = False
        open_transport = False
        cross = False
        for e in stmts:
            if not isinstance(e, dict):
                return u.inv(tid, "invalid_input")
            pr = u.str_id(e.get("principal"))
            act = u.str_id(e.get("action"))
            sec = e.get("secure_transport")
            cr = e.get("cross_account")
            if not isinstance(pr, str) or not isinstance(act, str) or type(sec) is not bool or type(cr) is not bool:
                return u.inv(tid, "invalid_input")
            if pr == "*":
                pstar = True
            if sec is False:
                open_transport = True
            if cr is True:
                cross = True
        findings = []
        if pstar:
            findings.append("principal_wildcard")
        if not bpa:
            findings.append("missing_block_public_access")
        if open_transport:
            findings.append("unencrypted_transport_allowed")
        if cross:
            findings.append("cross_account_wildcard_grant")
        if acl in ("public-read", "public-read-write"):
            findings.append("public_acl")
        findings.sort()
        return {"task_id": tid, "status": "valid", "bucket": bucket, "acl": acl, "risk_count": len(findings), "findings": findings}

    def fn_render_lifecycle(tid, d, u):
        import json
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("bucket", "prefix", "rules") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        bucket = u.str_id(d.get("bucket"))
        prefix = u.str_id(d.get("prefix"))
        if not isinstance(bucket, str) or not isinstance(prefix, str):
            return u.inv(tid, "invalid_input")
        rules = d.get("rules")
        if not isinstance(rules, list) or len(rules) > 100:
            return u.inv(tid, "invalid_input")
        out_rules = []
        names = set()
        for e in rules:
            if not isinstance(e, dict):
                return u.inv(tid, "invalid_input")
            nm = u.str_id(e.get("name"))
            ia = u.int_in(e.get("ia_days"), 1, 3650)
            gl = u.int_in(e.get("glacier_days"), 1, 3650)
            ab = u.int_in(e.get("abort_days"), 1, 3650)
            if not isinstance(nm, str) or not isinstance(ia, int) or not isinstance(gl, int) or not isinstance(ab, int):
                return u.inv(tid, "invalid_input")
            if nm in names or not (ia < gl):
                return u.inv(tid, "invalid_input")
            names.add(nm)
            out_rules.append({"ID": nm, "Filter": {"Prefix": prefix}, "Status": "Enabled", "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": ab}, "Transitions": [{"Days": ia, "StorageClass": "STANDARD_IA"}, {"Days": gl, "StorageClass": "GLACIER"}]})
        obj = {"Rules": out_rules}
        txt = json.dumps(obj, sort_keys=True, separators=(",", ":"))
        return {"task_id": tid, "status": "valid", "bucket": bucket, "prefix": prefix, "rule_count": len(out_rules), "json": txt}

    def fn_render_ansible(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("playbook", "tasks") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pb = u.str_id(d.get("playbook"))
        if not isinstance(pb, str):
            return u.inv(tid, "invalid_input")
        tasks = d.get("tasks")
        if not isinstance(tasks, list) or len(tasks) > 100:
            return u.inv(tid, "invalid_input")
        findings = []
        for e in tasks:
            if not isinstance(e, dict):
                return u.inv(tid, "invalid_input")
            nm = u.str_id(e.get("name"))
            mod = u.str_id(e.get("module"))
            secret = e.get("secret", False)
            nolog = e.get("no_log", False)
            chg = e.get("changed_when", False)
            if not isinstance(nm, str) or not isinstance(mod, str) or type(secret) is not bool or type(nolog) is not bool or type(chg) is not bool:
                return u.inv(tid, "invalid_input")
            if not mod.startswith("ansible.builtin."):
                findings.append("non_fqcn")
            if secret and not nolog:
                findings.append("missing_no_log")
            if mod in ("ansible.builtin.shell", "ansible.builtin.command", "shell", "command") and not chg:
                findings.append("missing_changed_when")
        findings.sort()
        return {"task_id": tid, "status": "valid", "playbook": pb, "error_count": len(findings), "findings": findings}

    RENDER_FNS = {
        "k8s-networkpolicy-gen": fn_render_netpol,
        "k8s-resource-quota-calc": fn_render_quota,
        "s3-bucket-public-audit": fn_render_s3audit,
        "s3-lifecycle-policy-json": fn_render_lifecycle,
        "sec-ansible-playbook-lint": fn_render_ansible,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_argocd(tid, d, u):
        req = ("env", "target_revision", "retry_limit", "app_namespace",
               "dest_cluster", "allowed_namespaces", "allowed_clusters")
        code = "bad_argocd_policy"
        if not isinstance(d, dict):
            return u.inv(tid, code)
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        env, rev = d["env"], d["target_revision"]
        retry = u.int_in(d["retry_limit"], 0, 5)
        ns, cl = d["app_namespace"], d["dest_cluster"]
        ans, acl = d["allowed_namespaces"], d["allowed_clusters"]
        if not isinstance(env, str) or env not in ("prod", "staging"):
            return u.inv(tid, code)
        if not isinstance(rev, str) or not rev or rev.strip() != rev:
            return u.inv(tid, code)
        pinned = rev.upper() != "HEAD"
        if env == "prod" and not pinned:
            return u.inv(tid, code)
        if retry is None or not isinstance(ns, str) or not ns or not isinstance(cl, str) or not cl:
            return u.inv(tid, code)
        if not isinstance(ans, list) or not isinstance(acl, list) or not ans or not acl:
            return u.inv(tid, code)
        for x in ans + acl:
            if not isinstance(x, str) or not x:
                return u.inv(tid, code)
        if ns not in set(ans) or cl not in set(acl):
            return u.inv(tid, code)
        return {"task_id": tid, "status": "valid", "pinned": pinned,
                "prod_safe": env != "prod" or pinned, "retry_limit": retry,
                "allowlisted": True}

    def fn_render_alb(tid, d, u):
        req = ("listener_port", "redirect_port", "redirect_permanent",
               "rule_priorities", "hc_interval", "hc_timeout", "dereg_delay")
        code = "bad_alb_listener"
        if not isinstance(d, dict):
            return u.inv(tid, code)
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        lp = u.int_in(d["listener_port"], 1, 65535)
        rp = u.int_in(d["redirect_port"], 1, 65535)
        perm = d["redirect_permanent"]
        prios = d["rule_priorities"]
        iv = u.int_in(d["hc_interval"], 5, 300)
        to = u.int_in(d["hc_timeout"], 2, 120)
        dd = u.int_in(d["dereg_delay"], 0, 3600)
        if lp != 80 or rp != 443 or type(perm) is not bool or perm is not True:
            return u.inv(tid, code)
        if iv is None or to is None or dd is None or not (iv > to):
            return u.inv(tid, code)
        if not isinstance(prios, list) or not prios:
            return u.inv(tid, code)
        seen = set()
        for x in prios:
            px = u.int_in(x, 1, 50000)
            if px is None or px in seen:
                return u.inv(tid, code)
            seen.add(px)
        return {"task_id": tid, "status": "valid", "priority_count": len(seen),
                "unique_priorities": True, "hc_ok": True, "dereg_delay": dd}

    def fn_render_backup(tid, d, u):
        req = ("lock_mode", "min_retention", "max_retention", "lifecycle_days",
               "copy_targets", "source_region")
        code = "bad_backup_lock"
        if not isinstance(d, dict):
            return u.inv(tid, code)
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        mode = d["lock_mode"]
        lo = u.int_in(d["min_retention"], 1, 36500)
        hi = u.int_in(d["max_retention"], 1, 36500)
        life = u.int_in(d["lifecycle_days"], 1, 36500)
        copies = d["copy_targets"]
        src = d["source_region"]
        if not isinstance(mode, str) or mode.lower() not in ("governance", "compliance"):
            return u.inv(tid, code)
        if lo is None or hi is None or life is None:
            return u.inv(tid, code)
        if lo > hi or life < lo or life > hi:
            return u.inv(tid, code)
        if not isinstance(src, str) or not src.strip():
            return u.inv(tid, code)
        if not isinstance(copies, list) or not copies:
            return u.inv(tid, code)
        for c in copies:
            if not isinstance(c, str) or not c.strip():
                return u.inv(tid, code)
        cross = [c for c in copies if c != src]
        if not cross:
            return u.inv(tid, code)
        return {"task_id": tid, "status": "valid", "lock_mode_ok": True,
                "lifecycle_covered": True, "copy_count": len(cross), "immutable": True}

    def fn_render_suppression(tid, d, u):
        req = ("rule", "applies_to", "reason", "stack_wide")
        code = "bad_suppression"
        if not isinstance(d, dict):
            return u.inv(tid, code)
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        rule, applies = d["rule"], d["applies_to"]
        reason, wide = d["reason"], d["stack_wide"]
        if not isinstance(rule, str) or not rule.strip():
            return u.inv(tid, code)
        if type(wide) is not bool or wide is not False:
            return u.inv(tid, code)
        if not isinstance(applies, list) or not applies:
            return u.inv(tid, code)
        for item in applies:
            if not isinstance(item, str) or not item.strip():
                return u.inv(tid, code)
        if not isinstance(reason, str):
            return u.inv(tid, code)
        rs = reason.strip()
        words = rs.split()
        low = rs.lower()
        if len(rs) < 20 or len(words) < 3 or low in ("n/a", "na", "none", "temporary", "todo", "accepted risk"):
            return u.inv(tid, code)
        return {"task_id": tid, "status": "valid", "scoped": True,
                "reason_len": len(rs), "applies_count": len(applies)}

    def fn_render_cloudfront(tid, d, u):
        req = ("origin_access", "viewer_protocol", "min_protocol")
        code = "bad_cloudfront"
        if not isinstance(d, dict):
            return u.inv(tid, code)
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        oa, vp, mp = d["origin_access"], d["viewer_protocol"], d["min_protocol"]
        if not isinstance(oa, str) or not isinstance(vp, str) or not isinstance(mp, str):
            return u.inv(tid, code)
        if oa != "oac":
            return u.inv(tid, code)
        if vp not in ("https-only", "redirect-to-https"):
            return u.inv(tid, code)
        if mp != "TLSv1.2_2021":
            return u.inv(tid, code)
        return {"task_id": tid, "status": "valid", "oac": True,
                "viewer_https": True, "min_protocol_ok": True}

    RENDER_FNS = {
        "sec-argocd-app-sync-policy": fn_render_argocd,
        "sec-aws-alb-listener-rules": fn_render_alb,
        "sec-aws-backup-vault-lock": fn_render_backup,
        "sec-aws-cdk-nag-suppression": fn_render_suppression,
        "sec-aws-cloudfront-oac-lint": fn_render_cloudfront,
    }





    return RENDER_FNS


def _init_b2():
    def fn_rds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "instances" not in d or d.get("instances") is None:
            return u.need(tid, ["instances"])
        insts = d["instances"]
        if not isinstance(insts, list) or not (1 <= len(insts) <= 100):
            return u.inv(tid, "bad_payload")

        def hm(s):
            if not isinstance(s, str) or len(s) != 11:
                return None
            if s[2] != ":" or s[5] != "-" or s[8] != ":":
                return None
            segs = (s[0:2], s[3:5], s[6:8], s[9:11])
            for p in segs:
                if any(c < "0" or c > "9" for c in p):
                    return None
            h1, m1, h2, m2 = int(segs[0]), int(segs[1]), int(segs[2]), int(segs[3])
            if not (0 <= h1 < 24 and 0 <= m1 < 60 and 0 <= h2 < 24 and 0 <= m2 < 60):
                return None
            a = h1 * 60 + m1
            dur = (h2 * 60 + m2 - a) % 1440
            return None if dur == 0 else (a, dur)

        def mw(s):
            if not isinstance(s, str) or len(s) != 19:
                return None
            if s[3] != ":" or s[6] != ":" or s[9] != "-" or s[13] != ":" or s[16] != ":":
                return None
            days = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
            d1, d2 = s[0:3], s[10:13]
            if d1 not in days or d2 not in days:
                return None
            for seg in (s[4:6], s[7:9], s[14:16], s[17:19]):
                if any(c < "0" or c > "9" for c in seg):
                    return None
            h1, m1, h2, m2 = int(s[4:6]), int(s[7:9]), int(s[14:16]), int(s[17:19])
            if not (0 <= h1 < 24 and 0 <= m1 < 60 and 0 <= h2 < 24 and 0 <= m2 < 60):
                return None
            a = days[d1] * 1440 + h1 * 60 + m1
            dur = (days[d2] * 1440 + h2 * 60 + m2 - a) % 10080
            return None if dur == 0 else (a, dur)

        findings = set()
        for inst in insts:
            if not isinstance(inst, dict):
                return u.inv(tid, "bad_payload")
            ret = u.int_in(inst.get("ret"), 0, 35)
            bw = hm(inst.get("bw"))
            mo = mw(inst.get("mw"))
            prod = inst.get("prod", False)
            maz = inst.get("maz", False)
            dp = inst.get("dp", False)
            if ret is None or bw is None or mo is None:
                return u.inv(tid, "bad_payload")
            if not (isinstance(prod, bool) and isinstance(maz, bool) and isinstance(dp, bool)):
                return u.inv(tid, "bad_payload")
            if ret < 7:
                findings.add("backup_retention_lt_7")
            if prod and not maz:
                findings.add("prod_multi_az_disabled")
            if not dp:
                findings.add("deletion_protection_missing")
            occ = bytearray(10080)
            for i in range(mo[1]):
                occ[(mo[0] + i) % 10080] = 1
            hit = False
            for k in range(7):
                for i in range(bw[1]):
                    if occ[(k * 1440 + bw[0] + i) % 10080]:
                        hit = True
                        break
                if hit:
                    break
            if hit:
                findings.add("window_overlap")
        return {"task_id": tid, "status": "valid", "instance_count": len(insts), "findings": sorted(findings)}

    def fn_rtb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("rt", "sn") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        rts, sns = d["rt"], d["sn"]
        if not isinstance(rts, list) or not isinstance(sns, list) or len(rts) > 200 or len(sns) > 500:
            return u.inv(tid, "bad_payload")

        def cidr(s):
            if not isinstance(s, str) or s.count("/") != 1:
                return False
            ip, pl = s.split("/")
            if not pl or len(pl) > 2 or any(c < "0" or c > "9" for c in pl):
                return False
            if int(pl) > 32:
                return False
            octs = ip.split(".")
            if len(octs) != 4:
                return False
            for o in octs:
                if not o or len(o) > 3 or any(c < "0" or c > "9" for c in o):
                    return False
                if len(o) > 1 and o[0] == "0":
                    return False
                if int(o) > 255:
                    return False
            return True

        tmap, nats, findings = {}, {}, set()
        for rt in rts:
            if not isinstance(rt, dict):
                return u.inv(tid, "bad_payload")
            rid, az, routes = rt.get("i"), rt.get("z"), rt.get("r")
            if not isinstance(rid, str) or not rid or len(rid) > 40 or rid in tmap:
                return u.inv(tid, "bad_payload")
            if not isinstance(az, str) or not az or len(az) > 40:
                return u.inv(tid, "bad_payload")
            if not isinstance(routes, list) or len(routes) > 200:
                return u.inv(tid, "bad_payload")
            parsed = []
            for route in routes:
                if not isinstance(route, str) or route.count(":") != 1:
                    return u.inv(tid, "bad_payload")
                dest, tgt = route.split(":")
                if not cidr(dest) or not tgt or len(tgt) > 60 or any(c.isspace() for c in tgt):
                    return u.inv(tid, "bad_payload")
                if tgt == "blackhole":
                    findings.add("blackhole_route")
                if dest == "0.0.0.0/0" and tgt.startswith("nat"):
                    nats.setdefault(tgt, set()).add(az)
                parsed.append((dest, tgt))
            tmap[rid] = parsed
        for sn in sns:
            if not isinstance(sn, dict):
                return u.inv(tid, "bad_payload")
            sid, pub, rtid = sn.get("i"), sn.get("u"), sn.get("r")
            if not isinstance(sid, str) or not sid or len(sid) > 40:
                return u.inv(tid, "bad_payload")
            if not isinstance(pub, bool) or not isinstance(rtid, str) or not rtid or len(rtid) > 40:
                return u.inv(tid, "bad_payload")
            if pub:
                routes = tmap.get(rtid, [])
                if not any(dest == "0.0.0.0/0" and tgt.startswith("igw") for dest, tgt in routes):
                    findings.add("public_subnet_missing_igw")
        if any(len(azs) > 1 for azs in nats.values()):
            findings.add("nat_single_az_shared")
        return {"task_id": tid, "status": "valid", "findings": sorted(findings),
                "route_table_count": len(rts), "subnet_count": len(sns)}

    def fn_aks(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("nodes", "max_pods", "surge", "subnet_cidr") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)

        def bits(c):
            if not isinstance(c, str) or c.count("/") != 1:
                return None
            ip, pl = c.split("/")
            if not pl or len(pl) > 2 or any(ch < "0" or ch > "9" for ch in pl):
                return None
            p = int(pl)
            if p > 32:
                return None
            octs = ip.split(".")
            if len(octs) != 4:
                return None
            for o in octs:
                if not o or len(o) > 3 or any(ch < "0" or ch > "9" for ch in o):
                    return None
                if len(o) > 1 and o[0] == "0":
                    return None
                if int(o) > 255:
                    return None
            return 32 - p

        nodes = u.int_in(d.get("nodes"), 1, 10000)
        max_pods = u.int_in(d.get("max_pods"), 1, 250)
        surge = u.int_in(d.get("surge"), 0, 10000)
        host = bits(d.get("subnet_cidr"))
        if nodes is None or max_pods is None or surge is None or host is None:
            return u.inv(tid, "bad_payload")
        required = (nodes + surge + 1) * (max_pods + 1)
        usable = (2 ** host) - 5
        return {"task_id": tid, "status": "valid", "required_ips": required,
                "usable_ips": usable, "fits": required <= usable}

    def fn_bgp_lint(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("communities", "as_path_regex", "local_pref", "med") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        comms = d.get("communities")
        pat = d.get("as_path_regex")
        lp, med = d.get("local_pref"), d.get("med")
        if not isinstance(comms, list) or len(comms) > 100 or not isinstance(pat, str):
            return u.inv(tid, "bad_payload")
        if isinstance(lp, bool) or not isinstance(lp, int) or isinstance(med, bool) or not isinstance(med, int):
            return u.inv(tid, "bad_payload")
        errs = set()
        for c in comms:
            ok = False
            if isinstance(c, str) and len(c) <= 33:
                parts = c.split(":")
                if len(parts) == 2:
                    a, b = parts
                    if (a and b and len(a) <= 5 and len(b) <= 5
                            and all("0" <= ch <= "9" for ch in a + b)):
                        ok = int(a) <= 65535 and int(b) <= 65535
                elif len(parts) == 3:
                    if (all(p and len(p) <= 10 for p in parts)
                            and all("0" <= ch <= "9" for p in parts for ch in p)):
                        ok = all(int(p) <= 4294967295 for p in parts)
            if not ok:
                errs.add("bad_community")
        allowed = set("0123456789_\\()[]{}|+*?.-,")
        pat_ok = False
        if 2 <= len(pat) <= 200 and pat[0] == "^" and pat[-1] == "$":
            body = pat[1:-1]
            if body and all(ch in allowed for ch in body):
                try:
                    re.compile(pat)
                    pat_ok = True
                except Exception:
                    pat_ok = False
        if not pat_ok:
            errs.add("bad_aspath_regex")
        if lp < 0 or lp > 4294967295:
            errs.add("local_pref_out_of_range")
        if med < 0 or med > 4294967295:
            errs.add("med_out_of_range")
        return {"task_id": tid, "status": "valid", "ok": not errs, "errors": sorted(errs)}

    def fn_roa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("ann", "roas") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        anns, roas = d.get("ann"), d.get("roas")
        if not isinstance(anns, list) or not isinstance(roas, list) or len(anns) > 500 or len(roas) > 500:
            return u.inv(tid, "bad_payload")

        def cidr(s):
            if not isinstance(s, str) or s.count("/") != 1:
                return None
            ip, pl = s.split("/")
            if not pl or len(pl) > 2 or any(ch < "0" or ch > "9" for ch in pl):
                return None
            p = int(pl)
            if p > 32:
                return None
            octs = ip.split(".")
            if len(octs) != 4:
                return None
            num = 0
            for o in octs:
                if not o or len(o) > 3 or any(ch < "0" or ch > "9" for ch in o):
                    return None
                if len(o) > 1 and o[0] == "0":
                    return None
                v = int(o)
                if v > 255:
                    return None
                num = (num << 8) | v
            mask = 0 if p == 0 else ((0xFFFFFFFF << (32 - p)) & 0xFFFFFFFF)
            return (num & mask, p, mask)

        def uint(s, hi):
            if not s or len(s) > 10 or any(ch < "0" or ch > "9" for ch in s):
                return None
            v = int(s)
            return v if v <= hi else None

        parsed_roas = []
        for r in roas:
            if not isinstance(r, str) or r.count(":") != 2:
                return u.inv(tid, "bad_payload")
            cp, ra, rl = r.split(":")
            net = cidr(cp)
            asn = uint(ra, 4294967295)
            ml = uint(rl, 32)
            if net is None or asn is None or ml is None or ml < net[1]:
                return u.inv(tid, "bad_payload")
            parsed_roas.append((net, asn, ml))
        out = []
        for a in anns:
            if not isinstance(a, str) or a.count(":") != 1:
                return u.inv(tid, "bad_payload")
            cp, aa = a.split(":")
            net = cidr(cp)
            asn = uint(aa, 4294967295)
            if net is None or asn is None:
                return u.inv(tid, "bad_payload")
            cover = [r for r in parsed_roas if r[0][1] <= net[1] and (net[0] & r[0][2]) == r[0][0]]
            if any(r[1] == asn and net[1] <= r[2] for r in cover):
                out.append("valid")
            elif any(r[1] == asn for r in cover):
                out.append("invalid_length")
            elif cover:
                out.append("invalid_asn")
            else:
                out.append("not_found")
        return {"task_id": tid, "status": "valid", "results": out, "total": len(out)}

    RENDER_FNS = {
        "sec-aws-rds-backup-window": fn_rds,
        "sec-aws-route-table-audit": fn_rtb,
        "sec-azure-aks-subnet-ips": fn_aks,
        "sec-bgp-aspath-community-lint": fn_bgp_lint,
        "sec-bgp-rpki-roa-audit": fn_roa,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_om(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("project",) if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(d.get("project"), str) or u.str_id(d.get("project")) is None:
            return u.inv(tid, "bad_input")
        has_csv = "items_csv" in d
        if not has_csv and "items" not in d:
            return u.need(tid, ["items"])
        rows = []
        if has_csv:
            raw = d.get("items_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("code", "req_years", "om", "war", "asb"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "bad_input")
                c = u.str_id(r[0])
                y = u.csv_int(r[1], 1, 20)
                o = u.csv_bool(r[2])
                w = u.csv_bool(r[3])
                a = u.csv_bool(r[4])
                if c is None or y is None or y not in (1, 2, 5, 10, 20) or o is None or w is None or a is None:
                    return u.inv(tid, "bad_input")
                rows.append((o, w, a))
        else:
            arr = d.get("items")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_input")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                c = it.get("code")
                if not isinstance(c, str) or u.str_id(c) is None:
                    return u.inv(tid, "bad_input")
                y = it.get("req_years")
                if type(y) is not int:
                    return u.inv(tid, "bad_input")
                y = u.int_in(y, 1, 20)
                if y is None or y not in (1, 2, 5, 10, 20):
                    return u.inv(tid, "bad_input")
                o = it.get("om")
                w = it.get("war")
                a = it.get("asb")
                if type(o) is not bool or type(w) is not bool or type(a) is not bool:
                    return u.inv(tid, "bad_input")
                rows.append((o, w, a))
        if len(rows) == 0:
            return u.inv(tid, "bad_input")
        m_om = sum(1 for x in rows if not x[0])
        m_war = sum(1 for x in rows if not x[1])
        m_asb = sum(1 for x in rows if not x[2])
        gaps = sum(1 for x in rows if not (x[0] and x[1] and x[2]))
        return {"task_id": tid, "status": "valid", "total": len(rows), "gaps": gaps, "missing_om": m_om, "missing_war": m_war, "missing_asb": m_asb, "ok": gaps == 0}

    def fn_render_p6(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("project", "tasks") if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(d.get("project"), str) or u.str_id(d.get("project")) is None:
            return u.inv(tid, "bad_input")
        arr = d.get("tasks")
        if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
            return u.inv(tid, "bad_input")
        n = os_ = oe = nl = lo = sf = hc = fo = 0
        for it in arr:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            i = it.get("id")
            if not isinstance(i, str) or u.str_id(i) is None:
                return u.inv(tid, "bad_input")
            vals = []
            for key, lo_b, hi_b in (("dur", 0, 100000), ("float", 0, 100000), ("lag", -100000, 100000)):
                v = it.get(key)
                if type(v) is not int:
                    return u.inv(tid, "bad_input")
                v = u.int_in(v, lo_b, hi_b)
                if v is None:
                    return u.inv(tid, "bad_input")
                vals.append(v)
            dur, flt, lag = vals
            pred = it.get("pred")
            succ = it.get("succ")
            hard = it.get("hard")
            if type(pred) is not bool or type(succ) is not bool or type(hard) is not bool:
                return u.inv(tid, "bad_input")
            rel = it.get("rel")
            if not isinstance(rel, str) or rel not in ("FS", "SS", "FF", "SF"):
                return u.inv(tid, "bad_input")
            n += 1
            if not pred:
                os_ += 1
            if not succ:
                oe += 1
            if lag < 0:
                nl += 1
            if lag > 0 and lag * 100 > dur * 5:
                lo += 1
            if rel == "SF":
                sf += 1
            if hard:
                hc += 1
            if flt > 44:
                fo += 1
        ok = os_ == 0 and oe == 0 and nl == 0 and lo == 0 and sf == 0 and hc == 0 and fo == 0
        return {"task_id": tid, "status": "valid", "activities": n, "open_start": os_, "open_finish": oe, "negative_lag": nl, "lag_over_5pct": lo, "sf_relations": sf, "hard_constraints": hc, "float_over_44": fo, "ok": ok}

    def fn_render_panel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("project", "spaces", "main_amps") if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(d.get("project"), str) or u.str_id(d.get("project")) is None:
            return u.inv(tid, "bad_input")
        sp = d.get("spaces")
        am = d.get("main_amps")
        if type(sp) is not int or type(am) is not int:
            return u.inv(tid, "bad_input")
        spaces = u.int_in(sp, 1, 200)
        amps = u.int_in(am, 1, 4000)
        if spaces is None or amps is None:
            return u.inv(tid, "bad_input")
        if "loads_csv" in d:
            raw = d.get("loads_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("phase", "va", "continuous"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            rows = []
            for r in parsed:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "bad_input")
                ph = r[0]
                if not isinstance(ph, str) or ph not in ("A", "B", "C"):
                    return u.inv(tid, "bad_input")
                va = u.csv_int(r[1], 1, 1000000)
                co = u.csv_bool(r[2])
                if va is None or co is None:
                    return u.inv(tid, "bad_input")
                rows.append((ph, va, co))
        else:
            if "loads" not in d:
                return u.need(tid, ["loads"])
            arr = d.get("loads")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_input")
            rows = []
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                ph = it.get("phase")
                if not isinstance(ph, str) or ph not in ("A", "B", "C"):
                    return u.inv(tid, "bad_input")
                va = it.get("va")
                co = it.get("continuous")
                if type(va) is not int or type(co) is not bool:
                    return u.inv(tid, "bad_input")
                va = u.int_in(va, 1, 1000000)
                if va is None:
                    return u.inv(tid, "bad_input")
                rows.append((ph, va, co))
        if len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        sa = sb = sc = ca = cb = cc = 0
        for ph, va, co in rows:
            if ph == "A":
                sa += va
                ca += va if co else 0
            elif ph == "B":
                sb += va
                cb += va if co else 0
            else:
                sc += va
                cc += va if co else 0
        total = sa + sb + sc
        if total <= 0:
            return u.inv(tid, "bad_input")
        mx = max(sa, sb, sc)
        bp = u.div_he(abs(3 * mx - total) * 10000, total)
        cap = amps * 120
        spaces_ok = len(rows) <= spaces
        cont_ok = ca * 5 <= cap * 4 and cb * 5 <= cap * 4 and cc * 5 <= cap * 4
        balanced = bp <= 1000
        return {"task_id": tid, "status": "valid", "phase_a": sa, "phase_b": sb, "phase_c": sc, "max_imbal_bp": bp, "balanced": balanced, "spaces_ok": spaces_ok, "cont_cap_ok": cont_ok, "ok": balanced and spaces_ok and cont_ok}

    def fn_render_pool(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("project", "length_ft", "width_ft", "depth_in", "bathers", "drains", "drain_rating_gpm", "bond_awg")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(d.get("project"), str) or u.str_id(d.get("project")) is None:
            return u.inv(tid, "bad_input")
        bounds = {"length_ft": (1, 200), "width_ft": (1, 100), "depth_in": (1, 240), "bathers": (1, 500), "drains": (1, 8), "drain_rating_gpm": (1, 5000), "bond_awg": (1, 20)}
        vals = {}
        for k, (ab, bb) in bounds.items():
            v = d.get(k)
            if type(v) is not int:
                return u.inv(tid, "bad_input")
            v = u.int_in(v, ab, bb)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[k] = v
        L = vals["length_ft"]
        W = vals["width_ft"]
        D = vals["depth_in"]
        B = vals["bathers"]
        dr = vals["drains"]
        rate = vals["drain_rating_gpm"]
        awg = vals["bond_awg"]
        gal = u.div_he(L * W * D * 748052, 1200000)
        gpm = u.div_he(gal, 360)
        per = u.div_he(gpm, dr)
        vgb = dr >= 2 and per <= rate
        bather_ok = B * 20 <= L * W
        nec = awg <= 8
        return {"task_id": tid, "status": "valid", "volume_gal": gal, "required_gpm": gpm, "per_drain_gpm": per, "vgb_ok": vgb, "bather_load_ok": bather_ok, "nec680_ok": nec, "ok": vgb and bather_ok and nec}

    def fn_render_pt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("project", "length_ft", "force_lb", "area_mils2", "e_ksi", "wobble_pct", "field_elong_mil")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(d.get("project"), str) or u.str_id(d.get("project")) is None:
            return u.inv(tid, "bad_input")
        bounds = {"length_ft": (1, 1000), "force_lb": (1, 1000000), "area_mils2": (1, 100000), "e_ksi": (1, 100000), "wobble_pct": (0, 50), "field_elong_mil": (1, 1000000)}
        vals = {}
        for k, (ab, bb) in bounds.items():
            v = d.get(k)
            if type(v) is not int:
                return u.inv(tid, "bad_input")
            v = u.int_in(v, ab, bb)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[k] = v
        L = vals["length_ft"]
        P = vals["force_lb"]
        A = vals["area_mils2"]
        E = vals["e_ksi"]
        w = vals["wobble_pct"]
        F = vals["field_elong_mil"]
        th = u.div_he(P * L * 12 * 1000 * (100 + w), A * E * 100)
        if th <= 0:
            return u.inv(tid, "bad_input")
        diff = F - th
        dev_bp = u.div_he(abs(diff) * 10000, th)
        within = abs(diff) * 100 <= th * 7
        return {"task_id": tid, "status": "valid", "theoretical_mil": th, "deviation_bp": dev_bp, "within_7pct": within, "ok": within}

    RENDER_FNS = {
        "mfg-om-warranty-closeout-audit": fn_render_om,
        "mfg-p6-schedule-dcma14-audit": fn_render_p6,
        "mfg-panelboard-phase-balance-qa": fn_render_panel,
        "mfg-pool-gunite-turnover-nec680": fn_render_pool,
        "mfg-post-tension-tendon-elongate": fn_render_pt,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
