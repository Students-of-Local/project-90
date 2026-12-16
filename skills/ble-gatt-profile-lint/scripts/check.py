#!/usr/bin/env python3
"""Independent strict runtime and grade checker for Suite 53."""

from __future__ import annotations

import argparse
import datetime
import json
import re
from pathlib import Path
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "ble_gatt": "ble-gatt-profile-lint",
    "git_trailers": "commit-trailers-sync",
    "arc_index": "archive-listing-index",
    "bak_321": "backup-321-rule-audit",
}

UNIFORM_RUNTIME_FIX = (
    "FIX: Output does not match the required task_id or exact deterministic result "
    "for the supplied input. Copy the supplied single-key object into input verbatim, "
    "keep empty strings/lists/objects intact, and match task_id from the routing table."
)

_PROPS = {"broadcast": 1, "read": 2, "write_no_resp": 4, "write": 8, "notify": 16, "indicate": 32, "auth_signed_write": 64, "extended": 128}
_MEDIA = frozenset({"ssd", "hdd", "nas", "tape", "optical", "cloud_object", "flash"})
_EXEC_E = frozenset({".sh", ".exe", ".bat", ".cmd", ".ps1", ".dll", ".so", ".dylib", ".elf", ".bin", ".msi", ".com", ".scr"})
_ARC_E = frozenset({".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".jar", ".war", ".whl"})
_EXT_CAT = {
    **{e: "archive" for e in _ARC_E},
    **{e: "code" for e in (".py", ".js", ".ts", ".rs", ".go", ".c", ".h", ".cpp", ".java", ".rb", ".php")},
    **{e: "config" for e in (".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".env", ".conf")},
    **{e: "data" for e in (".csv", ".tsv", ".parquet", ".ndjson", ".sql", ".sqlite")},
    **{e: "doc" for e in (".md", ".txt", ".pdf", ".rst", ".html", ".css", ".docx")},
    **{e: "image" for e in (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp")},
}


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("dup")
        d[k] = v
    return d


def _loads_strict(text: str) -> Any:
    def _bad(c: str) -> Any:
        raise ValueError(c)
    return json.loads(text, object_pairs_hook=_no_dup, parse_constant=_bad)


def _eq_typed(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq_typed(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq_typed(x, y) for x, y in zip(a, b))
    return a == b


def _ver_ble(spec: Any, out: dict[str, Any]) -> bool:
    tid = "ble-gatt-profile-lint"
    if not isinstance(spec, dict) or set(spec) != {"att_mtu", "services"} or not isinstance(spec["services"], list):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "att_mtu": 0, "service_count": 0, "characteristic_count": 0, "services": [], "errors": ["BAD_SPEC"]})
    svcs = spec["services"]
    if not svcs:
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "att_mtu": 0, "service_count": 0, "characteristic_count": 0, "services": [], "errors": ["EMPTY_PROFILE"]})
    mtu = spec["att_mtu"]
    errs: set[str] = set()
    if type(mtu) is not int or not (23 <= mtu <= 517):
        errs.add("INVALID_MTU")

    def _uuid(v: Any) -> str | None:
        if not isinstance(v, str):
            return None
        s = v.strip()
        if re.match(r"^(?:0[xX])?[0-9a-fA-F]{4}$", s, re.ASCII):
            hx = s[-4:].upper()
            return f"0000{hx}-0000-1000-8000-00805F9B34FB"
        if re.match(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$", s, re.ASCII):
            return s.upper()
        return None

    used_h: set[int] = set()
    prev_h = 0
    out_s: list[dict[str, Any]] = []
    ccount = 0
    for s in svcs:
        if not isinstance(s, dict) or set(s) != {"uuid", "handle", "characteristics"}:
            return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "att_mtu": 0, "service_count": 0, "characteristic_count": 0, "services": [], "errors": ["BAD_SPEC"]})
        su = _uuid(s["uuid"])
        if su is None:
            errs.add("INVALID_UUID")
        sh = s["handle"]
        if type(sh) is not int or not (1 <= sh <= 65535):
            errs.add("INVALID_HANDLE")
        else:
            if sh in used_h:
                errs.add("DUPLICATE_HANDLE")
            elif sh <= prev_h:
                errs.add("HANDLE_ORDER_INVALID")
            used_h.add(sh)
            prev_h = sh
        cs = s["characteristics"]
        if not isinstance(cs, list) or not cs:
            errs.add("EMPTY_CHARACTERISTICS")
            continue
        out_c: list[dict[str, Any]] = []
        for c in cs:
            if not isinstance(c, dict) or set(c) != {"uuid", "handle", "properties", "max_value_bytes"}:
                return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "att_mtu": 0, "service_count": 0, "characteristic_count": 0, "services": [], "errors": ["BAD_SPEC"]})
            cu = _uuid(c["uuid"])
            if cu is None:
                errs.add("INVALID_UUID")
            ch = c["handle"]
            if type(ch) is not int or not (1 <= ch <= 65535):
                errs.add("INVALID_HANDLE")
            else:
                if ch in used_h:
                    errs.add("DUPLICATE_HANDLE")
                elif ch <= prev_h:
                    errs.add("HANDLE_ORDER_INVALID")
                used_h.add(ch)
                prev_h = ch
            ps = c["properties"]
            bm = 0
            if not isinstance(ps, list) or not ps:
                errs.add("INVALID_PROPERTY")
            else:
                sp: set[str] = set()
                for p in ps:
                    if not isinstance(p, str) or p not in _PROPS:
                        errs.add("INVALID_PROPERTY")
                    elif p in sp:
                        errs.add("DUPLICATE_PROPERTY")
                    else:
                        sp.add(p)
                        bm |= _PROPS[p]
            mv = c["max_value_bytes"]
            if type(mv) is not int or not (0 <= mv <= 512):
                errs.add("INVALID_VALUE_LENGTH")
            elif type(mtu) is int and 23 <= mtu <= 517:
                if (bm & 64) and mv > mtu - 15:
                    errs.add("PAYLOAD_EXCEEDS_ATT_MTU")
                elif (bm & 52) and mv > mtu - 3:
                    errs.add("PAYLOAD_EXCEEDS_ATT_MTU")
            ccount += 1
            out_c.append({"uuid": cu, "handle": ch if type(ch) is int else 0, "bitmask": bm, "requires_cccd": bool(bm & 48), "max_value_bytes": mv if type(mv) is int else 0})
        out_s.append({"uuid": su, "handle": sh if type(sh) is int else 0, "characteristics": out_c})

    if errs:
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "att_mtu": 0, "service_count": 0, "characteristic_count": 0, "services": [], "errors": sorted(errs)})
    return _eq_typed(out, {"task_id": tid, "status": "valid", "att_mtu": mtu, "service_count": len(out_s), "characteristic_count": ccount, "services": out_s, "errors": []})


