#!/usr/bin/env python3
"""Deterministic renderer for Suite 36 (LAS, MIDI SMF, SVG and Gerber/Excellon)."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
import math
from pathlib import Path
import re
from typing import Any

TASKS = (
    "std-las-lidar-header-extract",
    "std-midi-smf-track-event-extract",
    "std-svg-path-viewbox-extract",
    "std-gerber-rs274x-drill-extract",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "las_header": "std-las-lidar-header-extract",
    "midi_smf": "std-midi-smf-track-event-extract",
    "svg_audit": "std-svg-path-viewbox-extract",
    "gerber_drill": "std-gerber-rs274x-drill-extract",
}

_LAS_MIN_LEN = {0: 20, 1: 28, 2: 26, 3: 34, 4: 57, 5: 63, 6: 30, 7: 36, 8: 38, 9: 59, 10: 67}
_LAS_MAX_FMT = {"1.2": 3, "1.3": 5, "1.4": 10}
_TIME_DENS = frozenset({1, 2, 4, 8, 16, 32, 64})
_XML_NAME_RE = re.compile(r"^[A-Za-z_:][A-Za-z0-9._:-]*$")
_DIM_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)(px|mm|cm|in|pt|pc|%|em|rem|)$")
_HEX3_RE = re.compile(r"^#([0-9a-fA-F]{3})$")
_HEX6_RE = re.compile(r"^#([0-9a-fA-F]{6})$")
_FS_RE = re.compile(r"^%FS([LT])([AI])X([1-6])([1-6])Y([1-6])([1-6])\*%$")
_AD_RE = re.compile(r"^%ADD([0-9]{1,6})([CRO]),([0-9]{1,6}(?:\.[0-9]{1,6})?(?:X[0-9]{1,6}(?:\.[0-9]{1,6})?)?)\*%$")
_XYD_RE = re.compile(r"^(?:X([+-]?[0-9]{1,12}))?(?:Y([+-]?[0-9]{1,12}))?D0([123])\*$")
_DRILL_TOOL_RE = re.compile(r"^T([0-9]{1,6})C([0-9]{1,6}(?:\.[0-9]{1,6})?)$")
_DRILL_SEL_RE = re.compile(r"^T([0-9]{1,6})$")
_DRILL_XY_RE = re.compile(r"^X([+-]?[0-9]{1,12}(?:\.[0-9]{1,6})?)Y([+-]?[0-9]{1,12}(?:\.[0-9]{1,6})?)$")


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


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or abs(v) > 1e308:
        return None
    f = float(v)
    return f if math.isfinite(f) else None


def _int(v: Any) -> int | None:
    if isinstance(v, bool) or not isinstance(v, int):
        return None
    return v


def _err(tid: str, status: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": status, "task_id": tid}


def _vec3(v: Any) -> list[float] | None:
    if not isinstance(v, list) or len(v) != 3:
        return None
    out: list[float] = []
    for e in v:
        f = _num(e)
        if f is None:
            return None
        out.append(f)
    return out


# 1. std-las-lidar-header-extract
def _t_las_header(payload: dict[str, Any]) -> dict[str, Any]:
    tid = "std-las-lidar-header-extract"
    sp = payload.get("las_header")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    ver = sp.get("version")
    pfmt = _int(sp.get("point_format"))
    plen = _int(sp.get("point_record_length"))
    scale = _vec3(sp.get("scale"))
    offset = _vec3(sp.get("offset"))
    mn = _vec3(sp.get("min_xyz"))
    mx = _vec3(sp.get("max_xyz"))
    if ver is None or pfmt is None or plen is None or scale is None or offset is None or mn is None or mx is None:
        if any(sp.get(k) is None for k in ("version", "point_format", "point_record_length", "scale", "offset", "min_xyz", "max_xyz")):
            return _err(tid, "needs_more_data", "MISSING_LAS_FIELDS")
        return _err(tid, "invalid", "BAD_LAS_HEADER")
    if not isinstance(ver, str) or ver not in _LAS_MAX_FMT:
        return _err(tid, "invalid", "BAD_LAS_HEADER")
    if pfmt not in _LAS_MIN_LEN or not 1 <= plen <= 65535:
        return _err(tid, "invalid", "BAD_LAS_HEADER")
    if any(s <= 0.0 for s in scale):
        return _err(tid, "invalid", "BAD_LAS_HEADER")

    leg = _int(sp.get("legacy_point_count", 0))
    ext = _int(sp.get("extended_point_count", 0))
    if leg is None or ext is None or not 0 <= leg < 2**32 or not 0 <= ext < 2**64:
        return _err(tid, "invalid", "BAD_LAS_HEADER")
    if any(not math.isfinite(hi - lo) for hi, lo in zip(mx, mn)):
        return _err(tid, "invalid", "BAD_LAS_HEADER")
    epsg = sp.get("crs_epsg")
    if epsg is not None and (_int(epsg) is None or epsg <= 0):
        return _err(tid, "invalid", "BAD_LAS_HEADER")

    issues: list[str] = []
    if pfmt > _LAS_MAX_FMT[ver]:
        issues.append("FORMAT_UNSUPPORTED_FOR_VERSION")
    min_len = _LAS_MIN_LEN[pfmt]
    if plen < min_len:
        issues.append("RECORD_LENGTH_TOO_SHORT")
    if any(mn[i] > mx[i] for i in range(3)):
        issues.append("INVERTED_BBOX")
    if ver != "1.4" and ext > 0:
        issues.append("EXTENDED_COUNT_PRE_1_4")
    if ver == "1.4" and pfmt >= 6 and leg > 0:
        issues.append("LEGACY_COUNT_NONZERO_FOR_PDRF6_PLUS")
    if ver == "1.4" and pfmt <= 5 and leg != (ext if ext < 2**32 else 0):
        issues.append("LEGACY_EXTENDED_MISMATCH")

    if ver == "1.4" and (pfmt >= 6 or ext > 0):
        eff = ext
    else:
        eff = leg
    issues.sort()
    extent = [round(mx[i] - mn[i], 6) for i in range(3)]
    return {
        "compliant": len(issues) == 0,
        "crs_epsg": epsg,
        "effective_point_count": eff,
        "extent_xyz": extent,
        "issues": issues,
        "min_record_length": min_len,
        "point_format": pfmt,
        "status": "valid",
        "task_id": tid,
        "version": ver,
    }


# 2. std-midi-smf-track-event-extract
def _t_midi_smf(payload: dict[str, Any]) -> dict[str, Any]:
    tid = "std-midi-smf-track-event-extract"
    sp = payload.get("midi_smf")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    ppqn = _int(sp.get("ppqn"))
    events = sp.get("events")
    if ppqn is None or events is None or events == []:
        if sp.get("ppqn") is None or events is None or events == []:
            return _err(tid, "needs_more_data", "EMPTY_MIDI")
        return _err(tid, "invalid", "BAD_MIDI_SPEC")
    if not (1 <= ppqn <= 32767) or not isinstance(events, list):
        return _err(tid, "invalid", "BAD_MIDI_SPEC")

    prev_tick = 0
    tempos: list[dict[str, Any]] = []
    time_sigs: list[str] = []
    key_sigs: list[dict[str, Any]] = []
    programs: list[dict[str, Any]] = []
    active: dict[tuple[int, int], list[int]] = {}
    matched = 0
    unmatched_off = 0
    seen_notes: list[int] = []

    for ev in events:
        if not isinstance(ev, dict):
            return _err(tid, "invalid", "BAD_MIDI_EVENT")
        tk = _int(ev.get("tick"))
        et = ev.get("type")
        if tk is None or tk < 0 or not isinstance(et, str):
            return _err(tid, "invalid", "BAD_MIDI_EVENT")
        if tk < prev_tick:
            return _err(tid, "invalid", "OUT_OF_ORDER_TICK")
        if tk - prev_tick > 0x0FFFFFFF:
            return _err(tid, "invalid", "BAD_MIDI_EVENT")
        prev_tick = tk

        if et == "set_tempo":
            us = _int(ev.get("us_per_quarter"))
            if us is None or not (1 <= us <= 16777215):
                return _err(tid, "invalid", "BAD_MIDI_EVENT")
            tempos.append({"bpm": round(60_000_000.0 / us, 4), "tick": tk, "us_per_quarter": us})
        elif et == "time_sig":
            nu, de = _int(ev.get("num")), _int(ev.get("den"))
            if nu is None or de is None or not (1 <= nu <= 255) or de not in _TIME_DENS:
                return _err(tid, "invalid", "BAD_MIDI_EVENT")
            time_sigs.append(f"{nu}/{de}")
        elif et == "key_sig":
            sf, mi = _int(ev.get("sf")), _int(ev.get("mi"))
            if sf is None or mi is None or not (-7 <= sf <= 7) or mi not in (0, 1):
                return _err(tid, "invalid", "BAD_MIDI_EVENT")
            key_sigs.append({"mode": "major" if mi == 0 else "minor", "sf": sf, "tick": tk})
        elif et == "program_change":
            ch, pr = _int(ev.get("channel")), _int(ev.get("program"))
            if ch is None or pr is None or not (0 <= ch <= 15) or not (0 <= pr <= 127):
                return _err(tid, "invalid", "BAD_MIDI_EVENT")
            programs.append({"channel": ch, "program": pr, "tick": tk})
        elif et in ("note_on", "note_off"):
            ch, nt, vel = _int(ev.get("channel")), _int(ev.get("note")), _int(ev.get("velocity"))
            if ch is None or nt is None or vel is None or not (0 <= ch <= 15) or not (0 <= nt <= 127) or not (0 <= vel <= 127):
                return _err(tid, "invalid", "BAD_MIDI_EVENT")
            is_on = (et == "note_on") and (vel > 0)
            key = (ch, nt)
            if is_on:
                active.setdefault(key, []).append(tk)
                seen_notes.append(nt)
            else:
                q = active.get(key)
                if q:
                    q.pop(0)
                    matched += 1
                else:
                    unmatched_off += 1
        else:
            return _err(tid, "invalid", "BAD_MIDI_EVENT")

    unmatched_on = sum(len(q) for q in active.values())
    return {
        "event_count": len(events),
        "key_signatures": key_sigs,
        "matched_notes": matched,
        "max_note": max(seen_notes) if seen_notes else None,
        "min_note": min(seen_notes) if seen_notes else None,
        "ppqn": ppqn,
        "program_changes": programs,
        "status": "valid",
        "task_id": tid,
        "tempos": tempos,
        "time_signatures": time_sigs,
        "total_ticks": prev_tick,
        "unmatched_note_off": unmatched_off,
        "unmatched_note_on": unmatched_on,
    }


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
                if end == -1 or "--" in s[i+4:end] or s[i+4:end].endswith("-"):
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
            if end == -1 or "--" in s[i+4:end] or s[i+4:end].endswith("-"):
                return None
            i = end + 3
            continue
        if s.startswith("<![CDATA[", i):
            if not stack:
                return None
            end = s.find("]]>", i + 9)
            if end == -1:
                return None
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
            elem: dict[str, Any] = {"tag": tag, "attrs": attrs, "children": []}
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
        i = n if nxt == -1 else nxt

    if stack or root is None:
        return None
    return root


def _norm_hex(val: str) -> str | None:
    t = val.strip()
    m3 = _HEX3_RE.match(t)
    if m3:
        h = m3.group(1).lower()
        return f"#{h[0]*2}{h[1]*2}{h[2]*2}"
    m6 = _HEX6_RE.match(t)
    if m6:
        return f"#{m6.group(1).lower()}"
    return None


def _parse_dim(val: str | None) -> dict[str, Any] | None:
    if val is None:
        return None
    m = _DIM_RE.match(val.strip())
    if not m or not math.isfinite(float(m.group(1))):
        return {"error": True}
    return {"unit": m.group(2) or "px", "value": float(m.group(1))}


def _t_svg_audit(payload: dict[str, Any]) -> dict[str, Any]:
    tid = "std-svg-path-viewbox-extract"
    sp = payload.get("svg_audit")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    xt = sp.get("xml_text")
    if xt is None or (isinstance(xt, str) and not xt.strip()):
        return _err(tid, "needs_more_data", "EMPTY_SVG")
    if not isinstance(xt, str):
        return _err(tid, "invalid", "BAD_SVG")

    root = _parse_xml(xt)
    if root is None:
        return _err(tid, "invalid", "BAD_SVG")
    local_root = root["tag"].split(":")[-1].lower()
    if local_root != "svg":
        return _err(tid, "invalid", "NOT_SVG_ROOT")

    vb_raw = root["attrs"].get("viewBox")
    vb: list[float] | None = None
    if vb_raw is not None:
        number = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?"
        sep = r"(?:[ \t\n\r]*,[ \t\n\r]*|[ \t\n\r]+)"
        if not re.fullmatch(sep.join([number]*4), vb_raw.strip(" \t\n\r")):
            return _err(tid, "invalid", "BAD_VIEWBOX")
        parts = [p for p in re.split(r"[\s,]+", vb_raw.strip()) if p]
        if len(parts) != 4:
            return _err(tid, "invalid", "BAD_VIEWBOX")
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return _err(tid, "invalid", "BAD_VIEWBOX")
        if any(not math.isfinite(x) for x in nums) or nums[2] < 0.0 or nums[3] < 0.0:
            return _err(tid, "invalid", "BAD_VIEWBOX")
        vb = nums

    w_dim = _parse_dim(root["attrs"].get("width"))
    h_dim = _parse_dim(root["attrs"].get("height"))
    if (w_dim and w_dim.get("error")) or (h_dim and h_dim.get("error")):
        return _err(tid, "invalid", "BAD_SVG_DIMENSION")

    elem_counts: dict[str, int] = {}
    colors: set[str] = set()
    flags: set[str] = set()

    def _walk(node: dict[str, Any]) -> None:
        loc = node["tag"].split(":")[-1].lower()
        elem_counts[loc] = elem_counts.get(loc, 0) + 1
        if loc in ("style", "foreignobject", "animate", "animatemotion", "animatetransform", "set"):
            flags.add("UNSUPPORTED_ACTIVE_CONTENT")
        if loc == "script":
            flags.add("UNSAFE_SCRIPT")
        for k, v in node["attrs"].items():
            kl = k.lower()
            if kl == "style" or "url(" in v.lower():
                flags.add("UNREVIEWED_STYLE")
            if kl.split(":")[-1].startswith("on") and len(kl) > 2:
                flags.add("UNSAFE_EVENT_HANDLER")
            if kl in ("fill", "stroke", "stop-color", "color"):
                hx = _norm_hex(v)
                if hx:
                    colors.add(hx)
            if kl.split(":")[-1] == "href":
                vl = v.strip(" \t\r\n")
                if not vl.startswith("#"):
                    flags.add("UNSAFE_EXTERNAL_HREF")
        for ch in node["children"]:
            _walk(ch)

    _walk(root)
    return {
        "colors": sorted(colors),
        "element_counts": dict(sorted(elem_counts.items())),
        "height": h_dim,
        "safe": len(flags) == 0,
        "security_flags": sorted(flags),
        "status": "valid",
        "task_id": tid,
        "view_box": vb,
        "width": w_dim,
    }


# 5. std-gerber-rs274x-drill-extract
def _t_gerber_drill(payload: dict[str, Any]) -> dict[str, Any]:
    tid = "std-gerber-rs274x-drill-extract"
    sp = payload.get("gerber_drill")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    gtxt = sp.get("gerber_text")
    dtxt = sp.get("drill_text")
    if gtxt is None or (isinstance(gtxt, str) and not gtxt.strip()):
        return _err(tid, "needs_more_data", "EMPTY_GERBER")
    if not isinstance(gtxt, str) or (dtxt is not None and not isinstance(dtxt, str)):
        return _err(tid, "invalid", "BAD_GERBER_SPEC")

    # Parse Gerber RS-274X
    x_dec = y_dec = None
    unit_scale: Decimal | None = None  # to mm
    unit_label: str | None = None
    apertures_mm: dict[int, Decimal] = {}
    cur_ap: int | None = None
    cur_x = cur_y = Decimal(0)
    xs: list[Decimal] = []
    ys: list[Decimal] = []
    draws = flashes = 0
    saw_m02 = False

    for raw_ln in gtxt.splitlines():
        ln = raw_ln.strip()
        if saw_m02 and ln:
            return _err(tid, "invalid", "BAD_GERBER_FORMAT")
        if not ln or ln.startswith("G04"):
            continue
        if (x_dec is not None and ln.startswith("%FS")) or (unit_scale is not None and ln.startswith("%MO")):
            return _err(tid, "invalid", "BAD_GERBER_FORMAT")
        if ln.startswith("%FS"):
            m = _FS_RE.match(ln)
            if not m or m.group(1) != "L" or m.group(2) != "A":
                return _err(tid, "invalid", "BAD_GERBER_FORMAT")
            widths = (int(m.group(3)) + int(m.group(4)), int(m.group(5)) + int(m.group(6)))
            x_dec, y_dec = int(m.group(4)), int(m.group(6))
            continue
        if ln == "%MOMM*%":
            unit_scale, unit_label = Decimal(1), "MM"
            continue
        if ln == "%MOIN*%":
            unit_scale, unit_label = Decimal("25.4"), "IN"
            continue
        if ln.startswith("%ADD"):
            if unit_scale is None:
                return _err(tid, "invalid", "BAD_GERBER_FORMAT")
            m = _AD_RE.match(ln)
            if not m:
                return _err(tid, "invalid", "BAD_GERBER_APERTURE")
            code = int(m.group(1))
            if code < 10:
                return _err(tid, "invalid", "BAD_GERBER_APERTURE")
            if int(m.group(1)) in apertures_mm or ("X" in m.group(3)) != (m.group(2) in ("R", "O")):
                return _err(tid, "invalid", "BAD_GERBER_APERTURE")
            dims = [Decimal(p) for p in m.group(3).split("X")]
            if any(d <= Decimal(0) for d in dims):
                return _err(tid, "invalid", "BAD_GERBER_APERTURE")
            apertures_mm[code] = min(dims) * unit_scale
            continue
        if ln == "M02*":
            saw_m02 = True
            continue
        m = _XYD_RE.match(ln)
        if m:
            if x_dec is None or y_dec is None or unit_scale is None:
                return _err(tid, "invalid", "BAD_GERBER_FORMAT")
            if any(len((coord or "").lstrip("+-")) > width for coord, width in zip(m.groups()[:2], widths)):
                return _err(tid, "invalid", "BAD_GERBER_FORMAT")
            if m.group(1) is not None:
                cur_x = (Decimal(m.group(1)) / (10 ** x_dec)) * unit_scale
            if m.group(2) is not None:
                cur_y = (Decimal(m.group(2)) / (10 ** y_dec)) * unit_scale
            dcode = m.group(3)
            if dcode in ("1", "3") and cur_ap is None:
                return _err(tid, "invalid", "NO_ACTIVE_APERTURE")
            xs.append(cur_x)
            ys.append(cur_y)
            if dcode == "1":
                draws += 1
            elif dcode == "3":
                flashes += 1
            continue
        # Bare D01, D02 and D03 are operations at the current point.
        if re.fullmatch(r"D([0-9]{1,6})\*", ln):
            code = int(ln[1:-1])
            if code not in apertures_mm:
                return _err(tid, "invalid", "UNKNOWN_APERTURE")
            cur_ap = code
            continue
        return _err(tid, "invalid", "BAD_GERBER_COMMAND")

    if not saw_m02 or x_dec is None or unit_scale is None or not xs:
        return _err(tid, "invalid", "BAD_GERBER_FORMAT")

    # Optional Excellon drill section
    drill_hits: dict[str, int] = {}
    drill_diams_mm: dict[str, Decimal] = {}
    total_hits = 0
    if dtxt is not None and dtxt.strip():
        d_lines = [l.strip() for l in dtxt.splitlines() if l.strip()]
        if not d_lines or d_lines[0] != "M48":
            return _err(tid, "invalid", "BAD_DRILL_FORMAT")
        d_scale: Decimal | None = None
        in_hdr = True
        cur_tool: str | None = None
        saw_m30 = False
        for ln in d_lines[1:]:
            if saw_m30 or (d_scale is not None and ln.startswith(("METRIC", "INCH"))):
                return _err(tid, "invalid", "BAD_DRILL_FORMAT")
            if in_hdr:
                if ln == "%":
                    in_hdr = False
                    continue
                if ln in ("METRIC", "METRIC,TZ", "METRIC,LZ"):
                    d_scale = Decimal(1)
                    continue
                if ln in ("INCH", "INCH,TZ", "INCH,LZ"):
                    d_scale = Decimal("25.4")
                    continue
                mt = _DRILL_TOOL_RE.match(ln)
                if mt and d_scale is not None:
                    tcode = f"T{int(mt.group(1)):02d}"
                    if tcode in drill_diams_mm or int(mt.group(1)) == 0:
                        return _err(tid, "invalid", "BAD_DRILL_FORMAT")
                    diam = Decimal(mt.group(2)) * d_scale
                    if diam <= Decimal(0):
                        return _err(tid, "invalid", "BAD_DRILL_FORMAT")
                    drill_diams_mm[tcode] = diam
                    drill_hits.setdefault(tcode, 0)
                    continue
                return _err(tid, "invalid", "BAD_DRILL_FORMAT")
            else:
                if ln == "M30":
                    saw_m30 = True
                    continue
                ms = _DRILL_SEL_RE.match(ln)
                if ms:
                    tcode = f"T{int(ms.group(1)):02d}"
                    if tcode not in drill_diams_mm:
                        return _err(tid, "invalid", "UNKNOWN_DRILL_TOOL")
                    cur_tool = tcode
                    continue
                if _DRILL_XY_RE.match(ln):
                    if cur_tool is None:
                        return _err(tid, "invalid", "NO_ACTIVE_DRILL_TOOL")
                    drill_hits[cur_tool] += 1
                    total_hits += 1
                    continue
                return _err(tid, "invalid", "BAD_DRILL_FORMAT")
        if in_hdr or not saw_m30 or d_scale is None:
            return _err(tid, "invalid", "BAD_DRILL_FORMAT")

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    return {
        "aperture_count": len(apertures_mm),
        "board_height_mm": float(round(max_y - min_y, 4)),
        "board_width_mm": float(round(max_x - min_x, 4)),
        "draw_count": draws,
        "drill_hits_by_tool": dict(sorted(drill_hits.items())),
        "flash_count": flashes,
        "gerber_units": unit_label,
        "min_aperture_mm": float(round(min(apertures_mm.values()), 4)) if apertures_mm else None,
        "min_drill_mm": float(round(min(drill_diams_mm.values()), 4)) if drill_diams_mm else None,
        "status": "valid",
        "task_id": tid,
        "total_drill_hits": total_hits,
    }


HANDLERS = {
    "std-las-lidar-header-extract": _t_las_header,
    "std-midi-smf-track-event-extract": _t_midi_smf,
    "std-svg-path-viewbox-extract": _t_svg_audit,
    "std-gerber-rs274x-drill-extract": _t_gerber_drill,
}


def compute_for_input(tid: str, raw: str) -> dict[str, Any]:
    if not isinstance(tid, str) or tid not in HANDLERS:
        raise ValueError("unknown task")
    return HANDLERS[tid](_sloads(raw))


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
    out = HANDLERS[tid](payload)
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
