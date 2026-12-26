#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "std-patent-biblio-claims-extract": ('pub_no', 'cpc_codes', 'claims_n'),
    "std-payroll-register-gross-net": ('gross', 'deduct', 'tax', 'net'),
    "std-pdf-bookmark-outline-extract": ('pages', 'depths'),
    "std-pubmed-medline-nbib-extract": ('pmid', 'authors', 'mesh_terms'),
    "std-rss-podcast-itunes-extract": ('guid', 'dur_str', 'bytes_len'),
    "std-sec-13f-holdings-xml-extract": ('cusip', 'shares', 'val_k'),
    "std-sec-edgar-xbrl-table-extract": ('assets', 'liab', 'equity'),
    "std-step-ifc-entity-count-extract": ('schema', 'unit', 'refs_n', 'dangling'),
    "std-stl-obj-mesh-header-extract": ('verts', 'tris', 'open_edges'),
    "std-systemd-journal-export-parse": ('unit', 'prio', 'msg'),
    "table-convert": ('headers', 'rows_n'),
    "weather-station-csv": ('station', 'temp_c', 'hpa'),
    "dataset-schema-audit": ('cols_a', 'cols_b'),
    "exif-album-cluster": ('dates', 'city'),
    "std-browser-history-domain-rollup": ('urls', 'visits'),
    "std-calibre-metadata-opf-lint": ('isbn13', 'author_sort'),
    "std-cron-crontab-inventory-audit": ('mins', 'hosts_n'),
    "std-csv-shard-split-recombine": ('total_rows', 'shards_n'),
    "std-dataset-card-croissant-lint": ('sha_ok', 'has_recordset'),
    "std-docker-layer-tar-bloat-audit": ('layer_kb', 'whiteout_n'),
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



def _r_pat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pn, cpc, cn = f["pub_no"], _plist(f["cpc_codes"]), f["claims_n"]
    if not _ok_text(pn) or not cpc or type(cn) is not int or cn <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "pub_no": pn.strip(), "cpc_n": len(cpc), "claims_n": cn}

