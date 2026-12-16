#!/usr/bin/env python3
"""Independent strict runtime and grade checker for Suite 56."""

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

UNIFORM_RUNTIME_FIX = (
    "FIX: Output does not match the required task_id or exact deterministic result "
    "for the supplied input. Copy the supplied single-key object into input verbatim, "
    "keep empty strings/lists/objects intact, and match task_id from the routing table."
)

_DOW = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}
_SHORTS = frozenset({"hourly", "daily", "weekly", "monthly"})
_RESTART = frozenset({"on-failure", "always", "on-abnormal", "no"})
_FS = frozenset({"nfs", "nfs4", "cifs", "ext4", "xfs", "btrfs"})
_DIR_T = frozenset({"note", "tip", "info", "warning", "danger", "caution"})
_GH_T = frozenset({"NOTE", "TIP", "IMPORTANT", "WARNING", "CAUTION"})
_MDAY = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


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


def _line_ok(s: Any, lim: int = 256) -> bool:
    return isinstance(s, str) and 1 <= len(s.strip()) <= lim and len(s) <= lim and all(32 <= ord(c) <= 126 for c in s)


def _desc_ok(s: Any) -> bool:
    return _line_ok(s, 200) and not s.strip().endswith("\\")


def _host_ok(h: str) -> bool:
    if not h or len(h) > 253 or h.startswith(".") or h.endswith("."):
        return False
    lbs = h.split(".")
    if len(lbs) == 4 and all(x.isascii() and x.isdigit() for x in lbs):
        return all(1 <= len(x) <= 3 and not (len(x) > 1 and x[0] == "0") and int(x) <= 255 for x in lbs)
    return all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", x, re.ASCII) for x in lbs) and not lbs[-1].isdigit()


def _exec_ok(s: Any) -> bool:
    if not _line_ok(s, 512) or s != s.strip() or not s.startswith("/"):
        return False
    if any(c in s for c in ";|&`$()<>\\"):
        return False
    q = ""
    for c in s:
        if not q and c in ("'", '"'):
            q = c
        elif q and c == q:
            q = ""
    if q:
        return False
    exe = s.split(" ", 1)[0]
    return len(exe) >= 2 and not exe.endswith("/") and "//" not in exe and all(p not in (".", "..") for p in exe.split("/"))


def _norm_path(p: Any, sp: bool = False) -> str | None:
    if not isinstance(p, str) or not p.startswith("/") or len(p) > 240 or p != p.strip() or "\\" in p:
        return None
    if any(ord(c) < (32 if sp else 33) or ord(c) > 126 for c in p):
        return None
    segs = [x for x in p.split("/") if x]
    if not segs or any(x in (".", "..") for x in segs):
        return None
    return "/" + "/".join(segs)


def _esc_path(np: str) -> str:
    s = np[1:]
    res = []
    for i, c in enumerate(s):
        if c == "/":
            res.append("-")
        elif i == 0 and c == ".":
            res.append("\\x2e")
        elif c.isascii() and (c.isalnum() or c in ":_."):
            res.append(c)
        else:
            res.append(f"\\x{ord(c):02x}")
    return "".join(res)


def _cal_vals(raw: str, lo: int, hi: int, dow: bool = False) -> set[int] | None:
    if not raw or any(ord(c) < 33 or ord(c) > 126 for c in raw):
        return None
    if raw == "*":
        return None if dow else set(range(lo, hi + 1))
    vs: set[int] = set()
    for seg in raw.split(","):
        if not seg or seg.count("/") > 1:
            return None
        st = 1
        body = seg
        if "/" in seg:
            if dow:
                return None
            body, ss = seg.split("/", 1)
            if body == "*" or not re.fullmatch(r"[0-9]{1,3}", ss, re.ASCII):
                return None
            st = int(ss)
            if not (1 <= st <= hi - lo + 1):
                return None
        def _v(t: str) -> int | None:
            if dow:
                return _DOW.get(t.upper())
            if not re.fullmatch(r"[0-9]{1,4}", t, re.ASCII):
                return None
            iv = int(t)
            return iv if lo <= iv <= hi else None
        if ".." in body:
            if body.count("..") != 1:
                return None
            a, b = (_v(x) for x in body.split("..", 1))
            if a is None or b is None or a > b:
                return None
        else:
            a = _v(body)
            if a is None:
                return None
            b = hi if "/" in seg else a
        vs.update(range(a, b + 1, st))
    return vs if vs else None