def _ver_trailers(spec: Any, out: dict[str, Any]) -> bool:
    tid = "commit-trailers-sync"
    req = {"co_authors", "signed_off_by", "reviewed_by", "fixes"}
    if not isinstance(spec, dict) or set(spec) != req or not all(isinstance(spec[k], list) for k in req):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "trailer_count": 0, "trailers": [], "trailer_block": None, "errors": ["BAD_SPEC"]})
    if all(not spec[k] for k in req):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "trailer_count": 0, "trailers": [], "trailer_block": None, "errors": ["EMPTY_TRAILERS"]})

    errs: set[str] = set()
    res: list[str] = []
    seen: set[str] = set()
    def _ok_em(e: Any) -> bool:
        if not isinstance(e, str) or any(ord(c) < 32 or ord(c) > 126 for c in e):
            return False
        s = e.strip()
        if any(ord(c) < 33 or ord(c) > 126 for c in s) or s.count("@") != 1:
            return False
        loc, dom = s.split("@", 1)
        if not (1 <= len(loc) <= 64) or not re.fullmatch(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*", loc, re.ASCII):
            return False
        if not (1 <= len(dom) <= 253) or "." not in dom or dom[0] == "." or dom[-1] == "." or ".." in dom:
            return False
        lbs = dom.split(".")
        return all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", lb, re.ASCII) for lb in lbs) and not lbs[-1].isdigit()

    for k, lbl in (("co_authors", "Co-authored-by"), ("signed_off_by", "Signed-off-by"), ("reviewed_by", "Reviewed-by")):
        for p in spec[k]:
            if not isinstance(p, dict) or set(p) != {"name", "email"}:
                errs.add("INVALID_CONTRIBUTOR")
                continue
            nm, em = p["name"], p["email"]
            if not isinstance(nm, str) or not nm.strip() or any(ord(c) < 32 or ord(c) > 126 or c in "<>" for c in nm):
                errs.add("INVALID_NAME")
                continue
            if not _ok_em(em):
                errs.add("INVALID_EMAIL")
                continue
            ln = f"{lbl}: {nm.strip()} <{em.strip()}>"
            if ln not in seen:
                seen.add(ln)
                res.append(ln)
    for fx in spec["fixes"]:
        if not isinstance(fx, str) or any(ord(c) < 32 or ord(c) > 126 for c in fx) or not re.fullmatch(r"(?:#[1-9][0-9]{0,8}|[A-Za-z0-9._-]+/[A-Za-z0-9._-]+#[1-9][0-9]{0,8})", fx.strip(), re.ASCII):
            errs.add("INVALID_ISSUE")
            continue
        ln = f"Fixes: {fx.strip()}"
        if ln not in seen:
            seen.add(ln)
            res.append(ln)
    if errs:
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "trailer_count": 0, "trailers": [], "trailer_block": None, "errors": sorted(errs)})
    return _eq_typed(out, {"task_id": tid, "status": "valid", "trailer_count": len(res), "trailers": res, "trailer_block": "\n".join(res), "errors": []})


