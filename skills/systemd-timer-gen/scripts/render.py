#!/usr/bin/env python3
"""Deterministic pure-stdlib offline systemd unit synthesis & Markdown admonition lint for Suite 56."""

from __future__ import annotations

import argparse
import calendar
from datetime import date
import json
import re
from pathlib import Path
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "sd_timer": "systemd-timer-gen",
    "sd_unit": "systemd-unit-gen",
    "sd_mount": "sec-systemd-mount-unit",
    "md_admon": "ops-docs-markdown-admonition-lint",
}

TASK_TO_KEY: dict[str, str] = {v: k for k, v in KEY_TO_TASK.items()}

UNIT_BASE_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z", re.ASCII)
USER_RE = re.compile(r"\A[a-z_][a-z0-9_-]{0,31}\Z", re.ASCII)
LABEL_DNS_RE = re.compile(r"\A[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z", re.ASCII)
UUID_RE = re.compile(r"\AUUID=[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\Z", re.ASCII)
LABEL_RE = re.compile(r"\ALABEL=[A-Za-z0-9._-]{1,64}\Z", re.ASCII)
DEV_RE = re.compile(r"\A/dev/[A-Za-z0-9._/-]{1,120}\Z", re.ASCII)
OPT_RE = re.compile(r"\A[A-Za-z0-9_.,=/:+-]{1,256}\Z", re.ASCII)

RESTART_POLICIES = frozenset({"on-failure", "always", "on-abnormal", "no"})
FS_TYPES = frozenset({"nfs", "nfs4", "cifs", "ext4", "xfs", "btrfs"})
SD_SHORTHANDS = frozenset({"hourly", "daily", "weekly", "monthly"})
SD_DOW_TO_ISO = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}
DIRECTIVE_TYPES = frozenset({"note", "tip", "info", "warning", "danger", "caution"})
GH_ALERT_TYPES = frozenset({"NOTE", "TIP", "IMPORTANT", "WARNING", "CAUTION"})
MAX_MONTH_DAY = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


def _single_line_ascii(s: Any, max_len: int = 256) -> bool:
    return isinstance(s, str) and 1 <= len(s.strip()) <= max_len and len(s) <= max_len and all(32 <= ord(c) <= 126 for c in s)


def _valid_ini_description(s: Any) -> bool:
    return _single_line_ascii(s, 200) and not s.strip().endswith("\\")


def _valid_host(host: str) -> bool:
    if not host or len(host) > 253 or host.startswith(".") or host.endswith("."):
        return False
    labels = host.split(".")
    if len(labels) == 4 and all(lb.isascii() and lb.isdigit() for lb in labels):
        return all(1 <= len(lb) <= 3 and not (len(lb) > 1 and lb[0] == "0") and int(lb) <= 255 for lb in labels)
    if not all(LABEL_DNS_RE.fullmatch(lb) for lb in labels):
        return False
    return not labels[-1].isdigit()


def _balanced_quotes(s: str) -> bool:
    q: str | None = None
    for ch in s:
        if q is None:
            if ch in ("'", '"'):
                q = ch
        elif ch == q:
            q = None
    return q is None


def _valid_exec_start(s: Any) -> bool:
    if not _single_line_ascii(s, 512):
        return False
    if s != s.strip() or not s.startswith("/"):
        return False
    if any(ch in s for ch in (";", "|", "&", "`", "$", "(", ")", "<", ">", "\\")):
        return False
    if not _balanced_quotes(s):
        return False
    exe = s.split(" ", 1)[0]
    if len(exe) < 2 or exe.endswith("/") or "//" in exe or any(seg in (".", "..") for seg in exe.split("/")):
        return False
    return True


def _normalize_abs_path(p: Any, allow_space: bool = False) -> str | None:
    if not isinstance(p, str) or not p.startswith("/") or len(p) > 240:
        return None
    if "\\" in p:
        return None
    lo_ord = 32 if allow_space else 33
    if any(ord(c) < lo_ord or ord(c) > 126 for c in p):
        return None
    if p != p.strip():
        return None
    parts = [seg for seg in p.split("/") if seg != ""]
    if not parts or any(seg in (".", "..") for seg in parts):
        return None
    return "/" + "/".join(parts)


def _literal_path(path: str) -> str:
    """Escape specifiers in unit directives only. Filenames use the original path."""
    return path.replace("%", "%%")


