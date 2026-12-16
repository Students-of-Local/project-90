#!/usr/bin/env python3
"""Deterministic pure-stdlib offline hardware/git/archive/backup engine for Suite 53."""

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

TASK_TO_KEY: dict[str, str] = {v: k for k, v in KEY_TO_TASK.items()}

UUID16_RE = re.compile(r"^(?:0[xX])?([0-9a-fA-F]{4})$", re.ASCII)
UUID128_RE = re.compile(
    r"^([0-9a-fA-F]{8})-([0-9a-fA-F]{4})-([1-8][0-9a-fA-F]{3})-([89abAB][0-9a-fA-F]{3})-([0-9a-fA-F]{12})$",
    re.ASCII,
)
GATT_PROP_BITS: dict[str, int] = {
    "broadcast": 0x01,
    "read": 0x02,
    "write_no_resp": 0x04,
    "write": 0x08,
    "notify": 0x10,
    "indicate": 0x20,
    "auth_signed_write": 0x40,
    "extended": 0x80,
}

EMAIL_LOCAL_RE = re.compile(r"\A[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*\Z", re.ASCII)
DNS_LABEL_RE = re.compile(r"\A[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z", re.ASCII)
ISSUE_RE = re.compile(r"\A(?:#[1-9][0-9]{0,8}|[A-Za-z0-9._-]+/[A-Za-z0-9._-]+#[1-9][0-9]{0,8})\Z", re.ASCII)

TAR_LINE_RE = re.compile(
    r"\A([\-dlcbps])([r\-][w\-][xsStT\-][r\-][w\-][xsStT\-][r\-][w\-][xsStT\-])\s+\S+\s+([0-9]{1,15})\s+[0-9]{4}-[0-9]{2}-[0-9]{2}\s+[0-9]{2}:[0-9]{2}(?::[0-9]{2})?\s+(.+)\Z",
    re.ASCII,
)
UNZIP_LINE_RE = re.compile(
    r"\A\s*([0-9]{1,15})\s+(?:[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{2}-[0-9]{2}-[0-9]{4})\s+[0-9]{2}:[0-9]{2}\s+(.+)\Z",
    re.ASCII,
)
UNZIP_ARCHIVE_RE = re.compile(r"\AArchive:\s+\S.*\Z", re.ASCII)
UNZIP_HEADER_RE = re.compile(r"\ALength\s+Date\s+Time\s+Name\Z", re.ASCII)
UNZIP_OPEN_SEP_RE = re.compile(r"\A-{3,}\s+-{3,}\s+-{3,}\s+-{3,}\Z", re.ASCII)
UNZIP_CLOSE_SEP_RE = re.compile(r"\A-{3,}\s+-{3,}\Z", re.ASCII)
UNZIP_FOOTER_RE = re.compile(r"\A([0-9]{1,15})\s+([0-9]{1,9})\s+files?\Z", re.ASCII)

