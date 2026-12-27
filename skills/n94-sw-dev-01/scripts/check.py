#!/usr/bin/env python3
"""Independent clean-room verifier for n94-sw-dev-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Tabular text examples to verified pure-awk one-liner": "awk-transform-synth",
    "Raw $PATH / shell rc dump to deduplicated, order-preserving PATH export": "env-path-dedupe-plan",
    "File-search criteria (age/size/ext/depth) to safe find/fd argv": "find-fd-query-argv",
    "gpg --list-keys --with-colons output to expiring/weak-key audit JSON": "gpg-key-expiry-audit",
    "Single HAR request entry to clean sanitized curl/httpie command": "httpie-curl-har-replay",
    "Service incident window to exact journalctl unit/priority/time argv": "journalctl-query-argv",
    "Domain SAN list + org metadata to valid OpenSSL req .cnf": "openssl-csr-san-conf",
    "PDF merge/split/rotate/linearize spec to verified qpdf argv": "qpdf-pdf-ops-argv",
    "Code-search intent to exact rg flags, globs & PCRE pattern": "ripgrep-glob-cmd",
    "Backup/mirror intent to dry-run rsync argv & exclude-file": "rsync-safe-sync-plan",
    "Bash/Zsh PS1 prompt with ANSI codes to wrap-safe escape fix": "sec-bash-prompt-ps1-escape",
    "Archive file recovery spec to read-only restic/borg restore": "sec-borg-restic-mount-argv",
    "Untrusted binary isolation spec to bubblewrap bwrap argv": "sec-bwrap-sandbox-argv",
    "mTLS endpoint test spec to curl --cert/--key/--cacert command": "sec-caddy-curl-mtls-test",
    "DNS propagation/record question to exact dig query flags": "sec-dig-dns-diag-argv",
    "Mixed .env files to dotenv syntax & unquoted-value lint": "sec-direnv-dotenv-validate",
    "Project .envrc script to direnv safety & layout lint": "sec-direnv-envrc-lint",
    "docker inspect JSON array to mounts, ports & OOMKilled summary": "sec-docker-inspect-mount-map",
    "DoH / DoT endpoint test spec to kdig +tls & curl RFC 8484 cmd": "sec-doh-dot-kdig-test",
    "ffprobe JSON + trim/crop/loudnorm spec to safe ffmpeg -n argv": "sec-ffmpeg-probe-crop-argv",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



_BAD_CMD_CH = frozenset(";'\"`$\\<>&|(){}\n\r")
_OK_METHODS = ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS")
_OK_PRIOS = ("emerg", "alert", "crit", "err", "warning", "warn", "notice", "info", "debug", "0", "1", "2", "3", "4", "5", "6", "7")
_OK_RTYPES = ("A", "AAAA", "MX", "TXT", "NS", "CNAME", "SOA", "SRV", "PTR", "CAA")


def _sh_single_quote(seg: str) -> str:
    return "'" + seg.replace("'", "'\"'\"'") + "'"


def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "awk-transform-synth":
        sp, cl = f["sep"], f["col"]
        if not _str_ok(sp) or type(cl) is not int or cl <= 0: return _fail_rec(wf)
        tok = sp.strip()
        if tok != "\\t" and (len(tok) != 1 or any(ch in _BAD_CMD_CH or ch.isspace() for ch in tok)): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "awk_cmd": f"awk -F'{tok}' '{{print ${cl}}}'"}
    if wf == "env-path-dedupe-plan":
        ps = _tok_pipe(f["paths"])
        if not ps: return _fail_rec(wf)
        un = len(set(ps))
        return {"task_id": wf, "status": "valid", "unique_n": un, "dups_removed": len(ps) - un}
    if wf == "find-fd-query-argv":
        ex, md = f["ext"], f["max_depth"]
        if not _str_ok(ex) or type(md) is not int or md <= 0: return _fail_rec(wf)
        tok = ex.strip()
        if not re.fullmatch(r"[A-Za-z0-9]{1,12}", tok): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "argv": f"fd -e {tok} -d {md}"}
    if wf == "gpg-key-expiry-audit":
        bt, dl = f["bits"], f["days_left"]
        if type(bt) is not int or type(dl) is not int or bt <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "weak": bt < 2048, "expiring": dl <= 30}
    if wf == "httpie-curl-har-replay":
        mt, ur = f["method"], f["url"]
        if not _str_ok(mt) or not _str_ok(ur): return _fail_rec(wf)
        mm, uu = mt.strip().upper(), ur.strip()
        mu = re.fullmatch(r"https?://[A-Za-z0-9.-]+(?::([0-9]{1,5}))?(?:/[^\s;'\"`$\\<>&|(){}*?\[\]~!]*)?", uu)
        if mm not in _OK_METHODS or not mu: return _fail_rec(wf)
        if mu.group(1) and not (1 <= int(mu.group(1)) <= 65535): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "curl_cmd": f"curl -X {mm} {uu}"}
    if wf == "journalctl-query-argv":
        un, pr = f["unit"], f["prio"]
        if not _str_ok(un) or not _str_ok(pr): return _fail_rec(wf)
        uu, pp = un.strip(), pr.strip().lower()
        if uu.startswith("-") or not re.fullmatch(r"[A-Za-z0-9@._:-]+", uu) or pp not in _OK_PRIOS: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "jc_cmd": f"journalctl -u {uu} -p {pp}"}
    if wf == "openssl-csr-san-conf":
        cn, sn = f["cn"], _tok_pipe(f["sans"])
        if not _str_ok(cn) or not sn: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cn": cn.strip(), "san_count": len(set(sn))}
    if wf == "qpdf-pdf-ops-argv":
        op, pg = f["op"], f["pages"]
        if not _str_ok(op) or not _str_ok(pg): return _fail_rec(wf)
        o, pv = op.strip().lower(), pg.strip()
        if o not in ("merge", "split", "rotate", "linearize"): return _fail_rec(wf)
        if not re.fullmatch(r"[0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*", pv): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "op": o, "pages": pv}
    if wf == "ripgrep-glob-cmd":
        gl, pt = f["glob"], f["pat"]
        if not _str_ok(gl) or not _str_ok(pt): return _fail_rec(wf)
        gg, pp = gl.strip(), pt.strip()
        if gg.startswith("-") or not re.fullmatch(r"[A-Za-z0-9._*/?-]+", gg): return _fail_rec(wf)
        if pp.startswith("-") or any(ch in _BAD_CMD_CH or ch.isspace() for ch in pp): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rg_cmd": f"rg -g {_sh_single_quote(gg)} -- {_sh_single_quote(pp)}"}
    if wf == "rsync-safe-sync-plan":
        dr, ex = f["dry_run"], _tok_pipe(f["excludes"])
        if type(dr) is not bool or ex is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "safe_plan": dr, "exclude_n": len(ex)}
    if wf == "sec-bash-prompt-ps1-escape":
        hw, an = f["has_wrap"], f["ansi_n"]
        if type(hw) is not bool or type(an) is not int or an < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "wrap_ok": hw or an == 0}
    if wf == "sec-borg-restic-mount-argv":
        tl, ro = f["tool"], f["read_only"]
        if not _str_ok(tl) or type(ro) is not bool or tl.strip().lower() not in ("borg", "restic"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "tool": tl.strip().lower(), "safe_mount": ro}
    if wf == "sec-bwrap-sandbox-argv":
        un, rb = f["unshare_net"], f["ro_binds"]
        if type(un) is not bool or type(rb) is not int or rb < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "isolated": un and rb >= 1}
    if wf == "sec-caddy-curl-mtls-test":
        c, k, a = f["has_cert"], f["has_key"], f["has_ca"]
        if any(type(x) is not bool for x in (c, k, a)): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "mtls_ready": c and k and a}
    if wf == "sec-dig-dns-diag-argv":
        nm, rt = f["name"], f["rtype"]
        if not _str_ok(nm) or not _str_ok(rt): return _fail_rec(wf)
        nn, rr = nm.strip(), rt.strip().upper()
        if nn.startswith(("-", ".")) or ".." in nn or not re.fullmatch(r"[A-Za-z0-9.-]+", nn) or rr not in _OK_RTYPES: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dig_cmd": f"dig {nn} {rr}"}
    if wf == "sec-direnv-dotenv-validate":
        ls = _tok_pipe(f["lines"])
        if not ls: return _fail_rec(wf)
        bd = sum(1 for x in ls if "=" not in x)
        return {"task_id": wf, "status": "valid", "bad_lines": bd, "dotenv_ok": bd == 0}
    if wf == "sec-direnv-envrc-lint":
        he, us = f["has_export"], f["uses_sudo"]
        if type(he) is not bool or type(us) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "envrc_safe": not us, "exports": he}
    if wf == "sec-docker-inspect-mount-map":
        mn, oo = f["mounts_n"], f["oom"]
        if type(mn) is not int or mn < 0 or type(oo) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "mounts_n": mn, "healthy": not oo}
    if wf == "sec-doh-dot-kdig-test":
        pr, ho = f["proto"], f["host"]
        if not _str_ok(pr) or not _str_ok(ho) or pr.strip().lower() not in ("doh", "dot"): return _fail_rec(wf)
        hh = ho.strip()
        if hh.startswith(("-", ".")) or ".." in hh or not re.fullmatch(r"[A-Za-z0-9.-]+", hh): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "proto": pr.strip().lower(), "target": hh}
    if wf == "sec-ffmpeg-probe-crop-argv":
        ds, nc = f["dur_s"], f["no_clobber"]
        if type(ds) is not int or ds < 0 or type(nc) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "safe_ffmpeg": nc and ds > 0}
    return _fail_rec(wf, "bad_shape")

CHECKERS = {k: _expected for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Emit ONLY bullet key(s) [{pkeys}] (DELETE any extra keys). Keep quoted values EXACTLY as written between outer quotes (pipe values stay \"x|y\", NOT [x,y] or \"[x,y]\", NO inner escaped quotes, NO changing words). Unquoted numbers=bare ints, true/false=booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
