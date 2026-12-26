#!/usr/bin/env python3
"""Independent checker for n92-general-ops-01."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'ead 2002 / ead3 archival finding aid xml date & unitid validator': 'std-ead3-finding-aid-lint', 'eac-cpf archival authority xml validator (entitytype & existdates)': 'std-eac-cpf-authority-lint', 'iiif presentation api 3.0 manifest json-ld canvas & anno validator': 'std-iiif-presentation-v3-lint', 'universal decimal classification (udc) faceted notation parser': 'std-udc-universal-decimal-parse', 'publishing bisac subject codes mapped to editeur thema taxonomy': 'std-bisac-thema-subject-map', 'niso rp-9 kbart phase ii e-resource holdings tsv validator': 'std-kbart-serial-holdings-lint', 'iso 10957 ismn sheet-music id (979-0-...) ean-13 mod-10 check': 'std-ismn-13-music-check-digit', 'iso 21047 istc textual work identifier mod-16-3 check validator': 'std-istc-textual-work-check', 'ddex ern xml release notification audited for isrc, upc & territory': 'std-isrc-ddex-ern-xml-audit', 'iso 639-1, iso 639-2/b, iso 639-2/t & iso 639-3 language crosswalk': 'std-iso639-1-2-3-lang-crosswalk', 'iso 15924 4-letter & numeric writing-script codes mapper (latn/hans)': 'std-iso15924-script-code-map', 'serial journal titles abbreviated per iso 4 & issn ltwa rules': 'std-iso4-journal-abbrev-gen', 'manuscript box/folder csv audited for contiguous numbering & feet': 'std-archival-box-folder-inventory', 'us gpo sudoc classification numbers parsed & sorted in shelf order': 'std-sudoc-govdoc-callnum-sort', 'nlm mesh descriptor ids & tree codes (c19.246) rolled up to roots': 'std-mesh-tree-hierarchy-rollup', 'iso 28500 warc headers & cdx web-archive index audited for fixity': 'std-archive-warc-cdx-index-audit', 'rfc 7089 memento http headers & timemap link-relation parser': 'std-memento-rfc7089-link-parse', 'tei xml <app>/<rdg> critical apparatus to per-witness variant matrix': 'std-tei-critical-apparatus-diff', 'web-citation snapshot tree audited for missing assets & memento date': 'std-zotero-snapshot-html-prune', 'academic cfp deadline json (aoe/utc) to tz-resolved .ics calendar pack': 'ops-web-conference-deadline-ics'}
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


def _v_ead3(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["units"]
    if not _ok_s(raw): return _err("std-ead3-finding-aid-lint")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("std-ead3-finding-aid-lint")
    ok = sum(1 for uid, dt in rs if uid and all("0" <= c <= "9" for c in dt) and len(dt) == 4)
    return {"task_id": "std-ead3-finding-aid-lint", "status": "valid", "unit_count": len(rs), "valid_dates": ok}

def _v_eaccpf(f: dict[str, Any]) -> dict[str, Any]:
    et, yr1, yr2 = f["entity_type"], f["from_year"], f["to_year"]
    if not bool(_ok_s(et) and _ok_i(yr1) and _ok_i(yr2)): return _err("std-eac-cpf-authority-lint")
    ok = et.strip().lower() in ("person", "corporatebody", "family") and yr1 <= yr2
    return {"task_id": "std-eac-cpf-authority-lint", "status": "valid", "valid_authority": ok}

def _v_iiif(f: dict[str, Any]) -> dict[str, Any]:
    canv, annos = f["canvases"], f["annotations"]
    if not bool(_ok_i(canv) and canv >= 0 and _ok_i(annos) and annos >= 0): return _err("std-iiif-presentation-v3-lint")
    return {"task_id": "std-iiif-presentation-v3-lint", "status": "valid", "manifest_ok": canv >= 1, "total_items": canv + annos}

def _v_udc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["notation"]
    if not _ok_s(raw): return _err("std-udc-universal-decimal-parse")
    facets = _items(raw)
    if facets is None: return _err("std-udc-universal-decimal-parse")
    return {"task_id": "std-udc-universal-decimal-parse", "status": "valid", "main_class": facets[0][0], "facet_count": len(facets)}

def _v_bisac(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["codes"]
    if not _ok_s(raw): return _err("std-bisac-thema-subject-map")
    cs = _items(raw)
    if cs is None: return _err("std-bisac-thema-subject-map")
    fic = sum(1 for c in cs if c.upper().startswith("FIC"))
    return {"task_id": "std-bisac-thema-subject-map", "status": "valid", "code_count": len(cs), "fiction_count": fic}

def _v_kbart(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["rows"]
    if not _ok_s(raw): return _err("std-kbart-serial-holdings-lint")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("std-kbart-serial-holdings-lint")
    bad = 0
    for a_s, b_s in rs:
        a, b = _to_int(a_s), _to_int(b_s)
        if a is None or b is None: return _err("std-kbart-serial-holdings-lint")
        if b < a: bad += 1
    return {"task_id": "std-kbart-serial-holdings-lint", "status": "valid", "row_count": len(rs), "range_errors": bad}

def _v_ismn(f: dict[str, Any]) -> dict[str, Any]:
    code = f["ismn"]
    if not _ok_s(code): return _err("std-ismn-13-music-check-digit")
    d = "".join(c for c in code.strip() if "0" <= c <= "9")
    if len(d) != 13 or not d.startswith("9790"): return _err("std-ismn-13-music-check-digit")
    tot = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(d[:-1]))
    chk = (10 - (tot % 10)) % 10
    return {"task_id": "std-ismn-13-music-check-digit", "status": "valid", "check_ok": chk == int(d[-1])}

def _v_istc(f: dict[str, Any]) -> dict[str, Any]:
    code = f["istc"]
    if not _ok_s(code): return _err("std-istc-textual-work-check")
    c = code.strip().replace("-", "").upper()
    ok = len(c) == 16 and all(ch in "0123456789ABCDEF" for ch in c)
    return {"task_id": "std-istc-textual-work-check", "status": "valid", "hex_len": len(c), "format_ok": ok}

def _v_isrc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["tracks"]
    if not _ok_s(raw): return _err("std-isrc-ddex-ern-xml-audit")
    ts = _items(raw)
    if ts is None: return _err("std-isrc-ddex-ern-xml-audit")
    ok = sum(1 for t in ts if len(t.replace("-", "")) == 12)
    return {"task_id": "std-isrc-ddex-ern-xml-audit", "status": "valid", "track_count": len(ts), "valid_isrc": ok}

def _v_iso639(f: dict[str, Any]) -> dict[str, Any]:
    code = f["lang_code"]
    if not _ok_s(code): return _err("std-iso639-1-2-3-lang-crosswalk")
    c = code.strip().lower()
    cmap = {"en": "eng", "fr": "fra", "de": "deu", "es": "spa", "la": "lat"}
    if c not in cmap: return {"task_id": "std-iso639-1-2-3-lang-crosswalk", "status": "valid", "iso3": "und", "known": False}
    return {"task_id": "std-iso639-1-2-3-lang-crosswalk", "status": "valid", "iso3": cmap[c], "known": True}

def _v_iso15924(f: dict[str, Any]) -> dict[str, Any]:
    code = f["script_code"]
    if not _ok_s(code): return _err("std-iso15924-script-code-map")
    c = code.strip().title()
    smap = {"Latn": 215, "Cyrl": 220, "Grek": 200, "Hebr": 125, "Arab": 160}
    return {"task_id": "std-iso15924-script-code-map", "status": "valid", "numeric": smap.get(c, 999), "mapped": c in smap}

def _v_iso4(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["words"]
    if not _ok_s(raw): return _err("std-iso4-journal-abbrev-gen")
    ws = _items(raw)
    if ws is None: return _err("std-iso4-journal-abbrev-gen")
    amap = {"journal": "J.", "science": "Sci.", "international": "Int.", "review": "Rev."}
    out = [amap.get(w.lower(), w) for w in ws]
    return {"task_id": "std-iso4-journal-abbrev-gen", "status": "valid", "abbrev": " ".join(out), "word_count": len(ws)}

def _v_box(f: dict[str, Any]) -> dict[str, Any]:
    raw, feet = f["boxes"], f["linear_feet"]
    if not bool(_ok_s(raw) and _ok_i(feet) and feet >= 0): return _err("std-archival-box-folder-inventory")
    bs = _items(raw)
    if bs is None: return _err("std-archival-box-folder-inventory")
    nums = []
    for b_s in bs:
        b = _to_int(b_s)
        if b is None or b < 1: return _err("std-archival-box-folder-inventory")
        nums.append(b)
    contig = sorted(nums) == list(range(1, len(nums) + 1))
    return {"task_id": "std-archival-box-folder-inventory", "status": "valid", "box_count": len(nums), "contiguous": contig}

def _v_sudoc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["stems"]
    if not _ok_s(raw): return _err("std-sudoc-govdoc-callnum-sort")
    ss = _items(raw)
    if ss is None: return _err("std-sudoc-govdoc-callnum-sort")
    return {"task_id": "std-sudoc-govdoc-callnum-sort", "status": "valid", "first_stem": sorted(ss)[0], "count": len(ss)}

def _v_mesh(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["tree_codes"]
    if not _ok_s(raw): return _err("std-mesh-tree-hierarchy-rollup")
    ts = _items(raw)
    if ts is None: return _err("std-mesh-tree-hierarchy-rollup")
    roots = sorted({t.split(".")[0][0] for t in ts})
    return {"task_id": "std-mesh-tree-hierarchy-rollup", "status": "valid", "code_count": len(ts), "root_count": len(roots)}

def _v_warc(f: dict[str, Any]) -> dict[str, Any]:
    warc_n, cdx_n, ok_fix = f["warc_records"], f["cdx_lines"], f["fixity_ok"]
    if not bool(_ok_i(warc_n) and warc_n >= 0 and _ok_i(cdx_n) and cdx_n >= 0 and type(ok_fix) is bool): return _err("std-archive-warc-cdx-index-audit")
    return {"task_id": "std-archive-warc-cdx-index-audit", "status": "valid", "counts_match": warc_n == cdx_n, "fixity_ok": ok_fix}

def _v_memento(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["rels"]
    if not _ok_s(raw): return _err("std-memento-rfc7089-link-parse")
    rs = _items(raw)
    if rs is None: return _err("std-memento-rfc7089-link-parse")
    mem_n = sum(1 for r in rs if r.lower() == "memento")
    return {"task_id": "std-memento-rfc7089-link-parse", "status": "valid", "link_count": len(rs), "memento_count": mem_n}

def _v_tei(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["variants"]
    if not _ok_s(raw): return _err("std-tei-critical-apparatus-diff")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("std-tei-critical-apparatus-diff")
    wits = len({w for w, _ in rs})
    return {"task_id": "std-tei-critical-apparatus-diff", "status": "valid", "reading_count": len(rs), "witness_count": wits}

def _v_zotero(f: dict[str, Any]) -> dict[str, Any]:
    tot, miss = f["asset_count"], f["missing_assets"]
    if not bool(_ok_i(tot) and tot >= 0 and _ok_i(miss) and 0 <= miss <= tot): return _err("std-zotero-snapshot-html-prune")
    return {"task_id": "std-zotero-snapshot-html-prune", "status": "valid", "complete": miss == 0, "present_assets": tot - miss}

def _v_cfp(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["deadlines"]
    if not _ok_s(raw): return _err("ops-web-conference-deadline-ics")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("ops-web-conference-deadline-ics")
    aoe = sum(1 for _, tz in rs if tz.upper() == "AOE")
    return {"task_id": "ops-web-conference-deadline-ics", "status": "valid", "event_count": len(rs), "aoe_count": aoe}


DISPATCH = {
    "std-ead3-finding-aid-lint": (("units",), _v_ead3),
    "std-eac-cpf-authority-lint": (("entity_type", "from_year", "to_year"), _v_eaccpf),
    "std-iiif-presentation-v3-lint": (("annotations", "canvases"), _v_iiif),
    "std-udc-universal-decimal-parse": (("notation",), _v_udc),
    "std-bisac-thema-subject-map": (("codes",), _v_bisac),
    "std-kbart-serial-holdings-lint": (("rows",), _v_kbart),
    "std-ismn-13-music-check-digit": (("ismn",), _v_ismn),
    "std-istc-textual-work-check": (("istc",), _v_istc),
    "std-isrc-ddex-ern-xml-audit": (("tracks",), _v_isrc),
    "std-iso639-1-2-3-lang-crosswalk": (("lang_code",), _v_iso639),
    "std-iso15924-script-code-map": (("script_code",), _v_iso15924),
    "std-iso4-journal-abbrev-gen": (("words",), _v_iso4),
    "std-archival-box-folder-inventory": (("boxes", "linear_feet"), _v_box),
    "std-sudoc-govdoc-callnum-sort": (("stems",), _v_sudoc),
    "std-mesh-tree-hierarchy-rollup": (("tree_codes",), _v_mesh),
    "std-archive-warc-cdx-index-audit": (("cdx_lines", "fixity_ok", "warc_records"), _v_warc),
    "std-memento-rfc7089-link-parse": (("rels",), _v_memento),
    "std-tei-critical-apparatus-diff": (("variants",), _v_tei),
    "std-zotero-snapshot-html-prune": (("asset_count", "missing_assets"), _v_zotero),
    "ops-web-conference-deadline-ics": (("deadlines",), _v_cfp),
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
