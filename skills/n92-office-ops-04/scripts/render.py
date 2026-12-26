#!/usr/bin/env python3
"""Deterministic renderer for n92-office-ops-04."""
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


def _c_drill(f: dict[str, Any]) -> dict[str, Any]:
    raw, sla = f["steps"], f["sla_min"]
    if not (_is_str(raw) and _is_int(sla) and sla > 0): return _bad("ops-comms-emergency-drill-log")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("ops-comms-emergency-drill-log")
    late = 0
    for _, m_s in rs:
        m = _as_int(m_s)
        if m is None or m < 0: return _bad("ops-comms-emergency-drill-log")
        if m > sla: late += 1
    return {"task_id": "ops-comms-emergency-drill-log", "status": "valid", "step_count": len(rs), "sla_miss": late}

def _c_seg(f: dict[str, Any]) -> dict[str, Any]:
    raw, tag = f["subs"], f["release_tag"]
    if not (_is_str(raw) and _is_str(tag)): return _bad("ops-comms-changelog-subscriber-seg")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("ops-comms-changelog-subscriber-seg")
    tg = tag.strip().lower()
    hits = sum(1 for _, t in rs if t.lower() == tg)
    return {"task_id": "ops-comms-changelog-subscriber-seg", "status": "valid", "matched_subs": hits, "total_subs": len(rs)}

