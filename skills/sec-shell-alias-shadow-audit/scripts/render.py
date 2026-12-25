#!/usr/bin/env python3
"""Deterministic renderer for sec-shell-alias-shadow-audit."""
from __future__ import annotations
from datetime import date
import json
import re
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
  "sec-shell-alias-shadow-audit": "sec-shell-alias-shadow-audit",
  "sec-socat-nc-relay-argv": "sec-socat-nc-relay-argv",
  "sec-sort-uniq-freq-argv": "sec-sort-uniq-freq-argv",
  "sec-sqlite3-pragma-audit": "sec-sqlite3-pragma-audit",
  "sec-ss-lsof-port-bind-parse": "sec-ss-lsof-port-bind-parse",
  "sec-ssh-keygen-convert-argv": "sec-ssh-keygen-convert-argv",
  "sec-strace-summary-parse": "sec-strace-summary-parse",
  "sec-systemctl-failed-audit": "sec-systemctl-failed-audit",
  "sec-systemd-analyze-parse": "sec-systemd-analyze-parse",
  "sec-taskfile-yaml-gen": "sec-taskfile-yaml-gen",
  "sec-tee-process-subst-pipe": "sec-tee-process-subst-pipe",
  "sec-terraform-state-mv-plan": "sec-terraform-state-mv-plan",
  "sec-tmux-status-format": "sec-tmux-status-format",
  "sec-tr-cut-paste-pipeline": "sec-tr-cut-paste-pipeline",
  "sec-trap-cleanup-bash-head": "sec-trap-cleanup-bash-head",
  "sec-tshark-fields-tsv-argv": "sec-tshark-fields-tsv-argv",
  "sec-watch-interval-safe-argv": "sec-watch-interval-safe-argv",
  "sec-wg-show-dump-parse": "sec-wg-show-dump-parse",
  "sec-whois-rdap-expiry-parse": "sec-whois-rdap-expiry-parse"
}
REQ_FIELDS = {
  "sec-shell-alias-shadow-audit": ["bins_n", "clean_n", "shdw_n", "fn_n"],
  "sec-socat-nc-relay-argv": ["listen_host", "listen_port", "target_host", "target_port", "max_children", "tls"],
  "sec-sort-uniq-freq-argv": ["sort_spec"],
  "sec-sqlite3-pragma-audit": ["free_pg", "wal_pg", "max_pg", "tot_pg"],
  "sec-ss-lsof-port-bind-parse": ["ss_output"],
  "sec-ssh-keygen-convert-argv": ["key_spec"],
  "sec-strace-summary-parse": ["trace_log"],
  "sec-systemctl-failed-audit": ["units_n", "act_n", "fail_n", "deg_n"],
  "sec-systemd-analyze-parse": ["blame_spec", "sla_ms"],
  "sec-taskfile-yaml-gen": ["tasks"],
  "sec-tee-process-subst-pipe": ["stream_spec"],
  "sec-terraform-state-mv-plan": ["moves_spec"],
  "sec-tmux-status-format": ["status_spec"],
  "sec-tr-cut-paste-pipeline": ["op", "delim", "cols", "in_file"],
  "sec-trap-cleanup-bash-head": ["script_name", "tmp_prefix", "signals"],
  "sec-tshark-fields-tsv-argv": ["triage_spec"],
  "sec-watch-interval-safe-argv": ["watch_spec"],
  "sec-wg-show-dump-parse": ["wg_dump", "now_epoch"],
  "sec-whois-rdap-expiry-parse": ["rdap_json", "now_date"]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-shell-alias-shadow-audit": ["bins_n", "clean_n", "fn_n", "shdw_n"],
  "sec-socat-nc-relay-argv": ["listen_host", "listen_port", "target_host", "target_port", "max_children", "tls"],
  "sec-sort-uniq-freq-argv": ["sort_spec"],
  "sec-sqlite3-pragma-audit": ["free_pg", "max_pg", "tot_pg", "wal_pg"],
  "sec-ss-lsof-port-bind-parse": ["ss_output"],
  "sec-ssh-keygen-convert-argv": ["key_spec"],
  "sec-strace-summary-parse": ["trace_log"],
  "sec-systemctl-failed-audit": ["act_n", "deg_n", "fail_n", "units_n"],
  "sec-systemd-analyze-parse": ["blame_spec", "sla_ms"],
  "sec-taskfile-yaml-gen": ["tasks"],
  "sec-tee-process-subst-pipe": ["stream_spec"],
  "sec-terraform-state-mv-plan": ["moves_spec"],
  "sec-tmux-status-format": ["status_spec"],
  "sec-tr-cut-paste-pipeline": ["op", "delim", "cols", "in_file"],
  "sec-trap-cleanup-bash-head": ["script_name", "tmp_prefix", "signals"],
  "sec-tshark-fields-tsv-argv": ["triage_spec"],
  "sec-watch-interval-safe-argv": ["watch_spec"],
  "sec-wg-show-dump-parse": ["wg_dump", "now_epoch"],
  "sec-whois-rdap-expiry-parse": ["rdap_json", "now_date", "warn_days"]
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
        "shl_shd": "sec-shell-alias-shadow-audit",
        "soc_rly": "sec-socat-nc-relay-argv",
        "srt_unq": "sec-sort-uniq-freq-argv",
        "sql_prg": "sec-sqlite3-pragma-audit",
        "ss_bnd": "sec-ss-lsof-port-bind-parse",
    }

    def fn_render_shl_shd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["bins_n"], 1, 5000)
        a1 = u.int_in(d["clean_n"], 0, 5000)
        a2 = u.int_in(d["shdw_n"], 0, 5000)
        a3 = u.int_in(d["fn_n"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "ovrd_n": rm,
            "clean_bps": bp,
            "shl_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_soc_rly(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lh = u.str_id(d["listen_host"], 20)
        lp = u.int_in(d["listen_port"], 1024, 65535)
        th = u.str_id(d["target_host"], 80)
        tp = u.int_in(d["target_port"], 1, 65535)
        mc = u.int_in(d["max_children"], 1, 256)
        tls = u.str_id(d["tls"], 8)
        if None in (lh, lp, th, tp, mc, tls) or lh not in ("127.0.0.1", "::1", "0.0.0.0") or tls not in ("on", "off"):
            return u.inv(tid, "bad_input")
        if th.startswith("-") or th.startswith(".") or th.endswith(".") or ".." in th:
            return u.inv(tid, "bad_input")
        if not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in ".-" for c in th):
            return u.inv(tid, "bad_input")
        l_addr = f"TCP-LISTEN:{lp},bind={lh},reuseaddr,fork,backlog={mc}"
        t_addr = f"OPENSSL:{th}:{tp},verify=1" if tls == "on" else f"TCP:{th}:{tp}"
        argv = ["socat", "-T30", l_addr, t_addr]
        findings = []
        if lh == "0.0.0.0":
            findings.append("wildcard_bind")
        if tls == "off" and th not in ("127.0.0.1", "localhost"):
            findings.append("cleartext_remote")
        if mc > 64:
            findings.append("high_concurrency")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "argv": argv,
            "findings": findings,
            "rly_ok": len(findings) == 0,
        }

    def fn_render_srt_unq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        spec = u.str_id(d["sort_spec"], 240)
        if spec is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in spec.split(";"):
            s = seg.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            k = s[:eq].strip().lower()
            v = s[eq + 1:].strip()
            if not v or k in mp:
                return u.inv(tid, "bad_spec")
            mp[k] = v
        if set(mp) - {"keys", "unique", "freq", "delim", "in_file"}:
            return u.inv(tid, "bad_spec")
        if "keys" not in mp or "in_file" not in mp:
            return u.inv(tid, "bad_spec")
        dmap = {"comma": ",", "colon": ":", "tab": "\t", "space": " "}
        dm = mp.get("delim", "comma").lower()
        if dm not in dmap:
            return u.inv(tid, "bad_delim")
        uniq = mp.get("unique", "no").lower()
        freq = mp.get("freq", "yes").lower()
        if uniq not in ("yes", "no") or freq not in ("yes", "no"):
            return u.inv(tid, "bad_spec")
        fp = mp["in_file"]
        if not fp or len(fp) > 80 or fp[0] in "/-." or ".." in fp:
            return u.inv(tid, "unsafe_file")
        for ch in fp:
            if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "._/-"):
                return u.inv(tid, "unsafe_file")
        ktoks = [x.strip().lower() for x in mp["keys"].split(",") if x.strip()]
        if not ktoks or len(ktoks) > 8:
            return u.inv(tid, "bad_key")
        args = ["LC_ALL=C", "sort", "-t", dmap[dm]]
        nkeys = 0
        for kt in ktoks:
            mode = ""
            if kt and kt[-1] in ("n", "v", "r"):
                mode = kt[-1]
                kt = kt[:-1]
            if not u.digits(kt) or len(kt) > 3:
                return u.inv(tid, "bad_key")
            col = int(kt)
            if col < 1 or col > 99:
                return u.inv(tid, "bad_key")
            flag = "-k" + str(col) + "," + str(col)
            if mode == "n":
                flag += "n"
            elif mode == "v":
                flag += "V"
            elif mode == "r":
                flag += "r"
            args.append(flag)
            nkeys += 1
        if uniq == "yes":
            args.append("-u")
        uargv = ["uniq", "-c"] if freq == "yes" else []
        pipeline = " ".join(args) + " " + fp
        if uargv:
            pipeline += " | " + " ".join(uargv)
        return {
            "task_id": tid,
            "status": "valid",
            "argv": args,
            "uniq_argv": uargv,
            "key_count": nkeys,
            "freq_mode": freq == "yes",
            "locale_safe": True,
            "pipeline": pipeline,
            "sort_ok": True,
        }
    def fn_render_sql_prg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["free_pg"], 0, 1000000)
        a1 = u.int_in(d["wal_pg"], 0, 1000000)
        a2 = u.int_in(d["max_pg"], 1, 1000000)
        a3 = u.int_in(d["tot_pg"], 1, 5000000)
        if None in (a0, a1, a2, a3):
            return u.inv(tid, "bad_input")
        sm = a0 + a1
        ub = u.div_he(sm * 10000, a2)
        ov = max(0, sm - a2)
        return {
            "task_id": tid,
            "status": "valid",
            "frag_pg": sm,
            "frag_bps": ub,
            "over_pg": ov,
            "db_ok": ov == 0,
        }

    def fn_render_ss_bnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["ss_output"]
        if type(raw) is not str or not raw or len(raw) > 20000:
            return u.inv(tid, "bad_input")
        for ch in raw:
            if ord(ch) < 32 and ch not in "\n\r\t":
                return u.inv(tid, "bad_input")
        sock_n = 0
        wild_n = 0
        loop_n = 0
        rows = []
        exposures = []
        if any(c in "\x85\u2028\u2029" for c in raw) or "\r" in raw.replace("\r\n", "\n"):
            return u.inv(tid, "bad_input")
        for ln in raw.replace("\r\n", "\n").split("\n"):
            s = ln.strip()
            if not s:
                continue
            if s.startswith(("Netid", "State", "COMMAND", "Proto", "Recv-Q")):
                continue
            toks = s.split()
            proto = ""
            local = ""
            proc = "?"
            pid = 0
            if ("users:((" in s) or (toks and toks[0].lower() in ("tcp", "udp", "tcp6", "udp6")):
                if len(toks) < 5:
                    return u.inv(tid, "bad_line")
                proto = toks[0].lower()
                if proto not in ("tcp", "udp", "tcp6", "udp6"):
                    return u.inv(tid, "bad_line")
                local = toks[4]
                m = re.search(r'users:\(\("([^"]+)",pid=([0-9]+)', s)
                if m:
                    proc = m.group(1)
                    pid = int(m.group(2))
                else:
                    m1 = re.search(r'pid=([0-9]+)', s)
                    if m1:
                        pid = int(m1.group(1))
                    m2 = re.search(r'\("([^"]+)"', s)
                    if m2:
                        proc = m2.group(1)
            else:
                if len(toks) < 9:
                    return u.inv(tid, "bad_line")
                if not u.digits(toks[1]):
                    return u.inv(tid, "bad_line")
                proc = toks[0]
                pid = int(toks[1])
                proto = toks[7].lower()
                if proto not in ("tcp", "udp", "tcp6", "udp6"):
                    return u.inv(tid, "bad_line")
                local = toks[8]
            if local.startswith("["):
                rb = local.find("]")
                if rb <= 1 or rb + 1 >= len(local) or local[rb + 1] != ":":
                    return u.inv(tid, "bad_addr")
                host = local[1:rb]
                pstr = local[rb + 2:]
            else:
                cpos = local.rfind(":")
                if cpos <= 0 or cpos == len(local) - 1:
                    return u.inv(tid, "bad_addr")
                host = local[:cpos]
                pstr = local[cpos + 1:]
            if not u.digits(pstr):
                return u.inv(tid, "bad_addr")
            port = int(pstr)
            if port < 1 or port > 65535:
                return u.inv(tid, "bad_addr")
            sock_n += 1
            is_wild = host in ("0.0.0.0", "::", "*", "[::]")
            is_loop = host in ("127.0.0.1", "::1", "localhost", "[::1]")
            if is_wild:
                wild_n += 1
            if is_loop:
                loop_n += 1
            row = proto + ":" + host + ":" + str(port) + ":" + str(pid) + ":" + proc
            rows.append(row)
            if is_wild:
                exposures.append(row)
        if sock_n == 0:
            return u.inv(tid, "no_sockets")
        return {
            "task_id": tid,
            "status": "valid",
            "sock_n": sock_n,
            "wild_n": wild_n,
            "loop_n": loop_n,
            "exposures": exposures,
            "rows": rows,
            "bind_ok": wild_n == 0,
        }
    RENDER_FNS = {
        "sec-shell-alias-shadow-audit": fn_render_shl_shd,
        "sec-socat-nc-relay-argv": fn_render_soc_rly,
        "sec-sort-uniq-freq-argv": fn_render_srt_unq,
        "sec-sqlite3-pragma-audit": fn_render_sql_prg,
        "sec-ss-lsof-port-bind-parse": fn_render_ss_bnd,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ssh_key": "sec-ssh-keygen-convert-argv",
        "str_sum": "sec-strace-summary-parse",
        "sys_fld": "sec-systemctl-failed-audit",
        "sys_blm": "sec-systemd-analyze-parse",
    }

    def fn_render_ssh_key(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        spec = u.str_id(d["key_spec"], 240)
        if spec is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in spec.split(";"):
            s = seg.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            k = s[:eq].strip().lower()
            v = s[eq + 1:].strip()
            if not v or k in mp:
                return u.inv(tid, "bad_spec")
            mp[k] = v
        if set(mp) - {"mode", "key", "hash", "namespace", "passphrase", "overwrite"}:
            return u.inv(tid, "bad_spec")
        if "mode" not in mp or "key" not in mp:
            return u.inv(tid, "bad_spec")
        mode = mp["mode"].lower()
        if mode not in ("audit", "sign", "verify"):
            return u.inv(tid, "bad_mode")
        key = mp["key"]
        if not key or len(key) > 100 or key[0] in "/-." or ".." in key:
            return u.inv(tid, "bad_key")
        for ch in key:
            if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "._/-"):
                return u.inv(tid, "bad_key")
        h = mp.get("hash", "sha256").lower()
        if h not in ("sha256", "sha512", "md5"):
            return u.inv(tid, "bad_hash")
        ph = mp.get("passphrase", "set").lower()
        if ph not in ("set", "empty"):
            return u.inv(tid, "bad_spec")
        ov = mp.get("overwrite", "deny").lower()
        if ov not in ("allow", "deny"):
            return u.inv(tid, "bad_spec")
        findings = []
        if ov == "allow":
            findings.append("overwrite_risk")
        if ph == "empty":
            findings.append("empty_passphrase")
        if mode == "audit":
            argv = ["ssh-keygen", "-l", "-E", h, "-f", key]
        else:
            ns = mp.get("namespace", "").lower()
            if not ns or len(ns) > 64:
                return u.inv(tid, "bad_namespace")
            for ch in ns:
                if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "._-"):
                    return u.inv(tid, "bad_namespace")
            if mode == "sign":
                argv = ["ssh-keygen", "-Y", "sign", "-n", ns, "-f", key]
            else:
                argv = ["ssh-keygen", "-Y", "verify", "-n", ns, "-f", key]
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "argv": argv,
            "mode": mode,
            "key_path": key,
            "findings": findings,
            "safe_ok": len(findings) == 0,
        }
    def fn_render_str_sum(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["trace_log"]
        if type(raw) is not str or not raw or len(raw) > 30000:
            return u.inv(tid, "bad_input")
        for ch in raw:
            if ord(ch) < 32 and ch not in "\n\r\t":
                return u.inv(tid, "bad_input")

        def pct_bps(tok):
            parts = tok.split(".")
            if len(parts) > 2 or not u.digits(parts[0]):
                return None
            frac = parts[1] if len(parts) > 1 else ""
            if frac and not u.digits(frac):
                return None
            if len(frac) > 4:
                return None
            f2 = (frac + "00")[:2]
            return int(parts[0]) * 100 + int(f2)

        calls_sum = 0
        err_sum = 0
        summary_n = 0
        top_name = ""
        top_pct = -1
        trace_err = 0
        err_by_sys = {}
        eno_paths = []
        perm_paths = []
        if any(c in "\x85\u2028\u2029" for c in raw) or "\r" in raw.replace("\r\n", "\n"):
            return u.inv(tid, "bad_input")
        for ln in raw.replace("\r\n", "\n").split("\n"):
            s = ln.strip()
            if not s or s.startswith("#") or s.startswith("%") or s.startswith("---"):
                continue
            toks = s.split()
            if not toks or toks[-1] == "total":
                continue
            is_sum = (
                len(toks) >= 5
                and "= -1 " not in s
                and bool(re.fullmatch(r"\A\d+(?:\.\d{1,4})?\Z", toks[0]))
                and toks[-1] != "syscall"
            )
            if is_sum:
                pb = pct_bps(toks[0])
                if pb is None:
                    return u.inv(tid, "bad_trace")
                if len(toks) >= 6:
                    err_tok = toks[4]
                    name = toks[5]
                else:
                    err_tok = "0"
                    name = toks[4]
                if err_tok == "-":
                    err_tok = "0"
                calls = u.csv_int(toks[3], 0, 10000000)
                errs = u.csv_int(err_tok, 0, 10000000)
                if calls is None or errs is None or not name or len(name) > 40:
                    return u.inv(tid, "bad_trace")
                for ch in name:
                    if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "_-"):
                        return u.inv(tid, "bad_trace")
                calls_sum += calls
                err_sum += errs
                summary_n += 1
                if pb > top_pct or (pb == top_pct and (top_name == "" or name < top_name)):
                    top_pct = pb
                    top_name = name
                continue
            if "= -1 " in s:
                m = re.search(r'=\s*-1\s+(E[A-Z0-9]+)\b', s)
                if not m:
                    return u.inv(tid, "bad_trace")
                errno = m.group(1)
                op = s.find("(")
                if op <= 0:
                    return u.inv(tid, "bad_trace")
                name = s[:op].strip()
                if not name or len(name) > 40:
                    return u.inv(tid, "bad_trace")
                for ch in name:
                    if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "_-"):
                        return u.inv(tid, "bad_trace")
                trace_err += 1
                err_by_sys[name] = err_by_sys.get(name, 0) + 1
                q1 = s.find('"')
                path = ""
                if q1 != -1:
                    q2 = s.find('"', q1 + 1)
                    if q2 > q1:
                        path = s[q1 + 1:q2]
                        if len(path) > 200:
                            return u.inv(tid, "bad_trace")
                if errno == "ENOENT" and path:
                    eno_paths.append(path)
                elif errno in ("EACCES", "EPERM") and path:
                    perm_paths.append(path)
                continue
            if " = " in s:
                continue
            return u.inv(tid, "bad_trace")
        if summary_n == 0 and trace_err == 0:
            return u.inv(tid, "bad_trace")
        err_n = err_sum if summary_n > 0 else trace_err
        eno_paths = sorted(set(eno_paths))
        perm_paths = sorted(set(perm_paths))
        top_err = ""
        if err_by_sys:
            best = sorted(err_by_sys.items(), key=lambda kv: (-kv[1], kv[0]))
            top_err = best[0][0]
        if top_name == "":
            top_name = top_err if top_err else "none"
            top_pct = 0
        return {
            "task_id": tid,
            "status": "valid",
            "calls_n": calls_sum,
            "err_n": err_n,
            "top_syscall": top_name,
            "top_pct_bps": top_pct if top_pct >= 0 else 0,
            "top_error_syscall": top_err,
            "enoent_n": len(eno_paths),
            "perm_n": len(perm_paths),
            "enoent_paths": eno_paths,
            "perm_paths": perm_paths,
            "trc_ok": err_n == 0 and len(eno_paths) == 0 and len(perm_paths) == 0,
        }
    def fn_render_sys_fld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["units_n"], 1, 5000)
        a1 = u.int_in(d["act_n"], 0, 5000)
        a2 = u.int_in(d["fail_n"], 0, 5000)
        a3 = u.int_in(d["deg_n"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "down_n": rm,
            "act_bps": bp,
            "sys_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_sys_blm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["blame_spec"], 220)
        sla = u.int_in(d["sla_ms"], 100, 600000)
        if raw is None or sla is None:
            return u.inv(tid, "bad_input")
        def _parse_dur(toks):
            tot = 0
            for tk in toks:
                if tk.endswith("min"):
                    m = u.csv_int(tk[:-3], 0, 60)
                    if m is None:
                        return None
                    tot += m * 60000
                elif tk.endswith("ms"):
                    ms = u.csv_int(tk[:-2], 0, 600000)
                    if ms is None:
                        return None
                    tot += ms
                elif tk.endswith("s"):
                    body = tk[:-1]
                    if "." in body:
                        a, b = body.split(".", 1)
                        if not u.digits(a) or not u.digits(b) or len(b) > 3:
                            return None
                        tot += int(a) * 1000 + int((b + "000")[:3])
                    else:
                        sv = u.csv_int(body, 0, 600)
                        if sv is None:
                            return None
                        tot += sv * 1000
                else:
                    return None
            return tot
        units = []
        for rec in raw.split("|"):
            ps = rec.strip().split()
            if len(ps) < 2:
                return u.inv(tid, "bad_blame")
            uname = ps[-1]
            if "." not in uname:
                return u.inv(tid, "bad_blame")
            ms = _parse_dur(ps[:-1])
            if ms is None:
                return u.inv(tid, "bad_duration")
            units.append((ms, uname))
        if not units:
            return u.inv(tid, "bad_blame")
        units.sort(key=lambda x: (-x[0], x[1]))
        slow = [nm for ms, nm in units if ms > sla]
        return {
            "task_id": tid,
            "status": "valid",
            "unit_count": len(units),
            "total_ms": sum(ms for ms, _ in units),
            "slowest_unit": units[0][1],
            "slowest_ms": units[0][0],
            "slow_units": slow,
            "boot_ok": len(slow) == 0,
        }

    RENDER_FNS = {
        "sec-ssh-keygen-convert-argv": fn_render_ssh_key,
        "sec-strace-summary-parse": fn_render_str_sum,
        "sec-systemctl-failed-audit": fn_render_sys_fld,
        "sec-systemd-analyze-parse": fn_render_sys_blm,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "tsk_yml": "sec-taskfile-yaml-gen",
        "tee_sub": "sec-tee-process-subst-pipe",
        "tf_mv": "sec-terraform-state-mv-plan",
        "tmx_fmt": "sec-tmux-status-format",
        "tr_cut": "sec-tr-cut-paste-pipeline",
    }

    def fn_render_tsk_yml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["tasks"], 240)
        if raw is None:
            return u.inv(tid, "bad_input")
        bad_meta = set(";|&$`()<>\n\r")
        order = []
        tmap = {}
        findings = set()
        for seg in raw.split("|"):
            parts = [p.strip() for p in seg.split(";")]
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            nm, desc, dep_s, cmd = parts
            if not nm or nm.startswith("-") or nm in tmap or not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in ":_-" for c in nm):
                return u.inv(tid, "bad_input")
            if not desc or not cmd or any(c in bad_meta for c in cmd) or ".." in cmd:
                return u.inv(tid, "bad_input")
            deps = [] if dep_s.lower() == "none" else [x.strip() for x in dep_s.split(",") if x.strip()]
            if dep_s.lower() != "none" and not deps:
                return u.inv(tid, "bad_input")
            for dp_i in deps:
                if not re.fullmatch(r"\A[A-Za-z0-9:_][A-Za-z0-9:_-]*\Z", dp_i):
                    return u.inv(tid, "bad_input")
            if any(ch in desc for ch in "{}[]") or ": " in desc or any(ch in cmd for ch in "{}[]") or ": " in cmd:
                return u.inv(tid, "bad_input")
            if desc in ("none", "-"):
                findings.add("missing_desc")
            order.append(nm)
            tmap[nm] = (desc, deps, cmd)
        for nm in order:
            for dp in tmap[nm][1]:
                if dp not in tmap:
                    findings.add("missing_dep")
        # Cycle detection via Kahn in-degree over valid edges
        indeg = {nm: 0 for nm in order}
        adj = {nm: [] for nm in order}
        for nm in order:
            for dp in tmap[nm][1]:
                if dp in tmap:
                    adj[dp].append(nm)
                    indeg[nm] += 1
        q = [nm for nm in order if indeg[nm] == 0]
        vis = 0
        while q:
            cur = q.pop(0)
            vis += 1
            for nxt in adj[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    q.append(nxt)
        if vis != len(order):
            findings.add("dep_cycle")
        lines = ['version: "3"', "tasks:"]
        for nm in order:
            desc, deps, cmd = tmap[nm]
            lines.append(f"  {nm}:")
            lines.append(f"    desc: {desc}")
            if deps:
                lines.append("    deps: [" + ", ".join(deps) + "]")
            lines.append("    cmds:")
            lines.append(f"      - {cmd}")
        return {
            "task_id": tid,
            "status": "valid",
            "task_count": len(order),
            "yaml_lines": lines,
            "findings": sorted(findings),
            "tsk_ok": len(findings) == 0,
        }

    def fn_render_tee_sub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["stream_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        src = None
        sinks = []
        final = None
        bad_toks = (";", "&", "||", "`", "$", "<", "(", ")", "\\", "#", "'", '"')
        if "||" in raw:
            return u.inv(tid, "unsafe_cmd")
        for rec in raw.split("|"):
            if "=" not in rec:
                return u.inv(tid, "bad_spec")
            k, v = rec.split("=", 1)
            k, v = k.strip().lower(), v.strip()
            if not v:
                return u.inv(tid, "bad_spec")
            if any(bt in v for bt in bad_toks):
                return u.inv(tid, "unsafe_cmd")
            if k == "src":
                if src is not None:
                    return u.inv(tid, "bad_spec")
                src = v
            elif k == "sink":
                sinks.append(v)
            elif k == "final":
                if final is not None:
                    return u.inv(tid, "bad_spec")
                final = v
            else:
                return u.inv(tid, "bad_spec")
        if not src or not sinks:
            return u.inv(tid, "bad_spec")
        subs = " ".join(f">({s})" for s in sinks)
        tail = f" | {final}" if final else " >/dev/null"
        pipe = f"set -o pipefail; {src} | tee {subs}{tail}"
        return {
            "task_id": tid,
            "status": "valid",
            "sink_count": len(sinks),
            "has_final": final is not None,
            "has_pipefail": True,
            "pipeline": pipe,
        }

    def fn_render_tf_mv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["moves_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        def _ok_addr(a):
            if not a or " " in a or "'" in a or '"' in a or "." not in a:
                return False
            return all(c.isalnum() or c in "._-[]" for c in a)
        moves = []
        srcs = set()
        dsts = set()
        for rec in raw.split("|"):
            if "->" not in rec:
                return u.inv(tid, "bad_addr")
            a, b = [x.strip() for x in rec.split("->", 1)]
            if not _ok_addr(a) or not _ok_addr(b):
                return u.inv(tid, "bad_addr")
            if a == b:
                return u.inv(tid, "self_move")
            if a in srcs:
                return u.inv(tid, "dup_src")
            if b in dsts:
                return u.inv(tid, "dup_dest")
            srcs.add(a)
            dsts.add(b)
            moves.append((a, b))
        if not moves:
            return u.inv(tid, "bad_addr")
        src_to_idx = {a: i for i, (a, _) in enumerate(moves)}
        adj = {i: [] for i in range(len(moves))}
        indeg = [0] * len(moves)
        for i, (a, b) in enumerate(moves):
            if b in src_to_idx:
                j = src_to_idx[b]
                adj[j].append(i)
                indeg[i] += 1
        ready = [i for i in range(len(moves)) if indeg[i] == 0]
        order = []
        while ready:
            ready.sort()
            cur = ready.pop(0)
            order.append(cur)
            for nxt in adj[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    ready.append(nxt)
        if len(order) != len(moves):
            return u.inv(tid, "cycle_detected")
        cmds = [f"terraform state mv '{moves[i][0]}' '{moves[i][1]}'" for i in order]
        return {
            "task_id": tid,
            "status": "valid",
            "move_count": len(cmds),
            "reordered": order != list(range(len(moves))),
            "commands": cmds,
            "plan_ok": True,
        }

    def fn_render_tmx_fmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["status_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_spec")
            k, v = s.split("=", 1)
            kl, vs = k.strip().lower(), v.strip()
            if not kl or not vs or kl in kv or kl not in {"side", "max_len", "bg", "fg", "tokens"}:
                return u.inv(tid, "bad_spec")
            kv[kl] = vs
        side = kv.get("side", "").lower()
        if side not in ("left", "right"):
            return u.inv(tid, "bad_spec")
        mlen = u.csv_int(kv.get("max_len", ""), 10, 200)
        if mlen is None:
            return u.inv(tid, "bad_spec")
        hexch = set("0123456789abcdefABCDEF")
        bg = kv.get("bg", "")
        fg = kv.get("fg", "")
        if len(bg) != 7 or bg[0] != "#" or not all(c in hexch for c in bg[1:]) or len(fg) != 7 or fg[0] != "#" or not all(c in hexch for c in fg[1:]):
            return u.inv(tid, "bad_hex")
        tok_map = {
            "session": "#S",
            "window": "#W",
            "pane": "#P",
            "host": "#H",
            "title": "#T",
            "time": "%H:%M",
            "date": "%Y-%m-%d",
        }
        raw_t = [x.strip().lower() for x in kv.get("tokens", "").split(",") if x.strip()]
        if not raw_t:
            return u.inv(tid, "bad_spec")
        fmt_toks = []
        for tk in raw_t:
            if tk not in tok_map:
                return u.inv(tid, "bad_token")
            fmt_toks.append(tok_map[tk])
        bg_l, fg_l = bg.lower(), fg.lower()
        lines = [
            f"set -g status-{side}-length {mlen}",
            f"set -g status-{side} '#[bg={bg_l},fg={fg_l}] {' '.join(fmt_toks)}'",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "side": side,
            "max_len": mlen,
            "token_count": len(fmt_toks),
            "conf_lines": lines,
            "fmt_ok": True,
        }

    def fn_render_tr_cut(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.str_id(d["op"], 16)
        dlm = u.str_id(d["delim"], 12)
        cols_s = u.str_id(d["cols"], 40)
        inf = u.str_id(d["in_file"], 80)
        if None in (op, dlm, cols_s, inf) or op not in ("cut", "tr_lower", "paste_join"):
            return u.inv(tid, "bad_input")
        dmap = {"comma": ",", "colon": ":", "tab": "\t"}
        if dlm not in dmap:
            return u.inv(tid, "bad_input")
        if inf.startswith("/") or inf.startswith("-") or ".." in inf or not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-" for c in inf):
            return u.inv(tid, "bad_input")
        nums = []
        for seg in cols_s.split(","):
            v = u.csv_int(seg.strip(), 1, 50)
            if v is None or v in nums:
                return u.inv(tid, "bad_input")
            nums.append(v)
        if not nums:
            return u.inv(tid, "bad_input")
        nums.sort()
        ds = dmap[dlm]
        if op == "cut":
            argv = ["cut", "-d", ds, "-f", ",".join(str(x) for x in nums), "--", inf]
        elif op == "tr_lower":
            argv = ["tr", "[:upper:]", "[:lower:]"]
        else:
            argv = ["paste", "-s", "-d", ds, "--", inf]
        return {
            "task_id": tid,
            "status": "valid",
            "op": op,
            "col_count": len(nums),
            "argv": argv,
            "posix_safe": True,
        }

    RENDER_FNS = {
        "sec-taskfile-yaml-gen": fn_render_tsk_yml,
        "sec-tee-process-subst-pipe": fn_render_tee_sub,
        "sec-terraform-state-mv-plan": fn_render_tf_mv,
        "sec-tmux-status-format": fn_render_tmx_fmt,
        "sec-tr-cut-paste-pipeline": fn_render_tr_cut,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "trp_cln": "sec-trap-cleanup-bash-head",
        "tsh_tsv": "sec-tshark-fields-tsv-argv",
        "wtc_int": "sec-watch-interval-safe-argv",
        "wg_dmp": "sec-wg-show-dump-parse",
        "rdp_exp": "sec-whois-rdap-expiry-parse",
    }

    def fn_render_trp_cln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.str_id(d["script_name"], 60)
        px = u.str_id(d["tmp_prefix"], 32)
        sg = u.str_id(d["signals"], 40)
        if None in (sn, px, sg):
            return u.inv(tid, "bad_input")
        if sn.startswith("-") or sn.startswith(".") or ".." in sn or "/" in sn or not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._-" for c in sn):
            return u.inv(tid, "bad_input")
        if px.startswith("-") or not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-" for c in px):
            return u.inv(tid, "bad_input")
        valid_sigs = {"EXIT", "INT", "TERM", "HUP"}
        sigs = []
        for tok in sg.split(","):
            s = tok.strip().upper()
            if s not in valid_sigs or s in sigs:
                return u.inv(tid, "bad_input")
            sigs.append(s)
        if not sigs:
            return u.inv(tid, "bad_input")
        findings = []
        if "EXIT" not in sigs:
            findings.append("missing_exit_trap")
        lines = [
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            "umask 077",
            f'WORK_DIR="$(mktemp -d "${{TMPDIR:-/tmp}}/{px}.XXXXXX")"',
            'cleanup() { rm -rf -- "${WORK_DIR}"; }',
            "trap cleanup " + " ".join(sigs),
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "script_name": sn,
            "signal_count": len(sigs),
            "lines": lines,
            "findings": findings,
            "trp_ok": len(findings) == 0,
        }

    def fn_render_tsh_tsv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["triage_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_spec")
            k, v = s.split("=", 1)
            kl, vs = k.strip().lower(), v.strip()
            if not kl or not vs or kl in kv or kl not in {"pcap", "filter", "fields", "limit"}:
                return u.inv(tid, "bad_spec")
            kv[kl] = vs
        pcap = kv.get("pcap", "")
        flt = kv.get("filter", "")
        fls_s = kv.get("fields", "")
        lim = u.csv_int(kv.get("limit", "1000"), 1, 100000)
        if not pcap or not flt or not fls_s or lim is None:
            return u.inv(tid, "bad_spec")
        if ".." in pcap or not (pcap.endswith(".pcap") or pcap.endswith(".pcapng")) or any(c in pcap for c in ";|$` "):
            return u.inv(tid, "unsafe_arg")
        if any(c in flt for c in ";|`$"):
            return u.inv(tid, "unsafe_arg")
        fields = [x.strip() for x in fls_s.split(",") if x.strip()]
        if not fields:
            return u.inv(tid, "bad_spec")
        for f in fields:
            if "." not in f or not all(c.isalnum() or c in "._-" for c in f):
                return u.inv(tid, "bad_field")
        argv = ["tshark", "-n", "-r", pcap, "-Y", flt, "-T", "fields", "-E", "header=y", "-E", "separator=/t", "-c", str(lim)]
        for f in fields:
            argv.extend(["-e", f])
        return {
            "task_id": tid,
            "status": "valid",
            "argv": argv,
            "field_count": len(fields),
            "packet_limit": lim,
            "read_only": True,
        }

    def fn_render_wtc_int(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        spec = u.str_id(d["watch_spec"], 240)
        if spec is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in spec.split(";"):
            s = seg.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            k = s[:eq].strip().lower()
            v = s[eq + 1:].strip()
            if not v or k in mp:
                return u.inv(tid, "bad_spec")
            mp[k] = v
        if set(mp) - {"cmd", "interval", "diff"}:
            return u.inv(tid, "bad_spec")
        if "cmd" not in mp or "interval" not in mp:
            return u.inv(tid, "bad_spec")
        interval = u.csv_int(mp["interval"], 1, 3600)
        if interval is None:
            return u.inv(tid, "bad_interval")
        diff = mp.get("diff", "yes").lower()
        if diff != "yes":
            return u.inv(tid, "bad_diff")
        cmd = mp["cmd"]
        if not cmd or len(cmd) > 120:
            return u.inv(tid, "bad_spec")
        for ch in cmd:
            if ch in ";|&$`()<>\"'\\\n\r\t":
                return u.inv(tid, "unsafe_probe")
        toks = cmd.split()
        if not toks:
            return u.inv(tid, "bad_spec")
        probe = toks[0]
        probes = {"df", "free", "uptime", "ps", "ss", "vmstat", "iostat", "mpstat",
                   "journalctl", "ls", "cat", "head", "tail", "grep", "wc", "du",
                   "find", "uname", "netstat", "lsof", "top", "id", "who", "date",
                   "hostname", "ip"}
        if probe not in probes:
            return u.inv(tid, "unsafe_probe")
        args_low = [t.lower() for t in toks[1:]]
        if probe == "find" and any(a in {"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fls", "-fprint", "-fprintf", "-fprint0"} for a in args_low):
            return u.inv(tid, "unsafe_probe")
        if probe == "journalctl" and any(a.startswith("-") and a not in {"-f", "-u", "-n", "-p", "-b", "-e", "-x", "-r", "--no-pager", "--follow", "--reverse", "--utc", "--boot", "--since", "--until", "--unit", "--lines", "--priority"} and not a.startswith(("--since=", "--until=", "--unit=", "--lines=", "--priority=")) for a in args_low):
            return u.inv(tid, "unsafe_probe")
        if probe == "date" and any(a.startswith("-") and a not in {"-u", "-r", "-I", "--utc", "--iso-8601", "--rfc-3339"} and not a.startswith(("--iso-8601=", "--rfc-3339=")) for a in args_low):
            return u.inv(tid, "unsafe_probe")
        if probe == "ss" and any(a.startswith("-") and not re.fullmatch(r"\A-[tulnpaweroxs0-9]+\Z", a) and a not in {"--tcp", "--udp", "--listening", "--numeric", "--processes", "--all", "--wide", "--extended", "--summary", "--ipv4", "--ipv6"} for a in args_low):
            return u.inv(tid, "unsafe_probe")
        if probe == "ip":
            if not args_low or args_low[0] not in {"addr", "address", "a", "link", "l", "route", "r", "neigh", "n", "rule"}:
                return u.inv(tid, "unsafe_probe")
            if len(args_low) >= 2 and args_low[1] not in {"show", "list", "lst", "get"}:
                return u.inv(tid, "unsafe_probe")
        if probe == "hostname" and any(a not in {"-s", "-f", "-i", "-d", "--short", "--fqdn", "--domain"} for a in args_low):
            return u.inv(tid, "unsafe_probe")
        argv = ["watch", "-n", str(interval), "-d", "--", cmd]
        command = "watch -n " + str(interval) + " -d '" + cmd + "'"
        return {
            "task_id": tid,
            "status": "valid",
            "argv": argv,
            "command": command,
            "interval_s": interval,
            "probe": probe,
            "safe_ok": True,
        }
    def fn_render_wg_dmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["wg_dump"]
        if type(raw) is not str or not raw or len(raw) > 20000:
            return u.inv(tid, "bad_input")
        for ch in raw:
            if ord(ch) < 32 and ch not in "\n\r\t":
                return u.inv(tid, "bad_input")
        now = u.int_in(d["now_epoch"], 1, 2000000000)
        if now is None:
            return u.inv(tid, "bad_input")
        peers = 0
        fresh = 0
        stale = 0
        zero = 0
        rx_total = 0
        tx_total = 0
        rows = []
        if any(c in "\x85\u2028\u2029" for c in raw) or "\r" in raw.replace("\r\n", "\n"):
            return u.inv(tid, "bad_input")
        for ln in raw.replace("\r\n", "\n").split("\n"):
            if not ln.strip():
                continue
            cols = ln.split("\t")
            if len(cols) == 5:
                iface = cols[0].strip()
                if not iface or len(iface) > 32:
                    return u.inv(tid, "bad_dump")
                for ch in iface:
                    if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "_-."):
                        return u.inv(tid, "bad_dump")
                continue
            if len(cols) != 9:
                return u.inv(tid, "bad_dump")
            iface = cols[0].strip()
            pub = cols[1].strip()
            hs_s = cols[5].strip()
            rx_s = cols[6].strip()
            tx_s = cols[7].strip()
            ka_s = cols[8].strip()
            if not iface or len(iface) > 32:
                return u.inv(tid, "bad_dump")
            for ch in iface:
                if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "_-."):
                    return u.inv(tid, "bad_dump")
            if not pub or len(pub) < 40 or len(pub) > 50:
                return u.inv(tid, "bad_dump")
            for ch in pub:
                if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "+/="):
                    return u.inv(tid, "bad_dump")
            hs = u.csv_int(hs_s, 0, 2000000000)
            rx = u.csv_int(rx_s, 0, 1000000000000000)
            tx = u.csv_int(tx_s, 0, 1000000000000000)
            ka = u.csv_int(ka_s, 0, 65535)
            if hs is None or rx is None or tx is None or ka is None:
                return u.inv(tid, "bad_dump")
            peers += 1
            if hs == 0:
                zero += 1
                age = -1
                is_stale = False
            else:
                age = now - hs
                if age < 0:
                    age = 0
                is_stale = age > 180
                if is_stale:
                    stale += 1
                else:
                    fresh += 1
            rx_total += rx
            tx_total += tx
            rx_m = rx // 1048576
            tx_m = tx // 1048576
            rows.append(iface + " " + pub[:16] + " age=" + str(age) + " rx=" + str(rx_m) + " tx=" + str(tx_m) + " stale=" + ("true" if is_stale else "false"))
        if peers == 0:
            return u.inv(tid, "bad_dump")
        return {
            "task_id": tid,
            "status": "valid",
            "peers_n": peers,
            "fresh_n": fresh,
            "stale_n": stale,
            "zero_n": zero,
            "rx_mib": rx_total // 1048576,
            "tx_mib": tx_total // 1048576,
            "rows": rows,
            "wg_ok": stale == 0 and zero == 0,
        }
    def fn_render_rdp_exp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(ALLOWED_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = d["rdap_json"]
        if type(raw) is not str or not raw or len(raw) > 8000:
            return u.inv(tid, "bad_input")
        for ch in raw:
            if ord(ch) < 32 and ch not in "\n\r\t":
                return u.inv(tid, "bad_input")
        now_s = u.str_id(d["now_date"], 10)
        now = u.parse_date(now_s) if now_s is not None else None
        if now is None:
            return u.inv(tid, "bad_date")
        warn = 30
        if d.get("warn_days") is not None:
            wv = u.int_in(d["warn_days"], 0, 365)
            if wv is None:
                return u.inv(tid, "bad_input")
            warn = wv
        try:
            obj = u.loads(raw)
        except Exception:
            return u.inv(tid, "bad_rdap")
        if type(obj) is not dict:
            return u.inv(tid, "bad_rdap")
        dom = obj.get("ldhName")
        if type(dom) is not str or not dom or len(dom) > 253:
            return u.inv(tid, "bad_rdap")
        for ch in dom:
            if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in ".-"):
                return u.inv(tid, "bad_rdap")
        registrar = ""
        ents = obj.get("entities")
        if type(ents) is not list:
            return u.inv(tid, "bad_rdap")
        for ent in ents:
            if type(ent) is not dict:
                continue
            roles = ent.get("roles")
            if type(roles) is list and "registrar" in roles:
                va = ent.get("vcardArray")
                if type(va) is list and len(va) >= 2 and type(va[1]) is list:
                    for item in va[1]:
                        if type(item) is list and len(item) >= 4 and item[0] == "fn" and type(item[3]) is str and item[3].strip():
                            registrar = item[3].strip()
                            break
            if registrar:
                break
        if not registrar:
            return u.inv(tid, "bad_registrar")
        sdn = obj.get("secureDNS")
        if sdn is None:
            dnssec = False
        elif type(sdn) is dict and type(sdn.get("delegationSigned")) is bool:
            dnssec = sdn["delegationSigned"]
        else:
            return u.inv(tid, "bad_rdap")
        ns = []
        nsl = obj.get("nameservers")
        if nsl is None:
            nsl = []
        if type(nsl) is not list:
            return u.inv(tid, "bad_rdap")
        for n in nsl:
            if type(n) is not dict or type(n.get("ldhName")) is not str or not n["ldhName"]:
                return u.inv(tid, "bad_rdap")
            v = n["ldhName"].lower()
            if len(v) > 253:
                return u.inv(tid, "bad_rdap")
            for ch in v:
                if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in ".-"):
                    return u.inv(tid, "bad_rdap")
            ns.append(v)
        ns = sorted(set(ns))
        st = obj.get("status")
        if st is None:
            st = []
        if type(st) is not list:
            return u.inv(tid, "bad_rdap")
        statuses = []
        for x in st:
            if type(x) is not str or not x or len(x) > 80:
                return u.inv(tid, "bad_rdap")
            statuses.append(x.lower())
        statuses = sorted(set(statuses))
        evs = obj.get("events")
        if type(evs) is not list:
            return u.inv(tid, "bad_rdap")
        exp = None
        for ev in evs:
            if type(ev) is not dict:
                continue
            if ev.get("eventAction") == "expiration":
                ds = ev.get("eventDate")
                if type(ds) is not str or len(ds) < 10:
                    return u.inv(tid, "bad_rdap")
                dt = u.parse_date(ds[:10])
                if dt is None:
                    return u.inv(tid, "bad_rdap")
                exp = dt
        if exp is None:
            return u.inv(tid, "bad_rdap")
        days = (exp - now).days
        expired = days < 0
        return {
            "task_id": tid,
            "status": "valid",
            "domain": dom.upper(),
            "registrar": registrar,
            "dnssec": dnssec,
            "nameservers": ns,
            "statuses": statuses,
            "days_left": days,
            "expired": expired,
            "dom_ok": (not expired) and days >= warn,
        }
    RENDER_FNS = {
        "sec-trap-cleanup-bash-head": fn_render_trp_cln,
        "sec-tshark-fields-tsv-argv": fn_render_tsh_tsv,
        "sec-watch-interval-safe-argv": fn_render_wtc_int,
        "sec-wg-show-dump-parse": fn_render_wg_dmp,
        "sec-whois-rdap-expiry-parse": fn_render_rdp_exp,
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
