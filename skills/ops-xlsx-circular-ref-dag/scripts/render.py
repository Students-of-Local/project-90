#!/usr/bin/env python3
"""Deterministic renderer for ops-xlsx-circular-ref-dag (15 office & document QA standards)."""
from __future__ import annotations

import argparse
from collections import deque
import heapq
import json
from pathlib import Path
import re
import sys
from typing import Any

ROUTE_MAP: dict[str, str] = {
    "ops-xlsx-circular-ref-dag": "xlsx_cycle_dag",
    "ops-docx-heading-hierarchy-lint": "docx_headings",
    "ops-slide-deck-style-bounds": "slide_style_qa",
    "ops-pdf-acroform-tab-order": "pdf_tab_order",
    "ops-pdf-redaction-leak-scan": "pdf_redact_scan",
    "ops-docx-table-column-width-qa": "docx_tbl_widths",
    "ops-doc-crossref-figure-table": "doc_fig_tbl_ref",
    "ops-docx-footnote-numbering-qa": "docx_footnotes",
    "ops-slide-accessibility-order": "slide_a11y_qa",
    "ops-spreadsheet-percent-sum-qa": "pct_sum_qa",
    "ops-csv-hierarchy-rollups": "cost_tree_rollup",
    "ops-office-lease-sqft-allocate": "lease_sqft_alloc",
    "ops-office-catering-perdiem-calc": "catering_perdiem",
    "ops-timesheet-billable-util": "timesheet_util",
    "ops-proposal-pricing-tier-check": "pricing_tier_qa",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-xlsx-circular-ref-dag": ("cells",),
    "ops-docx-heading-hierarchy-lint": ("blocks",),
    "ops-slide-deck-style-bounds": ("slide_width_pt", "slide_height_pt", "slides"),
    "ops-pdf-acroform-tab-order": ("widgets",),
    "ops-pdf-redaction-leak-scan": ("spans", "black_rects"),
    "ops-docx-table-column-width-qa": ("page_width_twips", "margin_left_twips", "margin_right_twips", "tables"),
    "ops-doc-crossref-figure-table": ("captions", "references"),
    "ops-docx-footnote-numbering-qa": ("markers", "definitions"),
    "ops-slide-accessibility-order": ("slides",),
    "ops-spreadsheet-percent-sum-qa": ("groups",),
    "ops-csv-hierarchy-rollups": ("nodes",),
    "ops-office-lease-sqft-allocate": ("common_sqft", "monthly_rent_cents", "monthly_cam_cents", "departments"),
    "ops-office-catering-perdiem-calc": ("headcount", "dietary_counts", "subtotal_cents", "tax_cents", "tip_cents", "delivery_cents", "gsa_cap_cents"),
    "ops-timesheet-billable-util": ("ot_threshold_min", "entries"),
    "ops-proposal-pricing-tier-check": ("unit_cost_cents", "min_margin_bp", "tiers"),
}

_CELL_RE = re.compile(r"^([A-Z]{1,3})([1-9][0-9]{0,6})$", re.ASCII)


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _parse_int(tok: str) -> Any:
    if len(tok) > 32:
        return float("inf")
    return int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dup, parse_constant=_no_const, parse_int=_parse_int)


def _inv(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _int_in(v: Any, lo: int, hi: int) -> int | None:
    if type(v) is not int:
        return None
    return v if lo <= v <= hi else None


def _tok(v: Any, max_len: int = 48) -> str | None:
    if not isinstance(v, str) or not (1 <= len(v) <= max_len):
        return None
    if not all(0x21 <= ord(c) <= 0x7E for c in v):
        return None
    return v


def _text(v: Any, max_len: int = 256, allow_empty: bool = False) -> str | None:
    if not isinstance(v, str) or len(v) > max_len:
        return None
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in v):
        return None
    if not allow_empty and not v.strip():
        return None
    return v


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if not isinstance(payload, dict):
        return _inv(tid, "bad_shape")
    if not set(payload.keys()).issubset(set(req)):
        return _inv(tid, "bad_shape")
    missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return None


def _col_to_num(col: str) -> int:
    n = 0
    for ch in col:
        n = n * 26 + (ord(ch) - 64)
    return n


def _num_to_col(n: int) -> str:
    chars: list[str] = []
    while n > 0:
        n, r = divmod(n - 1, 26)
        chars.append(chr(65 + r))
    return "".join(reversed(chars))


def _parse_cell(s: Any) -> tuple[int, int] | None:
    if not isinstance(s, str):
        return None
    m = _CELL_RE.fullmatch(s)
    if not m:
        return None
    c = _col_to_num(m.group(1))
    r = int(m.group(2))
    if c > 16384 or r > 1048576:
        return None
    return c, r


def _expand_dep(token: Any) -> list[str] | None:
    if not isinstance(token, str):
        return None
    if ":" not in token:
        p = _parse_cell(token)
        return [token] if p is not None else None
    parts = token.split(":")
    if len(parts) != 2:
        return None
    p1 = _parse_cell(parts[0])
    p2 = _parse_cell(parts[1])
    if p1 is None or p2 is None:
        return None
    c1, r1 = p1
    c2, r2 = p2
    if c1 > c2 or r1 > r2:
        return None
    count = (c2 - c1 + 1) * (r2 - r1 + 1)
    if count > 64:
        return None
    out: list[str] = []
    for c in range(c1, c2 + 1):
        cs = _num_to_col(c)
        for r in range(r1, r2 + 1):
            out.append(f"{cs}{r}")
    return out


