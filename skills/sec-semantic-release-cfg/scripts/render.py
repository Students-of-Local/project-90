#!/usr/bin/env python3
"""Deterministic renderer for sec-semantic-release-cfg."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "onet-8676-maintain-accurate-complete-student-records": "onet-8676-maintain-accurate-complete-student-records",
  "onet-8683-prepare-administer-written-oral-performance": "onet-8683-prepare-administer-written-oral-performance",
  "onet-8684-schedule-class-times-maximum-attendance": "onet-8684-schedule-class-times-maximum-attendance",
  "ops-email-thread-action-extract": "ops-email-thread-action-extract",
  "order-picklist-rollup": "order-picklist-rollup",
  "peer-review-checklist": "peer-review-checklist",
  "problem-set-unit-check": "problem-set-unit-check",
  "quiz-from-reading": "quiz-from-reading",
  "scholarship-deadline-ics": "scholarship-deadline-ics",
  "sec-semantic-release-cfg": "sec-semantic-release-cfg",
  "sec-sentry-dsn-scrub-audit": "sec-sentry-dsn-scrub-audit",
  "sec-systemd-resource-slice": "sec-systemd-resource-slice",
  "sec-systemd-service-harden": "sec-systemd-service-harden",
  "sec-systemd-socket-activ": "sec-systemd-socket-activ",
  "sec-tailscale-exitnode-audit": "sec-tailscale-exitnode-audit",
  "sec-test-flaky-quarantine": "sec-test-flaky-quarantine",
  "size-chart-normalize": "size-chart-normalize",
  "syllabus-deadlines": "syllabus-deadlines",
  "systemd-unit-gen": "systemd-unit-gen",
  "unit-conversion-sheet": "unit-conversion-sheet"
}
REQ_FIELDS = {
  "onet-8676-maintain-accurate-complete-student-records": [
    "students",
    "complete_rec",
    "audit_err"
  ],
  "onet-8683-prepare-administer-written-oral-performance": [
    "written_pts",
    "oral_pts",
    "max_pts"
  ],
  "onet-8684-schedule-class-times-maximum-attendance": [
    "enrolled",
    "attended",
    "slots_n"
  ],
  "ops-email-thread-action-extract": [
    "thread_raw",
    "as_of"
  ],
  "order-picklist-rollup": [
    "slips_raw"
  ],
  "peer-review-checklist": [
    "review_raw",
    "min_words"
  ],
  "problem-set-unit-check": [
    "lhs_m",
    "lhs_s",
    "rhs_m",
    "rhs_s"
  ],
  "quiz-from-reading": [
    "quiz_raw"
  ],
  "scholarship-deadline-ics": [
    "today",
    "gpa_x100",
    "listings_spec"
  ],
  "sec-semantic-release-cfg": [
    "cfg_spec"
  ],
  "sec-sentry-dsn-scrub-audit": [
    "events_n",
    "pii_fields",
    "sample_bps"
  ],
  "sec-systemd-resource-slice": [
    "slice_spec"
  ],
  "sec-systemd-service-harden": [
    "unit_spec"
  ],
  "sec-systemd-socket-activ": [
    "sock_spec"
  ],
  "sec-tailscale-exitnode-audit": [
    "peers_raw",
    "warn_days"
  ],
  "sec-test-flaky-quarantine": [
    "history_spec",
    "max_flip_bps"
  ],
  "size-chart-normalize": [
    "s_cm",
    "m_cm",
    "l_cm"
  ],
  "syllabus-deadlines": [
    "hw_wt",
    "mid_wt",
    "fin_wt"
  ],
  "systemd-unit-gen": [
    "svc_spec"
  ],
  "unit-conversion-sheet": [
    "val_mm",
    "scale_div"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-8676-maintain-accurate-complete-student-records": [
    "audit_err",
    "complete_rec",
    "students"
  ],
  "onet-8683-prepare-administer-written-oral-performance": [
    "max_pts",
    "oral_pts",
    "written_pts"
  ],
  "onet-8684-schedule-class-times-maximum-attendance": [
    "attended",
    "enrolled",
    "slots_n"
  ],
  "ops-email-thread-action-extract": [
    "as_of",
    "thread_raw"
  ],
  "order-picklist-rollup": [
    "slips_raw"
  ],
  "peer-review-checklist": [
    "min_words",
    "review_raw"
  ],
  "problem-set-unit-check": [
    "lhs_m",
    "lhs_s",
    "rhs_m",
    "rhs_s"
  ],
  "quiz-from-reading": [
    "quiz_raw"
  ],
  "scholarship-deadline-ics": [
    "gpa_x100",
    "listings_spec",
    "today"
  ],
  "sec-semantic-release-cfg": [
    "cfg_spec"
  ],
  "sec-sentry-dsn-scrub-audit": [
    "events_n",
    "pii_fields",
    "sample_bps"
  ],
  "sec-systemd-resource-slice": [
    "slice_spec"
  ],
  "sec-systemd-service-harden": [
    "unit_spec"
  ],
  "sec-systemd-socket-activ": [
    "sock_spec"
  ],
  "sec-tailscale-exitnode-audit": [
    "peers_raw",
    "warn_days"
  ],
  "sec-test-flaky-quarantine": [
    "history_spec",
    "max_flip_bps"
  ],
  "size-chart-normalize": [
    "l_cm",
    "m_cm",
    "s_cm"
  ],
  "syllabus-deadlines": [
    "fin_wt",
    "hw_wt",
    "mid_wt"
  ],
  "systemd-unit-gen": [
    "svc_spec"
  ],
  "unit-conversion-sheet": [
    "scale_div",
    "val_mm"
  ]
}.items()}
CSV_MODES = {}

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
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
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
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    ROUTES = {
        'sec-semantic-release-cfg': 'sec-semantic-release-cfg',
        'sec-sentry-dsn-scrub-audit': 'sec-sentry-dsn-scrub-audit',
        'sec-systemd-resource-slice': 'sec-systemd-resource-slice',
        'sec-systemd-service-harden': 'sec-systemd-service-harden',
        'sec-systemd-socket-activ': 'sec-systemd-socket-activ',
    }

    def fn_render_sr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cfg_spec"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"branches", "plugins"}:
            return u.inv(tid, "bad_input")
        bch = set("abcdefghijklmnopqrstuvwxyz0123456789._/-")
        pch = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        brs = [x.strip() for x in kv["branches"].split(",")]
        pls = [x.strip() for x in kv["plugins"].split(",")]
        if not (1 <= len(brs) <= 6) or len(set(brs)) != len(brs):
            return u.inv(tid, "bad_input")
        for b in brs:
            if not (1 <= len(b) <= 24) or b[0] in "-/" or b[-1] == "/" or ".." in b or not set(b).issubset(bch):
                return u.inv(tid, "bad_input")
        if not (1 <= len(pls) <= 8) or len(set(pls)) != len(pls):
            return u.inv(tid, "bad_input")
        for pl in pls:
            if not (2 <= len(pl) <= 24) or not ("a" <= pl[0] <= "z") or not set(pl).issubset(pch):
                return u.inv(tid, "bad_input")
        rank = {
            "commit-analyzer": 0,
            "release-notes-generator": 1,
            "changelog": 2,
            "npm": 3,
            "git": 4,
            "github": 5,
        }
        known = set(rank) | {"exec"}
        unk = sorted(pl for pl in pls if pl not in known)
        ranks = [rank[pl] for pl in pls if pl in rank]
        ord_ok = ("commit-analyzer" in pls) and all(ranks[i] < ranks[i + 1] for i in range(len(ranks) - 1))
        has_main = any(b in ("main", "master") for b in brs)
        return {
            "task_id": tid,
            "status": "valid",
            "branch_count": len(brs),
            "plugin_count": len(pls),
            "has_main": has_main,
            "unknown_plugins": unk,
            "order_ok": ord_ok,
            "cfg_ok": has_main and ord_ok and len(unk) == 0,
        }

    def fn_render_sn(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            en = u.int_in(d["events_n"], 1, 1000000)
            pf = u.int_in(d["pii_fields"], 0, 10000)
            sb = u.int_in(d["sample_bps"], 0, 10000)
            if None in (en, pf, sb):
                return u.inv(tid, "bad_input")
            sampled = u.div_he(en * sb, 10000)
            return {
                "task_id": tid,
                "status": "valid",
                "sampled_events": sampled,
                "scrub_ok": pf == 0,
            }

    def fn_render_sl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["slice_spec"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"name", "mem_hi", "mem_max", "cpu_pct", "tasks"}:
            return u.inv(tid, "bad_input")
        nm = kv["name"]
        if not (2 <= len(nm) <= 24) or not ("a" <= nm[0] <= "z") or nm[-1] == "-":
            return u.inv(tid, "bad_input")
        if any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in nm):
            return u.inv(tid, "bad_input")
        mhi = u.csv_int(kv["mem_hi"], 16, 524288)
        mmax = u.csv_int(kv["mem_max"], 32, 524288)
        cpu = u.csv_int(kv["cpu_pct"], 10, 6400)
        tsk = u.csv_int(kv["tasks"], 8, 65536)
        if None in (mhi, mmax, cpu, tsk):
            return u.inv(tid, "bad_input")
        order_ok = mhi < mmax
        lines = [
            "[Unit]",
            "Description=Slice " + nm,
            "[Slice]",
            "MemoryHigh=" + str(mhi) + "M",
            "MemoryMax=" + str(mmax) + "M",
            "CPUQuota=" + str(cpu) + "%",
            "TasksMax=" + str(tsk),
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "unit_name": nm + ".slice",
            "headroom_mb": mmax - mhi,
            "mem_order_ok": order_ok,
            "slice_lines": lines,
            "slice_ok": order_ok and cpu <= 800 and tsk <= 4096,
        }

    def fn_render_hd(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            raw = d["unit_spec"]
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                return u.inv(tid, "bad_input")
            kv = {}
            for part in raw.strip().split(";"):
                part = part.strip()
                if not part:
                    continue
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or (not v and k != "CapabilityBoundingSet") or len(k) > 40 or len(v) > 64 or " " in k or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if not kv:
                return u.inv(tid, "bad_input")
            req_ctrls = (
                ("NoNewPrivileges", "yes"),
                ("PrivateTmp", "yes"),
                ("ProtectSystem", "strict"),
                ("ProtectHome", "yes"),
                ("CapabilityBoundingSet", ""),
            )
            on_n = 0
            patch = []
            for ck, cv in req_ctrls:
                if kv.get(ck) == cv:
                    on_n += 1
                else:
                    patch.append(f"{ck}={cv}")
            usr_v = kv.get("User", "root")
            is_root = (usr_v == "root") or (u.digits(usr_v) and int(usr_v) == 0)
            if is_root:
                patch.append("User=svc")
            patch.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "controls_on": on_n,
                "harden_bps": u.div_he(on_n * 10000, 5),
                "is_root": is_root,
                "missing_patch": patch,
                "sandbox_strong": (on_n == 5) and (not is_root),
            }

    def fn_render_sk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["sock_spec"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"name", "proto", "listen", "backlog", "max_conn", "idle_s"}:
            return u.inv(tid, "bad_input")
        nm, proto, lst = kv["name"], kv["proto"], kv["listen"]
        if not (2 <= len(nm) <= 20) or not ("a" <= nm[0] <= "z") or nm[-1] == "-":
            return u.inv(tid, "bad_input")
        if any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in nm):
            return u.inv(tid, "bad_input")
        if proto == "tcp":
            port = u.csv_int(lst, 1024, 65535)
            if port is None:
                return u.inv(tid, "bad_input")
            lval = "127.0.0.1:" + str(port)
        elif proto == "unix":
            if not (6 <= len(lst) <= 40) or lst[0] in "/-" or lst[-1] == "/" or "//" in lst or ".." in lst or not lst.endswith(".sock"):
                return u.inv(tid, "bad_input")
            if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-") for c in lst):
                return u.inv(tid, "bad_input")
            if any(seg in ("", ".", "..") for seg in lst.split("/")):
                return u.inv(tid, "bad_input")
            lval = "/run/" + lst
        else:
            return u.inv(tid, "bad_input")
        bl = u.csv_int(kv["backlog"], 1, 4096)
        mc = u.csv_int(kv["max_conn"], 1, 4096)
        idl = u.csv_int(kv["idle_s"], 0, 3600)
        if None in (bl, mc, idl):
            return u.inv(tid, "bad_input")
        s_lines = [
            "[Socket]",
            "ListenStream=" + lval,
            "Backlog=" + str(bl),
            "MaxConnections=" + str(mc),
            "Accept=yes",
            "NonBlocking=true",
        ]
        v_lines = [
            "[Service]",
            "ExecStart=/usr/local/bin/" + nm,
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "proto": proto,
            "socket_lines": s_lines,
            "service_lines": v_lines,
            "has_idle_exit": idl > 0,
            "pair_ok": bl <= mc and idl >= 30,
        }

    RENDER_FNS = {
        'sec-semantic-release-cfg': fn_render_sr,
        'sec-sentry-dsn-scrub-audit': fn_render_sn,
        'sec-systemd-resource-slice': fn_render_sl,
        'sec-systemd-service-harden': fn_render_hd,
        'sec-systemd-socket-activ': fn_render_sk,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        'sec-tailscale-exitnode-audit': 'sec-tailscale-exitnode-audit',
        'sec-test-flaky-quarantine': 'sec-test-flaky-quarantine',
        'systemd-unit-gen': 'systemd-unit-gen',
        'order-picklist-rollup': 'order-picklist-rollup',
        'size-chart-normalize': 'size-chart-normalize',
    }

    def fn_render_tx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["peers_raw"], 210)
        wd = u.int_in(d["warn_days"], 1, 90)
        if raw is None or wd is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        hch = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        seen = set()
        off = []
        expd = []
        soon = []
        exits = []
        ex_off = 0
        for row in rows:
            kv = {}
            for part in row.split(","):
                p = part.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"host", "online", "exit", "exp_d"}:
                return u.inv(tid, "bad_input")
            h, on, ex = kv["host"], kv["online"], kv["exit"]
            if not (2 <= len(h) <= 20) or not ("a" <= h[0] <= "z") or h in seen or not set(h).issubset(hch):
                return u.inv(tid, "bad_input")
            if on not in ("0", "1") or ex not in ("0", "1"):
                return u.inv(tid, "bad_input")
            ed = u.csv_int(kv["exp_d"], -365, 730)
            if ed is None:
                return u.inv(tid, "bad_input")
            seen.add(h)
            if on == "0":
                off.append(h)
            if ed <= 0:
                expd.append(h)
            elif ed <= wd:
                soon.append(h)
            if ex == "1":
                exits.append(h)
                if on == "0":
                    ex_off += 1
        off.sort()
        expd.sort()
        soon.sort()
        exits.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "peer_count": len(seen),
            "offline_hosts": off,
            "expired_hosts": expd,
            "expiring_hosts": soon,
            "exit_nodes": exits,
            "exit_offline": ex_off,
            "audit_ok": not off and not expd and not soon,
        }

    def fn_render_fq(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            raw = d["history_spec"]
            mx = u.int_in(d["max_flip_bps"], 0, 10000)
            if mx is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                return u.inv(tid, "bad_input")
            recs = [p.strip() for p in raw.strip().split("|")]
            if not recs or len(recs) > 100 or any(not p for p in recs):
                return u.inv(tid, "bad_input")
            seen = set()
            table = []
            quar = []
            max_obs = 0
            for rec in recs:
                kv = {}
                for part in rec.split(";"):
                    part = part.strip()
                    if "=" not in part:
                        return u.inv(tid, "bad_input")
                    k, v = part.split("=", 1)
                    k, v = k.strip(), v.strip()
                    if not k or not v or k in kv:
                        return u.inv(tid, "bad_input")
                    kv[k] = v
                if set(kv.keys()) != {"test", "runs"}:
                    return u.inv(tid, "bad_input")
                tn, rn = kv["test"], kv["runs"]
                if len(tn) > 40 or " " in tn or tn in seen or not (2 <= len(rn) <= 60) or any(c not in "PF" for c in rn):
                    return u.inv(tid, "bad_input")
                seen.add(tn)
                flips = sum(1 for a, b in zip(rn, rn[1:]) if a != b)
                fbps = u.div_he(flips * 10000, len(rn) - 1)
                if fbps > max_obs:
                    max_obs = fbps
                table.append((tn, fbps))
                if fbps > mx:
                    quar.append(tn)
            table.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "test_count": len(seen),
                "max_obs_bps": max_obs,
                "flip_table": [f"{t}:{b}" for t, b in table],
                "quarantine_tests": sorted(quar),
                "suite_stable": len(quar) == 0,
            }

    def fn_render_su(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["svc_spec"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"name", "user", "exec", "restart", "rsec", "burst", "mem_mb"}:
            return u.inv(tid, "bad_input")
        nm, usr, ex, rst = kv["name"], kv["user"], kv["exec"], kv["restart"]
        if not (2 <= len(nm) <= 20) or not ("a" <= nm[0] <= "z") or nm[-1] == "-" or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in nm):
            return u.inv(tid, "bad_input")
        if not (2 <= len(usr) <= 20) or not ("a" <= usr[0] <= "z") or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-") for c in usr):
            return u.inv(tid, "bad_input")
        if not (2 <= len(ex) <= 40) or ex[0] in "/-" or ex[-1] == "/" or "//" in ex or ".." in ex:
            return u.inv(tid, "bad_input")
        if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-") for c in ex) or any(s in ("", ".", "..") for s in ex.split("/")):
            return u.inv(tid, "bad_input")
        if rst not in ("on-failure", "always", "no"):
            return u.inv(tid, "bad_input")
        rsec = u.csv_int(kv["rsec"], 1, 300)
        burst = u.csv_int(kv["burst"], 1, 50)
        mem = u.csv_int(kv["mem_mb"], 32, 65536)
        if None in (rsec, burst, mem):
            return u.inv(tid, "bad_input")
        is_root = usr == "root"
        lines = [
            "[Unit]",
            "Description=" + nm,
            "StartLimitBurst=" + str(burst),
            "[Service]",
            "User=" + usr,
            "ExecStart=/usr/local/bin/" + ex,
            "Restart=" + rst,
            "RestartSec=" + str(rsec),
            "MemoryMax=" + str(mem) + "M",
            "NoNewPrivileges=yes",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "is_root": is_root,
            "unit_lines": lines,
            "unit_ok": (not is_root) and rst != "no" and rsec >= 2 and burst <= 10,
        }

    def fn_render_op(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["slips_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 15):
            return u.inv(tid, "bad_input")
        uc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-")
        slips = set()
        bins = set()
        agg = {}
        tot_u = 0
        for row in rows:
            kv = {}
            for part in row.split(","):
                p = part.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"slip", "bin", "sku", "qty"}:
                return u.inv(tid, "bad_input")
            sl, bn, sk = kv["slip"], kv["bin"], kv["sku"]
            if not (2 <= len(sl) <= 12) or not set(sl).issubset(uc):
                return u.inv(tid, "bad_input")
            if len(bn) != 6 or not ("A" <= bn[0] <= "Z") or bn[3] != "-" or not (u.digits(bn[1:3]) and u.digits(bn[4:6])):
                return u.inv(tid, "bad_input")
            if not (2 <= len(sk) <= 16) or not set(sk).issubset(uc):
                return u.inv(tid, "bad_input")
            qt = u.csv_int(kv["qty"], 1, 1000)
            if qt is None:
                return u.inv(tid, "bad_input")
            slips.add(sl)
            bins.add(bn)
            agg[(bn, sk)] = agg.get((bn, sk), 0) + qt
            tot_u += qt
        picks = [f"{b}:{s}:{q}" for (b, s), q in sorted(agg.items())]
        return {
            "task_id": tid,
            "status": "valid",
            "slip_count": len(slips),
            "bin_count": len(bins),
            "pick_line_count": len(picks),
            "total_units": tot_u,
            "consolidated_lines": len(rows) - len(picks),
            "pick_lines": picks,
        }

    def fn_render_sz(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            sc = u.int_in(d["s_cm"], 20, 300)
            mc = u.int_in(d["m_cm"], 20, 300)
            lc = u.int_in(d["l_cm"], 20, 300)
            if None in (sc, mc, lc):
                return u.inv(tid, "bad_input")
            # Convert cm to inches x10: cm * 1000 / 254
            return {
                "task_id": tid,
                "status": "valid",
                "s_in_x10": u.div_he(sc * 1000, 254),
                "l_in_x10": u.div_he(lc * 1000, 254),
                "monotonic": sc < mc < lc,
            }

    RENDER_FNS = {
        'sec-tailscale-exitnode-audit': fn_render_tx,
        'sec-test-flaky-quarantine': fn_render_fq,
        'systemd-unit-gen': fn_render_su,
        'order-picklist-rollup': fn_render_op,
        'size-chart-normalize': fn_render_sz,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        'onet-8676-maintain-accurate-complete-student-records': 'onet-8676-maintain-accurate-complete-student-records',
        'onet-8683-prepare-administer-written-oral-performance': 'onet-8683-prepare-administer-written-oral-performance',
        'onet-8684-schedule-class-times-maximum-attendance': 'onet-8684-schedule-class-times-maximum-attendance',
        'peer-review-checklist': 'peer-review-checklist',
        'problem-set-unit-check': 'problem-set-unit-check',
    }

    def fn_render_rc(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            st = u.int_in(d["students"], 1, 100000)
            cr = u.int_in(d["complete_rec"], 0, 100000)
            ae = u.int_in(d["audit_err"], 0, 100000)
            if None in (st, cr, ae) or cr > st:
                return u.inv(tid, "bad_input")
            return {
                "task_id": tid,
                "status": "valid",
                "complete_bps": u.div_he(cr * 10000, st),
                "incomplete_rec": st - cr,
                "policy_met": cr == st and ae == 0,
            }

    def fn_render_tg(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            wp = u.int_in(d["written_pts"], 0, 1000)
            op = u.int_in(d["oral_pts"], 0, 1000)
            mp = u.int_in(d["max_pts"], 1, 2000)
            if None in (wp, op, mp) or (wp + op) > mp:
                return u.inv(tid, "bad_input")
            tot = wp + op
            pct = u.div_he(tot * 10000, mp)
            return {
                "task_id": tid,
                "status": "valid",
                "total_pts": tot,
                "score_bps": pct,
                "passed": pct >= 7000,
            }

    def fn_render_cs(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            en = u.int_in(d["enrolled"], 1, 5000)
            at = u.int_in(d["attended"], 0, 5000)
            sn = u.int_in(d["slots_n"], 1, 50)
            if None in (en, at, sn) or at > en:
                return u.inv(tid, "bad_input")
            ab = u.div_he(at * 10000, en)
            return {
                "task_id": tid,
                "status": "valid",
                "attend_bps": ab,
                "avg_per_slot": u.div_he(at, sn),
                "high_attend": ab >= 8500,
            }

    def fn_render_pr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["review_raw"], 210)
        mw = u.int_in(d["min_words"], 1, 200)
        if raw is None or mw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        ich = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        seen = set()
        tot_sc = 0
        w_cnt = 0
        lows = []
        shorts = []
        for row in rows:
            kv = {}
            for seg in row.split(";"):
                p = seg.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"item", "score", "note"}:
                return u.inv(tid, "bad_input")
            it, nt = kv["item"], kv["note"]
            if not (2 <= len(it) <= 16) or it in seen or not set(it).issubset(ich) or not (1 <= len(nt) <= 80):
                return u.inv(tid, "bad_input")
            sc = u.csv_int(kv["score"], 0, 4)
            if sc is None:
                return u.inv(tid, "bad_input")
            seen.add(it)
            tot_sc += sc
            wc = len(nt.split())
            w_cnt += wc
            if sc <= 1:
                lows.append(it)
            if wc < 3:
                shorts.append(it)
        max_sc = len(seen) * 4
        lows.sort()
        shorts.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(seen),
            "total_score": tot_sc,
            "max_score": max_sc,
            "score_bps": u.div_he(tot_sc * 10000, max_sc),
            "word_count": w_cnt,
            "low_items": lows,
            "short_items": shorts,
            "review_ok": w_cnt >= mw and len(shorts) == 0,
        }

    def fn_render_du(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            lm = u.int_in(d["lhs_m"], -10, 10)
            ls = u.int_in(d["lhs_s"], -10, 10)
            rm = u.int_in(d["rhs_m"], -10, 10)
            rs = u.int_in(d["rhs_s"], -10, 10)
            if None in (lm, ls, rm, rs):
                return u.inv(tid, "bad_input")
            return {
                "task_id": tid,
                "status": "valid",
                "delta_m": lm - rm,
                "delta_s": ls - rs,
                "dim_consistent": lm == rm and ls == rs,
            }

    RENDER_FNS = {
        'onet-8676-maintain-accurate-complete-student-records': fn_render_rc,
        'onet-8683-prepare-administer-written-oral-performance': fn_render_tg,
        'onet-8684-schedule-class-times-maximum-attendance': fn_render_cs,
        'peer-review-checklist': fn_render_pr,
        'problem-set-unit-check': fn_render_du,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        'quiz-from-reading': 'quiz-from-reading',
        'scholarship-deadline-ics': 'scholarship-deadline-ics',
        'syllabus-deadlines': 'syllabus-deadlines',
        'unit-conversion-sheet': 'unit-conversion-sheet',
        'ops-email-thread-action-extract': 'ops-email-thread-action-extract',
    }

    def fn_render_qz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["quiz_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        qch = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        seen = set()
        bad_opt = 0
        dup_opt = 0
        bad_key = 0
        kcnt = {"A": 0, "B": 0, "C": 0, "D": 0}
        for row in rows:
            kv = {}
            for seg in row.split(";"):
                p = seg.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"id", "ans", "opts"}:
                return u.inv(tid, "bad_input")
            qid, ans = kv["id"], kv["ans"]
            if not (2 <= len(qid) <= 16) or qid in seen or not set(qid).issubset(qch):
                return u.inv(tid, "bad_input")
            if ans not in kcnt:
                return u.inv(tid, "bad_input")
            opts = [x.strip() for x in kv["opts"].split("~")]
            if not (2 <= len(opts) <= 6) or any(not (1 <= len(o) <= 40) for o in opts):
                return u.inv(tid, "bad_input")
            seen.add(qid)
            kcnt[ans] += 1
            if len(opts) != 4:
                bad_opt += 1
            if len(set(o.lower() for o in opts)) != len(opts):
                dup_opt += 1
            if (ord(ans) - ord("A")) >= len(opts):
                bad_key += 1
        mx_share = u.div_he(max(kcnt.values()) * 10000, len(seen))
        return {
            "task_id": tid,
            "status": "valid",
            "question_count": len(seen),
            "bad_opt_cnt": bad_opt,
            "dup_opt_cnt": dup_opt,
            "bad_key_cnt": bad_key,
            "max_key_share_bps": mx_share,
            "quiz_ok": bad_opt == 0 and dup_opt == 0 and bad_key == 0,
        }

    def fn_render_sc(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            td = u.parse_date(d["today"])
            gp = u.int_in(d["gpa_x100"], 0, 400)
            raw = d["listings_spec"]
            if td is None or gp is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                return u.inv(tid, "bad_input")
            recs = [p.strip() for p in raw.strip().split("|")]
            if not recs or len(recs) > 100 or any(not p for p in recs):
                return u.inv(tid, "bad_input")
            seen = set()
            elig_ev = []
            elig_nm = []
            tot_usd = 0
            for rec in recs:
                kv = {}
                for part in rec.split(";"):
                    part = part.strip()
                    if "=" not in part:
                        return u.inv(tid, "bad_input")
                    k, v = part.split("=", 1)
                    k, v = k.strip(), v.strip()
                    if not k or not v or k in kv:
                        return u.inv(tid, "bad_input")
                    kv[k] = v
                if set(kv.keys()) != {"name", "min_gpa", "due", "usd"}:
                    return u.inv(tid, "bad_input")
                nm = kv["name"]
                mg = u.csv_int(kv["min_gpa"], 0, 400)
                due = u.parse_date(kv["due"])
                usd = u.csv_int(kv["usd"], 100, 250000)
                if mg is None or due is None or usd is None or len(nm) > 32 or " " in nm or nm in seen:
                    return u.inv(tid, "bad_input")
                seen.add(nm)
                if gp >= mg and due >= td:
                    elig_nm.append(nm)
                    tot_usd += usd
                    elig_ev.append((due.strftime("%Y%m%d"), nm))
            elig_ev.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "listing_count": len(seen),
                "eligible_count": len(elig_nm),
                "total_elig_usd": tot_usd,
                "eligible_names": sorted(elig_nm),
                "ics_events": [f"DTSTART={dt};SUMMARY=due-{nm}" for dt, nm in elig_ev],
                "has_eligible": len(elig_nm) > 0,
            }

    def fn_render_sy(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            hw = u.int_in(d["hw_wt"], 0, 100)
            md = u.int_in(d["mid_wt"], 0, 100)
            fn = u.int_in(d["fin_wt"], 0, 100)
            if None in (hw, md, fn):
                return u.inv(tid, "bad_input")
            tot = hw + md + fn
            return {
                "task_id": tid,
                "status": "valid",
                "total_wt": tot,
                "weights_100": tot == 100,
            }

    def fn_render_si(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            vm = u.int_in(d["val_mm"], 1, 100000000)
            sd = u.int_in(d["scale_div"], 1, 10000)
            if None in (vm, sd):
                return u.inv(tid, "bad_input")
            return {
                "task_id": tid,
                "status": "valid",
                "val_cm_x10": vm,
                "val_m_x1000": vm,
                "scaled_val": u.div_he(vm, sd),
            }

    def fn_render_em(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["thread_raw"], 210)
        ref_d = u.parse_date(d["as_of"])
        if raw is None or ref_d is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        ich = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        och = set("abcdefghijklmnopqrstuvwxyz0123456789._-")
        seen = set()
        unowned = []
        undated = []
        overdue = []
        owners = set()
        p1_n = 0
        for row in rows:
            kv = {}
            for seg in row.split(";"):
                p = seg.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"id", "owner", "due", "pri"}:
                return u.inv(tid, "bad_input")
            aid, ow, du, pr = kv["id"], kv["owner"], kv["due"], kv["pri"]
            if not (2 <= len(aid) <= 16) or aid in seen or not set(aid).issubset(ich):
                return u.inv(tid, "bad_input")
            if pr not in ("P1", "P2", "P3"):
                return u.inv(tid, "bad_input")
            if ow != "none" and (not (2 <= len(ow) <= 20) or not set(ow).issubset(och)):
                return u.inv(tid, "bad_input")
            dd = None
            if du != "none":
                dd = u.parse_date(du)
                if dd is None:
                    return u.inv(tid, "bad_input")
            seen.add(aid)
            if ow == "none":
                unowned.append(aid)
            else:
                owners.add(ow)
            if dd is None:
                undated.append(aid)
            elif dd < ref_d:
                overdue.append(aid)
            if pr == "P1":
                p1_n += 1
        unowned.sort()
        undated.sort()
        overdue.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(seen),
            "p1_count": p1_n,
            "owners": sorted(owners),
            "unowned_ids": unowned,
            "undated_ids": undated,
            "overdue_ids": overdue,
            "thread_ok": not unowned and not undated and not overdue,
        }

    RENDER_FNS = {
        'quiz-from-reading': fn_render_qz,
        'scholarship-deadline-ics': fn_render_sc,
        'syllabus-deadlines': fn_render_sy,
        'unit-conversion-sheet': fn_render_si,
        'ops-email-thread-action-extract': fn_render_em,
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
