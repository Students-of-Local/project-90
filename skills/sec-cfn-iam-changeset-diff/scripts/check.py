#!/usr/bin/env python3
"""Clean-room independent verifier for sec-cfn-iam-changeset-diff."""
from __future__ import annotations
import re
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

    def fn_check_cfn_changeset_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = []
        for f in ("changes",):
            if f not in d:
                need.append(f)
        if need:
            return u.need(tid, need)
        for k in d.keys():
            if k != "changes":
                return u.inv(tid, "unknown_field")
        lst = d["changes"]
        if type(lst) is not list or len(lst) < 1 or len(lst) > 100:
            return u.inv(tid, "bad_changes")
        stateful = frozenset(("AWS::RDS::DBInstance", "AWS::DynamoDB::Table", "AWS::S3::Bucket",
                              "AWS::EFS::FileSystem", "AWS::EC2::Volume", "AWS::ElastiCache::CacheCluster",
                              "AWS::Redshift::Cluster", "AWS::KMS::Key"))
        a = m = r = 0
        reps, iam = [], []
        for it in lst:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_changes")
            act = it.get("action")
            if type(act) is not str or act not in ("Add", "Modify", "Remove"):
                return u.inv(tid, "bad_action")
            typ, rid = it.get("type"), it.get("id")
            if type(typ) is not str or len(typ) == 0 or len(typ) > 120:
                return u.inv(tid, "bad_changes")
            if type(rid) is not str or len(rid) == 0 or len(rid) > 120:
                return u.inv(tid, "bad_changes")
            rep = it.get("replacement", False)
            if type(rep) is not bool:
                return u.inv(tid, "bad_replacement")
            if act == "Add":
                a += 1
            elif act == "Modify":
                m += 1
            else:
                r += 1
            if rep and typ in stateful:
                reps.append(rid)
            if typ.startswith("AWS::IAM::") or typ.startswith("AWS::EC2::SecurityGroup"):
                iam.append(act + ":" + typ + ":" + rid)
        return {"task_id": tid, "status": "valid", "adds": a, "modifies": m, "removes": r,
                "total": len(lst), "stateful_replacements": sorted(set(reps)),
                "iam_sg_changes": sorted(set(iam))}

    def fn_check_cfn_template_param_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [f for f in ("parameters", "resources", "refs") if f not in d]
        if need:
            return u.need(tid, need)
        allowed = {"parameters", "resources", "refs", "getatts", "sub_vars"}
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        params, resources, refs = d["parameters"], d["resources"], d["refs"]
        getatts, sub_vars = d.get("getatts", []), d.get("sub_vars", [])
        if type(params) is not list or len(params) > 64:
            return u.inv(tid, "bad_parameters")
        pnames, secret_bad = set(), []
        for p in params:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_parameters")
            nm = p.get("name")
            if type(nm) is not str or len(nm) == 0 or len(nm) > 80:
                return u.inv(tid, "bad_parameters")
            if nm in pnames:
                return u.inv(tid, "duplicate_parameter")
            pnames.add(nm)
            noech, sec = p.get("noecho", False), p.get("secret", False)
            if type(noech) is not bool or type(sec) is not bool:
                return u.inv(tid, "bad_parameters")
            if sec and not noech:
                secret_bad.append(nm)
        if type(resources) is not list or len(resources) > 200:
            return u.inv(tid, "bad_resources")
        rnames = set()
        for r in resources:
            if type(r) is not str or len(r) == 0 or len(r) > 120:
                return u.inv(tid, "bad_resources")
            if r in rnames:
                return u.inv(tid, "duplicate_resource")
            rnames.add(r)
        if type(refs) is not list or len(refs) > 500:
            return u.inv(tid, "bad_refs")
        resolved = set(pnames) | set(rnames)
        bad_refs = []
        for r in refs:
            if type(r) is not str or len(r) == 0 or len(r) > 120:
                return u.inv(tid, "bad_refs")
            if r not in resolved:
                bad_refs.append(r)
        if type(getatts) is not list or len(getatts) > 500:
            return u.inv(tid, "bad_getatts")
        bad_get = []
        for g in getatts:
            if type(g) is not str or g.count(".") < 1 or len(g) > 200:
                return u.inv(tid, "bad_getatts")
            rp, ap = g.split(".", 1)
            if rp == "" or ap == "":
                return u.inv(tid, "bad_getatts")
            if rp not in rnames:
                bad_get.append(g)
        if type(sub_vars) is not list or len(sub_vars) > 500:
            return u.inv(tid, "bad_sub_vars")
        bad_sub = []
        for s in sub_vars:
            if type(s) is not str or len(s) == 0 or len(s) > 120:
                return u.inv(tid, "bad_sub_vars")
            if s not in resolved:
                bad_sub.append(s)
        br, bg = sorted(set(bad_refs)), sorted(set(bad_get))
        bs, sb = sorted(set(bad_sub)), sorted(set(secret_bad))
        return {"task_id": tid, "status": "valid", "ok": not (br or bg or bs or sb),
                "unresolved_refs": br, "unresolved_getatts": bg,
                "unresolved_subvars": bs, "secret_noecho_violations": sb}

    def fn_check_chaos_blast_radius_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("environment", "targets", "affected", "stop_alarms", "prod_approved")
        need = [f for f in req if f not in d]
        if need:
            return u.need(tid, need)
        allowed = {"environment", "targets", "affected", "stop_alarms", "prod_approved"}
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        env = d["environment"]
        if type(env) is not str or env not in ("prod", "staging", "dev"):
            return u.inv(tid, "bad_input")
        ap = d["prod_approved"]
        if type(ap) is not bool:
            return u.inv(tid, "bad_input")
        t = u.int_in(d["targets"], 1, 1000000)
        a = u.int_in(d["affected"], 0, 1000000)
        s = u.int_in(d["stop_alarms"], 0, 1000)
        if t is None or a is None or s is None or a > t:
            return u.inv(tid, "bad_counts")
        r = (a * 100) <= (t * 20)
        al = s > 0
        ap_ok = env != "prod" or ap is True
        return {"task_id": tid, "status": "valid", "blast_radius_ok": r,
                "stop_alarms_ok": al, "approval_ok": ap_ok,
                "compliant": r and al and ap_ok}

    def fn_check_cidr_route_summarize(tid, d, u):
        pass
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [f for f in ("cidrs",) if f not in d]
        if need:
            return u.need(tid, need)
        allowed = {"cidrs", "allow_host_bits"}
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        allow = d.get("allow_host_bits", False)
        if type(allow) is not bool:
            return u.inv(tid, "bad_flag")
        cidrs = d["cidrs"]
        if type(cidrs) is not list or len(cidrs) < 1 or len(cidrs) > 200:
            return u.inv(tid, "bad_cidrs")
        v4, v6, total = [], [], 0
        for s in cidrs:
            if type(s) is not str or len(s) == 0 or len(s) > 60:
                return u.inv(tid, "bad_cidr")
            try:
                net = ipaddress.ip_network(s, strict=not allow)
            except ValueError:
                return u.inv(tid, "bad_cidr")
            if net.version == 4:
                v4.append(net)
            else:
                v6.append(net)
            total += net.num_addresses

        def summarize(nets, version):
            if not nets:
                return []
            width = 32 if version == 4 else 128
            spans = sorted((int(n.network_address), int(n.broadcast_address) + 1) for n in nets)
            merged = []
            for a, b in spans:
                if merged and a <= merged[-1][1]:
                    if b > merged[-1][1]:
                        merged[-1][1] = b
                else:
                    merged.append([a, b])
            res = []
            for a, b in merged:
                cur = a
                while cur < b:
                    rem = b - cur
                    if cur == 0:
                        size = 1 << (rem.bit_length() - 1)
                    else:
                        size = cur & -cur
                        while size > rem:
                            size >>= 1
                    plen = width - (size.bit_length() - 1)
                    res.append(ipaddress.IPv4Network((cur, plen)) if version == 4
                               else ipaddress.IPv6Network((cur, plen)))
                    cur += size
            return res

        outs = summarize(v4, 4) + summarize(v6, 6)
        outs.sort(key=lambda n: (n.version, int(n.network_address), n.prefixlen))
        lines = [str(n) for n in outs]
        return {"task_id": tid, "status": "valid", "cidrs": lines,
                "prefix_count": len(lines), "total_addresses": total}

    def fn_check_cidr_vlsm_split_plan(tid, d, u):
        pass
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [f for f in ("supernet", "host_counts") if f not in d]
        if need:
            return u.need(tid, need)
        for k in d.keys():
            if k not in {"supernet", "host_counts"}:
                return u.inv(tid, "unknown_field")
        sup = d["supernet"]
        if type(sup) is not str or len(sup) == 0 or len(sup) > 64:
            return u.inv(tid, "bad_supernet")
        try:
            net = ipaddress.ip_network(sup, strict=True)
        except ValueError:
            return u.inv(tid, "bad_supernet")
        if net.version != 4:
            return u.inv(tid, "bad_supernet")
        hosts = d["host_counts"]
        if type(hosts) is not list or len(hosts) < 1 or len(hosts) > 64:
            return u.inv(tid, "bad_hosts")
        vals = []
        for h in hosts:
            v = u.int_in(h, 1, 1 << 20)
            if v is None:
                return u.inv(tid, "bad_hosts")
            vals.append(v)
        total = int(net.num_addresses)
        start0 = int(net.network_address)
        order = sorted(range(len(vals)), key=lambda j: (-vals[j], j))
        off = 0
        alloc = []
        for i in order:
            h = vals[i]
            size = 1 << ((h + 1).bit_length())
            if off + size > total:
                return u.inv(tid, "exceeds_supernet")
            base = start0 + off
            end = base + size - 1
            plen = 32 - ((size.bit_length() - 1))
            alloc.append({
                "cidr": str(ipaddress.IPv4Address(base)) + "/" + str(plen),
                "network": str(ipaddress.IPv4Address(base)),
                "usable_start": str(ipaddress.IPv4Address(base + 1)),
                "usable_end": str(ipaddress.IPv4Address(end - 1)),
                "broadcast": str(ipaddress.IPv4Address(end)),
                "requested": h, "capacity": size - 2, "slack": size - 2 - h,
            })
            off += size
        return {"task_id": tid, "status": "valid", "allocations": alloc,
                "remaining_ips": total - off}

    CHECK_FNS = {
        "sec-cfn-iam-changeset-diff": fn_check_cfn_changeset_diff,
        "sec-cfn-template-param-lint": fn_check_cfn_template_param_lint,
        "sec-chaos-blast-radius-cap": fn_check_chaos_blast_radius_cap,
        "sec-cidr-route-summarize": fn_check_cidr_route_summarize,
        "sec-cidr-vlsm-split-plan": fn_check_cidr_vlsm_split_plan,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "cloudinit_userdata": "sec-cloudinit-userdata-lint",
        "cloudrun_service": "sec-cloudrun-service-yaml",
        "coredns_corefile": "sec-coredns-corefile-lint",
        "crossplane_xrd": "sec-crossplane-xrd-lint",
        "cue_iac_policy": "sec-cue-iac-policy-check",
    }

    def fn_check_cloudinit(tid, d, u):
        req = ("header", "write_files", "ssh_authorized_keys")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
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

    def fn_check_cloudrun(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["service_spec"])
        if any(k != "service_spec" for k in d):
            return u.inv(tid, "bad_spec")
        spec = d.get("service_spec")
        if spec is None:
            return u.need(tid, ["service_spec"])
        if not isinstance(spec, str) or not spec.strip() or len(spec) > 500:
            return u.inv(tid, "bad_spec")
        mp = {}
        for tok in spec.split(";"):
            s = tok.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_spec")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or k in mp:
                return u.inv(tid, "bad_spec")
            mp[k] = v
        for k in ("containerConcurrency", "minScale", "maxScale", "cpuThrottling", "startupProbe", "livenessProbe", "vpcEgress"):
            if k not in mp:
                return u.inv(tid, "bad_spec")
        if not (mp["containerConcurrency"].isascii() and mp["containerConcurrency"].isdigit()
                and mp["minScale"].isascii() and mp["minScale"].isdigit()
                and mp["maxScale"].isascii() and mp["maxScale"].isdigit()):
            return u.inv(tid, "bad_scale")
        cc, mn, mx = int(mp["containerConcurrency"]), int(mp["minScale"]), int(mp["maxScale"])
        if cc < 1 or cc > 1000:
            return u.inv(tid, "bad_concurrency")
        if mn < 0 or mn > 1000 or mx < 1 or mx > 1000:
            return u.inv(tid, "bad_scale")
        if mn > mx:
            return u.inv(tid, "scale_order")
        thr_s = mp["cpuThrottling"].lower()
        st_s = mp["startupProbe"].lower()
        lv_s = mp["livenessProbe"].lower()
        if thr_s not in ("true", "false") or st_s not in ("true", "false") or lv_s not in ("true", "false"):
            return u.inv(tid, "bad_flag")
        eg = mp["vpcEgress"]
        if eg not in ("private-ranges-only", "all-traffic"):
            return u.inv(tid, "bad_vpc")
        if mn > 0 and thr_s == "true":
            return u.inv(tid, "throttle_conflict")
        if lv_s != "true":
            return u.inv(tid, "missing_probe")
        return {"task_id": tid, "status": "valid", "concurrency": cc, "min_scale": mn, "max_scale": mx, "vpc_private_only": eg == "private-ranges-only"}

    def fn_check_coredns(tid, d, u):
        pass
        req = ("plugins", "cache_ttl", "upstreams", "listener_ip")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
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

    def fn_check_xrd(tid, d, u):
        req = ("xrd_types", "patches")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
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

    def fn_check_cue(tid, d, u):
        pass
        req = ("name", "env", "replicas", "port", "cidr")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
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

    CHECK_FNS = {
        "sec-cloudinit-userdata-lint": fn_check_cloudinit,
        "sec-cloudrun-service-yaml": fn_check_cloudrun,
        "sec-coredns-corefile-lint": fn_check_coredns,
        "sec-crossplane-xrd-lint": fn_check_xrd,
        "sec-cue-iac-policy-check": fn_check_cue,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pdb_math": "sec-k8s-pdb-disruption-math",
        "priority_audit": "sec-k8s-priority-preempt-audit",
        "probe_audit": "sec-k8s-probe-timing-audit",
        "spot_mix": "sec-k8s-spot-fallback-mix",
        "sts_pvc": "sec-k8s-statefulset-pvc-check",
    }

    def fn_check_pdb(tid, d, u):
        fields = ("replicas", "min_available", "max_unavailable")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        lose = [f for f in fields if f not in d]
        if lose:
            return u.need(tid, lose)
        reps = u.int_in(d.get("replicas"), 1, 1000000)
        mina = u.int_in(d.get("min_available"), 0, 1000000)
        maxu = u.int_in(d.get("max_unavailable"), 0, 1000000)
        if reps is None or mina is None or maxu is None:
            return u.inv(tid, "bad_int")
        head = reps - mina
        if head < 0:
            head = 0
        ok = (mina < reps) or (maxu >= 1)
        return {"task_id": tid, "status": "valid", "safe": ok, "min_headroom": head, "deadlock": not ok}

    def fn_check_priority(tid, d, u):
        need = ("classes", "pod_class", "pod_system")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in need if k not in d]
        if absent:
            return u.need(tid, absent)
        items = d.get("classes")
        if not isinstance(items, list) or len(items) == 0:
            return u.inv(tid, "bad_classes")
        names = {}
        values = []
        bad_batch = 0
        for item in items:
            if not isinstance(item, dict) or any(k not in item for k in ("name", "pri", "sys", "batch", "preempt")):
                return u.inv(tid, "bad_class")
            name = u.str_id(item.get("name"), 80)
            pri = u.int_in(item.get("pri"), 0, 1000000)
            sysf = item.get("sys")
            batchf = item.get("batch")
            preemptf = item.get("preempt")
            if name is None or pri is None or type(sysf) is not bool or type(batchf) is not bool or type(preemptf) is not bool or name in names:
                return u.inv(tid, "bad_class")
            names[name] = sysf
            values.append(pri)
            if batchf and not preemptf:
                bad_batch += 1
        work_cls = u.str_id(d.get("pod_class"), 80)
        work_sys = d.get("pod_system")
        if work_cls is None or type(work_sys) is not bool or work_cls not in names:
            return u.inv(tid, "bad_pod")
        seen = set()
        repeated = set()
        for pri in values:
            if pri in seen:
                repeated.add(pri)
            else:
                seen.add(pri)
        repeats = len(repeated)
        abuse = 1 if (not work_sys) and (names[work_cls] or work_cls == "system-cluster-critical") else 0
        safe = abuse == 0 and repeats == 0 and bad_batch == 0
        return {
            "task_id": tid, "status": "valid", "abuse_count": abuse,
            "duplicate_priority_count": repeats, "nonpreempt_batch_count": bad_batch, "safe": safe,
        }

    def fn_check_probe(tid, d, u):
        keys = (
            "timeout_seconds", "period_seconds", "startup_period_seconds",
            "startup_failure_threshold", "max_cold_start_seconds", "liveness_path", "readiness_path",
        )
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        gaps = [k for k in keys if k not in d]
        if gaps:
            return u.need(tid, gaps)
        tsec = u.int_in(d.get("timeout_seconds"), 1, 3600)
        psec = u.int_in(d.get("period_seconds"), 1, 3600)
        spsec = u.int_in(d.get("startup_period_seconds"), 1, 3600)
        sth = u.int_in(d.get("startup_failure_threshold"), 1, 10000)
        cold = u.int_in(d.get("max_cold_start_seconds"), 0, 1000000)
        live = u.str_id(d.get("liveness_path"), 80)
        ready = u.str_id(d.get("readiness_path"), 80)
        if tsec is None or psec is None or spsec is None or sth is None or cold is None or live is None or ready is None:
            return u.inv(tid, "bad_field")
        t_ok = tsec < psec
        budget = spsec * sth
        s_ok = budget >= cold
        distinct = live != ready
        safe = t_ok and s_ok and distinct
        return {
            "task_id": tid, "status": "valid", "timeout_ok": t_ok,
            "startup_budget": budget, "startup_ok": s_ok, "paths_distinct": distinct, "safe": safe,
        }

    def fn_check_spot(tid, d, u):
        fields = ("total_replicas", "spot_pools", "sla_bps")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [f for f in fields if f not in d]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d.get("total_replicas"), 1, 100000)
        pool = u.int_in(d.get("spot_pools"), 1, 100)
        sla = u.int_in(d.get("sla_bps"), 1, 10000)
        if tot is None or pool is None or sla is None:
            return u.inv(tid, "bad_int")
        need_min = (tot * sla + 9999) // 10000
        loss_cap = tot - need_min
        spot_cap = loss_cap * pool
        if spot_cap > tot:
            spot_cap = tot
        od = tot - spot_cap
        spots = tot - od
        big_pool = (spots + pool - 1) // pool
        alive = tot - big_pool
        meets = alive * 10000 >= tot * sla
        safe = meets and pool >= 2
        return {
            "task_id": tid, "status": "valid", "od_base": od, "spot_replicas": spots,
            "worst_pool": big_pool, "worst_surviving": alive, "meets_sla": meets, "safe": safe,
        }

    def fn_check_sts(tid, d, u):
        fields = ("sts_service_name", "service_name", "service_cluster_ip", "pvc_storage_class", "update_strategy")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        gaps = [f for f in fields if f not in d]
        if gaps:
            return u.need(tid, gaps)
        sts = u.str_id(d.get("sts_service_name"), 80)
        svc = u.str_id(d.get("service_name"), 80)
        ip = u.str_id(d.get("service_cluster_ip"), 80)
        cls = u.str_id(d.get("pvc_storage_class"), 80)
        strategy = u.str_id(d.get("update_strategy"), 80)
        if sts is None or svc is None or ip is None or cls is None or strategy is None:
            return u.inv(tid, "bad_str")
        head_ok = svc == sts and ip == "None"
        pvc_ok = cls not in ("unset", "none", "-")
        strat_ok = strategy == "OrderedReady"
        ok = head_ok and pvc_ok and strat_ok
        return {
            "task_id": tid, "status": "valid", "headless_ok": head_ok,
            "pvc_ok": pvc_ok, "strategy_ok": strat_ok, "safe": ok,
        }

    CHECK_FNS = {
        "sec-k8s-pdb-disruption-math": fn_check_pdb,
        "sec-k8s-priority-preempt-audit": fn_check_priority,
        "sec-k8s-probe-timing-audit": fn_check_probe,
        "sec-k8s-spot-fallback-mix": fn_check_spot,
        "sec-k8s-statefulset-pvc-check": fn_check_sts,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "mtu_mss_tunnel": "sec-mtu-mss-tunnel-calc",
        "nat_port_map_conflict": "sec-nat-port-map-conflict",
        "nginx_upstream_keepalive": "sec-nginx-upstream-keepalive",
        "nixos_flake_lock_audit": "sec-nixos-flake-lock-audit",
        "ntp_chrony_conf_lint": "sec-ntp-chrony-conf-lint",
    }

    def fn_check_mtu_mss(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("link_mtu", "tunnel", "outer_ip")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        mtu = u.int_in(d["link_mtu"], 1280, 65535)
        if mtu is None:
            return u.inv(tid, "bad_link_mtu")
        kind = u.str_id(d["tunnel"], 20)
        if kind != "wireguard" and kind != "gre" and kind != "vxlan" and kind != "ipsec":
            return u.inv(tid, "bad_tunnel")
        fam = u.str_id(d["outer_ip"], 8)
        if fam != "v4" and fam != "v6":
            return u.inv(tid, "bad_outer_ip")
        base = 20 if fam == "v4" else 40
        if kind == "wireguard":
            encap = 40
        elif kind == "gre":
            encap = 4
        elif kind == "vxlan":
            encap = 30
        else:
            encap = 42
        overhead = base + encap
        inner = mtu - overhead
        if inner < 68:
            return u.inv(tid, "mtu_too_small")
        mss = inner - 40
        if mss < 536:
            return u.inv(tid, "mss_too_small")
        return {"task_id": tid, "status": "valid", "overhead_bytes": overhead, "inner_mtu": inner, "tcp_mss": mss}

    def fn_check_nat(tid, d, u):
        pass
        if not isinstance(d, dict):
            d = {}
        req = ("lan_cidrs", "forwards")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        raw_cidrs = d["lan_cidrs"]
        if not isinstance(raw_cidrs, list) or len(raw_cidrs) < 1 or len(raw_cidrs) > 64:
            return u.inv(tid, "bad_lan_cidrs")
        nets = []
        for text in raw_cidrs:
            if not isinstance(text, str) or "/" not in text:
                return u.inv(tid, "bad_lan_cidrs")
            try:
                net = ipaddress.ip_network(text, strict=False)
            except Exception:
                return u.inv(tid, "bad_lan_cidrs")
            nets.append(net)
        raw_fwds = d["forwards"]
        if not isinstance(raw_fwds, list) or len(raw_fwds) < 1 or len(raw_fwds) > 200:
            return u.inv(tid, "bad_forwards")
        used = {}
        total = 0
        for entry in raw_fwds:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_forward_entry")
            if not all(k in entry and entry[k] is not None for k in ("vip", "proto", "p0", "p1", "target")):
                return u.inv(tid, "bad_forward_entry")
            vip_s = entry["vip"]
            target_s = entry["target"]
            if not isinstance(vip_s, str) or not isinstance(target_s, str):
                return u.inv(tid, "bad_forward_entry")
            try:
                vip = ipaddress.ip_address(vip_s)
            except Exception:
                return u.inv(tid, "bad_forward_entry")
            proto = u.str_id(entry["proto"], 8)
            if proto != "tcp" and proto != "udp":
                return u.inv(tid, "bad_forward_entry")
            p0 = u.int_in(entry["p0"], 1, 65535)
            p1 = u.int_in(entry["p1"], 1, 65535)
            if p0 is None or p1 is None or p0 > p1:
                return u.inv(tid, "bad_port_range")
            try:
                target = ipaddress.ip_address(target_s)
            except Exception:
                return u.inv(tid, "bad_forward_entry")
            ok_host = False
            for net in nets:
                if target.version != net.version:
                    continue
                if target not in net:
                    continue
                if net.version == 4 and net.prefixlen <= 30:
                    if target == net.network_address or target == net.broadcast_address:
                        continue
                if net.version == 6 and net.prefixlen < 127:
                    if target == net.network_address:
                        continue
                ok_host = True
                break
            if not ok_host:
                return u.inv(tid, "target_outside_lan")
            key = (str(vip), proto)
            if key not in used:
                used[key] = []
            collide = False
            for prev in used[key]:
                if not (p1 < prev[0] or prev[1] < p0):
                    collide = True
                    break
            if collide:
                return u.inv(tid, "port_collision")
            used[key].append((p0, p1))
            total += p1 - p0 + 1
        return {"task_id": tid, "status": "valid", "forward_count": len(raw_fwds), "lan_cidr_count": len(nets), "assigned_port_count": total}

    def fn_check_nginx(tid, d, u):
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
        if not isinstance(servers, list) or len(servers) < 1 or len(servers) > 256:
            return u.inv(tid, "bad_servers")
        total_ft = 0
        for s in servers:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_server")
            if "max_fails" not in s or "fail_timeout" not in s:
                return u.inv(tid, "bad_server")
            mf = u.int_in(s["max_fails"], 0, 100)
            ft = u.int_in(s["fail_timeout"], 1, 600)
            if mf is None or ft is None:
                return u.inv(tid, "bad_server")
            total_ft += ft
        if ka > len(servers) * 64:
            return u.inv(tid, "keepalive_too_large")
        return {"task_id": tid, "status": "valid", "keepalive": ka, "server_count": len(servers), "total_fail_timeout": total_ft}

    def fn_check_flake(tid, d, u):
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
        if not isinstance(nodes, list) or len(nodes) < 1 or len(nodes) > 200:
            return u.inv(tid, "bad_nodes")
        refs = set()
        parsed_nodes = []
        for n in nodes:
            if not isinstance(n, dict):
                return u.inv(tid, "bad_node")
            if "ref" not in n or "url" not in n or "date" not in n:
                return u.inv(tid, "bad_node")
            if n["ref"] is None or n["url"] is None or n["date"] is None:
                return u.inv(tid, "bad_node")
            ref = u.str_id(n["ref"], 80)
            if ref is None or ref in refs:
                return u.inv(tid, "bad_node")
            url = u.str_id(n["url"], 200)
            if url is None or len(url) <= 8:
                return u.inv(tid, "bad_node")
            if any(ch.isspace() for ch in url):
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
            refs.add(ref)
            parsed_nodes.append((ref, url, dt, follows))
        for ref, url, dt, follows in parsed_nodes:
            if follows != "" and follows not in refs:
                return u.inv(tid, "bad_follows")
            if not url.startswith("https://"):
                return u.inv(tid, "non_https_url")
            if (as_of - dt).days > 180:
                return u.inv(tid, "stale_lock")
        nix_refs = [r for r, url, dt, fl in parsed_nodes if fl == "" and r.lower().startswith("nixpkgs")]
        if len(nix_refs) > 1:
            return u.inv(tid, "duplicate_nixpkgs")
        ages = [(as_of - dt).days for ref, url, dt, fl in parsed_nodes]
        max_age = max(ages) if ages else 0
        if max_age < 0:
            max_age = 0
        return {"task_id": tid, "status": "valid", "node_count": len(parsed_nodes), "nixpkgs_trees": len(nix_refs), "max_age_days": max_age}

    def fn_check_chrony(tid, d, u):
        pass
        if not isinstance(d, dict):
            d = {}
        req = ("sources", "makestep", "rtcsync", "allow_cidrs")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        sources = d["sources"]
        if not isinstance(sources, list) or len(sources) < 1 or len(sources) > 64:
            return u.inv(tid, "bad_sources")
        addrs = []
        for line in sources:
            if not isinstance(line, str):
                return u.inv(tid, "bad_sources")
            toks = line.split()
            if len(toks) < 3:
                return u.inv(tid, "bad_sources")
            if toks[0] != "pool" and toks[0] != "server":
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
        uniq = set(addrs)
        if len(uniq) != len(addrs):
            return u.inv(tid, "duplicate_source")
        if len(uniq) < 4:
            return u.inv(tid, "insufficient_sources")
        ms = d["makestep"]
        if not isinstance(ms, str):
            return u.inv(tid, "bad_makestep")
        parts = ms.split()
        if len(parts) != 2:
            return u.inv(tid, "bad_makestep")
        p0, p1 = parts[0], parts[1]
        if not p0 or not p1:
            return u.inv(tid, "bad_makestep")
        for ch in p0:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_makestep")
        for ch in p1:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_makestep")
        thr = int(p0)
        lim = int(p1)
        if thr < 1 or thr > 10 or lim < 1 or lim > 10:
            return u.inv(tid, "makestep_unbounded")
        rt = d["rtcsync"]
        if not isinstance(rt, bool):
            return u.inv(tid, "bad_rtcsync")
        if rt != True:
            return u.inv(tid, "rtcsync_missing")
        allows = d["allow_cidrs"]
        if not isinstance(allows, list) or len(allows) < 1 or len(allows) > 64:
            return u.inv(tid, "bad_allow_cidrs")
        allow_count = 0
        for c in allows:
            if not isinstance(c, str) or "/" not in c:
                return u.inv(tid, "bad_allow_cidrs")
            try:
                net = ipaddress.ip_network(c, strict=False)
            except Exception:
                return u.inv(tid, "bad_allow_cidrs")
            if net.prefixlen == 0:
                return u.inv(tid, "allow_too_broad")
            if net.version == 4 and net.prefixlen < 8:
                return u.inv(tid, "allow_too_broad")
            if net.version == 6 and net.prefixlen < 16:
                return u.inv(tid, "allow_too_broad")
            allow_count += 1
        return {"task_id": tid, "status": "valid", "source_count": len(uniq), "allow_count": allow_count, "makestep_threshold": thr, "makestep_limit": lim}

    CHECK_FNS = {
        "sec-mtu-mss-tunnel-calc": fn_check_mtu_mss,
        "sec-nat-port-map-conflict": fn_check_nat,
        "sec-nginx-upstream-keepalive": fn_check_nginx,
        "sec-nixos-flake-lock-audit": fn_check_flake,
        "sec-ntp-chrony-conf-lint": fn_check_chrony,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "AWS CloudFormation ChangeSet JSON to replacement & IAM summary": "sec-cfn-iam-changeset-diff",
  "AWS CloudFormation YAML/JSON to Ref/GetAtt & NoEcho lint": "sec-cfn-template-param-lint",
  "Chaos experiment YAML (FIS/Litmus) to blast-radius & abort lint": "sec-chaos-blast-radius-cap",
  "IPv4/IPv6 prefix list to exact lossless CIDR summarization": "sec-cidr-route-summarize",
  "IPv4 supernet + subnet host counts to optimal VLSM allocation": "sec-cidr-vlsm-split-plan",
  "cloud-init #cloud-config YAML to schema & permission audit": "sec-cloudinit-userdata-lint",
  "Google Cloud Run Knative YAML to scale, concurrency & VPC lint": "sec-cloudrun-service-yaml",
  "Kubernetes CoreDNS Corefile to loop, cache & forward lint": "sec-coredns-corefile-lint",
  "Crossplane XRD & Composition YAML to patch-path & schema lint": "sec-crossplane-xrd-lint",
  "CUE cloud configuration spec to concrete schema & type audit": "sec-cue-iac-policy-check",
  "Kubernetes PDB + Deployment replicas to drain deadlock proof": "sec-k8s-pdb-disruption-math",
  "Kubernetes PriorityClass & Pod YAML to preemption safety audit": "sec-k8s-priority-preempt-audit",
  "Kubernetes Deployment probes YAML to timeout & startup math": "sec-k8s-probe-timing-audit",
  "Service fault-tolerance & instance pool specs to Spot/OD split": "sec-k8s-spot-fallback-mix",
  "Kubernetes StatefulSet YAML to headless service & PVC audit": "sec-k8s-statefulset-pvc-check",
  "Link MTU + tunnel encaps (WireGuard/GRE/VXLAN/IPsec) to MSS": "sec-mtu-mss-tunnel-calc",
  "NAT/PAT port-forward table to external collision & CIDR audit": "sec-nat-port-map-conflict",
  "Nginx upstream & proxy_pass config to HTTP/1.1 keepalive audit": "sec-nginx-upstream-keepalive",
  "Nix flake.lock JSON to duplicate inputs & stale lock audit": "sec-nixos-flake-lock-audit",
  "Linux /etc/chrony.conf to quorum-sources & makestep lint": "sec-ntp-chrony-conf-lint"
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
        cap_hint = " Capitalized words like None are quoted JSON strings, never JSON null." if isinstance(raw_pay, dict) and any(_v in ("None", "Yes", "No") for _v in raw_pay.values()) else ""
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint}{cap_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Emit compact JSON only."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if cap_hint:
            hints.append(cap_hint.strip())
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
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
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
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
