#!/usr/bin/env python3
"""Compute geotags, workbook diagnostics, archive plans, Anki notes and serial ranges."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
from typing import Any

TASKS = (
    "std-photo-burst-gps-geotag-join",
    "std-spreadsheet-workbook-audit",
    "std-podcast-feed-archive-plan",
    "std-anki-apkg-deck-tag-normalize",
    "std-niso-ansi-z39-71-holdings",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "photo_geotag": "std-photo-burst-gps-geotag-join",
    "sheet_audit": "std-spreadsheet-workbook-audit",
    "podcast_plan": "std-podcast-feed-archive-plan",
    "anki_clean": "std-anki-apkg-deck-tag-normalize",
    "serial_holdings": "std-niso-ansi-z39-71-holdings",
}

_TS_RE = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]{1,9})?([Zz]|([+-])([0-9]{2}):([0-9]{2}))$"
)
_ISO_DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")
_ERR_LIT_RE = re.compile(r"#(REF!|NAME\?|VALUE!|DIV/0!)", re.IGNORECASE | re.ASCII)
_EXT_LINK_RE = re.compile(r"\[[^\[\]]+\][^!+\-*/(),\[\]]*!")


def _deny(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _sloads(text: str) -> Any:
    def _hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("duplicate JSON key")
            out[k] = v
        return out

    return json.loads(text, parse_constant=_deny, object_pairs_hook=_hook)


def _int(v: Any) -> int | None:
    return v if (isinstance(v, int) and not isinstance(v, bool)) else None


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        f = float(v)
    except OverflowError:
        return None
    return f if math.isfinite(f) else None


def _err(tid: str, status: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": status, "task_id": tid}


def _z0(v: float) -> float:
    return 0.0 if v == 0.0 else v


def _parse_utc(s: Any) -> int | None:
    if not isinstance(s, str):
        return None
    m = _TS_RE.match(s.strip())
    if not m:
        return None
    try:
        if m.group(7) in ("Z", "z"):
            tz = timezone.utc
        else:
            sg = 1 if m.group(8) == "+" else -1
            oh, om = int(m.group(9)), int(m.group(10))
            if oh > 23 or om > 59:
                return None
            tz = timezone(timedelta(hours=sg * oh, minutes=sg * om))
        utc = datetime(
            int(m.group(1)), int(m.group(2)), int(m.group(3)),
            int(m.group(4)), int(m.group(5)), int(m.group(6)), tzinfo=tz,
        ).astimezone(timezone.utc)
        # Preserve up to nine decimal places, including times before 1970.
        fraction = s.strip()[19:m.start(7)].lstrip(".")
        nanos = int(fraction.ljust(9, "0"))
        seconds = utc.toordinal() * 86400 + utc.hour * 3600 + utc.minute * 60 + utc.second
        return seconds * 1_000_000_000 + nanos
    except (ValueError, OverflowError):
        return None


def _safe_path(name: str) -> bool:
    return (name.lower().endswith(".mp3") and "\\" not in name and ":" not in name
            and all(p and p == p.strip() and p not in (".", "..") for p in name.split("/"))
            and all(ord(ch) >= 32 and ord(ch) != 127 for ch in name))


# Restrict replacement to actual attributes of simple start tags. Quoted
# attribute values may contain spaces, angle brackets or the word style.
_TAG = re.compile(r"""<[A-Za-z][\w:-]*(?:[^<>"']|"[^"]*"|'[^']*')*>""")
_ATTR = re.compile(r"""\s+([^\s"'<>/=]+)(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'=<>\x60]+))?""")


def _clean_markup(text: str) -> str:
    def clean_tag(tag: re.Match[str]) -> str:
        return _ATTR.sub(lambda a: "" if a[1].lower() == "style" else a[0], tag[0])
    return _TAG.sub(clean_tag, text)


def _cell(token: str, home: str = "") -> tuple[str, str] | None:
    sheet, sep, addr = token.rpartition("!")
    if not sep:
        sheet = home
    if sheet.startswith("'") and sheet.endswith("'"):
        sheet = sheet[1:-1].replace("''", "'")
    m = re.fullmatch(r"\$?([a-zA-Z]{1,3})\$?([1-9][0-9]{0,6})", addr)
    if not sheet or not m:
        return None
    column = m[1].upper()
    if (len(column) == 3 and column > "XFD") or int(m[2]) > 1048576:
        return None
    return sheet.casefold(), column + m[2]


def _formula_tokens(formula: str) -> str | None:
    # Strip Excel double-quoted strings (including doubled internal quotes).
    if formula.count('"') % 2:
        return None
    return re.sub(r'"[^"]*"', ' ', formula)
def _parse_iso_date(s: Any) -> date | None:
    if not isinstance(s, str):
        return None
    m = _ISO_DATE_RE.match(s.strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


# std-photo-burst-gps-geotag-join
def _t_photo_geotag(raw: str) -> dict[str, Any]:
    tid = "std-photo-burst-gps-geotag-join"
    sp = _sloads(raw).get("photo_geotag")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    trk, photos = sp.get("trackpoints"), sp.get("photos")
    max_gap = _num(sp.get("max_gap_seconds", 300.0))
    if trk is None or photos is None or trk == [] or photos == []:
        return _err(tid, "needs_more_data", "EMPTY_INPUT")
    if not isinstance(trk, list) or not isinstance(photos, list) or max_gap is None or max_gap < 0.0:
        return _err(tid, "invalid", "BAD_GEOTAG_SPEC")
    pts: list[tuple[int, float, float, float]] = []
    for p in trk:
        if not isinstance(p, dict):
            return _err(tid, "invalid", "BAD_GEOTAG_SPEC")
        dt = _parse_utc(p.get("time"))
        lat, lon, ele = _num(p.get("lat")), _num(p.get("lon")), _num(p.get("ele", 0.0))
        if dt is None or lat is None or lon is None or ele is None or not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
            return _err(tid, "invalid", "BAD_TRACKPOINT")
        pts.append((dt, lat, lon, ele))
    pts.sort(key=lambda x: x[0])
    for i in range(1, len(pts)):
        if pts[i][0] <= pts[i - 1][0]:
            return _err(tid, "invalid", "DUPLICATE_TRACKPOINT_TIME")
    results: list[dict[str, Any]] = []
    matched = 0
    photo_ids: set[str] = set()
    for ph in photos:
        if not isinstance(ph, dict):
            return _err(tid, "invalid", "BAD_GEOTAG_SPEC")
        fid = ph.get("id")
        dt = _parse_utc(ph.get("time"))
        if not isinstance(fid, str) or not fid.strip() or dt is None:
            return _err(tid, "invalid", "BAD_PHOTO")
        if fid in photo_ids:
            return _err(tid, "invalid", "BAD_PHOTO")
        photo_ids.add(fid)
        ts = dt
        if ts < pts[0][0] or ts > pts[-1][0]:
            results.append({"id": fid, "reason": "OUT_OF_TRACK_RANGE", "tagged": False})
            continue
        # Find bracketing segment
        lo, hi = 0, len(pts) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if pts[mid][0] < ts:
                lo = mid + 1
            else:
                hi = mid
        if pts[hi][0] == ts:
            _, lat, lon, ele = pts[hi]
            matched += 1
            results.append({"ele": _z0(round(ele, 2)), "id": fid, "lat": _z0(round(lat, 6)), "lon": _z0(round(lon, 6)), "tagged": True})
            continue
        t0, la0, lo0, e0 = pts[hi - 1]
        t1, la1, lo1, e1 = pts[hi]
        gap = t1 - t0
        if gap / 1_000_000_000 > max_gap:
            results.append({"id": fid, "reason": "GAP_EXCEEDED", "tagged": False})
            continue
        frac = (ts - t0) / gap
        lat = la0 + frac * (la1 - la0)
        dlon = lo1 - lo0
        if dlon > 180.0:
            dlon -= 360.0
        elif dlon < -180.0:
            dlon += 360.0
        lon = lo0 + frac * dlon
        if lon > 180.0:
            lon -= 360.0
        elif lon < -180.0:
            lon += 360.0
        ele = (1.0 - frac) * e0 + frac * e1 if (e0 < 0) != (e1 < 0) else e0 + frac * (e1 - e0)
        matched += 1
        results.append({"ele": _z0(round(ele, 2)), "id": fid, "lat": _z0(round(lat, 6)), "lon": _z0(round(lon, 6)), "tagged": True})
    results.sort(key=lambda x: x["id"])
    return {
        "photo_count": len(results),
        "results": results,
        "status": "valid",
        "tagged_count": matched,
        "task_id": tid,
        "untagged_count": len(results) - matched,
    }


# std-spreadsheet-workbook-audit
def _t_sheet_audit(raw: str) -> dict[str, Any]:
    tid = "std-spreadsheet-workbook-audit"
    sp = _sloads(raw).get("sheet_audit")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    sheets, cells = sp.get("sheets"), sp.get("cells")
    if sheets is None or cells is None or sheets == [] or cells == []:
        return _err(tid, "needs_more_data", "EMPTY_WORKBOOK")
    if not isinstance(sheets, list) or not all(isinstance(s, str) and s.strip() for s in sheets) or not isinstance(cells, list):
        return _err(tid, "invalid", "BAD_SHEET_SPEC")
    sheet_set = {name.casefold() for name in sheets}
    if len(sheet_set) != len(sheets):
        return _err(tid, "invalid", "BAD_SHEET_SPEC")
    error_cells: list[dict[str, str]] = []
    ext_links: list[str] = []
    bad_sheets: list[str] = []
    deps: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for c in cells:
        if not isinstance(c, dict):
            return _err(tid, "invalid", "BAD_SHEET_SPEC")
        ref, formula, refs = c.get("ref"), c.get("formula", ""), c.get("refs", [])
        if (
            not isinstance(ref, str) or "!" not in ref
            or not isinstance(formula, str)
            or not isinstance(refs, list) or not all(isinstance(r, str) for r in refs)
        ):
            return _err(tid, "invalid", "BAD_CELL")
        key = _cell(ref)
        formula = _formula_tokens(formula)
        if not key or key[0] not in sheet_set or key in deps or formula is None:
            return _err(tid, "invalid", "BAD_CELL")
        deps[key] = set()
        for dep in refs:
            target = _cell(dep, key[0])
            if not target:
                return _err(tid, "invalid", "BAD_CELL")
            if target[0] not in sheet_set:
                bad_sheets.append(ref)
            deps[key].add(target)
        m_err = _ERR_LIT_RE.search(formula)
        if m_err:
            error_cells.append({"error": "#" + m_err.group(1).upper(), "ref": ref})
        if _EXT_LINK_RE.search(formula):
            ext_links.append(ref)
    # Cycle detection among known formula cells via Kahn
    indeg = {k: 0 for k in deps}
    adj = {k: [] for k in deps}
    for u, rlist in deps.items():
        for v in rlist:
            if v in deps:
                adj[v].append(u)
                indeg[u] += 1
    q = sorted(k for k, v in indeg.items() if v == 0)
    vis = 0
    while q:
        u = q.pop()
        vis += 1
        for nxt in adj[u]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                q.append(nxt)
    has_cycle = vis != len(deps)
    issues: list[str] = []
    if error_cells:
        issues.append("FORMULA_ERRORS")
    if ext_links:
        issues.append("EXTERNAL_LINKS")
    if bad_sheets:
        issues.append("UNKNOWN_SHEET_REF")
    if has_cycle:
        issues.append("CIRCULAR_REFERENCE")
    error_cells.sort(key=lambda x: x["ref"])
    return {
        "cell_count": len(deps),
        "compliant": len(issues) == 0,
        "error_cells": error_cells,
        "external_link_cells": sorted(set(ext_links)),
        "has_cycle": has_cycle,
        "issues": sorted(issues),
        "status": "valid",
        "task_id": tid,
        "unknown_sheet_cells": sorted(set(bad_sheets)),
    }


# std-podcast-feed-archive-plan
def _slugify(title: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", title.strip()).strip("-")
    return s or "episode"


def _t_podcast_plan(raw: str) -> dict[str, Any]:
    tid = "std-podcast-feed-archive-plan"
    sp = _sloads(raw).get("podcast_plan")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    eps, local = sp.get("episodes"), sp.get("local_files")
    if eps is None or local is None or eps == []:
        return _err(tid, "needs_more_data", "EMPTY_FEED")
    if not isinstance(eps, list) or not isinstance(local, list):
        return _err(tid, "invalid", "BAD_PODCAST_SPEC")
    local_by_guid: dict[str, str] = {}
    occupied: dict[str, str] = {}
    for lf in local:
        if not isinstance(lf, dict):
            return _err(tid, "invalid", "BAD_PODCAST_SPEC")
        gd, fn = lf.get("guid"), lf.get("filename")
        if not isinstance(gd, str) or not gd.strip() or not isinstance(fn, str) or not fn.strip() or gd in local_by_guid:
            return _err(tid, "invalid", "BAD_PODCAST_SPEC")
        if not _safe_path(fn) or fn.casefold() in occupied or gd.strip() != gd:
            return _err(tid, "invalid", "BAD_PODCAST_SPEC")
        occupied[fn.casefold()] = gd
        local_by_guid[gd] = fn
    seen_guids: set[str] = set()
    used_targets: set[str] = set()
    missing: list[str] = []
    renames: list[dict[str, str]] = []
    for ep in eps:
        if not isinstance(ep, dict):
            return _err(tid, "invalid", "BAD_PODCAST_SPEC")
        gd, ttl, pd = ep.get("guid"), ep.get("title"), _parse_iso_date(ep.get("pub_date"))
        if not isinstance(gd, str) or not gd.strip() or gd.strip() != gd or gd in seen_guids or not isinstance(ttl, str) or not ttl.strip() or pd is None:
            return _err(tid, "invalid", "BAD_PODCAST_SPEC")
        seen_guids.add(gd)
        base = f"{pd.isoformat()}_{_slugify(ttl)}"
        target = f"{base}.mp3"
        k = 2
        while target.casefold() in used_targets or occupied.get(target.casefold(), gd) != gd:
            target = f"{base}-{k}.mp3"
            k += 1
        if len(target) > 255:
            return _err(tid, "invalid", "BAD_PODCAST_SPEC")
        used_targets.add(target.casefold())
        if gd not in local_by_guid:
            missing.append(gd)
        elif local_by_guid[gd] != target:
            renames.append({"from": local_by_guid[gd], "guid": gd, "to": target})
    renames.sort(key=lambda x: x["guid"])
    return {
        "episode_count": len(seen_guids),
        "missing_guids": sorted(missing),
        "rename_plan": renames,
        "status": "valid",
        "task_id": tid,
    }


# std-anki-apkg-deck-tag-normalize
def _t_anki_clean(raw: str) -> dict[str, Any]:
    tid = "std-anki-apkg-deck-tag-normalize"
    sp = _sloads(raw).get("anki_clean")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    tsv = sp.get("tsv_text")
    if tsv is None or (isinstance(tsv, str) and not tsv.strip(" \r\n")):
        return _err(tid, "needs_more_data", "EMPTY_TSV")
    if not isinstance(tsv, str):
        return _err(tid, "invalid", "BAD_ANKI_TSV")
    lines = [ln for ln in tsv.splitlines() if ln != ""]
    if not lines:
        return _err(tid, "needs_more_data", "EMPTY_TSV")
    notes: list[dict[str, Any]] = []
    front_rows: dict[str, list[int]] = {}
    for idx, ln in enumerate(lines, start=1):
        parts = ln.split("\t")
        if len(parts) != 3:
            return _err(tid, "invalid", "BAD_COLUMN_COUNT")
        front = _clean_markup(parts[0]).strip()
        back = _clean_markup(parts[1]).strip()
        if not front:
            return _err(tid, "invalid", "BAD_ANKI_TSV")
        raw_tags = parts[2].strip().split()
        norm_tags: set[str] = set()
        for tg in raw_tags:
            segs = [s.strip().lower() for s in tg.split("::") if s.strip()]
            if segs:
                norm_tags.add("::".join(segs))
        fkey = " ".join(front.lower().split())
        front_rows.setdefault(fkey, []).append(idx)
        notes.append({"back": back, "front": front, "row": idx, "tags": sorted(norm_tags)})
    dup_fronts = list(
        {"front_key": fk, "rows": rws} for fk, rws in sorted(front_rows.items()) if len(rws) > 1
    )
    return {
        "duplicate_fronts": dup_fronts,
        "has_duplicates": len(dup_fronts) > 0,
        "note_count": len(notes),
        "notes": notes,
        "status": "valid",
        "task_id": tid,
    }


# std-niso-ansi-z39-71-holdings
def _t_serial_holdings(raw: str) -> dict[str, Any]:
    tid = "std-niso-ansi-z39-71-holdings"
    sp = _sloads(raw).get("serial_holdings")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    spec = sp.get("spec")
    if spec is None or (isinstance(spec, str) and not spec.strip()):
        return _err(tid, "needs_more_data", "MISSING_HOLDINGS")
    if not isinstance(spec, str):
        return _err(tid, "invalid", "BAD_HOLDINGS")
    if any(not part.strip() for part in spec.split(",")):
        return _err(tid, "invalid", "BAD_HOLDINGS")
    segs = [s.strip() for s in spec.split(",") if s.strip()]
    if not segs:
        return _err(tid, "needs_more_data", "MISSING_HOLDINGS")
    prefix: str | None = None
    intervals: list[tuple[int, int]] = []
    for seg in segs:
        m = re.match(r"^(v\.)?([0-9]{1,12})(?:\s*-\s*(v\.)?([0-9]{1,12}))?$", seg)
        if not m:
            return _err(tid, "invalid", "BAD_HOLDINGS")
        p1, n1_s, p2, n2_s = m.group(1) or "", m.group(2), m.group(3), m.group(4)
        if p2 is not None and p2 != p1:
            return _err(tid, "invalid", "BAD_HOLDINGS")
        if prefix is None:
            prefix = p1
        elif p1 != prefix:
            return _err(tid, "invalid", "MIXED_UNITS")
        a = int(n1_s)
        b = int(n2_s) if n2_s is not None else a
        if a < 1 or b < a:
            return _err(tid, "invalid", "BAD_HOLDINGS")
        intervals.append((a, b))
    intervals.sort()
    merged: list[list[int]] = []
    for a, b in intervals:
        if not merged or a > merged[-1][1] + 1:
            merged.append([a, b])
        else:
            merged[-1][1] = max(merged[-1][1], b)
    gaps: list[list[int]] = []
    for i in range(len(merged) - 1):
        gaps.append([merged[i][1] + 1, merged[i + 1][0] - 1])
    tot_cov = sum(b - a + 1 for a, b in merged)
    tot_mis = sum(b - a + 1 for a, b in gaps)
    return {
        "covered_ranges": merged,
        "missing_ranges": gaps,
        "status": "valid",
        "task_id": tid,
        "total_covered": tot_cov,
        "total_missing": tot_mis,
        "unit": "volume" if prefix == "v." else "year_or_issue",
    }


HANDLERS = {
    "std-photo-burst-gps-geotag-join": _t_photo_geotag,
    "std-spreadsheet-workbook-audit": _t_sheet_audit,
    "std-podcast-feed-archive-plan": _t_podcast_plan,
    "std-anki-apkg-deck-tag-normalize": _t_anki_clean,
    "std-niso-ansi-z39-71-holdings": _t_serial_holdings,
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
    tid = req.get("task_id")
    inp = req.get("input")
    if not isinstance(tid, str) or tid not in TASK_SET:
        raise ValueError("unknown task_id")
    if not isinstance(inp, dict) or len(inp) != 1:
        raise ValueError("input must be a single-key JSON object")
    only_key = next(iter(inp.keys()))
    if KEY_TO_TASK.get(only_key) != tid:
        raise ValueError("input top-level key does not match task_id")
    raw = json.dumps(inp, separators=(",", ":"), ensure_ascii=False)
    return json.dumps(compute_for_input(tid, raw), sort_keys=True, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    try:
        print(render(Path(args.input).read_text(encoding="utf-8")))
        return 0
    except ValueError as exc:
        print(f"FIX: {exc}")
        return 1
    except Exception as exc:
        print(f"FIX: render error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
