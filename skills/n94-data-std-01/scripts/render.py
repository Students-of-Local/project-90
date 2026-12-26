#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-01 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "bank-statement-csv": ('opening_cents', 'delta_cents', 'closing_cents'),
    "csv-normalize": ('cols', 'date_fmt'),
    "dedupe-records": ('keys', 'merge_rule'),
    "event-badge-extract": ('full_name', 'tier', 'diet'),
    "std-bai2-bank-cash-extract": ('rec_codes', 'ctrl_sum', 'tx_sum'),
    "std-bill-of-materials-csv-extract": ('mpn', 'qty', 'refs'),
    "std-cve-nvd-advisory-extract": ('cve_id', 'cvss_x10', 'fixed_ver'),
    "std-exif-xmp-iptc-photo-extract": ('lat_milli', 'hemi', 'offset_min'),
    "std-ffprobe-media-stream-extract": ('fps_num', 'fps_den', 'width'),
    "std-git-blame-commit-stats-extract": ('added', 'deleted', 'bin_cnt'),
    "std-ical-ics-attendee-rsvp-extract": ('uid', 'rsvps'),
    "std-id3v2-flac-vorbis-tag-extract": ('isrc', 'track_no', 'gain_db10'),
    "std-jats-xml-article-extract": ('pmid', 'orcid_ok', 'ref_cnt'),
    "std-k8s-audit-event-extract": ('verb', 'resource', 'http_code'),
    "std-kicad-bom-cpl-extract": ('footprint', 'refs', 'side'),
    "std-markdown-frontmatter-table-extract": ('fm_fmt', 'cols', 'row_cnt'),
    "std-municipal-parcel-deed-extract": ('apn', 'price_usd', 'acres_x100'),
    "std-nginx-server-block-extract": ('server_name', 'listen_port', 'tls_on'),
    "std-nmea0183-ais-sentence-extract": ('talker', 'xor_ok', 'fix_q'),
    "std-package-lock-purl-extract": ('eco', 'pkg', 'ver'),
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