def _ver_arc(spec: Any, out: dict[str, Any]) -> bool:
    tid = "archive-listing-index"
    if not isinstance(spec, dict) or set(spec) != {"format", "listing"} or not isinstance(spec["format"], str) or not isinstance(spec["listing"], str):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["BAD_SPEC"]})
    fmt, lst = spec["format"], spec["listing"]
    if not lst.strip():
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["EMPTY_LISTING"]})
    if fmt not in ("tar", "unzip"):
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["UNSUPPORTED_FORMAT"]})
    if any((ord(c) < 32 and c not in "\r\n\t") or ord(c) > 126 for c in lst):
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["MALFORMED_LISTING"]})

    def _trav(p: str) -> bool:
        return (not p) or p[0] == "/" or "\\" in p or (len(p) >= 2 and p[1] == ":" and p[0].isalpha()) or (".." in p.split("/"))

    fc = tb = 0
    bt: dict[str, int] = {}
    zs: set[str] = set()
    ex: set[str] = set()
    na: set[str] = set()
    sy: set[str] = set()
    spec_f = False
    got_any = False

    lines = [x for x in lst.replace("\r\n", "\n").replace("\r", "\n").split("\n") if x.strip()]
    if fmt == "tar":
        for ln in lines:
            toks = ln.split(None, 5)
            if len(toks) < 6 or len(toks[0]) != 10 or toks[0][0] not in "-dlcbps" or not re.fullmatch(r"([r\-][w\-][xsStT\-]){3}", toks[0][1:], re.ASCII) or not re.fullmatch(r"[0-9]{1,15}", toks[2], re.ASCII) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", toks[3], re.ASCII) or not re.fullmatch(r"[0-9]{2}:[0-9]{2}(?::[0-9]{2})?", toks[4], re.ASCII):
                return _eq_typed(out, {"task_id": tid, "status": "invalid", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["MALFORMED_LISTING"]})
            ft, perms, sz, rest = toks[0][0], toks[0][1:], int(toks[2]), toks[5].strip()
            if not rest:
                return _eq_typed(out, {"task_id": tid, "status": "invalid", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["MALFORMED_LISTING"]})
            got_any = True
            if ft == "l":
                if " -> " not in rest:
                    return _eq_typed(out, {"task_id": tid, "status": "invalid", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["MALFORMED_LISTING"]})
                lp, lt = [x.strip() for x in rest.split(" -> ", 1)]
                if not lp or not lt:
                    return _eq_typed(out, {"task_id": tid, "status": "invalid", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["MALFORMED_LISTING"]})
                sy.add(lp)
                if _trav(lp) or _trav(lt):
                    zs.add(lp)
                continue
            if ft == "d":
                if _trav(rest):
                    zs.add(rest)
                continue
            if ft in "cbps":
                spec_f = True
                if _trav(rest):
                    zs.add(rest)
                continue
            path = rest
            if _trav(path):
                zs.add(path)
            b = path.rsplit("/", 1)[-1].lower()
            ext = b[b.rfind("."):] if b.rfind(".") > 0 else ""
            is_x = (perms[2] in "xs" or perms[5] in "xs" or perms[8] in "xt") or (ext in _EXEC_E)
            if is_x:
                ex.add(path)
            if ext in _ARC_E:
                na.add(path)
            cat = "executable" if is_x else _EXT_CAT.get(ext, "other")
            bt[cat] = bt.get(cat, 0) + 1
            fc += 1
            tb += sz
    else:
        bad_zip = {"task_id": tid, "status": "invalid", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["MALFORMED_LISTING"]}
        pos = 0
        nl = len(lines)
        full = False
        s0 = lines[0].strip()
        if re.fullmatch(r"Archive:\s+\S.*", s0, re.ASCII) or re.fullmatch(r"Length\s+Date\s+Time\s+Name", s0, re.ASCII):
            full = True
            if re.fullmatch(r"Archive:\s+\S.*", s0, re.ASCII):
                pos += 1
            if pos >= nl or not re.fullmatch(r"Length\s+Date\s+Time\s+Name", lines[pos].strip(), re.ASCII):
                return _eq_typed(out, bad_zip)
            pos += 1
            if pos >= nl or not re.fullmatch(r"-{3,}\s+-{3,}\s+-{3,}\s+-{3,}", lines[pos].strip(), re.ASCII):
                return _eq_typed(out, bad_zip)
            pos += 1
        ecnt = 0
        f_ok = False
        while pos < nl:
            st = lines[pos].strip()
            if full and re.fullmatch(r"-{3,}\s+-{3,}", st, re.ASCII):
                pos += 1
                if pos != nl - 1:
                    return _eq_typed(out, bad_zip)
                mf = re.fullmatch(r"([0-9]{1,15})\s+([0-9]{1,9})\s+files?", lines[pos].strip(), re.ASCII)
                if not mf or int(mf.group(1)) != tb or int(mf.group(2)) != ecnt:
                    return _eq_typed(out, bad_zip)
                f_ok = True
                break
            toks = st.split(None, 3)
            if len(toks) < 4 or not re.fullmatch(r"[0-9]{1,15}", toks[0], re.ASCII) or not re.fullmatch(r"(?:[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{2}-[0-9]{2}-[0-9]{4})", toks[1], re.ASCII) or not re.fullmatch(r"[0-9]{2}:[0-9]{2}", toks[2], re.ASCII):
                return _eq_typed(out, bad_zip)
            sz, path = int(toks[0]), toks[3].strip()
            if not path:
                return _eq_typed(out, bad_zip)
            got_any = True
            ecnt += 1
            if path.endswith("/"):
                if _trav(path[:-1]):
                    zs.add(path)
                tb += sz
                pos += 1
                continue
            if _trav(path):
                zs.add(path)
            b = path.rsplit("/", 1)[-1].lower()
            ext = b[b.rfind("."):] if b.rfind(".") > 0 else ""
            is_x = ext in _EXEC_E
            if is_x:
                ex.add(path)
            if ext in _ARC_E:
                na.add(path)
            cat = "executable" if is_x else _EXT_CAT.get(ext, "other")
            bt[cat] = bt.get(cat, 0) + 1
            fc += 1
            tb += sz
            pos += 1
        if full and not f_ok:
            return _eq_typed(out, bad_zip)

    if not got_any:
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "safe_to_extract": False, "file_count": 0, "total_bytes": 0, "by_type": {}, "zip_slip_paths": [], "executable_paths": [], "nested_archives": [], "symlinks": [], "errors": ["EMPTY_LISTING"]})
    return _eq_typed(out, {
        "task_id": tid,
        "status": "valid",
        "safe_to_extract": (not zs) and (not sy) and (not spec_f),
        "file_count": fc,
        "total_bytes": tb,
        "by_type": {k: bt[k] for k in sorted(bt)},
        "zip_slip_paths": sorted(zs),
        "executable_paths": sorted(ex),
        "nested_archives": sorted(na),
        "symlinks": sorted(sy),
        "errors": [],
    })