EXEC_EXTS = frozenset({".sh", ".exe", ".bat", ".cmd", ".ps1", ".dll", ".so", ".dylib", ".elf", ".bin", ".msi", ".com", ".scr"})
ARCHIVE_EXTS = frozenset({".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".jar", ".war", ".whl"})
CODE_EXTS = frozenset({".py", ".js", ".ts", ".rs", ".go", ".c", ".h", ".cpp", ".java", ".rb", ".php"})
CONFIG_EXTS = frozenset({".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".env", ".conf"})
DATA_EXTS = frozenset({".csv", ".tsv", ".parquet", ".ndjson", ".sql", ".sqlite"})
DOC_EXTS = frozenset({".md", ".txt", ".pdf", ".rst", ".html", ".css", ".docx"})
IMAGE_EXTS = frozenset({".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp"})

DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$", re.ASCII)
MEDIA_TYPES = frozenset({"ssd", "hdd", "nas", "tape", "optical", "cloud_object", "flash"})


# ---------------------------------------------------------------------------
# Task 1: ble-gatt-profile-lint (ble_gatt)
# ---------------------------------------------------------------------------

def _ble_error(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "ble-gatt-profile-lint",
        "status": status,
        "att_mtu": 0,
        "service_count": 0,
        "characteristic_count": 0,
        "services": [],
        "errors": sorted(set(errors)),
    }


def _norm_ble_uuid(val: Any) -> str | None:
    if not isinstance(val, str):
        return None
    s = val.strip()
    m16 = UUID16_RE.match(s)
    if m16:
        return f"0000{m16.group(1).upper()}-0000-1000-8000-00805F9B34FB"
    m128 = UUID128_RE.match(s)
    if m128:
        return s.upper()
    return None


def _eval_ble_gatt(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict) or set(spec.keys()) != {"att_mtu", "services"}:
        return _ble_error("needs_more_data", ["BAD_SPEC"])
    mtu = spec["att_mtu"]
    services = spec["services"]
    if not isinstance(services, list):
        return _ble_error("needs_more_data", ["BAD_SPEC"])
    if not services:
        return _ble_error("needs_more_data", ["EMPTY_PROFILE"])

    errs: list[str] = []
    if type(mtu) is not int or mtu < 23 or mtu > 517:
        errs.append("INVALID_MTU")

    seen_handles: set[int] = set()
    last_handle = 0
    out_svcs: list[dict[str, Any]] = []
    total_chars = 0

    for svc in services:
        if not isinstance(svc, dict) or set(svc.keys()) != {"uuid", "handle", "characteristics"}:
            return _ble_error("needs_more_data", ["BAD_SPEC"])
        suuid = _norm_ble_uuid(svc["uuid"])
        if suuid is None:
            errs.append("INVALID_UUID")
        sh = svc["handle"]
        if type(sh) is not int or sh < 1 or sh > 65535:
            errs.append("INVALID_HANDLE")
        else:
            if sh in seen_handles:
                errs.append("DUPLICATE_HANDLE")
            elif sh <= last_handle:
                errs.append("HANDLE_ORDER_INVALID")
            seen_handles.add(sh)
            last_handle = sh

        chars = svc["characteristics"]
        if not isinstance(chars, list) or not chars:
            errs.append("EMPTY_CHARACTERISTICS")
            continue

        out_chars: list[dict[str, Any]] = []
        for ch in chars:
            if not isinstance(ch, dict) or set(ch.keys()) != {"uuid", "handle", "properties", "max_value_bytes"}:
                return _ble_error("needs_more_data", ["BAD_SPEC"])
            cuuid = _norm_ble_uuid(ch["uuid"])
            if cuuid is None:
                errs.append("INVALID_UUID")
            ch_h = ch["handle"]
            if type(ch_h) is not int or ch_h < 1 or ch_h > 65535:
                errs.append("INVALID_HANDLE")
            else:
                if ch_h in seen_handles:
                    errs.append("DUPLICATE_HANDLE")
                elif ch_h <= last_handle:
                    errs.append("HANDLE_ORDER_INVALID")
                seen_handles.add(ch_h)
                last_handle = ch_h

            props = ch["properties"]
            bitmask = 0
            if not isinstance(props, list) or not props:
                errs.append("INVALID_PROPERTY")
            else:
                seen_p: set[str] = set()
                for p in props:
                    if not isinstance(p, str) or p not in GATT_PROP_BITS:
                        errs.append("INVALID_PROPERTY")
                    elif p in seen_p:
                        errs.append("DUPLICATE_PROPERTY")
                    else:
                        seen_p.add(p)
                        bitmask |= GATT_PROP_BITS[p]

            mvb = ch["max_value_bytes"]
            if type(mvb) is not int or mvb < 0 or mvb > 512:
                errs.append("INVALID_VALUE_LENGTH")
            elif type(mtu) is int and 23 <= mtu <= 517:
                if (bitmask & 0x40) and mvb > (mtu - 15):
                    errs.append("PAYLOAD_EXCEEDS_ATT_MTU")
                elif (bitmask & (0x04 | 0x10 | 0x20)) and mvb > (mtu - 3):
                    errs.append("PAYLOAD_EXCEEDS_ATT_MTU")

            total_chars += 1
            out_chars.append({
                "uuid": cuuid,
                "handle": ch_h if type(ch_h) is int else 0,
                "bitmask": bitmask,
                "requires_cccd": bool(bitmask & 0x30),
                "max_value_bytes": mvb if type(mvb) is int else 0,
            })

        out_svcs.append({
            "uuid": suuid,
            "handle": sh if type(sh) is int else 0,
            "characteristics": out_chars,
        })

    if errs:
        return _ble_error("invalid", errs)

    return {
        "task_id": "ble-gatt-profile-lint",
        "status": "valid",
        "att_mtu": mtu,
        "service_count": len(out_svcs),
        "characteristic_count": total_chars,
        "services": out_svcs,
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Task 2: commit-trailers-sync (git_trailers)
# ---------------------------------------------------------------------------

def _tr_error(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "commit-trailers-sync",
        "status": status,
        "trailer_count": 0,
        "trailers": [],
        "trailer_block": None,
        "errors": sorted(set(errors)),
    }


def _valid_git_email(raw: Any) -> bool:
    if not isinstance(raw, str) or any(ord(c) < 33 or ord(c) > 126 for c in raw):
        return False
    if raw.count("@") != 1:
        return False
    local, dom = raw.split("@", 1)
    if not (1 <= len(local) <= 64) or not EMAIL_LOCAL_RE.fullmatch(local):
        return False
    if not (1 <= len(dom) <= 253) or "." not in dom or dom.startswith(".") or dom.endswith(".") or ".." in dom:
        return False
    labels = dom.split(".")
    if any(not DNS_LABEL_RE.fullmatch(lb) for lb in labels) or labels[-1].isdigit():
        return False
    return True


def _eval_git_trailers(spec: Any) -> dict[str, Any]:
    req = {"co_authors", "signed_off_by", "reviewed_by", "fixes"}
    if not isinstance(spec, dict) or set(spec.keys()) != req:
        return _tr_error("needs_more_data", ["BAD_SPEC"])
    if not all(isinstance(spec[k], list) for k in req):
        return _tr_error("needs_more_data", ["BAD_SPEC"])
    if all(len(spec[k]) == 0 for k in req):
        return _tr_error("needs_more_data", ["EMPTY_TRAILERS"])

    errs: list[str] = []
    lines: list[str] = []
    seen: set[str] = set()

    def _add_people(key: str, label: str) -> None:
        for item in spec[key]:
            if not isinstance(item, dict) or set(item.keys()) != {"name", "email"}:
                errs.append("INVALID_CONTRIBUTOR")
                continue
            nm, em = item["name"], item["email"]
            if not isinstance(nm, str) or not nm.strip() or any(ord(c) < 32 or ord(c) > 126 or c in "<>" for c in nm):
                errs.append("INVALID_NAME")
                continue
            if not isinstance(em, str) or not _valid_git_email(em.strip()) or any(ord(c) < 32 or ord(c) > 126 for c in em):
                errs.append("INVALID_EMAIL")
                continue
            line = f"{label}: {nm.strip()} <{em.strip()}>"
            if line not in seen:
                seen.add(line)
                lines.append(line)

    _add_people("co_authors", "Co-authored-by")
    _add_people("signed_off_by", "Signed-off-by")
    _add_people("reviewed_by", "Reviewed-by")

    for fx in spec["fixes"]:
        if not isinstance(fx, str) or any(ord(c) < 32 or ord(c) > 126 for c in fx) or not ISSUE_RE.fullmatch(fx.strip()):
            errs.append("INVALID_ISSUE")
            continue
        line = f"Fixes: {fx.strip()}"
        if line not in seen:
            seen.add(line)
            lines.append(line)

    if errs:
        return _tr_error("invalid", errs)

    return {
        "task_id": "commit-trailers-sync",
        "status": "valid",
        "trailer_count": len(lines),
        "trailers": lines,
        "trailer_block": "\n".join(lines),
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Task 3: archive-listing-index (arc_index)
# ---------------------------------------------------------------------------

def _arc_error(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "archive-listing-index",
        "status": status,
        "safe_to_extract": False,
        "file_count": 0,
        "total_bytes": 0,
        "by_type": {},
        "zip_slip_paths": [],
        "executable_paths": [],
        "nested_archives": [],
        "symlinks": [],
        "errors": sorted(set(errors)),
    }


def _is_traversal_path(p: str) -> bool:
    if not p:
        return True
    if p.startswith("/") or "\\" in p or re.match(r"^[A-Za-z]:", p, re.ASCII):
        return True
    segs = p.split("/")
    return any(seg == ".." for seg in segs)


def _classify_ext(path: str, is_exec: bool) -> str:
    if is_exec:
        return "executable"
    base = path.rsplit("/", 1)[-1].lower()
    dot = base.rfind(".")
    ext = base[dot:] if dot > 0 else ""
    if ext in ARCHIVE_EXTS:
        return "archive"
    if ext in CODE_EXTS:
        return "code"
    if ext in CONFIG_EXTS:
        return "config"
    if ext in DATA_EXTS:
        return "data"
    if ext in DOC_EXTS:
        return "doc"
    if ext in IMAGE_EXTS:
        return "image"
    return "other"


def _eval_arc_index(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict) or set(spec.keys()) != {"format", "listing"}:
        return _arc_error("needs_more_data", ["BAD_SPEC"])
    fmt = spec["format"]
    listing = spec["listing"]
    if not isinstance(fmt, str) or not isinstance(listing, str):
        return _arc_error("needs_more_data", ["BAD_SPEC"])
    if not listing.strip():
        return _arc_error("needs_more_data", ["EMPTY_LISTING"])

    if fmt not in ("tar", "unzip"):
        return _arc_error("invalid", ["UNSUPPORTED_FORMAT"])
    if any((ord(c) < 32 and c not in "\r\n\t") or ord(c) > 126 for c in listing):
        return _arc_error("invalid", ["MALFORMED_LISTING"])

    norm = listing.replace("\r\n", "\n").replace("\r", "\n")
    raw_lines = [ln for ln in norm.split("\n") if ln.strip()]

    file_count = 0
    total_bytes = 0
    by_type: dict[str, int] = {}
    zip_slip: list[str] = []
    executables: list[str] = []
    nested: list[str] = []
    symlinks: list[str] = []
    has_special = False
    parsed_any = False

    if fmt == "tar":
        for ln in raw_lines:
            m = TAR_LINE_RE.fullmatch(ln)
            if not m:
                return _arc_error("invalid", ["MALFORMED_LISTING"])
            ftype, perms, sz_s, rest = m.group(1), m.group(2), m.group(3), m.group(4).strip()
            if not rest:
                return _arc_error("invalid", ["MALFORMED_LISTING"])
            parsed_any = True
            sz = int(sz_s)
            if ftype == "l":
                if " -> " not in rest:
                    return _arc_error("invalid", ["MALFORMED_LISTING"])
                lpath, ltarget = rest.split(" -> ", 1)
                lpath, ltarget = lpath.strip(), ltarget.strip()
                if not lpath or not ltarget:
                    return _arc_error("invalid", ["MALFORMED_LISTING"])
                symlinks.append(lpath)
                if _is_traversal_path(lpath) or _is_traversal_path(ltarget):
                    zip_slip.append(lpath)
                continue
            if ftype == "d":
                if _is_traversal_path(rest):
                    zip_slip.append(rest)
                continue
            if ftype in ("c", "b", "p", "s"):
                has_special = True
                if _is_traversal_path(rest):
                    zip_slip.append(rest)
                continue
            path = rest
            if _is_traversal_path(path):
                zip_slip.append(path)
            base = path.rsplit("/", 1)[-1].lower()
            dot = base.rfind(".")
            ext = base[dot:] if dot > 0 else ""
            # Uppercase S/T do NOT confer execute bits in POSIX/tar modes
            is_exec = (perms[2] in "xs" or perms[5] in "xs" or perms[8] in "xt") or (ext in EXEC_EXTS)
            if is_exec:
                executables.append(path)
            if ext in ARCHIVE_EXTS:
                nested.append(path)
            cat = _classify_ext(path, is_exec)
            by_type[cat] = by_type.get(cat, 0) + 1
            file_count += 1
            total_bytes += sz
    else:
        # unzip -l: support full Archive/Header/Sep/Entries/[CloseSep]/Footer OR bare entry lines
        idx = 0
        n_l = len(raw_lines)
        full_mode = False
        first_s = raw_lines[0].strip()
        if UNZIP_ARCHIVE_RE.fullmatch(first_s) or UNZIP_HEADER_RE.fullmatch(first_s):
            full_mode = True
            if UNZIP_ARCHIVE_RE.fullmatch(first_s):
                idx += 1
            if idx >= n_l or not UNZIP_HEADER_RE.fullmatch(raw_lines[idx].strip()):
                return _arc_error("invalid", ["MALFORMED_LISTING"])
            idx += 1
            if idx >= n_l or not UNZIP_OPEN_SEP_RE.fullmatch(raw_lines[idx].strip()):
                return _arc_error("invalid", ["MALFORMED_LISTING"])
            idx += 1

        entry_count = 0
        saw_footer = False
        while idx < n_l:
            st = raw_lines[idx].strip()
            if full_mode and UNZIP_CLOSE_SEP_RE.fullmatch(st):
                idx += 1
                if idx != n_l - 1:
                    return _arc_error("invalid", ["MALFORMED_LISTING"])
                mf = UNZIP_FOOTER_RE.fullmatch(raw_lines[idx].strip())
                if not mf:
                    return _arc_error("invalid", ["MALFORMED_LISTING"])
                if int(mf.group(1)) != total_bytes or int(mf.group(2)) != entry_count:
                    return _arc_error("invalid", ["MALFORMED_LISTING"])
                saw_footer = True
                idx += 1
                break
            m = UNZIP_LINE_RE.fullmatch(raw_lines[idx])
            if not m:
                return _arc_error("invalid", ["MALFORMED_LISTING"])
            sz = int(m.group(1))
            path = m.group(2).strip()
            if not path:
                return _arc_error("invalid", ["MALFORMED_LISTING"])
            parsed_any = True
            entry_count += 1
            if path.endswith("/"):
                if _is_traversal_path(path[:-1]):
                    zip_slip.append(path)
                total_bytes += sz
                idx += 1
                continue
            if _is_traversal_path(path):
                zip_slip.append(path)
            base = path.rsplit("/", 1)[-1].lower()
            dot = base.rfind(".")
            ext = base[dot:] if dot > 0 else ""
            is_exec = ext in EXEC_EXTS
            if is_exec:
                executables.append(path)
            if ext in ARCHIVE_EXTS:
                nested.append(path)
            cat = _classify_ext(path, is_exec)
            by_type[cat] = by_type.get(cat, 0) + 1
            file_count += 1
            total_bytes += sz
            idx += 1
        if full_mode and not saw_footer:
            return _arc_error("invalid", ["MALFORMED_LISTING"])

    if not parsed_any:
        return _arc_error("needs_more_data", ["EMPTY_LISTING"])

    safe = (not zip_slip) and (not symlinks) and (not has_special)
    return {
        "task_id": "archive-listing-index",
        "status": "valid",
        "safe_to_extract": safe,
        "file_count": file_count,
        "total_bytes": total_bytes,
        "by_type": {k: by_type[k] for k in sorted(by_type)},
        "zip_slip_paths": sorted(set(zip_slip)),
        "executable_paths": sorted(set(executables)),
        "nested_archives": sorted(set(nested)),
        "symlinks": sorted(set(symlinks)),
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Task 4: backup-321-rule-audit (bak_321)
# ---------------------------------------------------------------------------

def _bak_error(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "backup-321-rule-audit",
        "status": status,
        "all_critical_compliant": False,
        "datasets": [],
        "errors": sorted(set(errors)),
    }


def _parse_iso_date(val: Any) -> datetime.date | None:
    if not isinstance(val, str):
        return None
    m = DATE_RE.match(val.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _eval_bak_321(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict) or set(spec.keys()) != {"as_of_date", "max_test_age_days", "datasets"}:
        return _bak_error("needs_more_data", ["BAD_SPEC"])
    as_of_s = spec["as_of_date"]
    max_age = spec["max_test_age_days"]
    datasets = spec["datasets"]
    if not isinstance(as_of_s, str) or not isinstance(datasets, list):
        return _bak_error("needs_more_data", ["BAD_SPEC"])
    if not as_of_s.strip() or not datasets:
        return _bak_error("needs_more_data", ["EMPTY_SPEC"])

    errs: list[str] = []
    as_of = _parse_iso_date(as_of_s)
    if as_of is None:
        errs.append("INVALID_DATE")
    if type(max_age) is not int or max_age < 0 or max_age > 3650:
        errs.append("INVALID_MAX_AGE")

    seen_ds: set[str] = set()
    results: list[dict[str, Any]] = []

    for ds in datasets:
        if not isinstance(ds, dict) or set(ds.keys()) != {"name", "critical", "copies"}:
            return _bak_error("needs_more_data", ["BAD_SPEC"])
        dn = ds["name"]
        crit = ds["critical"]
        copies = ds["copies"]
        if not isinstance(dn, str) or not dn.strip() or any(ord(c) < 32 or ord(c) > 126 for c in dn):
            errs.append("INVALID_DATASET")
            continue
        if dn.strip().lower() in seen_ds:
            errs.append("DUPLICATE_ID")
        seen_ds.add(dn.strip().lower())
        if type(crit) is not bool or not isinstance(copies, list):
            errs.append("INVALID_DATASET")
            continue

        seen_cid: set[str] = set()
        media_set: set[str] = set()
        offsite_n = 0
        ages: list[int] = []
        for cp in copies:
            if not isinstance(cp, dict) or set(cp.keys()) != {"id", "media", "location", "offsite", "last_verified"}:
                errs.append("INVALID_COPY")
                continue
            cid, med, loc, off, lv = cp["id"], cp["media"], cp["location"], cp["offsite"], cp["last_verified"]
            if (
                not isinstance(cid, str) or not cid.strip() or any(ord(c) < 32 or ord(c) > 126 for c in cid)
                or not isinstance(loc, str) or not loc.strip() or any(ord(c) < 32 or ord(c) > 126 for c in loc)
                or type(off) is not bool
            ):
                errs.append("INVALID_COPY")
                continue
            if cid.strip().lower() in seen_cid:
                errs.append("DUPLICATE_ID")
            seen_cid.add(cid.strip().lower())
            if not isinstance(med, str) or med not in MEDIA_TYPES:
                errs.append("INVALID_MEDIA")
                continue
            media_set.add(med)
            if off:
                offsite_n += 1
            if lv is not None:
                lv_d = _parse_iso_date(lv)
                if lv_d is None:
                    errs.append("INVALID_DATE")
                elif as_of is not None:
                    delta = (as_of - lv_d).days
                    if delta < 0:
                        errs.append("FUTURE_VERIFY_DATE")
                    else:
                        ages.append(delta)

        if not errs:
            min_age = min(ages) if ages else None
            viols: list[str] = []
            if len(copies) < 3:
                viols.append("INSUFFICIENT_COPIES")
            if len(media_set) < 2:
                viols.append("INSUFFICIENT_MEDIA_DIVERSITY")
            if offsite_n < 1:
                viols.append("NO_OFFSITE_COPY")
            if min_age is None or min_age > max_age:
                viols.append("STALE_OR_UNVERIFIED")
            results.append({
                "name": dn.strip(),
                "critical": crit,
                "copy_count": len(copies),
                "media_count": len(media_set),
                "offsite_count": offsite_n,
                "min_verified_age_days": min_age,
                "compliant": len(viols) == 0,
                "violations": viols,
            })

    if errs:
        return _bak_error("invalid", errs)

    all_crit_ok = all(r["compliant"] for r in results if r["critical"])
    return {
        "task_id": "backup-321-rule-audit",
        "status": "valid",
        "all_critical_compliant": all_crit_ok,
        "datasets": results,
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Dispatcher & CLI
# ---------------------------------------------------------------------------

def compute(task_id: str, raw_input: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw_input, dict) or len(raw_input) != 1:
        raise ValueError("input must be a single-key JSON object")
    key = TASK_TO_KEY.get(task_id)
    if key is None or key not in raw_input:
        raise ValueError("task_id does not match input key")
    spec = raw_input[key]
    if task_id == "ble-gatt-profile-lint":
        return _eval_ble_gatt(spec)
    if task_id == "commit-trailers-sync":
        return _eval_git_trailers(spec)
    if task_id == "archive-listing-index":
        return _eval_arc_index(spec)
    if task_id == "backup-321-rule-audit":
        return _eval_bak_321(spec)
    raise ValueError("unknown task_id")


def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("Duplicate JSON key in response; keep only one copy of each field.")
        out[k] = v
    return out


def _loads_strict(text: str) -> Any:
    def _bad_const(c: str) -> Any:
        raise ValueError(f"Unsupported JSON constant {c!r}.")
    try:
        return json.loads(text, object_pairs_hook=_no_dup_pairs, parse_constant=_bad_const)
    except json.JSONDecodeError as exc:
        raise ValueError("Return one compact single-line JSON object with keys task_id and input.") from exc


def render(text: str) -> str:
    envelope = _loads_strict(text)
    if not isinstance(envelope, dict) or set(envelope.keys()) != {"task_id", "input"}:
        raise ValueError("Return one JSON object with only task_id and input.")
    task_id = envelope.get("task_id")
    inp = envelope.get("input")
    if not isinstance(task_id, str) or task_id not in TASK_TO_KEY:
        raise ValueError("Set task_id to the exact value from the routing table.")
    if not isinstance(inp, dict) or len(inp) != 1 or TASK_TO_KEY[task_id] not in inp:
        raise ValueError("Copy the supplied single-key object into input unchanged and match task_id.")
    result = compute(task_id, inp)
    return json.dumps(result, separators=(",", ":"), ensure_ascii=True)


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
