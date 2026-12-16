#!/usr/bin/env python3
"""Independent checker for Suite 37 (offline DBC, register dumps, XSPF and RSS 2.0)."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
from typing import Any

KEY_MAP = {
    "can_dbc": "std-canbus-dbc-signal-extract",
    "modbus_reg": "std-modbus-register-map-extract",
    "xspf_lint": "std-xspf-playlist-xml-validate",
    "rss2_fix": "std-rss2-rfc822-date-fix",
}

BOP = re.compile(r"^BO_\s+([0-9]{1,10})\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([0-8])\s+([A-Za-z_][A-Za-z0-9_]*)$")
SGP = re.compile(
    r"^SG_\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([0-9]{1,3})\|([0-9]{1,3})@([01])([+-])\s*"
    r"\(([+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?),([+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)\)\s*"
    r"\[([+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)\|([+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)\]\s*"
    r'"([^"]*)"(?:\s+.*)?$'
)
HXP = re.compile(r"^[0-9a-fA-F]+$")
XNP = re.compile(r"^[A-Za-z_:][A-Za-z0-9._:-]*$")
MFC = frozenset({"03", "04"})
MDT = frozenset({"uint16", "int16", "uint32", "int32", "float32"})
MOR = frozenset({"ABCD", "CDAB", "BADC", "DCBA"})
MONS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
WD = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MN = ("", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
TZO = {"UTC": 0, "GMT": 0, "UT": 0, "Z": 0, "EST": -300, "EDT": -240, "CST": -360, "CDT": -300, "MST": -420, "MDT": -360, "PST": -480, "PDT": -420}
R822 = re.compile(r"^(?:(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s*,\s*)?([0-9]{1,2})\s+([A-Za-z]{3})\s+([0-9]{2}|[0-9]{4})\s+([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?\s+([+-][0-9]{4}|[A-Za-z]{1,4})$", re.I)


def _dc(tok: str) -> Any:
    raise ValueError(f"bad {tok!r}")


def _jl(s: str) -> Any:
    def nd(ps: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in ps:
            if k in d:
                raise ValueError("dup")
            d[k] = v
        return d

    return json.loads(s, parse_constant=_dc, object_pairs_hook=nd)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return len(a) == len(b) and set(a) == set(b) and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _i(v: Any) -> int | None:
    return None if isinstance(v, bool) or not isinstance(v, int) else v


def _f(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or abs(v) > 1e308:
        return None
    x = float(v)
    return x if math.isfinite(x) else None


def _fl(tid: str, st: str, cd: str) -> dict[str, Any]:
    return {"error": cd, "status": st, "task_id": tid}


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
    return _nr(text)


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


def _unx(s: str) -> str | None:
    out, i, n = [], 0, len(s)
    mp = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}
    while i < n:
        if s[i] == "&":
            j = s.find(";", i + 1)
            if j == -1:
                return None
            e = s[i + 1 : j]
            if e.startswith("#") and not re.fullmatch(r"#(?:x[0-9a-fA-F]+|[0-9]+)", e):
                return None
            if e in mp:
                out.append(mp[e])
            elif e.startswith(("#x", "#X")):
                try:
                    c = int(e[2:], 16)
                    if not _xml_char(c):
                        return None
                    out.append(chr(c))
                except ValueError:
                    return None
            elif e.startswith("#"):
                try:
                    c = int(e[1:], 10)
                    if not _xml_char(c):
                        return None
                    out.append(chr(c))
                except ValueError:
                    return None
            else:
                return None
            i = j + 1
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _xp(src: str) -> dict[str, Any] | None:
    s = src.removeprefix("\ufeff")
    if any(not _xml_char(ord(ch)) for ch in s):
        return None
    if s.startswith("<?xml"):
        decl = re.match(r"""<\?xml[ \t\r\n]+version\s*=\s*(['"])1\.0\1(?:\s+encoding\s*=\s*(['"])[Uu][Tt][Ff]-8\2)?(?:\s+standalone\s*=\s*(['"])(?:yes|no)\3)?\s*\?>""", s)
        if not decl:
            return None
        s = s[decl.end():]
    i, n = 0, len(s)

    def skip_m() -> bool:
        nonlocal i
        while i < n:
            while i < n and s[i] in " \t\r\n":
                i += 1
            if s.startswith("<!--", i):
                e = s.find("-->", i + 4)
                if e == -1 or "--" in s[i+4:e] or s[e-1] == "-":
                    return False
                i = e + 3
            else:
                break
        return True

    if not skip_m() or i >= n or s[i] != "<" or s.startswith("</", i):
        return None
    st: list[dict[str, Any]] = []
    rt: dict[str, Any] | None = None
    while i < n:
        if not st:
            if not skip_m():
                return None
            if i >= n:
                break
            if rt is not None:
                return None
        if s.startswith("<!--", i):
            e = s.find("-->", i + 4)
            if e == -1 or "--" in s[i+4:e] or s[e-1] == "-":
                return None
            i = e + 3
            continue
        if s.startswith("<![CDATA[", i):
            if not st:
                return None
            e = s.find("]]>", i + 9)
            if e == -1:
                return None
            st[-1]["text"] += s[i+9:e]
            i = e + 3
            continue
        if s.startswith("</", i):
            if not st:
                return None
            i += 2
            a = i
            while i < n and s[i] not in " \t\r\n>":
                i += 1
            cn = s[a:i]
            while i < n and s[i] in " \t\r\n":
                i += 1
            if i >= n or s[i] != ">":
                return None
            i += 1
            if st.pop()["tag"] != cn:
                return None
            continue
        if s[i] == "<":
            i += 1
            a = i
            while i < n and s[i] not in " \t\r\n/>":
                i += 1
            tg = s[a:i]
            if not tg or not XNP.match(tg):
                return None
            at: dict[str, str] = {}
            sc = False
            while i < n:
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n:
                    return None
                if s.startswith("/>", i):
                    sc = True
                    i += 2
                    break
                if s[i] == ">":
                    i += 1
                    break
                if s[i-1] not in " \t\r\n":
                    return None
                aa = i
                while i < n and s[i] not in " \t\r\n=/>":
                    i += 1
                an = s[aa:i]
                if not an or not XNP.match(an) or an in at:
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
                va = i
                while i < n and s[i] != q:
                    if s[i] == "<":
                        return None
                    i += 1
                if i >= n:
                    return None
                uv = _unx(s[va:i])
                if uv is None:
                    return None
                at[an] = uv
                i += 1
            nd: dict[str, Any] = {"tag": tg, "attrs": at, "children": [], "text": ""}
            if st:
                st[-1]["children"].append(nd)
            else:
                rt = nd
            if not sc:
                if len(st) >= 128:
                    return None
                st.append(nd)
            continue
        if not st:
            return None
        nx = s.find("<", i)
        text = s[i:] if nx == -1 else s[i:nx]
        if "]]>" in text or _unx(text) is None:
            return None
        st[-1]["text"] += _unx(text)
        i = n if nx == -1 else nx
    return rt if not st and rt is not None else None


def _bits(data: bytes, sb: int, ln: int, bo: int, sg: bool) -> int | None:
    tb = len(data) * 8
    if ln < 1 or ln > 64 or sb < 0 or sb >= tb:
        return None
    if bo == 1:
        if sb + ln > tb:
            return None
        r = 0
        for k in range(ln):
            b = sb + k
            r |= ((data[b // 8] >> (b % 8)) & 1) << k
    else:
        b, r = sb, 0
        for _ in range(ln):
            if b < 0 or b >= tb:
                return None
            r = (r << 1) | ((data[b // 8] >> (b % 8)) & 1)
            b = (b - 1) if (b % 8 > 0) else (b + 15)
    if sg and (r & (1 << (ln - 1))):
        r -= 1 << ln
    return r


def _f32(b: bytes) -> float | None:
    u = int.from_bytes(b, "big")
    sg = -1.0 if (u >> 31) else 1.0
    ex = (u >> 23) & 0xFF
    fr = u & 0x7FFFFF
    if ex == 0xFF:
        return None
    if ex == 0:
        v = sg * math.ldexp(fr, -149)
        return 0.0 if v == 0.0 else v
    return sg * math.ldexp(0x800000 | fr, ex - 150)


def _ro4(b: bytes, od: str) -> bytes:
    a, bb, c, d = b[0], b[1], b[2], b[3]
    return bytes((a, bb, c, d) if od == "ABCD" else (c, d, a, bb) if od == "CDAB" else (bb, a, d, c) if od == "BADC" else (d, c, bb, a))


def _nr(p: str) -> str | None:
    if not p or p.startswith(("/", "\\")) or "\x00" in p or "\\" in p:
        return None
    ps = []
    for s in p.split("/"):
        if s in ("", "."):
            continue
        if s == "..":
            return None
        ps.append(s)
    return "/".join(ps) if ps else None


def _eval(tid: str, raw: str) -> dict[str, Any]:
    obj = _jl(raw)

    if tid == "std-canbus-dbc-signal-extract":
        sp = obj.get("can_dbc")
        if sp is None or sp == {}:
            return _fl(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fl(tid, "invalid", "BAD_SPEC")
        db, fr = sp.get("dbc_text"), sp.get("frame")
        if db is None or (isinstance(db, str) and not db.strip()) or fr is None or fr == {}:
            return _fl(tid, "needs_more_data", "EMPTY_DBC_OR_FRAME")
        if not isinstance(db, str) or not isinstance(fr, dict):
            return _fl(tid, "invalid", "BAD_DBC_SPEC")
        cid, dh = _i(fr.get("can_id")), fr.get("data_hex")
        if cid is None or not _frame_id(cid) or not isinstance(dh, str) or len(dh) % 2 != 0 or not HXP.fullmatch(dh):
            return _fl(tid, "invalid", "BAD_CAN_FRAME")
        dat = bytes(int(dh[i : i + 2], 16) for i in range(0, len(dh), 2))
        if len(dat) > 8:
            return _fl(tid, "invalid", "BAD_CAN_FRAME")
        ms: dict[int, dict[str, Any]] = {}
        cm = None
        for rl in db.splitlines():
            ln = rl.strip()
            if not ln:
                continue
            if ln.startswith("BO_ "):
                m = BOP.match(ln)
                if not m:
                    return _fl(tid, "invalid", "BAD_DBC_SYNTAX")
                mi = int(m.group(1))
                if not _frame_id(mi):
                    return _fl(tid, "invalid", "BAD_DBC_SYNTAX")
                if mi in ms:
                    return _fl(tid, "invalid", "DUPLICATE_CAN_ID")
                cm = {"name": m.group(2), "dlc": int(m.group(3)), "signals": []}
                ms[mi] = cm
            elif ln.startswith("SG_ "):
                if cm is None:
                    return _fl(tid, "invalid", "BAD_DBC_SYNTAX")
                m = SGP.match(ln)
                if not m:
                    return _fl(tid, "invalid", "BAD_DBC_SYNTAX")
                sc, of, mn, mx = float(m.group(6)), float(m.group(7)), float(m.group(8)), float(m.group(9))
                if any(not math.isfinite(x) for x in (sc, of, mn, mx)):
                    return _fl(tid, "invalid", "BAD_DBC_SYNTAX")
                if sc == 0 or mn > mx or any(x["name"] == m.group(1) for x in cm["signals"]):
                    return _fl(tid, "invalid", "BAD_DBC_SYNTAX")
                cm["signals"].append({"name": m.group(1), "start": int(m.group(2)), "length": int(m.group(3)), "order": int(m.group(4)), "signed": m.group(5) == "-", "scale": sc, "offset": of, "min": mn, "max": mx, "unit": m.group(10)})
            else:
                return _fl(tid, "invalid", "BAD_DBC_SYNTAX")
        if cid not in ms:
            return _fl(tid, "invalid", "UNKNOWN_CAN_ID")
        mg = ms[cid]
        if len(dat) != mg["dlc"]:
            return _fl(tid, "invalid", "DLC_MISMATCH")
        dec = {}
        if not mg["signals"]:
            return _fl(tid, "invalid", "BAD_DBC_SYNTAX")
        for sg in mg["signals"]:
            rv = _bits(dat, sg["start"], sg["length"], sg["order"], sg["signed"])
            if rv is None:
                return _fl(tid, "invalid", "SIGNAL_OUT_OF_BOUNDS")
            physical_value = rv * sg["scale"] + sg["offset"]
            if not math.isfinite(physical_value):
                return _fl(tid, "invalid", "BAD_DBC_SYNTAX")
            ph = round(physical_value, 6)
            ir = True if (sg["min"] == 0.0 and sg["max"] == 0.0) else (sg["min"] <= physical_value <= sg["max"])
            dec[sg["name"]] = {"in_range": ir, "physical": ph, "raw": rv, "unit": sg["unit"]}
        return {"can_id": cid, "dlc": mg["dlc"], "message_name": mg["name"], "signals": dict(sorted(dec.items())), "status": "valid", "task_id": tid}

    if tid == "std-modbus-register-map-extract":
        sp = obj.get("modbus_reg")
        if sp is None or sp == {}:
            return _fl(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fl(tid, "invalid", "BAD_SPEC")
        ba, fc, rh, es = _i(sp.get("base_address")), sp.get("function_code"), sp.get("registers_hex"), sp.get("map")
        if any(sp.get(k) is None for k in ("base_address", "function_code", "registers_hex", "map")) or es == []:
            return _fl(tid, "needs_more_data", "EMPTY_MODBUS")
        if ba is None or ba < 0 or not isinstance(fc, str) or fc not in MFC or not isinstance(es, list):
            return _fl(tid, "invalid", "BAD_MODBUS_SPEC")
        if not isinstance(rh, str) or not rh or len(rh) % 4 != 0 or not HXP.fullmatch(rh):
            return _fl(tid, "invalid", "BAD_MODBUS_HEX")
        if ba + len(rh) // 4 > 65536:
            return _fl(tid, "invalid", "ADDRESS_OUT_OF_RANGE")
        bf = bytes(int(rh[i : i + 2], 16) for i in range(0, len(rh), 2))
        nr = len(bf) // 2
        vs = {}
        for e in es:
            if not isinstance(e, dict):
                return _fl(tid, "invalid", "BAD_MODBUS_SPEC")
            nm, ad, dt, od, sc, un = e.get("name"), _i(e.get("address")), e.get("dtype"), e.get("word_order", "ABCD"), _f(e.get("scale", 1.0)), e.get("unit", "")
            if not isinstance(nm, str) or not nm or nm in vs or ad is None or not isinstance(dt, str) or dt not in MDT or not isinstance(od, str) or od not in MOR or sc is None or not isinstance(un, str):
                return _fl(tid, "invalid", "BAD_MODBUS_SPEC")
            wd = 1 if dt in ("uint16", "int16") else 2
            if wd == 1 and od != "ABCD":
                return _fl(tid, "invalid", "BAD_MODBUS_SPEC")
            of = ad - ba
            if of < 0 or of + wd > nr:
                return _fl(tid, "invalid", "ADDRESS_OUT_OF_RANGE")
            ck = bf[of * 2 : (of + wd) * 2]
            if dt == "uint16":
                v: int | float = int.from_bytes(ck, "big", signed=False)
            elif dt == "int16":
                v = int.from_bytes(ck, "big", signed=True)
            elif dt == "uint32":
                v = int.from_bytes(_ro4(ck, od), "big", signed=False)
            elif dt == "int32":
                v = int.from_bytes(_ro4(ck, od), "big", signed=True)
            else:
                fv = _f32(_ro4(ck, od))
                if fv is None:
                    return _fl(tid, "invalid", "BAD_FLOAT32")
                v = round(fv, 6)
            product = (fv if dt == "float32" else v) * sc
            if not math.isfinite(product):
                return _fl(tid, "invalid", "BAD_MODBUS_SPEC")
            vs[nm] = {"address": ad, "dtype": dt, "raw": v, "scaled": round(product, 6), "unit": un}
        return {"base_address": ba, "function_code": fc, "register_count": nr, "status": "valid", "task_id": tid, "values": dict(sorted(vs.items()))}

    if tid == "std-xspf-playlist-xml-validate":
        sp = obj.get("xspf_lint")
        if sp is None or sp == {}:
            return _fl(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fl(tid, "invalid", "BAD_SPEC")
        xt, md = sp.get("xml_text"), sp.get("media_files")
        if xt is None or (isinstance(xt, str) and not xt.strip()):
            return _fl(tid, "needs_more_data", "EMPTY_XSPF")
        if not isinstance(xt, str):
            return _fl(tid, "invalid", "BAD_XSPF")
        ms = None
        if md is not None:
            if not isinstance(md, list) or not all(isinstance(x, str) for x in md):
                return _fl(tid, "invalid", "BAD_XSPF_SPEC")
            ms = set()
            for x in md:
                nx = _nr(x)
                if nx is None:
                    return _fl(tid, "invalid", "BAD_XSPF_SPEC")
                ms.add(nx)
        rt = _xp(xt)
        if rt is None:
            return _fl(tid, "invalid", "BAD_XML")
        if rt["tag"] != "playlist":
            return _fl(tid, "invalid", "BAD_XSPF_ROOT")
        iss = []
        if rt["attrs"].get("version") != "1":
            iss.append("BAD_VERSION")
        if rt["attrs"].get("xmlns") != "http://xspf.org/ns/0/":
            iss.append("BAD_XMLNS")
        tls = [c for c in rt["children"] if c["tag"] == "trackList"]
        if len(tls) != 1:
            return _fl(tid, "invalid", "MISSING_TRACKLIST")
        trs, tms = [], 0
        for idx, c in enumerate(tls[0]["children"]):
            if c["tag"] != "track":
                return _fl(tid, "invalid", "BAD_XSPF_TRACK")
            le = [x for x in c["children"] if x["tag"] == "location"]
            de = [x for x in c["children"] if x["tag"] == "duration"]
            te = [x for x in c["children"] if x["tag"] == "title"]
            if not _unique_fields(c, {"title", "location", "duration"}):
                return _fl(tid, "invalid", "BAD_XSPF_TRACK")
            loc = le[0]["text"].strip() if le else ""
            if not loc:
                iss.append(f"MISSING_LOCATION:{idx}")
                continue
            dur = None
            if de:
                dt = de[0]["text"].strip()
                if not re.fullmatch(r"[0-9]{1,18}", dt):
                    iss.append(f"BAD_DURATION:{idx}")
                else:
                    dur = int(dt)
                    tms += dur
            if re.fullmatch(r"https?://[^/\s?#]+(?:[/?#][^\s]*)?", loc, re.I):
                res = loc
            else:
                nm = _location(loc)
                if nm is None:
                    iss.append(f"UNSAFE_PATH:{idx}")
                    res = None
                else:
                    res = nm
                    if ms is not None and nm not in ms:
                        iss.append(f"MISSING_MEDIA:{nm}")
            trs.append({"duration_ms": dur, "location": res, "title": te[0]["text"].strip() if te else None})
        iss.sort()
        return {"compliant": not iss, "issues": iss, "status": "valid", "task_id": tid, "total_duration_ms": tms, "track_count": len(trs), "tracks": trs}

    if tid == "std-rss2-rfc822-date-fix":
        sp = obj.get("rss2_fix")
        if sp is None or sp == {}:
            return _fl(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fl(tid, "invalid", "BAD_SPEC")
        xt = sp.get("xml_text")
        if xt is None or (isinstance(xt, str) and not xt.strip()):
            return _fl(tid, "needs_more_data", "EMPTY_RSS")
        if not isinstance(xt, str):
            return _fl(tid, "invalid", "BAD_RSS")
        rt = _xp(xt)
        if rt is None or rt["tag"] != "rss" or rt["attrs"].get("version") != "2.0":
            return _fl(tid, "invalid", "BAD_RSS")
        chs = [c for c in rt["children"] if c["tag"] == "channel"]
        if len(chs) != 1:
            return _fl(tid, "invalid", "BAD_RSS")
        ies = [c for c in chs[0]["children"] if c["tag"] == "item"]
        if not ies:
            return _fl(tid, "needs_more_data", "EMPTY_ITEMS")
        its, tb = [], 0
        for it in ies:
            if not _unique_fields(it, {"title", "pubDate", "enclosure"}):
                return _fl(tid, "invalid", "BAD_RSS")
            te = next((c for c in it["children"] if c["tag"] == "title"), None)
            pe = next((c for c in it["children"] if c["tag"] == "pubDate"), None)
            ee = next((c for c in it["children"] if c["tag"] == "enclosure"), None)
            if pe is None:
                return _fl(tid, "invalid", "MISSING_PUBDATE")
            m = R822.match(pe["text"].strip())
            if not m:
                return _fl(tid, "invalid", "BAD_PUBDATE")
            mo = MONS.get(m.group(3).lower())
            if mo is None:
                return _fl(tid, "invalid", "BAD_PUBDATE")
            yr = int(m.group(4))
            if len(m.group(4)) == 2:
                yr = (2000 + yr) if yr < 50 else (1900 + yr)
            tzs = m.group(8).upper()
            if tzs[0] in "+-":
                oh, om = int(tzs[1:3]), int(tzs[3:5])
                if oh > 23 or om > 59:
                    return _fl(tid, "invalid", "BAD_PUBDATE")
                om_tot = (1 if tzs[0] == "+" else -1) * (oh * 60 + om)
            elif tzs in TZO:
                om_tot = TZO[tzs]
            else:
                return _fl(tid, "invalid", "BAD_PUBDATE")
            try:
                utc = datetime(yr, mo, int(m.group(2)), int(m.group(5)), int(m.group(6)), int(m.group(7) or "0"), tzinfo=timezone(timedelta(minutes=om_tot))).astimezone(timezone.utc)
            except (ValueError, OverflowError):
                return _fl(tid, "invalid", "BAD_PUBDATE")
            eo = None
            if ee is not None:
                eu, el, et = ee["attrs"].get("url"), ee["attrs"].get("length"), ee["attrs"].get("type")
                if not eu or not eu.strip() or not et or not et.strip() or el is None or not re.fullmatch(r"[0-9]{1,18}", el.strip()):
                    return _fl(tid, "invalid", "BAD_ENCLOSURE")
                eb = int(el.strip())
                tb += eb
                eo = {"length": eb, "type": et, "url": eu}
            its.append({"enclosure": eo, "pub_date_rfc2822": f"{WD[utc.weekday()]}, {utc.day:02d} {MN[utc.month]} {utc.year:04d} {utc.hour:02d}:{utc.minute:02d}:{utc.second:02d} +0000", "pub_date_utc": utc.isoformat(timespec="seconds").replace("+00:00", "Z"), "title": te["text"].strip() if te else ""})
        return {"item_count": len(its), "items": its, "status": "valid", "task_id": tid, "total_enclosure_bytes": tb}

    raise ValueError("unknown task")


def _infer(raw: str) -> str | None:
    try:
        d = _jl(raw)
    except Exception:
        return None
    return KEY_MAP.get(next(iter(d))) if isinstance(d, dict) and len(d) == 1 else None


def check_output(mode: str, case: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        got = _jl(output_text)
    except Exception:
        return False, "FIX: output must be valid JSON without duplicate keys."
    if not isinstance(got, dict):
        return False, "FIX: output must be a JSON object."
    raw = case.get("input", "")
    tid = _infer(raw)
    if tid is None:
        return False, "FIX: input payload does not match any supported Suite 37 task key."
    if mode == "runtime":
        want = _eval(tid, raw)
        if not _eq(got, want):
            return False, "FIX: rendered result does not match the input payload; verify task_id and copy the input JSON verbatim."
        return True, "PASS"
    if mode == "grade":
        want = _eval(tid, raw)
        exp = case.get("expected")
        if not _eq(got, want) or (exp is not None and not _eq(got, exp)):
            return False, "FIX: graded output does not match expected result."
        return True, "PASS"
    return False, "FIX: unknown check mode."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    ok, msg = check_output(args.phase, case, out)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
