#!/usr/bin/env python3
"""Clean-room independent verifier for wireshark-display-filter."""
from __future__ import annotations
import re

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
from typing import Any

_ASCII_B64 = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=")
_ASCII_HEX = set("0123456789abcdefABCDEF")
_ASCII_ALPHA = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_")
_ASCII_ALNUM = _ASCII_ALPHA | set("0123456789")
_ASCII_HOST = _ASCII_ALNUM | {".", "-"}


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for k, v in pairs:
        if k in seen:
            raise ValueError(f"dup:{k}")
        seen[k] = v
    return seen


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
    if not s:
        return False
    for ch in s:
        if ch < "0" or ch > "9":
            return False
    return True


def _int_in(v: Any, lo: int, hi: int) -> int | None:
    if type(v) is not int:
        return None
    return v if lo <= v <= hi else None


def _parse_uint(s: str, lo: int, hi: int, cap: int = 10) -> int | None:
    if type(s) is not str or len(s) == 0 or len(s) > cap:
        return None
    if not _digits(s):
        return None
    if len(s) > 1 and s[0] == "0":
        return None
    n = int(s)
    if n < lo or n > hi:
        return None
    return n


def _is_ascii_b64(s: str) -> bool:
    for ch in s:
        if ch not in _ASCII_B64:
            return False
    return True


def _v4_to_int(s: str) -> int | None:
    if type(s) is not str:
        return None
    octs = s.split(".")
    if len(octs) != 4:
        return None
    acc = 0
    for q in octs:
        b = _parse_uint(q, 0, 255, 3)
        if b is None:
            return None
        acc = (acc * 256) + b
    return acc


def _cidr_bounds(s: str, lo_p: int = 0, hi_p: int = 32) -> tuple[int, int, int] | None:
    if type(s) is not str:
        return None
    slash = s.find("/")
    if slash <= 0 or s.find("/", slash + 1) != -1:
        return None
    addr = _v4_to_int(s[:slash])
    plen = _parse_uint(s[slash + 1 :], lo_p, hi_p, 2)
    if addr is None or plen is None:
        return None
    host_span = 1 << (32 - plen)
    if (addr % host_span) != 0:
        return None
    return addr, addr + host_span - 1, plen


def _norm_v6(s: str) -> str | None:
    if type(s) is not str or len(s) < 2 or len(s) > 39 or ":" not in s:
        return None
    for ch in s:
        if ch != ":" and ch not in _ASCII_HEX:
            return None
    if ":::" in s or s.count("::") > 1:
        return None
    if "::" in s:
        idx = s.index("::")
        lhs, rhs = s[:idx], s[idx + 2 :]
        l_parts = lhs.split(":") if lhs else []
        r_parts = rhs.split(":") if rhs else []
        if len(l_parts) + len(r_parts) > 7:
            return None
        chunks = l_parts + r_parts
    else:
        chunks = s.split(":")
        if len(chunks) != 8:
            return None
    for ck in chunks:
        if len(ck) < 1 or len(ck) > 4:
            return None
    return s.lower()


def _valid_host(s: str, root_ok: bool = False) -> bool:
    if type(s) is not str or len(s) == 0 or len(s) > 120:
        return False
    if s == ".":
        return root_ok
    core = s[:-1] if s[-1] == "." else s
    if not core:
        return False
    for ch in core:
        if ch not in _ASCII_HOST:
            return False
    for seg in core.split("."):
        if len(seg) < 1 or len(seg) > 63 or seg[0] == "-" or seg[-1] == "-":
            return False
    return True


def _valid_ident(s: str) -> bool:
    if type(s) is not str or len(s) == 0 or len(s) > 80 or s[0] not in _ASCII_ALPHA:
        return False
    for ch in s:
        if ch not in _ASCII_ALNUM:
            return False
    return True


def _norm_mac(s: str) -> str | None:
    if type(s) is not str or len(s) != 17:
        return None
    segs = s.split(":")
    if len(segs) != 6:
        return None
    for seg in segs:
        if len(seg) != 2 or seg[0] not in _ASCII_HEX or seg[1] not in _ASCII_HEX:
            return None
    return s.lower()


def _utc_stamp(s: str) -> datetime | None:
    if type(s) is not str or len(s) != 17:
        return None
    if (s[4], s[7], s[10], s[13], s[16]) != ("-", "-", "T", ":", "Z"):
        return None
    fields = (s[0:4], s[5:7], s[8:10], s[11:13], s[14:16])
    for tok in fields:
        if not _digits(tok):
            return None
    yr, mo, dy, hr, mi = (int(tok) for tok in fields)
    if yr < 1900 or yr > 2100 or hr > 23 or mi > 59:
        return None
    try:
        return datetime(yr, mo, dy, hr, mi)
    except ValueError:
        return None


def _div_he(num: int, den: int) -> int:
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
    neg = num < 0
    q, r = divmod(-num if neg else num, den)
    if r * 2 > den or (r * 2 == den and q % 2 == 1):
        q += 1
    return -q if neg else q


KEY_TO_TASK = {
    "sec-dhcp-scope-pool-audit": "sec-dhcp-scope-pool-audit",
    "sec-dns-bimi-record-lint": "sec-dns-bimi-record-lint",
    "sec-dns-dkim-key-lint": "sec-dns-dkim-key-lint",
    "sec-dns-dmarc-policy-lint": "sec-dns-dmarc-policy-lint",
    "sec-dns-mx-srv-caa-lint": "sec-dns-mx-srv-caa-lint",
    "sec-dns-reverse-ptr-align": "sec-dns-reverse-ptr-align",
    "sec-dns-ttl-cutover-plan": "sec-dns-ttl-cutover-plan",
    "sec-dr-multi-region-rpo": "sec-dr-multi-region-rpo",
    "sec-eks-pod-subnet-exhaust": "sec-eks-pod-subnet-exhaust",
    "sec-traefik-dynamic-routes": "sec-traefik-dynamic-routes",
    "sec-varnish-vcl-ttl-lint": "sec-varnish-vcl-ttl-lint",
    "sec-vpc-peering-cidr-overlap": "sec-vpc-peering-cidr-overlap",
    "sec-vpn-ipsec-ikev2-lint": "sec-vpn-ipsec-ikev2-lint",
    "slo-error-budget-calc": "slo-error-budget-calc",
    "sw-swift-objc-bridge-audit": "sw-swift-objc-bridge-audit",
    "tailscale-acl-policy-gen": "tailscale-acl-policy-gen",
    "terraform-plan-risk-card": "terraform-plan-risk-card",
    "wireguard-mesh-config": "wireguard-mesh-config",
    "wireshark-display-filter": "wireshark-display-filter",
    "yq-yaml-query-synth": "yq-yaml-query-synth",
}
REQ_FIELDS = {
    "sec-dhcp-scope-pool-audit": ["subnet", "pool_start", "pool_end", "reservations"],
    "sec-dns-bimi-record-lint": ["bimi_txt", "svg_meta"],
    "sec-dns-dkim-key-lint": ["dkim_txt", "key_bits", "age_days"],
    "sec-dns-dmarc-policy-lint": ["dmarc_txt"],
    "sec-dns-mx-srv-caa-lint": ["zone_recs"],
    "sec-dns-reverse-ptr-align": ["fwd_recs", "ptr_recs"],
    "sec-dns-ttl-cutover-plan": ["zone_recs", "cutover_utc", "target_ttl"],
    "sec-dr-multi-region-rpo": ["rep_lag", "dns_ttl", "step_s", "sla_rto"],
    "sec-eks-pod-subnet-exhaust": ["nodes", "pods_node", "free_ips"],
    "sec-traefik-dynamic-routes": ["yaml_cfg"],
    "sec-varnish-vcl-ttl-lint": ["vcl_cfg"],
    "sec-vpc-peering-cidr-overlap": ["cidrs"],
    "sec-vpn-ipsec-ikev2-lint": ["swanctl_cfg"],
    "slo-error-budget-calc": ["win_min", "slo_ppm", "out_min"],
    "sw-swift-objc-bridge-audit": ["swift_decls", "objc_refs"],
    "tailscale-acl-policy-gen": ["matrix"],
    "terraform-plan-risk-card": ["changes"],
    "wireguard-mesh-config": ["peers", "mtu"],
    "wireshark-display-filter": ["triage"],
    "yq-yaml-query-synth": ["yaml_in", "target_val"],
}
ALLOWED_FIELDS = {k: set(v) for k, v in REQ_FIELDS.items()}


