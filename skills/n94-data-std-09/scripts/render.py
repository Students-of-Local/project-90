#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-09 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "std-arp-ndp-mac-oui-lookup": ('first_hex', 'oui'),
    "std-arrow-ipc-schema-map": ('dtype', 'has_tz'),
    "std-asn1-der-tlv-inspect": ('tag_hex', 'len_bytes'),
    "std-asyncapi-channel-validate": ('ver', 'ref_ok'),
    "std-avro-schema-canonical-fp": ('rec_name', 'field_cnt'),
    "std-avro-schema-compat-check": ('mode', 'has_default'),
    "std-cargo-semver-caret-eval": ('req_major', 'cand_major', 'op'),
    "std-cbor-rfc8949-diag": ('major', 'byte_len'),
    "std-cef-leef-siem-parse": ('fmt', 'sev'),
    "std-cfi-iso10962-decode": ('cfi_code',),
    "std-cidr-aggregate-merge": ('prefix_a', 'prefix_b', 'plen'),
    "std-cloudevents-v1-validate": ('specver', 'has_id', 'has_src'),
    "std-cyclonedx-bom-v15-lint": ('bom_fmt', 'has_uuid', 'comp_cnt'),
    "std-data-uri-rfc2397-parse": ('mime', 'is_b64'),
    "std-dns-caa-rfc8659-parse": ('flags', 'tag', 'ca_val'),
    "std-dns-dane-tlsa-rfc6698": ('usage', 'selector', 'matching'),
    "std-dns-dkim-txt-parse": ('ktype', 'bits'),
    "std-dns-dmarc-txt-parse": ('policy', 'pct'),
    "std-dns-mx-srv-priority-sort": ('pri_a', 'pri_b', 'host_a', 'host_b'),
    "std-dns-zonefile-rfc1035-parse": ('origin', 'ttl', 'rr_type'),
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



def _r_mac(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hx, ou = f["first_hex"], f["oui"]
    if not _ok_text(hx) or len(hx) != 2 or any(c not in "0123456789abcdefABCDEF" for c in hx) or not _ok_text(ou): return _inv(wf)
    b = int(hx, 16)
    return {"task_id": wf, "status": "valid", "oui": ou.strip().upper(), "multicast": bool(b & 1), "local_admin": bool(b & 2)}

def _r_arr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dt, tz = f["dtype"], f["has_tz"]
    if dt not in ("int64", "utf8", "timestamp", "decimal128") or type(tz) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dtype": dt, "tz_aware": tz if dt == "timestamp" else False}

def _r_asn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, lb = f["tag_hex"], f["len_bytes"]
    if not _ok_text(tg) or len(tg) != 2 or any(c not in "0123456789abcdefABCDEF" for c in tg) or type(lb) is not int or lb < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "constructed": bool(int(tg, 16) & 32), "len_bytes": lb}

def _r_async(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vr, ro = f["ver"], f["ref_ok"]
    if not _ok_text(vr) or type(ro) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "v3_ok": vr.startswith("3.") and ro}

def _r_afp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rn, fc = f["rec_name"], f["field_cnt"]
    if not _ok_text(rn) or type(fc) is not int or fc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "record": rn.strip(), "field_cnt": fc}

def _r_acmp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    md, hd = f["mode"], f["has_default"]
    if md not in ("BACKWARD", "FORWARD") or type(hd) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mode": md, "compat_ok": hd}

def _r_cs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rm, cm, op = f["req_major"], f["cand_major"], f["op"]
    if type(rm) is not int or type(cm) is not int or rm < 0 or cm < 0 or op not in ("caret", "tilde", "exact"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "major_match": rm == cm, "op": op}

def _r_cbor(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mj, bl = f["major"], f["byte_len"]
    if type(mj) is not int or type(bl) is not int or not (0 <= mj <= 7) or bl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "major": mj, "cde_short": bl <= 23}