def _cal_ok(e: Any) -> bool:
    if not _line_ok(e, 128) or e != e.strip():
        return False
    if e in _SHORTS:
        return True
    b = e[:-4] if e.endswith(" UTC") else e
    ts = b.split(" ")
    if len(ts) == 2:
        dw, dt, tm = None, ts[0], ts[1]
    elif len(ts) == 3:
        dw, dt, tm = ts[0], ts[1], ts[2]
    else:
        return False
    dws = None
    if dw is not None:
        dws = _cal_vals(dw, 0, 6, True)
        if dws is None:
            return False
    dp, tp = dt.split("-"), tm.split(":")
    if len(dp) != 3 or len(tp) != 3:
        return False
    yr = None
    if dp[0] != "*":
        if not (re.fullmatch(r"[0-9]{4}", dp[0], re.ASCII) and 1970 <= int(dp[0]) <= 2099):
            return False
        yr = int(dp[0])
    ms, ds, hs, mns, ss = _cal_vals(dp[1], 1, 12), _cal_vals(dp[2], 1, 31), _cal_vals(tp[0], 0, 23), _cal_vals(tp[1], 0, 59), _cal_vals(tp[2], 0, 59)
    if None in (ms, ds, hs, mns, ss):
        return False
    assert ms is not None and ds is not None
    if yr is not None:
        return any(
            d <= calendar.monthrange(yr, m)[1] and (dws is None or date(yr, m, d).weekday() in dws)
            for m in ms for d in ds
        )
    return any(d <= _MDAY[m] for m in ms for d in ds)


def _ver_timer(spec: Any, out: dict[str, Any]) -> bool:
    tid = "systemd-timer-gen"
    req = {"name", "description", "exec_start", "on_calendar", "persistent", "randomized_delay_sec"}
    if not isinstance(spec, dict) or not req.issubset(spec) or not set(spec).issubset(req | {"user"}):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "timer_filename": None, "service_filename": None, "timer_unit": None, "service_unit": None, "errors": ["BAD_SPEC"]})
    if all(isinstance(spec.get(k), str) and not spec[k].strip() for k in ("name", "description", "exec_start", "on_calendar")):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "timer_filename": None, "service_filename": None, "timer_unit": None, "service_unit": None, "errors": ["EMPTY_SPEC"]})

    errs: set[str] = set()
    nm, desc, ex, cal, pers, rdel, usr = spec["name"], spec["description"], spec["exec_start"], spec["on_calendar"], spec["persistent"], spec["randomized_delay_sec"], spec.get("user")
    if not isinstance(nm, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", nm, re.ASCII) or nm.endswith((".timer", ".service")):
        errs.add("INVALID_UNIT_NAME")
    if not _desc_ok(desc):
        errs.add("INVALID_DESCRIPTION")
    if not _exec_ok(ex):
        errs.add("INVALID_EXEC_START")
    if not _cal_ok(cal):
        errs.add("INVALID_ON_CALENDAR")
    if type(pers) is not bool:
        errs.add("INVALID_PERSISTENT")
    if type(rdel) is not int or not (0 <= rdel <= 86400):
        errs.add("INVALID_RANDOMIZED_DELAY")
    if usr is not None and (not isinstance(usr, str) or not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", usr, re.ASCII)):
        errs.add("INVALID_USER")
    if errs:
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "timer_filename": None, "service_filename": None, "timer_unit": None, "service_unit": None, "errors": sorted(errs)})

    ds = desc.strip()
    tfn, sfn = f"{nm}.timer", f"{nm}.service"
    tu = f"[Unit]\nDescription={ds} (Timer)\n\n[Timer]\nOnCalendar={cal}\nPersistent={'true' if pers else 'false'}\nRandomizedDelaySec={rdel}\nUnit={sfn}\n\n[Install]\nWantedBy=timers.target\n"
    su_mid = f"User={usr}\n" if usr is not None else ""
    su = f"[Unit]\nDescription={ds}\n\n[Service]\nType=oneshot\n{su_mid}ExecStart={ex}\n"
    return _eq_typed(out, {"task_id": tid, "status": "valid", "timer_filename": tfn, "service_filename": sfn, "timer_unit": tu, "service_unit": su, "errors": []})