class _HelperNS:
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    parse_uint = staticmethod(_parse_uint)
    is_ascii_b64 = staticmethod(_is_ascii_b64)
    v4_to_int = staticmethod(_v4_to_int)
    cidr_bounds = staticmethod(_cidr_bounds)
    norm_v6 = staticmethod(_norm_v6)
    valid_host = staticmethod(_valid_host)
    valid_ident = staticmethod(_valid_ident)
    norm_mac = staticmethod(_norm_mac)
    utc_stamp = staticmethod(_utc_stamp)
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
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    if set(payload) - ALLOWED_FIELDS[tid]:
        return _H.inv(tid, "bad_shape")
    absent = [k for k in req if payload.get(k) is None]
    return _H.need(tid, absent) if absent else None


def _init_b0():
    def fn_check_wshark_flt(tid, d, u):
        text = d["triage"]
        if type(text) is not str or not text.strip():
            return u.inv(tid, "bad_input")
        valid_keys = ("proto", "src", "dst", "host", "port", "not_port", "method", "status", "dns_q", "sni", "retrans", "rst")
        valid_protos = ("tcp", "udp", "http", "dns", "tls", "icmp", "arp")
        valid_methods = ("GET", "POST", "PUT", "DELETE", "HEAD", "PATCH")
        clauses: dict[str, str] = {}
        parts = [tok.strip() for tok in text.split("|") if tok.strip()]
        if len(parts) < 1 or len(parts) > 12:
            return u.inv(tid, "bad_triage")
        for item in parts:
            eq = item.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_triage")
            ck = item[:eq].strip().lower()
            cv = item[eq + 1 :].strip()
            if ck not in valid_keys or not cv or ck in clauses:
                return u.inv(tid, "bad_triage")
            clauses[ck] = cv
        pr = clauses.get("proto", "").lower()
        if pr not in valid_protos:
            return u.inv(tid, "bad_triage")
        l4 = "udp" if pr in ("udp", "dns") else "tcp"
        exprs = [pr]
        ip_pairs = (("src", "ip.src"), ("dst", "ip.dst"), ("host", "ip.addr"))
        for key_nm, flt_nm in ip_pairs:
            if key_nm in clauses:
                ip_s = clauses[key_nm]
                if u.v4_to_int(ip_s) is None:
                    return u.inv(tid, "bad_triage")
                exprs.append(flt_nm + " == " + ip_s)
        if "port" in clauses:
            if pr in ("icmp", "arp"):
                return u.inv(tid, "bad_triage")
            pnum = u.parse_uint(clauses["port"], 1, 65535, 5)
            if pnum is None:
                return u.inv(tid, "bad_triage")
            exprs.append(f"{l4}.port == {pnum}")
        neg_flag = False
        if "not_port" in clauses:
            if pr in ("icmp", "arp"):
                return u.inv(tid, "bad_triage")
            npnum = u.parse_uint(clauses["not_port"], 1, 65535, 5)
            if npnum is None:
                return u.inv(tid, "bad_triage")
            exprs.append(f"!({l4}.port == {npnum})")
            neg_flag = True
        if "method" in clauses:
            mval = clauses["method"].upper()
            if pr != "http" or mval not in valid_methods:
                return u.inv(tid, "bad_triage")
            exprs.append(f'http.request.method == "{mval}"')
        if "status" in clauses:
            code_n = u.parse_uint(clauses["status"], 100, 599, 3)
            if pr != "http" or code_n is None:
                return u.inv(tid, "bad_triage")
            exprs.append(f"http.response.code == {code_n}")
        if "dns_q" in clauses:
            dq = clauses["dns_q"]
            if pr != "dns" or not u.valid_host(dq):
                return u.inv(tid, "bad_triage")
            exprs.append(f'dns.qry.name == "{dq.lower()}"')
        if "sni" in clauses:
            sn = clauses["sni"]
            if pr != "tls" or not u.valid_host(sn):
                return u.inv(tid, "bad_triage")
            exprs.append(f'tls.handshake.extensions_server_name == "{sn.lower()}"')
        tcp_diag = False
        for flag_k, clause_s in (("retrans", "tcp.analysis.retransmission"), ("rst", "tcp.flags.reset == 1")):
            if flag_k in clauses:
                fv = clauses[flag_k].lower()
                if pr not in ("tcp", "http", "tls") or fv not in ("true", "false"):
                    return u.inv(tid, "bad_triage")
                if fv == "true":
                    exprs.append(clause_s)
                    tcp_diag = True
        return {
            "task_id": tid,
            "status": "valid",
            "protocol": pr,
            "term_count": len(exprs),
            "has_negation": neg_flag,
            "has_tcp_analysis": tcp_diag,
            "display_filter": " && ".join(exprs),
        }

    def fn_check_yq_synth(tid, d, u):
        txt = d["yaml_in"]
        want = d["target_val"]
        if type(txt) is not str or type(want) is not str or not txt.strip() or not want.strip():
            return u.inv(tid, "bad_input")
        needle = want.strip()
        anc: list[tuple[int, str]] = []
        found: list[str] = []
        total = 0
        for seg in txt.split("|"):
            if seg.strip() == "":
                continue
            sp = 0
            while sp < len(seg) and seg[sp] == " ":
                sp += 1
            rest = seg[sp:]
            pos = rest.find(":")
            if pos <= 0:
                return u.inv(tid, "bad_yaml")
            key = rest[:pos].strip()
            val = rest[pos + 1 :].strip()
            if not key or " " in key:
                return u.inv(tid, "bad_yaml")
            while anc and anc[-1][0] >= sp:
                anc.pop()
            if val == "":
                anc.append((sp, key))
            else:
                total += 1
                if val == needle:
                    found.append("." + ".".join([nm for _, nm in anc] + [key]))
        if total == 0:
            return u.inv(tid, "bad_yaml")
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": total,
            "match_count": len(found),
            "yq_expr": found[0] if found else "",
            "unique_match": len(found) == 1,
        }

    def fn_check_dhcp_pool(tid, d, u):
        s_net, s_lo, s_hi, r_rows = d["subnet"], d["pool_start"], d["pool_end"], d["reservations"]
        if any(type(x) is not str or not x.strip() for x in (s_net, s_lo, s_hi)):
            return u.inv(tid, "bad_input")
        if type(r_rows) is not list or len(r_rows) > 32:
            return u.inv(tid, "bad_input")
        bounds = u.cidr_bounds(s_net.strip(), 16, 30)
        lo_ip = u.v4_to_int(s_lo.strip())
        hi_ip = u.v4_to_int(s_hi.strip())
        if bounds is None or lo_ip is None or hi_ip is None:
            return u.inv(tid, "bad_scope")
        net_lo, net_hi, pfx = bounds
        u_lo, u_hi = net_lo + 1, net_hi - 1
        if lo_ip < u_lo or hi_ip > u_hi or lo_ip > hi_ip:
            return u.inv(tid, "bad_scope")
        hosts = (2 ** (32 - pfx)) - 2
        dyn_sz = (hi_ip - lo_ip) + 1
        oob = 0
        ovl = 0
        seen_ips: dict[int, int] = {}
        seen_macs: dict[str, int] = {}
        for row in r_rows:
            if type(row) is not dict or set(row) != {"mac", "ip"}:
                return u.inv(tid, "bad_res")
            if type(row["mac"]) is not str or type(row["ip"]) is not str:
                return u.inv(tid, "bad_res")
            m_norm = u.norm_mac(row["mac"].strip())
            ip_val = u.v4_to_int(row["ip"].strip())
            if m_norm is None or ip_val is None:
                return u.inv(tid, "bad_res")
            if ip_val < u_lo or ip_val > u_hi:
                oob += 1
            elif lo_ip <= ip_val <= hi_ip:
                ovl += 1
            seen_ips[ip_val] = seen_ips.get(ip_val, 0) + 1
            seen_macs[m_norm] = seen_macs.get(m_norm, 0) + 1
        d_ip = sum(c - 1 for c in seen_ips.values() if c > 1)
        d_mc = sum(c - 1 for c in seen_macs.values() if c > 1)
        all_c = oob + ovl + d_ip + d_mc
        r_cnt = len(r_rows)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_hosts": hosts,
            "pool_size": dyn_sz,
            "static_count": r_cnt,
            "out_of_subnet": oob,
            "pool_overlaps": ovl,
            "dup_ips": d_ip,
            "dup_macs": d_mc,
            "conflicts": all_c,
            "static_bps": u.div_he(r_cnt * 10000, hosts),
            "pool_clean": (all_c == 0) and (dyn_sz >= 10),
        }

    def fn_check_dns_bimi(tid, d, u):
        rec = d["bimi_txt"]
        meta = d["svg_meta"]
        if type(rec) is not str or type(meta) is not str or not rec.strip() or not meta.strip():
            return u.inv(tid, "bad_input")
        tags: dict[str, str] = {}
        for seg in rec.split(";"):
            s = seg.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_bimi")
            k = s[:eq].strip().lower()
            if not k or k in tags:
                return u.inv(tid, "bad_bimi")
            tags[k] = s[eq + 1 :].strip()
        if "v" not in tags:
            return u.inv(tid, "bad_bimi")
        sv: dict[str, str] = {}
        for tok in meta.split("|"):
            t = tok.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_svg")
            k = t[:eq].strip().lower()
            if not k or k in sv:
                return u.inv(tid, "bad_svg")
            sv[k] = t[eq + 1 :].strip()
        for rk in ("ver", "base", "kb", "title", "scripts", "ext_ref", "vmc_days"):
            if rk not in sv:
                return u.inv(tid, "bad_svg")
        sz = u.parse_uint(sv["kb"], 1, 500, 3)
        tn = u.parse_uint(sv["title"], 0, 10000, 5)
        sn = u.parse_uint(sv["scripts"], 0, 10000, 5)
        en = u.parse_uint(sv["ext_ref"], 0, 10000, 5)
        vd = u.parse_uint(sv["vmc_days"], 0, 1000, 4)
        if any(v is None for v in (sz, tn, sn, en, vd)):
            return u.inv(tid, "bad_svg")
        errs = []
        if tags["v"] != "BIMI1":
            errs.append("bad_ver")
        lu = tags.get("l", "")
        if not (lu.startswith("https://") and lu.lower().endswith(".svg")):
            errs.append("bad_url")
        au = tags.get("a", "")
        vmc = au.startswith("https://") and au.lower().endswith(".pem")
        if sv["ver"] != "1.2":
            errs.append("svg_ver")
        if sv["base"].lower() != "tiny-ps":
            errs.append("svg_prof")
        if sz > 32:
            errs.append("over_32k")
        if tn < 1:
            errs.append("no_title")
        if sn > 0:
            errs.append("script")
        if en > 0:
            errs.append("ext_ref")
        errs.sort()
        extra_kb = sz - 32 if sz > 32 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "has_vmc": vmc,
            "over_kb": extra_kb,
            "issue_count": len(errs),
            "issues": errs,
            "bimi_ready": (len(errs) == 0) and vmc and (vd >= 15),
        }

    def fn_check_dns_dkim(tid, d, u):
        raw = d["dkim_txt"]
        bits = u.int_in(d["key_bits"], 256, 8192)
        age_d = u.int_in(d["age_days"], 0, 3650)
        if type(raw) is not str or not raw.strip() or any(v is None for v in (bits, age_d)):
            return u.inv(tid, "bad_input")
        kv: dict[str, str] = {}
        for item in raw.split(";"):
            it = item.strip()
            if not it:
                continue
            pos = it.find("=")
            if pos <= 0:
                return u.inv(tid, "bad_dkim")
            key = it[:pos].strip().lower()
            if not key or key in kv:
                return u.inv(tid, "bad_dkim")
            kv[key] = it[pos + 1 :].strip()
        if kv.get("v", "DKIM1") != "DKIM1" or "p" not in kv:
            return u.inv(tid, "bad_dkim")
        ktype = kv.get("k", "rsa").lower()
        if ktype not in ("rsa", "ed25519"):
            return u.inv(tid, "bad_dkim")
        if (ktype == "ed25519" and bits != 256) or (ktype == "rsa" and bits not in (512, 1024, 2048, 4096)):
            return u.inv(tid, "bad_input")
        pub = kv["p"].replace(" ", "")
        if not u.is_ascii_b64(pub):
            return u.inv(tid, "bad_dkim")
        is_rev = pub == ""
        flgs = [z.strip().lower() for z in kv.get("t", "").split(":") if z.strip()]
        is_tst = "y" in flgs
        hs = [z.strip().lower() for z in kv.get("h", "sha256").split(":") if z.strip()]
        has_sha1 = "sha1" in hs
        is_str = (ktype == "ed25519" and bits == 256) or (ktype == "rsa" and bits >= 2048)
        need_rot = age_d > 180
        prod_ok = (not is_rev) and (not is_tst) and is_str and (not has_sha1) and (not need_rot)
        return {
            "task_id": tid,
            "status": "valid",
            "key_type": ktype,
            "revoked": is_rev,
            "test_mode": is_tst,
            "strong_key": is_str,
            "weak_hash": has_sha1,
            "rotate_due": need_rot,
            "dkim_ok": prod_ok,
        }

    return {
        "wireshark-display-filter": fn_check_wshark_flt,
        "yq-yaml-query-synth": fn_check_yq_synth,
        "sec-dhcp-scope-pool-audit": fn_check_dhcp_pool,
        "sec-dns-bimi-record-lint": fn_check_dns_bimi,
        "sec-dns-dkim-key-lint": fn_check_dns_dkim,
    }


