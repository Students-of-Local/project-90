#!/usr/bin/env python3
"""Independent checker for Suite 36 (LAS, MIDI SMF, SVG and Gerber/Excellon)."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
import math
from pathlib import Path
import re
from typing import Any

KEY_MAP = {
    "las_header": "std-las-lidar-header-extract",
    "midi_smf": "std-midi-smf-track-event-extract",
    "svg_audit": "std-svg-path-viewbox-extract",
    "gerber_drill": "std-gerber-rs274x-drill-extract",
}

LMIN = {0: 20, 1: 28, 2: 26, 3: 34, 4: 57, 5: 63, 6: 30, 7: 36, 8: 38, 9: 59, 10: 67}
LMAX = {"1.2": 3, "1.3": 5, "1.4": 10}
TDEN = frozenset({1, 2, 4, 8, 16, 32, 64})
XNM = re.compile(r"^[A-Za-z_:][A-Za-z0-9._:-]*$")
DIMP = re.compile(r"^([0-9]+(?:\.[0-9]+)?)(px|mm|cm|in|pt|pc|%|em|rem|)$")
H3 = re.compile(r"^#([0-9a-fA-F]{3})$")
H6 = re.compile(r"^#([0-9a-fA-F]{6})$")
FSP = re.compile(r"^%FS([LT])([AI])X([1-6])([1-6])Y([1-6])([1-6])\*%$")
ADP = re.compile(r"^%ADD([0-9]{1,6})([CRO]),([0-9]{1,6}(?:\.[0-9]{1,6})?(?:X[0-9]{1,6}(?:\.[0-9]{1,6})?)?)\*%$")
XYP = re.compile(r"^(?:X([+-]?[0-9]{1,12}))?(?:Y([+-]?[0-9]{1,12}))?D0([123])\*$")
DTP = re.compile(r"^T([0-9]{1,6})C([0-9]{1,6}(?:\.[0-9]{1,6})?)$")
DSP = re.compile(r"^T([0-9]{1,6})$")
DXP = re.compile(r"^X([+-]?[0-9]{1,12}(?:\.[0-9]{1,6})?)Y([+-]?[0-9]{1,12}(?:\.[0-9]{1,6})?)$")


def _deny_c(tok: str) -> Any:
    raise ValueError(f"bad token {tok!r}")


def _jload(s: str) -> Any:
    def _nd(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in pairs:
            if k in d:
                raise ValueError("dup")
            d[k] = v
        return d

    return json.loads(s, parse_constant=_deny_c, object_pairs_hook=_nd)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return len(a) == len(b) and set(a) == set(b) and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _f(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or abs(v) > 1e308:
        return None
    x = float(v)
    return x if math.isfinite(x) else None


def _i(v: Any) -> int | None:
    return None if isinstance(v, bool) or not isinstance(v, int) else v


def _v3(v: Any) -> list[float] | None:
    if not isinstance(v, list) or len(v) != 3:
        return None
    out = []
    for e in v:
        x = _f(e)
        if x is None:
            return None
        out.append(x)
    return out


def _fail(tid: str, st: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": st, "task_id": tid}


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


def _xparse(src: str) -> dict[str, Any] | None:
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
                if e == -1 or "--" in s[i+4:e] or (e > i + 4 and s[e-1] == "-"):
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
            if e == -1 or "--" in s[i+4:e] or (e > i + 4 and s[e-1] == "-"):
                return None
            i = e + 3
            continue
        if s.startswith("<![CDATA[", i):
            if not st:
                return None
            e = s.find("]]>", i + 9)
            if e == -1:
                return None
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
            if not tg or not XNM.match(tg):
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
                if not an or not XNM.match(an) or an in at:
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
            nd: dict[str, Any] = {"tag": tg, "attrs": at, "children": []}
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
        i = n if nx == -1 else nx
    return rt if not st and rt is not None else None


def _eval(tid: str, raw: str) -> dict[str, Any]:
    obj = _jload(raw)

    if tid == "std-las-lidar-header-extract":
        sp = obj.get("las_header")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        ver, pf, pl = sp.get("version"), _i(sp.get("point_format")), _i(sp.get("point_record_length"))
        sc, of, mn, mx = _v3(sp.get("scale")), _v3(sp.get("offset")), _v3(sp.get("min_xyz")), _v3(sp.get("max_xyz"))
        if any(sp.get(k) is None for k in ("version", "point_format", "point_record_length", "scale", "offset", "min_xyz", "max_xyz")):
            return _fail(tid, "needs_more_data", "MISSING_LAS_FIELDS")
        if not isinstance(ver, str) or ver not in LMAX or pf is None or pl is None or sc is None or of is None or mn is None or mx is None or pf not in LMIN or not 1 <= pl <= 65535 or any(x <= 0.0 for x in sc):
            return _fail(tid, "invalid", "BAD_LAS_HEADER")
        lg, ex = _i(sp.get("legacy_point_count", 0)), _i(sp.get("extended_point_count", 0))
        if lg is None or ex is None or not 0 <= lg < 2**32 or not 0 <= ex < 2**64:
            return _fail(tid, "invalid", "BAD_LAS_HEADER")
        if any(not math.isfinite(hi - lo) for hi, lo in zip(mx, mn)):
            return _fail(tid, "invalid", "BAD_LAS_HEADER")
        ep = sp.get("crs_epsg")
        if ep is not None and (_i(ep) is None or ep <= 0):
            return _fail(tid, "invalid", "BAD_LAS_HEADER")
        iss = []
        if pf > LMAX[ver]:
            iss.append("FORMAT_UNSUPPORTED_FOR_VERSION")
        ml = LMIN[pf]
        if pl < ml:
            iss.append("RECORD_LENGTH_TOO_SHORT")
        if any(mn[k] > mx[k] for k in range(3)):
            iss.append("INVERTED_BBOX")
        if ver != "1.4" and ex > 0:
            iss.append("EXTENDED_COUNT_PRE_1_4")
        if ver == "1.4" and pf >= 6 and lg > 0:
            iss.append("LEGACY_COUNT_NONZERO_FOR_PDRF6_PLUS")
        if ver == "1.4" and pf <= 5 and lg != (ex if ex < 2**32 else 0):
            iss.append("LEGACY_EXTENDED_MISMATCH")
        eff = ex if (ver == "1.4" and (pf >= 6 or ex > 0)) else lg
        iss.sort()
        return {"compliant": not iss, "crs_epsg": ep, "effective_point_count": eff, "extent_xyz": [round(mx[k] - mn[k], 6) for k in range(3)], "issues": iss, "min_record_length": ml, "point_format": pf, "status": "valid", "task_id": tid, "version": ver}

    if tid == "std-midi-smf-track-event-extract":
        sp = obj.get("midi_smf")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        pp, evs = _i(sp.get("ppqn")), sp.get("events")
        if sp.get("ppqn") is None or evs is None or evs == []:
            return _fail(tid, "needs_more_data", "EMPTY_MIDI")
        if pp is None or not (1 <= pp <= 32767) or not isinstance(evs, list):
            return _fail(tid, "invalid", "BAD_MIDI_SPEC")
        pt, tmps, tsgs, ksgs, prgs, act, mt, uo, sns = 0, [], [], [], [], {}, 0, 0, []
        for e in evs:
            if not isinstance(e, dict):
                return _fail(tid, "invalid", "BAD_MIDI_EVENT")
            tk, et = _i(e.get("tick")), e.get("type")
            if tk is None or tk < 0 or not isinstance(et, str):
                return _fail(tid, "invalid", "BAD_MIDI_EVENT")
            if tk < pt:
                return _fail(tid, "invalid", "OUT_OF_ORDER_TICK")
            if tk - pt > 0x0FFFFFFF:
                return _fail(tid, "invalid", "BAD_MIDI_EVENT")
            pt = tk
            if et == "set_tempo":
                u = _i(e.get("us_per_quarter"))
                if u is None or not (1 <= u <= 16777215):
                    return _fail(tid, "invalid", "BAD_MIDI_EVENT")
                tmps.append({"bpm": round(60_000_000.0 / u, 4), "tick": tk, "us_per_quarter": u})
            elif et == "time_sig":
                nu, de = _i(e.get("num")), _i(e.get("den"))
                if nu is None or de is None or not (1 <= nu <= 255) or de not in TDEN:
                    return _fail(tid, "invalid", "BAD_MIDI_EVENT")
                tsgs.append(f"{nu}/{de}")
            elif et == "key_sig":
                sf, mi = _i(e.get("sf")), _i(e.get("mi"))
                if sf is None or mi is None or not (-7 <= sf <= 7) or mi not in (0, 1):
                    return _fail(tid, "invalid", "BAD_MIDI_EVENT")
                ksgs.append({"mode": "major" if mi == 0 else "minor", "sf": sf, "tick": tk})
            elif et == "program_change":
                ch, pr = _i(e.get("channel")), _i(e.get("program"))
                if ch is None or pr is None or not (0 <= ch <= 15) or not (0 <= pr <= 127):
                    return _fail(tid, "invalid", "BAD_MIDI_EVENT")
                prgs.append({"channel": ch, "program": pr, "tick": tk})
            elif et in ("note_on", "note_off"):
                ch, nt, vl = _i(e.get("channel")), _i(e.get("note")), _i(e.get("velocity"))
                if ch is None or nt is None or vl is None or not (0 <= ch <= 15) or not (0 <= nt <= 127) or not (0 <= vl <= 127):
                    return _fail(tid, "invalid", "BAD_MIDI_EVENT")
                k = (ch, nt)
                if et == "note_on" and vl > 0:
                    act.setdefault(k, []).append(tk)
                    sns.append(nt)
                else:
                    q = act.get(k)
                    if q:
                        q.pop(0)
                        mt += 1
                    else:
                        uo += 1
            else:
                return _fail(tid, "invalid", "BAD_MIDI_EVENT")
        return {"event_count": len(evs), "key_signatures": ksgs, "matched_notes": mt, "max_note": max(sns) if sns else None, "min_note": min(sns) if sns else None, "ppqn": pp, "program_changes": prgs, "status": "valid", "task_id": tid, "tempos": tmps, "time_signatures": tsgs, "total_ticks": pt, "unmatched_note_off": uo, "unmatched_note_on": sum(len(q) for q in act.values())}

    if tid == "std-svg-path-viewbox-extract":
        sp = obj.get("svg_audit")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        xt = sp.get("xml_text")
        if xt is None or (isinstance(xt, str) and not xt.strip()):
            return _fail(tid, "needs_more_data", "EMPTY_SVG")
        if not isinstance(xt, str):
            return _fail(tid, "invalid", "BAD_SVG")
        rt = _xparse(xt)
        if rt is None:
            return _fail(tid, "invalid", "BAD_SVG")
        if rt["tag"].split(":")[-1].lower() != "svg":
            return _fail(tid, "invalid", "NOT_SVG_ROOT")
        vb = None
        if "viewBox" in rt["attrs"]:
            number = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?"
            sep = r"(?:[ \t\n\r]*,[ \t\n\r]*|[ \t\n\r]+)"
            if not re.fullmatch(sep.join([number]*4), rt["attrs"]["viewBox"].strip(" \t\n\r")):
                return _fail(tid, "invalid", "BAD_VIEWBOX")
            ps = [p for p in re.split(r"[\s,]+", rt["attrs"]["viewBox"].strip()) if p]
            if len(ps) != 4:
                return _fail(tid, "invalid", "BAD_VIEWBOX")
            try:
                ns = [float(p) for p in ps]
            except ValueError:
                return _fail(tid, "invalid", "BAD_VIEWBOX")
            if any(not math.isfinite(x) for x in ns) or ns[2] < 0.0 or ns[3] < 0.0:
                return _fail(tid, "invalid", "BAD_VIEWBOX")
            vb = ns
        def pdim(v):
            if v is None:
                return None
            dm = DIMP.match(v.strip())
            return {"unit": dm.group(2) or "px", "value": float(dm.group(1))} if dm and math.isfinite(float(dm.group(1))) else False
        wd, hd = pdim(rt["attrs"].get("width")), pdim(rt["attrs"].get("height"))
        if wd is False or hd is False:
            return _fail(tid, "invalid", "BAD_SVG_DIMENSION")
        ec, cols, flg = {}, set(), set()
        def wk(nd):
            lc = nd["tag"].split(":")[-1].lower()
            ec[lc] = ec.get(lc, 0) + 1
            if lc in ("style", "foreignobject", "animate", "animatemotion", "animatetransform", "set"):
                flg.add("UNSUPPORTED_ACTIVE_CONTENT")
            if lc == "script":
                flg.add("UNSAFE_SCRIPT")
            for k, v in nd["attrs"].items():
                kl = k.lower()
                if kl == "style" or "url(" in v.lower():
                    flg.add("UNREVIEWED_STYLE")
                if kl.split(":")[-1].startswith("on") and len(kl) > 2:
                    flg.add("UNSAFE_EVENT_HANDLER")
                if kl in ("fill", "stroke", "stop-color", "color"):
                    t = v.strip()
                    m3, m6 = H3.match(t), H6.match(t)
                    if m3:
                        h = m3.group(1).lower()
                        cols.add(f"#{h[0]*2}{h[1]*2}{h[2]*2}")
                    elif m6:
                        cols.add(f"#{m6.group(1).lower()}")
                if kl.rsplit(":", 1)[-1] == "href" and not v.lstrip("\n\r\t ").startswith("#"):
                    flg.add("UNSAFE_EXTERNAL_HREF")
            for ch in nd["children"]:
                wk(ch)
        wk(rt)
        return {"colors": sorted(cols), "element_counts": dict(sorted(ec.items())), "height": hd, "safe": not flg, "security_flags": sorted(flg), "status": "valid", "task_id": tid, "view_box": vb, "width": wd}

    if tid == "std-gerber-rs274x-drill-extract":
        sp = obj.get("gerber_drill")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        gt, dt = sp.get("gerber_text"), sp.get("drill_text")
        if gt is None or (isinstance(gt, str) and not gt.strip()):
            return _fail(tid, "needs_more_data", "EMPTY_GERBER")
        if not isinstance(gt, str) or (dt is not None and not isinstance(dt, str)):
            return _fail(tid, "invalid", "BAD_GERBER_SPEC")
        xd = yd = us = ul = ca = None
        aps, cx, cy, xs, ys, dr, fl, m02 = {}, Decimal(0), Decimal(0), [], [], 0, 0, False
        for rl in gt.splitlines():
            ln = rl.strip()
            if m02 and ln:
                return _fail(tid, "invalid", "BAD_GERBER_FORMAT")
            if not ln or ln.startswith("G04"):
                continue
            if (xd is not None and ln.startswith("%FS")) or (us is not None and ln.startswith("%MO")):
                return _fail(tid, "invalid", "BAD_GERBER_FORMAT")
            if ln.startswith("%FS"):
                m = FSP.match(ln)
                if not m or m.group(1) != "L" or m.group(2) != "A":
                    return _fail(tid, "invalid", "BAD_GERBER_FORMAT")
                widths = (int(m.group(3)) + int(m.group(4)), int(m.group(5)) + int(m.group(6)))
                xd, yd = int(m.group(4)), int(m.group(6))
                continue
            if ln == "%MOMM*%":
                us, ul = Decimal(1), "MM"
                continue
            if ln == "%MOIN*%":
                us, ul = Decimal("25.4"), "IN"
                continue
            if ln.startswith("%ADD"):
                if us is None:
                    return _fail(tid, "invalid", "BAD_GERBER_FORMAT")
                m = ADP.match(ln)
                if not m or int(m.group(1)) < 10:
                    return _fail(tid, "invalid", "BAD_GERBER_APERTURE")
                if int(m.group(1)) in aps or ("X" in m.group(3)) != (m.group(2) in ("R", "O")):
                    return _fail(tid, "invalid", "BAD_GERBER_APERTURE")
                dm = [Decimal(p) for p in m.group(3).split("X")]
                if any(x <= Decimal(0) for x in dm):
                    return _fail(tid, "invalid", "BAD_GERBER_APERTURE")
                aps[int(m.group(1))] = min(dm) * us
                continue
            if ln not in ("D01*", "D02*", "D03*") and re.fullmatch(r"D[0-9]{1,6}\*", ln):
                c = int(ln[1:-1])
                if c not in aps:
                    return _fail(tid, "invalid", "UNKNOWN_APERTURE")
                ca = c
                continue
            if ln == "M02*":
                m02 = True
                continue
            m = XYP.match(ln)
            if m:
                if xd is None or yd is None or us is None:
                    return _fail(tid, "invalid", "BAD_GERBER_FORMAT")
                if any(len((coord or "").lstrip("+-")) > width for coord, width in zip(m.groups()[:2], widths)):
                    return _fail(tid, "invalid", "BAD_GERBER_FORMAT")
                if m.group(1) is not None:
                    cx = (Decimal(m.group(1)) / (10 ** xd)) * us
                if m.group(2) is not None:
                    cy = (Decimal(m.group(2)) / (10 ** yd)) * us
                dc = m.group(3)
                if dc in ("1", "3") and ca is None:
                    return _fail(tid, "invalid", "NO_ACTIVE_APERTURE")
                xs.append(cx)
                ys.append(cy)
                if dc == "1":
                    dr += 1
                elif dc == "3":
                    fl += 1
                continue
            return _fail(tid, "invalid", "BAD_GERBER_COMMAND")
        if not m02 or xd is None or us is None or not xs:
            return _fail(tid, "invalid", "BAD_GERBER_FORMAT")
        dh, dd, th = {}, {}, 0
        if dt is not None and dt.strip():
            dl = [l.strip() for l in dt.splitlines() if l.strip()]
            if not dl or dl[0] != "M48":
                return _fail(tid, "invalid", "BAD_DRILL_FORMAT")
            ds, ih, ct, m30 = None, True, None, False
            for ln in dl[1:]:
                if m30 or (ds is not None and ln.startswith(("METRIC", "INCH"))):
                    return _fail(tid, "invalid", "BAD_DRILL_FORMAT")
                if ih:
                    if ln == "%":
                        ih = False
                    elif ln in ("METRIC", "METRIC,TZ", "METRIC,LZ"):
                        ds = Decimal(1)
                    elif ln in ("INCH", "INCH,TZ", "INCH,LZ"):
                        ds = Decimal("25.4")
                    else:
                        mt = DTP.match(ln)
                        if not mt or ds is None or Decimal(mt.group(2)) <= Decimal(0):
                            return _fail(tid, "invalid", "BAD_DRILL_FORMAT")
                        tc = f"T{int(mt.group(1)):02d}"
                        if tc in dd or int(mt.group(1)) == 0:
                            return _fail(tid, "invalid", "BAD_DRILL_FORMAT")
                        dd[tc] = Decimal(mt.group(2)) * ds
                        dh.setdefault(tc, 0)
                else:
                    if ln == "M30":
                        m30 = True
                        continue
                    ms = DSP.match(ln)
                    if ms:
                        tc = f"T{int(ms.group(1)):02d}"
                        if tc not in dd:
                            return _fail(tid, "invalid", "UNKNOWN_DRILL_TOOL")
                        ct = tc
                    elif DXP.match(ln):
                        if ct is None:
                            return _fail(tid, "invalid", "NO_ACTIVE_DRILL_TOOL")
                        dh[ct] += 1
                        th += 1
                    else:
                        return _fail(tid, "invalid", "BAD_DRILL_FORMAT")
            if ih or not m30 or ds is None:
                return _fail(tid, "invalid", "BAD_DRILL_FORMAT")
        return {"aperture_count": len(aps), "board_height_mm": float(round(max(ys) - min(ys), 4)), "board_width_mm": float(round(max(xs) - min(xs), 4)), "draw_count": dr, "drill_hits_by_tool": dict(sorted(dh.items())), "flash_count": fl, "gerber_units": ul, "min_aperture_mm": float(round(min(aps.values()), 4)) if aps else None, "min_drill_mm": float(round(min(dd.values()), 4)) if dd else None, "status": "valid", "task_id": tid, "total_drill_hits": th}

    raise ValueError("unknown task")


def _infer(raw: str) -> str | None:
    try:
        d = _jload(raw)
    except Exception:
        return None
    return KEY_MAP.get(next(iter(d))) if isinstance(d, dict) and len(d) == 1 else None


def check_output(mode: str, case: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        got = _jload(output_text)
    except Exception:
        return False, "FIX: output must be valid JSON without duplicate keys."
    if not isinstance(got, dict):
        return False, "FIX: output must be a JSON object."
    raw = case.get("input", "")
    tid = _infer(raw)
    if tid is None:
        return False, "FIX: input payload does not match any supported Suite 36 task key."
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
