#!/usr/bin/env python3
"""Deterministic renderer for sec-cfn-iam-changeset-diff."""
from __future__ import annotations
from datetime import date
import json
from typing import Any
class _PureIPAddress:
    def __init__(self, val, version: int):
        self._int = val
        self.version = version
        self._max_prefixlen = 32 if version == 4 else 128

    def __int__(self) -> int:
        return self._int

    def __hash__(self) -> int:
        return hash((self.version, self._int))

    def __eq__(self, other) -> bool:
        return isinstance(other, _PureIPAddress) and self.version == other.version and self._int == other._int

    def __lt__(self, other) -> bool:
        if not isinstance(other, _PureIPAddress) or self.version != other.version:
            return NotImplemented
        return self._int < other._int

    def __le__(self, other) -> bool:
        return self == other or self < other

    def __gt__(self, other) -> bool:
        if not isinstance(other, _PureIPAddress) or self.version != other.version:
            return NotImplemented
        return self._int > other._int

    def __ge__(self, other) -> bool:
        return self == other or self > other

    def __add__(self, n: int):
        if type(n) is not int:
            return NotImplemented
        nv = self._int + n
        if nv < 0 or nv >= (1 << self._max_prefixlen):
            raise ValueError("address out of range")
        return self.__class__(nv)

    def __sub__(self, n: int):
        if type(n) is not int:
            return NotImplemented
        return self.__add__(-n)

    def __str__(self) -> str:
        if self.version == 4:
            x = self._int
            return f"{(x >> 24) & 255}.{(x >> 16) & 255}.{(x >> 8) & 255}.{x & 255}"
        groups = [(self._int >> (16 * (7 - i))) & 0xFFFF for i in range(8)]
        best_s, best_l = -1, 0
        cur_s, cur_l = -1, 0
        for i, g in enumerate(groups):
            if g == 0:
                if cur_s == -1:
                    cur_s, cur_l = i, 1
                else:
                    cur_l += 1
                if cur_l > best_l:
                    best_s, best_l = cur_s, cur_l
            else:
                cur_s, cur_l = -1, 0
        if best_l < 2:
            return ":".join(f"{g:x}" for g in groups)
        left = ":".join(f"{g:x}" for g in groups[:best_s])
        right = ":".join(f"{g:x}" for g in groups[best_s + best_l:])
        return f"{left}::{right}"

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}('{self}')"

    @property
    def is_loopback(self) -> bool:
        return ((self._int >> 24) == 127) if self.version == 4 else (self._int == 1)

    @property
    def is_unspecified(self) -> bool:
        return self._int == 0

    @property
    def is_multicast(self) -> bool:
        return ((self._int >> 28) == 0xE) if self.version == 4 else ((self._int >> 120) == 0xFF)

    @property
    def is_link_local(self) -> bool:
        return ((self._int >> 16) == 0xA9FE) if self.version == 4 else ((self._int >> 118) == 0x3FA)

    @property
    def is_private(self) -> bool:
        x = self._int
        if self.version == 4:
            return (
                (x >> 24) == 10
                or (x >> 20) == 0xAC1
                or (x >> 16) == 0xC0A8
                or (x >> 24) == 127
                or (x >> 16) == 0xA9FE
                or (x >> 24) == 0
            )
        return (
            x == 0 or x == 1
            or (x >> 121) == 0x7E
            or (x >> 118) == 0x3FA or (x >> 96) == 0x20010DB8
        )

    @property
    def is_global(self) -> bool:
        if self.version == 4:
            if (self._int >> 22) == (100 << 2 | 1):
                return False
            return not self.is_private and not self.is_multicast and self._int != 0xFFFFFFFF
        return not self.is_private and not self.is_multicast


def _parse_ipv4_int(s: str) -> int:
    if type(s) is not str or not s or not s.isascii():
        raise ValueError("bad ipv4")
    parts = s.split(".")
    if len(parts) != 4:
        raise ValueError("bad ipv4")
    out = 0
    for p in parts:
        if not p or len(p) > 3 or not _digits(p) or (len(p) > 1 and p[0] == "0"):
            raise ValueError("bad ipv4 octet")
        v = int(p)
        if v > 255:
            raise ValueError("bad ipv4 octet")
        out = (out << 8) | v
    return out


def _parse_ipv6_int(s: str) -> int:
    if type(s) is not str or not s or not s.isascii() or "%" in s:
        raise ValueError("bad ipv6")
    if s.count("::") > 1:
        raise ValueError("bad ipv6")
    if "::" in s:
        lpart, rpart = s.split("::")
        lg = lpart.split(":") if lpart else []
        rg = rpart.split(":") if rpart else []
    else:
        lg, rg = s.split(":"), None
    if rg is not None:
        if rg and "." in rg[-1]:
            v4 = _parse_ipv4_int(rg.pop())
            rg.extend((f"{(v4 >> 16) & 0xFFFF:x}", f"{v4 & 0xFFFF:x}"))
        fill = 8 - len(lg) - len(rg)
        if fill < 1:
            raise ValueError("bad ipv6")
        groups = lg + ["0"] * fill + rg
    else:
        if lg and "." in lg[-1]:
            v4 = _parse_ipv4_int(lg.pop())
            lg.extend((f"{(v4 >> 16) & 0xFFFF:x}", f"{v4 & 0xFFFF:x}"))
        if len(lg) != 8:
            raise ValueError("bad ipv6")
        groups = lg
    out = 0
    for g in groups:
        if not g or len(g) > 4 or not all(ch in "0123456789abcdefABCDEF" for ch in g):
            raise ValueError("bad ipv6 group")
        out = (out << 16) | int(g, 16)
    return out


class IPv4Address(_PureIPAddress):
    def __init__(self, addr):
        if isinstance(addr, IPv4Address):
            val = addr._int
        elif type(addr) is int:
            if not (0 <= addr < (1 << 32)):
                raise ValueError("ipv4 int out of range")
            val = addr
        else:
            val = _parse_ipv4_int(addr)
        super().__init__(val, 4)


class IPv6Address(_PureIPAddress):
    def __init__(self, addr):
        if isinstance(addr, IPv6Address):
            val = addr._int
        elif type(addr) is int:
            if not (0 <= addr < (1 << 128)):
                raise ValueError("ipv6 int out of range")
            val = addr
        else:
            val = _parse_ipv6_int(addr)
        super().__init__(val, 6)