def _init_b1():
    def fn_check_dns_dmarc(tid, d, u):
        txt = d["dmarc_txt"]
        if type(txt) is not str or not txt.strip():
            return u.inv(tid, "bad_input")
        kv: dict[str, str] = {}
        order: list[str] = []
        for piece in txt.split(";"):
            st = piece.strip()
            if not st:
                continue
            eq = st.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_dmarc")
            tk = st[:eq].strip().lower()
            tv = st[eq + 1 :].strip()
            if not tk or not tv or tk in kv:
                return u.inv(tid, "bad_dmarc")
            kv[tk] = tv
            order.append(tk)
        if not order or order[0] != "v" or kv.get("v") != "DMARC1" or "p" not in kv:
            return u.inv(tid, "bad_dmarc")
        p_val = kv["p"].lower()
        sp_val = kv.get("sp", p_val).lower()
        if p_val not in ("none", "quarantine", "reject") or sp_val not in ("none", "quarantine", "reject"):
            return u.inv(tid, "bad_dmarc")
        dk_a = kv.get("adkim", "r").lower()
        sp_a = kv.get("aspf", "r").lower()
        if dk_a not in ("r", "s") or sp_a not in ("r", "s"):
            return u.inv(tid, "bad_dmarc")
        pct_n = 100 if "pct" not in kv else u.parse_uint(kv["pct"], 0, 100, 3)
        if pct_n is None:
            return u.inv(tid, "bad_dmarc")
        rua_ok = False
        if "rua" in kv:
            raw_uris = [z.strip() for z in kv["rua"].split(",")]
            if not raw_uris:
                return u.inv(tid, "bad_dmarc")
            for uri in raw_uris:
                if not uri.lower().startswith("mailto:") or "@" not in uri[7:] or " " in uri:
                    return u.inv(tid, "bad_dmarc")
            rua_ok = True
        flaws: list[str] = []
        for cond, code in (
            (not rua_ok, "no_rua"),
            (p_val == "none", "p_none"),
            (pct_n < 100, "pct_partial"),
            (dk_a != "s", "relaxed_dkim"),
            (sp_a != "s", "relaxed_spf"),
            (sp_val == "none", "sp_none"),
        ):
            if cond:
                flaws.append(code)
        enforced = p_val != "none" and sp_val != "none"
        return {
            "task_id": tid,
            "status": "valid",
            "policy": p_val,
            "sub_policy": sp_val,
            "pct": pct_n,
            "strict_align": (dk_a == "s") and (sp_a == "s"),
            "has_rua": rua_ok,
            "issues": flaws,
            "dmarc_pass": enforced and (pct_n == 100) and rua_ok,
        }

    def fn_check_dns_mx_srv(tid, d, u):
        zone = d["zone_recs"]
        if type(zone) is not str or not zone.strip():
            return u.inv(tid, "bad_input")
        recs = [row.strip() for row in zone.split("|") if row.strip()]
        if len(recs) < 1 or len(recs) > 30:
            return u.inv(tid, "bad_zone")
        cnames: set[str] = set()
        mxs: list[tuple[int, str]] = []
        srvs: list[tuple[int, str]] = []
        caas = 0
        for row in recs:
            cols = row.split()
            kind = cols[0].upper()
            if kind == "CNAME":
                if len(cols) != 3 or not u.valid_host(cols[1]) or not u.valid_host(cols[2]):
                    return u.inv(tid, "bad_zone")
                cnames.add(cols[1].rstrip(".").lower())
            elif kind == "MX":
                if len(cols) != 4 or not u.valid_host(cols[1]) or not u.valid_host(cols[3], True):
                    return u.inv(tid, "bad_zone")
                p_n = u.parse_uint(cols[2], 0, 65535, 5)
                if p_n is None:
                    return u.inv(tid, "bad_zone")
                mxs.append((p_n, cols[3]))
            elif kind == "SRV":
                if len(cols) != 6 or not u.valid_host(cols[1]) or not u.valid_host(cols[5], True):
                    return u.inv(tid, "bad_zone")
                n1 = u.parse_uint(cols[2], 0, 65535, 5)
                n2 = u.parse_uint(cols[3], 0, 65535, 5)
                n3 = u.parse_uint(cols[4], 0, 65535, 5)
                if any(v is None for v in (n1, n2, n3)):
                    return u.inv(tid, "bad_zone")
                srvs.append((n3, cols[5]))
            elif kind == "CAA":
                if len(cols) != 5 or not u.valid_host(cols[1]):
                    return u.inv(tid, "bad_zone")
                flg = u.parse_uint(cols[2], 0, 255, 3)
                if flg is None or cols[3].lower() not in ("issue", "issuewild", "iodef") or not cols[4]:
                    return u.inv(tid, "bad_zone")
                caas += 1
            else:
                return u.inv(tid, "bad_zone")
        cn_bad = 0
        pr_bad = 0
        pt_bad = 0
        for pr, tgt in mxs:
            if tgt == ".":
                if pr != 0:
                    pr_bad += 1
            elif tgt.rstrip(".").lower() in cnames:
                cn_bad += 1
        for pt, tgt in srvs:
            if tgt != ".":
                if pt == 0:
                    pt_bad += 1
                if tgt.rstrip(".").lower() in cnames:
                    cn_bad += 1
        tot_err = cn_bad + pt_bad + pr_bad
        n_rec = len(recs)
        good_n = n_rec - tot_err if n_rec > tot_err else 0
        return {
            "task_id": tid,
            "status": "valid",
            "record_count": n_rec,
            "caa_count": caas,
            "cname_target_hits": cn_bad,
            "bad_port_hits": pt_bad,
            "bad_prio_hits": pr_bad,
            "lint_errors": tot_err,
            "clean_bps": u.div_he(good_n * 10000, n_rec),
            "zone_clean": (tot_err == 0) and (caas >= 1),
        }

    def fn_check_dns_ptr(tid, d, u):
        f_raw, p_raw = d["fwd_recs"], d["ptr_recs"]
        if type(f_raw) is not str or type(p_raw) is not str or not f_raw.strip() or not p_raw.strip():
            return u.inv(tid, "bad_input")
        f_rows = [z.strip() for z in f_raw.split("|") if z.strip()]
        p_rows = [z.strip() for z in p_raw.split("|") if z.strip()]
        if not (1 <= len(f_rows) <= 30) or not (1 <= len(p_rows) <= 30):
            return u.inv(tid, "bad_record")
        host_ips: dict[str, set[str]] = {}
        ips_all: set[str] = set()
        for row in f_rows:
            cols = row.split()
            if len(cols) != 3 or not u.valid_host(cols[0]):
                return u.inv(tid, "bad_record")
            h_nm = cols[0].rstrip(".").lower()
            rr = cols[1].upper()
            if rr == "A":
                if u.v4_to_int(cols[2]) is None:
                    return u.inv(tid, "bad_record")
                norm_ip = cols[2]
            elif rr == "AAAA":
                norm_ip = u.norm_v6(cols[2])
                if norm_ip is None:
                    return u.inv(tid, "bad_record")
            else:
                return u.inv(tid, "bad_record")
            if h_nm not in host_ips:
                host_ips[h_nm] = set()
            host_ips[h_nm].add(norm_ip)
            ips_all.add(norm_ip)
        ip_ptrs: dict[str, list[str]] = {}
        for row in p_rows:
            cols = row.split()
            if len(cols) != 2 or not u.valid_host(cols[1]):
                return u.inv(tid, "bad_record")
            norm_ip = cols[0] if u.v4_to_int(cols[0]) is not None else u.norm_v6(cols[0])
            if norm_ip is None:
                return u.inv(tid, "bad_record")
            ip_ptrs.setdefault(norm_ip, []).append(cols[1].rstrip(".").lower())
        have_ptr = 0
        aligned = 0
        bad_ips: list[str] = []
        for ip_k in sorted(ips_all):
            ptrs = ip_ptrs.get(ip_k)
            if ptrs is None:
                continue
            have_ptr += 1
            matched = False
            for ph in ptrs:
                if ip_k in host_ips.get(ph, ()):
                    matched = True
                    break
            if matched:
                aligned += 1
            else:
                bad_ips.append(ip_k)
        total_ip = len(ips_all)
        return {
            "task_id": tid,
            "status": "valid",
            "ip_count": total_ip,
            "ptr_ok": have_ptr,
            "missing_ptr": total_ip - have_ptr,
            "fcr_ok": aligned,
            "fcrdns_bps": u.div_he(aligned * 10000, total_ip),
            "mismatched_ips": bad_ips,
            "all_aligned": aligned == total_ip,
        }

    def fn_check_dns_ttl(tid, d, u):
        ztxt = d["zone_recs"]
        ts_s = d["cutover_utc"]
        goal = u.int_in(d["target_ttl"], 30, 3600)
        if type(ztxt) is not str or type(ts_s) is not str or not ztxt.strip() or goal is None:
            return u.inv(tid, "bad_input")
        when = u.utc_stamp(ts_s)
        if when is None:
            return u.inv(tid, "bad_time")
        valid_rt = ("A", "AAAA", "CNAME", "MX", "TXT", "SRV")
        cnt = 0
        hi = 0
        chg = 0
        for seg in ztxt.split("|"):
            cols = seg.strip().split()
            if len(cols) != 4:
                return u.inv(tid, "bad_zone")
            sec = u.parse_uint(cols[1], 30, 604800, 6)
            if sec is None or cols[2].upper() not in valid_rt:
                return u.inv(tid, "bad_zone")
            cnt += 1
            if sec > hi:
                hi = sec
            if sec > goal:
                chg += 1
        if cnt == 0:
            return u.inv(tid, "bad_zone")
        wait_s = hi + hi
        back_s = goal * 2 if goal * 2 > 1800 else 1800
        try:
            t_low = (when - timedelta(seconds=wait_s)).strftime("%Y-%m-%dT%H:%MZ")
            t_res = (when + timedelta(seconds=back_s)).strftime("%Y-%m-%dT%H:%MZ")
        except OverflowError:
            return u.inv(tid, "bad_time")
        return {
            "task_id": tid,
            "status": "valid",
            "record_count": cnt,
            "max_ttl": hi,
            "lower_count": chg,
            "drain_sec": wait_s,
            "lower_at_utc": t_low,
            "restore_at_utc": t_res,
            "needs_lower": chg > 0,
        }

    def fn_check_dr_rpo(tid, d, u):
        lag_s = u.int_in(d["rep_lag"], 0, 86400)
        ttl_s = u.int_in(d["dns_ttl"], 10, 86400)
        stp_s = u.int_in(d["step_s"], 10, 86400)
        rto_s = u.int_in(d["sla_rto"], 30, 86400)
        if any(v is None for v in (lag_s, ttl_s, stp_s, rto_s)):
            return u.inv(tid, "bad_input")
        rto = ttl_s + stp_s
        rem = rto_s - rto
        return {
            "task_id": tid,
            "status": "valid",
            "est_rpo_sec": lag_s,
            "est_rto_sec": rto,
            "rto_headroom_sec": rem,
            "sla_proved": (rem >= 0) and (lag_s <= 60),
        }

    return {
        "sec-dns-dmarc-policy-lint": fn_check_dns_dmarc,
        "sec-dns-mx-srv-caa-lint": fn_check_dns_mx_srv,
        "sec-dns-reverse-ptr-align": fn_check_dns_ptr,
        "sec-dns-ttl-cutover-plan": fn_check_dns_ttl,
        "sec-dr-multi-region-rpo": fn_check_dr_rpo,
    }


