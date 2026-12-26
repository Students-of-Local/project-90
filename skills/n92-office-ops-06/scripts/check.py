#!/usr/bin/env python3
"""Independent clean-room verifier for n92-office-ops-06 (zero AST dups with render.py)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_TO_WF: dict[str, str] = {
    "Security policy Markdown headings vs SOC2/ISO controls to coverage JSON": "ops-docs-policy-compliance-map",
    "Static docs HTML DOM dump to single-h1, heading-order & ARIA landmark QA": "ops-docs-html-heading-outline",
    "MkDocs/Docusaurus/GitHub callout blocks to unclosed & type-enum lint": "ops-docs-markdown-admonition-lint",
    "Prompt-template Markdown library to YAML schema & var-match audit": "ops-docs-prompt-library-schema",
    "SRT subtitle file to overlapping timecode, sequence & duration bounds QA": "ops-media-srt-overlap-gap-lint",
    "ASS/SSA subtitle script to undefined style, brace-tag & collision QA": "ops-media-ass-style-tag-audit",
    "Raw diarized ASR transcript to merged speaker turns & monotonic cues": "ops-media-transcript-diarize-clean",
    "ffmpeg silencedetect log + clip duration to keep-interval concat list": "ops-media-silence-trim-cutlist",
    "Batch episode ebur128 JSON stats to -16/-19 LUFS & -1.0 dBTP pass/fail": "ops-media-lufs-truepeak-qa",
    "Podcast chapter CSV + MP3 duration ms to ID3v2 CHAP/CTOC frame spec": "ops-media-podcast-id3-chapter-map",
    "ffmpeg astats channel dump to 0dBFS clipping, silence & phase audit": "ops-media-audio-clipping-audit",
    "HLS master & media .m3u8 playlists to targetduration & codec QA JSON": "ops-media-hls-m3u8-variant-lint",
    "Multi-cam shoot ffprobe JSON dump to mixed-FPS & VFR conform report": "ops-media-frame-rate-conform-check",
    "Podcast RSS XML enclosures vs CDN file byte-sizes to length-drift QA": "ops-media-rss-enclosure-head-qa",
    "Audiobook chapter timings + retail rules to <=5-minute sample cutlist": "ops-media-audiobook-retail-sample",
    "Caption SRT with variant speaker tags to canonical roster prefix SRT": "ops-media-srt-speaker-prefix-norm",
    "Raw ASR episode transcript vs glossary to proper-noun spelling fix log": "ops-media-podcast-transcript-diff",
    "Booklet PDF page-count manifest to signature-4 padding & creep calc": "ops-media-zine-page-pad-four",
    "Mic track astats dump to DC bias, asymmetric headroom & noise-floor QA": "ops-media-audio-dc-offset-check",
    "Podcast transcript + highlight timestamps to <=60s social clip cutlist": "ops-media-podcast-guest-clip-cut"
}

WF_REQ: dict[str, tuple[str, ...]] = {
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

_HEAD_RX = re.compile(r"^(?:Subject:|Ticket:|Work Request:|Example Intake:|Memo\s*-)\s*(.+)$")
_INT_RX = re.compile(r"^-?[0-9]+$")
_DT_RX = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")


def _strict_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)


def _split_records(val: Any, width: int) -> list[tuple[str, ...]] | None:
    if type(val) is not str or not val.strip() or _has_ctrl(val):
        return None
    acc: list[tuple[str, ...]] = []
    for seg in val.split("|"):
        item = seg.strip()
        if not item:
            return None
        toks = [z.strip() for z in item.split(":")]
        if len(toks) != width or any(not z for z in toks):
            return None
        acc.append(tuple(toks))
    return acc if acc else None


def _split_csv(val: Any) -> list[str] | None:
    if type(val) is not str or not val.strip() or _has_ctrl(val):
        return None
    items = [z.strip() for z in val.split(",")]
    if not items or any(not z for z in items):
        return None
    return items


def _to_ordinal(val: Any) -> int | None:
    if type(val) is not str or _has_ctrl(val):
        return None
    m = _DT_RX.fullmatch(val.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _parse_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        hm = _HEAD_RX.match(line)
        if hm:
            if not header_seen:
                wf = TITLE_TO_WF.get(hm.group(1).strip())
                header_seen = True
            continue
        if not header_seen:
            continue
        if line.startswith("- ") and ":" in line[2:]:
            k, rv = line[2:].split(":", 1)
            k = k.strip()
            v = rv.strip()
            if not k:
                continue
            if v == "":
                bullets[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                bullets[k] = v[1:-1]
            elif v in ("true", "false"):
                bullets[k] = (v == "true")
            elif v == "null":
                bullets[k] = None
            elif _INT_RX.fullmatch(v):
                bullets[k] = int(v)
            else:
                bullets[k] = v
    return wf, bullets


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


_CALLOUT_SET = frozenset(("note", "warning", "tip", "important", "caution"))


def _verify_compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in WF_REQ:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    need = WF_REQ[wf]
    if any(k not in need for k in f):
        return _inv(wf)
    miss = sorted(k for k in need if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "ops-docs-policy-compliance-map":
        ct, cv = _split_csv(f["controls"]), _split_csv(f["covered"])
        if not ct or not cv:
            return _inv(wf)
        cs, vs = set(ct), set(cv)
        h = len(cs & vs)
        return {"coverage_pct": (h * 100) // len(cs), "gap_cnt": len(cs - vs), "status": "valid", "task_id": wf}
    if wf == "ops-docs-html-heading-outline":
        ls = _split_csv(f["levels"])
        if not ls:
            return _inv(wf)
        ns = []
        for x in ls:
            if not re.fullmatch(r"[1-6]", x):
                return _inv(wf)
            ns.append(int(x))
        h1 = len([n for n in ns if n == 1])
        sk = any(ns[i] > ns[i - 1] + 1 for i in range(1, len(ns)))
        return {"h1_cnt": h1, "outline_ok": h1 == 1 and not sk, "status": "valid", "task_id": wf}
    if wf == "ops-docs-markdown-admonition-lint":
        bt, cl = f["block_type"], f["closed"]
        if type(bt) is not str or bt not in _CALLOUT_SET or type(cl) is not bool:
            return _inv(wf)
        return {"admon_kind": bt, "admon_ok": cl, "status": "valid", "task_id": wf}
    if wf == "ops-docs-prompt-library-schema":
        dv, uv = _split_csv(f["declared_vars"]), _split_csv(f["used_vars"])
        if not dv or not uv:
            return _inv(wf)
        m = len(set(uv) - set(dv))
        return {"missing_vars": m, "schema_ok": m == 0, "status": "valid", "task_id": wf}
    if wf == "ops-media-srt-overlap-gap-lint":
        cs = _split_records(f["cues"], 2)
        if not cs:
            return _inv(wf)
        iv = []
        for a, b in cs:
            if not re.fullmatch(r"[0-9]+", a) or not re.fullmatch(r"[0-9]+", b):
                return _inv(wf)
            s, e = int(a), int(b)
            if e <= s:
                return _inv(wf)
            iv.append((s, e))
        iv.sort()
        ov = 0
        max_end = iv[0][1]
        for s, e in iv[1:]:
            if s < max_end:
                ov += 1
            if e > max_end:
                max_end = e
        return {"cue_cnt": len(iv), "overlap_cnt": ov, "status": "valid", "task_id": wf}
    if wf == "ops-media-ass-style-tag-audit":
        ds, us = _split_csv(f["defined_styles"]), _split_csv(f["used_styles"])
        if not ds or not us:
            return _inv(wf)
        u = len(set(us) - set(ds))
        return {"ass_ok": u == 0, "status": "valid", "task_id": wf, "undef_styles": u}
    if wf == "ops-media-transcript-diarize-clean":
        sp = _split_csv(f["speakers"])
        if not sp:
            return _inv(wf)
        mg = 1
        for i in range(1, len(sp)):
            if sp[i] != sp[i - 1]:
                mg += 1
        return {"merged_turns": mg, "raw_turns": len(sp), "status": "valid", "task_id": wf}
    if wf == "ops-media-silence-trim-cutlist":
        ts, ss = f["total_sec"], f["silence_sec"]
        if type(ts) is not int or type(ss) is not int or ts <= 0 or ss < 0 or ss > ts:
            return _inv(wf)
        return {"keep_sec": ts - ss, "status": "valid", "task_id": wf, "trim_pct": (ss * 100) // ts}
    if wf == "ops-media-lufs-truepeak-qa":
        lf, pk = f["lufs_tenths"], f["peak_tenths"]
        if type(lf) is not int or type(pk) is not int:
            return _inv(wf)
        return {"loudness_ok": -200 <= lf <= -150, "peak_ok": pk <= -10, "status": "valid", "task_id": wf}
    if wf == "ops-media-podcast-id3-chapter-map":
        cm, dm = _split_csv(f["chapters_ms"]), f["dur_ms"]
        if not cm or type(dm) is not int or dm <= 0:
            return _inv(wf)
        ts = []
        for c in cm:
            if not re.fullmatch(r"[0-9]+", c):
                return _inv(wf)
            ts.append(int(c))
        ok = all(t <= dm for t in ts) and all(ts[i] >= ts[i - 1] for i in range(1, len(ts)))
        return {"bounds_ok": ok, "chap_cnt": len(ts), "status": "valid", "task_id": wf}
    if wf == "ops-media-audio-clipping-audit":
        cs, ts = f["clipped_samples"], f["total_samples"]
        if type(cs) is not int or type(ts) is not int or ts <= 0 or cs < 0 or cs > ts:
            return _inv(wf)
        return {"clip_cnt": cs, "clip_free": cs == 0, "status": "valid", "task_id": wf}
    if wf == "ops-media-hls-m3u8-variant-lint":
        td, ms = f["target_dur"], f["max_seg"]
        if type(td) is not int or type(ms) is not int or td <= 0 or ms <= 0:
            return _inv(wf)
        return {"dur_headroom": td - ms, "hls_ok": ms <= td, "status": "valid", "task_id": wf}
    if wf == "ops-media-frame-rate-conform-check":
        fl = _split_csv(f["fps_list"])
        if not fl:
            return _inv(wf)
        u = len(set(fl))
        return {"mixed_fps": u > 1, "status": "valid", "task_id": wf, "unique_fps": u}
    if wf == "ops-media-rss-enclosure-head-qa":
        rb, cb = f["rss_bytes"], f["cdn_bytes"]
        if type(rb) is not int or type(cb) is not int or rb <= 0 or cb <= 0:
            return _inv(wf)
        d = cb - rb
        return {"byte_delta": d, "size_match": d == 0, "status": "valid", "task_id": wf}
    if wf == "ops-media-audiobook-retail-sample":
        ss, ms = f["sample_sec"], f["max_sec"]
        if type(ss) is not int or type(ms) is not int or ss <= 0 or ms <= 0:
            return _inv(wf)
        return {"over_sec": max(0, ss - ms), "sample_ok": ss <= ms, "status": "valid", "task_id": wf}
    if wf == "ops-media-srt-speaker-prefix-norm":
        tg, rs = _split_csv(f["tags"]), _split_csv(f["roster"])
        if not tg or not rs:
            return _inv(wf)
        u = len(set(tg) - set(rs))
        return {"roster_ok": u == 0, "status": "valid", "task_id": wf, "unknown_tags": u}
    if wf == "ops-media-podcast-transcript-diff":
        tm, gl = _split_csv(f["terms"]), _split_csv(f["glossary"])
        if not tm or not gl:
            return _inv(wf)
        gs = frozenset(gl)
        b = len([x for x in tm if x not in gs])
        return {"clean_terms": len(tm) - b, "status": "valid", "task_id": wf, "typo_cnt": b}
    if wf == "ops-media-zine-page-pad-four":
        pg = f["pages"]
        if type(pg) is not int or pg <= 0:
            return _inv(wf)
        r = pg & 3
        a = 0 if r == 0 else (4 - r)
        return {"blanks_add": a, "padded_pages": pg + a, "status": "valid", "task_id": wf}
    if wf == "ops-media-audio-dc-offset-check":
        dc, mx = f["dc_ppm"], f["max_ppm"]
        if type(dc) is not int or type(mx) is not int or mx <= 0:
            return _inv(wf)
        ap = -dc if dc < 0 else dc
        return {"abs_ppm": ap, "dc_ok": ap <= mx, "status": "valid", "task_id": wf}
    if wf == "ops-media-podcast-guest-clip-cut":
        st, en = f["start_sec"], f["end_sec"]
        if type(st) is not int or type(en) is not int or st < 0 or en <= st:
            return _inv(wf)
        d = en - st
        return {"clip_sec": d, "status": "valid", "task_id": wf, "under_60s": d <= 60}

    return _inv(wf, "bad_shape")


def _extract_input(case: Any) -> str:
    if isinstance(case, dict):
        return str(case.get("input", ""))
    return str(case or "")


def _format_pkeys(bullets: dict[str, Any]) -> str:
    return ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets))


def check_runtime(case: Any, output_text: str) -> list[str]:
    try:
        obj = json.loads(output_text)
    except Exception:
        return ["FIX: Output is not valid JSON. Emit one minified JSON object starting with { and ending with }."]
    if not isinstance(obj, dict) or not obj:
        return ["FIX: Output must be a non-empty JSON object matching SKILL.md."]
    memo = _extract_input(case)
    wf_exp, bullets = _parse_memo(memo)
    if wf_exp is None:
        return ["FIX: Memo header did not match any known workflow title."]

    if "workflow" in obj or "fields" in obj:
        if set(obj.keys()) != {"workflow", "fields"}:
            return ["FIX: Emit ONLY the two keys workflow and fields."]
        wf = obj.get("workflow")
        f = obj.get("fields")
        if wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if not isinstance(f, dict):
            return ["FIX: fields must be a JSON object."]
        extras = sorted(k for k in f if k not in bullets)
        if extras:
            return [
                f"FIX: EXTRA HALLUCINATED KEY! Remove {extras}. "
                f"Emit ONLY bullet key(s): [{_format_pkeys(bullets)}] verbatim."
            ]
        missing = sorted(k for k in bullets if k not in f)
        if missing:
            return [
                f"FIX: Missing bullet key(s): {missing}. "
                f"Emit ALL bullet key(s): [{_format_pkeys(bullets)}] verbatim "
                "(str -> ONE pair of JSON quotes even if digits-only, int -> bare number, bool -> true/false)."
            ]
        for k in sorted(bullets):
            if not _strict_equal(f[k], bullets[k]):
                return [
                    f"FIX: Wrong value or JSON type for key '{k}'. "
                    f"Expected {type(bullets[k]).__name__} matching bullet literally (no quotes on int/bool, single quotes on str)."
                ]
        return []

    if "status" in obj and "task_id" in obj:
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        expected = _verify_compute(wf_exp, bullets)
        if not _strict_equal(obj, expected):
            return [
                f"FIX: Do NOT compute, rename, or add extra keys. "
                f"Emit extraction JSON with ONLY bullet key(s): [{_format_pkeys(bullets)}] verbatim."
            ]
        return []

    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case, output_text)
    if rt_errs:
        return rt_errs
    if not isinstance(case, dict):
        return ["FIX: case must be a dict."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: case.expected missing."]
    obj = json.loads(output_text)
    if "workflow" in obj and "fields" in obj:
        computed = _verify_compute(obj["workflow"], obj["fields"])
    else:
        computed = obj
    if not _strict_equal(computed, expected):
        return [f"FIX: Computed result mismatch: got {computed!r}, expected {expected!r}."]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", default="")
    ap.add_argument("--output", default="")
    args = ap.parse_args(argv)
    phase = args.mode or args.phase or "grade"
    out = Path(args.output).read_text(encoding="utf-8") if args.output else sys.stdin.read()
    case_obj: Any = json.loads(Path(args.case).read_text(encoding="utf-8")) if args.case else {}
    errs = check_runtime(case_obj, out) if phase == "runtime" else check_grade(case_obj, out)
    if errs:
        for e in errs:
            print(e, file=sys.stderr)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
