#!/usr/bin/env python3
"""Deterministic renderer for ops-media-broadcast-safe-luma-qa."""
from __future__ import annotations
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
  "ops-media-broadcast-safe-luma-qa": "ops-media-broadcast-safe-luma-qa",
  "ops-media-color-lut-cube-lint": "ops-media-color-lut-cube-lint",
  "ops-media-dash-mpd-segment-qa": "ops-media-dash-mpd-segment-qa",
  "ops-media-dvd-blu-chapter-xml": "ops-media-dvd-blu-chapter-xml",
  "ops-media-ebook-cover-aspect-qa": "ops-media-ebook-cover-aspect-qa",
  "ops-media-exif-iptc-credit-sync": "ops-media-exif-iptc-credit-sync",
  "ops-media-fcpxml-resolve-edl": "ops-media-fcpxml-resolve-edl",
  "ops-media-ffmpeg-chapter-ffmeta": "ops-media-ffmpeg-chapter-ffmeta",
  "ops-media-ffmpeg-concat-probe-qa": "ops-media-ffmpeg-concat-probe-qa",
  "ops-media-font-embed-pdf-preflight": "ops-media-font-embed-pdf-preflight",
  "ops-media-video-aspect-crop-plan": "ops-media-video-aspect-crop-plan",
  "ops-media-video-audio-av-sync": "ops-media-video-audio-av-sync",
  "ops-media-video-watermark-coords": "ops-media-video-watermark-coords",
  "ops-media-vtt-line-wrap-cps": "ops-media-vtt-line-wrap-cps",
  "ops-media-youtube-srt-multi-lang": "ops-media-youtube-srt-multi-lang",
  "video-storage-bitrate-calc": "video-storage-bitrate-calc",
  "youtube-chapters-tags-lint": "youtube-chapters-tags-lint"
}
REQ_FIELDS = {
  "ops-media-broadcast-safe-luma-qa": [
    "ymin",
    "ymax",
    "satmax"
  ],
  "ops-media-color-lut-cube-lint": [
    "size",
    "rows",
    "vmin",
    "vmax",
    "dmin",
    "dmax"
  ],
  "ops-media-dash-mpd-segment-qa": [
    "timescale",
    "segs",
    "bitrates"
  ],
  "ops-media-dvd-blu-chapter-xml": [
    "fps",
    "gop",
    "chapters"
  ],
  "ops-media-ebook-cover-aspect-qa": [
    "covers",
    "covers_csv"
  ],
  "ops-media-exif-iptc-credit-sync": [
    "roster",
    "images"
  ],
  "ops-media-fcpxml-resolve-edl": [
    "fps",
    "events"
  ],
  "ops-media-ffmpeg-chapter-ffmeta": [
    "duration_ms",
    "chapters"
  ],
  "ops-media-ffmpeg-concat-probe-qa": [
    "clips"
  ],
  "ops-media-font-embed-pdf-preflight": [
    "fonts"
  ],
  "ops-media-video-aspect-crop-plan": [
    "source_w",
    "source_h",
    "ratio"
  ],
  "ops-media-video-audio-av-sync": [
    "video_start_ms",
    "video_duration_ms",
    "audio_start_ms",
    "audio_duration_ms"
  ],
  "ops-media-video-watermark-coords": [
    "video_w",
    "video_h",
    "logo_w",
    "logo_h",
    "corner"
  ],
  "ops-media-vtt-line-wrap-cps": [
    "cue_text",
    "duration_ms"
  ],
  "ops-media-youtube-srt-multi-lang": [
    "master_cues",
    "localized_cues"
  ],
  "video-storage-bitrate-calc": [
    "bitrate_mbps",
    "shoot_hours",
    "card_gb",
    "drive_tb"
  ],
  "youtube-chapters-tags-lint": [
    "title",
    "video_seconds",
    "chapters",
    "tags"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-media-broadcast-safe-luma-qa": [
    "satmax",
    "ymax",
    "ymin"
  ],
  "ops-media-color-lut-cube-lint": [
    "dmax",
    "dmin",
    "rows",
    "size",
    "vmax",
    "vmin"
  ],
  "ops-media-dash-mpd-segment-qa": [
    "bitrates",
    "segs",
    "timescale"
  ],
  "ops-media-dvd-blu-chapter-xml": [
    "chapters",
    "fps",
    "gop"
  ],
  "ops-media-ebook-cover-aspect-qa": [
    "covers",
    "covers_csv"
  ],
  "ops-media-exif-iptc-credit-sync": [
    "images",
    "roster"
  ],
  "ops-media-fcpxml-resolve-edl": [
    "events",
    "fps"
  ],
  "ops-media-ffmpeg-chapter-ffmeta": [
    "chapters",
    "duration_ms"
  ],
  "ops-media-ffmpeg-concat-probe-qa": [
    "clips"
  ],
  "ops-media-font-embed-pdf-preflight": [
    "fonts"
  ],
  "ops-media-video-aspect-crop-plan": [
    "ratio",
    "source_h",
    "source_w"
  ],
  "ops-media-video-audio-av-sync": [
    "audio_duration_ms",
    "audio_start_ms",
    "video_duration_ms",
    "video_start_ms"
  ],
  "ops-media-video-watermark-coords": [
    "corner",
    "logo_h",
    "logo_w",
    "video_h",
    "video_w"
  ],
  "ops-media-vtt-line-wrap-cps": [
    "cue_text",
    "duration_ms"
  ],
  "ops-media-youtube-srt-multi-lang": [
    "localized_cues",
    "master_cues"
  ],
  "video-storage-bitrate-calc": [
    "bitrate_mbps",
    "card_gb",
    "drive_tb",
    "shoot_hours"
  ],
  "youtube-chapters-tags-lint": [
    "chapters",
    "tags",
    "title",
    "video_seconds"
  ]
}.items()}
CSV_MODES = {
  "ops-media-ebook-cover-aspect-qa": [
    "covers",
    "covers_csv"
  ]
}
CSV_MISSING = {
  "ops-media-ebook-cover-aspect-qa": [
    "covers",
    "covers_csv"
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

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
        has_j = jf in payload and payload[jf] is not None
        has_c = cf in payload and payload[cf] is not None
        if not has_j and not has_c:
            miss.extend(CSV_MISSING[tid])
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_luma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ymin", "ymax", "satmax")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        ymin = u.int_in(d.get("ymin"), 0, 255)
        ymax = u.int_in(d.get("ymax"), 0, 255)
        satmax = u.int_in(d.get("satmax"), 0, 255)
        if ymin is None or ymax is None or satmax is None:
            return u.inv(tid, "bad_luma")
        if ymin < 16 or ymax > 235 or ymin > ymax or satmax > 150:
            return u.inv(tid, "bad_luma")
        return {"task_id": tid, "status": "valid", "safe": True, "ymin": ymin, "ymax": ymax, "satmax": satmax}

    def fn_render_cube(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("size", "rows", "vmin", "vmax", "dmin", "dmax")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        size = u.int_in(d.get("size"), 1, 64)
        rows = u.int_in(d.get("rows"), 1, 262144)
        vmin = u.int_in(d.get("vmin"), 0, 1)
        vmax = u.int_in(d.get("vmax"), 0, 1)
        dmin = d.get("dmin")
        dmax = d.get("dmax")
        if size is None or rows is None or vmin is None or vmax is None:
            return u.inv(tid, "bad_cube")
        if not isinstance(dmin, str) or not isinstance(dmax, str):
            return u.inv(tid, "bad_cube")
        if len(dmin) > 20 or len(dmax) > 20:
            return u.inv(tid, "bad_cube")
        pmin = dmin.split(",")
        pmax = dmax.split(",")
        if len(pmin) != 3 or len(pmax) != 3:
            return u.inv(tid, "bad_cube")
        for i in range(3):
            lo = u.csv_int(pmin[i].strip(), 0, 1)
            hi = u.csv_int(pmax[i].strip(), 0, 1)
            if lo is None or hi is None or lo > hi:
                return u.inv(tid, "bad_cube")
        if rows != size * size * size or vmin > vmax:
            return u.inv(tid, "bad_cube")
        return {"task_id": tid, "status": "valid", "entries": rows, "size": size}

    def fn_render_dash(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("timescale", "segs", "bitrates")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        timescale = u.int_in(d.get("timescale"), 1, 1000000)
        segs = d.get("segs")
        bitrates = d.get("bitrates")
        if timescale is None or not isinstance(segs, list) or not isinstance(bitrates, list):
            return u.inv(tid, "bad_dash")
        if len(segs) < 1 or len(segs) > 50 or len(bitrates) < 1 or len(bitrates) > 50:
            return u.inv(tid, "bad_dash")
        prev = None
        for b in bitrates:
            val = u.int_in(b, 1, 100000000)
            if val is None:
                return u.inv(tid, "bad_dash")
            if prev is not None and val <= prev:
                return u.inv(tid, "bad_dash")
            prev = val
        prev_end = None
        for seg in segs:
            if not isinstance(seg, dict):
                return u.inv(tid, "bad_dash")
            t = u.int_in(seg.get("t"), 0, 900000000)
            dur = u.int_in(seg.get("d"), 1, 900000000)
            rep = u.int_in(seg.get("r"), 0, 10000)
            if t is None or dur is None or rep is None:
                return u.inv(tid, "bad_dash")
            if prev_end is not None and t != prev_end:
                return u.inv(tid, "bad_dash")
            prev_end = t + dur * (rep + 1)
        return {"task_id": tid, "status": "valid", "segments": len(segs), "representations": len(bitrates), "end": prev_end}

    def fn_render_chapters(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("fps", "gop", "chapters")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        fps = u.int_in(d.get("fps"), 1, 240)
        gop = u.int_in(d.get("gop"), 1, 1200)
        chapters = d.get("chapters")
        if fps is None or gop is None or not isinstance(chapters, list):
            return u.inv(tid, "bad_chapter")
        if len(chapters) < 1 or len(chapters) > 100:
            return u.inv(tid, "bad_chapter")
        prev_frame = None
        prev_uid = None
        for item in chapters:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_chapter")
            frame = u.int_in(item.get("frame"), 0, 100000000)
            uid = u.int_in(item.get("uid"), 1, 1000000)
            if frame is None or uid is None:
                return u.inv(tid, "bad_chapter")
            if frame % gop != 0:
                return u.inv(tid, "bad_chapter")
            if prev_frame is None and frame != 0:
                return u.inv(tid, "bad_chapter")
            if prev_frame is not None and frame <= prev_frame:
                return u.inv(tid, "bad_chapter")
            if prev_uid is not None and uid <= prev_uid:
                return u.inv(tid, "bad_chapter")
            prev_frame = frame
            prev_uid = uid
        return {"task_id": tid, "status": "valid", "chapters": len(chapters), "frames": prev_frame}

    def fn_render_cover(tid, d, u):
        if "covers_csv" in d:
            raw = d.get("covers_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_cover")
            parsed = u.parse_csv(raw, ("id", "width", "height", "mode", "bytes"))
            if parsed is None or len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "bad_cover")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_cover")
                if not isinstance(r[0], str) or not isinstance(r[3], str):
                    return u.inv(tid, "bad_cover")
                if u.str_id(r[0]) is None:
                    return u.inv(tid, "bad_cover")
                w = u.csv_int(r[1], 1, 100000)
                h = u.csv_int(r[2], 1, 100000)
                b = u.csv_int(r[4], 0, 100000000)
                if w is None or h is None or b is None:
                    return u.inv(tid, "bad_cover")
                if h < 1600 or h * 10 < w * 14 or h * 10 > w * 16 or r[3] != "RGB" or b > 52428800:
                    return u.inv(tid, "bad_cover")
            return {"task_id": tid, "status": "valid", "count": len(parsed)}
        covers = d.get("covers")
        if not isinstance(covers, list) or len(covers) < 1 or len(covers) > 50:
            return u.inv(tid, "bad_cover")
        for item in covers:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_cover")
            ident = item.get("id")
            w = u.int_in(item.get("width"), 1, 100000)
            h = u.int_in(item.get("height"), 1, 100000)
            mode = item.get("mode")
            b = u.int_in(item.get("bytes"), 0, 100000000)
            if u.str_id(ident) is None or not isinstance(mode, str):
                return u.inv(tid, "bad_cover")
            if w is None or h is None or b is None:
                return u.inv(tid, "bad_cover")
            if h < 1600 or h * 10 < w * 14 or h * 10 > w * 16 or mode != "RGB" or b > 52428800:
                return u.inv(tid, "bad_cover")
        return {"task_id": tid, "status": "valid", "count": len(covers)}

    RENDER_FNS = {
        "ops-media-broadcast-safe-luma-qa": fn_render_luma,
        "ops-media-color-lut-cube-lint": fn_render_cube,
        "ops-media-dash-mpd-segment-qa": fn_render_dash,
        "ops-media-dvd-blu-chapter-xml": fn_render_chapters,
        "ops-media-ebook-cover-aspect-qa": fn_render_cover,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_exif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        roster = d.get("roster")
        if roster is None or roster == "" or roster == []:
            miss.append("roster")
        elif not isinstance(roster, list):
            return u.inv(tid, "bad_roster")
        else:
            for r in roster:
                if not isinstance(r, str) or not r.strip():
                    return u.inv(tid, "bad_roster")
        imgs = d.get("images")
        if imgs is None:
            miss.append("images")
        elif not isinstance(imgs, list):
            return u.inv(tid, "bad_images")
        elif not imgs:
            miss.append("images")
        else:
            for i, im in enumerate(imgs):
                if not isinstance(im, dict):
                    return u.inv(tid, "bad_image")
                for k in ("name", "creator", "copyright", "date_created", "credit"):
                    v = im.get(k)
                    if v is None or (isinstance(v, str) and not v.strip()):
                        miss.append("images[%d].%s" % (i, k))
                    elif k == "date_created":
                        if u.parse_date(v) is None:
                            return u.inv(tid, "bad_date")
                    elif not isinstance(v, str):
                        return u.inv(tid, "bad_image_field")
        if miss:
            return u.need(tid, miss)
        allowed = set()
        for r in roster:
            s = u.str_id(r)
            if s is None:
                return u.inv(tid, "bad_roster")
            allowed.add(s)
        for im in imgs:
            nm = u.str_id(im["name"])
            art = u.str_id(im["creator"])
            crd = u.str_id(im["credit"])
            cpy = u.str_id(im["copyright"])
            dt = u.parse_date(im["date_created"])
            if nm is None or art is None or crd is None or cpy is None:
                return u.inv(tid, "bad_image_field")
            if dt is None:
                return u.inv(tid, "bad_date")
            if art not in allowed:
                return u.inv(tid, "bad_creator")
            if crd not in allowed:
                return u.inv(tid, "bad_credit")
            if str(dt.year) not in cpy:
                return u.inv(tid, "bad_copyright")
        return {"task_id": tid, "status": "valid", "images": len(imgs)}

    def fn_render_edl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        fps = d.get("fps")
        if fps is None or fps == "":
            miss.append("fps")
        evs = d.get("events")
        if evs is None:
            miss.append("events")
        elif not isinstance(evs, list):
            return u.inv(tid, "bad_events")
        elif not evs:
            miss.append("events")
        else:
            for i, e in enumerate(evs):
                if not isinstance(e, dict):
                    return u.inv(tid, "bad_event")
                for k in ("src_in", "src_out", "rec_in", "rec_out"):
                    v = e.get(k)
                    if v is None or v == "":
                        miss.append("events[%d].%s" % (i, k))
        if miss:
            return u.need(tid, miss)
        f = u.int_in(fps, 1, 240)
        if f is None:
            return u.inv(tid, "bad_fps")
        prev_in = None
        prev_out = None
        total = 0
        for e in evs:
            si = u.int_in(e["src_in"], 0, 1000000000)
            so = u.int_in(e["src_out"], 0, 1000000000)
            ri = u.int_in(e["rec_in"], 0, 1000000000)
            ro = u.int_in(e["rec_out"], 0, 1000000000)
            if si is None or so is None or ri is None or ro is None:
                return u.inv(tid, "bad_time")
            if so <= si or ro <= ri:
                return u.inv(tid, "bad_range")
            if so - si != ro - ri:
                return u.inv(tid, "dur_mismatch")
            if prev_in is not None and (ri < prev_out or ri <= prev_in):
                return u.inv(tid, "not_monotonic")
            prev_in = ri
            prev_out = ro
            total += so - si
        return {"task_id": tid, "status": "valid", "events": len(evs), "frames": total, "fps": f}

    def fn_render_ffmeta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        dur = d.get("duration_ms")
        if dur is None or dur == "":
            miss.append("duration_ms")
        chs = d.get("chapters")
        if chs is None:
            miss.append("chapters")
        elif not isinstance(chs, list):
            return u.inv(tid, "bad_chapters")
        elif not chs:
            miss.append("chapters")
        else:
            for i, c in enumerate(chs):
                if not isinstance(c, dict):
                    return u.inv(tid, "bad_chapter")
                for k in ("title", "start_ms", "end_ms"):
                    v = c.get(k)
                    if v is None or (isinstance(v, str) and not v.strip()):
                        miss.append("chapters[%d].%s" % (i, k))
        if miss:
            return u.need(tid, miss)
        total = u.int_in(dur, 1, 1000000000000)
        if total is None:
            return u.inv(tid, "bad_duration")
        prev = 0
        for i, c in enumerate(chs):
            title = u.str_id(c["title"])
            start = u.int_in(c["start_ms"], 0, 1000000000000)
            end = u.int_in(c["end_ms"], 0, 1000000000000)
            if title is None:
                return u.inv(tid, "bad_title")
            if start is None or end is None:
                return u.inv(tid, "bad_ms")
            if i == 0:
                if start != 0:
                    return u.inv(tid, "bad_chapters")
            elif start != prev:
                return u.inv(tid, "bad_chapters")
            if end <= start:
                return u.inv(tid, "bad_chapters")
            prev = end
        if prev != total:
            return u.inv(tid, "bad_chapters")
        return {"task_id": tid, "status": "valid", "chapters": len(chs), "duration_ms": total}

    def fn_render_concat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        clips = d.get("clips")
        if clips is None:
            miss.append("clips")
        elif not isinstance(clips, list):
            return u.inv(tid, "bad_clips")
        elif not clips:
            miss.append("clips")
        else:
            for i, c in enumerate(clips):
                if not isinstance(c, dict):
                    return u.inv(tid, "bad_clip")
                for k in ("codec", "w", "h", "tb", "pix", "ar"):
                    v = c.get(k)
                    if v is None or (isinstance(v, str) and not v.strip()):
                        miss.append("clips[%d].%s" % (i, k))
        if miss:
            return u.need(tid, miss)
        base = None
        for c in clips:
            codec = u.str_id(c["codec"], 40)
            w = u.int_in(c["w"], 1, 100000)
            h = u.int_in(c["h"], 1, 100000)
            pix = u.str_id(c["pix"], 40)
            ar = u.int_in(c["ar"], 1, 768000)
            tbv = c["tb"]
            if not isinstance(tbv, str):
                return u.inv(tid, "bad_tb")
            parts = tbv.split("/")
            if len(parts) != 2 or not u.digits(parts[0]) or not u.digits(parts[1]):
                return u.inv(tid, "bad_tb")
            if len(parts[0]) > 9 or len(parts[1]) > 9:
                return u.inv(tid, "bad_tb")
            tn = int(parts[0])
            td = int(parts[1])
            if tn < 1 or td < 1 or tn > 100000 or td > 100000:
                return u.inv(tid, "bad_tb")
            if codec is None or pix is None or w is None or h is None or ar is None:
                return u.inv(tid, "bad_clip")
            cur = (codec, w, h, tn, td, pix, ar)
            if base is None:
                base = cur
            elif cur != base:
                return u.inv(tid, "param_mismatch")
        return {"task_id": tid, "status": "valid", "clips": len(clips)}

    def fn_render_fonts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        fonts = d.get("fonts")
        if fonts is None:
            miss.append("fonts")
        elif not isinstance(fonts, list):
            return u.inv(tid, "bad_fonts")
        elif not fonts:
            miss.append("fonts")
        else:
            for i, f in enumerate(fonts):
                if not isinstance(f, dict):
                    return u.inv(tid, "bad_font")
                for k in ("name", "emb", "type", "unicode"):
                    v = f.get(k)
                    if v is None or (isinstance(v, str) and not v.strip()):
                        miss.append("fonts[%d].%s" % (i, k))
        if miss:
            return u.need(tid, miss)
        for f in fonts:
            name = u.str_id(f["name"], 80)
            kind = u.str_id(f["type"], 40)
            emb = f["emb"]
            uni = f["unicode"]
            if name is None or kind is None:
                return u.inv(tid, "bad_font")
            if not isinstance(emb, bool) or not isinstance(uni, bool):
                return u.inv(tid, "bad_font")
            if not emb or not uni:
                return u.inv(tid, "font_fail")
            if kind.replace(" ", "").lower().startswith("type3"):
                return u.inv(tid, "font_fail")
        return {"task_id": tid, "status": "valid", "fonts": len(fonts)}

    RENDER_FNS = {
        "ops-media-exif-iptc-credit-sync": fn_render_exif,
        "ops-media-fcpxml-resolve-edl": fn_render_edl,
        "ops-media-ffmpeg-chapter-ffmeta": fn_render_ffmeta,
        "ops-media-ffmpeg-concat-probe-qa": fn_render_concat,
        "ops-media-font-embed-pdf-preflight": fn_render_fonts,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_crop(tid, d, u):
        req = ("source_w", "source_h", "ratio")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        sw = u.int_in(d.get("source_w"), 2, 16384)
        if sw is None:
            return u.inv(tid, "bad_source_w")
        sh = u.int_in(d.get("source_h"), 2, 16384)
        if sh is None:
            return u.inv(tid, "bad_source_h")
        ratio = d.get("ratio")
        if not isinstance(ratio, str) or ratio not in ("16:9", "9:16", "1:1"):
            return u.inv(tid, "bad_ratio")
        rw, rh = {"16:9": (16, 9), "9:16": (9, 16), "1:1": (1, 1)}[ratio]
        sw2 = sw - (sw % 2)
        sh2 = sh - (sh % 2)
        if sw2 * rh >= sh2 * rw:
            crop_h = sh2
            crop_w = (sh2 * rw // rh) & ~1
        else:
            crop_w = sw2
            crop_h = (sw2 * rh // rw) & ~1
        if crop_w < 2 or crop_h < 2:
            return u.inv(tid, "crop_too_small")
        x = (sw - crop_w) // 2
        y = (sh - crop_h) // 2
        return {"task_id": tid, "status": "valid", "crop_w": crop_w, "crop_h": crop_h, "x": x, "y": y}

    def fn_render_av(tid, d, u):
        req = ("video_start_ms", "video_duration_ms", "audio_start_ms", "audio_duration_ms")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        vs = u.int_in(d.get("video_start_ms"), 0, 86400000)
        vd = u.int_in(d.get("video_duration_ms"), 1, 86400000)
        as_ = u.int_in(d.get("audio_start_ms"), 0, 86400000)
        ad = u.int_in(d.get("audio_duration_ms"), 1, 86400000)
        if vs is None:
            return u.inv(tid, "bad_video_start")
        if vd is None:
            return u.inv(tid, "bad_video_duration")
        if as_ is None:
            return u.inv(tid, "bad_audio_start")
        if ad is None:
            return u.inv(tid, "bad_audio_duration")
        sd = abs(vs - as_)
        dd = abs(vd - ad)
        return {"task_id": tid, "status": "valid", "start_delta_ms": sd, "duration_delta_ms": dd, "ok": sd <= 40 and dd <= 40}

    def fn_render_wm(tid, d, u):
        req = ("video_w", "video_h", "logo_w", "logo_h", "corner")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        vw = u.int_in(d.get("video_w"), 1, 16384)
        vh = u.int_in(d.get("video_h"), 1, 16384)
        lw = u.int_in(d.get("logo_w"), 1, 16384)
        lh = u.int_in(d.get("logo_h"), 1, 16384)
        corner = d.get("corner")
        if vw is None:
            return u.inv(tid, "bad_video_w")
        if vh is None:
            return u.inv(tid, "bad_video_h")
        if lw is None:
            return u.inv(tid, "bad_logo_w")
        if lh is None:
            return u.inv(tid, "bad_logo_h")
        if not isinstance(corner, str) or corner not in ("tl", "tr", "bl", "br"):
            return u.inv(tid, "bad_corner")
        mx = vw * 5 // 100
        my = vh * 5 // 100
        if lw + 2 * mx > vw or lh + 2 * my > vh:
            return u.inv(tid, "logo_too_large")
        x = mx if corner in ("tl", "bl") else vw - lw - mx
        y = my if corner in ("tl", "tr") else vh - lh - my
        return {"task_id": tid, "status": "valid", "x": x, "y": y}

    def fn_render_vtt(tid, d, u):
        req = ("cue_text", "duration_ms")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        text = d.get("cue_text")
        if not isinstance(text, str):
            return u.inv(tid, "bad_text")
        t = text.strip()
        if not t:
            return u.inv(tid, "empty_text")
        dur = u.int_in(d.get("duration_ms"), 1, 3600000)
        if dur is None:
            return u.inv(tid, "bad_duration")
        chars = len(t)
        if chars > 84:
            return u.inv(tid, "too_long")
        words = t.split()
        for w in words:
            if len(w) > 42:
                return u.inv(tid, "word_too_long")
        if chars <= 42:
            line1, line2 = t, ""
        else:
            best = None
            best_diff = None
            for i in range(1, len(words)):
                a = " ".join(words[:i])
                b = " ".join(words[i:])
                if len(a) <= 42 and len(b) <= 42:
                    diff = abs(len(a) - len(b))
                    if best_diff is None or diff < best_diff:
                        best_diff = diff
                        best = (a, b)
            if best is None:
                return u.inv(tid, "line_overflow")
            line1, line2 = best
        if chars * 1000 > 20 * dur:
            return u.inv(tid, "cps_exceeded")
        cps_milli = u.div_he(chars * 1000000, dur)
        return {"task_id": tid, "status": "valid", "line1": line1, "line2": line2, "chars": chars, "cps_milli": cps_milli}

    def fn_render_srt(tid, d, u):
        req = ("master_cues", "localized_cues")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)

        def parse(s):
            if not isinstance(s, str) or len(s) == 0 or len(s) > 400:
                return None
            res = {}
            for tok in s.split(";"):
                parts = tok.split(":")
                if len(parts) != 3:
                    return None
                a, b, c = parts
                for p in (a, b, c):
                    if not p.isascii() or not p.isdigit() or len(p) > 10:
                        return None
                if len(a) > 6:
                    return None
                cid = int(a)
                st = int(b)
                en = int(c)
                if cid < 1 or st < 0 or en <= st:
                    return None
                if cid in res:
                    return None
                res[cid] = (st, en)
            if not res:
                return None
            return res

        m = parse(d.get("master_cues"))
        if m is None:
            return u.inv(tid, "bad_cues")
        l = parse(d.get("localized_cues"))
        if l is None:
            return u.inv(tid, "bad_cues")
        ok = set(m.keys()) == set(l.keys())
        maxd = 0
        for cid in m:
            if cid in l:
                d1 = abs(m[cid][0] - l[cid][0])
                d2 = abs(m[cid][1] - l[cid][1])
                val = d1 if d1 >= d2 else d2
                if val > maxd:
                    maxd = val
        if maxd > 100:
            ok = False
        return {"task_id": tid, "status": "valid", "cue_count": len(m), "max_delta_ms": maxd, "ok": ok}

    RENDER_FNS = {
        "ops-media-video-aspect-crop-plan": fn_render_crop,
        "ops-media-video-audio-av-sync": fn_render_av,
        "ops-media-video-watermark-coords": fn_render_wm,
        "ops-media-vtt-line-wrap-cps": fn_render_vtt,
        "ops-media-youtube-srt-multi-lang": fn_render_srt,
    }
    return RENDER_FNS


def _init_b3():
    def fn_video_storage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("bitrate_mbps", "shoot_hours", "card_gb", "drive_tb")
        allowed = {"bitrate_mbps", "shoot_hours", "card_gb", "drive_tb"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        bitrate = u.int_in(d["bitrate_mbps"], 1, 100000)
        hours = u.int_in(d["shoot_hours"], 1, 100000)
        card = u.int_in(d["card_gb"], 1, 1000000)
        drive = u.int_in(d["drive_tb"], 1, 100000)
        if bitrate is None or hours is None or card is None or drive is None:
            return u.inv(tid, "bad_int")
        gb_hr = u.div_he(bitrate * 9, 20)
        total_gb = u.div_he(bitrate * hours * 9, 20)
        cards = (total_gb + card - 1) // card
        three_gb = (total_gb * 18 + 4) // 5
        req_tb = (three_gb + 999) // 1000
        drives = (req_tb + drive - 1) // drive
        return {
            "task_id": tid,
            "status": "valid",
            "gb_per_hr": gb_hr,
            "total_gb": total_gb,
            "cards": cards,
            "three_copy_gb": three_gb,
            "required_tb": req_tb,
            "drives": drives,
        }

    def fn_yt_chapters(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("title", "video_seconds", "chapters", "tags")
        allowed = {"title", "video_seconds", "chapters", "tags"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        title = d["title"]
        if not isinstance(title, str):
            return u.inv(tid, "bad_input")
        video_seconds = u.int_in(d["video_seconds"], 1, 1000000)
        if video_seconds is None:
            return u.inv(tid, "bad_int")
        raw_ch = d["chapters"]
        if not isinstance(raw_ch, list):
            return u.inv(tid, "bad_input")
        starts = []
        for ch in raw_ch:
            if not isinstance(ch, dict):
                return u.inv(tid, "bad_input")
            if len(ch) != 2 or "t" not in ch or "n" not in ch:
                return u.inv(tid, "bad_input")
            t = u.int_in(ch["t"], 0, 1000000)
            if t is None:
                return u.inv(tid, "bad_int")
            if not isinstance(ch["n"], str):
                return u.inv(tid, "bad_input")
            starts.append(t)
        raw_tags = d["tags"]
        if not isinstance(raw_tags, list):
            return u.inv(tid, "bad_input")
        tag_chars = 0
        for tag in raw_tags:
            if not isinstance(tag, str):
                return u.inv(tid, "bad_input")
            tag_chars += len(tag)
        if len(title) < 1 or len(title) > 100:
            return u.inv(tid, "rule_violation")
        if len(starts) < 3 or tag_chars > 500:
            return u.inv(tid, "rule_violation")
        if starts[0] != 0:
            return u.inv(tid, "rule_violation")
        for i, s in enumerate(starts):
            if s >= video_seconds:
                return u.inv(tid, "rule_violation")
            if i > 0 and s - starts[i - 1] < 10:
                return u.inv(tid, "rule_violation")
        return {
            "task_id": tid,
            "status": "valid",
            "title_len": len(title),
            "chapter_count": len(starts),
            "total_tag_chars": tag_chars,
        }

    RENDER_FNS = {
        "video-storage-bitrate-calc": fn_video_storage,
        "youtube-chapters-tags-lint": fn_yt_chapters,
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
