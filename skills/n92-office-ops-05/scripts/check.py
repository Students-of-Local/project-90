#!/usr/bin/env python3
"""Independent clean-room verifier for n92-office-ops-05 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "JSON Schema draft-07/2020-12 file to Markdown property reference table": "ops-docs-jsonschema-doc-tables",
    "Multi-author CMS Markdown posts to dup-slug, tag-enum & date-order lint": "ops-docs-yaml-frontmatter-slugs",
    "Obsidian/Notion Markdown vault to zero-inbound orphans & broken wikilinks": "ops-docs-internal-wiki-orphans",
    "Book printed TOC text vs extracted PDF page headings to page-number QA": "ops-docs-pdf-toc-page-parity",
    "Whitepaper draft numbers vs research JSON tables to stat-parity audit": "ops-docs-whitepaper-stat-ground",
    "Docs SDK code snippets vs test-suite manifest to untested-snippet audit": "ops-docs-sdk-snippet-compile-map",
    "KB articles metadata (last_reviewed, owner) to >180-day stale review CSV": "ops-docs-knowledge-base-stale-age",
    "Generated blog feed.xml/atom.xml to RFC 4287 schema, GUID & date-sort QA": "ops-docs-rss-atom-feed-lint",
    "Mixed curly quotes & NBSP chars in technical Markdown to clean ASCII text": "ops-docs-markdown-smartquotes-fix",
    "Patent specification text vs figure callout list to unmatched numeral QA": "ops-docs-patent-spec-part-nums",
    "PRD Markdown requirements to unique REQ-NNN IDs & priority-enum audit": "ops-docs-product-spec-req-ids",
    "Step-by-step tutorial Markdown to sequential numbering & file-path parity": "ops-docs-tutorial-step-continuity",
    "Historical Markdown newsletter issues to chronological archive INDEX.md": "ops-docs-newsletter-archive-index",
    "Slide deck Markdown + speaker notes to printable handout Markdown": "ops-docs-slide-handout-markdown",
    "Sample CSV + column metadata JSON to Markdown data-dictionary spec": "ops-docs-csv-data-dictionary-gen",
    "README Quickstart commands vs package.json/Makefile to drifted script QA": "ops-docs-readme-quickstart-test",
    "Multi-author manuscript metadata CSV to ORCID checksum & affiliation map": "ops-docs-academic-author-orcid",
    "Markdown [^ref] footnotes to orphan-marker & sequential-number tidy plan": "ops-docs-markdown-footnote-tidy",
    "CMS meta-title & meta-description CSV to char-bounds & dup-meta audit": "ops-docs-seo-meta-char-bounds",
    "Merged PR JSON list + section labels to grouped Markdown release notes": "ops-docs-release-notes-pr-link",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "ops-docs-jsonschema-doc-tables": ('props', 'req_props'),
    "ops-docs-yaml-frontmatter-slugs": ('slugs',),
    "ops-docs-internal-wiki-orphans": ('pages', 'links'),
    "ops-docs-pdf-toc-page-parity": ('toc_pages', 'pdf_pages'),
    "ops-docs-whitepaper-stat-ground": ('draft_n', 'table_n'),
    "ops-docs-sdk-snippet-compile-map": ('snippets', 'tested'),
    "ops-docs-knowledge-base-stale-age": ('ages_days', 'max_days'),
    "ops-docs-rss-atom-feed-lint": ('guids',),
    "ops-docs-markdown-smartquotes-fix": ('raw_text',),
    "ops-docs-patent-spec-part-nums": ('spec_nums', 'fig_nums'),
    "ops-docs-product-spec-req-ids": ('req_ids',),
    "ops-docs-tutorial-step-continuity": ('steps',),
    "ops-docs-newsletter-archive-index": ('dates',),
    "ops-docs-slide-handout-markdown": ('slides_n', 'notes_n'),
    "ops-docs-csv-data-dictionary-gen": ('cols', 'descs_n'),
    "ops-docs-readme-quickstart-test": ('readme_cmds', 'pkg_cmds'),
    "ops-docs-academic-author-orcid": ('orcid',),
    "ops-docs-markdown-footnote-tidy": ('markers', 'defs'),
    "ops-docs-seo-meta-char-bounds": ('title_len', 'desc_len'),
    "ops-docs-release-notes-pr-link": ('pr_num', 'label'),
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



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "ops-docs-jsonschema-doc-tables":
        ps, rq = _tok_pipe(f["props"]), _tok_pipe(f["req_props"])
        if not ps or rq is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "prop_count": len(ps), "missing_req": len(set(rq) - set(ps))}
    if wf == "ops-docs-yaml-frontmatter-slugs":
        ss = _tok_pipe(f["slugs"])
        if not ss: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "post_count": len(ss), "dup_slugs": len(ss) - len(set(ss))}
    if wf == "ops-docs-internal-wiki-orphans":
        pg, lk = _tok_pipe(f["pages"]), _tok_pipe(f["links"])
        if not pg or lk is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "orphans": len(set(pg) - set(lk)), "broken_links": len(set(lk) - set(pg))}
    if wf == "ops-docs-pdf-toc-page-parity":
        tp, pp = _num_pipe(f["toc_pages"]), _num_pipe(f["pdf_pages"])
        if not tp or not pp or len(tp) != len(pp): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "mismatch_count": sum(1 for a, b in zip(tp, pp) if a != b)}
    if wf == "ops-docs-whitepaper-stat-ground":
        dn, tn = f["draft_n"], f["table_n"]
        if type(dn) is not int or type(tn) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "parity_ok": dn == tn, "delta": dn - tn}
    if wf == "ops-docs-sdk-snippet-compile-map":
        sn, ts = _tok_pipe(f["snippets"]), _tok_pipe(f["tested"])
        if not sn or ts is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "untested_count": len(set(sn) - set(ts))}
    if wf == "ops-docs-knowledge-base-stale-age":
        ag, mx = _num_pipe(f["ages_days"]), f["max_days"]
        if not ag or type(mx) is not int or mx <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "stale_count": sum(1 for a in ag if a > mx)}
    if wf == "ops-docs-rss-atom-feed-lint":
        gs = _tok_pipe(f["guids"])
        if not gs: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "item_count": len(gs), "dup_guids": len(gs) - len(set(gs))}
    if wf == "ops-docs-markdown-smartquotes-fix":
        tx = f["raw_text"]
        if not _str_ok(tx): return _fail_rec(wf)
        bad = sum(1 for c in tx if ord(c) > 127)
        return {"task_id": wf, "status": "valid", "non_ascii_count": bad, "is_clean": bad == 0}
    if wf == "ops-docs-patent-spec-part-nums":
        sp, fg = _num_pipe(f["spec_nums"]), _num_pipe(f["fig_nums"])
        if not sp or not fg: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unmatched_count": len(set(sp) ^ set(fg))}
    if wf == "ops-docs-product-spec-req-ids":
        rs = _tok_pipe(f["req_ids"])
        if not rs: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "req_count": len(rs), "dup_reqs": len(rs) - len(set(rs))}
    if wf == "ops-docs-tutorial-step-continuity":
        st = _num_pipe(f["steps"])
        if not st: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sequential_ok": st == list(range(1, len(st) + 1)), "step_count": len(st)}
    if wf == "ops-docs-newsletter-archive-index":
        ds = _tok_pipe(f["dates"])
        if not ds: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "issue_count": len(ds), "chron_sorted": ds == sorted(ds)}
    if wf == "ops-docs-slide-handout-markdown":
        sn, nn = f["slides_n"], f["notes_n"]
        if type(sn) is not int or type(nn) is not int or sn <= 0 or nn < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_notes": max(0, sn - nn), "ready": nn >= sn}
    if wf == "ops-docs-csv-data-dictionary-gen":
        cs, dn = _tok_pipe(f["cols"]), f["descs_n"]
        if not cs or type(dn) is not int or dn < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "col_count": len(cs), "undocumented": max(0, len(cs) - dn)}
    if wf == "ops-docs-readme-quickstart-test":
        rc, pc = _tok_pipe(f["readme_cmds"]), _tok_pipe(f["pkg_cmds"])
        if not rc or pc is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "drifted_cmds": len(set(rc) - set(pc))}
    if wf == "ops-docs-academic-author-orcid":
        oc = f["orcid"]
        if not _str_ok(oc): return _fail_rec(wf)
        dig = oc.replace("-", "").strip().upper()
        if len(dig) != 16 or not _ascii_int(dig[:15]) or (dig[15] != "X" and not _ascii_int(dig[15])): return _fail_rec(wf)
        tot = 0
        for ch in dig[:15]:
            tot = (tot + int(ch)) * 2
        chk = (12 - (tot % 11)) % 11
        want = "X" if chk == 10 else str(chk)
        return {"task_id": wf, "status": "valid", "checksum_ok": dig[15] == want}
    if wf == "ops-docs-markdown-footnote-tidy":
        mk, df = _tok_pipe(f["markers"]), _tok_pipe(f["defs"])
        if mk is None or df is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "orphan_defs": len(set(df) - set(mk)), "missing_defs": len(set(mk) - set(df))}
    if wf == "ops-docs-seo-meta-char-bounds":
        tl, dl = f["title_len"], f["desc_len"]
        if type(tl) is not int or type(dl) is not int or tl < 0 or dl < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "title_ok": 10 <= tl <= 60, "desc_ok": 50 <= dl <= 160}
    pr, lb = f["pr_num"], f["label"]
    if type(pr) is not int or pr <= 0 or lb not in ("feat", "fix", "docs", "chore"): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "section": lb, "pr_ref": f"#{pr}"}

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
        if s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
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
            return ["FIX: workflow must match the memo Subject row."]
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
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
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