# 1. ops-xlsx-circular-ref-dag
def _xlsx_cycle_dag(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cells = d["cells"]
    if not isinstance(cells, list) or not (1 <= len(cells) <= 64):
        return _inv(tid, "bad_cells")
    nodes: set[str] = set()
    defined: set[str] = set()
    adj: dict[str, set[str]] = {}
    for entry in cells:
        if not isinstance(entry, dict) or set(entry.keys()) != {"cell", "deps"}:
            return _inv(tid, "bad_shape")
        c = entry["cell"]
        if _parse_cell(c) is None or c in defined:
            return _inv(tid, "bad_cell")
        deps = entry["deps"]
        if not isinstance(deps, list) or len(deps) > 32:
            return _inv(tid, "bad_deps")
        defined.add(c)
        nodes.add(c)
        adj.setdefault(c, set())
        for dep in deps:
            exp = _expand_dep(dep)
            if exp is None:
                return _inv(tid, "bad_ref")
            for src in exp:
                nodes.add(src)
                adj.setdefault(src, set()).add(c)
                adj.setdefault(c, set())
    if len(nodes) > 128:
        return _inv(tid, "too_large")
    edges = sum(len(v) for v in adj.values())
    # Detect cycle members via reachability: u is in a cycle iff u can reach u in >=1 steps
    cyc: list[str] = []
    for u in sorted(nodes):
        q: deque[str] = deque(adj[u])
        seen = set(adj[u])
        while q:
            cur = q.popleft()
            if cur == u:
                cyc.append(u)
                break
            for nxt in adj[cur]:
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
    if cyc:
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": len(nodes),
            "edge_count": edges,
            "has_cycle": True,
            "cycle_cells": cyc,
            "topo_order": [],
            "max_depth": 0,
        }
    indeg = {u: 0 for u in nodes}
    for u, outs in adj.items():
        for v in outs:
            indeg[v] += 1
    heap = [u for u in nodes if indeg[u] == 0]
    heapq.heapify(heap)
    topo: list[str] = []
    depth = {u: 0 for u in nodes}
    while heap:
        u = heapq.heappop(heap)
        topo.append(u)
        for v in adj[u]:
            if depth[u] + 1 > depth[v]:
                depth[v] = depth[u] + 1
            indeg[v] -= 1
            if indeg[v] == 0:
                heapq.heappush(heap, v)
    return {
        "task_id": tid,
        "status": "valid",
        "node_count": len(nodes),
        "edge_count": edges,
        "has_cycle": False,
        "cycle_cells": [],
        "topo_order": topo,
        "max_depth": max(depth.values(), default=0),
    }


