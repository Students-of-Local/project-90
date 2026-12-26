#!/usr/bin/env python3
"""Deterministic domain renderer for n92-cloud-sec-01."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SPEC_KEYS: dict[str, tuple[str, ...]] = {
    'sec-k8s-rbac-clusterrole-audit': ('verbs',),
    'sec-k8s-serviceaccount-token': ('automount',),
    'sec-mysql-user-priv-audit': ('host', 'grants'),
    'sec-kms-alias-key-usage': ('key_state',),
    'sec-hsts-preload-eligibility': ('max_age', 'include_sub'),
    'sec-k8s-sealed-secret-lint': ('scope', 'encrypted'),
    'sec-jwks-key-rotation-audit': ('alg', 'bits'),
    'sec-mtls-client-ca-audit': ('verify_client', 'has_san'),
    'sec-ldap-ldaps-bind-audit': ('uri', 'anon_bind'),
    'sec-kerberos-krb5-conf-lint': ('enctype', 'rdns'),
    'sec-grype-vex-suppression': ('crit_cves', 'waived_cves'),
    'sec-k8s-pss-restricted': ('run_as_nonroot', 'priv_esc'),
    'sec-helm-chart-provenance': ('has_prov', 'api_ver'),
    'sec-graphql-introspect-audit': ('introspect_on', 'is_prod'),
    'sec-mta-sts-policy-audit': ('mode', 'mx_match'),
    'sec-iptables-default-drop': ('input_pol', 'open_ports'),
    'sec-nftables-ruleset-lint': ('hook', 'has_state'),
    'sec-incident-ioc-extract': ('raw_iocs',),
    'sec-hipaa-phi-log-scan': ('log_fields',),
    'sec-nginx-sec-directives': ('server_tokens', 'max_body_mb'),
}

_DATE_PAT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def _bad_text(s: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in s)


def _is_txt(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not _bad_text(v)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_bool(v: Any) -> bool:
    return type(v) is bool


def _rows(raw: Any, arity: int) -> list[tuple[str, ...]] | None:
    if not _is_txt(raw):
        return None
    out: list[tuple[str, ...]] = []
    for part in raw.split("|"):
        p = part.strip()
        if not p:
            return None
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != arity or any(not c for c in cols):
            return None
        out.append(tuple(cols))
    return out if out else None


def _csv_items(raw: Any) -> list[str] | None:
    if not _is_txt(raw):
        return None
    parts = [p.strip() for p in raw.split(",")]
    if not parts or any(not p for p in parts):
        return None
    return parts


def _date_ord(raw: Any) -> int | None:
    if not _is_txt(raw):
        return None
    m = _DATE_PAT.fullmatch(raw.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _fail(wf: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"error": reason, "status": "invalid", "task_id": wf}


_PHI_KEYS = {"mrn", "ssn", "dob", "patient_name"}
_WEAK_ENC = {"rc4-hmac", "des-cbc-crc", "des3-cbc-sha1"}
_KMS_STATES = {"Enabled", "Disabled", "PendingDeletion"}
_STS_MODES = {"enforce", "testing", "none"}


def render_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not payload:
        raise ValueError("FIX: input must be a non-empty JSON object")
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPEC_KEYS or not isinstance(fields, dict):
        return _fail("unknown" if type(wf) is not str else wf, "bad_shape")
    allowed = SPEC_KEYS[wf]
    for k in fields:
        if k not in allowed:
            return _fail(wf, "bad_input")
    missing = sorted(k for k in allowed if k not in fields or fields[k] is None)
    if missing:
        return {"missing": missing, "status": "needs_more_data", "task_id": wf}

    if wf == "sec-k8s-rbac-clusterrole-audit":
        vs = _csv_items(fields["verbs"])
        if not vs:
            return _fail(wf)
        return {"has_wildcard": "*" in vs, "status": "valid", "task_id": wf, "verb_cnt": len(vs)}
    if wf == "sec-k8s-serviceaccount-token":
        am = fields["automount"]
        if not _is_bool(am):
            return _fail(wf)
        return {"auto_val": am, "status": "valid", "task_id": wf, "token_exposed": am}
    if wf == "sec-mysql-user-priv-audit":
        hs, gs = fields["host"], _csv_items(fields["grants"])
        if not _is_txt(hs) or not gs:
            return _fail(wf)
        return {"grant_cnt": len(gs), "status": "valid", "task_id": wf, "wild_host": hs == "%"}
    if wf == "sec-kms-alias-key-usage":
        ks = fields["key_state"]
        if not _is_txt(ks) or ks not in _KMS_STATES:
            return _fail(wf)
        return {"kms_active": ks == "Enabled", "state_val": ks, "status": "valid", "task_id": wf}
    if wf == "sec-hsts-preload-eligibility":
        ma, is_ = fields["max_age"], fields["include_sub"]
        if not _is_int(ma) or ma < 0 or not _is_bool(is_):
            return _fail(wf)
        ao = ma >= 31536000
        return {"age_ok": ao, "preload_ok": ao and is_, "status": "valid", "task_id": wf}
    if wf == "sec-k8s-sealed-secret-lint":
        sc, en = fields["scope"], fields["encrypted"]
        if not _is_txt(sc) or sc not in ("strict", "namespace-wide", "cluster-wide") or not _is_bool(en):
            return _fail(wf)
        return {"scope_val": sc, "secret_ok": sc == "strict" and en, "status": "valid", "task_id": wf}
    if wf == "sec-jwks-key-rotation-audit":
        al, bt = fields["alg"], fields["bits"]
        if not _is_txt(al) or not _is_int(bt) or bt <= 0:
            return _fail(wf)
        ok = (al == "RS256" and bt >= 2048) or (al in ("ES256", "EdDSA") and bt >= 256)
        return {"jwk_alg": al, "jwk_strong": ok, "status": "valid", "task_id": wf}
    if wf == "sec-mtls-client-ca-audit":
        vc, hs = fields["verify_client"], fields["has_san"]
        if not _is_bool(vc) or not _is_bool(hs):
            return _fail(wf)
        return {"mtls_strict": vc and hs, "san_ok": hs, "status": "valid", "task_id": wf}
    if wf == "sec-ldap-ldaps-bind-audit":
        ur, ab = fields["uri"], fields["anon_bind"]
        if not _is_txt(ur) or not (ur.startswith("ldap://") or ur.startswith("ldaps://")) or not _is_bool(ab):
            return _fail(wf)
        to = ur.startswith("ldaps://")
        return {"ldap_safe": to and not ab, "status": "valid", "task_id": wf, "tls_ok": to}
    if wf == "sec-kerberos-krb5-conf-lint":
        ec, rd = fields["enctype"], fields["rdns"]
        if not _is_txt(ec) or not _is_bool(rd):
            return _fail(wf)
        wk = ec in _WEAK_ENC
        return {"krb_ok": (not wk) and (not rd), "status": "valid", "task_id": wf, "weak_enc": wk}
    if wf == "sec-grype-vex-suppression":
        cc, wc = _csv_items(fields["crit_cves"]), _csv_items(fields["waived_cves"])
        if not cc or not wc:
            return _fail(wf)
        un = len(set(cc) - set(wc))
        return {"status": "valid", "task_id": wf, "unwaived_crit": un, "vex_clean": un == 0}
    if wf == "sec-k8s-pss-restricted":
        nr, pe = fields["run_as_nonroot"], fields["priv_esc"]
        if not _is_bool(nr) or not _is_bool(pe):
            return _fail(wf)
        return {"nonroot_val": nr, "pss_ok": nr and not pe, "status": "valid", "task_id": wf}
    if wf == "sec-helm-chart-provenance":
        hp, av = fields["has_prov"], fields["api_ver"]
        if not _is_bool(hp) or not _is_txt(av) or av not in ("v1", "v2"):
            return _fail(wf)
        return {"chart_ok": hp and av == "v2", "helm_api": av, "status": "valid", "task_id": wf}
    if wf == "sec-graphql-introspect-audit":
        io, ip = fields["introspect_on"], fields["is_prod"]
        if not _is_bool(io) or not _is_bool(ip):
            return _fail(wf)
        rk = io and ip
        return {"expose_risk": rk, "gql_safe": not rk, "status": "valid", "task_id": wf}
    if wf == "sec-mta-sts-policy-audit":
        md, mm = fields["mode"], fields["mx_match"]
        if not _is_txt(md) or md not in _STS_MODES or not _is_bool(mm):
            return _fail(wf)
        enf = md == "enforce"
        return {"status": "valid", "sts_enforce": enf, "sts_ok": enf and mm, "task_id": wf}
    if wf == "sec-iptables-default-drop":
        ip, op = fields["input_pol"], _csv_items(fields["open_ports"])
        if not _is_txt(ip) or ip not in ("ACCEPT", "DROP", "REJECT") or not op:
            return _fail(wf)
        return {"default_drop": ip == "DROP", "port_cnt": len(op), "status": "valid", "task_id": wf}
    if wf == "sec-nftables-ruleset-lint":
        hk, hs = fields["hook"], fields["has_state"]
        if not _is_txt(hk) or hk not in ("input", "forward", "output") or not _is_bool(hs):
            return _fail(wf)
        return {"hook_val": hk, "nft_ok": hs, "status": "valid", "task_id": wf}
    if wf == "sec-incident-ioc-extract":
        ri = _csv_items(fields["raw_iocs"])
        if not ri:
            return _fail(wf)
        df = all("[.]" in x for x in ri)
        return {"defanged_ok": df, "ioc_cnt": len(ri), "status": "valid", "task_id": wf}
    if wf == "sec-hipaa-phi-log-scan":
        lf = _csv_items(fields["log_fields"])
        if not lf:
            return _fail(wf)
        hits = len(set(lf) & _PHI_KEYS)
        return {"log_clean": hits == 0, "phi_hits": hits, "status": "valid", "task_id": wf}
    if wf == "sec-nginx-sec-directives":
        st, mb = fields["server_tokens"], fields["max_body_mb"]
        if not _is_bool(st) or not _is_int(mb) or mb <= 0:
            return _fail(wf)
        return {"body_ok": mb <= 10, "status": "valid", "task_id": wf, "tokens_off": not st}

    return _fail(wf, "bad_shape")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    try:
        if len(args) >= 2 and args[0] == "--input":
            raw = Path(args[1]).read_text(encoding="utf-8")
        elif len(args) == 1 and args[0] != "-":
            raw = Path(args[0]).read_text(encoding="utf-8")
        else:
            raw = sys.stdin.read()
        if not raw.strip():
            raise ValueError("FIX: empty input")
        data = json.loads(raw)
        if not isinstance(data, dict) or not data:
            raise ValueError("FIX: input must be a non-empty JSON object")
        res = render_payload(data)
    except Exception as exc:
        msg = str(exc)
        if not msg.startswith("FIX:"):
            msg = f"FIX: invalid JSON input ({msg})"
        print(msg, file=sys.stderr)
        return 1
    print(json.dumps(res, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
