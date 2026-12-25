#!/usr/bin/env python3
"""Deterministic renderer for sec-dracut-mkinitcpio-lint."""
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
        if not p or len(p) > 3 or not (p.isascii() and p.isdigit()) or (len(p) > 1 and p[0] == "0"):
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
        blocks = (
            ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16", "0.0.0.0/8")
            if self.version == 4
            else ("fc00::/7", "fe80::/10", "::1/128", "::/128", "2001:db8::/32")
        )
        net_cls = IPv4Network if self.version == 4 else IPv6Network
        return any(self.subnet_of(net_cls(block, strict=True)) for block in blocks)

    @property
    def is_global(self) -> bool:
        net_cls = IPv4Network if self.version == 4 else IPv6Network
        if self.version == 4 and self.subnet_of(net_cls("100.64.0.0/10", strict=True)):
            return False
        return not self.is_private and not self.is_multicast

    @property
    def is_unspecified(self) -> bool:
        net_cls = IPv4Network if self.version == 4 else IPv6Network
        block = "0.0.0.0/8" if self.version == 4 else "::/128"
        return self.subnet_of(net_cls(block, strict=True))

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
  "sec-dracut-mkinitcpio-lint": "sec-dracut-mkinitcpio-lint",
  "sec-earthly-earthfile-lint": "sec-earthly-earthfile-lint",
  "sec-envoy-ratelimit-yaml": "sec-envoy-ratelimit-yaml",
  "sec-etcd-snapshot-verify": "sec-etcd-snapshot-verify",
  "sec-etckeeper-unattended-apt": "sec-etckeeper-unattended-apt",
  "sec-fluentbit-config-lint": "sec-fluentbit-config-lint",
  "sec-gha-artifact-retention": "sec-gha-artifact-retention",
  "sec-gha-cache-key-audit": "sec-gha-cache-key-audit",
  "sec-gha-environment-deploy": "sec-gha-environment-deploy",
  "sec-gha-matrix-include-valid": "sec-gha-matrix-include-valid",
  "sec-minio-ilm-lifecycle": "sec-minio-ilm-lifecycle",
  "sec-mysql-mycnf-audit": "sec-mysql-mycnf-audit",
  "sec-netplan-yaml-lint": "sec-netplan-yaml-lint",
  "sec-networkmanager-nmconn": "sec-networkmanager-nmconn",
  "sec-nfs-exports-lint": "sec-nfs-exports-lint",
  "sec-postfix-maincf-audit": "sec-postfix-maincf-audit",
  "sec-postgres-pg-hba-audit": "sec-postgres-pg-hba-audit",
  "sec-postgres-tuning-calc": "sec-postgres-tuning-calc",
  "sec-postmortem-action-lint": "sec-postmortem-action-lint",
  "sec-prometheus-scrape-lint": "sec-prometheus-scrape-lint"
}
REQ_FIELDS = {
  "sec-dracut-mkinitcpio-lint": [
    "hooks",
    "modules",
    "microcode"
  ],
  "sec-earthly-earthfile-lint": [
    "targets"
  ],
  "sec-envoy-ratelimit-yaml": [
    "descriptors"
  ],
  "sec-etcd-snapshot-verify": [
    "rpo_hours",
    "snapshots"
  ],
  "sec-etckeeper-unattended-apt": [
    "allowed_origins",
    "automatic_reboot_time",
    "remove_unused_kernel_packages"
  ],
  "sec-fluentbit-config-lint": [
    "tags",
    "matches",
    "limits"
  ],
  "sec-gha-artifact-retention": [
    "retention_days",
    "if_no_files_found",
    "upload_paths"
  ],
  "sec-gha-cache-key-audit": [
    "cache_key",
    "restore_keys",
    "pull_request"
  ],
  "sec-gha-environment-deploy": [
    "environment",
    "concurrency_group",
    "cancel_in_progress",
    "branches"
  ],
  "sec-gha-matrix-include-valid": [
    "matrix_keys",
    "include_keys",
    "exclude_keys",
    "max_parallel",
    "fail_fast"
  ],
  "sec-minio-ilm-lifecycle": [
    "rules"
  ],
  "sec-mysql-mycnf-audit": [
    "host_ram_mb",
    "innodb_buffer_pool_size_mb",
    "require_secure_transport",
    "binlog_expire_logs_days",
    "slow_query_log"
  ],
  "sec-netplan-yaml-lint": [
    "addresses",
    "gateway",
    "renderer",
    "mode",
    "routes"
  ],
  "sec-networkmanager-nmconn": [
    "uuid",
    "dns",
    "method",
    "address",
    "gateway",
    "mode"
  ],
  "sec-nfs-exports-lint": [
    "exports"
  ],
  "sec-postfix-maincf-audit": [
    "raw"
  ],
  "sec-postgres-pg-hba-audit": [
    "rules"
  ],
  "sec-postgres-tuning-calc": [
    "ram_gib",
    "vcpus",
    "nvme_gib",
    "max_connections"
  ],
  "sec-postmortem-action-lint": [
    "markdown"
  ],
  "sec-prometheus-scrape-lint": [
    "yml"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-dracut-mkinitcpio-lint": [
    "hooks",
    "microcode",
    "modules"
  ],
  "sec-earthly-earthfile-lint": [
    "targets"
  ],
  "sec-envoy-ratelimit-yaml": [
    "descriptors"
  ],
  "sec-etcd-snapshot-verify": [
    "rpo_hours",
    "snapshots"
  ],
  "sec-etckeeper-unattended-apt": [
    "allowed_origins",
    "automatic_reboot_time",
    "remove_unused_kernel_packages"
  ],
  "sec-fluentbit-config-lint": [
    "limits",
    "matches",
    "tags"
  ],
  "sec-gha-artifact-retention": [
    "if_no_files_found",
    "retention_days",
    "upload_paths"
  ],
  "sec-gha-cache-key-audit": [
    "cache_key",
    "pull_request",
    "restore_keys"
  ],
  "sec-gha-environment-deploy": [
    "branches",
    "cancel_in_progress",
    "concurrency_group",
    "environment"
  ],
  "sec-gha-matrix-include-valid": [
    "exclude_keys",
    "fail_fast",
    "include_keys",
    "matrix_keys",
    "max_parallel"
  ],
  "sec-minio-ilm-lifecycle": [
    "rules"
  ],
  "sec-mysql-mycnf-audit": [
    "binlog_expire_logs_days",
    "host_ram_mb",
    "innodb_buffer_pool_size_mb",
    "require_secure_transport",
    "slow_query_log"
  ],
  "sec-netplan-yaml-lint": [
    "addresses",
    "gateway",
    "mode",
    "renderer",
    "routes"
  ],
  "sec-networkmanager-nmconn": [
    "address",
    "dns",
    "gateway",
    "method",
    "mode",
    "uuid"
  ],
  "sec-nfs-exports-lint": [
    "exports"
  ],
  "sec-postfix-maincf-audit": [
    "raw"
  ],
  "sec-postgres-pg-hba-audit": [
    "rules"
  ],
  "sec-postgres-tuning-calc": [
    "max_connections",
    "nvme_gib",
    "ram_gib",
    "vcpus"
  ],
  "sec-postmortem-action-lint": [
    "markdown"
  ],
  "sec-prometheus-scrape-lint": [
    "yml"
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
    def fn_render_hooks(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("hooks", "modules", "microcode")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        hooks, modules, microcode = d["hooks"], d["modules"], d["microcode"]
        okid = lambda x, mx: isinstance(x, str) and 0 < len(x) <= mx and all(c.isalnum() or c in "_-" for c in x)
        if not isinstance(hooks, list) or not (0 < len(hooks) <= 50):
            return u.inv(tid, "bad_hooks")
        if not isinstance(modules, list) or not (0 < len(modules) <= 100):
            return u.inv(tid, "bad_modules")
        if not isinstance(microcode, str) or microcode not in ("intel-ucode", "amd-ucode", "none"):
            return u.inv(tid, "bad_microcode")
        seen_h = set()
        for h in hooks:
            if not okid(h, 40):
                return u.inv(tid, "bad_hooks")
            if h in seen_h:
                return u.inv(tid, "duplicate_hook")
            seen_h.add(h)
        seen_m = set()
        for m in modules:
            if not okid(m, 40):
                return u.inv(tid, "bad_modules")
            if m in seen_m:
                return u.inv(tid, "duplicate_module")
            seen_m.add(m)
        enc = [i for i, h in enumerate(hooks) if h in ("encrypt", "sd-encrypt")]
        if len(enc) == 0:
            return u.inv(tid, "missing_encrypt_hook")
        if len(enc) > 1:
            return u.inv(tid, "conflicting_encrypt_hooks")
        if "lvm2" not in seen_h:
            return u.inv(tid, "missing_lvm2_hook")
        if "filesystems" not in seen_h:
            return u.inv(tid, "missing_filesystems_hook")
        if not (enc[0] < hooks.index("lvm2") and enc[0] < hooks.index("filesystems")):
            return u.inv(tid, "hook_order")
        if "dm_crypt" not in seen_m:
            return u.inv(tid, "missing_dm_crypt_module")
        return {"task_id": tid, "status": "valid"}

    def fn_render_earthfile(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "targets" not in d or d["targets"] is None:
            return u.need(tid, ["targets"])
        targets = d["targets"]
        if not isinstance(targets, list) or not (0 < len(targets) <= 100):
            return u.inv(tid, "bad_targets")
        hexs = "0123456789abcdefABCDEF"
        def okid(x, cap):
            return isinstance(x, str) and 0 < len(x) <= cap and all(c.isalnum() or c in "_-" for c in x)
        names, name_set, parsed = [], set(), []
        for t in targets:
            if not isinstance(t, dict) or "name" not in t or "from" not in t or t["name"] is None or t["from"] is None:
                return u.inv(tid, "bad_target")
            name, frm = t["name"], t["from"]
            if not okid(name, 64):
                return u.inv(tid, "bad_target_name")
            if name in name_set:
                return u.inv(tid, "duplicate_target")
            name_set.add(name)
            names.append(name)
            if not isinstance(frm, str) or len(frm) == 0 or len(frm) > 200 or any(c.isspace() for c in frm):
                return u.inv(tid, "bad_from")
            if "@sha256:" not in frm:
                return u.inv(tid, "unpinned_from")
            pre, dig = frm.split("@sha256:", 1)
            if len(pre) == 0 or len(dig) != 64 or any(c not in hexs for c in dig):
                return u.inv(tid, "unpinned_from")
            deps = t.get("deps", [])
            if deps is None:
                deps = []
            if not isinstance(deps, list) or len(deps) > 100:
                return u.inv(tid, "bad_deps")
            dseen, dlist = set(), []
            for dep in deps:
                ref = dep[1:] if isinstance(dep, str) and dep.startswith("+") else dep
                if not okid(ref, 64):
                    return u.inv(tid, "bad_deps")
                if ref in dseen:
                    return u.inv(tid, "duplicate_dep")
                dseen.add(ref)
                dlist.append(ref)
            saves = t.get("saves", [])
            if saves is None:
                saves = []
            if not isinstance(saves, list) or len(saves) > 100:
                return u.inv(tid, "bad_saves")
            sseen, slist = set(), []
            for sp in saves:
                if not isinstance(sp, str) or len(sp) == 0 or len(sp) > 200:
                    return u.inv(tid, "bad_save_path")
                if sp.startswith("/") or sp.startswith("\\") or any(c.isspace() or c == "\\" for c in sp):
                    return u.inv(tid, "bad_save_path")
                if any(p in ("", ".", "..") for p in sp.split("/")):
                    return u.inv(tid, "bad_save_path")
                if sp in sseen:
                    return u.inv(tid, "duplicate_save")
                sseen.add(sp)
                slist.append(sp)
            parsed.append((name, dlist))
        for name, deps in parsed:
            for dep in deps:
                if dep not in name_set:
                    return u.inv(tid, "unknown_dep")
        resolved = set()
        changed = True
        while changed:
            changed = False
            for name, deps in parsed:
                if name in resolved:
                    continue
                if all(dep in resolved for dep in deps):
                    resolved.add(name)
                    changed = True
        if len(resolved) != len(parsed):
            return u.inv(tid, "dependency_cycle")
        return {"task_id": tid, "status": "valid"}

    def fn_render_ratelimit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "descriptors" not in d or d["descriptors"] is None:
            return u.need(tid, ["descriptors"])
        ds = d["descriptors"]
        if not isinstance(ds, list) or not (0 < len(ds) <= 200):
            return u.inv(tid, "bad_descriptors")
        seen = set()
        units = ("second", "minute", "hour", "day")
        for item in ds:
            if not isinstance(item, dict) or "path" not in item or "unit" not in item or "requests_per_unit" not in item:
                return u.inv(tid, "bad_descriptor")
            path, unit, rpu = item["path"], item["unit"], item["requests_per_unit"]
            if not isinstance(path, str) or len(path) == 0 or len(path) > 200:
                return u.inv(tid, "bad_path")
            if any(c.isspace() for c in path) or path.startswith(".") or path.endswith(".") or ".." in path:
                return u.inv(tid, "bad_path")
            for seg in path.split("."):
                if len(seg) == 0 or not all(c.isalnum() or c in "_-=:" for c in seg):
                    return u.inv(tid, "bad_path")
            if not isinstance(unit, str) or unit not in units:
                return u.inv(tid, "bad_unit")
            if not isinstance(rpu, int) or isinstance(rpu, bool) or rpu < 1 or rpu > 1000000000:
                return u.inv(tid, "bad_requests_per_unit")
            if path in seen:
                return u.inv(tid, "duplicate_path")
            seen.add(path)
        return {"task_id": tid, "status": "valid"}

    def fn_render_etcd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("rpo_hours", "snapshots") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rpo, snaps = d["rpo_hours"], d["snapshots"]
        if not isinstance(rpo, int) or isinstance(rpo, bool) or rpo < 1 or rpo > 8760:
            return u.inv(tid, "bad_rpo_hours")
        if not isinstance(snaps, list) or not (0 < len(snaps) <= 500):
            return u.inv(tid, "bad_snapshots")
        hexs = "0123456789abcdefABCDEF"
        prev = None
        for s in snaps:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_snapshot")
            for k in ("revision", "keys", "hash", "age_hours"):
                if k not in s or s[k] is None:
                    return u.inv(tid, "bad_snapshot")
            rev, keys, h, age = s["revision"], s["keys"], s["hash"], s["age_hours"]
            if not isinstance(rev, int) or isinstance(rev, bool) or rev < 1 or rev > 1000000000000000000:
                return u.inv(tid, "bad_revision")
            if not isinstance(keys, int) or isinstance(keys, bool):
                return u.inv(tid, "bad_keys")
            if keys == 0:
                return u.inv(tid, "zero_keys")
            if keys < 0:
                return u.inv(tid, "bad_keys")
            if not isinstance(h, str) or not (8 <= len(h) <= 128) or any(c not in hexs for c in h):
                return u.inv(tid, "bad_hash")
            if not isinstance(age, int) or isinstance(age, bool) or age < 0 or age > 876000:
                return u.inv(tid, "bad_age")
            if prev is not None and rev <= prev:
                return u.inv(tid, "non_monotonic_revision")
            prev = rev
            if age > rpo:
                return u.inv(tid, "stale_snapshot")
        return {"task_id": tid, "status": "valid"}

    def fn_render_apt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("allowed_origins", "automatic_reboot_time", "remove_unused_kernel_packages")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        origins = d["allowed_origins"]
        rtime = d["automatic_reboot_time"]
        remove_flag = d["remove_unused_kernel_packages"]
        if not isinstance(origins, list) or not (0 < len(origins) <= 50):
            return u.inv(tid, "bad_allowed_origins")
        seen, has_sec = set(), False
        for o in origins:
            if not isinstance(o, str) or len(o) == 0 or len(o) > 120 or any(c.isspace() for c in o):
                return u.inv(tid, "bad_allowed_origins")
            if o in seen:
                return u.inv(tid, "duplicate_origin")
            seen.add(o)
            if "-security" in o.lower():
                has_sec = True
        if not has_sec:
            return u.inv(tid, "missing_security_origin")
        if not isinstance(rtime, str) or len(rtime) != 5 or rtime[2] != ":":
            return u.inv(tid, "bad_reboot_time")
        hh, mm = rtime[0:2], rtime[3:5]
        if not (hh.isascii() and mm.isascii() and hh.isdigit() and mm.isdigit()):
            return u.inv(tid, "bad_reboot_time")
        if int(hh) > 23 or int(mm) > 59:
            return u.inv(tid, "bad_reboot_time")
        if not isinstance(remove_flag, bool):
            return u.inv(tid, "bad_remove_flag")
        if not remove_flag:
            return u.inv(tid, "remove_unused_disabled")
        return {"task_id": tid, "status": "valid"}

    ROUTES = {
        "hook_order": "sec-dracut-mkinitcpio-lint",
        "earthfile_dag": "sec-earthly-earthfile-lint",
        "ratelimit_lint": "sec-envoy-ratelimit-yaml",
        "etcd_snapshot": "sec-etcd-snapshot-verify",
        "apt_unattended": "sec-etckeeper-unattended-apt",
    }

    RENDER_FNS = {
        "sec-dracut-mkinitcpio-lint": fn_render_hooks,
        "sec-earthly-earthfile-lint": fn_render_earthfile,
        "sec-envoy-ratelimit-yaml": fn_render_ratelimit,
        "sec-etcd-snapshot-verify": fn_render_etcd,
        "sec-etckeeper-unattended-apt": fn_render_apt,
    }

    H1 = "0123456789abcdef" * 4

    H2 = "fedcba9876543210" * 4

    H3 = "00112233445566778899aabbccddeeff" * 2
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "fluentbit_config_lint": "sec-fluentbit-config-lint",
        "gha_artifact_retention": "sec-gha-artifact-retention",
        "gha_cache_key_audit": "sec-gha-cache-key-audit",
        "gha_environment_deploy": "sec-gha-environment-deploy",
        "gha_matrix_include_valid": "sec-gha-matrix-include-valid",
    }

    def fn_render_fluentbit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("tags", "matches", "limits")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        tags = d["tags"]
        matches = d["matches"]
        limits = d["limits"]
        if not isinstance(tags, list) or not isinstance(matches, list) or not isinstance(limits, list):
            return u.inv(tid, "bad_type")
        if len(tags) == 0 or len(matches) == 0 or len(limits) == 0:
            return u.inv(tid, "empty_field")
        if len(tags) > 20 or len(matches) > 20 or len(limits) > 20:
            return u.inv(tid, "too_many")
        for t in tags:
            if not isinstance(t, str) or not t or len(t) > 80:
                return u.inv(tid, "bad_tag")
        for m in matches:
            if not isinstance(m, str) or not m or len(m) > 80:
                return u.inv(tid, "bad_match")
        for t in tags:
            routed = False
            for m in matches:
                if m == "*" or m == t or (m.endswith("*") and t.startswith(m[:-1])):
                    routed = True
                    break
            if not routed:
                return u.inv(tid, "unrouted_tag")
        for lim in limits:
            if not isinstance(lim, str) or not lim or len(lim) > 20:
                return u.inv(tid, "bad_mem_limit")
            s = lim.strip()
            unit = None
            num = ""
            if s:
                for suf in ("GB", "MB", "KB"):
                    if s.endswith(suf):
                        unit = suf
                        num = s[:-len(suf)]
                        break
            if unit is None or not num or any(c < "0" or c > "9" for c in num) or int(num) <= 0:
                return u.inv(tid, "bad_mem_limit")
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": len(tags),
            "match_count": len(matches),
            "limit_count": len(limits),
        }

    def fn_render_artifact(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("retention_days", "if_no_files_found", "upload_paths")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        raw_days = d["retention_days"]
        if isinstance(raw_days, bool) or not isinstance(raw_days, int):
            return u.inv(tid, "bad_type")
        days = u.int_in(raw_days, 1, 90)
        if days is None:
            return u.inv(tid, "retention_out_of_range")
        if_mode = d["if_no_files_found"]
        if not isinstance(if_mode, str):
            return u.inv(tid, "bad_type")
        if if_mode != "error":
            return u.inv(tid, "if_no_files_not_error")
        paths = d["upload_paths"]
        if not isinstance(paths, list):
            return u.inv(tid, "bad_type")
        if len(paths) == 0:
            return u.inv(tid, "empty_paths")
        if len(paths) > 20:
            return u.inv(tid, "too_many")
        for p in paths:
            if not isinstance(p, str) or not p or len(p) > 120:
                return u.inv(tid, "bad_path")
            ps = p.strip()
            low = ps.lower()
            if low in (".", "./", "/", "*", "**", "**/*") or ps.startswith("*") or ps.startswith("/"):
                return u.inv(tid, "broad_upload")
            for tok in (".env", "credential", "id_rsa", "secret", ".pem", ".key"):
                if tok in low:
                    return u.inv(tid, "secret_path")
        return {
            "task_id": tid,
            "status": "valid",
            "retention_days": days,
            "path_count": len(paths),
        }

    def fn_render_cache(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cache_key", "restore_keys", "pull_request")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        key = d["cache_key"]
        if not isinstance(key, str) or not key or len(key) > 200:
            return u.inv(tid, "bad_cache_key")
        if "runner.os" not in key:
            return u.inv(tid, "missing_runner_os")
        if "hashFiles(" not in key:
            return u.inv(tid, "missing_lockfile_hash")
        low_key = key.lower()
        lock_ok = False
        for name in (
            "package-lock.json",
            "yarn.lock",
            "pnpm-lock.yaml",
            "poetry.lock",
            "cargo.lock",
            "go.sum",
            "requirements.txt",
            "pipfile.lock",
            "composer.lock",
        ):
            if name in low_key:
                lock_ok = True
                break
        if not lock_ok:
            return u.inv(tid, "missing_lockfile_hash")
        restores = d["restore_keys"]
        if not isinstance(restores, list):
            return u.inv(tid, "bad_type")
        if len(restores) > 20:
            return u.inv(tid, "too_many")
        for r in restores:
            if not isinstance(r, str) or not r or len(r) > 200:
                return u.inv(tid, "bad_restore_key")
            if "runner.os" not in r:
                return u.inv(tid, "unsafe_restore_key")
            if "hashfiles(" in r.lower():
                return u.inv(tid, "unsafe_restore_key")
            if r.strip() in ("*", "**", "runner.os", "${{ runner.os }}"):
                return u.inv(tid, "unsafe_restore_key")
        is_pr = d["pull_request"]
        if not isinstance(is_pr, bool):
            return u.inv(tid, "bad_type")
        if is_pr and len(restores) > 0:
            return u.inv(tid, "unsafe_pr_restore")
        return {
            "task_id": tid,
            "status": "valid",
            "restore_count": len(restores),
            "pull_request": is_pr,
        }

    def fn_render_deploy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("environment", "concurrency_group", "cancel_in_progress", "branches")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        env = d["environment"]
        if not isinstance(env, str) or not env or len(env) > 80:
            return u.inv(tid, "bad_environment")
        if "prod" not in env.lower():
            return u.inv(tid, "missing_environment")
        group = d["concurrency_group"]
        if not isinstance(group, str) or not group or len(group) > 120:
            return u.inv(tid, "bad_concurrency")
        cancel = d["cancel_in_progress"]
        if not isinstance(cancel, bool):
            return u.inv(tid, "bad_type")
        if cancel:
            return u.inv(tid, "cancel_in_progress_true")
        branches = d["branches"]
        if not isinstance(branches, list):
            return u.inv(tid, "bad_type")
        if len(branches) == 0:
            return u.inv(tid, "empty_branches")
        if len(branches) > 20:
            return u.inv(tid, "too_many")
        for b in branches:
            if not isinstance(b, str) or not b or len(b) > 80:
                return u.inv(tid, "bad_branch")
            if b != "main" and not b.startswith("release/"):
                return u.inv(tid, "broad_trigger")
            if "*" in b:
                return u.inv(tid, "broad_trigger")
        return {
            "task_id": tid,
            "status": "valid",
            "environment": env,
            "branch_count": len(branches),
        }

    def fn_render_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("matrix_keys", "include_keys", "exclude_keys", "max_parallel", "fail_fast")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        mkeys = d["matrix_keys"]
        ikeys = d["include_keys"]
        ekeys = d["exclude_keys"]
        if not isinstance(mkeys, list) or not isinstance(ikeys, list) or not isinstance(ekeys, list):
            return u.inv(tid, "bad_type")
        if len(mkeys) == 0:
            return u.inv(tid, "empty_matrix")
        if len(mkeys) > 20 or len(ikeys) > 20 or len(ekeys) > 20:
            return u.inv(tid, "too_many")
        for k in mkeys:
            if not isinstance(k, str) or not k or len(k) > 40:
                return u.inv(tid, "bad_matrix_key")
        if "os" not in mkeys or "version" not in mkeys:
            return u.inv(tid, "empty_cross_product")
        if len(mkeys) != len(set(mkeys)):
            return u.inv(tid, "dup_matrix_key")
        for k in ikeys:
            if not isinstance(k, str) or not k or len(k) > 40:
                return u.inv(tid, "bad_include_key")
            if k not in mkeys:
                return u.inv(tid, "include_key_mismatch")
        for k in ekeys:
            if not isinstance(k, str) or not k or len(k) > 40:
                return u.inv(tid, "bad_exclude_key")
            if k not in mkeys:
                return u.inv(tid, "exclude_key_mismatch")
        raw_mp = d["max_parallel"]
        if isinstance(raw_mp, bool) or not isinstance(raw_mp, int):
            return u.inv(tid, "bad_type")
        mp = u.int_in(raw_mp, 1, 20)
        if mp is None:
            return u.inv(tid, "max_parallel_out_of_range")
        ff = d["fail_fast"]
        if not isinstance(ff, bool):
            return u.inv(tid, "bad_type")
        return {
            "task_id": tid,
            "status": "valid",
            "matrix_key_count": len(mkeys),
            "include_count": len(ikeys),
            "exclude_count": len(ekeys),
            "max_parallel": mp,
            "fail_fast": ff,
        }

    RENDER_FNS = {
        "sec-fluentbit-config-lint": fn_render_fluentbit,
        "sec-gha-artifact-retention": fn_render_artifact,
        "sec-gha-cache-key-audit": fn_render_cache,
        "sec-gha-environment-deploy": fn_render_deploy,
        "sec-gha-matrix-include-valid": fn_render_matrix,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "minio_ilm_lifecycle": "sec-minio-ilm-lifecycle",
        "mysql_mycnf_audit": "sec-mysql-mycnf-audit",
        "netplan_yaml_lint": "sec-netplan-yaml-lint",
        "nmconnection_lint": "sec-networkmanager-nmconn",
        "nfs_exports_lint": "sec-nfs-exports-lint",
    }

    def fn_render_minio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = ("rules",)
        missing = sorted(k for k in req if k not in d)
        if missing:
            return u.need(tid, missing)
        if any(k != "rules" for k in d):
            return u.inv(tid, "invalid")
        rules = d.get("rules")
        if not isinstance(rules, list) or len(rules) == 0 or len(rules) > 64:
            return u.inv(tid, "invalid")
        ids = set()
        prefixes = set()
        for r in rules:
            if not isinstance(r, dict):
                return u.inv(tid, "invalid")
            if set(r.keys()) != {"id", "prefix", "transition_days", "expiry_days", "delete_marker"}:
                return u.inv(tid, "invalid")
            rid = u.str_id(r.get("id"), 64)
            if rid is None or rid in ids:
                return u.inv(tid, "invalid")
            prefix = r.get("prefix")
            if not isinstance(prefix, str) or not prefix or len(prefix) > 128 or prefix in prefixes:
                return u.inv(tid, "invalid")
            td = u.int_in(r.get("transition_days"), 0, 36500)
            ed = u.int_in(r.get("expiry_days"), 0, 36500)
            dm = r.get("delete_marker")
            if td is None or ed is None or not isinstance(dm, bool):
                return u.inv(tid, "invalid")
            if td == 0 and ed == 0:
                return u.inv(tid, "invalid")
            if td > 0 and ed > 0 and td >= ed:
                return u.inv(tid, "invalid")
            if dm and (ed == 0 or td != 0):
                return u.inv(tid, "invalid")
            ids.add(rid)
            prefixes.add(prefix)
        return {"task_id": tid, "status": "valid"}

    def fn_render_mysql(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = (
            "host_ram_mb",
            "innodb_buffer_pool_size_mb",
            "require_secure_transport",
            "binlog_expire_logs_days",
            "slow_query_log",
        )
        missing = sorted(k for k in req if k not in d)
        if missing:
            return u.need(tid, missing)
        allowed = set(req)
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid")
        ram = u.int_in(d.get("host_ram_mb"), 256, 4194304)
        pool = u.int_in(d.get("innodb_buffer_pool_size_mb"), 16, 4194304)
        if ram is None or pool is None:
            return u.inv(tid, "invalid")
        if pool * 4 > ram * 3:
            return u.inv(tid, "invalid")
        if d.get("require_secure_transport") != "ON":
            return u.inv(tid, "invalid")
        days = u.int_in(d.get("binlog_expire_logs_days"), 1, 30)
        if days is None:
            return u.inv(tid, "invalid")
        if d.get("slow_query_log") != "ON":
            return u.inv(tid, "invalid")
        return {"task_id": tid, "status": "valid"}

    def fn_render_netplan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = ("addresses", "gateway", "renderer", "mode", "routes")
        missing = sorted(k for k in req if k not in d)
        if missing:
            return u.need(tid, missing)
        allowed = set(req)
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid")
        pass
        addrs = d.get("addresses")
        if not isinstance(addrs, list) or len(addrs) == 0 or len(addrs) > 32:
            return u.inv(tid, "invalid")
        for a in addrs:
            if not isinstance(a, str) or "/" not in a:
                return u.inv(tid, "invalid")
            try:
                ipaddress.ip_interface(a)
            except Exception:
                return u.inv(tid, "invalid")
        gw = d.get("gateway")
        if not isinstance(gw, str) or gw == "":
            return u.inv(tid, "invalid")
        try:
            ipaddress.ip_address(gw)
        except Exception:
            return u.inv(tid, "invalid")
        if d.get("renderer") not in ("networkd", "NetworkManager"):
            return u.inv(tid, "invalid")
        if d.get("mode") != "0600":
            return u.inv(tid, "invalid")
        routes = d.get("routes")
        if not isinstance(routes, list) or len(routes) > 32:
            return u.inv(tid, "invalid")
        counts = {}
        for r in routes:
            if not isinstance(r, dict):
                return u.inv(tid, "invalid")
            if set(r.keys()) != {"table", "to", "via"}:
                return u.inv(tid, "invalid")
            table = u.int_in(r.get("table"), 1, 252)
            if table is None:
                return u.inv(tid, "invalid")
            to = r.get("to")
            via = r.get("via")
            if not isinstance(to, str) or not isinstance(via, str):
                return u.inv(tid, "invalid")
            try:
                ipaddress.ip_address(via)
            except Exception:
                return u.inv(tid, "invalid")
            if to == "default":
                counts[table] = counts.get(table, 0) + 1
                if counts[table] > 1:
                    return u.inv(tid, "invalid")
            else:
                if "/" not in to:
                    return u.inv(tid, "invalid")
                try:
                    ipaddress.ip_network(to, strict=False)
                except Exception:
                    return u.inv(tid, "invalid")
        return {"task_id": tid, "status": "valid"}

    def fn_render_nmconn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = ("uuid", "dns", "method", "address", "gateway", "mode")
        missing = sorted(k for k in req if k not in d)
        if missing:
            return u.need(tid, missing)
        allowed = set(req)
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid")
        pass
        import re

        uid = d.get("uuid")
        if not isinstance(uid, str):
            return u.inv(tid, "invalid")
        pat = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$")
        if pat.match(uid) is None:
            return u.inv(tid, "invalid")
        dns = d.get("dns")
        if not isinstance(dns, str) or dns == "" or not dns.endswith(";") or ";;" in dns:
            return u.inv(tid, "invalid")
        parts = dns.split(";")
        if parts[-1] != "" or len(parts) < 2 or len(parts) > 17:
            return u.inv(tid, "invalid")
        for part in parts[:-1]:
            if part == "":
                return u.inv(tid, "invalid")
            try:
                ipaddress.ip_address(part)
            except Exception:
                return u.inv(tid, "invalid")
        method = d.get("method")
        if method not in ("manual", "auto"):
            return u.inv(tid, "invalid")
        address = d.get("address")
        gateway = d.get("gateway")
        if not isinstance(address, str) or not isinstance(gateway, str):
            return u.inv(tid, "invalid")
        if method == "manual":
            if "/" not in address:
                return u.inv(tid, "invalid")
            try:
                iface = ipaddress.ip_interface(address)
                gwa = ipaddress.ip_address(gateway)
            except Exception:
                return u.inv(tid, "invalid")
            if gwa.version != iface.version or gwa not in iface.network:
                return u.inv(tid, "invalid")
        else:
            if address != "" or gateway != "":
                return u.inv(tid, "invalid")
        if d.get("mode") != "0600":
            return u.inv(tid, "invalid")
        return {"task_id": tid, "status": "valid"}

    def fn_render_nfs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = ("exports",)
        missing = sorted(k for k in req if k not in d)
        if missing:
            return u.need(tid, missing)
        if any(k != "exports" for k in d):
            return u.inv(tid, "invalid")
        exports = d.get("exports")
        if not isinstance(exports, list) or len(exports) == 0 or len(exports) > 32:
            return u.inv(tid, "invalid")
        pass
        seen = []
        for e in exports:
            if not isinstance(e, dict):
                return u.inv(tid, "invalid")
            if set(e.keys()) != {"path", "cidr", "options"}:
                return u.inv(tid, "invalid")
            path = e.get("path")
            if not isinstance(path, str) or not path.startswith("/") or ".." in path.split("/"):
                return u.inv(tid, "invalid")
            cidr = e.get("cidr")
            if not isinstance(cidr, str) or "*" in cidr or "/" not in cidr:
                return u.inv(tid, "invalid")
            try:
                net = ipaddress.ip_network(cidr, strict=False)
            except Exception:
                return u.inv(tid, "invalid")
            opts = e.get("options")
            if not isinstance(opts, str) or opts == "":
                return u.inv(tid, "invalid")
            tokens = [t.strip() for t in opts.split(",") if t.strip() != ""]
            if not tokens:
                return u.inv(tid, "invalid")
            for t in tokens:
                if t in ("insecure", "insecure_locks"):
                    return u.inv(tid, "invalid")
            if "no_root_squash" in tokens:
                if not net.is_private or net.is_unspecified or net.prefixlen < 8:
                    return u.inv(tid, "invalid")
            for prev_path, prev_net in seen:
                if prev_path == path:
                    if prev_net.version == net.version and prev_net.overlaps(net):
                        return u.inv(tid, "invalid")
            seen.append((path, net))
        return {"task_id": tid, "status": "valid"}

    RENDER_FNS = {
        "sec-minio-ilm-lifecycle": fn_render_minio,
        "sec-mysql-mycnf-audit": fn_render_mysql,
        "sec-netplan-yaml-lint": fn_render_netplan,
        "sec-networkmanager-nmconn": fn_render_nmconn,
        "sec-nfs-exports-lint": fn_render_nfs,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "postfix_maincf": "sec-postfix-maincf-audit",
        "pg_hba_rules": "sec-postgres-pg-hba-audit",
        "pg_tune_spec": "sec-postgres-tuning-calc",
        "postmortem_md": "sec-postmortem-action-lint",
        "prom_scrape_yml": "sec-prometheus-scrape-lint",
    }

    def render_postfix(tid, d, u):
        raw = d.get("raw") if type(d) is dict else None
        if type(raw) is not str or not raw or len(raw) > 4000:
            return u.inv(tid, "policy_violation")
        kv = {}
        for line in raw.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if "=" not in s:
                return u.inv(tid, "policy_violation")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or k in kv:
                return u.inv(tid, "policy_violation")
            kv[k] = v
        req = ("disable_vrfy_command", "smtpd_tls_security_level", "mynetworks", "smtpd_relay_restrictions")
        miss = [k for k in req if k not in kv]
        if miss:
            return u.need(tid, miss)
        if kv["disable_vrfy_command"].lower() != "yes":
            return u.inv(tid, "policy_violation")
        lvl = kv["smtpd_tls_security_level"].lower()
        order = {"none": 0, "may": 1, "encrypt": 2, "dane": 3, "dane-only": 4, "fingerprint": 5, "verify": 6, "secure": 7}
        if lvl not in order or order[lvl] < 1:
            return u.inv(tid, "policy_violation")
        pass
        nets = [x for x in kv["mynetworks"].replace(",", " ").split() if x]
        if not nets:
            return u.inv(tid, "policy_violation")
        for c in nets:
            try:
                n = ipaddress.ip_network(c, strict=True)
            except Exception:
                return u.inv(tid, "policy_violation")
            if n.prefixlen == 0 or not ((n.is_private or n.is_loopback or n.is_link_local) and not n.is_unspecified):
                return u.inv(tid, "policy_violation")
        toks = [t for t in kv["smtpd_relay_restrictions"].replace(",", " ").split() if t]
        if not toks or "permit" in toks or not any(t.startswith("reject") for t in toks):
            return u.inv(tid, "policy_violation")
        return {"task_id": tid, "status": "valid", "disable_vrfy": True, "tls_level": lvl,
                "mynetworks_count": len(nets), "relay_ok": True}

    def render_hba(tid, d, u):
        raw = d.get("rules") if type(d) is dict else None
        if type(raw) is not str or not raw or len(raw) > 8000:
            return u.inv(tid, "policy_violation")
        pass
        rules = []
        for line in raw.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            t = s.split()
            if len(t) < 4:
                return u.inv(tid, "policy_violation")
            typ, db, usr = t[0], t[1], t[2]
            if typ not in ("local", "host", "hostssl", "hostnossl", "hostgssenc", "hostnogssenc"):
                return u.inv(tid, "policy_violation")
            if typ == "local":
                addr, meth = None, t[3]
            else:
                if len(t) < 5:
                    return u.inv(tid, "policy_violation")
                addr, meth = t[3], t[4]
            if meth != "scram-sha-256":
                return u.inv(tid, "policy_violation")
            net = None
            if addr is not None:
                try:
                    net = ipaddress.ip_network(addr, strict=True)
                except Exception:
                    return u.inv(tid, "policy_violation")
                if not net.is_loopback and typ != "hostssl":
                    return u.inv(tid, "policy_violation")
            rules.append((typ, db, usr, net))
        if not rules:
            return u.inv(tid, "policy_violation")
        for i in range(len(rules)):
            _, db1, u1, n1 = rules[i]
            for j in range(i + 1, len(rules)):
                _, db2, u2, n2 = rules[j]
                if not (db1 == "all" or db1 == db2) or not (u1 == "all" or u1 == u2):
                    continue
                if n1 is None or n2 is None:
                    continue
                if n1.version == n2.version and n1.prefixlen <= n2.prefixlen and n2.subnet_of(n1):
                    return u.inv(tid, "policy_violation")
        hs = sum(1 for r in rules if r[0] == "hostssl")
        return {"task_id": tid, "status": "valid", "rules": len(rules), "hostssl": hs, "scram_only": True}

    def render_tune(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "policy_violation")
        ram = u.int_in(d.get("ram_gib"), 1, 4096)
        cpu = u.int_in(d.get("vcpus"), 1, 512)
        nvme = u.int_in(d.get("nvme_gib"), 1, 100000)
        mc = u.int_in(d.get("max_connections"), 1, 10000)
        if ram is None or cpu is None or nvme is None or mc is None:
            return u.inv(tid, "policy_violation")
        ram_mb = ram * 1024
        shared = u.div_he(ram_mb, 4)
        eff = u.div_he(ram_mb * 3, 4)
        maint = u.div_he(ram_mb, 16)
        if maint < 64:
            maint = 64
        if maint > 2048:
            maint = 2048
        wm = u.div_he(ram_mb, mc * 8)
        if wm < 1:
            wm = 1
        if wm > 64:
            wm = 64
        if shared <= 0 or shared > ram_mb or eff > ram_mb or maint > ram_mb or wm * mc > ram_mb:
            return u.inv(tid, "policy_violation")
        conf = f"shared_buffers={shared}MB; effective_cache_size={eff}MB; maintenance_work_mem={maint}MB; work_mem={wm}MB; max_connections={mc}"
        return {"task_id": tid, "status": "valid", "shared_buffers_mb": shared,
                "effective_cache_size_mb": eff, "maintenance_work_mem_mb": maint,
                "work_mem_mb": wm, "ram_mb": ram_mb, "conf": conf}

    def render_postmortem(tid, d, u):
        md = d.get("markdown") if type(d) is dict else None
        if type(md) is not str or not md or len(md) > 8000:
            return u.inv(tid, "policy_violation")
        sections = {}
        cur = None
        buf = []
        for line in md.splitlines():
            s = line.rstrip()
            if s.startswith("## ") or s.startswith("# "):
                if s.startswith("## "):
                    name = s[3:].strip()
                else:
                    name = s[2:].strip()
                if cur is not None:
                    sections[cur] = "\n".join(buf).strip()
                cur, buf = name, []
            elif cur is not None:
                buf.append(s)
        if cur is not None:
            sections[cur] = "\n".join(buf).strip()
        req = ("Summary", "Impact", "Root Cause", "Timeline", "Action Items")
        miss = [k.lower().replace(" ", "_") for k in req if k not in sections or not sections[k]]
        if miss:
            return u.need(tid, miss)
        actions = [ln.strip() for ln in sections["Action Items"].splitlines() if ln.strip().startswith("- ")]
        if not actions:
            return u.inv(tid, "policy_violation")
        count = 0
        for ln in actions:
            toks = ln.strip()[2:].split()
            owner = ticket = due = None
            for t in toks:
                if "=" in t:
                    k, v = t.split("=", 1)
                    if k == "owner" and owner is None:
                        owner = v
                    elif k == "ticket" and ticket is None:
                        ticket = v
                    elif k == "due" and due is None:
                        due = v
            if u.str_id(owner, 40) is None:
                return u.inv(tid, "policy_violation")
            if type(ticket) is not str or not (3 <= len(ticket) <= 30) or "-" not in ticket:
                return u.inv(tid, "policy_violation")
            if not all(("A" <= c <= "Z") or ("0" <= c <= "9") or c == "-" for c in ticket):
                return u.inv(tid, "policy_violation")
            if not any("0" <= c <= "9" for c in ticket):
                return u.inv(tid, "policy_violation")
            if due is None or u.parse_date(due) is None:
                return u.inv(tid, "policy_violation")
            count += 1
        return {"task_id": tid, "status": "valid", "sections": 5, "actions": count, "owners_ok": True}

    def render_prometheus(tid, d, u):
        yml = d.get("yml") if type(d) is dict else None
        if type(yml) is not str or not yml or len(yml) > 8000:
            return u.inv(tid, "policy_violation")

        def dur(v):
            if type(v) is not str or len(v) < 2 or len(v) > 8:
                return None
            unit, num = v[-1], v[:-1]
            if not num or not all("0" <= c <= "9" for c in num):
                return None
            n = int(num)
            mult = {"s": 1, "m": 60, "h": 3600, "d": 86400}.get(unit)
            return None if mult is None else n * mult

        jobs = []
        cur = None
        keys = ("job_name", "scrape_interval", "scrape_timeout", "scheme", "bearer_token_file", "relabel_actions")
        for line in yml.splitlines():
            s = line.strip()
            if not s or s.startswith("#") or s == "scrape_configs:":
                continue
            if s.startswith("- "):
                s = s[2:].strip()
                if s.startswith("job_name:"):
                    if cur is not None:
                        jobs.append(cur)
                    cur = {}
                elif cur is None:
                    return u.inv(tid, "policy_violation")
            if ":" not in s or cur is None:
                return u.inv(tid, "policy_violation")
            k, v = s.split(":", 1)
            k, v = k.strip(), v.strip()
            if k not in keys or k in cur:
                return u.inv(tid, "policy_violation")
            cur[k] = v
        if cur is not None:
            jobs.append(cur)
        if not jobs:
            return u.inv(tid, "policy_violation")
        seen = set()
        allowed = {"replace", "keep", "drop", "hashmod", "labelmap", "labeldrop", "labelkeep", "lowercase", "uppercase"}
        for jb in jobs:
            jn = u.str_id(jb.get("job_name"), 80)
            if jn is None or jn in seen:
                return u.inv(tid, "policy_violation")
            seen.add(jn)
            iv, to = dur(jb.get("scrape_interval")), dur(jb.get("scrape_timeout"))
            if iv is None or to is None or iv <= 0 or to <= 0 or to >= iv:
                return u.inv(tid, "policy_violation")
            if jb.get("scheme") != "https":
                return u.inv(tid, "policy_violation")
            bt = u.str_id(jb.get("bearer_token_file"), 200)
            if bt is None or not bt.startswith("/") or any(c.isspace() for c in bt):
                return u.inv(tid, "policy_violation")
            ra = jb.get("relabel_actions")
            if type(ra) is not str or not ra:
                return u.inv(tid, "policy_violation")
            acts = [x for x in ra.split(",") if x]
            if not acts or any(x not in allowed for x in acts):
                return u.inv(tid, "policy_violation")
        return {"task_id": tid, "status": "valid", "jobs": len(jobs), "all_https": True, "timeout_ok": True}

    RENDER_FNS = {
        "sec-postfix-maincf-audit": render_postfix,
        "sec-postgres-pg-hba-audit": render_hba,
        "sec-postgres-tuning-calc": render_tune,
        "sec-postmortem-action-lint": render_postmortem,
        "sec-prometheus-scrape-lint": render_prometheus,
    }

    _MD = "## Summary\nA\n## Impact\nB\n## Root Cause\nC\n## Timeline\nD\n## Action Items\n- owner=Ann ticket=OPS-1 due=2026-01-15 fix\n"

    _MD2 = "## Summary\nS\n## Impact\nI\n## Root Cause\nR\n## Timeline\nT\n## Action Items\n- owner=Bob ticket=OPS-9 due=2026-02-01 patch\n"

    _MD_BAD = "## Summary\nS\n## Impact\nI\n## Root Cause\nR\n## Timeline\nT\n## Action Items\n- owner=Bob ticket=bad due=2026-02-01 patch\n"

    _YML = "scrape_configs:\n- job_name: api\n  scrape_interval: 30s\n  scrape_timeout: 10s\n  scheme: https\n  bearer_token_file: /etc/p/token\n  relabel_actions: replace\n"

    _YML2 = "scrape_configs:\n- job_name: node\n  scrape_interval: 60s\n  scrape_timeout: 15s\n  scheme: https\n  bearer_token_file: /etc/p/tok\n  relabel_actions: replace,keep\n"

    _YML_BAD = "scrape_configs:\n- job_name: api\n  scrape_interval: 10s\n  scrape_timeout: 10s\n  scheme: https\n  bearer_token_file: /etc/p/token\n  relabel_actions: replace\n"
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
