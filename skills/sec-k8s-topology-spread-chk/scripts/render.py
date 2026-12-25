#!/usr/bin/env python3
"""Deterministic renderer for sec-k8s-topology-spread-chk."""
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
import sys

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
    def fn_render_topology(tid, d, u):
        req = ("topology_key", "max_skew", "min_domains", "selector_labels", "pod_labels")
        if not isinstance(d, dict):
            d = {}
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        tk = d["topology_key"]
        if not isinstance(tk, str) or tk not in ("zone", "hostname"):
            return u.inv(tid, "bad_topology_key")
        ms = u.int_in(d["max_skew"], 1, 100)
        if ms is None:
            return u.inv(tid, "bad_max_skew")
        md = u.int_in(d["min_domains"], 1, 100)
        if md is None:
            return u.inv(tid, "bad_min_domains")
        alnum = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

        def parse_labels(s):
            if not isinstance(s, str) or len(s) > 200:
                return None
            if s == "":
                return {}
            out = {}
            for part in s.split(","):
                if part.count(":") != 1:
                    return None
                k, v = part.split(":")
                if not k or not v or k in out:
                    return None
                if any(ch not in alnum + "_-." for ch in k) or any(ch not in alnum + "_-." for ch in v):
                    return None
                out[k] = v
            return out

        sel = parse_labels(d["selector_labels"])
        pod = parse_labels(d["pod_labels"])
        if sel is None or pod is None:
            return u.inv(tid, "bad_labels")
        for k in sorted(sel):
            if pod.get(k) != sel[k]:
                return u.inv(tid, "selector_mismatch")
        return {"task_id": tid, "status": "valid", "topology_key": tk, "max_skew": ms, "min_domains": md, "selector_count": len(sel)}

    def fn_render_vpa(tid, d, u):
        req = ("workload", "hpa_metrics", "vpa_metrics")
        if not isinstance(d, dict):
            d = {}
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        wl = d["workload"]
        alnum = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        if not isinstance(wl, str) or not (1 <= len(wl) <= 80) or any(ch not in alnum + "_-." for ch in wl):
            return u.inv(tid, "bad_workload")

        def parse_m(raw):
            if not isinstance(raw, str) or len(raw) > 40:
                return None
            if raw == "":
                return []
            vals = []
            for tok in raw.split(","):
                if tok not in ("cpu", "memory"):
                    return None
                if tok in vals:
                    return None
                vals.append(tok)
            return vals

        hm = parse_m(d["hpa_metrics"])
        vm = parse_m(d["vpa_metrics"])
        if hm is None or vm is None:
            return u.inv(tid, "bad_metrics")
        if any(tok in vm for tok in hm):
            return u.inv(tid, "hpa_vpa_metric_conflict")
        return {"task_id": tid, "status": "valid", "workload": wl, "hpa_metrics": ",".join(sorted(hm)), "vpa_metrics": ",".join(sorted(vm))}

    def fn_render_kafka(tid, d, u):
        req = ("ingress_mbps", "per_partition_mbps", "consumer_count", "consumer_mbps", "broker_count", "retention_days", "replication_factor")
        if not isinstance(d, dict):
            d = {}
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        ing = u.int_in(d["ingress_mbps"], 1, 100000)
        if ing is None:
            return u.inv(tid, "bad_ingress_mbps")
        pp = u.int_in(d["per_partition_mbps"], 1, 10000)
        if pp is None:
            return u.inv(tid, "bad_per_partition_mbps")
        cc = u.int_in(d["consumer_count"], 1, 100)
        if cc is None:
            return u.inv(tid, "bad_consumer_count")
        cm = u.int_in(d["consumer_mbps"], 1, 10000)
        if cm is None:
            return u.inv(tid, "bad_consumer_mbps")
        bc = u.int_in(d["broker_count"], 1, 100)
        if bc is None:
            return u.inv(tid, "bad_broker_count")
        rd = u.int_in(d["retention_days"], 1, 3650)
        if rd is None:
            return u.inv(tid, "bad_retention_days")
        rf = u.int_in(d["replication_factor"], 1, 10)
        if rf is None:
            return u.inv(tid, "bad_replication_factor")
        if rf > bc:
            return u.inv(tid, "replication_exceeds_brokers")
        need_cons = (ing + cm - 1) // cm
        if need_cons > cc:
            return u.inv(tid, "consumer_underprovisioned")
        p_prod = (ing + pp - 1) // pp
        parts = p_prod if p_prod > need_cons else need_cons
        if parts > 100000:
            return u.inv(tid, "too_many_partitions")
        total_bytes = ing * 86400000000 * rd * rf
        tb100 = u.div_he(total_bytes * 100, bc * (10 ** 12))
        return {"task_id": tid, "status": "valid", "partitions": parts, "disk_tb_x100": tb100}

    def fn_render_keda(tid, d, u):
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
        alnum = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

        def good_name(s):
            return isinstance(s, str) and 1 <= len(s) <= 80 and all(ch in alnum + "_-." for ch in s)

        ta = d["trigger_auth"]
        if not isinstance(ta, str) or len(ta) > 80 or (ta != "" and not good_name(ta)):
            return u.inv(tid, "bad_trigger_auth")
        ra = d["registered_auth"]
        if not isinstance(ra, str) or len(ra) > 500:
            return u.inv(tid, "bad_registered_auth")
        names = []
        if ra != "":
            for tok in ra.split(","):
                if not good_name(tok) or tok in names:
                    return u.inv(tid, "bad_registered_auth")
                names.append(tok)
        if ta != "" and ta not in names:
            return u.inv(tid, "auth_ref_missing")
        return {"task_id": tid, "status": "valid", "min_replicas": mn, "max_replicas": mx, "replica_span": mx - mn, "cooldown_period": cd, "polling_interval": pi}

    def fn_render_kustomize(tid, d, u):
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
        alnum = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

        def parse_paths(raw):
            if not isinstance(raw, str) or len(raw) > 400:
                return None
            if raw == "":
                return []
            out = []
            for part in raw.split(","):
                if not (1 <= len(part) <= 120):
                    return None
                if part.startswith("/") or ".." in part or "\\" in part:
                    return None
                if any(ch not in alnum + "_-./" for ch in part):
                    return None
                out.append(part)
            return out

        def parse_images(raw):
            if not isinstance(raw, str) or len(raw) > 400:
                return None
            if raw == "":
                return []
            out = []
            for part in raw.split(","):
                if not (1 <= len(part) <= 120):
                    return None
                if any(ch not in alnum + "_-./:@" for ch in part):
                    return None
                out.append(part)
            return out

        res = parse_paths(d["resources"])
        pat = parse_paths(d["patches"])
        gen = parse_paths(d["generators"])
        exist = parse_paths(d["existing_paths"])
        if res is None or pat is None or gen is None or exist is None:
            return u.inv(tid, "bad_path")
        exist_set = set(exist)
        for p in res + pat + gen:
            if p not in exist_set:
                return u.inv(tid, "missing_path")
        imgs = parse_images(d["image_tags"])
        if imgs is None:
            return u.inv(tid, "bad_image_tags")
        for img in imgs:
            if img.endswith(":latest"):
                return u.inv(tid, "latest_image_tag")
        return {"task_id": tid, "status": "valid", "resource_count": len(res), "patch_count": len(pat), "generator_count": len(gen), "image_count": len(imgs)}

    RENDER_FNS = {
        "sec-k8s-topology-spread-chk": fn_render_topology,
        "sec-k8s-vpa-hpa-conflict": fn_render_vpa,
        "sec-kafka-partition-calc": fn_render_kafka,
        "sec-keda-scaledobject-bounds": fn_render_keda,
        "sec-kustomize-overlay-audit": fn_render_kustomize,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_opentofu(tid, d, u):
        req = ("method", "key_providers", "fallback_chain")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        method = d.get("method")
        if not isinstance(method, str) or method != "aes_gcm":
            return u.inv(tid, "bad_method")
        provs = d.get("key_providers")
        if not isinstance(provs, list) or not provs:
            return u.inv(tid, "bad_providers")
        seen = set()
        for p in provs:
            if not isinstance(p, str):
                return u.inv(tid, "bad_providers")
            pid = u.str_id(p, cap=64)
            if pid is None or pid in seen:
                return u.inv(tid, "bad_providers")
            seen.add(pid)
        chain = d.get("fallback_chain")
        if not isinstance(chain, list) or not chain:
            return u.inv(tid, "bad_chain")
        cseen = set()
        for c in chain:
            if not isinstance(c, str):
                return u.inv(tid, "bad_chain")
            cid = u.str_id(c, cap=64)
            if cid is None or cid in cseen or cid not in seen:
                return u.inv(tid, "bad_chain")
            cseen.add(cid)
        return {"task_id": tid, "status": "valid", "method": "aes_gcm",
                "provider_count": len(seen), "chain_length": len(cseen), "chain_ok": True}

    def fn_render_otel(tid, d, u):
        req = ("receivers", "processors", "exporters", "pipelines")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        comp = {}
        for key in ("receivers", "processors", "exporters"):
            vals = d.get(key)
            if not isinstance(vals, list):
                return u.inv(tid, "bad_pipeline")
            s = set()
            for v in vals:
                if not isinstance(v, str):
                    return u.inv(tid, "bad_pipeline")
                vid = u.str_id(v, cap=64)
                if vid is None or vid in s:
                    return u.inv(tid, "bad_pipeline")
                s.add(vid)
            comp[key] = s
        if not comp["receivers"] or not comp["exporters"] or "memory_limiter" not in comp["processors"]:
            return u.inv(tid, "bad_pipeline")
        pipes = d.get("pipelines")
        if not isinstance(pipes, list) or not pipes:
            return u.inv(tid, "bad_pipeline")
        wired = {"receivers": set(), "processors": set(), "exporters": set()}
        names = set()
        for p in pipes:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_pipeline")
            nm = p.get("name")
            if not isinstance(nm, str):
                return u.inv(tid, "bad_pipeline")
            nid = u.str_id(nm, cap=64)
            if nid is None or nid in names:
                return u.inv(tid, "bad_pipeline")
            names.add(nid)
            for key in ("receivers", "processors", "exporters"):
                arr = p.get(key)
                if not isinstance(arr, list) or not arr:
                    return u.inv(tid, "bad_pipeline")
                local = set()
                ordered = []
                for x in arr:
                    if not isinstance(x, str):
                        return u.inv(tid, "bad_pipeline")
                    xid = u.str_id(x, cap=64)
                    if xid is None or xid in local or xid not in comp[key]:
                        return u.inv(tid, "bad_pipeline")
                    local.add(xid)
                    wired[key].add(xid)
                    ordered.append(xid)
                if key == "processors":
                    if "memory_limiter" not in local:
                        return u.inv(tid, "bad_pipeline")
                    if "batch" in local and ordered.index("memory_limiter") > ordered.index("batch"):
                        return u.inv(tid, "bad_pipeline")
        for key in ("receivers", "processors", "exporters"):
            if wired[key] != comp[key]:
                return u.inv(tid, "bad_pipeline")
        return {"task_id": tid, "status": "valid", "pipeline_count": len(names),
                "wired": True, "memory_limiter_first": True}

    def fn_render_packer(tid, d, u):
        req = ("root_encrypted", "iso_url", "iso_sha256", "ssh_password", "temp_sg_cleanup")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        root = d.get("root_encrypted")
        sg = d.get("temp_sg_cleanup")
        if not isinstance(root, bool) or not isinstance(sg, bool):
            return u.inv(tid, "bad_packer")
        url = d.get("iso_url")
        digest = d.get("iso_sha256")
        pw = d.get("ssh_password")
        if not isinstance(url, str) or not isinstance(digest, str) or not isinstance(pw, str):
            return u.inv(tid, "bad_packer")
        if not url or len(url) > 200 or not (url.startswith("https://") or url.startswith("http://")):
            return u.inv(tid, "bad_packer")
        if len(digest) != 64:
            return u.inv(tid, "bad_packer")
        for ch in digest:
            if ch not in "0123456789abcdef":
                return u.inv(tid, "bad_packer")
        if not root or not sg or pw != "":
            return u.inv(tid, "bad_packer")
        return {"task_id": tid, "status": "valid", "encrypted": True, "iso_hash_ok": True,
                "ssh_clear": True, "sg_cleanup": True}

    def fn_render_wal(tid, d, u):
        req = ("wal_mb_per_s", "peak_pct", "retention_s")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        w = u.int_in(d.get("wal_mb_per_s"), 1, 100000)
        p = u.int_in(d.get("peak_pct"), 100, 1000)
        r = u.int_in(d.get("retention_s"), 60, 86400)
        if w is None or p is None or r is None:
            return u.inv(tid, "bad_wal")
        peak = u.div_he(w * p, 100)
        retention_mb = peak * r
        return {
            "task_id": tid, "status": "valid",
            "peak_mbps": peak,
            "retention_gb": u.div_he(retention_mb, 1024),
            "max_wal_min_mb": u.div_he(retention_mb, 2),
            "max_wal_max_mb": retention_mb,
            "archive_mbps": u.div_he(peak * 120, 100),
        }

    def fn_render_pulumi(tid, d, u):
        req = ("pending_ops", "plain_secrets", "orphan_parents", "providers")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        pending = u.int_in(d.get("pending_ops"), 0, 100000)
        if pending is None or pending != 0:
            return u.inv(tid, "bad_stack")
        secrets = d.get("plain_secrets")
        orphans = d.get("orphan_parents")
        providers = d.get("providers")
        if not isinstance(secrets, list) or not isinstance(orphans, list):
            return u.inv(tid, "bad_stack")
        if len(secrets) != 0 or len(orphans) != 0:
            return u.inv(tid, "bad_stack")
        if not isinstance(providers, list) or not providers:
            return u.inv(tid, "bad_stack")
        names = set()
        for item in providers:
            if not isinstance(item, str):
                return u.inv(tid, "bad_stack")
            parts = item.split("@")
            if len(parts) != 2:
                return u.inv(tid, "bad_stack")
            name, ver = parts[0], parts[1]
            if u.str_id(name, cap=40) is None or not ver:
                return u.inv(tid, "bad_stack")
            dots = 0
            for ch in ver:
                if ch == ".":
                    dots += 1
                elif ch < "0" or ch > "9":
                    return u.inv(tid, "bad_stack")
            if dots < 1 or item in names:
                return u.inv(tid, "bad_stack")
            names.add(item)
        return {"task_id": tid, "status": "valid", "pending_ops": 0,
                "provider_count": len(names), "secrets_clear": True, "orphans_clear": True}

    RENDER_FNS = {
        "sec-opentofu-encryption-cfg": fn_render_opentofu,
        "sec-otel-collector-pipeline": fn_render_otel,
        "sec-packer-hcl-build-lint": fn_render_packer,
        "sec-pg-wal-archive-sizing": fn_render_wal,
        "sec-pulumi-stack-export-audit": fn_render_pulumi,
    }

    _H1 = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

    _H2 = "fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210"
    return RENDER_FNS


def _init_b2():
    def fn_redis(tid, d, u):
        req = ("key_count", "value_bytes", "overhead_bytes", "maxmemory_mb", "container_limit_mb")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        kc = u.int_in(d["key_count"], 1, 1000000000)
        vb = u.int_in(d["value_bytes"], 1, 1000000000000)
        ob = u.int_in(d["overhead_bytes"], 0, 1000000000000)
        mm = u.int_in(d["maxmemory_mb"], 1, 100000000)
        cl = u.int_in(d["container_limit_mb"], 1, 100000000)
        if kc is None or vb is None or ob is None or mm is None or cl is None:
            return u.inv(tid, "range_or_type")
        data = kc * (vb + ob)
        mib = 1024 * 1024
        ds = u.div_he(data, mib)
        fork = u.div_he(data, mib)
        need = mm + fork
        return {
            "task_id": tid, "status": "valid", "dataset_mb": ds,
            "fork_headroom_mb": fork, "required_container_mb": need,
            "safe": bool(mm >= ds and need <= cl and mm < cl),
        }

    def fn_s3(tid, d, u):
        req = ("object_count", "object_size_kb", "accesses_per_month", "standard_cents_per_gb", "intelligent_cents_per_gb", "glacier_cents_per_gb", "monitoring_cents_per_1000")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        oc = u.int_in(d["object_count"], 1, 1000000000)
        sk = u.int_in(d["object_size_kb"], 1, 104857600)
        ac = u.int_in(d["accesses_per_month"], 0, 1000000000000)
        sr = u.int_in(d["standard_cents_per_gb"], 0, 1000000)
        ir = u.int_in(d["intelligent_cents_per_gb"], 0, 1000000)
        gr = u.int_in(d["glacier_cents_per_gb"], 0, 1000000)
        mr = u.int_in(d["monitoring_cents_per_1000"], 0, 1000000)
        if oc is None or sk is None or ac is None or sr is None or ir is None or gr is None or mr is None:
            return u.inv(tid, "range_or_type")
        total_kb = oc * sk
        den = 1024 * 1024
        std_store = u.div_he(total_kb * sr, den)
        int_store = u.div_he(total_kb * ir, den)
        gla_store = u.div_he(total_kb * gr, den)
        exempt = bool(sk <= 128)
        monitored = 0 if exempt else oc
        mon = u.div_he(monitored * mr, 1000)
        std = std_store + u.div_he(ac, 1000)
        intel = int_store + mon + u.div_he(ac, 1000)
        glac = gla_store + u.div_he(ac * 10, 1000)
        if std <= intel and std <= glac:
            best = 1
        elif intel <= glac:
            best = 2
        else:
            best = 3
        return {
            "task_id": tid, "status": "valid", "standard_cents": std,
            "intelligent_cents": intel, "glacier_cents": glac,
            "monitoring_cents": mon, "small_object_exempt": exempt,
            "best_class_code": best,
        }

    def fn_dag(tid, d, u):
        req = ("modules",)
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        mods = d["modules"]
        if not isinstance(mods, list) or not (1 <= len(mods) <= 20):
            return u.inv(tid, "modules_shape")
        names = []
        deps_raw = {}
        seen = set()
        for item in mods:
            if type(item) is not str:
                return u.inv(tid, "module_type")
            s = item.strip()
            if not s or len(s) > 80:
                return u.inv(tid, "module_shape")
            if "=" in s:
                parts = s.split("=")
                if len(parts) != 2:
                    return u.inv(tid, "module_shape")
                name = parts[0]
                dep_text = parts[1]
            else:
                name = s
                dep_text = ""
            if not name or len(name) > 40 or not (name[0].isalpha()):
                return u.inv(tid, "module_name")
            if not all(c.isalnum() or c in "_-" for c in name):
                return u.inv(tid, "module_name")
            if name in seen:
                return u.inv(tid, "duplicate_module")
            if dep_text:
                deps = dep_text.split(",")
                if any(not x for x in deps):
                    return u.inv(tid, "module_shape")
            else:
                deps = []
            seen.add(name)
            names.append(name)
            deps_raw[name] = deps
        for name in names:
            for dep in deps_raw[name]:
                if dep not in seen:
                    return u.inv(tid, "unknown_dependency")
        order = sorted(names)
        index = {name: i for i, name in enumerate(order)}
        n = len(order)
        indeg = [0] * n
        out = [[] for _ in range(n)]
        edges = 0
        for name in order:
            i = index[name]
            dep_set = set(index[dep] for dep in deps_raw[name])
            indeg[i] = len(dep_set)
            edges += len(dep_set)
            for j in dep_set:
                out[j].append(i)
        remaining = list(range(n))
        tiers = []
        while remaining:
            tier = [i for i in remaining if indeg[i] == 0]
            if not tier:
                return u.inv(tid, "dependency_cycle")
            tier.sort()
            tiers.append(tier)
            tset = set(tier)
            remaining = [i for i in remaining if i not in tset]
            for i in tier:
                for j in out[i]:
                    indeg[j] -= 1
        destroy = [list(t) for t in reversed(tiers)]
        return {
            "task_id": tid, "status": "valid", "module_count": n,
            "edge_count": edges, "acyclic": True,
            "apply_tiers": tiers, "destroy_tiers": destroy,
        }

    def fn_backend(tid, d, u):
        req = ("backend_type", "encrypt", "lock", "kms_key")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        bt = u.str_id(d["backend_type"], 20)
        if bt is None or bt not in ("s3", "gcs", "azurerm"):
            return u.inv(tid, "backend_type")
        if type(d["encrypt"]) is not bool or type(d["lock"]) is not bool:
            return u.inv(tid, "bool_type")
        key = u.str_id(d["kms_key"], 80)
        if key is None:
            return u.inv(tid, "kms_key")
        hardcoded = False
        for name in ("access_key", "secret_key"):
            if name in d and d[name] is not None:
                val = d[name]
                if type(val) is not str:
                    return u.inv(tid, "cred_type")
                if val != "":
                    hardcoded = True
        encrypted = bool(d["encrypt"])
        locked = bool(d["lock"])
        return {
            "task_id": tid, "status": "valid", "backend_code": {"s3": 1, "gcs": 2, "azurerm": 3}[bt],
            "encrypted": encrypted, "locked": locked,
            "explicit_kms": True, "no_hardcoded_creds": not hardcoded,
            "compliant": bool(encrypted and locked and not hardcoded),
        }

    def fn_foreach(tid, d, u):
        req = ("resources",)
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        res = d["resources"]
        if not isinstance(res, list) or not (1 <= len(res) <= 50):
            return u.inv(tid, "resources_shape")
        prefixes = ("aws_db_", "aws_rds_", "aws_dynamodb_", "aws_s3_bucket", "aws_iam_", "aws_subnet", "azurerm_mssql_", "azurerm_storage_", "google_sql_", "google_storage_")
        risky = []
        for idx, item in enumerate(res):
            if type(item) is not str:
                return u.inv(tid, "resource_type")
            s = item.strip()
            if not s or len(s) > 90:
                return u.inv(tid, "resource_shape")
            parts = s.split(":")
            if len(parts) != 2:
                return u.inv(tid, "resource_shape")
            rtype, mode = parts
            if not rtype or len(rtype) > 60 or not rtype[0].isalpha():
                return u.inv(tid, "resource_type")
            if not all(c.isalnum() or c in "_-" for c in rtype):
                return u.inv(tid, "resource_type")
            if mode not in ("count", "for_each"):
                return u.inv(tid, "resource_mode")
            if mode == "count" and rtype.startswith(prefixes):
                risky.append(idx)
        return {
            "task_id": tid, "status": "valid", "resource_count": len(res),
            "risk_count": len(risky), "risky_indices": risky,
            "stable": bool(len(risky) == 0),
        }

    RENDER_FNS = {
        "sec-redis-maxmemory-calc": fn_redis,
        "sec-s3-intelligent-tier-roi": fn_s3,
        "sec-terragrunt-dag-order": fn_dag,
        "sec-tf-backend-s3-encrypt": fn_backend,
        "sec-tf-foreach-key-stability": fn_foreach,
    }
    return RENDER_FNS


def _init_b3():
    def render_module_pin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("modules",) if k not in d]
        if miss:
            return u.need(tid, miss)
        mods = d["modules"]
        if not isinstance(mods, list) or len(mods) > 200:
            return u.inv(tid, "bad_modules")
        rows = []
        bad = 0
        for m in mods:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_module")
            src = m.get("source")
            if not isinstance(src, str) or not src.strip():
                return u.inv(tid, "bad_source")
            src = src.strip()
            is_git = _module_is_git(src)
            if is_git:
                kind = "git"
                ref = _module_git_ref(src)
                okref = False
                if len(ref) == 40 and all(c in "0123456789abcdef" for c in ref):
                    okref = True
                elif ref:
                    body = ref[1:] if ref[:1] in ("v", "V") else ref
                    ps = body.split(".")
                    okref = len(ps) == 3 and all(x.isascii() and x.isdigit() and x != "" for x in ps)
                pinned = okref
                issue = "ok" if pinned else "missing_ref"
            else:
                kind = "registry"
                ver = m.get("version")
                pinned = False
                if isinstance(ver, str):
                    s = ver.strip()
                    if s.startswith("="):
                        s = s[1:].strip()
                    ps = s.split(".")
                    pinned = len(ps) == 3 and all(x.isascii() and x.isdigit() and x != "" for x in ps)
                issue = "ok" if pinned else "loose_version"
            if not pinned:
                bad += 1
            rows.append({"source": src, "kind": kind, "pinned": pinned, "issue": issue})
        return {"task_id": tid, "status": "valid", "results": rows, "unpinned": bad, "verdict": "PASS" if bad == 0 else "FAIL"}

    def render_provider_lock(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("providers", "lock") if k not in d]
        if miss:
            return u.need(tid, miss)
        provs, lock = d["providers"], d["lock"]
        if not isinstance(provs, list) or not isinstance(lock, list) or len(provs) > 200 or len(lock) > 200:
            return u.inv(tid, "bad_lists")
        lock_rows = []
        lock_names = set()
        for it in lock:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_lock")
            nm = it.get("name")
            if not isinstance(nm, str) or not nm.strip():
                return u.inv(tid, "bad_name")
            nm = nm.strip()
            if nm in lock_names:
                return u.inv(tid, "dup_lock")
            lock_names.add(nm)
            lock_rows.append(it)

        def vt(s):
            if not isinstance(s, str):
                return None
            ps = s.strip().split(".")
            if len(ps) != 3 or any((not (x.isascii() and x.isdigit()) or x == "") for x in ps):
                return None
            return (int(ps[0]), int(ps[1]), int(ps[2]))

        def cok(c, ver):
            tv = vt(ver)
            if tv is None or not isinstance(c, str):
                return False
            s = c.strip()
            if s.startswith("~>"):
                ps = s[2:].strip().split(".")
                if len(ps) == 2 and all(x.isascii() and x.isdigit() and x != "" for x in ps):
                    a, b = int(ps[0]), int(ps[1])
                    return tv >= (a, b, 0) and tv < (a + 1, 0, 0)
                if len(ps) == 3 and all(x.isascii() and x.isdigit() and x != "" for x in ps):
                    a, b, c3 = int(ps[0]), int(ps[1]), int(ps[2])
                    return tv >= (a, b, c3) and tv < (a, b + 1, 0)
                return False
            if s.startswith("="):
                s = s[1:].strip()
            cv = vt(s)
            return cv is not None and cv == tv

        declared = set()
        rows = []
        bad = 0
        for pv in provs:
            if not isinstance(pv, dict):
                return u.inv(tid, "bad_provider")
            nm = pv.get("name")
            if not isinstance(nm, str) or not nm.strip():
                return u.inv(tid, "bad_name")
            nm = nm.strip()
            if nm in declared:
                return u.inv(tid, "dup_provider")
            declared.add(nm)
            con = pv.get("constraint")
            if not isinstance(con, str):
                return u.inv(tid, "bad_constraint")
            found = None
            for lr in lock_rows:
                if lr["name"].strip() == nm:
                    found = lr
                    break
            iss = []
            if found is None:
                iss.append("missing_lock")
            else:
                if not cok(con, found.get("version")):
                    iss.append("constraint")
                lh, dh = found.get("linux_h1"), found.get("darwin_h1")
                if not (isinstance(lh, str) and lh.startswith("h1:") and len(lh) > 3):
                    iss.append("linux_hash")
                if not (isinstance(dh, str) and dh.startswith("h1:") and len(dh) > 3):
                    iss.append("darwin_hash")
            if iss:
                bad += 1
            rows.append({"name": nm, "ok": len(iss) == 0, "issues": iss})
        extra = sorted([r["name"].strip() for r in lock_rows if r["name"].strip() not in declared])
        verdict = "PASS" if bad == 0 and not extra else "FAIL"
        return {"task_id": tid, "status": "valid", "results": rows, "bad": bad, "extra": extra, "verdict": verdict}

    def render_sensitive(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("variables", "outputs") if k not in d]
        if miss:
            return u.need(tid, miss)
        vars_, outs = d["variables"], d["outputs"]
        if not isinstance(vars_, list) or not isinstance(outs, list) or len(vars_) > 200 or len(outs) > 200:
            return u.inv(tid, "bad_lists")

        def secretish(n):
            l = n.lower()
            return any(w in l for w in ("password", "passwd", "token", "secret", "key"))

        findings = []
        for v in vars_:
            if not isinstance(v, dict):
                return u.inv(tid, "bad_variable")
            nm = v.get("name")
            if not isinstance(nm, str) or not nm.strip():
                return u.inv(tid, "bad_name")
            if "sensitive" in v and not isinstance(v["sensitive"], bool):
                return u.inv(tid, "bad_sensitive")
            nm = nm.strip()
            if secretish(nm):
                sens = v.get("sensitive") is True
                dflt = v.get("default")
                hasdef = dflt is not None and dflt != ""
                if (not sens) or hasdef:
                    findings.append({"kind": "variable", "name": nm, "missing_sensitive": not sens, "secret_default": bool(hasdef)})
        for o in outs:
            if not isinstance(o, dict):
                return u.inv(tid, "bad_output")
            nm = o.get("name")
            if not isinstance(nm, str) or not nm.strip():
                return u.inv(tid, "bad_name")
            if "sensitive" in o and not isinstance(o["sensitive"], bool):
                return u.inv(tid, "bad_sensitive")
            nm = nm.strip()
            if secretish(nm) and o.get("sensitive") is not True:
                findings.append({"kind": "output", "name": nm, "missing_sensitive": True, "secret_default": False})
        return {"task_id": tid, "status": "valid", "findings": findings, "count": len(findings), "verdict": "PASS" if not findings else "FAIL"}

    def render_drift(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "changes" not in d:
            return u.need(tid, ["changes"])
        changes = d["changes"]
        if not isinstance(changes, list) or len(changes) > 300:
            return u.inv(tid, "bad_changes")
        drifts, orphans, imports, refreshes = [], [], [], []
        for it in changes:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_change")
            addr = it.get("address")
            if not isinstance(addr, str) or not addr.strip():
                return u.inv(tid, "bad_address")
            addr = addr.strip()
            if not _valid_tf_address(addr):
                return u.inv(tid, "bad_address")
            act = it.get("action")
            if act not in ("update", "delete", "import", "orphan"):
                return u.inv(tid, "bad_action")
            if act == "update":
                dr = it.get("drift")
                if dr is not None and not isinstance(dr, str):
                    return u.inv(tid, "bad_drift")
                if isinstance(dr, str) and dr.strip():
                    drifts.append({"address": addr, "attribute": dr.strip()})
                    refreshes.append(addr)
            elif act in ("delete", "orphan"):
                orphans.append(addr)
            else:
                rid = it.get("id")
                if not isinstance(rid, str) or not rid.strip():
                    return u.inv(tid, "bad_id")
                rid = rid.strip()
                if not _valid_tf_id(rid):
                    return u.inv(tid, "bad_id")
                imports.append((addr, rid))
        drifts.sort(key=lambda x: (x["address"], x["attribute"]))
        orphans = sorted(orphans)
        imports = sorted(imports)
        refreshes = sorted(refreshes)
        cmds = []
        for a in orphans:
            cmds.append("terraform state rm " + a)
        for a, i in imports:
            cmds.append("terraform import " + a + " " + i)
        for a in refreshes:
            cmds.append("terraform refresh -target=" + a)
        verdict = "CLEAN" if not drifts and not orphans else "DRIFT"
        return {"task_id": tid, "status": "valid", "drifts": drifts, "orphans": orphans, "commands": cmds, "verdict": verdict}

    def render_tls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("at", "leaf_nb", "leaf_na", "root_nb", "root_na", "ocsp_next", "crl_next", "sig_valid")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        dates = {}
        for k in req[:-1]:
            dt = u.parse_date(d[k])
            if dt is None:
                return u.inv(tid, "bad_date")
            dates[k] = dt
        sv = d["sig_valid"]
        if not isinstance(sv, bool):
            return u.inv(tid, "bad_bool")
        at = dates["at"]
        leaf_ok = dates["leaf_nb"] <= at <= dates["leaf_na"]
        root_ok = dates["root_nb"] <= at <= dates["root_na"]
        ocsp_ok = dates["ocsp_next"] >= at
        crl_ok = dates["crl_next"] >= at
        ok = leaf_ok and root_ok and ocsp_ok and crl_ok and sv
        return {"task_id": tid, "status": "valid", "leaf_time_ok": leaf_ok, "root_time_ok": root_ok, "ocsp_fresh": ocsp_ok, "crl_fresh": crl_ok, "signature_ok": sv, "verdict": "TRUSTED" if ok else "REJECTED"}

    RENDER_FNS = {
        "sec-tf-module-pin-audit": render_module_pin,
        "sec-tf-provider-lock-audit": render_provider_lock,
        "sec-tf-sensitive-output-lint": render_sensitive,
        "sec-tf-state-drift-summary": render_drift,
        "sec-tls-ocsp-crl-chain-sim": render_tls,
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
