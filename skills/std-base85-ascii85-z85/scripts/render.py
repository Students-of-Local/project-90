#!/usr/bin/env python3
"""Deterministic renderer for std-base85-ascii85-z85."""
from __future__ import annotations

class _SplitRes:
    def __init__(self, scheme: str, netloc: str, path: str, query: str, fragment: str):
        self.scheme = scheme
        self.netloc = netloc
        self.path = path
        self.query = query
        self.fragment = fragment

    @property
    def hostname(self) -> str | None:
        nl = self.netloc
        if "@" in nl:
            nl = nl.rsplit("@", 1)[1]
        if not nl:
            return None
        if nl.startswith("["):
            end = nl.find("]")
            if end == -1:
                return None
            return nl[1:end].lower()
        host = nl.split(":", 1)[0].lower()
        return host or None

    @property
    def port(self) -> int | None:
        nl = self.netloc
        if "@" in nl:
            nl = nl.rsplit("@", 1)[1]
        if nl.startswith("["):
            end = nl.find("]")
            if end == -1:
                return None
            rest = nl[end + 1:]
        else:
            if ":" not in nl:
                return None
            rest = nl[nl.find(":"):]
        if not rest.startswith(":"):
            return None
        p = rest[1:]
        if not p:
            return None
        if not p.isascii() or not p.isdigit():
            raise ValueError("bad port")
        v = int(p)
        if not (0 <= v <= 65535):
            raise ValueError("port out of range")
        return v

    @property
    def username(self) -> str | None:
        if "@" not in self.netloc:
            return None
        ui = self.netloc.rsplit("@", 1)[0]
        return ui.split(":", 1)[0]

    @property
    def password(self) -> str | None:
        if "@" not in self.netloc:
            return None
        ui = self.netloc.rsplit("@", 1)[0]
        return ui.split(":", 1)[1] if ":" in ui else None


def urlsplit(url: str) -> _SplitRes:
    if type(url) is not str:
        raise TypeError("url must be str")
    s = url
    fragment = ""
    if "#" in s:
        s, fragment = s.split("#", 1)
    query = ""
    if "?" in s:
        s, query = s.split("?", 1)
    scheme = ""
    idx = s.find(":")
    if idx > 0:
        cand = s[:idx]
        if cand[0].isalpha() and all(c.isalnum() or c in "+-." for c in cand):
            scheme = cand.lower()
            s = s[idx + 1:]
    netloc = ""
    if s.startswith("//"):
        rest = s[2:]
        slash = rest.find("/")
        if slash == -1:
            netloc, path = rest, ""
        else:
            netloc, path = rest[:slash], rest[slash:]
    else:
        path = s
    return _SplitRes(scheme, netloc, path, query, fragment)


def urlparse(url: str) -> _SplitRes:
    return urlsplit(url)


def unquote_to_bytes(s: str | bytes) -> bytes:
    raw = s.encode("utf-8") if isinstance(s, str) else bytes(s)
    out = bytearray()
    i, n = 0, len(raw)
    hex_b = b"0123456789abcdefABCDEF"
    while i < n:
        if raw[i] == 37 and i + 2 < n and raw[i + 1] in hex_b and raw[i + 2] in hex_b:
            out.append(int(raw[i + 1:i + 3], 16))
            i += 3
        else:
            out.append(raw[i])
            i += 1
    return bytes(out)


class _PureUrlParse:
    urlsplit = staticmethod(urlsplit)
    urlparse = staticmethod(urlparse)
    unquote_to_bytes = staticmethod(unquote_to_bytes)


class _PureUrllib:
    parse = _PureUrlParse()


urllib = _PureUrllib()
up = _PureUrlParse()

def _hex_to_bytes(s: str) -> bytes:
    cleaned = "".join(s.split())
    if len(cleaned) % 2 != 0:
        raise ValueError("odd hex length")
    return bytes(int(cleaned[i:i + 2], 16) for i in range(0, len(cleaned), 2))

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
  "std-base85-ascii85-z85": "std-base85-ascii85-z85",
  "std-bgp-asn-format-convert": "std-bgp-asn-format-convert",
  "std-bgp-community-parse": "std-bgp-community-parse",
  "std-calver-format-validate": "std-calver-format-validate",
  "std-card-cvv-track-redact": "std-card-cvv-track-redact",
  "std-http-hsts-header-parse": "std-http-hsts-header-parse",
  "std-http-link-rfc8288-parse": "std-http-link-rfc8288-parse",
  "std-http-multipart-boundary-parse": "std-http-multipart-boundary-parse",
  "std-http-problem-rfc9457": "std-http-problem-rfc9457",
  "std-http-range-header-resolve": "std-http-range-header-resolve",
  "std-maven-version-order": "std-maven-version-order",
  "std-mic-iso10383-lookup": "std-mic-iso10383-lookup",
  "std-mqtt-topic-filter-match": "std-mqtt-topic-filter-match",
  "std-msgpack-wire-inspect": "std-msgpack-wire-inspect",
  "std-ndjson-jsonl-strict-lint": "std-ndjson-jsonl-strict-lint",
  "std-rfc2231-param-continuation": "std-rfc2231-param-continuation",
  "std-robots-txt-rfc9309-eval": "std-robots-txt-rfc9309-eval",
  "std-sarif-v21-findings-extract": "std-sarif-v21-findings-extract",
  "std-security-txt-rfc9116-lint": "std-security-txt-rfc9116-lint",
  "std-sedol-check-digit": "std-sedol-check-digit"
}
REQ_FIELDS = {
  "std-base85-ascii85-z85": [
    "codec",
    "mode",
    "data"
  ],
  "std-bgp-asn-format-convert": [
    "value"
  ],
  "std-bgp-community-parse": [
    "community"
  ],
  "std-calver-format-validate": [
    "schema",
    "tags"
  ],
  "std-card-cvv-track-redact": [
    "text"
  ],
  "std-http-hsts-header-parse": [
    "header"
  ],
  "std-http-link-rfc8288-parse": [
    "header"
  ],
  "std-http-multipart-boundary-parse": [
    "content_type",
    "body"
  ],
  "std-http-problem-rfc9457": [
    "problem"
  ],
  "std-http-range-header-resolve": [
    "range",
    "total"
  ],
  "std-maven-version-order": [
    "left",
    "right"
  ],
  "std-mic-iso10383-lookup": [
    "mic",
    "kind",
    "country"
  ],
  "std-mqtt-topic-filter-match": [
    "topic",
    "filter"
  ],
  "std-msgpack-wire-inspect": [
    "hex"
  ],
  "std-ndjson-jsonl-strict-lint": [
    "text"
  ],
  "std-rfc2231-param-continuation": [
    "params"
  ],
  "std-robots-txt-rfc9309-eval": [
    "robots",
    "user_agent",
    "url"
  ],
  "std-sarif-v21-findings-extract": [
    "rules",
    "results"
  ],
  "std-security-txt-rfc9116-lint": [
    "text",
    "now"
  ],
  "std-sedol-check-digit": [
    "sedol"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "std-base85-ascii85-z85": [
    "codec",
    "data",
    "mode"
  ],
  "std-bgp-asn-format-convert": [
    "value"
  ],
  "std-bgp-community-parse": [
    "community"
  ],
  "std-calver-format-validate": [
    "schema",
    "tags"
  ],
  "std-card-cvv-track-redact": [
    "entries_csv",
    "text"
  ],
  "std-http-hsts-header-parse": [
    "header"
  ],
  "std-http-link-rfc8288-parse": [
    "header"
  ],
  "std-http-multipart-boundary-parse": [
    "body",
    "content_type"
  ],
  "std-http-problem-rfc9457": [
    "problem"
  ],
  "std-http-range-header-resolve": [
    "range",
    "total"
  ],
  "std-maven-version-order": [
    "left",
    "right"
  ],
  "std-mic-iso10383-lookup": [
    "country",
    "kind",
    "mic"
  ],
  "std-mqtt-topic-filter-match": [
    "filter",
    "topic"
  ],
  "std-msgpack-wire-inspect": [
    "hex"
  ],
  "std-ndjson-jsonl-strict-lint": [
    "text"
  ],
  "std-rfc2231-param-continuation": [
    "params"
  ],
  "std-robots-txt-rfc9309-eval": [
    "robots",
    "url",
    "user_agent"
  ],
  "std-sarif-v21-findings-extract": [
    "results",
    "rules"
  ],
  "std-security-txt-rfc9116-lint": [
    "now",
    "text"
  ],
  "std-sedol-check-digit": [
    "sedol"
  ]
}.items()}
CSV_MODES = {
  "std-card-cvv-track-redact": [
    "text",
    "entries_csv"
  ]
}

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