class _PureIPNetwork:
    def __init__(self, raw, strict: bool, version: int):
        self.version = version
        maxp = 32 if version == 4 else 128
        self.max_prefixlen = maxp
        addr_cls = IPv4Address if version == 4 else IPv6Address
        if isinstance(raw, tuple) and len(raw) == 2:
            a_int = int(addr_cls(raw[0]))
            plen = raw[1]
            if type(plen) is not int or not (0 <= plen <= maxp):
                raise ValueError("bad prefixlen")
        elif type(raw) is str:
            if "/" in raw:
                host, pstr = raw.split("/", 1)
                if not pstr or not pstr.isascii() or not pstr.isdigit() or (len(pstr) > 1 and pstr[0] == "0"):
                    raise ValueError("bad prefixlen")
                plen = int(pstr)
                if not (0 <= plen <= maxp):
                    raise ValueError("bad prefixlen")
            else:
                host, plen = raw, maxp
            a_int = int(addr_cls(host))
        else:
            raise ValueError("bad network")
        all_ones = (1 << maxp) - 1
        host_bits = maxp - plen
        mask = (all_ones << host_bits) & all_ones
        net_int = a_int & mask
        if strict and net_int != a_int:
            raise ValueError("has host bits set")
        self.prefixlen = plen
        self.network_address = addr_cls(net_int)
        self.broadcast_address = addr_cls(net_int | ((1 << host_bits) - 1))
        self.netmask = addr_cls(mask)
        self.hostmask = addr_cls(all_ones ^ mask)
        self.num_addresses = 1 << host_bits

    def __str__(self) -> str:
        return f"{self.network_address}/{self.prefixlen}"

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}('{self}')"

    def __hash__(self) -> int:
        return hash((self.version, int(self.network_address), self.prefixlen))

    def __eq__(self, other) -> bool:
        return (
            isinstance(other, _PureIPNetwork)
            and self.version == other.version
            and self.network_address == other.network_address
            and self.prefixlen == other.prefixlen
        )

    def __lt__(self, other) -> bool:
        if not isinstance(other, _PureIPNetwork) or self.version != other.version:
            return NotImplemented
        return (int(self.network_address), self.prefixlen) < (int(other.network_address), other.prefixlen)

    def __contains__(self, item) -> bool:
        if isinstance(item, _PureIPAddress) and item.version == self.version:
            return int(self.network_address) <= int(item) <= int(self.broadcast_address)
        return False

    def overlaps(self, other) -> bool:
        return (
            isinstance(other, _PureIPNetwork)
            and self.version == other.version
            and int(self.network_address) <= int(other.broadcast_address)
            and int(other.network_address) <= int(self.broadcast_address)
        )

    def subnet_of(self, other) -> bool:
        if not isinstance(other, _PureIPNetwork) or self.version != other.version:
            raise TypeError("different versions")
        return int(other.network_address) <= int(self.network_address) and int(self.broadcast_address) <= int(other.broadcast_address)

    def supernet_of(self, other) -> bool:
        return other.subnet_of(self)

    @property
    def is_private(self) -> bool:
        return self.network_address.is_private and self.broadcast_address.is_private

    @property
    def is_global(self) -> bool:
        return self.network_address.is_global and self.broadcast_address.is_global

    @property
    def is_loopback(self) -> bool:
        return self.network_address.is_loopback and self.broadcast_address.is_loopback

    @property
    def is_multicast(self) -> bool:
        return self.network_address.is_multicast and self.broadcast_address.is_multicast

    @property
    def is_link_local(self) -> bool:
        return self.network_address.is_link_local and self.broadcast_address.is_link_local

    def hosts(self):
        lo = int(self.network_address)
        hi = int(self.broadcast_address)
        cls = IPv4Address if self.version == 4 else IPv6Address
        if self.num_addresses <= 2:
            for x in range(lo, hi + 1):
                yield cls(x)
        else:
            for x in range(lo + 1, hi):
                yield cls(x)


class IPv4Network(_PureIPNetwork):
    def __init__(self, raw, strict: bool = True):
        super().__init__(raw, strict, 4)


class IPv6Network(_PureIPNetwork):
    def __init__(self, raw, strict: bool = True):
        super().__init__(raw, strict, 6)


class _PureIPInterface:
    def __init__(self, raw, version: int):
        addr_cls = IPv4Address if version == 4 else IPv6Address
        net_cls = IPv4Network if version == 4 else IPv6Network
        if type(raw) is not str:
            raise ValueError("bad interface")
        host = raw.split("/", 1)[0]
        self.ip = addr_cls(host)
        self.network = net_cls(raw, strict=False)
        self.version = version
        self.prefixlen = self.network.prefixlen

    def __str__(self) -> str:
        return f"{self.ip}/{self.prefixlen}"


class _PureIpaddress:
    IPv4Address = IPv4Address
    IPv6Address = IPv6Address
    IPv4Network = IPv4Network
    IPv6Network = IPv6Network

    @staticmethod
    def ip_address(s):
        if isinstance(s, _PureIPAddress):
            return s
        if type(s) is str and ":" in s:
            return IPv6Address(s)
        return IPv4Address(s)

    @staticmethod
    def ip_network(s, strict: bool = True):
        if isinstance(s, _PureIPNetwork):
            return s
        if type(s) is str and ":" in s:
            return IPv6Network(s, strict=strict)
        return IPv4Network(s, strict=strict)

    @staticmethod
    def ip_interface(s):
        if type(s) is str and ":" in s:
            return _PureIPInterface(s, 6)
        return _PureIPInterface(s, 4)

    @staticmethod
    def collapse_addresses(nets):
        items = list(nets)
        if not items:
            return iter(())
        ver = items[0].version
        net_cls = IPv4Network if ver == 4 else IPv6Network
        maxp = 32 if ver == 4 else 128
        intervals = []
        for n in items:
            if isinstance(n, _PureIPAddress):
                v = int(n)
                intervals.append((v, v))
            elif isinstance(n, _PureIPNetwork):
                if n.version != ver:
                    raise TypeError("mixed versions")
                intervals.append((int(n.network_address), int(n.broadcast_address)))
            else:
                raise TypeError("bad item")
        intervals.sort()
        merged = []
        for lo, hi in intervals:
            if merged and lo <= merged[-1][1] + 1:
                if hi > merged[-1][1]:
                    merged[-1] = (merged[-1][0], hi)
            else:
                merged.append((lo, hi))
        out = []
        for lo, hi in merged:
            cur = lo
            while cur <= hi:
                tz = (cur & -cur).bit_length() - 1 if cur > 0 else maxp
                max_span = (hi - cur + 1).bit_length() - 1
                hb = min(tz, max_span)
                out.append(net_cls((cur, maxp - hb), strict=True))
                cur += 1 << hb
        return iter(out)


