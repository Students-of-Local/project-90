#!/usr/bin/env python3
"""Deterministic renderer for sec-age-encrypt-decrypt-argv."""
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

    def fn_render_age_pip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["age_spec"], 210)
        if raw is None:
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
        if set(kv) != {"keys", "src", "out", "armor"}:
            return u.inv(tid, "bad_input")
        src, outp, arm = kv["src"], kv["out"], kv["armor"]
        if arm not in ("0", "1") or src == outp:
            return u.inv(tid, "bad_input")
        for pth in (src, outp):
            if not pth or len(pth) > 48 or pth[0] in "/-" or pth[-1] == "/" or "//" in pth or ".." in pth:
                return u.inv(tid, "bad_input")
            if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-") for c in pth):
                return u.inv(tid, "bad_input")
            if any(s in ("", ".", "..") for s in pth.split("/")):
                return u.inv(tid, "bad_input")
        raw_keys = [x.strip() for x in kv["keys"].split(",")]
        if not (1 <= len(raw_keys) <= 8) or any(not x or any(ord(c) < 33 or ord(c) > 126 for c in x) for x in raw_keys):
            return u.inv(tid, "bad_input")
        if len(set(raw_keys)) != len(raw_keys):
            return u.inv(tid, "bad_input")
        b32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
        good = []
        bad_cnt = 0
        for k in raw_keys:
            if k.startswith("age1") and 12 <= len(k) <= 62 and all(c in b32 for c in k[4:]):
                good.append(k)
            else:
                bad_cnt += 1
        armored = arm == "1"
        tar_argv = ["tar", "-cf", "-", "--", src]
        age_argv = []
        if bad_cnt == 0 and good:
            age_argv = ["age", "-e"]
            if armored:
                age_argv.append("-a")
            for k in good:
                age_argv.extend(["-r", k])
            age_argv.extend(["-o", outp])
        return {
            "task_id": tid,
            "status": "valid",
            "recipient_count": len(good),
            "bad_keys": bad_cnt,
            "armored": armored,
            "tar_argv": tar_argv,
            "age_argv": age_argv,
            "pip_ok": bad_cnt == 0 and len(good) > 0 and outp.endswith(".age"),
        }

    def fn_render_arp_tbl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["neigh_raw"], 210)
        ms = u.int_in(d["max_stale"], 0, 100)
        if raw is None or ms is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 15) or any(not r for r in rows):
            return u.inv(tid, "bad_input")
        states = {"REACHABLE", "STALE", "DELAY", "PROBE", "FAILED", "PERMANENT", "INCOMPLETE"}
        hex_c = "0123456789abcdefABCDEF"
        mac_to_ips = {}
        ip_to_macs = {}
        stale_n = 0
        for row in rows:
            toks = row.split()
            if len(toks) == 6 and toks[1] == "dev" and toks[3] == "lladdr":
                ip, iface, mac, st = toks[0], toks[2], toks[4], toks[5]
            elif len(toks) == 4 and toks[1] == "dev" and toks[3] in ("FAILED", "INCOMPLETE"):
                ip, iface, mac, st = toks[0], toks[2], None, toks[3]
            else:
                return u.inv(tid, "bad_input")
            if st not in states:
                return u.inv(tid, "bad_input")
            if not (1 <= len(iface) <= 16) or iface[0] == "-" or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._-") for c in iface):
                return u.inv(tid, "bad_input")
            # Validate IPv4 or compact IPv6
            if ":" in ip:
                if not (2 <= len(ip) <= 39) or ":::" in ip or ip.count("::") > 1 or any(c not in (hex_c + ":") for c in ip):
                    return u.inv(tid, "bad_input")
                if "::" in ip:
                    left, right = ip.split("::", 1)
                    lg = left.split(":") if left else []
                    rg = right.split(":") if right else []
                    grps = lg + rg
                    if len(grps) >= 8 or any(not (1 <= len(g) <= 4) for g in grps):
                        return u.inv(tid, "bad_input")
                else:
                    grps = ip.split(":")
                    if len(grps) != 8 or any(not (1 <= len(g) <= 4) for g in grps):
                        return u.inv(tid, "bad_input")
                ip_norm = ip.lower()
            else:
                octs = ip.split(".")
                if len(octs) != 4:
                    return u.inv(tid, "bad_input")
                for oc in octs:
                    if not u.digits(oc) or (len(oc) > 1 and oc[0] == "0") or int(oc) > 255:
                        return u.inv(tid, "bad_input")
                ip_norm = ip
            if mac is not None:
                mpts = mac.split(":")
                if len(mpts) != 6 or any(len(x) != 2 or any(c not in hex_c for c in x) for x in mpts):
                    return u.inv(tid, "bad_input")
                ml = mac.lower()
                mac_to_ips.setdefault(ml, set()).add(ip_norm)
                ip_to_macs.setdefault(ip_norm, set()).add(ml)
            if st in ("STALE", "FAILED", "INCOMPLETE"):
                stale_n += 1
        cmacs = sorted(m for m, ips in mac_to_ips.items() if len(ips) >= 2)
        cips = sorted(ip for ip, ms_set in ip_to_macs.items() if len(ms_set) >= 2)
        ccnt = len(cmacs) + len(cips)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(rows),
            "stale_count": stale_n,
            "conflict_macs": cmacs,
            "conflict_ips": cips,
            "conflict_count": ccnt,
            "arp_ok": ccnt == 0 and stale_n <= ms,
        }

    def fn_render_at_job(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["job_spec"], 210)
        if raw is None:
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
        if set(kv) != {"when", "queue", "cmd"}:
            return u.inv(tid, "bad_input")
        when, q, cmd = kv["when"], kv["queue"], kv["cmd"]
        if len(q) != 1 or not ("a" <= q <= "z"):
            return u.inv(tid, "bad_input")
        if not (1 <= len(cmd) <= 120) or any(ord(c) < 32 or ord(c) > 126 for c in cmd):
            return u.inv(tid, "bad_input")
        wtoks = when.split()
        if len(wtoks) == 4 and wtoks[0] == "now" and wtoks[1] == "+":
            ns, unit = wtoks[2], wtoks[3]
            if not u.digits(ns) or (len(ns) > 1 and ns[0] == "0") or unit not in ("minutes", "hours", "days"):
                return u.inv(tid, "bad_input")
            nval = int(ns)
            if not (1 <= nval <= 1440):
                return u.inv(tid, "bad_input")
            tkind = "relative"
            argv = ["at", "-q", q, "now", "+", str(nval), unit]
        elif len(wtoks) == 1 and len(wtoks[0]) == 5 and wtoks[0][2] == ":":
            hh, mm = wtoks[0][:2], wtoks[0][3:]
            if not (u.digits(hh) and u.digits(mm)) or not (0 <= int(hh) <= 23 and 0 <= int(mm) <= 59):
                return u.inv(tid, "bad_input")
            tkind = "clock"
            argv = ["at", "-q", q, wtoks[0]]
        elif len(wtoks) == 2 and len(wtoks[1]) == 5 and wtoks[1][2] == ":":
            dt = u.parse_date(wtoks[0])
            hh, mm = wtoks[1][:2], wtoks[1][3:]
            if dt is None or not (2020 <= dt.year <= 2099):
                return u.inv(tid, "bad_input")
            if not (u.digits(hh) and u.digits(mm)) or not (0 <= int(hh) <= 23 and 0 <= int(mm) <= 59):
                return u.inv(tid, "bad_input")
            tkind = "datetime"
            ts = f"{dt.year:04d}{dt.month:02d}{dt.day:02d}{hh}{mm}"
            argv = ["at", "-q", q, "-t", ts]
        else:
            return u.inv(tid, "bad_input")
        unsafe_toks = ("|", "&", "`", "$(", ">", "<", ";")
        safe = (not cmd.startswith("-")) and all(tok not in cmd for tok in unsafe_toks)
        return {
            "task_id": tid,
            "status": "valid",
            "time_kind": tkind,
            "queue": q,
            "at_argv": argv,
            "stdin_job": cmd if safe else "",
            "shell_safe": safe,
            "job_ok": safe and len(cmd) <= 100,
        }

    def fn_render_aws_jms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["aws_spec"], 210)
        if raw is None:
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
        if set(kv) != {"svc", "op", "reg", "query", "out"}:
            return u.inv(tid, "bad_input")
        svc, op, reg, qry, outm = kv["svc"], kv["op"], kv["reg"], kv["query"], kv["out"]
        if not (2 <= len(svc) <= 24) or not ("a" <= svc[0] <= "z") or svc[-1] == "-" or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in svc):
            return u.inv(tid, "bad_input")
        if not (3 <= len(op) <= 48) or not ("a" <= op[0] <= "z") or op[-1] == "-" or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in op):
            return u.inv(tid, "bad_input")
        dirs = {"north", "south", "east", "west", "central", "northeast", "northwest", "southeast", "southwest"}
        rpts = reg.split("-")
        if len(rpts) == 3:
            ok_r = len(rpts[0]) == 2 and all("a" <= c <= "z" for c in rpts[0]) and rpts[1] in dirs and len(rpts[2]) == 1 and "1" <= rpts[2] <= "9"
        elif len(rpts) == 4:
            ok_r = len(rpts[0]) == 2 and all("a" <= c <= "z" for c in rpts[0]) and rpts[1] in ("gov", "iso") and rpts[2] in dirs and len(rpts[3]) == 1 and "1" <= rpts[3] <= "9"
        else:
            ok_r = False
        if not ok_r or outm not in ("json", "text", "table"):
            return u.inv(tid, "bad_input")
        if not (1 <= len(qry) <= 80) or qry[0] == "-" or any(ord(c) < 32 or ord(c) > 126 for c in qry):
            return u.inv(tid, "bad_input")
        if any(c in qry for c in (";", "|", "&", "`", "$", '"', "'")):
            return u.inv(tid, "bad_input")
        bd = pd = max_bd = 0
        for c in qry:
            if c == "[":
                bd += 1
                if bd > max_bd:
                    max_bd = bd
            elif c == "]":
                bd -= 1
                if bd < 0:
                    return u.inv(tid, "bad_input")
            elif c == "(":
                pd += 1
            elif c == ")":
                pd -= 1
                if pd < 0:
                    return u.inv(tid, "bad_input")
        if bd != 0 or pd != 0:
            return u.inv(tid, "bad_input")
        ro = op.startswith(("describe-", "list-", "get-", "head-"))
        argv = ["aws", svc, op, "--region", reg, "--no-cli-pager", f"--output={outm}", "--query", qry] if ro else []
        return {
            "task_id": tid,
            "status": "valid",
            "service": svc,
            "operation": op,
            "bracket_depth": max_bd,
            "is_readonly": ro,
            "aws_argv": argv,
            "cmd_ok": ro,
        }

    def fn_render_b64_hex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["enc_spec"], 200)
        if raw is None:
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
        if set(kv) != {"fmt", "data", "out"}:
            return u.inv(tid, "bad_input")
        fmt, data, outf = kv["fmt"], kv["data"], kv["out"]
        if fmt not in ("hex", "b64", "b64url"):
            return u.inv(tid, "bad_input")
        if not outf or len(outf) > 48 or outf[0] in "/-" or outf[-1] == "/" or "//" in outf or ".." in outf:
            return u.inv(tid, "bad_input")
        if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-") for c in outf):
            return u.inv(tid, "bad_input")
        if any(seg in ("", ".", "..") for seg in outf.split("/")):
            return u.inv(tid, "bad_input")
        pad_need = 0
        if fmt == "hex":
            if len(data) % 2 != 0 or any(c not in "0123456789abcdefABCDEF" for c in data):
                return u.inv(tid, "bad_input")
            dec_b = len(data) // 2
            stages = [["xxd", "-r", "-p", "-", outf]]
        elif fmt == "b64":
            alf = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
            if len(data) % 4 != 0:
                return u.inv(tid, "bad_input")
            pad = 2 if data.endswith("==") else (1 if data.endswith("=") else 0)
            core = data[:-pad] if pad else data
            if any(c not in alf for c in core):
                return u.inv(tid, "bad_input")
            dec_b = (len(data) // 4) * 3 - pad
            stages = [["base64", "-d", "-o", outf]]
        else:
            alf = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
            if any(c not in alf for c in data) or len(data) % 4 == 1:
                return u.inv(tid, "bad_input")
            pad_need = (4 - (len(data) % 4)) % 4
            dec_b = ((len(data) + pad_need) // 4) * 3 - pad_need
            stages = [["tr", "--", "-_", "+/"]]
            if pad_need > 0:
                stages.append(["sed", "-e", "$s/$/" + ("=" * pad_need) + "/"])
            stages.append(["base64", "-d", "-o", outf])
        return {
            "task_id": tid,
            "status": "valid",
            "fmt": fmt,
            "in_len": len(data),
            "decoded_bytes": dec_b,
            "padding_needed": pad_need,
            "pipeline_stages": stages,
            "dec_ok": dec_b > 0,
        }

    RENDER_FNS = {
        "sec-age-encrypt-decrypt-argv": fn_render_age_pip,
        "sec-arp-ndp-table-audit": fn_render_arp_tbl,
        "sec-at-batch-schedule-argv": fn_render_at_job,
        "sec-aws-cli-query-jmespath": fn_render_aws_jms,
        "sec-base64-xxd-hex-decode": fn_render_b64_hex,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "dns_chk": "sec-certbot-dns-check-argv",
        "man_gen": "sec-cli-help-manpage-gen",
        "tok_dif": "sec-cloc-tokei-diff-parse",
        "cmk_pre": "sec-cmake-preset-json-lint",
        "col_fmt": "sec-column-printf-format",
    }

    def fn_render_dns_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["dns_spec"], 210)
        if raw is None:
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
        if set(kv) != {"domain", "ns", "token", "max_ttl"}:
            return u.inv(tid, "bad_input")
        dom, ns_s, tok, ttl_s = kv["domain"], kv["ns"], kv["token"], kv["max_ttl"]
        if not u.digits(ttl_s) or (len(ttl_s) > 1 and ttl_s[0] == "0"):
            return u.inv(tid, "bad_input")
        ttl = int(ttl_s)
        if not (1 <= ttl <= 86400):
            return u.inv(tid, "bad_input")
        if not (16 <= len(tok) <= 64) or tok[0] == "-" or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in tok):
            return u.inv(tid, "bad_input")
        ns_list = [x.strip() for x in ns_s.split(",")]
        if not (1 <= len(ns_list) <= 6) or len(set(ns_list)) != len(ns_list):
            return u.inv(tid, "bad_input")
        for host in [dom] + ns_list:
            if not (3 <= len(host) <= 64) or host[0] in ".-" or host[-1] in ".-" or ".." in host:
                return u.inv(tid, "bad_input")
            lbls = host.split(".")
            if len(lbls) < 2:
                return u.inv(tid, "bad_input")
            for lb in lbls:
                if not (1 <= len(lb) <= 63) or lb[0] == "-" or lb[-1] == "-":
                    return u.inv(tid, "bad_input")
                if any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in lb):
                    return u.inv(tid, "bad_input")
        rec = "_acme-challenge." + dom
        argvs = [["dig", "+short", "+norecurse", "@" + h, rec, "TXT"] for h in ns_list]
        ttl_ok = ttl <= 300
        return {
            "task_id": tid,
            "status": "valid",
            "record_name": rec,
            "ns_count": len(ns_list),
            "dig_argvs": argvs,
            "ttl_ok": ttl_ok,
            "dns_ok": len(ns_list) >= 2 and ttl_ok,
        }

    def fn_render_man_gen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cli_spec"], 210)
        if raw is None:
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
        if set(kv) != {"name", "sec", "desc", "cmds", "flags"}:
            return u.inv(tid, "bad_input")
        nm, sc, desc = kv["name"], kv["sec"], kv["desc"]
        if not (2 <= len(nm) <= 24) or not ("a" <= nm[0] <= "z") or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in nm):
            return u.inv(tid, "bad_input")
        if len(sc) != 1 or not ("1" <= sc <= "8"):
            return u.inv(tid, "bad_input")
        sec_i = int(sc)
        if not (3 <= len(desc) <= 60) or any(ord(c) < 32 or ord(c) > 126 for c in desc):
            return u.inv(tid, "bad_input")
        cmds = []
        seen_c = set()
        for it in kv["cmds"].split("|"):
            if "~" not in it:
                return u.inv(tid, "bad_input")
            cn, ch = it.split("~", 1)
            cn, ch = cn.strip(), ch.strip()
            if not (1 <= len(cn) <= 24) or not ("a" <= cn[0] <= "z") or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in cn):
                return u.inv(tid, "bad_input")
            if cn in seen_c or any(ord(c) < 32 or ord(c) > 126 for c in ch):
                return u.inv(tid, "bad_input")
            seen_c.add(cn)
            cmds.append((cn, ch))
        if not (1 <= len(cmds) <= 8):
            return u.inv(tid, "bad_input")
        flags = []
        seen_f = set()
        for it in kv["flags"].split("|"):
            if "~" not in it:
                return u.inv(tid, "bad_input")
            fn, fh = it.split("~", 1)
            fn, fh = fn.strip(), fh.strip()
            if not (2 <= len(fn) <= 24) or fn[0] != "-" or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c == "-") for c in fn[1:]):
                return u.inv(tid, "bad_input")
            if fn in seen_f or any(ord(c) < 32 or ord(c) > 126 for c in fh):
                return u.inv(tid, "bad_input")
            seen_f.add(fn)
            flags.append((fn, fh))
        if not (1 <= len(flags) <= 8):
            return u.inv(tid, "bad_input")
        miss_d = sum(1 for _, h in cmds if not h) + sum(1 for _, h in flags if not h)
        lines = [f"{nm.upper()}({sec_i})", "# NAME", f"{nm} - {desc}", "# COMMANDS"]
        for cn, ch in cmds:
            lines.append(f"*{cn}* - {ch if ch else 'TBD'}")
        lines.append("# OPTIONS")
        for fn, fh in flags:
            lines.append(f"*{fn}* - {fh if fh else 'TBD'}")
        return {
            "task_id": tid,
            "status": "valid",
            "cmd_count": len(cmds),
            "flag_count": len(flags),
            "missing_desc": miss_d,
            "scdoc_lines": lines,
            "man_ok": miss_d == 0 and sec_i == 1,
        }

    def fn_render_tok_dif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        braw = u.str_id(d["before_stats"], 200)
        araw = u.str_id(d["after_stats"], 200)
        if braw is None or araw is None:
            return u.inv(tid, "bad_input")
        parsed = []
        for src in (braw, araw):
            mp = {}
            segs = [s.strip() for s in src.split("|")]
            if not (1 <= len(segs) <= 10):
                return u.inv(tid, "bad_input")
            for s in segs:
                if "=" not in s:
                    return u.inv(tid, "bad_input")
                lg, nums = s.split("=", 1)
                lg, nums = lg.strip(), nums.strip()
                if not (1 <= len(lg) <= 20) or lg in mp or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_+#.-") for c in lg):
                    return u.inv(tid, "bad_input")
                npts = nums.split(",")
                if len(npts) != 3:
                    return u.inv(tid, "bad_input")
                vals = []
                for np in npts:
                    np = np.strip()
                    if not u.digits(np) or (len(np) > 1 and np[0] == "0") or int(np) > 10**7:
                        return u.inv(tid, "bad_input")
                    vals.append(int(np))
                mp[lg] = vals[0]
            parsed.append(mp)
        bef, aft = parsed
        all_l = sorted(set(bef) | set(aft))
        deltas = []
        churn = 0
        for lg in all_l:
            dl = aft.get(lg, 0) - bef.get(lg, 0)
            deltas.append(f"{lg} {dl:+d}")
            churn += abs(dl)
        tb = sum(bef.values())
        ta = sum(aft.values())
        return {
            "task_id": tid,
            "status": "valid",
            "lang_count": len(all_l),
            "total_before": tb,
            "total_after": ta,
            "net_loc": ta - tb,
            "churn_loc": churn,
            "added_langs": sorted(set(aft) - set(bef)),
            "removed_langs": sorted(set(bef) - set(aft)),
            "lang_deltas": deltas,
        }

    def fn_render_cmk_pre(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["presets_raw"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split(";")]
        if not (1 <= len(recs) <= 12):
            return u.inv(tid, "bad_input")
        presets = {}
        order = []
        for r in recs:
            flds = [f.strip() for f in r.split("|")]
            if len(flds) != 4:
                return u.inv(tid, "bad_input")
            nm, gen, bdir, inh = flds
            if not (1 <= len(nm) <= 32) or nm[0] == "-" or nm in presets:
                return u.inv(tid, "bad_input")
            if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in nm):
                return u.inv(tid, "bad_input")
            if not gen or any(ord(c) < 32 or ord(c) > 126 for c in gen):
                return u.inv(tid, "bad_input")
            if not bdir or any(ord(c) < 32 or ord(c) > 126 for c in bdir):
                return u.inv(tid, "bad_input")
            if not inh:
                return u.inv(tid, "bad_input")
            pars = [] if inh == "-" else [p.strip() for p in inh.split(",")]
            if any(not p or p[0] == "-" or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in p) for p in pars):
                return u.inv(tid, "bad_input")
            presets[nm] = (gen, bdir, pars)
            order.append(nm)
        unk = sorted({p for _, _, ps in presets.values() for p in ps if p not in presets})
        color = {nm: 0 for nm in presets}
        has_cyc = False
        for start in order:
            if color[start] != 0:
                continue
            stk = [(start, 0)]
            while stk:
                node, idx = stk[-1]
                if idx == 0:
                    color[node] = 1
                pars = [p for p in presets[node][2] if p in presets]
                if idx < len(pars):
                    stk[-1] = (node, idx + 1)
                    nxt = pars[idx]
                    if color[nxt] == 1:
                        has_cyc = True
                    elif color[nxt] == 0:
                        stk.append((nxt, 0))
                else:
                    color[node] = 2
                    stk.pop()
        valid_gens = {"Ninja", "Unix Makefiles", "Xcode", "NMake Makefiles"}
        bad_gen = 0
        bad_bin = 0
        for nm in order:
            # Resolve effective generator and binaryDir via DFS in inherits order (avoiding cycles)
            seen = set()
            q = [nm]
            eff_g = "-"
            eff_b = "-"
            while q:
                cur = q.pop(0)
                if cur in seen or cur not in presets:
                    continue
                seen.add(cur)
                g, b, ps = presets[cur]
                if eff_g == "-" and g != "-":
                    eff_g = g
                if eff_b == "-" and b != "-":
                    eff_b = b
                for p in ps:
                    if p not in seen:
                        q.append(p)
            if eff_g not in valid_gens:
                bad_gen += 1
            bcheck = eff_b[len("${sourceDir}/"):] if eff_b.startswith("${sourceDir}/") else eff_b
            b_ok = (
                eff_b != "-"
                and 1 <= len(bcheck) <= 48
                and bcheck[0] not in "/-"
                and bcheck[-1] != "/"
                and "//" not in bcheck
                and ".." not in bcheck
                and all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-" for c in bcheck)
                and all(s not in ("", ".", "..") for s in bcheck.split("/"))
            )
            if not b_ok:
                bad_bin += 1
        return {
            "task_id": tid,
            "status": "valid",
            "preset_count": len(order),
            "unknown_parents": unk,
            "has_cycle": has_cyc,
            "bad_gen": bad_gen,
            "bad_bindir": bad_bin,
            "pre_ok": (not has_cyc) and (len(unk) == 0) and bad_gen == 0 and bad_bin == 0,
        }

    def fn_render_col_fmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["metrics_raw"], 200)
        cap = u.int_in(d["line_cap"], 20, 200)
        if raw is None or cap is None:
            return u.inv(tid, "bad_input")
        rows = []
        seen = set()
        for seg in raw.split("|"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not (1 <= len(k) <= 32) or k[0] == "-" or k in seen:
                return u.inv(tid, "bad_input")
            if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._-") for c in k):
                return u.inv(tid, "bad_input")
            if not (1 <= len(v) <= 48) or any(ord(c) < 32 or ord(c) > 126 for c in v):
                return u.inv(tid, "bad_input")
            if any(c in v for c in ("%", "\\", '"', "'")):
                return u.inv(tid, "bad_input")
            seen.add(k)
            rows.append((k, v))
        if not (1 <= len(rows) <= 15):
            return u.inv(tid, "bad_input")
        kw = max(len(k) for k, _ in rows)
        vw = max(len(v) for _, v in rows)
        lw = kw + 2 + vw
        pfmt = f"%-{kw}s  %{vw}s\\n"
        argv = ["printf", "--", pfmt]
        for k, v in rows:
            argv.extend([k, v])
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": len(rows),
            "key_width": kw,
            "val_width": vw,
            "line_width": lw,
            "printf_fmt": pfmt,
            "printf_argv": argv,
            "fmt_ok": lw <= cap,
        }

    RENDER_FNS = {
        "sec-certbot-dns-check-argv": fn_render_dns_chk,
        "sec-cli-help-manpage-gen": fn_render_man_gen,
        "sec-cloc-tokei-diff-parse": fn_render_tok_dif,
        "sec-cmake-preset-json-lint": fn_render_cmk_pre,
        "sec-column-printf-format": fn_render_col_fmt,
    }
    return RENDER_FNS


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

    def fn_render_crn_lnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["crontab_raw"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        has_path = False
        has_mailto = False
        jobs = 0
        pct_bad = 0
        unred = 0
        macros = {"@reboot", "@yearly", "@annually", "@monthly", "@weekly", "@daily", "@hourly"}
        for ln in raw.split("|"):
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            if "=" in s and not s[0].isdigit() and s[0] not in "*@":
                k = s.split("=", 1)[0].strip()
                if k == "PATH":
                    has_path = True
                elif k == "MAILTO":
                    has_mailto = True
                continue
            toks = s.split()
            if toks[0] in macros:
                if len(toks) < 2:
                    return u.inv(tid, "bad_input")
                cmd = " ".join(toks[1:])
            else:
                if len(toks) < 6:
                    return u.inv(tid, "bad_input")
                cmd = " ".join(toks[5:])
            jobs += 1
            i = 0
            while i < len(cmd):
                if cmd[i] == "%":
                    if i == 0 or cmd[i - 1] != "\\":
                        pct_bad += 1
                i += 1
            if ">" not in cmd:
                unred += 1
        if jobs == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "job_count": jobs,
            "has_path": has_path,
            "has_mailto": has_mailto,
            "unescaped_pct": pct_bad,
            "unred_jobs": unred,
            "crn_ok": has_path and pct_bad == 0 and unred == 0,
        }

    def fn_render_ast_grp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["rule_spec"], 200)
        if raw is None:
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
        if not {"id", "lang", "sev", "pat"}.issubset(kv) or not set(kv).issubset({"id", "lang", "sev", "pat", "fix"}):
            return u.inv(tid, "bad_input")
        rid, lang, sev, pat = kv["id"], kv["lang"], kv["sev"], kv["pat"]
        if not (3 <= len(rid) <= 48 and "a" <= rid[0] <= "z" and all(("a" <= c <= "z") or ("0" <= c <= "9") or c == "-" for c in rid)):
            return u.inv(tid, "bad_input")
        if lang not in ("python", "javascript", "typescript", "rust", "go", "c", "cpp", "java"):
            return u.inv(tid, "bad_input")
        if sev not in ("error", "warning", "info", "hint"):
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) > 126 for c in pat):
            return u.inv(tid, "bad_input")
        if "fix" in kv and any(ord(c) < 32 or ord(c) > 126 for c in kv["fix"]):
            return u.inv(tid, "bad_input")
        mvars = set()
        i, n = 0, len(pat)
        while i < n:
            if pat[i] == "$":
                j = i + 1
                while j < n and pat[j] == "$":
                    j += 1
                k0 = j
                while k0 < n and (("A" <= pat[k0] <= "Z") or ("0" <= pat[k0] <= "9") or pat[k0] == "_"):
                    k0 += 1
                if k0 > j:
                    mvars.add(pat[i:k0])
                i = k0
            else:
                i += 1
        if not mvars:
            return u.inv(tid, "bad_input")
        yaml_lines = [
            f"id: {rid}",
            f"language: {lang}",
            f"severity: {sev}",
            "rule:",
            f"  pattern: {json.dumps(pat)}",
        ]
        argv = ["sg", "run", "-l", lang, f"--pattern={pat}"]
        if "fix" in kv:
            yaml_lines.append(f"fix: {json.dumps(kv['fix'])}")
            argv.append(f"--rewrite={kv['fix']}")
        return {
            "task_id": tid,
            "status": "valid",
            "rule_id": rid,
            "language": lang,
            "metavars": sorted(mvars),
            "has_fix": "fix" in kv,
            "yaml_lines": yaml_lines,
            "sg_argv": argv,
            "sg_ok": True,
        }

    def fn_render_crl_tmg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["curl_spec"], 210)
        if raw is None:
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
        if set(kv) != {"scheme", "host", "port", "ip", "path", "timeout"}:
            return u.inv(tid, "bad_input")
        sch, host, ps, ip, pth, ts = kv["scheme"], kv["host"], kv["port"], kv["ip"], kv["path"], kv["timeout"]
        if sch not in ("http", "https"):
            return u.inv(tid, "bad_input")
        if not (3 <= len(host) <= 64) or host[0] in ".-" or host[-1] in ".-" or ".." in host:
            return u.inv(tid, "bad_input")
        lbls = host.split(".")
        if len(lbls) < 2 or any(not (1 <= len(lb) <= 63) or lb[0] == "-" or lb[-1] == "-" or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in lb) for lb in lbls):
            return u.inv(tid, "bad_input")
        if not u.digits(ps) or (len(ps) > 1 and ps[0] == "0"):
            return u.inv(tid, "bad_input")
        port = int(ps)
        if not (1 <= port <= 65535):
            return u.inv(tid, "bad_input")
        octs = ip.split(".")
        if len(octs) != 4 or any(not u.digits(oc) or (len(oc) > 1 and oc[0] == "0") or int(oc) > 255 for oc in octs):
            return u.inv(tid, "bad_input")
        if not (1 <= len(pth) <= 64) or pth[0] != "/" or ".." in pth or any(ord(c) < 33 or ord(c) > 126 for c in pth):
            return u.inv(tid, "bad_input")
        if any(c in pth for c in (";", "|", "&", "`", "$", '"', "'", "\\")):
            return u.inv(tid, "bad_input")
        if not u.digits(ts) or (len(ts) > 1 and ts[0] == "0"):
            return u.inv(tid, "bad_input")
        tmo = int(ts)
        if not (1 <= tmo <= 120):
            return u.inv(tid, "bad_input")
        url = f"{sch}://{host}:{port}{pth}"
        res = f"{host}:{port}:{ip}"
        wout = "dns=%{time_namelookup} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\\n"
        argv = ["curl", "-sS", "-o", "/dev/null", "--max-time", str(tmo), "--resolve", res, "-w", wout, "--", url]
        tls_on = sch == "https"
        return {
            "task_id": tid,
            "status": "valid",
            "url": url,
            "resolve_arg": res,
            "write_out": wout,
            "curl_argv": argv,
            "tls_enabled": tls_on,
            "argv_ok": tls_on and tmo <= 30,
        }

    def fn_render_dat_tz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["date_spec"], 210)
        if raw is None:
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
        if set(kv) != {"epoch", "tz", "fmt"}:
            return u.inv(tid, "bad_input")
        es, tz, fmt = kv["epoch"], kv["tz"], kv["fmt"]
        if not u.digits(es) or (len(es) > 1 and es[0] == "0"):
            return u.inv(tid, "bad_input")
        ep = int(es)
        if not (0 <= ep <= 4102444800):
            return u.inv(tid, "bad_input")
        if not (3 <= len(tz) <= 40) or tz[0] in "/-" or tz[-1] == "/" or ".." in tz or "//" in tz:
            return u.inv(tid, "bad_input")
        if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_+-/") for c in tz):
            return u.inv(tid, "bad_input")
        tparts = tz.split("/")
        if tz != "UTC":
            if not (2 <= len(tparts) <= 3) or any(not tp or tp[0] in "-." for tp in tparts):
                return u.inv(tid, "bad_input")
        if not (2 <= len(fmt) <= 32) or fmt[0] != "+":
            return u.inv(tid, "bad_input")
        if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "%:_ /.-+") for c in fmt):
            return u.inv(tid, "bad_input")
        port_specs = "YmdHMSFTzZuwj%"
        non_p = 0
        i, n = 1, len(fmt)
        while i < n:
            if fmt[i] == "%":
                if i + 1 >= n:
                    return u.inv(tid, "bad_input")
                nx = fmt[i + 1]
                if not (("a" <= nx <= "z") or ("A" <= nx <= "Z") or nx == "%"):
                    return u.inv(tid, "bad_input")
                if nx not in port_specs:
                    non_p += 1
                i += 2
            else:
                i += 1
        gnu = ["env", f"TZ={tz}", "date", "-d", f"@{ep}", fmt]
        bsd = ["env", f"TZ={tz}", "date", "-r", str(ep), fmt]
        return {
            "task_id": tid,
            "status": "valid",
            "epoch": ep,
            "tz": tz,
            "non_portable": non_p,
            "gnu_argv": gnu,
            "bsd_argv": bsd,
            "portable_ok": non_p == 0,
        }

    def fn_render_dif_pat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.str_id(d["filename"], 48)
        bef = u.str_id(d["before_raw"], 160)
        aft = u.str_id(d["after_raw"], 160)
        if None in (fn, bef, aft):
            return u.inv(tid, "bad_input")
        if fn[0] in "/-" or fn[-1] == "/" or "//" in fn or ".." in fn:
            return u.inv(tid, "bad_input")
        if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-") for c in fn):
            return u.inv(tid, "bad_input")
        if any(seg in ("", ".", "..") for seg in fn.split("/")):
            return u.inv(tid, "bad_input")
        blines = bef.split("|")
        alines = aft.split("|")
        diff = list(difflib.unified_diff(blines, alines, fromfile=f"a/{fn}", tofile=f"b/{fn}", lineterm=""))
        hunks = sum(1 for ln in diff if ln.startswith("@@ "))
        adds = sum(1 for ln in diff if ln.startswith("+") and not ln.startswith("+++"))
        dels = sum(1 for ln in diff if ln.startswith("-") and not ln.startswith("---"))
        return {
            "task_id": tid,
            "status": "valid",
            "hunk_count": hunks,
            "add_lines": adds,
            "del_lines": dels,
            "diff_lines": diff,
            "pat_ok": (adds + dels) > 0,
        }

    RENDER_FNS = {
        "sec-crontab-path-mail-lint": fn_render_crn_lnt,
        "sec-ctags-ast-grep-rule": fn_render_ast_grp,
        "sec-curl-timing-format-argv": fn_render_crl_tmg,
        "sec-date-tz-gnu-bsd-argv": fn_render_dat_tz,
        "sec-diff-patch-unified-gen": fn_render_dif_pat,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "du_tre": "sec-du-ncdu-tree-rollup",
        "env_sb": "sec-envsubst-strict-vars",
        "eth_st": "sec-ethtool-nic-stats-parse",
        "trp_sh": "sec-exit-code-trap-harness",
        "exp_pt": "sec-expect-pty-timeout-lint",
    }

    def fn_render_du_tre(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["du_raw"], 210)
        cap = u.int_in(d["cap_kb"], 1, 10**9)
        if raw is None or cap is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 15):
            return u.inv(tid, "bad_input")
        seen = set()
        subs = {}
        tot = 0
        rec = 0
        for row in rows:
            toks = row.split()
            if len(toks) != 2:
                return u.inv(tid, "bad_input")
            ks, pth = toks[0], toks[1]
            if not u.digits(ks) or (len(ks) > 1 and ks[0] == "0"):
                return u.inv(tid, "bad_input")
            kb = int(ks)
            if kb > 10**9:
                return u.inv(tid, "bad_input")
            if not (1 <= len(pth) <= 48) or pth[0] in "/-" or pth[-1] == "/" or "//" in pth or ".." in pth or pth in seen:
                return u.inv(tid, "bad_input")
            if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-") for c in pth):
                return u.inv(tid, "bad_input")
            segs = pth.split("/")
            if any(s in ("", ".", "..") for s in segs):
                return u.inv(tid, "bad_input")
            seen.add(pth)
            tot += kb
            subs[segs[0]] = subs.get(segs[0], 0) + kb
            if any(s.lower() in ("cache", "tmp", "logs") for s in segs):
                rec += kb
        if tot <= 0:
            return u.inv(tid, "bad_input")
        top_s = min(subs, key=lambda x: (-subs[x], x))
        top_k = subs[top_s]
        aft = tot - rec
        tbps = u.div_he(top_k * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(rows),
            "total_kb": tot,
            "top_subtree": top_s,
            "top_kb": top_k,
            "top_bps": tbps,
            "reclaim_kb": rec,
            "after_kb": aft,
            "cap_ok": aft <= cap,
        }

    def fn_render_env_sb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tpl = u.str_id(d["tpl_raw"], 210)
        eks = u.str_id(d["env_keys"], 140)
        if tpl is None or eks is None:
            return u.inv(tid, "bad_input")
        env_set = set()
        for k in eks.split("|"):
            k = k.strip()
            if not k or any(not (("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_") for c in k):
                return u.inv(tid, "bad_input")
            env_set.add(k)
        tpl_upper = set()
        tpl_lower = set()
        i, n = 0, len(tpl)
        while i < n:
            if tpl[i] == "$":
                if i + 1 < n and tpl[i + 1] == "{":
                    j = tpl.find("}", i + 2)
                    if j < 0:
                        return u.inv(tid, "bad_input")
                    vn = tpl[i + 2:j]
                    if not vn:
                        return u.inv(tid, "bad_input")
                    if all(("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_" for c in vn):
                        tpl_upper.add(vn)
                    else:
                        tpl_lower.add(vn)
                    i = j + 1
                else:
                    j = i + 1
                    while j < n and (tpl[j].isalnum() or tpl[j] == "_"):
                        j += 1
                    if j > i + 1:
                        vn = tpl[i + 1:j]
                        if all(("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_" for c in vn):
                            tpl_upper.add(vn)
                        else:
                            tpl_lower.add(vn)
                    i = j
            else:
                i += 1
        if not tpl_upper:
            return u.inv(tid, "bad_input")
        allow = sorted(tpl_upper & env_set)
        unbound = sorted(tpl_upper - env_set)
        unused = sorted(env_set - tpl_upper)
        allow_str = " ".join(f"${{{v}}}" for v in allow)
        return {
            "task_id": tid,
            "status": "valid",
            "allowlist_str": allow_str,
            "allow_count": len(allow),
            "unbound_vars": unbound,
            "unused_env_keys": unused,
            "preserved_count": len(tpl_lower),
            "env_ok": len(unbound) == 0 and len(unused) == 0,
        }

    def fn_render_eth_st(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["ethtool_raw"], 210)
        mm = u.int_in(d["min_mb"], 10, 400000)
        if raw is None or mm is None:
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
        req_k = {"iface", "speed", "duplex", "link", "rx_dropped", "tx_dropped"}
        opt_k = {"rx_crc_errors", "rx_missed_errors", "tx_errors"}
        if not req_k.issubset(kv) or not set(kv).issubset(req_k | opt_k):
            return u.inv(tid, "bad_input")
        ifc, spd, dup, lnk = kv["iface"], kv["speed"], kv["duplex"], kv["link"]
        if not (1 <= len(ifc) <= 16) or ifc[0] == "-" or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._-") for c in ifc):
            return u.inv(tid, "bad_input")
        if spd == "Unknown":
            spd_mb = 0
        elif spd.endswith("Mb/s"):
            num = spd[:-4]
            if not u.digits(num) or (len(num) > 1 and num[0] == "0") or not (10 <= int(num) <= 400000):
                return u.inv(tid, "bad_input")
            spd_mb = int(num)
        elif spd.endswith("Gb/s"):
            num = spd[:-4]
            if not u.digits(num) or (len(num) > 1 and num[0] == "0") or not (1 <= int(num) <= 400):
                return u.inv(tid, "bad_input")
            spd_mb = int(num) * 1000
        else:
            return u.inv(tid, "bad_input")
        if dup not in ("Full", "Half", "Unknown") or lnk not in ("yes", "no"):
            return u.inv(tid, "bad_input")
        nums = {}
        for ck in ("rx_dropped", "tx_dropped", "rx_crc_errors", "rx_missed_errors", "tx_errors"):
            if ck in kv:
                vs = kv[ck]
                if not u.digits(vs) or (len(vs) > 1 and vs[0] == "0") or int(vs) > 10**9:
                    return u.inv(tid, "bad_input")
                nums[ck] = int(vs)
            else:
                nums[ck] = 0
        drp = nums["rx_dropped"] + nums["tx_dropped"]
        err = nums["rx_crc_errors"] + nums["rx_missed_errors"] + nums["tx_errors"]
        up = lnk == "yes"
        return {
            "task_id": tid,
            "status": "valid",
            "iface": ifc,
            "speed_mb": spd_mb,
            "link_up": up,
            "drop_total": drp,
            "err_total": err,
            "nic_ok": up and dup == "Full" and spd_mb >= mm and drp == 0 and err == 0,
        }

    def fn_render_trp_sh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["script_raw"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        stmts = [s.strip() for s in raw.split(";") if s.strip()]
        if not stmts:
            return u.inv(tid, "bad_input")
        has_pf = False
        has_trap = False
        pipes = 0
        masked = 0
        non_atm = 0
        for st in stmts:
            if st.startswith("set ") and "pipefail" in st:
                has_pf = True
            if st.startswith("trap ") and "EXIT" in st:
                has_trap = True
            if "|" in st and "||" not in st:
                pipes += 1
                if not has_pf:
                    masked += 1
            if st.startswith("local ") and "$(" in st:
                masked += 1
            if " > " in st and ".tmp" not in st and "/dev/null" not in st:
                non_atm += 1
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(stmts),
            "pipe_count": pipes,
            "masked_pipes": masked,
            "non_atomic_writes": non_atm,
            "has_pipefail": has_pf,
            "has_exit_trap": has_trap,
            "sh_ok": masked == 0 and non_atm == 0 and has_trap,
        }

    def fn_render_exp_pt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["expect_raw"], 210)
        mt = u.int_in(d["max_tmo"], 1, 3600)
        if raw is None or mt is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip() and not ln.strip().startswith("#")]
        if not (1 <= len(lines) <= 15):
            return u.inv(tid, "bad_input")
        if not any(ln.startswith("spawn ") or ln.startswith("expect ") or ln == "expect" for ln in lines):
            return u.inv(tid, "bad_input")
        tmo = 10
        has_eof = False
        leaks = 0
        prev_sec = False
        sec_words = ("password", "passphrase", "token", "secret")
        for ln in lines:
            low = ln.lower()
            if ln.startswith("set timeout "):
                val_s = ln[12:].strip()
                if val_s == "-1":
                    tmo = -1
                elif u.digits(val_s) and not (len(val_s) > 1 and val_s[0] == "0") and int(val_s) <= 3600:
                    tmo = int(val_s)
                else:
                    return u.inv(tid, "bad_input")
                prev_sec = False
                continue
            toks = [t.strip("{}") for t in low.split()]
            if "eof" in toks:
                has_eof = True
            if ln.startswith("send "):
                if (prev_sec or any(w in low for w in ("password", "secret", "token"))) and "$env(" not in ln:
                    leaks += 1
                prev_sec = False
            elif ln.startswith("expect ") or ln == "expect":
                prev_sec = any(w in low for w in sec_words)
            else:
                prev_sec = False
        tmo_ok = 1 <= tmo <= mt
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(lines),
            "timeout_sec": tmo,
            "has_eof": has_eof,
            "secret_leaks": leaks,
            "tmo_ok": tmo_ok,
            "pty_ok": tmo_ok and has_eof and leaks == 0,
        }

    RENDER_FNS = {
        "sec-du-ncdu-tree-rollup": fn_render_du_tre,
        "sec-envsubst-strict-vars": fn_render_env_sb,
        "sec-ethtool-nic-stats-parse": fn_render_eth_st,
        "sec-exit-code-trap-harness": fn_render_trp_sh,
        "sec-expect-pty-timeout-lint": fn_render_exp_pt,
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
