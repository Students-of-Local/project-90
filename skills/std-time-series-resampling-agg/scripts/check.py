#!/usr/bin/env python3
"""Verify sensor series, CSV decomposition, missingness and flat JUnit results."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import io
import json
import math
from pathlib import Path
import re
from typing import Any

KEY_MAP = {
    "ts_resample": "std-time-series-resampling-agg",
    "csv_3nf": "std-csv-lookup-normalization-3nf",
    "missingness_audit": "std-data-missingness-mcar-matrix",
    "junit_xml": "std-junit-xml-test-summary",
}

TS_P = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]{1,9})?([Zz]|([+-])([0-9]{2}):([0-9]{2}))$"
)
ID_P = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
XN_P = re.compile(r"^[A-Za-z_:][A-Za-z0-9._:-]*$")
IVS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600}
DSENT = ("", "N/A", "NA", "null", "NULL", "None", "-999")


def _parse_csv(text):
    # csv.reader(strict=True) alone accepts quotes inside unquoted fields.
    quoted = False
    field_start = True
    if "\x00" in text:
        raise ValueError("NUL")
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '"':
            if quoted and text[i:i+2] == '""':
                i += 2
                continue
            if not quoted and not field_start:
                raise ValueError("unescaped quote")
            quoted = not quoted
        field_start = not quoted and ch in ",\r\n"
        i += 1
    return list(csv.reader(io.StringIO(text, newline=""), strict=True))


def _serialize_csv(rows):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\r\n")
    lines = []
    for row in rows:
        buf.seek(0)
        buf.truncate()
        writer.writerow(row)
        lines.append(buf.getvalue()[:-2] + "\n")
    return "".join(lines)


def _xml_char(cp: int) -> bool:
    return (cp in (9, 10, 13) or 32 <= cp <= 0xD7FF or
            0xE000 <= cp <= 0xFFFD or 0x10000 <= cp <= 0x10FFFF)


def _valid_tree(root):
    # A nested test or outcome must never disappear from a passing report.
    children = {
        "testsuites": {"testsuite"},
        "testsuite": {"testcase", "properties", "system-out", "system-err"},
        "testcase": {"failure", "error", "skipped", "properties", "system-out", "system-err"},
        "properties": {"property"},
    }
    stack = [root]
    while stack:
        node = stack.pop()
        tags = [item["tag"] for item in node["children"]]
        if any(tag not in children.get(node["tag"], ()) for tag in tags):
            return False
        if node["tag"] == "testcase" and sum(t in ("failure", "error", "skipped") for t in tags) > 1:
            return False
        stack.extend(node["children"])
    return True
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


def _dnum(s: str) -> Decimal | None:
    t = s.strip()
    if len(t) > 64 or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", t):
        return None
    try:
        d = Decimal(t)
    except InvalidOperation:
        return None
    return d if d.is_finite() and -10 <= d.as_tuple().exponent <= 10 and d.adjusted() < 10 else None


def _fail(tid: str, st: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": st, "task_id": tid}


def _epoch(s: Any) -> int | None:
    if not isinstance(s, str):
        return None
    m = TS_P.match(s.strip())
    if not m:
        return None
    y, mo, da, hh, mm, ss = (int(m.group(i)) for i in range(1, 7))
    if m.group(7) in ("Z", "z"):
        tz = timezone.utc
    else:
        sg = 1 if m.group(8) == "+" else -1
        oh, om = int(m.group(9)), int(m.group(10))
        if oh > 23 or om > 59:
            return None
        tz = timezone(timedelta(minutes=sg * (oh * 60 + om)))
    try:
        dt = datetime(y, mo, da, hh, mm, ss, tzinfo=tz).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None
    fraction = s.strip()[19:m.start(7)].lstrip(".")
    ns = int(fraction.ljust(9, "0"))
    delta = dt - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (delta.days * 86400 + delta.seconds) * 1_000_000_000 + ns


def _to_csv(hdr: list[str], rows: list[list[str]]) -> str:
    return _serialize_csv([hdr, *rows])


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
            if not tg or not XN_P.match(tg):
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
                if not an or not XN_P.match(an) or an in at:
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

    if tid == "std-time-series-resampling-agg":
        sp = obj.get("ts_resample")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        ct, iv = sp.get("csv_text"), sp.get("interval")
        fg, ff = sp.get("fill_gaps", False), sp.get("ffill", False)
        if ct is None or (isinstance(ct, str) and not ct.strip()):
            return _fail(tid, "needs_more_data", "EMPTY_SERIES")
        if iv is None:
            return _fail(tid, "needs_more_data", "MISSING_INTERVAL")
        if not isinstance(ct, str) or not isinstance(iv, str) or iv not in IVS or not isinstance(fg, bool) or not isinstance(ff, bool):
            return _fail(tid, "invalid", "BAD_SERIES_SPEC")
        step = IVS[iv]
        try:
            rs = _parse_csv(ct)
        except (ValueError, csv.Error):
            return _fail(tid, "invalid", "BAD_CSV")
        while rs and not rs[-1]:
            rs.pop()
        if len(rs) < 2:
            return _fail(tid, "needs_more_data", "EMPTY_SERIES")
        if [c.strip().lower() for c in rs[0]] != ["timestamp", "value"]:
            return _fail(tid, "invalid", "BAD_HEADER")
        pts = []
        for idx, r in enumerate(rs[1:], 1):
            if len(r) != 2:
                return _fail(tid, "invalid", "BAD_ROW")
            ep, dv = _epoch(r[0]), _dnum(r[1])
            if ep is None or dv is None:
                return _fail(tid, "invalid", "BAD_ROW")
            pts.append((ep, idx, dv))
        pts.sort(key=lambda t: (t[0], t[1]))
        grp: dict[int, list[Decimal]] = {}
        for ep, _, dv in pts:
            grp.setdefault((ep // (step * 1_000_000_000)) * step, []).append(dv)
        ks = sorted(grp)
        if len(ks) > 2000:
            return _fail(tid, "invalid", "TOO_MANY_BINS")
        if fg or ff:
            nb = ((ks[-1] - ks[0]) // step) + 1
            if nb > 2000:
                return _fail(tid, "invalid", "TOO_MANY_BINS")
            eks = [ks[0] + k * step for k in range(nb)]
        else:
            eks = ks
        bins, gc, lc = [], 0, None
        for b in eks:
            ts = datetime.fromtimestamp(b, tz=timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
            vs = grp.get(b)
            if vs:
                lc = vs[-1]
                bins.append({"bucket_start_utc": ts, "close": float(round(vs[-1], 6)), "count": len(vs), "high": float(round(max(vs), 6)), "is_ffilled": False, "is_gap": False, "low": float(round(min(vs), 6)), "open": float(round(vs[0], 6)), "sum": float(round(sum(vs, Decimal(0)), 6))})
            else:
                gc += 1
                if ff and lc is not None:
                    fv = float(round(lc, 6))
                    bins.append({"bucket_start_utc": ts, "close": fv, "count": 0, "high": fv, "is_ffilled": True, "is_gap": True, "low": fv, "open": fv, "sum": 0.0})
                else:
                    bins.append({"bucket_start_utc": ts, "close": None, "count": 0, "high": None, "is_ffilled": False, "is_gap": True, "low": None, "open": None, "sum": None})
        return {"bin_count": len(bins), "bins": bins, "gap_count": gc, "interval": iv, "status": "valid", "task_id": tid, "total_points": len(pts)}

    if tid == "std-csv-lookup-normalization-3nf":
        sp = obj.get("csv_3nf")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        ct, lkc, fkn = sp.get("csv_text"), sp.get("lookup_columns"), sp.get("fk_name", "lookup_id")
        if ct is None or (isinstance(ct, str) and not ct.strip()):
            return _fail(tid, "needs_more_data", "EMPTY_CSV")
        if lkc is None or lkc == []:
            return _fail(tid, "needs_more_data", "MISSING_LOOKUP_COLUMNS")
        if not isinstance(ct, str) or not isinstance(lkc, list) or not all(isinstance(c, str) and c for c in lkc) or len(set(lkc)) != len(lkc) or not isinstance(fkn, str) or not ID_P.fullmatch(fkn):
            return _fail(tid, "invalid", "BAD_3NF_SPEC")
        try:
            rs = _parse_csv(ct)
        except (ValueError, csv.Error):
            return _fail(tid, "invalid", "BAD_CSV")
        if len(rs) < 2:
            return _fail(tid, "needs_more_data", "EMPTY_CSV")
        hd = rs[0]
        if not hd or any(not h.strip() for h in hd) or len(set(hd)) != len(hd):
            return _fail(tid, "invalid", "BAD_CSV")
        cp = {h: i for i, h in enumerate(hd)}
        if any(c not in cp for c in lkc) or len(lkc) >= len(hd):
            return _fail(tid, "invalid", "BAD_3NF_SPEC")
        fc = [h for h in hd if h not in set(lkc)]
        if fkn in hd:
            return _fail(tid, "invalid", "FK_COLLISION")
        dr = rs[1:]
        if any(len(r) != len(hd) for r in dr):
            return _fail(tid, "invalid", "BAD_CSV")
        li, fi = [cp[c] for c in lkc], [cp[c] for c in fc]
        uk = sorted({tuple(r[i] for i in li) for r in dr})
        km = {k: i for i, k in enumerate(uk, 1)}
        lr = [[str(km[k]), *k] for k in uk]
        fr = [[*(r[i] for i in fi), str(km[tuple(r[j] for j in li)])] for r in dr]
        index = {item[0]: dict(zip(lkc, item[1:])) for item in lr}
        for current, original in zip(fr, dr, strict=True):
            rebuilt = dict(zip(fc, current[:-1]))
            rebuilt.update(index[current[-1]])
            if [rebuilt[name] for name in hd] != original:
                return _fail(tid, "invalid", "LOSSY_DECOMPOSITION")
        return {"fact_csv": _to_csv([*fc, fkn], fr), "fact_row_count": len(fr), "fk_name": fkn, "lookup_csv": _to_csv([fkn, *lkc], lr), "lookup_row_count": len(lr), "lossless_verified": True, "status": "valid", "task_id": tid}

    if tid == "std-data-missingness-mcar-matrix":
        sp = obj.get("missingness_audit")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        ct, sr = sp.get("csv_text"), sp.get("sentinels")
        if ct is None or (isinstance(ct, str) and not ct.strip()):
            return _fail(tid, "needs_more_data", "EMPTY_CSV")
        if not isinstance(ct, str):
            return _fail(tid, "invalid", "BAD_CSV")
        if sr is None:
            ss = {s.strip().lower() for s in DSENT}
        else:
            if not isinstance(sr, list) or not all(isinstance(x, str) for x in sr):
                return _fail(tid, "invalid", "BAD_SENTINELS")
            ss = {""} | {x.strip().lower() for x in sr}
        try:
            rs = _parse_csv(ct)
        except (ValueError, csv.Error):
            return _fail(tid, "invalid", "BAD_CSV")
        if len(rs) < 2:
            return _fail(tid, "needs_more_data", "EMPTY_CSV")
        hd = [h.strip() for h in rs[0]]
        if not hd or any(not h for h in hd) or len(set(hd)) != len(hd):
            return _fail(tid, "invalid", "BAD_CSV")
        dr = rs[1:]
        if any(len(r) != len(hd) for r in dr):
            return _fail(tid, "invalid", "BAD_CSV")
        if len(hd) > 256:
            return _fail(tid, "invalid", "BAD_CSV")
        nr, cm, hi, tm = len(dr), {h: [] for h in hd}, {}, 0
        for r in dr:
            rm = 0
            for h, c in zip(hd, r):
                m = 1 if c.strip().lower() in ss else 0
                cm[h].append(m)
                rm += m
            tm += rm
            hi[rm] = hi.get(rm, 0) + 1
        sh = sorted(hd)
        pc = {h: {"missing_count": sum(cm[h]), "missing_rate": round(sum(cm[h]) / nr, 6)} for h in sh}
        ps = []
        for i in range(len(sh)):
            for j in range(i + 1, len(sh)):
                ca, cb = sh[i], sh[j]
                ma, mb = cm[ca], cm[cb]
                n11 = sum(1 for a, b in zip(ma, mb) if a and b)
                if not n11:
                    continue
                n10 = sum(1 for a, b in zip(ma, mb) if a and not b)
                n01 = sum(1 for a, b in zip(ma, mb) if not a and b)
                n00 = nr - n11 - n10 - n01
                den = math.sqrt((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00))
                ps.append({"both_missing": n11, "col_a": ca, "col_b": cb, "jaccard": round(n11 / (n11 + n10 + n01), 6), "phi": round((n11 * n00 - n10 * n01) / den, 6) if den > 0.0 else None})
        ps.sort(key=lambda p: (-p["both_missing"], p["col_a"], p["col_b"]))
        return {"co_missing_pairs": ps, "col_count": len(hd), "complete_rows": hi.get(0, 0), "per_column": pc, "row_count": nr, "row_missing_histogram": {str(k): hi[k] for k in sorted(hi)}, "status": "valid", "task_id": tid, "total_missing_cells": tm}

    if tid == "std-junit-xml-test-summary":
        sp = obj.get("junit_xml")
        if sp is None or sp == {}:
            return _fail(tid, "needs_more_data", "MISSING_SPEC")
        if not isinstance(sp, dict):
            return _fail(tid, "invalid", "BAD_SPEC")
        xt = sp.get("xml_text")
        if xt is None or (isinstance(xt, str) and not xt.strip()):
            return _fail(tid, "needs_more_data", "EMPTY_XML")
        if not isinstance(xt, str):
            return _fail(tid, "invalid", "BAD_XML")
        rt = _xparse(xt)
        if rt is None:
            return _fail(tid, "invalid", "BAD_XML")
        if rt["tag"] == "testsuite":
            ss, ra = [rt], None
        elif rt["tag"] == "testsuites":
            if any(c["tag"] != "testsuite" for c in rt["children"]):
                return _fail(tid, "invalid", "BAD_JUNIT_STRUCTURE")
            ss = rt["children"]
            if not ss:
                return _fail(tid, "needs_more_data", "EMPTY_SUITES")
            ra = rt["attrs"]
        else:
            return _fail(tid, "invalid", "BAD_JUNIT_ROOT")
        if not _valid_tree(rt):
            return _fail(tid, "invalid", "BAD_JUNIT_STRUCTURE")
        disc, tt, tf, te, tk, tm, tol = [], 0, 0, 0, 0, Decimal(0), Decimal("0.001")
        for idx, su in enumerate(ss):
            sn = su["attrs"].get("name", f"suite_{idx}")
            ct = cf = ce = ck = 0
            st_t = Decimal(0)
            for ch in su["children"]:
                if ch["tag"] != "testcase":
                    continue
                ct += 1
                if "time" in ch["attrs"]:
                    dt = _dnum(ch["attrs"]["time"])
                    if dt is None or dt < 0:
                        return _fail(tid, "invalid", "BAD_TIME_ATTR")
                    st_t += dt
                for sub in ch["children"]:
                    if sub["tag"] == "failure":
                        cf += 1
                    elif sub["tag"] == "error":
                        ce += 1
                    elif sub["tag"] == "skipped":
                        ck += 1
            for k, ob in (("tests", ct), ("failures", cf), ("errors", ce), ("skipped", ck)):
                if k in su["attrs"]:
                    v = su["attrs"][k].strip()
                    if not re.fullmatch(r"[0-9]{1,18}", v):
                        return _fail(tid, "invalid", "BAD_COUNT_ATTR")
                    if int(v) != ob:
                        disc.append(f"suite:{sn}:{k}_mismatch")
            if "time" in su["attrs"]:
                dt = _dnum(su["attrs"]["time"])
                if dt is None or dt < 0:
                    return _fail(tid, "invalid", "BAD_TIME_ATTR")
                if abs(dt - st_t) > tol:
                    disc.append(f"suite:{sn}:time_mismatch")
            tt, tf, te, tk, tm = tt + ct, tf + cf, te + ce, tk + ck, tm + st_t
        if ra is not None:
            for k, ob in (("tests", tt), ("failures", tf), ("errors", te), ("skipped", tk)):
                if k in ra:
                    v = ra[k].strip()
                    if not re.fullmatch(r"[0-9]{1,18}", v):
                        return _fail(tid, "invalid", "BAD_COUNT_ATTR")
                    if int(v) != ob:
                        disc.append(f"root:{k}_mismatch")
            if "time" in ra:
                dt = _dnum(ra["time"])
                if dt is None or dt < 0:
                    return _fail(tid, "invalid", "BAD_TIME_ATTR")
                if abs(dt - tm) > tol:
                    disc.append("root:time_mismatch")
        disc.sort()
        return {"compliant": not disc, "discrepancies": disc, "status": "valid", "suite_count": len(ss), "task_id": tid, "total_errors": te, "total_failures": tf, "total_skipped": tk, "total_tests": tt, "total_time_sec": float(round(tm, 6))}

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
        return False, "FIX: input payload does not match any supported Suite 35 task key."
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
