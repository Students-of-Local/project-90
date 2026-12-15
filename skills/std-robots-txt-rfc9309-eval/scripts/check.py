#!/usr/bin/env python3
"""Independent two-layer checker for the 12-standard web/packaging/observability/financial/healthcare/IDNA suite.

Layer 1 (runtime) reads ONLY case["input"] and the rendered JSON output, independently
recomputes the full domain audit, and emits static rule-only FIX lines on stdout.
Layer 2 (grade) runs Layer 1 and verifies canonical RFC 8259 JSON equality with case["expected"].
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

_B64_STD = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_RFC3339_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})[Tt](\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,9}))?([Zz]|[+-]\d{2}:\d{2})$",
    re.ASCII,
)
_HOST_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_PATH_CHAR = r"(?:[A-Za-z0-9\-._~!$&'()*+,;=:@/]|%[0-9A-Fa-f]{2})"
_QF_CHAR = r"(?:[A-Za-z0-9\-._~!$&'()*+,;=:@/?]|%[0-9A-Fa-f]{2})"
_HTTPS_URI_RE = re.compile(
    r"(?i)^https://"
    + rf"(?P<host>{_HOST_LABEL}(?:\.{_HOST_LABEL})+|localhost)"
    + r"(?::(?P<port>\d{1,5}))?"
    + rf"(?:/{_PATH_CHAR}*)?"
    + rf"(?:\?{_QF_CHAR}*)?"
    + rf"(?:#{_QF_CHAR}*)?$"
)
_MAILTO_RE = re.compile(r"(?i)^mailto:[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
_TEL_RE = re.compile(r"(?i)^tel:\+?[0-9][0-9\-.()]*$")
_ENC_ALT_RE = re.compile(r"(?i)^(?:openpgp4fpr:[0-9a-f]{40}|dns:[A-Za-z0-9._-]+)$")
_METRIC_NAME_RE = re.compile(r"^[a-zA-Z_:][a-zA-Z0-9_:]*$")
_LABEL_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
_PEP440_RE = re.compile(
    r"(?i)^v?(?:(\d+)!)?(\d+(?:\.\d+)*)"
    r"(?:[-_.]?(a|alpha|b|beta|c|rc|pre|preview)[-_.]?(\d*))?"
    r"(?:(?:-(\d+))|(?:[-_.]?(post|rev|r)[-_.]?(\d*)))?"
    r"(?:[-_.]?(dev)[-_.]?(\d*))?"
    r"(?:\+([a-z0-9]+(?:[-_.][a-z0-9]+)*))?$",
    re.ASCII,
)
_PURL_TYPE_RE = re.compile(r"^[a-z][a-z0-9.+-]*$", re.ASCII)
_PURL_QUAL_KEY_RE = re.compile(r"^[a-z_][a-z0-9._-]*$", re.ASCII)
_SEDOL_RE = re.compile(r"^[0-9BCDFGHJKLMNPQRSTVWXYZ]{6}[0-9]$", re.ASCII)
_SCTID_RE = re.compile(r"^[1-9]\d{5,17}$", re.ASCII)
_SEPA_RE = re.compile(r"^([A-Z]{2})(\d{2})([A-Z0-9]{3})([A-Za-z0-9+\-?:().,'/]{1,28})$", re.ASCII)
_SEPA_COUNTRIES = frozenset("AD AT BE BG CH CY CZ DE DK EE ES FI FR GB GR HR HU IE IS IT LI LT LU LV MC MT NL NO PL PT RO SE SI SK SM VA".split())
_UNRESERVED_HEX = {f"{ord(c):02X}": c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"}
_UEI_RE = re.compile(r"^[1-9A-HJ-NP-Z][0-9A-HJ-NP-Z]{11}$", re.ASCII)
_CAGE_RE = re.compile(r"^[0-9A-HJ-NP-Z]{5}$", re.ASCII)

_VD = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VP = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)
_VINV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)


def _strict_loads(raw: str) -> Any:
    def _deny(tok: str) -> Any:
        raise ValueError(tok)

    return json.loads(raw, parse_constant=_deny)


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _b64(data: bytes) -> str:
    out: list[str] = []
    for i in range(0, len(data), 3):
        c = data[i : i + 3]
        n = (c[0] << 16) | ((c[1] if len(c) > 1 else 0) << 8) | (c[2] if len(c) > 2 else 0)
        out.append(_B64_STD[(n >> 18) & 63])
        out.append(_B64_STD[(n >> 12) & 63])
        out.append(_B64_STD[(n >> 6) & 63] if len(c) > 1 else "=")
        out.append(_B64_STD[n & 63] if len(c) > 2 else "=")
    return "".join(out)


def _pct_dec(raw: str) -> str | None:
    buf = bytearray()
    i, n = 0, len(raw)
    while i < n:
        if raw[i] == "%":
            if i + 2 >= n or not re.fullmatch(r"[0-9A-Fa-f]{2}", raw[i + 1 : i + 3]):
                return None
            buf.append(int(raw[i + 1 : i + 3], 16))
            i += 3
        else:
            buf.extend(raw[i].encode("utf-8"))
            i += 1
    try:
        return buf.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _pct_enc(raw: str, safe: str) -> str:
    return "".join(bytes([b]).decode("ascii") if b < 128 and bytes([b]).decode("ascii") in safe else f"%{b:02X}" for b in raw.encode("utf-8"))


def _https_ok(val: str) -> bool:
    if not val or any(ch.isspace() for ch in val):
        return False
    m = _HTTPS_URI_RE.fullmatch(val)
    if not m or len(m.group("host")) > 253:
        return False
    pt = m.group("port")
    if pt is not None and ((len(pt) > 1 and pt.startswith("0")) or not (1 <= int(pt) <= 65535)):
        return False
    return True


def _dt3339(raw: str) -> int | None:
    m = _RFC3339_RE.fullmatch(raw.strip())
    if not m:
        return None
    y, mo, d, hh, mm, ss = (int(m.group(i)) for i in range(1, 7))
    frac = m.group(7)
    ns = int(frac.ljust(9, "0")) if frac else 0
    tzs = m.group(8)
    if tzs in ("Z", "z"):
        tz = datetime.timezone.utc
    else:
        sg = 1 if tzs[0] == "+" else -1
        tzh, tzm = int(tzs[1:3]), int(tzs[4:6])
        if tzh > 23 or tzm > 59:
            return None
        tz = datetime.timezone(datetime.timedelta(hours=sg * tzh, minutes=sg * tzm))
    try:
        udt = datetime.datetime(y, mo, d, hh, mm, ss, tzinfo=tz).astimezone(datetime.timezone.utc)
        total_s = udt.toordinal() * 86400 + udt.hour * 3600 + udt.minute * 60 + udt.second
        return total_s * 1_000_000_000 + ns
    except (ValueError, OverflowError):
        return None


def _detect(raw_input: str) -> str | None:
    first = next((ln.strip() for ln in raw_input.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip()), "")
    if first == "ROBOTS_EVAL":
        return "std-robots-txt-rfc9309-eval"
    if first.startswith("SECURITY_TXT_AS_OF:"):
        return "std-security-txt-rfc9116-lint"
    if first == "SIP_URIS":
        return "std-sip-uri-rfc3261-parse"
    if first == "PURL_LIST":
        return "std-purl-package-url-parse"
    if first == "PEP440_AUDIT":
        return "std-pep440-version-sort"
    if first == "OPENMETRICS" or first.startswith("OPENMETRICS "):
        return "std-prometheus-openmetrics-lint"
    if first == "SEDOL_CODES":
        return "std-sedol-check-digit"
    if first == "SSCC18_CODES":
        return "std-sscc18-gs1-check-digit"
    if first == "SCTID_CODES":
        return "std-snomed-ct-verhoeff-check"
    if first == "SEPA_CREDITOR_IDS":
        return "std-sepa-creditor-id-check"
    if first == "FEDERAL_ENTITY_IDS":
        return "std-sam-uei-duns-cage-parse"
    if first == "PUNYCODE_OPS":
        return "std-punycode-rfc3492-codec"
    return None


def _recompute_robots(doc: str) -> dict[str, Any]:
    lines = doc.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not lines or lines[0].strip() != "ROBOTS_EVAL":
        return {"task_id": "std-robots-txt-rfc9309-eval", "status": "needs_more_data", "agent": None, "matched_group": None, "evaluations": [], "errors": ["MISSING_ROBOTS_HEADER"]}
    agent, paths, rlines, in_r, errors = None, [], [], False, []
    for ln in lines[1:]:
        s = ln.strip()
        if not in_r:
            if not s:
                continue
            if s == "# ROBOTS":
                in_r = True
            elif s.startswith("AGENT:"):
                if agent is not None:
                    errors.append("DUPLICATE_AGENT")
                agent = s[6:].strip()
            elif s.startswith("PATH:"):
                paths.append(s[5:].strip())
            else:
                errors.append("UNKNOWN_DIRECTIVE")
        else:
            rlines.append(ln)
    if not agent or not paths or not any(r.split("#", 1)[0].strip() for r in rlines):
        return {"task_id": "std-robots-txt-rfc9309-eval", "status": "needs_more_data", "agent": agent, "matched_group": None, "evaluations": [], "errors": ["MISSING_ROBOTS_INPUT"]}
    groups: list[tuple[list[str], list[tuple[str, str]]]] = []
    ca: list[str] = []
    cr: list[tuple[str, str]] = []
    sr = False
    for rl in rlines:
        cl = rl.split("#", 1)[0].strip()
        if not cl:
            continue
        if ":" not in cl:
            errors.append("MALFORMED_ROBOTS_LINE")
            continue
        k, v = cl.split(":", 1)
        kl, val = k.strip().lower(), v.strip()
        if kl == "user-agent":
            if sr and ca:
                groups.append((ca, cr))
                ca, cr, sr = [], [], False
            if not val:
                errors.append("EMPTY_USER_AGENT")
            else:
                ca.append(val.lower())
        elif kl in ("allow", "disallow"):
            if not ca:
                errors.append("RULE_BEFORE_USER_AGENT")
                continue
            sr = True
            cr.append((kl, val))
    if ca:
        groups.append((ca, cr))
    al = agent.lower()
    spec_r, wild_r = [], []
    has_spec, has_wild = False, False
    for ags, rls in groups:
        if al in ags:
            has_spec = True
            spec_r.extend(rls)
        if "*" in ags:
            has_wild = True
            wild_r.extend(rls)
    if has_spec:
        active, mg = spec_r, al
    elif has_wild:
        active, mg = wild_r, "*"
    else:
        active, mg = [], None
    def _rnorm(txt: str) -> str:
        out_r: list[str] = []
        i, n = 0, len(txt)
        while i < n:
            ch = txt[i]
            if ch == "%" and i + 2 < n and re.fullmatch(r"[0-9A-Fa-f]{2}", txt[i + 1 : i + 3], re.ASCII):
                hx = txt[i + 1 : i + 3].upper()
                out_r.append(_UNRESERVED_HEX[hx] if hx in _UNRESERVED_HEX else "%" + hx)
                i += 3
            elif ord(ch) > 127:
                for b in ch.encode("utf-8"):
                    out_r.append(f"%{b:02X}")
                i += 1
            else:
                out_r.append(ch)
                i += 1
        return "".join(out_r)

    def _glob_match(pat_s: str, text_s: str, anchored: bool) -> bool:
        p = re.sub(r"\*+", "*", pat_s)
        if not anchored:
            p = p if p.endswith("*") else p + "*"
        pi = si = 0
        star_p = -1
        star_s = 0
        plen, slen = len(p), len(text_s)
        while si < slen:
            if pi < plen and p[pi] == "*":
                star_p = pi
                star_s = si
                pi += 1
            elif pi < plen and p[pi] == text_s[si]:
                pi += 1
                si += 1
            elif star_p != -1:
                pi = star_p + 1
                star_s += 1
                si = star_s
            else:
                return False
        while pi < plen and p[pi] == "*":
            pi += 1
        return pi == plen

    path_results = []
    for p in paths:
        if not p.startswith("/"):
            errors.append("INVALID_TEST_PATH")
            path_results.append({"path": p, "allowed": False, "matched_rule": None, "error": "INVALID_TEST_PATH"})
            continue
        np = _rnorm(p)
        bl, bk, br = -1, "allow", None
        for kind, pat in active:
            if not pat:
                continue
            npat = _rnorm(pat)
            anc = npat.endswith("$")
            core = npat[:-1] if anc else npat
            if _glob_match(core, np, anc):
                pl = len(npat)
                if pl > bl or (pl == bl and kind == "allow" and bk == "disallow"):
                    bl, bk, br = pl, kind, f"{kind.capitalize()}: {pat}"
        path_results.append({"path": p, "allowed": bk == "allow", "matched_rule": br, "error": None})
    errs = sorted(set(errors))
    return {"task_id": "std-robots-txt-rfc9309-eval", "status": "invalid" if errs else "valid", "agent": agent, "matched_group": mg if any(path.startswith("/") for path in paths) else None, "evaluations": path_results, "errors": errs}


def _recompute_security_txt(doc: str) -> dict[str, Any]:
    lines = doc.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not lines or not lines[0].strip().startswith("SECURITY_TXT_AS_OF:"):
        return {"task_id": "std-security-txt-rfc9116-lint", "status": "needs_more_data", "pgp_signed": False, "contacts": [], "expires": None, "expires_valid": False, "fields": {}, "errors": ["MISSING_AS_OF_HEADER"]}
    as_of = _dt3339(lines[0].strip().split(":", 1)[1].strip())
    bl = lines[1:]
    if not any(ln.strip() for ln in bl):
        return {"task_id": "std-security-txt-rfc9116-lint", "status": "needs_more_data", "pgp_signed": False, "contacts": [], "expires": None, "expires_valid": False, "fields": {}, "errors": ["EMPTY_SECURITY_TXT"]}
    errors: list[str] = []
    if as_of is None:
        errors.append("INVALID_AS_OF_TIMESTAMP")
    pgp = False
    fn = next((i for i, l in enumerate(bl) if l.strip()), 0)
    if bl[fn].strip() == "-----BEGIN PGP SIGNED MESSAGE-----":
        pgp = True
        idx = fn + 1
        while idx < len(bl) and bl[idx].strip() != "":
            idx += 1
        ms = idx + 1
        ss = se = None
        for j in range(ms, len(bl)):
            if bl[j].strip() == "-----BEGIN PGP SIGNATURE-----" and ss is None:
                ss = j
            elif bl[j].strip() == "-----END PGP SIGNATURE-----" and ss is not None:
                se = j
                break
        if ss is None or se is None or any(ln.strip() for ln in bl[se + 1 :]):
            errors.append("MALFORMED_PGP_WRAPPER")
            plines: list[str] = []
        else:
            plines = [ln[2:] if ln.startswith("- ") else ln for ln in bl[ms:ss]]
    else:
        plines = bl
    allowed = {"Contact", "Expires", "Encryption", "Acknowledgments", "Preferred-Languages", "Canonical", "Policy", "Hiring", "CSAF"}
    fields: dict[str, list[str]] = {}
    for ln in plines:
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        if ":" not in s:
            errors.append("MALFORMED_FIELD_LINE")
            continue
        k, v = s.split(":", 1)
        key, val = k.strip(), v.strip()
        if key not in allowed:
            errors.append(f"UNKNOWN_FIELD:{key}")
            continue
        if not val:
            errors.append(f"EMPTY_FIELD_VALUE:{key}")
            continue
        fields.setdefault(key, []).append(val)
    contacts = fields.get("Contact", [])
    if not contacts:
        errors.append("MISSING_CONTACT")
    for c in contacts:
        if not (_https_ok(c) or _MAILTO_RE.fullmatch(c) or _TEL_RE.fullmatch(c)):
            errors.append("INVALID_CONTACT_URI")
    expl = fields.get("Expires", [])
    exp_v = expl[0] if expl else None
    exp_ok = False
    if not expl:
        errors.append("MISSING_EXPIRES")
    else:
        if len(expl) > 1:
            errors.append("DUPLICATE_EXPIRES")
        edt = _dt3339(expl[0])
        if edt is None:
            errors.append("INVALID_EXPIRES_TIMESTAMP")
        elif as_of is not None:
            if edt <= as_of:
                errors.append("EXPIRED_SECURITY_TXT")
            else:
                exp_ok = True
    if len(fields.get("Preferred-Languages", [])) > 1:
        errors.append("DUPLICATE_PREFERRED_LANGUAGES")
    for uf in ("Canonical", "Policy", "Acknowledgments", "Hiring", "CSAF"):
        for u in fields.get(uf, []):
            if not _https_ok(u):
                errors.append(f"INVALID_HTTPS_URI:{uf}")
    for enc in fields.get("Encryption", []):
        if not (_https_ok(enc) or _ENC_ALT_RE.fullmatch(enc)):
            errors.append("INVALID_ENCRYPTION_URI")
    errs = sorted(set(errors))
    return {"task_id": "std-security-txt-rfc9116-lint", "status": "invalid" if errs else "valid", "pgp_signed": pgp, "contacts": contacts, "expires": exp_v, "expires_valid": exp_ok, "fields": {k: fields[k] for k in sorted(fields)}, "errors": errs}


def _recompute_sip(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SIP_URIS":
        return {"task_id": "std-sip-uri-rfc3261-parse", "status": "needs_more_data", "records": [], "errors": ["NO_SIP_URIS"]}

    def _v6_ok(addr: str) -> bool:
        if not addr or ":::" in addr or addr.count("::") > 1:
            return False
        hdc = "::" in addr
        if hdc:
            ls, rs = addr.split("::", 1)
            lp, rp = (ls.split(":") if ls else []), (rs.split(":") if rs else [])
        else:
            lp, rp = addr.split(":"), []
        def _c(ps: list[str], av4: bool) -> int | None:
            k = 0
            for idx, tok in enumerate(ps):
                if av4 and idx == len(ps) - 1 and "." in tok:
                    vs = tok.split(".")
                    if len(vs) != 4 or not all(re.fullmatch(r"0|[1-9]\d*", x, re.ASCII) and int(x) <= 255 for x in vs):
                        return None
                    k += 2
                else:
                    if not re.fullmatch(r"[0-9A-Fa-f]{1,4}", tok, re.ASCII):
                        return None
                    k += 1
            return k
        lc, rc = _c(lp, not hdc), _c(rp, hdc)
        if lc is None or rc is None:
            return False
        return (lc + rc < 8) if hdc else (lc == 8)

    def _vh(host: str) -> bool:
        if not host or len(host) > 253:
            return False
        if host.startswith("[") and host.endswith("]"):
            return _v6_ok(host[1:-1])
        if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host, re.ASCII):
            return all((len(p) == 1 or not p.startswith("0")) and 0 <= int(p) <= 255 for p in host.split("."))
        return bool(re.fullmatch(rf"(?i)(?:{_HOST_LABEL}(?:\.{_HOST_LABEL})+|localhost)", host, re.ASCII))

    recs = []
    for raw in lines[1:]:
        s = raw.strip()
        ms = re.match(r"(?i)^(sips?):(.*)$", s)
        if not ms:
            recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_SCHEME"})
            continue
        sc, rest = ms.group(1).lower(), ms.group(2)
        if not rest or rest.startswith("//") or any(ch.isspace() for ch in rest):
            recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_SYNTAX"})
            continue
        hdrs: dict[str, str] = {}
        herr = None
        if "?" in rest:
            rest, rh = rest.split("?", 1)
            if not rh:
                herr = "INVALID_SIP_HEADER"
            else:
                for pair in rh.split("&"):
                    if "=" not in pair:
                        herr = "INVALID_SIP_HEADER"
                        break
                    hk, hv = pair.split("=", 1)
                    dk, dv = _pct_dec(hk), _pct_dec(hv)
                    if not dk or dv is None:
                        herr = "INVALID_SIP_HEADER"
                        break
                    hdrs[dk.lower()] = dv
        if herr:
            recs.append({"raw": raw, "valid": False, "error": herr})
            continue
        user, hpw = None, False
        if "@" in rest:
            ui, rest = rest.split("@", 1)
            if "@" in rest or not ui:
                recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_USERINFO"})
                continue
            if ":" in ui:
                ur, pr = ui.split(":", 1)
                if not ur or _pct_dec(pr) is None:
                    recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_USERINFO"})
                    continue
                hpw = True
            else:
                ur = ui
            du = _pct_dec(ur)
            if not du:
                recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_USERINFO"})
                continue
            user = du
        params: dict[str, str | bool] = {}
        perr = None
        if ";" in rest:
            hp, rp = rest.split(";", 1)
            for seg in rp.split(";"):
                if not seg:
                    perr = "INVALID_SIP_PARAM"
                    break
                if "=" in seg:
                    pk, pv = seg.split("=", 1)
                    pkl, dpv = pk.lower(), _pct_dec(pv)
                    if not re.fullmatch(r"[a-z0-9\-_.!~*'()+]+", pkl, re.ASCII) or dpv is None or dpv == "" or pkl in params:
                        perr = "INVALID_SIP_PARAM"
                        break
                    if pkl == "transport" and dpv.lower() not in ("udp", "tcp", "tls", "sctp"):
                        perr = "INVALID_SIP_TRANSPORT"
                        break
                    if pkl == "ttl" and (not re.fullmatch(r"\d{1,3}", dpv, re.ASCII) or not (0 <= int(dpv) <= 255)):
                        perr = "INVALID_SIP_TTL"
                        break
                    params[pkl] = dpv.lower() if pkl == "transport" else dpv
                else:
                    pkl = seg.lower()
                    if not re.fullmatch(r"[a-z0-9\-_.!~*'()+]+", pkl, re.ASCII) or pkl in params:
                        perr = "INVALID_SIP_PARAM"
                        break
                    params[pkl] = True
        else:
            hp = rest
        if perr:
            recs.append({"raw": raw, "valid": False, "error": perr})
            continue
        port = None
        if hp.startswith("["):
            eb = hp.find("]")
            if eb == -1:
                recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_HOST"})
                continue
            host, rem = hp[: eb + 1].lower(), hp[eb + 1 :]
            if rem:
                if not rem.startswith(":"):
                    recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_PORT"})
                    continue
                ps = rem[1:]
                if not re.fullmatch(r"\d{1,5}", ps, re.ASCII) or (len(ps) > 1 and ps.startswith("0")) or not (1 <= int(ps) <= 65535):
                    recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_PORT"})
                    continue
                port = int(ps)
        elif ":" in hp:
            hr, ps = hp.rsplit(":", 1)
            host = hr.lower()
            if not re.fullmatch(r"\d{1,5}", ps, re.ASCII) or (len(ps) > 1 and ps.startswith("0")) or not (1 <= int(ps) <= 65535):
                recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_PORT"})
                continue
            port = int(ps)
        else:
            host = hp.lower()
        if not _vh(host):
            recs.append({"raw": raw, "valid": False, "error": "INVALID_SIP_HOST"})
            continue
        recs.append({"raw": raw, "valid": True, "scheme": sc, "secure": sc == "sips", "user": user, "has_password": hpw, "host": host, "port": port, "params": {k: params[k] for k in sorted(params)}, "headers": {k: hdrs[k] for k in sorted(hdrs)}, "error": None})
    errs = sorted({r["error"] for r in recs if r["error"]})
    return {"task_id": "std-sip-uri-rfc3261-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _recompute_purl(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "PURL_LIST":
        return {"task_id": "std-purl-package-url-parse", "status": "needs_more_data", "records": [], "errors": ["NO_PURL_RECORDS"]}
    safe = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
    recs = []
    for raw in lines[1:]:
        s = raw.strip()
        if not s.lower().startswith("pkg:"):
            recs.append({"raw": raw, "valid": False, "canonical": None, "error": "MISSING_PKG_SCHEME"})
            continue
        rest = s[4:].lstrip("/")
        sub = None
        if "#" in rest:
            rest, rs = rest.split("#", 1)
            if "#" in rs:
                recs.append({"raw": raw, "valid": False, "canonical": None, "error": "INVALID_SUBPATH"})
                continue
            ds_l, bad = [], False
            for seg in [x for x in rs.strip("/").split("/") if x != ""]:
                d = _pct_dec(seg)
                if d is None or d in (".", ".."):
                    bad = True
                    break
                ds_l.append(d)
            if bad:
                recs.append({"raw": raw, "valid": False, "canonical": None, "error": "INVALID_SUBPATH"})
                continue
            sub = "/".join(ds_l) if ds_l else None
        quals: dict[str, str] = {}
        qerr = None
        if "?" in rest:
            rest, rq = rest.split("?", 1)
            for pair in rq.split("&"):
                if not pair:
                    continue
                if "=" not in pair:
                    qerr = "INVALID_QUALIFIER"
                    break
                k, v = pair.split("=", 1)
                kl = k.lower()
                if not _PURL_QUAL_KEY_RE.fullmatch(kl) or kl in quals:
                    qerr = "INVALID_QUALIFIER"
                    break
                dv = _pct_dec(v)
                if dv is None:
                    qerr = "INVALID_PERCENT_ENCODING"
                    break
                if dv != "":
                    quals[kl] = dv
        if qerr:
            recs.append({"raw": raw, "valid": False, "canonical": None, "error": qerr})
            continue
        if "/" not in rest:
            recs.append({"raw": raw, "valid": False, "canonical": None, "error": "MISSING_PURL_NAME"})
            continue
        rt, at = rest.split("/", 1)
        pt = rt.lower()
        if not _PURL_TYPE_RE.fullmatch(pt):
            recs.append({"raw": raw, "valid": False, "canonical": None, "error": "INVALID_PURL_TYPE"})
            continue
        ver = None
        ls = at.rfind("/")
        tail = at[ls + 1 :] if ls != -1 else at
        if "@" in tail:
            np, rv = tail.rsplit("@", 1)
            at = (at[: ls + 1] + np) if ls != -1 else np
            dv = _pct_dec(rv)
            if dv is None or not dv:
                recs.append({"raw": raw, "valid": False, "canonical": None, "error": "INVALID_PURL_VERSION"})
                continue
            ver = dv
        psegs = [x for x in at.strip("/").split("/") if x != ""]
        if not psegs:
            recs.append({"raw": raw, "valid": False, "canonical": None, "error": "MISSING_PURL_NAME"})
            continue
        dp, badp = [], False
        for seg in psegs:
            d = _pct_dec(seg)
            if d is None:
                badp = True
                break
            dp.append(d)
        if badp:
            recs.append({"raw": raw, "valid": False, "canonical": None, "error": "INVALID_PERCENT_ENCODING"})
            continue
        name = dp[-1]
        ns = "/".join(dp[:-1]) if len(dp) > 1 else None
        if pt == "pypi":
            name = re.sub(r"[-_.]+", "-", name.lower())
            ns = ns.lower() if ns is not None else None
        elif pt in ("npm", "github", "bitbucket"):
            name = name.lower()
            ns = ns.lower() if ns is not None else None
        elif pt == "maven" and not ns:
            recs.append({"raw": raw, "valid": False, "canonical": None, "error": "MISSING_MAVEN_NAMESPACE"})
            continue
        can = f"pkg:{pt}/" + (("/".join(_pct_enc(x, safe) for x in ns.split("/")) + "/") if ns else "") + _pct_enc(name, safe)
        if ver is not None:
            can += "@" + _pct_enc(ver, safe + "+:")
        if quals:
            can += "?" + "&".join(f"{k}={_pct_enc(quals[k], safe + ':/')}" for k in sorted(quals))
        if sub:
            can += "#" + "/".join(_pct_enc(x, safe) for x in sub.split("/"))
        recs.append({"raw": raw, "valid": True, "type": pt, "namespace": ns, "name": name, "version": ver, "qualifiers": {k: quals[k] for k in sorted(quals)}, "subpath": sub, "canonical": can, "error": None})
    errs = sorted({r["error"] for r in recs if r["error"]})
    return {"task_id": "std-purl-package-url-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _recompute_pep440(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if not lines or lines[0] != "PEP440_AUDIT":
        return {"task_id": "std-pep440-version-sort", "status": "needs_more_data", "spec": None, "sorted_versions": [], "matched_versions": [], "invalid_versions": [], "errors": ["MISSING_PEP440_HEADER"]}

    def _p(raw: str) -> dict[str, Any] | None:
        m = _PEP440_RE.fullmatch(raw.strip())
        if not m:
            return None
        ep = int(m.group(1)) if m.group(1) is not None else 0
        rel = tuple(int(x) for x in m.group(2).split("."))
        pre = None
        if m.group(3) is not None:
            pl = m.group(3).lower()
            pre = ("a" if pl in ("a", "alpha") else ("b" if pl in ("b", "beta") else "rc"), int(m.group(4)) if m.group(4) else 0)
        post = int(m.group(5)) if m.group(5) is not None else ((int(m.group(7)) if m.group(7) else 0) if m.group(6) is not None else None)
        dev = (int(m.group(9)) if m.group(9) else 0) if m.group(8) is not None else None
        loc, locs = None, None
        if m.group(10) is not None:
            segs = re.split(r"[-_.]", m.group(10).lower())
            loc = tuple(int(s) if s.isdigit() else s for s in segs)
            locs = ".".join(str(s) for s in loc)
        can = (f"{ep}!" if ep else "") + ".".join(str(x) for x in rel) + (f"{pre[0]}{pre[1]}" if pre else "") + (f".post{post}" if post is not None else "") + (f".dev{dev}" if dev is not None else "") + (f"+{locs}" if locs else "")
        rt = list(rel)
        while len(rt) > 1 and rt[-1] == 0:
            rt.pop()
        pk = (-2, "", 0) if (pre is None and post is None and dev is not None) else ((0, "", 0) if pre is None else (-1, pre[0], pre[1]))
        pok = (-1, 0) if post is None else (1, post)
        dk = (1, 0) if dev is None else (-1, dev)
        lk: tuple[Any, ...] = (-1,) if loc is None else (1,) + tuple((1, sg, "") if isinstance(sg, int) else (0, 0, sg) for sg in loc)
        return {"canonical": can, "epoch": ep, "release": rel, "pre": pre, "post": post, "dev": dev, "local": locs, "key": (ep, tuple(rt), pk, pok, dk, lk)}

    spec, rvers, errors = None, [], []
    for ln in lines[1:]:
        if ln.startswith("SPEC:"):
            if spec is not None:
                errors.append("DUPLICATE_SPEC")
            spec = ln[5:].strip()
        elif ln.startswith("VERSIONS:"):
            rvers.extend([v.strip() for v in ln[9:].split(",") if v.strip()])
        else:
            errors.append("UNKNOWN_DIRECTIVE")
    if not rvers:
        return {"task_id": "std-pep440-version-sort", "status": "needs_more_data", "spec": spec, "sorted_versions": [], "matched_versions": [], "invalid_versions": [], "errors": ["NO_PEP440_VERSIONS"]}
    parsed, inv = [], []
    for v in rvers:
        pv = _p(v)
        if pv is None:
            inv.append(v)
            errors.append("INVALID_PEP440_VERSION")
        else:
            parsed.append(pv)
    parsed.sort(key=lambda x: x["key"])
    sv = [p["canonical"] for p in parsed]
    mv = []
    if spec is not None:
        clauses = [c.strip() for c in spec.split(",") if c.strip()]
        if not clauses:
            errors.append("INVALID_SPECIFIER")
        else:
            bad_spec = False
            for p in parsed:
                ok_all = True
                for cl in clauses:
                    op, rhs = None, ""
                    for cand in ("===", "~=", "==", "!=", ">=", "<=", ">", "<"):
                        if cl.startswith(cand):
                            op, rhs = cand, cl[len(cand) :].strip()
                            break
                    if op is None or not rhs:
                        bad_spec = True
                        break
                    if op == "~=":
                        t = _p(rhs)
                        if t is None or len(t["release"]) < 2 or t["local"] is not None:
                            bad_spec = True
                            break
                        pref = t["release"][:-1]
                        vr = p["release"] + (0,) * max(0, len(pref) - len(p["release"]))
                        if p["key"][:5] < t["key"][:5] or p["epoch"] != t["epoch"] or vr[: len(pref)] != pref:
                            ok_all = False
                    elif op in ("==", "!=") and rhs.endswith(".*"):
                        t = _p(rhs[:-2])
                        if t is None or t["pre"] is not None or t["post"] is not None or t["dev"] is not None or t["local"] is not None:
                            bad_spec = True
                            break
                        pref = t["release"]
                        vr = p["release"] + (0,) * max(0, len(pref) - len(p["release"]))
                        eq = p["epoch"] == t["epoch"] and vr[: len(pref)] == pref
                        if (op == "==" and not eq) or (op == "!=" and eq):
                            ok_all = False
                    elif op == "===":
                        if p["canonical"] != rhs:
                            ok_all = False
                    else:
                        t = _p(rhs)
                        if t is None or (op in (">", ">=", "<", "<=") and t["local"] is not None):
                            bad_spec = True
                            break
                        vp, tp = p["key"][:5], t["key"][:5]
                        if op == "==":
                            eq = (p["key"] == t["key"]) if t["local"] is not None else (vp == tp)
                            if not eq:
                                ok_all = False
                        elif op == "!=":
                            eq = (p["key"] == t["key"]) if t["local"] is not None else (vp == tp)
                            if eq:
                                ok_all = False
                        elif op == ">=":
                            if vp < tp:
                                ok_all = False
                        elif op == "<=":
                            if vp > tp:
                                ok_all = False
                        elif op == ">":
                            if vp <= tp:
                                ok_all = False
                            elif t["post"] is None and p["post"] is not None and p["epoch"] == t["epoch"] and p["key"][1] == t["key"][1] and p["pre"] == t["pre"] and p["dev"] == t["dev"]:
                                ok_all = False
                        elif op == "<":
                            if vp >= tp:
                                ok_all = False
                            elif t["pre"] is None and t["dev"] is None and t["post"] is None and (p["pre"] is not None or p["dev"] is not None) and p["epoch"] == t["epoch"] and p["key"][1] == t["key"][1]:
                                ok_all = False
                            elif t["pre"] is not None and t["dev"] is None and p["dev"] is not None and p["epoch"] == t["epoch"] and p["key"][1] == t["key"][1] and p["pre"] == t["pre"]:
                                ok_all = False
                if bad_spec:
                    errors.append("INVALID_SPECIFIER")
                    mv = []
                    break
                if ok_all:
                    mv.append(p["canonical"])
    else:
        mv = list(sv)
    errs = sorted(set(errors))
    return {"task_id": "std-pep440-version-sort", "status": "invalid" if errs else "valid", "spec": spec, "sorted_versions": sv, "matched_versions": mv, "invalid_versions": inv, "errors": errs}


def _recompute_openmetrics(doc: str) -> dict[str, Any]:
    lines = doc.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not lines or not (lines[0].strip() == "OPENMETRICS" or lines[0].strip().startswith("OPENMETRICS ")):
        return {"task_id": "std-prometheus-openmetrics-lint", "status": "needs_more_data", "has_eof": False, "families": {}, "sample_count": 0, "errors": ["MISSING_OPENMETRICS_HEADER"]}
    body = [ln for ln in lines[1:] if ln.strip() != ""]
    has_m = any(
        not ln.strip().startswith("#")
        or ln.strip() == "# EOF"
        or ln.strip().startswith(("# TYPE ", "# HELP ", "# UNIT "))
        for ln in body
    )
    if not body or not has_m:
        return {"task_id": "std-prometheus-openmetrics-lint", "status": "needs_more_data", "has_eof": False, "families": {}, "sample_count": 0, "errors": ["NO_OPENMETRICS_LINES"]}
    vt = {"counter", "gauge", "histogram", "summary", "info", "stateset", "gaugehistogram", "unknown"}
    fams: dict[str, str] = {}
    has_eof, sc, errors = False, 0, []
    hb: dict[tuple[str, tuple[tuple[str, str], ...]], list[tuple[float, float]]] = {}
    seen_s: set[tuple[str, tuple[tuple[str, str], ...], str | None]] = set()

    def _pl(raw: str) -> tuple[dict[str, str] | None, str | None]:
        lbls: dict[str, str] = {}
        i, n = 0, len(raw)
        while i < n:
            while i < n and raw[i] in " \t":
                i += 1
            if i >= n:
                break
            st = i
            while i < n and raw[i] not in "= \t":
                i += 1
            k = raw[st:i]
            if not _LABEL_NAME_RE.fullmatch(k) or k.startswith("__"):
                return None, "INVALID_LABEL_NAME"
            if k in lbls:
                return None, "DUPLICATE_LABEL"
            while i < n and raw[i] in " \t":
                i += 1
            if i >= n or raw[i] != "=":
                return None, "MALFORMED_LABELS"
            i += 1
            while i < n and raw[i] in " \t":
                i += 1
            if i >= n or raw[i] != '"':
                return None, "MALFORMED_LABELS"
            i += 1
            chrs, cl = [], False
            while i < n:
                ch = raw[i]
                if ch == "\\":
                    if i + 1 >= n or raw[i + 1] not in ('"', "\\", "n"):
                        return None, "INVALID_LABEL_ESCAPE"
                    chrs.append("\n" if raw[i + 1] == "n" else raw[i + 1])
                    i += 2
                elif ch == '"':
                    cl = True
                    i += 1
                    break
                else:
                    chrs.append(ch)
                    i += 1
            if not cl:
                return None, "UNTERMINATED_LABEL_VALUE"
            lbls[k] = "".join(chrs)
            while i < n and raw[i] in " \t":
                i += 1
            if i < n:
                if raw[i] != ",":
                    return None, "MALFORMED_LABELS"
                i += 1
        return lbls, None

    for idx, ln in enumerate(body):
        s = ln.strip()
        if s == "# EOF":
            has_eof = True
            if idx != len(body) - 1:
                errors.append("CONTENT_AFTER_EOF")
            continue
        if s.startswith("# TYPE "):
            ps = s.split()
            if len(ps) != 4 or not _METRIC_NAME_RE.fullmatch(ps[2]) or ps[3] not in vt:
                errors.append("INVALID_TYPE_HEADER")
            elif ps[2] in fams:
                errors.append("DUPLICATE_TYPE_HEADER")
            else:
                fams[ps[2]] = ps[3]
            continue
        if s.startswith("# HELP ") or s.startswith("# UNIT "):
            ps = s.split(None, 3)
            if len(ps) < 4 or not _METRIC_NAME_RE.fullmatch(ps[2]):
                errors.append("INVALID_METADATA_HEADER")
            continue
        if s.startswith("#"):
            continue
        mb = re.match(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{(.*)\})?\s+(\S+)(?:\s+(\S+))?$", s)
        if not mb:
            errors.append("MALFORMED_SAMPLE_LINE")
            continue
        mn, rl, vs, ts = mb.group(1), mb.group(2), mb.group(3), mb.group(4)
        lbls: dict[str, str] = {}
        if rl is not None:
            pl_d, lerr = _pl(rl)
            if lerr:
                errors.append(lerr)
                continue
            lbls = pl_d or {}
        try:
            fv = float(vs)
        except ValueError:
            errors.append("INVALID_SAMPLE_VALUE")
            continue
        if ts is not None:
            try:
                if not math.isfinite(float(ts)):
                    raise ValueError()
            except ValueError:
                errors.append("INVALID_SAMPLE_TIMESTAMP")
                continue
        sc += 1
        sk = (mn, tuple(sorted(lbls.items())), ts)
        if sk in seen_s:
            errors.append("DUPLICATE_METRIC_SERIES")
        else:
            seen_s.add(sk)
        if (fams.get(mn) == "counter" or (mn.endswith("_total") and fams.get(mn[:-6]) == "counter")) and (not math.isfinite(fv) or fv < 0.0):
            errors.append("INVALID_COUNTER_VALUE")
        if mn.endswith("_bucket") and fams.get(mn[:-7]) == "histogram":
            if "le" not in lbls:
                errors.append("MISSING_HISTOGRAM_LE")
            else:
                try:
                    lef = math.inf if lbls["le"] == "+Inf" else float(lbls["le"])
                except ValueError:
                    errors.append("INVALID_HISTOGRAM_LE")
                    continue
                if math.isnan(lef) or (math.isinf(lef) and lef < 0):
                    errors.append("INVALID_HISTOGRAM_LE")
                    continue
                if not math.isfinite(fv) or fv < 0.0:
                    errors.append("INVALID_HISTOGRAM_VALUE")
                    continue
                hb.setdefault((mn[:-7], tuple(sorted((k, v) for k, v in lbls.items() if k != "le"))), []).append((lef, fv))
        if "quantile" in lbls and fams.get(mn) == "summary":
            try:
                qv = float(lbls["quantile"])
                if not (0.0 <= qv <= 1.0):
                    errors.append("INVALID_SUMMARY_QUANTILE")
            except ValueError:
                errors.append("INVALID_SUMMARY_QUANTILE")
    for bl in hb.values():
        if not any(math.isinf(le) and le > 0 for le, _ in bl):
            errors.append("MISSING_INF_BUCKET")
        ord_b = sorted(bl, key=lambda x: x[0])
        for i in range(1, len(ord_b)):
            if ord_b[i][0] == ord_b[i - 1][0]:
                errors.append("DUPLICATE_HISTOGRAM_BUCKET")
            if ord_b[i][1] < ord_b[i - 1][1]:
                errors.append("HISTOGRAM_NON_MONOTONIC")
                break
    if not has_eof:
        errors.append("MISSING_EOF")
    errs = sorted(set(errors))
    return {"task_id": "std-prometheus-openmetrics-lint", "status": "invalid" if errs else "valid", "has_eof": has_eof, "families": {k: fams[k] for k in sorted(fams)}, "sample_count": sc, "errors": errs}


def _recompute_sedol(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SEDOL_CODES":
        return {"task_id": "std-sedol-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_SEDOL_CODES"]}
    ws = (1, 3, 1, 7, 3, 9)
    recs, errors = [], []
    for raw in lines[1:]:
        code = raw.upper()
        if not _SEDOL_RE.fullmatch(code):
            recs.append({"code": raw, "valid": False, "expected_check": None, "error": "INVALID_SEDOL_FORMAT"})
            errors.append("INVALID_SEDOL_FORMAT")
            continue
        tot = sum(w * (int(c) if c.isdigit() else (ord(c) - 55)) for w, c in zip(ws, code[:6]))
        exp = (10 - (tot % 10)) % 10
        ok = int(code[6]) == exp
        err = None if ok else "BAD_SEDOL_CHECK_DIGIT"
        if err:
            errors.append(err)
        recs.append({"code": code, "valid": ok, "expected_check": exp, "error": err})
    errs = sorted(set(errors))
    return {"task_id": "std-sedol-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _recompute_sscc18(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SSCC18_CODES":
        return {"task_id": "std-sscc18-gs1-check-digit", "status": "needs_more_data", "records": [], "errors": ["NO_SSCC18_CODES"]}
    recs, errors = [], []
    for raw in lines[1:]:
        s = raw.replace(" ", "")
        hai = False
        if s.startswith("(00)"):
            hai, s = True, s[4:]
        elif len(s) == 20 and s.startswith("00"):
            hai, s = True, s[2:]
        if not re.fullmatch(r"\d{18}", s, re.ASCII):
            recs.append({"raw": raw, "valid": False, "sscc18": None, "error": "INVALID_SSCC18_FORMAT"})
            errors.append("INVALID_SSCC18_FORMAT")
            continue
        exp = (10 - (sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(s[:17])) % 10)) % 10
        ok = int(s[17]) == exp
        err = None if ok else "BAD_SSCC18_CHECK_DIGIT"
        if err:
            errors.append(err)
        recs.append({"raw": raw, "sscc18": s, "has_ai_00": hai, "extension_digit": s[0], "expected_check": exp, "valid": ok, "error": err})
    errs = sorted(set(errors))
    return {"task_id": "std-sscc18-gs1-check-digit", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _recompute_sctid(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SCTID_CODES":
        return {"task_id": "std-snomed-ct-verhoeff-check", "status": "needs_more_data", "records": [], "errors": ["NO_SCTID_CODES"]}
    pm = {"00": ("concept", False), "01": ("description", False), "02": ("relationship", False), "10": ("concept", True), "11": ("description", True), "12": ("relationship", True)}
    recs, errors = [], []
    for raw in lines[1:]:
        if not _SCTID_RE.fullmatch(raw):
            recs.append({"sctid": raw, "valid": False, "error": "INVALID_SCTID_FORMAT"})
            errors.append("INVALID_SCTID_FORMAT")
            continue
        pt = raw[-3:-1]
        if pt not in pm:
            recs.append({"sctid": raw, "valid": False, "partition": pt, "error": "INVALID_PARTITION_ID"})
            errors.append("INVALID_PARTITION_ID")
            continue
        ct, hns = pm[pt]
        ns = None
        if hns:
            if len(raw) < 11:
                recs.append({"sctid": raw, "valid": False, "partition": pt, "error": "MISSING_NAMESPACE"})
                errors.append("MISSING_NAMESPACE")
                continue
            ns = raw[-10:-3]
        c = 0
        for idx, ch in enumerate(reversed(raw[:-1]), start=1):
            c = _VD[c][_VP[idx % 8][int(ch)]]
        exp = _VINV[c]
        ok = int(raw[-1]) == exp
        err = None if ok else "BAD_VERHOEFF_CHECK_DIGIT"
        if err:
            errors.append(err)
        recs.append({"sctid": raw, "partition": pt, "component_type": ct, "namespace": ns, "expected_check": exp, "valid": ok, "error": err})
    errs = sorted(set(errors))
    return {"task_id": "std-snomed-ct-verhoeff-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _recompute_sepa(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "SEPA_CREDITOR_IDS":
        return {"task_id": "std-sepa-creditor-id-check", "status": "needs_more_data", "records": [], "errors": ["NO_SEPA_IDS"]}
    recs, errors = [], []
    for raw in lines[1:]:
        cp = raw.replace(" ", "")
        m = _SEPA_RE.fullmatch(cp.upper())
        if not m or len(cp) > 35:
            recs.append({"raw": raw, "valid": False, "error": "INVALID_SEPA_CID_FORMAT"})
            errors.append("INVALID_SEPA_CID_FORMAT")
            continue
        cc, zz, bbb, nat = m.group(1), m.group(2), m.group(3), m.group(4)
        if cc not in _SEPA_COUNTRIES:
            recs.append({"raw": raw, "valid": False, "error": "INVALID_SEPA_CID_FORMAT"})
            errors.append("INVALID_SEPA_CID_FORMAT")
            continue
        na = re.sub(r"[^A-Z0-9]", "", nat)
        if not na or not na.lstrip("0"):
            recs.append({"raw": raw, "valid": False, "error": "INVALID_SEPA_CID_FORMAT"})
            errors.append("INVALID_SEPA_CID_FORMAT")
            continue
        rem = int("".join(str(ord(ch) - 55) if "A" <= ch <= "Z" else ch for ch in (na + cc + zz))) % 97
        exp = f"{98 - (int(''.join(str(ord(ch) - 55) if 'A' <= ch <= 'Z' else ch for ch in (na + cc + '00'))) % 97):02d}"
        ok = rem == 1
        err = None if ok else "BAD_SEPA_MOD97_CHECK"
        if err:
            errors.append(err)
        recs.append({"raw": raw, "country": cc, "business_code": bbb, "national_id": nat, "check_digits": zz, "expected_check": exp, "valid": ok, "error": err})
    errs = sorted(set(errors))
    return {"task_id": "std-sepa-creditor-id-check", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _recompute_federal(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "FEDERAL_ENTITY_IDS":
        return {"task_id": "std-sam-uei-duns-cage-parse", "status": "needs_more_data", "records": [], "errors": ["NO_FEDERAL_IDS"]}
    recs, errors = [], []
    for ln in lines[1:]:
        if ":" not in ln:
            errors.append("MALFORMED_ENTITY_LINE")
            recs.append({"raw": ln, "kind": None, "valid": False, "canonical": None, "error": "MALFORMED_ENTITY_LINE"})
            continue
        k, v = ln.split(":", 1)
        kd, val = k.strip().upper(), v.strip()
        if kd == "UEI":
            up = val.upper()
            ok = bool(_UEI_RE.fullmatch(up)) and not up.isdigit()
            err = None if ok else "INVALID_UEI"
            if err:
                errors.append(err)
            recs.append({"raw": val, "kind": "UEI", "valid": ok, "canonical": up if ok else None, "error": err})
        elif kd == "DUNS":
            cp = val.replace("-", "")
            ok = bool(re.fullmatch(r"\d{9}", cp, re.ASCII)) and cp != "000000000" and ("-" not in val or bool(re.fullmatch(r"\d{2}-\d{3}-\d{4}", val, re.ASCII)))
            err = None if ok else "INVALID_DUNS"
            if err:
                errors.append(err)
            recs.append({"raw": val, "kind": "DUNS", "valid": ok, "canonical": cp if ok else None, "error": err})
        elif kd == "CAGE":
            up = val.upper()
            ok = bool(_CAGE_RE.fullmatch(up))
            err = None if ok else "INVALID_CAGE"
            if err:
                errors.append(err)
            recs.append({"raw": val, "kind": "CAGE", "valid": ok, "canonical": up if ok else None, "error": err})
        else:
            errors.append("UNKNOWN_ENTITY_KIND")
            recs.append({"raw": val, "kind": kd, "valid": False, "canonical": None, "error": "UNKNOWN_ENTITY_KIND"})
    errs = sorted(set(errors))
    return {"task_id": "std-sam-uei-duns-cage-parse", "status": "invalid" if errs else "valid", "records": recs, "errors": errs}


def _recompute_punycode(doc: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in doc.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) < 2 or lines[0] != "PUNYCODE_OPS":
        return {"task_id": "std-punycode-rfc3492-codec", "status": "needs_more_data", "operations": [], "errors": ["NO_PUNYCODE_OPS"]}
    ops, errors = [], []
    for ln in lines[1:]:
        ps = ln.split(None, 1)
        if len(ps) != 2:
            errors.append("MALFORMED_PUNYCODE_OP")
            ops.append({"op": ps[0] if ps else "", "valid": False, "error": "MALFORMED_PUNYCODE_OP"})
            continue
        cmd, lbl = ps[0], ps[1].strip()
        if cmd == "ENCODE":
            if not lbl or "." in lbl:
                errors.append("INVALID_LABEL")
                ops.append({"op": "ENCODE", "input": lbl, "valid": False, "error": "INVALID_LABEL"})
                continue
            try:
                boot = lbl.encode("punycode").decode("ascii")
            except UnicodeError:
                errors.append("PUNYCODE_ENCODE_ERROR")
                ops.append({"op": "ENCODE", "input": lbl, "valid": False, "error": "PUNYCODE_ENCODE_ERROR"})
                continue
            al = lbl if all(ord(c) < 128 for c in lbl) else f"xn--{boot}"
            if len(al) > 63:
                errors.append("LABEL_TOO_LONG")
                ops.append({"op": "ENCODE", "input": lbl, "valid": False, "error": "LABEL_TOO_LONG"})
                continue
            ops.append({"op": "ENCODE", "input": lbl, "bootstring": boot, "a_label": al, "valid": True, "error": None})
        elif cmd == "DECODE":
            if not lbl or "." in lbl or any(ord(c) <= 32 or ord(c) >= 127 for c in lbl):
                errors.append("INVALID_PUNYCODE")
                ops.append({"op": "DECODE", "input": lbl, "valid": False, "error": "INVALID_PUNYCODE"})
                continue
            is_alabel = lbl[:4].lower() == "xn--"
            rb = lbl[4:] if is_alabel else lbl
            if not rb or (
                is_alabel
                and (
                    len(lbl) > 63
                    or lbl.endswith("-")
                    or not re.fullmatch(r"[A-Za-z0-9-]+", lbl, re.ASCII)
                )
            ):
                errors.append("INVALID_PUNYCODE")
                ops.append({"op": "DECODE", "input": lbl, "valid": False, "error": "INVALID_PUNYCODE"})
                continue
            try:
                dec = rb.encode("ascii").decode("punycode")
            except UnicodeError:
                errors.append("INVALID_PUNYCODE")
                ops.append({"op": "DECODE", "input": lbl, "valid": False, "error": "INVALID_PUNYCODE"})
                continue
            if is_alabel:
                has_non_ascii = any(ord(c) >= 128 for c in dec)
                bad_u = dec.startswith("-") or dec.endswith("-") or "." in dec or any(ord(c) <= 32 or ord(c) == 127 for c in dec)
                try:
                    rt = dec.encode("punycode").decode("ascii").lower() == rb.lower()
                except UnicodeError:
                    rt = False
                if not has_non_ascii or bad_u or not rt:
                    errors.append("INVALID_PUNYCODE")
                    ops.append({"op": "DECODE", "input": lbl, "valid": False, "error": "INVALID_PUNYCODE"})
                    continue
            ops.append({"op": "DECODE", "input": lbl, "decoded": dec, "valid": True, "error": None})
        else:
            errors.append("UNKNOWN_PUNYCODE_OP")
            ops.append({"op": cmd, "valid": False, "error": "UNKNOWN_PUNYCODE_OP"})
    errs = sorted(set(errors))
    return {"task_id": "std-punycode-rfc3492-codec", "status": "invalid" if errs else "valid", "operations": ops, "errors": errs}


RECOMPUTERS = {
    "std-robots-txt-rfc9309-eval": _recompute_robots,
    "std-security-txt-rfc9116-lint": _recompute_security_txt,
    "std-sip-uri-rfc3261-parse": _recompute_sip,
    "std-purl-package-url-parse": _recompute_purl,
    "std-pep440-version-sort": _recompute_pep440,
    "std-prometheus-openmetrics-lint": _recompute_openmetrics,
    "std-sedol-check-digit": _recompute_sedol,
    "std-sscc18-gs1-check-digit": _recompute_sscc18,
    "std-snomed-ct-verhoeff-check": _recompute_sctid,
    "std-sepa-creditor-id-check": _recompute_sepa,
    "std-sam-uei-duns-cage-parse": _recompute_federal,
    "std-punycode-rfc3492-codec": _recompute_punycode,
}


def check_runtime(case_input: str, output: str) -> list[str]:
    text = output.strip()
    if not text:
        return ["FIX: output must be a non-empty JSON payload."]
    try:
        actual = _strict_loads(text)
    except ValueError:
        return ["FIX: output must be valid RFC 8259 JSON with no markdown fences."]
    if not isinstance(actual, dict):
        return ["FIX: output must be a top-level JSON mapping."]
    tid = actual.get("task_id")
    if not isinstance(tid, str) or tid not in RECOMPUTERS:
        return ["FIX: choose one exact task_id from the format table."]
    if not isinstance(case_input, str):
        return ["FIX: source artifact must be raw text."]
    detected = _detect(case_input)
    if detected is not None and detected != tid:
        return ["FIX: task_id does not match the input document format; re-check the format table."]
    computed = RECOMPUTERS[detected or tid](case_input)
    if _canon(actual) != _canon(computed):
        return ["FIX: copy the raw document verbatim between BEGIN_DOC and END_DOC without editing any line, symbol, quote, or punctuation."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: expected payload missing or malformed."]
    if _canon(_strict_loads(output.strip())) != _canon(expected):
        return ["FAIL: rendered output does not match expected domain result."]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if not phase:
        sys.stdout.write("FIX: specify runtime or grade phase.\n")
        return 1
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input", ""), output) if phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            sys.stdout.write(line + "\n")
        return 1
    sys.stdout.write("PASS\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
