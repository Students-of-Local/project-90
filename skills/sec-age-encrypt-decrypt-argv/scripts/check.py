#!/usr/bin/env python3
"""Clean-room independent verifier for sec-age-encrypt-decrypt-argv."""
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
  "sec-age-encrypt-decrypt-argv": "sec-age-encrypt-decrypt-argv",
  "sec-arp-ndp-table-audit": "sec-arp-ndp-table-audit",
  "sec-at-batch-schedule-argv": "sec-at-batch-schedule-argv",
  "sec-aws-cli-query-jmespath": "sec-aws-cli-query-jmespath",
  "sec-base64-xxd-hex-decode": "sec-base64-xxd-hex-decode",
  "sec-certbot-dns-check-argv": "sec-certbot-dns-check-argv",
  "sec-cli-help-manpage-gen": "sec-cli-help-manpage-gen",
  "sec-cloc-tokei-diff-parse": "sec-cloc-tokei-diff-parse",
  "sec-cmake-preset-json-lint": "sec-cmake-preset-json-lint",
  "sec-column-printf-format": "sec-column-printf-format",
  "sec-crontab-path-mail-lint": "sec-crontab-path-mail-lint",
  "sec-ctags-ast-grep-rule": "sec-ctags-ast-grep-rule",
  "sec-curl-timing-format-argv": "sec-curl-timing-format-argv",
  "sec-date-tz-gnu-bsd-argv": "sec-date-tz-gnu-bsd-argv",
  "sec-diff-patch-unified-gen": "sec-diff-patch-unified-gen",
  "sec-du-ncdu-tree-rollup": "sec-du-ncdu-tree-rollup",
  "sec-envsubst-strict-vars": "sec-envsubst-strict-vars",
  "sec-ethtool-nic-stats-parse": "sec-ethtool-nic-stats-parse",
  "sec-exit-code-trap-harness": "sec-exit-code-trap-harness",
  "sec-expect-pty-timeout-lint": "sec-expect-pty-timeout-lint"
}
REQ_FIELDS = {
  "sec-age-encrypt-decrypt-argv": [
    "age_spec"
  ],
  "sec-arp-ndp-table-audit": [
    "neigh_raw",
    "max_stale"
  ],
  "sec-at-batch-schedule-argv": [
    "job_spec"
  ],
  "sec-aws-cli-query-jmespath": [
    "aws_spec"
  ],
  "sec-base64-xxd-hex-decode": [
    "enc_spec"
  ],
  "sec-certbot-dns-check-argv": [
    "dns_spec"
  ],
  "sec-cli-help-manpage-gen": [
    "cli_spec"
  ],
  "sec-cloc-tokei-diff-parse": [
    "before_stats",
    "after_stats"
  ],
  "sec-cmake-preset-json-lint": [
    "presets_raw"
  ],
  "sec-column-printf-format": [
    "metrics_raw",
    "line_cap"
  ],
  "sec-crontab-path-mail-lint": [
    "crontab_raw"
  ],
  "sec-ctags-ast-grep-rule": [
    "rule_spec"
  ],
  "sec-curl-timing-format-argv": [
    "curl_spec"
  ],
  "sec-date-tz-gnu-bsd-argv": [
    "date_spec"
  ],
  "sec-diff-patch-unified-gen": [
    "filename",
    "before_raw",
    "after_raw"
  ],
  "sec-du-ncdu-tree-rollup": [
    "du_raw",
    "cap_kb"
  ],
  "sec-envsubst-strict-vars": [
    "tpl_raw",
    "env_keys"
  ],
  "sec-ethtool-nic-stats-parse": [
    "ethtool_raw",
    "min_mb"
  ],
  "sec-exit-code-trap-harness": [
    "script_raw"
  ],
  "sec-expect-pty-timeout-lint": [
    "expect_raw",
    "max_tmo"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-age-encrypt-decrypt-argv": [
    "age_spec"
  ],
  "sec-arp-ndp-table-audit": [
    "max_stale",
    "neigh_raw"
  ],
  "sec-at-batch-schedule-argv": [
    "job_spec"
  ],
  "sec-aws-cli-query-jmespath": [
    "aws_spec"
  ],
  "sec-base64-xxd-hex-decode": [
    "enc_spec"
  ],
  "sec-certbot-dns-check-argv": [
    "dns_spec"
  ],
  "sec-cli-help-manpage-gen": [
    "cli_spec"
  ],
  "sec-cloc-tokei-diff-parse": [
    "after_stats",
    "before_stats"
  ],
  "sec-cmake-preset-json-lint": [
    "presets_raw"
  ],
  "sec-column-printf-format": [
    "line_cap",
    "metrics_raw"
  ],
  "sec-crontab-path-mail-lint": [
    "crontab_raw"
  ],
  "sec-ctags-ast-grep-rule": [
    "rule_spec"
  ],
  "sec-curl-timing-format-argv": [
    "curl_spec"
  ],
  "sec-date-tz-gnu-bsd-argv": [
    "date_spec"
  ],
  "sec-diff-patch-unified-gen": [
    "after_raw",
    "before_raw",
    "filename"
  ],
  "sec-du-ncdu-tree-rollup": [
    "cap_kb",
    "du_raw"
  ],
  "sec-envsubst-strict-vars": [
    "env_keys",
    "tpl_raw"
  ],
  "sec-ethtool-nic-stats-parse": [
    "ethtool_raw",
    "min_mb"
  ],
  "sec-exit-code-trap-harness": [
    "script_raw"
  ],
  "sec-expect-pty-timeout-lint": [
    "expect_raw",
    "max_tmo"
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
        "age_pip": "sec-age-encrypt-decrypt-argv",
        "arp_tbl": "sec-arp-ndp-table-audit",
        "at_job": "sec-at-batch-schedule-argv",
        "aws_jms": "sec-aws-cli-query-jmespath",
        "b64_hex": "sec-base64-xxd-hex-decode",
    }

    def fn_check_age_pip(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["age_spec"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for item in txt.split(";"):
            s = item.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"keys", "src", "out", "armor"}:
            return u.inv(tid, "bad_input")
        if mp["armor"] not in ("0", "1") or mp["src"] == mp["out"]:
            return u.inv(tid, "bad_input")
        allowed_p = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-")
        for pth in (mp["src"], mp["out"]):
            if len(pth) < 1 or len(pth) > 48 or pth.startswith("/") or pth.startswith("-") or pth.endswith("/"):
                return u.inv(tid, "bad_input")
            if "//" in pth or ".." in pth or any(ch not in allowed_p for ch in pth):
                return u.inv(tid, "bad_input")
            for seg in pth.split("/"):
                if seg in ("", ".", ".."):
                    return u.inv(tid, "bad_input")
        ks = [t.strip() for t in mp["keys"].split(",")]
        if len(ks) < 1 or len(ks) > 8 or len(set(ks)) != len(ks):
            return u.inv(tid, "bad_input")
        for k in ks:
            if not k or any(ord(c) <= 32 or ord(c) >= 127 for c in k):
                return u.inv(tid, "bad_input")
        charset = set("qpzry9x8gf2tvdw0s3jn54khce6mua7l")
        ok_keys = []
        bad = 0
        for k in ks:
            if k[:4] == "age1" and 12 <= len(k) <= 62 and set(k[4:]).issubset(charset):
                ok_keys.append(k)
            else:
                bad += 1
        is_arm = mp["armor"] == "1"
        t_cmd = ["tar", "-cf", "-", "--", mp["src"]]
        a_cmd = []
        if bad == 0 and ok_keys:
            a_cmd = ["age", "-e"] + (["-a"] if is_arm else [])
            for k in ok_keys:
                a_cmd.append("-r")
                a_cmd.append(k)
            a_cmd.append("-o")
            a_cmd.append(mp["out"])
        return {
            "task_id": tid,
            "status": "valid",
            "recipient_count": len(ok_keys),
            "bad_keys": bad,
            "armored": is_arm,
            "tar_argv": t_cmd,
            "age_argv": a_cmd,
            "pip_ok": (bad == 0) and bool(ok_keys) and mp["out"].endswith(".age"),
        }

    def fn_check_arp_tbl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["neigh_raw"], 210)
        lim = u.int_in(d["max_stale"], 0, 100)
        if txt is None or lim is None:
            return u.inv(tid, "bad_input")
        entries = [x.strip() for x in txt.split("|")]
        if len(entries) < 1 or len(entries) > 15 or any(len(x) == 0 for x in entries):
            return u.inv(tid, "bad_input")
        valid_st = ("REACHABLE", "STALE", "DELAY", "PROBE", "FAILED", "PERMANENT", "INCOMPLETE")
        if_chars = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")
        hx = set("0123456789abcdefABCDEF")
        by_mac = {}
        by_ip = {}
        st_bad = 0
        for ln in entries:
            ps = ln.split()
            if len(ps) == 6 and ps[1] == "dev" and ps[3] == "lladdr":
                addr, dev, ll, st = ps[0], ps[2], ps[4], ps[5]
            elif len(ps) == 4 and ps[1] == "dev" and ps[3] in ("FAILED", "INCOMPLETE"):
                addr, dev, ll, st = ps[0], ps[2], None, ps[3]
            else:
                return u.inv(tid, "bad_input")
            if st not in valid_st or len(dev) < 1 or len(dev) > 16 or dev[0] == "-" or not set(dev).issubset(if_chars):
                return u.inv(tid, "bad_input")
            if ":" in addr:
                if len(addr) < 2 or len(addr) > 39 or ":::" in addr or addr.count("::") > 1:
                    return u.inv(tid, "bad_input")
                if not set(addr).issubset(hx | {":"}):
                    return u.inv(tid, "bad_input")
                if "::" in addr:
                    idx = addr.find("::")
                    a, b = addr[:idx], addr[idx + 2:]
                    gs = (a.split(":") if a else []) + (b.split(":") if b else [])
                    if len(gs) > 7 or any(len(g) < 1 or len(g) > 4 for g in gs):
                        return u.inv(tid, "bad_input")
                else:
                    gs = addr.split(":")
                    if len(gs) != 8 or any(len(g) < 1 or len(g) > 4 for g in gs):
                        return u.inv(tid, "bad_input")
                norm_ip = addr.lower()
            else:
                qs = addr.split(".")
                if len(qs) != 4:
                    return u.inv(tid, "bad_input")
                for q in qs:
                    if not u.digits(q) or (len(q) > 1 and q[0] == "0") or int(q) > 255:
                        return u.inv(tid, "bad_input")
                norm_ip = addr
            if ll is not None:
                bs = ll.split(":")
                if len(bs) != 6 or any(len(b) != 2 or not set(b).issubset(hx) for b in bs):
                    return u.inv(tid, "bad_input")
                low_m = ll.lower()
                by_mac.setdefault(low_m, set()).add(norm_ip)
                by_ip.setdefault(norm_ip, set()).add(low_m)
            if st in ("STALE", "FAILED", "INCOMPLETE"):
                st_bad += 1
        dup_m = sorted(k for k, v in by_mac.items() if len(v) > 1)
        dup_i = sorted(k for k, v in by_ip.items() if len(v) > 1)
        tot_c = len(dup_m) + len(dup_i)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(entries),
            "stale_count": st_bad,
            "conflict_macs": dup_m,
            "conflict_ips": dup_i,
            "conflict_count": tot_c,
            "arp_ok": (tot_c == 0) and (st_bad <= lim),
        }

    def fn_check_at_job(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["job_spec"], 210)
        if txt is None:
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
        if set(mp) != {"when", "queue", "cmd"}:
            return u.inv(tid, "bad_input")
        w, q, cmd = mp["when"], mp["queue"], mp["cmd"]
        if len(q) != 1 or q < "a" or q > "z":
            return u.inv(tid, "bad_input")
        if len(cmd) < 1 or len(cmd) > 120 or any(ord(c) < 32 or ord(c) > 126 for c in cmd):
            return u.inv(tid, "bad_input")
        parts = w.split()
        if len(parts) == 4 and parts[0] == "now" and parts[1] == "+":
            num, un = parts[2], parts[3]
            if not u.digits(num) or (len(num) > 1 and num[0] == "0") or un not in ("minutes", "hours", "days"):
                return u.inv(tid, "bad_input")
            iv = int(num)
            if iv < 1 or iv > 1440:
                return u.inv(tid, "bad_input")
            kind = "relative"
            args = ["at", "-q", q, "now", "+", num, un]
        elif len(parts) == 1 and len(parts[0]) == 5 and parts[0][2] == ":":
            h, m = parts[0][:2], parts[0][3:]
            if not (u.digits(h) and u.digits(m)) or int(h) > 23 or int(m) > 59:
                return u.inv(tid, "bad_input")
            kind = "clock"
            args = ["at", "-q", q, parts[0]]
        elif len(parts) == 2 and len(parts[1]) == 5 and parts[1][2] == ":":
            dt = u.parse_date(parts[0])
            h, m = parts[1][:2], parts[1][3:]
            if dt is None or dt.year < 2020 or dt.year > 2099:
                return u.inv(tid, "bad_input")
            if not (u.digits(h) and u.digits(m)) or int(h) > 23 or int(m) > 59:
                return u.inv(tid, "bad_input")
            kind = "datetime"
            stamp = f"{dt.year:04d}{dt.month:02d}{dt.day:02d}{h}{m}"
            args = ["at", "-q", q, "-t", stamp]
        else:
            return u.inv(tid, "bad_input")
        bad_sh = cmd[0] == "-" or any(ch in cmd for ch in ("|", "&", "`", ">", "<", ";")) or "$(" in cmd
        is_safe = not bad_sh
        return {
            "task_id": tid,
            "status": "valid",
            "time_kind": kind,
            "queue": q,
            "at_argv": args,
            "stdin_job": cmd if is_safe else "",
            "shell_safe": is_safe,
            "job_ok": is_safe and (len(cmd) <= 100),
        }

    def fn_check_aws_jms(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["aws_spec"], 210)
        if txt is None:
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
        if set(mp) != {"svc", "op", "reg", "query", "out"}:
            return u.inv(tid, "bad_input")
        sv, op, rg, qr, om = mp["svc"], mp["op"], mp["reg"], mp["query"], mp["out"]
        lc = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        if not (2 <= len(sv) <= 24) or not ("a" <= sv[0] <= "z") or sv.endswith("-") or not set(sv).issubset(lc):
            return u.inv(tid, "bad_input")
        if not (3 <= len(op) <= 48) or not ("a" <= op[0] <= "z") or op.endswith("-") or not set(op).issubset(lc):
            return u.inv(tid, "bad_input")
        dset = ("north", "south", "east", "west", "central", "northeast", "northwest", "southeast", "southwest")
        rp = rg.split("-")
        reg_ok = False
        if len(rp) == 3 and len(rp[0]) == 2 and all("a" <= c <= "z" for c in rp[0]) and rp[1] in dset and len(rp[2]) == 1 and "1" <= rp[2] <= "9":
            reg_ok = True
        elif len(rp) == 4 and len(rp[0]) == 2 and all("a" <= c <= "z" for c in rp[0]) and rp[1] in ("gov", "iso") and rp[2] in dset and len(rp[3]) == 1 and "1" <= rp[3] <= "9":
            reg_ok = True
        if not reg_ok or om not in ("json", "text", "table"):
            return u.inv(tid, "bad_input")
        if len(qr) < 1 or len(qr) > 80 or qr.startswith("-") or any(ord(c) < 32 or ord(c) > 126 for c in qr):
            return u.inv(tid, "bad_input")
        if set(qr) & set(";|&`$\"'"):
            return u.inv(tid, "bad_input")
        b_cur = p_cur = b_max = 0
        for ch in qr:
            if ch == "[":
                b_cur += 1
                b_max = max(b_max, b_cur)
            elif ch == "]":
                b_cur -= 1
            elif ch == "(":
                p_cur += 1
            elif ch == ")":
                p_cur -= 1
            if b_cur < 0 or p_cur < 0:
                return u.inv(tid, "bad_input")
        if b_cur != 0 or p_cur != 0:
            return u.inv(tid, "bad_input")
        is_ro = any(op.startswith(pf) for pf in ("describe-", "list-", "get-", "head-"))
        cmd = ["aws", sv, op, "--region", rg, "--no-cli-pager", "--output=" + om, "--query", qr] if is_ro else []
        return {
            "task_id": tid,
            "status": "valid",
            "service": sv,
            "operation": op,
            "bracket_depth": b_max,
            "is_readonly": is_ro,
            "aws_argv": cmd,
            "cmd_ok": is_ro,
        }

    def fn_check_b64_hex(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["enc_spec"], 200)
        if txt is None:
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
        if set(mp) != {"fmt", "data", "out"}:
            return u.inv(tid, "bad_input")
        fm, dt, of = mp["fmt"], mp["data"], mp["out"]
        ok_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-")
        if fm not in ("hex", "b64", "b64url") or len(of) < 1 or len(of) > 48:
            return u.inv(tid, "bad_input")
        if of[0] in "/-" or of[-1] == "/" or "//" in of or ".." in of or not set(of).issubset(ok_ch):
            return u.inv(tid, "bad_input")
        if any(part in ("", ".", "..") for part in of.split("/")):
            return u.inv(tid, "bad_input")
        pn = 0
        if fm == "hex":
            if (len(dt) & 1) != 0 or any(c not in "0123456789abcdefABCDEF" for c in dt):
                return u.inv(tid, "bad_input")
            nb = len(dt) >> 1
            stgs = [["xxd", "-r", "-p", "-", of]]
        elif fm == "b64":
            if len(dt) % 4 != 0:
                return u.inv(tid, "bad_input")
            p = 0
            if dt.endswith("=="):
                p = 2
            elif dt.endswith("="):
                p = 1
            body = dt[:len(dt) - p]
            if any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/" for c in body):
                return u.inv(tid, "bad_input")
            nb = (len(dt) // 4) * 3 - p
            stgs = [["base64", "-d", "-o", of]]
        else:
            if len(dt) % 4 == 1 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for c in dt):
                return u.inv(tid, "bad_input")
            pn = (-len(dt)) % 4
            nb = ((len(dt) + pn) // 4) * 3 - pn
            stgs = [["tr", "--", "-_", "+/"]]
            if pn:
                stgs.append(["sed", "-e", "$s/$/" + ("=" * pn) + "/"])
            stgs.append(["base64", "-d", "-o", of])
        return {
            "task_id": tid,
            "status": "valid",
            "fmt": fm,
            "in_len": len(dt),
            "decoded_bytes": nb,
            "padding_needed": pn,
            "pipeline_stages": stgs,
            "dec_ok": nb > 0,
        }

    CHECK_FNS = {
        "sec-age-encrypt-decrypt-argv": fn_check_age_pip,
        "sec-arp-ndp-table-audit": fn_check_arp_tbl,
        "sec-at-batch-schedule-argv": fn_check_at_job,
        "sec-aws-cli-query-jmespath": fn_check_aws_jms,
        "sec-base64-xxd-hex-decode": fn_check_b64_hex,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "dns_chk": "sec-certbot-dns-check-argv",
        "man_gen": "sec-cli-help-manpage-gen",
        "tok_dif": "sec-cloc-tokei-diff-parse",
        "cmk_pre": "sec-cmake-preset-json-lint",
        "col_fmt": "sec-column-printf-format",
    }

    def fn_check_dns_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["dns_spec"], 210)
        if txt is None:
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
        if set(mp) != {"domain", "ns", "token", "max_ttl"}:
            return u.inv(tid, "bad_input")
        dm, nss, tk, ts = mp["domain"], mp["ns"], mp["token"], mp["max_ttl"]
        if not u.digits(ts) or (len(ts) > 1 and ts[0] == "0"):
            return u.inv(tid, "bad_input")
        tv = int(ts)
        if tv < 1 or tv > 86400:
            return u.inv(tid, "bad_input")
        tk_ok = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        if len(tk) < 16 or len(tk) > 64 or tk.startswith("-") or not set(tk).issubset(tk_ok):
            return u.inv(tid, "bad_input")
        ns_arr = [x.strip() for x in nss.split(",")]
        if len(ns_arr) < 1 or len(ns_arr) > 6 or len(set(ns_arr)) != len(ns_arr):
            return u.inv(tid, "bad_input")
        h_ch = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        for h in [dm] + ns_arr:
            if len(h) < 3 or len(h) > 64 or h.startswith(".") or h.endswith(".") or ".." in h:
                return u.inv(tid, "bad_input")
            ps = h.split(".")
            if len(ps) < 2:
                return u.inv(tid, "bad_input")
            for p in ps:
                if not p or len(p) > 63 or p[0] == "-" or p[-1] == "-" or not set(p).issubset(h_ch):
                    return u.inv(tid, "bad_input")
        rn = "_acme-challenge." + dm
        cmds = [["dig", "+short", "+norecurse", "@" + h, rn, "TXT"] for h in ns_arr]
        t_ok = tv <= 300
        return {
            "task_id": tid,
            "status": "valid",
            "record_name": rn,
            "ns_count": len(ns_arr),
            "dig_argvs": cmds,
            "ttl_ok": t_ok,
            "dns_ok": (len(ns_arr) >= 2) and t_ok,
        }

    def fn_check_man_gen(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cli_spec"], 210)
        if txt is None:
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
        if set(mp) != {"name", "sec", "desc", "cmds", "flags"}:
            return u.inv(tid, "bad_input")
        pg, sc, ds = mp["name"], mp["sec"], mp["desc"]
        id_ch = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        fl_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-")
        if len(pg) < 2 or len(pg) > 24 or not ("a" <= pg[0] <= "z") or not set(pg).issubset(id_ch):
            return u.inv(tid, "bad_input")
        if sc not in ("1", "2", "3", "4", "5", "6", "7", "8"):
            return u.inv(tid, "bad_input")
        sn = int(sc)
        if len(ds) < 3 or len(ds) > 60 or any(ord(c) < 32 or ord(c) > 126 for c in ds):
            return u.inv(tid, "bad_input")
        cs = []
        sc_set = set()
        for row in mp["cmds"].split("|"):
            pos = row.find("~")
            if pos <= 0:
                return u.inv(tid, "bad_input")
            cn, ch = row[:pos].strip(), row[pos + 1:].strip()
            if not cn or len(cn) > 24 or not ("a" <= cn[0] <= "z") or not set(cn).issubset(id_ch) or cn in sc_set:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) > 126 for c in ch):
                return u.inv(tid, "bad_input")
            sc_set.add(cn)
            cs.append((cn, ch))
        if len(cs) < 1 or len(cs) > 8:
            return u.inv(tid, "bad_input")
        fs = []
        sf_set = set()
        for row in mp["flags"].split("|"):
            pos = row.find("~")
            if pos <= 0:
                return u.inv(tid, "bad_input")
            fn, fh = row[:pos].strip(), row[pos + 1:].strip()
            if len(fn) < 2 or len(fn) > 24 or fn[0] != "-" or not set(fn[1:]).issubset(fl_ch) or fn in sf_set:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) > 126 for c in fh):
                return u.inv(tid, "bad_input")
            sf_set.add(fn)
            fs.append((fn, fh))
        if len(fs) < 1 or len(fs) > 8:
            return u.inv(tid, "bad_input")
        md = 0
        out_l = [pg.upper() + "(" + str(sn) + ")", "# NAME", pg + " - " + ds, "# COMMANDS"]
        for cn, ch in cs:
            if not ch:
                md += 1
            out_l.append("*" + cn + "* - " + (ch or "TBD"))
        out_l.append("# OPTIONS")
        for fn, fh in fs:
            if not fh:
                md += 1
            out_l.append("*" + fn + "* - " + (fh or "TBD"))
        return {
            "task_id": tid,
            "status": "valid",
            "cmd_count": len(cs),
            "flag_count": len(fs),
            "missing_desc": md,
            "scdoc_lines": out_l,
            "man_ok": (md == 0) and (sn == 1),
        }

    def fn_check_tok_dif(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        bs = u.str_id(d["before_stats"], 200)
        af = u.str_id(d["after_stats"], 200)
        if bs is None or af is None:
            return u.inv(tid, "bad_input")
        lch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_+#.-")
        maps = []
        for raw in (bs, af):
            rows = [x.strip() for x in raw.split("|")]
            if len(rows) < 1 or len(rows) > 10:
                return u.inv(tid, "bad_input")
            cur = {}
            for r in rows:
                eq = r.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                name, rest = r[:eq].strip(), r[eq + 1:].strip()
                if len(name) < 1 or len(name) > 20 or name in cur or not set(name).issubset(lch):
                    return u.inv(tid, "bad_input")
                cs = [x.strip() for x in rest.split(",")]
                if len(cs) != 3:
                    return u.inv(tid, "bad_input")
                for c in cs:
                    if not u.digits(c) or (len(c) > 1 and c[0] == "0") or int(c) > 10**7:
                        return u.inv(tid, "bad_input")
                cur[name] = int(cs[0])
            maps.append(cur)
        m0, m1 = maps
        keys = sorted(set(m0.keys()) | set(m1.keys()))
        dtbl = []
        ch_sum = 0
        for k in keys:
            diff = m1.get(k, 0) - m0.get(k, 0)
            dtbl.append(f"{k} {diff:+d}")
            ch_sum += diff if diff >= 0 else -diff
        s0 = sum(m0.values())
        s1 = sum(m1.values())
        return {
            "task_id": tid,
            "status": "valid",
            "lang_count": len(keys),
            "total_before": s0,
            "total_after": s1,
            "net_loc": s1 - s0,
            "churn_loc": ch_sum,
            "added_langs": sorted(k for k in m1 if k not in m0),
            "removed_langs": sorted(k for k in m0 if k not in m1),
            "lang_deltas": dtbl,
        }

    def fn_check_cmk_pre(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["presets_raw"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split(";")]
        if len(rows) < 1 or len(rows) > 12:
            return u.inv(tid, "bad_input")
        id_c = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        p_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-")
        tbl = {}
        names = []
        for row in rows:
            cs = [x.strip() for x in row.split("|")]
            if len(cs) != 4:
                return u.inv(tid, "bad_input")
            nm, gn, bd, ih = cs
            if len(nm) < 1 or len(nm) > 32 or nm[0] == "-" or nm in tbl or not set(nm).issubset(id_c):
                return u.inv(tid, "bad_input")
            if not gn or not bd or not ih:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) > 126 for c in gn + bd):
                return u.inv(tid, "bad_input")
            ps = [] if ih == "-" else [p.strip() for p in ih.split(",")]
            for p in ps:
                if not p or p[0] == "-" or not set(p).issubset(id_c):
                    return u.inv(tid, "bad_input")
            tbl[nm] = (gn, bd, ps)
            names.append(nm)
        unk = sorted({p for _, _, ps in tbl.values() for p in ps if p not in tbl})
        # Kahn/DFS cycle check: count nodes reachable from themselves
        cyc = False
        for nm in names:
            vis = set()
            fr = [p for p in tbl[nm][2] if p in tbl]
            while fr:
                x = fr.pop()
                if x == nm:
                    cyc = True
                    break
                if x not in vis:
                    vis.add(x)
                    for p in tbl[x][2]:
                        if p in tbl:
                            fr.append(p)
            if cyc:
                break
        ok_gens = ("Ninja", "Unix Makefiles", "Xcode", "NMake Makefiles")
        bg = bb = 0
        for nm in names:
            vis = set()
            queue = [nm]
            rg = "-"
            rb = "-"
            while queue:
                cur = queue.pop(0)
                if cur in vis or cur not in tbl:
                    continue
                vis.add(cur)
                g, b, ps = tbl[cur]
                if rg == "-" and g != "-":
                    rg = g
                if rb == "-" and b != "-":
                    rb = b
                for p in ps:
                    if p not in vis:
                        queue.append(p)
            if rg not in ok_gens:
                bg += 1
            rel = rb[13:] if rb.startswith("${sourceDir}/") else rb
            ok_b = (
                rb != "-"
                and 1 <= len(rel) <= 48
                and rel[0] not in "/-"
                and rel[-1] != "/"
                and "//" not in rel
                and ".." not in rel
                and set(rel).issubset(p_ch)
                and all(seg not in ("", ".", "..") for seg in rel.split("/"))
            )
            if not ok_b:
                bb += 1
        return {
            "task_id": tid,
            "status": "valid",
            "preset_count": len(names),
            "unknown_parents": unk,
            "has_cycle": cyc,
            "bad_gen": bg,
            "bad_bindir": bb,
            "pre_ok": (not cyc) and (not unk) and (bg == 0) and (bb == 0),
        }

    def fn_check_col_fmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["metrics_raw"], 200)
        lim = u.int_in(d["line_cap"], 20, 200)
        if txt is None or lim is None:
            return u.inv(tid, "bad_input")
        kch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")
        pairs = []
        ks = set()
        for it in txt.split("|"):
            s = it.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if len(k) < 1 or len(k) > 32 or k.startswith("-") or k in ks or not set(k).issubset(kch):
                return u.inv(tid, "bad_input")
            if len(v) < 1 or len(v) > 48 or any(ord(c) < 32 or ord(c) > 126 for c in v):
                return u.inv(tid, "bad_input")
            if set(v) & set("%\\\"'"):
                return u.inv(tid, "bad_input")
            ks.add(k)
            pairs.append((k, v))
        if len(pairs) < 1 or len(pairs) > 15:
            return u.inv(tid, "bad_input")
        mk = max(len(a) for a, _ in pairs)
        mv = max(len(b) for _, b in pairs)
        tot = mk + mv + 2
        fmt = "%-" + str(mk) + "s  %" + str(mv) + "s\\n"
        cmd = ["printf", "--", fmt]
        for a, b in pairs:
            cmd.append(a)
            cmd.append(b)
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": len(pairs),
            "key_width": mk,
            "val_width": mv,
            "line_width": tot,
            "printf_fmt": fmt,
            "printf_argv": cmd,
            "fmt_ok": tot <= lim,
        }

    CHECK_FNS = {
        "sec-certbot-dns-check-argv": fn_check_dns_chk,
        "sec-cli-help-manpage-gen": fn_check_man_gen,
        "sec-cloc-tokei-diff-parse": fn_check_tok_dif,
        "sec-cmake-preset-json-lint": fn_check_cmk_pre,
        "sec-column-printf-format": fn_check_col_fmt,
    }
    return CHECK_FNS