def _r_pay(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g, d, t, n = f["gross"], f["deduct"], f["tax"], f["net"]
    if any(type(x) is not int or x < 0 for x in (g, d, t, n)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "calc_net": g - d - t, "balanced": (g - d - t) == n}

def _r_pdf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, ds = _pints(f["pages"]), _pints(f["depths"])
    if not ps or not ds or len(ps) != len(ds):
        return _inv(wf)
    mono = ps == sorted(ps) and all(p >= 1 for p in ps)
    step_ok = all(ds[i] - ds[i - 1] <= 1 for i in range(1, len(ds)))
    return {"task_id": wf, "status": "valid", "toc_ok": mono and step_ok, "entries": len(ps)}

def _r_pmid(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pm, au, mh = f["pmid"], _plist(f["authors"]), _plist(f["mesh_terms"])
    if not _ok_text(pm) or not _is_digits(pm.strip()) or not au or not mh:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "pmid": pm.strip(), "author_n": len(au), "mesh_n": len(mh)}

def _r_rss(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gu, dr, bl = f["guid"], f["dur_str"], f["bytes_len"]
    if not _ok_text(gu) or not _ok_text(dr) or type(bl) is not int or bl <= 0:
        return _inv(wf)
    parts = dr.strip().split(":")
    if not all(_is_digits(p) for p in parts):
        return _inv(wf)
    secs = sum(int(p) * (60 ** idx) for idx, p in enumerate(reversed(parts)))
    return {"task_id": wf, "status": "valid", "guid": gu.strip(), "dur_sec": secs, "bytes_len": bl}

def _r_13f(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cu, sh, vk = f["cusip"], f["shares"], f["val_k"]
    if not _ok_text(cu) or type(sh) is not int or type(vk) is not int or sh < 0 or vk < 0:
        return _inv(wf)
    cs = cu.strip()
    return {"task_id": wf, "status": "valid", "cusip_len_ok": len(cs) == 9 and cs.isalnum(), "val_k": vk}

def _r_xbrl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, l, e = f["assets"], f["liab"], f["equity"]
    if any(type(x) is not int for x in (a, l, e)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "diff": a - (l + e), "balanced": a == l + e}

def _r_step(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, un, rn, dn = f["schema"], f["unit"], f["refs_n"], f["dangling"]
    if not _ok_text(sc) or not _ok_text(un) or type(rn) is not int or type(dn) is not int or rn < 0 or dn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "schema": sc.strip(), "unit": un.strip(), "clean": dn == 0}

def _r_mesh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vs, ts, oe = f["verts"], f["tris"], f["open_edges"]
    if any(type(x) is not int or x < 0 for x in (vs, ts, oe)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "tris": ts, "watertight": oe == 0}

def _r_jrnl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    un, pr, ms = f["unit"], f["prio"], f["msg"]
    if not _ok_text(un) or type(pr) is not int or not (0 <= pr <= 7) or not _ok_text(ms):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "unit": un.strip(), "prio": pr, "alert": pr <= 3}

def _r_tbl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, rn = _plist(f["headers"]), f["rows_n"]
    if not hs or type(rn) is not int or rn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "cols_n": len(hs), "rows_n": rn}

def _r_metar(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, tc, hp = f["station"], f["temp_c"], f["hpa"]
    if not _ok_text(st) or type(tc) is not int or type(hp) is not int or not (-90 <= tc <= 65) or not (850 <= hp <= 1100):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "station": st.strip().upper(), "temp_c": tc, "hpa": hp}

def _r_dschema(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = _plist(f["cols_a"]), _plist(f["cols_b"])
    if not a or not b:
        return _inv(wf)
    union = sorted(set(a) | set(b))
    return {"task_id": wf, "status": "valid", "unified_n": len(union), "shared_n": len(set(a) & set(b))}

def _r_exif(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, ct = _plist(f["dates"]), f["city"]
    if not ds or not _ok_text(ct):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "album_city": ct.strip(), "span_days": len(set(ds))}

def _r_hist(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us, vs = _plist(f["urls"]), f["visits"]
    if not us or type(vs) is not int or vs < 0:
        return _inv(wf)
    doms = {u.split("/")[0].lower() for u in us}
    return {"task_id": wf, "status": "valid", "domains_n": len(doms), "visits": vs}

def _r_opf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ib, aus = f["isbn13"], f["author_sort"]
    if not _ok_text(ib) or not _ok_text(aus):
        return _inv(wf)
    digs = ib.replace("-", "").strip()
    iok = len(digs) == 13 and _is_digits(digs)
    return {"task_id": wf, "status": "valid", "isbn_fmt_ok": iok, "sort_ok": "," in aus}

def _r_cron(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ms, hn = _pints(f["mins"]), f["hosts_n"]
    if not ms or type(hn) is not int or hn <= 0 or any(not (0 <= m <= 59) for m in ms):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "herd_risk": (0 in ms) and hn >= 2, "jobs_n": len(ms)}

def _r_shard(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tr, sn = f["total_rows"], f["shards_n"]
    if type(tr) is not int or type(sn) is not int or tr < 0 or sn <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "per_shard": tr // sn, "remainder": tr % sn}

def _r_crois(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    so, hr = f["sha_ok"], f["has_recordset"]
    if type(so) is not bool or type(hr) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "croissant_ok": so and hr}

def _r_layer(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lk, wn = f["layer_kb"], f["whiteout_n"]
    if type(lk) is not int or type(wn) is not int or lk < 0 or wn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "layer_kb": lk, "bloat_flag": wn > 0}

HANDLERS = {
    "std-patent-biblio-claims-extract": _r_pat,
    "std-payroll-register-gross-net": _r_pay,
    "std-pdf-bookmark-outline-extract": _r_pdf,
    "std-pubmed-medline-nbib-extract": _r_pmid,
    "std-rss-podcast-itunes-extract": _r_rss,
    "std-sec-13f-holdings-xml-extract": _r_13f,
    "std-sec-edgar-xbrl-table-extract": _r_xbrl,
    "std-step-ifc-entity-count-extract": _r_step,
    "std-stl-obj-mesh-header-extract": _r_mesh,
    "std-systemd-journal-export-parse": _r_jrnl,
    "table-convert": _r_tbl,
    "weather-station-csv": _r_metar,
    "dataset-schema-audit": _r_dschema,
    "exif-album-cluster": _r_exif,
    "std-browser-history-domain-rollup": _r_hist,
    "std-calibre-metadata-opf-lint": _r_opf,
    "std-cron-crontab-inventory-audit": _r_cron,
    "std-csv-shard-split-recombine": _r_shard,
    "std-dataset-card-croissant-lint": _r_crois,
    "std-docker-layer-tar-bloat-audit": _r_layer,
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