def _ver_unit(spec: Any, out: dict[str, Any]) -> bool:
    tid = "systemd-unit-gen"
    req = {"name", "description", "exec_start", "working_directory", "user", "restart", "restart_sec", "hardening"}
    if not isinstance(spec, dict) or set(spec) != req:
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "unit_filename": None, "service_unit": None, "errors": ["BAD_SPEC"]})
    if all(isinstance(spec.get(k), str) and not spec[k].strip() for k in ("name", "description", "exec_start", "working_directory")):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "unit_filename": None, "service_unit": None, "errors": ["EMPTY_SPEC"]})

    errs: set[str] = set()
    nm, desc, ex, usr, rst, rsec, hrd = spec["name"], spec["description"], spec["exec_start"], spec["user"], spec["restart"], spec["restart_sec"], spec["hardening"]
    wd = _norm_path(spec["working_directory"], False)
    if not isinstance(nm, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", nm, re.ASCII) or nm.endswith(".service"):
        errs.add("INVALID_UNIT_NAME")
    if not _desc_ok(desc):
        errs.add("INVALID_DESCRIPTION")
    if not _exec_ok(ex):
        errs.add("INVALID_EXEC_START")
    if wd is None:
        errs.add("INVALID_WORKING_DIRECTORY")
    if not isinstance(usr, str) or not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", usr, re.ASCII):
        errs.add("INVALID_USER")
    if not isinstance(rst, str) or rst not in _RESTART:
        errs.add("INVALID_RESTART")
    if type(rsec) is not int or not (1 <= rsec <= 300):
        errs.add("INVALID_RESTART_SEC")
    if type(hrd) is not bool:
        errs.add("INVALID_HARDENING")
    if errs:
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "unit_filename": None, "service_unit": None, "errors": sorted(errs)})
    assert wd is not None
    wd = wd.replace("%", "%%")

    hblk = f"NoNewPrivileges=yes\nPrivateTmp=yes\nProtectSystem=strict\nProtectHome=yes\nReadWritePaths={wd}\n" if hrd else ""
    su = f"[Unit]\nDescription={desc.strip()}\nAfter=network-online.target\n\n[Service]\nType=simple\nUser={usr}\nWorkingDirectory={wd}\nExecStart={ex}\nRestart={rst}\nRestartSec={rsec}\n{hblk}\n[Install]\nWantedBy=multi-user.target\n"
    return _eq_typed(out, {"task_id": tid, "status": "valid", "unit_filename": f"{nm}.service", "service_unit": su, "errors": []})


def _ver_mount(spec: Any, out: dict[str, Any]) -> bool:
    tid = "sec-systemd-mount-unit"
    req = {"what", "where", "fs_type", "options", "timeout_idle_sec", "description"}
    if not isinstance(spec, dict) or set(spec) != req:
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "mount_filename": None, "automount_filename": None, "where_canonical": None, "mount_unit": None, "automount_unit": None, "errors": ["BAD_SPEC"]})
    if all(isinstance(spec.get(k), str) and not spec[k].strip() for k in ("what", "where", "fs_type", "description")):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "mount_filename": None, "automount_filename": None, "where_canonical": None, "mount_unit": None, "automount_unit": None, "errors": ["EMPTY_SPEC"]})

    errs: set[str] = set()
    fs, what, opts, tout, desc = spec["fs_type"], spec["what"], spec["options"], spec["timeout_idle_sec"], spec["description"]
    wh = _norm_path(spec["where"], True)
    if not isinstance(fs, str) or fs not in _FS:
        errs.add("INVALID_FS_TYPE")
    if wh is None:
        errs.add("INVALID_WHERE_PATH")

    w_ok = False
    if isinstance(what, str) and _line_ok(what, 256) and not any(c.isspace() for c in what) and "\\" not in what:
        if fs in ("nfs", "nfs4"):
            if what.count(":") == 1:
                h, ep = what.split(":", 1)
                w_ok = _host_ok(h) and _norm_path(ep, False) is not None
        elif fs == "cifs":
            if what.startswith("//") and "/" in what[2:]:
                h, sh = what[2:].split("/", 1)
                w_ok = _host_ok(h) and bool(sh) and not sh.startswith("/") and all(x not in ("", ".", "..") for x in sh.split("/"))
        elif fs in ("ext4", "xfs", "btrfs"):
            w_ok = bool(re.fullmatch(r"UUID=[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|LABEL=[A-Za-z0-9._-]{1,64}", what, re.ASCII)) or (bool(re.fullmatch(r"/dev/[A-Za-z0-9._/-]{1,120}", what, re.ASCII)) and not what.endswith("/") and "//" not in what and all(x not in (".", "..") for x in what.split("/")))
        else:
            w_ok = True
    if not w_ok:
        errs.add("INVALID_WHAT_SOURCE")
    if not isinstance(opts, str) or (opts != "" and not re.fullmatch(r"[A-Za-z0-9_.,=/:+-]{1,256}", opts, re.ASCII)):
        errs.add("INVALID_OPTIONS")
    if type(tout) is not int or not (10 <= tout <= 86400):
        errs.add("INVALID_TIMEOUT")
    if not _desc_ok(desc):
        errs.add("INVALID_DESCRIPTION")

    esc = _esc_path(wh) if wh is not None else ""
    if wh is not None and len(esc) + 10 > 255:
        errs.add("UNIT_NAME_TOO_LONG")
    if errs:
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "mount_filename": None, "automount_filename": None, "where_canonical": None, "mount_unit": None, "automount_unit": None, "errors": sorted(errs)})
    assert wh is not None
    target = wh.replace("%", "%%")
    source = what.replace("%", "%%")

    ds = desc.strip()
    opt_ln = f"Options={opts}\n" if opts else ""
    mu = f"[Unit]\nDescription={ds}\n\n[Mount]\nWhat={source}\nWhere={target}\nType={fs}\n{opt_ln}\n[Install]\nWantedBy=multi-user.target\n"
    au = f"[Unit]\nDescription={ds} (Automount)\n\n[Automount]\nWhere={target}\nTimeoutIdleSec={tout}\n\n[Install]\nWantedBy=multi-user.target\n"
    return _eq_typed(out, {"task_id": tid, "status": "valid", "mount_filename": f"{esc}.mount", "automount_filename": f"{esc}.automount", "where_canonical": wh, "mount_unit": mu, "automount_unit": au, "errors": []})