_B2_UNKNOWN_TASKS = frozenset({
    "std-maven-version-order",
    "std-mic-iso10383-lookup",
    "std-mqtt-topic-filter-match",
    "std-msgpack-wire-inspect",
    "std-ndjson-jsonl-strict-lint",
})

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
        return _H.inv(tid, "unknown_field" if tid in _B2_UNKNOWN_TASKS else "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf in payload:
            if payload[jf] is None:
                miss.append(jf)
        else:
            miss.extend((jf, cf))
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_b85(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = [k for k in ("codec", "mode", "data") if k not in d]
        if need:
            return u.need(tid, need)
        if set(d.keys()) - {"codec", "mode", "data"}:
            return u.inv(tid, "bad_input")
        codec, mode, data = d.get("codec"), d.get("mode"), d.get("data")
        if codec not in ("ascii85", "rfc1924", "z85") or not isinstance(mode, str):
            return u.inv(tid, "bad_input")
        if mode not in ("encode", "decode") or not isinstance(data, str) or len(data) > 4096:
            return u.inv(tid, "bad_input")
        if mode == "encode":
            if len(data) % 2 or any(c not in "0123456789abcdefABCDEF" for c in data):
                return u.inv(tid, "bad_input")
            raw = _hex_to_bytes(data)
            if codec == "ascii85":
                out = []
                for i in range(0, len(raw), 4):
                    ch = raw[i:i + 4]
                    n = len(ch)
                    val = int.from_bytes(ch + b"\x00" * (4 - n), "big")
                    if n == 4 and val == 0:
                        out.append("z")
                    else:
                        ds = [""] * 5
                        for j in range(4, -1, -1):
                            ds[j] = chr(33 + val % 85)
                            val //= 85
                        out.append("".join(ds[:n + 1]))
                return {"task_id": tid, "status": "valid", "result": "".join(out)}
            alpha = ("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_`{|}~"
                     if codec == "rfc1924" else
                     "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-:+=^!/*?&<>()[]{}@%$#")
            if len(raw) % 4:
                return u.inv(tid, "bad_input")
            out = []
            for i in range(0, len(raw), 4):
                val = int.from_bytes(raw[i:i + 4], "big")
                ds = [""] * 5
                for j in range(4, -1, -1):
                    ds[j] = alpha[val % 85]
                    val //= 85
                out.append("".join(ds))
            return {"task_id": tid, "status": "valid", "result": "".join(out)}
        if codec == "ascii85":
            out, i = bytearray(), 0
            while i < len(data):
                if data[i] == "z":
                    out.extend(b"\x00\x00\x00\x00")
                    i += 1
                    continue
                g = data[i:i + 5]
                if len(g) < 2 or any(ord(c) < 33 or ord(c) > 117 for c in g):
                    return u.inv(tid, "bad_input")
                val = 0
                for c in g:
                    val = val * 85 + ord(c) - 33
                pad = 5 - len(g)
                if pad:
                    val = (val + 1) * (85 ** pad) - 1
                if val > 0xFFFFFFFF:
                    return u.inv(tid, "bad_input")
                out.extend(val.to_bytes(4, "big")[:len(g) - 1])
                i += len(g)
            return {"task_id": tid, "status": "valid", "result": out.hex()}
        alpha = ("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_`{|}~"
                 if codec == "rfc1924" else
                 "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-:+=^!/*?&<>()[]{}@%$#")
        idx = {c: i for i, c in enumerate(alpha)}
        if len(data) % 5:
            return u.inv(tid, "bad_input")
        out = bytearray()
        for i in range(0, len(data), 5):
            val = 0
            for c in data[i:i + 5]:
                if c not in idx:
                    return u.inv(tid, "bad_input")
                val = val * 85 + idx[c]
            if val > 0xFFFFFFFF:
                return u.inv(tid, "bad_input")
            out.extend(val.to_bytes(4, "big"))
        return {"task_id": tid, "status": "valid", "result": out.hex()}

    def fn_render_asn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "value" not in d:
            return u.need(tid, ["value"])
        if set(d.keys()) - {"value"}:
            return u.inv(tid, "bad_input")
        v = d.get("value")
        n = None
        if isinstance(v, bool):
            return u.inv(tid, "bad_input")
        if isinstance(v, int):
            if 0 <= v <= 4294967295:
                n = v
        elif isinstance(v, str) and 0 < len(v) <= 32 and v.isascii():
            if "." in v:
                p = v.split(".")
                if len(p) == 2 and p[0].isdigit() and p[1].isdigit() and len(p[0]) <= 5 and len(p[1]) <= 5:
                    hi, lo = int(p[0]), int(p[1])
                    if hi <= 65535 and lo <= 65535:
                        n = hi * 65536 + lo
            elif v.isdigit():
                n = int(v)
                if n > 4294967295:
                    n = None
        if n is None:
            return u.inv(tid, "bad_input")
        if 64512 <= n <= 65534 or 4200000000 <= n <= 4294967294:
            cls = "private"
        elif 64496 <= n <= 64511 or 65536 <= n <= 65551:
            cls = "documentation"
        else:
            cls = "public"
        asdot = str(n) if n <= 65535 else str(n >> 16) + "." + str(n & 65535)
        return {"task_id": tid, "status": "valid", "asplain": n, "asdot": asdot, "class": cls}

    def fn_render_comm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "community" not in d:
            return u.need(tid, ["community"])
        if set(d.keys()) - {"community"}:
            return u.inv(tid, "bad_input")
        s = d.get("community")
        if not isinstance(s, str) or not (1 <= len(s) <= 64) or not s.isascii():
            return u.inv(tid, "bad_input")
        p = s.split(":")
        if len(p) == 2 and p[0].isdigit() and p[1].isdigit():
            a, b = int(p[0]), int(p[1])
            if a > 65535 or b > 65535:
                return u.inv(tid, "bad_input")
            c = str(a) + ":" + str(b)
            wk = {"65535:65281": "NO_EXPORT", "65535:65282": "NO_ADVERTISE",
                  "65535:65283": "NO_EXPORT_SUBCONFED", "65535:666": "BLACKHOLE",
                  "65535:0": "GRACEFUL_SHUTDOWN"}.get(c)
            return {"task_id": tid, "status": "valid", "kind": "standard", "canonical": c, "well_known": wk}
        if len(p) == 3 and p[0] in ("rt", "soo") and p[1].isdigit() and p[2].isdigit():
            a, b = int(p[1]), int(p[2])
            if a > 4294967295 or b > 65535:
                return u.inv(tid, "bad_input")
            c = p[0] + ":" + str(a) + ":" + str(b)
            return {"task_id": tid, "status": "valid", "kind": "extended", "canonical": c, "well_known": None}
        if len(p) == 3 and p[0].isdigit() and p[1].isdigit() and p[2].isdigit():
            a, b, c0 = int(p[0]), int(p[1]), int(p[2])
            if a > 4294967295 or b > 4294967295 or c0 > 4294967295:
                return u.inv(tid, "bad_input")
            c = str(a) + ":" + str(b) + ":" + str(c0)
            return {"task_id": tid, "status": "valid", "kind": "large", "canonical": c, "well_known": None}
        return u.inv(tid, "bad_input")

    def fn_render_calver(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("schema", "tags") if k not in d]
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - {"schema", "tags"}:
            return u.inv(tid, "bad_input")
        schema, tags = d.get("schema"), d.get("tags")
        if not isinstance(schema, str) or schema not in ("YYYY.0M.MICRO", "YY.MM.DD"):
            return u.inv(tid, "bad_input")
        if not isinstance(tags, list) or not (1 <= len(tags) <= 50):
            return u.inv(tid, "bad_input")
        if any(not isinstance(t, str) for t in tags):
            return u.inv(tid, "bad_input")
        import re
        keys, parsed = [], []
        if schema == "YYYY.0M.MICRO":
            rx = re.compile(r"^([0-9]{4})\.(0[1-9]|1[0-2])\.([0-9]{1,9})$")
            for t in tags:
                if len(t) > 32:
                    return u.inv(tid, "bad_input")
                m = rx.match(t)
                if not m:
                    return u.inv(tid, "bad_input")
                y, mo, mic = int(m.group(1)), int(m.group(2)), int(m.group(3))
                if y < 1900 or u.parse_date(f"{y:04d}-{mo:02d}-01") is None:
                    return u.inv(tid, "bad_input")
                keys.append((y, mo, mic))
                parsed.append(f"{y:04d}.{mo:02d}.{mic:03d}")
        else:
            rx = re.compile(r"^([0-9]{2})\.(0[1-9]|1[0-2])\.(0[1-9]|[12][0-9]|3[01])$")
            for t in tags:
                if len(t) > 16:
                    return u.inv(tid, "bad_input")
                m = rx.match(t)
                if not m:
                    return u.inv(tid, "bad_input")
                yy, mo, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
                y = 2000 + yy
                if u.parse_date(f"{y:04d}-{mo:02d}-{dd:02d}") is None:
                    return u.inv(tid, "bad_input")
                keys.append((y, mo, dd))
                parsed.append(f"{yy:02d}.{mo:02d}.{dd:02d}")
        mono = all(keys[i] < keys[i + 1] for i in range(len(keys) - 1))
        return {"task_id": tid, "status": "valid", "schema": schema, "parsed": parsed, "monotonic": mono, "count": len(parsed)}

    def fn_render_pci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "entries_csv" not in d and "text" not in d:
            return u.need(tid, ["entries_csv", "text"])
        if set(d.keys()) - {"text", "entries_csv"}:
            return u.inv(tid, "bad_input")
        import re

        def redact(t):
            x = re.sub(r"%B[0-9]{13,19}\^[^?\n]*\??", "[TRACK1_REDACTED]", t)
            x = re.sub(r";[0-9]{13,19}=[^?\n]*\??", "[TRACK2_REDACTED]", x)
            x = re.sub(r"(?i)\b(cvv2?|cvc2?|cvn2?)(\s*[:=#]?\s*)[0-9]{3,4}\b",
                       lambda m: m.group(1) + m.group(2) + "[CVV_REDACTED]", x)
            def luhn_ok(digs):
                if not (13 <= len(digs) <= 19):
                    return False
                tot, alt = 0, False
                for c in reversed(digs):
                    v = ord(c) - 48
                    if alt:
                        v *= 2
                        if v > 9:
                            v -= 9
                    tot += v
                    alt = not alt
                return tot % 10 == 0

            def mask_span(seg, total_digs):
                keep = total_digs - 4
                seen, res = 0, []
                for c in seg:
                    if "0" <= c <= "9":
                        seen += 1
                        res.append(c if seen > keep else "*")
                    else:
                        res.append(c)
                return "".join(res)

            rx = re.compile(r"(?<![0-9])[0-9](?:[ -]?[0-9]){12,}(?![0-9])")

            def mask(m):
                s = m.group(0)
                digits = [c for c in s if "0" <= c <= "9"]
                if luhn_ok(digits):
                    return mask_span(s, len(digits))
                toks = [(tm.start(), tm.end(), tm.group(0)) for tm in re.finditer(r"[0-9]+", s)]
                if len(toks) <= 1:
                    return s
                out_parts, pos, i, nt = [], 0, 0, len(toks)
                while i < nt:
                    best_j, best_cnt, acc = -1, 0, []
                    for j in range(i, nt):
                        acc.append(toks[j][2])
                        joined = "".join(acc)
                        dcnt = len(joined)
                        if dcnt > 19:
                            break
                        if dcnt >= 13 and luhn_ok(joined):
                            best_j, best_cnt = j, dcnt
                    if best_j >= 0:
                        st, en = toks[i][0], toks[best_j][1]
                        out_parts.append(s[pos:st])
                        out_parts.append(mask_span(s[st:en], best_cnt))
                        pos = en
                        i = best_j + 1
                    else:
                        i += 1
                out_parts.append(s[pos:])
                return "".join(out_parts)

            return rx.sub(mask, x)

        if "entries_csv" in d:
            raw = d.get("entries_csv")
            if not isinstance(raw, str) or len(raw) > 2000:
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("id", "text", "strict"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_input")
            rows = [r for r in rows if not (isinstance(r, list) and tuple(r) == ("id", "text", "strict"))]
            if not rows:
                return u.inv(tid, "bad_input")
            out = []
            for r in rows:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "bad_input")
                rid, strict = u.csv_int(r[0], 1, 999999), u.csv_bool(r[2])
                if rid is None or strict is None or not isinstance(r[1], str) or len(r[1]) > 500:
                    return u.inv(tid, "bad_input")
                out.append({"id": rid, "redacted": redact(r[1]), "strict": strict})
            return {"task_id": tid, "status": "valid", "mode": "csv", "rows": out}
        text = d.get("text")
        if not isinstance(text, str) or len(text) > 500:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "mode": "json", "redacted": redact(text)}

    RENDER_FNS = {
        "std-base85-ascii85-z85": fn_render_b85,
        "std-bgp-asn-format-convert": fn_render_asn,
        "std-bgp-community-parse": fn_render_comm,
        "std-calver-format-validate": fn_render_calver,
        "std-card-cvv-track-redact": fn_render_pci,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_hsts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        if "header" not in d or d.get("header") is None:
            return u.need(tid, ["header"])
        raw = d.get("header")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_header_type")
        text = raw.strip()
        if text == "":
            return u.inv(tid, "empty_header")
        seen = {}
        order = []
        for chunk in text.split(";"):
            piece = chunk.strip()
            if piece == "":
                return u.inv(tid, "empty_directive")
            if "=" in piece:
                name, val = piece.split("=", 1)
                name = name.strip().lower()
                val = val.strip()
                if name == "" or val == "":
                    return u.inv(tid, "bad_directive")
                if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
                    val = val[1:-1]
                if name == "includesubdomains" or name == "preload":
                    return u.inv(tid, "bad_directive")
                has_val = True
            else:
                name = piece.strip().lower()
                val = None
                if name == "":
                    return u.inv(tid, "bad_directive")
                has_val = False
            if name in seen:
                return u.inv(tid, "duplicate_directive")
            seen[name] = (val, has_val)
            order.append(name)
        if "max-age" not in seen:
            return u.inv(tid, "missing_max_age")
        ma_text, ma_has = seen["max-age"]
        if not ma_has or ma_text is None:
            return u.inv(tid, "bad_max_age")
        if ma_text == "" or len(ma_text) > 12:
            return u.inv(tid, "bad_max_age")
        for ch in ma_text:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_max_age")
        max_age = int(ma_text)
        include = "includesubdomains" in seen
        preload = "preload" in seen
        ready = max_age >= 31536000 and include and preload
        return {
            "task_id": tid, "status": "valid", "max_age": max_age,
            "directives": order, "include_subdomains": include,
            "preload": preload, "preload_ready": ready,
        }

    def fn_render_link(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        if "header" not in d or d.get("header") is None:
            return u.need(tid, ["header"])
        raw = d.get("header")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_header_type")
        s = raw.strip()
        if s == "":
            return u.inv(tid, "empty_header")
        n = len(s)
        i = 0
        out = []
        while i < n:
            while i < n and s[i] in " \t":
                i += 1
            if i >= n:
                break
            if s[i] != "<":
                return u.inv(tid, "bad_link")
            j = i + 1
            while j < n and s[j] != ">":
                if s[j] in "\r\n":
                    return u.inv(tid, "bad_link")
                j += 1
            if j >= n:
                return u.inv(tid, "bad_link")
            target = s[i + 1:j]
            if target == "":
                return u.inv(tid, "bad_link")
            i = j + 1
            params = {}
            rels = []
            while i < n:
                while i < n and s[i] in " \t":
                    i += 1
                if i >= n:
                    break
                if s[i] == ",":
                    i += 1
                    break
                if s[i] != ";":
                    return u.inv(tid, "bad_link")
                i += 1
                while i < n and s[i] in " \t":
                    i += 1
                k0 = i
                while i < n:
                    c = s[i]
                    if (c.isascii() and c.isalnum()) or c in "!#$&+-.^_`|~*":
                        i += 1
                    else:
                        break
                if i == k0:
                    return u.inv(tid, "bad_link")
                pname = s[k0:i].lower()
                while i < n and s[i] in " \t":
                    i += 1
                pval = ""
                if i < n and s[i] == "=":
                    i += 1
                    while i < n and s[i] in " \t":
                        i += 1
                    if i < n and s[i] == '"':
                        i += 1
                        buf = []
                        closed = False
                        while i < n:
                            c = s[i]
                            if c == "\\" and i + 1 < n:
                                buf.append(s[i + 1])
                                i += 2
                                continue
                            if c == '"':
                                closed = True
                                i += 1
                                break
                            buf.append(c)
                            i += 1
                        if not closed:
                            return u.inv(tid, "bad_link")
                        pval = "".join(buf)
                    else:
                        v0 = i
                        while i < n and s[i] not in ";," and s[i] not in " \t":
                            i += 1
                        if i == v0:
                            return u.inv(tid, "bad_link")
                        pval = s[v0:i]
                if pname in params:
                    return u.inv(tid, "duplicate_param")
                params[pname] = pval
                if pname == "rel":
                    rels = [r for r in pval.split() if r != ""]
            out.append({"target": target, "rel": rels, "params": params})
        if not out:
            return u.inv(tid, "empty_header")
        return {"task_id": tid, "status": "valid", "links": out, "count": len(out)}

    def fn_render_multipart(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = [k for k in ("content_type", "body") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        ct = d.get("content_type")
        body = d.get("body")
        if not isinstance(ct, str) or not isinstance(body, str):
            return u.inv(tid, "bad_type")
        segs = ct.split(";")
        if segs[0].strip().lower() != "multipart/form-data":
            return u.inv(tid, "bad_content_type")
        boundary = None
        for seg in segs[1:]:
            if "=" in seg:
                key, val = seg.split("=", 1)
                if key.strip().lower() == "boundary":
                    val = val.strip()
                    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
                        val = val[1:-1]
                    if val == "" or "\r" in val or "\n" in val:
                        return u.inv(tid, "bad_boundary")
                    boundary = val
        if boundary is None:
            return u.inv(tid, "bad_boundary")
        prefix = "--" + boundary
        work = body[:-2] if body.endswith("\r\n") else body
        head_marker = prefix + "\r\n"
        end_marker = "\r\n" + prefix + "--"
        if not work.startswith(head_marker) or not work.endswith(end_marker):
            return u.inv(tid, "bad_body")
        middle = work[len(head_marker):len(work) - len(end_marker)]
        if middle == "":
            return u.inv(tid, "bad_body")
        sep = "\r\n" + prefix + "\r\n"
        chunks = middle.split(sep)
        parts = []
        total = 0
        for chunk in chunks:
            if "\r\n\r\n" not in chunk:
                return u.inv(tid, "bad_part")
            hblock, content = chunk.split("\r\n\r\n", 1)
            hdrs = {}
            for line in hblock.split("\r\n"):
                if ":" not in line:
                    return u.inv(tid, "bad_part")
                k, v = line.split(":", 1)
                k = k.strip().lower()
                if k == "":
                    return u.inv(tid, "bad_part")
                hdrs[k] = v.strip()
            disp = hdrs.get("content-disposition")
            if disp is None:
                return u.inv(tid, "bad_part")
            dsegs = disp.split(";")
            if dsegs[0].strip().lower() != "form-data":
                return u.inv(tid, "bad_part")
            name = None
            filename = None
            for ds in dsegs[1:]:
                ds = ds.strip()
                if "=" not in ds:
                    continue
                k, v = ds.split("=", 1)
                k = k.strip().lower()
                v = v.strip()
                if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                    v = v[1:-1]
                if k == "name":
                    name = v
                elif k == "filename":
                    filename = v
            if name is None or name == "":
                return u.inv(tid, "bad_part")
            bsize = len(content.encode("utf-8"))
            total += bsize
            parts.append({
                "name": name, "filename": filename,
                "content_type": hdrs.get("content-type"), "size": bsize,
            })
        return {
            "task_id": tid, "status": "valid", "parts": parts,
            "count": len(parts), "total_bytes": total,
        }

    def fn_render_problem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        if "problem" not in d or d.get("problem") is None:
            return u.need(tid, ["problem"])
        p = d.get("problem")
        if not isinstance(p, dict):
            return u.inv(tid, "bad_problem")
        if "status" not in p:
            return u.inv(tid, "missing_status")
        st = p.get("status")
        if isinstance(st, bool) or not isinstance(st, int):
            return u.inv(tid, "bad_status")
        if st < 100 or st > 599:
            return u.inv(tid, "bad_status")
        typ = p.get("type")
        if typ is None:
            typ_out = "about:blank"
        else:
            if not isinstance(typ, str) or typ == "":
                return u.inv(tid, "bad_type")
            for ch in typ:
                o = ord(ch)
                if o <= 32 or o == 127:
                    return u.inv(tid, "bad_type")
            if "://" in typ:
                scheme = typ.split("://", 1)[0]
                if scheme == "" or not (("a" <= scheme[0] <= "z") or ("A" <= scheme[0] <= "Z")):
                    return u.inv(tid, "bad_type")
                for ch in scheme:
                    if not ((ch.isascii() and ch.isalnum()) or ch in "+-."):
                        return u.inv(tid, "bad_type")
            typ_out = typ
        title = p.get("title")
        if title is not None and not isinstance(title, str):
            return u.inv(tid, "bad_title")
        detail = p.get("detail")
        if detail is not None and not isinstance(detail, str):
            return u.inv(tid, "bad_detail")
        extras = []
        for key in p.keys():
            if not isinstance(key, str):
                return u.inv(tid, "bad_key")
            if key not in ("type", "title", "status", "detail", "instance"):
                extras.append(key)
        extras.sort()
        return {
            "task_id": tid, "status": "valid", "status_code": st,
            "type": typ_out, "title": title, "detail": detail,
            "extensions": extras,
        }

    def fn_render_range(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        miss = [k for k in ("range", "total") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        raw = d.get("range")
        total = d.get("total")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_range")
        if isinstance(total, bool) or not isinstance(total, int):
            return u.inv(tid, "bad_total")
        if total < 0:
            return u.inv(tid, "bad_total")
        s = raw.strip()
        if s[:6].lower() != "bytes=":
            return u.inv(tid, "bad_range")
        spec = s[6:].strip()
        if spec == "":
            return u.inv(tid, "bad_range")
        got = []
        for piece in spec.split(","):
            t = piece.strip()
            if t == "" or "-" not in t:
                return u.inv(tid, "bad_range")
            a, b = t.split("-", 1)
            a = a.strip()
            b = b.strip()
            if a == "":
                if b == "" or len(b) > 18:
                    return u.inv(tid, "bad_range")
                for ch in b:
                    if ch < "0" or ch > "9":
                        return u.inv(tid, "bad_range")
                suf = int(b)
                if suf == 0 or total == 0:
                    continue
                st = total - suf
                if st < 0:
                    st = 0
                got.append((st, total - 1))
            else:
                if len(a) > 18:
                    return u.inv(tid, "bad_range")
                for ch in a:
                    if ch < "0" or ch > "9":
                        return u.inv(tid, "bad_range")
                st = int(a)
                if b == "":
                    if total == 0 or st >= total:
                        continue
                    en = total - 1
                else:
                    if len(b) > 18:
                        return u.inv(tid, "bad_range")
                    for ch in b:
                        if ch < "0" or ch > "9":
                            return u.inv(tid, "bad_range")
                    en = int(b)
                    if en < st:
                        return u.inv(tid, "bad_range")
                    if total == 0 or st >= total:
                        continue
                    if en >= total:
                        en = total - 1
                got.append((st, en))
        if not got:
            return {
                "task_id": tid, "status": "valid", "status_code": 416,
                "ranges": [], "satisfiable": False,
            }
        got.sort()
        merged = []
        for st, en in got:
            if merged and st <= merged[-1][1] + 1:
                if en > merged[-1][1]:
                    merged[-1][1] = en
            else:
                merged.append([st, en])
        return {
            "task_id": tid, "status": "valid", "status_code": 206,
            "ranges": merged, "satisfiable": True,
        }

    RENDER_FNS = {
        "std-http-hsts-header-parse": fn_render_hsts,
        "std-http-link-rfc8288-parse": fn_render_link,
        "std-http-multipart-boundary-parse": fn_render_multipart,
        "std-http-problem-rfc9457": fn_render_problem,
        "std-http-range-header-resolve": fn_render_range,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_maven(tid, d, u):
        req = ("left", "right")
        allowed = {"left", "right"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = sorted([k for k in req if k not in d])
        if missing:
            return u.need(tid, missing)
        left = d["left"]
        right = d["right"]
        for v in (left, right):
            if not isinstance(v, str) or not v or len(v) > 120:
                return u.inv(tid, "bad_version")
            for c in v:
                if ord(c) < 33 or ord(c) > 126:
                    return u.inv(tid, "bad_version")

        def tokens(v):
            out = []
            i = 0
            n = len(v)
            while i < n:
                c = v[i]
                if c == "." or c == "-":
                    i += 1
                    continue
                if "0" <= c <= "9":
                    j = i
                    while j < n and "0" <= v[j] <= "9":
                        j += 1
                    out.append(("i", int(v[i:j])))
                    i = j
                else:
                    j = i
                    while j < n and v[j] != "." and v[j] != "-" and not ("0" <= v[j] <= "9"):
                        j += 1
                    s = v[i:j].lower()
                    if s in ("a", "alpha"):
                        q = "alpha"
                    elif s in ("b", "beta"):
                        q = "beta"
                    elif s in ("m", "milestone"):
                        q = "milestone"
                    elif s in ("c", "cr", "rc"):
                        q = "rc"
                    elif s == "snapshot":
                        q = "snapshot"
                    elif s in ("", "ga", "final", "release"):
                        q = ""
                    elif s == "sp":
                        q = "sp"
                    else:
                        q = s
                    out.append(("q", q))
                    i = j
            return out

        def qcmp(a, b):
            order = {"alpha": 0, "beta": 1, "milestone": 2, "rc": 3, "snapshot": 4, "": 5, "sp": 6}
            if a == b:
                return 0
            ra = order.get(a, 7)
            rb = order.get(b, 7)
            if ra != rb:
                return -1 if ra < rb else 1
            return -1 if a < b else 1

        la = tokens(left)
        lb = tokens(right)
        cmpv = 0
        for idx in range(max(len(la), len(lb))):
            ta = la[idx] if idx < len(la) else None
            tb = lb[idx] if idx < len(lb) else None
            if ta is None and tb is None:
                c = 0
            elif ta is None:
                if tb[0] == "i":
                    c = 0 if tb[1] == 0 else -1
                else:
                    c = qcmp("", tb[1])
            elif tb is None:
                if ta[0] == "i":
                    c = 0 if ta[1] == 0 else 1
                else:
                    c = qcmp(ta[1], "")
            elif ta[0] == "i" and tb[0] == "i":
                c = 0 if ta[1] == tb[1] else (-1 if ta[1] < tb[1] else 1)
            elif ta[0] == "i":
                c = 1
            elif tb[0] == "i":
                c = -1
            else:
                c = qcmp(ta[1], tb[1])
            if c != 0:
                cmpv = c
                break
        rel = "lt" if cmpv < 0 else ("gt" if cmpv > 0 else "eq")
        return {"task_id": tid, "status": "valid", "cmp": cmpv, "relation": rel}

    def fn_render_mic(tid, d, u):
        req = ("mic", "kind", "country")
        allowed = {"mic", "kind", "country"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = sorted([k for k in req if k not in d])
        if missing:
            return u.need(tid, missing)
        mic = d["mic"]
        kind = d["kind"]
        country = d["country"]
        if not isinstance(mic, str) or len(mic) != 4:
            return u.inv(tid, "bad_mic")
        for c in mic:
            if not (("A" <= c <= "Z") or ("0" <= c <= "9")):
                return u.inv(tid, "bad_mic")
        if not isinstance(kind, str) or kind not in ("OPRT", "SGMT"):
            return u.inv(tid, "bad_kind")
        if not isinstance(country, str) or len(country) != 2:
            return u.inv(tid, "bad_country")
        for c in country:
            if not ("A" <= c <= "Z"):
                return u.inv(tid, "bad_country")
        return {"task_id": tid, "status": "valid", "kind": kind, "country": country,
                "is_operating": kind == "OPRT"}

    def fn_render_mqtt(tid, d, u):
        req = ("topic", "filter")
        allowed = {"topic", "filter"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = sorted([k for k in req if k not in d])
        if missing:
            return u.need(tid, missing)
        topic = d["topic"]
        filt = d["filter"]
        if not isinstance(topic, str) or not topic or len(topic) > 65535:
            return u.inv(tid, "bad_topic")
        for c in topic:
            if c == "\x00" or c == "+" or c == "#":
                return u.inv(tid, "bad_topic")
        if not isinstance(filt, str) or not filt or len(filt) > 65535:
            return u.inv(tid, "bad_filter")
        for c in filt:
            if c == "\x00":
                return u.inv(tid, "bad_filter")
        flevels = filt.split("/")
        for idx, lv in enumerate(flevels):
            if "#" in lv:
                if lv != "#" or idx != len(flevels) - 1:
                    return u.inv(tid, "bad_filter")
            if "+" in lv and lv != "+":
                return u.inv(tid, "bad_filter")
        matched = False
        if not (topic[0] == "$" and filt[0] in ("+", "#")):
            tlevels = topic.split("/")
            ti = 0
            matched = True
            for lv in flevels:
                if lv == "#":
                    break
                if ti >= len(tlevels):
                    matched = False
                    break
                if lv == "+" or lv == tlevels[ti]:
                    ti += 1
                else:
                    matched = False
                    break
            else:
                matched = ti == len(tlevels)
        return {"task_id": tid, "status": "valid", "matched": matched}

    def fn_render_msgpack(tid, d, u):
        req = ("hex",)
        allowed = {"hex"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = sorted([k for k in req if k not in d])
        if missing:
            return u.need(tid, missing)
        h = d["hex"]
        if not isinstance(h, str) or len(h) == 0 or len(h) > 1024 or len(h) % 2 != 0:
            return u.inv(tid, "bad_hex")
        hh = h.lower()
        for c in hh:
            if c not in "0123456789abcdef":
                return u.inv(tid, "bad_hex")
        buf = _hex_to_bytes(hh)

        def dec(pos, depth):
            if depth > 32 or pos >= len(buf):
                raise ValueError()
            c = buf[pos]
            pos += 1
            if c <= 0x7F:
                return {"type": "uint", "value": c}, pos
            if c >= 0xE0:
                return {"type": "int", "value": c - 256}, pos
            if 0x80 <= c <= 0x8F:
                n = c & 15
                ents = []
                for _ in range(n):
                    kk, pos = dec(pos, depth + 1)
                    vv, pos = dec(pos, depth + 1)
                    ents.append([kk, vv])
                return {"type": "map", "entries": ents}, pos
            if 0x90 <= c <= 0x9F:
                n = c & 15
                arr = []
                for _ in range(n):
                    it, pos = dec(pos, depth + 1)
                    arr.append(it)
                return {"type": "array", "items": arr}, pos
            if 0xA0 <= c <= 0xBF:
                n = c & 31
                if pos + n > len(buf):
                    raise ValueError()
                return {"type": "str", "value": buf[pos:pos + n].decode("utf-8")}, pos + n
            if c == 0xC0:
                return {"type": "nil"}, pos
            if c == 0xC1:
                raise ValueError()
            if c == 0xC2:
                return {"type": "bool", "value": False}, pos
            if c == 0xC3:
                return {"type": "bool", "value": True}, pos
            if c in (0xC4, 0xC5, 0xC6):
                w = {0xC4: 1, 0xC5: 2, 0xC6: 4}[c]
                if pos + w > len(buf):
                    raise ValueError()
                n = int.from_bytes(buf[pos:pos + w], "big")
                pos += w
                if pos + n > len(buf):
                    raise ValueError()
                raw = buf[pos:pos + n]
                return {"type": "bin", "len": n, "hex": raw.hex()}, pos + n
            if c == 0xCA:
                if pos + 4 > len(buf):
                    raise ValueError()
                return {"type": "float32", "hex": buf[pos:pos + 4].hex()}, pos + 4
            if c == 0xCB:
                if pos + 8 > len(buf):
                    raise ValueError()
                return {"type": "float64", "hex": buf[pos:pos + 8].hex()}, pos + 8
            if c in (0xCC, 0xCD, 0xCE, 0xCF):
                w = {0xCC: 1, 0xCD: 2, 0xCE: 4, 0xCF: 8}[c]
                if pos + w > len(buf):
                    raise ValueError()
                return {"type": "uint", "value": int.from_bytes(buf[pos:pos + w], "big")}, pos + w
            if c in (0xD0, 0xD1, 0xD2, 0xD3):
                w = {0xD0: 1, 0xD1: 2, 0xD2: 4, 0xD3: 8}[c]
                if pos + w > len(buf):
                    raise ValueError()
                return {"type": "int", "value": int.from_bytes(buf[pos:pos + w], "big", signed=True)}, pos + w
            if c in (0xD4, 0xD5, 0xD6, 0xD7, 0xD8):
                w = {0xD4: 1, 0xD5: 2, 0xD6: 4, 0xD7: 8, 0xD8: 16}[c]
                if pos + 1 + w > len(buf):
                    raise ValueError()
                et = int.from_bytes(buf[pos:pos + 1], "big", signed=True)
                pos += 1
                raw = buf[pos:pos + w]
                return {"type": "ext", "ext_type": et, "len": w, "hex": raw.hex()}, pos + w
            if c in (0xD9, 0xDA, 0xDB):
                w = {0xD9: 1, 0xDA: 2, 0xDB: 4}[c]
                if pos + w > len(buf):
                    raise ValueError()
                n = int.from_bytes(buf[pos:pos + w], "big")
                pos += w
                if pos + n > len(buf):
                    raise ValueError()
                return {"type": "str", "value": buf[pos:pos + n].decode("utf-8")}, pos + n
            if c in (0xDC, 0xDD):
                w = 2 if c == 0xDC else 4
                if pos + w > len(buf):
                    raise ValueError()
                n = int.from_bytes(buf[pos:pos + w], "big")
                pos += w
                arr = []
                for _ in range(n):
                    it, pos = dec(pos, depth + 1)
                    arr.append(it)
                return {"type": "array", "items": arr}, pos
            if c in (0xDE, 0xDF):
                w = 2 if c == 0xDE else 4
                if pos + w > len(buf):
                    raise ValueError()
                n = int.from_bytes(buf[pos:pos + w], "big")
                pos += w
                ents = []
                for _ in range(n):
                    kk, pos = dec(pos, depth + 1)
                    vv, pos = dec(pos, depth + 1)
                    ents.append([kk, vv])
                return {"type": "map", "entries": ents}, pos
            if c in (0xC7, 0xC8, 0xC9):
                w = {0xC7: 1, 0xC8: 2, 0xC9: 4}[c]
                if pos + w > len(buf):
                    raise ValueError()
                n = int.from_bytes(buf[pos:pos + w], "big")
                pos += w
                if pos + 1 > len(buf):
                    raise ValueError()
                et = int.from_bytes(buf[pos:pos + 1], "big", signed=True)
                pos += 1
                if pos + n > len(buf):
                    raise ValueError()
                raw = buf[pos:pos + n]
                return {"type": "ext", "ext_type": et, "len": n, "hex": raw.hex()}, pos + n
            raise ValueError()

        try:
            val, end = dec(0, 0)
        except Exception:
            return u.inv(tid, "bad_msgpack")
        if end != len(buf):
            return u.inv(tid, "trailing_bytes")
        return {"task_id": tid, "status": "valid", "value": val, "bytes": len(buf)}

    def fn_render_ndjson(tid, d, u):
        req = ("text",)
        allowed = {"text"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = sorted([k for k in req if k not in d])
        if missing:
            return u.need(tid, missing)
        text = d["text"]
        if not isinstance(text, str) or len(text) > 4000:
            return u.inv(tid, "bad_text")
        malformed = []
        keysets = []
        offset = 0
        line_no = 0
        for line in text.split("\n"):
            line_no += 1
            lb = line.encode("utf-8")
            end = offset + len(lb)
            if line.strip() != "":
                try:
                    obj = u.loads(line)
                except Exception:
                    malformed.append({"line": line_no, "start": offset, "end": end})
                else:
                    if isinstance(obj, dict) and all(isinstance(k, str) for k in obj.keys()):
                        keysets.append(set(obj.keys()))
                    else:
                        malformed.append({"line": line_no, "start": offset, "end": end})
            offset = end + 1
        consistent = False
        if len(malformed) == 0 and len(keysets) > 0:
            consistent = True
            first = keysets[0]
            for ks in keysets[1:]:
                if ks != first:
                    consistent = False
                    break
        keys_out = sorted(keysets[0]) if len(keysets) > 0 else []
        ok = len(malformed) == 0 and len(keysets) > 0 and consistent
        return {"task_id": tid, "status": "valid", "ok": ok, "line_count": line_no,
                "consistent_keys": consistent, "keys": keys_out, "malformed": malformed}

    RENDER_FNS = {
        "std-maven-version-order": fn_render_maven,
        "std-mic-iso10383-lookup": fn_render_mic,
        "std-mqtt-topic-filter-match": fn_render_mqtt,
        "std-msgpack-wire-inspect": fn_render_msgpack,
        "std-ndjson-jsonl-strict-lint": fn_render_ndjson,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_rfc2231(tid, d, u):
        import re
        pass
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "params" not in d or d.get("params") is None:
            return u.need(tid, ["params"])
        ps = d.get("params")
        if not isinstance(ps, list) or len(ps) == 0:
            return u.inv(tid, "bad_params")
        for x in ps:
            if not isinstance(x, str):
                return u.inv(tid, "bad_params")
        base = None
        segs = {}
        for item in ps:
            if "=" not in item:
                return u.inv(tid, "bad_key")
            k, v = item.split("=", 1)
            m = re.match(r"^([^*]+)\*(\d+)?(\*?)$", k.strip().lower())
            if not m:
                return u.inv(tid, "bad_key")
            if base is None:
                base = m.group(1)
            elif base != m.group(1):
                return u.inv(tid, "mixed_params")
            if m.group(2) is None:
                idx = 0
                enc = True
            else:
                idx = int(m.group(2))
                enc = (m.group(3) == "*")
            if idx in segs:
                return u.inv(tid, "dup_index")
            segs[idx] = (enc, v)
        n = len(segs)
        if sorted(segs.keys()) != list(range(n)):
            return u.inv(tid, "bad_indices")
        charset = "utf-8"
        lang = ""
        first_enc, head = segs[0]
        if first_enc:
            if head.count("'") < 2:
                return u.inv(tid, "bad_charset_prefix")
            cs, lg, data0 = head.split("'", 2)
            charset = cs.strip().lower()
            lang = lg
            segs[0] = (True, data0)
        if charset not in ("utf-8", "us-ascii", "iso-8859-1"):
            return u.inv(tid, "bad_charset")
        chunks = []
        for i in range(n):
            enc, val = segs[i]
            if enc:
                if re.search(r"%(?![0-9A-Fa-f]{2})", val):
                    return u.inv(tid, "bad_pct")
                chunks.append(urllib.parse.unquote_to_bytes(val))
            else:
                try:
                    chunks.append(val.encode(charset))
                except Exception:
                    return u.inv(tid, "bad_encoding")
        try:
            fname = b"".join(chunks).decode(charset)
        except Exception:
            return u.inv(tid, "bad_encoding")
        if fname == "":
            return u.inv(tid, "empty_filename")
        for ch in fname:
            if ord(ch) < 32 or ch == "/":
                return u.inv(tid, "bad_filename")
        return {"task_id": tid, "status": "valid", "filename": fname,
                "charset": charset, "language": lang, "segments": n}

    def fn_render_robots(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("robots", "user_agent", "url") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        robots, agent, url = d.get("robots"), d.get("user_agent"), d.get("url")
        if not isinstance(robots, str) or not isinstance(agent, str) or not isinstance(url, str):
            return u.inv(tid, "bad_type")
        if not url.startswith("/"):
            return u.inv(tid, "bad_url")
        groups = []
        agents, rules = [], []
        for raw in robots.splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            k, v = line.split(":", 1)
            k = k.strip().lower()
            v = v.strip()
            if k == "user-agent":
                if rules:
                    groups.append((agents, rules))
                    agents, rules = [], []
                agents.append(v.lower())
            elif k in ("allow", "disallow") and agents and v:
                rules.append((k, v))
        if agents or rules:
            groups.append((agents, rules))
        target = agent.strip().lower()
        chosen = []
        exact = [rs for ags, rs in groups if target in ags]
        if exact:
            for rs in exact:
                chosen.extend(rs)
        else:
            for ags, rs in groups:
                if "*" in ags:
                    chosen.extend(rs)

        def _match_pat(pat, target_url):
            anchored = pat.endswith("$")
            core = pat[:-1] if anchored else pat
            if "*" not in core:
                return target_url == core if anchored else target_url.startswith(core)
            parts = core.split("*")
            head = parts[0]
            if head and not target_url.startswith(head):
                return False
            pos = len(head)
            tail = parts[-1]
            for seg in parts[1:-1]:
                if not seg:
                    continue
                found = target_url.find(seg, pos)
                if found < 0:
                    return False
                pos = found + len(seg)
            if anchored:
                return (not tail) or (len(target_url) - len(tail) >= pos and target_url.endswith(tail))
            return (not tail) or (target_url.find(tail, pos) >= 0)

        best = None
        for kind, pat in chosen:
            if _match_pat(pat, url):
                ln = len(pat)
                if best is None or ln > best[0] or (ln == best[0] and kind == "allow" and best[1] == "disallow"):
                    best = (ln, kind, pat)
        if best is None:
            return {"task_id": tid, "status": "valid", "allowed": True, "rule": "none", "pattern": ""}
        return {"task_id": tid, "status": "valid", "allowed": best[1] == "allow",
                "rule": best[1], "pattern": best[2]}

    def fn_render_sarif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("rules", "results") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        rules, results = d.get("rules"), d.get("results")
        if not isinstance(rules, list):
            return u.inv(tid, "bad_rules")
        for r in rules:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_rules")
            rid = r.get("id")
            if not isinstance(rid, str) or not rid.strip():
                return u.inv(tid, "bad_rules")
            lv = r.get("level", "warning")
            if not isinstance(lv, str) or lv not in ("note", "warning", "error", "none"):
                return u.inv(tid, "bad_rules")
        if not isinstance(results, list):
            return u.inv(tid, "bad_results")
        seen = {}
        for x in results:
            if not isinstance(x, dict) or not rules:
                return u.inv(tid, "bad_results")
            idx = u.int_in(x.get("ri"), 0, len(rules) - 1)
            uri = x.get("uri")
            line = u.int_in(x.get("line"), 1, 1000000000)
            col = u.int_in(x.get("col"), 1, 1000000000)
            fp = x.get("fp")
            if idx is None or not isinstance(uri, str) or not uri.strip():
                return u.inv(tid, "bad_results")
            if line is None or col is None or not isinstance(fp, str) or not fp.strip():
                return u.inv(tid, "bad_results")
            lv = x.get("level", rules[idx].get("level", "warning"))
            if not isinstance(lv, str) or lv not in ("note", "warning", "error", "none"):
                return u.inv(tid, "bad_results")
            if fp not in seen:
                seen[fp] = {"rule_id": rules[idx]["id"], "level": lv, "uri": uri,
                            "line": line, "col": col, "fp": fp}
        findings = sorted(seen.values(), key=lambda z: (z["uri"], z["line"], z["col"], z["fp"]))
        return {"task_id": tid, "status": "valid", "count": len(findings), "findings": findings}

    def fn_render_security(tid, d, u):
        import re
        from datetime import datetime, timezone
        pass
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("text", "now") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        now = u.parse_date(d.get("now"))
        if now is None:
            return u.inv(tid, "bad_now")
        text = d.get("text")
        if not isinstance(text, str) or not text.strip():
            return u.inv(tid, "bad_text")
        vals = {}
        errors = set()
        sm = "-----BEGIN PGP SIGNED MESSAGE-----"
        bm = "-----BEGIN PGP SIGNATURE-----"
        em = "-----END PGP SIGNATURE-----"
        raw_lines = text.splitlines()
        cs, cb, ce = text.count(sm), text.count(bm), text.count(em)
        s_idx = next((i for i, ln in enumerate(raw_lines) if ln.strip() == sm), -1)
        b_idx = next((i for i, ln in enumerate(raw_lines) if ln.strip() == bm), -1)
        e_idx = next((i for i, ln in enumerate(raw_lines) if ln.strip() == em), -1)
        pgp = False
        parse_lines = raw_lines
        if cs or cb or ce:
            valid_markers = (
                cb == 1 and ce == 1 and cs <= 1
                and b_idx >= 0 and e_idx > b_idx
                and (cs == 0 or (s_idx >= 0 and s_idx < b_idx))
            )
            if valid_markers:
                if cs == 1:
                    blank_idx = next((i for i in range(s_idx + 1, b_idx) if raw_lines[i].strip() == ""), -1)
                    if blank_idx < 0:
                        errors.add("bad_pgp")
                        parse_lines = raw_lines[:s_idx] + raw_lines[e_idx + 1:]
                    else:
                        pgp = True
                        signed_body = [ln[2:] if ln.startswith("- ") else ln for ln in raw_lines[blank_idx + 1:b_idx]]
                        parse_lines = raw_lines[:s_idx] + signed_body + raw_lines[e_idx + 1:]
                else:
                    pgp = True
                    signed_body = [ln[2:] if ln.startswith("- ") else ln for ln in raw_lines[:b_idx]]
                    parse_lines = signed_body + raw_lines[e_idx + 1:]
            else:
                errors.add("bad_pgp")
                parse_lines = [ln for ln in raw_lines if ln.strip() not in (sm, bm, em)]
        for raw in parse_lines:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if ":" not in line:
                errors.add("malformed_line")
                continue
            k, v = line.split(":", 1)
            vals.setdefault(k.strip().lower(), []).append(v.strip())
        contacts = [v for v in vals.get("contact", []) if v]
        if not contacts:
            errors.add("missing_contact")
        for c in contacts:
            low = c.lower()
            if not (low.startswith("mailto:") or low.startswith("https://") or low.startswith("http://")):
                errors.add("invalid_contact")
        exps = vals.get("expires", [])
        exp_out = exps[0] if exps else ""
        if not exps:
            errors.add("missing_expires")
        elif not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(Z|[+-]\d{2}:\d{2})$", exp_out):
            errors.add("invalid_expires")
        else:
            try:
                iso = exp_out[:-1] + "+00:00" if exp_out.endswith("Z") else exp_out
                dt = datetime.fromisoformat(iso)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                dt = dt.astimezone(timezone.utc)
                if dt <= datetime(now.year, now.month, now.day, tzinfo=timezone.utc):
                    errors.add("expired")
            except Exception:
                errors.add("invalid_expires")
        canon = [v for v in vals.get("canonical", []) if v]
        enc = [v for v in vals.get("encryption", []) if v]
        for v in canon:
            pr = urlsplit(v)
            if pr.scheme.lower() != "https" or not pr.netloc:
                errors.add("invalid_canonical")
        for v in enc:
            pr = urlsplit(v)
            if pr.scheme.lower() != "https" or not pr.netloc:
                errors.add("invalid_encryption")
        errs = sorted(errors)
        return {"task_id": tid, "status": "valid", "compliant": len(errs) == 0,
                "contacts": len(contacts), "expires": exp_out,
                "canonical": canon[0] if canon else "",
                "encryption": enc[0] if enc else "",
                "pgp_signed": pgp, "errors": errs}

    def fn_render_sedol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "sedol" not in d or d.get("sedol") is None:
            return u.need(tid, ["sedol"])
        v = d.get("sedol")
        if not isinstance(v, str):
            return u.inv(tid, "bad_sedol_type")
        s = v.strip().upper()
        weights = (1, 3, 1, 7, 3, 9, 1)

        def value(ch):
            if "0" <= ch <= "9":
                return ord(ch) - 48
            if "A" <= ch <= "Z":
                return ord(ch) - 55
            return None

        reason = "ok"
        expected = None
        if len(s) != 7:
            reason = "length"
        else:
            has_vowel = False
            bad_char = False
            for ch in s[:6]:
                if ch in "AEIOU":
                    has_vowel = True
                elif value(ch) is None:
                    bad_char = True
            if has_vowel:
                reason = "vowel"
            elif bad_char or not ("0" <= s[6] <= "9"):
                reason = "charset"
            else:
                total = sum(value(s[i]) * weights[i] for i in range(6))
                expected = (10 - (total % 10)) % 10
                if expected != ord(s[6]) - 48:
                    reason = "check_digit"
        ok = reason == "ok"
        check_out = (ord(s[6]) - 48) if (len(s) == 7 and "0" <= s[6] <= "9") else -1
        expected_out = expected if expected is not None else -1
        return {"task_id": tid, "status": "valid", "is_valid": ok, "sedol": s,
                "reason": reason, "check_digit": check_out, "expected": expected_out}

    RENDER_FNS = {
        "std-rfc2231-param-continuation": fn_render_rfc2231,
        "std-robots-txt-rfc9309-eval": fn_render_robots,
        "std-sarif-v21-findings-extract": fn_render_sarif,
        "std-security-txt-rfc9116-lint": fn_render_security,
        "std-sedol-check-digit": fn_render_sedol,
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