def _c_pin(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["pins"]
    if not _is_str(raw): return _bad("ops-comms-audio-bridge-pin-audit")
    ps = _list(raw)
    if ps is None: return _bad("ops-comms-audio-bridge-pin-audit")
    dups = len(ps) - len(set(ps))
    return {"task_id": "ops-comms-audio-bridge-pin-audit", "status": "valid", "room_count": len(ps), "duplicate_pins": dups}

def _c_bounty(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["claims"]
    if not _is_str(raw): return _bad("ops-comms-community-bounty-tally")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("ops-comms-community-bounty-tally")
    seen: set[str] = set()
    tot = dups = 0
    for pid, amt_s in rs:
        amt = _as_int(amt_s)
        if amt is None or amt < 0: return _bad("ops-comms-community-bounty-tally")
        if pid in seen:
            dups += 1
        else:
            seen.add(pid)
            tot += amt
    return {"task_id": "ops-comms-community-bounty-tally", "status": "valid", "payout_usd": tot, "duplicate_claims": dups}

def _c_press(f: dict[str, Any]) -> dict[str, Any]:
    raw, bounces = f["roster"], f["bounces"]
    if not (_is_str(raw) and _is_str(bounces)): return _bad("ops-comms-press-distribution-clean")
    rl, bl = _list(raw), _list(bounces)
    if rl is None or bl is None: return _bad("ops-comms-press-distribution-clean")
    kept = len(set(rl) - set(bl))
    return {"task_id": "ops-comms-press-distribution-clean", "status": "valid", "deliverable_count": kept, "dropped_count": len(set(rl) & set(bl))}

def _c_retro(f: dict[str, Any]) -> dict[str, Any]:
    raw, cap = f["votes"], f["budget"]
    if not (_is_str(raw) and _is_int(cap) and cap > 0): return _bad("ops-comms-team-retro-vote-sum")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("ops-comms-team-retro-vote-sum")
    tot = 0
    for _, v_s in rs:
        v = _as_int(v_s)
        if v is None or v < 0: return _bad("ops-comms-team-retro-vote-sum")
        tot += v
    return {"task_id": "ops-comms-team-retro-vote-sum", "status": "valid", "total_votes": tot, "within_budget": tot <= cap}

def _c_mkdocs(f: dict[str, Any]) -> dict[str, Any]:
    nav_s, fs_s = f["nav_pages"], f["disk_pages"]
    if not (_is_str(nav_s) and _is_str(fs_s)): return _bad("ops-docs-mkdocs-nav-sync")
    nl, fl = _list(nav_s), _list(fs_s)
    if nl is None or fl is None: return _bad("ops-docs-mkdocs-nav-sync")
    return {"task_id": "ops-docs-mkdocs-nav-sync", "status": "valid", "missing_files": len(set(nl) - set(fl)), "orphan_files": len(set(fl) - set(nl))}

def _c_rst(f: dict[str, Any]) -> dict[str, Any]:
    tlen, ulen = f["title_len"], f["underline_len"]
    if not (_is_int(tlen) and tlen >= 1 and _is_int(ulen) and ulen >= 1): return _bad("ops-docs-rst-directive-lint")
    return {"task_id": "ops-docs-rst-directive-lint", "status": "valid", "underline_ok": ulen >= tlen, "delta": ulen - tlen}

def _c_mdx(f: dict[str, Any]) -> dict[str, Any]:
    raw, req_s = f["present_fields"], f["required_fields"]
    if not (_is_str(raw) and _is_str(req_s)): return _bad("ops-docs-mdx-frontmatter-schema")
    pl, rl = _list(raw), _list(req_s)
    if pl is None or rl is None: return _bad("ops-docs-mdx-frontmatter-schema")
    miss = len(set(rl) - set(pl))
    return {"task_id": "ops-docs-mdx-frontmatter-schema", "status": "valid", "missing_count": miss, "schema_ok": miss == 0}

def _c_i18n(f: dict[str, Any]) -> dict[str, Any]:
    en_s, loc_s = f["en_pages"], f["loc_pages"]
    if not (_is_str(en_s) and _is_str(loc_s)): return _bad("ops-docs-i18n-locale-parity")
    el, ll = _list(en_s), _list(loc_s)
    if el is None or ll is None: return _bad("ops-docs-i18n-locale-parity")
    miss = len(set(el) - set(ll))
    return {"task_id": "ops-docs-i18n-locale-parity", "status": "valid", "missing_translations": miss, "parity_ok": miss == 0}

def _c_sitemap(f: dict[str, Any]) -> dict[str, Any]:
    ht_s, sm_s = f["html_pages"], f["sitemap_urls"]
    if not (_is_str(ht_s) and _is_str(sm_s)): return _bad("ops-docs-sitemap-docs-coverage")
    hl, sl = _list(ht_s), _list(sm_s)
    if hl is None or sl is None: return _bad("ops-docs-sitemap-docs-coverage")
    miss = len(set(hl) - set(sl))
    return {"task_id": "ops-docs-sitemap-docs-coverage", "status": "valid", "uncovered_pages": miss, "complete": miss == 0}

def _c_hcase(f: dict[str, Any]) -> dict[str, Any]:
    raw, mode = f["headings"], f["case_rule"]
    if not (_is_str(raw) and _is_str(mode)): return _bad("ops-docs-heading-case-style-lint")
    hs = _list(raw)
    if hs is None: return _bad("ops-docs-heading-case-style-lint")
    m = mode.strip().lower()
    if m not in ("title", "sentence"): return _bad("ops-docs-heading-case-style-lint")
    bad = sum(1 for h in hs if (h != h.title() if m == "title" else not h[0].isupper()))
    return {"task_id": "ops-docs-heading-case-style-lint", "status": "valid", "violation_count": bad, "heading_count": len(hs)}

def _c_readtime(f: dict[str, Any]) -> dict[str, Any]:
    words = f["word_count"]
    if not (_is_int(words) and words >= 0): return _bad("ops-docs-word-count-reading-time")
    return {"task_id": "ops-docs-word-count-reading-time", "status": "valid", "word_count": words, "minutes_220wpm": (words + 219) // 220}

def _c_openapi(f: dict[str, Any]) -> dict[str, Any]:
    tot, bad = f["example_count"], f["failing_count"]
    if not (_is_int(tot) and tot >= 0 and _is_int(bad) and 0 <= bad <= tot): return _bad("ops-docs-openapi-example-valid")
    return {"task_id": "ops-docs-openapi-example-valid", "status": "valid", "valid_count": tot - bad, "all_pass": bad == 0}

def _c_bluebook(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cites"]
    if not _is_str(raw): return _bad("ops-docs-legal-citation-bluebook")
    cs = _list(raw)
    if cs is None: return _bad("ops-docs-legal-citation-bluebook")
    id_n = sum(1 for c in cs if c.lower().startswith("id."))
    return {"task_id": "ops-docs-legal-citation-bluebook", "status": "valid", "cite_count": len(cs), "id_refs": id_n}

def _c_jats(f: dict[str, Any]) -> dict[str, Any]:
    refs, tgts = f["xref_ids"], f["target_ids"]
    if not (_is_str(refs) and _is_str(tgts)): return _bad("ops-docs-jats-xml-article-qa")
    rl, tl = _list(refs), _list(tgts)
    if rl is None or tl is None: return _bad("ops-docs-jats-xml-article-qa")
    brk = len(set(rl) - set(tl))
    return {"task_id": "ops-docs-jats-xml-article-qa", "status": "valid", "broken_xrefs": brk, "valid_xml": brk == 0}

def _c_book(f: dict[str, Any]) -> dict[str, Any]:
    actual, target = f["actual_words"], f["target_words"]
    if not (_is_int(actual) and actual >= 0 and _is_int(target) and target > 0): return _bad("ops-docs-book-chapter-word-budget")
    return {"task_id": "ops-docs-book-chapter-word-budget", "status": "valid", "variance_words": actual - target, "on_target": actual >= target}

def _c_redir(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["edges"]
    if not _is_str(raw): return _bad("ops-docs-kb-redirect-map-verify")
    rs = _rows(raw, ">", 2)
    if rs is None: return _bad("ops-docs-kb-redirect-map-verify")
    return {"task_id": "ops-docs-kb-redirect-map-verify", "status": "valid", "edge_count": len(rs), "loop_found": _has_cycle(rs)}

def _c_vale(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["hits"]
    if not _is_str(raw): return _bad("ops-docs-vale-passive-cliche-qa")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("ops-docs-vale-passive-cliche-qa")
    errs = sum(1 for _, sev in rs if sev.lower() == "error")
    return {"task_id": "ops-docs-vale-passive-cliche-qa", "status": "valid", "total_hits": len(rs), "error_hits": errs}

def _c_runbook(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cmds"]
    if not _is_str(raw): return _bad("ops-docs-runbook-command-safety")
    cs = _list(raw)
    if cs is None: return _bad("ops-docs-runbook-command-safety")
    risky = sum(1 for c in cs if c.lower() in ("remote_pipe", "unquoted_var", "sudo_rm"))
    return {"task_id": "ops-docs-runbook-command-safety", "status": "valid", "risky_count": risky, "safe": risky == 0}


SPECS = {
    "ops-comms-emergency-drill-log": (("sla_min", "steps"), _c_drill),
    "ops-comms-changelog-subscriber-seg": (("release_tag", "subs"), _c_seg),
    "ops-comms-audio-bridge-pin-audit": (("pins",), _c_pin),
    "ops-comms-community-bounty-tally": (("claims",), _c_bounty),
    "ops-comms-press-distribution-clean": (("bounces", "roster"), _c_press),
    "ops-comms-team-retro-vote-sum": (("budget", "votes"), _c_retro),
    "ops-docs-mkdocs-nav-sync": (("disk_pages", "nav_pages"), _c_mkdocs),
    "ops-docs-rst-directive-lint": (("title_len", "underline_len"), _c_rst),
    "ops-docs-mdx-frontmatter-schema": (("present_fields", "required_fields"), _c_mdx),
    "ops-docs-i18n-locale-parity": (("en_pages", "loc_pages"), _c_i18n),
    "ops-docs-sitemap-docs-coverage": (("html_pages", "sitemap_urls"), _c_sitemap),
    "ops-docs-heading-case-style-lint": (("case_rule", "headings"), _c_hcase),
    "ops-docs-word-count-reading-time": (("word_count",), _c_readtime),
    "ops-docs-openapi-example-valid": (("example_count", "failing_count"), _c_openapi),
    "ops-docs-legal-citation-bluebook": (("cites",), _c_bluebook),
    "ops-docs-jats-xml-article-qa": (("target_ids", "xref_ids"), _c_jats),
    "ops-docs-book-chapter-word-budget": (("actual_words", "target_words"), _c_book),
    "ops-docs-kb-redirect-map-verify": (("edges",), _c_redir),
    "ops-docs-vale-passive-cliche-qa": (("hits",), _c_vale),
    "ops-docs-runbook-command-safety": (("cmds",), _c_runbook),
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
