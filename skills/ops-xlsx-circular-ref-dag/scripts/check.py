#!/usr/bin/env python3
"""Independent verifier for ops-xlsx-circular-ref-dag (15 office & document QA standards)."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
import json
import math
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "xlsx_cycle_dag": "ops-xlsx-circular-ref-dag",
    "docx_headings": "ops-docx-heading-hierarchy-lint",
    "slide_style_qa": "ops-slide-deck-style-bounds",
    "pdf_tab_order": "ops-pdf-acroform-tab-order",
    "pdf_redact_scan": "ops-pdf-redaction-leak-scan",
    "docx_tbl_widths": "ops-docx-table-column-width-qa",
    "doc_fig_tbl_ref": "ops-doc-crossref-figure-table",
    "docx_footnotes": "ops-docx-footnote-numbering-qa",
    "slide_a11y_qa": "ops-slide-accessibility-order",
    "pct_sum_qa": "ops-spreadsheet-percent-sum-qa",
    "cost_tree_rollup": "ops-csv-hierarchy-rollups",
    "lease_sqft_alloc": "ops-office-lease-sqft-allocate",
    "catering_perdiem": "ops-office-catering-perdiem-calc",
    "timesheet_util": "ops-timesheet-billable-util",
    "pricing_tier_qa": "ops-proposal-pricing-tier-check",
}

REQUIRED_BY_TASK: dict[str, frozenset[str]] = {
    "ops-xlsx-circular-ref-dag": frozenset({"cells"}),
    "ops-docx-heading-hierarchy-lint": frozenset({"blocks"}),
    "ops-slide-deck-style-bounds": frozenset({"slide_width_pt", "slide_height_pt", "slides"}),
    "ops-pdf-acroform-tab-order": frozenset({"widgets"}),
    "ops-pdf-redaction-leak-scan": frozenset({"spans", "black_rects"}),
    "ops-docx-table-column-width-qa": frozenset({"page_width_twips", "margin_left_twips", "margin_right_twips", "tables"}),
    "ops-doc-crossref-figure-table": frozenset({"captions", "references"}),
    "ops-docx-footnote-numbering-qa": frozenset({"markers", "definitions"}),
    "ops-slide-accessibility-order": frozenset({"slides"}),
    "ops-spreadsheet-percent-sum-qa": frozenset({"groups"}),
    "ops-csv-hierarchy-rollups": frozenset({"nodes"}),
    "ops-office-lease-sqft-allocate": frozenset({"common_sqft", "monthly_rent_cents", "monthly_cam_cents", "departments"}),
    "ops-office-catering-perdiem-calc": frozenset({"headcount", "dietary_counts", "subtotal_cents", "tax_cents", "tip_cents", "delivery_cents", "gsa_cap_cents"}),
    "ops-timesheet-billable-util": frozenset({"ot_threshold_min", "entries"}),
    "ops-proposal-pricing-tier-check": frozenset({"unit_cost_cents", "min_margin_bp", "tiers"}),
}


def _strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for k, v in pairs:
        if k in res:
            raise ValueError("duplicate key")
        res[k] = v
    return res


def _forbid_nonfinite(tok: str) -> Any:
    raise ValueError(f"forbidden constant {tok}")


def _safe_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _parse_json(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_strict_pairs, parse_constant=_forbid_nonfinite, parse_int=_safe_int)


def _exact_eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if a.keys() != b.keys():
            return False
        return all(_exact_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_exact_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return math.isfinite(a) and math.isfinite(b) and a == b
    return a == b


def _bad(tid: str, code: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": code}


def _i_bound(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _ascii_tok(v: Any, limit: int = 48) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= limit):
        return None
    return v if all(33 <= ord(ch) <= 126 for ch in v) else None


def _clean_str(v: Any, limit: int = 256, allow_blank: bool = False) -> str | None:
    if type(v) is not str or len(v) > limit:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in v):
        return None
    if not allow_blank and not v.strip():
        return None
    return v


def _split_a1(ref: Any) -> tuple[int, int] | None:
    if type(ref) is not str or not ref:
        return None
    i = 0
    while i < len(ref) and "A" <= ref[i] <= "Z":
        i += 1
    if not (1 <= i <= 3) or i == len(ref):
        return None
    letters, digits = ref[:i], ref[i:]
    if not (1 <= len(digits) <= 7) or digits[0] == "0" or not all("0" <= c <= "9" for c in digits):
        return None
    col = 0
    for ch in letters:
        col = col * 26 + (ord(ch) - ord("A") + 1)
    row = int(digits)
    if col > 16384 or row > 1048576:
        return None
    return col, row


def _col_label(col: int) -> str:
    acc = ""
    while col > 0:
        col -= 1
        acc = chr(ord("A") + (col % 26)) + acc
        col //= 26
    return acc


def _unroll_ref(spec: Any) -> list[str] | None:
    if type(spec) is not str:
        return None
    if ":" not in spec:
        return [spec] if _split_a1(spec) is not None else None
    a, sep, b = spec.partition(":")
    if ":" in b:
        return None
    pa, pb = _split_a1(a), _split_a1(b)
    if pa is None or pb is None or pa[0] > pb[0] or pa[1] > pb[1]:
        return None
    if (pb[0] - pa[0] + 1) * (pb[1] - pa[1] + 1) > 64:
        return None
    return [f"{_col_label(c)}{r}" for c in range(pa[0], pb[0] + 1) for r in range(pa[1], pb[1] + 1)]


def _tarjan_cycle_members(nodes: set[str], adj: dict[str, set[str]]) -> list[str]:
    index_counter = 0
    idx: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    cyc: set[str] = set()

    for start in sorted(nodes):
        if start in idx:
            continue
        call_stack: list[tuple[str, list[str], int]] = [(start, sorted(adj[start]), 0)]
        idx[start] = low[start] = index_counter
        index_counter += 1
        stack.append(start)
        on_stack.add(start)
        while call_stack:
            u, nbrs, pos = call_stack[-1]
            if pos < len(nbrs):
                call_stack[-1] = (u, nbrs, pos + 1)
                w = nbrs[pos]
                if w not in idx:
                    idx[w] = low[w] = index_counter
                    index_counter += 1
                    stack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, sorted(adj[w]), 0))
                elif w in on_stack:
                    if idx[w] < low[u]:
                        low[u] = idx[w]
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    if low[u] < low[parent]:
                        low[parent] = low[u]
                if low[u] == idx[u]:
                    comp: list[str] = []
                    while True:
                        w = stack.pop()
                        on_stack.remove(w)
                        comp.append(w)
                        if w == u:
                            break
                    if len(comp) > 1 or u in adj[u]:
                        cyc.update(comp)
    return sorted(cyc)


def _v_xlsx_cycle(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cells = d["cells"]
    if type(cells) is not list or not (1 <= len(cells) <= 64):
        return _bad(tid, "bad_cells")
    nodes: set[str] = set()
    defs: set[str] = set()
    fwd: dict[str, set[str]] = {}
    rev: dict[str, set[str]] = {}
    for item in cells:
        if type(item) is not dict or set(item) != {"cell", "deps"}:
            return _bad(tid, "bad_shape")
        c = item["cell"]
        if _split_a1(c) is None or c in defs:
            return _bad(tid, "bad_cell")
        deps = item["deps"]
        if type(deps) is not list or len(deps) > 32:
            return _bad(tid, "bad_deps")
        defs.add(c)
        nodes.add(c)
        fwd.setdefault(c, set())
        rev.setdefault(c, set())
        for tok in deps:
            srcs = _unroll_ref(tok)
            if srcs is None:
                return _bad(tid, "bad_ref")
            for s in srcs:
                nodes.add(s)
                fwd.setdefault(s, set()).add(c)
                fwd.setdefault(c, set())
                rev.setdefault(c, set()).add(s)
                rev.setdefault(s, set())
    if len(nodes) > 128:
        return _bad(tid, "too_large")
    edges = sum(len(v) for v in fwd.values())
    cyc = _tarjan_cycle_members(nodes, fwd)
    if cyc:
        return {
            "task_id": tid, "status": "valid", "node_count": len(nodes), "edge_count": edges,
            "has_cycle": True, "cycle_cells": cyc, "topo_order": [], "max_depth": 0,
        }
    rem = {u: len(rev[u]) for u in nodes}
    topo: list[str] = []
    ready = sorted(u for u, deg in rem.items() if deg == 0)
    while ready:
        u = ready.pop(0)
        topo.append(u)
        for v in fwd[u]:
            rem[v] -= 1
            if rem[v] == 0:
                ready.append(v)
                ready.sort()
    memo: dict[str, int] = {}
    for u in topo:
        memo[u] = max((memo[p] + 1 for p in rev[u]), default=0)
    return {
        "task_id": tid, "status": "valid", "node_count": len(nodes), "edge_count": edges,
        "has_cycle": False, "cycle_cells": [], "topo_order": topo, "max_depth": max(memo.values(), default=0),
    }


def _v_docx_headings(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    blocks = d["blocks"]
    if type(blocks) is not list or not (1 <= len(blocks) <= 64):
        return _bad(tid, "bad_blocks")
    seq: list[tuple[int, str, int | None, bool]] = []
    last_p = -1
    for b in blocks:
        if type(b) is not dict or set(b) != {"para_index", "kind", "level", "text"}:
            return _bad(tid, "bad_shape")
        p = _i_bound(b["para_index"], 0, 100000)
        k = b["kind"]
        t = _clean_str(b["text"], 256, allow_blank=True)
        if p is None or p <= last_p or k not in ("heading", "body") or t is None:
            return _bad(tid, "bad_block")
        if k == "heading":
            lv = _i_bound(b["level"], 1, 6)
            if lv is None or not t.strip():
                return _bad(tid, "bad_value")
            seq.append((p, k, lv, True))
        else:
            if b["level"] is not None:
                return _bad(tid, "bad_body")
            seq.append((p, k, None, bool(t.strip())))
        last_p = p
    # Track open heading stack to detect empty sections independently
    stack: list[tuple[int, int, bool]] = []  # (para_index, level, saw_body)
    skipped: list[int] = []
    empty_sec: list[int] = []
    h_count = 0
    first_bad = False
    prev_h: int | None = None
    for p, k, lv, nonempty in seq:
        if k == "body":
            if nonempty:
                stack = [(sp, slv, True) for sp, slv, _ in stack]
        else:
            assert lv is not None
            while stack and stack[-1][1] >= lv:
                sp, _slv, saw = stack.pop()
                if not saw:
                    empty_sec.append(sp)
            h_count += 1
            if prev_h is None:
                first_bad = lv != 1
            elif lv > prev_h + 1:
                skipped.append(p)
            prev_h = lv
            stack.append((p, lv, False))
    while stack:
        sp, _slv, saw = stack.pop()
        if not saw:
            empty_sec.append(sp)
    empty_sec.sort()
    return {
        "task_id": tid, "status": "valid", "heading_count": h_count,
        "skipped_level_indices": skipped, "empty_section_indices": empty_sec,
        "first_heading_not_h1": first_bad,
        "pass_all": h_count > 0 and not first_bad and not skipped and not empty_sec,
    }


def _v_slide_style(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    sw = _i_bound(d["slide_width_pt"], 100, 10000)
    sh = _i_bound(d["slide_height_pt"], 100, 10000)
    slides = d["slides"]
    if sw is None or sh is None or type(slides) is not list or not (1 <= len(slides) <= 32):
        return _bad(tid, "bad_deck")
    s_seen: set[int] = set()
    small: list[str] = []
    over_b: list[int] = []
    over_w: list[str] = []
    over_bx: list[str] = []
    for sl in slides:
        if type(sl) is not dict or set(sl) != {"slide_num", "runs", "bullets", "boxes"}:
            return _bad(tid, "bad_shape")
        sn = _i_bound(sl["slide_num"], 1, 999)
        if sn is None or sn in s_seen:
            return _bad(tid, "bad_value")
        s_seen.add(sn)
        if type(sl["runs"]) is not list or type(sl["bullets"]) is not list or type(sl["boxes"]) is not list:
            return _bad(tid, "bad_shape")
        r_seen: set[str] = set()
        for r in sl["runs"]:
            if type(r) is not dict or set(r) != {"run_id", "font_pt"}:
                return _bad(tid, "bad_run")
            rid = _ascii_tok(r["run_id"])
            pt = _i_bound(r["font_pt"], 1, 500)
            if rid is None or pt is None or rid in r_seen:
                return _bad(tid, "bad_run")
            r_seen.add(rid)
            if pt < 14:
                small.append(f"s{sn}:{rid}")
        if len(sl["bullets"]) > 5:
            over_b.append(sn)
        for idx, b in enumerate(sl["bullets"], 1):
            bt = _clean_str(b, 256, allow_blank=False)
            if bt is None:
                return _bad(tid, "bad_bullet")
            if len(bt.split()) > 12:
                over_w.append(f"s{sn}:b{idx}")
        b_seen: set[str] = set()
        for bx in sl["boxes"]:
            if type(bx) is not dict or set(bx) != {"box_id", "x_pt", "y_pt", "w_pt", "h_pt"}:
                return _bad(tid, "bad_box")
            bid = _ascii_tok(bx["box_id"])
            x = _i_bound(bx["x_pt"], -10000, 10000)
            y = _i_bound(bx["y_pt"], -10000, 10000)
            w = _i_bound(bx["w_pt"], 1, 10000)
            h = _i_bound(bx["h_pt"], 1, 10000)
            if bid is None or bid in b_seen or None in (x, y, w, h):
                return _bad(tid, "bad_box")
            b_seen.add(bid)
            assert x is not None and y is not None and w is not None and h is not None
            if not (0 <= x and 0 <= y and x + w <= sw and y + h <= sh):
                over_bx.append(f"s{sn}:{bid}")
    return {
        "task_id": tid, "status": "valid",
        "small_font_runs": sorted(small), "over_bullet_slides": sorted(over_b),
        "over_word_bullets": sorted(over_w), "overflow_boxes": sorted(over_bx),
        "pass_all": not (small or over_b or over_w or over_bx),
    }


def _rect_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _v_pdf_tab(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ws = d["widgets"]
    if type(ws) is not list or not (1 <= len(ws) <= 64):
        return _bad(tid, "bad_widgets")
    seen: set[str] = set()
    pages: dict[int, list[tuple[str, int, tuple[int, int, int, int]]]] = {}
    no_tu: list[str] = []
    for w in ws:
        if type(w) is not dict or set(w) != {"field_id", "page", "tab_index", "x0", "y0", "x1", "y1", "tooltip"}:
            return _bad(tid, "bad_shape")
        fid = _ascii_tok(w["field_id"])
        pg = _i_bound(w["page"], 1, 9999)
        tab = _i_bound(w["tab_index"], 0, 9999)
        coords = tuple(_i_bound(w[k], 0, 10000) for k in ("x0", "y0", "x1", "y1"))
        tu = w["tooltip"]
        if fid is None or fid in seen or pg is None or tab is None or any(c is None for c in coords):
            return _bad(tid, "bad_widget")
        x0, y0, x1, y1 = coords  # type: ignore[misc]
        if x1 <= x0 or y1 <= y0:
            return _bad(tid, "bad_rect")
        if tu is not None and _clean_str(tu, 200, allow_blank=True) is None:
            return _bad(tid, "bad_value")
        seen.add(fid)
        if tu is None or not tu.strip():
            no_tu.append(fid)
        pages.setdefault(pg, []).append((fid, tab, (x0, y0, x1, y1)))
    exp_ord: list[str] = []
    scram: list[int] = []
    ov: list[str] = []
    for pg in sorted(pages):
        lst = pages[pg]
        if len({x[1] for x in lst}) != len(lst):
            return _bad(tid, "dup_tab")
        vis = [x[0] for x in sorted(lst, key=lambda x: (x[2][1], x[2][0], x[0]))]
        tb = [x[0] for x in sorted(lst, key=lambda x: x[1])]
        exp_ord.extend(vis)
        if vis != tb:
            scram.append(pg)
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                if _rect_overlap(lst[i][2], lst[j][2]):
                    u, v = sorted((lst[i][0], lst[j][0]))
                    ov.append(f"{u}|{v}")
    return {
        "task_id": tid, "status": "valid", "expected_order": exp_ord,
        "scrambled_pages": scram, "overlapping_pairs": sorted(ov),
        "missing_tooltip_ids": sorted(no_tu), "pass_all": not (scram or ov or no_tu),
    }


def _v_pdf_redact(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spans, rects = d["spans"], d["black_rects"]
    if type(spans) is not list or type(rects) is not list or len(spans) > 64 or len(rects) > 64:
        return _bad(tid, "bad_lists")
    if not spans:
        return _bad(tid, "empty")
    s_list: list[tuple[str, int, str, tuple[int, int, int, int]]] = []
    s_ids: set[str] = set()
    for s in spans:
        if type(s) is not dict or set(s) != {"span_id", "page", "text", "x0", "y0", "x1", "y1"}:
            return _bad(tid, "bad_shape")
        sid = _ascii_tok(s["span_id"])
        pg = _i_bound(s["page"], 1, 9999)
        txt = _clean_str(s["text"], 256, allow_blank=True)
        c = tuple(_i_bound(s[k], 0, 10000) for k in ("x0", "y0", "x1", "y1"))
        if sid is None or sid in s_ids or pg is None or txt is None or any(v is None for v in c) or c[2] <= c[0] or c[3] <= c[1]:  # type: ignore[operator]
            return _bad(tid, "bad_span")
        s_ids.add(sid)
        s_list.append((sid, pg, txt, c))  # type: ignore[arg-type]
    by_pg: dict[int, list[tuple[int, int, int, int]]] = {}
    r_ids: set[str] = set()
    for r in rects:
        if type(r) is not dict or set(r) != {"rect_id", "page", "x0", "y0", "x1", "y1"}:
            return _bad(tid, "bad_shape")
        rid = _ascii_tok(r["rect_id"])
        pg = _i_bound(r["page"], 1, 9999)
        c = tuple(_i_bound(r[k], 0, 10000) for k in ("x0", "y0", "x1", "y1"))
        if rid is None or rid in r_ids or pg is None or any(v is None for v in c) or c[2] <= c[0] or c[3] <= c[1]:  # type: ignore[operator]
            return _bad(tid, "bad_rect")
        r_ids.add(rid)
        by_pg.setdefault(pg, []).append(c)  # type: ignore[arg-type]
    leaked = [
        (sid, len(txt.strip()))
        for sid, pg, txt, box in s_list
        if txt.strip() and any(_rect_overlap(box, rb) for rb in by_pg.get(pg, ()))
    ]
    return {
        "task_id": tid, "status": "valid",
        "leaked_span_ids": sorted(x[0] for x in leaked),
        "leak_count": len(leaked),
        "leaked_chars": sum(x[1] for x in leaked),
        "pass_all": not leaked,
    }


def _v_docx_tbl(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    pw = _i_bound(d["page_width_twips"], 1000, 50000)
    ml = _i_bound(d["margin_left_twips"], 0, 25000)
    mr = _i_bound(d["margin_right_twips"], 0, 25000)
    if pw is None or ml is None or mr is None or pw <= ml + mr:
        return _bad(tid, "bad_dims")
    tables = d["tables"]
    if type(tables) is not list or not (1 <= len(tables) <= 32):
        return _bad(tid, "bad_tables")
    avail = pw - ml - mr
    seen: set[str] = set()
    ov: list[str] = []
    col: list[str] = []
    for tb in tables:
        if type(tb) is not dict or set(tb) != {"table_id", "grid_cols_twips"}:
            return _bad(tid, "bad_shape")
        tbid = _ascii_tok(tb["table_id"])
        gc = tb["grid_cols_twips"]
        if tbid is None or tbid in seen or type(gc) is not list or not (1 <= len(gc) <= 32):
            return _bad(tid, "bad_table")
        seen.add(tbid)
        ws = [_i_bound(x, -50000, 50000) for x in gc]
        if any(x is None for x in ws):
            return _bad(tid, "bad_value")
        iws = [int(x) for x in ws if x is not None]
        if min(iws) <= 0:
            col.append(tbid)
        if sum(iws) > avail:
            ov.append(tbid)
    return {
        "task_id": tid, "status": "valid", "printable_width_twips": avail,
        "overflowing_tables": sorted(ov), "collapsed_col_tables": sorted(col),
        "pass_all": not ov and not col,
    }


def _v_fig_tbl(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    caps, refs = d["captions"], d["references"]
    if type(caps) is not list or type(refs) is not list or len(caps) > 64 or len(refs) > 128:
        return _bad(tid, "bad_lists")
    if not caps and not refs:
        return _bad(tid, "empty_doc")
    by_k: dict[str, list[int]] = {"Figure": [], "Table": []}
    cset: set[tuple[str, int]] = set()
    for c in caps:
        if type(c) is not dict or set(c) != {"kind", "num"}:
            return _bad(tid, "bad_shape")
        k, n = c["kind"], _i_bound(c["num"], 1, 999)
        if type(k) is not str or k not in by_k or n is None:
            return _bad(tid, "bad_value")
        by_k[k].append(n)
        cset.add((k, n))
    rset: set[tuple[str, int]] = set()
    for r in refs:
        if type(r) is not dict or set(r) != {"kind", "num"}:
            return _bad(tid, "bad_shape")
        k, n = r["kind"], _i_bound(r["num"], 1, 999)
        if type(k) is not str or k not in by_k or n is None:
            return _bad(tid, "bad_ref")
        rset.add((k, n))
    fseq, tseq = by_k["Figure"], by_k["Table"]
    fok = fseq == list(range(1, len(fseq) + 1))
    tok = tseq == list(range(1, len(tseq) + 1))
    fgaps = sorted(set(range(1, max(fseq, default=0) + 1)) - set(fseq))
    tgaps = sorted(set(range(1, max(tseq, default=0) + 1)) - set(tseq))
    unres = sorted(f"{k} {n}" for k, n in rset - cset)
    unref = sorted(f"{k} {n}" for k, n in cset - rset)
    return {
        "task_id": tid, "status": "valid",
        "figure_sequence_ok": fok, "table_sequence_ok": tok,
        "figure_gaps": fgaps, "table_gaps": tgaps,
        "unresolved_refs": unres, "unreferenced_captions": unref,
        "pass_all": fok and tok and not fgaps and not tgaps and not unres,
    }


def _v_footnotes(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ms_raw, ds_raw = d["markers"], d["definitions"]
    if type(ms_raw) is not list or type(ds_raw) is not list or len(ms_raw) > 64 or len(ds_raw) > 64:
        return _bad(tid, "bad_lists")
    if not ms_raw and not ds_raw:
        return _bad(tid, "empty")
    ms = [_i_bound(x, 1, 9999) for x in ms_raw]
    if any(x is None for x in ms):
        return _bad(tid, "bad_marker")
    ds = [_i_bound(x, 1, 9999) for x in ds_raw]
    if any(x is None for x in ds):
        return _bad(tid, "bad_value")
    mi = [int(x) for x in ms if x is not None]
    di = [int(x) for x in ds if x is not None]
    cm, cd = Counter(mi), Counter(di)
    dm = sorted(k for k, v in cm.items() if v > 1)
    dd = sorted(k for k, v in cd.items() if v > 1)
    miss = sorted(set(mi) - set(di))
    orph = sorted(set(di) - set(mi))
    seq_ok = (mi == list(range(1, len(mi) + 1))) and (di == list(range(1, len(di) + 1)))
    return {
        "task_id": tid, "status": "valid", "sequential_ok": seq_ok,
        "duplicate_markers": dm, "duplicate_definitions": dd,
        "missing_definitions": miss, "orphan_definitions": orph,
        "pass_all": seq_ok and not dm and not dd and not miss and not orph,
    }


def _v_slide_a11y(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    slides = d["slides"]
    if type(slides) is not list or not (1 <= len(slides) <= 32):
        return _bad(tid, "bad_slides")
    seen_s: set[int] = set()
    miss_alt: list[str] = []
    ooo: list[int] = []
    for sl in slides:
        if type(sl) is not dict or set(sl) != {"slide_num", "shapes"}:
            return _bad(tid, "bad_shape")
        sn = _i_bound(sl["slide_num"], 1, 999)
        shs = sl["shapes"]
        if sn is None or sn in seen_s or type(shs) is not list or not (1 <= len(shs) <= 32):
            return _bad(tid, "bad_slide")
        seen_s.add(sn)
        sids: set[str] = set()
        zs: set[int] = set()
        rows: list[tuple[str, int, int, int]] = []
        for sh in shs:
            if type(sh) is not dict or set(sh) != {"shape_id", "kind", "decorative", "alt_text", "z_order", "top_pt", "left_pt"}:
                return _bad(tid, "bad_shape")
            sid = _ascii_tok(sh["shape_id"])
            k = sh["kind"]
            dec = sh["decorative"]
            alt = sh["alt_text"]
            z = _i_bound(sh["z_order"], 0, 9999)
            tp = _i_bound(sh["top_pt"], 0, 10000)
            lf = _i_bound(sh["left_pt"], 0, 10000)
            if sid is None or sid in sids or k not in ("text", "image", "chart") or type(dec) is not bool or z is None or z in zs or tp is None or lf is None:
                return _bad(tid, "bad_value")
            if alt is not None and _clean_str(alt, 256, allow_blank=True) is None:
                return _bad(tid, "bad_alt")
            sids.add(sid)
            zs.add(z)
            if k != "text" and not dec and (alt is None or not alt.strip()):
                miss_alt.append(f"s{sn}:{sid}")
            rows.append((sid, z, tp, lf))
        if [r[0] for r in sorted(rows, key=lambda r: r[1])] != [r[0] for r in sorted(rows, key=lambda r: (r[2], r[3], r[0]))]:
            ooo.append(sn)
    return {
        "task_id": tid, "status": "valid",
        "missing_alt_shapes": sorted(miss_alt), "out_of_order_slides": sorted(ooo),
        "pass_all": not miss_alt and not ooo,
    }


def _v_pct_sum(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    groups = d["groups"]
    if type(groups) is not list or not (1 <= len(groups) <= 32):
        return _bad(tid, "bad_groups")
    g_seen: set[str] = set()
    res: list[dict[str, Any]] = []
    fail: list[str] = []
    for g in groups:
        if type(g) is not dict or set(g) != {"group_id", "items"}:
            return _bad(tid, "bad_shape")
        gid = _ascii_tok(g["group_id"])
        items = g["items"]
        if gid is None or gid in g_seen or type(items) is not list or not (1 <= len(items) <= 32):
            return _bad(tid, "bad_group")
        g_seen.add(gid)
        i_seen: set[str] = set()
        vals: list[tuple[str, int, int | None]] = []
        w_cnt = 0
        for it in items:
            if type(it) is not dict:
                return _bad(tid, "bad_item")
            ks = set(it)
            if ks not in ({"item_id", "pct_bp"}, {"item_id", "pct_bp", "weight"}):
                return _bad(tid, "bad_item")
            iid = _ascii_tok(it["item_id"])
            bp = _i_bound(it["pct_bp"], 0, 100000)
            if iid is None or iid in i_seen or bp is None:
                return _bad(tid, "bad_item")
            wt: int | None = None
            if "weight" in it:
                wt = _i_bound(it["weight"], 0, 10**9)
                if wt is None:
                    return _bad(tid, "bad_item")
                w_cnt += 1
            i_seen.add(iid)
            vals.append((iid, bp, wt))
        if w_cnt not in (0, len(vals)):
            return _bad(tid, "bad_item")
        s = sum(v for _, v, _ in vals)
        drift = s - 10000
        ok = -1 <= drift <= 1
        if not ok:
            fail.append(gid)
        if w_cnt == 0:
            best_id, best_bp, _ = sorted(vals, key=lambda p: (-p[1], p[0]))[0]
            adj = None if (drift == 0 or best_bp - drift < 0) else best_id
            res.append({"group_id": gid, "sum_bp": s, "drift_bp": drift, "within_tolerance": ok, "adjust_item_id": adj})
        else:
            wsum = sum(w for _, _, w in vals if w is not None)
            if wsum <= 0:
                return _bad(tid, "bad_item")
            exact = {iid: Fraction(10000 * w, wsum) for iid, _, w in vals if w is not None}
            tgt = {iid: int(fv) for iid, fv in exact.items()}
            left = 10000 - sum(tgt.values())
            order = sorted(exact.items(), key=lambda kv: (-(kv[1] - int(kv[1])), kv[0]))
            for idx_k in range(left):
                tgt[order[idx_k][0]] += 1
            bp_map = {iid: bp for iid, bp, _ in vals}
            deltas = {iid: tgt[iid] - bp_map[iid] for iid in sorted(tgt)}
            nz = [iid for iid, dv in deltas.items() if dv != 0]
            adj = None if not nz else sorted(nz, key=lambda iid: (-(exact[iid] - int(exact[iid])), iid))[0]
            res.append({
                "group_id": gid, "sum_bp": s, "drift_bp": drift, "within_tolerance": ok,
                "adjust_item_id": adj, "hamilton_target_bp": dict(sorted(tgt.items())),
                "hamilton_deltas_bp": deltas,
            })
    res.sort(key=lambda r: r["group_id"])
    return {
        "task_id": tid, "status": "valid", "group_results": res,
        "failing_groups": sorted(fail), "pass_all": not fail,
    }


def _v_cost_tree(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    nodes = d["nodes"]
    if type(nodes) is not list or not (1 <= len(nodes) <= 64):
        return _bad(tid, "bad_nodes")
    direct: dict[str, int] = {}
    par: dict[str, str | None] = {}
    for n in nodes:
        if type(n) is not dict or set(n) != {"id", "parent_id", "direct_cents"}:
            return _bad(tid, "bad_shape")
        nid = _ascii_tok(n["id"])
        pid = n["parent_id"]
        dc = _i_bound(n["direct_cents"], 0, 10**11)
        if nid is None or nid in direct or dc is None:
            return _bad(tid, "bad_node")
        if pid is not None:
            pid = _ascii_tok(pid)
            if pid is None:
                return _bad(tid, "bad_parent")
        direct[nid] = dc
        par[nid] = pid
    roots = [k for k, p in par.items() if p is None]
    for k, p in par.items():
        if p is not None and p not in direct:
            return _bad(tid, "bad_ref")
    if len(roots) != 1:
        return _bad(tid, "bad_roots")
    root = roots[0]
    # Verify every node reaches root cleanly (no cycle) and accumulate bottom-up
    totals = dict(direct)
    for nid in direct:
        cur = par[nid]
        steps = 0
        while cur is not None:
            steps += 1
            if steps > len(direct):
                return _bad(tid, "cycle")
            totals[cur] += direct[nid]
            cur = par[cur]
    dsum = sum(direct.values())
    return {
        "task_id": tid, "status": "valid", "root_id": root,
        "node_totals_cents": dict(sorted(totals.items())),
        "root_total_cents": totals[root], "direct_sum_cents": dsum,
        "tieout_ok": totals[root] == dsum,
    }


def _hamilton_fraction(total: int, weights: list[tuple[str, int]]) -> dict[str, int]:
    wsum = sum(w for _, w in weights)
    exact = {nm: Fraction(total * w, wsum) for nm, w in weights}
    floors = {nm: int(val) for nm, val in exact.items()}
    left = total - sum(floors.values())
    ranked = sorted(exact.items(), key=lambda kv: (-(kv[1] - int(kv[1])), kv[0]))
    for i in range(left):
        floors[ranked[i][0]] += 1
    return floors


def _v_lease_alloc(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    common = _i_bound(d["common_sqft"], 0, 10**8)
    rent = _i_bound(d["monthly_rent_cents"], 0, 10**11)
    cam = _i_bound(d["monthly_cam_cents"], 0, 10**11)
    depts = d["departments"]
    if None in (common, rent, cam) or type(depts) is not list or not (1 <= len(depts) <= 32):
        return _bad(tid, "bad_inputs")
    assert common is not None and rent is not None and cam is not None
    seen: set[str] = set()
    ws: list[tuple[str, int]] = []
    deds: dict[str, int] = {}
    for dp in depts:
        if type(dp) is not dict or set(dp) != {"dept", "headcount", "dedicated_sqft"}:
            return _bad(tid, "bad_shape")
        nm = _ascii_tok(dp["dept"])
        hc = _i_bound(dp["headcount"], 1, 100000)
        ds = _i_bound(dp["dedicated_sqft"], 0, 10**8)
        if nm is None or nm in seen or hc is None or ds is None:
            return _bad(tid, "bad_dept")
        seen.add(nm)
        ws.append((nm, hc))
        deds[nm] = ds
    thc = sum(w for _, w in ws)
    tcost = rent + cam
    sq = _hamilton_fraction(common, ws)
    cs = _hamilton_fraction(tcost, ws)
    allocs = [
        {"dept": nm, "headcount": hc, "dedicated_sqft": deds[nm], "common_sqft_share": sq[nm],
         "total_sqft": deds[nm] + sq[nm], "monthly_cost_cents": cs[nm]}
        for nm, hc in sorted(ws)
    ]
    return {
        "task_id": tid, "status": "valid", "total_headcount": thc, "total_cost_cents": tcost,
        "allocations": allocs,
        "cost_tieout_ok": sum(a["monthly_cost_cents"] for a in allocs) == tcost,
        "sqft_tieout_ok": sum(a["common_sqft_share"] for a in allocs) == common,
    }


def _v_catering(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    hc = _i_bound(d["headcount"], 1, 10000)
    diets = d["dietary_counts"]
    nums = [_i_bound(d[k], 0, 10**10) for k in ("subtotal_cents", "tax_cents", "tip_cents", "delivery_cents")]
    cap = _i_bound(d["gsa_cap_cents"], 1, 10**8)
    if hc is None or cap is None or any(x is None for x in nums) or type(diets) is not dict or not (1 <= len(diets) <= 32):
        return _bad(tid, "bad_inputs")
    dsum = 0
    for k, v in diets.items():
        if _ascii_tok(k) is None:
            return _bad(tid, "bad_value")
        c = _i_bound(v, 0, 10000)
        if c is None:
            return _bad(tid, "bad_value")
        dsum += c
    tot = sum(int(x) for x in nums if x is not None)
    exact_pp = Fraction(tot, hc)
    within = exact_pp <= Fraction(cap, 1)
    per_ceil = math.ceil(exact_pp)
    hm = dsum == hc
    return {
        "task_id": tid, "status": "valid", "dietary_sum": dsum, "headcount_match": hm,
        "total_cents": tot, "per_person_ceil_cents": per_ceil,
        "within_gsa_cap": within, "pass_all": hm and within,
    }


def _v_timesheet(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    thr = _i_bound(d["ot_threshold_min"], 60, 10080)
    entries = d["entries"]
    if thr is None or type(entries) is not list or not (1 <= len(entries) <= 128):
        return _bad(tid, "bad_inputs")
    by_emp: dict[str, Counter[str]] = {}
    raw_tot = 0
    for e in entries:
        if type(e) is not dict or set(e) != {"employee", "category", "minutes"}:
            return _bad(tid, "bad_shape")
        emp = _ascii_tok(e["employee"])
        cat = e["category"]
        mins = _i_bound(e["minutes"], 1, 10080)
        if emp is None or cat not in ("billable", "internal", "pto") or mins is None:
            return _bad(tid, "bad_entry")
        by_emp.setdefault(emp, Counter())[cat] += mins
        raw_tot += mins
    emps: list[dict[str, Any]] = []
    tot = 0
    for emp in sorted(by_emp):
        c = by_emp[emp]
        b, it, p = c["billable"], c["internal"], c["pto"]
        lg = b + it + p
        ot = max(0, (b + it) - thr)
        frac = Fraction(b * 10000, lg)
        bp = int(frac + Fraction(1, 2))
        tot += lg
        emps.append({
            "employee": emp, "billable_min": b, "internal_min": it, "pto_min": p,
            "logged_min": lg, "overtime_min": ot, "billable_bp": bp,
        })
    return {
        "task_id": tid, "status": "valid", "employees": emps,
        "total_logged_min": tot, "tieout_ok": tot == raw_tot,
    }


def _v_pricing(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cost = _i_bound(d["unit_cost_cents"], 0, 10**10)
    mbp = _i_bound(d["min_margin_bp"], 0, 9999)
    tiers = d["tiers"]
    if cost is None or mbp is None or type(tiers) is not list or not (1 <= len(tiers) <= 32):
        return _bad(tid, "bad_inputs")
    seen: set[str] = set()
    rows: list[tuple[str, int, int | None, int]] = []
    for t in tiers:
        if type(t) is not dict or set(t) != {"tier_id", "min_qty", "max_qty", "unit_price_cents"}:
            return _bad(tid, "bad_shape")
        ts = _ascii_tok(t["tier_id"])
        mn = _i_bound(t["min_qty"], 1, 10**9)
        mx = None if t["max_qty"] is None else _i_bound(t["max_qty"], 1, 10**9)
        up = _i_bound(t["unit_price_cents"], 1, 10**10)
        if ts is None or ts in seen or mn is None or up is None or (t["max_qty"] is not None and mx is None):
            return _bad(tid, "bad_tier")
        seen.add(ts)
        rows.append((ts, mn, mx, up))
    contig = rows[0][1] == 1 and all(
        (mx is None or mn <= mx) and (i == len(rows) - 1 or (mx is not None and rows[i + 1][1] == mx + 1))
        for i, (_, mn, mx, _) in enumerate(rows)
    )
    mono = all(rows[i][3] < rows[i - 1][3] for i in range(1, len(rows)))
    bad_m = sorted(ts for ts, _, _, up in rows if Fraction(up - cost, up) < Fraction(mbp, 10000))
    return {
        "task_id": tid, "status": "valid", "contiguous_ok": contig,
        "monotonic_decrease_ok": mono, "margin_violation_tiers": bad_m,
        "pass_all": contig and mono and not bad_m,
    }


VERIFIERS = {
    "ops-xlsx-circular-ref-dag": _v_xlsx_cycle,
    "ops-docx-heading-hierarchy-lint": _v_docx_headings,
    "ops-slide-deck-style-bounds": _v_slide_style,
    "ops-pdf-acroform-tab-order": _v_pdf_tab,
    "ops-pdf-redaction-leak-scan": _v_pdf_redact,
    "ops-docx-table-column-width-qa": _v_docx_tbl,
    "ops-doc-crossref-figure-table": _v_fig_tbl,
    "ops-docx-footnote-numbering-qa": _v_footnotes,
    "ops-slide-accessibility-order": _v_slide_a11y,
    "ops-spreadsheet-percent-sum-qa": _v_pct_sum,
    "ops-csv-hierarchy-rollups": _v_cost_tree,
    "ops-office-lease-sqft-allocate": _v_lease_alloc,
    "ops-office-catering-perdiem-calc": _v_catering,
    "ops-timesheet-billable-util": _v_timesheet,
    "ops-proposal-pricing-tier-check": _v_pricing,
}


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _parse_json(raw_input)
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    key = next(iter(doc))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        return None, None
    payload = doc[key]
    req = REQUIRED_BY_TASK[tid]
    if payload is None:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(req):
        return tid, _bad(tid, "bad_shape")
    missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return tid, VERIFIERS[tid](tid, payload)


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _parse_json(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or not in the 15 supported standards."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-key routing object."]
    if tid != det_tid:
        return ["FIX: handler does not match the input top-level key; re-check the routing table."]
    if not _exact_eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification; copy the full input verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _parse_json(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _exact_eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify ops-xlsx-circular-ref-dag output")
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