def _r_bank(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, dl, cl = f["opening_cents"], f["delta_cents"], f["closing_cents"]
    if type(op) is not int or type(dl) is not int or type(cl) is not int: return _inv(wf)
    exp = op + dl
    return {"task_id": wf, "status": "valid", "expected_closing": exp, "balanced": exp == cl}

def _r_csvnorm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, df = _plist(f["cols"]), f["date_fmt"]
    if not cs or df not in ("iso", "us", "eu"): return _inv(wf)
    norm = [c.strip().lower().replace(" ", "_") for c in cs]
    return {"task_id": wf, "status": "valid", "canon_cols": ",".join(norm), "date_schema": df}

def _r_dedupe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ks, mr = _plist(f["keys"]), f["merge_rule"]
    if not ks or mr not in ("first", "latest", "longest"): return _inv(wf)
    uniq = sorted(set(k.lower() for k in ks))
    return {"task_id": wf, "status": "valid", "match_keys": ",".join(uniq), "strategy": mr}

def _r_badge(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nm, tr, dt = f["full_name"], f["tier"], f["diet"]
    if not _ok_text(nm) or tr not in ("vip", "speaker", "general") or dt not in ("none", "vegan", "gf", "halal"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "badge_name": nm.strip().title(), "tier": tr, "diet": dt}

def _r_bai2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, cs, ts = _plist(f["rec_codes"]), f["ctrl_sum"], f["tx_sum"]
    if not rc or type(cs) is not int or type(ts) is not int or cs < 0 or ts < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "has_trailer": "99" in rc, "ctrl_match": cs == ts}

def _r_bom(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mpn, q, rf = f["mpn"], f["qty"], _plist(f["refs"])
    if not _ok_text(mpn) or type(q) is not int or q <= 0 or not rf: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mpn": mpn.strip().upper(), "ref_count": len(rf), "qty_ok": len(rf) == q}

def _r_cve(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cid, sc, fv = f["cve_id"], f["cvss_x10"], f["fixed_ver"]
    if not _ok_text(cid) or not cid.upper().startswith(("CVE-", "GHSA-")) or type(sc) is not int or not (0 <= sc <= 100) or not _ok_text(fv): return _inv(wf)
    sev = "critical" if sc >= 90 else ("high" if sc >= 70 else ("medium" if sc >= 40 else "low"))
    return {"task_id": wf, "status": "valid", "advisory": cid.upper(), "severity": sev, "fixed_ver": fv.strip()}

def _r_exif(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lat, hm, off = f["lat_milli"], f["hemi"], f["offset_min"]
    if type(lat) is not int or lat < 0 or lat > 90000 or hm not in ("N", "S") or type(off) is not int or abs(off) > 840: return _inv(wf)
    signed = lat if hm == "N" else -lat
    return {"task_id": wf, "status": "valid", "signed_lat_milli": signed, "utc_offset_min": off}

def _r_ffprobe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn, fd, w = f["fps_num"], f["fps_den"], f["width"]
    if type(fn) is not int or type(fd) is not int or type(w) is not int or fn <= 0 or fd <= 0 or w <= 0: return _inv(wf)
    fps10 = (fn * 10) // fd
    uhd = w >= 3840
    return {"task_id": wf, "status": "valid", "fps_x10": fps10, "is_uhd": uhd}

def _r_git(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ad, dl, bc = f["added"], f["deleted"], f["bin_cnt"]
    if type(ad) is not int or type(dl) is not int or type(bc) is not int or ad < 0 or dl < 0 or bc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "net_loc": ad - dl, "has_binary": bc > 0}

def _r_ical(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uid, rs = f["uid"], _plist(f["rsvps"])
    if not _ok_text(uid) or not rs: return _inv(wf)
    up = [x.upper() for x in rs]
    if any(x not in ("ACCEPTED", "DECLINED", "TENTATIVE") for x in up): return _inv(wf)
    return {"task_id": wf, "status": "valid", "uid": uid.strip(), "accepted_cnt": up.count("ACCEPTED"), "declined_cnt": up.count("DECLINED")}

def _r_id3(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ir, tn, gn = f["isrc"], f["track_no"], f["gain_db10"]
    if not _ok_text(ir) or len(ir.replace("-", "")) != 12 or type(tn) is not int or tn <= 0 or type(gn) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "isrc_norm": ir.replace("-", "").upper(), "track_no": tn, "attenuate": gn < 0}

def _r_jats(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pm, oo, rc = f["pmid"], f["orcid_ok"], f["ref_cnt"]
    if not _ok_text(pm) or not _is_digits(pm) or type(oo) is not bool or type(rc) is not int or rc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pmid": pm, "orcid_verified": oo, "ref_count": rc}

def _r_k8s(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vb, rs, hc = f["verb"], f["resource"], f["http_code"]
    if not _ok_text(vb) or not _ok_text(rs) or type(hc) is not int or not (100 <= hc <= 599): return _inv(wf)
    auth_fail = hc in (401, 403)
    secret_hit = rs.strip().lower() == "secrets"
    return {"task_id": wf, "status": "valid", "auth_denied": auth_fail, "flag_secret_read": secret_hit and not auth_fail}

def _r_kicad(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fp, rf, sd = f["footprint"], _plist(f["refs"]), f["side"]
    if not _ok_text(fp) or not rf or sd not in ("top", "bottom"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "footprint": fp.strip(), "grouped_qty": len(rf), "layer": sd}

def _r_md(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ff, cs, rc = f["fm_fmt"], _plist(f["cols"]), f["row_cnt"]
    if ff not in ("yaml", "toml", "none") or not cs or type(rc) is not int or rc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "frontmatter": ff, "col_count": len(cs), "row_count": rc}

def _r_parcel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    apn, pr, ac = f["apn"], f["price_usd"], f["acres_x100"]
    if not _ok_text(apn) or type(pr) is not int or pr <= 0 or type(ac) is not int or ac <= 0: return _inv(wf)
    ppa = (pr * 100) // ac
    return {"task_id": wf, "status": "valid", "apn": apn.strip().upper(), "usd_per_acre": ppa}

def _r_nginx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, lp, tl = f["server_name"], f["listen_port"], f["tls_on"]
    if not _ok_text(sn) or type(lp) is not int or not (1 <= lp <= 65535) or type(tl) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "vhost": sn.strip().lower(), "scheme": "https" if tl else "http", "port": lp}

def _r_nmea(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tk, xk, fq = f["talker"], f["xor_ok"], f["fix_q"]
    if tk not in ("GPGGA", "GPRMC", "GNGGA") or type(xk) is not bool or type(fq) is not int or not (0 <= fq <= 5): return _inv(wf)
    return {"task_id": wf, "status": "valid", "sentence": tk, "usable_fix": xk and fq >= 1}

def _r_purl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ec, pk, vr = f["eco"], f["pkg"], f["ver"]
    if ec not in ("npm", "cargo", "pypi") or not _ok_text(pk) or not _ok_text(vr): return _inv(wf)
    return {"task_id": wf, "status": "valid", "purl": f"pkg:{ec}/{pk.strip().lower()}@{vr.strip()}"}

HANDLERS = {
    "bank-statement-csv": _r_bank, "csv-normalize": _r_csvnorm, "dedupe-records": _r_dedupe, "event-badge-extract": _r_badge,
    "std-bai2-bank-cash-extract": _r_bai2, "std-bill-of-materials-csv-extract": _r_bom, "std-cve-nvd-advisory-extract": _r_cve,
    "std-exif-xmp-iptc-photo-extract": _r_exif, "std-ffprobe-media-stream-extract": _r_ffprobe, "std-git-blame-commit-stats-extract": _r_git,
    "std-ical-ics-attendee-rsvp-extract": _r_ical, "std-id3v2-flac-vorbis-tag-extract": _r_id3, "std-jats-xml-article-extract": _r_jats,
    "std-k8s-audit-event-extract": _r_k8s, "std-kicad-bom-cpl-extract": _r_kicad, "std-markdown-frontmatter-table-extract": _r_md,
    "std-municipal-parcel-deed-extract": _r_parcel, "std-nginx-server-block-extract": _r_nginx, "std-nmea0183-ais-sentence-extract": _r_nmea,
    "std-package-lock-purl-extract": _r_purl,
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