def _ver_bak(spec: Any, out: dict[str, Any]) -> bool:
    tid = "backup-321-rule-audit"
    if not isinstance(spec, dict) or set(spec) != {"as_of_date", "max_test_age_days", "datasets"} or not isinstance(spec["as_of_date"], str) or not isinstance(spec["datasets"], list):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "all_critical_compliant": False, "datasets": [], "errors": ["BAD_SPEC"]})
    if not spec["as_of_date"].strip() or not spec["datasets"]:
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "all_critical_compliant": False, "datasets": [], "errors": ["EMPTY_SPEC"]})

    def _pd(s: Any) -> datetime.date | None:
        if not isinstance(s, str):
            return None
        m = re.match(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$", s.strip(), re.ASCII)
        if not m:
            return None
        try:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None

    errs: set[str] = set()
    asof = _pd(spec["as_of_date"])
    if asof is None:
        errs.add("INVALID_DATE")
    mage = spec["max_test_age_days"]
    if type(mage) is not int or not (0 <= mage <= 3650):
        errs.add("INVALID_MAX_AGE")

    seen_d: set[str] = set()
    res: list[dict[str, Any]] = []
    for ds in spec["datasets"]:
        if not isinstance(ds, dict) or set(ds) != {"name", "critical", "copies"}:
            return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "all_critical_compliant": False, "datasets": [], "errors": ["BAD_SPEC"]})
        dn, cr, cps = ds["name"], ds["critical"], ds["copies"]
        if not isinstance(dn, str) or not dn.strip() or any(ord(c) < 32 or ord(c) > 126 for c in dn):
            errs.add("INVALID_DATASET")
            continue
        if dn.strip().lower() in seen_d:
            errs.add("DUPLICATE_ID")
        seen_d.add(dn.strip().lower())
        if type(cr) is not bool or not isinstance(cps, list):
            errs.add("INVALID_DATASET")
            continue
        sc: set[str] = set()
        ms: set[str] = set()
        off_n = 0
        ages: list[int] = []
        for cp in cps:
            if not isinstance(cp, dict) or set(cp) != {"id", "media", "location", "offsite", "last_verified"}:
                errs.add("INVALID_COPY")
                continue
            cid, med, loc, off, lv = cp["id"], cp["media"], cp["location"], cp["offsite"], cp["last_verified"]
            if (
                not isinstance(cid, str) or not cid.strip() or any(ord(c) < 32 or ord(c) > 126 for c in cid)
                or not isinstance(loc, str) or not loc.strip() or any(ord(c) < 32 or ord(c) > 126 for c in loc)
                or type(off) is not bool
            ):
                errs.add("INVALID_COPY")
                continue
            if cid.strip().lower() in sc:
                errs.add("DUPLICATE_ID")
            sc.add(cid.strip().lower())
            if not isinstance(med, str) or med not in _MEDIA:
                errs.add("INVALID_MEDIA")
                continue
            ms.add(med)
            if off:
                off_n += 1
            if lv is not None:
                lvd = _pd(lv)
                if lvd is None:
                    errs.add("INVALID_DATE")
                elif asof is not None:
                    dd = (asof - lvd).days
                    if dd < 0:
                        errs.add("FUTURE_VERIFY_DATE")
                    else:
                        ages.append(dd)
        if not errs:
            ma = min(ages) if ages else None
            vs: list[str] = []
            if len(cps) < 3:
                vs.append("INSUFFICIENT_COPIES")
            if len(ms) < 2:
                vs.append("INSUFFICIENT_MEDIA_DIVERSITY")
            if off_n < 1:
                vs.append("NO_OFFSITE_COPY")
            if ma is None or ma > mage:
                vs.append("STALE_OR_UNVERIFIED")
            res.append({"name": dn.strip(), "critical": cr, "copy_count": len(cps), "media_count": len(ms), "offsite_count": off_n, "min_verified_age_days": ma, "compliant": not vs, "violations": vs})

    if errs:
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "all_critical_compliant": False, "datasets": [], "errors": sorted(errs)})
    return _eq_typed(out, {"task_id": tid, "status": "valid", "all_critical_compliant": all(r["compliant"] for r in res if r["critical"]), "datasets": res, "errors": []})