def _init_b2():
    def fn_check_eks_ips(tid, d, u):
        nod_n = u.int_in(d["nodes"], 1, 5000)
        ppn_n = u.int_in(d["pods_node"], 1, 250)
        ips_n = u.int_in(d["free_ips"], 1, 1000000)
        if any(v is None for v in (nod_n, ppn_n, ips_n)):
            return u.inv(tid, "bad_input")
        need = nod_n * (ppn_n + 1)
        rem = ips_n - need
        ubps = u.div_he(need * 10000, ips_n)
        return {
            "task_id": tid,
            "status": "valid",
            "required_ips": need,
            "ip_headroom": rem,
            "subnet_util_bps": ubps,
            "exhaust_risk": ubps > 8000,
        }

    def fn_check_traefik_rt(tid, d, u):
        txt = d["yaml_cfg"]
        if type(txt) is not str or not txt.strip():
            return u.inv(tid, "bad_input")
        grp = ""
        act = ""
        rlist: dict[str, list[Any]] = {}
        mw_set: set[str] = set()
        sv_set: set[str] = set()
        for line in txt.split("|"):
            if not line.strip():
                continue
            sp = 0
            while sp < len(line) and line[sp] == " ":
                sp += 1
            rest = line[sp:]
            pos = rest.find(":")
            if pos <= 0:
                return u.inv(tid, "bad_yaml")
            k = rest[:pos].strip()
            v = rest[pos + 1 :].strip()
            if not k:
                return u.inv(tid, "bad_yaml")
            if sp == 0:
                if k not in ("routers", "middlewares", "services") or v != "":
                    return u.inv(tid, "bad_yaml")
                grp = k
                act = ""
            elif sp == 2:
                if grp == "routers":
                    rlist[k] = ["", [], ""]
                    act = k
                elif grp == "middlewares":
                    mw_set.add(k)
                elif grp == "services":
                    sv_set.add(k)
                else:
                    return u.inv(tid, "bad_yaml")
            elif sp == 4 and grp == "routers" and act != "":
                if k == "rule":
                    rlist[act][0] = v
                elif k == "mw":
                    rlist[act][1] = [z.strip() for z in v.split(",") if z.strip()]
                elif k == "svc":
                    rlist[act][2] = v
                else:
                    return u.inv(tid, "bad_yaml")
            else:
                return u.inv(tid, "bad_yaml")
        if not rlist:
            return u.inv(tid, "bad_yaml")
        br = 0
        dr = 0
        ok_n = 0
        for rule, mwl, svc in rlist.values():
            has_m = ("Host(" in rule) or ("Path(" in rule) or ("PathPrefix(" in rule) or ("Headers(" in rule)
            bad_rl = (not has_m) or (rule.count("(") != rule.count(")"))
            miss_r = sum(1 for m in mwl if m not in mw_set) + (0 if (svc and svc in sv_set) else 1)
            if bad_rl:
                br += 1
            dr += miss_r
            if (not bad_rl) and (miss_r == 0):
                ok_n += 1
        tot = len(rlist)
        return {
            "task_id": tid,
            "status": "valid",
            "router_count": tot,
            "bad_rules": br,
            "dangling_refs": dr,
            "clean_bps": u.div_he(ok_n * 10000, tot),
            "routes_clean": (br == 0) and (dr == 0),
        }

    def fn_check_varnish_ttl(tid, d, u):
        vcl = d["vcl_cfg"]
        if type(vcl) is not str or not vcl.strip():
            return u.inv(tid, "bad_input")
        rows = [z.strip() for z in vcl.split("|") if z.strip()]
        if len(rows) < 1 or len(rows) > 40:
            return u.inv(tid, "bad_vcl")
        mult = {"s": 1, "m": 60, "h": 3600, "d": 86400}
        ttl_v: int | None = None
        grc_v = 0
        strip_ck = False
        byp_n = 0
        braces = 0
        for row in rows:
            stmt = row.rstrip(";").strip()
            s_low = stmt.lower()
            if stmt in ("{", "sub vcl_backend_response {", "sub vcl_recv {"):
                braces += 1
            elif stmt == "}":
                braces -= 1
                if braces < 0:
                    return u.inv(tid, "bad_vcl")
            elif stmt in ("sub vcl_backend_response", "sub vcl_recv"):
                continue
            elif s_low == "unset beresp.http.set-cookie":
                strip_ck = True
            elif s_low in ("return(pass)", "return(hit_for_pass)", "set beresp.uncacheable = true"):
                byp_n += 1
            elif s_low.startswith("set beresp."):
                eq = stmt.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_vcl")
                target = stmt[:eq].strip().lower()
                dur = stmt[eq + 1 :].strip().lower()
                if target not in ("set beresp.ttl", "set beresp.grace", "set beresp.keep"):
                    return u.inv(tid, "bad_vcl")
                if len(dur) < 2 or dur[-1] not in mult:
                    return u.inv(tid, "bad_vcl")
                qty = u.parse_uint(dur[:-1], 0, 604800, 6)
                if qty is None:
                    return u.inv(tid, "bad_vcl")
                secs = qty * mult[dur[-1]]
                if secs > 604800:
                    return u.inv(tid, "bad_vcl")
                if target == "set beresp.ttl":
                    ttl_v = secs
                elif target == "set beresp.grace":
                    grc_v = secs
            else:
                return u.inv(tid, "bad_vcl")
        if braces != 0 or ttl_v is None:
            return u.inv(tid, "bad_vcl")
        warns = [
            code
            for cond, code in (
                (byp_n > 0, "bypass_present"),
                (grc_v < 300, "low_grace"),
                (ttl_v < 60, "low_ttl"),
                (not strip_ck, "set_cookie_exposed"),
            )
            if cond
        ]
        tot_s = ttl_v + grc_v
        return {
            "task_id": tid,
            "status": "valid",
            "ttl_sec": ttl_v,
            "grace_sec": grc_v,
            "max_serve_sec": tot_s,
            "grace_bps": u.div_he(grc_v * 10000, tot_s) if tot_s > 0 else 0,
            "strips_set_cookie": strip_ck,
            "bypass_rules": byp_n,
            "issues": warns,
            "vcl_healthy": len(warns) == 0,
        }

    def fn_check_vpc_cidr(tid, d, u):
        inv = d["cidrs"]
        if type(inv) is not list or len(inv) < 2 or len(inv) > 16:
            return u.inv(tid, "bad_input")
        nets: list[tuple[str, int, int]] = []
        names: set[str] = set()
        for entry in inv:
            if type(entry) is not dict or set(entry) != {"name", "cidr"}:
                return u.inv(tid, "bad_cidr")
            n_raw, c_raw = entry["name"], entry["cidr"]
            if type(n_raw) is not str or type(c_raw) is not str:
                return u.inv(tid, "bad_cidr")
            n0 = n_raw.strip()
            if not (1 <= len(n0) <= 40) or n0 in names or any(ch not in _ASCII_HOST for ch in n0):
                return u.inv(tid, "bad_cidr")
            rng = u.cidr_bounds(c_raw.strip(), 0, 32)
            if rng is None:
                return u.inv(tid, "bad_cidr")
            names.add(n0)
            nets.append((n0, rng[0], rng[1]))
        hits: list[str] = []
        cnt = len(nets)
        for i in range(cnt):
            na, la, ha = nets[i]
            for j in range(i + 1, cnt):
                nb, lb, hb = nets[j]
                if not (ha < lb or hb < la):
                    pair = f"{na}<->{nb}" if na <= nb else f"{nb}<->{na}"
                    hits.append(pair)
        hits.sort()
        tot_p = (cnt * (cnt - 1)) >> 1
        ov_n = len(hits)
        return {
            "task_id": tid,
            "status": "valid",
            "vpc_count": cnt,
            "total_pairs": tot_p,
            "overlap_count": ov_n,
            "overlap_pairs": hits,
            "clean_bps": u.div_he((tot_p - ov_n) * 10000, tot_p),
            "peering_safe": ov_n == 0,
        }

    def fn_check_ipsec_ike(tid, d, u):
        txt = d["swanctl_cfg"]
        if type(txt) is not str or not txt.strip():
            return u.inv(tid, "bad_input")
        bad_algs = frozenset(("des", "3des", "rc4", "null", "md5", "sha1", "modp768", "modp1024", "modp1536"))
        good_dh = frozenset(("modp2048", "modp3072", "modp4096", "ecp256", "ecp384", "ecp521", "x25519", "curve25519"))
        has_root = False
        active = ""
        tunnels: dict[str, list[Any]] = {}
        for line in txt.split("|"):
            if not line.strip():
                continue
            sp = 0
            while sp < len(line) and line[sp] == " ":
                sp += 1
            body = line[sp:]
            col = body.find(":")
            if col <= 0:
                return u.inv(tid, "bad_conf")
            k = body[:col].strip()
            v = body[col + 1 :].strip()
            if not k:
                return u.inv(tid, "bad_conf")
            if sp == 0:
                if k != "connections" or v != "":
                    return u.inv(tid, "bad_conf")
                has_root = True
                active = ""
            elif sp == 2 and has_root:
                if v != "" or k in tunnels:
                    return u.inv(tid, "bad_conf")
                tunnels[k] = [None, None, None]
                active = k
            elif sp == 4 and active != "":
                if k == "version":
                    vn = u.parse_uint(v, 1, 2, 1)
                    if vn is None:
                        return u.inv(tid, "bad_conf")
                    tunnels[active][0] = vn
                elif k == "proposals":
                    ps = [z.strip().lower() for z in v.split(",") if z.strip()]
                    if not ps:
                        return u.inv(tid, "bad_conf")
                    tunnels[active][1] = ps
                elif k == "esp_proposals":
                    es = [z.strip().lower() for z in v.split(",") if z.strip()]
                    if not es:
                        return u.inv(tid, "bad_conf")
                    tunnels[active][2] = es
                else:
                    return u.inv(tid, "bad_conf")
            else:
                return u.inv(tid, "bad_conf")
        if len(tunnels) < 1 or len(tunnels) > 15:
            return u.inv(tid, "bad_conf")
        v_bad = 0
        a_bad = 0
        p_bad = 0
        pass_n = 0
        for ver, ike_p, esp_p in tunnels.values():
            if ver is None or ike_p is None or esp_p is None:
                return u.inv(tid, "bad_conf")
            f_ver = ver != 2
            f_alg = False
            for suite in ike_p + esp_p:
                for tok in suite.split("-"):
                    if tok in bad_algs:
                        f_alg = True
            f_pfs = False
            for suite in esp_p:
                if not any(tok in good_dh for tok in suite.split("-")):
                    f_pfs = True
            if f_ver:
                v_bad += 1
            if f_alg:
                a_bad += 1
            if f_pfs:
                p_bad += 1
            if not (f_ver or f_alg or f_pfs):
                pass_n += 1
        n_tun = len(tunnels)
        tot_iss = v_bad + a_bad + p_bad
        return {
            "task_id": tid,
            "status": "valid",
            "conn_count": n_tun,
            "non_ikev2_count": v_bad,
            "weak_alg_count": a_bad,
            "no_pfs_count": p_bad,
            "crypto_issues": tot_iss,
            "strong_bps": u.div_he(pass_n * 10000, n_tun),
            "ikev2_pass": tot_iss == 0,
        }

    return {
        "sec-eks-pod-subnet-exhaust": fn_check_eks_ips,
        "sec-traefik-dynamic-routes": fn_check_traefik_rt,
        "sec-varnish-vcl-ttl-lint": fn_check_varnish_ttl,
        "sec-vpc-peering-cidr-overlap": fn_check_vpc_cidr,
        "sec-vpn-ipsec-ikev2-lint": fn_check_ipsec_ike,
    }


