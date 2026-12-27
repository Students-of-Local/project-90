#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-10 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Constitutional, Restatement & UCC references to Bluebook T1/R11/R12": "leg-bluebook-const-ucc-format",
    "Congressional bill, report & Fed. Reg. metadata to Bluebook citations": "leg-bluebook-legis-history-fmt",
    "Legal brief text to broken Id., supra & hereinafter anchor audit JSON": "leg-bluebook-shortcite-id-lint",
    "Treaty, UN resolution & ICJ/ECtHR metadata to Bluebook Rule 21 format": "leg-bluebook-treaty-icj-format",
    "Statute & regulation strings to Bluebook U.S.C., C.F.R. & Pub. L. JSON": "leg-bluebook-usc-cfr-format",
    "Judgment entry + Rule 50/59 tolling order dates to FRAP 4 appeal .ics": "leg-frap-appeal-clock-calc",
    "Witness home/work lat-lon + courthouse coords to FRCP 45 100-mile test": "leg-frcp45-100mile-subpoena",
    "Law-firm IOLTA bank statement, book ledger & client ledgers to 3-way tie": "leg-iolta-3way-reconcile",
    "Principal judgment cents + statutory rates to daily/compound interest": "leg-judgment-interest-calc",
    "Judgment entry & abstract recording CSV to state dormancy renewal .ics": "leg-judgment-lien-renewal-ics",
    "LEDES XML 2.0 e-billing file + approved rate card to line-item parity": "leg-ledes-xml2-rate-card-qa",
    "Slack/Teams JSON channel export to chronological thread transcript JSON": "leg-slack-teams-thread-render",
    "Claim accrual date, state SOL years & tolling periods to final bar date": "leg-sol-accrual-tolling-calc",
    "Code, classify, and catalog books, publications, films, audio-visual aids, and other library materials": "onet-22416-code-classify-catalog-books-publications",
    "Maintain inventory of audio-visual equipment": "onet-22434-maintain-inventory-audio-visual-equipment",
    "MARC21/MARCXML mapped to LoC BIBFRAME 2.0 Work/Instance JSON-LD": "std-bibframe2-rdf-mapping",
    "BibTeX library normalized to ASCII AuthorYearWord keys & brace lint": "std-bibtex-key-diacritic-canon",
    "GitHub CITATION.cff v1.2.0 YAML validator & BibTeX/CSL converter": "std-cff-citation-file-validate",
    "OAI-PMH oai_dc & Qualified Dublin Core dcterms XML validator": "std-dublin-core-oai-dc-lint",
    "EndNote XML <records> export converted to validated BibTeX entries": "std-endnote-xml-to-bibtex",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "leg-bluebook-const-ucc-format": ('src_kind', 'cite_num'),
    "leg-bluebook-legis-history-fmt": ('chamber', 'bill_no', 'cong'),
    "leg-bluebook-shortcite-id-lint": ('prior_cites', 'uses_id'),
    "leg-bluebook-treaty-icj-format": ('treaty', 'year'),
    "leg-bluebook-usc-cfr-format": ('title', 'sec'),
    "leg-frap-appeal-clock-calc": ('case_kind', 'us_party'),
    "leg-frcp45-100mile-subpoena": ('miles',),
    "leg-iolta-3way-reconcile": ('bank_c', 'book_c', 'clients_c'),
    "leg-judgment-interest-calc": ('principal', 'rate_bps', 'days'),
    "leg-judgment-lien-renewal-ics": ('entry_yr', 'dorm_yrs'),
    "leg-ledes-xml2-rate-card-qa": ('hours', 'rate', 'line_total'),
    "leg-slack-teams-thread-render": ('root_ts', 'reply_n'),
    "leg-sol-accrual-tolling-calc": ('accrual_yr', 'sol_yrs', 'toll_days'),
    "onet-22416-code-classify-catalog-books-publications": ('class_sys', 'call_no'),
    "onet-22434-maintain-inventory-audio-visual-equipment": ('items_n', 'checked_out'),
    "std-bibframe2-rdf-mapping": ('work_id', 'inst_n'),
    "std-bibtex-key-diacritic-canon": ('author', 'year', 'braces_bal'),
    "std-cff-citation-file-validate": ('cff_ver', 'has_license'),
    "std-dublin-core-oai-dc-lint": ('elements', 'has_lang'),
    "std-endnote-xml-to-bibtex": ('rec_type', 'has_doi'),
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
    if wf == "leg-bluebook-const-ucc-format":
        sk, cn = f["src_kind"], f["cite_num"]
        if sk not in ("const", "ucc", "rest") or not _str_ok(cn):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "src_kind": sk, "cite_num": cn.strip()}
    if wf == "leg-bluebook-legis-history-fmt":
        ch, bn, cg = f["chamber"], f["bill_no"], f["cong"]
        if ch not in ("HR", "S") or type(bn) is not int or type(cg) is not int or bn <= 0 or cg <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cite": f"{ch} {bn} ({cg}th)"}
    if wf == "leg-bluebook-shortcite-id-lint":
        pc, ui = f["prior_cites"], f["uses_id"]
        if type(pc) is not int or pc < 0 or type(ui) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "id_valid": (not ui) or (pc == 1)}
    if wf == "leg-bluebook-treaty-icj-format":
        tr, yr = f["treaty"], f["year"]
        if not _str_ok(tr) or type(yr) is not int or yr < 1800:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "treaty": tr.strip(), "year": yr}
    if wf == "leg-bluebook-usc-cfr-format":
        tl, sc = f["title"], f["sec"]
        if type(tl) is not int or not (1 <= tl <= 54) or not _str_ok(sc):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "usc": f"{tl} U.S.C. {sc.strip()}"}
    if wf == "leg-frap-appeal-clock-calc":
        ck, up = f["case_kind"], f["us_party"]
        if ck not in ("civil", "criminal") or type(up) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "appeal_days": 14 if ck == "criminal" else (60 if up else 30)}
    if wf == "leg-frcp45-100mile-subpoena":
        m = f["miles"]
        if type(m) is not int or m < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "in_range": m <= 100}
    if wf == "leg-iolta-3way-reconcile":
        bk, bo, cl = f["bank_c"], f["book_c"], _num_pipe(f["clients_c"], signed=True)
        if type(bk) is not int or type(bo) is not int or not cl:
            return _fail_rec(wf)
        sm = sum(cl)
        return {"task_id": wf, "status": "valid", "client_sum": sm, "tied": bk == bo == sm and all(x >= 0 for x in cl)}
    if wf == "leg-judgment-interest-calc":
        p, rb, d = f["principal"], f["rate_bps"], f["days"]
        if any(type(v) is not int or v < 0 for v in (p, rb, d)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "interest": (p * rb * d) // (10000 * 365)}
    if wf == "leg-judgment-lien-renewal-ics":
        ey, dy = f["entry_yr"], f["dorm_yrs"]
        if type(ey) is not int or type(dy) is not int or ey < 1900 or dy <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "renew_yr": ey + dy}
    if wf == "leg-ledes-xml2-rate-card-qa":
        h, r, lt = f["hours"], f["rate"], f["line_total"]
        if any(type(v) is not int or v < 0 for v in (h, r, lt)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "calc_total": h * r, "parity_ok": (h * r) == lt}
    if wf == "leg-slack-teams-thread-render":
        ts, rn = f["root_ts"], f["reply_n"]
        if not _str_ok(ts) or type(rn) is not int or rn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "root_ts": ts.strip(), "msg_total": rn + 1}
    if wf == "leg-sol-accrual-tolling-calc":
        ay, sy, td = f["accrual_yr"], f["sol_yrs"], f["toll_days"]
        if any(type(v) is not int for v in (ay, sy, td)) or ay < 1900 or sy <= 0 or td < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "base_bar_yr": ay + sy, "tolled": td > 0}
    if wf == "onet-22416-code-classify-catalog-books-publications":
        cs, cn = f["class_sys"], f["call_no"]
        if cs not in ("DDC", "LCC") or not _str_ok(cn):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "class_sys": cs, "call_no": cn.strip()}
    if wf == "onet-22434-maintain-inventory-audio-visual-equipment":
        it, co = f["items_n"], f["checked_out"]
        if type(it) is not int or type(co) is not int or it < 0 or co < 0 or co > it:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "avail_n": it - co}
    if wf == "std-bibframe2-rdf-mapping":
        wi, ins = f["work_id"], f["inst_n"]
        if not _str_ok(wi) or type(ins) is not int or ins < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "work_id": wi.strip(), "inst_n": ins}
    if wf == "std-bibtex-key-diacritic-canon":
        au, yr, bb = f["author"], f["year"], f["braces_bal"]
        if not _str_ok(au) or type(yr) is not int or yr < 1000 or type(bb) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "bib_key": f"{au.strip()}{yr}", "braces_bal": bb}
    if wf == "std-cff-citation-file-validate":
        cv, hl = f["cff_ver"], f["has_license"]
        if not _str_ok(cv) or type(hl) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cff_ok": cv.strip() == "1.2.0" and hl}
    if wf == "std-dublin-core-oai-dc-lint":
        el, hl = _tok_pipe(f["elements"]), f["has_lang"]
        if not el or type(hl) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "elem_n": len(el), "has_lang": hl}
    if wf == "std-endnote-xml-to-bibtex":
        rt, hd = f["rec_type"], f["has_doi"]
        if rt not in ("article", "book", "inproceedings") or type(hd) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "entry_type": rt, "has_doi": hd}
    return _fail_rec(wf)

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
