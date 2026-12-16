#!/usr/bin/env python3
"""Verify geotags, workbook diagnostics, archive plans, Anki notes and serial ranges."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
from typing import Any

KEY_MAP = {
    "photo_geotag": "std-photo-burst-gps-geotag-join",
    "sheet_audit": "std-spreadsheet-workbook-audit",
    "podcast_plan": "std-podcast-feed-archive-plan",
    "anki_clean": "std-anki-apkg-deck-tag-normalize",
    "serial_holdings": "std-niso-ansi-z39-71-holdings",
}

TS_P = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]{1,9})?([Zz]|([+-])([0-9]{2}):([0-9]{2}))$"
)
ISO_P = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")
ERR_P = re.compile(r"#(REF!|NAME\?|VALUE!|DIV/0!)", re.IGNORECASE | re.ASCII)
EXT_P = re.compile(r"\[[^\[\]]+\][^!+\-*/(),\[\]]*!")


def _deny_c(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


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
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _inum(v: Any) -> int | None:
    return v if (isinstance(v, int) and not isinstance(v, bool)) else None


def _fnum(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        f = float(v)
    except OverflowError:
        return None
    return f if math.isfinite(f) else None


def _fail(tid: str, st: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": st, "task_id": tid}


def _z0(v: float) -> float:
    return 0.0 if v == 0.0 else v


def _utc(s: Any) -> int | None:
    if not isinstance(s, str):
        return None
    m = TS_P.match(s.strip())
    if not m:
        return None
    try:
        if m.group(7) in ("Z", "z"):
            tz = timezone.utc
        else:
            sg, oh, om = (1 if m.group(8) == "+" else -1), int(m.group(9)), int(m.group(10))
            if oh > 23 or om > 59:
                return None
            tz = timezone(timedelta(hours=sg * oh, minutes=sg * om))
        utc = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)), int(m.group(6)), tzinfo=tz).astimezone(timezone.utc)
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
def _isod(s: Any) -> date | None:
    if not isinstance(s, str):
        return None
    m = ISO_P.match(s.strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _eval(tid: str, raw: str) -> dict[str, Any]:
    obj = _jload(raw)
    if tid == "std-photo-burst-gps-geotag-join":
        sp = obj.get("photo_geotag")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        tk, ph, mg = sp.get("trackpoints"), sp.get("photos"), _fnum(sp.get("max_gap_seconds", 300.0))
        if tk is None or ph is None or tk == [] or ph == []:
            return _fail(tid, "needs_more_data", "EMPTY_INPUT")
        if not isinstance(tk, list) or not isinstance(ph, list) or mg is None or mg < 0:
            return _fail(tid, "invalid", "BAD_GEOTAG_SPEC")
        pts = []
        for p in tk:
            if not isinstance(p, dict):
                return _fail(tid, "invalid", "BAD_GEOTAG_SPEC")
            dt, la, lo, el = _utc(p.get("time")), _fnum(p.get("lat")), _fnum(p.get("lon")), _fnum(p.get("ele", 0.0))
            if dt is None or la is None or lo is None or el is None or not (-90 <= la <= 90) or not (-180 <= lo <= 180):
                return _fail(tid, "invalid", "BAD_TRACKPOINT")
            pts.append((dt, la, lo, el))
        pts.sort(key=lambda x: x[0])
        if any(pts[i][0] <= pts[i - 1][0] for i in range(1, len(pts))):
            return _fail(tid, "invalid", "DUPLICATE_TRACKPOINT_TIME")
        res, mt = [], 0
        identifiers = set()
        for p in ph:
            if not isinstance(p, dict):
                return _fail(tid, "invalid", "BAD_GEOTAG_SPEC")
            fi, dt = p.get("id"), _utc(p.get("time"))
            if not isinstance(fi, str) or not fi.strip() or dt is None:
                return _fail(tid, "invalid", "BAD_PHOTO")
            if fi in identifiers:
                return _fail(tid, "invalid", "BAD_PHOTO")
            identifiers.add(fi)
            ts = dt
            if ts < pts[0][0] or ts > pts[-1][0]:
                res.append({"id": fi, "reason": "OUT_OF_TRACK_RANGE", "tagged": False})
                continue
            hi = next(i for i, x in enumerate(pts) if x[0] >= ts)
            if pts[hi][0] == ts:
                _, la, lo, el = pts[hi]
                mt += 1
                res.append({"ele": _z0(round(el, 2)), "id": fi, "lat": _z0(round(la, 6)), "lon": _z0(round(lo, 6)), "tagged": True})
                continue
            t0, la0, lo0, e0 = pts[hi - 1]
            t1, la1, lo1, e1 = pts[hi]
            if (t1 - t0) / 1_000_000_000 > mg:
                res.append({"id": fi, "reason": "GAP_EXCEEDED", "tagged": False})
                continue
            fr = (ts - t0) / (t1 - t0)
            dl = lo1 - lo0
            if dl > 180:
                dl -= 360
            elif dl < -180:
                dl += 360
            lo = lo0 + fr * dl
            if lo > 180:
                lo -= 360
            elif lo < -180:
                lo += 360
            mt += 1
            elevation = e0 + fr * (e1 - e0) if (e0 < 0) == (e1 < 0) else e0 * (1.0 - fr) + e1 * fr
            res.append({"ele": _z0(round(elevation, 2)), "id": fi, "lat": _z0(round(la0 + fr * (la1 - la0), 6)), "lon": _z0(round(lo, 6)), "tagged": True})
        res.sort(key=lambda x: x["id"])
        return {"photo_count": len(res), "results": res, "status": "valid", "tagged_count": mt, "task_id": tid, "untagged_count": len(res) - mt}

    if tid == "std-spreadsheet-workbook-audit":
        sp = obj.get("sheet_audit")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        shs, cls = sp.get("sheets"), sp.get("cells")
        if shs is None or cls is None or shs == [] or cls == []:
            return _fail(tid, "needs_more_data", "EMPTY_WORKBOOK")
        if not isinstance(shs, list) or not all(isinstance(s, str) and s.strip() for s in shs) or not isinstance(cls, list):
            return _fail(tid, "invalid", "BAD_SHEET_SPEC")
        sset = set(map(str.casefold, shs))
        if len(shs) != len(sset):
            return _fail(tid, "invalid", "BAD_SHEET_SPEC")
        ec, ex, bs, dp = [], [], [], {}
        for c in cls:
            if not isinstance(c, dict):
                return _fail(tid, "invalid", "BAD_SHEET_SPEC")
            rf, fm, rs = c.get("ref"), c.get("formula", ""), c.get("refs", [])
            if not isinstance(rf, str) or "!" not in rf or not isinstance(fm, str) or not isinstance(rs, list) or not all(isinstance(r, str) for r in rs):
                return _fail(tid, "invalid", "BAD_CELL")
            src = _cell(rf)
            fm = _formula_tokens(fm)
            if not src or src[0] not in sset or src in dp or fm is None:
                return _fail(tid, "invalid", "BAD_CELL")
            targets = {_cell(v, src[0]) for v in rs}
            if None in targets:
                return _fail(tid, "invalid", "BAD_CELL")
            if any(sheet not in sset for sheet, _ in targets):
                bs.append(rf)
            dp[src] = targets
            me = ERR_P.search(fm)
            if me:
                ec.append({"error": "#" + me.group(1).upper(), "ref": rf})
            if EXT_P.search(fm):
                ex.append(rf)
        # Iterative depth-first review independent of the renderer's indegrees.
        cyc = False
        done, active = set(), set()
        for root in dp:
            if root in done:
                continue
            stack = [(root, False)]
            while stack:
                node, leaving = stack.pop()
                if leaving:
                    active.remove(node)
                    done.add(node)
                elif node in active:
                    cyc = True
                    break
                elif node not in done:
                    active.add(node)
                    stack.append((node, True))
                    stack.extend((dep, False) for dep in dp.get(node, ()))
            if cyc:
                break
        iss = sorted((["FORMULA_ERRORS"] if ec else []) + (["EXTERNAL_LINKS"] if ex else []) + (["UNKNOWN_SHEET_REF"] if bs else []) + (["CIRCULAR_REFERENCE"] if cyc else []))
        ec.sort(key=lambda x: x["ref"])
        return {"cell_count": len(dp), "compliant": not iss, "error_cells": ec, "external_link_cells": sorted(set(ex)), "has_cycle": cyc, "issues": iss, "status": "valid", "task_id": tid, "unknown_sheet_cells": sorted(set(bs))}

    if tid == "std-podcast-feed-archive-plan":
        sp = obj.get("podcast_plan")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        ep, lf = sp.get("episodes"), sp.get("local_files")
        if ep is None or lf is None or ep == []:
            return _fail(tid, "needs_more_data", "EMPTY_FEED")
        if not isinstance(ep, list) or not isinstance(lf, list):
            return _fail(tid, "invalid", "BAD_PODCAST_SPEC")
        lm = {}
        for x in lf:
            if not isinstance(x, dict):
                return _fail(tid, "invalid", "BAD_PODCAST_SPEC")
            g, fn = x.get("guid"), x.get("filename")
            if not isinstance(g, str) or not g.strip() or not isinstance(fn, str) or not fn.strip() or g in lm:
                return _fail(tid, "invalid", "BAD_PODCAST_SPEC")
            if not _safe_path(fn) or g != g.strip() or any(v.casefold() == fn.casefold() for v in lm.values()):
                return _fail(tid, "invalid", "BAD_PODCAST_SPEC")
            lm[g] = fn
        sg, ut, ms, rn = set(), set(), [], []
        for e in ep:
            if not isinstance(e, dict):
                return _fail(tid, "invalid", "BAD_PODCAST_SPEC")
            g, tl, pd = e.get("guid"), e.get("title"), _isod(e.get("pub_date"))
            if not isinstance(g, str) or not g.strip() or g.strip() != g or g in sg or not isinstance(tl, str) or not tl.strip() or pd is None:
                return _fail(tid, "invalid", "BAD_PODCAST_SPEC")
            sg.add(g)
            sl = re.sub(r"[^A-Za-z0-9]+", "-", tl.strip()).strip("-") or "episode"
            bs = f"{pd.isoformat()}_{sl}"
            tg, k = f"{bs}.mp3", 2
            while tg.casefold() in ut or any(n != g and p.casefold() == tg.casefold() for n, p in lm.items()):
                tg = f"{bs}-{k}.mp3"
                k += 1
            if len(tg) > 255:
                return _fail(tid, "invalid", "BAD_PODCAST_SPEC")
            ut.add(tg.casefold())
            if g not in lm:
                ms.append(g)
            elif lm[g] != tg:
                rn.append({"from": lm[g], "guid": g, "to": tg})
        rn.sort(key=lambda x: x["guid"])
        return {"episode_count": len(sg), "missing_guids": sorted(ms), "rename_plan": rn, "status": "valid", "task_id": tid}

    if tid == "std-anki-apkg-deck-tag-normalize":
        sp = obj.get("anki_clean")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        tv = sp.get("tsv_text")
        if tv is None or (isinstance(tv, str) and not tv.strip(" \r\n")):
            return _fail(tid, "needs_more_data", "EMPTY_TSV")
        if not isinstance(tv, str):
            return _fail(tid, "invalid", "BAD_ANKI_TSV")
        lns = [x for x in tv.splitlines() if x != ""]
        if not lns:
            return _fail(tid, "needs_more_data", "EMPTY_TSV")
        ns, fr = [], {}
        for i, x in enumerate(lns, start=1):
            ps = x.split("\t")
            if len(ps) != 3:
                return _fail(tid, "invalid", "BAD_COLUMN_COUNT")
            f0, b0 = _clean_markup(ps[0]).strip(), _clean_markup(ps[1]).strip()
            if not f0:
                return _fail(tid, "invalid", "BAD_ANKI_TSV")
            tgs = sorted({"::".join(s.strip().lower() for s in t.split("::") if s.strip()) for t in ps[2].strip().split() if any(s.strip() for s in t.split("::"))})
            fk = " ".join(f0.lower().split())
            fr.setdefault(fk, []).append(i)
            ns.append({"back": b0, "front": f0, "row": i, "tags": tgs})
        df = [{"front_key": k, "rows": fr[k]} for k in sorted(fr) if len(fr[k]) > 1]
        return {"duplicate_fronts": df, "has_duplicates": bool(df), "note_count": len(ns), "notes": ns, "status": "valid", "task_id": tid}

    if tid == "std-niso-ansi-z39-71-holdings":
        sp = obj.get("serial_holdings")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        st = sp.get("spec")
        if st is None or (isinstance(st, str) and not st.strip()):
            return _fail(tid, "needs_more_data", "MISSING_HOLDINGS")
        if not isinstance(st, str):
            return _fail(tid, "invalid", "BAD_HOLDINGS")
        if any(not piece.strip() for piece in st.split(",")):
            return _fail(tid, "invalid", "BAD_HOLDINGS")
        sgs = [x.strip() for x in st.split(",") if x != ""]
        if not sgs:
            return _fail(tid, "needs_more_data", "MISSING_HOLDINGS")
        pf, ivs = None, []
        for sg in sgs:
            m = re.match(r"^(v\.)?([0-9]{1,12})(?:\s*-\s*(v\.)?([0-9]{1,12}))?$", sg)
            if not m:
                return _fail(tid, "invalid", "BAD_HOLDINGS")
            p1, n1, p2, n2 = m.group(1) or "", int(m.group(2)), m.group(3), m.group(4)
            if p2 is not None and p2 != p1:
                return _fail(tid, "invalid", "BAD_HOLDINGS")
            if pf is None:
                pf = p1
            elif p1 != pf:
                return _fail(tid, "invalid", "MIXED_UNITS")
            b = int(n2) if n2 is not None else n1
            if n1 < 1 or b < n1:
                return _fail(tid, "invalid", "BAD_HOLDINGS")
            ivs.append((n1, b))
        ivs.sort()
        mg: list[list[int]] = []
        for a, b in ivs:
            if not mg or a > mg[-1][1] + 1:
                mg.append([a, b])
            else:
                mg[-1][1] = max(mg[-1][1], b)
        gp = [[mg[i][1] + 1, mg[i + 1][0] - 1] for i in range(len(mg) - 1)]
        return {"covered_ranges": mg, "missing_ranges": gp, "status": "valid", "task_id": tid, "total_covered": sum(b - a + 1 for a, b in mg), "total_missing": sum(b - a + 1 for a, b in gp), "unit": "volume" if pf == "v." else "year_or_issue"}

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
        return False, "FIX: input payload does not match any supported Suite 33 task key."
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