def _r_cef(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fm, sv = f["fmt"], f["sev"]
    if fm not in ("CEF", "LEEF") or type(sv) is not int or not (0 <= sv <= 10): return _inv(wf)
    return {"task_id": wf, "status": "valid", "fmt": fm, "high_sev": sv >= 7}

def _r_cfi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cc = f["cfi_code"]
    if not _ok_text(cc) or len(cc.strip()) != 6 or not cc.strip().isalpha(): return _inv(wf)
    cu = cc.strip().upper()
    return {"task_id": wf, "status": "valid", "category": cu[0], "group": cu[1], "cfi": cu}

def _r_cidr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pa, pb, pl = f["prefix_a"], f["prefix_b"], f["plen"]
    if not _ok_text(pa) or not _ok_text(pb) or type(pl) is not int or not (1 <= pl <= 32): return _inv(wf)
    return {"task_id": wf, "status": "valid", "merged_plen": pl - 1, "same_base": pa.strip() == pb.strip()}

def _r_ce(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sv, hi, hs = f["specver"], f["has_id"], f["has_src"]
    if not _ok_text(sv) or type(hi) is not bool or type(hs) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ce_valid": sv.strip() == "1.0" and hi and hs}

def _r_cdx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bf, hu, cc = f["bom_fmt"], f["has_uuid"], f["comp_cnt"]
    if not _ok_text(bf) or type(hu) is not bool or type(cc) is not int or cc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cdx_ok": bf.strip() == "CycloneDX" and hu, "comp_cnt": cc}

def _r_duri(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mm, b6 = f["mime"], f["is_b64"]
    if not _ok_text(mm) or "/" not in mm or type(b6) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mime": mm.strip().lower(), "is_b64": b6}

def _r_caa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fl, tg, cv = f["flags"], f["tag"], f["ca_val"]
    if type(fl) is not int or not (0 <= fl <= 255) or tg not in ("issue", "issuewild", "iodef") or not _ok_text(cv): return _inv(wf)
    return {"task_id": wf, "status": "valid", "critical": bool(fl & 128), "tag": tg, "ca": cv.strip().lower()}

def _r_tlsa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us, sl, mt = f["usage"], f["selector"], f["matching"]
    if type(us) is not int or type(sl) is not int or type(mt) is not int: return _inv(wf)
    if not (0 <= us <= 3 and 0 <= sl <= 1 and 0 <= mt <= 2): return _inv(wf)
    return {"task_id": wf, "status": "valid", "dane_ta": us in (2, 3), "matching": mt}

def _r_dkim(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kt, bt = f["ktype"], f["bits"]
    if kt not in ("rsa", "ed25519") or type(bt) is not int or bt <= 0: return _inv(wf)
    strong = (kt == "ed25519") or (kt == "rsa" and bt >= 2048)
    return {"task_id": wf, "status": "valid", "ktype": kt, "strong_key": strong}

def _r_dmarc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pl, pc = f["policy"], f["pct"]
    if pl not in ("none", "quarantine", "reject") or type(pc) is not int or not (0 <= pc <= 100): return _inv(wf)
    return {"task_id": wf, "status": "valid", "enforced": pl != "none" and pc > 0, "policy": pl}

def _r_mx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pa, pb, ha, hb = f["pri_a"], f["pri_b"], f["host_a"], f["host_b"]
    if type(pa) is not int or type(pb) is not int or pa < 0 or pb < 0 or not _ok_text(ha) or not _ok_text(hb): return _inv(wf)
    win = ha.strip().lower() if pa <= pb else hb.strip().lower()
    return {"task_id": wf, "status": "valid", "primary": win, "best_pri": min(pa, pb)}

def _r_zone(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    og, tl, rt = f["origin"], f["ttl"], f["rr_type"]
    if not _ok_text(og) or type(tl) is not int or tl <= 0 or rt not in ("SOA", "MX", "TXT", "CAA", "A"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "origin": og.strip().lower(), "ttl": tl, "rr_type": rt}

HANDLERS = {
    "std-arp-ndp-mac-oui-lookup": _r_mac, "std-arrow-ipc-schema-map": _r_arr, "std-asn1-der-tlv-inspect": _r_asn,
    "std-asyncapi-channel-validate": _r_async, "std-avro-schema-canonical-fp": _r_afp, "std-avro-schema-compat-check": _r_acmp,
    "std-cargo-semver-caret-eval": _r_cs, "std-cbor-rfc8949-diag": _r_cbor, "std-cef-leef-siem-parse": _r_cef,
    "std-cfi-iso10962-decode": _r_cfi, "std-cidr-aggregate-merge": _r_cidr, "std-cloudevents-v1-validate": _r_ce,
    "std-cyclonedx-bom-v15-lint": _r_cdx, "std-data-uri-rfc2397-parse": _r_duri, "std-dns-caa-rfc8659-parse": _r_caa,
    "std-dns-dane-tlsa-rfc6698": _r_tlsa, "std-dns-dkim-txt-parse": _r_dkim, "std-dns-dmarc-txt-parse": _r_dmarc,
    "std-dns-mx-srv-priority-sort": _r_mx, "std-dns-zonefile-rfc1035-parse": _r_zone,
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
