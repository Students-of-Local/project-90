#!/usr/bin/env python3
"""Independent checker for n93-data-std-02."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'semver 2.0.0 tag comparator, prerelease sort & build-meta strip': 'semver-precedence-sort', 'spdx license expression parser (and/or/with) & canonical id casing': 'spdx-expression-normalize', 'naive wall-clock timestamps + iana tzdb zone to rfc 3339 utc z': 'tz-to-rfc3339-utc', 'rfc 3986 uri normalizer (case, dot-segments, ports & percent-encoding)': 'url-normalize', 'rfc 3986 section 5.2 relative uri reference resolver against base': 'url-reference-resolve', 'rfc 9562 / 4122 uuid inspector (version v1-v8, variant & timestamp)': 'uuid-inspect', 'utf-8/16/32 bom detector, decoder & invalid byte-sequence audit': 'std-utf8-bom-strip-repair', 'unicode uax #15 nfc/nfd/nfkc/nfkd normalizer & ccc order check': 'std-unicode-nfc-nfd-normalize', 'uts #39 unicode confusable homoglyph detector & skeleton mapper': 'std-unicode-confusable-skeleton', 'utf-16 code-unit arrays to scalar codepoints & surrogate validation': 'std-utf16-surrogate-pair-decode', 'rfc 3492 punycode bootstring encoder & decoder for unicode labels': 'std-punycode-rfc3492-codec', 'rfc 4648 base64, base64url, base32, base32hex & base16 codec': 'std-base64-rfc4648-variants', 'rfc 2045 quoted-printable 76-col soft-wrap encoder & hex decoder': 'std-quoted-printable-rfc2045', 'mime rfc 2047 =?charset?b|q?text?= header decoder & encoder': 'std-rfc2047-encoded-word', 'windows-1252 / latin-1 double-encoded utf-8 mojibake byte repair': 'std-charset-mojibake-repair', 'mixed cr/lf/crlf line-ending normalizer with eof newline policy': 'std-newline-crlf-lf-normalize', 'trojan source unicode bidi control & invisible char line-ref audit': 'std-unicode-bidi-control-audit', 'uax #29 extended grapheme cluster & terminal display-width calc': 'std-grapheme-cluster-segment', 'unicode casefolding full-mode canonicalization & collision audit': 'std-unicode-casefold-id', 'rfc 8259 json strict parser, \\uxxxx surrogate unescaper & lint': 'std-json-rfc8259-unicode-escape'}
_HEAD_RX = re.compile(r"^(?:(?:Subject|Ticket|Work Request):\s*|Memo\s*-\s*)(.+?)\s*$", re.IGNORECASE)
_BUL_RX = re.compile(r"^-\s*([a-z][a-z0-9_]*):\s*(.*?)\s*$")
_INT_RX = re.compile(r"^-?[0-9]+$")


def _ok_i(v: Any) -> bool:
    return type(v) is int

def _ctrl_hit(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _ctrl_hit(v)

def _err(tid: str) -> dict[str, Any]:
    out = {"status": "invalid", "error": "bad_input", "task_id": tid}
    return out

def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    out = {"missing": sorted(missing), "status": "needs_more_data", "task_id": tid}
    return out

def _to_int(s: str) -> int | None:
    neg = s.startswith("-")
    dg = s[1:] if neg else s
    if len(dg) == 0:
        return None
    for ch in dg:
        if ch < "0" or ch > "9":
            return None
    val = int(dg)
    return -val if neg else val

def _items(raw: str) -> list[str] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    return parts

def _tbl(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _cycle_found(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    st: dict[str, int] = {}
    for start in nodes:
        if st.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        st[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = st.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    st[v] = 1
                    stack.append((v, 0))
            else:
                st[u] = 2
                stack.pop()
    return False


def _v_semver(f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["ver_a"], f["ver_b"]
    if not bool(_ok_s(a) and _ok_s(b)): return _err("semver-precedence-sort")
    pa = a.split("+")[0].split(".")
    pb = b.split("+")[0].split(".")
    if len(pa) != 3 or len(pb) != 3: return _err("semver-precedence-sort")
    na = [_to_int(pa[0]), _to_int(pa[1]), _to_int(pa[2].split("-")[0])]
    nb = [_to_int(pb[0]), _to_int(pb[1]), _to_int(pb[2].split("-")[0])]
    if None in na or None in nb: return _err("semver-precedence-sort")
    ta = tuple(na) + (0 if "-" in pa[2] else 1,)
    tb = tuple(nb) + (0 if "-" in pb[2] else 1,)
    cmp_v = -1 if ta < tb else (1 if ta > tb else 0)
    return {"task_id": "semver-precedence-sort", "status": "valid", "cmp": cmp_v, "base_a": a.split("+")[0]}

def _v_spdx(f: dict[str, Any]) -> dict[str, Any]:
    expr = f["expr"]
    if not _ok_s(expr): return _err("spdx-expression-normalize")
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

def _v_tz(f: dict[str, Any]) -> dict[str, Any]:
    hh, off = f["local_hour"], f["offset_hrs"]
    if not bool(_ok_i(hh) and 0 <= hh <= 23 and _ok_i(off) and -12 <= off <= 14): return _err("tz-to-rfc3339-utc")
    uh = (hh - off) % 24
    day_shift = (hh - off) // 24
    return {"task_id": "tz-to-rfc3339-utc", "status": "valid", "utc_hour": uh, "day_shift": day_shift}

def _v_urlnorm(f: dict[str, Any]) -> dict[str, Any]:
    scheme, host, port = f["scheme"], f["host"], f["port"]
    if not bool(_ok_s(scheme) and _ok_s(host) and _ok_i(port) and 1 <= port <= 65535): return _err("url-normalize")
    sc = scheme.lower()
    hs = host.lower()
    drop = (sc == "http" and port == 80) or (sc == "https" and port == 443)
    return {"task_id": "url-normalize", "status": "valid", "origin": f"{sc}://{hs}" if drop else f"{sc}://{hs}:{port}", "port_stripped": drop}

def _v_urlref(f: dict[str, Any]) -> dict[str, Any]:
    base_dir, rel = f["base_dir"], f["rel_path"]
    if not bool(_ok_s(base_dir) and _ok_s(rel)): return _err("url-reference-resolve")
    segs = [s for s in base_dir.split("/") if s]
    for s in rel.split("/"):
        if s == "." or s == "": continue
        if s == "..":
            if segs: segs.pop()
        else:
            segs.append(s)
    return {"task_id": "url-reference-resolve", "status": "valid", "resolved": "/" + "/".join(segs), "depth": len(segs)}

def _v_uuid(f: dict[str, Any]) -> dict[str, Any]:
    uid = f["uuid_str"]
    if not _ok_s(uid): return _err("uuid-inspect")
    parts = uid.lower().split("-")
    if [len(p) for p in parts] != [8, 4, 4, 4, 12]: return _err("uuid-inspect")
    hx = "".join(parts)
    if any(ch not in "0123456789abcdef" for ch in hx): return _err("uuid-inspect")
    ver = int(parts[2][0], 16)
    var = "rfc9562" if parts[3][0] in "89ab" else "other"
    return {"task_id": "uuid-inspect", "status": "valid", "version": ver, "variant": var}

def _v_bom(f: dict[str, Any]) -> dict[str, Any]:
    hx = f["head_hex"]
    if not _ok_s(hx): return _err("std-utf8-bom-strip-repair")
    h = hx.lower()
    if h.startswith("efbbbf"): enc, n = "utf-8", 3
    elif h.startswith("fffe0000"): enc, n = "utf-32-le", 4
    elif h.startswith("0000feff"): enc, n = "utf-32-be", 4
    elif h.startswith("fffe"): enc, n = "utf-16-le", 2
    elif h.startswith("feff"): enc, n = "utf-16-be", 2
    else: enc, n = "none", 0
    return {"task_id": "std-utf8-bom-strip-repair", "status": "valid", "bom_encoding": enc, "strip_bytes": n}

def _v_nfc(f: dict[str, Any]) -> dict[str, Any]:
    ccc = f["ccc_seq"]
    if not _ok_s(ccc): return _err("std-unicode-nfc-nfd-normalize")
    cs = _items(ccc)
    if cs is None: return _err("std-unicode-nfc-nfd-normalize")
    vals = []
    for c_s in cs:
        v = _to_int(c_s)
        if v is None or v < 0: return _err("std-unicode-nfc-nfd-normalize")
        vals.append(v)
    ordered = all(vals[i] <= vals[i + 1] or vals[i + 1] == 0 for i in range(len(vals) - 1))
    return {"task_id": "std-unicode-nfc-nfd-normalize", "status": "valid", "canonical_order": ordered, "count": len(vals)}

def _v_confus(f: dict[str, Any]) -> dict[str, Any]:
    scripts = f["script_list"]
    if not _ok_s(scripts): return _err("std-unicode-confusable-skeleton")
    sc = _items(scripts)
    if sc is None: return _err("std-unicode-confusable-skeleton")
    uniq = sorted(set(s.lower() for s in sc))
    return {"task_id": "std-unicode-confusable-skeleton", "status": "valid", "mixed_script": len(uniq) > 1, "script_count": len(uniq)}

def _v_utf16(f: dict[str, Any]) -> dict[str, Any]:
    hi, lo = f["high_dec"], f["low_dec"]
    if not bool(_ok_i(hi) and _ok_i(lo)): return _err("std-utf16-surrogate-pair-decode")
    ok = (0xD800 <= hi <= 0xDBFF) and (0xDC00 <= lo <= 0xDFFF)
    cp = 0x10000 + ((hi - 0xD800) << 10) + (lo - 0xDC00) if ok else -1
    return {"task_id": "std-utf16-surrogate-pair-decode", "status": "valid", "valid_pair": ok, "codepoint": cp}

def _v_puny(f: dict[str, Any]) -> dict[str, Any]:
    label = f["label"]
    if not _ok_s(label): return _err("std-punycode-rfc3492-codec")
    low = label.lower()
    is_ace = low.startswith("xn--")
    return {"task_id": "std-punycode-rfc3492-codec", "status": "valid", "is_punycode": is_ace, "payload_len": len(low) - 4 if is_ace else len(low)}

def _v_b64(f: dict[str, Any]) -> dict[str, Any]:
    variant, nbytes = f["variant"], f["byte_len"]
    if not bool(_ok_s(variant) and _ok_i(nbytes) and nbytes >= 0): return _err("std-base64-rfc4648-variants")
    vl = variant.lower()
    if vl in ("base64", "base64url"):
        out_len = ((nbytes + 2) // 3) * 4 if vl == "base64" else (nbytes * 4 + 2) // 3
    elif vl in ("base32", "base32hex"):
        out_len = ((nbytes + 4) // 5) * 8
    elif vl == "base16":
        out_len = nbytes * 2
    else:
        return _err("std-base64-rfc4648-variants")
    return {"task_id": "std-base64-rfc4648-variants", "status": "valid", "encoded_len": out_len}

def _v_qp(f: dict[str, Any]) -> dict[str, Any]:
    line_len, limit = f["line_len"], f["col_limit"]
    if not bool(_ok_i(line_len) and line_len >= 0 and _ok_i(limit) and limit >= 1): return _err("std-quoted-printable-rfc2045")
    wraps = 0 if line_len <= limit else (line_len - 1) // limit
    return {"task_id": "std-quoted-printable-rfc2045", "status": "valid", "soft_wraps": wraps, "needs_wrap": wraps > 0}

def _v_rfc2047(f: dict[str, Any]) -> dict[str, Any]:
    token = f["encoded_word"]
    if not _ok_s(token): return _err("std-rfc2047-encoded-word")
    if not bool(token.startswith("=?") and token.endswith("?=")): return _err("std-rfc2047-encoded-word")
    parts = token[2:-2].split("?")
    if len(parts) != 3 or parts[1].upper() not in ("B", "Q"): return _err("std-rfc2047-encoded-word")
    return {"task_id": "std-rfc2047-encoded-word", "status": "valid", "charset": parts[0].lower(), "enc_mode": parts[1].upper()}

def _v_mojibake(f: dict[str, Any]) -> dict[str, Any]:
    markers, total = f["c3_hits"], f["char_count"]
    if not bool(_ok_i(markers) and markers >= 0 and _ok_i(total) and total >= 1): return _err("std-charset-mojibake-repair")
    pct = (markers * 100) // total
    return {"task_id": "std-charset-mojibake-repair", "status": "valid", "likely_mojibake": markers > 0 and pct >= 5, "hit_pct": pct}

def _v_newline(f: dict[str, Any]) -> dict[str, Any]:
    crlf, lf, cr = f["crlf_cnt"], f["lf_cnt"], f["cr_cnt"]
    if not bool(_ok_i(crlf) and crlf >= 0 and _ok_i(lf) and lf >= 0 and _ok_i(cr) and cr >= 0): return _err("std-newline-crlf-lf-normalize")
    kinds = sum(1 for x in (crlf, lf, cr) if x > 0)
    return {"task_id": "std-newline-crlf-lf-normalize", "status": "valid", "mixed": kinds > 1, "total_breaks": crlf + lf + cr}

def _v_bidi(f: dict[str, Any]) -> dict[str, Any]:
    rlo, pdf = f["rlo_count"], f["pdf_count"]
    if not bool(_ok_i(rlo) and rlo >= 0 and _ok_i(pdf) and pdf >= 0): return _err("std-unicode-bidi-control-audit")
    return {"task_id": "std-unicode-bidi-control-audit", "status": "valid", "unbalanced": rlo != pdf, "trojan_risk": rlo > 0}

def _v_grapheme(f: dict[str, Any]) -> dict[str, Any]:
    ascii_n, wide_n, zwj_n = f["ascii_cnt"], f["wide_cnt"], f["zwj_cnt"]
    if not bool(_ok_i(ascii_n) and ascii_n >= 0 and _ok_i(wide_n) and wide_n >= 0 and _ok_i(zwj_n) and zwj_n >= 0): return _err("std-grapheme-cluster-segment")
    width = ascii_n + 2 * wide_n
    clusters = ascii_n + max(0, wide_n - zwj_n)
    return {"task_id": "std-grapheme-cluster-segment", "status": "valid", "display_width": width, "cluster_count": clusters}

def _v_casefold(f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["ident_a"], f["ident_b"]
    if not bool(_ok_s(a) and _ok_s(b)): return _err("std-unicode-casefold-id")
    fa, fb = a.casefold(), b.casefold()
    return {"task_id": "std-unicode-casefold-id", "status": "valid", "collides": fa == fb, "folded_a": fa}

def _v_jsonesc(f: dict[str, Any]) -> dict[str, Any]:
    esc_cnt, unpaired = f["escape_cnt"], f["unpaired_surrogates"]
    if not bool(_ok_i(esc_cnt) and esc_cnt >= 0 and _ok_i(unpaired) and unpaired >= 0): return _err("std-json-rfc8259-unicode-escape")
    return {"task_id": "std-json-rfc8259-unicode-escape", "status": "valid", "strict_valid": unpaired == 0, "escape_cnt": esc_cnt}


DISPATCH = {    "semver-precedence-sort": (("ver_a", "ver_b"), _v_semver),    "spdx-expression-normalize": (("expr",), _v_spdx),    "tz-to-rfc3339-utc": (("local_hour", "offset_hrs"), _v_tz),    "url-normalize": (("host", "port", "scheme"), _v_urlnorm),    "url-reference-resolve": (("base_dir", "rel_path"), _v_urlref),    "uuid-inspect": (("uuid_str",), _v_uuid),    "std-utf8-bom-strip-repair": (("head_hex",), _v_bom),    "std-unicode-nfc-nfd-normalize": (("ccc_seq",), _v_nfc),    "std-unicode-confusable-skeleton": (("script_list",), _v_confus),    "std-utf16-surrogate-pair-decode": (("high_dec", "low_dec"), _v_utf16),    "std-punycode-rfc3492-codec": (("label",), _v_puny),    "std-base64-rfc4648-variants": (("byte_len", "variant"), _v_b64),    "std-quoted-printable-rfc2045": (("col_limit", "line_len"), _v_qp),    "std-rfc2047-encoded-word": (("encoded_word",), _v_rfc2047),    "std-charset-mojibake-repair": (("c3_hits", "char_count"), _v_mojibake),    "std-newline-crlf-lf-normalize": (("cr_cnt", "crlf_cnt", "lf_cnt"), _v_newline),    "std-unicode-bidi-control-audit": (("pdf_count", "rlo_count"), _v_bidi),    "std-grapheme-cluster-segment": (("ascii_cnt", "wide_cnt", "zwj_cnt"), _v_grapheme),    "std-unicode-casefold-id": (("ident_a", "ident_b"), _v_casefold),    "std-json-rfc8259-unicode-escape": (("escape_cnt", "unpaired_surrogates"), _v_jsonesc),
}

def _eval_wf(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in DISPATCH:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = DISPATCH[wf]
    for k in tuple(fields.keys()):
        if k not in req:
            return _err(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return fn(fields)

def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b

def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf = None
    header_seen = False
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        s = line.strip()
        if not header_seen:
            m = _HEAD_RX.match(s)
            if m:
                header_seen = True
                wf = TITLE_INDEX.get(m.group(1).strip().lower())
            continue
        mb = _BUL_RX.match(s)
        if mb:
            k, rv = mb.group(1), mb.group(2)
            if rv in ("true", "false"):
                fields[k] = (rv == "true")
            elif _INT_RX.match(rv):
                fields[k] = int(rv)
            elif len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                fields[k] = rv[1:-1]
            else:
                fields[k] = rv
    return wf, fields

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
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        if not bullets and fields:
            return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key(s). Emit ONLY: [{pkeys}] with exact JSON types."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _eval_wf(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]

def check_grade(case_or_input: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case_or_input, output_text)
    if rt_errs:
        return rt_errs
    try:
        obj = json.loads(output_text.strip())
    except Exception:
        return ["FIX: output is not valid JSON."]
    exp = case_or_input.get("expected") if isinstance(case_or_input, dict) else None
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"} and type(obj.get("workflow")) is str and type(obj.get("fields")) is dict:
        return [] if _eq_strict(_eval_wf(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("runtime", "grade"):
        print("FIX: specify runtime or grade", file=sys.stderr)
        return 1
    mode = args[0]
    cp = Path(args[args.index("--case") + 1])
    op = Path(args[args.index("--output") + 1])
    case = json.loads(cp.read_text(encoding="utf-8"))
    out = op.read_text(encoding="utf-8")
    errs = check_runtime(case, out) if mode == "runtime" else check_grade(case, out)
    for e in errs:
        print(e)
    return 0 if not errs else 1

if __name__ == "__main__":
    raise SystemExit(main())
