#!/usr/bin/env python3
"""Deterministic domain renderer for n92-office-ops-06."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SPEC_KEYS: dict[str, tuple[str, ...]] = {
    'ops-docs-policy-compliance-map': ('controls', 'covered'),
    'ops-docs-html-heading-outline': ('levels',),
    'ops-docs-markdown-admonition-lint': ('block_type', 'closed'),
    'ops-docs-prompt-library-schema': ('declared_vars', 'used_vars'),
    'ops-media-srt-overlap-gap-lint': ('cues',),
    'ops-media-ass-style-tag-audit': ('defined_styles', 'used_styles'),
    'ops-media-transcript-diarize-clean': ('speakers',),
    'ops-media-silence-trim-cutlist': ('total_sec', 'silence_sec'),
    'ops-media-lufs-truepeak-qa': ('lufs_tenths', 'peak_tenths'),
    'ops-media-podcast-id3-chapter-map': ('chapters_ms', 'dur_ms'),
    'ops-media-audio-clipping-audit': ('clipped_samples', 'total_samples'),
    'ops-media-hls-m3u8-variant-lint': ('target_dur', 'max_seg'),
    'ops-media-frame-rate-conform-check': ('fps_list',),
    'ops-media-rss-enclosure-head-qa': ('rss_bytes', 'cdn_bytes'),
    'ops-media-audiobook-retail-sample': ('sample_sec', 'max_sec'),
    'ops-media-srt-speaker-prefix-norm': ('tags', 'roster'),
    'ops-media-podcast-transcript-diff': ('terms', 'glossary'),
    'ops-media-zine-page-pad-four': ('pages',),
    'ops-media-audio-dc-offset-check': ('dc_ppm', 'max_ppm'),
    'ops-media-podcast-guest-clip-cut': ('start_sec', 'end_sec'),
}

_DATE_PAT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def _bad_text(s: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in s)


def _is_txt(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not _bad_text(v)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_bool(v: Any) -> bool:
    return type(v) is bool


def _rows(raw: Any, arity: int) -> list[tuple[str, ...]] | None:
    if not _is_txt(raw):
        return None
    out: list[tuple[str, ...]] = []
    for part in raw.split("|"):
        p = part.strip()
        if not p:
            return None
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != arity or any(not c for c in cols):
            return None
        out.append(tuple(cols))
    return out if out else None


def _csv_items(raw: Any) -> list[str] | None:
    if not _is_txt(raw):
        return None
    parts = [p.strip() for p in raw.split(",")]
    if not parts or any(not p for p in parts):
        return None
    return parts


def _date_ord(raw: Any) -> int | None:
    if not _is_txt(raw):
        return None
    m = _DATE_PAT.fullmatch(raw.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _fail(wf: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"error": reason, "status": "invalid", "task_id": wf}


_ADMON_TYPES = {"note", "warning", "tip", "important", "caution"}


def render_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not payload:
        raise ValueError("FIX: input must be a non-empty JSON object")
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPEC_KEYS or not isinstance(fields, dict):
        return _fail("unknown" if type(wf) is not str else wf, "bad_shape")
    allowed = SPEC_KEYS[wf]
    for k in fields:
        if k not in allowed:
            return _fail(wf, "bad_input")
    missing = sorted(k for k in allowed if k not in fields or fields[k] is None)
    if missing:
        return {"missing": missing, "status": "needs_more_data", "task_id": wf}

    if wf == "ops-docs-policy-compliance-map":
        ct, cv = _csv_items(fields["controls"]), _csv_items(fields["covered"])
        if not ct or not cv:
            return _fail(wf)
        cset, vset = set(ct), set(cv)
        hit = len(cset & vset)
        return {"coverage_pct": (hit * 100) // len(cset), "gap_cnt": len(cset - vset), "status": "valid", "task_id": wf}
    if wf == "ops-docs-html-heading-outline":
        ls = _csv_items(fields["levels"])
        if not ls:
            return _fail(wf)
        nums = []
        for x in ls:
            if not re.fullmatch(r"[1-6]", x):
                return _fail(wf)
            nums.append(int(x))
        h1 = nums.count(1)
        skips = any(b > a + 1 for a, b in zip(nums, nums[1:]))
        return {"h1_cnt": h1, "outline_ok": h1 == 1 and not skips, "status": "valid", "task_id": wf}
    if wf == "ops-docs-markdown-admonition-lint":
        bt, cl = fields["block_type"], fields["closed"]
        if not _is_txt(bt) or bt not in _ADMON_TYPES or not _is_bool(cl):
            return _fail(wf)
        return {"admon_kind": bt, "admon_ok": cl, "status": "valid", "task_id": wf}
    if wf == "ops-docs-prompt-library-schema":
        dv, uv = _csv_items(fields["declared_vars"]), _csv_items(fields["used_vars"])
        if not dv or not uv:
            return _fail(wf)
        miss = len(set(uv) - set(dv))
        return {"missing_vars": miss, "schema_ok": miss == 0, "status": "valid", "task_id": wf}
    if wf == "ops-media-srt-overlap-gap-lint":
        cs = _rows(fields["cues"], 2)
        if not cs:
            return _fail(wf)
        rngs = []
        for a, b in cs:
            if not re.fullmatch(r"[0-9]+", a) or not re.fullmatch(r"[0-9]+", b):
                return _fail(wf)
            s, e = int(a), int(b)
            if e <= s:
                return _fail(wf)
            rngs.append((s, e))
        rngs.sort()
        ov = 0
        hi_end = rngs[0][1]
        for st, en in rngs[1:]:
            if st < hi_end:
                ov += 1
            if en > hi_end:
                hi_end = en
        return {"cue_cnt": len(rngs), "overlap_cnt": ov, "status": "valid", "task_id": wf}
    if wf == "ops-media-ass-style-tag-audit":
        ds, us = _csv_items(fields["defined_styles"]), _csv_items(fields["used_styles"])
        if not ds or not us:
            return _fail(wf)
        undef = len(set(us) - set(ds))
        return {"ass_ok": undef == 0, "status": "valid", "task_id": wf, "undef_styles": undef}
    if wf == "ops-media-transcript-diarize-clean":
        sp = _csv_items(fields["speakers"])
        if not sp:
            return _fail(wf)
        merged = 1
        for a, b in zip(sp, sp[1:]):
            if b != a:
                merged += 1
        return {"merged_turns": merged, "raw_turns": len(sp), "status": "valid", "task_id": wf}
    if wf == "ops-media-silence-trim-cutlist":
        ts, ss = fields["total_sec"], fields["silence_sec"]
        if not _is_int(ts) or not _is_int(ss) or ts <= 0 or ss < 0 or ss > ts:
            return _fail(wf)
        return {"keep_sec": ts - ss, "status": "valid", "task_id": wf, "trim_pct": (ss * 100) // ts}
    if wf == "ops-media-lufs-truepeak-qa":
        lf, pk = fields["lufs_tenths"], fields["peak_tenths"]
        if not _is_int(lf) or not _is_int(pk):
            return _fail(wf)
        return {"loudness_ok": -200 <= lf <= -150, "peak_ok": pk <= -10, "status": "valid", "task_id": wf}
    if wf == "ops-media-podcast-id3-chapter-map":
        cm, dm = _csv_items(fields["chapters_ms"]), fields["dur_ms"]
        if not cm or not _is_int(dm) or dm <= 0:
            return _fail(wf)
        ts = []
        for c in cm:
            if not re.fullmatch(r"[0-9]+", c):
                return _fail(wf)
            ts.append(int(c))
        ok = all(t <= dm for t in ts) and ts == sorted(ts)
        return {"bounds_ok": ok, "chap_cnt": len(ts), "status": "valid", "task_id": wf}
    if wf == "ops-media-audio-clipping-audit":
        cs, ts = fields["clipped_samples"], fields["total_samples"]
        if not _is_int(cs) or not _is_int(ts) or ts <= 0 or cs < 0 or cs > ts:
            return _fail(wf)
        return {"clip_cnt": cs, "clip_free": cs == 0, "status": "valid", "task_id": wf}
    if wf == "ops-media-hls-m3u8-variant-lint":
        td, ms = fields["target_dur"], fields["max_seg"]
        if not _is_int(td) or not _is_int(ms) or td <= 0 or ms <= 0:
            return _fail(wf)
        return {"dur_headroom": td - ms, "hls_ok": ms <= td, "status": "valid", "task_id": wf}
    if wf == "ops-media-frame-rate-conform-check":
        fl = _csv_items(fields["fps_list"])
        if not fl:
            return _fail(wf)
        u = len(set(fl))
        return {"mixed_fps": u > 1, "status": "valid", "task_id": wf, "unique_fps": u}
    if wf == "ops-media-rss-enclosure-head-qa":
        rb, cb = fields["rss_bytes"], fields["cdn_bytes"]
        if not _is_int(rb) or not _is_int(cb) or rb <= 0 or cb <= 0:
            return _fail(wf)
        d = cb - rb
        return {"byte_delta": d, "size_match": d == 0, "status": "valid", "task_id": wf}
    if wf == "ops-media-audiobook-retail-sample":
        ss, ms = fields["sample_sec"], fields["max_sec"]
        if not _is_int(ss) or not _is_int(ms) or ss <= 0 or ms <= 0:
            return _fail(wf)
        return {"over_sec": max(0, ss - ms), "sample_ok": ss <= ms, "status": "valid", "task_id": wf}
    if wf == "ops-media-srt-speaker-prefix-norm":
        tg, rs = _csv_items(fields["tags"]), _csv_items(fields["roster"])
        if not tg or not rs:
            return _fail(wf)
        unk = len(set(tg) - set(rs))
        return {"roster_ok": unk == 0, "status": "valid", "task_id": wf, "unknown_tags": unk}
    if wf == "ops-media-podcast-transcript-diff":
        tm, gl = _csv_items(fields["terms"]), _csv_items(fields["glossary"])
        if not tm or not gl:
            return _fail(wf)
        gs = set(gl)
        bad = len([x for x in tm if x not in gs])
        return {"clean_terms": len(tm) - bad, "status": "valid", "task_id": wf, "typo_cnt": bad}
    if wf == "ops-media-zine-page-pad-four":
        pg = fields["pages"]
        if not _is_int(pg) or pg <= 0:
            return _fail(wf)
        rem = pg % 4
        add = 0 if rem == 0 else (4 - rem)
        return {"blanks_add": add, "padded_pages": pg + add, "status": "valid", "task_id": wf}
    if wf == "ops-media-audio-dc-offset-check":
        dc, mx = fields["dc_ppm"], fields["max_ppm"]
        if not _is_int(dc) or not _is_int(mx) or mx <= 0:
            return _fail(wf)
        ap = abs(dc)
        return {"abs_ppm": ap, "dc_ok": ap <= mx, "status": "valid", "task_id": wf}
    if wf == "ops-media-podcast-guest-clip-cut":
        st, en = fields["start_sec"], fields["end_sec"]
        if not _is_int(st) or not _is_int(en) or st < 0 or en <= st:
            return _fail(wf)
        dur = en - st
        return {"clip_sec": dur, "status": "valid", "task_id": wf, "under_60s": dur <= 60}

    return _fail(wf, "bad_shape")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    try:
        if len(args) >= 2 and args[0] == "--input":
            raw = Path(args[1]).read_text(encoding="utf-8")
        elif len(args) == 1 and args[0] != "-":
            raw = Path(args[0]).read_text(encoding="utf-8")
        else:
            raw = sys.stdin.read()
        if not raw.strip():
            raise ValueError("FIX: empty input")
        data = json.loads(raw)
        if not isinstance(data, dict) or not data:
            raise ValueError("FIX: input must be a non-empty JSON object")
        res = render_payload(data)
    except Exception as exc:
        msg = str(exc)
        if not msg.startswith("FIX:"):
            msg = f"FIX: invalid JSON input ({msg})"
        print(msg, file=sys.stderr)
        return 1
    print(json.dumps(res, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
