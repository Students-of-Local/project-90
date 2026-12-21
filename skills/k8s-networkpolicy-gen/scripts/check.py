#!/usr/bin/env python3
"""Clean-room independent verifier for k8s-networkpolicy-gen."""
from __future__ import annotations
from datetime import date
import json
import re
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
    _NS_RE = re.compile(r"^[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?$", re.ASCII)
    _LBL_RE = re.compile(r"^[A-Za-z0-9](?:[-A-Za-z0-9_.]{0,61}[A-Za-z0-9])?$", re.ASCII)

    def fn_check_netpol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = [k for k in ("namespace", "edges") if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        ns = u.str_id(d.get("namespace"))
        if not isinstance(ns, str) or _NS_RE.fullmatch(ns) is None:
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
            if _LBL_RE.fullmatch(src) is None or _LBL_RE.fullmatch(dst) is None:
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

    def fn_check_quota(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = [k for k in ("namespace", "deployments", "headroom_pct") if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        ns = u.str_id(d.get("namespace"))
        if not isinstance(ns, str) or _NS_RE.fullmatch(ns) is None:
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

    def fn_check_s3audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = [k for k in ("bucket", "acl", "block_public_access", "statements") if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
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

    def fn_check_lifecycle(tid, d, u):
        import json
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = [k for k in ("bucket", "prefix", "rules") if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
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

    def fn_check_ansible(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = [k for k in ("playbook", "tasks") if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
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

    CHECK_FNS = {
        "k8s-networkpolicy-gen": fn_check_netpol,
        "k8s-resource-quota-calc": fn_check_quota,
        "s3-bucket-public-audit": fn_check_s3audit,
        "s3-lifecycle-policy-json": fn_check_lifecycle,
        "sec-ansible-playbook-lint": fn_check_ansible,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_argocd(tid, d, u):
        fields = ("env", "target_revision", "retry_limit", "app_namespace",
                  "dest_cluster", "allowed_namespaces", "allowed_clusters")
        err = "bad_argocd_policy"
        if not isinstance(d, dict):
            return u.inv(tid, err)
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, sorted(missing))
        env = d["env"]
        rev = d["target_revision"]
        retry = u.int_in(d["retry_limit"], 0, 5)
        ns = d["app_namespace"]
        cl = d["dest_cluster"]
        ans = d["allowed_namespaces"]
        acl = d["allowed_clusters"]
        bad = not isinstance(env, str) or env not in ("prod", "staging")
        bad = bad or not isinstance(rev, str) or len(rev) == 0 or rev.strip() != rev
        if bad:
            return u.inv(tid, err)
        is_head = rev.upper() == "HEAD"
        if env == "prod" and is_head:
            return u.inv(tid, err)
        bad = retry is None or not isinstance(ns, str) or not ns
        bad = bad or not isinstance(cl, str) or not cl
        bad = bad or not isinstance(ans, list) or not isinstance(acl, list)
        if bad or not ans or not acl:
            return u.inv(tid, err)
        good_strings = True
        for item in ans:
            if not isinstance(item, str) or item == "":
                good_strings = False
        for item in acl:
            if not isinstance(item, str) or item == "":
                good_strings = False
        if not good_strings:
            return u.inv(tid, err)
        ns_ok = ns in set(ans)
        cl_ok = cl in set(acl)
        if not ns_ok or not cl_ok:
            return u.inv(tid, err)
        return {"task_id": tid, "status": "valid", "pinned": not is_head,
                "prod_safe": env != "prod" or not is_head, "retry_limit": retry,
                "allowlisted": True}

    def fn_check_alb(tid, d, u):
        fields = ("listener_port", "redirect_port", "redirect_permanent",
                  "rule_priorities", "hc_interval", "hc_timeout", "dereg_delay")
        err = "bad_alb_listener"
        if not isinstance(d, dict):
            return u.inv(tid, err)
        missing = sorted(f for f in fields if f not in d)
        if missing:
            return u.need(tid, missing)
        lp = u.int_in(d["listener_port"], 1, 65535)
        rp = u.int_in(d["redirect_port"], 1, 65535)
        perm = d["redirect_permanent"]
        if lp != 80 or rp != 443 or type(perm) is not bool or perm is not True:
            return u.inv(tid, err)
        iv = u.int_in(d["hc_interval"], 5, 300)
        to = u.int_in(d["hc_timeout"], 2, 120)
        dd = u.int_in(d["dereg_delay"], 0, 3600)
        if iv is None or to is None or dd is None or iv <= to:
            return u.inv(tid, err)
        prios = d["rule_priorities"]
        if not isinstance(prios, list) or len(prios) == 0:
            return u.inv(tid, err)
        vals = []
        for item in prios:
            val = u.int_in(item, 1, 50000)
            if val is None:
                return u.inv(tid, err)
            vals.append(val)
        if len(set(vals)) != len(vals):
            return u.inv(tid, err)
        return {"task_id": tid, "status": "valid", "priority_count": len(vals),
                "unique_priorities": True, "hc_ok": True, "dereg_delay": dd}

    def fn_check_backup(tid, d, u):
        fields = ("lock_mode", "min_retention", "max_retention", "lifecycle_days",
                  "copy_targets", "source_region")
        err = "bad_backup_lock"
        if not isinstance(d, dict):
            return u.inv(tid, err)
        missing = sorted(f for f in fields if f not in d)
        if missing:
            return u.need(tid, missing)
        mode = d["lock_mode"]
        if not isinstance(mode, str) or mode.lower() not in ("governance", "compliance"):
            return u.inv(tid, err)
        lo = u.int_in(d["min_retention"], 1, 36500)
        hi = u.int_in(d["max_retention"], 1, 36500)
        life = u.int_in(d["lifecycle_days"], 1, 36500)
        if lo is None or hi is None or life is None:
            return u.inv(tid, err)
        if not (lo <= life <= hi):
            return u.inv(tid, err)
        src = d["source_region"]
        copies = d["copy_targets"]
        if not isinstance(src, str) or not src.strip():
            return u.inv(tid, err)
        if not isinstance(copies, list) or len(copies) == 0:
            return u.inv(tid, err)
        cross_count = 0
        for c in copies:
            if not isinstance(c, str) or not c.strip():
                return u.inv(tid, err)
            if c != src:
                cross_count += 1
        if cross_count == 0:
            return u.inv(tid, err)
        return {"task_id": tid, "status": "valid", "lock_mode_ok": True,
                "lifecycle_covered": True, "copy_count": cross_count, "immutable": True}

    def fn_check_suppression(tid, d, u):
        fields = ("rule", "applies_to", "reason", "stack_wide")
        err = "bad_suppression"
        if not isinstance(d, dict):
            return u.inv(tid, err)
        missing = sorted(f for f in fields if f not in d)
        if missing:
            return u.need(tid, missing)
        rule = d["rule"]
        applies = d["applies_to"]
        reason = d["reason"]
        wide = d["stack_wide"]
        if not isinstance(rule, str) or len(rule.strip()) == 0:
            return u.inv(tid, err)
        if type(wide) is not bool:
            return u.inv(tid, err)
        if wide:
            return u.inv(tid, err)
        if not isinstance(applies, list) or len(applies) == 0:
            return u.inv(tid, err)
        scoped = True
        for item in applies:
            if not isinstance(item, str) or len(item.strip()) == 0:
                scoped = False
        if not scoped:
            return u.inv(tid, err)
        if not isinstance(reason, str):
            return u.inv(tid, err)
        rs = reason.strip()
        low = rs.lower()
        generic = ("n/a", "na", "none", "temporary", "todo", "accepted risk")
        if len(rs) < 20 or len(rs.split()) < 3 or low in generic:
            return u.inv(tid, err)
        return {"task_id": tid, "status": "valid", "scoped": True,
                "reason_len": len(rs), "applies_count": len(applies)}

    def fn_check_cloudfront(tid, d, u):
        fields = ("origin_access", "viewer_protocol", "min_protocol")
        err = "bad_cloudfront"
        if not isinstance(d, dict):
            return u.inv(tid, err)
        missing = sorted(f for f in fields if f not in d)
        if missing:
            return u.need(tid, missing)
        oa = d["origin_access"]
        vp = d["viewer_protocol"]
        mp = d["min_protocol"]
        if not (isinstance(oa, str) and isinstance(vp, str) and isinstance(mp, str)):
            return u.inv(tid, err)
        if oa != "oac" or mp != "TLSv1.2_2021":
            return u.inv(tid, err)
        if vp != "https-only" and vp != "redirect-to-https":
            return u.inv(tid, err)
        return {"task_id": tid, "status": "valid", "oac": True,
                "viewer_https": True, "min_protocol_ok": True}

    CHECK_FNS = {
        "sec-argocd-app-sync-policy": fn_check_argocd,
        "sec-aws-alb-listener-rules": fn_check_alb,
        "sec-aws-backup-vault-lock": fn_check_backup,
        "sec-aws-cdk-nag-suppression": fn_check_suppression,
        "sec-aws-cloudfront-oac-lint": fn_check_cloudfront,
    }





    return CHECK_FNS


def _init_b2():
    def chk_rds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("instances") is None:
            return u.need(tid, ["instances"])
        arr = d["instances"]
        if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 100:
            return u.inv(tid, "bad_payload")
        found = []
        for it in arr:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_payload")
            ret = u.int_in(it.get("ret"), 0, 35)
            bw, mw = it.get("bw"), it.get("mw")
            prod, maz, dp = it.get("prod", False), it.get("maz", False), it.get("dp", False)
            if ret is None or not isinstance(bw, str) or not isinstance(mw, str):
                return u.inv(tid, "bad_payload")
            if not (isinstance(prod, bool) and isinstance(maz, bool) and isinstance(dp, bool)):
                return u.inv(tid, "bad_payload")
            if len(bw) != 11 or bw[2] != ":" or bw[5] != "-" or bw[8] != ":":
                return u.inv(tid, "bad_payload")
            bparts = (bw[0:2], bw[3:5], bw[6:8], bw[9:11])
            if any(len(p) != 2 or any(c < "0" or c > "9" for c in p) for p in bparts):
                return u.inv(tid, "bad_payload")
            bh1, bm1, bh2, bm2 = [int(p) for p in bparts]
            if not (0 <= bh1 < 24 and 0 <= bm1 < 60 and 0 <= bh2 < 24 and 0 <= bm2 < 60):
                return u.inv(tid, "bad_payload")
            bstart = bh1 * 60 + bm1
            bdur = (bh2 * 60 + bm2 - bstart) % 1440
            if bdur == 0:
                return u.inv(tid, "bad_payload")
            if len(mw) != 19 or mw[3] != ":" or mw[6] != ":" or mw[9] != "-" or mw[13] != ":" or mw[16] != ":":
                return u.inv(tid, "bad_payload")
            days = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
            if mw[0:3] not in days or mw[10:13] not in days:
                return u.inv(tid, "bad_payload")
            mparts = (mw[4:6], mw[7:9], mw[14:16], mw[17:19])
            if any(len(p) != 2 or any(c < "0" or c > "9" for c in p) for p in mparts):
                return u.inv(tid, "bad_payload")
            mh1, mm1, mh2, mm2 = [int(p) for p in mparts]
            if not (0 <= mh1 < 24 and 0 <= mm1 < 60 and 0 <= mh2 < 24 and 0 <= mm2 < 60):
                return u.inv(tid, "bad_payload")
            mstart = days.index(mw[0:3]) * 1440 + mh1 * 60 + mm1
            mdur = (days.index(mw[10:13]) * 1440 + mh2 * 60 + mm2 - mstart) % 10080
            if mdur == 0:
                return u.inv(tid, "bad_payload")
            if ret < 7:
                found.append("backup_retention_lt_7")
            if prod and not maz:
                found.append("prod_multi_az_disabled")
            if not dp:
                found.append("deletion_protection_missing")
            maint = {(mstart + i) % 10080 for i in range(mdur)}
            back = {(k * 1440 + bstart + i) % 10080 for k in range(7) for i in range(bdur)}
            if maint & back:
                found.append("window_overlap")
        return {"task_id": tid, "status": "valid", "instance_count": len(arr), "findings": sorted(set(found))}

    def chk_rtb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("rt", "sn") if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        rts, sns = d.get("rt"), d.get("sn")
        if not isinstance(rts, list) or not isinstance(sns, list) or len(rts) > 200 or len(sns) > 500:
            return u.inv(tid, "bad_payload")
        out = set()
        tables = {}
        nat_az = {}
        for rt in rts:
            if not isinstance(rt, dict):
                return u.inv(tid, "bad_payload")
            rid, az, routes = rt.get("i"), rt.get("z"), rt.get("r")
            if not isinstance(rid, str) or not rid or len(rid) > 40 or rid in tables:
                return u.inv(tid, "bad_payload")
            if not isinstance(az, str) or not az or len(az) > 40:
                return u.inv(tid, "bad_payload")
            if not isinstance(routes, list) or len(routes) > 200:
                return u.inv(tid, "bad_payload")
            entries = []
            for rs in routes:
                if not isinstance(rs, str) or rs.count(":") != 1:
                    return u.inv(tid, "bad_payload")
                dest, tgt = rs.split(":")
                ok = False
                if isinstance(dest, str) and dest.count("/") == 1:
                    ip, pl = dest.split("/")
                    parts = ip.split(".")
                    if (
                        1 <= len(pl) <= 2
                        and u.digits(pl)
                        and int(pl) <= 32
                        and len(parts) == 4
                        and all(
                            1 <= len(o) <= 3
                            and u.digits(o)
                            and (len(o) == 1 or o[0] != "0")
                            and int(o) <= 255
                            for o in parts
                        )
                    ):
                        ok = True
                if not ok or not tgt or len(tgt) > 60 or any(ch.isspace() for ch in tgt):
                    return u.inv(tid, "bad_payload")
                if tgt == "blackhole":
                    out.add("blackhole_route")
                if dest == "0.0.0.0/0" and tgt.startswith("nat"):
                    nat_az.setdefault(tgt, set()).add(az)
                entries.append((dest, tgt))
            tables[rid] = entries
        for sn in sns:
            if not isinstance(sn, dict):
                return u.inv(tid, "bad_payload")
            sid, pub, rtid = sn.get("i"), sn.get("u"), sn.get("r")
            if not isinstance(sid, str) or not sid or len(sid) > 40:
                return u.inv(tid, "bad_payload")
            if not isinstance(pub, bool) or not isinstance(rtid, str) or not rtid or len(rtid) > 40:
                return u.inv(tid, "bad_payload")
            if pub:
                has_igw = False
                for dest, tgt in tables.get(rtid, []):
                    if dest == "0.0.0.0/0" and tgt.startswith("igw"):
                        has_igw = True
                if not has_igw:
                    out.add("public_subnet_missing_igw")
        for target in nat_az:
            if len(nat_az[target]) > 1:
                out.add("nat_single_az_shared")
        return {"task_id": tid, "status": "valid", "findings": sorted(out),
                "route_table_count": len(rts), "subnet_count": len(sns)}

    def chk_aks(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("nodes", "max_pods", "surge", "subnet_cidr") if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        nodes = u.int_in(d.get("nodes"), 1, 10000)
        pods = u.int_in(d.get("max_pods"), 1, 250)
        surge = u.int_in(d.get("surge"), 0, 10000)
        cidr = d.get("subnet_cidr")
        host = None
        if isinstance(cidr, str) and cidr.count("/") == 1:
            ip, pl = cidr.split("/")
            octs = ip.split(".")
            if (pl and len(pl) <= 2 and all("0" <= ch <= "9" for ch in pl) and int(pl) <= 32
                    and len(octs) == 4):
                good = True
                for o in octs:
                    if (not o or len(o) > 3 or any(ch < "0" or ch > "9" for ch in o)
                            or (len(o) > 1 and o[0] == "0") or int(o) > 255):
                        good = False
                if good:
                    host = 32 - int(pl)
        if nodes is None or pods is None or surge is None or host is None:
            return u.inv(tid, "bad_payload")
        req = (nodes + surge + 1) * (pods + 1)
        cap = (1 << host) - 5
        return {"task_id": tid, "status": "valid", "required_ips": req,
                "usable_ips": cap, "fits": req <= cap}

    def chk_bgp_lint(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("communities", "as_path_regex", "local_pref", "med") if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        comms, pat = d.get("communities"), d.get("as_path_regex")
        lp, med = d.get("local_pref"), d.get("med")
        if not isinstance(comms, list) or len(comms) > 100 or not isinstance(pat, str):
            return u.inv(tid, "bad_payload")
        if type(lp) is not int or type(med) is not int:
            return u.inv(tid, "bad_payload")
        bad = []
        for c in comms:
            good = False
            if isinstance(c, str) and len(c) <= 33:
                bits = c.split(":")
                if len(bits) == 2:
                    if (bits[0] and bits[1] and len(bits[0]) <= 5 and len(bits[1]) <= 5
                            and bits[0].isascii() and bits[1].isascii()
                            and bits[0].isdigit() and bits[1].isdigit()):
                        good = int(bits[0]) <= 65535 and int(bits[1]) <= 65535
                elif len(bits) == 3:
                    if all(p and len(p) <= 10 and p.isascii() and p.isdigit() for p in bits):
                        good = max(int(p) for p in bits) <= 4294967295
            if not good:
                bad.append("bad_community")
        allowed = set("0123456789_\\()[]{}|+*?.-,")
        regex_ok = False
        if 2 <= len(pat) <= 200 and pat.startswith("^") and pat.endswith("$"):
            inner = pat[1:-1]
            if inner and set(inner) <= allowed:
                try:
                    re.compile(pat)
                    regex_ok = True
                except Exception:
                    regex_ok = False
        if not regex_ok:
            bad.append("bad_aspath_regex")
        if not (0 <= lp <= 4294967295):
            bad.append("local_pref_out_of_range")
        if not (0 <= med <= 4294967295):
            bad.append("med_out_of_range")
        return {"task_id": tid, "status": "valid", "ok": len(bad) == 0, "errors": sorted(set(bad))}

    def chk_roa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("ann", "roas") if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        anns, roas = d.get("ann"), d.get("roas")
        if not isinstance(anns, list) or not isinstance(roas, list) or len(anns) > 500 or len(roas) > 500:
            return u.inv(tid, "bad_payload")

        def cidr(s):
            if not isinstance(s, str) or s.count("/") != 1:
                return None
            ip, pl = s.split("/")
            if not pl or len(pl) > 2 or not pl.isascii() or not pl.isdigit() or int(pl) > 32:
                return None
            p = int(pl)
            octs = ip.split(".")
            if len(octs) != 4:
                return None
            val = 0
            for o in octs:
                if (not o or len(o) > 3 or not o.isascii() or not o.isdigit()
                        or (len(o) > 1 and o[0] == "0") or int(o) > 255):
                    return None
                val = val * 256 + int(o)
            keep = ((1 << 32) - 1) ^ ((1 << (32 - p)) - 1) if p else 0
            return (val & keep, p, keep)

        def num(s, hi):
            if not s or len(s) > 10 or not s.isascii() or not s.isdigit():
                return None
            n = int(s)
            return n if n <= hi else None

        rs = []
        for r in roas:
            if not isinstance(r, str) or r.count(":") != 2:
                return u.inv(tid, "bad_payload")
            a, b, c = r.split(":")
            net, asn, ml = cidr(a), num(b, 4294967295), num(c, 32)
            if net is None or asn is None or ml is None or ml < net[1]:
                return u.inv(tid, "bad_payload")
            rs.append((net, asn, ml))
        res = []
        for a in anns:
            if not isinstance(a, str) or a.count(":") != 1:
                return u.inv(tid, "bad_payload")
            x, y = a.split(":")
            net, asn = cidr(x), num(y, 4294967295)
            if net is None or asn is None:
                return u.inv(tid, "bad_payload")
            related = []
            for rn, ra, rm in rs:
                if rn[1] <= net[1] and (net[0] & rn[2]) == rn[0]:
                    related.append((ra, rm))
            status = "not_found"
            if related:
                matching = [rm for ra, rm in related if ra == asn]
                if any(net[1] <= rm for rm in matching):
                    status = "valid"
                elif matching:
                    status = "invalid_length"
                else:
                    status = "invalid_asn"
            res.append(status)
        return {"task_id": tid, "status": "valid", "results": res, "total": len(res)}

    CHECK_FNS = {
        "sec-aws-rds-backup-window": chk_rds,
        "sec-aws-route-table-audit": chk_rtb,
        "sec-azure-aks-subnet-ips": chk_aks,
        "sec-bgp-aspath-community-lint": chk_bgp_lint,
        "sec-bgp-rpki-roa-audit": chk_roa,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_om(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = []
        for key in ("project",):
            if key not in d:
                need_keys.append(key)
        if need_keys:
            return u.need(tid, sorted(need_keys))
        pv = d.get("project")
        if not isinstance(pv, str) or u.str_id(pv) is None:
            return u.inv(tid, "bad_input")
        if "items_csv" in d:
            raw = d.get("items_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("code", "req_years", "om", "war", "asb"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            flags = []
            for r in parsed:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "bad_input")
                code = u.str_id(r[0])
                years = u.csv_int(r[1], 1, 20)
                om = u.csv_bool(r[2])
                war = u.csv_bool(r[3])
                asb = u.csv_bool(r[4])
                if code is None or years not in (1, 2, 5, 10, 20) or om is None or war is None or asb is None:
                    return u.inv(tid, "bad_input")
                flags.append((om, war, asb))
        elif "items" in d:
            arr = d.get("items")
            if not isinstance(arr, list) or not (0 < len(arr) <= 50):
                return u.inv(tid, "bad_input")
            flags = []
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                code = it.get("code")
                if not isinstance(code, str) or u.str_id(code) is None:
                    return u.inv(tid, "bad_input")
                years = it.get("req_years")
                if type(years) is not int:
                    return u.inv(tid, "bad_input")
                years = u.int_in(years, 1, 20)
                if years not in (1, 2, 5, 10, 20):
                    return u.inv(tid, "bad_input")
                om = it.get("om")
                war = it.get("war")
                asb = it.get("asb")
                if type(om) is not bool or type(war) is not bool or type(asb) is not bool:
                    return u.inv(tid, "bad_input")
                flags.append((om, war, asb))
        else:
            return u.need(tid, ["items"])
        if len(flags) == 0:
            return u.inv(tid, "bad_input")
        missing_om = 0
        missing_war = 0
        missing_asb = 0
        gaps = 0
        for om, war, asb in flags:
            if not om:
                missing_om += 1
            if not war:
                missing_war += 1
            if not asb:
                missing_asb += 1
            if not (om and war and asb):
                gaps += 1
        return {"task_id": tid, "status": "valid", "total": len(flags), "gaps": gaps, "missing_om": missing_om, "missing_war": missing_war, "missing_asb": missing_asb, "ok": gaps == 0}

    def fn_check_p6(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = [k for k in ("project", "tasks") if k not in d]
        if need_keys:
            return u.need(tid, sorted(need_keys))
        pv = d.get("project")
        if not isinstance(pv, str) or u.str_id(pv) is None:
            return u.inv(tid, "bad_input")
        arr = d.get("tasks")
        if not isinstance(arr, list) or not (0 < len(arr) <= 50):
            return u.inv(tid, "bad_input")
        counts = {"n": 0, "os": 0, "oe": 0, "nl": 0, "lo": 0, "sf": 0, "hc": 0, "fo": 0}
        for it in arr:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            idv = it.get("id")
            if not isinstance(idv, str) or u.str_id(idv) is None:
                return u.inv(tid, "bad_input")
            dur = it.get("dur")
            flt = it.get("float")
            lag = it.get("lag")
            if type(dur) is not int or type(flt) is not int or type(lag) is not int:
                return u.inv(tid, "bad_input")
            dur = u.int_in(dur, 0, 100000)
            flt = u.int_in(flt, 0, 100000)
            lag = u.int_in(lag, -100000, 100000)
            if dur is None or flt is None or lag is None:
                return u.inv(tid, "bad_input")
            pred = it.get("pred")
            succ = it.get("succ")
            hard = it.get("hard")
            if type(pred) is not bool or type(succ) is not bool or type(hard) is not bool:
                return u.inv(tid, "bad_input")
            rel = it.get("rel")
            if not isinstance(rel, str) or rel not in ("FS", "SS", "FF", "SF"):
                return u.inv(tid, "bad_input")
            counts["n"] += 1
            counts["os"] += 0 if pred else 1
            counts["oe"] += 0 if succ else 1
            counts["nl"] += 1 if lag < 0 else 0
            counts["lo"] += 1 if lag > 0 and lag * 100 > dur * 5 else 0
            counts["sf"] += 1 if rel == "SF" else 0
            counts["hc"] += 1 if hard else 0
            counts["fo"] += 1 if flt > 44 else 0
        ok = counts["os"] == 0 and counts["oe"] == 0 and counts["nl"] == 0 and counts["lo"] == 0 and counts["sf"] == 0 and counts["hc"] == 0 and counts["fo"] == 0
        return {"task_id": tid, "status": "valid", "activities": counts["n"], "open_start": counts["os"], "open_finish": counts["oe"], "negative_lag": counts["nl"], "lag_over_5pct": counts["lo"], "sf_relations": counts["sf"], "hard_constraints": counts["hc"], "float_over_44": counts["fo"], "ok": ok}

    def fn_check_panel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = [k for k in ("project", "spaces", "main_amps") if k not in d]
        if need_keys:
            return u.need(tid, sorted(need_keys))
        pv = d.get("project")
        if not isinstance(pv, str) or u.str_id(pv) is None:
            return u.inv(tid, "bad_input")
        spv = d.get("spaces")
        amv = d.get("main_amps")
        if type(spv) is not int or type(amv) is not int:
            return u.inv(tid, "bad_input")
        spaces = u.int_in(spv, 1, 200)
        amps = u.int_in(amv, 1, 4000)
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
        elif "loads" in d:
            arr = d.get("loads")
            if not isinstance(arr, list) or not (0 < len(arr) <= 50):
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
        else:
            return u.need(tid, ["loads"])
        if len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        sums = {"A": 0, "B": 0, "C": 0}
        cont = {"A": 0, "B": 0, "C": 0}
        for ph, va, co in rows:
            sums[ph] += va
            if co:
                cont[ph] += va
        total = sums["A"] + sums["B"] + sums["C"]
        if total <= 0:
            return u.inv(tid, "bad_input")
        mx = max(sums["A"], sums["B"], sums["C"])
        bp = u.div_he(abs(3 * mx - total) * 10000, total)
        cap = amps * 120
        spaces_ok = len(rows) <= spaces
        cont_ok = cont["A"] * 5 <= cap * 4 and cont["B"] * 5 <= cap * 4 and cont["C"] * 5 <= cap * 4
        balanced = bp <= 1000
        return {"task_id": tid, "status": "valid", "phase_a": sums["A"], "phase_b": sums["B"], "phase_c": sums["C"], "max_imbal_bp": bp, "balanced": balanced, "spaces_ok": spaces_ok, "cont_cap_ok": cont_ok, "ok": balanced and spaces_ok and cont_ok}

    def fn_check_pool(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = [k for k in ("project", "length_ft", "width_ft", "depth_in", "bathers", "drains", "drain_rating_gpm", "bond_awg") if k not in d]
        if need_keys:
            return u.need(tid, sorted(need_keys))
        pv = d.get("project")
        if not isinstance(pv, str) or u.str_id(pv) is None:
            return u.inv(tid, "bad_input")
        bmap = {"length_ft": (1, 200), "width_ft": (1, 100), "depth_in": (1, 240), "bathers": (1, 500), "drains": (1, 8), "drain_rating_gpm": (1, 5000), "bond_awg": (1, 20)}
        vals = {}
        for k in bmap:
            v = d.get(k)
            if type(v) is not int:
                return u.inv(tid, "bad_input")
            v = u.int_in(v, bmap[k][0], bmap[k][1])
            if v is None:
                return u.inv(tid, "bad_input")
            vals[k] = v
        L = vals["length_ft"]
        W = vals["width_ft"]
        D = vals["depth_in"]
        gal = u.div_he(L * W * D * 748052, 1200000)
        gpm = u.div_he(gal, 360)
        per = u.div_he(gpm, vals["drains"])
        vgb = vals["drains"] >= 2 and per <= vals["drain_rating_gpm"]
        bather_ok = vals["bathers"] * 20 <= L * W
        nec = vals["bond_awg"] <= 8
        return {"task_id": tid, "status": "valid", "volume_gal": gal, "required_gpm": gpm, "per_drain_gpm": per, "vgb_ok": vgb, "bather_load_ok": bather_ok, "nec680_ok": nec, "ok": vgb and bather_ok and nec}

    def fn_check_pt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = [k for k in ("project", "length_ft", "force_lb", "area_mils2", "e_ksi", "wobble_pct", "field_elong_mil") if k not in d]
        if need_keys:
            return u.need(tid, sorted(need_keys))
        pv = d.get("project")
        if not isinstance(pv, str) or u.str_id(pv) is None:
            return u.inv(tid, "bad_input")
        bmap = {"length_ft": (1, 1000), "force_lb": (1, 1000000), "area_mils2": (1, 100000), "e_ksi": (1, 100000), "wobble_pct": (0, 50), "field_elong_mil": (1, 1000000)}
        vals = {}
        for k in bmap:
            v = d.get(k)
            if type(v) is not int:
                return u.inv(tid, "bad_input")
            v = u.int_in(v, bmap[k][0], bmap[k][1])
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

    CHECK_FNS = {
        "mfg-om-warranty-closeout-audit": fn_check_om,
        "mfg-p6-schedule-dcma14-audit": fn_check_p6,
        "mfg-panelboard-phase-balance-qa": fn_check_panel,
        "mfg-pool-gunite-turnover-nec680": fn_check_pool,
        "mfg-post-tension-tendon-elongate": fn_check_pt,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Service-to-service traffic matrix to default-deny NetworkPolicy YAML": "k8s-networkpolicy-gen",
  "Namespace pod specs + replica counts to exact ResourceQuota YAML": "k8s-resource-quota-calc",
  "Closeout O&M manuals, warranties & as-builts CSV vs spec index to gap audit": "mfg-om-warranty-closeout-audit",
  "XER/XML P6 schedule export to DCMA 14-Point open-end, lag & float audit": "mfg-p6-schedule-dcma14-audit",
  "Electrical panel schedule CSV to A/B/C phase balance, neutral & main cap QA": "mfg-panelboard-phase-balance-qa",
  "Pool shell dimensions + bather/turnover spec to gallons, pump GPM & NEC 680 QA": "mfg-pool-gunite-turnover-nec680",
  "Post-tensioned slab tendon lengths & jacking gauge logs to elongation QA": "mfg-post-tension-tendon-elongate",
  "S3 bucket policy & ACL JSON to public-exposure risk report": "s3-bucket-public-audit",
  "Storage tiering prose to valid AWS S3/R2 Lifecycle JSON": "s3-lifecycle-policy-json",
  "Ansible playbook YAML to FQCN, no_log & idempotency lint": "sec-ansible-playbook-lint",
  "Argo CD Application & AppProject YAML to sync & pin audit": "sec-argocd-app-sync-policy",
  "ALB Listener & TargetGroup JSON to HTTPS redirect & HC lint": "sec-aws-alb-listener-rules",
  "AWS Backup Plan & Vault Lock JSON to immutability & copy check": "sec-aws-backup-vault-lock",
  "CDK-nag / cfn-nag suppression JSON to broad-rule audit": "sec-aws-cdk-nag-suppression",
  "CloudFront Distribution JSON to OAC, HTTPS & TLS1.2 audit": "sec-aws-cloudfront-oac-lint",
  "AWS RDS/Aurora inventory JSON to backup & Multi-AZ audit": "sec-aws-rds-backup-window",
  "AWS VPC RouteTables JSON to blackhole & AZ NAT redundancy audit": "sec-aws-route-table-audit",
  "AKS node count, max-pods & surge spec to minimum subnet CIDR": "sec-azure-aks-subnet-ips",
  "BGP route-policy spec to AS-path regex & community validator": "sec-bgp-aspath-community-lint",
  "Announced BGP prefix-ASN pairs + RPKI ROAs to ROV status table": "sec-bgp-rpki-roa-audit"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