def _ver_admon(spec: Any, out: dict[str, Any]) -> bool:
    tid = "ops-docs-markdown-admonition-lint"
    if not isinstance(spec, dict) or set(spec) != {"markdown"} or not isinstance(spec["markdown"], str):
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "compliant": False, "directive_count": 0, "github_alert_count": 0, "lint_issues": [], "errors": ["BAD_SPEC"]})
    md = spec["markdown"]
    if not md.strip():
        return _eq_typed(out, {"task_id": tid, "status": "needs_more_data", "compliant": False, "directive_count": 0, "github_alert_count": 0, "lint_issues": [], "errors": ["EMPTY_DOCUMENT"]})
    errs: set[str] = set()
    if len(md) > 100000:
        errs.add("DOCUMENT_TOO_LARGE")
    if any(ord(c) > 126 or (ord(c) < 32 and c not in ("\n", "\r", "\t")) for c in md):
        errs.add("NON_ASCII_CONTENT")
    if errs:
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "compliant": False, "directive_count": 0, "github_alert_count": 0, "lint_issues": [], "errors": sorted(errs)})

    def _sc(line: str, ic: bool) -> tuple[str, bool]:
        ps, p, n = [], 0, len(line)
        while p < n:
            if ic:
                e = line.find("-->", p)
                if e == -1:
                    return "".join(ps), True
                ic, p = False, e + 3
            elif line[p] == "`":
                j = p
                while j < n and line[j] == "`":
                    j += 1
                tk = j - p
                k, end = j, -1
                while k < n:
                    if line[k] == "`":
                        m = k
                        while m < n and line[m] == "`":
                            m += 1
                        if m - k == tk:
                            end = m
                            break
                        k = m
                    else:
                        k += 1
                if end != -1:
                    ps.append(line[p:end])
                    p = end
                else:
                    ps.append(line[p:j])
                    p = j
            elif line.startswith("<!--", p):
                ic, p = True, p + 4
            else:
                ps.append(line[p])
                p += 1
        return "".join(ps), ic

    lns = md.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    fc, fl, ic = "", 0, False
    st: list[list[Any]] = []
    dc = gc = 0
    iss: set[str] = set()
    idx = 0
    while idx < len(lns):
        ln = lns[idx]
        if not fc and not ic:
            if ln.startswith("    ") or ln.startswith("\t"):
                if st and ln.strip():
                    st[-1][2] = True
                idx += 1
                continue
            mf = re.match(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$", ln)
            if mf and not (mf.group(1)[0] == "`" and "`" in mf.group(2)):
                fc, fl = mf.group(1)[0], len(mf.group(1))
                if st:
                    st[-1][2] = True
                idx += 1
                continue
        elif fc:
            mc = re.match(r"^[ ]{0,3}(`{3,}|~{3,})[ \t]*$", ln)
            if mc and mc.group(1)[0] == fc and len(mc.group(1)) >= fl:
                fc, fl = "", 0
            if st:
                st[-1][2] = True
            idx += 1
            continue

        vis, ic = _sc(ln, ic)
        ind = vis.startswith("    ") or vis.startswith("\t")
        if not ind:
            mc2 = re.match(r"^[ ]{0,3}(:{3,})[ \t]*$", vis)
            if mc2:
                if not st:
                    iss.add("STRAY_CLOSING_DELIMITER")
                elif len(mc2.group(1)) >= st[-1][0]:
                    _, dt, hb = st.pop()
                    if not hb:
                        iss.add(f"EMPTY_ADMONITION:{dt.lower()}")
                else:
                    st[-1][2] = True
                idx += 1
                continue
            mo = re.match(r"^[ ]{0,3}(:{3,})[ \t]*([A-Za-z0-9_-]+)(?:[ \t]+.*|\[.*|\{.*)?$", vis)
            if mo:
                dc += 1
                dt = mo.group(2)
                if dt.lower() not in _DIR_T:
                    iss.add(f"INVALID_ADMONITION_TYPE:{dt.lower()}")
                if st:
                    st[-1][2] = True
                st.append([len(mo.group(1)), dt, False])
                idx += 1
                continue
            mg = re.match(r"^[ ]{0,3}>[ \t]*\[!([A-Za-z0-9_-]+)\][ \t]*$", vis)
            if mg:
                gc += 1
                gt = mg.group(1).upper()
                if gt not in _GH_T:
                    iss.add(f"INVALID_GITHUB_ALERT:{gt}")
                if st:
                    st[-1][2] = True
                hb = False
                qfc, qfl = "", 0
                j = idx + 1
                while j < len(lns) and re.match(r"^[ ]{0,3}>", lns[j]):
                    inn = re.sub(r"^[ ]{0,3}>[ \t]?", "", lns[j])
                    if qfc:
                        hb = True
                        qc = re.match(r"^[ ]{0,3}(`{3,}|~{3,})[ \t]*$", inn)
                        if qc and qc.group(1)[0] == qfc and len(qc.group(1)) >= qfl:
                            qfc, qfl = "", 0
                        j += 1
                        continue
                    qo = re.match(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$", inn)
                    if qo and not (qo.group(1)[0] == "`" and "`" in qo.group(2)):
                        qfc, qfl = qo.group(1)[0], len(qo.group(1))
                        hb = True
                        j += 1
                        continue
                    iv, ic = _sc(inn, ic)
                    if re.match(r"^[ \t]*\[!([A-Za-z0-9_-]+)\][ \t]*$", iv):
                        break
                    if iv.strip():
                        hb = True
                    j += 1
                if qfc:
                    return _eq_typed(out, {"task_id": tid, "status": "invalid", "compliant": False, "directive_count": 0, "github_alert_count": 0, "lint_issues": [], "errors": ["UNCLOSED_CODE_FENCE"]})
                if not hb:
                    iss.add(f"EMPTY_GITHUB_ALERT:{gt}")
                idx = j
                continue
        if st and vis.strip():
            st[-1][2] = True
        idx += 1

    if fc:
        return _eq_typed(out, {"task_id": tid, "status": "invalid", "compliant": False, "directive_count": 0, "github_alert_count": 0, "lint_issues": [], "errors": ["UNCLOSED_CODE_FENCE"]})
    while st:
        _, dt, _ = st.pop()
        iss.add(f"UNCLOSED_ADMONITION:{dt.lower()}")
    return _eq_typed(out, {"task_id": tid, "status": "valid", "compliant": not iss, "directive_count": dc, "github_alert_count": gc, "lint_issues": sorted(iss), "errors": []})


VERIFIERS = {
    "systemd-timer-gen": _ver_timer,
    "systemd-unit-gen": _ver_unit,
    "sec-systemd-mount-unit": _ver_mount,
    "ops-docs-markdown-admonition-lint": _ver_admon,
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
