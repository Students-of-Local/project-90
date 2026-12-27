#!/usr/bin/env python3
"""Deterministic renderer for n94-office-ops-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "cx-ppc-impr-share-loss-audit": ('impr_pct', 'lost_bud'),
    "cx-sms-tcpa-gsm7-char-audit": ('chars', 'send_hr'),
    "cx-smtp-bounce-code-classify": ('code', 'retry_ok'),
    "cx-social-asset-spec-srt-qa": ('dur_sec', 'has_srt'),
    "cx-social-og-preview-cache-qa": ('img_kb', 'canon_ok'),
    "meta-og-pixel-event-audit": ('currency', 'has_id'),
    "action-log-overdue-digest": ('due_days', 'blocked'),
    "committee-minutes-actions": ('owners', 'item_cnt'),
    "decision-log-adr-format": ('adr_num', 'status'),
    "directory-readme-index-gen": ('files', 'has_hdr'),
    "equipment-checkout-ledger": ('days_out', 'max_days'),
    "invoice-numbering-gap-audit": ('inv_nums', 'void_cnt'),
    "office-supply-reorder-csv": ('on_hand', 'par_lvl'),
    "onet-2821-enter-digitized-data-electronic-prepress": ('src_dev', 'dpi'),
    "onet-2828-enter-data-coordinates-images-color": ('coords', 'color_mode'),
    "ops-csv-zip-fips-county-map": ('zip_code', 'fips'),
    "ops-docx-track-changes-ledger": ('edits', 'open_cmt'),
    "ops-hr-orgchart-span-control": ('reports', 'has_cycle'),
    "ops-ics-rrule-dst-expand": ('tzid', 'count'),
    "ops-mail-merge-cond-branches": ('branches', 'hit_cnt'),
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



def _r_ppc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ip, lb = f["impr_pct"], f["lost_bud"]
    if type(ip) is not int or type(lb) is not int or not (0 <= ip <= 100) or not (0 <= lb <= 100): return _inv(wf)
    return {"task_id": wf, "status": "valid", "lost_rank": max(0, 100 - ip - lb), "bud_capped": lb >= 20}

def _r_sms(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ch, hr = f["chars"], f["send_hr"]
    if type(ch) is not int or type(hr) is not int or ch <= 0 or not (0 <= hr <= 23): return _inv(wf)
    segs = (ch + 159) // 160 if ch <= 160 else (ch + 152) // 153
    return {"task_id": wf, "status": "valid", "segments": segs, "tcpa_ok": 8 <= hr < 21}

def _r_smtp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd, ro = f["code"], f["retry_ok"]
    if type(cd) is not int or not (200 <= cd <= 599) or type(ro) is not bool: return _inv(wf)
    kind = "hard" if cd >= 500 else ("soft" if cd >= 400 else "ok")
    return {"task_id": wf, "status": "valid", "kind": kind, "suppress": kind == "hard"}

def _r_soc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, hs = f["dur_sec"], f["has_srt"]
    if type(ds) is not int or ds <= 0 or type(hs) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dur_sec": ds, "ready": hs and ds <= 90}

def _r_og(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kb, co = f["img_kb"], f["canon_ok"]
    if type(kb) is not int or kb < 0 or type(co) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "size_ok": kb <= 500, "canon_ok": co}

def _r_pix(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cu, hi = f["currency"], f["has_id"]
    if not _ok_text(cu) or len(cu.strip()) != 3 or type(hi) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "currency": cu.strip().upper(), "dedup_ok": hi}

def _r_act(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dd, bl = f["due_days"], f["blocked"]
    if type(dd) is not int or type(bl) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "overdue": dd < 0, "escalate": dd < 0 or bl}

def _r_min(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ow, ic = _plist(f["owners"]), f["item_cnt"]
    if not ow or type(ic) is not int or ic < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "owner_cnt": len(ow), "item_cnt": ic}

def _r_adr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    an, st = f["adr_num"], f["status"]
    if type(an) is not int or an <= 0 or st not in ("proposed", "accepted", "superseded"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "adr_id": f"ADR-{an:04d}", "status_lbl": st}

def _r_idx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fs, hh = _plist(f["files"]), f["has_hdr"]
    if not fs or type(hh) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "file_cnt": len(fs), "index_ok": hh}

def _r_eq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    do, md = f["days_out"], f["max_days"]
    if type(do) is not int or type(md) is not int or do < 0 or md <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "overdue": do > md, "over_by": max(0, do - md)}

def _r_inv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ns, vc = _pints(f["inv_nums"]), f["void_cnt"]
    if not ns or type(vc) is not int or vc < 0: return _inv(wf)
    sn = sorted(set(ns))
    gaps = (sn[-1] - sn[0] + 1) - len(sn)
    return {"task_id": wf, "status": "valid", "gap_cnt": gaps, "dupes": len(ns) - len(sn)}

def _r_sup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    oh, pl = f["on_hand"], f["par_lvl"]
    if type(oh) is not int or type(pl) is not int or oh < 0 or pl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "order_qty": max(0, pl - oh), "reorder": oh < pl}

def _r_pre(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sd, dp = f["src_dev"], f["dpi"]
    if sd not in ("scanner", "camera", "keyboard", "mouse") or type(dp) is not int or dp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "src_dev": sd, "print_ok": dp >= 300}

def _r_crd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, cm = _pints(f["coords"]), f["color_mode"]
    if not cs or cm not in ("CMYK", "RGB", "GRAY"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "coord_cnt": len(cs), "color_mode": cm}

def _r_zip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    zc, fp = f["zip_code"], f["fips"]
    if not _ok_text(zc) or not _is_digits(zc.strip()) or len(zc.strip()) != 5 or not _ok_text(fp): return _inv(wf)
    return {"task_id": wf, "status": "valid", "zip": zc.strip(), "fips": fp.strip()}

def _r_dcx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ed, oc = f["edits"], f["open_cmt"]
    if type(ed) is not int or type(oc) is not int or ed < 0 or oc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "edits": ed, "clean": oc == 0}

def _r_org(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rp, hc = f["reports"], f["has_cycle"]
    if type(rp) is not int or rp < 0 or type(hc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "span": rp, "tree_ok": not hc}

def _r_ics(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tz, ct = f["tzid"], f["count"]
    if not _ok_text(tz) or type(ct) is not int or ct <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "tzid": tz.strip(), "count": ct}

def _r_mm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    br, hc = f["branches"], f["hit_cnt"]
    if type(br) is not int or type(hc) is not int or br <= 0 or hc < 0 or hc > br: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cov_pct": (hc * 100) // br, "full_cov": hc == br}

HANDLERS = {
    "cx-ppc-impr-share-loss-audit": _r_ppc,
    "cx-sms-tcpa-gsm7-char-audit": _r_sms,
    "cx-smtp-bounce-code-classify": _r_smtp,
    "cx-social-asset-spec-srt-qa": _r_soc,
    "cx-social-og-preview-cache-qa": _r_og,
    "meta-og-pixel-event-audit": _r_pix,
    "action-log-overdue-digest": _r_act,
    "committee-minutes-actions": _r_min,
    "decision-log-adr-format": _r_adr,
    "directory-readme-index-gen": _r_idx,
    "equipment-checkout-ledger": _r_eq,
    "invoice-numbering-gap-audit": _r_inv,
    "office-supply-reorder-csv": _r_sup,
    "onet-2821-enter-digitized-data-electronic-prepress": _r_pre,
    "onet-2828-enter-data-coordinates-images-color": _r_crd,
    "ops-csv-zip-fips-county-map": _r_zip,
    "ops-docx-track-changes-ledger": _r_dcx,
    "ops-hr-orgchart-span-control": _r_org,
    "ops-ics-rrule-dst-expand": _r_ics,
    "ops-mail-merge-cond-branches": _r_mm,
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
