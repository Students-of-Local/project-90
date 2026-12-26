#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Multi-folder .eml header export deduped by Message-ID & body hash": "std-email-eml-dedupe-message-id",
    "dev/staging/prod .env.example & values.yaml key-parity diff matrix": "std-env-config-matrix-parity",
    "Feed subscription list + fetch status log to 301/410 & dup cleanup": "std-feed-opml-dead-duplicate-map",
    "Arbitrary filenames normalized for Windows, macOS & Linux path safety": "std-filenames-cross-os-sanitize",
    "Indented ASCII directory tree spec parsed to canonical POSIX paths": "std-folder-tree-ascii-to-manifest",
    "Font metadata dump (OTF/TTF/WOFF2) audited for duplicates & license": "std-font-otf-ttf-inventory-lint",
    "Frictionless datapackage.json + CSV resources verified for bytes/SHA256": "std-frictionless-zip-bundle-pack",
    "Repo file sizes + .gitattributes audited for untracked Git LFS blobs": "std-git-lfs-pointer-manifest",
    "Repo branch & tag inventory triaged into merged/stale vs active plan": "std-git-tag-branch-stale-triage",
    "File inventory (dev, inode, size, sha256) to true hardlink savings": "std-hardlink-dedupe-savings-plan",
    "Base en.json vs target locale JSONs audited for keys & {var} parity": "std-i18n-locale-key-diff-audit",
    "Maildir/MBOX header & attachment dump to domain & byte-reclaim audit": "std-imap-mbox-folder-size-audit",
    "RFC 8984 JSCalendar JSON <-> RFC 5545 iCalendar VEVENT converter": "std-jscalendar-rfc8984-convert",
    "Test golden JSON outputs canonicalized with volatile UUID/date masks": "std-json-golden-snapshot-canonical",
    "Multi-file Markdown docs audited for duplicate anchors & bad fragments": "std-markdown-slug-heading-collide",
    "Video library paths paired with .srt/.vtt ISO 639-2 language subs": "std-media-subtitle-lang-pair-match",
    "Workspace package manifests resolved into internal dependency DAG": "std-monorepo-workspace-graph",
    "Notion Markdown/CSV export tree cleaned of 32-hex UUID filename tails": "std-notion-export-uuid-strip",
    "Markdown note graph ([[wikilinks]] & paths) to broken/orphan report": "std-obsidian-backlink-orphan-map",
    "Obsidian vault Markdown YAML frontmatter validated against schema": "std-obsidian-yaml-frontmatter-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "std-email-eml-dedupe-message-id": ('msg_ids', 'folder_cnt'),
    "std-env-config-matrix-parity": ('dev_keys', 'prod_keys'),
    "std-feed-opml-dead-duplicate-map": ('codes', 'dup_cnt'),
    "std-filenames-cross-os-sanitize": ('raw_name', 'max_len'),
    "std-folder-tree-ascii-to-manifest": ('entries', 'root_dir'),
    "std-font-otf-ttf-inventory-lint": ('formats', 'ofl_ok'),
    "std-frictionless-zip-bundle-pack": ('res_bytes', 'hash_ok'),
    "std-git-lfs-pointer-manifest": ('sizes_mb', 'thresh_mb'),
    "std-git-tag-branch-stale-triage": ('branches', 'days_old'),
    "std-hardlink-dedupe-savings-plan": ('size_kb', 'copies'),
    "std-i18n-locale-key-diff-audit": ('base_keys', 'loc_keys'),
    "std-imap-mbox-folder-size-audit": ('mbox_mb', 'attach_mb'),
    "std-jscalendar-rfc8984-convert": ('uid', 'dur_min'),
    "std-json-golden-snapshot-canonical": ('keys_in', 'masked'),
    "std-markdown-slug-heading-collide": ('headings', 'doc_cnt'),
    "std-media-subtitle-lang-pair-match": ('langs', 'sub_fmt'),
    "std-monorepo-workspace-graph": ('pkgs', 'edges'),
    "std-notion-export-uuid-strip": ('filename', 'has_uuid'),
    "std-obsidian-backlink-orphan-map": ('notes', 'links'),
    "std-obsidian-yaml-frontmatter-lint": ('fm_keys', 'req_keys'),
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



