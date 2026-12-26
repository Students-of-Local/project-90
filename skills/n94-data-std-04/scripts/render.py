#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-04 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "std-parquet-file-compaction-plan": ('sizes_mb',),
    "std-password-vault-totp-uri-lint": ('alg', 'digits', 'has_issuer'),
    "std-photo-burst-gps-geotag-join": ('photo_ts', 'gpx_start', 'gpx_end'),
    "std-podcast-feed-archive-plan": ('rss_eps', 'local_eps'),
    "std-project-scaffold-manifest-diff": ('actual', 'template'),
    "std-receipt-pdf-folder-renamer": ('date', 'vendor', 'amount_c'),
    "std-ro-crate-metadata-validate": ('has_ctx', 'has_root', 'parts_n'),
    "std-rom-no-intro-dat-audit": ('file_crc', 'dat_crcs'),
    "std-rsync-dryrun-delta-summarize": ('flags',),
    "std-s3-lifecycle-storage-tier": ('gb', 'age_days'),
    "std-schema-registry-topic-map": ('topics', 'subjects'),
    "std-spreadsheet-workbook-audit": ('refs', 'has_cycle'),
    "std-sqlite-backup-retention-plan": ('backups', 'keep_n'),
    "std-symlink-dangling-cycle-audit": ('links',),
    "std-tabular-dictionary-code-sync": ('enums', 'dict_rows'),
    "std-tar-ustar-pax-header-audit": ('sizes', 'mode'),
    "std-tax-year-document-index": ('form', 'year'),
    "std-terraform-state-orphan-audit": ('state_ids', 'cloud_ids'),
    "csv-pivot-crosstab": ('rows',),
    "csv-synthetic-mask": ('vals',),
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



