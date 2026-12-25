#!/usr/bin/env python3
"""Deterministic renderer for wireshark-display-filter."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys
from typing import Any

_B64_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=")
_HEX_CHARS = frozenset("0123456789abcdefABCDEF")
_ID_HEAD = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_")
_ID_BODY = _ID_HEAD | frozenset("0123456789")
_HOST_CHARS = _ID_BODY | frozenset(".-")
_TS_NAME_CHARS = _ID_BODY | frozenset(".-")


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


def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)


def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _uint_str(s: str, lo: int, hi: int, max_len: int = 10) -> int | None:
    if type(s) is not str or not s or len(s) > max_len or not _digits(s):
        return None
    if len(s) > 1 and s[0] == "0":
        return None
    val = int(s)
    return val if lo <= val <= hi else None


def _b64_ok(s: str) -> bool:
    return all(c in _B64_CHARS for c in s)


def _parse_ipv4(s: str) -> int | None:
    if type(s) is not str:
        return None
    parts = s.split(".")
    if len(parts) != 4:
        return None
    val = 0
    for p in parts:
        o = _uint_str(p, 0, 255, 3)
        if o is None:
            return None
        val = (val << 8) | o
    return val


def _parse_cidr(s: str, min_p: int = 0, max_p: int = 32) -> tuple[int, int, int] | None:
    if type(s) is not str or s.count("/") != 1:
        return None
    ip_s, p_s = s.split("/", 1)
    ip_v = _parse_ipv4(ip_s)
    pref = _uint_str(p_s, min_p, max_p, 2)
    if ip_v is None or pref is None:
        return None
    mask = ((0xFFFFFFFF << (32 - pref)) & 0xFFFFFFFF) if pref > 0 else 0
    if (ip_v & mask) != ip_v:
        return None
    return ip_v, ip_v | (mask ^ 0xFFFFFFFF), pref


def _parse_ipv6(s: str) -> str | None:
    if type(s) is not str or not (2 <= len(s) <= 39) or ":" not in s or ":::" in s:
        return None
    if not all(c in _HEX_CHARS or c == ":" for c in s):
        return None
    if s.count("::") > 1:
        return None
    if "::" in s:
        left_s, right_s = s.split("::", 1)
        left = left_s.split(":") if left_s else []
        right = right_s.split(":") if right_s else []
        if len(left) + len(right) > 7:
            return None
        groups = left + right
    else:
        groups = s.split(":")
        if len(groups) != 8:
            return None
    if any(not (1 <= len(g) <= 4) for g in groups):
        return None
    return s.lower()


def _is_hostname(s: str, allow_root: bool = False) -> bool:
    if type(s) is not str or not s or len(s) > 120:
        return False
    if s == ".":
        return allow_root
    body = s[:-1] if s.endswith(".") else s
    if not body or not all(c in _HOST_CHARS for c in body):
        return False
    labels = body.split(".")
    return all(1 <= len(lb) <= 63 and lb[0] != "-" and lb[-1] != "-" for lb in labels)


def _is_ident(s: str) -> bool:
    return (
        type(s) is str
        and 1 <= len(s) <= 80
        and s[0] in _ID_HEAD
        and all(c in _ID_BODY for c in s)
    )


def _parse_mac(s: str) -> str | None:
    if type(s) is not str or len(s) != 17:
        return None
    parts = s.split(":")
    if len(parts) != 6 or any(len(p) != 2 or not all(c in _HEX_CHARS for c in p) for p in parts):
        return None
    return s.lower()


def _parse_utc_min(s: str) -> datetime | None:
    if type(s) is not str or len(s) != 17:
        return None
    if s[4] != "-" or s[7] != "-" or s[10] != "T" or s[13] != ":" or s[16] != "Z":
        return None
    ys, ms, ds, hs, mns = s[0:4], s[5:7], s[8:10], s[11:13], s[14:16]
    if not (_digits(ys) and _digits(ms) and _digits(ds) and _digits(hs) and _digits(mns)):
        return None
    y, m, d, hh, mm = int(ys), int(ms), int(ds), int(hs), int(mns)
    if not (1900 <= y <= 2100 and 0 <= hh <= 23 and 0 <= mm <= 59):
        return None
    try:
        return datetime(y, m, d, hh, mm)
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
    uint_str = staticmethod(_uint_str)
    b64_ok = staticmethod(_b64_ok)
    parse_ipv4 = staticmethod(_parse_ipv4)
    parse_cidr = staticmethod(_parse_cidr)
    parse_ipv6 = staticmethod(_parse_ipv6)
    is_hostname = staticmethod(_is_hostname)
    is_ident = staticmethod(_is_ident)
    parse_mac = staticmethod(_parse_mac)
    parse_utc_min = staticmethod(_parse_utc_min)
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
    if not set(payload.keys()).issubset(ALLOWED_FIELDS[tid]):
        return _H.inv(tid, "bad_shape")
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_wshark_flt(tid, d, u):
        raw = d["triage"]
        if type(raw) is not str or not raw.strip():
            return u.inv(tid, "bad_input")
        allowed_k = {"proto", "src", "dst", "host", "port", "not_port", "method", "status", "dns_q", "sni", "retrans", "rst"}
        protos = {"tcp", "udp", "http", "dns", "tls", "icmp", "arp"}
        methods = {"GET", "POST", "PUT", "DELETE", "HEAD", "PATCH"}
        kv: dict[str, str] = {}
        segs = [s.strip() for s in raw.split("|") if s.strip()]
        if not segs or len(segs) > 12:
            return u.inv(tid, "bad_triage")
        for seg in segs:
            if "=" not in seg:
                return u.inv(tid, "bad_triage")
            k, v = seg.split("=", 1)
            k = k.strip().lower()
            v = v.strip()
            if k not in allowed_k or not v or k in kv:
                return u.inv(tid, "bad_triage")
            kv[k] = v
        proto = kv.get("proto", "").lower()
        if proto not in protos:
            return u.inv(tid, "bad_triage")
        transport = "udp" if proto in ("udp", "dns") else "tcp"
        terms = [proto]
        for fk, wfield in (("src", "ip.src"), ("dst", "ip.dst"), ("host", "ip.addr")):
            if fk in kv:
                if u.parse_ipv4(kv[fk]) is None:
                    return u.inv(tid, "bad_triage")
                terms.append(f"{wfield} == {kv[fk]}")
        if "port" in kv:
            if proto in ("icmp", "arp"):
                return u.inv(tid, "bad_triage")
            pt = u.uint_str(kv["port"], 1, 65535, 5)
            if pt is None:
                return u.inv(tid, "bad_triage")
            terms.append(f"{transport}.port == {pt}")
        has_neg = False
        if "not_port" in kv:
            if proto in ("icmp", "arp"):
                return u.inv(tid, "bad_triage")
            npt = u.uint_str(kv["not_port"], 1, 65535, 5)
            if npt is None:
                return u.inv(tid, "bad_triage")
            terms.append(f"!({transport}.port == {npt})")
            has_neg = True
        if "method" in kv:
            m_up = kv["method"].upper()
            if proto != "http" or m_up not in methods:
                return u.inv(tid, "bad_triage")
            terms.append(f'http.request.method == "{m_up}"')
        if "status" in kv:
            sc = u.uint_str(kv["status"], 100, 599, 3)
            if proto != "http" or sc is None:
                return u.inv(tid, "bad_triage")
            terms.append(f"http.response.code == {sc}")
        if "dns_q" in kv:
            if proto != "dns" or not u.is_hostname(kv["dns_q"]):
                return u.inv(tid, "bad_triage")
            terms.append(f'dns.qry.name == "{kv["dns_q"].lower()}"')
        if "sni" in kv:
            if proto != "tls" or not u.is_hostname(kv["sni"]):
                return u.inv(tid, "bad_triage")
            terms.append(f'tls.handshake.extensions_server_name == "{kv["sni"].lower()}"')
        has_tcp_an = False
        if "retrans" in kv:
            rv = kv["retrans"].lower()
            if proto not in ("tcp", "http", "tls") or rv not in ("true", "false"):
                return u.inv(tid, "bad_triage")
            if rv == "true":
                terms.append("tcp.analysis.retransmission")
                has_tcp_an = True
        if "rst" in kv:
            rv = kv["rst"].lower()
            if proto not in ("tcp", "http", "tls") or rv not in ("true", "false"):
                return u.inv(tid, "bad_triage")
            if rv == "true":
                terms.append("tcp.flags.reset == 1")
                has_tcp_an = True
        return {
            "task_id": tid,
            "status": "valid",
            "protocol": proto,
            "term_count": len(terms),
            "has_negation": has_neg,
            "has_tcp_analysis": has_tcp_an,
            "display_filter": " && ".join(terms),
        }

    def fn_render_yq_synth(tid, d, u):
        yin = d["yaml_in"]
        tval = d["target_val"]
        if type(yin) is not str or type(tval) is not str or not yin.strip() or not tval.strip():
            return u.inv(tid, "bad_input")
        tgt = tval.strip()
        stack = []
        leaves = []
        for raw in yin.split("|"):
            if not raw.strip():
                continue
            ind = len(raw) - len(raw.lstrip(" "))
            body = raw[ind:]
            if ":" not in body:
                return u.inv(tid, "bad_yaml")
            k, v = body.split(":", 1)
            k = k.strip()
            v = v.strip()
            if not k or " " in k:
                return u.inv(tid, "bad_yaml")
            while stack and stack[-1][0] >= ind:
                stack.pop()
            if not v:
                stack.append((ind, k))
            else:
                path = "." + ".".join([p[1] for p in stack] + [k])
                leaves.append((path, v))
        if not leaves:
            return u.inv(tid, "bad_yaml")
        hits = [p for p, v in leaves if v == tgt]
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": len(leaves),
            "match_count": len(hits),
            "yq_expr": hits[0] if hits else "",
            "unique_match": len(hits) == 1,
        }

    def fn_render_dhcp_pool(tid, d, u):
        sub_s, ps_s, pe_s, res_list = d["subnet"], d["pool_start"], d["pool_end"], d["reservations"]
        if not all(type(x) is str and x.strip() for x in (sub_s, ps_s, pe_s)) or type(res_list) is not list or len(res_list) > 32:
            return u.inv(tid, "bad_input")
        cidr = u.parse_cidr(sub_s.strip(), 16, 30)
        p_start = u.parse_ipv4(ps_s.strip())
        p_end = u.parse_ipv4(pe_s.strip())
        if cidr is None or p_start is None or p_end is None:
            return u.inv(tid, "bad_scope")
        net_i, bcast_i, pref = cidr
        first_u, last_u = net_i + 1, bcast_i - 1
        if not (first_u <= p_start <= p_end <= last_u):
            return u.inv(tid, "bad_scope")
        usable = (1 << (32 - pref)) - 2
        pool_sz = p_end - p_start + 1
        out_sub = 0
        in_pool = 0
        ip_cnt: dict[int, int] = {}
        mac_cnt: dict[str, int] = {}
        for item in res_list:
            if type(item) is not dict or set(item.keys()) != {"mac", "ip"}:
                return u.inv(tid, "bad_res")
            if type(item["mac"]) is not str or type(item["ip"]) is not str:
                return u.inv(tid, "bad_res")
            mc = u.parse_mac(item["mac"].strip())
            ri = u.parse_ipv4(item["ip"].strip())
            if mc is None or ri is None:
                return u.inv(tid, "bad_res")
            if not (first_u <= ri <= last_u):
                out_sub += 1
            elif p_start <= ri <= p_end:
                in_pool += 1
            ip_cnt[ri] = ip_cnt.get(ri, 0) + 1
            mac_cnt[mc] = mac_cnt.get(mc, 0) + 1
        dup_ip = sum(v - 1 for v in ip_cnt.values() if v > 1)
        dup_mac = sum(v - 1 for v in mac_cnt.values() if v > 1)
        tot_conf = out_sub + in_pool + dup_ip + dup_mac
        sn = len(res_list)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_hosts": usable,
            "pool_size": pool_sz,
            "static_count": sn,
            "out_of_subnet": out_sub,
            "pool_overlaps": in_pool,
            "dup_ips": dup_ip,
            "dup_macs": dup_mac,
            "conflicts": tot_conf,
            "static_bps": u.div_he(sn * 10000, usable),
            "pool_clean": tot_conf == 0 and pool_sz >= 10,
        }

    def fn_render_dns_bimi(tid, d, u):
        btxt = d["bimi_txt"]
        smeta = d["svg_meta"]
        if type(btxt) is not str or type(smeta) is not str or not btxt.strip() or not smeta.strip():
            return u.inv(tid, "bad_input")
        bmap: dict[str, str] = {}
        for part in btxt.split(";"):
            p = part.strip()
            if not p:
                continue
            if "=" not in p:
                return u.inv(tid, "bad_bimi")
            tk, tv = p.split("=", 1)
            tk = tk.strip().lower()
            if not tk or tk in bmap:
                return u.inv(tid, "bad_bimi")
            bmap[tk] = tv.strip()
        if "v" not in bmap:
            return u.inv(tid, "bad_bimi")
        smap: dict[str, str] = {}
        for item in smeta.split("|"):
            p = item.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_svg")
            sk, sv = p.split("=", 1)
            sk = sk.strip().lower()
            if not sk or sk in smap:
                return u.inv(tid, "bad_svg")
            smap[sk] = sv.strip()
        need_s = ("ver", "base", "kb", "title", "scripts", "ext_ref", "vmc_days")
        if any(k not in smap for k in need_s):
            return u.inv(tid, "bad_svg")
        kb = u.uint_str(smap["kb"], 1, 500, 3)
        ttl_n = u.uint_str(smap["title"], 0, 10000, 5)
        scr_n = u.uint_str(smap["scripts"], 0, 10000, 5)
        ext_n = u.uint_str(smap["ext_ref"], 0, 10000, 5)
        vdays = u.uint_str(smap["vmc_days"], 0, 1000, 4)
        if None in (kb, ttl_n, scr_n, ext_n, vdays):
            return u.inv(tid, "bad_svg")
        issues = []
        if bmap["v"] != "BIMI1":
            issues.append("bad_ver")
        lurl = bmap.get("l", "")
        if not (lurl.startswith("https://") and lurl.lower().endswith(".svg")):
            issues.append("bad_url")
        aurl = bmap.get("a", "")
        has_vmc = aurl.startswith("https://") and aurl.lower().endswith(".pem")
        if smap["ver"] != "1.2":
            issues.append("svg_ver")
        if smap["base"].lower() != "tiny-ps":
            issues.append("svg_prof")
        if kb > 32:
            issues.append("over_32k")
        if ttl_n < 1:
            issues.append("no_title")
        if scr_n > 0:
            issues.append("script")
        if ext_n > 0:
            issues.append("ext_ref")
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "has_vmc": has_vmc,
            "over_kb": max(0, kb - 32),
            "issue_count": len(issues),
            "issues": issues,
            "bimi_ready": len(issues) == 0 and has_vmc and vdays >= 15,
        }

    def fn_render_dns_dkim(tid, d, u):
        txt = d["dkim_txt"]
        kb = u.int_in(d["key_bits"], 256, 8192)
        ad = u.int_in(d["age_days"], 0, 3650)
        if type(txt) is not str or not txt.strip() or None in (kb, ad):
            return u.inv(tid, "bad_input")
        tags: dict[str, str] = {}
        for seg in txt.split(";"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_dkim")
            k, v = s.split("=", 1)
            k = k.strip().lower()
            if not k or k in tags:
                return u.inv(tid, "bad_dkim")
            tags[k] = v.strip()
        if tags.get("v", "DKIM1") != "DKIM1" or "p" not in tags:
            return u.inv(tid, "bad_dkim")
        kt = tags.get("k", "rsa").lower()
        if kt not in ("rsa", "ed25519"):
            return u.inv(tid, "bad_dkim")
        if kt == "ed25519" and kb != 256:
            return u.inv(tid, "bad_input")
        if kt == "rsa" and kb not in (512, 1024, 2048, 4096):
            return u.inv(tid, "bad_input")
        pval = tags["p"].replace(" ", "")
        if not u.b64_ok(pval):
            return u.inv(tid, "bad_dkim")
        revoked = len(pval) == 0
        tflags = [x.strip().lower() for x in tags.get("t", "").split(":") if x.strip()]
        test_mode = "y" in tflags
        halgos = [x.strip().lower() for x in tags.get("h", "sha256").split(":") if x.strip()]
        weak_hash = "sha1" in halgos
        strong = (kt == "ed25519" and kb == 256) or (kt == "rsa" and kb >= 2048)
        rot_due = ad > 180
        ok_d = (not revoked) and (not test_mode) and strong and (not weak_hash) and (not rot_due)
        return {
            "task_id": tid,
            "status": "valid",
            "key_type": kt,
            "revoked": revoked,
            "test_mode": test_mode,
            "strong_key": strong,
            "weak_hash": weak_hash,
            "rotate_due": rot_due,
            "dkim_ok": ok_d,
        }

    return {
        "wireshark-display-filter": fn_render_wshark_flt,
        "yq-yaml-query-synth": fn_render_yq_synth,
        "sec-dhcp-scope-pool-audit": fn_render_dhcp_pool,
        "sec-dns-bimi-record-lint": fn_render_dns_bimi,
        "sec-dns-dkim-key-lint": fn_render_dns_dkim,
    }


def _init_b1():
    def fn_render_dns_dmarc(tid, d, u):
        raw = d["dmarc_txt"]
        if type(raw) is not str or not raw.strip():
            return u.inv(tid, "bad_input")
        tags: dict[str, str] = {}
        first_k = ""
        for seg in raw.split(";"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_dmarc")
            k, v = s.split("=", 1)
            k = k.strip().lower()
            v = v.strip()
            if not k or not v or k in tags:
                return u.inv(tid, "bad_dmarc")
            if not first_k:
                first_k = k
            tags[k] = v
        if first_k != "v" or tags.get("v") != "DMARC1" or "p" not in tags:
            return u.inv(tid, "bad_dmarc")
        pol = tags["p"].lower()
        if pol not in ("none", "quarantine", "reject"):
            return u.inv(tid, "bad_dmarc")
        spol = tags.get("sp", pol).lower()
        if spol not in ("none", "quarantine", "reject"):
            return u.inv(tid, "bad_dmarc")
        adkim = tags.get("adkim", "r").lower()
        aspf = tags.get("aspf", "r").lower()
        if adkim not in ("r", "s") or aspf not in ("r", "s"):
            return u.inv(tid, "bad_dmarc")
        pct = 100
        if "pct" in tags:
            pv = u.uint_str(tags["pct"], 0, 100, 3)
            if pv is None:
                return u.inv(tid, "bad_dmarc")
            pct = pv
        has_rua = False
        if "rua" in tags:
            uris = [x.strip() for x in tags["rua"].split(",")]
            if not uris or any((not ur.lower().startswith("mailto:")) or ("@" not in ur[7:]) or (" " in ur) for ur in uris):
                return u.inv(tid, "bad_dmarc")
            has_rua = True
        issues = []
        if pol == "none":
            issues.append("p_none")
        if spol == "none":
            issues.append("sp_none")
        if pct < 100:
            issues.append("pct_partial")
        if not has_rua:
            issues.append("no_rua")
        if adkim != "s":
            issues.append("relaxed_dkim")
        if aspf != "s":
            issues.append("relaxed_spf")
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "policy": pol,
            "sub_policy": spol,
            "pct": pct,
            "strict_align": adkim == "s" and aspf == "s",
            "has_rua": has_rua,
            "issues": issues,
            "dmarc_pass": pol in ("quarantine", "reject") and spol in ("quarantine", "reject") and pct == 100 and has_rua,
        }

    def fn_render_dns_mx_srv(tid, d, u):
        raw = d["zone_recs"]
        if type(raw) is not str or not raw.strip():
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines or len(lines) > 30:
            return u.inv(tid, "bad_zone")
        cname_owners: set[str] = set()
        mx_rows: list[tuple[int, str]] = []
        srv_rows: list[tuple[int, str]] = []
        caa_cnt = 0
        for ln in lines:
            toks = ln.split()
            rt = toks[0].upper()
            if rt == "CNAME":
                if len(toks) != 3 or not u.is_hostname(toks[1]) or not u.is_hostname(toks[2]):
                    return u.inv(tid, "bad_zone")
                cname_owners.add(toks[1].rstrip(".").lower())
            elif rt == "MX":
                if len(toks) != 4 or not u.is_hostname(toks[1]) or not u.is_hostname(toks[3], allow_root=True):
                    return u.inv(tid, "bad_zone")
                prio = u.uint_str(toks[2], 0, 65535, 5)
                if prio is None:
                    return u.inv(tid, "bad_zone")
                mx_rows.append((prio, toks[3]))
            elif rt == "SRV":
                if len(toks) != 6 or not u.is_hostname(toks[1]) or not u.is_hostname(toks[5], allow_root=True):
                    return u.inv(tid, "bad_zone")
                pr = u.uint_str(toks[2], 0, 65535, 5)
                wt = u.uint_str(toks[3], 0, 65535, 5)
                pt = u.uint_str(toks[4], 0, 65535, 5)
                if None in (pr, wt, pt):
                    return u.inv(tid, "bad_zone")
                srv_rows.append((pt, toks[5]))
            elif rt == "CAA":
                if len(toks) != 5 or not u.is_hostname(toks[1]):
                    return u.inv(tid, "bad_zone")
                fl = u.uint_str(toks[2], 0, 255, 3)
                if fl is None or toks[3].lower() not in ("issue", "issuewild", "iodef") or not toks[4]:
                    return u.inv(tid, "bad_zone")
                caa_cnt += 1
            else:
                return u.inv(tid, "bad_zone")
        cname_hits = sum(1 for _, tgt in mx_rows if tgt != "." and tgt.rstrip(".").lower() in cname_owners)
        cname_hits += sum(1 for _, tgt in srv_rows if tgt != "." and tgt.rstrip(".").lower() in cname_owners)
        bad_port = sum(1 for pt, tgt in srv_rows if tgt != "." and pt == 0)
        bad_prio = sum(1 for pr, tgt in mx_rows if tgt == "." and pr != 0)
        errs = cname_hits + bad_port + bad_prio
        rc = len(lines)
        return {
            "task_id": tid,
            "status": "valid",
            "record_count": rc,
            "caa_count": caa_cnt,
            "cname_target_hits": cname_hits,
            "bad_port_hits": bad_port,
            "bad_prio_hits": bad_prio,
            "lint_errors": errs,
            "clean_bps": u.div_he(max(0, rc - errs) * 10000, rc),
            "zone_clean": errs == 0 and caa_cnt >= 1,
        }

    def fn_render_dns_ptr(tid, d, u):
        fwd_s, ptr_s = d["fwd_recs"], d["ptr_recs"]
        if type(fwd_s) is not str or type(ptr_s) is not str or not fwd_s.strip() or not ptr_s.strip():
            return u.inv(tid, "bad_input")
        flines = [ln.strip() for ln in fwd_s.split("|") if ln.strip()]
        plines = [ln.strip() for ln in ptr_s.split("|") if ln.strip()]
        if not flines or len(flines) > 30 or not plines or len(plines) > 30:
            return u.inv(tid, "bad_record")
        fwd_by_host: dict[str, set[str]] = {}
        fwd_ips: set[str] = set()
        for ln in flines:
            toks = ln.split()
            if len(toks) != 3 or not u.is_hostname(toks[0]):
                return u.inv(tid, "bad_record")
            host = toks[0].rstrip(".").lower()
            rt = toks[1].upper()
            if rt == "A":
                if u.parse_ipv4(toks[2]) is None:
                    return u.inv(tid, "bad_record")
                ip_n = toks[2]
            elif rt == "AAAA":
                ip_n = u.parse_ipv6(toks[2])
                if ip_n is None:
                    return u.inv(tid, "bad_record")
            else:
                return u.inv(tid, "bad_record")
            fwd_by_host.setdefault(host, set()).add(ip_n)
            fwd_ips.add(ip_n)
        ptr_by_ip: dict[str, set[str]] = {}
        for ln in plines:
            toks = ln.split()
            if len(toks) != 2 or not u.is_hostname(toks[1]):
                return u.inv(tid, "bad_record")
            if u.parse_ipv4(toks[0]) is not None:
                ip_n = toks[0]
            else:
                ip_n = u.parse_ipv6(toks[0])
                if ip_n is None:
                    return u.inv(tid, "bad_record")
            ptr_by_ip.setdefault(ip_n, set()).add(toks[1].rstrip(".").lower())
        ptr_ok = 0
        fcr_ok = 0
        mismatched = []
        for ip_n in sorted(fwd_ips):
            hosts = ptr_by_ip.get(ip_n)
            if not hosts:
                continue
            ptr_ok += 1
            if any(ip_n in fwd_by_host.get(h, set()) for h in hosts):
                fcr_ok += 1
            else:
                mismatched.append(ip_n)
        tot = len(fwd_ips)
        return {
            "task_id": tid,
            "status": "valid",
            "ip_count": tot,
            "ptr_ok": ptr_ok,
            "missing_ptr": tot - ptr_ok,
            "fcr_ok": fcr_ok,
            "fcrdns_bps": u.div_he(fcr_ok * 10000, tot),
            "mismatched_ips": mismatched,
            "all_aligned": fcr_ok == tot,
        }

    def fn_render_dns_ttl(tid, d, u):
        zr = d["zone_recs"]
        cut = d["cutover_utc"]
        tttl = u.int_in(d["target_ttl"], 30, 3600)
        if type(zr) is not str or type(cut) is not str or not zr.strip() or tttl is None:
            return u.inv(tid, "bad_input")
        cut_dt = u.parse_utc_min(cut)
        if cut_dt is None:
            return u.inv(tid, "bad_time")
        rtypes = {"A", "AAAA", "CNAME", "MX", "TXT", "SRV"}
        ttls = []
        for raw in zr.split("|"):
            toks = raw.strip().split()
            if len(toks) != 4:
                return u.inv(tid, "bad_zone")
            nm, ts, rt, rd = toks
            tv = u.uint_str(ts, 30, 604800, 6)
            if tv is None or rt.upper() not in rtypes or not nm or not rd:
                return u.inv(tid, "bad_zone")
            ttls.append(tv)
        if not ttls:
            return u.inv(tid, "bad_zone")
        mx = max(ttls)
        lower_n = sum(1 for x in ttls if x > tttl)
        drain_s = mx * 2
        try:
            low_at = (cut_dt - timedelta(seconds=drain_s)).strftime("%Y-%m-%dT%H:%MZ")
            rest_at = (cut_dt + timedelta(seconds=max(tttl * 2, 1800))).strftime("%Y-%m-%dT%H:%MZ")
        except OverflowError:
            return u.inv(tid, "bad_time")
        return {
            "task_id": tid,
            "status": "valid",
            "record_count": len(ttls),
            "max_ttl": mx,
            "lower_count": lower_n,
            "drain_sec": drain_s,
            "lower_at_utc": low_at,
            "restore_at_utc": rest_at,
            "needs_lower": lower_n > 0,
        }

    def fn_render_dr_rpo(tid, d, u):
        rl = u.int_in(d["rep_lag"], 0, 86400)
        dt = u.int_in(d["dns_ttl"], 10, 86400)
        ss = u.int_in(d["step_s"], 10, 86400)
        sr = u.int_in(d["sla_rto"], 30, 86400)
        if None in (rl, dt, ss, sr):
            return u.inv(tid, "bad_input")
        rto_est = dt + ss
        return {
            "task_id": tid,
            "status": "valid",
            "est_rpo_sec": rl,
            "est_rto_sec": rto_est,
            "rto_headroom_sec": sr - rto_est,
            "sla_proved": rto_est <= sr and rl <= 60,
        }

    return {
        "sec-dns-dmarc-policy-lint": fn_render_dns_dmarc,
        "sec-dns-mx-srv-caa-lint": fn_render_dns_mx_srv,
        "sec-dns-reverse-ptr-align": fn_render_dns_ptr,
        "sec-dns-ttl-cutover-plan": fn_render_dns_ttl,
        "sec-dr-multi-region-rpo": fn_render_dr_rpo,
    }


def _init_b2():
    def fn_render_eks_ips(tid, d, u):
        nd = u.int_in(d["nodes"], 1, 5000)
        pn = u.int_in(d["pods_node"], 1, 250)
        fi = u.int_in(d["free_ips"], 1, 1000000)
        if None in (nd, pn, fi):
            return u.inv(tid, "bad_input")
        req_ips = nd * (pn + 1)
        util_bps = u.div_he(req_ips * 10000, fi)
        return {
            "task_id": tid,
            "status": "valid",
            "required_ips": req_ips,
            "ip_headroom": fi - req_ips,
            "subnet_util_bps": util_bps,
            "exhaust_risk": util_bps > 8000,
        }

    def fn_render_traefik_rt(tid, d, u):
        cfg = d["yaml_cfg"]
        if type(cfg) is not str or not cfg.strip():
            return u.inv(tid, "bad_input")
        sec = None
        cur_r = None
        routers: dict[str, dict[str, Any]] = {}
        mws: set[str] = set()
        svcs: set[str] = set()
        for raw in cfg.split("|"):
            if not raw.strip():
                continue
            ind = len(raw) - len(raw.lstrip(" "))
            body = raw[ind:]
            if ":" not in body:
                return u.inv(tid, "bad_yaml")
            k, v = body.split(":", 1)
            k = k.strip()
            v = v.strip()
            if not k:
                return u.inv(tid, "bad_yaml")
            if ind == 0:
                if k not in ("routers", "middlewares", "services") or v:
                    return u.inv(tid, "bad_yaml")
                sec = k
                cur_r = None
            elif ind == 2:
                if sec == "routers":
                    routers[k] = {"rule": "", "mw": [], "svc": ""}
                    cur_r = k
                elif sec == "middlewares":
                    mws.add(k)
                elif sec == "services":
                    svcs.add(k)
                else:
                    return u.inv(tid, "bad_yaml")
            elif ind == 4 and sec == "routers" and cur_r is not None:
                if k == "rule":
                    routers[cur_r]["rule"] = v
                elif k == "svc":
                    routers[cur_r]["svc"] = v
                elif k == "mw":
                    routers[cur_r]["mw"] = [x.strip() for x in v.split(",") if x.strip()]
                else:
                    return u.inv(tid, "bad_yaml")
            else:
                return u.inv(tid, "bad_yaml")
        if not routers:
            return u.inv(tid, "bad_yaml")
        matchers = ("Host(", "Path(", "PathPrefix(", "Headers(")
        bad_r = 0
        dang = 0
        clean_r = 0
        for r in routers.values():
            rl = r["rule"]
            r_bad = (not rl) or (not any(m in rl for m in matchers)) or (rl.count("(") != rl.count(")"))
            r_dang = sum(1 for m in r["mw"] if m not in mws) + (0 if (r["svc"] and r["svc"] in svcs) else 1)
            if r_bad:
                bad_r += 1
            dang += r_dang
            if not r_bad and r_dang == 0:
                clean_r += 1
        rc = len(routers)
        return {
            "task_id": tid,
            "status": "valid",
            "router_count": rc,
            "bad_rules": bad_r,
            "dangling_refs": dang,
            "clean_bps": u.div_he(clean_r * 10000, rc),
            "routes_clean": bad_r == 0 and dang == 0,
        }

    def fn_render_varnish_ttl(tid, d, u):
        raw = d["vcl_cfg"]
        if type(raw) is not str or not raw.strip():
            return u.inv(tid, "bad_input")
        stmts = [s.strip() for s in raw.split("|") if s.strip()]
        if not stmts or len(stmts) > 40:
            return u.inv(tid, "bad_vcl")
        units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
        ttl_s: int | None = None
        grace_s = 0
        strips_cookie = False
        byp = 0
        depth = 0
        for st in stmts:
            low = st.rstrip(";").strip()
            if low in ("{", "sub vcl_backend_response {", "sub vcl_recv {"):
                depth += 1
                continue
            if low == "}":
                depth -= 1
                if depth < 0:
                    return u.inv(tid, "bad_vcl")
                continue
            if low in ("sub vcl_backend_response", "sub vcl_recv"):
                continue
            if low.lower() == "unset beresp.http.set-cookie":
                strips_cookie = True
            elif low.lower() in ("return(pass)", "return(hit_for_pass)", "set beresp.uncacheable = true"):
                byp += 1
            elif low.lower().startswith("set beresp.") and "=" in low:
                lhs, rhs = low.split("=", 1)
                prop = lhs.strip().lower()
                val_s = rhs.strip().lower()
                if prop not in ("set beresp.ttl", "set beresp.grace", "set beresp.keep"):
                    return u.inv(tid, "bad_vcl")
                if len(val_s) < 2 or val_s[-1] not in units:
                    return u.inv(tid, "bad_vcl")
                num = u.uint_str(val_s[:-1], 0, 604800, 6)
                if num is None:
                    return u.inv(tid, "bad_vcl")
                sec = num * units[val_s[-1]]
                if sec > 604800:
                    return u.inv(tid, "bad_vcl")
                if prop == "set beresp.ttl":
                    ttl_s = sec
                elif prop == "set beresp.grace":
                    grace_s = sec
            else:
                return u.inv(tid, "bad_vcl")
        if depth != 0 or ttl_s is None:
            return u.inv(tid, "bad_vcl")
        issues = []
        if ttl_s < 60:
            issues.append("low_ttl")
        if grace_s < 300:
            issues.append("low_grace")
        if not strips_cookie:
            issues.append("set_cookie_exposed")
        if byp > 0:
            issues.append("bypass_present")
        issues.sort()
        serve_s = ttl_s + grace_s
        return {
            "task_id": tid,
            "status": "valid",
            "ttl_sec": ttl_s,
            "grace_sec": grace_s,
            "max_serve_sec": serve_s,
            "grace_bps": u.div_he(grace_s * 10000, serve_s) if serve_s > 0 else 0,
            "strips_set_cookie": strips_cookie,
            "bypass_rules": byp,
            "issues": issues,
            "vcl_healthy": len(issues) == 0,
        }

    def fn_render_vpc_cidr(tid, d, u):
        rows = d["cidrs"]
        if type(rows) is not list or len(rows) < 2 or len(rows) > 16:
            return u.inv(tid, "bad_input")
        parsed: list[tuple[str, int, int]] = []
        seen: set[str] = set()
        for item in rows:
            if type(item) is not dict or set(item.keys()) != {"name", "cidr"}:
                return u.inv(tid, "bad_cidr")
            nm, cs = item["name"], item["cidr"]
            if type(nm) is not str or type(cs) is not str or not nm.strip() or len(nm.strip()) > 40:
                return u.inv(tid, "bad_cidr")
            nm = nm.strip()
            if nm in seen or not all(c in _TS_NAME_CHARS for c in nm):
                return u.inv(tid, "bad_cidr")
            cr = u.parse_cidr(cs.strip(), 0, 32)
            if cr is None:
                return u.inv(tid, "bad_cidr")
            seen.add(nm)
            parsed.append((nm, cr[0], cr[1]))
        overlaps: list[str] = []
        n = len(parsed)
        for i in range(n):
            ni, si, ei = parsed[i]
            for j in range(i + 1, n):
                nj, sj, ej = parsed[j]
                if si <= ej and sj <= ei:
                    a, b = (ni, nj) if ni <= nj else (nj, ni)
                    overlaps.append(f"{a}<->{b}")
        overlaps.sort()
        pairs = (n * (n - 1)) // 2
        ov = len(overlaps)
        return {
            "task_id": tid,
            "status": "valid",
            "vpc_count": n,
            "total_pairs": pairs,
            "overlap_count": ov,
            "overlap_pairs": overlaps,
            "clean_bps": u.div_he((pairs - ov) * 10000, pairs),
            "peering_safe": ov == 0,
        }

    def fn_render_ipsec_ike(tid, d, u):
        cfg = d["swanctl_cfg"]
        if type(cfg) is not str or not cfg.strip():
            return u.inv(tid, "bad_input")
        weak_toks = {"des", "3des", "rc4", "null", "md5", "sha1", "modp768", "modp1024", "modp1536"}
        pfs_toks = {"modp2048", "modp3072", "modp4096", "ecp256", "ecp384", "ecp521", "x25519", "curve25519"}
        in_conns = False
        cur: str | None = None
        conns: dict[str, dict[str, Any]] = {}
        for raw in cfg.split("|"):
            if not raw.strip():
                continue
            ind = len(raw) - len(raw.lstrip(" "))
            body = raw[ind:]
            if ":" not in body:
                return u.inv(tid, "bad_conf")
            k, v = body.split(":", 1)
            k = k.strip()
            v = v.strip()
            if not k:
                return u.inv(tid, "bad_conf")
            if ind == 0:
                if k != "connections" or v:
                    return u.inv(tid, "bad_conf")
                in_conns = True
                cur = None
            elif ind == 2 and in_conns:
                if v or k in conns:
                    return u.inv(tid, "bad_conf")
                conns[k] = {"version": None, "proposals": None, "esp_proposals": None}
                cur = k
            elif ind == 4 and cur is not None:
                if k == "version":
                    ver = u.uint_str(v, 1, 2, 1)
                    if ver is None:
                        return u.inv(tid, "bad_conf")
                    conns[cur]["version"] = ver
                elif k in ("proposals", "esp_proposals"):
                    props = [p.strip().lower() for p in v.split(",") if p.strip()]
                    if not props:
                        return u.inv(tid, "bad_conf")
                    conns[cur][k] = props
                else:
                    return u.inv(tid, "bad_conf")
            else:
                return u.inv(tid, "bad_conf")
        if not conns or len(conns) > 15:
            return u.inv(tid, "bad_conf")
        non_v2 = 0
        weak_c = 0
        no_pfs = 0
        strong_c = 0
        for c in conns.values():
            if c["version"] is None or c["proposals"] is None or c["esp_proposals"] is None:
                return u.inv(tid, "bad_conf")
            bad_v = c["version"] != 2
            all_toks = [t for prop in (c["proposals"] + c["esp_proposals"]) for t in prop.split("-") if t]
            has_w = any(t in weak_toks for t in all_toks)
            lacks_pfs = any(not any(t in pfs_toks for t in ep.split("-")) for ep in c["esp_proposals"])
            if bad_v:
                non_v2 += 1
            if has_w:
                weak_c += 1
            if lacks_pfs:
                no_pfs += 1
            if not bad_v and not has_w and not lacks_pfs:
                strong_c += 1
        tot = len(conns)
        issues = non_v2 + weak_c + no_pfs
        return {
            "task_id": tid,
            "status": "valid",
            "conn_count": tot,
            "non_ikev2_count": non_v2,
            "weak_alg_count": weak_c,
            "no_pfs_count": no_pfs,
            "crypto_issues": issues,
            "strong_bps": u.div_he(strong_c * 10000, tot),
            "ikev2_pass": issues == 0,
        }

    return {
        "sec-eks-pod-subnet-exhaust": fn_render_eks_ips,
        "sec-traefik-dynamic-routes": fn_render_traefik_rt,
        "sec-varnish-vcl-ttl-lint": fn_render_varnish_ttl,
        "sec-vpc-peering-cidr-overlap": fn_render_vpc_cidr,
        "sec-vpn-ipsec-ikev2-lint": fn_render_ipsec_ike,
    }


def _init_b3():
    def fn_render_slo_budget(tid, d, u):
        wm = u.int_in(d["win_min"], 1440, 525600)
        sp = u.int_in(d["slo_ppm"], 900000, 999999)
        om = u.int_in(d["out_min"], 0, 525600)
        if None in (wm, sp, om) or om > wm:
            return u.inv(tid, "bad_input")
        budget_m = u.div_he(wm * (1000000 - sp), 1000000)
        burn_bps = u.div_he(om * 10000, budget_m) if budget_m > 0 else 10000
        rem_m = budget_m - om
        return {
            "task_id": tid,
            "status": "valid",
            "budget_mins": budget_m,
            "remaining_mins": rem_m,
            "burn_bps": burn_bps,
            "budget_ok": rem_m >= 0,
        }

    def fn_render_ts_acl(tid, d, u):
        mat = d["matrix"]
        if type(mat) is not list or not mat or len(mat) > 20:
            return u.inv(tid, "bad_input")

        def ok_principal(s: str, allow_cidr: bool) -> bool:
            if s == "*":
                return True
            if allow_cidr and u.parse_cidr(s, 0, 32) is not None:
                return True
            for pref in ("group:", "tag:", "autogroup:"):
                if s.startswith(pref):
                    tail = s[len(pref):]
                    return bool(tail) and len(tail) <= 40 and all(c in _TS_NAME_CHARS for c in tail)
            return False

        acls = []
        wild_n = 0
        tag_n = 0
        for row in mat:
            if type(row) is not dict or set(row.keys()) != {"src", "dst", "ports"}:
                return u.inv(tid, "bad_rule")
            s_raw, d_raw, p_raw = row["src"], row["dst"], row["ports"]
            if not all(type(x) is str and x.strip() for x in (s_raw, d_raw, p_raw)):
                return u.inv(tid, "bad_rule")
            src, dst, prts = s_raw.strip(), d_raw.strip(), p_raw.strip()
            if not ok_principal(src, False) or not ok_principal(dst, True):
                return u.inv(tid, "bad_rule")
            plist = [x.strip() for x in prts.split(",") if x.strip()]
            if not plist or len(plist) > 8:
                return u.inv(tid, "bad_rule")
            for ptok in plist:
                if ptok == "*":
                    continue
                if "-" in ptok:
                    if ptok.count("-") != 1:
                        return u.inv(tid, "bad_rule")
                    a_s, b_s = ptok.split("-", 1)
                    a = u.uint_str(a_s, 1, 65535, 5)
                    b = u.uint_str(b_s, 1, 65535, 5)
                    if a is None or b is None or a > b:
                        return u.inv(tid, "bad_rule")
                elif u.uint_str(ptok, 1, 65535, 5) is None:
                    return u.inv(tid, "bad_rule")
            if src == "*" or dst == "*" or "*" in plist:
                wild_n += 1
            if src.startswith("tag:") or dst.startswith("tag:"):
                tag_n += 1
            acls.append({"action": "accept", "dst": [f"{dst}:{p}" for p in plist], "src": [src]})
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(acls),
            "wildcard_rules": wild_n,
            "tagged_rules": tag_n,
            "least_priv_ok": wild_n == 0 and tag_n == len(acls),
            "hujson_acl": json.dumps({"acls": acls}, separators=(",", ":"), sort_keys=True),
        }

    def fn_render_tf_risk(tid, d, u):
        chgs = d["changes"]
        if type(chgs) is not list or not chgs or len(chgs) > 25:
            return u.inv(tid, "bad_input")
        valid_act = {"create", "update", "delete", "delete,create", "create,delete", "no-op", "read"}
        sf_kw = ("db", "rds", "sql", "volume", "ebs", "s3", "bucket", "storage", "disk", "state")
        adds = 0
        dest = 0
        repl = 0
        stf = 0
        for rec in chgs:
            if type(rec) is not dict or set(rec.keys()) != {"addr", "rtype", "actions"}:
                return u.inv(tid, "bad_plan")
            ad, rt, ac = rec["addr"], rec["rtype"], rec["actions"]
            if not all(type(x) is str and x.strip() for x in (ad, rt, ac)):
                return u.inv(tid, "bad_plan")
            ac_l = ac.strip().lower()
            if ac_l not in valid_act:
                return u.inv(tid, "bad_plan")
            rt_l = rt.strip().lower()
            is_sf = any(k in rt_l for k in sf_kw)
            if ac_l == "create":
                adds += 1
            elif ac_l == "delete":
                dest += 1
                if is_sf:
                    stf += 1
            elif ac_l in ("delete,create", "create,delete"):
                repl += 1
                if is_sf:
                    stf += 1
        return {
            "task_id": tid,
            "status": "valid",
            "total_changes": len(chgs),
            "adds": adds,
            "destroys": dest,
            "replaces": repl,
            "stateful_hits": stf,
            "risk_score": dest * 3 + repl * 4 + stf * 10,
            "auto_apply_safe": dest == 0 and repl == 0,
        }

    def fn_render_wg_mesh(tid, d, u):
        prs = d["peers"]
        mt = u.int_in(d["mtu"], 1280, 1500)
        if type(prs) is not list or len(prs) < 2 or len(prs) > 12 or mt is None:
            return u.inv(tid, "bad_input")
        seen_nm: set[str] = set()
        ip_cnt: dict[str, int] = {}
        pk_cnt: dict[str, int] = {}
        norm: list[tuple[str, str, str, str, int]] = []
        for p in prs:
            if type(p) is not dict or set(p.keys()) != {"name", "pub", "ip", "ep"}:
                return u.inv(tid, "bad_peer")
            nm, pk, ip, ep = p["name"], p["pub"], p["ip"], p["ep"]
            if not all(type(x) is str and x.strip() for x in (nm, pk, ip, ep)):
                return u.inv(tid, "bad_peer")
            nm, pk, ip, ep = nm.strip(), pk.strip(), ip.strip(), ep.strip()
            if not (1 <= len(nm) <= 40) or ".." in nm or not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._-" for c in nm):
                return u.inv(tid, "bad_peer")
            if nm in seen_nm or len(pk) < 8 or pk.upper().startswith("PRIV") or not u.b64_ok(pk):
                return u.inv(tid, "bad_peer")
            if u.parse_ipv4(ip) is None or ":" not in ep:
                return u.inv(tid, "bad_peer")
            eh, ept = ep.rsplit(":", 1)
            port_n = u.uint_str(ept, 1, 65535, 5)
            if not eh or any(ord(c) <= 32 or ord(c) >= 127 for c in eh) or port_n is None:
                return u.inv(tid, "bad_peer")
            seen_nm.add(nm)
            ip_cnt[ip] = ip_cnt.get(ip, 0) + 1
            pk_cnt[pk] = pk_cnt.get(pk, 0) + 1
            norm.append((nm, pk, ip, ep, port_n))
        n = len(norm)
        dup_ip = sum(v - 1 for v in ip_cnt.values() if v > 1)
        dup_pk = sum(v - 1 for v in pk_cnt.values() if v > 1)
        cfree = dup_ip == 0 and dup_pk == 0
        msafe = mt <= 1420
        configs: list[str] = []
        if cfree:
            for nm, _, ip, _, port_n in norm:
                lines = [f"# {nm}.conf", "[Interface]", f"Address = {ip}/32", f"MTU = {mt}", f"ListenPort = {port_n}"]
                for onm, opk, oip, oep, _ in norm:
                    if onm == nm:
                        continue
                    lines.extend(["[Peer]", f"# {onm}", f"PublicKey = {opk}", f"Endpoint = {oep}", f"AllowedIPs = {oip}/32"])
                configs.append("\n".join(lines))
        return {
            "task_id": tid,
            "status": "valid",
            "peer_count": n,
            "mesh_links": (n * (n - 1)) // 2,
            "stanza_count": n * n,
            "dup_ips": dup_ip,
            "collision_free": cfree,
            "mtu_safe": msafe,
            "mesh_ready": cfree and msafe,
            "configs": configs,
        }

    def fn_render_swift_objc(tid, d, u):
        decls_s, refs = d["swift_decls"], d["objc_refs"]
        if type(decls_s) is not str or not decls_s.strip() or type(refs) is not list or len(refs) > 30:
            return u.inv(tid, "bad_input")
        if any(not u.is_ident(r) for r in refs):
            return u.inv(tid, "bad_decl")
        lines = [ln.strip() for ln in decls_s.split("|") if ln.strip()]
        if not lines or len(lines) > 30:
            return u.inv(tid, "bad_decl")
        kinds = {"class", "func", "var", "protocol", "enum"}
        seen: set[str] = set()
        exposed: list[str] = []
        mem_cnt = 0
        for ln in lines:
            toks = ln.split()
            if len(toks) < 2 or len(toks) > 4:
                return u.inv(tid, "bad_decl")
            attrs = toks[:-2]
            kind, name = toks[-2], toks[-1]
            if kind not in kinds or not u.is_ident(name) or name in seen:
                return u.inv(tid, "bad_decl")
            if any(a not in ("@objc", "@objcMembers") for a in attrs) or len(attrs) != len(set(attrs)):
                return u.inv(tid, "bad_decl")
            if "@objcMembers" in attrs and kind != "class":
                return u.inv(tid, "bad_decl")
            seen.add(name)
            if "@objcMembers" in attrs:
                mem_cnt += 1
            if attrs:
                exposed.append(name)
        ref_set = set(refs)
        exp_set = set(exposed)
        dead = sorted(sym for sym in exposed if sym not in ref_set)
        unres = sorted(sym for sym in ref_set if sym not in exp_set)
        exp_n = len(exposed)
        return {
            "task_id": tid,
            "status": "valid",
            "decl_count": len(lines),
            "exposed_count": exp_n,
            "live_symbols": exp_n - len(dead),
            "dead_symbols": dead,
            "unresolved_refs": unres,
            "objc_members_count": mem_cnt,
            "dead_bps": u.div_he(len(dead) * 10000, exp_n) if exp_n > 0 else 0,
            "bridge_clean": len(dead) == 0 and len(unres) == 0 and mem_cnt == 0,
        }

    return {
        "slo-error-budget-calc": fn_render_slo_budget,
        "tailscale-acl-policy-gen": fn_render_ts_acl,
        "terraform-plan-risk-card": fn_render_tf_risk,
        "wireguard-mesh-config": fn_render_wg_mesh,
        "sw-swift-objc-bridge-audit": fn_render_swift_objc,
    }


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