def _init_b2():
    import difflib

    import json

    ROUTES = {
        "crn_lnt": "sec-crontab-path-mail-lint",
        "ast_grp": "sec-ctags-ast-grep-rule",
        "crl_tmg": "sec-curl-timing-format-argv",
        "dat_tz": "sec-date-tz-gnu-bsd-argv",
        "dif_pat": "sec-diff-patch-unified-gen",
    }

    def fn_check_crn_lnt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["crontab_raw"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        hp = hm = False
        jc = pb = ur = 0
        specials = ("@reboot", "@yearly", "@annually", "@monthly", "@weekly", "@daily", "@hourly")
        for row in txt.split("|"):
            s = row.strip()
            if not s or s[0] == "#":
                continue
            if "=" in s and s[0] not in "*@0123456789":
                key = s[:s.find("=")].strip()
                if key == "PATH":
                    hp = True
                elif key == "MAILTO":
                    hm = True
                continue
            ps = s.split()
            if ps[0] in specials:
                if len(ps) < 2:
                    return u.inv(tid, "bad_input")
                body = " ".join(ps[1:])
            else:
                if len(ps) < 6:
                    return u.inv(tid, "bad_input")
                body = " ".join(ps[5:])
            jc += 1
            for idx, ch in enumerate(body):
                if ch == "%" and (idx == 0 or body[idx - 1] != "\\"):
                    pb += 1
            if ">" not in body:
                ur += 1
        if jc == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "job_count": jc,
            "has_path": hp,
            "has_mailto": hm,
            "unescaped_pct": pb,
            "unred_jobs": ur,
            "crn_ok": hp and (pb == 0) and (ur == 0),
        }

    def fn_check_ast_grp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["rule_spec"], 200)
        if txt is None:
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
        if not {"id", "lang", "sev", "pat"}.issubset(mp) or set(mp) - {"id", "lang", "sev", "pat", "fix"}:
            return u.inv(tid, "bad_input")
        rid, lg, sv, pt = mp["id"], mp["lang"], mp["sev"], mp["pat"]
        if len(rid) < 3 or len(rid) > 48 or not ("a" <= rid[0] <= "z") or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in rid):
            return u.inv(tid, "bad_input")
        if lg not in ("python", "javascript", "typescript", "rust", "go", "c", "cpp", "java") or sv not in ("error", "warning", "info", "hint"):
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) > 126 for c in pt):
            return u.inv(tid, "bad_input")
        if "fix" in mp and any(ord(c) < 32 or ord(c) > 126 for c in mp["fix"]):
            return u.inv(tid, "bad_input")
        vs = set()
        p, lim = 0, len(pt)
        while p < lim:
            if pt[p] == "$":
                q = p
                while q < lim and pt[q] == "$":
                    q += 1
                r = q
                while r < lim and (("A" <= pt[r] <= "Z") or ("0" <= pt[r] <= "9") or pt[r] == "_"):
                    r += 1
                if r > q:
                    vs.add(pt[p:r])
                p = r
            else:
                p += 1
        if not vs:
            return u.inv(tid, "bad_input")
        yl = [
            "id: " + rid,
            "language: " + lg,
            "severity: " + sv,
            "rule:",
            "  pattern: " + json.dumps(pt),
        ]
        cmd = ["sg", "run", "-l", lg, "--pattern=" + pt]
        if "fix" in mp:
            yl.append("fix: " + json.dumps(mp["fix"]))
            cmd.append("--rewrite=" + mp["fix"])
        return {
            "task_id": tid,
            "status": "valid",
            "rule_id": rid,
            "language": lg,
            "metavars": sorted(vs),
            "has_fix": "fix" in mp,
            "yaml_lines": yl,
            "sg_argv": cmd,
            "sg_ok": True,
        }

    def fn_check_crl_tmg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["curl_spec"], 210)
        if txt is None:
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
        if set(mp) != {"scheme", "host", "port", "ip", "path", "timeout"}:
            return u.inv(tid, "bad_input")
        sc, ho, po, ip, pa, tm = mp["scheme"], mp["host"], mp["port"], mp["ip"], mp["path"], mp["timeout"]
        if sc not in ("http", "https"):
            return u.inv(tid, "bad_input")
        hc = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        if len(ho) < 3 or len(ho) > 64 or ho.startswith(".") or ho.endswith(".") or ".." in ho:
            return u.inv(tid, "bad_input")
        lbs = ho.split(".")
        if len(lbs) < 2:
            return u.inv(tid, "bad_input")
        for lb in lbs:
            if not lb or len(lb) > 63 or lb[0] == "-" or lb[-1] == "-" or not set(lb).issubset(hc):
                return u.inv(tid, "bad_input")
        if not u.digits(po) or (len(po) > 1 and po[0] == "0") or not (1 <= int(po) <= 65535):
            return u.inv(tid, "bad_input")
        if not u.digits(tm) or (len(tm) > 1 and tm[0] == "0") or not (1 <= int(tm) <= 120):
            return u.inv(tid, "bad_input")
        qs = ip.split(".")
        if len(qs) != 4:
            return u.inv(tid, "bad_input")
        for q in qs:
            if not u.digits(q) or (len(q) > 1 and q[0] == "0") or int(q) > 255:
                return u.inv(tid, "bad_input")
        if len(pa) < 1 or len(pa) > 64 or not pa.startswith("/") or ".." in pa:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 33 or ord(c) > 126 for c in pa) or (set(pa) & set(";|&`$\"'\\")):
            return u.inv(tid, "bad_input")
        u_str = sc + "://" + ho + ":" + po + pa
        r_str = ho + ":" + po + ":" + ip
        wf = "dns=%{time_namelookup} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\\n"
        cmd = ["curl", "-sS", "-o", "/dev/null", "--max-time", tm, "--resolve", r_str, "-w", wf, "--", u_str]
        is_tls = sc == "https"
        return {
            "task_id": tid,
            "status": "valid",
            "url": u_str,
            "resolve_arg": r_str,
            "write_out": wf,
            "curl_argv": cmd,
            "tls_enabled": is_tls,
            "argv_ok": is_tls and (int(tm) <= 30),
        }

    def fn_check_dat_tz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["date_spec"], 210)
        if txt is None:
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
        if set(mp) != {"epoch", "tz", "fmt"}:
            return u.inv(tid, "bad_input")
        es, tz, fm = mp["epoch"], mp["tz"], mp["fmt"]
        if not u.digits(es) or (len(es) > 1 and es[0] == "0"):
            return u.inv(tid, "bad_input")
        ep = int(es)
        if ep < 0 or ep > 4102444800:
            return u.inv(tid, "bad_input")
        tz_c = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_+-/")
        if len(tz) < 3 or len(tz) > 40 or tz[0] in "/-" or tz.endswith("/") or ".." in tz or "//" in tz or not set(tz).issubset(tz_c):
            return u.inv(tid, "bad_input")
        if tz != "UTC":
            segs = tz.split("/")
            if len(segs) < 2 or len(segs) > 3 or any(not x or x[0] in "-." for x in segs):
                return u.inv(tid, "bad_input")
        fm_c = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789%:_ /.-+")
        if len(fm) < 2 or len(fm) > 32 or not fm.startswith("+") or not set(fm).issubset(fm_c):
            return u.inv(tid, "bad_input")
        ok_sp = set("YmdHMSFTzZuwj%")
        bad_sp = 0
        idx = 1
        while idx < len(fm):
            if fm[idx] == "%":
                if idx + 1 >= len(fm):
                    return u.inv(tid, "bad_input")
                ch = fm[idx + 1]
                if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch == "%"):
                    return u.inv(tid, "bad_input")
                if ch not in ok_sp:
                    bad_sp += 1
                idx += 2
            else:
                idx += 1
        return {
            "task_id": tid,
            "status": "valid",
            "epoch": ep,
            "tz": tz,
            "non_portable": bad_sp,
            "gnu_argv": ["env", "TZ=" + tz, "date", "-d", "@" + str(ep), fm],
            "bsd_argv": ["env", "TZ=" + tz, "date", "-r", str(ep), fm],
            "portable_ok": bad_sp == 0,
        }

    def fn_check_dif_pat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        fn = u.str_id(d["filename"], 48)
        b = u.str_id(d["before_raw"], 160)
        a = u.str_id(d["after_raw"], 160)
        ok_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-")
        if any(x is None for x in (fn, b, a)):
            return u.inv(tid, "bad_input")
        if fn[0] in "/-" or fn[-1] == "/" or "//" in fn or ".." in fn or not set(fn).issubset(ok_ch):
            return u.inv(tid, "bad_input")
        if any(part in ("", ".", "..") for part in fn.split("/")):
            return u.inv(tid, "bad_input")
        patch = list(difflib.unified_diff(b.split("|"), a.split("|"), fromfile="a/" + fn, tofile="b/" + fn, lineterm=""))
        hk = ad = dl = 0
        for ln in patch:
            if ln.startswith("@@ "):
                hk += 1
            elif ln.startswith("+") and not ln.startswith("+++"):
                ad += 1
            elif ln.startswith("-") and not ln.startswith("---"):
                dl += 1
        return {
            "task_id": tid,
            "status": "valid",
            "hunk_count": hk,
            "add_lines": ad,
            "del_lines": dl,
            "diff_lines": patch,
            "pat_ok": (ad + dl) > 0,
        }

    CHECK_FNS = {
        "sec-crontab-path-mail-lint": fn_check_crn_lnt,
        "sec-ctags-ast-grep-rule": fn_check_ast_grp,
        "sec-curl-timing-format-argv": fn_check_crl_tmg,
        "sec-date-tz-gnu-bsd-argv": fn_check_dat_tz,
        "sec-diff-patch-unified-gen": fn_check_dif_pat,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "du_tre": "sec-du-ncdu-tree-rollup",
        "env_sb": "sec-envsubst-strict-vars",
        "eth_st": "sec-ethtool-nic-stats-parse",
        "trp_sh": "sec-exit-code-trap-harness",
        "exp_pt": "sec-expect-pty-timeout-lint",
    }

    def fn_check_du_tre(tid, d, u):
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
        txt = u.str_id(d["du_raw"], 210)
        lim = u.int_in(d["cap_kb"], 1, 10**9)
        if txt is None or lim is None:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split("|")]
        if len(items) < 1 or len(items) > 15:
            return u.inv(tid, "bad_input")
        p_ok = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-")
        used = set()
        by_root = {}
        s_tot = s_rec = 0
        for it in items:
            ps = it.split()
            if len(ps) != 2:
                return u.inv(tid, "bad_input")
            num, pth = ps[0], ps[1]
            if not u.digits(num) or (len(num) > 1 and num[0] == "0"):
                return u.inv(tid, "bad_input")
            val = int(num)
            if val > 10**9:
                return u.inv(tid, "bad_input")
            if len(pth) < 1 or len(pth) > 48 or pth[0] in "/-" or pth[-1] == "/" or "//" in pth or ".." in pth:
                return u.inv(tid, "bad_input")
            if pth in used or not set(pth).issubset(p_ok):
                return u.inv(tid, "bad_input")
            parts = pth.split("/")
            if any(x in ("", ".", "..") for x in parts):
                return u.inv(tid, "bad_input")
            used.add(pth)
            s_tot += val
            rt = parts[0]
            by_root[rt] = by_root.get(rt, 0) + val
            if any(x.lower() in ("cache", "tmp", "logs") for x in parts):
                s_rec += val
        if s_tot == 0:
            return u.inv(tid, "bad_input")
        best_r = sorted(by_root.keys(), key=lambda r: (-by_root[r], r))[0]
        best_k = by_root[best_r]
        rem = s_tot - s_rec
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(items),
            "total_kb": s_tot,
            "top_subtree": best_r,
            "top_kb": best_k,
            "top_bps": rhe(best_k * 10000, s_tot),
            "reclaim_kb": s_rec,
            "after_kb": rem,
            "cap_ok": rem <= lim,
        }

    def fn_check_env_sb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tp = u.str_id(d["tpl_raw"], 210)
        ek = u.str_id(d["env_keys"], 140)
        if tp is None or ek is None:
            return u.inv(tid, "bad_input")
        ks = set()
        for item in ek.split("|"):
            k = item.strip()
            if not k or any(not (("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_") for c in k):
                return u.inv(tid, "bad_input")
            ks.add(k)
        up_v, lo_v = set(), set()
        p, lim = 0, len(tp)
        while p < lim:
            if tp[p] == "$":
                if p + 1 < lim and tp[p + 1] == "{":
                    q = tp.find("}", p + 2)
                    if q <= p + 2:
                        return u.inv(tid, "bad_input")
                    v = tp[p + 2:q]
                    (up_v if all(("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_" for c in v) else lo_v).add(v)
                    p = q + 1
                else:
                    q = p + 1
                    while q < lim and (tp[q].isalnum() or tp[q] == "_"):
                        q += 1
                    if q > p + 1:
                        v = tp[p + 1:q]
                        (up_v if all(("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_" for c in v) else lo_v).add(v)
                    p = q
            else:
                p += 1
        if not up_v:
            return u.inv(tid, "bad_input")
        al = sorted(up_v & ks)
        ub = sorted(up_v - ks)
        un = sorted(ks - up_v)
        return {
            "task_id": tid,
            "status": "valid",
            "allowlist_str": " ".join("${" + v + "}" for v in al),
            "allow_count": len(al),
            "unbound_vars": ub,
            "unused_env_keys": un,
            "preserved_count": len(lo_v),
            "env_ok": (not ub) and (not un),
        }

    def fn_check_eth_st(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["ethtool_raw"], 210)
        min_s = u.int_in(d["min_mb"], 10, 400000)
        if txt is None or min_s is None:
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
        must = {"iface", "speed", "duplex", "link", "rx_dropped", "tx_dropped"}
        all_k = must | {"rx_crc_errors", "rx_missed_errors", "tx_errors"}
        if not must.issubset(mp) or (set(mp) - all_k):
            return u.inv(tid, "bad_input")
        if_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")
        dev, sp, dp, lk = mp["iface"], mp["speed"], mp["duplex"], mp["link"]
        if len(dev) < 1 or len(dev) > 16 or dev.startswith("-") or not set(dev).issubset(if_ch):
            return u.inv(tid, "bad_input")
        if dp not in ("Full", "Half", "Unknown") or lk not in ("yes", "no"):
            return u.inv(tid, "bad_input")
        if sp == "Unknown":
            mb = 0
        elif sp.endswith("Mb/s"):
            b = sp[:-4]
            if not u.digits(b) or (len(b) > 1 and b[0] == "0") or int(b) < 10 or int(b) > 400000:
                return u.inv(tid, "bad_input")
            mb = int(b)
        elif sp.endswith("Gb/s"):
            b = sp[:-4]
            if not u.digits(b) or (len(b) > 1 and b[0] == "0") or int(b) < 1 or int(b) > 400:
                return u.inv(tid, "bad_input")
            mb = int(b) * 1000
        else:
            return u.inv(tid, "bad_input")
        vals = {}
        for k in ("rx_dropped", "tx_dropped", "rx_crc_errors", "rx_missed_errors", "tx_errors"):
            if k in mp:
                s = mp[k]
                if not u.digits(s) or (len(s) > 1 and s[0] == "0") or int(s) > 10**9:
                    return u.inv(tid, "bad_input")
                vals[k] = int(s)
            else:
                vals[k] = 0
        d_sum = vals["rx_dropped"] + vals["tx_dropped"]
        e_sum = vals["rx_crc_errors"] + vals["rx_missed_errors"] + vals["tx_errors"]
        l_up = lk == "yes"
        return {
            "task_id": tid,
            "status": "valid",
            "iface": dev,
            "speed_mb": mb,
            "link_up": l_up,
            "drop_total": d_sum,
            "err_total": e_sum,
            "nic_ok": l_up and (dp == "Full") and (mb >= min_s) and (d_sum == 0) and (e_sum == 0),
        }

    def fn_check_trp_sh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        sc = u.str_id(d["script_raw"], 210)
        if sc is None:
            return u.inv(tid, "bad_input")
        lines = [x.strip() for x in sc.split(";") if x.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        pf = tr = False
        pc = mc = na = 0
        for ln in lines:
            if ln.startswith("set ") and "pipefail" in ln:
                pf = True
            if ln.startswith("trap ") and "EXIT" in ln:
                tr = True
            if ("|" in ln) and ("||" not in ln):
                pc += 1
                if not pf:
                    mc += 1
            if ln.startswith("local ") and "$(" in ln:
                mc += 1
            if (" > " in ln) and (".tmp" not in ln) and ("/dev/null" not in ln):
                na += 1
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(lines),
            "pipe_count": pc,
            "masked_pipes": mc,
            "non_atomic_writes": na,
            "has_pipefail": pf,
            "has_exit_trap": tr,
            "sh_ok": (mc == 0) and (na == 0) and tr,
        }

    def fn_check_exp_pt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["expect_raw"], 210)
        lim = u.int_in(d["max_tmo"], 1, 3600)
        if txt is None or lim is None:
            return u.inv(tid, "bad_input")
        stmts = []
        for part in txt.split("|"):
            s = part.strip()
            if s and s[0] != "#":
                stmts.append(s)
        if len(stmts) < 1 or len(stmts) > 15:
            return u.inv(tid, "bad_input")
        if not any(s.startswith("spawn ") or s.startswith("expect ") or s == "expect" for s in stmts):
            return u.inv(tid, "bad_input")
        tm = 10
        eof_seen = False
        sec_cnt = 0
        armed = False
        for s in stmts:
            sl = s.lower()
            if s.startswith("set timeout "):
                rest = s[len("set timeout "):].strip()
                if rest == "-1":
                    tm = -1
                elif u.digits(rest) and (len(rest) == 1 or rest[0] != "0") and int(rest) <= 3600:
                    tm = int(rest)
                else:
                    return u.inv(tid, "bad_input")
                armed = False
                continue
            if any(tok.strip("{}") == "eof" for tok in sl.split()):
                eof_seen = True
            if s.startswith("send "):
                has_kw = ("password" in sl) or ("secret" in sl) or ("token" in sl)
                if (armed or has_kw) and ("$env(" not in s):
                    sec_cnt += 1
                armed = False
            elif s.startswith("expect ") or s == "expect":
                armed = any(w in sl for w in ("password", "passphrase", "token", "secret"))
            else:
                armed = False
        t_ok = (tm >= 1) and (tm <= lim)
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(stmts),
            "timeout_sec": tm,
            "has_eof": eof_seen,
            "secret_leaks": sec_cnt,
            "tmo_ok": t_ok,
            "pty_ok": t_ok and eof_seen and (sec_cnt == 0),
        }

    CHECK_FNS = {
        "sec-du-ncdu-tree-rollup": fn_check_du_tre,
        "sec-envsubst-strict-vars": fn_check_env_sb,
        "sec-ethtool-nic-stats-parse": fn_check_eth_st,
        "sec-exit-code-trap-harness": fn_check_trp_sh,
        "sec-expect-pty-timeout-lint": fn_check_exp_pt,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Recipient pubkey list + tar spec to streaming tar|age pipeline": "sec-age-encrypt-decrypt-argv",
  "ip neigh show / arp -an dump to MAC conflict & stale-entry JSON": "sec-arp-ndp-table-audit",
  "One-shot delayed job spec to valid POSIX at time & stdin job": "sec-at-batch-schedule-argv",
  "AWS resource query spec to read-only aws --query JMESPath cmd": "sec-aws-cli-query-jmespath",
  "Encoded binary/JWT/hex spec to safe xxd/base64/od CLI pipeline": "sec-base64-xxd-hex-decode",
  "ACME DNS-01 domain spec to authoritative NS TXT check loop": "sec-certbot-dns-check-argv",
  "CLI subcommand/flag JSON schema to valid scdoc man(1) source": "sec-cli-help-manpage-gen",
  "Before/after tokei JSON stats to language LOC delta table": "sec-cloc-tokei-diff-parse",
  "CMakePresets.json to inherits DAG, generator & binaryDir lint": "sec-cmake-preset-json-lint",
  "Key-value metrics spec to aligned POSIX printf & column script": "sec-column-printf-format",
  "Raw user/system crontab to PATH, % escape & redirection audit": "sec-crontab-path-mail-lint",
  "Code anti-pattern spec to valid ast-grep sg YAML/CLI rule": "sec-ctags-ast-grep-rule",
  "HTTP TLS/TTFB debug spec to curl -w timing & --resolve argv": "sec-curl-timing-format-argv",
  "Timestamp format & TZ spec to portable GNU/BSD date command": "sec-date-tz-gnu-bsd-argv",
  "Before & after config snippets to valid unified diff patch": "sec-diff-patch-unified-gen",
  "du -k / ncdu JSON export to largest subtree & reclaim report": "sec-du-ncdu-tree-rollup",
  "Nginx/config template + env keys to explicit envsubst var list": "sec-envsubst-strict-vars",
  "ethtool & ethtool -S dump to NIC link-speed & drop error card": "sec-ethtool-nic-stats-parse",
  "Deploy shell script to masked-pipe & non-atomic write audit": "sec-exit-code-trap-harness",
  "expect PTY automation script to timeout, eof & secret lint": "sec-expect-pty-timeout-lint"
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
