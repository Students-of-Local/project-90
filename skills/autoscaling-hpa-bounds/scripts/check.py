#!/usr/bin/env python3
"""Clean-room independent verifier for autoscaling-hpa-bounds."""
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
    def fn_check_hpa(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        nm = u.str_id(d["name"], 48)
        t = u.int_in(d["trough_rps"], 10, 1000000)
        p = u.int_in(d["peak_rps"], 10, 1000000)
        r = u.int_in(d["pod_rps"], 1, 50000)
        h = u.int_in(d["head_bps"], 1000, 10000)
        cu = u.int_in(d["target_cpu_pct"], 40, 90)
        if nm is None or any(v is None for v in (t, p, r, h, cu)) or t > p:
            return u.inv(tid, "bad_input")
        if nm.startswith("-") or nm.endswith("-") or not set(nm).issubset("abcdefghijklmnopqrstuvwxyz0123456789-"):
            return u.inv(tid, "bad_input")
        lo_p = (t + r - 1) // r
        if lo_p < 2:
            lo_p = 2
        hi_rps = p + rhe(h * p, 10000)
        hi_p = (hi_rps + r - 1) // r
        if hi_p < lo_p:
            hi_p = lo_p
        lines = [
            "apiVersion: autoscaling/v2",
            "kind: HorizontalPodAutoscaler",
            "metadata:",
            "  name: " + nm + "-hpa",
            "spec:",
            "  scaleTargetRef:",
            "    apiVersion: apps/v1",
            "    kind: Deployment",
            "    name: " + nm,
            "  minReplicas: " + str(lo_p),
            "  maxReplicas: " + str(hi_p),
            "  metrics:",
            "  - type: Resource",
            "    resource:",
            "      name: cpu",
            "      target:",
            "        type: Utilization",
            "        averageUtilization: " + str(cu),
        ]
        out = {
            "task_id": tid,
            "status": "valid",
            "min_pods": lo_p,
            "max_pods": hi_p,
            "spread_ok": hi_p >= 2 * lo_p,
            "hpa_yaml": "\n".join(lines),
        }
        return out

    def fn_check_bgp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        p = u.int_in(d["pfx_n"], 1, 50000)
        r = u.int_in(d["rpki_ok"], 0, 50000)
        b = u.int_in(d["bogon_n"], 0, 5000)
        m = u.int_in(d["max_len"], 8, 32)
        if any(v is None for v in (p, r, b, m)) or r > p:
            return u.inv(tid, "bad_input")
        gap = p - r
        rate = rhe(10000 * r, p)
        out = {"task_id": tid, "status": "valid"}
        out["unver_pfx"] = gap
        out["rpki_bps"] = rate
        out["flt_safe"] = (r == p) and (b == 0) and (m <= 24)
        return out

    def fn_check_cdr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        v = u.int_in(d["vpc_ips"], 256, 10000000)
        t = u.int_in(d["tiers_n"], 1, 64)
        i = u.int_in(d["tier_ips"], 16, 65536)
        o = u.int_in(d["ovlp_n"], 0, 64)
        if any(val is None for val in (v, t, i, o)):
            return u.inv(tid, "bad_input")
        req_i = i * t
        left = v - req_i
        rate = rhe(10000 * req_i, v)
        res = {"task_id": tid, "status": "valid"}
        res["used_ips"] = req_i
        res["free_ips"] = left
        res["util_bps"] = rate
        res["plan_ok"] = (v >= req_i) and (o == 0)
        return res

    def fn_check_wrg(tid, d, u):
        txt = d["wrangler_toml"]
        ref_d = u.parse_date(d["as_of_date"])
        if ref_d is None or type(txt) is not str or len(txt) > 4096:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in txt.strip().split(";") if ln.strip()]
        if len(lines) < 1 or len(lines) > 40:
            return u.inv(tid, "bad_input")
        cur = None
        nm = ""
        mn = ""
        cd = None
        rc = 0
        bc = 0
        se = 0
        for ln in lines:
            if ln.startswith("[[") and ln.endswith("]]"):
                hdr = ln[2:-2].strip()
                if not hdr:
                    return u.inv(tid, "bad_input")
                cur = hdr
                if cur == "routes":
                    rc += 1
                elif cur in ("kv_namespaces", "r2_buckets", "d1_databases", "services"):
                    bc += 1
            elif ln.startswith("[") and ln.endswith("]"):
                hdr = ln[1:-1].strip()
                if not hdr:
                    return u.inv(tid, "bad_input")
                cur = hdr
            else:
                pos = ln.find("=")
                if pos == -1:
                    return u.inv(tid, "bad_input")
                fk, fv = ln[:pos].strip(), ln[pos + 1:].strip()
                if not fk or not fv:
                    return u.inv(tid, "bad_input")
                if len(fv) >= 2 and fv[0] == fv[-1] and fv[0] in ("'", '"'):
                    fv = fv[1:-1]
                if cur is None:
                    if fk == "name":
                        nm = fv
                    elif fk == "main":
                        mn = fv
                    elif fk == "compatibility_date":
                        cd = u.parse_date(fv)
                        if cd is None:
                            return u.inv(tid, "bad_input")
                    elif fk == "route":
                        rc += 1
                elif cur == "vars":
                    up = fk.upper()
                    if "SECRET" in up or "TOKEN" in up or "PASSWORD" in up or "API_KEY" in up:
                        se += 1
        if not nm or cd is None or cd > ref_d:
            return u.inv(tid, "bad_input")
        days = (ref_d - cd).days
        fnds = []
        if not mn:
            fnds.append("missing_main")
        if days > 180:
            fnds.append("stale_compat_date")
        if se > 0:
            fnds.append("secret_in_vars")
        out = {
            "task_id": tid,
            "status": "valid",
            "worker_name": nm,
            "routes_n": rc,
            "binds_n": bc,
            "compat_age_d": days,
            "sec_err": se,
            "findings": fnds,
            "wrng_ok": (len(fnds) == 0) and (rc > 0),
        }
        return out

    def fn_check_spf(tid, d, u):
        txt = d["spf_chain"]
        if type(txt) is not str or len(txt) > 4096:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        items = [s.strip() for s in txt.strip().split(";") if s.strip()]
        if len(items) < 1 or len(items) > 20:
            return u.inv(tid, "bad_input")
        zones = {}
        first = ""
        for it in items:
            eq = it.find("=")
            if eq == -1:
                return u.inv(tid, "bad_input")
            dm = it[:eq].strip().lower()
            val = it[eq + 1:].strip()
            if not dm or dm in zones or not val.startswith("v=spf1"):
                return u.inv(tid, "bad_input")
            if not first:
                first = dm
            zones[dm] = val
        cache = {}
        active = set()
        parsed = {}
        work = [(first, 0)]
        while work:
            cur_d, phase = work.pop()
            if phase == 0:
                if cur_d in cache:
                    continue
                if cur_d in active:
                    return u.inv(tid, "bad_spf")
                rec = zones.get(cur_d)
                if rec is None:
                    cache[cur_d] = (0, 0, 1, None)
                    continue
                toks = rec.split()
                if toks[0] != "v=spf1":
                    return u.inv(tid, "bad_spf")
                active.add(cur_d)
                ops = []
                deps = []
                seen_dep = set()
                for tk in toks[1:]:
                    qual = "+"
                    if tk[0] in "+-~?":
                        qual, tk = tk[0], tk[1:]
                    tl = tk.lower()
                    if tl == "all":
                        ops.append(("all", qual))
                    elif tl.startswith("include:"):
                        sub = tl[8:]
                        if not sub or sub in active:
                            return u.inv(tid, "bad_spf")
                        ops.append(("inc", sub))
                        if sub not in cache and sub not in seen_dep:
                            seen_dep.add(sub)
                            deps.append(sub)
                    elif tl.startswith("redirect="):
                        sub = tl[9:]
                        if not sub or sub in active:
                            return u.inv(tid, "bad_spf")
                        ops.append(("red", sub))
                        if sub not in cache and sub not in seen_dep:
                            seen_dep.add(sub)
                            deps.append(sub)
                    elif tl in ("a", "mx") or tl.startswith(("a:", "a/", "mx:", "mx/")):
                        ops.append(("lkp", ""))
                    elif tl == "ptr" or tl.startswith("ptr:"):
                        ops.append(("ptr", ""))
                    elif tl.startswith("exists:"):
                        ops.append(("lkp", ""))
                    elif tl.startswith(("ip4:", "ip6:", "exp=")):
                        pass
                    else:
                        return u.inv(tid, "bad_spf")
                parsed[cur_d] = ops
                work.append((cur_d, 1))
                for dep in reversed(deps):
                    work.append((dep, 0))
            else:
                tl = 0
                tp = 0
                tv = 0
                la = None
                for kind, arg in parsed[cur_d]:
                    if kind == "all":
                        la = arg
                    elif kind == "inc":
                        cl, cp, cv, _ = cache[arg]
                        tl += 1 + cl
                        tp += cp
                        tv += cv
                    elif kind == "red":
                        cl, cp, cv, ca = cache[arg]
                        tl += 1 + cl
                        tp += cp
                        tv += cv
                        if ca is not None:
                            la = ca
                    elif kind == "lkp":
                        tl += 1
                    elif kind == "ptr":
                        tl += 1
                        tp += 1
                active.remove(cur_d)
                cache[cur_d] = (tl, tp, tv, la)
        lkp, ptrs, voids, aq_opt = cache[first]
        aq = aq_opt if aq_opt is not None else "none"
        ex = lkp - 10 if lkp > 10 else 0
        out = {
            "task_id": tid,
            "status": "valid",
            "lookups": lkp,
            "ptr_n": ptrs,
            "void_n": voids,
            "over_lim": ex,
            "all_qual": aq,
            "rfc_ok": (lkp <= 10) and (ptrs == 0) and (voids <= 2) and (aq in ("-", "~")),
        }
        return out

    CHECK_FNS = {
        "autoscaling-hpa-bounds": fn_check_hpa,
        "bgp-route-filter-check": fn_check_bgp,
        "cidr-subnet-planner": fn_check_cdr,
        "cloudflare-wrangler-audit": fn_check_wrg,
        "dns-spf-lookup-audit": fn_check_spf,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_dzn(tid, d, u):
        txt = d["zone_text"]
        if type(txt) is not str or len(txt) > 8192:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        rows = [r.strip() for r in txt.strip().split(";") if r.strip()]
        if len(rows) < 1 or len(rows) > 40:
            return u.inv(tid, "bad_input")
        orig = None
        d_ttl = None
        ttls = []
        ser = None
        has_ac = False
        ns_list = []
        hosts = set()
        rtypes = ("SOA", "NS", "A", "AAAA", "CNAME", "MX", "TXT")
        for r in rows:
            ws = r.split()
            if ws[0] == "$ORIGIN":
                if len(ws) != 2 or not ws[1].endswith("."):
                    return u.inv(tid, "bad_zone")
                orig = ws[1].lower()
            elif ws[0] == "$TTL":
                if len(ws) != 2 or not u.digits(ws[1]) or len(ws[1]) > 7:
                    return u.inv(tid, "bad_zone")
                v = int(ws[1])
                if not (1 <= v <= 604800):
                    return u.inv(tid, "bad_zone")
                d_ttl = v
            else:
                if orig is None or len(ws) < 3:
                    return u.inv(tid, "bad_zone")
                ow = ws[0].lower()
                p = 1
                tval = d_ttl
                if p < len(ws) and u.digits(ws[p]):
                    if len(ws[p]) > 7:
                        return u.inv(tid, "bad_zone")
                    tval = int(ws[p])
                    if not (1 <= tval <= 604800):
                        return u.inv(tid, "bad_zone")
                    p += 1
                if p < len(ws) and ws[p].upper() == "IN":
                    p += 1
                if tval is None or p + 1 >= len(ws):
                    return u.inv(tid, "bad_zone")
                rt = ws[p].upper()
                rd = ws[p + 1:]
                if rt not in rtypes:
                    return u.inv(tid, "bad_zone")
                full = orig if ow == "@" else (ow if ow.endswith(".") else ow + "." + orig)
                ttls.append(tval)
                if rt == "SOA":
                    if len(rd) < 7 or not u.digits(rd[2]) or len(rd[2]) > 10:
                        return u.inv(tid, "bad_zone")
                    ser = int(rd[2])
                    if ser > 0xFFFFFFFF:
                        return u.inv(tid, "bad_zone")
                elif rt == "CNAME" and full == orig:
                    has_ac = True
                elif rt == "NS":
                    nm = rd[0].lower()
                    ns_list.append(nm if nm.endswith(".") else nm + "." + orig)
                elif rt in ("A", "AAAA"):
                    hosts.add(full)
        if not ttls or ser is None:
            return u.inv(tid, "bad_zone")
        mglue = sum(1 for x in ns_list if (x == orig or x.endswith("." + orig)) and x not in hosts)
        mttl = min(ttls)
        out = {
            "task_id": tid,
            "status": "valid",
            "recs_n": len(ttls),
            "soa_serial": ser,
            "min_ttl": mttl,
            "apex_cname": has_ac,
            "glue_miss": mglue,
            "ttl_ok": mttl >= 60,
            "zone_ok": (not has_ac) and (mglue == 0) and (mttl >= 60),
        }
        return out

    def fn_check_ip6(tid, d, u):
        p = u.int_in(d["pfx_len"], 32, 60)
        v = u.int_in(d["vlans_n"], 1, 65536)
        r = u.int_in(d["res_n"], 0, 10000)
        c = u.int_in(d["canon_ok"], 0, 65536)
        if any(val is None for val in (p, v, r, c)) or c > v:
            return u.inv(tid, "bad_input")
        slots = 2 ** (64 - p)
        tot = r + v
        rem = slots - tot
        out = {"task_id": tid, "status": "valid"}
        out["cap_64"] = slots
        out["free_64"] = rem
        out["v6_ok"] = (slots >= tot) and (c == v)
        return out

    def fn_check_hwt(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        n = u.int_in(d["nodes_n"], 1, 5000)
        p = u.int_in(d["pass_n"], 0, 5000)
        f = u.int_in(d["fail_n"], 0, 5000)
        b = u.int_in(d["burn_h"], 1, 500)
        if any(val is None for val in (n, p, f, b)) or p + f > n:
            return u.inv(tid, "bad_input")
        rem = n - (f + p)
        rate = rhe(10000 * p, n)
        res = {"task_id": tid, "status": "valid"}
        res["pend_n"] = rem
        res["pass_bps"] = rate
        res["ship_ok"] = (rem == 0) and (f == 0) and (b >= 24)
        return res

    def fn_check_eqp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        a = u.int_in(d["age_mo"], 1, 240)
        m = u.int_in(d["mtbf_h"], 100, 500000)
        f = u.int_in(d["flts_yr"], 0, 500)
        r = u.int_in(d["rep_usd"], 0, 1000000)
        if any(val is None for val in (a, m, f, r)):
            return u.inv(tid, "bad_input")
        yrs = rhe(a, 12)
        old = (a >= 60) or (f >= 6)
        out = {"task_id": tid, "status": "valid"}
        out["age_yr"] = yrs
        out["flt_risk"] = not (f < 6)
        out["replace"] = old
        return out

    def fn_check_nlg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        d0 = u.int_in(d["devs_n"], 1, 10000)
        l = u.int_in(d["log_ok"], 0, 10000)
        m = u.int_in(d["mnt_open"], 0, 5000)
        r = u.int_in(d["ret_d"], 1, 3650)
        if any(val is None for val in (d0, l, m, r)) or l > d0:
            return u.inv(tid, "bad_input")
        gap = d0 - l
        rate = rhe(10000 * l, d0)
        res = {"task_id": tid, "status": "valid"}
        res["miss_log"] = gap
        res["log_bps"] = rate
        res["ops_ok"] = (l == d0) and (r >= 90)
        return res

    CHECK_FNS = {
        "dns-zone-bind-validate": fn_check_dzn,
        "ipv6-subnet-hex-planner": fn_check_ip6,
        "onet-1322-design-configure-test-computer-hardware": fn_check_hwt,
        "onet-1329-analyze-equipment-performance-records-need": fn_check_eqp,
        "onet-1330-maintain-logs-network-functions-well": fn_check_nlg,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_emi(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        s = u.int_in(d["skus_n"], 1, 10000)
        i = u.int_in(d["in_stk"], 0, 10000)
        c = u.int_in(d["crit_low"], 0, 10000)
        l = u.int_in(d["lead_d"], 1, 180)
        if any(val is None for val in (s, i, c, l)) or i > s:
            return u.inv(tid, "bad_input")
        zero = s - i
        rate = rhe(10000 * i, s)
        res = {"task_id": tid, "status": "valid"}
        res["out_sku"] = zero
        res["stk_bps"] = rate
        res["spares_ok"] = (i == s) and (c == 0)
        return res

    def fn_check_swc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        m = u.int_in(d["mat_n"], 1, 5000)
        p = u.int_in(d["pass_n"], 0, 5000)
        r = u.int_in(d["reg_n"], 0, 5000)
        e = u.int_in(d["envs_n"], 1, 100)
        if any(val is None for val in (m, p, r, e)) or p > m:
            return u.inv(tid, "bad_input")
        bad = m - p
        rate = rhe(10000 * p, m)
        out = {"task_id": tid, "status": "valid"}
        out["fail_mat"] = bad
        out["pass_bps"] = rate
        out["compat_ok"] = (p == m) and (r == 0)
        return out

    def fn_check_dtr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        d0 = u.int_in(d["dirs_n"], 1, 50000)
        m = u.int_in(d["max_dep"], 1, 64)
        a = u.int_in(d["acl_ok"], 0, 50000)
        o = u.int_in(d["orph_n"], 0, 5000)
        if any(val is None for val in (d0, m, a, o)) or a > d0:
            return u.inv(tid, "bad_input")
        err = d0 - a
        rate = rhe(10000 * a, d0)
        res = {"task_id": tid, "status": "valid"}
        res["bad_acl"] = err
        res["acl_bps"] = rate
        res["tree_ok"] = (a == d0) and (o == 0) and (m <= 8)
        return res

    def fn_check_sev(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        c = u.int_in(d["cpu_sc"], 1, 100)
        i = u.int_in(d["io_sc"], 1, 100)
        t = u.int_in(d["tco_k"], 1, 10000)
        b = u.int_in(d["bdg_k"], 1, 10000)
        if any(val is None for val in (c, i, t, b)):
            return u.inv(tid, "bad_input")
        mean = rhe(i + c, 2)
        diff = b - t
        out = {"task_id": tid, "status": "valid"}
        out["avg_sc"] = mean
        out["bdg_marg"] = diff
        out["rec_ok"] = (mean >= 80) and (b >= t)
        return out

    def fn_check_bkp(tid, d, u):
        p = u.int_in(d["rpo_min"], 1, 10080)
        t = u.int_in(d["rto_min"], 1, 10080)
        a = u.int_in(d["sla_rpo"], 1, 10080)
        b = u.int_in(d["sla_rto"], 1, 10080)
        if any(val is None for val in (p, t, a, b)):
            return u.inv(tid, "bad_input")
        ex_p = p - a if p > a else 0
        ex_t = t - b if t > b else 0
        res = {"task_id": tid, "status": "valid"}
        res["rpo_over"] = ex_p
        res["rto_over"] = ex_t
        res["dr_pass"] = (p <= a) and (t <= b)
        return res

    CHECK_FNS = {
        "onet-1332-maintain-inventory-parts-emergency-repairs": fn_check_emi,
        "onet-14655-conduct-software-compatibility-tests-programs": fn_check_swc,
        "onet-14717-establish-server-directory-trees": fn_check_dtr,
        "onet-14725-evaluate-recommend-server-hardware-software": fn_check_sev,
        "onet-14741-identify-document-backup-recovery-plans": fn_check_bkp,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_nrq(tid, d, u):
        r = u.int_in(d["req_gbps"], 1, 10000)
        c = u.int_in(d["cap_gbps"], 1, 10000)
        p = u.int_in(d["ports_rq"], 1, 5000)
        a = u.int_in(d["ports_av"], 1, 5000)
        if any(val is None for val in (r, c, p, a)):
            return u.inv(tid, "bad_input")
        b_diff = c - r
        p_diff = a - p
        res = {"task_id": tid, "status": "valid"}
        res["bw_marg"] = b_diff
        res["pt_marg"] = p_diff
        res["fit_ok"] = (c >= r) and (a >= p)
        return res

    def fn_check_irn(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        s = u.int_in(d["steps_n"], 1, 500)
        v = u.int_in(d["ver_n"], 0, 500)
        e = u.int_in(d["err_cov"], 0, 500)
        r = u.int_in(d["err_req"], 1, 500)
        if any(val is None for val in (s, v, e, r)) or v > s or e > r:
            return u.inv(tid, "bad_input")
        gap = s - v
        rate = rhe(10000 * e, r)
        out = {"task_id": tid, "status": "valid"}
        out["unver_st"] = gap
        out["err_bps"] = rate
        out["run_ok"] = (v == s) and (e == r)
        return out

    def fn_check_ndc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        l = u.int_in(d["links_n"], 1, 10000)
        m = u.int_in(d["map_n"], 0, 10000)
        d0 = u.int_in(d["diags_n"], 1, 500)
        s = u.int_in(d["stale_n"], 0, 500)
        if any(val is None for val in (l, m, d0, s)) or m > l or s > d0:
            return u.inv(tid, "bad_input")
        gap = l - m
        rate = rhe(10000 * m, l)
        res = {"task_id": tid, "status": "valid"}
        res["unmap_lk"] = gap
        res["map_bps"] = rate
        res["doc_ok"] = (m == l) and (s == 0)
        return res

    def fn_check_nkp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        t = u.int_in(d["tot_min"], 60, 1000000)
        d0 = u.int_in(d["dwn_min"], 0, 1000000)
        p = u.int_in(d["peak_bps"], 0, 10000)
        s = u.int_in(d["slo_bps"], 9000, 10000)
        if any(val is None for val in (t, d0, p, s)) or d0 > t:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * (t - d0), t)
        out = {"task_id": tid, "status": "valid"}
        out["avail_bps"] = rate
        out["hot_link"] = not (p < 8000)
        out["slo_met"] = rate >= s
        return out

    def fn_check_pes(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        h = u.int_in(d["hrs_est"], 1, 50000)
        r = u.int_in(d["rate_hr"], 20, 1000)
        m = u.int_in(d["mat_usd"], 0, 10000000)
        c = u.int_in(d["cont_bps"], 0, 5000)
        if any(val is None for val in (h, r, m, c)):
            return u.inv(tid, "bad_input")
        raw = m + r * h
        buf = rhe(c * raw, 10000)
        sm = buf + raw
        res = {"task_id": tid, "status": "valid"}
        res["base_usd"] = raw
        res["cont_usd"] = buf
        res["tot_usd"] = sm
        res["big_prj"] = not (sm < 50000)
        return res

    CHECK_FNS = {
        "onet-18964-network-hardware-software-requirements-platforms": fn_check_nrq,
        "onet-18966-develop-write-installation-use-troubleshooting": fn_check_irn,
        "onet-18969-develop-network-documentation": fn_check_ndc,
        "onet-18973-develop-track-project-report-network": fn_check_nkp,
        "onet-18974-estimate-time-complete-projects": fn_check_pes,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Traffic peak/trough & pod throughput to safe HPA min/max YAML": "autoscaling-hpa-bounds",
  "Prefix-list & ASN intent to valid IRR/RPKI prefix-filter rules": "bgp-route-filter-check",
  "VPC supernet + tier host counts to non-overlapping CIDR subnet map": "cidr-subnet-planner",
  "wrangler.toml/jsonc to routes, bindings & compatibility-date lint": "cloudflare-wrangler-audit",
  "Domain SPF TXT record chain to exact 10-DNS-lookup RFC 7208 audit": "dns-spf-lookup-audit",
  "Raw BIND zone file to SOA serial, TTL, CNAME-apex & glue-record audit": "dns-zone-bind-validate",
  "ISP /48 or /56 IPv6 prefix + VLAN list to canonical RFC 5952 /64 map": "ipv6-subnet-hex-planner",
  "Design, configure, and test computer hardware, networking software and operating system software": "onet-1322-design-configure-test-computer-hardware",
  "Analyze equipment performance records to determine the need for repair or replacement": "onet-1329-analyze-equipment-performance-records-need",
  "Maintain logs related to network functions, as well as maintenance and repair records": "onet-1330-maintain-logs-network-functions-well",
  "Maintain an inventory of parts for emergency repairs": "onet-1332-maintain-inventory-parts-emergency-repairs",
  "Conduct software compatibility tests with programs, hardware, operating systems, or network environments": "onet-14655-conduct-software-compatibility-tests-programs",
  "Establish appropriate server directory trees": "onet-14717-establish-server-directory-trees",
  "Evaluate or recommend server hardware or software": "onet-14725-evaluate-recommend-server-hardware-software",
  "Identify or document backup or recovery plans": "onet-14741-identify-document-backup-recovery-plans",
  "Determine specific network hardware or software requirements": "onet-18964-network-hardware-software-requirements-platforms",
  "Develop and write procedures for installation, use, or troubleshooting of communications hardware or software": "onet-18966-develop-write-installation-use-troubleshooting",
  "Develop network-related documentation": "onet-18969-develop-network-documentation",
  "Develop procedures to track, project, or report network availability, reliability, capacity, or utilization": "onet-18973-develop-track-project-report-network",
  "Estimate time and materials needed to complete projects": "onet-18974-estimate-time-complete-projects"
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