def _expected(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    if slug == "std-email-eml-dedupe-message-id":
        ids, fc = _tok_pipe(data["msg_ids"]), data["folder_cnt"]
        if not ids or type(fc) is not int or fc < 1: return _fail_rec(slug)
        u = len({x.lower() for x in ids})
        return {"task_id": slug, "status": "valid", "unique_msgs": u, "dupes": len(ids) - u}
    if slug == "std-env-config-matrix-parity":
        d, p = _tok_pipe(data["dev_keys"]), _tok_pipe(data["prod_keys"])
        if not d or not p: return _fail_rec(slug)
        sd, sp = set(d), set(p)
        return {"task_id": slug, "status": "valid", "missing_prod": len(sd - sp), "parity_ok": sd == sp}
    if slug == "std-feed-opml-dead-duplicate-map":
        cds, dc = _num_pipe(data["codes"]), data["dup_cnt"]
        if not cds or type(dc) is not int or dc < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "dead_feeds": len([c for c in cds if c in {301, 410, 404}]), "dup_cnt": dc}
    if slug == "std-filenames-cross-os-sanitize":
        rn, ml = data["raw_name"], data["max_len"]
        if not _str_ok(rn) or type(ml) is not int or ml < 1: return _fail_rec(slug)
        ill = set('<>:"/|?*')
        hit = any(ch in ill for ch in rn)
        out = "".join("_" if ch in ill else ch for ch in rn.strip())[:ml]
        return {"task_id": slug, "status": "valid", "sanitized": out, "changed": hit or len(rn.strip()) > ml}
    if slug == "std-folder-tree-ascii-to-manifest":
        es, rd = _tok_pipe(data["entries"]), data["root_dir"]
        if not es or not _str_ok(rd): return _fail_rec(slug)
        b = rd.strip().rstrip("/")
        return {"task_id": slug, "status": "valid", "path_cnt": len(es), "root": b}
    if slug == "std-font-otf-ttf-inventory-lint":
        fm, ok = _tok_pipe(data["formats"]), data["ofl_ok"]
        if not fm or type(ok) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "font_cnt": len(fm), "web_ready": "woff2" in {x.lower() for x in fm}, "ofl_ok": ok}
    if slug == "std-frictionless-zip-bundle-pack":
        rb, ok = _num_pipe(data["res_bytes"]), data["hash_ok"]
        if not rb or type(ok) is not bool or any(v < 0 for v in rb): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "total_bytes": sum(rb), "bundle_ok": ok}
    if slug == "std-git-lfs-pointer-manifest":
        ss, th = _num_pipe(data["sizes_mb"]), data["thresh_mb"]
        if not ss or type(th) is not int or th < 1: return _fail_rec(slug)
        ov = len([x for x in ss if x >= th])
        return {"task_id": slug, "status": "valid", "lfs_candidates": ov, "needs_lfs": ov > 0}
    if slug == "std-git-tag-branch-stale-triage":
        bs, d = _tok_pipe(data["branches"]), data["days_old"]
        if not bs or type(d) is not int or d < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "branch_cnt": len(bs), "stale": d > 90}
    if slug == "std-hardlink-dedupe-savings-plan":
        kb, cp = data["size_kb"], data["copies"]
        if type(kb) is not int or type(cp) is not int or kb < 0 or cp < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "reclaim_kb": kb * (cp - 1), "dedupe": cp > 1}
    if slug == "std-i18n-locale-key-diff-audit":
        bk, lk = _tok_pipe(data["base_keys"]), _tok_pipe(data["loc_keys"])
        if not bk or not lk: return _fail_rec(slug)
        diff = set(bk) - set(lk)
        return {"task_id": slug, "status": "valid", "missing_cnt": len(diff), "complete": not diff}
    if slug == "std-imap-mbox-folder-size-audit":
        mb, am = data["mbox_mb"], data["attach_mb"]
        if type(mb) is not int or type(am) is not int or mb <= 0 or am < 0 or am > mb: return _fail_rec(slug)
        p = (am * 100) // mb
        return {"task_id": slug, "status": "valid", "attach_pct": p, "heavy": p >= 50}
    if slug == "std-jscalendar-rfc8984-convert":
        u, dm = data["uid"], data["dur_min"]
        if not _str_ok(u) or type(dm) is not int or dm <= 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "uid": u.strip(), "vevent_dur": f"PT{dm}M"}
    if slug == "std-json-golden-snapshot-canonical":
        ks, mk = _tok_pipe(data["keys_in"]), data["masked"]
        if not ks or type(mk) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "sorted_keys": ",".join(sorted(ks)), "masked": mk}
    if slug == "std-markdown-slug-heading-collide":
        hs, dc = _tok_pipe(data["headings"]), data["doc_cnt"]
        if not hs or type(dc) is not int or dc < 1: return _fail_rec(slug)
        sl = [z.lower().replace(" ", "-") for z in hs]
        return {"task_id": slug, "status": "valid", "heading_cnt": len(sl), "collisions": len(sl) - len(set(sl))}
    if slug == "std-media-subtitle-lang-pair-match":
        lg, sf = _tok_pipe(data["langs"]), data["sub_fmt"]
        if not lg or sf not in {"srt", "vtt", "ass"}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "lang_cnt": len(lg), "sub_fmt": sf}
    if slug == "std-monorepo-workspace-graph":
        ps, es = _tok_pipe(data["pkgs"]), data["edges"]
        if not ps or type(es) is not int or es < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "pkg_cnt": len(ps), "edge_cnt": es}
    if slug == "std-notion-export-uuid-strip":
        fn, hu = data["filename"], data["has_uuid"]
        if not _str_ok(fn) or type(hu) is not bool: return _fail_rec(slug)
        segs = fn.strip().rsplit(" ", 1)
        out = segs[0] if (hu and len(segs) == 2) else fn.strip()
        return {"task_id": slug, "status": "valid", "cleaned_name": out, "stripped": hu and len(segs) == 2}
    if slug == "std-obsidian-backlink-orphan-map":
        ns, ls = _tok_pipe(data["notes"]), _tok_pipe(data["links"])
        if not ns or not ls: return _fail_rec(slug)
        known = {z.lower() for z in ns}
        bad = len([z for z in ls if z.lower() not in known])
        return {"task_id": slug, "status": "valid", "broken_cnt": bad, "clean_graph": bad == 0}
    if slug == "std-obsidian-yaml-frontmatter-lint":
        fk, rk = _tok_pipe(data["fm_keys"]), _tok_pipe(data["req_keys"])
        if not fk or not rk: return _fail_rec(slug)
        miss = len(set(rk) - set(fk))
        return {"task_id": slug, "status": "valid", "missing_fm": miss, "schema_ok": miss == 0}
    return _fail_rec(slug)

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