VERIFIERS = {
    "ble-gatt-profile-lint": _ver_ble,
    "commit-trailers-sync": _ver_trailers,
    "archive-listing-index": _ver_arc,
    "backup-321-rule-audit": _ver_bak,
}


def check_runtime(case_input_text: str, output_text: str) -> tuple[bool, str]:
    try:
        native = _loads_strict(case_input_text)
        rendered = _loads_strict(output_text)
    except ValueError:
        return False, UNIFORM_RUNTIME_FIX
    if not isinstance(native, dict) or len(native) != 1 or not isinstance(rendered, dict):
        return False, UNIFORM_RUNTIME_FIX
    k = next(iter(native))
    if k not in KEY_TO_TASK or rendered.get("task_id") != KEY_TO_TASK[k]:
        return False, UNIFORM_RUNTIME_FIX
    if VERIFIERS[KEY_TO_TASK[k]](native[k], rendered):
        return True, "PASS"
    return False, UNIFORM_RUNTIME_FIX


def check_grade(case_obj: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        rendered = _loads_strict(output_text)
    except ValueError:
        return False, "FIX: Graded output is not valid strict JSON."
    if _eq_typed(rendered, case_obj.get("expected")):
        return True, "PASS"
    return False, "FIX: Graded output does not match expected result."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    if args.phase == "runtime":
        ok, msg = check_runtime(case_obj["input"], out_text)
    else:
        ok, msg = check_grade(case_obj, out_text)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
