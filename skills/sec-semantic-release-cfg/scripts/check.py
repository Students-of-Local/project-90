#!/usr/bin/env python3
"""Clean-room independent verifier for sec-semantic-release-cfg."""
from __future__ import annotations
import re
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

    def fn_check_sr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cfg_spec"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"branches", "plugins"}:
            return u.inv(tid, "bad_input")
        bc = set("abcdefghijklmnopqrstuvwxyz0123456789._/-")
        pc = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        bs = [z.strip() for z in mp["branches"].split(",")]
        ps = [z.strip() for z in mp["plugins"].split(",")]
        if len(bs) < 1 or len(bs) > 6 or len(set(bs)) != len(bs):
            return u.inv(tid, "bad_input")
        if any(len(b) < 1 or len(b) > 24 or b[0] in "-/" or b[-1] == "/" or ".." in b or not set(b).issubset(bc) for b in bs):
            return u.inv(tid, "bad_input")
        if len(ps) < 1 or len(ps) > 8 or len(set(ps)) != len(ps):
            return u.inv(tid, "bad_input")
        if any(len(p) < 2 or len(p) > 24 or not ("a" <= p[0] <= "z") or not set(p).issubset(pc) for p in ps):
            return u.inv(tid, "bad_input")
        order_tbl = {
            "commit-analyzer": 0,
            "release-notes-generator": 1,
            "changelog": 2,
            "npm": 3,
            "git": 4,
            "github": 5,
        }
        bad_p = sorted(p for p in ps if p not in order_tbl and p != "exec")
        seq = [order_tbl[p] for p in ps if p in order_tbl]
        in_order = ("commit-analyzer" in ps) and all(a < b for a, b in zip(seq, seq[1:]))
        main_ok = ("main" in bs) or ("master" in bs)
        return {
            "task_id": tid,
            "status": "valid",
            "branch_count": len(bs),
            "plugin_count": len(ps),
            "has_main": main_ok,
            "unknown_plugins": bad_p,
            "order_ok": in_order,
            "cfg_ok": main_ok and in_order and (not bad_p),
        }

    def fn_check_sn(tid, d, u):
            def rhe(a, b):
                q, r = divmod(a, b)
                return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            e = u.int_in(d["events_n"], 1, 1000000)
            p = u.int_in(d["pii_fields"], 0, 10000)
            s = u.int_in(d["sample_bps"], 0, 10000)
            if any(x is None for x in (e, p, s)):
                return u.inv(tid, "bad_input")
            return {
                "task_id": tid,
                "status": "valid",
                "sampled_events": rhe(e * s, 10000),
                "scrub_ok": p == 0,
            }

    def fn_check_sl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["slice_spec"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"name", "mem_hi", "mem_max", "cpu_pct", "tasks"}:
            return u.inv(tid, "bad_input")
        nm = mp["name"]
        nc = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        if len(nm) < 2 or len(nm) > 24 or not ("a" <= nm[0] <= "z") or nm.endswith("-") or not set(nm).issubset(nc):
            return u.inv(tid, "bad_input")
        hi = u.csv_int(mp["mem_hi"], 16, 524288)
        mx = u.csv_int(mp["mem_max"], 32, 524288)
        cp = u.csv_int(mp["cpu_pct"], 10, 6400)
        tk = u.csv_int(mp["tasks"], 8, 65536)
        if any(x is None for x in (hi, mx, cp, tk)):
            return u.inv(tid, "bad_input")
        ord_m = hi < mx
        out_l = [
            "[Unit]",
            "Description=Slice " + nm,
            "[Slice]",
            f"MemoryHigh={hi}M",
            f"MemoryMax={mx}M",
            f"CPUQuota={cp}%",
            f"TasksMax={tk}",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "unit_name": nm + ".slice",
            "headroom_mb": mx - hi,
            "mem_order_ok": ord_m,
            "slice_lines": out_l,
            "slice_ok": ord_m and (cp <= 800) and (tk <= 4096),
        }

    def fn_check_hd(tid, d, u):
            def rhe(a, b):
                q, r = divmod(a, b)
                return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            txt = d["unit_spec"]
            if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                return u.inv(tid, "bad_input")
            body = txt.strip()
            if len(body) < 1 or len(body) > 2000:
                return u.inv(tid, "bad_input")
            mp = {}
            for seg in body.split(";"):
                t = seg.strip()
                if not t:
                    continue
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or (not fv and fk != "CapabilityBoundingSet") or len(fk) > 40 or len(fv) > 64 or " " in fk or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if not mp:
                return u.inv(tid, "bad_input")
            checks = [
                ("NoNewPrivileges", "yes"),
                ("PrivateTmp", "yes"),
                ("ProtectSystem", "strict"),
                ("ProtectHome", "yes"),
                ("CapabilityBoundingSet", ""),
            ]
            good = 0
            add = []
            for k0, v0 in checks:
                if mp.get(k0) == v0:
                    good += 1
                else:
                    add.append(k0 + "=" + v0)
            u_tok = mp.get("User", "root")
            root_u = u_tok == "root" or (u.digits(u_tok) and int(u_tok) == 0)
            if root_u:
                add.append("User=svc")
            add.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "controls_on": good,
                "harden_bps": rhe(good * 10000, 5),
                "is_root": root_u,
                "missing_patch": add,
                "sandbox_strong": (good == 5) and (not root_u),
            }

    def fn_check_sk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["sock_spec"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"name", "proto", "listen", "backlog", "max_conn", "idle_s"}:
            return u.inv(tid, "bad_input")
        nm, pr, ls = mp["name"], mp["proto"], mp["listen"]
        nc = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        pc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-")
        if len(nm) < 2 or len(nm) > 20 or not ("a" <= nm[0] <= "z") or nm.endswith("-") or not set(nm).issubset(nc):
            return u.inv(tid, "bad_input")
        if pr == "tcp":
            pt = u.csv_int(ls, 1024, 65535)
            if pt is None:
                return u.inv(tid, "bad_input")
            lv = f"127.0.0.1:{pt}"
        elif pr == "unix":
            if len(ls) < 6 or len(ls) > 40 or ls[0] in "/-" or ls.endswith("/") or "//" in ls or ".." in ls or not ls.endswith(".sock") or not set(ls).issubset(pc):
                return u.inv(tid, "bad_input")
            if any(part in ("", ".", "..") for part in ls.split("/")):
                return u.inv(tid, "bad_input")
            lv = "/run/" + ls
        else:
            return u.inv(tid, "bad_input")
        bg = u.csv_int(mp["backlog"], 1, 4096)
        mx = u.csv_int(mp["max_conn"], 1, 4096)
        id_s = u.csv_int(mp["idle_s"], 0, 3600)
        if any(x is None for x in (bg, mx, id_s)):
            return u.inv(tid, "bad_input")
        sk_l = ["[Socket]", "ListenStream=" + lv, f"Backlog={bg}", f"MaxConnections={mx}", "Accept=yes", "NonBlocking=true"]
        sv_l = ["[Service]", "ExecStart=/usr/local/bin/" + nm]
        return {
            "task_id": tid,
            "status": "valid",
            "proto": pr,
            "socket_lines": sk_l,
            "service_lines": sv_l,
            "has_idle_exit": id_s > 0,
            "pair_ok": (bg <= mx) and (id_s >= 30),
        }

    CHECK_FNS = {
        'sec-semantic-release-cfg': fn_check_sr,
        'sec-sentry-dsn-scrub-audit': fn_check_sn,
        'sec-systemd-resource-slice': fn_check_sl,
        'sec-systemd-service-harden': fn_check_hd,
        'sec-systemd-socket-activ': fn_check_sk,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        'sec-tailscale-exitnode-audit': 'sec-tailscale-exitnode-audit',
        'sec-test-flaky-quarantine': 'sec-test-flaky-quarantine',
        'systemd-unit-gen': 'systemd-unit-gen',
        'order-picklist-rollup': 'order-picklist-rollup',
        'size-chart-normalize': 'size-chart-normalize',
    }

    def fn_check_tx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["peers_raw"], 210)
        lim = u.int_in(d["warn_days"], 1, 90)
        if txt is None or lim is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 12:
            return u.inv(tid, "bad_input")
        hc = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        hosts = set()
        down = []
        dead = []
        warn = []
        exn = []
        ex_down = 0
        for rec in recs:
            mp = {}
            for tok in rec.split(","):
                s = tok.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"host", "online", "exit", "exp_d"}:
                return u.inv(tid, "bad_input")
            hn, on, ex = mp["host"], mp["online"], mp["exit"]
            if len(hn) < 2 or len(hn) > 20 or not ("a" <= hn[0] <= "z") or hn in hosts or not set(hn).issubset(hc):
                return u.inv(tid, "bad_input")
            if on not in ("0", "1") or ex not in ("0", "1"):
                return u.inv(tid, "bad_input")
            days = u.csv_int(mp["exp_d"], -365, 730)
            if days is None:
                return u.inv(tid, "bad_input")
            hosts.add(hn)
            if on == "0":
                down.append(hn)
            if days <= 0:
                dead.append(hn)
            elif days <= lim:
                warn.append(hn)
            if ex == "1":
                exn.append(hn)
                if on == "0":
                    ex_down += 1
        return {
            "task_id": tid,
            "status": "valid",
            "peer_count": len(hosts),
            "offline_hosts": sorted(down),
            "expired_hosts": sorted(dead),
            "expiring_hosts": sorted(warn),
            "exit_nodes": sorted(exn),
            "exit_offline": ex_down,
            "audit_ok": (not down) and (not dead) and (not warn),
        }

    def fn_check_fq(tid, d, u):
            def rhe(a, b):
                q, r = divmod(a, b)
                return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            cap = u.int_in(d["max_flip_bps"], 0, 10000)
            txt = d["history_spec"]
            if cap is None or type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                return u.inv(tid, "bad_input")
            body = txt.strip()
            if len(body) < 1 or len(body) > 2000:
                return u.inv(tid, "bad_input")
            chunks = body.split("|")
            if len(chunks) > 100:
                return u.inv(tid, "bad_input")
            names = set()
            rows = []
            flaky = []
            hi = 0
            for ch in chunks:
                c = ch.strip()
                if not c:
                    return u.inv(tid, "bad_input")
                mp = {}
                for tok in c.split(";"):
                    t = tok.strip()
                    pos = t.find("=")
                    if pos <= 0:
                        return u.inv(tid, "bad_input")
                    fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                    if not fk or not fv or fk in mp:
                        return u.inv(tid, "bad_input")
                    mp[fk] = fv
                if len(mp) != 2 or "test" not in mp or "runs" not in mp:
                    return u.inv(tid, "bad_input")
                nm, seq = mp["test"], mp["runs"]
                if len(nm) > 40 or " " in nm or nm in names or len(seq) < 2 or len(seq) > 60:
                    return u.inv(tid, "bad_input")
                if not all(ch == "P" or ch == "F" for ch in seq):
                    return u.inv(tid, "bad_input")
                names.add(nm)
                fl = 0
                for i in range(1, len(seq)):
                    if seq[i] != seq[i - 1]:
                        fl += 1
                rt = rhe(fl * 10000, len(seq) - 1)
                if rt > hi:
                    hi = rt
                rows.append((nm, rt))
                if rt > cap:
                    flaky.append(nm)
            rows.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "test_count": len(names),
                "max_obs_bps": hi,
                "flip_table": [a + ":" + str(b) for a, b in rows],
                "quarantine_tests": sorted(flaky),
                "suite_stable": len(flaky) == 0,
            }

    def fn_check_su(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["svc_spec"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"name", "user", "exec", "restart", "rsec", "burst", "mem_mb"}:
            return u.inv(tid, "bad_input")
        nm, us, ex, rs = mp["name"], mp["user"], mp["exec"], mp["restart"]
        nc = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        uc = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        pc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-")
        if len(nm) < 2 or len(nm) > 20 or not ("a" <= nm[0] <= "z") or nm.endswith("-") or not set(nm).issubset(nc):
            return u.inv(tid, "bad_input")
        if len(us) < 2 or len(us) > 20 or not ("a" <= us[0] <= "z") or not set(us).issubset(uc):
            return u.inv(tid, "bad_input")
        if len(ex) < 2 or len(ex) > 40 or ex[0] in "/-" or ex.endswith("/") or "//" in ex or ".." in ex or not set(ex).issubset(pc):
            return u.inv(tid, "bad_input")
        if any(part in ("", ".", "..") for part in ex.split("/")):
            return u.inv(tid, "bad_input")
        if rs not in ("on-failure", "always", "no"):
            return u.inv(tid, "bad_input")
        sc = u.csv_int(mp["rsec"], 1, 300)
        br = u.csv_int(mp["burst"], 1, 50)
        mm = u.csv_int(mp["mem_mb"], 32, 65536)
        if any(x is None for x in (sc, br, mm)):
            return u.inv(tid, "bad_input")
        rt = us == "root"
        ul = [
            "[Unit]",
            "Description=" + nm,
            f"StartLimitBurst={br}",
            "[Service]",
            "User=" + us,
            "ExecStart=/usr/local/bin/" + ex,
            "Restart=" + rs,
            f"RestartSec={sc}",
            f"MemoryMax={mm}M",
            "NoNewPrivileges=yes",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "is_root": rt,
            "unit_lines": ul,
            "unit_ok": (not rt) and (rs != "no") and (sc >= 2) and (br <= 10),
        }

    def fn_check_op(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["slips_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 15:
            return u.inv(tid, "bad_input")
        ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-")
        s_set = set()
        b_set = set()
        by_bs = {}
        u_sum = 0
        for rec in recs:
            mp = {}
            for tok in rec.split(","):
                s = tok.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"slip", "bin", "sku", "qty"}:
                return u.inv(tid, "bad_input")
            sp, bn, sk = mp["slip"], mp["bin"], mp["sku"]
            if len(sp) < 2 or len(sp) > 12 or not set(sp).issubset(ch):
                return u.inv(tid, "bad_input")
            if len(bn) != 6 or not ("A" <= bn[0] <= "Z") or bn[3] != "-" or not u.digits(bn[1:3]) or not u.digits(bn[4:6]):
                return u.inv(tid, "bad_input")
            if len(sk) < 2 or len(sk) > 16 or not set(sk).issubset(ch):
                return u.inv(tid, "bad_input")
            q = u.csv_int(mp["qty"], 1, 1000)
            if q is None:
                return u.inv(tid, "bad_input")
            s_set.add(sp)
            b_set.add(bn)
            by_bs[(bn, sk)] = by_bs.get((bn, sk), 0) + q
            u_sum += q
        out_p = [b + ":" + s + ":" + str(q) for (b, s), q in sorted(by_bs.items())]
        return {
            "task_id": tid,
            "status": "valid",
            "slip_count": len(s_set),
            "bin_count": len(b_set),
            "pick_line_count": len(out_p),
            "total_units": u_sum,
            "consolidated_lines": len(recs) - len(out_p),
            "pick_lines": out_p,
        }

    def fn_check_sz(tid, d, u):
            def rhe(a, b):
                q, r = divmod(a, b)
                return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            s = u.int_in(d["s_cm"], 20, 300)
            m = u.int_in(d["m_cm"], 20, 300)
            l = u.int_in(d["l_cm"], 20, 300)
            if any(x is None for x in (s, m, l)):
                return u.inv(tid, "bad_input")
            return {
                "task_id": tid,
                "status": "valid",
                "s_in_x10": rhe(s * 1000, 254),
                "l_in_x10": rhe(l * 1000, 254),
                "monotonic": (s < m) and (m < l),
            }

    CHECK_FNS = {
        'sec-tailscale-exitnode-audit': fn_check_tx,
        'sec-test-flaky-quarantine': fn_check_fq,
        'systemd-unit-gen': fn_check_su,
        'order-picklist-rollup': fn_check_op,
        'size-chart-normalize': fn_check_sz,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        'onet-8676-maintain-accurate-complete-student-records': 'onet-8676-maintain-accurate-complete-student-records',
        'onet-8683-prepare-administer-written-oral-performance': 'onet-8683-prepare-administer-written-oral-performance',
        'onet-8684-schedule-class-times-maximum-attendance': 'onet-8684-schedule-class-times-maximum-attendance',
        'peer-review-checklist': 'peer-review-checklist',
        'problem-set-unit-check': 'problem-set-unit-check',
    }

    def fn_check_rc(tid, d, u):
            def rhe(a, b):
                q, r = divmod(a, b)
                return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            s = u.int_in(d["students"], 1, 100000)
            c = u.int_in(d["complete_rec"], 0, 100000)
            e = u.int_in(d["audit_err"], 0, 100000)
            if any(x is None for x in (s, c, e)) or c > s:
                return u.inv(tid, "bad_input")
            return {
                "task_id": tid,
                "status": "valid",
                "complete_bps": rhe(c * 10000, s),
                "incomplete_rec": s - c,
                "policy_met": (s == c) and (e == 0),
            }

    def fn_check_tg(tid, d, u):
            def rhe(a, b):
                q, r = divmod(a, b)
                return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            w = u.int_in(d["written_pts"], 0, 1000)
            o = u.int_in(d["oral_pts"], 0, 1000)
            m = u.int_in(d["max_pts"], 1, 2000)
            if any(x is None for x in (w, o, m)) or w + o > m:
                return u.inv(tid, "bad_input")
            sm = w + o
            bps = rhe(sm * 10000, m)
            return {
                "task_id": tid,
                "status": "valid",
                "total_pts": sm,
                "score_bps": bps,
                "passed": bps >= 7000,
            }

    def fn_check_cs(tid, d, u):
            def rhe(a, b):
                q, r = divmod(a, b)
                return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            e = u.int_in(d["enrolled"], 1, 5000)
            a = u.int_in(d["attended"], 0, 5000)
            s = u.int_in(d["slots_n"], 1, 50)
            if any(x is None for x in (e, a, s)) or a > e:
                return u.inv(tid, "bad_input")
            bps = rhe(a * 10000, e)
            return {
                "task_id": tid,
                "status": "valid",
                "attend_bps": bps,
                "avg_per_slot": rhe(a, s),
                "high_attend": bps >= 8500,
            }

    def fn_check_pr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["review_raw"], 210)
        lim = u.int_in(d["min_words"], 1, 200)
        if txt is None or lim is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 10:
            return u.inv(tid, "bad_input")
        ic = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        ids = set()
        s_sum = 0
        words = 0
        bad_s = []
        too_sh = []
        for rec in recs:
            mp = {}
            for part in rec.split(";"):
                s = part.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"item", "score", "note"}:
                return u.inv(tid, "bad_input")
            nm, nt = mp["item"], mp["note"]
            if len(nm) < 2 or len(nm) > 16 or nm in ids or not set(nm).issubset(ic) or len(nt) < 1 or len(nt) > 80:
                return u.inv(tid, "bad_input")
            sc = u.csv_int(mp["score"], 0, 4)
            if sc is None:
                return u.inv(tid, "bad_input")
            ids.add(nm)
            s_sum += sc
            nw = len(nt.split())
            words += nw
            if sc <= 1:
                bad_s.append(nm)
            if nw < 3:
                too_sh.append(nm)
        mx = len(ids) * 4
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(ids),
            "total_score": s_sum,
            "max_score": mx,
            "score_bps": rhe(s_sum * 10000, mx),
            "word_count": words,
            "low_items": sorted(bad_s),
            "short_items": sorted(too_sh),
            "review_ok": (words >= lim) and (not too_sh),
        }

    def fn_check_du(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            a = u.int_in(d["lhs_m"], -10, 10)
            b = u.int_in(d["lhs_s"], -10, 10)
            c = u.int_in(d["rhs_m"], -10, 10)
            e = u.int_in(d["rhs_s"], -10, 10)
            if any(x is None for x in (a, b, c, e)):
                return u.inv(tid, "bad_input")
            return {
                "task_id": tid,
                "status": "valid",
                "delta_m": a - c,
                "delta_s": b - e,
                "dim_consistent": (a - c == 0) and (b - e == 0),
            }

    CHECK_FNS = {
        'onet-8676-maintain-accurate-complete-student-records': fn_check_rc,
        'onet-8683-prepare-administer-written-oral-performance': fn_check_tg,
        'onet-8684-schedule-class-times-maximum-attendance': fn_check_cs,
        'peer-review-checklist': fn_check_pr,
        'problem-set-unit-check': fn_check_du,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        'quiz-from-reading': 'quiz-from-reading',
        'scholarship-deadline-ics': 'scholarship-deadline-ics',
        'syllabus-deadlines': 'syllabus-deadlines',
        'unit-conversion-sheet': 'unit-conversion-sheet',
        'ops-email-thread-action-extract': 'ops-email-thread-action-extract',
    }

    def fn_check_qz(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["quiz_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 10:
            return u.inv(tid, "bad_input")
        qc = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        qids = set()
        b_o = 0
        d_o = 0
        b_k = 0
        dist = {"A": 0, "B": 0, "C": 0, "D": 0}
        for rec in recs:
            mp = {}
            for part in rec.split(";"):
                s = part.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"id", "ans", "opts"}:
                return u.inv(tid, "bad_input")
            qi, an = mp["id"], mp["ans"]
            if len(qi) < 2 or len(qi) > 16 or qi in qids or not set(qi).issubset(qc) or an not in dist:
                return u.inv(tid, "bad_input")
            os = [z.strip() for z in mp["opts"].split("~")]
            if len(os) < 2 or len(os) > 6 or any(len(o) < 1 or len(o) > 40 for o in os):
                return u.inv(tid, "bad_input")
            qids.add(qi)
            dist[an] += 1
            if len(os) != 4:
                b_o += 1
            if len({o.lower() for o in os}) != len(os):
                d_o += 1
            if ("ABCD".index(an)) >= len(os):
                b_k += 1
        hi = max(dist.values())
        return {
            "task_id": tid,
            "status": "valid",
            "question_count": len(qids),
            "bad_opt_cnt": b_o,
            "dup_opt_cnt": d_o,
            "bad_key_cnt": b_k,
            "max_key_share_bps": rhe(hi * 10000, len(qids)),
            "quiz_ok": (b_o == 0) and (d_o == 0) and (b_k == 0),
        }

    def fn_check_sc(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            now_d = u.parse_date(d["today"])
            gpa = u.int_in(d["gpa_x100"], 0, 400)
            txt = d["listings_spec"]
            if now_d is None or gpa is None or type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                return u.inv(tid, "bad_input")
            body = txt.strip()
            if len(body) < 1 or len(body) > 2000:
                return u.inv(tid, "bad_input")
            chunks = body.split("|")
            if len(chunks) > 100:
                return u.inv(tid, "bad_input")
            names = set()
            kept = []
            ev = []
            sum_u = 0
            for ch in chunks:
                c = ch.strip()
                if not c:
                    return u.inv(tid, "bad_input")
                mp = {}
                for tok in c.split(";"):
                    t = tok.strip()
                    pos = t.find("=")
                    if pos <= 0:
                        return u.inv(tid, "bad_input")
                    fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                    if not fk or not fv or fk in mp:
                        return u.inv(tid, "bad_input")
                    mp[fk] = fv
                if len(mp) != 4 or not all(k in mp for k in ("name", "min_gpa", "due", "usd")):
                    return u.inv(tid, "bad_input")
                nm = mp["name"]
                mg = u.csv_int(mp["min_gpa"], 0, 400)
                dd = u.parse_date(mp["due"])
                am = u.csv_int(mp["usd"], 100, 250000)
                if mg is None or dd is None or am is None or len(nm) > 32 or " " in nm or nm in names:
                    return u.inv(tid, "bad_input")
                names.add(nm)
                if gpa >= mg and dd >= now_d:
                    kept.append(nm)
                    sum_u += am
                    ev.append((f"{dd.year:04d}{dd.month:02d}{dd.day:02d}", nm))
            ev.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "listing_count": len(names),
                "eligible_count": len(kept),
                "total_elig_usd": sum_u,
                "eligible_names": sorted(kept),
                "ics_events": ["DTSTART=" + a + ";SUMMARY=due-" + b for a, b in ev],
                "has_eligible": len(kept) >= 1,
            }

    def fn_check_sy(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            h = u.int_in(d["hw_wt"], 0, 100)
            m = u.int_in(d["mid_wt"], 0, 100)
            f = u.int_in(d["fin_wt"], 0, 100)
            if any(x is None for x in (h, m, f)):
                return u.inv(tid, "bad_input")
            sm = h + m + f
            return {
                "task_id": tid,
                "status": "valid",
                "total_wt": sm,
                "weights_100": sm == 100,
            }

    def fn_check_si(tid, d, u):
            def rhe(a, b):
                q, r = divmod(a, b)
                return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            v = u.int_in(d["val_mm"], 1, 100000000)
            s = u.int_in(d["scale_div"], 1, 10000)
            if v is None or s is None:
                return u.inv(tid, "bad_input")
            return {
                "task_id": tid,
                "status": "valid",
                "val_cm_x10": v,
                "val_m_x1000": v,
                "scaled_val": rhe(v, s),
            }

    def fn_check_em(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["thread_raw"], 210)
        today = u.parse_date(d["as_of"])
        if txt is None or today is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 12:
            return u.inv(tid, "bad_input")
        ic = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        oc = set("abcdefghijklmnopqrstuvwxyz0123456789._-")
        ids = set()
        no_o = []
        no_d = []
        late = []
        ow_set = set()
        p1s = 0
        for rec in recs:
            mp = {}
            for part in rec.split(";"):
                s = part.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"id", "owner", "due", "pri"}:
                return u.inv(tid, "bad_input")
            i_id, ow, du, pr = mp["id"], mp["owner"], mp["due"], mp["pri"]
            if len(i_id) < 2 or len(i_id) > 16 or i_id in ids or not set(i_id).issubset(ic) or pr not in ("P1", "P2", "P3"):
                return u.inv(tid, "bad_input")
            if ow != "none" and (len(ow) < 2 or len(ow) > 20 or not set(ow).issubset(oc)):
                return u.inv(tid, "bad_input")
            due_dt = None if du == "none" else u.parse_date(du)
            if du != "none" and due_dt is None:
                return u.inv(tid, "bad_input")
            ids.add(i_id)
            if ow == "none":
                no_o.append(i_id)
            else:
                ow_set.add(ow)
            if due_dt is None:
                no_d.append(i_id)
            elif due_dt < today:
                late.append(i_id)
            if pr == "P1":
                p1s += 1
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(ids),
            "p1_count": p1s,
            "owners": sorted(ow_set),
            "unowned_ids": sorted(no_o),
            "undated_ids": sorted(no_d),
            "overdue_ids": sorted(late),
            "thread_ok": (not no_o) and (not no_d) and (not late),
        }

    CHECK_FNS = {
        'quiz-from-reading': fn_check_qz,
        'scholarship-deadline-ics': fn_check_sc,
        'syllabus-deadlines': fn_check_sy,
        'unit-conversion-sheet': fn_check_si,
        'ops-email-thread-action-extract': fn_check_em,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Maintain accurate and complete student records as required by administrative policy": "onet-8676-maintain-accurate-complete-student-records",
  "Prepare and administer written, oral, and performance tests, and issue grades in accordance with performance": "onet-8683-prepare-administer-written-oral-performance",
  "Schedule class times to ensure maximum attendance": "onet-8684-schedule-class-times-maximum-attendance",
  "Multi-reply email thread to owner-assigned action items & ISO deadlines": "ops-email-thread-action-extract",
  "Batch packing slips to bin-sorted warehouse pick-list JSON": "order-picklist-rollup",
  "Student peer-review notes to structured rubric-mapped feedback JSON": "peer-review-checklist",
  "Worked physics/chem steps to dimensional-analysis unit audit": "problem-set-unit-check",
  "Study passage to 4-option multiple-choice JSON": "quiz-from-reading",
  "Scholarship/grant listings text to eligibility-filtered deadline .ics": "scholarship-deadline-ics",
  "semantic-release .releaserc JSON to branch & plugin order lint": "sec-semantic-release-cfg",
  "Sentry SDK config & sample events to PII scrub & rate audit": "sec-sentry-dsn-scrub-audit",
  "Linux service group specs to systemd .slice cgroup limits": "sec-systemd-resource-slice",
  "Existing systemd .service unit to sandbox hardening patch": "sec-systemd-service-harden",
  "Daemon listen spec to paired systemd .socket & .service units": "sec-systemd-socket-activ",
  "Tailscale status --json output to key-expiry & offline audit": "sec-tailscale-exitnode-audit",
  "30-day JUnit XML test history to flaky flip-rate table": "sec-test-flaky-quarantine",
  "Apparel measurement table (in/cm) to dual-unit monotonic size JSON": "size-chart-normalize",
  "Course syllabus text to graded deadline schedule": "syllabus-deadlines",
  "Service spec to valid systemd .service unit": "systemd-unit-gen",
  "Lab measurements to SI-unit table with sig figs": "unit-conversion-sheet"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
