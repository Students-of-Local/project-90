#!/usr/bin/env python3
"""Independent checker for n92-office-ops-04."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'incident tabletop & fire-drill timestamp csv to step-sla scorecard json': 'ops-comms-emergency-drill-log', 'subscriber product-interest csv + release tags to targeted send slices': 'ops-comms-changelog-subscriber-seg', 'conference dial-in bridge table csv to duplicate pin & expired room qa': 'ops-comms-audio-bridge-pin-audit', 'contributor pr/issue bounty csv to tier payout & duplicate-claim audit': 'ops-comms-community-bounty-tally', 'journalist media list csv + bounce log to beat-grouped deliverable roster': 'ops-comms-press-distribution-clean', 'retrospective dot-vote export csv to budget-verified ranked action table': 'ops-comms-team-retro-vote-sum', 'mkdocs.yml navigation tree vs docs folder to orphan & missing-file audit': 'ops-docs-mkdocs-nav-sync', 'sphinx restructuredtext files to underline-length & broken :ref: audit': 'ops-docs-rst-directive-lint', 'mdx content collection vs schema json to missing field & bad-slug report': 'ops-docs-mdx-frontmatter-schema', 'english source docs vs localized doc trees to missing-page & heading drift': 'ops-docs-i18n-locale-parity', 'built docs html paths vs sitemap.xml to missing & noindex page audit': 'ops-docs-sitemap-docs-coverage', 'markdown headings + title/sentence-case rules to style-violation report': 'ops-docs-heading-case-style-lint', 'blog & kb markdown posts to exact word count & 220-wpm reading-time csv': 'ops-docs-word-count-reading-time', 'openapi 3.x yaml examples vs component schemas to failing-example audit': 'ops-docs-openapi-example-valid', 'policy & brief footnotes text to bluebook reporter & id./supra ref audit': 'ops-docs-legal-citation-bluebook', 'jats journal xml manuscript to xref target, table-id & orcid audit json': 'ops-docs-jats-xml-article-qa', 'book manuscript chapter files + target word contract to variance csv': 'ops-docs-book-chapter-word-budget', 'old vs new kb url paths + redirect csv to 404 gaps & redirect-loop qa': 'ops-docs-kb-redirect-map-verify', 'technical prose + banned-jargon rules json to line-cited lint report': 'ops-docs-vale-passive-cliche-qa', 'ops runbook shell code blocks to unquoted var & curl-pipe-sh risk audit': 'ops-docs-runbook-command-safety'}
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


def _v_drill(f: dict[str, Any]) -> dict[str, Any]:
    raw, sla = f["steps"], f["sla_min"]
    if not bool(_ok_s(raw) and _ok_i(sla) and sla > 0): return _err("ops-comms-emergency-drill-log")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("ops-comms-emergency-drill-log")
    late = 0
    for _, m_s in rs:
        m = _to_int(m_s)
        if m is None or m < 0: return _err("ops-comms-emergency-drill-log")
        if m > sla: late += 1
    return {"task_id": "ops-comms-emergency-drill-log", "status": "valid", "step_count": len(rs), "sla_miss": late}

def _v_seg(f: dict[str, Any]) -> dict[str, Any]:
    raw, tag = f["subs"], f["release_tag"]
    if not bool(_ok_s(raw) and _ok_s(tag)): return _err("ops-comms-changelog-subscriber-seg")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("ops-comms-changelog-subscriber-seg")
    tg = tag.strip().lower()
    hits = sum(1 for _, t in rs if t.lower() == tg)
    return {"task_id": "ops-comms-changelog-subscriber-seg", "status": "valid", "matched_subs": hits, "total_subs": len(rs)}

def _v_pin(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["pins"]
    if not _ok_s(raw): return _err("ops-comms-audio-bridge-pin-audit")
    ps = _items(raw)
    if ps is None: return _err("ops-comms-audio-bridge-pin-audit")
    dups = len(ps) - len(set(ps))
    return {"task_id": "ops-comms-audio-bridge-pin-audit", "status": "valid", "room_count": len(ps), "duplicate_pins": dups}

def _v_bounty(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["claims"]
    if not _ok_s(raw): return _err("ops-comms-community-bounty-tally")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("ops-comms-community-bounty-tally")
    seen: set[str] = set()
    tot = dups = 0
    for pid, amt_s in rs:
        amt = _to_int(amt_s)
        if amt is None or amt < 0: return _err("ops-comms-community-bounty-tally")
        if pid in seen:
            dups += 1
        else:
            seen.add(pid)
            tot += amt
    return {"task_id": "ops-comms-community-bounty-tally", "status": "valid", "payout_usd": tot, "duplicate_claims": dups}

def _v_press(f: dict[str, Any]) -> dict[str, Any]:
    raw, bounces = f["roster"], f["bounces"]
    if not bool(_ok_s(raw) and _ok_s(bounces)): return _err("ops-comms-press-distribution-clean")
    rl, bl = _items(raw), _items(bounces)
    if rl is None or bl is None: return _err("ops-comms-press-distribution-clean")
    kept = len(set(rl) - set(bl))
    return {"task_id": "ops-comms-press-distribution-clean", "status": "valid", "deliverable_count": kept, "dropped_count": len(set(rl) & set(bl))}

def _v_retro(f: dict[str, Any]) -> dict[str, Any]:
    raw, cap = f["votes"], f["budget"]
    if not bool(_ok_s(raw) and _ok_i(cap) and cap > 0): return _err("ops-comms-team-retro-vote-sum")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("ops-comms-team-retro-vote-sum")
    tot = 0
    for _, v_s in rs:
        v = _to_int(v_s)
        if v is None or v < 0: return _err("ops-comms-team-retro-vote-sum")
        tot += v
    return {"task_id": "ops-comms-team-retro-vote-sum", "status": "valid", "total_votes": tot, "within_budget": tot <= cap}

def _v_mkdocs(f: dict[str, Any]) -> dict[str, Any]:
    nav_s, fs_s = f["nav_pages"], f["disk_pages"]
    if not bool(_ok_s(nav_s) and _ok_s(fs_s)): return _err("ops-docs-mkdocs-nav-sync")
    nl, fl = _items(nav_s), _items(fs_s)
    if nl is None or fl is None: return _err("ops-docs-mkdocs-nav-sync")
    return {"task_id": "ops-docs-mkdocs-nav-sync", "status": "valid", "missing_files": len(set(nl) - set(fl)), "orphan_files": len(set(fl) - set(nl))}

def _v_rst(f: dict[str, Any]) -> dict[str, Any]:
    tlen, ulen = f["title_len"], f["underline_len"]
    if not bool(_ok_i(tlen) and tlen >= 1 and _ok_i(ulen) and ulen >= 1): return _err("ops-docs-rst-directive-lint")
    return {"task_id": "ops-docs-rst-directive-lint", "status": "valid", "underline_ok": ulen >= tlen, "delta": ulen - tlen}

def _v_mdx(f: dict[str, Any]) -> dict[str, Any]:
    raw, req_s = f["present_fields"], f["required_fields"]
    if not bool(_ok_s(raw) and _ok_s(req_s)): return _err("ops-docs-mdx-frontmatter-schema")
    pl, rl = _items(raw), _items(req_s)
    if pl is None or rl is None: return _err("ops-docs-mdx-frontmatter-schema")
    miss = len(set(rl) - set(pl))
    return {"task_id": "ops-docs-mdx-frontmatter-schema", "status": "valid", "missing_count": miss, "schema_ok": miss == 0}

def _v_i18n(f: dict[str, Any]) -> dict[str, Any]:
    en_s, loc_s = f["en_pages"], f["loc_pages"]
    if not bool(_ok_s(en_s) and _ok_s(loc_s)): return _err("ops-docs-i18n-locale-parity")
    el, ll = _items(en_s), _items(loc_s)
    if el is None or ll is None: return _err("ops-docs-i18n-locale-parity")
    miss = len(set(el) - set(ll))
    return {"task_id": "ops-docs-i18n-locale-parity", "status": "valid", "missing_translations": miss, "parity_ok": miss == 0}

def _v_sitemap(f: dict[str, Any]) -> dict[str, Any]:
    ht_s, sm_s = f["html_pages"], f["sitemap_urls"]
    if not bool(_ok_s(ht_s) and _ok_s(sm_s)): return _err("ops-docs-sitemap-docs-coverage")
    hl, sl = _items(ht_s), _items(sm_s)
    if hl is None or sl is None: return _err("ops-docs-sitemap-docs-coverage")
    miss = len(set(hl) - set(sl))
    return {"task_id": "ops-docs-sitemap-docs-coverage", "status": "valid", "uncovered_pages": miss, "complete": miss == 0}

def _v_hcase(f: dict[str, Any]) -> dict[str, Any]:
    raw, mode = f["headings"], f["case_rule"]
    if not bool(_ok_s(raw) and _ok_s(mode)): return _err("ops-docs-heading-case-style-lint")
    hs = _items(raw)
    if hs is None: return _err("ops-docs-heading-case-style-lint")
    m = mode.strip().lower()
    if m not in ("title", "sentence"): return _err("ops-docs-heading-case-style-lint")
    bad = sum(1 for h in hs if (h != h.title() if m == "title" else not h[0].isupper()))
    return {"task_id": "ops-docs-heading-case-style-lint", "status": "valid", "violation_count": bad, "heading_count": len(hs)}

def _v_readtime(f: dict[str, Any]) -> dict[str, Any]:
    words = f["word_count"]
    if not bool(_ok_i(words) and words >= 0): return _err("ops-docs-word-count-reading-time")
    return {"task_id": "ops-docs-word-count-reading-time", "status": "valid", "word_count": words, "minutes_220wpm": (words + 219) // 220}

def _v_openapi(f: dict[str, Any]) -> dict[str, Any]:
    tot, bad = f["example_count"], f["failing_count"]
    if not bool(_ok_i(tot) and tot >= 0 and _ok_i(bad) and 0 <= bad <= tot): return _err("ops-docs-openapi-example-valid")
    return {"task_id": "ops-docs-openapi-example-valid", "status": "valid", "valid_count": tot - bad, "all_pass": bad == 0}

def _v_bluebook(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cites"]
    if not _ok_s(raw): return _err("ops-docs-legal-citation-bluebook")
    cs = _items(raw)
    if cs is None: return _err("ops-docs-legal-citation-bluebook")
    id_n = sum(1 for c in cs if c.lower().startswith("id."))
    return {"task_id": "ops-docs-legal-citation-bluebook", "status": "valid", "cite_count": len(cs), "id_refs": id_n}

def _v_jats(f: dict[str, Any]) -> dict[str, Any]:
    refs, tgts = f["xref_ids"], f["target_ids"]
    if not bool(_ok_s(refs) and _ok_s(tgts)): return _err("ops-docs-jats-xml-article-qa")
    rl, tl = _items(refs), _items(tgts)
    if rl is None or tl is None: return _err("ops-docs-jats-xml-article-qa")
    brk = len(set(rl) - set(tl))
    return {"task_id": "ops-docs-jats-xml-article-qa", "status": "valid", "broken_xrefs": brk, "valid_xml": brk == 0}

def _v_book(f: dict[str, Any]) -> dict[str, Any]:
    actual, target = f["actual_words"], f["target_words"]
    if not bool(_ok_i(actual) and actual >= 0 and _ok_i(target) and target > 0): return _err("ops-docs-book-chapter-word-budget")
    return {"task_id": "ops-docs-book-chapter-word-budget", "status": "valid", "variance_words": actual - target, "on_target": actual >= target}

def _v_redir(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["edges"]
    if not _ok_s(raw): return _err("ops-docs-kb-redirect-map-verify")
    rs = _tbl(raw, ">", 2)
    if rs is None: return _err("ops-docs-kb-redirect-map-verify")
    return {"task_id": "ops-docs-kb-redirect-map-verify", "status": "valid", "edge_count": len(rs), "loop_found": _cycle_found(rs)}

def _v_vale(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["hits"]
    if not _ok_s(raw): return _err("ops-docs-vale-passive-cliche-qa")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("ops-docs-vale-passive-cliche-qa")
    errs = sum(1 for _, sev in rs if sev.lower() == "error")
    return {"task_id": "ops-docs-vale-passive-cliche-qa", "status": "valid", "total_hits": len(rs), "error_hits": errs}

def _v_runbook(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cmds"]
    if not _ok_s(raw): return _err("ops-docs-runbook-command-safety")
    cs = _items(raw)
    if cs is None: return _err("ops-docs-runbook-command-safety")
    risky = sum(1 for c in cs if c.lower() in ("remote_pipe", "unquoted_var", "sudo_rm"))
    return {"task_id": "ops-docs-runbook-command-safety", "status": "valid", "risky_count": risky, "safe": risky == 0}


DISPATCH = {
    "ops-comms-emergency-drill-log": (("sla_min", "steps"), _v_drill),
    "ops-comms-changelog-subscriber-seg": (("release_tag", "subs"), _v_seg),
    "ops-comms-audio-bridge-pin-audit": (("pins",), _v_pin),
    "ops-comms-community-bounty-tally": (("claims",), _v_bounty),
    "ops-comms-press-distribution-clean": (("bounces", "roster"), _v_press),
    "ops-comms-team-retro-vote-sum": (("budget", "votes"), _v_retro),
    "ops-docs-mkdocs-nav-sync": (("disk_pages", "nav_pages"), _v_mkdocs),
    "ops-docs-rst-directive-lint": (("title_len", "underline_len"), _v_rst),
    "ops-docs-mdx-frontmatter-schema": (("present_fields", "required_fields"), _v_mdx),
    "ops-docs-i18n-locale-parity": (("en_pages", "loc_pages"), _v_i18n),
    "ops-docs-sitemap-docs-coverage": (("html_pages", "sitemap_urls"), _v_sitemap),
    "ops-docs-heading-case-style-lint": (("case_rule", "headings"), _v_hcase),
    "ops-docs-word-count-reading-time": (("word_count",), _v_readtime),
    "ops-docs-openapi-example-valid": (("example_count", "failing_count"), _v_openapi),
    "ops-docs-legal-citation-bluebook": (("cites",), _v_bluebook),
    "ops-docs-jats-xml-article-qa": (("target_ids", "xref_ids"), _v_jats),
    "ops-docs-book-chapter-word-budget": (("actual_words", "target_words"), _v_book),
    "ops-docs-kb-redirect-map-verify": (("edges",), _v_redir),
    "ops-docs-vale-passive-cliche-qa": (("hits",), _v_vale),
    "ops-docs-runbook-command-safety": (("cmds",), _v_runbook),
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