ipaddress = _PureIpaddress()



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
  "sec-cfn-iam-changeset-diff": "sec-cfn-iam-changeset-diff",
  "sec-cfn-template-param-lint": "sec-cfn-template-param-lint",
  "sec-chaos-blast-radius-cap": "sec-chaos-blast-radius-cap",
  "sec-cidr-route-summarize": "sec-cidr-route-summarize",
  "sec-cidr-vlsm-split-plan": "sec-cidr-vlsm-split-plan",
  "sec-cloudinit-userdata-lint": "sec-cloudinit-userdata-lint",
  "sec-cloudrun-service-yaml": "sec-cloudrun-service-yaml",
  "sec-coredns-corefile-lint": "sec-coredns-corefile-lint",
  "sec-crossplane-xrd-lint": "sec-crossplane-xrd-lint",
  "sec-cue-iac-policy-check": "sec-cue-iac-policy-check",
  "sec-k8s-pdb-disruption-math": "sec-k8s-pdb-disruption-math",
  "sec-k8s-priority-preempt-audit": "sec-k8s-priority-preempt-audit",
  "sec-k8s-probe-timing-audit": "sec-k8s-probe-timing-audit",
  "sec-k8s-spot-fallback-mix": "sec-k8s-spot-fallback-mix",
  "sec-k8s-statefulset-pvc-check": "sec-k8s-statefulset-pvc-check",
  "sec-mtu-mss-tunnel-calc": "sec-mtu-mss-tunnel-calc",
  "sec-nat-port-map-conflict": "sec-nat-port-map-conflict",
  "sec-nginx-upstream-keepalive": "sec-nginx-upstream-keepalive",
  "sec-nixos-flake-lock-audit": "sec-nixos-flake-lock-audit",
  "sec-ntp-chrony-conf-lint": "sec-ntp-chrony-conf-lint"
}
REQ_FIELDS = {
  "sec-cfn-iam-changeset-diff": [
    "changes"
  ],
  "sec-cfn-template-param-lint": [
    "parameters",
    "resources",
    "refs"
  ],
  "sec-chaos-blast-radius-cap": [
    "environment",
    "targets",
    "affected",
    "stop_alarms",
    "prod_approved"
  ],
  "sec-cidr-route-summarize": [
    "cidrs"
  ],
  "sec-cidr-vlsm-split-plan": [
    "supernet",
    "host_counts"
  ],
  "sec-cloudinit-userdata-lint": [
    "header",
    "write_files",
    "ssh_authorized_keys"
  ],
  "sec-cloudrun-service-yaml": [
    "service_spec"
  ],
  "sec-coredns-corefile-lint": [
    "plugins",
    "cache_ttl",
    "upstreams",
    "listener_ip"
  ],
  "sec-crossplane-xrd-lint": [
    "xrd_types",
    "patches"
  ],
  "sec-cue-iac-policy-check": [
    "name",
    "env",
    "replicas",
    "port",
    "cidr"
  ],
  "sec-k8s-pdb-disruption-math": [
    "replicas",
    "min_available",
    "max_unavailable"
  ],
  "sec-k8s-priority-preempt-audit": [
    "classes",
    "pod_class",
    "pod_system"
  ],
  "sec-k8s-probe-timing-audit": [
    "timeout_seconds",
    "period_seconds",
    "startup_period_seconds",
    "startup_failure_threshold",
    "max_cold_start_seconds",
    "liveness_path",
    "readiness_path"
  ],
  "sec-k8s-spot-fallback-mix": [
    "total_replicas",
    "spot_pools",
    "sla_bps"
  ],
  "sec-k8s-statefulset-pvc-check": [
    "sts_service_name",
    "service_name",
    "service_cluster_ip",
    "pvc_storage_class",
    "update_strategy"
  ],
  "sec-mtu-mss-tunnel-calc": [
    "link_mtu",
    "tunnel",
    "outer_ip"
  ],
  "sec-nat-port-map-conflict": [
    "lan_cidrs",
    "forwards"
  ],
  "sec-nginx-upstream-keepalive": [
    "proxy_http_version",
    "connection_header",
    "keepalive",
    "servers"
  ],
  "sec-nixos-flake-lock-audit": [
    "as_of",
    "nodes"
  ],
  "sec-ntp-chrony-conf-lint": [
    "sources",
    "makestep",
    "rtcsync",
    "allow_cidrs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-cfn-iam-changeset-diff": [
    "changes"
  ],
  "sec-cfn-template-param-lint": [
    "getatts",
    "parameters",
    "refs",
    "resources",
    "sub_vars"
  ],
  "sec-chaos-blast-radius-cap": [
    "affected",
    "environment",
    "prod_approved",
    "stop_alarms",
    "targets"
  ],
  "sec-cidr-route-summarize": [
    "allow_host_bits",
    "cidrs"
  ],
  "sec-cidr-vlsm-split-plan": [
    "host_counts",
    "supernet"
  ],
  "sec-cloudinit-userdata-lint": [
    "header",
    "password",
    "ssh_authorized_keys",
    "write_files"
  ],
  "sec-cloudrun-service-yaml": [
    "service_spec"
  ],
  "sec-coredns-corefile-lint": [
    "cache_ttl",
    "listener_ip",
    "plugins",
    "upstreams"
  ],
  "sec-crossplane-xrd-lint": [
    "patches",
    "xrd_types"
  ],
  "sec-cue-iac-policy-check": [
    "cidr",
    "env",
    "name",
    "port",
    "replicas"
  ],
  "sec-k8s-pdb-disruption-math": [
    "max_unavailable",
    "min_available",
    "replicas"
  ],
  "sec-k8s-priority-preempt-audit": [
    "classes",
    "pod_class",
    "pod_system"
  ],
  "sec-k8s-probe-timing-audit": [
    "liveness_path",
    "max_cold_start_seconds",
    "period_seconds",
    "readiness_path",
    "startup_failure_threshold",
    "startup_period_seconds",
    "timeout_seconds"
  ],
  "sec-k8s-spot-fallback-mix": [
    "sla_bps",
    "spot_pools",
    "total_replicas"
  ],
  "sec-k8s-statefulset-pvc-check": [
    "pvc_storage_class",
    "service_cluster_ip",
    "service_name",
    "sts_service_name",
    "update_strategy"
  ],
  "sec-mtu-mss-tunnel-calc": [
    "link_mtu",
    "outer_ip",
    "tunnel"
  ],
  "sec-nat-port-map-conflict": [
    "forwards",
    "lan_cidrs"
  ],
  "sec-nginx-upstream-keepalive": [
    "connection_header",
    "keepalive",
    "proxy_http_version",
    "servers"
  ],
  "sec-nixos-flake-lock-audit": [
    "as_of",
    "nodes"
  ],
  "sec-ntp-chrony-conf-lint": [
    "allow_cidrs",
    "makestep",
    "rtcsync",
    "sources"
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
    ROUTES = {
        "cfn_changeset_diff": "sec-cfn-iam-changeset-diff",
        "cfn_template_param_lint": "sec-cfn-template-param-lint",
        "chaos_blast_radius_cap": "sec-chaos-blast-radius-cap",
        "cidr_route_summarize": "sec-cidr-route-summarize",
        "cidr_vlsm_split_plan": "sec-cidr-vlsm-split-plan",
    }

    def fn_render_cfn_changeset_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("changes",) if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k != "changes":
                return u.inv(tid, "unknown_field")
        ch = d["changes"]
        if not isinstance(ch, list) or not ch or len(ch) > 100:
            return u.inv(tid, "bad_changes")
        stateful = {"AWS::RDS::DBInstance", "AWS::DynamoDB::Table", "AWS::S3::Bucket",
                    "AWS::EFS::FileSystem", "AWS::EC2::Volume", "AWS::ElastiCache::CacheCluster",
                    "AWS::Redshift::Cluster", "AWS::KMS::Key"}
        counts = {"Add": 0, "Modify": 0, "Remove": 0}
        reps, iam = [], []
        for it in ch:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_changes")
            act = it.get("action")
            if not isinstance(act, str) or act not in ("Add", "Modify", "Remove"):
                return u.inv(tid, "bad_action")
            typ, rid = it.get("type"), it.get("id")
            if not isinstance(typ, str) or not typ or len(typ) > 120:
                return u.inv(tid, "bad_changes")
            if not isinstance(rid, str) or not rid or len(rid) > 120:
                return u.inv(tid, "bad_changes")
            rep = it.get("replacement", False)
            if not isinstance(rep, bool):
                return u.inv(tid, "bad_replacement")
            counts[act] += 1
            if rep and typ in stateful:
                reps.append(rid)
            if typ.startswith("AWS::IAM::") or typ.startswith("AWS::EC2::SecurityGroup"):
                iam.append(act + ":" + typ + ":" + rid)
        return {"task_id": tid, "status": "valid", "adds": counts["Add"], "modifies": counts["Modify"],
                "removes": counts["Remove"], "total": len(ch),
                "stateful_replacements": sorted(set(reps)), "iam_sg_changes": sorted(set(iam))}

    def fn_render_cfn_template_param_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("parameters", "resources", "refs") if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in {"parameters", "resources", "refs", "getatts", "sub_vars"}:
                return u.inv(tid, "unknown_field")
        params, resources, refs = d["parameters"], d["resources"], d["refs"]
        getatts, sub_vars = d.get("getatts", []), d.get("sub_vars", [])
        if not isinstance(params, list) or len(params) > 64:
            return u.inv(tid, "bad_parameters")
        pnames, secret_bad = set(), []
        for p in params:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_parameters")
            nm = p.get("name")
            if not isinstance(nm, str) or not nm or len(nm) > 80:
                return u.inv(tid, "bad_parameters")
            if nm in pnames:
                return u.inv(tid, "duplicate_parameter")
            pnames.add(nm)
            noech, sec = p.get("noecho", False), p.get("secret", False)
            if not isinstance(noech, bool) or not isinstance(sec, bool):
                return u.inv(tid, "bad_parameters")
            if sec and not noech:
                secret_bad.append(nm)
        if not isinstance(resources, list) or len(resources) > 200:
            return u.inv(tid, "bad_resources")
        rnames = set()
        for r in resources:
            if not isinstance(r, str) or not r or len(r) > 120:
                return u.inv(tid, "bad_resources")
            if r in rnames:
                return u.inv(tid, "duplicate_resource")
            rnames.add(r)
        if not isinstance(refs, list) or len(refs) > 500:
            return u.inv(tid, "bad_refs")
        resolved = pnames | rnames
        bad_refs = []
        for r in refs:
            if not isinstance(r, str) or not r or len(r) > 120:
                return u.inv(tid, "bad_refs")
            if r not in resolved:
                bad_refs.append(r)
        if not isinstance(getatts, list) or len(getatts) > 500:
            return u.inv(tid, "bad_getatts")
        bad_get = []
        for g in getatts:
            if not isinstance(g, str) or "." not in g or len(g) > 200:
                return u.inv(tid, "bad_getatts")
            rp, ap = g.split(".", 1)
            if not rp or not ap:
                return u.inv(tid, "bad_getatts")
            if rp not in rnames:
                bad_get.append(g)
        if not isinstance(sub_vars, list) or len(sub_vars) > 500:
            return u.inv(tid, "bad_sub_vars")
        bad_sub = []
        for s in sub_vars:
            if not isinstance(s, str) or not s or len(s) > 120:
                return u.inv(tid, "bad_sub_vars")
            if s not in resolved:
                bad_sub.append(s)
        br, bg = sorted(set(bad_refs)), sorted(set(bad_get))
        bs, sb = sorted(set(bad_sub)), sorted(set(secret_bad))
        return {"task_id": tid, "status": "valid", "ok": not (br or bg or bs or sb),
                "unresolved_refs": br, "unresolved_getatts": bg,
                "unresolved_subvars": bs, "secret_noecho_violations": sb}

    def fn_render_chaos_blast_radius_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("environment", "targets", "affected", "stop_alarms", "prod_approved")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in {"environment", "targets", "affected", "stop_alarms", "prod_approved"}:
                return u.inv(tid, "unknown_field")
        env = d["environment"]
        if not isinstance(env, str) or env not in ("prod", "staging", "dev"):
            return u.inv(tid, "bad_input")
        ap = d["prod_approved"]
        if not isinstance(ap, bool):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["targets"], 1, 1000000)
        a = u.int_in(d["affected"], 0, 1000000)
        s = u.int_in(d["stop_alarms"], 0, 1000)
        if t is None or a is None or s is None or a > t:
            return u.inv(tid, "bad_counts")
        radius_ok = a * 5 <= t
        alarms_ok = s >= 1
        approval_ok = (env != "prod") or ap
        return {"task_id": tid, "status": "valid", "blast_radius_ok": radius_ok,
                "stop_alarms_ok": alarms_ok, "approval_ok": approval_ok,
                "compliant": radius_ok and alarms_ok and approval_ok}

    def fn_render_cidr_route_summarize(tid, d, u):
        pass
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("cidrs",) if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in {"cidrs", "allow_host_bits"}:
                return u.inv(tid, "unknown_field")
        allow = d.get("allow_host_bits", False)
        if not isinstance(allow, bool):
            return u.inv(tid, "bad_flag")
        cidrs = d["cidrs"]
        if not isinstance(cidrs, list) or not cidrs or len(cidrs) > 200:
            return u.inv(tid, "bad_cidrs")
        v4, v6, total = [], [], 0
        for s in cidrs:
            if not isinstance(s, str) or not s or len(s) > 60:
                return u.inv(tid, "bad_cidr")
            try:
                net = ipaddress.ip_network(s, strict=not allow)
            except ValueError:
                return u.inv(tid, "bad_cidr")
            if isinstance(net, ipaddress.IPv4Network):
                v4.append(net)
            else:
                v6.append(net)
            total += net.num_addresses
        outs = []
        if v4:
            outs.extend(ipaddress.collapse_addresses(v4))
        if v6:
            outs.extend(ipaddress.collapse_addresses(v6))
        outs.sort(key=lambda n: (n.version, int(n.network_address), n.prefixlen))
        lines = [str(n) for n in outs]
        return {"task_id": tid, "status": "valid", "cidrs": lines,
                "prefix_count": len(lines), "total_addresses": total}

    def fn_render_cidr_vlsm_split_plan(tid, d, u):
        pass
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("supernet", "host_counts") if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in {"supernet", "host_counts"}:
                return u.inv(tid, "unknown_field")
        sup = d["supernet"]
        if not isinstance(sup, str) or not sup or len(sup) > 64:
            return u.inv(tid, "bad_supernet")
        try:
            net = ipaddress.ip_network(sup, strict=True)
        except ValueError:
            return u.inv(tid, "bad_supernet")
        if not isinstance(net, ipaddress.IPv4Network):
            return u.inv(tid, "bad_supernet")
        hosts = d["host_counts"]
        if not isinstance(hosts, list) or not hosts or len(hosts) > 64:
            return u.inv(tid, "bad_hosts")
        vals = []
        for h in hosts:
            v = u.int_in(h, 1, 1 << 20)
            if v is None:
                return u.inv(tid, "bad_hosts")
            vals.append(v)
        total = net.num_addresses
        base0 = int(net.network_address)
        off = 0
        alloc = []
        for i in sorted(range(len(vals)), key=lambda j: (-vals[j], j)):
            h = vals[i]
            size = 4
            while size - 2 < h:
                size <<= 1
            if off + size > total:
                return u.inv(tid, "exceeds_supernet")
            base = base0 + off
            bc = base + size - 1
            plen = 32 - (size.bit_length() - 1)
            alloc.append({
                "cidr": str(ipaddress.IPv4Network((base, plen))),
                "network": str(ipaddress.IPv4Address(base)),
                "usable_start": str(ipaddress.IPv4Address(base + 1)),
                "usable_end": str(ipaddress.IPv4Address(bc - 1)),
                "broadcast": str(ipaddress.IPv4Address(bc)),
                "requested": h, "capacity": size - 2, "slack": size - 2 - h,
            })
            off += size
        return {"task_id": tid, "status": "valid", "allocations": alloc,
                "remaining_ips": total - off}

    RENDER_FNS = {
        "sec-cfn-iam-changeset-diff": fn_render_cfn_changeset_diff,
        "sec-cfn-template-param-lint": fn_render_cfn_template_param_lint,
        "sec-chaos-blast-radius-cap": fn_render_chaos_blast_radius_cap,
        "sec-cidr-route-summarize": fn_render_cidr_route_summarize,
        "sec-cidr-vlsm-split-plan": fn_render_cidr_vlsm_split_plan,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "cloudinit_userdata": "sec-cloudinit-userdata-lint",
        "cloudrun_service": "sec-cloudrun-service-yaml",
        "coredns_corefile": "sec-coredns-corefile-lint",
        "crossplane_xrd": "sec-crossplane-xrd-lint",
        "cue_iac_policy": "sec-cue-iac-policy-check",
    }

    def fn_render_cloudinit(tid, d, u):
        req = ("header", "write_files", "ssh_authorized_keys")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        header = d.get("header")
        if not isinstance(header, str) or header.strip() != "#cloud-config":
            return u.inv(tid, "bad_header")
        wf = d.get("write_files")
        if not isinstance(wf, list) or len(wf) == 0:
            return u.inv(tid, "bad_write_files")
        for item in wf:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_write_files")
            path = item.get("path")
            mode = item.get("permissions")
            if not isinstance(path, str) or len(path) == 0 or path[0] != "/":
                return u.inv(tid, "bad_write_files")
            if not isinstance(mode, str) or len(mode) not in (3, 4):
                return u.inv(tid, "bad_permissions")
            for ch in mode:
                if ch < "0" or ch > "7":
                    return u.inv(tid, "bad_permissions")
            if len(mode) == 4 and mode[0] != "0":
                return u.inv(tid, "bad_permissions")
            val = 0
            for ch in mode:
                val = val * 8 + (ord(ch) - 48)
            if val > 511 or (val & 2) != 0:
                return u.inv(tid, "bad_permissions")
        keys = d.get("ssh_authorized_keys")
        if not isinstance(keys, list) or len(keys) == 0:
            return u.inv(tid, "bad_ssh_key")
        kinds = ("ssh-ed25519", "ssh-rsa", "ecdsa-sha2-nistp256", "ecdsa-sha2-nistp384", "ecdsa-sha2-nistp521")
        b64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
        for key in keys:
            if not isinstance(key, str) or "\n" in key or "\r" in key or len(key) > 4096:
                return u.inv(tid, "bad_ssh_key")
            if "PRIVATE KEY" in key:
                return u.inv(tid, "bad_ssh_key")
            parts = key.split()
            if len(parts) < 2 or parts[0] not in kinds:
                return u.inv(tid, "bad_ssh_key")
            tok = parts[1]
            if len(tok) < 8 or len(tok) > 4096:
                return u.inv(tid, "bad_ssh_key")
            for ch in tok:
                if ch not in b64:
                    return u.inv(tid, "bad_ssh_key")
        pw = d.get("password")
        if pw is not None:
            if not isinstance(pw, str) or pw != "":
                return u.inv(tid, "plaintext_password")
        return {"task_id": tid, "status": "valid", "write_file_count": len(wf), "ssh_key_count": len(keys)}

    def fn_render_cloudrun(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["service_spec"])
        if set(d) - {"service_spec"}:
            return u.inv(tid, "bad_spec")
        raw = d.get("service_spec")
        if raw is None:
            return u.need(tid, ["service_spec"])
        if not isinstance(raw, str) or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_spec")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p:
                continue
            if "=" not in p:
                return u.inv(tid, "bad_spec")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or k in kv:
                return u.inv(tid, "bad_spec")
            kv[k] = v
        req = ("containerConcurrency", "minScale", "maxScale", "cpuThrottling", "startupProbe", "livenessProbe", "vpcEgress")
        if any(k not in kv for k in req):
            return u.inv(tid, "bad_spec")
        for nk in ("containerConcurrency", "minScale", "maxScale"):
            if not (kv[nk].isascii() and kv[nk].isdigit()):
                return u.inv(tid, "bad_scale")
        cc, mn, mx = int(kv["containerConcurrency"]), int(kv["minScale"]), int(kv["maxScale"])
        if not (1 <= cc <= 1000):
            return u.inv(tid, "bad_concurrency")
        if not (0 <= mn <= 1000 and 1 <= mx <= 1000):
            return u.inv(tid, "bad_scale")
        if mn > mx:
            return u.inv(tid, "scale_order")
        bmap = {}
        for bk in ("cpuThrottling", "startupProbe", "livenessProbe"):
            lv_s = kv[bk].lower()
            if lv_s not in ("true", "false"):
                return u.inv(tid, "bad_flag")
            bmap[bk] = lv_s == "true"
        eg = kv["vpcEgress"]
        if eg not in ("private-ranges-only", "all-traffic"):
            return u.inv(tid, "bad_vpc")
        if mn > 0 and bmap["cpuThrottling"]:
            return u.inv(tid, "throttle_conflict")
        if not bmap["livenessProbe"]:
            return u.inv(tid, "missing_probe")
        return {"task_id": tid, "status": "valid", "concurrency": cc, "min_scale": mn, "max_scale": mx, "vpc_private_only": eg == "private-ranges-only"}

    def fn_render_coredns(tid, d, u):
        pass
        req = ("plugins", "cache_ttl", "upstreams", "listener_ip")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        plugins = d.get("plugins")
        if not isinstance(plugins, list) or len(plugins) == 0:
            return u.inv(tid, "bad_plugins")
        seen = set()
        for p in plugins:
            if not isinstance(p, str) or len(p) == 0 or len(p) > 64:
                return u.inv(tid, "bad_plugins")
            seen.add(p)
        for needp in ("loop", "ready", "health", "cache"):
            if needp not in seen:
                return u.inv(tid, "missing_plugin")
        ttl = u.int_in(d.get("cache_ttl"), 0, 300)
        if ttl is None:
            return u.inv(tid, "bad_ttl")
        ups = d.get("upstreams")
        if not isinstance(ups, list) or len(ups) == 0:
            return u.inv(tid, "bad_upstream")
        listener = d.get("listener_ip")
        if not isinstance(listener, str) or len(listener) > 64:
            return u.inv(tid, "bad_listener")
        try:
            lip = ipaddress.ip_address(listener)
        except Exception:
            return u.inv(tid, "bad_listener")
        if lip.is_unspecified:
            return u.inv(tid, "bad_listener")
        up_ips = []
        for up in ups:
            if not isinstance(up, str) or len(up) == 0 or len(up) > 128:
                return u.inv(tid, "bad_upstream")
            ip = None
            try:
                ip = ipaddress.ip_address(up)
            except Exception:
                parts = up.split(":")
                if len(parts) == 2 and 0 < len(parts[1]) <= 5:
                    okd = True
                    for ch in parts[1]:
                        if ch < "0" or ch > "9":
                            okd = False
                    if okd:
                        pnum = int(parts[1])
                        if 1 <= pnum <= 65535:
                            try:
                                ip = ipaddress.ip_address(parts[0])
                            except Exception:
                                ip = None
                if ip is None:
                    return u.inv(tid, "bad_upstream")
            if ip.is_unspecified:
                return u.inv(tid, "bad_upstream")
            up_ips.append(ip)
        for ip in up_ips:
            if ip == lip:
                return u.inv(tid, "self_forward_loop")
        return {"task_id": tid, "status": "valid", "plugin_count": len(plugins), "upstream_count": len(ups), "cache_ttl": ttl}

    def fn_render_xrd(tid, d, u):
        req = ("xrd_types", "patches")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        xt = d.get("xrd_types")
        if not isinstance(xt, list) or len(xt) == 0:
            return u.inv(tid, "bad_schema")
        paths = set()
        kinds = ("string", "integer", "number", "boolean", "object", "array")
        for item in xt:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_schema")
            path = item.get("path")
            typ = item.get("type")
            if not isinstance(path, str) or len(path) == 0 or len(path) > 128:
                return u.inv(tid, "bad_schema")
            segs = path.split(".")
            if len(segs) < 2 or segs[0] not in ("spec", "status"):
                return u.inv(tid, "bad_schema")
            for sg in segs:
                if len(sg) == 0:
                    return u.inv(tid, "bad_schema")
            if not isinstance(typ, str) or typ not in kinds:
                return u.inv(tid, "bad_type")
            if path in paths:
                return u.inv(tid, "dup_path")
            paths.add(path)
        patches = d.get("patches")
        if not isinstance(patches, list) or len(patches) == 0:
            return u.inv(tid, "bad_patch")
        for p in patches:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_patch")
            fr = p.get("from")
            to = p.get("to")
            if not isinstance(fr, str) or not isinstance(to, str):
                return u.inv(tid, "bad_patch")
            if len(fr) == 0 or len(to) == 0 or len(fr) > 128 or len(to) > 128:
                return u.inv(tid, "bad_patch")
            for pp in (fr, to):
                segs = pp.split(".")
                if len(segs) < 2 or segs[0] not in ("spec", "status"):
                    return u.inv(tid, "bad_patch")
                for sg in segs:
                    if len(sg) == 0:
                        return u.inv(tid, "bad_patch")
            if fr not in paths:
                return u.inv(tid, "unknown_field_path")
        return {"task_id": tid, "status": "valid", "field_count": len(xt), "patch_count": len(patches)}

    def fn_render_cue(tid, d, u):
        pass
        req = ("name", "env", "replicas", "port", "cidr")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        name = d.get("name")
        if not isinstance(name, str) or len(name) == 0 or len(name) > 63:
            return u.inv(tid, "bad_name")
        for ch in name:
            if not ((ch >= "a" and ch <= "z") or (ch >= "A" and ch <= "Z") or (ch >= "0" and ch <= "9") or ch in "-_."):
                return u.inv(tid, "bad_name")
        env = d.get("env")
        if not isinstance(env, str) or env not in ("dev", "staging", "prod"):
            return u.inv(tid, "bad_env")
        reps = u.int_in(d.get("replicas"), 1, 1000)
        if reps is None:
            return u.inv(tid, "bad_replicas")
        port = d.get("port")
        if not isinstance(port, str) or len(port) == 0 or len(port) > 5:
            return u.inv(tid, "bad_port")
        for ch in port:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_port")
        pnum = int(port)
        if pnum < 1 or pnum > 65535:
            return u.inv(tid, "bad_port")
        cidr = d.get("cidr")
        if not isinstance(cidr, str) or len(cidr) == 0 or len(cidr) > 64:
            return u.inv(tid, "bad_cidr")
        try:
            net = ipaddress.ip_network(cidr, strict=True)
        except Exception:
            return u.inv(tid, "bad_cidr")
        if net.prefixlen == 0:
            return u.inv(tid, "bad_cidr")
        return {"task_id": tid, "status": "valid", "replica_count": reps, "port_num": pnum}

    RENDER_FNS = {
        "sec-cloudinit-userdata-lint": fn_render_cloudinit,
        "sec-cloudrun-service-yaml": fn_render_cloudrun,
        "sec-coredns-corefile-lint": fn_render_coredns,
        "sec-crossplane-xrd-lint": fn_render_xrd,
        "sec-cue-iac-policy-check": fn_render_cue,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pdb_math": "sec-k8s-pdb-disruption-math",
        "priority_audit": "sec-k8s-priority-preempt-audit",
        "probe_audit": "sec-k8s-probe-timing-audit",
        "spot_mix": "sec-k8s-spot-fallback-mix",
        "sts_pvc": "sec-k8s-statefulset-pvc-check",
    }

    def fn_render_pdb(tid, d, u):
        req = ("replicas", "min_available", "max_unavailable")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        r = u.int_in(d.get("replicas"), 1, 1000000)
        mn = u.int_in(d.get("min_available"), 0, 1000000)
        mx = u.int_in(d.get("max_unavailable"), 0, 1000000)
        if r is None or mn is None or mx is None:
            return u.inv(tid, "bad_int")
        h = r - mn
        if h < 0:
            h = 0
        safe = (mn < r) or (mx >= 1)
        return {"task_id": tid, "status": "valid", "safe": safe, "min_headroom": h, "deadlock": not safe}

    def fn_render_priority(tid, d, u):
        req = ("classes", "pod_class", "pod_system")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        classes = d.get("classes")
        if not isinstance(classes, list) or len(classes) == 0:
            return u.inv(tid, "bad_classes")
        by_name = {}
        prios = []
        nonpreempt = 0
        for c in classes:
            if not isinstance(c, dict) or any(k not in c for k in ("name", "pri", "sys", "batch", "preempt")):
                return u.inv(tid, "bad_class")
            nm = u.str_id(c.get("name"), 80)
            pr = u.int_in(c.get("pri"), 0, 1000000)
            sy = c.get("sys")
            ba = c.get("batch")
            pe = c.get("preempt")
            if nm is None or pr is None or type(sy) is not bool or type(ba) is not bool or type(pe) is not bool or nm in by_name:
                return u.inv(tid, "bad_class")
            by_name[nm] = sy
            prios.append(pr)
            if ba and not pe:
                nonpreempt += 1
        pc = u.str_id(d.get("pod_class"), 80)
        ps = d.get("pod_system")
        if pc is None or type(ps) is not bool or pc not in by_name:
            return u.inv(tid, "bad_pod")
        seen = set()
        dups = set()
        for pr in prios:
            if pr in seen:
                dups.add(pr)
            else:
                seen.add(pr)
        dup_count = len(dups)
        abuse = 1 if (not ps) and (by_name[pc] or pc == "system-cluster-critical") else 0
        safe = abuse == 0 and dup_count == 0 and nonpreempt == 0
        return {
            "task_id": tid, "status": "valid", "abuse_count": abuse,
            "duplicate_priority_count": dup_count, "nonpreempt_batch_count": nonpreempt, "safe": safe,
        }

    def fn_render_probe(tid, d, u):
        req = (
            "timeout_seconds", "period_seconds", "startup_period_seconds",
            "startup_failure_threshold", "max_cold_start_seconds", "liveness_path", "readiness_path",
        )
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        ts = u.int_in(d.get("timeout_seconds"), 1, 3600)
        ps = u.int_in(d.get("period_seconds"), 1, 3600)
        sp = u.int_in(d.get("startup_period_seconds"), 1, 3600)
        sf = u.int_in(d.get("startup_failure_threshold"), 1, 10000)
        mc = u.int_in(d.get("max_cold_start_seconds"), 0, 1000000)
        lp = u.str_id(d.get("liveness_path"), 80)
        rp = u.str_id(d.get("readiness_path"), 80)
        if ts is None or ps is None or sp is None or sf is None or mc is None or lp is None or rp is None:
            return u.inv(tid, "bad_field")
        timeout_ok = ts < ps
        budget = sp * sf
        startup_ok = budget >= mc
        paths_distinct = lp != rp
        safe = timeout_ok and startup_ok and paths_distinct
        return {
            "task_id": tid, "status": "valid", "timeout_ok": timeout_ok,
            "startup_budget": budget, "startup_ok": startup_ok, "paths_distinct": paths_distinct, "safe": safe,
        }

    def fn_render_spot(tid, d, u):
        req = ("total_replicas", "spot_pools", "sla_bps")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        total = u.int_in(d.get("total_replicas"), 1, 100000)
        pools = u.int_in(d.get("spot_pools"), 1, 100)
        sla = u.int_in(d.get("sla_bps"), 1, 10000)
        if total is None or pools is None or sla is None:
            return u.inv(tid, "bad_int")
        required_min = (total * sla + 9999) // 10000
        allowed_loss = total - required_min
        max_spot = allowed_loss * pools
        if max_spot > total:
            max_spot = total
        od_base = total - max_spot
        spot_replicas = total - od_base
        worst_pool = (spot_replicas + pools - 1) // pools
        worst_surviving = total - worst_pool
        meets_sla = worst_surviving * 10000 >= total * sla
        safe = meets_sla and pools >= 2
        return {
            "task_id": tid, "status": "valid", "od_base": od_base, "spot_replicas": spot_replicas,
            "worst_pool": worst_pool, "worst_surviving": worst_surviving, "meets_sla": meets_sla, "safe": safe,
        }

    def fn_render_sts(tid, d, u):
        req = ("sts_service_name", "service_name", "service_cluster_ip", "pvc_storage_class", "update_strategy")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        ss = u.str_id(d.get("sts_service_name"), 80)
        sn = u.str_id(d.get("service_name"), 80)
        cip = u.str_id(d.get("service_cluster_ip"), 80)
        sc = u.str_id(d.get("pvc_storage_class"), 80)
        us = u.str_id(d.get("update_strategy"), 80)
        if ss is None or sn is None or cip is None or sc is None or us is None:
            return u.inv(tid, "bad_str")
        headless_ok = sn == ss and cip == "None"
        pvc_ok = sc not in ("unset", "none", "-")
        strategy_ok = us == "OrderedReady"
        safe = headless_ok and pvc_ok and strategy_ok
        return {
            "task_id": tid, "status": "valid", "headless_ok": headless_ok,
            "pvc_ok": pvc_ok, "strategy_ok": strategy_ok, "safe": safe,
        }

    RENDER_FNS = {
        "sec-k8s-pdb-disruption-math": fn_render_pdb,
        "sec-k8s-priority-preempt-audit": fn_render_priority,
        "sec-k8s-probe-timing-audit": fn_render_probe,
        "sec-k8s-spot-fallback-mix": fn_render_spot,
        "sec-k8s-statefulset-pvc-check": fn_render_sts,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "mtu_mss_tunnel": "sec-mtu-mss-tunnel-calc",
        "nat_port_map_conflict": "sec-nat-port-map-conflict",
        "nginx_upstream_keepalive": "sec-nginx-upstream-keepalive",
        "nixos_flake_lock_audit": "sec-nixos-flake-lock-audit",
        "ntp_chrony_conf_lint": "sec-ntp-chrony-conf-lint",
    }

    def fn_render_mtu_mss(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("link_mtu", "tunnel", "outer_ip")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        link_mtu = u.int_in(d["link_mtu"], 1280, 65535)
        if link_mtu is None:
            return u.inv(tid, "bad_link_mtu")
        tunnel = u.str_id(d["tunnel"], 20)
        if tunnel not in ("wireguard", "gre", "vxlan", "ipsec"):
            return u.inv(tid, "bad_tunnel")
        outer_ip = u.str_id(d["outer_ip"], 8)
        if outer_ip not in ("v4", "v6"):
            return u.inv(tid, "bad_outer_ip")
        table = {"wireguard": 40, "gre": 4, "vxlan": 30, "ipsec": 42}
        overhead = (20 if outer_ip == "v4" else 40) + table[tunnel]
        inner_mtu = link_mtu - overhead
        if inner_mtu < 68:
            return u.inv(tid, "mtu_too_small")
        tcp_mss = inner_mtu - 40
        if tcp_mss < 536:
            return u.inv(tid, "mss_too_small")
        return {"task_id": tid, "status": "valid", "overhead_bytes": overhead, "inner_mtu": inner_mtu, "tcp_mss": tcp_mss}

    def fn_render_nat(tid, d, u):
        pass
        if not isinstance(d, dict):
            d = {}
        req = ("lan_cidrs", "forwards")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        cidrs = d["lan_cidrs"]
        if not isinstance(cidrs, list) or not (1 <= len(cidrs) <= 64):
            return u.inv(tid, "bad_lan_cidrs")
        nets = []
        for c in cidrs:
            if not isinstance(c, str) or "/" not in c:
                return u.inv(tid, "bad_lan_cidrs")
            try:
                nets.append(ipaddress.ip_network(c, strict=False))
            except Exception:
                return u.inv(tid, "bad_lan_cidrs")
        fwds = d["forwards"]
        if not isinstance(fwds, list) or not (1 <= len(fwds) <= 200):
            return u.inv(tid, "bad_forwards")
        occupied = {}
        total_ports = 0
        for item in fwds:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_forward_entry")
            for k in ("vip", "proto", "p0", "p1", "target"):
                if k not in item or item[k] is None:
                    return u.inv(tid, "bad_forward_entry")
            vip_s = item["vip"]
            target_s = item["target"]
            if not isinstance(vip_s, str) or not isinstance(target_s, str):
                return u.inv(tid, "bad_forward_entry")
            try:
                vip = ipaddress.ip_address(vip_s)
            except Exception:
                return u.inv(tid, "bad_forward_entry")
            proto = u.str_id(item["proto"], 8)
            if proto not in ("tcp", "udp"):
                return u.inv(tid, "bad_forward_entry")
            p0 = u.int_in(item["p0"], 1, 65535)
            p1 = u.int_in(item["p1"], 1, 65535)
            if p0 is None or p1 is None or p0 > p1:
                return u.inv(tid, "bad_port_range")
            try:
                target = ipaddress.ip_address(target_s)
            except Exception:
                return u.inv(tid, "bad_forward_entry")
            inside = False
            for net in nets:
                if target.version != net.version or target not in net:
                    continue
                if target.version == 4 and net.prefixlen <= 30:
                    if target == net.network_address or target == net.broadcast_address:
                        continue
                elif target.version == 6 and net.prefixlen < 127:
                    if target == net.network_address:
                        continue
                inside = True
                break
            if not inside:
                return u.inv(tid, "target_outside_lan")
            key = (str(vip), proto)
            intervals = occupied.setdefault(key, [])
            for a, b in intervals:
                if p0 <= b and a <= p1:
                    return u.inv(tid, "port_collision")
            intervals.append((p0, p1))
            total_ports += p1 - p0 + 1
        return {"task_id": tid, "status": "valid", "forward_count": len(fwds), "lan_cidr_count": len(nets), "assigned_port_count": total_ports}

    def fn_render_nginx(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("proxy_http_version", "connection_header", "keepalive", "servers")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        ver = u.str_id(d["proxy_http_version"], 8)
        if ver != "1.1":
            return u.inv(tid, "bad_http_version")
        conn = d["connection_header"]
        if not isinstance(conn, str):
            return u.inv(tid, "bad_connection_header")
        if conn != "":
            return u.inv(tid, "connection_not_cleared")
        ka = u.int_in(d["keepalive"], 1, 1024)
        if ka is None:
            return u.inv(tid, "bad_keepalive")
        servers = d["servers"]
        if not isinstance(servers, list) or not (1 <= len(servers) <= 256):
            return u.inv(tid, "bad_servers")
        parsed = []
        for s in servers:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_server")
            if "max_fails" not in s or "fail_timeout" not in s:
                return u.inv(tid, "bad_server")
            if s["max_fails"] is None or s["fail_timeout"] is None:
                return u.inv(tid, "bad_server")
            mf = u.int_in(s["max_fails"], 0, 100)
            ft = u.int_in(s["fail_timeout"], 1, 600)
            if mf is None or ft is None:
                return u.inv(tid, "bad_server")
            parsed.append((mf, ft))
        if ka > len(parsed) * 64:
            return u.inv(tid, "keepalive_too_large")
        return {"task_id": tid, "status": "valid", "keepalive": ka, "server_count": len(parsed), "total_fail_timeout": sum(x[1] for x in parsed)}

    def fn_render_flake(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("as_of", "nodes")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        nodes = d["nodes"]
        if not isinstance(nodes, list) or not (1 <= len(nodes) <= 200):
            return u.inv(tid, "bad_nodes")
        seen = set()
        recs = []
        for n in nodes:
            if not isinstance(n, dict):
                return u.inv(tid, "bad_node")
            if "ref" not in n or "url" not in n or "date" not in n:
                return u.inv(tid, "bad_node")
            if n["ref"] is None or n["url"] is None or n["date"] is None:
                return u.inv(tid, "bad_node")
            ref = u.str_id(n["ref"], 80)
            if ref is None or ref in seen:
                return u.inv(tid, "bad_node")
            url = u.str_id(n["url"], 200)
            if url is None or len(url) <= 8 or any(ch.isspace() for ch in url):
                return u.inv(tid, "bad_node")
            dt = u.parse_date(n["date"])
            if dt is None:
                return u.inv(tid, "bad_node")
            follows = n.get("follows", "")
            if not isinstance(follows, str):
                return u.inv(tid, "bad_node")
            if follows != "":
                f = u.str_id(follows, 80)
                if f is None:
                    return u.inv(tid, "bad_node")
                follows = f
            seen.add(ref)
            recs.append((ref, url, dt, follows))
        for ref, url, dt, follows in recs:
            if follows != "" and follows not in seen:
                return u.inv(tid, "bad_follows")
            if not url.startswith("https://"):
                return u.inv(tid, "non_https_url")
            if (as_of - dt).days > 180:
                return u.inv(tid, "stale_lock")
        nix = 0
        max_age = 0
        for ref, url, dt, follows in recs:
            if follows == "" and ref.lower().startswith("nixpkgs"):
                nix += 1
            age = (as_of - dt).days
            if age > max_age:
                max_age = age
        if nix > 1:
            return u.inv(tid, "duplicate_nixpkgs")
        return {"task_id": tid, "status": "valid", "node_count": len(recs), "nixpkgs_trees": nix, "max_age_days": max_age}

    def fn_render_chrony(tid, d, u):
        pass
        if not isinstance(d, dict):
            d = {}
        req = ("sources", "makestep", "rtcsync", "allow_cidrs")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        sources = d["sources"]
        if not isinstance(sources, list) or not (1 <= len(sources) <= 64):
            return u.inv(tid, "bad_sources")
        addrs = []
        for line in sources:
            if not isinstance(line, str):
                return u.inv(tid, "bad_sources")
            toks = line.split()
            if len(toks) < 3:
                return u.inv(tid, "bad_sources")
            if toks[0] not in ("pool", "server"):
                return u.inv(tid, "bad_sources")
            addr = toks[1]
            if not addr or addr.startswith("-"):
                return u.inv(tid, "bad_sources")
            if "iburst" not in toks[2:]:
                return u.inv(tid, "missing_iburst")
            norm = addr.lower().rstrip(".")
            if not norm:
                return u.inv(tid, "bad_sources")
            addrs.append(norm)
        if len(set(addrs)) != len(addrs):
            return u.inv(tid, "duplicate_source")
        if len(set(addrs)) < 4:
            return u.inv(tid, "insufficient_sources")
        ms = d["makestep"]
        if not isinstance(ms, str):
            return u.inv(tid, "bad_makestep")
        parts = ms.split()
        if len(parts) != 2:
            return u.inv(tid, "bad_makestep")
        if not all("0" <= ch <= "9" for ch in parts[0]) or not all("0" <= ch <= "9" for ch in parts[1]):
            return u.inv(tid, "bad_makestep")
        thr = int(parts[0])
        lim = int(parts[1])
        if thr < 1 or thr > 10 or lim < 1 or lim > 10:
            return u.inv(tid, "makestep_unbounded")
        rt = d["rtcsync"]
        if not isinstance(rt, bool):
            return u.inv(tid, "bad_rtcsync")
        if rt is not True:
            return u.inv(tid, "rtcsync_missing")
        allows = d["allow_cidrs"]
        if not isinstance(allows, list) or not (1 <= len(allows) <= 64):
            return u.inv(tid, "bad_allow_cidrs")
        allow_count = 0
        for c in allows:
            if not isinstance(c, str) or "/" not in c:
                return u.inv(tid, "bad_allow_cidrs")
            try:
                net = ipaddress.ip_network(c, strict=False)
            except Exception:
                return u.inv(tid, "bad_allow_cidrs")
            if net.prefixlen == 0 or (net.version == 4 and net.prefixlen < 8) or (net.version == 6 and net.prefixlen < 16):
                return u.inv(tid, "allow_too_broad")
            allow_count += 1
        return {"task_id": tid, "status": "valid", "source_count": len(addrs), "allow_count": allow_count, "makestep_threshold": thr, "makestep_limit": lim}

    RENDER_FNS = {
        "sec-mtu-mss-tunnel-calc": fn_render_mtu_mss,
        "sec-nat-port-map-conflict": fn_render_nat,
        "sec-nginx-upstream-keepalive": fn_render_nginx,
        "sec-nixos-flake-lock-audit": fn_render_flake,
        "sec-ntp-chrony-conf-lint": fn_render_chrony,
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
