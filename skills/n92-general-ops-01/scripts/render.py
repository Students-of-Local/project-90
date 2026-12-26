#!/usr/bin/env python3
"""Deterministic renderer for n92-general-ops-01."""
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


def _c_ead3(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["units"]
    if not _is_str(raw): return _bad("std-ead3-finding-aid-lint")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("std-ead3-finding-aid-lint")
    ok = sum(1 for uid, dt in rs if uid and all("0" <= c <= "9" for c in dt) and len(dt) == 4)
    return {"task_id": "std-ead3-finding-aid-lint", "status": "valid", "unit_count": len(rs), "valid_dates": ok}

def _c_eaccpf(f: dict[str, Any]) -> dict[str, Any]:
    et, yr1, yr2 = f["entity_type"], f["from_year"], f["to_year"]
    if not (_is_str(et) and _is_int(yr1) and _is_int(yr2)): return _bad("std-eac-cpf-authority-lint")
    ok = et.strip().lower() in ("person", "corporatebody", "family") and yr1 <= yr2
    return {"task_id": "std-eac-cpf-authority-lint", "status": "valid", "valid_authority": ok}

def _c_iiif(f: dict[str, Any]) -> dict[str, Any]:
    canv, annos = f["canvases"], f["annotations"]
    if not (_is_int(canv) and canv >= 0 and _is_int(annos) and annos >= 0): return _bad("std-iiif-presentation-v3-lint")
    return {"task_id": "std-iiif-presentation-v3-lint", "status": "valid", "manifest_ok": canv >= 1, "total_items": canv + annos}

def _c_udc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["notation"]
    if not _is_str(raw): return _bad("std-udc-universal-decimal-parse")
    facets = _list(raw)
    if facets is None: return _bad("std-udc-universal-decimal-parse")
    return {"task_id": "std-udc-universal-decimal-parse", "status": "valid", "main_class": facets[0][0], "facet_count": len(facets)}

def _c_bisac(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["codes"]
    if not _is_str(raw): return _bad("std-bisac-thema-subject-map")
    cs = _list(raw)
    if cs is None: return _bad("std-bisac-thema-subject-map")
    fic = sum(1 for c in cs if c.upper().startswith("FIC"))
    return {"task_id": "std-bisac-thema-subject-map", "status": "valid", "code_count": len(cs), "fiction_count": fic}

def _c_kbart(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["rows"]
    if not _is_str(raw): return _bad("std-kbart-serial-holdings-lint")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("std-kbart-serial-holdings-lint")
    bad = 0
    for a_s, b_s in rs:
        a, b = _as_int(a_s), _as_int(b_s)
        if a is None or b is None: return _bad("std-kbart-serial-holdings-lint")
        if b < a: bad += 1
    return {"task_id": "std-kbart-serial-holdings-lint", "status": "valid", "row_count": len(rs), "range_errors": bad}

def _c_ismn(f: dict[str, Any]) -> dict[str, Any]:
    code = f["ismn"]
    if not _is_str(code): return _bad("std-ismn-13-music-check-digit")
    d = "".join(c for c in code.strip() if "0" <= c <= "9")
    if len(d) != 13 or not d.startswith("9790"): return _bad("std-ismn-13-music-check-digit")
    tot = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(d[:-1]))
    chk = (10 - (tot % 10)) % 10
    return {"task_id": "std-ismn-13-music-check-digit", "status": "valid", "check_ok": chk == int(d[-1])}

def _c_istc(f: dict[str, Any]) -> dict[str, Any]:
    code = f["istc"]
    if not _is_str(code): return _bad("std-istc-textual-work-check")
    c = code.strip().replace("-", "").upper()
    ok = len(c) == 16 and all(ch in "0123456789ABCDEF" for ch in c)
    return {"task_id": "std-istc-textual-work-check", "status": "valid", "hex_len": len(c), "format_ok": ok}

def _c_isrc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["tracks"]
    if not _is_str(raw): return _bad("std-isrc-ddex-ern-xml-audit")
    ts = _list(raw)
    if ts is None: return _bad("std-isrc-ddex-ern-xml-audit")
    ok = sum(1 for t in ts if len(t.replace("-", "")) == 12)
    return {"task_id": "std-isrc-ddex-ern-xml-audit", "status": "valid", "track_count": len(ts), "valid_isrc": ok}

def _c_iso639(f: dict[str, Any]) -> dict[str, Any]:
    code = f["lang_code"]
    if not _is_str(code): return _bad("std-iso639-1-2-3-lang-crosswalk")
    c = code.strip().lower()
    cmap = {"en": "eng", "fr": "fra", "de": "deu", "es": "spa", "la": "lat"}
    if c not in cmap: return {"task_id": "std-iso639-1-2-3-lang-crosswalk", "status": "valid", "iso3": "und", "known": False}
    return {"task_id": "std-iso639-1-2-3-lang-crosswalk", "status": "valid", "iso3": cmap[c], "known": True}

def _c_iso15924(f: dict[str, Any]) -> dict[str, Any]:
    code = f["script_code"]
    if not _is_str(code): return _bad("std-iso15924-script-code-map")
    c = code.strip().title()
    smap = {"Latn": 215, "Cyrl": 220, "Grek": 200, "Hebr": 125, "Arab": 160}
    return {"task_id": "std-iso15924-script-code-map", "status": "valid", "numeric": smap.get(c, 999), "mapped": c in smap}

def _c_iso4(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["words"]
    if not _is_str(raw): return _bad("std-iso4-journal-abbrev-gen")
    ws = _list(raw)
    if ws is None: return _bad("std-iso4-journal-abbrev-gen")
    amap = {"journal": "J.", "science": "Sci.", "international": "Int.", "review": "Rev."}
    out = [amap.get(w.lower(), w) for w in ws]
    return {"task_id": "std-iso4-journal-abbrev-gen", "status": "valid", "abbrev": " ".join(out), "word_count": len(ws)}

def _c_box(f: dict[str, Any]) -> dict[str, Any]:
    raw, feet = f["boxes"], f["linear_feet"]
    if not (_is_str(raw) and _is_int(feet) and feet >= 0): return _bad("std-archival-box-folder-inventory")
    bs = _list(raw)
    if bs is None: return _bad("std-archival-box-folder-inventory")
    nums = []
    for b_s in bs:
        b = _as_int(b_s)
        if b is None or b < 1: return _bad("std-archival-box-folder-inventory")
        nums.append(b)
    contig = sorted(nums) == list(range(1, len(nums) + 1))
    return {"task_id": "std-archival-box-folder-inventory", "status": "valid", "box_count": len(nums), "contiguous": contig}

def _c_sudoc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["stems"]
    if not _is_str(raw): return _bad("std-sudoc-govdoc-callnum-sort")
    ss = _list(raw)
    if ss is None: return _bad("std-sudoc-govdoc-callnum-sort")
    return {"task_id": "std-sudoc-govdoc-callnum-sort", "status": "valid", "first_stem": sorted(ss)[0], "count": len(ss)}

def _c_mesh(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["tree_codes"]
    if not _is_str(raw): return _bad("std-mesh-tree-hierarchy-rollup")
    ts = _list(raw)
    if ts is None: return _bad("std-mesh-tree-hierarchy-rollup")
    roots = sorted({t.split(".")[0][0] for t in ts})
    return {"task_id": "std-mesh-tree-hierarchy-rollup", "status": "valid", "code_count": len(ts), "root_count": len(roots)}

def _c_warc(f: dict[str, Any]) -> dict[str, Any]:
    warc_n, cdx_n, ok_fix = f["warc_records"], f["cdx_lines"], f["fixity_ok"]
    if not (_is_int(warc_n) and warc_n >= 0 and _is_int(cdx_n) and cdx_n >= 0 and type(ok_fix) is bool): return _bad("std-archive-warc-cdx-index-audit")
    return {"task_id": "std-archive-warc-cdx-index-audit", "status": "valid", "counts_match": warc_n == cdx_n, "fixity_ok": ok_fix}

def _c_memento(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["rels"]
    if not _is_str(raw): return _bad("std-memento-rfc7089-link-parse")
    rs = _list(raw)
    if rs is None: return _bad("std-memento-rfc7089-link-parse")
    mem_n = sum(1 for r in rs if r.lower() == "memento")
    return {"task_id": "std-memento-rfc7089-link-parse", "status": "valid", "link_count": len(rs), "memento_count": mem_n}

def _c_tei(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["variants"]
    if not _is_str(raw): return _bad("std-tei-critical-apparatus-diff")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("std-tei-critical-apparatus-diff")
    wits = len({w for w, _ in rs})
    return {"task_id": "std-tei-critical-apparatus-diff", "status": "valid", "reading_count": len(rs), "witness_count": wits}

def _c_zotero(f: dict[str, Any]) -> dict[str, Any]:
    tot, miss = f["asset_count"], f["missing_assets"]
    if not (_is_int(tot) and tot >= 0 and _is_int(miss) and 0 <= miss <= tot): return _bad("std-zotero-snapshot-html-prune")
    return {"task_id": "std-zotero-snapshot-html-prune", "status": "valid", "complete": miss == 0, "present_assets": tot - miss}

def _c_cfp(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["deadlines"]
    if not _is_str(raw): return _bad("ops-web-conference-deadline-ics")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("ops-web-conference-deadline-ics")
    aoe = sum(1 for _, tz in rs if tz.upper() == "AOE")
    return {"task_id": "ops-web-conference-deadline-ics", "status": "valid", "event_count": len(rs), "aoe_count": aoe}


SPECS = {
    "std-ead3-finding-aid-lint": (("units",), _c_ead3),
    "std-eac-cpf-authority-lint": (("entity_type", "from_year", "to_year"), _c_eaccpf),
    "std-iiif-presentation-v3-lint": (("annotations", "canvases"), _c_iiif),
    "std-udc-universal-decimal-parse": (("notation",), _c_udc),
    "std-bisac-thema-subject-map": (("codes",), _c_bisac),
    "std-kbart-serial-holdings-lint": (("rows",), _c_kbart),
    "std-ismn-13-music-check-digit": (("ismn",), _c_ismn),
    "std-istc-textual-work-check": (("istc",), _c_istc),
    "std-isrc-ddex-ern-xml-audit": (("tracks",), _c_isrc),
    "std-iso639-1-2-3-lang-crosswalk": (("lang_code",), _c_iso639),
    "std-iso15924-script-code-map": (("script_code",), _c_iso15924),
    "std-iso4-journal-abbrev-gen": (("words",), _c_iso4),
    "std-archival-box-folder-inventory": (("boxes", "linear_feet"), _c_box),
    "std-sudoc-govdoc-callnum-sort": (("stems",), _c_sudoc),
    "std-mesh-tree-hierarchy-rollup": (("tree_codes",), _c_mesh),
    "std-archive-warc-cdx-index-audit": (("cdx_lines", "fixity_ok", "warc_records"), _c_warc),
    "std-memento-rfc7089-link-parse": (("rels",), _c_memento),
    "std-tei-critical-apparatus-diff": (("variants",), _c_tei),
    "std-zotero-snapshot-html-prune": (("asset_count", "missing_assets"), _c_zotero),
    "ops-web-conference-deadline-ics": (("deadlines",), _c_cfp),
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
