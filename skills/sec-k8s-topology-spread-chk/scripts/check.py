#!/usr/bin/env python3
"""Clean-room independent verifier for sec-k8s-topology-spread-chk."""
from __future__ import annotations
import re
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

_TF_ADDR_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-[]")
_TF_ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:/@+,-")

def _valid_tf_address(s: Any) -> bool:
    if type(s) is not str or not (1 <= len(s) <= 256):
        return False
    if not ((s[0].isascii() and s[0].isalpha()) or s[0] == "_"):
        return False
    if any(c not in _TF_ADDR_CHARS for c in s):
        return False
    if ".." in s or s.endswith((".", "-", "[")):
        return False
    return True

def _valid_tf_id(s: Any) -> bool:
    if type(s) is not str or not (1 <= len(s) <= 512):
        return False
    if not ((s[0].isascii() and s[0].isalnum()) or s[0] in "_/"):
        return False
    return all(c in _TF_ID_CHARS for c in s)

def _module_is_git(src: str) -> bool:
    low = src.lower()
    if "::" in low or low.startswith(("./", "../", "/", "~")):
        return True
    if low.startswith(("git@", "ssh://", "git://", "http://", "https://", "file://", "hg@", "bzr@")):
        return True
    if any(h in low for h in ("github.com/", "gitlab.com/", "bitbucket.org/")):
        return True
    return "@" in src and ":" in src