# 2. ops-docx-heading-hierarchy-lint
def _docx_headings(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    blocks = d["blocks"]
    if not isinstance(blocks, list) or not (1 <= len(blocks) <= 64):
        return _inv(tid, "bad_blocks")
    parsed: list[tuple[int, str, int | None, str]] = []
    prev_idx = -1
    for b in blocks:
        if not isinstance(b, dict) or set(b.keys()) != {"para_index", "kind", "level", "text"}:
            return _inv(tid, "bad_shape")
        pidx = _int_in(b["para_index"], 0, 100000)
        kind = b["kind"]
        lvl = b["level"]
        txt = _text(b["text"], 256, allow_empty=True)
        if pidx is None or pidx <= prev_idx or kind not in ("heading", "body") or txt is None:
            return _inv(tid, "bad_block")
        if kind == "heading":
            lv = _int_in(lvl, 1, 6)
            if lv is None or not txt.strip():
                return _inv(tid, "bad_value")
            parsed.append((pidx, kind, lv, txt))
        else:
            if lvl is not None:
                return _inv(tid, "bad_body")
            parsed.append((pidx, kind, None, txt))
        prev_idx = pidx
    skipped: list[int] = []
    empty_sec: list[int] = []
    heading_count = 0
    first_not_h1 = False
    prev_level: int | None = None
    for i, (pidx, kind, lv, _txt) in enumerate(parsed):
        if kind != "heading":
            continue
        assert lv is not None
        heading_count += 1
        if prev_level is None:
            if lv != 1:
                first_not_h1 = True
        elif lv > prev_level + 1:
            skipped.append(pidx)
        prev_level = lv
        # Check if any non-empty body block appears before next heading of level <= lv (or end)
        has_body = False
        for j in range(i + 1, len(parsed)):
            _, jk, jlv, jtxt = parsed[j]
            if jk == "heading" and jlv is not None and jlv <= lv:
                break
            if jk == "body" and jtxt.strip():
                has_body = True
                break
        if not has_body:
            empty_sec.append(pidx)
    return {
        "task_id": tid,
        "status": "valid",
        "heading_count": heading_count,
        "skipped_level_indices": skipped,
        "empty_section_indices": empty_sec,
        "first_heading_not_h1": first_not_h1,
        "pass_all": (not skipped) and (not empty_sec) and (not first_not_h1) and heading_count > 0,
    }


# 3. ops-slide-deck-style-bounds
def _slide_style_qa(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    sw = _int_in(d["slide_width_pt"], 100, 10000)
    sh = _int_in(d["slide_height_pt"], 100, 10000)
    slides = d["slides"]
    if sw is None or sh is None or not isinstance(slides, list) or not (1 <= len(slides) <= 32):
        return _inv(tid, "bad_deck")
    seen_slides: set[int] = set()
    small_runs: list[str] = []
    over_bullets: list[int] = []
    over_words: list[str] = []
    overflow_boxes: list[str] = []
    for sl in slides:
        if not isinstance(sl, dict) or set(sl.keys()) != {"slide_num", "runs", "bullets", "boxes"}:
            return _inv(tid, "bad_shape")
        snum = _int_in(sl["slide_num"], 1, 999)
        if snum is None or snum in seen_slides:
            return _inv(tid, "bad_value")
        seen_slides.add(snum)
        runs, bullets, boxes = sl["runs"], sl["bullets"], sl["boxes"]
        if not isinstance(runs, list) or not isinstance(bullets, list) or not isinstance(boxes, list):
            return _inv(tid, "bad_shape")
        seen_r: set[str] = set()
        for r in runs:
            if not isinstance(r, dict) or set(r.keys()) != {"run_id", "font_pt"}:
                return _inv(tid, "bad_run")
            rid = _tok(r["run_id"])
            fpt = _int_in(r["font_pt"], 1, 500)
            if rid is None or fpt is None or rid in seen_r:
                return _inv(tid, "bad_run")
            seen_r.add(rid)
            if fpt < 14:
                small_runs.append(f"s{snum}:{rid}")
        if len(bullets) > 5:
            over_bullets.append(snum)
        for bi, bt in enumerate(bullets, start=1):
            t = _text(bt, 256, allow_empty=False)
            if t is None:
                return _inv(tid, "bad_bullet")
            if len(t.split()) > 12:
                over_words.append(f"s{snum}:b{bi}")
        seen_b: set[str] = set()
        for bx in boxes:
            if not isinstance(bx, dict) or set(bx.keys()) != {"box_id", "x_pt", "y_pt", "w_pt", "h_pt"}:
                return _inv(tid, "bad_box")
            bid = _tok(bx["box_id"])
            x = _int_in(bx["x_pt"], -10000, 10000)
            y = _int_in(bx["y_pt"], -10000, 10000)
            w = _int_in(bx["w_pt"], 1, 10000)
            h = _int_in(bx["h_pt"], 1, 10000)
            if bid is None or x is None or y is None or w is None or h is None or bid in seen_b:
                return _inv(tid, "bad_box")
            seen_b.add(bid)
            if x < 0 or y < 0 or x + w > sw or y + h > sh:
                overflow_boxes.append(f"s{snum}:{bid}")
    small_runs.sort()
    over_bullets.sort()
    over_words.sort()
    overflow_boxes.sort()
    return {
        "task_id": tid,
        "status": "valid",
        "small_font_runs": small_runs,
        "over_bullet_slides": over_bullets,
        "over_word_bullets": over_words,
        "overflow_boxes": overflow_boxes,
        "pass_all": not (small_runs or over_bullets or over_words or overflow_boxes),
    }


# 4. ops-pdf-acroform-tab-order
def _pdf_tab_order(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    widgets = d["widgets"]
    if not isinstance(widgets, list) or not (1 <= len(widgets) <= 64):
        return _inv(tid, "bad_widgets")
    seen_id: set[str] = set()
    by_page: dict[int, list[dict[str, Any]]] = {}
    missing_tu: list[str] = []
    for w in widgets:
        if not isinstance(w, dict) or set(w.keys()) != {"field_id", "page", "tab_index", "x0", "y0", "x1", "y1", "tooltip"}:
            return _inv(tid, "bad_shape")
        fid = _tok(w["field_id"])
        pg = _int_in(w["page"], 1, 9999)
        tab = _int_in(w["tab_index"], 0, 9999)
        x0 = _int_in(w["x0"], 0, 10000)
        y0 = _int_in(w["y0"], 0, 10000)
        x1 = _int_in(w["x1"], 0, 10000)
        y1 = _int_in(w["y1"], 0, 10000)
        tu = w["tooltip"]
        if fid is None or fid in seen_id or pg is None or tab is None or x0 is None or y0 is None or x1 is None or y1 is None:
            return _inv(tid, "bad_widget")
        if x1 <= x0 or y1 <= y0:
            return _inv(tid, "bad_rect")
        if tu is not None and _text(tu, 200, allow_empty=True) is None:
            return _inv(tid, "bad_value")
        seen_id.add(fid)
        if tu is None or not tu.strip():
            missing_tu.append(fid)
        by_page.setdefault(pg, []).append({"field_id": fid, "tab_index": tab, "x0": x0, "y0": y0, "x1": x1, "y1": y1})
    expected_order: list[str] = []
    scrambled: list[int] = []
    overlaps: list[str] = []
    for pg in sorted(by_page):
        items = by_page[pg]
        tabs = [it["tab_index"] for it in items]
        if len(tabs) != len(set(tabs)):
            return _inv(tid, "dup_tab")
        visual = sorted(items, key=lambda it: (it["y0"], it["x0"], it["field_id"]))
        by_tab = sorted(items, key=lambda it: it["tab_index"])
        vis_ids = [it["field_id"] for it in visual]
        tab_ids = [it["field_id"] for it in by_tab]
        expected_order.extend(vis_ids)
        if vis_ids != tab_ids:
            scrambled.append(pg)
        for i in range(len(items)):
            a = items[i]
            for j in range(i + 1, len(items)):
                b = items[j]
                if max(a["x0"], b["x0"]) < min(a["x1"], b["x1"]) and max(a["y0"], b["y0"]) < min(a["y1"], b["y1"]):
                    p1, p2 = sorted((a["field_id"], b["field_id"]))
                    overlaps.append(f"{p1}|{p2}")
    overlaps.sort()
    missing_tu.sort()
    return {
        "task_id": tid,
        "status": "valid",
        "expected_order": expected_order,
        "scrambled_pages": scrambled,
        "overlapping_pairs": overlaps,
        "missing_tooltip_ids": missing_tu,
        "pass_all": not (scrambled or overlaps or missing_tu),
    }


# 5. ops-pdf-redaction-leak-scan
def _pdf_redact_scan(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spans, rects = d["spans"], d["black_rects"]
    if not isinstance(spans, list) or not isinstance(rects, list) or len(spans) > 64 or len(rects) > 64:
        return _inv(tid, "bad_lists")
    if not spans:
        return _inv(tid, "empty")
    seen_s: set[str] = set()
    p_spans: list[dict[str, Any]] = []
    for s in spans:
        if not isinstance(s, dict) or set(s.keys()) != {"span_id", "page", "text", "x0", "y0", "x1", "y1"}:
            return _inv(tid, "bad_shape")
        sid = _tok(s["span_id"])
        pg = _int_in(s["page"], 1, 9999)
        txt = _text(s["text"], 256, allow_empty=True)
        x0, y0, x1, y1 = (_int_in(s[k], 0, 10000) for k in ("x0", "y0", "x1", "y1"))
        if sid is None or sid in seen_s or pg is None or txt is None or None in (x0, y0, x1, y1) or x1 <= x0 or y1 <= y0:
            return _inv(tid, "bad_span")
        seen_s.add(sid)
        p_spans.append({"span_id": sid, "page": pg, "text": txt, "x0": x0, "y0": y0, "x1": x1, "y1": y1})
    seen_r: set[str] = set()
    p_rects: list[dict[str, Any]] = []
    for r in rects:
        if not isinstance(r, dict) or set(r.keys()) != {"rect_id", "page", "x0", "y0", "x1", "y1"}:
            return _inv(tid, "bad_shape")
        rid = _tok(r["rect_id"])
        pg = _int_in(r["page"], 1, 9999)
        x0, y0, x1, y1 = (_int_in(r[k], 0, 10000) for k in ("x0", "y0", "x1", "y1"))
        if rid is None or rid in seen_r or pg is None or None in (x0, y0, x1, y1) or x1 <= x0 or y1 <= y0:
            return _inv(tid, "bad_rect")
        seen_r.add(rid)
        p_rects.append({"page": pg, "x0": x0, "y0": y0, "x1": x1, "y1": y1})
    leaked: list[str] = []
    leaked_chars = 0
    for sp in p_spans:
        if not sp["text"].strip():
            continue
        hit = False
        for rc in p_rects:
            if rc["page"] == sp["page"] and max(sp["x0"], rc["x0"]) < min(sp["x1"], rc["x1"]) and max(sp["y0"], rc["y0"]) < min(sp["y1"], rc["y1"]):
                hit = True
                break
        if hit:
            leaked.append(sp["span_id"])
            leaked_chars += len(sp["text"].strip())
    leaked.sort()
    return {
        "task_id": tid,
        "status": "valid",
        "leaked_span_ids": leaked,
        "leak_count": len(leaked),
        "leaked_chars": leaked_chars,
        "pass_all": len(leaked) == 0,
    }


# 6. ops-docx-table-column-width-qa
def _docx_tbl_widths(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    pw = _int_in(d["page_width_twips"], 1000, 50000)
    ml = _int_in(d["margin_left_twips"], 0, 25000)
    mr = _int_in(d["margin_right_twips"], 0, 25000)
    tables = d["tables"]
    if pw is None or ml is None or mr is None or pw - ml - mr <= 0:
        return _inv(tid, "bad_dims")
    if not isinstance(tables, list) or not (1 <= len(tables) <= 32):
        return _inv(tid, "bad_tables")
    printable = pw - ml - mr
    seen: set[str] = set()
    overflowing: list[str] = []
    collapsed: list[str] = []
    for tb in tables:
        if not isinstance(tb, dict) or set(tb.keys()) != {"table_id", "grid_cols_twips"}:
            return _inv(tid, "bad_shape")
        tbid = _tok(tb["table_id"])
        cols = tb["grid_cols_twips"]
        if tbid is None or tbid in seen or not isinstance(cols, list) or not (1 <= len(cols) <= 32):
            return _inv(tid, "bad_table")
        seen.add(tbid)
        vals: list[int] = []
        for c in cols:
            cv = _int_in(c, -50000, 50000)
            if cv is None:
                return _inv(tid, "bad_value")
            vals.append(cv)
        if any(v <= 0 for v in vals):
            collapsed.append(tbid)
        if sum(vals) > printable:
            overflowing.append(tbid)
    overflowing.sort()
    collapsed.sort()
    return {
        "task_id": tid,
        "status": "valid",
        "printable_width_twips": printable,
        "overflowing_tables": overflowing,
        "collapsed_col_tables": collapsed,
        "pass_all": not (overflowing or collapsed),
    }


# 7. ops-doc-crossref-figure-table
def _doc_fig_tbl_ref(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    caps, refs = d["captions"], d["references"]
    if not isinstance(caps, list) or not isinstance(refs, list) or len(caps) > 64 or len(refs) > 128:
        return _inv(tid, "bad_lists")
    if not caps and not refs:
        return _inv(tid, "empty_doc")
    fig_seq: list[int] = []
    tbl_seq: list[int] = []
    cap_set: set[tuple[str, int]] = set()
    for c in caps:
        if not isinstance(c, dict) or set(c.keys()) != {"kind", "num"}:
            return _inv(tid, "bad_shape")
        k, n = c["kind"], _int_in(c["num"], 1, 999)
        if type(k) is not str or k not in ("Figure", "Table") or n is None:
            return _inv(tid, "bad_value")
        if k == "Figure":
            fig_seq.append(n)
        else:
            tbl_seq.append(n)
        cap_set.add((k, n))
    ref_set: set[tuple[str, int]] = set()
    for r in refs:
        if not isinstance(r, dict) or set(r.keys()) != {"kind", "num"}:
            return _inv(tid, "bad_shape")
        k, n = r["kind"], _int_in(r["num"], 1, 999)
        if type(k) is not str or k not in ("Figure", "Table") or n is None:
            return _inv(tid, "bad_ref")
        ref_set.add((k, n))

    def _seq_check(seq: list[int]) -> tuple[bool, list[int]]:
        if not seq:
            return True, []
        expected = list(range(1, len(seq) + 1))
        ok = seq == expected
        present = set(seq)
        gaps = [x for x in range(1, max(seq) + 1) if x not in present]
        return ok, gaps

    fig_ok, fig_gaps = _seq_check(fig_seq)
    tbl_ok, tbl_gaps = _seq_check(tbl_seq)
    unresolved = sorted(f"{k} {n}" for k, n in (ref_set - cap_set))
    unreferenced = sorted(f"{k} {n}" for k, n in (cap_set - ref_set))
    return {
        "task_id": tid,
        "status": "valid",
        "figure_sequence_ok": fig_ok,
        "table_sequence_ok": tbl_ok,
        "figure_gaps": fig_gaps,
        "table_gaps": tbl_gaps,
        "unresolved_refs": unresolved,
        "unreferenced_captions": unreferenced,
        "pass_all": fig_ok and tbl_ok and (not fig_gaps) and (not tbl_gaps) and (not unresolved),
    }


# 8. ops-docx-footnote-numbering-qa
def _docx_footnotes(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    markers, defs = d["markers"], d["definitions"]
    if not isinstance(markers, list) or not isinstance(defs, list) or len(markers) > 64 or len(defs) > 64:
        return _inv(tid, "bad_lists")
    if not markers and not defs:
        return _inv(tid, "empty")
    ms: list[int] = []
    for m in markers:
        mv = _int_in(m, 1, 9999)
        if mv is None:
            return _inv(tid, "bad_marker")
        ms.append(mv)
    ds: list[int] = []
    for df in defs:
        dv = _int_in(df, 1, 9999)
        if dv is None:
            return _inv(tid, "bad_value")
        ds.append(dv)
    dup_m = sorted({x for x in ms if ms.count(x) > 1})
    dup_d = sorted({x for x in ds if ds.count(x) > 1})
    mset, dset = set(ms), set(ds)
    missing_defs = sorted(mset - dset)
    orphan_defs = sorted(dset - mset)
    seq_ok = (ms == list(range(1, len(ms) + 1))) and (ds == list(range(1, len(ds) + 1)))
    return {
        "task_id": tid,
        "status": "valid",
        "sequential_ok": seq_ok,
        "duplicate_markers": dup_m,
        "duplicate_definitions": dup_d,
        "missing_definitions": missing_defs,
        "orphan_definitions": orphan_defs,
        "pass_all": seq_ok and not (dup_m or dup_d or missing_defs or orphan_defs),
    }


# 9. ops-slide-accessibility-order
def _slide_a11y_qa(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    slides = d["slides"]
    if not isinstance(slides, list) or not (1 <= len(slides) <= 32):
        return _inv(tid, "bad_slides")
    seen_s: set[int] = set()
    missing_alt: list[str] = []
    bad_order: list[int] = []
    for sl in slides:
        if not isinstance(sl, dict) or set(sl.keys()) != {"slide_num", "shapes"}:
            return _inv(tid, "bad_shape")
        snum = _int_in(sl["slide_num"], 1, 999)
        shapes = sl["shapes"]
        if snum is None or snum in seen_s or not isinstance(shapes, list) or not (1 <= len(shapes) <= 32):
            return _inv(tid, "bad_slide")
        seen_s.add(snum)
        seen_sh: set[str] = set()
        seen_z: set[int] = set()
        parsed: list[dict[str, Any]] = []
        for sh in shapes:
            if not isinstance(sh, dict) or set(sh.keys()) != {"shape_id", "kind", "decorative", "alt_text", "z_order", "top_pt", "left_pt"}:
                return _inv(tid, "bad_shape")
            sid = _tok(sh["shape_id"])
            kind = sh["kind"]
            dec = sh["decorative"]
            alt = sh["alt_text"]
            z = _int_in(sh["z_order"], 0, 9999)
            top = _int_in(sh["top_pt"], 0, 10000)
            left = _int_in(sh["left_pt"], 0, 10000)
            if sid is None or sid in seen_sh or kind not in ("text", "image", "chart") or type(dec) is not bool or z is None or z in seen_z or top is None or left is None:
                return _inv(tid, "bad_value")
            if alt is not None and _text(alt, 256, allow_empty=True) is None:
                return _inv(tid, "bad_alt")
            seen_sh.add(sid)
            seen_z.add(z)
            if kind in ("image", "chart") and not dec and (alt is None or not alt.strip()):
                missing_alt.append(f"s{snum}:{sid}")
            parsed.append({"shape_id": sid, "z_order": z, "top_pt": top, "left_pt": left})
        z_ids = [x["shape_id"] for x in sorted(parsed, key=lambda x: x["z_order"])]
        vis_ids = [x["shape_id"] for x in sorted(parsed, key=lambda x: (x["top_pt"], x["left_pt"], x["shape_id"]))]
        if z_ids != vis_ids:
            bad_order.append(snum)
    missing_alt.sort()
    bad_order.sort()
    return {
        "task_id": tid,
        "status": "valid",
        "missing_alt_shapes": missing_alt,
        "out_of_order_slides": bad_order,
        "pass_all": not (missing_alt or bad_order),
    }


# 10. ops-spreadsheet-percent-sum-qa
def _pct_sum_qa(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    groups = d["groups"]
    if not isinstance(groups, list) or not (1 <= len(groups) <= 32):
        return _inv(tid, "bad_groups")
    seen_g: set[str] = set()
    results: list[dict[str, Any]] = []
    failing: list[str] = []
    for g in groups:
        if not isinstance(g, dict) or set(g.keys()) != {"group_id", "items"}:
            return _inv(tid, "bad_shape")
        gid = _tok(g["group_id"])
        items = g["items"]
        if gid is None or gid in seen_g or not isinstance(items, list) or not (1 <= len(items) <= 32):
            return _inv(tid, "bad_group")
        seen_g.add(gid)
        seen_i: set[str] = set()
        parsed: list[tuple[str, int, int | None]] = []
        has_w = 0
        for it in items:
            if not isinstance(it, dict):
                return _inv(tid, "bad_item")
            ks = set(it.keys())
            if ks not in ({"item_id", "pct_bp"}, {"item_id", "pct_bp", "weight"}):
                return _inv(tid, "bad_item")
            iid = _tok(it["item_id"])
            bp = _int_in(it["pct_bp"], 0, 100000)
            if iid is None or iid in seen_i or bp is None:
                return _inv(tid, "bad_item")
            wt: int | None = None
            if "weight" in it:
                wt = _int_in(it["weight"], 0, 10**9)
                if wt is None:
                    return _inv(tid, "bad_item")
                has_w += 1
            seen_i.add(iid)
            parsed.append((iid, bp, wt))
        if has_w not in (0, len(parsed)):
            return _inv(tid, "bad_item")
        tot = sum(bp for _, bp, _ in parsed)
        drift = tot - 10000
        within = abs(drift) <= 1
        if not within:
            failing.append(gid)
        if has_w == 0:
            top_id, top_bp, _ = min(parsed, key=lambda t: (-t[1], t[0]))
            adj_id = None if (drift == 0 or top_bp - drift < 0) else top_id
            results.append({
                "group_id": gid,
                "sum_bp": tot,
                "drift_bp": drift,
                "within_tolerance": within,
                "adjust_item_id": adj_id,
            })
        else:
            wsum = sum(wt for _, _, wt in parsed if wt is not None)
            if wsum <= 0:
                return _inv(tid, "bad_item")
            floors: dict[str, int] = {}
            rems: list[tuple[int, str]] = []
            used = 0
            for iid, _bp, wt in parsed:
                assert wt is not None
                q, rem = divmod(10000 * wt, wsum)
                floors[iid] = q
                used += q
                rems.append((-rem, iid))
            rems.sort()
            for idx_r in range(10000 - used):
                floors[rems[idx_r][1]] += 1
            deltas = {iid: floors[iid] - bp for iid, bp, _ in sorted(parsed)}
            rem_map = {iid: (10000 * wt) % wsum for iid, _, wt in parsed if wt is not None}
            nonzero = [iid for iid, dv in deltas.items() if dv != 0]
            adj_id = None if not nonzero else min(nonzero, key=lambda iid: (-rem_map[iid], iid))
            results.append({
                "group_id": gid,
                "sum_bp": tot,
                "drift_bp": drift,
                "within_tolerance": within,
                "adjust_item_id": adj_id,
                "hamilton_target_bp": dict(sorted(floors.items())),
                "hamilton_deltas_bp": deltas,
            })
    results.sort(key=lambda r: r["group_id"])
    failing.sort()
    return {
        "task_id": tid,
        "status": "valid",
        "group_results": results,
        "failing_groups": failing,
        "pass_all": len(failing) == 0,
    }


# 11. ops-csv-hierarchy-rollups
def _cost_tree_rollup(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    nodes = d["nodes"]
    if not isinstance(nodes, list) or not (1 <= len(nodes) <= 64):
        return _inv(tid, "bad_nodes")
    direct: dict[str, int] = {}
    parent: dict[str, str | None] = {}
    children: dict[str, list[str]] = {}
    for n in nodes:
        if not isinstance(n, dict) or set(n.keys()) != {"id", "parent_id", "direct_cents"}:
            return _inv(tid, "bad_shape")
        nid = _tok(n["id"])
        pid = n["parent_id"]
        dc = _int_in(n["direct_cents"], 0, 10**11)
        if nid is None or nid in direct or dc is None:
            return _inv(tid, "bad_node")
        if pid is not None:
            pid_s = _tok(pid)
            if pid_s is None:
                return _inv(tid, "bad_parent")
            pid = pid_s
        direct[nid] = dc
        parent[nid] = pid
        children[nid] = []
    roots: list[str] = []
    for nid, pid in parent.items():
        if pid is None:
            roots.append(nid)
        elif pid not in direct:
            return _inv(tid, "bad_ref")
        else:
            children[pid].append(nid)
    if len(roots) != 1:
        return _inv(tid, "bad_roots")
    root = roots[0]
    order: list[str] = []
    q: deque[str] = deque([root])
    seen = {root}
    while q:
        u = q.popleft()
        order.append(u)
        for ch in children[u]:
            if ch in seen:
                return _inv(tid, "cycle")
            seen.add(ch)
            q.append(ch)
    if len(seen) != len(direct):
        return _inv(tid, "cycle")
    totals: dict[str, int] = {}
    for u in reversed(order):
        totals[u] = direct[u] + sum(totals[ch] for ch in children[u])
    direct_sum = sum(direct.values())
    return {
        "task_id": tid,
        "status": "valid",
        "root_id": root,
        "node_totals_cents": dict(sorted(totals.items())),
        "root_total_cents": totals[root],
        "direct_sum_cents": direct_sum,
        "tieout_ok": totals[root] == direct_sum,
    }


# 12. ops-office-lease-sqft-allocate
def _hamilton_alloc(total: int, weights: list[tuple[str, int]]) -> dict[str, int]:
    wsum = sum(w for _, w in weights)
    base: dict[str, int] = {}
    rems: list[tuple[int, str]] = []
    used = 0
    for name, w in weights:
        q, r = divmod(total * w, wsum)
        base[name] = q
        used += q
        rems.append((-r, name))
    rems.sort()
    rem_units = total - used
    for i in range(rem_units):
        base[rems[i][1]] += 1
    return base


def _lease_sqft_alloc(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    common = _int_in(d["common_sqft"], 0, 10**8)
    rent = _int_in(d["monthly_rent_cents"], 0, 10**11)
    cam = _int_in(d["monthly_cam_cents"], 0, 10**11)
    depts = d["departments"]
    if None in (common, rent, cam) or not isinstance(depts, list) or not (1 <= len(depts) <= 32):
        return _inv(tid, "bad_inputs")
    assert common is not None and rent is not None and cam is not None
    seen: set[str] = set()
    weights: list[tuple[str, int]] = []
    ded: dict[str, int] = {}
    for dp in depts:
        if not isinstance(dp, dict) or set(dp.keys()) != {"dept", "headcount", "dedicated_sqft"}:
            return _inv(tid, "bad_shape")
        nm = _tok(dp["dept"])
        hc = _int_in(dp["headcount"], 1, 100000)
        ds = _int_in(dp["dedicated_sqft"], 0, 10**8)
        if nm is None or nm in seen or hc is None or ds is None:
            return _inv(tid, "bad_dept")
        seen.add(nm)
        weights.append((nm, hc))
        ded[nm] = ds
    total_hc = sum(w for _, w in weights)
    total_cost = rent + cam
    c_sqft = _hamilton_alloc(common, weights)
    c_cost = _hamilton_alloc(total_cost, weights)
    allocs = [
        {
            "dept": nm,
            "headcount": hc,
            "dedicated_sqft": ded[nm],
            "common_sqft_share": c_sqft[nm],
            "total_sqft": ded[nm] + c_sqft[nm],
            "monthly_cost_cents": c_cost[nm],
        }
        for nm, hc in sorted(weights)
    ]
    return {
        "task_id": tid,
        "status": "valid",
        "total_headcount": total_hc,
        "total_cost_cents": total_cost,
        "allocations": allocs,
        "cost_tieout_ok": sum(a["monthly_cost_cents"] for a in allocs) == total_cost,
        "sqft_tieout_ok": sum(a["common_sqft_share"] for a in allocs) == common,
    }


# 13. ops-office-catering-perdiem-calc
def _catering_perdiem(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    hc = _int_in(d["headcount"], 1, 10000)
    diets = d["dietary_counts"]
    sub = _int_in(d["subtotal_cents"], 0, 10**10)
    tax = _int_in(d["tax_cents"], 0, 10**10)
    tip = _int_in(d["tip_cents"], 0, 10**10)
    deliv = _int_in(d["delivery_cents"], 0, 10**10)
    cap = _int_in(d["gsa_cap_cents"], 1, 10**8)
    if None in (hc, sub, tax, tip, deliv, cap) or not isinstance(diets, dict) or not (1 <= len(diets) <= 32):
        return _inv(tid, "bad_inputs")
    assert hc is not None and sub is not None and tax is not None and tip is not None and deliv is not None and cap is not None
    dsum = 0
    for k, v in diets.items():
        if _tok(k) is None:
            return _inv(tid, "bad_value")
        cnt = _int_in(v, 0, 10000)
        if cnt is None:
            return _inv(tid, "bad_value")
        dsum += cnt
    total = sub + tax + tip + deliv
    hc_ok = dsum == hc
    within_cap = total <= hc * cap
    per_ceil = (total + hc - 1) // hc
    return {
        "task_id": tid,
        "status": "valid",
        "dietary_sum": dsum,
        "headcount_match": hc_ok,
        "total_cents": total,
        "per_person_ceil_cents": per_ceil,
        "within_gsa_cap": within_cap,
        "pass_all": hc_ok and within_cap,
    }


# 14. ops-timesheet-billable-util
def _timesheet_util(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ot_thr = _int_in(d["ot_threshold_min"], 60, 10080)
    entries = d["entries"]
    if ot_thr is None or not isinstance(entries, list) or not (1 <= len(entries) <= 128):
        return _inv(tid, "bad_inputs")
    agg: dict[str, dict[str, int]] = {}
    raw_sum = 0
    for e in entries:
        if not isinstance(e, dict) or set(e.keys()) != {"employee", "category", "minutes"}:
            return _inv(tid, "bad_shape")
        emp = _tok(e["employee"])
        cat = e["category"]
        mins = _int_in(e["minutes"], 1, 10080)
        if emp is None or cat not in ("billable", "internal", "pto") or mins is None:
            return _inv(tid, "bad_entry")
        rec = agg.setdefault(emp, {"billable": 0, "internal": 0, "pto": 0})
        rec[cat] += mins
        raw_sum += mins
    emps: list[dict[str, Any]] = []
    tot_logged = 0
    for emp in sorted(agg):
        b, it, p = agg[emp]["billable"], agg[emp]["internal"], agg[emp]["pto"]
        worked = b + it
        logged = worked + p
        ot = max(0, worked - ot_thr)
        bill_bp = (2 * b * 10000 + logged) // (2 * logged)
        tot_logged += logged
        emps.append({
            "employee": emp,
            "billable_min": b,
            "internal_min": it,
            "pto_min": p,
            "logged_min": logged,
            "overtime_min": ot,
            "billable_bp": bill_bp,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "employees": emps,
        "total_logged_min": tot_logged,
        "tieout_ok": tot_logged == raw_sum,
    }


# 15. ops-proposal-pricing-tier-check
def _pricing_tier_qa(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cost = _int_in(d["unit_cost_cents"], 0, 10**10)
    min_mbp = _int_in(d["min_margin_bp"], 0, 9999)
    tiers = d["tiers"]
    if cost is None or min_mbp is None or not isinstance(tiers, list) or not (1 <= len(tiers) <= 32):
        return _inv(tid, "bad_inputs")
    seen: set[str] = set()
    parsed: list[dict[str, Any]] = []
    for t in tiers:
        if not isinstance(t, dict) or set(t.keys()) != {"tier_id", "min_qty", "max_qty", "unit_price_cents"}:
            return _inv(tid, "bad_shape")
        tid_s = _tok(t["tier_id"])
        mn = _int_in(t["min_qty"], 1, 10**9)
        mx = None if t["max_qty"] is None else _int_in(t["max_qty"], 1, 10**9)
        up = _int_in(t["unit_price_cents"], 1, 10**10)
        if tid_s is None or tid_s in seen or mn is None or up is None or (t["max_qty"] is not None and mx is None):
            return _inv(tid, "bad_tier")
        seen.add(tid_s)
        parsed.append({"tier_id": tid_s, "min_qty": mn, "max_qty": mx, "unit_price_cents": up})
    contiguous = True
    if parsed[0]["min_qty"] != 1:
        contiguous = False
    for i, t in enumerate(parsed):
        if t["max_qty"] is not None and t["min_qty"] > t["max_qty"]:
            contiguous = False
        if i < len(parsed) - 1:
            if t["max_qty"] is None or parsed[i + 1]["min_qty"] != t["max_qty"] + 1:
                contiguous = False
    monotonic = all(parsed[i]["unit_price_cents"] < parsed[i - 1]["unit_price_cents"] for i in range(1, len(parsed)))
    margin_bad = sorted(
        t["tier_id"]
        for t in parsed
        if (t["unit_price_cents"] - cost) * 10000 < min_mbp * t["unit_price_cents"]
    )
    return {
        "task_id": tid,
        "status": "valid",
        "contiguous_ok": contiguous,
        "monotonic_decrease_ok": monotonic,
        "margin_violation_tiers": margin_bad,
        "pass_all": contiguous and monotonic and (not margin_bad),
    }


HANDLERS = {
    "ops-xlsx-circular-ref-dag": _xlsx_cycle_dag,
    "ops-docx-heading-hierarchy-lint": _docx_headings,
    "ops-slide-deck-style-bounds": _slide_style_qa,
    "ops-pdf-acroform-tab-order": _pdf_tab_order,
    "ops-pdf-redaction-leak-scan": _pdf_redact_scan,
    "ops-docx-table-column-width-qa": _docx_tbl_widths,
    "ops-doc-crossref-figure-table": _doc_fig_tbl_ref,
    "ops-docx-footnote-numbering-qa": _docx_footnotes,
    "ops-slide-accessibility-order": _slide_a11y_qa,
    "ops-spreadsheet-percent-sum-qa": _pct_sum_qa,
    "ops-csv-hierarchy-rollups": _cost_tree_rollup,
    "ops-office-lease-sqft-allocate": _lease_sqft_alloc,
    "ops-office-catering-perdiem-calc": _catering_perdiem,
    "ops-timesheet-billable-util": _timesheet_util,
    "ops-proposal-pricing-tier-check": _pricing_tier_qa,
}


def parse_envelope(text: str) -> tuple[str, dict[str, Any]]:
    raw = _loads(text.strip())
    if not isinstance(raw, dict) or set(raw.keys()) != {"handler", "input"}:
        raise ValueError("INVALID_ENVELOPE")
    tid = raw["handler"]
    if not isinstance(tid, str) or tid not in ROUTE_MAP:
        raise ValueError("UNKNOWN_TASK")
    doc = raw["input"]
    if not isinstance(doc, dict) or len(doc) != 1:
        raise ValueError("INVALID_JSON_WRAPPER")
    key = ROUTE_MAP[tid]
    if key not in doc:
        raise ValueError("ROUTE_MISMATCH")
    return tid, doc


def render(text: str) -> str:
    tid, doc = parse_envelope(text)
    payload = doc[ROUTE_MAP[tid]]
    pre = _check_missing(tid, payload)
    if pre is not None:
        return json.dumps(pre, sort_keys=True, separators=(",", ":"))
    res = HANDLERS[tid](tid, payload)
    return json.dumps(res, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for ops-xlsx-circular-ref-dag")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        out = render(raw)
    except Exception as exc:
        sys.stdout.write(f"FIX: RENDER_ERROR: {exc}\n")
        return 1
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
