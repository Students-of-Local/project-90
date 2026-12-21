#!/usr/bin/env python3
"""Clean-room independent verifier for std-base85-ascii85-z85."""
from __future__ import annotations
import re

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

_UNKNOWN_FIELD_ROUTES = {
    "std-maven-version-order",
    "std-mic-iso10383-lookup",
    "std-mqtt-topic-filter-match",
    "std-msgpack-wire-inspect",
    "std-ndjson-jsonl-strict-lint",
}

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
        err_code = "unknown_field" if tid in _UNKNOWN_FIELD_ROUTES else "bad_shape"
        return _H.inv(tid, err_code)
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
            miss.append(jf)
            miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_b85(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("codec", "mode", "data") if k not in d]
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - {"codec", "mode", "data"}:
            return u.inv(tid, "bad_input")
        codec, mode, data = d.get("codec"), d.get("mode"), d.get("data")
        if not isinstance(codec, str) or codec not in ("ascii85", "rfc1924", "z85"):
            return u.inv(tid, "bad_input")
        if not isinstance(mode, str) or mode not in ("encode", "decode"):
            return u.inv(tid, "bad_input")
        if not isinstance(data, str) or len(data) > 4096:
            return u.inv(tid, "bad_input")
        a24 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_`{|}~"
        az85 = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-:+=^!/*?&<>()[]{}@%$#"
        if mode == "encode":
            if len(data) % 2:
                return u.inv(tid, "bad_input")
            for c in data:
                if c not in "0123456789abcdefABCDEF":
                    return u.inv(tid, "bad_input")
            raw = _hex_to_bytes(data)
            res = []
            if codec == "ascii85":
                for pos in range(0, len(raw), 4):
                    part = raw[pos:pos + 4]
                    cnt = len(part)
                    num = int.from_bytes(part + b"\x00" * (4 - cnt), "big")
                    if cnt == 4 and num == 0:
                        res.append("z")
                        continue
                    chars = []
                    for _ in range(5):
                        chars.append(chr(33 + num % 85))
                        num //= 85
                    res.append("".join(reversed(chars))[:cnt + 1])
                return {"task_id": tid, "status": "valid", "result": "".join(res)}
            if len(raw) % 4:
                return u.inv(tid, "bad_input")
            alpha = a24 if codec == "rfc1924" else az85
            for pos in range(0, len(raw), 4):
                num = int.from_bytes(raw[pos:pos + 4], "big")
                chars = []
                for _ in range(5):
                    chars.append(alpha[num % 85])
                    num //= 85
                res.append("".join(reversed(chars)))
            return {"task_id": tid, "status": "valid", "result": "".join(res)}
        out = bytearray()
        if codec == "ascii85":
            pos = 0
            while pos < len(data):
                if data[pos] == "z":
                    out.extend(bytes(4))
                    pos += 1
                    continue
                grp = data[pos:pos + 5]
                if len(grp) < 2:
                    return u.inv(tid, "bad_input")
                num = 0
                for c in grp:
                    o = ord(c)
                    if o < 33 or o > 117:
                        return u.inv(tid, "bad_input")
                    num = num * 85 + (o - 33)
                pad = 5 - len(grp)
                if pad:
                    num = (num + 1) * (85 ** pad) - 1
                if num > 0xFFFFFFFF:
                    return u.inv(tid, "bad_input")
                out.extend(num.to_bytes(4, "big")[:len(grp) - 1])
                pos += len(grp)
            return {"task_id": tid, "status": "valid", "result": out.hex()}
        alpha = a24 if codec == "rfc1924" else az85
        idx = {c: i for i, c in enumerate(alpha)}
        if len(data) % 5:
            return u.inv(tid, "bad_input")
        for pos in range(0, len(data), 5):
            num = 0
            for c in data[pos:pos + 5]:
                if c not in idx:
                    return u.inv(tid, "bad_input")
                num = num * 85 + idx[c]
            if num > 0xFFFFFFFF:
                return u.inv(tid, "bad_input")
            out.extend(num.to_bytes(4, "big"))
        return {"task_id": tid, "status": "valid", "result": out.hex()}

    def fn_check_asn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "value" not in d:
            return u.need(tid, ["value"])
        if set(d.keys()) - {"value"}:
            return u.inv(tid, "bad_input")
        v = d.get("value")
        val = None
        if isinstance(v, bool):
            val = None
        elif isinstance(v, int):
            val = v if 0 <= v <= 4294967295 else None
        elif isinstance(v, str) and 0 < len(v) <= 32 and v.isascii():
            if "." in v:
                bits = v.split(".")
                if len(bits) == 2 and bits[0].isdigit() and bits[1].isdigit():
                    if len(bits[0]) <= 5 and len(bits[1]) <= 5:
                        a, b = int(bits[0]), int(bits[1])
                        if a <= 65535 and b <= 65535:
                            val = a * 65536 + b
            elif v.isdigit():
                x = int(v)
                if x <= 4294967295:
                    val = x
        if val is None:
            return u.inv(tid, "bad_input")
        if (64512 <= val <= 65534) or (4200000000 <= val <= 4294967294):
            kind = "private"
        elif (64496 <= val <= 64511) or (65536 <= val <= 65551):
            kind = "documentation"
        else:
            kind = "public"
        dot = str(val) if val <= 65535 else str(val // 65536) + "." + str(val % 65536)
        return {"task_id": tid, "status": "valid", "asplain": val, "asdot": dot, "class": kind}

    def fn_check_comm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "community" not in d:
            return u.need(tid, ["community"])
        if set(d.keys()) - {"community"}:
            return u.inv(tid, "bad_input")
        s = d.get("community")
        if not isinstance(s, str) or len(s) < 1 or len(s) > 64 or not s.isascii():
            return u.inv(tid, "bad_input")
        cols = s.split(":")
        if len(cols) == 2:
            if not cols[0].isdigit() or not cols[1].isdigit():
                return u.inv(tid, "bad_input")
            x, y = int(cols[0]), int(cols[1])
            if x > 65535 or y > 65535:
                return u.inv(tid, "bad_input")
            c = str(x) + ":" + str(y)
            names = {"65535:65281": "NO_EXPORT", "65535:65282": "NO_ADVERTISE",
                     "65535:65283": "NO_EXPORT_SUBCONFED", "65535:666": "BLACKHOLE",
                     "65535:0": "GRACEFUL_SHUTDOWN"}
            return {"task_id": tid, "status": "valid", "kind": "standard", "canonical": c, "well_known": names.get(c)}
        if len(cols) == 3:
            if cols[0] in ("rt", "soo"):
                if not cols[1].isdigit() or not cols[2].isdigit():
                    return u.inv(tid, "bad_input")
                x, y = int(cols[1]), int(cols[2])
                if x > 4294967295 or y > 65535:
                    return u.inv(tid, "bad_input")
                c = cols[0] + ":" + str(x) + ":" + str(y)
                return {"task_id": tid, "status": "valid", "kind": "extended", "canonical": c, "well_known": None}
            if cols[0].isdigit() and cols[1].isdigit() and cols[2].isdigit():
                x, y, z = int(cols[0]), int(cols[1]), int(cols[2])
                if x > 4294967295 or y > 4294967295 or z > 4294967295:
                    return u.inv(tid, "bad_input")
                c = str(x) + ":" + str(y) + ":" + str(z)
                return {"task_id": tid, "status": "valid", "kind": "large", "canonical": c, "well_known": None}
        return u.inv(tid, "bad_input")

    def fn_check_calver(tid, d, u):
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
        if not isinstance(tags, list) or len(tags) < 1 or len(tags) > 50:
            return u.inv(tid, "bad_input")
        for t in tags:
            if not isinstance(t, str):
                return u.inv(tid, "bad_input")
        import re
        seq, out = [], []
        if schema == "YYYY.0M.MICRO":
            pat = re.compile(r"^([0-9]{4})\.(0[1-9]|1[0-2])\.([0-9]{1,9})$")
            for t in tags:
                if len(t) > 32:
                    return u.inv(tid, "bad_input")
                g = pat.match(t)
                if g is None:
                    return u.inv(tid, "bad_input")
                yr, mon, mi = int(g.group(1)), int(g.group(2)), int(g.group(3))
                if yr < 1900 or u.parse_date(f"{yr:04d}-{mon:02d}-01") is None:
                    return u.inv(tid, "bad_input")
                seq.append((yr, mon, mi))
                out.append(f"{yr:04d}.{mon:02d}.{mi:03d}")
        else:
            pat = re.compile(r"^([0-9]{2})\.(0[1-9]|1[0-2])\.(0[1-9]|[12][0-9]|3[01])$")
            for t in tags:
                if len(t) > 16:
                    return u.inv(tid, "bad_input")
                g = pat.match(t)
                if g is None:
                    return u.inv(tid, "bad_input")
                yy, mon, day = int(g.group(1)), int(g.group(2)), int(g.group(3))
                yr = 2000 + yy
                if u.parse_date(f"{yr:04d}-{mon:02d}-{day:02d}") is None:
                    return u.inv(tid, "bad_input")
                seq.append((yr, mon, day))
                out.append(f"{yy:02d}.{mon:02d}.{day:02d}")
        inc = True
        for i in range(1, len(seq)):
            if seq[i] <= seq[i - 1]:
                inc = False
        return {"task_id": tid, "status": "valid", "schema": schema, "parsed": out, "monotonic": inc, "count": len(out)}

    def fn_check_pci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "entries_csv" not in d and "text" not in d:
            return u.need(tid, ["entries_csv", "text"])
        if set(d.keys()) - {"text", "entries_csv"}:
            return u.inv(tid, "bad_input")
        import re

        def scrub(t):
            y = re.sub(r"%B[0-9]{13,19}\^[^?\n]*\??", "[TRACK1_REDACTED]", t)
            y = re.sub(r";[0-9]{13,19}=[^?\n]*\??", "[TRACK2_REDACTED]", y)
            y = re.sub(r"(?i)\b(cvv2?|cvc2?|cvn2?)(\s*[:=#]?\s*)[0-9]{3,4}\b",
                       lambda m: m.group(1) + m.group(2) + "[CVV_REDACTED]", y)
            def _is_luhn(seq):
                if len(seq) < 13 or len(seq) > 19:
                    return False
                total, dbl = 0, False
                for idx in range(len(seq) - 1, -1, -1):
                    n = ord(seq[idx]) - 48
                    if dbl:
                        n += n
                        if n > 9:
                            n -= 9
                    total += n
                    dbl = not dbl
                return total % 10 == 0

            def _star_pan(chunk, count_d):
                before = count_d - 4
                cnt, chars = 0, []
                for ch in chunk:
                    if "0" <= ch <= "9":
                        cnt += 1
                        chars.append(ch if cnt > before else "*")
                    else:
                        chars.append(ch)
                return "".join(chars)

            pat = re.compile(r"(?<![0-9])[0-9](?:[ -]?[0-9]){12,}(?![0-9])")

            def hide(m):
                s = m.group(0)
                ds = [c for c in s if "0" <= c <= "9"]
                if _is_luhn(ds):
                    return _star_pan(s, len(ds))
                runs = []
                idx, slen = 0, len(s)
                while idx < slen:
                    if "0" <= s[idx] <= "9":
                        end_i = idx + 1
                        while end_i < slen and "0" <= s[end_i] <= "9":
                            end_i += 1
                        runs.append((idx, end_i, s[idx:end_i]))
                        idx = end_i
                    else:
                        idx += 1
                if len(runs) < 2:
                    return s
                buf, cursor, left = [], 0, 0
                nruns = len(runs)
                while left < nruns:
                    chosen_r, chosen_len = -1, 0
                    dig_buf = ""
                    right = left
                    while right < nruns:
                        dig_buf += runs[right][2]
                        if len(dig_buf) > 19:
                            break
                        if len(dig_buf) >= 13 and _is_luhn(dig_buf):
                            chosen_r = right
                            chosen_len = len(dig_buf)
                        right += 1
                    if chosen_r != -1:
                        seg_s = runs[left][0]
                        seg_e = runs[chosen_r][1]
                        buf.append(s[cursor:seg_s])
                        buf.append(_star_pan(s[seg_s:seg_e], chosen_len))
                        cursor = seg_e
                        left = chosen_r + 1
                    else:
                        left += 1
                buf.append(s[cursor:])
                return "".join(buf)

            return pat.sub(hide, y)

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
                out.append({"id": rid, "redacted": scrub(r[1]), "strict": strict})
            return {"task_id": tid, "status": "valid", "mode": "csv", "rows": out}
        text = d.get("text")
        if not isinstance(text, str) or len(text) > 500:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "mode": "json", "redacted": scrub(text)}

    CHECK_FNS = {
        "std-base85-ascii85-z85": fn_check_b85,
        "std-bgp-asn-format-convert": fn_check_asn,
        "std-bgp-community-parse": fn_check_comm,
        "std-calver-format-validate": fn_check_calver,
        "std-card-cvv-track-redact": fn_check_pci,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_hsts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        val = d.get("header")
        if "header" not in d or val is None:
            return u.need(tid, ["header"])
        if not isinstance(val, str):
            return u.inv(tid, "bad_header_type")
        body = val.strip()
        if not body:
            return u.inv(tid, "empty_header")
        table = {}
        names = []
        for seg in body.split(";"):
            s = seg.strip()
            if not s:
                return u.inv(tid, "empty_directive")
            eq = s.find("=")
            if eq >= 0:
                key = s[:eq].strip().lower()
                value = s[eq + 1:].strip()
                if not key or not value:
                    return u.inv(tid, "bad_directive")
                if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
                    value = value[1:-1]
                if key in ("includesubdomains", "preload"):
                    return u.inv(tid, "bad_directive")
                flag = True
            else:
                key = s.lower()
                value = None
                if not key:
                    return u.inv(tid, "bad_directive")
                flag = False
            if key in table:
                return u.inv(tid, "duplicate_directive")
            table[key] = (value, flag)
            names.append(key)
        if "max-age" not in table:
            return u.inv(tid, "missing_max_age")
        mval, mflag = table["max-age"]
        if not mflag or mval is None or not mval or len(mval) > 12:
            return u.inv(tid, "bad_max_age")
        digits = 0
        for c in mval:
            if c < "0" or c > "9":
                return u.inv(tid, "bad_max_age")
            digits += 1
        age = int(mval)
        inc = "includesubdomains" in table
        pre = "preload" in table
        return {
            "task_id": tid, "status": "valid", "max_age": age,
            "directives": names, "include_subdomains": inc,
            "preload": pre, "preload_ready": age >= 31536000 and inc and pre,
        }

    def fn_check_link(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        val = d.get("header")
        if "header" not in d or val is None:
            return u.need(tid, ["header"])
        if not isinstance(val, str):
            return u.inv(tid, "bad_header_type")
        src = val.strip()
        if not src:
            return u.inv(tid, "empty_header")
        idx = 0
        size = len(src)
        items = []
        while idx < size:
            while idx < size and src[idx] in " \t":
                idx += 1
            if idx >= size:
                break
            if src[idx] != "<":
                return u.inv(tid, "bad_link")
            end = src.find(">", idx + 1)
            if end < 0:
                return u.inv(tid, "bad_link")
            tgt = src[idx + 1:end]
            if not tgt or "\r" in tgt or "\n" in tgt:
                return u.inv(tid, "bad_link")
            idx = end + 1
            kv = {}
            rel_list = []
            while idx < size:
                while idx < size and src[idx] in " \t":
                    idx += 1
                if idx >= size:
                    break
                ch = src[idx]
                if ch == ",":
                    idx += 1
                    break
                if ch != ";":
                    return u.inv(tid, "bad_link")
                idx += 1
                while idx < size and src[idx] in " \t":
                    idx += 1
                st = idx
                while idx < size and ((src[idx].isascii() and src[idx].isalnum()) or src[idx] in "!#$&+-.^_`|~*"):
                    idx += 1
                if idx == st:
                    return u.inv(tid, "bad_link")
                name = src[st:idx].lower()
                while idx < size and src[idx] in " \t":
                    idx += 1
                value = ""
                if idx < size and src[idx] == "=":
                    idx += 1
                    while idx < size and src[idx] in " \t":
                        idx += 1
                    if idx < size and src[idx] == '"':
                        idx += 1
                        chars = []
                        ok = False
                        while idx < size:
                            cc = src[idx]
                            if cc == "\\" and idx + 1 < size:
                                chars.append(src[idx + 1])
                                idx += 2
                                continue
                            if cc == '"':
                                ok = True
                                idx += 1
                                break
                            chars.append(cc)
                            idx += 1
                        if not ok:
                            return u.inv(tid, "bad_link")
                        value = "".join(chars)
                    else:
                        vstart = idx
                        while idx < size and src[idx] not in ";," and src[idx] not in " \t":
                            idx += 1
                        if idx == vstart:
                            return u.inv(tid, "bad_link")
                        value = src[vstart:idx]
                if name in kv:
                    return u.inv(tid, "duplicate_param")
                kv[name] = value
                if name == "rel":
                    rel_list = [x for x in value.split() if x]
            items.append({"target": tgt, "rel": rel_list, "params": kv})
        if not items:
            return u.inv(tid, "empty_header")
        return {"task_id": tid, "status": "valid", "links": items, "count": len(items)}

    def fn_check_multipart(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        miss = [k for k in ("content_type", "body") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ctype = d.get("content_type")
        payload = d.get("body")
        if not isinstance(ctype, str) or not isinstance(payload, str):
            return u.inv(tid, "bad_type")
        bits = ctype.split(";")
        if bits[0].strip().lower() != "multipart/form-data":
            return u.inv(tid, "bad_content_type")
        bnd = None
        for bit in bits[1:]:
            eq = bit.find("=")
            if eq >= 0 and bit[:eq].strip().lower() == "boundary":
                cand = bit[eq + 1:].strip()
                if len(cand) >= 2 and cand[0] == '"' and cand[-1] == '"':
                    cand = cand[1:-1]
                if not cand or "\r" in cand or "\n" in cand:
                    return u.inv(tid, "bad_boundary")
                bnd = cand
        if bnd is None:
            return u.inv(tid, "bad_boundary")
        token = "--" + bnd
        text = payload[:-2] if payload.endswith("\r\n") else payload
        start_tok = token + "\r\n"
        stop_tok = "\r\n" + token + "--"
        if not text.startswith(start_tok) or not text.endswith(stop_tok):
            return u.inv(tid, "bad_body")
        inner = text[len(start_tok):len(text) - len(stop_tok)]
        if not inner:
            return u.inv(tid, "bad_body")
        divider = "\r\n" + token + "\r\n"
        blocks = inner.split(divider)
        result = []
        byte_total = 0
        for block in blocks:
            if "\r\n\r\n" not in block:
                return u.inv(tid, "bad_part")
            head, data = block.split("\r\n\r\n", 1)
            headers = {}
            for hline in head.split("\r\n"):
                pos = hline.find(":")
                if pos < 0:
                    return u.inv(tid, "bad_part")
                hk = hline[:pos].strip().lower()
                if not hk:
                    return u.inv(tid, "bad_part")
                headers[hk] = hline[pos + 1:].strip()
            cd = headers.get("content-disposition")
            if cd is None:
                return u.inv(tid, "bad_part")
            cparts = cd.split(";")
            if cparts[0].strip().lower() != "form-data":
                return u.inv(tid, "bad_part")
            pname = None
            pfname = None
            for cp in cparts[1:]:
                cp = cp.strip()
                if "=" not in cp:
                    continue
                pk, pv = cp.split("=", 1)
                pk = pk.strip().lower()
                pv = pv.strip()
                if len(pv) >= 2 and pv[0] == '"' and pv[-1] == '"':
                    pv = pv[1:-1]
                if pk == "name":
                    pname = pv
                elif pk == "filename":
                    pfname = pv
            if not pname:
                return u.inv(tid, "bad_part")
            nbytes = len(data.encode("utf-8"))
            byte_total += nbytes
            result.append({
                "name": pname, "filename": pfname,
                "content_type": headers.get("content-type"), "size": nbytes,
            })
        return {
            "task_id": tid, "status": "valid", "parts": result,
            "count": len(result), "total_bytes": byte_total,
        }

    def fn_check_problem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        obj = d.get("problem")
        if "problem" not in d or obj is None:
            return u.need(tid, ["problem"])
        if not isinstance(obj, dict):
            return u.inv(tid, "bad_problem")
        if "status" not in obj:
            return u.inv(tid, "missing_status")
        code = obj.get("status")
        if isinstance(code, bool) or not isinstance(code, int) or code < 100 or code > 599:
            return u.inv(tid, "bad_status")
        tval = obj.get("type")
        if tval is None:
            tname = "about:blank"
        else:
            if not isinstance(tval, str) or not tval:
                return u.inv(tid, "bad_type")
            for char in tval:
                codev = ord(char)
                if codev <= 32 or codev == 127:
                    return u.inv(tid, "bad_type")
            if "://" in tval:
                head = tval.split("://", 1)[0]
                if not head:
                    return u.inv(tid, "bad_type")
                first = head[0]
                if not (("a" <= first <= "z") or ("A" <= first <= "Z")):
                    return u.inv(tid, "bad_type")
                for char in head:
                    if not ((char.isascii() and char.isalnum()) or char in "+-."):
                        return u.inv(tid, "bad_type")
            tname = tval
        ttl = obj.get("title")
        if ttl is not None and not isinstance(ttl, str):
            return u.inv(tid, "bad_title")
        dtl = obj.get("detail")
        if dtl is not None and not isinstance(dtl, str):
            return u.inv(tid, "bad_detail")
        exts = []
        for k in obj:
            if not isinstance(k, str):
                return u.inv(tid, "bad_key")
            if k not in ("type", "title", "status", "detail", "instance"):
                exts.append(k)
        exts.sort()
        return {
            "task_id": tid, "status": "valid", "status_code": code,
            "type": tname, "title": ttl, "detail": dtl, "extensions": exts,
        }

    def fn_check_range(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        absent = [k for k in ("range", "total") if k not in d or d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        text = d.get("range")
        size = d.get("total")
        if not isinstance(text, str):
            return u.inv(tid, "bad_range")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            return u.inv(tid, "bad_total")
        trimmed = text.strip()
        if len(trimmed) < 6 or trimmed[:6].lower() != "bytes=":
            return u.inv(tid, "bad_range")
        body = trimmed[6:].strip()
        if not body:
            return u.inv(tid, "bad_range")
        spans = []
        for item in body.split(","):
            item = item.strip()
            if not item or "-" not in item:
                return u.inv(tid, "bad_range")
            left, right = item.split("-", 1)
            left = left.strip()
            right = right.strip()
            if not left:
                if not right or len(right) > 18:
                    return u.inv(tid, "bad_range")
                for c in right:
                    if c < "0" or c > "9":
                        return u.inv(tid, "bad_range")
                n = int(right)
                if n == 0 or size == 0:
                    continue
                lo = size - n
                if lo < 0:
                    lo = 0
                spans.append((lo, size - 1))
            else:
                if len(left) > 18:
                    return u.inv(tid, "bad_range")
                for c in left:
                    if c < "0" or c > "9":
                        return u.inv(tid, "bad_range")
                lo = int(left)
                if not right:
                    if size == 0 or lo >= size:
                        continue
                    hi = size - 1
                else:
                    if len(right) > 18:
                        return u.inv(tid, "bad_range")
                    for c in right:
                        if c < "0" or c > "9":
                            return u.inv(tid, "bad_range")
                    hi = int(right)
                    if hi < lo:
                        return u.inv(tid, "bad_range")
                    if size == 0 or lo >= size:
                        continue
                    if hi >= size:
                        hi = size - 1
                spans.append((lo, hi))
        if not spans:
            return {
                "task_id": tid, "status": "valid", "status_code": 416,
                "ranges": [], "satisfiable": False,
            }
        spans.sort()
        result = []
        for lo, hi in spans:
            if result and lo <= result[-1][1] + 1:
                if hi > result[-1][1]:
                    result[-1][1] = hi
            else:
                result.append([lo, hi])
        return {
            "task_id": tid, "status": "valid", "status_code": 206,
            "ranges": result, "satisfiable": True,
        }

    CHECK_FNS = {
        "std-http-hsts-header-parse": fn_check_hsts,
        "std-http-link-rfc8288-parse": fn_check_link,
        "std-http-multipart-boundary-parse": fn_check_multipart,
        "std-http-problem-rfc9457": fn_check_problem,
        "std-http-range-header-resolve": fn_check_range,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_maven(tid, d, u):
        req = ("left", "right")
        allowed = {"left", "right"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        a = d["left"]
        b = d["right"]
        if not isinstance(a, str) or not isinstance(b, str):
            return u.inv(tid, "bad_version")
        if len(a) < 1 or len(b) < 1 or len(a) > 120 or len(b) > 120:
            return u.inv(tid, "bad_version")
        if not a.isascii() or not b.isascii():
            return u.inv(tid, "bad_version")
        for ch in a:
            if ch.isspace() or ord(ch) < 33 or ord(ch) > 126:
                return u.inv(tid, "bad_version")
        for ch in b:
            if ch.isspace() or ord(ch) < 33 or ord(ch) > 126:
                return u.inv(tid, "bad_version")

        rank = {"alpha": 0, "beta": 1, "milestone": 2, "rc": 3, "snapshot": 4, "": 5, "sp": 6}
        alias = {"a": "alpha", "alpha": "alpha", "b": "beta", "beta": "beta", "m": "milestone",
                 "milestone": "milestone", "c": "rc", "cr": "rc", "rc": "rc",
                 "snapshot": "snapshot", "ga": "", "final": "", "release": "", "": "", "sp": "sp"}

        def lex(v):
            res = []
            i = 0
            while i < len(v):
                ch = v[i]
                if ch in ".-":
                    i += 1
                elif ch.isdigit():
                    j = i + 1
                    while j < len(v) and v[j].isdigit():
                        j += 1
                    res.append(["i", int(v[i:j])])
                    i = j
                else:
                    j = i + 1
                    while j < len(v) and v[j] not in ".-" and not v[j].isdigit():
                        j += 1
                    raw = v[i:j].lower()
                    res.append(["q", alias[raw] if raw in alias else raw])
                    i = j
            return res

        xa = lex(a)
        xb = lex(b)
        res = 0
        m = max(len(xa), len(xb))
        for i in range(m):
            pa = xa[i] if i < len(xa) else None
            pb = xb[i] if i < len(xb) else None
            if pa is None and pb is None:
                cur = 0
            elif pa is None:
                if pb[0] == "i":
                    cur = 0 if pb[1] == 0 else -1
                else:
                    qa, qb = "", pb[1]
                    ra, rb = rank.get(qa, 7), rank.get(qb, 7)
                    cur = 0 if qa == qb else (-1 if ra < rb else (1 if ra > rb else (-1 if qa < qb else 1)))
            elif pb is None:
                if pa[0] == "i":
                    cur = 0 if pa[1] == 0 else 1
                else:
                    qa, qb = pa[1], ""
                    ra, rb = rank.get(qa, 7), rank.get(qb, 7)
                    cur = 0 if qa == qb else (-1 if ra < rb else (1 if ra > rb else (-1 if qa < qb else 1)))
            elif pa[0] == "i" and pb[0] == "i":
                cur = 0 if pa[1] == pb[1] else (-1 if pa[1] < pb[1] else 1)
            elif pa[0] == "i":
                cur = 1
            elif pb[0] == "i":
                cur = -1
            else:
                qa, qb = pa[1], pb[1]
                if qa == qb:
                    cur = 0
                else:
                    ra, rb = rank.get(qa, 7), rank.get(qb, 7)
                    cur = -1 if ra < rb else (1 if ra > rb else (-1 if qa < qb else 1))
            if cur != 0:
                res = cur
                break
        word = "lt" if res < 0 else ("gt" if res > 0 else "eq")
        return {"task_id": tid, "status": "valid", "cmp": res, "relation": word}

    def fn_check_mic(tid, d, u):
        req = ("mic", "kind", "country")
        allowed = {"mic", "kind", "country"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        m = d["mic"]
        kd = d["kind"]
        ctry = d["country"]
        valid_mic = isinstance(m, str) and len(m) == 4
        if valid_mic:
            for ch in m:
                if not (ch.isascii() and (ch.isupper() or ch.isdigit())):
                    valid_mic = False
        if not valid_mic:
            return u.inv(tid, "bad_mic")
        if not isinstance(kd, str) or (kd != "OPRT" and kd != "SGMT"):
            return u.inv(tid, "bad_kind")
        valid_ctry = isinstance(ctry, str) and len(ctry) == 2
        if valid_ctry:
            for ch in ctry:
                if not (ch.isascii() and "A" <= ch <= "Z"):
                    valid_ctry = False
        if not valid_ctry:
            return u.inv(tid, "bad_country")
        return {"task_id": tid, "status": "valid", "kind": kd, "country": ctry,
                "is_operating": True if kd == "OPRT" else False}

    def fn_check_mqtt(tid, d, u):
        req = ("topic", "filter")
        allowed = {"topic", "filter"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        t = d["topic"]
        f = d["filter"]
        if not isinstance(t, str) or len(t) == 0 or len(t) > 65535:
            return u.inv(tid, "bad_topic")
        for ch in t:
            if ch == "\x00" or ch in "+#":
                return u.inv(tid, "bad_topic")
        if not isinstance(f, str) or len(f) == 0 or len(f) > 65535:
            return u.inv(tid, "bad_filter")
        if "\x00" in f:
            return u.inv(tid, "bad_filter")
        parts = f.split("/")
        for i, part in enumerate(parts):
            if part.count("#") > 0 and (part != "#" or i != len(parts) - 1):
                return u.inv(tid, "bad_filter")
            if part.count("+") > 0 and part != "+":
                return u.inv(tid, "bad_filter")
        ok = True
        if t.startswith("$") and (parts[0] == "+" or parts[0] == "#"):
            ok = False
        else:
            tl = t.split("/")
            idx = 0
            for part in parts:
                if part == "#":
                    ok = True
                    break
                if idx >= len(tl):
                    ok = False
                    break
                if part == "+" or part == tl[idx]:
                    idx += 1
                else:
                    ok = False
                    break
            else:
                ok = idx == len(tl)
        return {"task_id": tid, "status": "valid", "matched": True if ok else False}

    def fn_check_msgpack(tid, d, u):
        req = ("hex",)
        allowed = {"hex"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        raw_hex = d["hex"]
        if not isinstance(raw_hex, str) or len(raw_hex) == 0 or len(raw_hex) > 1024:
            return u.inv(tid, "bad_hex")
        if len(raw_hex) % 2 != 0:
            return u.inv(tid, "bad_hex")
        low = raw_hex.lower()
        for ch in low:
            if ch not in "0123456789abcdef":
                return u.inv(tid, "bad_hex")
        data = _hex_to_bytes(low)
        size = len(data)

        def read(p, dep):
            if dep > 32 or p >= size:
                raise ValueError()
            b0 = data[p]
            p += 1
            if b0 < 0x80:
                return {"type": "uint", "value": b0}, p
            if b0 >= 0xE0:
                return {"type": "int", "value": b0 - 256}, p
            if 0x80 <= b0 <= 0x8F:
                cnt = b0 - 0x80
                pairs = []
                for _ in range(cnt):
                    key, p = read(p, dep + 1)
                    val, p = read(p, dep + 1)
                    pairs.append([key, val])
                return {"type": "map", "entries": pairs}, p
            if 0x90 <= b0 <= 0x9F:
                cnt = b0 - 0x90
                vals = []
                for _ in range(cnt):
                    val, p = read(p, dep + 1)
                    vals.append(val)
                return {"type": "array", "items": vals}, p
            if 0xA0 <= b0 <= 0xBF:
                ln = b0 - 0xA0
                if p + ln > size:
                    raise ValueError()
                s = data[p:p + ln].decode("utf-8")
                return {"type": "str", "value": s}, p + ln
            if b0 == 0xC0:
                return {"type": "nil"}, p
            if b0 == 0xC1:
                raise ValueError()
            if b0 == 0xC2:
                return {"type": "bool", "value": False}, p
            if b0 == 0xC3:
                return {"type": "bool", "value": True}, p
            if b0 in (0xC4, 0xC5, 0xC6):
                ln = {0xC4: 1, 0xC5: 2, 0xC6: 4}[b0]
                if p + ln > size:
                    raise ValueError()
                cnt = int.from_bytes(data[p:p + ln], "big")
                p += ln
                if p + cnt > size:
                    raise ValueError()
                chunk = data[p:p + cnt]
                return {"type": "bin", "len": cnt, "hex": chunk.hex()}, p + cnt
            if b0 == 0xCA:
                if p + 4 > size:
                    raise ValueError()
                return {"type": "float32", "hex": data[p:p + 4].hex()}, p + 4
            if b0 == 0xCB:
                if p + 8 > size:
                    raise ValueError()
                return {"type": "float64", "hex": data[p:p + 8].hex()}, p + 8
            if b0 in (0xCC, 0xCD, 0xCE, 0xCF):
                ln = {0xCC: 1, 0xCD: 2, 0xCE: 4, 0xCF: 8}[b0]
                if p + ln > size:
                    raise ValueError()
                v = int.from_bytes(data[p:p + ln], "big")
                return {"type": "uint", "value": v}, p + ln
            if b0 in (0xD0, 0xD1, 0xD2, 0xD3):
                ln = {0xD0: 1, 0xD1: 2, 0xD2: 4, 0xD3: 8}[b0]
                if p + ln > size:
                    raise ValueError()
                v = int.from_bytes(data[p:p + ln], "big", signed=True)
                return {"type": "int", "value": v}, p + ln
            if b0 in (0xD4, 0xD5, 0xD6, 0xD7, 0xD8):
                ln = {0xD4: 1, 0xD5: 2, 0xD6: 4, 0xD7: 8, 0xD8: 16}[b0]
                if p + 1 + ln > size:
                    raise ValueError()
                et = int.from_bytes(data[p:p + 1], "big", signed=True)
                p += 1
                chunk = data[p:p + ln]
                return {"type": "ext", "ext_type": et, "len": ln, "hex": chunk.hex()}, p + ln
            if b0 in (0xD9, 0xDA, 0xDB):
                ln = {0xD9: 1, 0xDA: 2, 0xDB: 4}[b0]
                if p + ln > size:
                    raise ValueError()
                cnt = int.from_bytes(data[p:p + ln], "big")
                p += ln
                if p + cnt > size:
                    raise ValueError()
                s = data[p:p + cnt].decode("utf-8")
                return {"type": "str", "value": s}, p + cnt
            if b0 in (0xDC, 0xDD):
                ln = 2 if b0 == 0xDC else 4
                if p + ln > size:
                    raise ValueError()
                cnt = int.from_bytes(data[p:p + ln], "big")
                p += ln
                vals = []
                for _ in range(cnt):
                    val, p = read(p, dep + 1)
                    vals.append(val)
                return {"type": "array", "items": vals}, p
            if b0 in (0xDE, 0xDF):
                ln = 2 if b0 == 0xDE else 4
                if p + ln > size:
                    raise ValueError()
                cnt = int.from_bytes(data[p:p + ln], "big")
                p += ln
                pairs = []
                for _ in range(cnt):
                    key, p = read(p, dep + 1)
                    val, p = read(p, dep + 1)
                    pairs.append([key, val])
                return {"type": "map", "entries": pairs}, p
            if b0 in (0xC7, 0xC8, 0xC9):
                ln = {0xC7: 1, 0xC8: 2, 0xC9: 4}[b0]
                if p + ln > size:
                    raise ValueError()
                cnt = int.from_bytes(data[p:p + ln], "big")
                p += ln
                if p + 1 > size:
                    raise ValueError()
                et = int.from_bytes(data[p:p + 1], "big", signed=True)
                p += 1
                if p + cnt > size:
                    raise ValueError()
                chunk = data[p:p + cnt]
                return {"type": "ext", "ext_type": et, "len": cnt, "hex": chunk.hex()}, p + cnt
            raise ValueError()

        try:
            value, stop = read(0, 0)
        except Exception:
            return u.inv(tid, "bad_msgpack")
        if stop != size:
            return u.inv(tid, "trailing_bytes")
        return {"task_id": tid, "status": "valid", "value": value, "bytes": size}

    def fn_check_ndjson(tid, d, u):
        req = ("text",)
        allowed = {"text"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = sorted([f for f in req if f not in d])
        if miss:
            return u.need(tid, miss)
        payload = d["text"]
        if not isinstance(payload, str) or len(payload) > 4000:
            return u.inv(tid, "bad_text")
        bad = []
        key_lists = []
        pos = 0
        nline = 0
        lines = payload.split("\n")
        for line in lines:
            nline += 1
            blen = len(line.encode("utf-8"))
            line_end = pos + blen
            if line.strip() != "":
                try:
                    parsed = u.loads(line)
                    is_obj = isinstance(parsed, dict)
                except Exception:
                    parsed = None
                    is_obj = False
                if is_obj:
                    klist = list(parsed.keys())
                    if all(isinstance(x, str) for x in klist):
                        key_lists.append(set(klist))
                    else:
                        bad.append({"line": nline, "start": pos, "end": line_end})
                else:
                    bad.append({"line": nline, "start": pos, "end": line_end})
            pos = line_end + 1
        same = False
        if len(bad) == 0 and len(key_lists) > 0:
            same = all(ks == key_lists[0] for ks in key_lists[1:])
        keys_final = sorted(key_lists[0]) if key_lists else []
        ok_flag = len(bad) == 0 and len(key_lists) > 0 and same
        return {"task_id": tid, "status": "valid", "ok": ok_flag, "line_count": nline,
                "consistent_keys": same, "keys": keys_final, "malformed": bad}

    CHECK_FNS = {
        "std-maven-version-order": fn_check_maven,
        "std-mic-iso10383-lookup": fn_check_mic,
        "std-mqtt-topic-filter-match": fn_check_mqtt,
        "std-msgpack-wire-inspect": fn_check_msgpack,
        "std-ndjson-jsonl-strict-lint": fn_check_ndjson,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_rfc2231(tid, d, u):
        import re
        pass
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("params") is None:
            return u.need(tid, ["params"])
        arr = d.get("params")
        if not isinstance(arr, list) or any(not isinstance(z, str) for z in arr) or not arr:
            return u.inv(tid, "bad_params")
        pat = re.compile(r"^([^*]+)\*(\d+)?(\*?)$")
        table = {}
        name = None
        for entry in arr:
            if entry.count("=") == 0:
                return u.inv(tid, "bad_key")
            left, right = entry.split("=", 1)
            mt = pat.match(left.strip().lower())
            if mt is None:
                return u.inv(tid, "bad_key")
            if name is None:
                name = mt.group(1)
            elif name != mt.group(1):
                return u.inv(tid, "mixed_params")
            number = 0 if mt.group(2) is None else int(mt.group(2))
            encoded = True if mt.group(2) is None else (mt.group(3) == "*")
            if number in table:
                return u.inv(tid, "dup_index")
            table[number] = [encoded, right]
        count = len(table)
        for want in range(count):
            if want not in table:
                return u.inv(tid, "bad_indices")
        cs = "utf-8"
        lg = ""
        if table[0][0]:
            text0 = table[0][1]
            pieces = text0.split("'", 2)
            if len(pieces) != 3:
                return u.inv(tid, "bad_charset_prefix")
            cs = pieces[0].strip().lower()
            lg = pieces[1]
            table[0][1] = pieces[2]
        if cs not in ("utf-8", "us-ascii", "iso-8859-1"):
            return u.inv(tid, "bad_charset")
        out = []
        for k in range(count):
            enc, payload = table[k]
            if not enc:
                try:
                    out.append(payload.encode(cs))
                except Exception:
                    return u.inv(tid, "bad_encoding")
                continue
            i = 0
            while i < len(payload):
                if payload[i] == "%":
                    hx = payload[i + 1:i + 3]
                    if len(hx) != 2 or any(c not in "0123456789abcdefABCDEF" for c in hx):
                        return u.inv(tid, "bad_pct")
                    i += 3
                else:
                    i += 1
            out.append(urllib.parse.unquote_to_bytes(payload))
        try:
            fn = b"".join(out).decode(cs)
        except Exception:
            return u.inv(tid, "bad_encoding")
        if not fn:
            return u.inv(tid, "empty_filename")
        for ch in fn:
            if ord(ch) < 32 or ch == "/":
                return u.inv(tid, "bad_filename")
        return {"task_id": tid, "status": "valid", "filename": fn,
                "charset": cs, "language": lg, "segments": count}

    def fn_check_robots(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("robots", "user_agent", "url") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        txt, ua, path = d.get("robots"), d.get("user_agent"), d.get("url")
        if not isinstance(txt, str) or not isinstance(ua, str) or not isinstance(path, str):
            return u.inv(tid, "bad_type")
        if path[:1] != "/":
            return u.inv(tid, "bad_url")
        parsed = []
        current = None
        for raw in txt.splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, val = line.split(":", 1)
            key, val = key.strip().lower(), val.strip()
            if key == "user-agent":
                if current is not None and current[1]:
                    parsed.append(current)
                    current = None
                if current is None:
                    current = [[], []]
                current[0].append(val.lower())
            elif key in ("allow", "disallow") and current is not None and val:
                current[1].append((key, val))
        if current is not None:
            parsed.append(current)
        ua_l = ua.strip().lower()
        match_sets = [grp for grp in parsed if ua_l in grp[0]]
        if not match_sets:
            match_sets = [grp for grp in parsed if "*" in grp[0]]

        def _glob_hit(pattern, url_path):
            exact_end = pattern.endswith("$")
            body = pattern[:-1] if exact_end else pattern
            collapsed = []
            prev_star = False
            for ch in body:
                if ch == "*":
                    if not prev_star:
                        collapsed.append(ch)
                        prev_star = True
                else:
                    collapsed.append(ch)
                    prev_star = False
            segs = "".join(collapsed).split("*")
            if len(segs) == 1:
                return url_path == segs[0] if exact_end else url_path.startswith(segs[0])
            first, rest, last = segs[0], segs[1:-1], segs[-1]
            if not url_path.startswith(first):
                return False
            cursor = len(first)
            for mid in rest:
                hit = url_path.find(mid, cursor)
                if hit == -1:
                    return False
                cursor = hit + len(mid)
            if not exact_end:
                return last == "" or url_path.find(last, cursor) != -1
            if last == "":
                return True
            return cursor + len(last) <= len(url_path) and url_path.endswith(last)

        best_len, best_kind, best_pat = -1, "none", ""
        for grp in match_sets:
            for kind, pat in grp[1]:
                if _glob_hit(pat, path):
                    ln = len(pat)
                    if ln > best_len or (ln == best_len and kind == "allow" and best_kind != "allow"):
                        best_len, best_kind, best_pat = ln, kind, pat
        if best_len < 0:
            return {"task_id": tid, "status": "valid", "allowed": True, "rule": "none", "pattern": ""}
        return {"task_id": tid, "status": "valid", "allowed": best_kind == "allow",
                "rule": best_kind, "pattern": best_pat}

    def fn_check_sarif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("rules", "results") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        rules, results = d.get("rules"), d.get("results")
        if not isinstance(rules, list):
            return u.inv(tid, "bad_rules")
        meta = []
        for r in rules:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_rules")
            rid = r.get("id")
            lv = r.get("level", "warning")
            if not isinstance(rid, str) or not rid.strip():
                return u.inv(tid, "bad_rules")
            if not isinstance(lv, str) or lv not in ("note", "warning", "error", "none"):
                return u.inv(tid, "bad_rules")
            meta.append((rid, lv))
        if not isinstance(results, list):
            return u.inv(tid, "bad_results")
        by_fp = {}
        for x in results:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_results")
            if len(meta) == 0:
                return u.inv(tid, "bad_results")
            idx = u.int_in(x.get("ri"), 0, len(meta) - 1)
            if idx is None:
                return u.inv(tid, "bad_results")
            uri = x.get("uri")
            line = u.int_in(x.get("line"), 1, 1000000000)
            col = u.int_in(x.get("col"), 1, 1000000000)
            fp = x.get("fp")
            if not isinstance(uri, str) or not uri.strip() or line is None or col is None:
                return u.inv(tid, "bad_results")
            if not isinstance(fp, str) or not fp.strip():
                return u.inv(tid, "bad_results")
            lv = x.get("level", meta[idx][1])
            if not isinstance(lv, str) or lv not in ("note", "warning", "error", "none"):
                return u.inv(tid, "bad_results")
            if fp not in by_fp:
                by_fp[fp] = {"rule_id": meta[idx][0], "level": lv, "uri": uri,
                             "line": line, "col": col, "fp": fp}
        findings = sorted(by_fp.values(), key=lambda z: (z["uri"], z["line"], z["col"], z["fp"]))
        return {"task_id": tid, "status": "valid", "count": len(findings), "findings": findings}

    def fn_check_security(tid, d, u):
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
        body = d.get("text")
        if not isinstance(body, str) or not body.strip():
            return u.inv(tid, "bad_text")
        fields = {}
        errs = set()
        hdr_msg = "-----BEGIN PGP SIGNED MESSAGE-----"
        begin = "-----BEGIN PGP SIGNATURE-----"
        end = "-----END PGP SIGNATURE-----"
        all_lines = body.splitlines()
        n_hdr = body.count(hdr_msg)
        n_beg = body.count(begin)
        n_end = body.count(end)
        idx_h, idx_b, idx_e = -1, -1, -1
        for li, raw_l in enumerate(all_lines):
            st_l = raw_l.strip()
            if idx_h == -1 and st_l == hdr_msg:
                idx_h = li
            elif idx_b == -1 and st_l == begin:
                idx_b = li
            elif idx_e == -1 and st_l == end:
                idx_e = li
        signed = False
        work_lines = all_lines
        if n_hdr > 0 or n_beg > 0 or n_end > 0:
            markers_ok = (
                n_beg == 1 and n_end == 1 and n_hdr <= 1
                and idx_b != -1 and idx_e > idx_b
                and (n_hdr == 0 or (idx_h != -1 and idx_h < idx_b))
            )
            if not markers_ok:
                errs.add("bad_pgp")
                work_lines = [ln for ln in all_lines if ln.strip() not in (hdr_msg, begin, end)]
            elif n_hdr == 1:
                sep_i = -1
                for k_i in range(idx_h + 1, idx_b):
                    if all_lines[k_i].strip() == "":
                        sep_i = k_i
                        break
                if sep_i == -1:
                    errs.add("bad_pgp")
                    work_lines = all_lines[:idx_h] + all_lines[idx_e + 1:]
                else:
                    signed = True
                    unesc = []
                    for ln in all_lines[sep_i + 1:idx_b]:
                        unesc.append(ln[2:] if ln.startswith("- ") else ln)
                    work_lines = all_lines[:idx_h] + unesc + all_lines[idx_e + 1:]
            else:
                signed = True
                unesc = []
                for ln in all_lines[:idx_b]:
                    unesc.append(ln[2:] if ln.startswith("- ") else ln)
                work_lines = unesc + all_lines[idx_e + 1:]
        for raw in work_lines:
            line = raw.strip()
            if line == "" or line.startswith("#"):
                continue
            pos = line.find(":")
            if pos < 0:
                errs.add("malformed_line")
                continue
            key = line[:pos].strip().lower()
            fields.setdefault(key, []).append(line[pos + 1:].strip())
        contact = [v for v in fields.get("contact", []) if v]
        if len(contact) == 0:
            errs.add("missing_contact")
        for v in contact:
            p = v.lower()
            if p.startswith("mailto:") is False and p.startswith("https://") is False and p.startswith("http://") is False:
                errs.add("invalid_contact")
        exp_list = fields.get("expires", [])
        exp_value = exp_list[0] if exp_list else ""
        if len(exp_list) == 0:
            errs.add("missing_expires")
        elif re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(Z|[+-]\d{2}:\d{2})$", exp_value) is None:
            errs.add("invalid_expires")
        else:
            try:
                norm = exp_value.replace("Z", "+00:00") if exp_value.endswith("Z") else exp_value
                stamp = datetime.fromisoformat(norm)
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=timezone.utc)
                limit = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
                if stamp.astimezone(timezone.utc) <= limit:
                    errs.add("expired")
            except Exception:
                errs.add("invalid_expires")
        canon = [v for v in fields.get("canonical", []) if v]
        enc = [v for v in fields.get("encryption", []) if v]
        for v in canon:
            name = urlsplit(v).scheme.lower()
            host = urlsplit(v).netloc
            if name != "https" or host == "":
                errs.add("invalid_canonical")
        for v in enc:
            name = urlsplit(v).scheme.lower()
            host = urlsplit(v).netloc
            if name != "https" or host == "":
                errs.add("invalid_encryption")
        errors = sorted(errs)
        return {"task_id": tid, "status": "valid", "compliant": not errors,
                "contacts": len(contact), "expires": exp_value,
                "canonical": canon[0] if canon else "",
                "encryption": enc[0] if enc else "",
                "pgp_signed": signed, "errors": errors}

    def fn_check_sedol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "sedol" not in d or d.get("sedol") is None:
            return u.need(tid, ["sedol"])
        raw = d.get("sedol")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_sedol_type")
        code = raw.strip().upper()
        ws = [1, 3, 1, 7, 3, 9, 1]
        digits = {"0": 0, "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9}
        for i in range(10, 36):
            digits[chr(65 + i - 10)] = i
        reason = "ok"
        expected = None
        if len(code) != 7:
            reason = "length"
        else:
            head = code[:6]
            if any(c in "AEIOU" for c in head):
                reason = "vowel"
            elif any(c not in digits for c in head):
                reason = "charset"
            elif code[6] not in "0123456789":
                reason = "charset"
            else:
                weighted = 0
                for i, c in enumerate(head):
                    weighted += digits[c] * ws[i]
                expected = (10 - weighted % 10) % 10
                if expected != digits[code[6]]:
                    reason = "check_digit"
        valid = reason == "ok"
        chk = digits[code[6]] if len(code) == 7 and code[6] in "0123456789" else -1
        return {"task_id": tid, "status": "valid", "is_valid": valid, "sedol": code,
                "reason": reason, "check_digit": chk,
                "expected": expected if expected is not None else -1}

    CHECK_FNS = {
        "std-rfc2231-param-continuation": fn_check_rfc2231,
        "std-robots-txt-rfc9309-eval": fn_check_robots,
        "std-sarif-v21-findings-extract": fn_check_sarif,
        "std-security-txt-rfc9116-lint": fn_check_security,
        "std-sedol-check-digit": fn_check_sedol,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Binary payload <-> Adobe Ascii85, RFC 1924 Base85 & ZeroMQ Z85": "std-base85-ascii85-z85",
  "32-bit BGP ASN converter between RFC 5396 asplain & asdot notation": "std-bgp-asn-format-convert",
  "BGP standard (RFC 1997) & Large Community (RFC 8092) parser": "std-bgp-community-parse",
  "CalVer (YYYY.0M.MICRO / YY.MM.DD) release tag parser & sequence check": "std-calver-format-validate",
  "PCI-DSS log/CSV scanner redacting Track-1/Track-2 & CVV tokens": "std-card-cvv-track-redact",
  "RFC 6797 Strict-Transport-Security parser & preload readiness lint": "std-http-hsts-header-parse",
  "RFC 8288 Web Linking Link header parser for rel & pagination URIs": "std-http-link-rfc8288-parse",
  "RFC 7578 multipart/form-data splitter preserving headers & bytes": "std-http-multipart-boundary-parse",
  "RFC 9457 application/problem+json validator & status-code audit": "std-http-problem-rfc9457",
  "RFC 9110 Range: bytes=... & Content-Range slice resolver": "std-http-range-header-resolve",
  "Apache Maven ComparableVersion qualifier & token comparator": "std-maven-version-order",
  "ISO 10383 4-char Market Identifier Code (MIC) format & type check": "std-mic-iso10383-lookup",
  "MQTT v5.0 topic filter wildcard (+ and #) subscription matcher": "std-mqtt-topic-filter-match",
  "MessagePack binary hex frame decoder preserving int/bin/ext types": "std-msgpack-wire-inspect",
  "NDJSON / JSON Lines stream validator with per-line byte offsets": "std-ndjson-jsonl-strict-lint",
  "MIME RFC 2231 filename*0* parameter continuation reassembler": "std-rfc2231-param-continuation",
  "RFC 9309 robots.txt longest-match Allow/Disallow URL evaluator": "std-robots-txt-rfc9309-eval",
  "OASIS SARIF 2.1.0 static-analysis JSON to normalized finding table": "std-sarif-v21-findings-extract",
  "RFC 9116 security.txt field validator & future Expires date check": "std-security-txt-rfc9116-lint",
  "7-char UK/Ireland SEDOL security ID validator & 1-3-1-7-3-9 check": "std-sedol-check-digit"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