def _init_b3():
    def fn_check_slo_budget(tid, d, u):
        tot_m = u.int_in(d["win_min"], 1440, 525600)
        tar_p = u.int_in(d["slo_ppm"], 900000, 999999)
        dwn_m = u.int_in(d["out_min"], 0, 525600)
        if any(v is None for v in (tot_m, tar_p, dwn_m)) or dwn_m > tot_m:
            return u.inv(tid, "bad_input")
        bud = u.div_he(tot_m * (1000000 - tar_p), 1000000)
        bbps = u.div_he(dwn_m * 10000, bud) if bud > 0 else 10000
        left = bud - dwn_m
        return {
            "task_id": tid,
            "status": "valid",
            "budget_mins": bud,
            "remaining_mins": left,
            "burn_bps": bbps,
            "budget_ok": left >= 0,
        }

    def fn_check_ts_acl(tid, d, u):
        rows = d["matrix"]
        if type(rows) is not list or len(rows) < 1 or len(rows) > 20:
            return u.inv(tid, "bad_input")

        def valid_end(val: str, cidr_ok: bool) -> bool:
            if val == "*":
                return True
            if cidr_ok and u.cidr_bounds(val, 0, 32) is not None:
                return True
            colon = val.find(":")
            if colon <= 0:
                return False
            kind, tail = val[:colon], val[colon + 1 :]
            if kind not in ("group", "tag", "autogroup") or not (1 <= len(tail) <= 40):
                return False
            return all(ch in _ASCII_HOST for ch in tail)

        entries: list[dict[str, Any]] = []
        w_cnt = 0
        t_cnt = 0
        for item in rows:
            if type(item) is not dict or set(item) != {"src", "dst", "ports"}:
                return u.inv(tid, "bad_rule")
            if any(type(item[k]) is not str or not item[k].strip() for k in ("src", "dst", "ports")):
                return u.inv(tid, "bad_rule")
            s0 = item["src"].strip()
            d0 = item["dst"].strip()
            p0 = item["ports"].strip()
            if not valid_end(s0, False) or not valid_end(d0, True):
                return u.inv(tid, "bad_rule")
            ps = [z.strip() for z in p0.split(",") if z.strip()]
            if len(ps) < 1 or len(ps) > 8:
                return u.inv(tid, "bad_rule")
            has_w_port = False
            for tok in ps:
                if tok == "*":
                    has_w_port = True
                elif "-" in tok:
                    dash = tok.find("-")
                    if tok.find("-", dash + 1) != -1:
                        return u.inv(tid, "bad_rule")
                    lo_p = u.parse_uint(tok[:dash], 1, 65535, 5)
                    hi_p = u.parse_uint(tok[dash + 1 :], 1, 65535, 5)
                    if lo_p is None or hi_p is None or lo_p > hi_p:
                        return u.inv(tid, "bad_rule")
                elif u.parse_uint(tok, 1, 65535, 5) is None:
                    return u.inv(tid, "bad_rule")
            if s0 == "*" or d0 == "*" or has_w_port:
                w_cnt += 1
            if s0.startswith("tag:") or d0.startswith("tag:"):
                t_cnt += 1
            entries.append({"action": "accept", "dst": [d0 + ":" + tok for tok in ps], "src": [s0]})
        tot = len(entries)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": tot,
            "wildcard_rules": w_cnt,
            "tagged_rules": t_cnt,
            "least_priv_ok": (w_cnt == 0) and (t_cnt == tot),
            "hujson_acl": json.dumps({"acls": entries}, separators=(",", ":"), sort_keys=True),
        }

    def fn_check_tf_risk(tid, d, u):
        rows = d["changes"]
        if type(rows) is not list or len(rows) < 1 or len(rows) > 25:
            return u.inv(tid, "bad_input")
        ok_acts = ("create", "update", "delete", "delete,create", "create,delete", "no-op", "read")
        state_t = ("db", "rds", "sql", "volume", "ebs", "s3", "bucket", "storage", "disk", "state")
        a_n = 0
        d_n = 0
        r_n = 0
        s_n = 0
        for item in rows:
            if type(item) is not dict or set(item) != {"addr", "rtype", "actions"}:
                return u.inv(tid, "bad_plan")
            if any(type(item[k]) is not str or not item[k].strip() for k in ("addr", "rtype", "actions")):
                return u.inv(tid, "bad_plan")
            act = item["actions"].strip().lower()
            if act not in ok_acts:
                return u.inv(tid, "bad_plan")
            rty = item["rtype"].strip().lower()
            sf = False
            for kw in state_t:
                if kw in rty:
                    sf = True
                    break
            if act == "create":
                a_n += 1
            elif act == "delete":
                d_n += 1
                if sf:
                    s_n += 1
            elif act in ("delete,create", "create,delete"):
                r_n += 1
                if sf:
                    s_n += 1
        sc = (3 * d_n) + (4 * r_n) + (10 * s_n)
        return {
            "task_id": tid,
            "status": "valid",
            "total_changes": len(rows),
            "adds": a_n,
            "destroys": d_n,
            "replaces": r_n,
            "stateful_hits": s_n,
            "risk_score": sc,
            "auto_apply_safe": (d_n == 0) and (r_n == 0),
        }

    def fn_check_wg_mesh(tid, d, u):
        nodes = d["peers"]
        mtu_b = u.int_in(d["mtu"], 1280, 1500)
        if type(nodes) is not list or len(nodes) < 2 or len(nodes) > 12 or mtu_b is None:
            return u.inv(tid, "bad_input")
        names: set[str] = set()
        ips: dict[str, int] = {}
        pubs: dict[str, int] = {}
        clean_nodes: list[dict[str, Any]] = []
        for nd in nodes:
            if type(nd) is not dict or set(nd) != {"name", "pub", "ip", "ep"}:
                return u.inv(tid, "bad_peer")
            if any(type(nd[k]) is not str or not nd[k].strip() for k in ("name", "pub", "ip", "ep")):
                return u.inv(tid, "bad_peer")
            n0 = nd["name"].strip()
            if not (1 <= len(n0) <= 40) or ".." in n0 or not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._-" for c in n0):
                return u.inv(tid, "bad_peer")
            k0 = nd["pub"].strip()
            i0 = nd["ip"].strip()
            e0 = nd["ep"].strip()
            if n0 in names or len(k0) < 8 or k0.upper().startswith("PRIV") or not u.is_ascii_b64(k0):
                return u.inv(tid, "bad_peer")
            if u.v4_to_int(i0) is None:
                return u.inv(tid, "bad_peer")
            cpos = e0.rfind(":")
            if cpos <= 0:
                return u.inv(tid, "bad_peer")
            host_s = e0[:cpos]
            p_val = u.parse_uint(e0[cpos + 1 :], 1, 65535, 5)
            if p_val is None or any(ord(ch) <= 32 or ord(ch) >= 127 for ch in host_s):
                return u.inv(tid, "bad_peer")
            names.add(n0)
            ips[i0] = ips.get(i0, 0) + 1
            pubs[k0] = pubs.get(k0, 0) + 1
            clean_nodes.append({"name": n0, "pub": k0, "ip": i0, "ep": e0, "port": p_val})
        cnt = len(clean_nodes)
        dip = sum(c - 1 for c in ips.values() if c > 1)
        dpk = sum(c - 1 for c in pubs.values() if c > 1)
        no_col = (dip == 0) and (dpk == 0)
        m_ok = mtu_b <= 1420
        conf_out: list[str] = []
        if no_col:
            for me in clean_nodes:
                buf = [
                    f"# {me['name']}.conf",
                    "[Interface]",
                    f"Address = {me['ip']}/32",
                    f"MTU = {mtu_b}",
                    f"ListenPort = {me['port']}",
                ]
                for other in clean_nodes:
                    if other["name"] != me["name"]:
                        buf.append("[Peer]")
                        buf.append(f"# {other['name']}")
                        buf.append(f"PublicKey = {other['pub']}")
                        buf.append(f"Endpoint = {other['ep']}")
                        buf.append(f"AllowedIPs = {other['ip']}/32")
                conf_out.append("\n".join(buf))
        return {
            "task_id": tid,
            "status": "valid",
            "peer_count": cnt,
            "mesh_links": (cnt * (cnt - 1)) >> 1,
            "stanza_count": cnt * cnt,
            "dup_ips": dip,
            "collision_free": no_col,
            "mtu_safe": m_ok,
            "mesh_ready": no_col and m_ok,
            "configs": conf_out,
        }

    def fn_check_swift_objc(tid, d, u):
        src = d["swift_decls"]
        refs = d["objc_refs"]
        if type(src) is not str or not src.strip() or type(refs) is not list or len(refs) > 30:
            return u.inv(tid, "bad_input")
        ref_set: set[str] = set()
        for sym in refs:
            if not u.valid_ident(sym):
                return u.inv(tid, "bad_decl")
            ref_set.add(sym)
        rows = [z.strip() for z in src.split("|") if z.strip()]
        if len(rows) < 1 or len(rows) > 30:
            return u.inv(tid, "bad_decl")
        ok_kinds = ("class", "func", "var", "protocol", "enum")
        declared: set[str] = set()
        bridged: set[str] = set()
        members_n = 0
        for row in rows:
            parts = row.split()
            if len(parts) < 2 or len(parts) > 4:
                return u.inv(tid, "bad_decl")
            mods = parts[:-2]
            knd, sym_n = parts[-2], parts[-1]
            if knd not in ok_kinds or not u.valid_ident(sym_n) or sym_n in declared:
                return u.inv(tid, "bad_decl")
            seen_m: set[str] = set()
            for mod in mods:
                if mod not in ("@objc", "@objcMembers") or mod in seen_m:
                    return u.inv(tid, "bad_decl")
                seen_m.add(mod)
            if "@objcMembers" in seen_m and knd != "class":
                return u.inv(tid, "bad_decl")
            declared.add(sym_n)
            if "@objcMembers" in seen_m:
                members_n += 1
            if seen_m:
                bridged.add(sym_n)
        unused = sorted(bridged - ref_set)
        dangling = sorted(ref_set - bridged)
        exp_c = len(bridged)
        used_c = exp_c - len(unused)
        return {
            "task_id": tid,
            "status": "valid",
            "decl_count": len(rows),
            "exposed_count": exp_c,
            "live_symbols": used_c,
            "dead_symbols": unused,
            "unresolved_refs": dangling,
            "objc_members_count": members_n,
            "dead_bps": u.div_he(len(unused) * 10000, exp_c) if exp_c > 0 else 0,
            "bridge_clean": (len(unused) == 0) and (len(dangling) == 0) and (members_n == 0),
        }

    return {
        "slo-error-budget-calc": fn_check_slo_budget,
        "tailscale-acl-policy-gen": fn_check_ts_acl,
        "terraform-plan-risk-card": fn_check_tf_risk,
        "wireguard-mesh-config": fn_check_wg_mesh,
        "sw-swift-objc-bridge-audit": fn_check_swift_objc,
    }


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}



