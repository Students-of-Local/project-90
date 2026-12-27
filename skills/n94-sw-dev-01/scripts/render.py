#!/usr/bin/env python3
"""Deterministic renderer for n94-sw-dev-01 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "awk-transform-synth": ('sep', 'col'),
    "env-path-dedupe-plan": ('paths',),
    "find-fd-query-argv": ('ext', 'max_depth'),
    "gpg-key-expiry-audit": ('bits', 'days_left'),
    "httpie-curl-har-replay": ('method', 'url'),
    "journalctl-query-argv": ('unit', 'prio'),
    "openssl-csr-san-conf": ('cn', 'sans'),
    "qpdf-pdf-ops-argv": ('op', 'pages'),
    "ripgrep-glob-cmd": ('glob', 'pat'),
    "rsync-safe-sync-plan": ('dry_run', 'excludes'),
    "sec-bash-prompt-ps1-escape": ('has_wrap', 'ansi_n'),
    "sec-borg-restic-mount-argv": ('tool', 'read_only'),
    "sec-bwrap-sandbox-argv": ('unshare_net', 'ro_binds'),
    "sec-caddy-curl-mtls-test": ('has_cert', 'has_key', 'has_ca'),
    "sec-dig-dns-diag-argv": ('name', 'rtype'),
    "sec-direnv-dotenv-validate": ('lines',),
    "sec-direnv-envrc-lint": ('has_export', 'uses_sudo'),
    "sec-docker-inspect-mount-map": ('mounts_n', 'oom'),
    "sec-doh-dot-kdig-test": ('proto', 'host'),
    "sec-ffmpeg-probe-crop-argv": ('dur_s', 'no_clobber'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



_SHELL_META = set(";'\"`$\\<>&|(){}\n\r")
_HTTP_METHODS = ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS")
_JC_PRIOS = ("emerg", "alert", "crit", "err", "warning", "warn", "notice", "info", "debug", "0", "1", "2", "3", "4", "5", "6", "7")
_DNS_RTYPES = ("A", "AAAA", "MX", "TXT", "NS", "CNAME", "SOA", "SRV", "PTR", "CAA")


def _posix_q(tok: str) -> str:
    return "'" + tok.replace("'", "'\"'\"'") + "'"


def _r_awk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, cl = f["sep"], f["col"]
    if not _ok_text(sp) or type(cl) is not int or cl <= 0: return _inv(wf)
    sv = sp.strip()
    if sv != "\\t" and (len(sv) != 1 or any(c in _SHELL_META or c.isspace() for c in sv)): return _inv(wf)
    return {"task_id": wf, "status": "valid", "awk_cmd": f"awk -F'{sv}' '{{print ${cl}}}'"}

def _r_pth(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _plist(f["paths"])
    if not ps: return _inv(wf)
    out = list(dict.fromkeys(ps))
    return {"task_id": wf, "status": "valid", "unique_n": len(out), "dups_removed": len(ps) - len(out)}

def _r_fd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ex, md = f["ext"], f["max_depth"]
    if not _ok_text(ex) or type(md) is not int or md <= 0: return _inv(wf)
    ev = ex.strip()
    if not re.fullmatch(r"[A-Za-z0-9]{1,12}", ev): return _inv(wf)
    return {"task_id": wf, "status": "valid", "argv": f"fd -e {ev} -d {md}"}

def _r_gpg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bt, dl = f["bits"], f["days_left"]
    if type(bt) is not int or type(dl) is not int or bt <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "weak": bt < 2048, "expiring": dl <= 30}

def _r_hr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, ur = f["method"], f["url"]
    if not _ok_text(mt) or not _ok_text(ur): return _inv(wf)
    mv, uv = mt.strip().upper(), ur.strip()
    m_url = re.fullmatch(r"https?://[A-Za-z0-9.-]+(?::([0-9]{1,5}))?(?:/[^\s;'\"`$\\<>&|(){}*?\[\]~!]*)?", uv)
    if mv not in _HTTP_METHODS or not m_url: return _inv(wf)
    if m_url.group(1) and not (1 <= int(m_url.group(1)) <= 65535): return _inv(wf)
    return {"task_id": wf, "status": "valid", "curl_cmd": f"curl -X {mv} {uv}"}

def _r_jc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    un, pr = f["unit"], f["prio"]
    if not _ok_text(un) or not _ok_text(pr): return _inv(wf)
    uv, pv = un.strip(), pr.strip().lower()
    if uv.startswith("-") or not re.fullmatch(r"[A-Za-z0-9@._:-]+", uv) or pv not in _JC_PRIOS: return _inv(wf)
    return {"task_id": wf, "status": "valid", "jc_cmd": f"journalctl -u {uv} -p {pv}"}

def _r_csr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cn, sn = f["cn"], _plist(f["sans"])
    if not _ok_text(cn) or not sn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cn": cn.strip(), "san_count": len(set(sn))}

def _r_qp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, pg = f["op"], f["pages"]
    if not _ok_text(op) or not _ok_text(pg): return _inv(wf)
    o, pv = op.strip().lower(), pg.strip()
    if o not in ("merge", "split", "rotate", "linearize"): return _inv(wf)
    if not re.fullmatch(r"[0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*", pv): return _inv(wf)
    return {"task_id": wf, "status": "valid", "op": o, "pages": pv}

def _r_rg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gl, pt = f["glob"], f["pat"]
    if not _ok_text(gl) or not _ok_text(pt): return _inv(wf)
    gv, pv = gl.strip(), pt.strip()
    if gv.startswith("-") or not re.fullmatch(r"[A-Za-z0-9._*/?-]+", gv): return _inv(wf)
    if pv.startswith("-") or any(c in _SHELL_META or c.isspace() for c in pv): return _inv(wf)
    return {"task_id": wf, "status": "valid", "rg_cmd": f"rg -g {_posix_q(gv)} -- {_posix_q(pv)}"}

def _r_rs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dr, ex = f["dry_run"], _plist(f["excludes"])
    if type(dr) is not bool or ex is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_plan": dr, "exclude_n": len(ex)}

def _r_ps1(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hw, an = f["has_wrap"], f["ansi_n"]
    if type(hw) is not bool or type(an) is not int or an < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "wrap_ok": hw or an == 0}

def _r_br(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tl, ro = f["tool"], f["read_only"]
    if not _ok_text(tl) or type(ro) is not bool or tl.strip().lower() not in ("borg", "restic"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "tool": tl.strip().lower(), "safe_mount": ro}

def _r_bw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    un, rb = f["unshare_net"], f["ro_binds"]
    if type(un) is not bool or type(rb) is not int or rb < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "isolated": un and rb >= 1}

def _r_mt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    c, k, a = f["has_cert"], f["has_key"], f["has_ca"]
    if any(type(x) is not bool for x in (c, k, a)): return _inv(wf)
    return {"task_id": wf, "status": "valid", "mtls_ready": c and k and a}

def _r_dg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nm, rt = f["name"], f["rtype"]
    if not _ok_text(nm) or not _ok_text(rt): return _inv(wf)
    nv, rv = nm.strip(), rt.strip().upper()
    if nv.startswith(("-", ".")) or ".." in nv or not re.fullmatch(r"[A-Za-z0-9.-]+", nv) or rv not in _DNS_RTYPES: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dig_cmd": f"dig {nv} {rv}"}

def _r_de(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls = _plist(f["lines"])
    if not ls: return _inv(wf)
    bad = sum(1 for x in ls if "=" not in x)
    return {"task_id": wf, "status": "valid", "bad_lines": bad, "dotenv_ok": bad == 0}

def _r_er(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    he, us = f["has_export"], f["uses_sudo"]
    if type(he) is not bool or type(us) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "envrc_safe": not us, "exports": he}

def _r_dk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mn, oo = f["mounts_n"], f["oom"]
    if type(mn) is not int or mn < 0 or type(oo) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mounts_n": mn, "healthy": not oo}

def _r_dh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, ho = f["proto"], f["host"]
    if not _ok_text(pr) or not _ok_text(ho) or pr.strip().lower() not in ("doh", "dot"): return _inv(wf)
    hv = ho.strip()
    if hv.startswith(("-", ".")) or ".." in hv or not re.fullmatch(r"[A-Za-z0-9.-]+", hv): return _inv(wf)
    return {"task_id": wf, "status": "valid", "proto": pr.strip().lower(), "target": hv}

def _r_ff(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, nc = f["dur_s"], f["no_clobber"]
    if type(ds) is not int or ds < 0 or type(nc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_ffmpeg": nc and ds > 0}

HANDLERS = {
    "awk-transform-synth": _r_awk,
    "env-path-dedupe-plan": _r_pth,
    "find-fd-query-argv": _r_fd,
    "gpg-key-expiry-audit": _r_gpg,
    "httpie-curl-har-replay": _r_hr,
    "journalctl-query-argv": _r_jc,
    "openssl-csr-san-conf": _r_csr,
    "qpdf-pdf-ops-argv": _r_qp,
    "ripgrep-glob-cmd": _r_rg,
    "rsync-safe-sync-plan": _r_rs,
    "sec-bash-prompt-ps1-escape": _r_ps1,
    "sec-borg-restic-mount-argv": _r_br,
    "sec-bwrap-sandbox-argv": _r_bw,
    "sec-caddy-curl-mtls-test": _r_mt,
    "sec-dig-dns-diag-argv": _r_dg,
    "sec-direnv-dotenv-validate": _r_de,
    "sec-direnv-envrc-lint": _r_er,
    "sec-docker-inspect-mount-map": _r_dk,
    "sec-doh-dot-kdig-test": _r_dh,
    "sec-ffmpeg-probe-crop-argv": _r_ff,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        try:
            raw = Path(args[1]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            print("FIX: cannot read input file")
            return 1
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