def _r_pq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sz = _pints(f["sizes_mb"], allow_neg=False)
    if not sz: return _inv(wf)
    small = sum(1 for x in sz if x < 128)
    tot = sum(sz)
    groups = max(1, (tot + 191) // 192)
    return {"task_id": wf, "status": "valid", "small_files": small, "target_groups": groups, "total_mb": tot}

def _r_totp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    alg, dig, hi = f["alg"], f["digits"], f["has_issuer"]
    if not _ok_text(alg) or type(dig) is not int or type(hi) is not bool: return _inv(wf)
    ok = alg.strip().upper() in ("SHA1", "SHA256", "SHA512") and dig in (6, 8) and hi
    return {"task_id": wf, "status": "valid", "alg_norm": alg.strip().upper(), "uri_ok": ok}

def _r_gpx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pt, gs, ge = f["photo_ts"], f["gpx_start"], f["gpx_end"]
    if type(pt) is not int or type(gs) is not int or type(ge) is not int or ge < gs: return _inv(wf)
    in_rng = gs <= pt <= ge
    pct = ((pt - gs) * 100) // (ge - gs) if (in_rng and ge > gs) else (100 if in_rng else -1)
    return {"task_id": wf, "status": "valid", "matched": in_rng, "interp_pct": pct}

def _r_pod(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, lc = _plist(f["rss_eps"]), _plist(f["local_eps"])
    if not rs or lc is None: return _inv(wf)
    miss = sorted(set(rs) - set(lc))
    return {"task_id": wf, "status": "valid", "missing_n": len(miss), "first_miss": miss[0] if miss else "none"}

def _r_scaf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, tp = _plist(f["actual"]), _plist(f["template"])
    if not ac or not tp: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_paths": len(set(tp) - set(ac)), "extra_paths": len(set(ac) - set(tp))}

def _r_rcpt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dt, vn, am = f["date"], f["vendor"], f["amount_c"]
    if not _ok_text(dt) or not _ok_text(vn) or type(am) is not int or am < 0: return _inv(wf)
    slug = "".join(c.lower() if c.isalnum() else "-" for c in vn.strip()).strip("-")
    return {"task_id": wf, "status": "valid", "filename": f"{dt.strip()}_{slug}_{am}.pdf"}

def _r_roc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hc, hr, pn = f["has_ctx"], f["has_root"], f["parts_n"]
    if type(hc) is not bool or type(hr) is not bool or type(pn) is not int or pn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "crate_valid": hc and hr and pn > 0, "parts_n": pn}

def _r_rom(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fc, dc = f["file_crc"], _plist(f["dat_crcs"])
    if not _ok_text(fc) or not dc: return _inv(wf)
    norm = fc.strip().lower()
    if len(norm) != 8 or any(c not in "0123456789abcdef" for c in norm): return _inv(wf)
    hit = norm in {x.lower() for x in dc}
    return {"task_id": wf, "status": "valid", "crc_match": hit}

def _r_rs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fl = _plist(f["flags"])
    if not fl: return _inv(wf)
    add_n = sum(1 for x in fl if x == "add")
    upd_n = sum(1 for x in fl if x == "upd")
    del_n = sum(1 for x in fl if x == "del")
    return {"task_id": wf, "status": "valid", "add_n": add_n, "upd_n": upd_n, "del_n": del_n}

def _r_s3(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gb, ag = f["gb"], f["age_days"]
    if type(gb) is not int or type(ag) is not int or gb < 0 or ag < 0: return _inv(wf)
    tier = "deep" if ag >= 180 else ("glacier" if ag >= 90 else ("ia" if ag >= 30 else "standard"))
    return {"task_id": wf, "status": "valid", "tier": tier, "tier_gb": gb}

def _r_kf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, sb = _plist(f["topics"]), _plist(f["subjects"])
    if not tp or sb is None: return _inv(wf)
    miss = sorted(t for t in tp if f"{t}-value" not in sb)
    return {"task_id": wf, "status": "valid", "unmapped_n": len(miss), "parity_ok": not miss}

def _r_xl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rf, cy = _plist(f["refs"]), f["has_cycle"]
    if not rf or type(cy) is not bool: return _inv(wf)
    bad = sum(1 for x in rf if "#REF!" in x)
    return {"task_id": wf, "status": "valid", "ref_errors": bad, "workbook_ok": bad == 0 and not cy}

def _r_bk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bks, kn = _plist(f["backups"]), f["keep_n"]
    if not bks or type(kn) is not int or kn < 0: return _inv(wf)
    prune = max(0, len(bks) - kn)
    return {"task_id": wf, "status": "valid", "keep_count": min(len(bks), kn), "prune_count": prune}

def _r_sym(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls = _plist(f["links"])
    if not ls: return _inv(wf)
    mp: dict[str, str] = {}
    for p in ls:
        if ">" not in p: return _inv(wf)
        a, b = p.split(">", 1)
        mp[a.strip()] = b.strip()
    cyc = False
    for start in mp:
        seen = set()
        cur = start
        while cur in mp:
            if cur in seen:
                cyc = True
                break
            seen.add(cur)
            cur = mp[cur]
    dangling = sum(1 for v in mp.values() if v.endswith("!"))
    return {"task_id": wf, "status": "valid", "link_count": len(mp), "dangling_n": dangling, "has_cycle": cyc}

def _r_td(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    en, dr = _plist(f["enums"]), _plist(f["dict_rows"])
    if not en or dr is None: return _inv(wf)
    miss = len(set(en) - set(dr))
    extra = len(set(dr) - set(en))
    return {"task_id": wf, "status": "valid", "missing_docs": miss, "stale_docs": extra}

def _r_tar(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sz = _pints(f["sizes"], allow_neg=False)
    md = f["mode"]
    if not sz or not _ok_text(md) or any(c not in "01234567" for c in md.strip()): return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_bytes": sum(sz), "member_n": len(sz), "world_write": md.strip()[-1] in ("2", "3", "6", "7")}

def _r_tax(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fm, yr = f["form"], f["year"]
    if not _ok_text(fm) or type(yr) is not int or yr < 1990 or yr > 2100: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dest_path": f"{yr}/{fm.strip().upper()}"}

def _r_tf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, cl = _plist(f["state_ids"]), _plist(f["cloud_ids"])
    if not st or cl is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "drift_missing": len(set(st) - set(cl)), "orphan_cloud": len(set(cl) - set(st))}

def _r_piv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _plist(f["rows"])
    if not rs: return _inv(wf)
    acc: dict[str, int] = {}
    for r in rs:
        if ":" not in r: return _inv(wf)
        k, v = r.split(":", 1)
        if not _is_digits(v.strip(), allow_neg=True): return _inv(wf)
        acc[k.strip()] = acc.get(k.strip(), 0) + int(v.strip())
    return {"task_id": wf, "status": "valid", "buckets": len(acc), "grand_total": sum(acc.values())}

def _r_msk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vs = _plist(f["vals"])
    if not vs: return _inv(wf)
    masked = [f"***{v[-4:]}" if len(v) > 4 else "****" for v in vs]
    return {"task_id": wf, "status": "valid", "masked_join": "|".join(masked)}

HANDLERS = {
    "std-parquet-file-compaction-plan": _r_pq,
    "std-password-vault-totp-uri-lint": _r_totp,
    "std-photo-burst-gps-geotag-join": _r_gpx,
    "std-podcast-feed-archive-plan": _r_pod,
    "std-project-scaffold-manifest-diff": _r_scaf,
    "std-receipt-pdf-folder-renamer": _r_rcpt,
    "std-ro-crate-metadata-validate": _r_roc,
    "std-rom-no-intro-dat-audit": _r_rom,
    "std-rsync-dryrun-delta-summarize": _r_rs,
    "std-s3-lifecycle-storage-tier": _r_s3,
    "std-schema-registry-topic-map": _r_kf,
    "std-spreadsheet-workbook-audit": _r_xl,
    "std-sqlite-backup-retention-plan": _r_bk,
    "std-symlink-dangling-cycle-audit": _r_sym,
    "std-tabular-dictionary-code-sync": _r_td,
    "std-tar-ustar-pax-header-audit": _r_tar,
    "std-tax-year-document-index": _r_tax,
    "std-terraform-state-orphan-audit": _r_tf,
    "csv-pivot-crosstab": _r_piv,
    "csv-synthetic-mask": _r_msk,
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
