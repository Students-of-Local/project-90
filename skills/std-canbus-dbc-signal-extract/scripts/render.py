#!/usr/bin/env python3
"""Deterministic renderer for Suite 37 (offline DBC, register dumps, XSPF and RSS 2.0)."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
from typing import Any

TASKS = (
    "std-canbus-dbc-signal-extract",
    "std-modbus-register-map-extract",
    "std-xspf-playlist-xml-validate",
    "std-rss2-rfc822-date-fix",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "can_dbc": "std-canbus-dbc-signal-extract",
    "modbus_reg": "std-modbus-register-map-extract",
    "xspf_lint": "std-xspf-playlist-xml-validate",
    "rss2_fix": "std-rss2-rfc822-date-fix",
}

_BO_RE = re.compile(r"^BO_\s+([0-9]{1,10})\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([0-8])\s+([A-Za-z_][A-Za-z0-9_]*)$")
_SG_RE = re.compile(
    r"^SG_\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([0-9]{1,3})\|([0-9]{1,3})@([01])([+-])\s*"
    r"\(([+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?),([+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)\)\s*"
    r"\[([+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)\|([+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)\]\s*"
    r'"([^"]*)"(?:\s+.*)?$'
)
_HEX_RE = re.compile(r"^[0-9a-fA-F]+$")
_XML_NAME_RE = re.compile(r"^[A-Za-z_:][A-Za-z0-9._:-]*$")
_MODBUS_FC = frozenset({"03", "04"})
_MODBUS_DTYPES = frozenset({"uint16", "int16", "uint32", "int32", "float32"})
_MODBUS_ORDERS = frozenset({"ABCD", "CDAB", "BADC", "DCBA"})
_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
_WDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MON_NAMES = ("", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_TZ_OFFSETS = {
    "UTC": 0, "GMT": 0, "UT": 0, "Z": 0,
    "EST": -300, "EDT": -240, "CST": -360, "CDT": -300,
    "MST": -420, "MDT": -360, "PST": -480, "PDT": -420,
}


def _deny(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _sloads(text: str) -> Any:
    def _hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key {k!r}")
            out[k] = v
        return out

    return json.loads(text, parse_constant=_deny, object_pairs_hook=_hook)


def _int(v: Any) -> int | None:
    return None if isinstance(v, bool) or not isinstance(v, int) else v


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or abs(v) > 1e308:
        return None
    f = float(v)
    return f if math.isfinite(f) else None


def _err(tid: str, status: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": status, "task_id": tid}


# Shared strict pure-Python XML parser (returns element tree with text)
def _frame_id(value):
    return 0 <= value <= 0x7FF or 0x80000000 <= value <= 0x9FFFFFFF


def _location(path):
    if any(char in path for char in "?#:") or re.search(r"%(?![a-fA-F0-9]{2})", path):
        return None
    data = bytearray()
    i = 0
    while i < len(path):
        if path[i] == "%":
            value = int(path[i+1:i+3], 16)
            if value in (47, 92, 37):
                return None
            data.append(value)
            i += 3
        else:
            data.extend(path[i].encode("utf-8"))
            i += 1
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if any(ord(ch) < 32 or ch in ":?#" for ch in text):
        return None
    return _norm_rel(text)


def _unique_fields(node, keys):
    seen = set()
    for child in node["children"]:
        tag = child["tag"]
        if tag in keys:
            if tag in seen or child["children"]:
                return False
            seen.add(tag)
    return True


def _xml_char(cp: int) -> bool:
    return (cp in (9, 10, 13) or 32 <= cp <= 0xD7FF or
            0xE000 <= cp <= 0xFFFD or 0x10000 <= cp <= 0x10FFFF)


def _unescape_xml(text: str) -> str | None:
    out: list[str] = []
    i, n = 0, len(text)
    named = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}
    while i < n:
        ch = text[i]
        if ch == "&":
            semi = text.find(";", i + 1)
            if semi == -1:
                return None
            ent = text[i + 1 : semi]
            if ent.startswith("#") and not re.fullmatch(r"#(?:x[0-9a-fA-F]+|[0-9]+)", ent):
                return None
            if ent in named:
                out.append(named[ent])
            elif ent.startswith("#x") or ent.startswith("#X"):
                try:
                    cp = int(ent[2:], 16)
                    if not _xml_char(cp):
                        return None
                    out.append(chr(cp))
                except ValueError:
                    return None
            elif ent.startswith("#"):
                try:
                    cp = int(ent[1:], 10)
                    if not _xml_char(cp):
                        return None
                    out.append(chr(cp))
                except ValueError:
                    return None
            else:
                return None
            i = semi + 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_xml(src: str) -> dict[str, Any] | None:
    s = src.removeprefix("\ufeff")
    if any(not _xml_char(ord(ch)) for ch in s):
        return None
    if s.startswith("<?xml"):
        decl = re.match(r"""<\?xml[ \t\r\n]+version\s*=\s*(['"])1\.0\1(?:\s+encoding\s*=\s*(['"])[Uu][Tt][Ff]-8\2)?(?:\s+standalone\s*=\s*(['"])(?:yes|no)\3)?\s*\?>""", s)
        if not decl:
            return None
        s = s[decl.end():]
    i, n = 0, len(s)

    def _skip_ws_misc() -> bool:
        nonlocal i
        while i < n:
            while i < n and s[i] in " \t\r\n":
                i += 1
            if s.startswith("<!--", i):
                end = s.find("-->", i + 4)
                if end == -1 or "--" in s[i+4:end] or s[end-1] == "-":
                    return False
                i = end + 3
            else:
                break
        return True

    if not _skip_ws_misc():
        return None
    if i >= n or s[i] != "<" or s.startswith("</", i):
        return None

    stack: list[dict[str, Any]] = []
    root: dict[str, Any] | None = None

    while i < n:
        if not stack:
            if not _skip_ws_misc():
                return None
            if i >= n:
                break
            if root is not None:
                return None  # trailing content after root
        if s.startswith("<!--", i):
            end = s.find("-->", i + 4)
            if end == -1 or "--" in s[i+4:end] or s[end-1] == "-":
                return None
            i = end + 3
            continue
        if s.startswith("<![CDATA[", i):
            if not stack:
                return None
            end = s.find("]]>", i + 9)
            if end == -1:
                return None
            stack[-1]["text"] += s[i+9:end]
            i = end + 3
            continue
        if s.startswith("</", i):
            if not stack:
                return None
            i += 2
            st = i
            while i < n and s[i] not in " \t\r\n>":
                i += 1
            cname = s[st:i]
            while i < n and s[i] in " \t\r\n":
                i += 1
            if i >= n or s[i] != ">":
                return None
            i += 1
            node = stack.pop()
            if node["tag"] != cname:
                return None
            continue
        if s[i] == "<":
            i += 1
            st = i
            while i < n and s[i] not in " \t\r\n/>":
                i += 1
            tag = s[st:i]
            if not tag or not _XML_NAME_RE.match(tag):
                return None
            attrs: dict[str, str] = {}
            self_close = False
            while i < n:
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n:
                    return None
                if s.startswith("/>", i):
                    self_close = True
                    i += 2
                    break
                if s[i] == ">":
                    i += 1
                    break
                if s[i-1] not in " \t\r\n":
                    return None
                ast = i
                while i < n and s[i] not in " \t\r\n=/>":
                    i += 1
                aname = s[ast:i]
                if not aname or not _XML_NAME_RE.match(aname) or aname in attrs:
                    return None
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n or s[i] != "=":
                    return None
                i += 1
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n or s[i] not in ('"', "'"):
                    return None
                q = s[i]
                i += 1
                vst = i
                while i < n and s[i] != q:
                    if s[i] == "<":
                        return None
                    i += 1
                if i >= n:
                    return None
                val = _unescape_xml(s[vst:i])
                if val is None:
                    return None
                attrs[aname] = val
                i += 1
            elem: dict[str, Any] = {"tag": tag, "attrs": attrs, "children": [], "text": ""}
            if stack:
                stack[-1]["children"].append(elem)
            else:
                root = elem
            if not self_close:
                if len(stack) >= 128:
                    return None
                stack.append(elem)
            continue
        # Text content inside element
        if not stack:
            return None
        nxt = s.find("<", i)
        txt = s[i:] if nxt == -1 else s[i:nxt]
        if "]]>" in txt or _unescape_xml(txt) is None:
            return None
        stack[-1]["text"] += _unescape_xml(txt)
        i = n if nxt == -1 else nxt

    if stack or root is None:
        return None
    return root


def _extract_can_bits(data: bytes, start_bit: int, length: int, byte_order: int, signed: bool) -> int | None:
    total_bits = len(data) * 8
    if length < 1 or length > 64 or start_bit < 0 or start_bit >= total_bits:
        return None
    if byte_order == 1:  # Intel little-endian
        if start_bit + length > total_bits:
            return None
        raw = 0
        for k in range(length):
            b = start_bit + k
            bit = (data[b // 8] >> (b % 8)) & 1
            raw |= bit << k
    else:  # Motorola big-endian sawtooth
        b = start_bit
        raw = 0
        for _ in range(length):
            if b < 0 or b >= total_bits:
                return None
            bit = (data[b // 8] >> (b % 8)) & 1
            raw = (raw << 1) | bit
            b = (b - 1) if (b % 8 > 0) else (b + 15)
    if signed and (raw & (1 << (length - 1))):
        raw -= 1 << length
    return raw


def _t_can_dbc(raw: str) -> dict[str, Any]:
    tid = "std-canbus-dbc-signal-extract"
    sp = _sloads(raw).get("can_dbc")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    dbc = sp.get("dbc_text")
    frame = sp.get("frame")
    if dbc is None or (isinstance(dbc, str) and not dbc.strip()) or frame is None or frame == {}:
        return _err(tid, "needs_more_data", "EMPTY_DBC_OR_FRAME")
    if not isinstance(dbc, str) or not isinstance(frame, dict):
        return _err(tid, "invalid", "BAD_DBC_SPEC")
    can_id = _int(frame.get("can_id"))
    data_hex = frame.get("data_hex")
    if can_id is None or not _frame_id(can_id) or not isinstance(data_hex, str) or len(data_hex) % 2 != 0 or not _HEX_RE.fullmatch(data_hex):
        return _err(tid, "invalid", "BAD_CAN_FRAME")
    data = bytes(int(data_hex[i : i + 2], 16) for i in range(0, len(data_hex), 2))
    if len(data) > 8:
        return _err(tid, "invalid", "BAD_CAN_FRAME")

    messages: dict[int, dict[str, Any]] = {}
    cur_msg: dict[str, Any] | None = None
    for raw_ln in dbc.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        if ln.startswith("BO_ "):
            m = _BO_RE.match(ln)
            if not m:
                return _err(tid, "invalid", "BAD_DBC_SYNTAX")
            mid = int(m.group(1))
            if not _frame_id(mid):
                return _err(tid, "invalid", "BAD_DBC_SYNTAX")
            if mid in messages:
                return _err(tid, "invalid", "DUPLICATE_CAN_ID")
            cur_msg = {"name": m.group(2), "dlc": int(m.group(3)), "signals": []}
            messages[mid] = cur_msg
        elif ln.startswith("SG_ "):
            if cur_msg is None:
                return _err(tid, "invalid", "BAD_DBC_SYNTAX")
            m = _SG_RE.match(ln)
            if not m:
                return _err(tid, "invalid", "BAD_DBC_SYNTAX")
            sc, off = float(m.group(6)), float(m.group(7))
            mn, mx = float(m.group(8)), float(m.group(9))
            if any(not math.isfinite(x) for x in (sc, off, mn, mx)):
                return _err(tid, "invalid", "BAD_DBC_SYNTAX")
            if sc == 0 or mn > mx or any(x["name"] == m.group(1) for x in cur_msg["signals"]):
                return _err(tid, "invalid", "BAD_DBC_SYNTAX")
            cur_msg["signals"].append(
                {
                    "name": m.group(1),
                    "start": int(m.group(2)),
                    "length": int(m.group(3)),
                    "order": int(m.group(4)),
                    "signed": m.group(5) == "-",
                    "scale": sc,
                    "offset": off,
                    "min": mn,
                    "max": mx,
                    "unit": m.group(10),
                }
            )
        else:
            return _err(tid, "invalid", "BAD_DBC_SYNTAX")

    if can_id not in messages:
        return _err(tid, "invalid", "UNKNOWN_CAN_ID")
    msg = messages[can_id]
    if len(data) != msg["dlc"]:
        return _err(tid, "invalid", "DLC_MISMATCH")

    decoded: dict[str, dict[str, Any]] = {}
    if not msg["signals"]:
        return _err(tid, "invalid", "BAD_DBC_SYNTAX")
    for sig in msg["signals"]:
        rv = _extract_can_bits(data, sig["start"], sig["length"], sig["order"], sig["signed"])
        if rv is None:
            return _err(tid, "invalid", "SIGNAL_OUT_OF_BOUNDS")
        physical_value = rv * sig["scale"] + sig["offset"]
        if not math.isfinite(physical_value):
            return _err(tid, "invalid", "BAD_DBC_SYNTAX")
        phys = round(physical_value, 6)
        in_rng = True
        if not (sig["min"] == 0.0 and sig["max"] == 0.0):
            in_rng = sig["min"] <= physical_value <= sig["max"]
        decoded[sig["name"]] = {
            "in_range": in_rng,
            "physical": phys,
            "raw": rv,
            "unit": sig["unit"],
        }

    return {
        "can_id": can_id,
        "dlc": msg["dlc"],
        "message_name": msg["name"],
        "signals": dict(sorted(decoded.items())),
        "status": "valid",
        "task_id": tid,
    }


# 2. std-modbus-register-map-extract
def _decode_f32_be(b: bytes) -> float | None:
    u = int.from_bytes(b, "big")
    sign = -1.0 if (u >> 31) else 1.0
    exp = (u >> 23) & 0xFF
    frac = u & 0x7FFFFF
    if exp == 0xFF:
        return None
    if exp == 0:
        val = sign * math.ldexp(frac, -149)
        return 0.0 if val == 0.0 else val
    return sign * math.ldexp(0x800000 | frac, exp - 150)


def _reorder4(b: bytes, order: str) -> bytes:
    a, bb, c, d = b[0], b[1], b[2], b[3]
    if order == "ABCD":
        return bytes((a, bb, c, d))
    if order == "CDAB":
        return bytes((c, d, a, bb))
    if order == "BADC":
        return bytes((bb, a, d, c))
    return bytes((d, c, bb, a))


def _t_modbus_reg(raw: str) -> dict[str, Any]:
    tid = "std-modbus-register-map-extract"
    sp = _sloads(raw).get("modbus_reg")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    base_addr = _int(sp.get("base_address"))
    fc = sp.get("function_code")
    regs_hex = sp.get("registers_hex")
    entries = sp.get("map")
    if base_addr is None or fc is None or regs_hex is None or entries is None or entries == []:
        if any(sp.get(k) is None for k in ("base_address", "function_code", "registers_hex", "map")) or entries == []:
            return _err(tid, "needs_more_data", "EMPTY_MODBUS")
        return _err(tid, "invalid", "BAD_MODBUS_SPEC")
    if base_addr < 0 or not isinstance(fc, str) or fc not in _MODBUS_FC:
        return _err(tid, "invalid", "BAD_MODBUS_SPEC")
    if not isinstance(regs_hex, str) or not regs_hex or len(regs_hex) % 4 != 0 or not _HEX_RE.fullmatch(regs_hex):
        return _err(tid, "invalid", "BAD_MODBUS_HEX")
    if not isinstance(entries, list):
        return _err(tid, "invalid", "BAD_MODBUS_SPEC")

    if base_addr + len(regs_hex) // 4 > 65536:
        return _err(tid, "invalid", "ADDRESS_OUT_OF_RANGE")
    buf = bytes(int(regs_hex[i : i + 2], 16) for i in range(0, len(regs_hex), 2))
    n_regs = len(buf) // 2
    decoded: dict[str, dict[str, Any]] = {}
    for ent in entries:
        if not isinstance(ent, dict):
            return _err(tid, "invalid", "BAD_MODBUS_SPEC")
        nm, addr, dt = ent.get("name"), _int(ent.get("address")), ent.get("dtype")
        order = ent.get("word_order", "ABCD")
        sc = _num(ent.get("scale", 1.0))
        unit = ent.get("unit", "")
        if not isinstance(nm, str) or not nm or nm in decoded or addr is None or not isinstance(dt, str) or dt not in _MODBUS_DTYPES:
            return _err(tid, "invalid", "BAD_MODBUS_SPEC")
        if not isinstance(order, str) or order not in _MODBUS_ORDERS or sc is None or not isinstance(unit, str):
            return _err(tid, "invalid", "BAD_MODBUS_SPEC")
        width = 1 if dt in ("uint16", "int16") else 2
        if width == 1 and order != "ABCD":
            return _err(tid, "invalid", "BAD_MODBUS_SPEC")
        off = addr - base_addr
        if off < 0 or off + width > n_regs:
            return _err(tid, "invalid", "ADDRESS_OUT_OF_RANGE")
        chunk = buf[off * 2 : (off + width) * 2]
        if dt == "uint16":
            val: int | float = int.from_bytes(chunk, "big", signed=False)
        elif dt == "int16":
            val = int.from_bytes(chunk, "big", signed=True)
        elif dt == "uint32":
            val = int.from_bytes(_reorder4(chunk, order), "big", signed=False)
        elif dt == "int32":
            val = int.from_bytes(_reorder4(chunk, order), "big", signed=True)
        else:
            fv = _decode_f32_be(_reorder4(chunk, order))
            if fv is None:
                return _err(tid, "invalid", "BAD_FLOAT32")
            val = round(fv, 6)
        product = (fv if dt == "float32" else val) * sc
        if not math.isfinite(product):
            return _err(tid, "invalid", "BAD_MODBUS_SPEC")
        scaled = round(product, 6)
        decoded[nm] = {"address": addr, "dtype": dt, "raw": val, "scaled": scaled, "unit": unit}

    return {
        "base_address": base_addr,
        "function_code": fc,
        "register_count": n_regs,
        "status": "valid",
        "task_id": tid,
        "values": dict(sorted(decoded.items())),
    }


# 4. std-xspf-playlist-xml-validate
def _norm_rel(p: str) -> str | None:
    if not p or p.startswith(("/", "\\")) or "\x00" in p or "\\" in p:
        return None
    parts: list[str] = []
    for seg in p.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            return None
        parts.append(seg)
    return "/".join(parts) if parts else None


def _t_xspf_lint(raw: str) -> dict[str, Any]:
    tid = "std-xspf-playlist-xml-validate"
    sp = _sloads(raw).get("xspf_lint")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    xt = sp.get("xml_text")
    media = sp.get("media_files")
    if xt is None or (isinstance(xt, str) and not xt.strip()):
        return _err(tid, "needs_more_data", "EMPTY_XSPF")
    if not isinstance(xt, str):
        return _err(tid, "invalid", "BAD_XSPF")
    media_set: set[str] | None = None
    if media is not None:
        if not isinstance(media, list) or not all(isinstance(x, str) for x in media):
            return _err(tid, "invalid", "BAD_XSPF_SPEC")
        media_set = set()
        for m in media:
            nm = _norm_rel(m)
            if nm is None:
                return _err(tid, "invalid", "BAD_XSPF_SPEC")
            media_set.add(nm)

    root = _parse_xml(xt)
    if root is None:
        return _err(tid, "invalid", "BAD_XML")
    if root["tag"] != "playlist":
        return _err(tid, "invalid", "BAD_XSPF_ROOT")

    issues: list[str] = []
    if root["attrs"].get("version") != "1":
        issues.append("BAD_VERSION")
    if root["attrs"].get("xmlns") != "http://xspf.org/ns/0/":
        issues.append("BAD_XMLNS")

    tlists = [c for c in root["children"] if c["tag"] == "trackList"]
    if len(tlists) != 1:
        return _err(tid, "invalid", "MISSING_TRACKLIST")

    tracks: list[dict[str, Any]] = []
    total_ms = 0
    for idx, ch in enumerate(tlists[0]["children"]):
        if ch["tag"] != "track":
            return _err(tid, "invalid", "BAD_XSPF_TRACK")
        loc_els = [x for x in ch["children"] if x["tag"] == "location"]
        dur_els = [x for x in ch["children"] if x["tag"] == "duration"]
        tit_els = [x for x in ch["children"] if x["tag"] == "title"]
        if not _unique_fields(ch, {"title", "location", "duration"}):
            return _err(tid, "invalid", "BAD_XSPF_TRACK")
        loc = loc_els[0]["text"].strip() if loc_els else ""
        if not loc:
            issues.append(f"MISSING_LOCATION:{idx}")
            continue
        dur: int | None = None
        if dur_els:
            dtxt = dur_els[0]["text"].strip()
            if not re.fullmatch(r"[0-9]{1,18}", dtxt):
                issues.append(f"BAD_DURATION:{idx}")
            else:
                dur = int(dtxt)
                total_ms += dur
        is_uri = bool(re.fullmatch(r"https?://[^/\s?#]+(?:[/?#][^\s]*)?", loc, re.I))
        resolved: str | None = loc
        if not is_uri:
            norm = _location(loc)
            if norm is None:
                issues.append(f"UNSAFE_PATH:{idx}")
                resolved = None
            else:
                resolved = norm
                if media_set is not None and norm not in media_set:
                    issues.append(f"MISSING_MEDIA:{norm}")
        tracks.append(
            {
                "duration_ms": dur,
                "location": resolved,
                "title": tit_els[0]["text"].strip() if tit_els else None,
            }
        )

    issues.sort()
    return {
        "compliant": len(issues) == 0,
        "issues": issues,
        "status": "valid",
        "task_id": tid,
        "total_duration_ms": total_ms,
        "track_count": len(tracks),
        "tracks": tracks,
    }


# 5. std-rss2-rfc822-date-fix
_RFC822_RE = re.compile(
    r"^(?:(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s*,\s*)?([0-9]{1,2})\s+([A-Za-z]{3})\s+([0-9]{2}|[0-9]{4})\s+"
    r"([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?\s+([+-][0-9]{4}|[A-Za-z]{1,4})$",
    re.I,
)


def _parse_rfc822_fix(text: str) -> tuple[str, str] | None:
    m = _RFC822_RE.match(text.strip())
    if not m:
        return None
    day = int(m.group(2))
    mon = _MONTHS.get(m.group(3).lower())
    if mon is None:
        return None
    yr_s = m.group(4)
    yr = int(yr_s)
    if len(yr_s) == 2:
        yr = (2000 + yr) if yr < 50 else (1900 + yr)
    hh, mm, ss = int(m.group(5)), int(m.group(6)), int(m.group(7) or "0")
    tz_s = m.group(8).upper()
    if tz_s[0] in ("+", "-"):
        sg = 1 if tz_s[0] == "+" else -1
        oh, om = int(tz_s[1:3]), int(tz_s[3:5])
        if oh > 23 or om > 59:
            return None
        off_min = sg * (oh * 60 + om)
    elif tz_s in _TZ_OFFSETS:
        off_min = _TZ_OFFSETS[tz_s]
    else:
        return None
    try:
        dt = datetime(yr, mon, day, hh, mm, ss, tzinfo=timezone(timedelta(minutes=off_min)))
        utc = dt.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None
    wd = _WDAYS[utc.weekday()]
    mn = _MON_NAMES[utc.month]
    rfc2822 = f"{wd}, {utc.day:02d} {mn} {utc.year:04d} {utc.hour:02d}:{utc.minute:02d}:{utc.second:02d} +0000"
    rfc3339 = utc.isoformat(timespec="seconds").replace("+00:00", "Z")
    return rfc2822, rfc3339


def _t_rss2_fix(raw: str) -> dict[str, Any]:
    tid = "std-rss2-rfc822-date-fix"
    sp = _sloads(raw).get("rss2_fix")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    xt = sp.get("xml_text")
    if xt is None or (isinstance(xt, str) and not xt.strip()):
        return _err(tid, "needs_more_data", "EMPTY_RSS")
    if not isinstance(xt, str):
        return _err(tid, "invalid", "BAD_RSS")

    root = _parse_xml(xt)
    if root is None or root["tag"] != "rss" or root["attrs"].get("version") != "2.0":
        return _err(tid, "invalid", "BAD_RSS")
    chans = [c for c in root["children"] if c["tag"] == "channel"]
    if len(chans) != 1:
        return _err(tid, "invalid", "BAD_RSS")
    item_els = [c for c in chans[0]["children"] if c["tag"] == "item"]
    if not item_els:
        return _err(tid, "needs_more_data", "EMPTY_ITEMS")

    items: list[dict[str, Any]] = []
    total_enc_bytes = 0
    for it in item_els:
        if not _unique_fields(it, {"title", "pubDate", "enclosure"}):
            return _err(tid, "invalid", "BAD_RSS")
        t_el = next((c for c in it["children"] if c["tag"] == "title"), None)
        p_el = next((c for c in it["children"] if c["tag"] == "pubDate"), None)
        e_el = next((c for c in it["children"] if c["tag"] == "enclosure"), None)
        if p_el is None:
            return _err(tid, "invalid", "MISSING_PUBDATE")
        parsed_dt = _parse_rfc822_fix(p_el["text"])
        if parsed_dt is None:
            return _err(tid, "invalid", "BAD_PUBDATE")
        enc_out: dict[str, Any] | None = None
        if e_el is not None:
            eu, el, et = e_el["attrs"].get("url"), e_el["attrs"].get("length"), e_el["attrs"].get("type")
            if not eu or not eu.strip() or not et or not et.strip() or el is None or not re.fullmatch(r"[0-9]{1,18}", el.strip()):
                return _err(tid, "invalid", "BAD_ENCLOSURE")
            eb = int(el.strip())
            total_enc_bytes += eb
            enc_out = {"length": eb, "type": et, "url": eu}
        items.append(
            {
                "enclosure": enc_out,
                "pub_date_rfc2822": parsed_dt[0],
                "pub_date_utc": parsed_dt[1],
                "title": t_el["text"].strip() if t_el else "",
            }
        )

    return {
        "item_count": len(items),
        "items": items,
        "status": "valid",
        "task_id": tid,
        "total_enclosure_bytes": total_enc_bytes,
    }


HANDLERS = {
    "std-canbus-dbc-signal-extract": _t_can_dbc,
    "std-modbus-register-map-extract": _t_modbus_reg,
    "std-xspf-playlist-xml-validate": _t_xspf_lint,
    "std-rss2-rfc822-date-fix": _t_rss2_fix,
}


def compute_for_input(tid: str, raw: str) -> dict[str, Any]:
    if not isinstance(tid, str) or tid not in HANDLERS:
        raise ValueError("unknown task")
    return HANDLERS[tid](raw)


def render(model_output: str) -> str:
    try:
        req = _sloads(model_output)
    except Exception as exc:
        raise ValueError("invalid request JSON") from exc
    if not isinstance(req, dict) or set(req.keys()) != {"task_id", "input"}:
        raise ValueError("request must have exact keys task_id and input")
    tid = req["task_id"]
    payload = req["input"]
    if not isinstance(tid, str) or tid not in TASK_SET:
        raise ValueError("unknown task_id")
    if not isinstance(payload, dict) or len(payload) != 1:
        raise ValueError("input must be a single-key JSON object")
    only_key = next(iter(payload.keys()))
    if KEY_TO_TASK.get(only_key) != tid:
        raise ValueError("task_id does not match input top-level key")
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    out = compute_for_input(tid, raw)
    return json.dumps(out, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    text = Path(args.input).read_text(encoding="utf-8")
    try:
        print(render(text))
    except ValueError as exc:
        print(f"FIX: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
