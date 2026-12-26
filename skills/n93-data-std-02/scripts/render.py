#!/usr/bin/env python3
"""Deterministic renderer for n93-data-std-02."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any


def _is_int(v: Any) -> bool:
    return type(v) is int

def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _is_str(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _has_ctrl(v)

def _bad(tid: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": "bad_input"}

def _miss(tid: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

def _as_int(s: str) -> int | None:
    if not s:
        return None
    neg = s[0] == "-"
    body = s[1:] if neg else s
    if not body or not all("0" <= c <= "9" for c in body):
        return None
    return -int(body) if neg else int(body)

def _list(raw: str) -> list[str] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    return parts

def _rows(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _has_cycle(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    color: dict[str, int] = {}
    for start in nodes:
        if color.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        color[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = color.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    color[v] = 1
                    stack.append((v, 0))
            else:
                color[u] = 2
                stack.pop()
    return False


def _c_semver(f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["ver_a"], f["ver_b"]
    if not (_is_str(a) and _is_str(b)): return _bad("semver-precedence-sort")
    pa = a.split("+")[0].split(".")
    pb = b.split("+")[0].split(".")
    if len(pa) != 3 or len(pb) != 3: return _bad("semver-precedence-sort")
    na = [_as_int(pa[0]), _as_int(pa[1]), _as_int(pa[2].split("-")[0])]
    nb = [_as_int(pb[0]), _as_int(pb[1]), _as_int(pb[2].split("-")[0])]
    if None in na or None in nb: return _bad("semver-precedence-sort")
    ta = tuple(na) + (0 if "-" in pa[2] else 1,)
    tb = tuple(nb) + (0 if "-" in pb[2] else 1,)
    cmp_v = -1 if ta < tb else (1 if ta > tb else 0)
    return {"task_id": "semver-precedence-sort", "status": "valid", "cmp": cmp_v, "base_a": a.split("+")[0]}

def _c_spdx(f: dict[str, Any]) -> dict[str, Any]:
    expr = f["expr"]
    if not _is_str(expr): return _bad("spdx-expression-normalize")
    toks = expr.split()
    out = []
    ops = 0
    for t in toks:
        up = t.upper()
        if up in ("AND", "OR", "WITH"):
            ops += 1
            out.append(up)
        else:
            out.append(up if up in ("MIT", "ISC", "GPL-3.0") else t)
    return {"task_id": "spdx-expression-normalize", "status": "valid", "normalized": " ".join(out), "op_count": ops}

def _c_tz(f: dict[str, Any]) -> dict[str, Any]:
    hh, off = f["local_hour"], f["offset_hrs"]
    if not (_is_int(hh) and 0 <= hh <= 23 and _is_int(off) and -12 <= off <= 14): return _bad("tz-to-rfc3339-utc")
    uh = (hh - off) % 24
    day_shift = (hh - off) // 24
    return {"task_id": "tz-to-rfc3339-utc", "status": "valid", "utc_hour": uh, "day_shift": day_shift}

def _c_urlnorm(f: dict[str, Any]) -> dict[str, Any]:
    scheme, host, port = f["scheme"], f["host"], f["port"]
    if not (_is_str(scheme) and _is_str(host) and _is_int(port) and 1 <= port <= 65535): return _bad("url-normalize")
    sc = scheme.lower()
    hs = host.lower()
    drop = (sc == "http" and port == 80) or (sc == "https" and port == 443)
    return {"task_id": "url-normalize", "status": "valid", "origin": f"{sc}://{hs}" if drop else f"{sc}://{hs}:{port}", "port_stripped": drop}

def _c_urlref(f: dict[str, Any]) -> dict[str, Any]:
    base_dir, rel = f["base_dir"], f["rel_path"]
    if not (_is_str(base_dir) and _is_str(rel)): return _bad("url-reference-resolve")
    segs = [s for s in base_dir.split("/") if s]
    for s in rel.split("/"):
        if s == "." or s == "": continue
        if s == "..":
            if segs: segs.pop()
        else:
            segs.append(s)
    return {"task_id": "url-reference-resolve", "status": "valid", "resolved": "/" + "/".join(segs), "depth": len(segs)}

def _c_uuid(f: dict[str, Any]) -> dict[str, Any]:
    uid = f["uuid_str"]
    if not _is_str(uid): return _bad("uuid-inspect")
    parts = uid.lower().split("-")
    if [len(p) for p in parts] != [8, 4, 4, 4, 12]: return _bad("uuid-inspect")
    hx = "".join(parts)
    if any(ch not in "0123456789abcdef" for ch in hx): return _bad("uuid-inspect")
    ver = int(parts[2][0], 16)
    var = "rfc9562" if parts[3][0] in "89ab" else "other"
    return {"task_id": "uuid-inspect", "status": "valid", "version": ver, "variant": var}

def _c_bom(f: dict[str, Any]) -> dict[str, Any]:
    hx = f["head_hex"]
    if not _is_str(hx): return _bad("std-utf8-bom-strip-repair")
    h = hx.lower()
    if h.startswith("efbbbf"): enc, n = "utf-8", 3
    elif h.startswith("fffe0000"): enc, n = "utf-32-le", 4
    elif h.startswith("0000feff"): enc, n = "utf-32-be", 4
    elif h.startswith("fffe"): enc, n = "utf-16-le", 2
    elif h.startswith("feff"): enc, n = "utf-16-be", 2
    else: enc, n = "none", 0
    return {"task_id": "std-utf8-bom-strip-repair", "status": "valid", "bom_encoding": enc, "strip_bytes": n}

def _c_nfc(f: dict[str, Any]) -> dict[str, Any]:
    ccc = f["ccc_seq"]
    if not _is_str(ccc): return _bad("std-unicode-nfc-nfd-normalize")
    cs = _list(ccc)
    if cs is None: return _bad("std-unicode-nfc-nfd-normalize")
    vals = []
    for c_s in cs:
        v = _as_int(c_s)
        if v is None or v < 0: return _bad("std-unicode-nfc-nfd-normalize")
        vals.append(v)
    ordered = all(vals[i] <= vals[i + 1] or vals[i + 1] == 0 for i in range(len(vals) - 1))
    return {"task_id": "std-unicode-nfc-nfd-normalize", "status": "valid", "canonical_order": ordered, "count": len(vals)}

def _c_confus(f: dict[str, Any]) -> dict[str, Any]:
    scripts = f["script_list"]
    if not _is_str(scripts): return _bad("std-unicode-confusable-skeleton")
    sc = _list(scripts)
    if sc is None: return _bad("std-unicode-confusable-skeleton")
    uniq = sorted(set(s.lower() for s in sc))
    return {"task_id": "std-unicode-confusable-skeleton", "status": "valid", "mixed_script": len(uniq) > 1, "script_count": len(uniq)}

def _c_utf16(f: dict[str, Any]) -> dict[str, Any]:
    hi, lo = f["high_dec"], f["low_dec"]
    if not (_is_int(hi) and _is_int(lo)): return _bad("std-utf16-surrogate-pair-decode")
    ok = (0xD800 <= hi <= 0xDBFF) and (0xDC00 <= lo <= 0xDFFF)
    cp = 0x10000 + ((hi - 0xD800) << 10) + (lo - 0xDC00) if ok else -1
    return {"task_id": "std-utf16-surrogate-pair-decode", "status": "valid", "valid_pair": ok, "codepoint": cp}

def _c_puny(f: dict[str, Any]) -> dict[str, Any]:
    label = f["label"]
    if not _is_str(label): return _bad("std-punycode-rfc3492-codec")
    low = label.lower()
    is_ace = low.startswith("xn--")
    return {"task_id": "std-punycode-rfc3492-codec", "status": "valid", "is_punycode": is_ace, "payload_len": len(low) - 4 if is_ace else len(low)}

def _c_b64(f: dict[str, Any]) -> dict[str, Any]:
    variant, nbytes = f["variant"], f["byte_len"]
    if not (_is_str(variant) and _is_int(nbytes) and nbytes >= 0): return _bad("std-base64-rfc4648-variants")
    vl = variant.lower()
    if vl in ("base64", "base64url"):
        out_len = ((nbytes + 2) // 3) * 4 if vl == "base64" else (nbytes * 4 + 2) // 3
    elif vl in ("base32", "base32hex"):
        out_len = ((nbytes + 4) // 5) * 8
    elif vl == "base16":
        out_len = nbytes * 2
    else:
        return _bad("std-base64-rfc4648-variants")
    return {"task_id": "std-base64-rfc4648-variants", "status": "valid", "encoded_len": out_len}

def _c_qp(f: dict[str, Any]) -> dict[str, Any]:
    line_len, limit = f["line_len"], f["col_limit"]
    if not (_is_int(line_len) and line_len >= 0 and _is_int(limit) and limit >= 1): return _bad("std-quoted-printable-rfc2045")
    wraps = 0 if line_len <= limit else (line_len - 1) // limit
    return {"task_id": "std-quoted-printable-rfc2045", "status": "valid", "soft_wraps": wraps, "needs_wrap": wraps > 0}

def _c_rfc2047(f: dict[str, Any]) -> dict[str, Any]:
    token = f["encoded_word"]
    if not _is_str(token): return _bad("std-rfc2047-encoded-word")
    if not (token.startswith("=?") and token.endswith("?=")): return _bad("std-rfc2047-encoded-word")
    parts = token[2:-2].split("?")
    if len(parts) != 3 or parts[1].upper() not in ("B", "Q"): return _bad("std-rfc2047-encoded-word")
    return {"task_id": "std-rfc2047-encoded-word", "status": "valid", "charset": parts[0].lower(), "enc_mode": parts[1].upper()}

def _c_mojibake(f: dict[str, Any]) -> dict[str, Any]:
    markers, total = f["c3_hits"], f["char_count"]
    if not (_is_int(markers) and markers >= 0 and _is_int(total) and total >= 1): return _bad("std-charset-mojibake-repair")
    pct = (markers * 100) // total
    return {"task_id": "std-charset-mojibake-repair", "status": "valid", "likely_mojibake": markers > 0 and pct >= 5, "hit_pct": pct}

def _c_newline(f: dict[str, Any]) -> dict[str, Any]:
    crlf, lf, cr = f["crlf_cnt"], f["lf_cnt"], f["cr_cnt"]
    if not (_is_int(crlf) and crlf >= 0 and _is_int(lf) and lf >= 0 and _is_int(cr) and cr >= 0): return _bad("std-newline-crlf-lf-normalize")
    kinds = sum(1 for x in (crlf, lf, cr) if x > 0)
    return {"task_id": "std-newline-crlf-lf-normalize", "status": "valid", "mixed": kinds > 1, "total_breaks": crlf + lf + cr}

def _c_bidi(f: dict[str, Any]) -> dict[str, Any]:
    rlo, pdf = f["rlo_count"], f["pdf_count"]
    if not (_is_int(rlo) and rlo >= 0 and _is_int(pdf) and pdf >= 0): return _bad("std-unicode-bidi-control-audit")
    return {"task_id": "std-unicode-bidi-control-audit", "status": "valid", "unbalanced": rlo != pdf, "trojan_risk": rlo > 0}

def _c_grapheme(f: dict[str, Any]) -> dict[str, Any]:
    ascii_n, wide_n, zwj_n = f["ascii_cnt"], f["wide_cnt"], f["zwj_cnt"]
    if not (_is_int(ascii_n) and ascii_n >= 0 and _is_int(wide_n) and wide_n >= 0 and _is_int(zwj_n) and zwj_n >= 0): return _bad("std-grapheme-cluster-segment")
    width = ascii_n + 2 * wide_n
    clusters = ascii_n + max(0, wide_n - zwj_n)
    return {"task_id": "std-grapheme-cluster-segment", "status": "valid", "display_width": width, "cluster_count": clusters}

def _c_casefold(f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["ident_a"], f["ident_b"]
    if not (_is_str(a) and _is_str(b)): return _bad("std-unicode-casefold-id")
    fa, fb = a.casefold(), b.casefold()
    return {"task_id": "std-unicode-casefold-id", "status": "valid", "collides": fa == fb, "folded_a": fa}

def _c_jsonesc(f: dict[str, Any]) -> dict[str, Any]:
    esc_cnt, unpaired = f["escape_cnt"], f["unpaired_surrogates"]
    if not (_is_int(esc_cnt) and esc_cnt >= 0 and _is_int(unpaired) and unpaired >= 0): return _bad("std-json-rfc8259-unicode-escape")
    return {"task_id": "std-json-rfc8259-unicode-escape", "status": "valid", "strict_valid": unpaired == 0, "escape_cnt": esc_cnt}


SPECS = {    "semver-precedence-sort": (("ver_a", "ver_b"), _c_semver),    "spdx-expression-normalize": (("expr",), _c_spdx),    "tz-to-rfc3339-utc": (("local_hour", "offset_hrs"), _c_tz),    "url-normalize": (("host", "port", "scheme"), _c_urlnorm),    "url-reference-resolve": (("base_dir", "rel_path"), _c_urlref),    "uuid-inspect": (("uuid_str",), _c_uuid),    "std-utf8-bom-strip-repair": (("head_hex",), _c_bom),    "std-unicode-nfc-nfd-normalize": (("ccc_seq",), _c_nfc),    "std-unicode-confusable-skeleton": (("script_list",), _c_confus),    "std-utf16-surrogate-pair-decode": (("high_dec", "low_dec"), _c_utf16),    "std-punycode-rfc3492-codec": (("label",), _c_puny),    "std-base64-rfc4648-variants": (("byte_len", "variant"), _c_b64),    "std-quoted-printable-rfc2045": (("col_limit", "line_len"), _c_qp),    "std-rfc2047-encoded-word": (("encoded_word",), _c_rfc2047),    "std-charset-mojibake-repair": (("c3_hits", "char_count"), _c_mojibake),    "std-newline-crlf-lf-normalize": (("cr_cnt", "crlf_cnt", "lf_cnt"), _c_newline),    "std-unicode-bidi-control-audit": (("pdf_count", "rlo_count"), _c_bidi),    "std-grapheme-cluster-segment": (("ascii_cnt", "wide_cnt", "zwj_cnt"), _c_grapheme),    "std-unicode-casefold-id": (("ident_a", "ident_b"), _c_casefold),    "std-json-rfc8259-unicode-escape": (("escape_cnt", "unpaired_surrogates"), _c_jsonesc),
}

def _compute(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in SPECS:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = SPECS[wf]
    for k in fields:
        if k not in req:
            return _bad(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(fields)


def render_output(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_payload"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPECS:
        return {"task_id": str(wf) if wf is not None else "unknown", "status": "invalid", "error": "unknown_workflow"}
    if type(fields) is not dict:
        return _bad(wf)
    return _compute(wf, fields)

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--input" in args:
        idx = args.index("--input")
        if idx + 1 >= len(args):
            print("FIX: missing --input path", file=sys.stderr)
            return 1
        raw = Path(args[idx + 1]).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    raw = raw.strip()
    if not raw:
        print("FIX: empty input", file=sys.stderr)
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON", file=sys.stderr)
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object", file=sys.stderr)
        return 1
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
