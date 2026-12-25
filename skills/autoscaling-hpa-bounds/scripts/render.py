#!/usr/bin/env python3
"""Deterministic renderer for autoscaling-hpa-bounds."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "autoscaling-hpa-bounds": "autoscaling-hpa-bounds",
  "bgp-route-filter-check": "bgp-route-filter-check",
  "cidr-subnet-planner": "cidr-subnet-planner",
  "cloudflare-wrangler-audit": "cloudflare-wrangler-audit",
  "dns-spf-lookup-audit": "dns-spf-lookup-audit",
  "dns-zone-bind-validate": "dns-zone-bind-validate",
  "ipv6-subnet-hex-planner": "ipv6-subnet-hex-planner",
  "onet-1322-design-configure-test-computer-hardware": "onet-1322-design-configure-test-computer-hardware",
  "onet-1329-analyze-equipment-performance-records-need": "onet-1329-analyze-equipment-performance-records-need",
  "onet-1330-maintain-logs-network-functions-well": "onet-1330-maintain-logs-network-functions-well",
  "onet-1332-maintain-inventory-parts-emergency-repairs": "onet-1332-maintain-inventory-parts-emergency-repairs",
  "onet-14655-conduct-software-compatibility-tests-programs": "onet-14655-conduct-software-compatibility-tests-programs",
  "onet-14717-establish-server-directory-trees": "onet-14717-establish-server-directory-trees",
  "onet-14725-evaluate-recommend-server-hardware-software": "onet-14725-evaluate-recommend-server-hardware-software",
  "onet-14741-identify-document-backup-recovery-plans": "onet-14741-identify-document-backup-recovery-plans",
  "onet-18964-network-hardware-software-requirements-platforms": "onet-18964-network-hardware-software-requirements-platforms",
  "onet-18966-develop-write-installation-use-troubleshooting": "onet-18966-develop-write-installation-use-troubleshooting",
  "onet-18969-develop-network-documentation": "onet-18969-develop-network-documentation",
  "onet-18973-develop-track-project-report-network": "onet-18973-develop-track-project-report-network",
  "onet-18974-estimate-time-complete-projects": "onet-18974-estimate-time-complete-projects"
}
REQ_FIELDS = {
  "autoscaling-hpa-bounds": [
    "name",
    "trough_rps",
    "peak_rps",
    "pod_rps",
    "head_bps",
    "target_cpu_pct"
  ],
  "bgp-route-filter-check": [
    "pfx_n",
    "rpki_ok",
    "bogon_n",
    "max_len"
  ],
  "cidr-subnet-planner": [
    "vpc_ips",
    "tiers_n",
    "tier_ips",
    "ovlp_n"
  ],
  "cloudflare-wrangler-audit": [
    "wrangler_toml",
    "as_of_date"
  ],
  "dns-spf-lookup-audit": [
    "spf_chain"
  ],
  "dns-zone-bind-validate": [
    "zone_text"
  ],
  "ipv6-subnet-hex-planner": [
    "pfx_len",
    "vlans_n",
    "res_n",
    "canon_ok"
  ],
  "onet-1322-design-configure-test-computer-hardware": [
    "nodes_n",
    "pass_n",
    "fail_n",
    "burn_h"
  ],
  "onet-1329-analyze-equipment-performance-records-need": [
    "age_mo",
    "mtbf_h",
    "flts_yr",
    "rep_usd"
  ],
  "onet-1330-maintain-logs-network-functions-well": [
    "devs_n",
    "log_ok",
    "mnt_open",
    "ret_d"
  ],
  "onet-1332-maintain-inventory-parts-emergency-repairs": [
    "skus_n",
    "in_stk",
    "crit_low",
    "lead_d"
  ],
  "onet-14655-conduct-software-compatibility-tests-programs": [
    "mat_n",
    "pass_n",
    "reg_n",
    "envs_n"
  ],
  "onet-14717-establish-server-directory-trees": [
    "dirs_n",
    "max_dep",
    "acl_ok",
    "orph_n"
  ],
  "onet-14725-evaluate-recommend-server-hardware-software": [
    "cpu_sc",
    "io_sc",
    "tco_k",
    "bdg_k"
  ],
  "onet-14741-identify-document-backup-recovery-plans": [
    "rpo_min",
    "rto_min",
    "sla_rpo",
    "sla_rto"
  ],
  "onet-18964-network-hardware-software-requirements-platforms": [
    "req_gbps",
    "cap_gbps",
    "ports_rq",
    "ports_av"
  ],
  "onet-18966-develop-write-installation-use-troubleshooting": [
    "steps_n",
    "ver_n",
    "err_cov",
    "err_req"
  ],
  "onet-18969-develop-network-documentation": [
    "links_n",
    "map_n",
    "diags_n",
    "stale_n"
  ],
  "onet-18973-develop-track-project-report-network": [
    "tot_min",
    "dwn_min",
    "peak_bps",
    "slo_bps"
  ],
  "onet-18974-estimate-time-complete-projects": [
    "hrs_est",
    "rate_hr",
    "mat_usd",
    "cont_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "autoscaling-hpa-bounds": [
    "head_bps",
    "name",
    "peak_rps",
    "pod_rps",
    "target_cpu_pct",
    "trough_rps"
  ],
  "bgp-route-filter-check": [
    "bogon_n",
    "max_len",
    "pfx_n",
    "rpki_ok"
  ],
  "cidr-subnet-planner": [
    "ovlp_n",
    "tier_ips",
    "tiers_n",
    "vpc_ips"
  ],
  "cloudflare-wrangler-audit": [
    "as_of_date",
    "wrangler_toml"
  ],
  "dns-spf-lookup-audit": [
    "spf_chain"
  ],
  "dns-zone-bind-validate": [
    "zone_text"
  ],
  "ipv6-subnet-hex-planner": [
    "canon_ok",
    "pfx_len",
    "res_n",
    "vlans_n"
  ],
  "onet-1322-design-configure-test-computer-hardware": [
    "burn_h",
    "fail_n",
    "nodes_n",
    "pass_n"
  ],
  "onet-1329-analyze-equipment-performance-records-need": [
    "age_mo",
    "flts_yr",
    "mtbf_h",
    "rep_usd"
  ],
  "onet-1330-maintain-logs-network-functions-well": [
    "devs_n",
    "log_ok",
    "mnt_open",
    "ret_d"
  ],
  "onet-1332-maintain-inventory-parts-emergency-repairs": [
    "crit_low",
    "in_stk",
    "lead_d",
    "skus_n"
  ],
  "onet-14655-conduct-software-compatibility-tests-programs": [
    "envs_n",
    "mat_n",
    "pass_n",
    "reg_n"
  ],
  "onet-14717-establish-server-directory-trees": [
    "acl_ok",
    "dirs_n",
    "max_dep",
    "orph_n"
  ],
  "onet-14725-evaluate-recommend-server-hardware-software": [
    "bdg_k",
    "cpu_sc",
    "io_sc",
    "tco_k"
  ],
  "onet-14741-identify-document-backup-recovery-plans": [
    "rpo_min",
    "rto_min",
    "sla_rpo",
    "sla_rto"
  ],
  "onet-18964-network-hardware-software-requirements-platforms": [
    "cap_gbps",
    "ports_av",
    "ports_rq",
    "req_gbps"
  ],
  "onet-18966-develop-write-installation-use-troubleshooting": [
    "err_cov",
    "err_req",
    "steps_n",
    "ver_n"
  ],
  "onet-18969-develop-network-documentation": [
    "diags_n",
    "links_n",
    "map_n",
    "stale_n"
  ],
  "onet-18973-develop-track-project-report-network": [
    "dwn_min",
    "peak_bps",
    "slo_bps",
    "tot_min"
  ],
  "onet-18974-estimate-time-complete-projects": [
    "cont_bps",
    "hrs_est",
    "mat_usd",
    "rate_hr"
  ]
}.items()}
class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)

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
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_hpa(tid, d, u):
        nm = u.str_id(d["name"], 48)
        tr = u.int_in(d["trough_rps"], 10, 1000000)
        pk = u.int_in(d["peak_rps"], 10, 1000000)
        pr = u.int_in(d["pod_rps"], 1, 50000)
        hb = u.int_in(d["head_bps"], 1000, 10000)
        cpu = u.int_in(d["target_cpu_pct"], 40, 90)
        if nm is None or None in (tr, pk, pr, hb, cpu) or tr > pk:
            return u.inv(tid, "bad_input")
        if not all(("a" <= c <= "z") or ("0" <= c <= "9") or c == "-" for c in nm) or nm[0] == "-" or nm[-1] == "-":
            return u.inv(tid, "bad_input")
        min_p = max(2, (tr + pr - 1) // pr)
        eff_pk = pk + u.div_he(pk * hb, 10000)
        max_p = max(min_p, (eff_pk + pr - 1) // pr)
        yaml_s = (
            "apiVersion: autoscaling/v2\n"
            "kind: HorizontalPodAutoscaler\n"
            f"metadata:\n  name: {nm}-hpa\n"
            f"spec:\n  scaleTargetRef:\n    apiVersion: apps/v1\n    kind: Deployment\n    name: {nm}\n"
            f"  minReplicas: {min_p}\n  maxReplicas: {max_p}\n"
            f"  metrics:\n  - type: Resource\n    resource:\n      name: cpu\n      target:\n        type: Utilization\n        averageUtilization: {cpu}"
        )
        res = {
            "task_id": tid,
            "status": "valid",
            "min_pods": min_p,
            "max_pods": max_p,
            "spread_ok": max_p >= min_p * 2,
            "hpa_yaml": yaml_s,
        }
        return res

    def fn_render_bgp(tid, d, u):
        pn = u.int_in(d["pfx_n"], 1, 50000)
        ro = u.int_in(d["rpki_ok"], 0, 50000)
        bg = u.int_in(d["bogon_n"], 0, 5000)
        ml = u.int_in(d["max_len"], 8, 32)
        if None in (pn, ro, bg, ml) or ro > pn:
            return u.inv(tid, "bad_input")
        unv = pn - ro
        rb = u.div_he(ro * 10000, pn)
        return {
            "task_id": tid,
            "status": "valid",
            "unver_pfx": unv,
            "rpki_bps": rb,
            "flt_safe": unv == 0 and bg == 0 and ml <= 24,
        }

    def fn_render_cdr(tid, d, u):
        vi = u.int_in(d["vpc_ips"], 256, 10000000)
        tn = u.int_in(d["tiers_n"], 1, 64)
        ti = u.int_in(d["tier_ips"], 16, 65536)
        ov = u.int_in(d["ovlp_n"], 0, 64)
        if None in (vi, tn, ti, ov):
            return u.inv(tid, "bad_input")
        used = tn * ti
        free = vi - used
        ub = u.div_he(used * 10000, vi)
        return {
            "task_id": tid,
            "status": "valid",
            "used_ips": used,
            "free_ips": free,
            "util_bps": ub,
            "plan_ok": free >= 0 and ov == 0,
        }

    def fn_render_wrg(tid, d, u):
        raw = d["wrangler_toml"]
        as_of = u.parse_date(d["as_of_date"])
        if as_of is None or type(raw) is not str or len(raw) > 4096 or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        stmts = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(stmts) <= 40):
            return u.inv(tid, "bad_input")
        sec = None
        w_name = ""
        w_main = ""
        cdate = None
        routes_n = 0
        binds_n = 0
        sec_err = 0
        bind_secs = {"kv_namespaces", "r2_buckets", "d1_databases", "services"}
        for st in stmts:
            if st.startswith("[[") and st.endswith("]]"):
                sec = st[2:-2].strip()
                if not sec:
                    return u.inv(tid, "bad_input")
                if sec == "routes":
                    routes_n += 1
                elif sec in bind_secs:
                    binds_n += 1
                continue
            if st.startswith("[") and st.endswith("]"):
                sec = st[1:-1].strip()
                if not sec:
                    return u.inv(tid, "bad_input")
                continue
            if "=" not in st:
                return u.inv(tid, "bad_input")
            k, v = st.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v:
                return u.inv(tid, "bad_input")
            if len(v) >= 2 and v[0] in ("'", '"') and v[-1] == v[0]:
                v = v[1:-1]
            if sec is None:
                if k == "name":
                    w_name = v
                elif k == "main":
                    w_main = v
                elif k == "compatibility_date":
                    cdate = u.parse_date(v)
                    if cdate is None:
                        return u.inv(tid, "bad_input")
                elif k == "route":
                    routes_n += 1
            elif sec == "vars":
                ku = k.upper()
                if any(w in ku for w in ("SECRET", "TOKEN", "PASSWORD", "API_KEY")):
                    sec_err += 1
        if not w_name or cdate is None or cdate > as_of:
            return u.inv(tid, "bad_input")
        age_d = (as_of - cdate).days
        findings = []
        if not w_main:
            findings.append("missing_main")
        if age_d > 180:
            findings.append("stale_compat_date")
        if sec_err > 0:
            findings.append("secret_in_vars")
        res = {
            "task_id": tid,
            "status": "valid",
            "worker_name": w_name,
            "routes_n": routes_n,
            "binds_n": binds_n,
            "compat_age_d": age_d,
            "sec_err": sec_err,
            "findings": findings,
            "wrng_ok": len(findings) == 0 and routes_n >= 1,
        }
        return res

    def fn_render_spf(tid, d, u):
        raw = d["spf_chain"]
        if type(raw) is not str or len(raw) > 4096 or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        parts = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(parts) <= 20):
            return u.inv(tid, "bad_input")
        recs = {}
        root = ""
        for p in parts:
            if "=" not in p:
                return u.inv(tid, "bad_input")
            dom, rec = p.split("=", 1)
            dom, rec = dom.strip().lower(), rec.strip()
            if not dom or dom in recs or not rec.startswith("v=spf1"):
                return u.inv(tid, "bad_input")
            if not root:
                root = dom
            recs[dom] = rec
        visiting = set()
        memo = {}

        def walk(dom):
            if dom in visiting:
                return None
            if dom in memo:
                return memo[dom]
            rec = recs.get(dom)
            if rec is None:
                return (0, 0, 1, None)
            toks = rec.split()
            if toks[0] != "v=spf1":
                return None
            visiting.add(dom)
            lkp = 0
            ptr = 0
            void = 0
            last_all = None
            for tok in toks[1:]:
                q = "+"
                body = tok
                if body[0] in ("+", "-", "~", "?"):
                    q = body[0]
                    body = body[1:]
                bl = body.lower()
                if bl == "all":
                    last_all = q
                elif bl.startswith("include:"):
                    tgt = bl[8:]
                    if not tgt:
                        return None
                    sub = walk(tgt)
                    if sub is None:
                        return None
                    lkp += 1 + sub[0]
                    ptr += sub[1]
                    void += sub[2]
                elif bl.startswith("redirect="):
                    tgt = bl[9:]
                    if not tgt:
                        return None
                    sub = walk(tgt)
                    if sub is None:
                        return None
                    lkp += 1 + sub[0]
                    ptr += sub[1]
                    void += sub[2]
                    if sub[3] is not None:
                        last_all = sub[3]
                elif bl == "mx" or bl.startswith("mx:") or bl.startswith("mx/"):
                    lkp += 1
                elif bl == "a" or bl.startswith("a:") or bl.startswith("a/"):
                    lkp += 1
                elif bl == "ptr" or bl.startswith("ptr:"):
                    lkp += 1
                    ptr += 1
                elif bl.startswith("exists:"):
                    lkp += 1
                elif bl.startswith("ip4:") or bl.startswith("ip6:") or bl.startswith("exp="):
                    pass
                else:
                    return None
            visiting.remove(dom)
            ans = (lkp, ptr, void, last_all)
            memo[dom] = ans
            return ans

        root_res = walk(root)
        if root_res is None:
            return u.inv(tid, "bad_spf")
        lkp_tot, ptr_tot, void_tot, aq_raw = root_res
        aq_s = aq_raw if aq_raw is not None else "none"
        ov = max(0, lkp_tot - 10)
        res = {
            "task_id": tid,
            "status": "valid",
            "lookups": lkp_tot,
            "ptr_n": ptr_tot,
            "void_n": void_tot,
            "over_lim": ov,
            "all_qual": aq_s,
            "rfc_ok": lkp_tot <= 10 and ptr_tot == 0 and void_tot <= 2 and aq_s in ("-", "~"),
        }
        return res

    RENDER_FNS = {
        "autoscaling-hpa-bounds": fn_render_hpa,
        "bgp-route-filter-check": fn_render_bgp,
        "cidr-subnet-planner": fn_render_cdr,
        "cloudflare-wrangler-audit": fn_render_wrg,
        "dns-spf-lookup-audit": fn_render_spf,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_dzn(tid, d, u):
        raw = d["zone_text"]
        if type(raw) is not str or len(raw) > 8192 or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        lines = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(lines) <= 40):
            return u.inv(tid, "bad_input")
        origin = ""
        def_ttl = None
        rr_count = 0
        min_ttl = None
        soa_serial = None
        apex_cname = False
        ns_targets = []
        addr_owners = set()
        valid_types = {"SOA", "NS", "A", "AAAA", "CNAME", "MX", "TXT"}
        for ln in lines:
            toks = ln.split()
            if toks[0] == "$ORIGIN":
                if len(toks) != 2 or not toks[1].endswith("."):
                    return u.inv(tid, "bad_zone")
                origin = toks[1].lower()
                continue
            if toks[0] == "$TTL":
                if len(toks) != 2 or not u.digits(toks[1]) or len(toks[1]) > 7:
                    return u.inv(tid, "bad_zone")
                ttl_v = int(toks[1])
                if ttl_v < 1 or ttl_v > 604800:
                    return u.inv(tid, "bad_zone")
                def_ttl = ttl_v
                continue
            if not origin or len(toks) < 3:
                return u.inv(tid, "bad_zone")
            owner = toks[0].lower()
            idx = 1
            ttl = def_ttl
            if idx < len(toks) and u.digits(toks[idx]):
                if len(toks[idx]) > 7:
                    return u.inv(tid, "bad_zone")
                ttl = int(toks[idx])
                if ttl < 1 or ttl > 604800:
                    return u.inv(tid, "bad_zone")
                idx += 1
            if idx < len(toks) and toks[idx].upper() == "IN":
                idx += 1
            if idx + 1 >= len(toks) or ttl is None:
                return u.inv(tid, "bad_zone")
            rtype = toks[idx].upper()
            rdata = toks[idx + 1:]
            if rtype not in valid_types:
                return u.inv(tid, "bad_zone")
            fqdn = origin if owner == "@" else (owner if owner.endswith(".") else owner + "." + origin)
            rr_count += 1
            min_ttl = ttl if min_ttl is None or ttl < min_ttl else min_ttl
            if rtype == "SOA":
                if len(rdata) < 7 or not u.digits(rdata[2]) or len(rdata[2]) > 10:
                    return u.inv(tid, "bad_zone")
                soa_serial = int(rdata[2])
                if soa_serial > 4294967295:
                    return u.inv(tid, "bad_zone")
            elif rtype == "CNAME":
                if fqdn == origin:
                    apex_cname = True
            elif rtype == "NS":
                tgt = rdata[0].lower()
                tgt_fqdn = tgt if tgt.endswith(".") else tgt + "." + origin
                ns_targets.append(tgt_fqdn)
            elif rtype in ("A", "AAAA"):
                addr_owners.add(fqdn)
        if rr_count == 0 or soa_serial is None:
            return u.inv(tid, "bad_zone")
        glue_miss = 0
        for tgt in ns_targets:
            if tgt == origin or tgt.endswith("." + origin):
                if tgt not in addr_owners:
                    glue_miss += 1
        res = {
            "task_id": tid,
            "status": "valid",
            "recs_n": rr_count,
            "soa_serial": soa_serial,
            "min_ttl": min_ttl,
            "apex_cname": apex_cname,
            "glue_miss": glue_miss,
            "ttl_ok": min_ttl >= 60,
            "zone_ok": (not apex_cname) and glue_miss == 0 and min_ttl >= 60,
        }
        return res

    def fn_render_ip6(tid, d, u):
        pl = u.int_in(d["pfx_len"], 32, 60)
        vn = u.int_in(d["vlans_n"], 1, 65536)
        rs = u.int_in(d["res_n"], 0, 10000)
        co = u.int_in(d["canon_ok"], 0, 65536)
        if None in (pl, vn, rs, co) or co > vn:
            return u.inv(tid, "bad_input")
        cap = 1 << (64 - pl)
        need = vn + rs
        free = cap - need
        return {
            "task_id": tid,
            "status": "valid",
            "cap_64": cap,
            "free_64": free,
            "v6_ok": free >= 0 and co == vn,
        }

    def fn_render_hwt(tid, d, u):
        nn = u.int_in(d["nodes_n"], 1, 5000)
        pn = u.int_in(d["pass_n"], 0, 5000)
        fn = u.int_in(d["fail_n"], 0, 5000)
        bh = u.int_in(d["burn_h"], 1, 500)
        if None in (nn, pn, fn, bh) or pn + fn > nn:
            return u.inv(tid, "bad_input")
        pend = nn - pn - fn
        pb = u.div_he(pn * 10000, nn)
        return {
            "task_id": tid,
            "status": "valid",
            "pend_n": pend,
            "pass_bps": pb,
            "ship_ok": pend == 0 and fn == 0 and bh >= 24,
        }

    def fn_render_eqp(tid, d, u):
        am = u.int_in(d["age_mo"], 1, 240)
        mh = u.int_in(d["mtbf_h"], 100, 500000)
        fy = u.int_in(d["flts_yr"], 0, 500)
        ru = u.int_in(d["rep_usd"], 0, 1000000)
        if None in (am, mh, fy, ru):
            return u.inv(tid, "bad_input")
        rpl = am >= 60 or fy >= 6
        return {
            "task_id": tid,
            "status": "valid",
            "age_yr": u.div_he(am, 12),
            "flt_risk": fy >= 6,
            "replace": rpl,
        }

    def fn_render_nlg(tid, d, u):
        dn = u.int_in(d["devs_n"], 1, 10000)
        lo = u.int_in(d["log_ok"], 0, 10000)
        mo = u.int_in(d["mnt_open"], 0, 5000)
        rd = u.int_in(d["ret_d"], 1, 3650)
        if None in (dn, lo, mo, rd) or lo > dn:
            return u.inv(tid, "bad_input")
        ms = dn - lo
        lb = u.div_he(lo * 10000, dn)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_log": ms,
            "log_bps": lb,
            "ops_ok": ms == 0 and rd >= 90,
        }

    RENDER_FNS = {
        "dns-zone-bind-validate": fn_render_dzn,
        "ipv6-subnet-hex-planner": fn_render_ip6,
        "onet-1322-design-configure-test-computer-hardware": fn_render_hwt,
        "onet-1329-analyze-equipment-performance-records-need": fn_render_eqp,
        "onet-1330-maintain-logs-network-functions-well": fn_render_nlg,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_emi(tid, d, u):
        sn = u.int_in(d["skus_n"], 1, 10000)
        is0 = u.int_in(d["in_stk"], 0, 10000)
        cl = u.int_in(d["crit_low"], 0, 10000)
        ld = u.int_in(d["lead_d"], 1, 180)
        if None in (sn, is0, cl, ld) or is0 > sn:
            return u.inv(tid, "bad_input")
        out = sn - is0
        sb = u.div_he(is0 * 10000, sn)
        return {
            "task_id": tid,
            "status": "valid",
            "out_sku": out,
            "stk_bps": sb,
            "spares_ok": out == 0 and cl == 0,
        }

    def fn_render_swc(tid, d, u):
        mn = u.int_in(d["mat_n"], 1, 5000)
        pn = u.int_in(d["pass_n"], 0, 5000)
        rn = u.int_in(d["reg_n"], 0, 5000)
        en = u.int_in(d["envs_n"], 1, 100)
        if None in (mn, pn, rn, en) or pn > mn:
            return u.inv(tid, "bad_input")
        fl = mn - pn
        pb = u.div_he(pn * 10000, mn)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_mat": fl,
            "pass_bps": pb,
            "compat_ok": fl == 0 and rn == 0,
        }

    def fn_render_dtr(tid, d, u):
        dn = u.int_in(d["dirs_n"], 1, 50000)
        md = u.int_in(d["max_dep"], 1, 64)
        ao = u.int_in(d["acl_ok"], 0, 50000)
        on = u.int_in(d["orph_n"], 0, 5000)
        if None in (dn, md, ao, on) or ao > dn:
            return u.inv(tid, "bad_input")
        bad = dn - ao
        ab = u.div_he(ao * 10000, dn)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_acl": bad,
            "acl_bps": ab,
            "tree_ok": bad == 0 and on == 0 and md <= 8,
        }

    def fn_render_sev(tid, d, u):
        cs = u.int_in(d["cpu_sc"], 1, 100)
        is0 = u.int_in(d["io_sc"], 1, 100)
        tk = u.int_in(d["tco_k"], 1, 10000)
        bk = u.int_in(d["bdg_k"], 1, 10000)
        if None in (cs, is0, tk, bk):
            return u.inv(tid, "bad_input")
        sc = u.div_he(cs + is0, 2)
        mg = bk - tk
        return {
            "task_id": tid,
            "status": "valid",
            "avg_sc": sc,
            "bdg_marg": mg,
            "rec_ok": sc >= 80 and mg >= 0,
        }

    def fn_render_bkp(tid, d, u):
        rp = u.int_in(d["rpo_min"], 1, 10080)
        rt = u.int_in(d["rto_min"], 1, 10080)
        sp = u.int_in(d["sla_rpo"], 1, 10080)
        st = u.int_in(d["sla_rto"], 1, 10080)
        if None in (rp, rt, sp, st):
            return u.inv(tid, "bad_input")
        po = max(0, rp - sp)
        to = max(0, rt - st)
        return {
            "task_id": tid,
            "status": "valid",
            "rpo_over": po,
            "rto_over": to,
            "dr_pass": po == 0 and to == 0,
        }

    RENDER_FNS = {
        "onet-1332-maintain-inventory-parts-emergency-repairs": fn_render_emi,
        "onet-14655-conduct-software-compatibility-tests-programs": fn_render_swc,
        "onet-14717-establish-server-directory-trees": fn_render_dtr,
        "onet-14725-evaluate-recommend-server-hardware-software": fn_render_sev,
        "onet-14741-identify-document-backup-recovery-plans": fn_render_bkp,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_nrq(tid, d, u):
        rg = u.int_in(d["req_gbps"], 1, 10000)
        cg = u.int_in(d["cap_gbps"], 1, 10000)
        pr = u.int_in(d["ports_rq"], 1, 5000)
        pa = u.int_in(d["ports_av"], 1, 5000)
        if None in (rg, cg, pr, pa):
            return u.inv(tid, "bad_input")
        bw_m = cg - rg
        pt_m = pa - pr
        return {
            "task_id": tid,
            "status": "valid",
            "bw_marg": bw_m,
            "pt_marg": pt_m,
            "fit_ok": bw_m >= 0 and pt_m >= 0,
        }

    def fn_render_irn(tid, d, u):
        sn = u.int_in(d["steps_n"], 1, 500)
        vn = u.int_in(d["ver_n"], 0, 500)
        ec = u.int_in(d["err_cov"], 0, 500)
        er = u.int_in(d["err_req"], 1, 500)
        if None in (sn, vn, ec, er) or vn > sn or ec > er:
            return u.inv(tid, "bad_input")
        ms = sn - vn
        cb = u.div_he(ec * 10000, er)
        return {
            "task_id": tid,
            "status": "valid",
            "unver_st": ms,
            "err_bps": cb,
            "run_ok": ms == 0 and ec == er,
        }

    def fn_render_ndc(tid, d, u):
        ln = u.int_in(d["links_n"], 1, 10000)
        mn = u.int_in(d["map_n"], 0, 10000)
        dn = u.int_in(d["diags_n"], 1, 500)
        sn = u.int_in(d["stale_n"], 0, 500)
        if None in (ln, mn, dn, sn) or mn > ln or sn > dn:
            return u.inv(tid, "bad_input")
        un = ln - mn
        mb = u.div_he(mn * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "unmap_lk": un,
            "map_bps": mb,
            "doc_ok": un == 0 and sn == 0,
        }

    def fn_render_nkp(tid, d, u):
        tm = u.int_in(d["tot_min"], 60, 1000000)
        dm = u.int_in(d["dwn_min"], 0, 1000000)
        pb = u.int_in(d["peak_bps"], 0, 10000)
        sb = u.int_in(d["slo_bps"], 9000, 10000)
        if None in (tm, dm, pb, sb) or dm > tm:
            return u.inv(tid, "bad_input")
        up_b = u.div_he((tm - dm) * 10000, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "avail_bps": up_b,
            "hot_link": pb >= 8000,
            "slo_met": up_b >= sb,
        }

    def fn_render_pes(tid, d, u):
        he = u.int_in(d["hrs_est"], 1, 50000)
        rh = u.int_in(d["rate_hr"], 20, 1000)
        mu = u.int_in(d["mat_usd"], 0, 10000000)
        cb = u.int_in(d["cont_bps"], 0, 5000)
        if None in (he, rh, mu, cb):
            return u.inv(tid, "bad_input")
        sub = he * rh + mu
        cnt = u.div_he(sub * cb, 10000)
        tot = sub + cnt
        return {
            "task_id": tid,
            "status": "valid",
            "base_usd": sub,
            "cont_usd": cnt,
            "tot_usd": tot,
            "big_prj": tot >= 50000,
        }

    RENDER_FNS = {
        "onet-18964-network-hardware-software-requirements-platforms": fn_render_nrq,
        "onet-18966-develop-write-installation-use-troubleshooting": fn_render_irn,
        "onet-18969-develop-network-documentation": fn_render_ndc,
        "onet-18973-develop-track-project-report-network": fn_render_nkp,
        "onet-18974-estimate-time-complete-projects": fn_render_pes,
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
