#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-10 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_bb_c(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sk, cn = f["src_kind"], f["cite_num"]
    if sk not in ("const", "ucc", "rest") or not _ok_text(cn):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "src_kind": sk, "cite_num": cn.strip()}

def _r_bb_l(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ch, bn, cg = f["chamber"], f["bill_no"], f["cong"]
    if ch not in ("HR", "S") or type(bn) is not int or type(cg) is not int or bn <= 0 or cg <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "cite": f"{ch} {bn} ({cg}th)"}

def _r_bb_id(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pc, ui = f["prior_cites"], f["uses_id"]
    if type(pc) is not int or pc < 0 or type(ui) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "id_valid": (not ui) or (pc == 1)}

def _r_bb_t(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tr, yr = f["treaty"], f["year"]
    if not _ok_text(tr) or type(yr) is not int or yr < 1800:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "treaty": tr.strip(), "year": yr}

def _r_bb_u(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tl, sc = f["title"], f["sec"]
    if type(tl) is not int or not (1 <= tl <= 54) or not _ok_text(sc):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "usc": f"{tl} U.S.C. {sc.strip()}"}

def _r_frap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ck, up = f["case_kind"], f["us_party"]
    if ck not in ("civil", "criminal") or type(up) is not bool:
        return _inv(wf)
    days = 14 if ck == "criminal" else (60 if up else 30)
    return {"task_id": wf, "status": "valid", "appeal_days": days}

def _r_frcp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    m = f["miles"]
    if type(m) is not int or m < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "in_range": m <= 100}

def _r_iolta(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bk, bo, cl = f["bank_c"], f["book_c"], _pints(f["clients_c"], allow_neg=True)
    if type(bk) is not int or type(bo) is not int or not cl:
        return _inv(wf)
    sm = sum(cl)
    neg = any(x < 0 for x in cl)
    return {"task_id": wf, "status": "valid", "client_sum": sm, "tied": bk == bo == sm and not neg}

def _r_jint(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, rb, d = f["principal"], f["rate_bps"], f["days"]
    if any(type(x) is not int or x < 0 for x in (p, rb, d)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "interest": (p * rb * d) // (10000 * 365)}

def _r_lien(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ey, dy = f["entry_yr"], f["dorm_yrs"]
    if type(ey) is not int or type(dy) is not int or ey < 1900 or dy <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "renew_yr": ey + dy}

def _r_ledes(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h, r, lt = f["hours"], f["rate"], f["line_total"]
    if any(type(x) is not int or x < 0 for x in (h, r, lt)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "calc_total": h * r, "parity_ok": (h * r) == lt}

def _r_slk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts, rn = f["root_ts"], f["reply_n"]
    if not _ok_text(ts) or type(rn) is not int or rn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "root_ts": ts.strip(), "msg_total": rn + 1}

def _r_sol(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ay, sy, td = f["accrual_yr"], f["sol_yrs"], f["toll_days"]
    if any(type(x) is not int for x in (ay, sy, td)) or ay < 1900 or sy <= 0 or td < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "base_bar_yr": ay + sy, "tolled": td > 0}

def _r_lib(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, cn = f["class_sys"], f["call_no"]
    if cs not in ("DDC", "LCC") or not _ok_text(cn):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "class_sys": cs, "call_no": cn.strip()}

def _r_av(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    it, co = f["items_n"], f["checked_out"]
    if type(it) is not int or type(co) is not int or it < 0 or co < 0 or co > it:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "avail_n": it - co}

def _r_bf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wi, ins = f["work_id"], f["inst_n"]
    if not _ok_text(wi) or type(ins) is not int or ins < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "work_id": wi.strip(), "inst_n": ins}

def _r_bib(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    au, yr, bb = f["author"], f["year"], f["braces_bal"]
    if not _ok_text(au) or type(yr) is not int or yr < 1000 or type(bb) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "bib_key": f"{au.strip()}{yr}", "braces_bal": bb}

def _r_cff(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cv, hl = f["cff_ver"], f["has_license"]
    if not _ok_text(cv) or type(hl) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "cff_ok": cv.strip() == "1.2.0" and hl}

def _r_dc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    el, hl = _plist(f["elements"]), f["has_lang"]
    if not el or type(hl) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "elem_n": len(el), "has_lang": hl}

def _r_en(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, hd = f["rec_type"], f["has_doi"]
    if rt not in ("article", "book", "inproceedings") or type(hd) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "entry_type": rt, "has_doi": hd}

HANDLERS = {
    "leg-bluebook-const-ucc-format": _r_bb_c,
    "leg-bluebook-legis-history-fmt": _r_bb_l,
    "leg-bluebook-shortcite-id-lint": _r_bb_id,
    "leg-bluebook-treaty-icj-format": _r_bb_t,
    "leg-bluebook-usc-cfr-format": _r_bb_u,
    "leg-frap-appeal-clock-calc": _r_frap,
    "leg-frcp45-100mile-subpoena": _r_frcp,
    "leg-iolta-3way-reconcile": _r_iolta,
    "leg-judgment-interest-calc": _r_jint,
    "leg-judgment-lien-renewal-ics": _r_lien,
    "leg-ledes-xml2-rate-card-qa": _r_ledes,
    "leg-slack-teams-thread-render": _r_slk,
    "leg-sol-accrual-tolling-calc": _r_sol,
    "onet-22416-code-classify-catalog-books-publications": _r_lib,
    "onet-22434-maintain-inventory-audio-visual-equipment": _r_av,
    "std-bibframe2-rdf-mapping": _r_bf,
    "std-bibtex-key-diacritic-canon": _r_bib,
    "std-cff-citation-file-validate": _r_cff,
    "std-dublin-core-oai-dc-lint": _r_dc,
    "std-endnote-xml-to-bibtex": _r_en,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