TITLE_TO_TASK: dict[str, str] = {
  "DHCP subnet scope + static reservations to conflict & count map": "sec-dhcp-scope-pool-audit",
  "Domain BIMI TXT record & SVG metadata to SVG-Tiny-PS lint": "sec-dns-bimi-record-lint",
  "Domain DKIM TXT record to key-type, bit-length & flag audit": "sec-dns-dkim-key-lint",
  "Domain _dmarc TXT record to RFC 7489 alignment & pct audit": "sec-dns-dmarc-policy-lint",
  "Zone MX, SRV & CAA records to priority, port & CNAME-target lint": "sec-dns-mx-srv-caa-lint",
  "Forward A/AAAA records + PTR zone to FCrDNS alignment audit": "sec-dns-reverse-ptr-align",
  "DNS zone + migration timestamp to phased TTL lowering schedule": "sec-dns-ttl-cutover-plan",
  "Replication lag, DNS TTL & failover steps to RPO/RTO SLA proof": "sec-dr-multi-region-rpo",
  "AWS EKS VPC CNI ENI limits + subnet free IPs to exhaustion risk": "sec-eks-pod-subnet-exhaust",
  "Traefik HTTP routers & middlewares YAML to rule & ref audit": "sec-traefik-dynamic-routes",
  "Varnish VCL config to TTL, grace & Set-Cookie bypass audit": "sec-varnish-vcl-ttl-lint",
  "Multi-VPC & on-prem CIDR inventory to pairwise overlap matrix": "sec-vpc-peering-cidr-overlap",
  "IPsec/StrongSwan swanctl config to IKEv2 crypto suite audit": "sec-vpn-ipsec-ikev2-lint",
  "Availability SLO target (99.9%/99.95%) + outage mins to burn-rate JSON": "slo-error-budget-calc",
  "Swift @objc/bridging-header symbols to dead-interop & @objcMembers audit": "sw-swift-objc-bridge-audit",
  "Group/tag access matrix to valid Tailscale HuJSON ACL policy": "tailscale-acl-policy-gen",
  "terraform show -json plan to destroy/replace/stateful risk card": "terraform-plan-risk-card",
  "Peer inventory (public keys only) to collision-free WireGuard .conf set": "wireguard-mesh-config",
  "Protocol-triage question to valid Wireshark display filter": "wireshark-display-filter",
  "YAML input/output examples to verified yq filter expression": "yq-yaml-query-synth"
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
