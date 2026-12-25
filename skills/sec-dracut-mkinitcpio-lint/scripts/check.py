#!/usr/bin/env python3
"""Clean-room independent verifier for sec-dracut-mkinitcpio-lint."""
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
    def fn_check_hooks(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("hooks", "modules", "microcode"):
            if k not in d or d[k] is None:
                miss.append(k)
        if len(miss) > 0:
            return u.need(tid, miss)
        hooks = d["hooks"]
        modules = d["modules"]
        microcode = d["microcode"]
        def good(x, cap):
            if not isinstance(x, str) or len(x) == 0 or len(x) > cap:
                return False
            for c in x:
                if not (c.isalnum() or c == "_" or c == "-"):
                    return False
            return True
        if not isinstance(hooks, list) or len(hooks) == 0 or len(hooks) > 50:
            return u.inv(tid, "bad_hooks")
        if not isinstance(modules, list) or len(modules) == 0 or len(modules) > 100:
            return u.inv(tid, "bad_modules")
        allowed = ("intel-ucode", "amd-ucode", "none")
        if not isinstance(microcode, str) or microcode not in allowed:
            return u.inv(tid, "bad_microcode")
        hs = set()
        for x in hooks:
            if not good(x, 40):
                return u.inv(tid, "bad_hooks")
            if x in hs:
                return u.inv(tid, "duplicate_hook")
            hs.add(x)
        ms = set()
        for x in modules:
            if not good(x, 40):
                return u.inv(tid, "bad_modules")
            if x in ms:
                return u.inv(tid, "duplicate_module")
            ms.add(x)
        enc_pos = -1
        enc_n = 0
        for i in range(len(hooks)):
            if hooks[i] == "encrypt" or hooks[i] == "sd-encrypt":
                enc_n += 1
                if enc_pos < 0:
                    enc_pos = i
        if enc_n == 0:
            return u.inv(tid, "missing_encrypt_hook")
        if enc_n > 1:
            return u.inv(tid, "conflicting_encrypt_hooks")
        if "lvm2" not in hs:
            return u.inv(tid, "missing_lvm2_hook")
        if "filesystems" not in hs:
            return u.inv(tid, "missing_filesystems_hook")
        if enc_pos >= hooks.index("lvm2") or enc_pos >= hooks.index("filesystems"):
            return u.inv(tid, "hook_order")
        if "dm_crypt" not in ms:
            return u.inv(tid, "missing_dm_crypt_module")
        return {"task_id": tid, "status": "valid"}

    def fn_check_earthfile(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "targets" not in d or d["targets"] is None:
            return u.need(tid, ["targets"])
        targets = d["targets"]
        if not isinstance(targets, list) or len(targets) == 0 or len(targets) > 100:
            return u.inv(tid, "bad_targets")
        hexs = set("0123456789abcdefABCDEF")
        def ident(x, cap):
            if not isinstance(x, str) or len(x) == 0 or len(x) > cap:
                return False
            for c in x:
                if not (c.isalnum() or c == "_" or c == "-"):
                    return False
            return True
        all_names = set()
        rows = []
        for t in targets:
            if not isinstance(t, dict) or "name" not in t or "from" not in t or t["name"] is None or t["from"] is None:
                return u.inv(tid, "bad_target")
            name = t["name"]
            frm = t["from"]
            if not ident(name, 64):
                return u.inv(tid, "bad_target_name")
            if name in all_names:
                return u.inv(tid, "duplicate_target")
            all_names.add(name)
            if not isinstance(frm, str) or len(frm) == 0 or len(frm) > 200:
                return u.inv(tid, "bad_from")
            if any(c.isspace() for c in frm):
                return u.inv(tid, "bad_from")
            if "@sha256:" not in frm:
                return u.inv(tid, "unpinned_from")
            parts = frm.split("@sha256:", 1)
            if len(parts[0]) == 0 or len(parts[1]) != 64:
                return u.inv(tid, "unpinned_from")
            for c in parts[1]:
                if c not in hexs:
                    return u.inv(tid, "unpinned_from")
            deps = t.get("deps", [])
            if deps is None:
                deps = []
            if not isinstance(deps, list) or len(deps) > 100:
                return u.inv(tid, "bad_deps")
            clean_deps = []
            for dep in deps:
                if not isinstance(dep, str):
                    return u.inv(tid, "bad_deps")
                ref = dep[1:] if dep.startswith("+") else dep
                if not ident(ref, 64):
                    return u.inv(tid, "bad_deps")
                if ref in clean_deps:
                    return u.inv(tid, "duplicate_dep")
                clean_deps.append(ref)
            saves = t.get("saves", [])
            if saves is None:
                saves = []
            if not isinstance(saves, list) or len(saves) > 100:
                return u.inv(tid, "bad_saves")
            clean_saves = []
            for sp in saves:
                if not isinstance(sp, str) or len(sp) == 0 or len(sp) > 200:
                    return u.inv(tid, "bad_save_path")
                if sp.startswith("/") or sp.startswith("\\"):
                    return u.inv(tid, "bad_save_path")
                if any(c.isspace() or c == "\\" for c in sp):
                    return u.inv(tid, "bad_save_path")
                ok = True
                for seg in sp.split("/"):
                    if seg == "" or seg == "." or seg == "..":
                        ok = False
                        break
                if not ok:
                    return u.inv(tid, "bad_save_path")
                if sp in clean_saves:
                    return u.inv(tid, "duplicate_save")
                clean_saves.append(sp)
            rows.append((name, clean_deps))
        for name, deps in rows:
            for dep in deps:
                if dep not in all_names:
                    return u.inv(tid, "unknown_dep")
        done = set()
        while True:
            before = len(done)
            for name, deps in rows:
                if name in done:
                    continue
                ready = True
                for dep in deps:
                    if dep not in done:
                        ready = False
                        break
                if ready:
                    done.add(name)
            if len(done) == before:
                break
        if len(done) != len(rows):
            return u.inv(tid, "dependency_cycle")
        return {"task_id": tid, "status": "valid"}

    def fn_check_ratelimit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "descriptors" not in d or d["descriptors"] is None:
            return u.need(tid, ["descriptors"])
        ds = d["descriptors"]
        if not isinstance(ds, list) or len(ds) == 0 or len(ds) > 200:
            return u.inv(tid, "bad_descriptors")
        paths = set()
        for item in ds:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_descriptor")
            if "path" not in item or "unit" not in item or "requests_per_unit" not in item:
                return u.inv(tid, "bad_descriptor")
            path = item["path"]
            unit = item["unit"]
            rpu = item["requests_per_unit"]
            if not isinstance(path, str) or len(path) == 0 or len(path) > 200:
                return u.inv(tid, "bad_path")
            for c in path:
                if c.isspace():
                    return u.inv(tid, "bad_path")
            if path.startswith(".") or path.endswith(".") or ".." in path:
                return u.inv(tid, "bad_path")
            for seg in path.split("."):
                if len(seg) == 0:
                    return u.inv(tid, "bad_path")
                for c in seg:
                    if not (c.isalnum() or c == "_" or c == "-" or c == "=" or c == ":"):
                        return u.inv(tid, "bad_path")
            if not isinstance(unit, str) or unit not in ("second", "minute", "hour", "day"):
                return u.inv(tid, "bad_unit")
            if not isinstance(rpu, int) or isinstance(rpu, bool) or rpu < 1 or rpu > 1000000000:
                return u.inv(tid, "bad_requests_per_unit")
            if path in paths:
                return u.inv(tid, "duplicate_path")
            paths.add(path)
        return {"task_id": tid, "status": "valid"}

    def fn_check_etcd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if "rpo_hours" not in d or d["rpo_hours"] is None:
            miss.append("rpo_hours")
        if "snapshots" not in d or d["snapshots"] is None:
            miss.append("snapshots")
        if miss:
            return u.need(tid, miss)
        rpo = d["rpo_hours"]
        snaps = d["snapshots"]
        if not isinstance(rpo, int) or isinstance(rpo, bool) or rpo < 1 or rpo > 8760:
            return u.inv(tid, "bad_rpo_hours")
        if not isinstance(snaps, list) or len(snaps) == 0 or len(snaps) > 500:
            return u.inv(tid, "bad_snapshots")
        hexs = set("0123456789abcdefABCDEF")
        last_rev = None
        for s in snaps:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_snapshot")
            if "revision" not in s or "keys" not in s or "hash" not in s or "age_hours" not in s:
                return u.inv(tid, "bad_snapshot")
            rev = s["revision"]
            keys = s["keys"]
            h = s["hash"]
            age = s["age_hours"]
            if rev is None or keys is None or h is None or age is None:
                return u.inv(tid, "bad_snapshot")
            if not isinstance(rev, int) or isinstance(rev, bool) or rev < 1 or rev > 1000000000000000000:
                return u.inv(tid, "bad_revision")
            if not isinstance(keys, int) or isinstance(keys, bool):
                return u.inv(tid, "bad_keys")
            if keys == 0:
                return u.inv(tid, "zero_keys")
            if keys < 0:
                return u.inv(tid, "bad_keys")
            if not isinstance(h, str) or len(h) < 8 or len(h) > 128:
                return u.inv(tid, "bad_hash")
            for c in h:
                if c not in hexs:
                    return u.inv(tid, "bad_hash")
            if not isinstance(age, int) or isinstance(age, bool) or age < 0 or age > 876000:
                return u.inv(tid, "bad_age")
            if last_rev is not None and rev <= last_rev:
                return u.inv(tid, "non_monotonic_revision")
            last_rev = rev
            if age > rpo:
                return u.inv(tid, "stale_snapshot")
        return {"task_id": tid, "status": "valid"}

    def fn_check_apt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("allowed_origins", "automatic_reboot_time", "remove_unused_kernel_packages"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        origins = d["allowed_origins"]
        rtime = d["automatic_reboot_time"]
        remove_flag = d["remove_unused_kernel_packages"]
        if not isinstance(origins, list) or len(origins) == 0 or len(origins) > 50:
            return u.inv(tid, "bad_allowed_origins")
        seen = set()
        sec = False
        for o in origins:
            if not isinstance(o, str) or len(o) == 0 or len(o) > 120:
                return u.inv(tid, "bad_allowed_origins")
            for c in o:
                if c.isspace():
                    return u.inv(tid, "bad_allowed_origins")
            if o in seen:
                return u.inv(tid, "duplicate_origin")
            seen.add(o)
            if "-security" in o.lower():
                sec = True
        if not sec:
            return u.inv(tid, "missing_security_origin")
        if not isinstance(rtime, str) or len(rtime) != 5 or rtime[2] != ":":
            return u.inv(tid, "bad_reboot_time")
        hh = rtime[0:2]
        mm = rtime[3:5]
        if not hh.isascii() or not mm.isascii() or not hh.isdigit() or not mm.isdigit():
            return u.inv(tid, "bad_reboot_time")
        if int(hh) > 23 or int(mm) > 59:
            return u.inv(tid, "bad_reboot_time")
        if not isinstance(remove_flag, bool):
            return u.inv(tid, "bad_remove_flag")
        if remove_flag is False:
            return u.inv(tid, "remove_unused_disabled")
        return {"task_id": tid, "status": "valid"}

    ROUTES = {
        "hook_order": "sec-dracut-mkinitcpio-lint",
        "earthfile_dag": "sec-earthly-earthfile-lint",
        "ratelimit_lint": "sec-envoy-ratelimit-yaml",
        "etcd_snapshot": "sec-etcd-snapshot-verify",
        "apt_unattended": "sec-etckeeper-unattended-apt",
    }

    CHECK_FNS = {
        "sec-dracut-mkinitcpio-lint": fn_check_hooks,
        "sec-earthly-earthfile-lint": fn_check_earthfile,
        "sec-envoy-ratelimit-yaml": fn_check_ratelimit,
        "sec-etcd-snapshot-verify": fn_check_etcd,
        "sec-etckeeper-unattended-apt": fn_check_apt,
    }

    H1 = "0123456789abcdef" * 4

    H2 = "fedcba9876543210" * 4

    H3 = "00112233445566778899aabbccddeeff" * 2
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "fluentbit_config_lint": "sec-fluentbit-config-lint",
        "gha_artifact_retention": "sec-gha-artifact-retention",
        "gha_cache_key_audit": "sec-gha-cache-key-audit",
        "gha_environment_deploy": "sec-gha-environment-deploy",
        "gha_matrix_include_valid": "sec-gha-matrix-include-valid",
    }

    def fn_check_fluentbit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        needed = ("tags", "matches", "limits")
        absent = []
        for key in needed:
            if key not in d or d[key] is None:
                absent.append(key)
        if absent:
            return u.need(tid, absent)
        tag_list = d["tags"]
        match_list = d["matches"]
        limit_list = d["limits"]
        if not (isinstance(tag_list, list) and isinstance(match_list, list) and isinstance(limit_list, list)):
            return u.inv(tid, "bad_type")
        if len(tag_list) == 0 or len(match_list) == 0 or len(limit_list) == 0:
            return u.inv(tid, "empty_field")
        if len(tag_list) > 20 or len(match_list) > 20 or len(limit_list) > 20:
            return u.inv(tid, "too_many")
        for t in tag_list:
            if not isinstance(t, str) or len(t) == 0 or len(t) > 80:
                return u.inv(tid, "bad_tag")
        for m in match_list:
            if not isinstance(m, str) or len(m) == 0 or len(m) > 80:
                return u.inv(tid, "bad_match")
        for t in tag_list:
            hit = False
            for m in match_list:
                if m == "*" or m == t:
                    hit = True
                elif m.endswith("*") and t.startswith(m[:-1]):
                    hit = True
                if hit:
                    break
            if not hit:
                return u.inv(tid, "unrouted_tag")
        for lim in limit_list:
            if not isinstance(lim, str) or len(lim) == 0 or len(lim) > 20:
                return u.inv(tid, "bad_mem_limit")
            s = lim.strip()
            ok = False
            if s:
                for suf in ("GB", "MB", "KB"):
                    if s.endswith(suf):
                        body = s[:-len(suf)]
                        if body and all("0" <= ch <= "9" for ch in body) and int(body) > 0:
                            ok = True
                        break
            if not ok:
                return u.inv(tid, "bad_mem_limit")
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": len(tag_list),
            "match_count": len(match_list),
            "limit_count": len(limit_list),
        }

    def fn_check_artifact(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need_fields = ("retention_days", "if_no_files_found", "upload_paths")
        lacking = [f for f in need_fields if f not in d or d[f] is None]
        if lacking:
            return u.need(tid, lacking)
        rdays = d["retention_days"]
        if type(rdays) is not int:
            return u.inv(tid, "bad_type")
        checked_days = u.int_in(rdays, 1, 90)
        if checked_days is None:
            return u.inv(tid, "retention_out_of_range")
        mode = d["if_no_files_found"]
        if not isinstance(mode, str):
            return u.inv(tid, "bad_type")
        if mode != "error":
            return u.inv(tid, "if_no_files_not_error")
        plist = d["upload_paths"]
        if not isinstance(plist, list):
            return u.inv(tid, "bad_type")
        if len(plist) == 0:
            return u.inv(tid, "empty_paths")
        if len(plist) > 20:
            return u.inv(tid, "too_many")
        for item in plist:
            if not isinstance(item, str) or len(item) == 0 or len(item) > 120:
                return u.inv(tid, "bad_path")
            trimmed = item.strip()
            lower = trimmed.lower()
            root_like = lower in (".", "./", "/", "*", "**", "**/*")
            if root_like or trimmed.startswith("*") or trimmed.startswith("/"):
                return u.inv(tid, "broad_upload")
            for bad in (".env", "credential", "id_rsa", "secret", ".pem", ".key"):
                if bad in lower:
                    return u.inv(tid, "secret_path")
        return {
            "task_id": tid,
            "status": "valid",
            "retention_days": checked_days,
            "path_count": len(plist),
        }

    def fn_check_cache(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("cache_key", "restore_keys", "pull_request")
        missing_keys = []
        for key_name in required:
            if key_name not in d or d[key_name] is None:
                missing_keys.append(key_name)
        if missing_keys:
            return u.need(tid, missing_keys)
        ckey = d["cache_key"]
        if not isinstance(ckey, str) or len(ckey) == 0 or len(ckey) > 200:
            return u.inv(tid, "bad_cache_key")
        if "runner.os" not in ckey:
            return u.inv(tid, "missing_runner_os")
        if "hashFiles(" not in ckey:
            return u.inv(tid, "missing_lockfile_hash")
        ck_low = ckey.lower()
        has_lock = False
        for lock_name in (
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
            if lock_name in ck_low:
                has_lock = True
                break
        if not has_lock:
            return u.inv(tid, "missing_lockfile_hash")
        rkeys = d["restore_keys"]
        if not isinstance(rkeys, list):
            return u.inv(tid, "bad_type")
        if len(rkeys) > 20:
            return u.inv(tid, "too_many")
        for rk in rkeys:
            if not isinstance(rk, str) or len(rk) == 0 or len(rk) > 200:
                return u.inv(tid, "bad_restore_key")
            if "runner.os" not in rk:
                return u.inv(tid, "unsafe_restore_key")
            if "hashfiles(" in rk.lower():
                return u.inv(tid, "unsafe_restore_key")
            if rk.strip() in ("*", "**", "runner.os", "${{ runner.os }}"):
                return u.inv(tid, "unsafe_restore_key")
        pr_flag = d["pull_request"]
        if not isinstance(pr_flag, bool):
            return u.inv(tid, "bad_type")
        if pr_flag is True and len(rkeys) > 0:
            return u.inv(tid, "unsafe_pr_restore")
        return {
            "task_id": tid,
            "status": "valid",
            "restore_count": len(rkeys),
            "pull_request": pr_flag,
        }

    def fn_check_deploy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("environment", "concurrency_group", "cancel_in_progress", "branches")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        env_name = d["environment"]
        if not isinstance(env_name, str) or len(env_name) == 0 or len(env_name) > 80:
            return u.inv(tid, "bad_environment")
        if "prod" not in env_name.lower():
            return u.inv(tid, "missing_environment")
        cgroup = d["concurrency_group"]
        if not isinstance(cgroup, str) or len(cgroup) == 0 or len(cgroup) > 120:
            return u.inv(tid, "bad_concurrency")
        cancel_flag = d["cancel_in_progress"]
        if not isinstance(cancel_flag, bool):
            return u.inv(tid, "bad_type")
        if cancel_flag is True:
            return u.inv(tid, "cancel_in_progress_true")
        blist = d["branches"]
        if not isinstance(blist, list):
            return u.inv(tid, "bad_type")
        if len(blist) == 0:
            return u.inv(tid, "empty_branches")
        if len(blist) > 20:
            return u.inv(tid, "too_many")
        for br in blist:
            if not isinstance(br, str) or len(br) == 0 or len(br) > 80:
                return u.inv(tid, "bad_branch")
            allowed = br == "main" or br.startswith("release/")
            if not allowed or "*" in br:
                return u.inv(tid, "broad_trigger")
        return {
            "task_id": tid,
            "status": "valid",
            "environment": env_name,
            "branch_count": len(blist),
        }

    def fn_check_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("matrix_keys", "include_keys", "exclude_keys", "max_parallel", "fail_fast")
        lacking = [f for f in required if f not in d or d[f] is None]
        if lacking:
            return u.need(tid, lacking)
        mk = d["matrix_keys"]
        ik = d["include_keys"]
        ek = d["exclude_keys"]
        if not isinstance(mk, list) or not isinstance(ik, list) or not isinstance(ek, list):
            return u.inv(tid, "bad_type")
        if len(mk) == 0:
            return u.inv(tid, "empty_matrix")
        if len(mk) > 20 or len(ik) > 20 or len(ek) > 20:
            return u.inv(tid, "too_many")
        for key in mk:
            if not isinstance(key, str) or len(key) == 0 or len(key) > 40:
                return u.inv(tid, "bad_matrix_key")
        if "os" not in mk or "version" not in mk:
            return u.inv(tid, "empty_cross_product")
        if len(mk) != len(set(mk)):
            return u.inv(tid, "dup_matrix_key")
        for key in ik:
            if not isinstance(key, str) or len(key) == 0 or len(key) > 40:
                return u.inv(tid, "bad_include_key")
            if key not in mk:
                return u.inv(tid, "include_key_mismatch")
        for key in ek:
            if not isinstance(key, str) or len(key) == 0 or len(key) > 40:
                return u.inv(tid, "bad_exclude_key")
            if key not in mk:
                return u.inv(tid, "exclude_key_mismatch")
        mp_raw = d["max_parallel"]
        if type(mp_raw) is not int:
            return u.inv(tid, "bad_type")
        mp = u.int_in(mp_raw, 1, 20)
        if mp is None:
            return u.inv(tid, "max_parallel_out_of_range")
        ff_val = d["fail_fast"]
        if not isinstance(ff_val, bool):
            return u.inv(tid, "bad_type")
        return {
            "task_id": tid,
            "status": "valid",
            "matrix_key_count": len(mk),
            "include_count": len(ik),
            "exclude_count": len(ek),
            "max_parallel": mp,
            "fail_fast": ff_val,
        }

    CHECK_FNS = {
        "sec-fluentbit-config-lint": fn_check_fluentbit,
        "sec-gha-artifact-retention": fn_check_artifact,
        "sec-gha-cache-key-audit": fn_check_cache,
        "sec-gha-environment-deploy": fn_check_deploy,
        "sec-gha-matrix-include-valid": fn_check_matrix,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "minio_ilm_lifecycle": "sec-minio-ilm-lifecycle",
        "mysql_mycnf_audit": "sec-mysql-mycnf-audit",
        "netplan_yaml_lint": "sec-netplan-yaml-lint",
        "nmconnection_lint": "sec-networkmanager-nmconn",
        "nfs_exports_lint": "sec-nfs-exports-lint",
    }

    def fn_check_minio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        required = ("rules",)
        missing = sorted(field for field in required if field not in d)
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key != "rules":
                return u.inv(tid, "invalid")
        rules = d.get("rules")
        if not isinstance(rules, list) or len(rules) < 1 or len(rules) > 64:
            return u.inv(tid, "invalid")
        seen_ids = set()
        seen_prefixes = set()
        needed_keys = {"id", "prefix", "transition_days", "expiry_days", "delete_marker"}
        for rule in rules:
            if not isinstance(rule, dict) or set(rule.keys()) != needed_keys:
                return u.inv(tid, "invalid")
            rid = u.str_id(rule.get("id"), 64)
            pref = rule.get("prefix")
            if rid is None or rid in seen_ids:
                return u.inv(tid, "invalid")
            if not isinstance(pref, str) or pref == "" or len(pref) > 128 or pref in seen_prefixes:
                return u.inv(tid, "invalid")
            transition = u.int_in(rule.get("transition_days"), 0, 36500)
            expiry = u.int_in(rule.get("expiry_days"), 0, 36500)
            marker = rule.get("delete_marker")
            if transition is None or expiry is None or type(marker) is not bool:
                return u.inv(tid, "invalid")
            if transition == 0 and expiry == 0:
                return u.inv(tid, "invalid")
            if transition > 0 and expiry > 0 and transition >= expiry:
                return u.inv(tid, "invalid")
            if marker is True and (expiry == 0 or transition != 0):
                return u.inv(tid, "invalid")
            seen_ids.add(rid)
            seen_prefixes.add(pref)
        return {"task_id": tid, "status": "valid"}

    def fn_check_mysql(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        required = (
            "host_ram_mb",
            "innodb_buffer_pool_size_mb",
            "require_secure_transport",
            "binlog_expire_logs_days",
            "slow_query_log",
        )
        missing = sorted(field for field in required if field not in d)
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key not in required:
                return u.inv(tid, "invalid")
        ram = u.int_in(d.get("host_ram_mb"), 256, 4194304)
        pool = u.int_in(d.get("innodb_buffer_pool_size_mb"), 16, 4194304)
        if ram is None or pool is None:
            return u.inv(tid, "invalid")
        if pool * 4 > ram * 3:
            return u.inv(tid, "invalid")
        if d.get("require_secure_transport") != "ON":
            return u.inv(tid, "invalid")
        if u.int_in(d.get("binlog_expire_logs_days"), 1, 30) is None:
            return u.inv(tid, "invalid")
        if d.get("slow_query_log") != "ON":
            return u.inv(tid, "invalid")
        return {"task_id": tid, "status": "valid"}

    def fn_check_netplan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        required = ("addresses", "gateway", "renderer", "mode", "routes")
        missing = sorted(field for field in required if field not in d)
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key not in required:
                return u.inv(tid, "invalid")
        pass
        addrs = d.get("addresses")
        if not isinstance(addrs, list) or len(addrs) < 1 or len(addrs) > 32:
            return u.inv(tid, "invalid")
        for item in addrs:
            if not isinstance(item, str) or "/" not in item:
                return u.inv(tid, "invalid")
            try:
                ipaddress.ip_interface(item)
            except Exception:
                return u.inv(tid, "invalid")
        gateway = d.get("gateway")
        if not isinstance(gateway, str) or gateway == "":
            return u.inv(tid, "invalid")
        try:
            ipaddress.ip_address(gateway)
        except Exception:
            return u.inv(tid, "invalid")
        if d.get("renderer") not in ("networkd", "NetworkManager"):
            return u.inv(tid, "invalid")
        if d.get("mode") != "0600":
            return u.inv(tid, "invalid")
        routes = d.get("routes")
        if not isinstance(routes, list) or len(routes) > 32:
            return u.inv(tid, "invalid")
        defaults = {}
        for route in routes:
            if not isinstance(route, dict) or set(route.keys()) != {"table", "to", "via"}:
                return u.inv(tid, "invalid")
            table = u.int_in(route.get("table"), 1, 252)
            dest = route.get("to")
            via = route.get("via")
            if table is None or not isinstance(dest, str) or not isinstance(via, str):
                return u.inv(tid, "invalid")
            try:
                ipaddress.ip_address(via)
            except Exception:
                return u.inv(tid, "invalid")
            if dest == "default":
                defaults[table] = defaults.get(table, 0) + 1
                if defaults[table] > 1:
                    return u.inv(tid, "invalid")
            else:
                if "/" not in dest:
                    return u.inv(tid, "invalid")
                try:
                    ipaddress.ip_network(dest, strict=False)
                except Exception:
                    return u.inv(tid, "invalid")
        return {"task_id": tid, "status": "valid"}

    def fn_check_nmconn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        required = ("uuid", "dns", "method", "address", "gateway", "mode")
        missing = sorted(field for field in required if field not in d)
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key not in required:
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
        if not isinstance(dns, str) or len(dns) == 0 or not dns.endswith(";") or ";;" in dns:
            return u.inv(tid, "invalid")
        chunks = dns.split(";")
        if chunks[-1] != "" or len(chunks) < 2 or len(chunks) > 17:
            return u.inv(tid, "invalid")
        for chunk in chunks[:-1]:
            if chunk == "":
                return u.inv(tid, "invalid")
            try:
                ipaddress.ip_address(chunk)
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
        elif address != "" or gateway != "":
            return u.inv(tid, "invalid")
        if d.get("mode") != "0600":
            return u.inv(tid, "invalid")
        return {"task_id": tid, "status": "valid"}

    def fn_check_nfs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        required = ("exports",)
        missing = sorted(field for field in required if field not in d)
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key != "exports":
                return u.inv(tid, "invalid")
        exports = d.get("exports")
        if not isinstance(exports, list) or len(exports) < 1 or len(exports) > 32:
            return u.inv(tid, "invalid")
        pass
        seen = []
        for item in exports:
            if not isinstance(item, dict) or set(item.keys()) != {"path", "cidr", "options"}:
                return u.inv(tid, "invalid")
            path = item.get("path")
            cidr = item.get("cidr")
            if not isinstance(path, str) or not path.startswith("/") or ".." in path.split("/"):
                return u.inv(tid, "invalid")
            if not isinstance(cidr, str) or "*" in cidr or "/" not in cidr:
                return u.inv(tid, "invalid")
            try:
                net = ipaddress.ip_network(cidr, strict=False)
            except Exception:
                return u.inv(tid, "invalid")
            opts = item.get("options")
            if not isinstance(opts, str) or opts == "":
                return u.inv(tid, "invalid")
            tokens = [t.strip() for t in opts.split(",") if t.strip() != ""]
            if len(tokens) == 0:
                return u.inv(tid, "invalid")
            for token in tokens:
                if token in ("insecure", "insecure_locks"):
                    return u.inv(tid, "invalid")
            if "no_root_squash" in tokens and (not net.is_private or net.is_unspecified or net.prefixlen < 8):
                return u.inv(tid, "invalid")
            for old_path, old_net in seen:
                if old_path == path and old_net.version == net.version and old_net.overlaps(net):
                    return u.inv(tid, "invalid")
            seen.append((path, net))
        return {"task_id": tid, "status": "valid"}

    CHECK_FNS = {
        "sec-minio-ilm-lifecycle": fn_check_minio,
        "sec-mysql-mycnf-audit": fn_check_mysql,
        "sec-netplan-yaml-lint": fn_check_netplan,
        "sec-networkmanager-nmconn": fn_check_nmconn,
        "sec-nfs-exports-lint": fn_check_nfs,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "postfix_maincf": "sec-postfix-maincf-audit",
        "pg_hba_rules": "sec-postgres-pg-hba-audit",
        "pg_tune_spec": "sec-postgres-tuning-calc",
        "postmortem_md": "sec-postmortem-action-lint",
        "prom_scrape_yml": "sec-prometheus-scrape-lint",
    }

    def check_postfix(tid, d, u):
        raw = d.get("raw") if type(d) is dict else None
        if not isinstance(raw, str) or len(raw) == 0 or len(raw) > 4000:
            return u.inv(tid, "policy_violation")
        pass
        pairs = {}
        lines = raw.splitlines()
        for ln in lines:
            st = ln.strip()
            if st == "" or st[:1] == "#":
                continue
            pos = st.find("=")
            if pos <= 0:
                return u.inv(tid, "policy_violation")
            key = st[:pos].strip()
            val = st[pos + 1:].strip()
            if key == "" or key in pairs:
                return u.inv(tid, "policy_violation")
            pairs[key] = val
        needed = ["disable_vrfy_command", "smtpd_tls_security_level", "mynetworks", "smtpd_relay_restrictions"]
        absent = [k for k in needed if k not in pairs]
        if len(absent) > 0:
            return u.need(tid, absent)
        if pairs["disable_vrfy_command"].lower() != "yes":
            return u.inv(tid, "policy_violation")
        rank = {"none": 0, "may": 1, "encrypt": 2, "dane": 3, "dane-only": 4, "fingerprint": 5, "verify": 6, "secure": 7}
        level = pairs["smtpd_tls_security_level"].lower()
        if level not in rank or rank[level] < rank["may"]:
            return u.inv(tid, "policy_violation")
        parts = pairs["mynetworks"].replace(",", " ").split()
        if len(parts) == 0:
            return u.inv(tid, "policy_violation")
        for item in parts:
            try:
                net = ipaddress.ip_network(item, strict=True)
            except ValueError:
                return u.inv(tid, "policy_violation")
            except Exception:
                return u.inv(tid, "policy_violation")
            allowed = (net.is_private or net.is_loopback or net.is_link_local) and not net.is_unspecified
            if net.prefixlen == 0 or not allowed:
                return u.inv(tid, "policy_violation")
        relay = pairs["smtpd_relay_restrictions"].replace(",", " ").split()
        if len(relay) == 0 or ("permit" in relay) or not any(x[:6] == "reject" for x in relay):
            return u.inv(tid, "policy_violation")
        return {"task_id": tid, "status": "valid", "disable_vrfy": True, "tls_level": level,
                "mynetworks_count": len(parts), "relay_ok": True}

    def check_hba(tid, d, u):
        raw = d.get("rules") if type(d) is dict else None
        if not isinstance(raw, str) or len(raw) == 0 or len(raw) > 8000:
            return u.inv(tid, "policy_violation")
        pass
        parsed = []
        for ln in raw.splitlines():
            st = ln.strip()
            if st == "" or st[:1] == "#":
                continue
            cols = st.split()
            if len(cols) < 4:
                return u.inv(tid, "policy_violation")
            kind = cols[0]
            if kind not in ("local", "host", "hostssl", "hostnossl", "hostgssenc", "hostnogssenc"):
                return u.inv(tid, "policy_violation")
            if kind == "local":
                addr = None
                method = cols[3]
            else:
                if len(cols) < 5:
                    return u.inv(tid, "policy_violation")
                addr = cols[3]
                method = cols[4]
            if method != "scram-sha-256":
                return u.inv(tid, "policy_violation")
            net = None
            if addr is not None:
                try:
                    net = ipaddress.ip_network(addr, strict=True)
                except Exception:
                    return u.inv(tid, "policy_violation")
                if kind != "hostssl" and not net.is_loopback:
                    return u.inv(tid, "policy_violation")
            parsed.append((kind, cols[1], cols[2], net))
        if len(parsed) == 0:
            return u.inv(tid, "policy_violation")
        for a in range(len(parsed)):
            for b in range(a + 1, len(parsed)):
                r1, r2 = parsed[a], parsed[b]
                if r1[1] != "all" and r1[1] != r2[1]:
                    continue
                if r1[2] != "all" and r1[2] != r2[2]:
                    continue
                if r1[3] is None or r2[3] is None:
                    continue
                if r1[3].version != r2[3].version:
                    continue
                if r1[3].prefixlen <= r2[3].prefixlen and r2[3].subnet_of(r1[3]):
                    return u.inv(tid, "policy_violation")
        return {"task_id": tid, "status": "valid", "rules": len(parsed),
                "hostssl": len([r for r in parsed if r[0] == "hostssl"]), "scram_only": True}

    def check_tune(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "policy_violation")
        r = u.int_in(d.get("ram_gib"), 1, 4096)
        c = u.int_in(d.get("vcpus"), 1, 512)
        n = u.int_in(d.get("nvme_gib"), 1, 100000)
        m = u.int_in(d.get("max_connections"), 1, 10000)
        if r is None or c is None or n is None or m is None:
            return u.inv(tid, "policy_violation")
        total = r * 1024
        sb = u.div_he(total, 4)
        ec = u.div_he(total * 3, 4)
        mw = min(2048, max(64, u.div_he(total, 16)))
        wmem = min(64, max(1, u.div_he(total, m * 8)))
        if not (0 < sb <= total) or ec > total or mw > total or wmem * m > total:
            return u.inv(tid, "policy_violation")
        cfg = f"shared_buffers={sb}MB; effective_cache_size={ec}MB; maintenance_work_mem={mw}MB; work_mem={wmem}MB; max_connections={m}"
        return {"task_id": tid, "status": "valid", "shared_buffers_mb": sb,
                "effective_cache_size_mb": ec, "maintenance_work_mem_mb": mw,
                "work_mem_mb": wmem, "ram_mb": total, "conf": cfg}

    def check_postmortem(tid, d, u):
        md = d.get("markdown") if type(d) is dict else None
        if not isinstance(md, str) or len(md) == 0 or len(md) > 8000:
            return u.inv(tid, "policy_violation")
        found = {}
        active = None
        acc = []
        for raw in md.splitlines():
            ln = raw.rstrip()
            if ln[:3] == "## " or ln[:2] == "# ":
                title = ln[3:].strip() if ln[:3] == "## " else ln[2:].strip()
                if active is not None:
                    found[active] = "\n".join(acc).strip()
                active = title
                acc = []
            elif active is not None:
                acc.append(ln)
        if active is not None:
            found[active] = "\n".join(acc).strip()
        titles = ("Summary", "Impact", "Root Cause", "Timeline", "Action Items")
        lacking = [x.lower().replace(" ", "_") for x in titles if x not in found or found[x] == ""]
        if len(lacking) > 0:
            return u.need(tid, lacking)
        bullets = [x.strip()[2:] for x in found["Action Items"].splitlines() if x.strip()[:2] == "- "]
        if len(bullets) == 0:
            return u.inv(tid, "policy_violation")
        n = 0
        for body in bullets:
            fields = {}
            for word in body.split():
                if "=" in word:
                    p, q = word.split("=", 1)
                    if p in ("owner", "ticket", "due") and p not in fields:
                        fields[p] = q
            if u.str_id(fields.get("owner"), 40) is None:
                return u.inv(tid, "policy_violation")
            tk = fields.get("ticket")
            if not isinstance(tk, str):
                return u.inv(tid, "policy_violation")
            if len(tk) < 3 or len(tk) > 30 or "-" not in tk:
                return u.inv(tid, "policy_violation")
            if any(not (("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "-") for ch in tk):
                return u.inv(tid, "policy_violation")
            if not any("0" <= ch <= "9" for ch in tk):
                return u.inv(tid, "policy_violation")
            if u.parse_date(fields.get("due")) is None:
                return u.inv(tid, "policy_violation")
            n += 1
        return {"task_id": tid, "status": "valid", "sections": 5, "actions": n, "owners_ok": True}

    def check_prometheus(tid, d, u):
        yml = d.get("yml") if type(d) is dict else None
        if not isinstance(yml, str) or len(yml) == 0 or len(yml) > 8000:
            return u.inv(tid, "policy_violation")
        mults = {"s": 1, "m": 60, "h": 3600, "d": 86400}

        def seconds(val):
            if not isinstance(val, str) or len(val) < 2 or len(val) > 8:
                return None
            if val[-1] not in mults:
                return None
            stem = val[:-1]
            if len(stem) == 0 or any(not ("0" <= z <= "9") for z in stem):
                return None
            return int(stem) * mults[val[-1]]

        jobs = []
        jb = None
        allowed = ("job_name", "scrape_interval", "scrape_timeout", "scheme", "bearer_token_file", "relabel_actions")
        for raw in yml.splitlines():
            st = raw.strip()
            if st == "" or st[:1] == "#" or st == "scrape_configs:":
                continue
            if st[:2] == "- ":
                st = st[2:].strip()
                if st[:9] == "job_name:":
                    if jb is not None:
                        jobs.append(jb)
                    jb = {}
                elif jb is None:
                    return u.inv(tid, "policy_violation")
            if jb is None or ":" not in st:
                return u.inv(tid, "policy_violation")
            key, val = st.split(":", 1)
            key, val = key.strip(), val.strip()
            if key not in allowed or key in jb:
                return u.inv(tid, "policy_violation")
            jb[key] = val
        if jb is not None:
            jobs.append(jb)
        if len(jobs) == 0:
            return u.inv(tid, "policy_violation")
        good_actions = {"replace", "keep", "drop", "hashmod", "labelmap", "labeldrop", "labelkeep", "lowercase", "uppercase"}
        names = set()
        for job in jobs:
            name = u.str_id(job.get("job_name"), 80)
            if name is None or name in names:
                return u.inv(tid, "policy_violation")
            names.add(name)
            inter = seconds(job.get("scrape_interval"))
            tout = seconds(job.get("scrape_timeout"))
            if inter is None or tout is None or inter <= 0 or tout <= 0 or not (tout < inter):
                return u.inv(tid, "policy_violation")
            if job.get("scheme") != "https":
                return u.inv(tid, "policy_violation")
            tokfile = u.str_id(job.get("bearer_token_file"), 200)
            if tokfile is None or tokfile[:1] != "/" or any(ch.isspace() for ch in tokfile):
                return u.inv(tid, "policy_violation")
            rawacts = job.get("relabel_actions")
            if not isinstance(rawacts, str) or len(rawacts) == 0:
                return u.inv(tid, "policy_violation")
            items = [z for z in rawacts.split(",") if z]
            if len(items) == 0 or any(z not in good_actions for z in items):
                return u.inv(tid, "policy_violation")
        return {"task_id": tid, "status": "valid", "jobs": len(jobs), "all_https": True, "timeout_ok": True}

    CHECK_FNS = {
        "sec-postfix-maincf-audit": check_postfix,
        "sec-postgres-pg-hba-audit": check_hba,
        "sec-postgres-tuning-calc": check_tune,
        "sec-postmortem-action-lint": check_postmortem,
        "sec-prometheus-scrape-lint": check_prometheus,
    }

    _MD = "## Summary\nA\n## Impact\nB\n## Root Cause\nC\n## Timeline\nD\n## Action Items\n- owner=Ann ticket=OPS-1 due=2026-01-15 fix\n"

    _MD2 = "## Summary\nS\n## Impact\nI\n## Root Cause\nR\n## Timeline\nT\n## Action Items\n- owner=Bob ticket=OPS-9 due=2026-02-01 patch\n"

    _MD_BAD = "## Summary\nS\n## Impact\nI\n## Root Cause\nR\n## Timeline\nT\n## Action Items\n- owner=Bob ticket=bad due=2026-02-01 patch\n"

    _YML = "scrape_configs:\n- job_name: api\n  scrape_interval: 30s\n  scrape_timeout: 10s\n  scheme: https\n  bearer_token_file: /etc/p/token\n  relabel_actions: replace\n"

    _YML2 = "scrape_configs:\n- job_name: node\n  scrape_interval: 60s\n  scrape_timeout: 15s\n  scheme: https\n  bearer_token_file: /etc/p/tok\n  relabel_actions: replace,keep\n"

    _YML_BAD = "scrape_configs:\n- job_name: api\n  scrape_interval: 10s\n  scrape_timeout: 10s\n  scheme: https\n  bearer_token_file: /etc/p/token\n  relabel_actions: replace\n"
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "mkinitcpio.conf / dracut.conf to early-boot hook order audit": "sec-dracut-mkinitcpio-lint",
  "Earthfile build spec to pinned FROM & +target DAG validation": "sec-earthly-earthfile-lint",
  "Envoy ratelimit service YAML to unit enum & key collision lint": "sec-envoy-ratelimit-yaml",
  "etcdctl snapshot status JSON + backup logs to freshness check": "sec-etcd-snapshot-verify",
  "Debian/Ubuntu 50unattended-upgrades to security-origin audit": "sec-etckeeper-unattended-apt",
  "Fluent Bit config to Tag/Match parity & Mem_Buf_Limit audit": "sec-fluentbit-config-lint",
  "GitHub Actions upload-artifact steps to retention & leak lint": "sec-gha-artifact-retention",
  "GitHub Actions cache steps to lockfile hash & key-scope audit": "sec-gha-cache-key-audit",
  "GitHub deploy workflows to environment gate & concurrency lint": "sec-gha-environment-deploy",
  "GitHub Actions matrix YAML to include/exclude & cap audit": "sec-gha-matrix-include-valid",
  "MinIO ILM lifecycle JSON to prefix & expiration ordering lint": "sec-minio-ilm-lifecycle",
  "MySQL /etc/my.cnf INI to InnoDB buffer & TLS transport audit": "sec-mysql-mycnf-audit",
  "Ubuntu /etc/netplan/*.yaml to CIDR, gateway & conflict lint": "sec-netplan-yaml-lint",
  "NetworkManager .nmconnection INI to UUID, DNS & IPv4 lint": "sec-networkmanager-nmconn",
  "Linux /etc/exports file to CIDR scoping & root_squash audit": "sec-nfs-exports-lint",
  "Postfix /etc/postfix/main.cf to open-relay & TLS policy audit": "sec-postfix-maincf-audit",
  "Postgres pg_hba.conf to rule-order shadow & scram-sha-256 lint": "sec-postgres-pg-hba-audit",
  "Host RAM, vCPU, NVMe & workload spec to pg_tune postgresql.conf": "sec-postgres-tuning-calc",
  "Incident postmortem Markdown to section, owner & SLA lint": "sec-postmortem-action-lint",
  "prometheus.yml scrape_configs to timeout & relabel rule lint": "sec-prometheus-scrape-lint"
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
