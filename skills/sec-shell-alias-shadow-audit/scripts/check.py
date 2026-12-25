#!/usr/bin/env python3
"""Clean-room independent verifier for sec-shell-alias-shadow-audit."""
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

    def fn_check_shl_shd(tid, d, u):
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
        v0 = u.int_in(d["bins_n"], 1, 5000)
        v1 = u.int_in(d["clean_n"], 0, 5000)
        v2 = u.int_in(d["shdw_n"], 0, 5000)
        v3 = u.int_in(d["fn_n"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["ovrd_n"] = df
        out["clean_bps"] = pc
        out["shl_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_soc_rly(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        lh = u.str_id(d["listen_host"], 20)
        lp = u.int_in(d["listen_port"], 1024, 65535)
        th = u.str_id(d["target_host"], 80)
        tp = u.int_in(d["target_port"], 1, 65535)
        mc = u.int_in(d["max_children"], 1, 256)
        tl = u.str_id(d["tls"], 8)
        if any(x is None for x in (lh, lp, th, tp, mc, tl)):
            return u.inv(tid, "bad_input")
        if lh not in ("127.0.0.1", "::1", "0.0.0.0") or tl not in ("on", "off"):
            return u.inv(tid, "bad_input")
        if th[0] in "-." or th[-1] == "." or ".." in th:
            return u.inv(tid, "bad_input")
        for ch in th:
            if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in ".-"):
                return u.inv(tid, "bad_input")
        src_a = "TCP-LISTEN:" + str(lp) + ",bind=" + lh + ",reuseaddr,fork,backlog=" + str(mc)
        dst_a = ("OPENSSL:" + th + ":" + str(tp) + ",verify=1") if tl == "on" else ("TCP:" + th + ":" + str(tp))
        cmd = ["socat", "-T30", src_a, dst_a]
        errs = []
        if lh == "0.0.0.0":
            errs.append("wildcard_bind")
        if tl == "off" and th not in ("127.0.0.1", "localhost"):
            errs.append("cleartext_remote")
        if mc > 64:
            errs.append("high_concurrency")
        errs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "argv": cmd,
            "findings": errs,
            "rly_ok": not errs,
        }

    def fn_check_srt_unq(tid, d, u):
        def _kv_parse(text, allowed):
            parsed = {}
            for chunk in text.split(";"):
                entry = chunk.strip()
                if not entry:
                    continue
                if "=" not in entry:
                    return None
                left, right = entry.split("=", 1)
                name, val = left.strip().lower(), right.strip()
                if not name or not val or name in parsed or name not in allowed:
                    return None
                parsed[name] = val
            return parsed

        def _safe_rel(path_str):
            if not (1 <= len(path_str) <= 80) or path_str[0] in "/-." or ".." in path_str:
                return False
            return bool(re.fullmatch(r"\A[A-Za-z0-9._/-]+\Z", path_str))

        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = REQ_FIELDS[tid]
        absent = [field for field in required if d.get(field) is None]
        if absent:
            return u.need(tid, absent)
        if any(field not in required for field in d):
            return u.inv(tid, "bad_input")
        raw_spec = u.str_id(d["sort_spec"], 240)
        if raw_spec is None:
            return u.inv(tid, "bad_input")
        opts = _kv_parse(raw_spec, {"keys", "unique", "freq", "delim", "in_file"})
        if opts is None or "keys" not in opts or "in_file" not in opts:
            return u.inv(tid, "bad_spec")
        separators = {"comma": ",", "colon": ":", "tab": "\t", "space": " "}
        delim_name = opts.get("delim", "comma").lower()
        if delim_name not in separators:
            return u.inv(tid, "bad_delim")
        want_unique = opts.get("unique", "no").lower()
        want_freq = opts.get("freq", "yes").lower()
        if want_unique not in ("yes", "no") or want_freq not in ("yes", "no"):
            return u.inv(tid, "bad_spec")
        target = opts["in_file"]
        if not _safe_rel(target):
            return u.inv(tid, "unsafe_file")
        key_specs = [part.strip().lower() for part in opts["keys"].split(",") if part.strip()]
        if not (1 <= len(key_specs) <= 8):
            return u.inv(tid, "bad_key")
        suffix_map = {"n": "n", "v": "V", "r": "r", "": ""}
        cmd = ["LC_ALL=C", "sort", "-t", separators[delim_name]]
        for item in key_specs:
            mod = item[-1] if item and item[-1] in ("n", "v", "r") else ""
            digits_part = item[:-1] if mod else item
            if not u.digits(digits_part) or len(digits_part) > 3:
                return u.inv(tid, "bad_key")
            col_idx = int(digits_part)
            if not (1 <= col_idx <= 99):
                return u.inv(tid, "bad_key")
            cmd.append(f"-k{col_idx},{col_idx}{suffix_map[mod]}")
        if want_unique == "yes":
            cmd.append("-u")
        tail_cmd = ["uniq", "-c"] if want_freq == "yes" else []
        pipe_text = f"{' '.join(cmd)} {target}" + (f" | {' '.join(tail_cmd)}" if tail_cmd else "")
        return {
            "task_id": tid,
            "status": "valid",
            "argv": cmd,
            "uniq_argv": tail_cmd,
            "key_count": len(key_specs),
            "freq_mode": want_freq == "yes",
            "locale_safe": True,
            "pipeline": pipe_text,
            "sort_ok": True,
        }
    def fn_check_sql_prg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["free_pg"], 0, 1000000)
        v1 = u.int_in(d["wal_pg"], 0, 1000000)
        v2 = u.int_in(d["max_pg"], 1, 1000000)
        v3 = u.int_in(d["tot_pg"], 1, 5000000)
        if any(x is None for x in (v0, v1, v2, v3)):
            return u.inv(tid, "bad_input")
        tt = v1 + v0
        rt = rhe(tt * 10000, v2)
        ex = tt - v2 if tt > v2 else 0
        res = {"task_id": tid, "status": "valid"}
        res["frag_pg"] = tt
        res["frag_bps"] = rt
        res["over_pg"] = ex
        res["db_ok"] = v2 >= tt
        return res

    def fn_check_ss_bnd(tid, d, u):
        def _split_host_port(addr_tok):
            if addr_tok.startswith("["):
                close_idx = addr_tok.find("]")
                if close_idx <= 1 or close_idx + 1 >= len(addr_tok) or addr_tok[close_idx + 1] != ":":
                    return None
                return addr_tok[1:close_idx], addr_tok[close_idx + 2:]
            sep_idx = addr_tok.rfind(":")
            if sep_idx <= 0 or sep_idx == len(addr_tok) - 1:
                return None
            return addr_tok[:sep_idx], addr_tok[sep_idx + 1:]

        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = REQ_FIELDS[tid]
        absent = [field for field in required if d.get(field) is None]
        if absent:
            return u.need(tid, absent)
        if any(field not in required for field in d):
            return u.inv(tid, "bad_input")
        text = d["ss_output"]
        if type(text) is not str or not (1 <= len(text) <= 20000):
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 and c not in "\n\r\t" for c in text):
            return u.inv(tid, "bad_input")
        protos = {"tcp", "udp", "tcp6", "udp6"}
        wild_hosts = {"0.0.0.0", "::", "*", "[::]"}
        loop_hosts = {"127.0.0.1", "::1", "localhost", "[::1]"}
        entries, exposed = [], []
        wild_count = 0
        loop_count = 0
        if any(c in "\x85\u2028\u2029" for c in text) or "\r" in text.replace("\r\n", "\n"):
            return u.inv(tid, "bad_input")
        for raw_line in text.replace("\r\n", "\n").split("\n"):
            line = raw_line.strip()
            if not line or line.startswith(("Netid", "State", "COMMAND", "Proto", "Recv-Q")):
                continue
            cols = line.split()
            owner, pid_num = "?", 0
            if "users:((" in line or (cols and cols[0].lower() in protos):
                if len(cols) < 5 or cols[0].lower() not in protos:
                    return u.inv(tid, "bad_line")
                net_proto, local_ep = cols[0].lower(), cols[4]
                full_m = re.search(r'users:\(\("([^"]+)",pid=([0-9]+)', line)
                if full_m:
                    owner, pid_num = full_m.group(1), int(full_m.group(2))
                else:
                    pm = re.search(r'pid=([0-9]+)', line)
                    om = re.search(r'\("([^"]+)"', line)
                    pid_num = int(pm.group(1)) if pm else 0
                    owner = om.group(1) if om else "?"
            else:
                if len(cols) < 9 or not u.digits(cols[1]) or cols[7].lower() not in protos:
                    return u.inv(tid, "bad_line")
                owner, pid_num, net_proto, local_ep = cols[0], int(cols[1]), cols[7].lower(), cols[8]
            hp = _split_host_port(local_ep)
            if hp is None:
                return u.inv(tid, "bad_addr")
            bind_host, port_text = hp
            if not u.digits(port_text) or not (1 <= int(port_text) <= 65535):
                return u.inv(tid, "bad_addr")
            record = f"{net_proto}:{bind_host}:{int(port_text)}:{pid_num}:{owner}"
            entries.append(record)
            if bind_host in wild_hosts:
                wild_count += 1
                exposed.append(record)
            if bind_host in loop_hosts:
                loop_count += 1
        if not entries:
            return u.inv(tid, "no_sockets")
        return {
            "task_id": tid,
            "status": "valid",
            "sock_n": len(entries),
            "wild_n": wild_count,
            "loop_n": loop_count,
            "exposures": exposed,
            "rows": entries,
            "bind_ok": wild_count == 0,
        }
    CHECK_FNS = {
        "sec-shell-alias-shadow-audit": fn_check_shl_shd,
        "sec-socat-nc-relay-argv": fn_check_soc_rly,
        "sec-sort-uniq-freq-argv": fn_check_srt_unq,
        "sec-sqlite3-pragma-audit": fn_check_sql_prg,
        "sec-ss-lsof-port-bind-parse": fn_check_ss_bnd,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ssh_key": "sec-ssh-keygen-convert-argv",
        "str_sum": "sec-strace-summary-parse",
        "sys_fld": "sec-systemctl-failed-audit",
        "sys_blm": "sec-systemd-analyze-parse",
    }

    def fn_check_ssh_key(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = REQ_FIELDS[tid]
        absent = [field for field in required if d.get(field) is None]
        if absent:
            return u.need(tid, absent)
        if any(field not in required for field in d):
            return u.inv(tid, "bad_input")
        raw_spec = u.str_id(d["key_spec"], 240)
        if raw_spec is None:
            return u.inv(tid, "bad_input")
        allowed_keys = {"mode", "key", "hash", "namespace", "passphrase", "overwrite"}
        cfg = {}
        for piece in raw_spec.split(";"):
            item = piece.strip()
            if not item:
                continue
            if "=" not in item:
                return u.inv(tid, "bad_spec")
            lk, rv = item.split("=", 1)
            lk, rv = lk.strip().lower(), rv.strip()
            if not lk or not rv or lk in cfg or lk not in allowed_keys:
                return u.inv(tid, "bad_spec")
            cfg[lk] = rv
        if "mode" not in cfg or "key" not in cfg:
            return u.inv(tid, "bad_spec")
        op_mode = cfg["mode"].lower()
        if op_mode not in ("audit", "sign", "verify"):
            return u.inv(tid, "bad_mode")
        key_file = cfg["key"]
        if not (1 <= len(key_file) <= 100) or key_file[0] in "/-." or ".." in key_file:
            return u.inv(tid, "bad_key")
        if not re.fullmatch(r"\A[A-Za-z0-9._/-]+\Z", key_file):
            return u.inv(tid, "bad_key")
        digest_alg = cfg.get("hash", "sha256").lower()
        if digest_alg not in ("sha256", "sha512", "md5"):
            return u.inv(tid, "bad_hash")
        pw_state = cfg.get("passphrase", "set").lower()
        ow_state = cfg.get("overwrite", "deny").lower()
        if pw_state not in ("set", "empty") or ow_state not in ("allow", "deny"):
            return u.inv(tid, "bad_spec")
        risks = sorted(
            flag
            for cond, flag in ((pw_state == "empty", "empty_passphrase"), (ow_state == "allow", "overwrite_risk"))
            if cond
        )
        if op_mode == "audit":
            cmd = ["ssh-keygen", "-l", "-E", digest_alg, "-f", key_file]
        else:
            ns_val = cfg.get("namespace", "").lower()
            if not (1 <= len(ns_val) <= 64) or not re.fullmatch(r"\A[a-z0-9._-]+\Z", ns_val):
                return u.inv(tid, "bad_namespace")
            cmd = ["ssh-keygen", "-Y", op_mode, "-n", ns_val, "-f", key_file]
        return {
            "task_id": tid,
            "status": "valid",
            "argv": cmd,
            "mode": op_mode,
            "key_path": key_file,
            "findings": risks,
            "safe_ok": not risks,
        }
    def fn_check_str_sum(tid, d, u):
        def _ident_ok(val):
            return 1 <= len(val) <= 40 and bool(re.fullmatch(r"\A[A-Za-z0-9_-]+\Z", val))

        def _parse_bps(raw_pct):
            segs = raw_pct.split(".")
            if len(segs) > 2 or not u.digits(segs[0]):
                return None
            rem = segs[1] if len(segs) == 2 else ""
            if len(rem) > 4 or (rem and not u.digits(rem)):
                return None
            return int(segs[0]) * 100 + int((rem + "00")[:2])

        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = REQ_FIELDS[tid]
        absent = [f for f in required if d.get(f) is None]
        if absent:
            return u.need(tid, absent)
        if any(f not in required for f in d):
            return u.inv(tid, "bad_input")
        text = d["trace_log"]
        if type(text) is not str or not (1 <= len(text) <= 30000):
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 and c not in "\n\r\t" for c in text):
            return u.inv(tid, "bad_input")
        total_calls = 0
        sum_errors = 0
        sum_rows = 0
        best_call, best_bps = "", -1
        raw_err_count = 0
        err_tally = {}
        missing_paths, denied_paths = set(), set()
        if any(c in "\x85\u2028\u2029" for c in text) or "\r" in text.replace("\r\n", "\n"):
            return u.inv(tid, "bad_input")
        for raw_line in text.replace("\r\n", "\n").split("\n"):
            line = raw_line.strip()
            if not line or line[0] in "#%" or line.startswith("---"):
                continue
            cols = line.split()
            if not cols or cols[-1] == "total":
                continue
            if len(cols) >= 5 and "= -1 " not in line and re.fullmatch(r"\A\d+(?:\.\d{1,4})?\Z", cols[0]) and cols[-1] != "syscall":
                bps = _parse_bps(cols[0])
                if bps is None:
                    return u.inv(tid, "bad_trace")
                err_str, sc_name = (cols[4], cols[5]) if len(cols) >= 6 else ("0", cols[4])
                if err_str == "-":
                    err_str = "0"
                n_calls = u.csv_int(cols[3], 0, 10000000)
                n_errs = u.csv_int(err_str, 0, 10000000)
                if n_calls is None or n_errs is None or not _ident_ok(sc_name):
                    return u.inv(tid, "bad_trace")
                total_calls += n_calls
                sum_errors += n_errs
                sum_rows += 1
                if bps > best_bps or (bps == best_bps and (not best_call or sc_name < best_call)):
                    best_bps, best_call = bps, sc_name
                continue
            if "= -1 " in line:
                em = re.search(r'=\s*-1\s+(E[A-Z0-9]+)\b', line)
                paren = line.find("(")
                if not em or paren <= 0:
                    return u.inv(tid, "bad_trace")
                sc_name = line[:paren].strip()
                if not _ident_ok(sc_name):
                    return u.inv(tid, "bad_trace")
                raw_err_count += 1
                err_tally[sc_name] = err_tally.get(sc_name, 0) + 1
                qm = re.search(r'"([^"]*)"', line)
                fpath = qm.group(1) if qm else ""
                if len(fpath) > 200:
                    return u.inv(tid, "bad_trace")
                code = em.group(1)
                if fpath:
                    if code == "ENOENT":
                        missing_paths.add(fpath)
                    elif code in ("EACCES", "EPERM"):
                        denied_paths.add(fpath)
                continue
            if " = " not in line:
                return u.inv(tid, "bad_trace")
        if sum_rows == 0 and raw_err_count == 0:
            return u.inv(tid, "bad_trace")
        final_errs = sum_errors if sum_rows > 0 else raw_err_count
        eno_list = sorted(missing_paths)
        perm_list = sorted(denied_paths)
        top_err_sc = min(err_tally, key=lambda k: (-err_tally[k], k)) if err_tally else ""
        if not best_call:
            best_call, best_bps = (top_err_sc or "none"), 0
        return {
            "task_id": tid,
            "status": "valid",
            "calls_n": total_calls,
            "err_n": final_errs,
            "top_syscall": best_call,
            "top_pct_bps": max(best_bps, 0),
            "top_error_syscall": top_err_sc,
            "enoent_n": len(eno_list),
            "perm_n": len(perm_list),
            "enoent_paths": eno_list,
            "perm_paths": perm_list,
            "trc_ok": final_errs == 0 and not eno_list and not perm_list,
        }
    def fn_check_sys_fld(tid, d, u):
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
        v0 = u.int_in(d["units_n"], 1, 5000)
        v1 = u.int_in(d["act_n"], 0, 5000)
        v2 = u.int_in(d["fail_n"], 0, 5000)
        v3 = u.int_in(d["deg_n"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["down_n"] = df
        out["act_bps"] = pc
        out["sys_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_sys_blm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["blame_spec"], 220)
        lim = u.int_in(d["sla_ms"], 100, 600000)
        if txt is None or lim is None:
            return u.inv(tid, "bad_input")
        def dur_ms(parts):
            acc = 0
            for p in parts:
                if p.endswith("min"):
                    v = u.csv_int(p[:-3], 0, 60)
                    if v is None:
                        return None
                    acc += v * 60000
                elif p.endswith("ms"):
                    v = u.csv_int(p[:-2], 0, 600000)
                    if v is None:
                        return None
                    acc += v
                elif p.endswith("s"):
                    s = p[:-1]
                    dot = s.find(".")
                    if dot >= 0:
                        w, f = s[:dot], s[dot + 1:]
                        if not u.digits(w) or not u.digits(f) or len(f) > 3:
                            return None
                        acc += int(w) * 1000 + int(f.ljust(3, "0"))
                    else:
                        v = u.csv_int(s, 0, 600)
                        if v is None:
                            return None
                        acc += v * 1000
                else:
                    return None
            return acc
        rows = []
        for seg in txt.split("|"):
            cols = seg.strip().split()
            if len(cols) < 2 or "." not in cols[-1]:
                return u.inv(tid, "bad_blame")
            t_ms = dur_ms(cols[:-1])
            if t_ms is None:
                return u.inv(tid, "bad_duration")
            rows.append({"u": cols[-1], "ms": t_ms})
        if not rows:
            return u.inv(tid, "bad_blame")
        rows.sort(key=lambda r: (-r["ms"], r["u"]))
        over = [r["u"] for r in rows if r["ms"] > lim]
        return {
            "task_id": tid,
            "status": "valid",
            "unit_count": len(rows),
            "total_ms": sum(r["ms"] for r in rows),
            "slowest_unit": rows[0]["u"],
            "slowest_ms": rows[0]["ms"],
            "slow_units": over,
            "boot_ok": len(over) == 0,
        }

    CHECK_FNS = {
        "sec-ssh-keygen-convert-argv": fn_check_ssh_key,
        "sec-strace-summary-parse": fn_check_str_sum,
        "sec-systemctl-failed-audit": fn_check_sys_fld,
        "sec-systemd-analyze-parse": fn_check_sys_blm,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "tsk_yml": "sec-taskfile-yaml-gen",
        "tee_sub": "sec-tee-process-subst-pipe",
        "tf_mv": "sec-terraform-state-mv-plan",
        "tmx_fmt": "sec-tmux-status-format",
        "tr_cut": "sec-tr-cut-paste-pipeline",
    }

    def fn_check_tsk_yml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["tasks"], 240)
        if txt is None:
            return u.inv(tid, "bad_input")
        meta = ";|&$`()<>"
        names = []
        defs = {}
        errs = set()
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            n, ds, dp, cm = cols
            if not n or n[0] == "-" or n in defs or not all(("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in ":_-" for ch in n):
                return u.inv(tid, "bad_input")
            if not ds or not cm or any(ch in meta for ch in cm) or ".." in cm:
                return u.inv(tid, "bad_input")
            dl = [] if dp.lower() == "none" else [x.strip() for x in dp.split(",") if x.strip()]
            if dp.lower() != "none" and not dl:
                return u.inv(tid, "bad_input")
            for dp_i in dl:
                if not re.fullmatch(r"\A[A-Za-z0-9:_][A-Za-z0-9:_-]*\Z", dp_i):
                    return u.inv(tid, "bad_input")
            if any(ch in ds for ch in "{}[]") or ": " in ds or any(ch in cm for ch in "{}[]") or ": " in cm:
                return u.inv(tid, "bad_input")
            if ds in ("none", "-"):
                errs.add("missing_desc")
            names.append(n)
            defs[n] = (ds, dl, cm)
        for n in names:
            for dep in defs[n][1]:
                if dep not in defs:
                    errs.add("missing_dep")
        # Cycle detection via 3-color iterative DFS
        color = {n: 0 for n in names}
        has_cyc = False
        for start in names:
            if color[start] != 0:
                continue
            stack = [(start, 0)]
            color[start] = 1
            while stack:
                node, idx = stack[-1]
                nbrs = [x for x in defs[node][1] if x in defs]
                if idx < len(nbrs):
                    stack[-1] = (node, idx + 1)
                    nb = nbrs[idx]
                    if color[nb] == 1:
                        has_cyc = True
                        break
                    if color[nb] == 0:
                        color[nb] = 1
                        stack.append((nb, 0))
                else:
                    color[node] = 2
                    stack.pop()
            if has_cyc:
                break
        if has_cyc:
            errs.add("dep_cycle")
        yml = ['version: "3"', "tasks:"]
        for n in names:
            ds, dl, cm = defs[n]
            yml.append("  " + n + ":")
            yml.append("    desc: " + ds)
            if dl:
                yml.append("    deps: [" + ", ".join(dl) + "]")
            yml.append("    cmds:")
            yml.append("      - " + cm)
        return {
            "task_id": tid,
            "status": "valid",
            "task_count": len(names),
            "yaml_lines": yml,
            "findings": sorted(errs),
            "tsk_ok": not errs,
        }

    def fn_check_tee_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["stream_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        src_c = ""
        sk_list = []
        fin_c = ""
        forbid = (";", "&", "||", "`", "$", "<", "(", ")", "\\", "#", "'", '"')
        if "||" in txt:
            return u.inv(tid, "unsafe_cmd")
        for seg in txt.split("|"):
            eq = seg.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            key = seg[:eq].strip().lower()
            val = seg[eq + 1:].strip()
            if not val:
                return u.inv(tid, "bad_spec")
            for f in forbid:
                if f in val:
                    return u.inv(tid, "unsafe_cmd")
            if key == "src":
                if src_c:
                    return u.inv(tid, "bad_spec")
                src_c = val
            elif key == "sink":
                sk_list.append(val)
            elif key == "final":
                if fin_c:
                    return u.inv(tid, "bad_spec")
                fin_c = val
            else:
                return u.inv(tid, "bad_spec")
        if not src_c or len(sk_list) == 0:
            return u.inv(tid, "bad_spec")
        proc_s = " ".join(">(" + s + ")" for s in sk_list)
        end_s = (" | " + fin_c) if fin_c else " >/dev/null"
        cmd = "set -o pipefail; " + src_c + " | tee " + proc_s + end_s
        return {
            "task_id": tid,
            "status": "valid",
            "sink_count": len(sk_list),
            "has_final": bool(fin_c),
            "has_pipefail": True,
            "pipeline": cmd,
        }

    def fn_check_tf_mv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["moves_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        def valid_a(s):
            if not s or "." not in s:
                return False
            for c in s:
                if not (c.isalnum() or c in "._-[]"):
                    return False
            return True
        pairs = []
        s_set = set()
        d_set = set()
        for seg in txt.split("|"):
            ar = seg.find("->")
            if ar <= 0:
                return u.inv(tid, "bad_addr")
            fr = seg[:ar].strip()
            to = seg[ar + 2:].strip()
            if not valid_a(fr) or not valid_a(to):
                return u.inv(tid, "bad_addr")
            if fr == to:
                return u.inv(tid, "self_move")
            if fr in s_set:
                return u.inv(tid, "dup_src")
            if to in d_set:
                return u.inv(tid, "dup_dest")
            s_set.add(fr)
            d_set.add(to)
            pairs.append((fr, to))
        n = len(pairs)
        if n == 0:
            return u.inv(tid, "bad_addr")
        by_src = {pairs[i][0]: i for i in range(n)}
        deps = {i: set() for i in range(n)}
        for i in range(n):
            dst = pairs[i][1]
            if dst in by_src:
                deps[i].add(by_src[dst])
        done = []
        done_set = set()
        while len(done) < n:
            cands = [i for i in range(n) if i not in done_set and deps[i].issubset(done_set)]
            if not cands:
                return u.inv(tid, "cycle_detected")
            pick = min(cands)
            done.append(pick)
            done_set.add(pick)
        out_cmds = ["terraform state mv '" + pairs[i][0] + "' '" + pairs[i][1] + "'" for i in done]
        return {
            "task_id": tid,
            "status": "valid",
            "move_count": n,
            "reordered": done != list(range(n)),
            "commands": out_cmds,
            "plan_ok": True,
        }

    def fn_check_tmx_fmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["status_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            kl, vs = s[:eq].strip().lower(), s[eq + 1:].strip()
            if not kl or not vs or kl in mp or kl not in {"side", "max_len", "bg", "fg", "tokens"}:
                return u.inv(tid, "bad_spec")
            mp[kl] = vs
        sd = mp.get("side", "").lower()
        if sd not in {"left", "right"}:
            return u.inv(tid, "bad_spec")
        mx = u.csv_int(mp.get("max_len", ""), 10, 200)
        if mx is None:
            return u.inv(tid, "bad_spec")
        def ok_hex(h):
            return len(h) == 7 and h[0] == "#" and all(("0" <= c <= "9" or "a" <= c <= "f" or "A" <= c <= "F") for c in h[1:])
        bg = mp.get("bg", "")
        fg = mp.get("fg", "")
        if not ok_hex(bg) or not ok_hex(fg):
            return u.inv(tid, "bad_hex")
        lut = {"session": "#S", "window": "#W", "pane": "#P", "host": "#H", "title": "#T", "time": "%H:%M", "date": "%Y-%m-%d"}
        items = [x.strip().lower() for x in mp.get("tokens", "").split(",") if x.strip()]
        if not items:
            return u.inv(tid, "bad_spec")
        rendered = []
        for it in items:
            if it not in lut:
                return u.inv(tid, "bad_token")
            rendered.append(lut[it])
        out = [
            "set -g status-" + sd + "-length " + str(mx),
            "set -g status-" + sd + " '#[bg=" + bg.lower() + ",fg=" + fg.lower() + "] " + " ".join(rendered) + "'",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "side": sd,
            "max_len": mx,
            "token_count": len(rendered),
            "conf_lines": out,
            "fmt_ok": True,
        }

    def fn_check_tr_cut(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        op = u.str_id(d["op"], 16)
        dm = u.str_id(d["delim"], 12)
        cs = u.str_id(d["cols"], 40)
        fp = u.str_id(d["in_file"], 80)
        if any(x is None for x in (op, dm, cs, fp)):
            return u.inv(tid, "bad_input")
        if op not in ("cut", "tr_lower", "paste_join") or dm not in ("comma", "colon", "tab"):
            return u.inv(tid, "bad_input")
        if fp[0] in "/-" or ".." in fp or not all(("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "._/-" for ch in fp):
            return u.inv(tid, "bad_input")
        cset = set()
        clist = []
        for tok in cs.split(","):
            n = u.csv_int(tok.strip(), 1, 50)
            if n is None or n in cset:
                return u.inv(tid, "bad_input")
            cset.add(n)
            clist.append(n)
        if not clist:
            return u.inv(tid, "bad_input")
        clist.sort()
        ch_d = "," if dm == "comma" else (":" if dm == "colon" else "\t")
        if op == "cut":
            cmd = ["cut", "-d", ch_d, "-f", ",".join(str(i) for i in clist), "--", fp]
        elif op == "tr_lower":
            cmd = ["tr", "[:upper:]", "[:lower:]"]
        else:
            cmd = ["paste", "-s", "-d", ch_d, "--", fp]
        return {
            "task_id": tid,
            "status": "valid",
            "op": op,
            "col_count": len(clist),
            "argv": cmd,
            "posix_safe": True,
        }

    CHECK_FNS = {
        "sec-taskfile-yaml-gen": fn_check_tsk_yml,
        "sec-tee-process-subst-pipe": fn_check_tee_sub,
        "sec-terraform-state-mv-plan": fn_check_tf_mv,
        "sec-tmux-status-format": fn_check_tmx_fmt,
        "sec-tr-cut-paste-pipeline": fn_check_tr_cut,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "trp_cln": "sec-trap-cleanup-bash-head",
        "tsh_tsv": "sec-tshark-fields-tsv-argv",
        "wtc_int": "sec-watch-interval-safe-argv",
        "wg_dmp": "sec-wg-show-dump-parse",
        "rdp_exp": "sec-whois-rdap-expiry-parse",
    }

    def fn_check_trp_cln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        name = u.str_id(d["script_name"], 60)
        pref = u.str_id(d["tmp_prefix"], 32)
        sraw = u.str_id(d["signals"], 40)
        if any(x is None for x in (name, pref, sraw)):
            return u.inv(tid, "bad_input")
        if name[0] in "-." or ".." in name or "/" in name or not all(("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "._-" for ch in name):
            return u.inv(tid, "bad_input")
        if pref[0] == "-" or not all(("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in "_-" for ch in pref):
            return u.inv(tid, "bad_input")
        slist = []
        for p in sraw.split(","):
            v = p.strip().upper()
            if v not in ("EXIT", "INT", "TERM", "HUP") or v in slist:
                return u.inv(tid, "bad_input")
            slist.append(v)
        if not slist:
            return u.inv(tid, "bad_input")
        errs = ["missing_exit_trap"] if "EXIT" not in slist else []
        hdr = [
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            "umask 077",
            'WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/' + pref + '.XXXXXX")"',
            'cleanup() { rm -rf -- "${WORK_DIR}"; }',
            "trap cleanup " + " ".join(slist),
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "script_name": name,
            "signal_count": len(slist),
            "lines": hdr,
            "findings": errs,
            "trp_ok": not errs,
        }

    def fn_check_tsh_tsv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["triage_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            kl, vs = s[:eq].strip().lower(), s[eq + 1:].strip()
            if not kl or not vs or kl in mp or kl not in {"pcap", "filter", "fields", "limit"}:
                return u.inv(tid, "bad_spec")
            mp[kl] = vs
        pc = mp.get("pcap", "")
        fl = mp.get("filter", "")
        fs = mp.get("fields", "")
        lm = u.csv_int(mp.get("limit", "1000"), 1, 100000)
        if not pc or not fl or not fs or lm is None:
            return u.inv(tid, "bad_spec")
        if ".." in pc or not pc.endswith((".pcap", ".pcapng")):
            return u.inv(tid, "unsafe_arg")
        for bad in (";", "|", "$", "`", " "):
            if bad in pc:
                return u.inv(tid, "unsafe_arg")
        for bad in (";", "|", "$", "`"):
            if bad in fl:
                return u.inv(tid, "unsafe_arg")
        flist = [x.strip() for x in fs.split(",") if x.strip()]
        if len(flist) == 0:
            return u.inv(tid, "bad_spec")
        for col in flist:
            if "." not in col or any(not (c.isalnum() or c in "._-") for c in col):
                return u.inv(tid, "bad_field")
        cmd = ["tshark", "-n", "-r", pc, "-Y", fl, "-T", "fields", "-E", "header=y", "-E", "separator=/t", "-c", str(lm)]
        for col in flist:
            cmd.append("-e")
            cmd.append(col)
        return {
            "task_id": tid,
            "status": "valid",
            "argv": cmd,
            "field_count": len(flist),
            "packet_limit": lm,
            "read_only": True,
        }

    def fn_check_wtc_int(tid, d, u):
        allowed_bins = frozenset({
            "df", "free", "uptime", "ps", "ss", "vmstat", "iostat", "mpstat",
            "journalctl", "ls", "cat", "head", "tail", "grep", "wc", "du",
            "find", "uname", "netstat", "lsof", "top", "id", "who", "date",
            "hostname", "ip",
        })
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = REQ_FIELDS[tid]
        absent = [f for f in required if d.get(f) is None]
        if absent:
            return u.need(tid, absent)
        if any(f not in required for f in d):
            return u.inv(tid, "bad_input")
        spec_text = u.str_id(d["watch_spec"], 240)
        if spec_text is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for piece in spec_text.split(";"):
            entry = piece.strip()
            if not entry:
                continue
            if "=" not in entry:
                return u.inv(tid, "bad_spec")
            lk, rv = entry.split("=", 1)
            lk, rv = lk.strip().lower(), rv.strip()
            if not lk or not rv or lk in kv or lk not in ("cmd", "interval", "diff"):
                return u.inv(tid, "bad_spec")
            kv[lk] = rv
        if "cmd" not in kv or "interval" not in kv:
            return u.inv(tid, "bad_spec")
        secs = u.csv_int(kv["interval"], 1, 3600)
        if secs is None:
            return u.inv(tid, "bad_interval")
        if kv.get("diff", "yes").lower() != "yes":
            return u.inv(tid, "bad_diff")
        target_cmd = kv["cmd"]
        if not target_cmd or len(target_cmd) > 120:
            return u.inv(tid, "bad_spec")
        if any(c in ";|&$`()<>\"'\\\n\r\t" for c in target_cmd):
            return u.inv(tid, "unsafe_probe")
        parts = target_cmd.split()
        if not parts:
            return u.inv(tid, "bad_spec")
        head_bin = parts[0]
        if head_bin not in allowed_bins:
            return u.inv(tid, "unsafe_probe")
        sub_args = [tok.lower() for tok in parts[1:]]
        if head_bin == "find" and any(tok in {"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fls", "-fprint", "-fprintf", "-fprint0"} for tok in sub_args):
            return u.inv(tid, "unsafe_probe")
        if head_bin == "journalctl" and any(tok.startswith("-") and tok not in {"-f", "-u", "-n", "-p", "-b", "-e", "-x", "-r", "--no-pager", "--follow", "--reverse", "--utc", "--boot", "--since", "--until", "--unit", "--lines", "--priority"} and not tok.startswith(("--since=", "--until=", "--unit=", "--lines=", "--priority=")) for tok in sub_args):
            return u.inv(tid, "unsafe_probe")
        if head_bin == "date" and any(tok.startswith("-") and tok not in {"-u", "-r", "-I", "--utc", "--iso-8601", "--rfc-3339"} and not tok.startswith(("--iso-8601=", "--rfc-3339=")) for tok in sub_args):
            return u.inv(tid, "unsafe_probe")
        if head_bin == "ss" and any(tok.startswith("-") and not re.fullmatch(r"\A-[tulnpaweroxs0-9]+\Z", tok) and tok not in {"--tcp", "--udp", "--listening", "--numeric", "--processes", "--all", "--wide", "--extended", "--summary", "--ipv4", "--ipv6"} for tok in sub_args):
            return u.inv(tid, "unsafe_probe")
        if head_bin == "ip":
            if not sub_args or sub_args[0] not in {"addr", "address", "a", "link", "l", "route", "r", "neigh", "n", "rule"}:
                return u.inv(tid, "unsafe_probe")
            if len(sub_args) >= 2 and sub_args[1] not in {"show", "list", "lst", "get"}:
                return u.inv(tid, "unsafe_probe")
        if head_bin == "hostname" and any(tok not in {"-s", "-f", "-i", "-d", "--short", "--fqdn", "--domain"} for tok in sub_args):
            return u.inv(tid, "unsafe_probe")
        return {
            "task_id": tid,
            "status": "valid",
            "argv": ["watch", "-n", str(secs), "-d", "--", target_cmd],
            "command": f"watch -n {secs} -d '{target_cmd}'",
            "interval_s": secs,
            "probe": head_bin,
            "safe_ok": True,
        }
    def fn_check_wg_dmp(tid, d, u):
        iface_re = re.compile(r"\A[A-Za-z0-9_.-]{1,32}\Z")
        key_re = re.compile(r"\A[A-Za-z0-9+/=]{40,50}\Z")
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = REQ_FIELDS[tid]
        absent = [f for f in required if d.get(f) is None]
        if absent:
            return u.need(tid, absent)
        if any(f not in required for f in d):
            return u.inv(tid, "bad_input")
        dump_text = d["wg_dump"]
        if type(dump_text) is not str or not (1 <= len(dump_text) <= 20000):
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 and c not in "\n\r\t" for c in dump_text):
            return u.inv(tid, "bad_input")
        ref_ts = u.int_in(d["now_epoch"], 1, 2000000000)
        if ref_ts is None:
            return u.inv(tid, "bad_input")
        fresh_cnt = stale_cnt = zero_cnt = rx_sum = tx_sum = 0
        out_rows = []
        if any(c in "\x85\u2028\u2029" for c in dump_text) or "\r" in dump_text.replace("\r\n", "\n"):
            return u.inv(tid, "bad_input")
        for raw_line in dump_text.replace("\r\n", "\n").split("\n"):
            if not raw_line.strip():
                continue
            fields = raw_line.split("\t")
            if len(fields) == 5:
                if not iface_re.fullmatch(fields[0].strip()):
                    return u.inv(tid, "bad_dump")
                continue
            if len(fields) != 9:
                return u.inv(tid, "bad_dump")
            nic, pubkey = fields[0].strip(), fields[1].strip()
            if not iface_re.fullmatch(nic) or not key_re.fullmatch(pubkey):
                return u.inv(tid, "bad_dump")
            handshake = u.csv_int(fields[5].strip(), 0, 2000000000)
            rx_bytes = u.csv_int(fields[6].strip(), 0, 1000000000000000)
            tx_bytes = u.csv_int(fields[7].strip(), 0, 1000000000000000)
            keepalive = u.csv_int(fields[8].strip(), 0, 65535)
            if None in (handshake, rx_bytes, tx_bytes, keepalive):
                return u.inv(tid, "bad_dump")
            if handshake == 0:
                zero_cnt += 1
                age_s, stale_flag = -1, False
            else:
                age_s = max(0, ref_ts - handshake)
                stale_flag = age_s > 180
                if stale_flag:
                    stale_cnt += 1
                else:
                    fresh_cnt += 1
            rx_sum += rx_bytes
            tx_sum += tx_bytes
            out_rows.append(
                f"{nic} {pubkey[:16]} age={age_s} rx={rx_bytes // 1048576} tx={tx_bytes // 1048576} stale={'true' if stale_flag else 'false'}"
            )
        if not out_rows:
            return u.inv(tid, "bad_dump")
        return {
            "task_id": tid,
            "status": "valid",
            "peers_n": len(out_rows),
            "fresh_n": fresh_cnt,
            "stale_n": stale_cnt,
            "zero_n": zero_cnt,
            "rx_mib": rx_sum // 1048576,
            "tx_mib": tx_sum // 1048576,
            "rows": out_rows,
            "wg_ok": stale_cnt == 0 and zero_cnt == 0,
        }
    def fn_check_rdp_exp(tid, d, u):
        host_re = re.compile(r"\A[A-Za-z0-9.-]{1,253}\Z")
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = REQ_FIELDS[tid]
        absent = [f for f in required if d.get(f) is None]
        if absent:
            return u.need(tid, absent)
        if any(f not in ALLOWED_FIELDS[tid] for f in d):
            return u.inv(tid, "bad_input")
        payload = d["rdap_json"]
        if type(payload) is not str or not (1 <= len(payload) <= 8000):
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 and c not in "\n\r\t" for c in payload):
            return u.inv(tid, "bad_input")
        today_s = u.str_id(d["now_date"], 10)
        today_dt = u.parse_date(today_s) if today_s is not None else None
        if today_dt is None:
            return u.inv(tid, "bad_date")
        threshold = 30 if d.get("warn_days") is None else u.int_in(d["warn_days"], 0, 365)
        if threshold is None:
            return u.inv(tid, "bad_input")
        try:
            doc = u.loads(payload)
        except Exception:
            return u.inv(tid, "bad_rdap")
        if type(doc) is not dict:
            return u.inv(tid, "bad_rdap")
        ldh = doc.get("ldhName")
        if type(ldh) is not str or not host_re.fullmatch(ldh):
            return u.inv(tid, "bad_rdap")
        ents = doc.get("entities")
        if type(ents) is not list:
            return u.inv(tid, "bad_rdap")
        reg_name = ""
        for ent in ents:
            if type(ent) is dict and type(ent.get("roles")) is list and "registrar" in ent["roles"]:
                vc = ent.get("vcardArray")
                if type(vc) is list and len(vc) >= 2 and type(vc[1]) is list:
                    fn_item = next(
                        (it[3].strip() for it in vc[1] if type(it) is list and len(it) >= 4 and it[0] == "fn" and type(it[3]) is str and it[3].strip()),
                        "",
                    )
                    if fn_item:
                        reg_name = fn_item
                        break
        if not reg_name:
            return u.inv(tid, "bad_registrar")
        sec_dns = doc.get("secureDNS")
        if sec_dns is None:
            signed = False
        elif type(sec_dns) is dict and type(sec_dns.get("delegationSigned")) is bool:
            signed = sec_dns["delegationSigned"]
        else:
            return u.inv(tid, "bad_rdap")
        raw_ns = [] if doc.get("nameservers") is None else doc["nameservers"]
        if type(raw_ns) is not list:
            return u.inv(tid, "bad_rdap")
        ns_set = set()
        for ns_entry in raw_ns:
            name_val = ns_entry.get("ldhName") if type(ns_entry) is dict else None
            if type(name_val) is not str or not host_re.fullmatch(name_val):
                return u.inv(tid, "bad_rdap")
            ns_set.add(name_val.lower())
        raw_st = [] if doc.get("status") is None else doc["status"]
        if type(raw_st) is not list:
            return u.inv(tid, "bad_rdap")
        st_set = set()
        for st_val in raw_st:
            if type(st_val) is not str or not (1 <= len(st_val) <= 80):
                return u.inv(tid, "bad_rdap")
            st_set.add(st_val.lower())
        raw_ev = doc.get("events")
        if type(raw_ev) is not list:
            return u.inv(tid, "bad_rdap")
        expiry_dt = None
        for ev in raw_ev:
            if type(ev) is dict and ev.get("eventAction") == "expiration":
                d_str = ev.get("eventDate")
                if type(d_str) is not str or len(d_str) < 10:
                    return u.inv(tid, "bad_rdap")
                parsed_ev = u.parse_date(d_str[:10])
                if parsed_ev is None:
                    return u.inv(tid, "bad_rdap")
                expiry_dt = parsed_ev
        if expiry_dt is None:
            return u.inv(tid, "bad_rdap")
        remaining = (expiry_dt - today_dt).days
        is_exp = remaining < 0
        return {
            "task_id": tid,
            "status": "valid",
            "domain": ldh.upper(),
            "registrar": reg_name,
            "dnssec": signed,
            "nameservers": sorted(ns_set),
            "statuses": sorted(st_set),
            "days_left": remaining,
            "expired": is_exp,
            "dom_ok": (not is_exp) and remaining >= threshold,
        }
    CHECK_FNS = {
        "sec-trap-cleanup-bash-head": fn_check_trp_cln,
        "sec-tshark-fields-tsv-argv": fn_check_tsh_tsv,
        "sec-watch-interval-safe-argv": fn_check_wtc_int,
        "sec-wg-show-dump-parse": fn_check_wg_dmp,
        "sec-whois-rdap-expiry-parse": fn_check_rdp_exp,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  ".bashrc/.zshrc alias & function dump to POSIX binary shadow map": "sec-shell-alias-shadow-audit",
  "Socket/TCP relay spec to safe socat address-pair command": "sec-socat-nc-relay-argv",
  "Frequency & multi-key sort spec to exact LC_ALL=C sort|uniq cmd": "sec-sort-uniq-freq-argv",
  "sqlite3 PRAGMA stats dump to fragmentation & index audit JSON": "sec-sqlite3-pragma-audit",
  "ss -tulnp / lsof -i output to wildcard 0.0.0.0 exposure JSON": "sec-ss-lsof-port-bind-parse",
  "SSH key audit/sign spec to safe non-destructive ssh-keygen argv": "sec-ssh-keygen-convert-argv",
  "strace -c & file trace log to failing syscall & ENOENT report": "sec-strace-summary-parse",
  "systemctl list-units --failed JSON to unit triage & log argv": "sec-systemctl-failed-audit",
  "systemd-analyze blame & critical-chain to slow-unit audit JSON": "sec-systemd-analyze-parse",
  "Build/test task graph to schema-valid go-task Taskfile.yml": "sec-taskfile-yaml-gen",
  "Multi-output stream spec to valid bash tee >(cmd) pipeline": "sec-tee-process-subst-pipe",
  "Refactored HCL module address map to ordered terraform state mv": "sec-terraform-state-mv-plan",
  "tmux status-left/right spec to valid format tokens & hex conf": "sec-tmux-status-format",
  "Column split & merge fixtures to pure POSIX cut/tr/paste cmd": "sec-tr-cut-paste-pipeline",
  "Temp-dir batch script spec to strict set -euo pipefail wrapper": "sec-trap-cleanup-bash-head",
  "PCAP triage question to read-only tshark -Y -T fields command": "sec-tshark-fields-tsv-argv",
  "Terminal polling command spec to bounded watch -n -d command": "sec-watch-interval-safe-argv",
  "wg show all dump output to handshake-age & Rx/Tx peer table": "sec-wg-show-dump-parse",
  "RDAP JSON domain response to registrar, DNSSEC & expiry card": "sec-whois-rdap-expiry-parse"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and isinstance(raw_pay, dict) and raw_pay:
            return [f"FIX: omitted or altered memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields, and add no extra keys. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_csv_str = False
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            has_date_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if "," in _sv and '"' not in _sv:
                        has_csv_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
                    if re.fullmatch(r"\A\d{4}-\d{2}-\d{2}\Z", _sv):
                        has_date_str = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_csv_str:
                hints.append("A quoted comma-containing value (list or CSV) is ONE plain JSON string: strip the memo's outer quotes and never emit escaped quotes inside the value.")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Copy every bracket and escaped string token inside nested JSON verbatim; do NOT drop leading string elements, auto-close unbalanced braces/brackets, or alter quotes/punctuation/typos.")
            if has_date_str:
                hints.append("Keep quoted ISO dates (YYYY-MM-DD) as full JSON strings (never truncate to a year integer).")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
            out_fields = out.get("fields")
            if isinstance(out_fields, dict):
                for _k, _rv in raw_pay.items():
                    if not isinstance(_rv, str):
                        continue
                    _ov = out_fields.get(_k)
                    if isinstance(_ov, str) and _ov.startswith('"') and _ov.endswith('"') and _ov[1:-1] == _rv:
                        hints.append("Remove the extra escaped outer quotes: an already-quoted memo value is ONE plain JSON string, never wrap it in another pair of quotes.")
                        break
                for _k, _rv in raw_pay.items():
                    if isinstance(_rv, str) and _rv.strip().startswith(("{", "[")):
                        _ov = out_fields.get(_k)
                        if isinstance(_ov, str) and _ov != _rv:
                            hints.append("Copy the already-quoted JSON string verbatim: do not drop, add, or reorder any character, bracket, leading array tag, or nested element.")
                            break
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