def _systemd_escape_path(norm_path: str) -> str:
    trimmed = norm_path.lstrip("/")
    out: list[str] = []
    for idx, ch in enumerate(trimmed):
        if ch == "/":
            out.append("-")
        elif idx == 0 and ch == ".":
            out.append("\\x2e")
        elif ("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in (":", "_", "."):
            out.append(ch)
        else:
            out.append(f"\\x{ord(ch):02x}")
    return "".join(out)


def _parse_sd_field(raw: str, lo: int, hi: int, names: dict[str, int] | None = None, is_dow: bool = False) -> set[int] | None:
    if not raw or any(ord(c) < 33 or ord(c) > 126 for c in raw):
        return None
    if raw == "*":
        return None if is_dow else set(range(lo, hi + 1))
    vals: set[int] = set()
    for seg in raw.split(","):
        if not seg or seg.count("/") > 1:
            return None
        step = 1
        body = seg
        if "/" in seg:
            if is_dow:
                return None
            body, st_s = seg.split("/", 1)
            if body == "*" or not re.fullmatch(r"[0-9]{1,3}", st_s, re.ASCII):
                return None
            step = int(st_s)
            if not (1 <= step <= hi - lo + 1):
                return None

        def _val(tok: str) -> int | None:
            if names is not None:
                return names.get(tok.upper())
            if not re.fullmatch(r"[0-9]{1,4}", tok, re.ASCII):
                return None
            iv = int(tok)
            return iv if lo <= iv <= hi else None

        if ".." in body:
            if body.count("..") != 1:
                return None
            ls, rs = body.split("..", 1)
            a, b = _val(ls), _val(rs)
            if a is None or b is None or a > b:
                return None
        else:
            a = _val(body)
            if a is None:
                return None
            b = hi if "/" in seg else a
        for x in range(a, b + 1, step):
            vals.add(x)
    return vals if vals else None


def _valid_on_calendar(expr: Any) -> bool:
    if not _single_line_ascii(expr, 128) or expr != expr.strip():
        return False
    if expr in SD_SHORTHANDS:
        return True
    body = expr[:-4] if expr.endswith(" UTC") else expr
    toks = body.split(" ")
    if len(toks) == 2:
        dow_t, date_t, time_t = None, toks[0], toks[1]
    elif len(toks) == 3:
        dow_t, date_t, time_t = toks[0], toks[1], toks[2]
    else:
        return False
    dow_vals: set[int] | None = None
    if dow_t is not None:
        dow_vals = _parse_sd_field(dow_t, 0, 6, names=SD_DOW_TO_ISO, is_dow=True)
        if dow_vals is None:
            return False
    dp = date_t.split("-")
    tp = time_t.split(":")
    if len(dp) != 3 or len(tp) != 3:
        return False
    yr_val: int | None = None
    if dp[0] != "*":
        if not (re.fullmatch(r"[0-9]{4}", dp[0], re.ASCII) and 1970 <= int(dp[0]) <= 2099):
            return False
        yr_val = int(dp[0])
    mos = _parse_sd_field(dp[1], 1, 12)
    doms = _parse_sd_field(dp[2], 1, 31)
    hrs = _parse_sd_field(tp[0], 0, 23)
    mns = _parse_sd_field(tp[1], 0, 59)
    scs = _parse_sd_field(tp[2], 0, 59)
    if None in (mos, doms, hrs, mns, scs):
        return False
    assert mos is not None and doms is not None
    if yr_val is not None:
        reachable = False
        for m in mos:
            max_d = calendar.monthrange(yr_val, m)[1]
            for d in doms:
                if d <= max_d and (dow_vals is None or date(yr_val, m, d).weekday() in dow_vals):
                    reachable = True
                    break
            if reachable:
                break
        return reachable
    return any(d <= MAX_MONTH_DAY[m] for m in mos for d in doms)


# ---------------------------------------------------------------------------
# Task 1: systemd-timer-gen (sd_timer)
# ---------------------------------------------------------------------------

def _timer_err(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "systemd-timer-gen",
        "status": status,
        "timer_filename": None,
        "service_filename": None,
        "timer_unit": None,
        "service_unit": None,
        "errors": sorted(set(errors)),
    }


def _eval_sd_timer(spec: Any) -> dict[str, Any]:
    req = {"name", "description", "exec_start", "on_calendar", "persistent", "randomized_delay_sec"}
    opt = req | {"user"}
    if not isinstance(spec, dict) or not req.issubset(spec.keys()) or not set(spec.keys()).issubset(opt):
        return _timer_err("needs_more_data", ["BAD_SPEC"])
    if all(isinstance(spec.get(k), str) and not spec[k].strip() for k in ("name", "description", "exec_start", "on_calendar")):
        return _timer_err("needs_more_data", ["EMPTY_SPEC"])

    errs: list[str] = []
    name = spec["name"]
    if not isinstance(name, str) or not UNIT_BASE_RE.fullmatch(name) or name.endswith((".timer", ".service")):
        errs.append("INVALID_UNIT_NAME")
    desc = spec["description"]
    if not _valid_ini_description(desc):
        errs.append("INVALID_DESCRIPTION")
    exec_s = spec["exec_start"]
    if not _valid_exec_start(exec_s):
        errs.append("INVALID_EXEC_START")
    cal = spec["on_calendar"]
    if not _valid_on_calendar(cal):
        errs.append("INVALID_ON_CALENDAR")
    pers = spec["persistent"]
    if type(pers) is not bool:
        errs.append("INVALID_PERSISTENT")
    rdel = spec["randomized_delay_sec"]
    if type(rdel) is not int or not (0 <= rdel <= 86400):
        errs.append("INVALID_RANDOMIZED_DELAY")
    user = spec.get("user")
    if user is not None and (not isinstance(user, str) or not USER_RE.fullmatch(user)):
        errs.append("INVALID_USER")

    if errs:
        return _timer_err("invalid", errs)

    desc_s = desc.strip()
    t_fn = f"{name}.timer"
    s_fn = f"{name}.service"
    t_lines = [
        "[Unit]",
        f"Description={desc_s} (Timer)",
        "",
        "[Timer]",
        f"OnCalendar={cal}",
        f"Persistent={'true' if pers else 'false'}",
        f"RandomizedDelaySec={rdel}",
        f"Unit={s_fn}",
        "",
        "[Install]",
        "WantedBy=timers.target",
    ]
    s_lines = [
        "[Unit]",
        f"Description={desc_s}",
        "",
        "[Service]",
        "Type=oneshot",
    ]
    if user is not None:
        s_lines.append(f"User={user}")
    s_lines.append(f"ExecStart={exec_s}")

    return {
        "task_id": "systemd-timer-gen",
        "status": "valid",
        "timer_filename": t_fn,
        "service_filename": s_fn,
        "timer_unit": "\n".join(t_lines) + "\n",
        "service_unit": "\n".join(s_lines) + "\n",
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Task 2: systemd-unit-gen (sd_unit)
# ---------------------------------------------------------------------------

def _unit_err(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "systemd-unit-gen",
        "status": status,
        "unit_filename": None,
        "service_unit": None,
        "errors": sorted(set(errors)),
    }


def _eval_sd_unit(spec: Any) -> dict[str, Any]:
    req = {"name", "description", "exec_start", "working_directory", "user", "restart", "restart_sec", "hardening"}
    if not isinstance(spec, dict) or set(spec.keys()) != req:
        return _unit_err("needs_more_data", ["BAD_SPEC"])
    if all(isinstance(spec.get(k), str) and not spec[k].strip() for k in ("name", "description", "exec_start", "working_directory")):
        return _unit_err("needs_more_data", ["EMPTY_SPEC"])

    errs: list[str] = []
    name = spec["name"]
    if not isinstance(name, str) or not UNIT_BASE_RE.fullmatch(name) or name.endswith(".service"):
        errs.append("INVALID_UNIT_NAME")
    desc = spec["description"]
    if not _valid_ini_description(desc):
        errs.append("INVALID_DESCRIPTION")
    exec_s = spec["exec_start"]
    if not _valid_exec_start(exec_s):
        errs.append("INVALID_EXEC_START")
    wdir = _normalize_abs_path(spec["working_directory"], allow_space=False)
    if wdir is None:
        errs.append("INVALID_WORKING_DIRECTORY")
    user = spec["user"]
    if not isinstance(user, str) or not USER_RE.fullmatch(user):
        errs.append("INVALID_USER")
    rest = spec["restart"]
    if not isinstance(rest, str) or rest not in RESTART_POLICIES:
        errs.append("INVALID_RESTART")
    rsec = spec["restart_sec"]
    if type(rsec) is not int or not (1 <= rsec <= 300):
        errs.append("INVALID_RESTART_SEC")
    hard = spec["hardening"]
    if type(hard) is not bool:
        errs.append("INVALID_HARDENING")

    if errs:
        return _unit_err("invalid", errs)
    assert wdir is not None

    lines = [
        "[Unit]",
        f"Description={desc.strip()}",
        "After=network-online.target",
        "",
        "[Service]",
        "Type=simple",
        f"User={user}",
        f"WorkingDirectory={_literal_path(wdir)}",
        f"ExecStart={exec_s}",
        f"Restart={rest}",
        f"RestartSec={rsec}",
    ]
    if hard:
        lines.extend([
            "NoNewPrivileges=yes",
            "PrivateTmp=yes",
            "ProtectSystem=strict",
            "ProtectHome=yes",
            f"ReadWritePaths={_literal_path(wdir)}",
        ])
    lines.extend(["", "[Install]", "WantedBy=multi-user.target"])
    return {
        "task_id": "systemd-unit-gen",
        "status": "valid",
        "unit_filename": f"{name}.service",
        "service_unit": "\n".join(lines) + "\n",
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Task 3: sec-systemd-mount-unit (sd_mount)
# ---------------------------------------------------------------------------

def _mount_err(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "sec-systemd-mount-unit",
        "status": status,
        "mount_filename": None,
        "automount_filename": None,
        "where_canonical": None,
        "mount_unit": None,
        "automount_unit": None,
        "errors": sorted(set(errors)),
    }


def _valid_mount_what(what: Any, fs_type: str) -> bool:
    if not isinstance(what, str) or not _single_line_ascii(what, 256) or any(c.isspace() for c in what) or "\\" in what:
        return False
    if fs_type in ("nfs", "nfs4"):
        if what.count(":") != 1:
            return False
        host, export = what.split(":", 1)
        return _valid_host(host) and _normalize_abs_path(export, allow_space=False) is not None
    if fs_type == "cifs":
        if not what.startswith("//"):
            return False
        rest = what[2:]
        if "/" not in rest:
            return False
        host, share = rest.split("/", 1)
        return _valid_host(host) and bool(share) and not share.startswith("/") and all(seg not in ("", ".", "..") for seg in share.split("/"))
    if UUID_RE.fullmatch(what) or LABEL_RE.fullmatch(what):
        return True
    return bool(DEV_RE.fullmatch(what)) and not what.endswith("/") and "//" not in what and all(seg not in (".", "..") for seg in what.split("/"))


def _eval_sd_mount(spec: Any) -> dict[str, Any]:
    req = {"what", "where", "fs_type", "options", "timeout_idle_sec", "description"}
    if not isinstance(spec, dict) or set(spec.keys()) != req:
        return _mount_err("needs_more_data", ["BAD_SPEC"])
    if all(isinstance(spec.get(k), str) and not spec[k].strip() for k in ("what", "where", "fs_type", "description")):
        return _mount_err("needs_more_data", ["EMPTY_SPEC"])

    errs: list[str] = []
    fs_type = spec["fs_type"]
    if not isinstance(fs_type, str) or fs_type not in FS_TYPES:
        errs.append("INVALID_FS_TYPE")
    where = _normalize_abs_path(spec["where"], allow_space=True)
    if where is None:
        errs.append("INVALID_WHERE_PATH")
    if isinstance(fs_type, str) and fs_type in FS_TYPES:
        if not _valid_mount_what(spec["what"], fs_type):
            errs.append("INVALID_WHAT_SOURCE")
    elif not _single_line_ascii(spec["what"], 256) or "\\" in spec["what"]:
        errs.append("INVALID_WHAT_SOURCE")
    opts = spec["options"]
    if not isinstance(opts, str) or (opts != "" and not OPT_RE.fullmatch(opts)):
        errs.append("INVALID_OPTIONS")
    tout = spec["timeout_idle_sec"]
    if type(tout) is not int or not (10 <= tout <= 86400):
        errs.append("INVALID_TIMEOUT")
    desc = spec["description"]
    if not _valid_ini_description(desc):
        errs.append("INVALID_DESCRIPTION")

    escaped = ""
    if where is not None:
        escaped = _systemd_escape_path(where)
        if len(escaped) + len(".automount") > 255:
            errs.append("UNIT_NAME_TOO_LONG")

    if errs:
        return _mount_err("invalid", errs)
    assert where is not None

    m_fn = f"{escaped}.mount"
    a_fn = f"{escaped}.automount"
    desc_s = desc.strip()
    m_lines = [
        "[Unit]",
        f"Description={desc_s}",
        "",
        "[Mount]",
        f"What={_literal_path(spec['what'])}",
        f"Where={_literal_path(where)}",
        f"Type={fs_type}",
    ]
    if opts:
        m_lines.append(f"Options={opts}")
    m_lines.extend(["", "[Install]", "WantedBy=multi-user.target"])

    a_lines = [
        "[Unit]",
        f"Description={desc_s} (Automount)",
        "",
        "[Automount]",
        f"Where={_literal_path(where)}",
        f"TimeoutIdleSec={tout}",
        "",
        "[Install]",
        "WantedBy=multi-user.target",
    ]
    return {
        "task_id": "sec-systemd-mount-unit",
        "status": "valid",
        "mount_filename": m_fn,
        "automount_filename": a_fn,
        "where_canonical": where,
        "mount_unit": "\n".join(m_lines) + "\n",
        "automount_unit": "\n".join(a_lines) + "\n",
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Task 4: ops-docs-markdown-admonition-lint (md_admon)
# ---------------------------------------------------------------------------

def _admon_err(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "ops-docs-markdown-admonition-lint",
        "status": status,
        "compliant": False,
        "directive_count": 0,
        "github_alert_count": 0,
        "lint_issues": [],
        "errors": sorted(set(errors)),
    }


def _strip_comment(line: str, in_comment: bool) -> tuple[str, bool]:
    """Strip HTML comments while ignoring `<!--` inside inline backtick code spans."""
    out: list[str] = []
    pos = 0
    n = len(line)
    while pos < n:
        if in_comment:
            end = line.find("-->", pos)
            if end == -1:
                return "".join(out), True
            in_comment = False
            pos = end + 3
        else:
            # Find next backtick or <!--
            ch = line[pos]
            if ch == "`":
                j = pos
                while j < n and line[j] == "`":
                    j += 1
                ticks = j - pos
                k = j
                close_end = -1
                while k < n:
                    if line[k] == "`":
                        m = k
                        while m < n and line[m] == "`":
                            m += 1
                        if m - k == ticks:
                            close_end = m
                            break
                        k = m
                    else:
                        k += 1
                if close_end != -1:
                    out.append(line[pos:close_end])
                    pos = close_end
                    continue
                out.append(line[pos:j])
                pos = j
                continue
            if line.startswith("<!--", pos):
                in_comment = True
                pos += 4
                continue
            out.append(ch)
            pos += 1
    return "".join(out), in_comment


def _eval_md_admon(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict) or set(spec.keys()) != {"markdown"}:
        return _admon_err("needs_more_data", ["BAD_SPEC"])
    md = spec["markdown"]
    if not isinstance(md, str):
        return _admon_err("needs_more_data", ["BAD_SPEC"])
    if not md.strip():
        return _admon_err("needs_more_data", ["EMPTY_DOCUMENT"])

    errs: list[str] = []
    if len(md) > 100000:
        errs.append("DOCUMENT_TOO_LARGE")
    if any(ord(c) > 126 or (ord(c) < 32 and c not in ("\n", "\r", "\t")) for c in md):
        errs.append("NON_ASCII_CONTENT")
    if errs:
        return _admon_err("invalid", errs)

    lines = md.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    in_fence = False
    fence_ch = ""
    fence_n = 0
    in_comment = False

    dir_stack: list[list[Any]] = []
    dir_count = 0
    gh_count = 0
    issues: list[str] = []

    i = 0
    n_lines = len(lines)
    while i < n_lines:
        ln = lines[i]
        if not in_fence and not in_comment:
            # Indented code blocks must NOT open code fences or HTML comments
            if ln.startswith("    ") or ln.startswith("\t"):
                if dir_stack and ln.strip():
                    dir_stack[-1][2] = True
                i += 1
                continue
            mf = re.match(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$", ln)
            if mf and not (mf.group(1)[0] == "`" and "`" in mf.group(2)):
                in_fence = True
                fence_ch = mf.group(1)[0]
                fence_n = len(mf.group(1))
                if dir_stack:
                    dir_stack[-1][2] = True
                i += 1
                continue
        elif in_fence:
            mc = re.match(r"^[ ]{0,3}(`{3,}|~{3,})[ \t]*$", ln)
            if mc and mc.group(1)[0] == fence_ch and len(mc.group(1)) >= fence_n:
                in_fence = False
                fence_ch = ""
                fence_n = 0
            if dir_stack:
                dir_stack[-1][2] = True
            i += 1
            continue

        vis, in_comment = _strip_comment(ln, in_comment)
        indented = vis.startswith("    ") or vis.startswith("\t")

        if not indented:
            m_close = re.match(r"^[ ]{0,3}(:{3,})[ \t]*$", vis)
            if m_close:
                clen = len(m_close.group(1))
                if not dir_stack:
                    issues.append("STRAY_CLOSING_DELIMITER")
                elif clen >= dir_stack[-1][0]:
                    _, dtype, has_b = dir_stack.pop()
                    if not has_b:
                        issues.append(f"EMPTY_ADMONITION:{dtype.lower()}")
                else:
                    dir_stack[-1][2] = True
                i += 1
                continue

            # Support :::type, :::type Title, :::type[Title], :::type[Title]{.class}
            m_open = re.match(r"^[ ]{0,3}(:{3,})[ \t]*([A-Za-z0-9_-]+)(?:[ \t]+.*|\[.*|\{.*)?$", vis)
            if m_open:
                olen = len(m_open.group(1))
                dtype = m_open.group(2)
                dir_count += 1
                if dtype.lower() not in DIRECTIVE_TYPES:
                    issues.append(f"INVALID_ADMONITION_TYPE:{dtype.lower()}")
                if dir_stack:
                    dir_stack[-1][2] = True
                dir_stack.append([olen, dtype, False])
                i += 1
                continue

            m_gh = re.match(r"^[ ]{0,3}>[ \t]*\[!([A-Za-z0-9_-]+)\][ \t]*$", vis)
            if m_gh:
                gtype = m_gh.group(1)
                gh_count += 1
                if gtype.upper() not in GH_ALERT_TYPES:
                    issues.append(f"INVALID_GITHUB_ALERT:{gtype.upper()}")
                if dir_stack:
                    dir_stack[-1][2] = True
                has_gh_body = False
                q_fc = ""
                q_fl = 0
                j = i + 1
                while j < n_lines:
                    raw_n = lines[j]
                    if not re.match(r"^[ ]{0,3}>", raw_n):
                        break
                    inner = re.sub(r"^[ ]{0,3}>[ \t]?", "", raw_n)
                    if q_fc:
                        has_gh_body = True
                        q_close = re.match(r"^[ ]{0,3}(`{3,}|~{3,})[ \t]*$", inner)
                        if q_close and q_close.group(1)[0] == q_fc and len(q_close.group(1)) >= q_fl:
                            q_fc, q_fl = "", 0
                        j += 1
                        continue
                    q_open = re.match(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$", inner)
                    if q_open and not (q_open.group(1)[0] == "`" and "`" in q_open.group(2)):
                        q_fc, q_fl = q_open.group(1)[0], len(q_open.group(1))
                        has_gh_body = True
                        j += 1
                        continue
                    inner_vis, in_comment = _strip_comment(inner, in_comment)
                    if re.match(r"^[ \t]*\[!([A-Za-z0-9_-]+)\][ \t]*$", inner_vis):
                        break
                    if inner_vis.strip():
                        has_gh_body = True
                    j += 1
                if q_fc:
                    return _admon_err("invalid", ["UNCLOSED_CODE_FENCE"])
                if not has_gh_body:
                    issues.append(f"EMPTY_GITHUB_ALERT:{gtype.upper()}")
                i = j
                continue

        if dir_stack and vis.strip():
            dir_stack[-1][2] = True
        i += 1

    if in_fence:
        return _admon_err("invalid", ["UNCLOSED_CODE_FENCE"])

    while dir_stack:
        _, dtype, _ = dir_stack.pop()
        issues.append(f"UNCLOSED_ADMONITION:{dtype.lower()}")

    iss_sorted = sorted(set(issues))
    return {
        "task_id": "ops-docs-markdown-admonition-lint",
        "status": "valid",
        "compliant": not iss_sorted,
        "directive_count": dir_count,
        "github_alert_count": gh_count,
        "lint_issues": iss_sorted,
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
    if task_id == "systemd-timer-gen":
        return _eval_sd_timer(spec)
    if task_id == "systemd-unit-gen":
        return _eval_sd_unit(spec)
    if task_id == "sec-systemd-mount-unit":
        return _eval_sd_mount(spec)
    if task_id == "ops-docs-markdown-admonition-lint":
        return _eval_md_admon(spec)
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