def _module_git_ref(src: str) -> str:
    base = src.split("#", 1)[0]
    if "?" not in base:
        return ""
    vals = []
    for part in base.split("?", 1)[1].split("&"):
        if not part:
            continue
        key, _, val = part.partition("=")
        if key == "ref":
            vals.append(val)
    if len(vals) != 1:
        return ""
    return vals[0].strip()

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
  "sec-k8s-topology-spread-chk": "sec-k8s-topology-spread-chk",
  "sec-k8s-vpa-hpa-conflict": "sec-k8s-vpa-hpa-conflict",
  "sec-kafka-partition-calc": "sec-kafka-partition-calc",
  "sec-keda-scaledobject-bounds": "sec-keda-scaledobject-bounds",
  "sec-kustomize-overlay-audit": "sec-kustomize-overlay-audit",
  "sec-opentofu-encryption-cfg": "sec-opentofu-encryption-cfg",
  "sec-otel-collector-pipeline": "sec-otel-collector-pipeline",
  "sec-packer-hcl-build-lint": "sec-packer-hcl-build-lint",
  "sec-pg-wal-archive-sizing": "sec-pg-wal-archive-sizing",
  "sec-pulumi-stack-export-audit": "sec-pulumi-stack-export-audit",
  "sec-redis-maxmemory-calc": "sec-redis-maxmemory-calc",
  "sec-s3-intelligent-tier-roi": "sec-s3-intelligent-tier-roi",
  "sec-terragrunt-dag-order": "sec-terragrunt-dag-order",
  "sec-tf-backend-s3-encrypt": "sec-tf-backend-s3-encrypt",
  "sec-tf-foreach-key-stability": "sec-tf-foreach-key-stability",
  "sec-tf-module-pin-audit": "sec-tf-module-pin-audit",
  "sec-tf-provider-lock-audit": "sec-tf-provider-lock-audit",
  "sec-tf-sensitive-output-lint": "sec-tf-sensitive-output-lint",
  "sec-tf-state-drift-summary": "sec-tf-state-drift-summary",
  "sec-tls-ocsp-crl-chain-sim": "sec-tls-ocsp-crl-chain-sim"
}
REQ_FIELDS = {
  "sec-k8s-topology-spread-chk": [
    "topology_key",
    "max_skew",
    "min_domains",
    "selector_labels",
    "pod_labels"
  ],
  "sec-k8s-vpa-hpa-conflict": [
    "workload",
    "hpa_metrics",
    "vpa_metrics"
  ],
  "sec-kafka-partition-calc": [
    "ingress_mbps",
    "per_partition_mbps",
    "consumer_count",
    "consumer_mbps",
    "broker_count",
    "retention_days",
    "replication_factor"
  ],
  "sec-keda-scaledobject-bounds": [
    "min_replicas",
    "max_replicas",
    "cooldown_period",
    "polling_interval",
    "trigger_auth",
    "registered_auth"
  ],
  "sec-kustomize-overlay-audit": [
    "resources",
    "patches",
    "generators",
    "existing_paths",
    "image_tags",
    "patches_strategic_merge"
  ],
  "sec-opentofu-encryption-cfg": [
    "method",
    "key_providers",
    "fallback_chain"
  ],
  "sec-otel-collector-pipeline": [
    "receivers",
    "processors",
    "exporters",
    "pipelines"
  ],
  "sec-packer-hcl-build-lint": [
    "root_encrypted",
    "iso_url",
    "iso_sha256",
    "ssh_password",
    "temp_sg_cleanup"
  ],
  "sec-pg-wal-archive-sizing": [
    "wal_mb_per_s",
    "peak_pct",
    "retention_s"
  ],
  "sec-pulumi-stack-export-audit": [
    "pending_ops",
    "plain_secrets",
    "orphan_parents",
    "providers"
  ],
  "sec-redis-maxmemory-calc": [
    "key_count",
    "value_bytes",
    "overhead_bytes",
    "maxmemory_mb",
    "container_limit_mb"
  ],
  "sec-s3-intelligent-tier-roi": [
    "object_count",
    "object_size_kb",
    "accesses_per_month",
    "standard_cents_per_gb",
    "intelligent_cents_per_gb",
    "glacier_cents_per_gb",
    "monitoring_cents_per_1000"
  ],
  "sec-terragrunt-dag-order": [
    "modules"
  ],
  "sec-tf-backend-s3-encrypt": [
    "backend_type",
    "encrypt",
    "lock",
    "kms_key"
  ],
  "sec-tf-foreach-key-stability": [
    "resources"
  ],
  "sec-tf-module-pin-audit": [
    "modules"
  ],
  "sec-tf-provider-lock-audit": [
    "providers",
    "lock"
  ],
  "sec-tf-sensitive-output-lint": [
    "variables",
    "outputs"
  ],
  "sec-tf-state-drift-summary": [
    "changes"
  ],
  "sec-tls-ocsp-crl-chain-sim": [
    "at",
    "leaf_nb",
    "leaf_na",
    "root_nb",
    "root_na",
    "ocsp_next",
    "crl_next",
    "sig_valid"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-k8s-topology-spread-chk": [
    "max_skew",
    "min_domains",
    "pod_labels",
    "selector_labels",
    "topology_key"
  ],
  "sec-k8s-vpa-hpa-conflict": [
    "hpa_metrics",
    "vpa_metrics",
    "workload"
  ],
  "sec-kafka-partition-calc": [
    "broker_count",
    "consumer_count",
    "consumer_mbps",
    "ingress_mbps",
    "per_partition_mbps",
    "replication_factor",
    "retention_days"
  ],
  "sec-keda-scaledobject-bounds": [
    "cooldown_period",
    "max_replicas",
    "min_replicas",
    "polling_interval",
    "registered_auth",
    "trigger_auth"
  ],
  "sec-kustomize-overlay-audit": [
    "existing_paths",
    "generators",
    "image_tags",
    "patches",
    "patches_strategic_merge",
    "resources"
  ],
  "sec-opentofu-encryption-cfg": [
    "fallback_chain",
    "key_providers",
    "method"
  ],
  "sec-otel-collector-pipeline": [
    "exporters",
    "pipelines",
    "processors",
    "receivers"
  ],
  "sec-packer-hcl-build-lint": [
    "iso_sha256",
    "iso_url",
    "root_encrypted",
    "ssh_password",
    "temp_sg_cleanup"
  ],
  "sec-pg-wal-archive-sizing": [
    "peak_pct",
    "retention_s",
    "wal_mb_per_s"
  ],
  "sec-pulumi-stack-export-audit": [
    "orphan_parents",
    "pending_ops",
    "plain_secrets",
    "providers"
  ],
  "sec-redis-maxmemory-calc": [
    "container_limit_mb",
    "key_count",
    "maxmemory_mb",
    "overhead_bytes",
    "value_bytes"
  ],
  "sec-s3-intelligent-tier-roi": [
    "accesses_per_month",
    "glacier_cents_per_gb",
    "intelligent_cents_per_gb",
    "monitoring_cents_per_1000",
    "object_count",
    "object_size_kb",
    "standard_cents_per_gb"
  ],
  "sec-terragrunt-dag-order": [
    "modules"
  ],
  "sec-tf-backend-s3-encrypt": [
    "access_key",
    "backend_type",
    "encrypt",
    "kms_key",
    "lock",
    "secret_key"
  ],
  "sec-tf-foreach-key-stability": [
    "resources"
  ],
  "sec-tf-module-pin-audit": [
    "modules"
  ],
  "sec-tf-provider-lock-audit": [
    "lock",
    "providers"
  ],
  "sec-tf-sensitive-output-lint": [
    "outputs",
    "variables"
  ],
  "sec-tf-state-drift-summary": [
    "changes"
  ],
  "sec-tls-ocsp-crl-chain-sim": [
    "at",
    "crl_next",
    "leaf_na",
    "leaf_nb",
    "ocsp_next",
    "root_na",
    "root_nb",
    "sig_valid"
  ]
}.items()}
CSV_MODES = {}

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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_topology(tid, d, u):
        req = ("topology_key", "max_skew", "min_domains", "selector_labels", "pod_labels")
        if not isinstance(d, dict):
            d = {}
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        if not isinstance(d["topology_key"], str) or d["topology_key"] not in ("zone", "hostname"):
            return u.inv(tid, "bad_topology_key")
        ms = u.int_in(d["max_skew"], 1, 100)
        if ms is None:
            return u.inv(tid, "bad_max_skew")
        md = u.int_in(d["min_domains"], 1, 100)
        if md is None:
            return u.inv(tid, "bad_min_domains")
        allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.")

        def read_map(raw):
            if not isinstance(raw, str) or len(raw) > 200:
                return None
            if not raw:
                return {}
            seen = {}
            for item in raw.split(","):
                bits = item.split(":")
                if len(bits) != 2:
                    return None
                k, v = bits[0], bits[1]
                if k == "" or v == "" or k in seen:
                    return None
                if set(k) - allowed or set(v) - allowed:
                    return None
                seen[k] = v
            return seen

        sel = read_map(d["selector_labels"])
        pod = read_map(d["pod_labels"])
        if sel is None or pod is None:
            return u.inv(tid, "bad_labels")
        for k in sorted(sel):
            if pod.get(k) != sel[k]:
                return u.inv(tid, "selector_mismatch")
        return {"task_id": tid, "status": "valid", "topology_key": d["topology_key"], "max_skew": ms, "min_domains": md, "selector_count": len(sel)}

    def fn_check_vpa(tid, d, u):
        req = ("workload", "hpa_metrics", "vpa_metrics")
        if not isinstance(d, dict):
            d = {}
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        validchars = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.")
        wl = d["workload"]
        if not isinstance(wl, str) or len(wl) < 1 or len(wl) > 80 or (set(wl) - validchars):
            return u.inv(tid, "bad_workload")

        def parse_m(raw):
            if not isinstance(raw, str) or len(raw) > 40:
                return None
            if not raw:
                return []
            toks = raw.split(",")
            if len(set(toks)) != len(toks):
                return None
            for tok in toks:
                if tok != "cpu" and tok != "memory":
                    return None
            return toks

        hm = parse_m(d["hpa_metrics"])
        vm = parse_m(d["vpa_metrics"])
        if hm is None or vm is None:
            return u.inv(tid, "bad_metrics")
        if set(hm).intersection(vm):
            return u.inv(tid, "hpa_vpa_metric_conflict")
        return {"task_id": tid, "status": "valid", "workload": wl, "hpa_metrics": ",".join(sorted(hm)), "vpa_metrics": ",".join(sorted(vm))}

    def fn_check_kafka(tid, d, u):
        req = ("ingress_mbps", "per_partition_mbps", "consumer_count", "consumer_mbps", "broker_count", "retention_days", "replication_factor")
        if not isinstance(d, dict):
            d = {}
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        bounds = (("ingress_mbps", 1, 100000), ("per_partition_mbps", 1, 10000), ("consumer_count", 1, 100), ("consumer_mbps", 1, 10000), ("broker_count", 1, 100), ("retention_days", 1, 3650), ("replication_factor", 1, 10))
        vals = {}
        for name, lo, hi in bounds:
            v = u.int_in(d[name], lo, hi)
            if v is None:
                return u.inv(tid, "bad_" + name)
            vals[name] = v
        if vals["replication_factor"] > vals["broker_count"]:
            return u.inv(tid, "replication_exceeds_brokers")
        ing = vals["ingress_mbps"]
        need_cons = (ing - 1) // vals["consumer_mbps"] + 1
        if need_cons > vals["consumer_count"]:
            return u.inv(tid, "consumer_underprovisioned")
        p_prod = (ing - 1) // vals["per_partition_mbps"] + 1
        parts = max(p_prod, need_cons)
        if parts > 100000:
            return u.inv(tid, "too_many_partitions")
        total_bytes = ing * 86400000000 * vals["retention_days"] * vals["replication_factor"]
        tb100 = u.div_he(total_bytes * 100, vals["broker_count"] * (10 ** 12))
        return {"task_id": tid, "status": "valid", "partitions": parts, "disk_tb_x100": tb100}

    def fn_check_keda(tid, d, u):
        req = ("min_replicas", "max_replicas", "cooldown_period", "polling_interval", "trigger_auth", "registered_auth")
        if not isinstance(d, dict):
            d = {}
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        mn = u.int_in(d["min_replicas"], 0, 1000)
        if mn is None:
            return u.inv(tid, "bad_min_replicas")
        mx = u.int_in(d["max_replicas"], 1, 1000)
        if mx is None:
            return u.inv(tid, "bad_max_replicas")
        cd = u.int_in(d["cooldown_period"], 0, 3600)
        if cd is None:
            return u.inv(tid, "bad_cooldown_period")
        pi = u.int_in(d["polling_interval"], 1, 300)
        if pi is None:
            return u.inv(tid, "bad_polling_interval")
        if mn >= mx:
            return u.inv(tid, "replica_bounds")
        validchars = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.")
        ta = d["trigger_auth"]
        if not isinstance(ta, str) or len(ta) > 80:
            return u.inv(tid, "bad_trigger_auth")
        if ta != "" and (set(ta) - validchars):
            return u.inv(tid, "bad_trigger_auth")
        ra = d["registered_auth"]
        if not isinstance(ra, str) or len(ra) > 500:
            return u.inv(tid, "bad_registered_auth")
        names = []
        if ra != "":
            toks = ra.split(",")
            for tok in toks:
                if tok == "" or len(tok) > 80 or (set(tok) - validchars):
                    return u.inv(tid, "bad_registered_auth")
                if tok in names:
                    return u.inv(tid, "bad_registered_auth")
                names.append(tok)
        if ta != "" and ta not in names:
            return u.inv(tid, "auth_ref_missing")
        return {"task_id": tid, "status": "valid", "min_replicas": mn, "max_replicas": mx, "replica_span": mx - mn, "cooldown_period": cd, "polling_interval": pi}

    def fn_check_kustomize(tid, d, u):
        req = ("resources", "patches", "generators", "existing_paths", "image_tags", "patches_strategic_merge")
        if not isinstance(d, dict):
            d = {}
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        psm = d["patches_strategic_merge"]
        if not isinstance(psm, bool):
            return u.inv(tid, "bad_psm_bool")
        if psm:
            return u.inv(tid, "deprecated_psm")
        validchars = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./")

        def read_list(raw, chars):
            if not isinstance(raw, str) or len(raw) > 400:
                return None
            if not raw:
                return []
            items = raw.split(",")
            for item in items:
                if len(item) < 1 or len(item) > 120:
                    return None
                if set(item) - chars:
                    return None
            return items

        res = read_list(d["resources"], validchars)
        pat = read_list(d["patches"], validchars)
        gen = read_list(d["generators"], validchars)
        exist = read_list(d["existing_paths"], validchars)
        if res is None or pat is None or gen is None or exist is None:
            return u.inv(tid, "bad_path")
        for seq in (res, pat, gen, exist):
            for item in seq:
                if item.startswith("/") or ".." in item or "\\" in item:
                    return u.inv(tid, "bad_path")
        exist_set = set(exist)
        for p in res + pat + gen:
            if p not in exist_set:
                return u.inv(tid, "missing_path")
        imgs = read_list(d["image_tags"], validchars | set("-:@"))
        if imgs is None:
            return u.inv(tid, "bad_image_tags")
        for img in imgs:
            if img.endswith(":latest"):
                return u.inv(tid, "latest_image_tag")
        return {"task_id": tid, "status": "valid", "resource_count": len(res), "patch_count": len(pat), "generator_count": len(gen), "image_count": len(imgs)}

    CHECK_FNS = {
        "sec-k8s-topology-spread-chk": fn_check_topology,
        "sec-k8s-vpa-hpa-conflict": fn_check_vpa,
        "sec-kafka-partition-calc": fn_check_kafka,
        "sec-keda-scaledobject-bounds": fn_check_keda,
        "sec-kustomize-overlay-audit": fn_check_kustomize,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_opentofu(tid, d, u):
        need = ("method", "key_providers", "fallback_chain")
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        missing = sorted(x for x in need if x not in d or d.get(x) is None)
        if missing:
            return u.need(tid, missing)
        if d.get("method") != "aes_gcm" or not isinstance(d.get("method"), str):
            return u.inv(tid, "bad_method")
        providers = d.get("key_providers")
        if not isinstance(providers, list) or len(providers) == 0:
            return u.inv(tid, "bad_providers")
        ok = set()
        for item in providers:
            if not isinstance(item, str):
                return u.inv(tid, "bad_providers")
            val = u.str_id(item, cap=64)
            if val is None or val in ok:
                return u.inv(tid, "bad_providers")
            ok.add(val)
        chain = d.get("fallback_chain")
        if not isinstance(chain, list) or len(chain) == 0:
            return u.inv(tid, "bad_chain")
        walked = set()
        for item in chain:
            if not isinstance(item, str):
                return u.inv(tid, "bad_chain")
            val = u.str_id(item, cap=64)
            if val is None or val in walked or val not in ok:
                return u.inv(tid, "bad_chain")
            walked.add(val)
        return {"task_id": tid, "status": "valid", "method": "aes_gcm",
                "provider_count": len(ok), "chain_length": len(walked), "chain_ok": True}

    def fn_check_otel(tid, d, u):
        fields = ("receivers", "processors", "exporters", "pipelines")
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = sorted(f for f in fields if f not in d or d.get(f) is None)
        if absent:
            return u.need(tid, absent)
        declared = {}
        for key in ("receivers", "processors", "exporters"):
            raw = d.get(key)
            if not isinstance(raw, list):
                return u.inv(tid, "bad_pipeline")
            bucket = set()
            for item in raw:
                if not isinstance(item, str):
                    return u.inv(tid, "bad_pipeline")
                val = u.str_id(item, cap=64)
                if val is None or val in bucket:
                    return u.inv(tid, "bad_pipeline")
                bucket.add(val)
            declared[key] = bucket
        if len(declared["receivers"]) == 0 or len(declared["exporters"]) == 0:
            return u.inv(tid, "bad_pipeline")
        if "memory_limiter" not in declared["processors"]:
            return u.inv(tid, "bad_pipeline")
        plist = d.get("pipelines")
        if not isinstance(plist, list) or len(plist) == 0:
            return u.inv(tid, "bad_pipeline")
        used = {"receivers": set(), "processors": set(), "exporters": set()}
        pnames = set()
        for pipe in plist:
            if not isinstance(pipe, dict):
                return u.inv(tid, "bad_pipeline")
            pname = pipe.get("name")
            if not isinstance(pname, str):
                return u.inv(tid, "bad_pipeline")
            pval = u.str_id(pname, cap=64)
            if pval is None or pval in pnames:
                return u.inv(tid, "bad_pipeline")
            pnames.add(pval)
            for key in ("receivers", "processors", "exporters"):
                vals = pipe.get(key)
                if not isinstance(vals, list) or len(vals) == 0:
                    return u.inv(tid, "bad_pipeline")
                seen = set()
                seq = []
                for item in vals:
                    if not isinstance(item, str):
                        return u.inv(tid, "bad_pipeline")
                    val = u.str_id(item, cap=64)
                    if val is None or val in seen or val not in declared[key]:
                        return u.inv(tid, "bad_pipeline")
                    seen.add(val)
                    used[key].add(val)
                    seq.append(val)
                if key == "processors":
                    if "memory_limiter" not in seen:
                        return u.inv(tid, "bad_pipeline")
                    if "batch" in seen and seq.index("memory_limiter") > seq.index("batch"):
                        return u.inv(tid, "bad_pipeline")
        for key in ("receivers", "processors", "exporters"):
            if used[key] != declared[key]:
                return u.inv(tid, "bad_pipeline")
        return {"task_id": tid, "status": "valid", "pipeline_count": len(pnames),
                "wired": True, "memory_limiter_first": True}

    def fn_check_packer(tid, d, u):
        needed = ("root_encrypted", "iso_url", "iso_sha256", "ssh_password", "temp_sg_cleanup")
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        gap = sorted(f for f in needed if f not in d or d.get(f) is None)
        if gap:
            return u.need(tid, gap)
        enc = d.get("root_encrypted")
        cleanup = d.get("temp_sg_cleanup")
        if not isinstance(enc, bool) or not isinstance(cleanup, bool):
            return u.inv(tid, "bad_packer")
        iso = d.get("iso_url")
        sha = d.get("iso_sha256")
        secret = d.get("ssh_password")
        if not isinstance(iso, str) or not isinstance(sha, str) or not isinstance(secret, str):
            return u.inv(tid, "bad_packer")
        if len(iso) == 0 or len(iso) > 200:
            return u.inv(tid, "bad_packer")
        if not (iso.startswith("http://") or iso.startswith("https://")):
            return u.inv(tid, "bad_packer")
        if len(sha) != 64:
            return u.inv(tid, "bad_packer")
        for ch in sha:
            if ch not in "0123456789abcdef":
                return u.inv(tid, "bad_packer")
        if enc is not True or cleanup is not True or secret != "":
            return u.inv(tid, "bad_packer")
        return {"task_id": tid, "status": "valid", "encrypted": True, "iso_hash_ok": True,
                "ssh_clear": True, "sg_cleanup": True}

    def fn_check_wal(tid, d, u):
        fields = ("wal_mb_per_s", "peak_pct", "retention_s")
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = sorted(f for f in fields if f not in d or d.get(f) is None)
        if lacking:
            return u.need(tid, lacking)
        rate = u.int_in(d.get("wal_mb_per_s"), 1, 100000)
        mult = u.int_in(d.get("peak_pct"), 100, 1000)
        span = u.int_in(d.get("retention_s"), 60, 86400)
        if rate is None or mult is None or span is None:
            return u.inv(tid, "bad_wal")
        top = u.div_he(rate * mult, 100)
        kept = top * span
        return {
            "task_id": tid, "status": "valid",
            "peak_mbps": top,
            "retention_gb": u.div_he(kept, 1024),
            "max_wal_min_mb": u.div_he(kept, 2),
            "max_wal_max_mb": kept,
            "archive_mbps": u.div_he(top * 120, 100),
        }

    def fn_check_pulumi(tid, d, u):
        fields = ("pending_ops", "plain_secrets", "orphan_parents", "providers")
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = sorted(f for f in fields if f not in d or d.get(f) is None)
        if absent:
            return u.need(tid, absent)
        ops = u.int_in(d.get("pending_ops"), 0, 100000)
        if ops is None or ops != 0:
            return u.inv(tid, "bad_stack")
        sec = d.get("plain_secrets")
        orph = d.get("orphan_parents")
        plugs = d.get("providers")
        if not isinstance(sec, list) or not isinstance(orph, list):
            return u.inv(tid, "bad_stack")
        if len(sec) != 0 or len(orph) != 0:
            return u.inv(tid, "bad_stack")
        if not isinstance(plugs, list) or len(plugs) == 0:
            return u.inv(tid, "bad_stack")
        found = set()
        for entry in plugs:
            if not isinstance(entry, str):
                return u.inv(tid, "bad_stack")
            bits = entry.split("@")
            if len(bits) != 2:
                return u.inv(tid, "bad_stack")
            pname, pver = bits[0], bits[1]
            if u.str_id(pname, cap=40) is None or pver == "":
                return u.inv(tid, "bad_stack")
            points = 0
            for ch in pver:
                if ch == ".":
                    points += 1
                elif ch < "0" or ch > "9":
                    return u.inv(tid, "bad_stack")
            if points < 1 or entry in found:
                return u.inv(tid, "bad_stack")
            found.add(entry)
        return {"task_id": tid, "status": "valid", "pending_ops": 0,
                "provider_count": len(found), "secrets_clear": True, "orphans_clear": True}

    CHECK_FNS = {
        "sec-opentofu-encryption-cfg": fn_check_opentofu,
        "sec-otel-collector-pipeline": fn_check_otel,
        "sec-packer-hcl-build-lint": fn_check_packer,
        "sec-pg-wal-archive-sizing": fn_check_wal,
        "sec-pulumi-stack-export-audit": fn_check_pulumi,
    }

    _H1 = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

    _H2 = "fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210"
    return CHECK_FNS


def _init_b2():
    def check_redis(tid, d, u):
        bounds = (
            ("key_count", 1, 10**9), ("value_bytes", 1, 10**12),
            ("overhead_bytes", 0, 10**12), ("maxmemory_mb", 1, 10**8),
            ("container_limit_mb", 1, 10**8),
        )
        if type(d) is not dict:
            return u.need(tid, [k for k, _, _ in bounds])
        lacking = [k for k, _, _ in bounds if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        v = {}
        for k, lo_b, hi_b in bounds:
            val = u.int_in(d[k], lo_b, hi_b)
            if val is None:
                return u.inv(tid, "range_or_type")
            v[k] = val
        raw_bytes = v["key_count"] * (v["value_bytes"] + v["overhead_bytes"])
        dataset_mb = u.div_he(raw_bytes, 1048576)
        req_mb = v["maxmemory_mb"] + dataset_mb
        return {
            "task_id": tid, "status": "valid", "dataset_mb": dataset_mb,
            "fork_headroom_mb": dataset_mb, "required_container_mb": req_mb,
            "safe": (v["maxmemory_mb"] >= dataset_mb) and (req_mb <= v["container_limit_mb"]) and (v["maxmemory_mb"] < v["container_limit_mb"]),
        }

    def check_s3(tid, d, u):
        bounds = (
            ("object_count", 1, 10**9), ("object_size_kb", 1, 104857600),
            ("accesses_per_month", 0, 10**12), ("standard_cents_per_gb", 0, 10**6),
            ("intelligent_cents_per_gb", 0, 10**6), ("glacier_cents_per_gb", 0, 10**6),
            ("monitoring_cents_per_1000", 0, 10**6),
        )
        if type(d) is not dict:
            return u.need(tid, [k for k, _, _ in bounds])
        lacking = [k for k, _, _ in bounds if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        v = {}
        for k, lo_b, hi_b in bounds:
            val = u.int_in(d[k], lo_b, hi_b)
            if val is None:
                return u.inv(tid, "range_or_type")
            v[k] = val
        tot_kb = v["object_count"] * v["object_size_kb"]
        gib = 1048576
        is_exempt = v["object_size_kb"] <= 128
        mon_c = 0 if is_exempt else u.div_he(v["object_count"] * v["monitoring_cents_per_1000"], 1000)
        acc_base = u.div_he(v["accesses_per_month"], 1000)
        c_std = u.div_he(tot_kb * v["standard_cents_per_gb"], gib) + acc_base
        c_int = u.div_he(tot_kb * v["intelligent_cents_per_gb"], gib) + mon_c + acc_base
        c_gla = u.div_he(tot_kb * v["glacier_cents_per_gb"], gib) + u.div_he(v["accesses_per_month"] * 10, 1000)
        best_code = min((c_std, 1), (c_int, 2), (c_gla, 3))[1]
        return {
            "task_id": tid, "status": "valid", "standard_cents": c_std,
            "intelligent_cents": c_int, "glacier_cents": c_gla,
            "monitoring_cents": mon_c, "small_object_exempt": is_exempt,
            "best_class_code": best_code,
        }

    def check_dag(tid, d, u):
        if type(d) is not dict:
            return u.need(tid, ["modules"])
        raw_mods = d.get("modules")
        if raw_mods is None:
            return u.need(tid, ["modules"])
        if type(raw_mods) is not list or not (1 <= len(raw_mods) <= 20):
            return u.inv(tid, "modules_shape")
        dep_map: dict[str, list[str]] = {}
        for entry in raw_mods:
            if type(entry) is not str:
                return u.inv(tid, "module_type")
            tok = entry.strip()
            if not tok or len(tok) > 80:
                return u.inv(tid, "module_shape")
            if "=" in tok:
                pieces = tok.split("=")
                if len(pieces) != 2:
                    return u.inv(tid, "module_shape")
                mod_name, rhs = pieces
            else:
                mod_name, rhs = tok, ""
            if not mod_name or len(mod_name) > 40 or not mod_name[0].isalpha():
                return u.inv(tid, "module_name")
            if not all(ch.isalnum() or ch in "_-" for ch in mod_name):
                return u.inv(tid, "module_name")
            if mod_name in dep_map:
                return u.inv(tid, "duplicate_module")
            dep_list = rhs.split(",") if rhs else []
            if any(not dep for dep in dep_list):
                return u.inv(tid, "module_shape")
            dep_map[mod_name] = dep_list
        for deps in dep_map.values():
            if any(dep not in dep_map for dep in deps):
                return u.inv(tid, "unknown_dependency")
        sorted_names = sorted(dep_map.keys())
        pos = {nm: idx for idx, nm in enumerate(sorted_names)}
        n_mods = len(sorted_names)
        prereq_sets = {pos[nm]: {pos[dep] for dep in dep_map[nm]} for nm in sorted_names}
        total_edges = sum(len(s) for s in prereq_sets.values())
        done_set: set[int] = set()
        waves: list[list[int]] = []
        while len(done_set) < n_mods:
            ready = [idx for idx in range(n_mods) if idx not in done_set and prereq_sets[idx].issubset(done_set)]
            if not ready:
                return u.inv(tid, "dependency_cycle")
            waves.append(ready)
            done_set.update(ready)
        return {
            "task_id": tid, "status": "valid", "module_count": n_mods,
            "edge_count": total_edges, "acyclic": True,
            "apply_tiers": waves, "destroy_tiers": [list(w) for w in reversed(waves)],
        }

    def check_backend(tid, d, u):
        fields = ("backend_type", "encrypt", "lock", "kms_key")
        if type(d) is not dict:
            return u.need(tid, list(fields))
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        code_map = {"s3": 1, "gcs": 2, "azurerm": 3}
        btype = u.str_id(d["backend_type"], 20)
        if btype not in code_map:
            return u.inv(tid, "backend_type")
        enc_v, lock_v = d["encrypt"], d["lock"]
        if type(enc_v) is not bool or type(lock_v) is not bool:
            return u.inv(tid, "bool_type")
        if u.str_id(d["kms_key"], 80) is None:
            return u.inv(tid, "kms_key")
        has_creds = False
        for ck in ("access_key", "secret_key"):
            cv = d.get(ck)
            if cv is not None:
                if type(cv) is not str:
                    return u.inv(tid, "cred_type")
                if cv:
                    has_creds = True
        clean_creds = not has_creds
        return {
            "task_id": tid, "status": "valid", "backend_code": code_map[btype],
            "encrypted": enc_v, "locked": lock_v, "explicit_kms": True,
            "no_hardcoded_creds": clean_creds,
            "compliant": enc_v and lock_v and clean_creds,
        }

    def check_foreach(tid, d, u):
        if type(d) is not dict:
            return u.need(tid, ["resources"])
        if "resources" not in d or d["resources"] is None:
            return u.need(tid, ["resources"])
        items = d["resources"]
        if type(items) is not list or not (1 <= len(items) <= 50):
            return u.inv(tid, "resources_shape")
        stateful = (
            "aws_db_", "aws_rds_", "aws_dynamodb_", "aws_s3_bucket", "aws_iam_",
            "aws_subnet", "azurerm_mssql_", "azurerm_storage_", "google_sql_", "google_storage_",
        )
        flagged = []
        for pos, raw in enumerate(items):
            if type(raw) is not str:
                return u.inv(tid, "resource_type")
            tok = raw.strip()
            if not (1 <= len(tok) <= 90) or tok.count(":") != 1:
                return u.inv(tid, "resource_shape")
            res_type, strat = tok.split(":", 1)
            if (
                not (1 <= len(res_type) <= 60)
                or not res_type[0].isalpha()
                or not all(ch.isalnum() or ch in "_-" for ch in res_type)
            ):
                return u.inv(tid, "resource_type")
            if strat not in frozenset(("count", "for_each")):
                return u.inv(tid, "resource_mode")
            if strat == "count" and res_type.startswith(stateful):
                flagged.append(pos)
        return {
            "task_id": tid, "status": "valid", "resource_count": len(items),
            "risk_count": len(flagged), "risky_indices": flagged,
            "stable": not flagged,
        }

    CHECK_FNS = {
        "sec-redis-maxmemory-calc": check_redis,
        "sec-s3-intelligent-tier-roi": check_s3,
        "sec-terragrunt-dag-order": check_dag,
        "sec-tf-backend-s3-encrypt": check_backend,
        "sec-tf-foreach-key-stability": check_foreach,
    }
    return CHECK_FNS


def _init_b3():
    def check_module_pin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "modules" not in d:
            return u.need(tid, ["modules"])
        mods = d["modules"]
        if not isinstance(mods, list) or len(mods) > 200:
            return u.inv(tid, "bad_modules")
        out = []
        unp = 0
        for item in mods:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_module")
            source = item.get("source")
            if not isinstance(source, str) or source.strip() == "":
                return u.inv(tid, "bad_source")
            source = source.strip()
            git_src = _module_is_git(source)
            ok = False
            if git_src:
                kind = "git"
                r = _module_git_ref(source)
                if len(r) == 40 and all(ch in "0123456789abcdef" for ch in r):
                    ok = True
                elif r != "":
                    t = r[1:] if r[0] in "vV" else r
                    segs = t.split(".")
                    ok = len(segs) == 3 and all(s.isascii() and s.isdigit() and s != "" for s in segs)
                issue = "ok" if ok else "missing_ref"
            else:
                kind = "registry"
                v = item.get("version")
                if isinstance(v, str):
                    s = v.strip()
                    if s[:1] == "=":
                        s = s[1:].strip()
                    segs = s.split(".")
                    ok = len(segs) == 3 and all(s2.isascii() and s2.isdigit() and s2 != "" for s2 in segs)
                issue = "ok" if ok else "loose_version"
            if not ok:
                unp += 1
            out.append({"source": source, "kind": kind, "pinned": ok, "issue": issue})
        return {"task_id": tid, "status": "valid", "results": out, "unpinned": unp, "verdict": "PASS" if unp == 0 else "FAIL"}

    def check_provider_lock(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("providers", "lock") if k not in d]
        if missing:
            return u.need(tid, missing)
        provs, lock = d["providers"], d["lock"]
        if not isinstance(provs, list) or not isinstance(lock, list) or len(provs) > 200 or len(lock) > 200:
            return u.inv(tid, "bad_lists")
        lmap = {}
        order = []
        for entry in lock:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_lock")
            name = entry.get("name")
            if not isinstance(name, str) or not name.strip():
                return u.inv(tid, "bad_name")
            name = name.strip()
            if name in lmap:
                return u.inv(tid, "dup_lock")
            lmap[name] = entry
            order.append(name)

        def parse_ver(v):
            if not isinstance(v, str):
                return None
            parts = v.strip().split(".")
            if len(parts) != 3:
                return None
            nums = []
            for part in parts:
                if not (part.isascii() and part.isdigit()) or part == "":
                    return None
                nums.append(int(part))
            return nums[0], nums[1], nums[2]

        seen = []
        res = []
        bad = 0
        for spec in provs:
            if not isinstance(spec, dict):
                return u.inv(tid, "bad_provider")
            name = spec.get("name")
            if not isinstance(name, str) or not name.strip():
                return u.inv(tid, "bad_name")
            name = name.strip()
            if name in seen:
                return u.inv(tid, "dup_provider")
            seen.append(name)
            con = spec.get("constraint")
            if not isinstance(con, str):
                return u.inv(tid, "bad_constraint")
            problems = []
            le = lmap.get(name)
            if le is None:
                problems.append("missing_lock")
            else:
                lv = parse_ver(le.get("version"))
                cs = con.strip()
                okc = False
                if lv is not None:
                    if cs.startswith("~>"):
                        p = cs[2:].strip().split(".")
                        if len(p) == 2 and (p[0].isascii() and p[0].isdigit()) and (p[1].isascii() and p[1].isdigit()):
                            okc = lv >= (int(p[0]), int(p[1]), 0) and lv < (int(p[0]) + 1, 0, 0)
                        elif len(p) == 3 and all(x.isascii() and x.isdigit() and x != "" for x in p):
                            okc = lv >= (int(p[0]), int(p[1]), int(p[2])) and lv < (int(p[0]), int(p[1]) + 1, 0)
                    else:
                        if cs.startswith("="):
                            cs = cs[1:].strip()
                        cv = parse_ver(cs)
                        okc = cv is not None and cv == lv
                if not okc:
                    problems.append("constraint")
                lh = le.get("linux_h1")
                if not isinstance(lh, str) or not lh.startswith("h1:") or len(lh) <= 3:
                    problems.append("linux_hash")
                dh = le.get("darwin_h1")
                if not isinstance(dh, str) or not dh.startswith("h1:") or len(dh) <= 3:
                    problems.append("darwin_hash")
            if problems:
                bad += 1
            res.append({"name": name, "ok": len(problems) == 0, "issues": problems})
        extra = sorted([n for n in order if n not in seen])
        verdict = "PASS" if bad == 0 and len(extra) == 0 else "FAIL"
        return {"task_id": tid, "status": "valid", "results": res, "bad": bad, "extra": extra, "verdict": verdict}

    def check_sensitive(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("variables", "outputs") if k not in d]
        if missing:
            return u.need(tid, missing)
        vlist, olist = d["variables"], d["outputs"]
        if not isinstance(vlist, list) or not isinstance(olist, list) or len(vlist) > 200 or len(olist) > 200:
            return u.inv(tid, "bad_lists")
        words = ("password", "passwd", "token", "secret", "key")
        found = []
        for item in vlist:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_variable")
            name = item.get("name")
            if not isinstance(name, str) or name.strip() == "":
                return u.inv(tid, "bad_name")
            if "sensitive" in item and not isinstance(item["sensitive"], bool):
                return u.inv(tid, "bad_sensitive")
            name = name.strip()
            hit = False
            low = name.lower()
            for w in words:
                if w in low:
                    hit = True
                    break
            if hit:
                sens_ok = item.get("sensitive") is True
                dv = item.get("default")
                default_plain = dv is None or dv == ""
                if (not sens_ok) or (not default_plain):
                    found.append({"kind": "variable", "name": name, "missing_sensitive": not sens_ok, "secret_default": not default_plain})
        for item in olist:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_output")
            name = item.get("name")
            if not isinstance(name, str) or name.strip() == "":
                return u.inv(tid, "bad_name")
            if "sensitive" in item and not isinstance(item["sensitive"], bool):
                return u.inv(tid, "bad_sensitive")
            name = name.strip()
            low = name.lower()
            hit = False
            for w in words:
                if w in low:
                    hit = True
                    break
            if hit and item.get("sensitive") is not True:
                found.append({"kind": "output", "name": name, "missing_sensitive": True, "secret_default": False})
        return {"task_id": tid, "status": "valid", "findings": found, "count": len(found), "verdict": "PASS" if len(found) == 0 else "FAIL"}

    def check_drift(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "changes" not in d:
            return u.need(tid, ["changes"])
        changes = d["changes"]
        if not isinstance(changes, list) or len(changes) > 300:
            return u.inv(tid, "bad_changes")
        dmap = []
        orph = []
        imp = []
        for item in changes:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_change")
            address = item.get("address")
            if not isinstance(address, str) or address.strip() == "":
                return u.inv(tid, "bad_address")
            address = address.strip()
            if not _valid_tf_address(address):
                return u.inv(tid, "bad_address")
            action = item.get("action")
            if action == "update":
                attr = item.get("drift")
                if attr is not None and not isinstance(attr, str):
                    return u.inv(tid, "bad_drift")
                if isinstance(attr, str) and attr.strip() != "":
                    dmap.append((address, attr.strip()))
            elif action == "delete" or action == "orphan":
                orph.append(address)
            elif action == "import":
                ident = item.get("id")
                if not isinstance(ident, str) or ident.strip() == "":
                    return u.inv(tid, "bad_id")
                ident = ident.strip()
                if not _valid_tf_id(ident):
                    return u.inv(tid, "bad_id")
                imp.append((address, ident))
            else:
                return u.inv(tid, "bad_action")
        dmap.sort()
        orph.sort()
        imp.sort()
        commands = []
        for address in orph:
            commands.append("terraform state rm " + address)
        for address, ident in imp:
            commands.append("terraform import " + address + " " + ident)
        for address, _attr in dmap:
            commands.append("terraform refresh -target=" + address)
        drifts = [{"address": a, "attribute": b} for a, b in dmap]
        verdict = "CLEAN" if len(drifts) == 0 and len(orph) == 0 else "DRIFT"
        return {"task_id": tid, "status": "valid", "drifts": drifts, "orphans": orph, "commands": commands, "verdict": verdict}

    def check_tls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("at", "leaf_nb", "leaf_na", "root_nb", "root_na", "ocsp_next", "crl_next", "sig_valid")
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, missing)
        parsed = {}
        for f in fields[:-1]:
            val = u.parse_date(d[f])
            if val is None:
                return u.inv(tid, "bad_date")
            parsed[f] = val
        sig = d["sig_valid"]
        if not isinstance(sig, bool):
            return u.inv(tid, "bad_bool")
        now = parsed["at"]
        leaf_ok = parsed["leaf_nb"] <= now and now <= parsed["leaf_na"]
        root_ok = parsed["root_nb"] <= now and now <= parsed["root_na"]
        ocsp_ok = parsed["ocsp_next"] >= now
        crl_ok = parsed["crl_next"] >= now
        trusted = leaf_ok and root_ok and ocsp_ok and crl_ok and sig
        return {"task_id": tid, "status": "valid", "leaf_time_ok": leaf_ok, "root_time_ok": root_ok, "ocsp_fresh": ocsp_ok, "crl_fresh": crl_ok, "signature_ok": sig, "verdict": "TRUSTED" if trusted else "REJECTED"}

    CHECK_FNS = {
        "sec-tf-module-pin-audit": check_module_pin,
        "sec-tf-provider-lock-audit": check_provider_lock,
        "sec-tf-sensitive-output-lint": check_sensitive,
        "sec-tf-state-drift-summary": check_drift,
        "sec-tls-ocsp-crl-chain-sim": check_tls,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Kubernetes topologySpreadConstraints YAML to HA skew audit": "sec-k8s-topology-spread-chk",
  "K8s HPA + VPA YAML bundle to CPU/memory thrash conflict audit": "sec-k8s-vpa-hpa-conflict",
  "Kafka topic MB/s, retention days & consumer count to sizing JSON": "sec-kafka-partition-calc",
  "KEDA ScaledObject YAML to replica bounds & trigger auth check": "sec-keda-scaledobject-bounds",
  "Kustomize base & overlay kustomization.yaml to path & tag lint": "sec-kustomize-overlay-audit",
  "OpenTofu state encryption HCL to key-provider & fallback check": "sec-opentofu-encryption-cfg",
  "OpenTelemetry Collector YAML to pipeline DAG & memory_limiter": "sec-otel-collector-pipeline",
  "HashiCorp Packer .pkr.hcl to disk encryption & ISO hash lint": "sec-packer-hcl-build-lint",
  "Postgres WAL generation MB/s + archive target to disk & IOPS": "sec-pg-wal-archive-sizing",
  "Pulumi stack export JSON to pending ops & secret audit": "sec-pulumi-stack-export-audit",
  "Redis key count, value bytes & fork ratio to maxmemory plan": "sec-redis-maxmemory-calc",
  "S3 object size & access histogram to storage-class cent model": "sec-s3-intelligent-tier-roi",
  "Multi-env terragrunt.hcl tree to acyclic apply/destroy DAG": "sec-terragrunt-dag-order",
  "Terraform remote backend HCL to encryption & locking audit": "sec-tf-backend-s3-encrypt",
  "Terraform .tf stateful resources to count-vs-for_each lint": "sec-tf-foreach-key-stability",
  "Terraform .tf module blocks to immutable ref/version pin audit": "sec-tf-module-pin-audit",
  ".terraform.lock.hcl + versions.tf to hash & platform audit": "sec-tf-provider-lock-audit",
  "Terraform variables & outputs to sensitive = true coverage audit": "sec-tf-sensitive-output-lint",
  "Terraform plan & state JSON to resource attribute drift card": "sec-tf-state-drift-summary",
  "PEM cert chain + OCSP/CRL metadata to revocation & date verdict": "sec-tls-ocsp-crl-chain-sim"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        # Diagnose exact differing bullet key(s) from the model's rendered envelope vs raw memo!
        return ["FIX: payload disagrees with memo bullets. Copy EVERY bullet value verbatim: keep [...] arrays of objects as single objects (do NOT split object keys into separate dicts), preserve exact \n escapes inside quoted CSV strings, and emit compact single-line JSON with no spaces or newlines."]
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
