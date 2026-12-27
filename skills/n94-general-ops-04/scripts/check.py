#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "SOP document revision-history tables to monotonic version & signoff QA": "ops-docs-sop-version-history-qa",
    "Transcript + guest links to structured episode show-notes Markdown": "podcast-shownotes-gen",
    "Company/project metadata to standardized boilerplate & fact-sheet JSON": "press-kit-fact-sheet",
    "README Markdown + repo files to broken-badge & link audit JSON": "readme-badge-audit",
    "Changelog to char-bounded release post": "release-post",
    "Article body to bounded SEO/OG frontmatter": "seo-frontmatter-gen",
    "Report Markdown to bounded slide-deck JSON (max bullets & words/slide)": "slide-deck-outline-json",
    "Docs folder + brand glossary to forbidden/preferred term diff JSON": "style-guide-term-lint",
    "Timestamped transcript to chapter markers": "transcript-chapters",
    "Game night play-log CSV to player win-rates, H-index & avg duration JSON": "boardgame-playlog-stats",
    "Historical eBird life-list CSV vs new trip sightings to lifer & year diff": "ops-hobby-bird-life-list-diff",
    "Multi-player boardgame match scores CSV to Buchholz/SoS tiebreaker table": "ops-hobby-boardgame-swiss-tourney",
    "Club game night results CSV (Win/Loss/Draw) to Elo ladder & decay CSV": "ops-hobby-dice-bag-club-ladder",
    "Hobby paint inventory hex/RGB CSV vs target swatch to CIELAB Delta-E": "ops-hobby-miniature-paint-match",
    "Speedcubing solve times CSV (with +2/DNF) to WCA Ao5/Ao12 trimmed mean": "ops-hobby-rubiks-wca-avg-ao5",
    "CSAT/NPS survey comments to allowed theme & driver taxonomy CSV": "csat-verbatim-tagger",
    "Open helpdesk tickets CSV to <24h/1-3d/3-7d/7d+ aging & owner rollup": "support-backlog-age-buckets",
    "Repo metadata & authors to valid CITATION.cff": "repo-citation-cff",
    "Commit log to deterministic SemVer bump & next tag": "semver-bump-calc",
    "Keep-a-Changelog Markdown + tag list to verified GitHub compare links": "semver-changelog-links",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "ops-docs-sop-version-history-qa": ('versions', 'signed'),
    "podcast-shownotes-gen": ('guest', 'links'),
    "press-kit-fact-sheet": ('org', 'founded'),
    "readme-badge-audit": ('badges', 'broken'),
    "release-post": ('title', 'cap'),
    "seo-frontmatter-gen": ('headline', 'max_len'),
    "slide-deck-outline-json": ('slides', 'max_b'),
    "style-guide-term-lint": ('terms', 'banned'),
    "transcript-chapters": ('marks',),
    "boardgame-playlog-stats": ('wins', 'plays'),
    "ops-hobby-bird-life-list-diff": ('life', 'trip'),
    "ops-hobby-boardgame-swiss-tourney": ('opps',),
    "ops-hobby-dice-bag-club-ladder": ('rating', 'delta'),
    "ops-hobby-miniature-paint-match": ('rgb_a', 'rgb_b'),
    "ops-hobby-rubiks-wca-avg-ao5": ('times_ms',),
    "csat-verbatim-tagger": ('tags', 'allowed'),
    "support-backlog-age-buckets": ('ages_hr',),
    "repo-citation-cff": ('title', 'ver', 'authors'),
    "semver-bump-calc": ('ver', 'commits'),
    "semver-changelog-links": ('prev_tag', 'cur_tag'),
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
    if wf == "ops-docs-sop-version-history-qa":
        vs, sg = _num_pipe(f["versions"]), f["signed"]
        if not vs or type(sg) is not bool: return _fail_rec(wf)
        mo = all(vs[i] < vs[i + 1] for i in range(len(vs) - 1))
        return {"task_id": wf, "status": "valid", "monotonic": mo, "sop_ok": mo and sg}
    if wf == "podcast-shownotes-gen":
        g, ls = f["guest"], _tok_pipe(f["links"])
        if not _str_ok(g) or not ls: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "guest": g.strip(), "link_count": len(ls)}
    if wf == "press-kit-fact-sheet":
        o, yr = f["org"], f["founded"]
        if not _str_ok(o) or type(yr) is not int or yr < 1800 or yr > 2100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "org": o.strip(), "founded": yr}
    if wf == "readme-badge-audit":
        bs, br = f["badges"], f["broken"]
        if type(bs) is not int or type(br) is not int or bs < 0 or br < 0 or br > bs: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ok_badges": bs - br, "readme_ok": br == 0}
    if wf == "release-post":
        t, cap = f["title"], f["cap"]
        if not _str_ok(t) or type(cap) is not int or cap <= 0: return _fail_rec(wf)
        s = t.strip()
        return {"task_id": wf, "status": "valid", "post": s[:cap], "truncated": len(s) > cap}
    if wf == "seo-frontmatter-gen":
        h, ml = f["headline"], f["max_len"]
        if not _str_ok(h) or type(ml) is not int or ml <= 0: return _fail_rec(wf)
        s = h.strip()
        return {"task_id": wf, "status": "valid", "og_title": s[:ml], "fits": len(s) <= ml}
    if wf == "slide-deck-outline-json":
        sl, mb = _num_pipe(f["slides"]), f["max_b"]
        if not sl or type(mb) is not int or mb <= 0: return _fail_rec(wf)
        ov = sum(1 for x in sl if x > mb)
        return {"task_id": wf, "status": "valid", "over_slides": ov, "deck_ok": ov == 0}
    if wf == "style-guide-term-lint":
        ts, bn = _tok_pipe(f["terms"]), _tok_pipe(f["banned"])
        if not ts or bn is None: return _fail_rec(wf)
        h = len(set(ts) & set(bn))
        return {"task_id": wf, "status": "valid", "banned_hits": h, "style_ok": h == 0}
    if wf == "transcript-chapters":
        ms = _tok_pipe(f["marks"])
        if not ms: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "chapter_n": len(ms), "first_mark": ms[0]}
    if wf == "boardgame-playlog-stats":
        w, p = f["wins"], f["plays"]
        if type(w) is not int or type(p) is not int or p <= 0 or w < 0 or w > p: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "win_pct": (w * 100) // p}
    if wf == "ops-hobby-bird-life-list-diff":
        lf, tr = _tok_pipe(f["life"]), _tok_pipe(f["trip"])
        if not lf or not tr: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "lifer_n": len(set(tr) - set(lf)), "total_life": len(set(lf) | set(tr))}
    if wf == "ops-hobby-boardgame-swiss-tourney":
        op = _num_pipe(f["opps"])
        if not op: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "buchholz": sum(op), "rounds": len(op)}
    if wf == "ops-hobby-dice-bag-club-ladder":
        rt, dl = f["rating"], f["delta"]
        if type(rt) is not int or type(dl) is not int or rt < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "new_rating": rt + dl}
    if wf == "ops-hobby-miniature-paint-match":
        a, b = _num_pipe(f["rgb_a"]), _num_pipe(f["rgb_b"])
        if not a or not b or len(a) != 3 or len(b) != 3: return _fail_rec(wf)
        d = abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
        return {"task_id": wf, "status": "valid", "rgb_l1": d, "close_match": d <= 30}
    if wf == "ops-hobby-rubiks-wca-avg-ao5":
        ts = _num_pipe(f["times_ms"])
        if not ts or len(ts) < 5: return _fail_rec(wf)
        md = sorted(ts)[1:-1]
        return {"task_id": wf, "status": "valid", "trimmed_avg_ms": sum(md) // len(md)}
    if wf == "csat-verbatim-tagger":
        tg, al = _tok_pipe(f["tags"]), _tok_pipe(f["allowed"])
        if not tg or al is None: return _fail_rec(wf)
        bd = len(set(tg) - set(al))
        return {"task_id": wf, "status": "valid", "invalid_tags": bd, "taxonomy_ok": bd == 0}
    if wf == "support-backlog-age-buckets":
        ag = _num_pipe(f["ages_hr"])
        if not ag: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "lt24": sum(1 for x in ag if x < 24), "gt7d": sum(1 for x in ag if x >= 168)}
    if wf == "repo-citation-cff":
        t, v, au = f["title"], f["ver"], _tok_pipe(f["authors"])
        if not (_str_ok(t) and _str_ok(v) and au): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cff_ok": True, "author_n": len(au), "version": v.strip()}
    if wf == "semver-bump-calc":
        v, cs = f["ver"], _tok_pipe(f["commits"])
        if not _str_ok(v) or not cs: return _fail_rec(wf)
        ps = v.strip().split(".")
        if len(ps) != 3 or not all(_ascii_int(p) for p in ps): return _fail_rec(wf)
        maj, mn, pt = int(ps[0]), int(ps[1]), int(ps[2])
        lw = [c.lower() for c in cs]
        if any(c.startswith("break") for c in lw): maj, mn, pt, bm = maj + 1, 0, 0, "major"
        elif any(c.startswith("feat") for c in lw): mn, pt, bm = mn + 1, 0, "minor"
        else: pt, bm = pt + 1, "patch"
        return {"task_id": wf, "status": "valid", "bump": bm, "next_ver": f"{maj}.{mn}.{pt}"}
    p, c = f["prev_tag"], f["cur_tag"]
    if not (_str_ok(p) and _str_ok(c)): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "compare_ref": f"{p.strip()}...{c.strip()}"}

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
                return [f'FIX: The memo has ZERO "- " bullet lines! Delete "{k}" and emit empty fields: {{}}.'] if not bullets else [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                if bullets[k] == "":
                    return [f'FIX: field "{k}" is an EMPTY quoted string "" in the memo bullet (do NOT copy the Subject title). Emit ONLY: [{pkeys}] with "{k}":"" verbatim.']
                if type(bullets[k]) is str and not bullets[k].strip():
                    return [f'FIX: field "{k}" is a whitespace-only string of length {len(bullets[k])}. Copy the exact spaces verbatim inside quotes. Emit ONLY: [{pkeys}].']
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming). Emit ONLY: [{pkeys}]."]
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
