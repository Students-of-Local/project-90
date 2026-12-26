#!/usr/bin/env python3
"""Independent clean-room verifier for n92-cloud-sec-01 (zero AST dups with render.py)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_TO_WF: dict[str, str] = {
    "Kubernetes ClusterRole YAML to escalation-verb & wildcard audit": "sec-k8s-rbac-clusterrole-audit",
    "Kubernetes Pod & ServiceAccount YAML to token automount audit": "sec-k8s-serviceaccount-token",
    "MySQL SHOW GRANTS dump to wildcard-host & admin grant report": "sec-mysql-user-priv-audit",
    "Cloud KMS key inventory JSON to disabled/pending-delete audit": "sec-kms-alias-key-usage",
    "Domain HSTS header & subdomain DNS to preload eligibility JSON": "sec-hsts-preload-eligibility",
    "SealedSecret & ExternalSecret YAML to scope & leak audit": "sec-k8s-sealed-secret-lint",
    "OIDC JWKS endpoint JSON to key-ID, alg & strength audit": "sec-jwks-key-rotation-audit",
    "Nginx/Envoy mTLS config to client-CA & SAN enforcement audit": "sec-mtls-client-ca-audit",
    "LDAP/AD client config to plaintext ldap:// & bind audit": "sec-ldap-ldaps-bind-audit",
    "Linux /etc/krb5.conf INI to weak-enctype & rdns audit": "sec-kerberos-krb5-conf-lint",
    "Grype CVE JSON + OpenVEX doc to unwaived critical queue": "sec-grype-vex-suppression",
    "Kubernetes Workload YAML to PSS Restricted profile diff": "sec-k8s-pss-restricted",
    "Helm Chart.yaml + provenance metadata to sig & API audit": "sec-helm-chart-provenance",
    "GraphQL server config + SDL to introspection & auth audit": "sec-graphql-introspect-audit",
    "MTA-STS DNS TXT + policy file to enforce & MX match audit": "sec-mta-sts-policy-audit",
    "Linux iptables-save dump to default policy & open-port audit": "sec-iptables-default-drop",
    "Linux /etc/nftables.conf to chain hook, bogon & state audit": "sec-nftables-ruleset-lint",
    "Incident report & proxy dump to defanged canonical IOC JSON": "sec-incident-ioc-extract",
    "Application HTTP/JSON logs to leaked PHI & MRN detection": "sec-hipaa-phi-log-scan",
    "Nginx server config to tokens, body-size & header inheritance": "sec-nginx-sec-directives"
}

WF_REQ: dict[str, tuple[str, ...]] = {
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

_HEAD_RX = re.compile(r"^(?:Subject:|Ticket:|Work Request:|Example Intake:|Memo\s*-)\s*(.+)$")
_INT_RX = re.compile(r"^-?[0-9]+$")
_DT_RX = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")


def _strict_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)


def _split_records(val: Any, width: int) -> list[tuple[str, ...]] | None:
    if type(val) is not str or not val.strip() or _has_ctrl(val):
        return None
    acc: list[tuple[str, ...]] = []
    for seg in val.split("|"):
        item = seg.strip()
        if not item:
            return None
        toks = [z.strip() for z in item.split(":")]
        if len(toks) != width or any(not z for z in toks):
            return None
        acc.append(tuple(toks))
    return acc if acc else None


def _split_csv(val: Any) -> list[str] | None:
    if type(val) is not str or not val.strip() or _has_ctrl(val):
        return None
    items = [z.strip() for z in val.split(",")]
    if not items or any(not z for z in items):
        return None
    return items


def _to_ordinal(val: Any) -> int | None:
    if type(val) is not str or _has_ctrl(val):
        return None
    m = _DT_RX.fullmatch(val.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _parse_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        hm = _HEAD_RX.match(line)
        if hm:
            if not header_seen:
                wf = TITLE_TO_WF.get(hm.group(1).strip())
                header_seen = True
            continue
        if not header_seen:
            continue
        if line.startswith("- ") and ":" in line[2:]:
            k, rv = line[2:].split(":", 1)
            k = k.strip()
            v = rv.strip()
            if not k:
                continue
            if v == "":
                bullets[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                bullets[k] = v[1:-1]
            elif v in ("true", "false"):
                bullets[k] = (v == "true")
            elif v == "null":
                bullets[k] = None
            elif _INT_RX.fullmatch(v):
                bullets[k] = int(v)
            else:
                bullets[k] = v
    return wf, bullets


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


_PHI_SET = frozenset(("mrn", "ssn", "dob", "patient_name"))
_OLD_ENC = frozenset(("rc4-hmac", "des-cbc-crc", "des3-cbc-sha1"))
_KEY_ST = frozenset(("Enabled", "Disabled", "PendingDeletion"))
_STS_SET = frozenset(("enforce", "testing", "none"))


def _verify_compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in WF_REQ:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    need = WF_REQ[wf]
    if any(k not in need for k in f):
        return _inv(wf)
    miss = sorted(k for k in need if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "sec-k8s-rbac-clusterrole-audit":
        vs = _split_csv(f["verbs"])
        if not vs:
            return _inv(wf)
        return {"has_wildcard": "*" in vs, "status": "valid", "task_id": wf, "verb_cnt": len(vs)}
    if wf == "sec-k8s-serviceaccount-token":
        am = f["automount"]
        if type(am) is not bool:
            return _inv(wf)
        return {"auto_val": am, "status": "valid", "task_id": wf, "token_exposed": am}
    if wf == "sec-mysql-user-priv-audit":
        hs, gs = f["host"], _split_csv(f["grants"])
        if type(hs) is not str or not hs.strip() or _has_ctrl(hs) or not gs:
            return _inv(wf)
        return {"grant_cnt": len(gs), "status": "valid", "task_id": wf, "wild_host": hs == "%"}
    if wf == "sec-kms-alias-key-usage":
        ks = f["key_state"]
        if type(ks) is not str or ks not in _KEY_ST:
            return _inv(wf)
        return {"kms_active": ks == "Enabled", "state_val": ks, "status": "valid", "task_id": wf}
    if wf == "sec-hsts-preload-eligibility":
        ma, is_ = f["max_age"], f["include_sub"]
        if type(ma) is not int or ma < 0 or type(is_) is not bool:
            return _inv(wf)
        ao = ma >= 31536000
        return {"age_ok": ao, "preload_ok": ao and is_, "status": "valid", "task_id": wf}
    if wf == "sec-k8s-sealed-secret-lint":
        sc, en = f["scope"], f["encrypted"]
        if type(sc) is not str or sc not in ("strict", "namespace-wide", "cluster-wide") or type(en) is not bool:
            return _inv(wf)
        return {"scope_val": sc, "secret_ok": sc == "strict" and en, "status": "valid", "task_id": wf}
    if wf == "sec-jwks-key-rotation-audit":
        al, bt = f["alg"], f["bits"]
        if type(al) is not str or not al.strip() or _has_ctrl(al) or type(bt) is not int or bt <= 0:
            return _inv(wf)
        ok = (al == "RS256" and bt >= 2048) or (al in ("ES256", "EdDSA") and bt >= 256)
        return {"jwk_alg": al, "jwk_strong": ok, "status": "valid", "task_id": wf}
    if wf == "sec-mtls-client-ca-audit":
        vc, hs = f["verify_client"], f["has_san"]
        if type(vc) is not bool or type(hs) is not bool:
            return _inv(wf)
        return {"mtls_strict": vc and hs, "san_ok": hs, "status": "valid", "task_id": wf}
    if wf == "sec-ldap-ldaps-bind-audit":
        ur, ab = f["uri"], f["anon_bind"]
        if type(ur) is not str or not (ur.startswith("ldap://") or ur.startswith("ldaps://")) or _has_ctrl(ur) or type(ab) is not bool:
            return _inv(wf)
        to = ur.startswith("ldaps://")
        return {"ldap_safe": to and not ab, "status": "valid", "task_id": wf, "tls_ok": to}
    if wf == "sec-kerberos-krb5-conf-lint":
        ec, rd = f["enctype"], f["rdns"]
        if type(ec) is not str or not ec.strip() or _has_ctrl(ec) or type(rd) is not bool:
            return _inv(wf)
        wk = ec in _OLD_ENC
        return {"krb_ok": (not wk) and (not rd), "status": "valid", "task_id": wf, "weak_enc": wk}
    if wf == "sec-grype-vex-suppression":
        cc, wc = _split_csv(f["crit_cves"]), _split_csv(f["waived_cves"])
        if not cc or not wc:
            return _inv(wf)
        un = len(set(cc) - set(wc))
        return {"status": "valid", "task_id": wf, "unwaived_crit": un, "vex_clean": un == 0}
    if wf == "sec-k8s-pss-restricted":
        nr, pe = f["run_as_nonroot"], f["priv_esc"]
        if type(nr) is not bool or type(pe) is not bool:
            return _inv(wf)
        return {"nonroot_val": nr, "pss_ok": nr and not pe, "status": "valid", "task_id": wf}
    if wf == "sec-helm-chart-provenance":
        hp, av = f["has_prov"], f["api_ver"]
        if type(hp) is not bool or type(av) is not str or av not in ("v1", "v2"):
            return _inv(wf)
        return {"chart_ok": hp and av == "v2", "helm_api": av, "status": "valid", "task_id": wf}
    if wf == "sec-graphql-introspect-audit":
        io, ip = f["introspect_on"], f["is_prod"]
        if type(io) is not bool or type(ip) is not bool:
            return _inv(wf)
        rk = io and ip
        return {"expose_risk": rk, "gql_safe": not rk, "status": "valid", "task_id": wf}
    if wf == "sec-mta-sts-policy-audit":
        md, mm = f["mode"], f["mx_match"]
        if type(md) is not str or md not in _STS_SET or type(mm) is not bool:
            return _inv(wf)
        ef = md == "enforce"
        return {"status": "valid", "sts_enforce": ef, "sts_ok": ef and mm, "task_id": wf}
    if wf == "sec-iptables-default-drop":
        ip, op = f["input_pol"], _split_csv(f["open_ports"])
        if type(ip) is not str or ip not in ("ACCEPT", "DROP", "REJECT") or not op:
            return _inv(wf)
        return {"default_drop": ip == "DROP", "port_cnt": len(op), "status": "valid", "task_id": wf}
    if wf == "sec-nftables-ruleset-lint":
        hk, hs = f["hook"], f["has_state"]
        if type(hk) is not str or hk not in ("input", "forward", "output") or type(hs) is not bool:
            return _inv(wf)
        return {"hook_val": hk, "nft_ok": hs, "status": "valid", "task_id": wf}
    if wf == "sec-incident-ioc-extract":
        ri = _split_csv(f["raw_iocs"])
        if not ri:
            return _inv(wf)
        df = all("[.]" in x for x in ri)
        return {"defanged_ok": df, "ioc_cnt": len(ri), "status": "valid", "task_id": wf}
    if wf == "sec-hipaa-phi-log-scan":
        lf = _split_csv(f["log_fields"])
        if not lf:
            return _inv(wf)
        ht = len(set(lf) & _PHI_SET)
        return {"log_clean": ht == 0, "phi_hits": ht, "status": "valid", "task_id": wf}
    if wf == "sec-nginx-sec-directives":
        st, mb = f["server_tokens"], f["max_body_mb"]
        if type(st) is not bool or type(mb) is not int or mb <= 0:
            return _inv(wf)
        return {"body_ok": mb <= 10, "status": "valid", "task_id": wf, "tokens_off": not st}

    return _inv(wf, "bad_shape")


def _extract_input(case: Any) -> str:
    if isinstance(case, dict):
        return str(case.get("input", ""))
    return str(case or "")


def _format_pkeys(bullets: dict[str, Any]) -> str:
    return ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets))


def check_runtime(case: Any, output_text: str) -> list[str]:
    try:
        obj = json.loads(output_text)
    except Exception:
        return ["FIX: Output is not valid JSON. Emit one minified JSON object starting with { and ending with }."]
    if not isinstance(obj, dict) or not obj:
        return ["FIX: Output must be a non-empty JSON object matching SKILL.md."]
    memo = _extract_input(case)
    wf_exp, bullets = _parse_memo(memo)
    if wf_exp is None:
        return ["FIX: Memo header did not match any known workflow title."]

    if "workflow" in obj or "fields" in obj:
        if set(obj.keys()) != {"workflow", "fields"}:
            return ["FIX: Emit ONLY the two keys workflow and fields."]
        wf = obj.get("workflow")
        f = obj.get("fields")
        if wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if not isinstance(f, dict):
            return ["FIX: fields must be a JSON object."]
        extras = sorted(k for k in f if k not in bullets)
        if extras:
            return [
                f"FIX: EXTRA HALLUCINATED KEY! Remove {extras}. "
                f"Emit ONLY bullet key(s): [{_format_pkeys(bullets)}] verbatim."
            ]
        missing = sorted(k for k in bullets if k not in f)
        if missing:
            return [
                f"FIX: Missing bullet key(s): {missing}. "
                f"Emit ALL bullet key(s): [{_format_pkeys(bullets)}] verbatim "
                "(str -> ONE pair of JSON quotes even if digits-only, int -> bare number, bool -> true/false)."
            ]
        for k in sorted(bullets):
            if not _strict_equal(f[k], bullets[k]):
                if type(bullets[k]) is str:
                    return [
                        f"FIX: Wrong string value for key '{k}'. Copy the EXACT characters inside quotes verbatim "
                        "(do NOT split on :, |, or ,, keep punctuation unchanged, ONE pair of JSON quotes only)."
                    ]
                return [
                    f"FIX: Wrong value or JSON type for key '{k}'. "
                    f"Expected {type(bullets[k]).__name__} matching bullet literally (bare JSON number or true/false, NO quotes)."
                ]
        return []

    if "status" in obj and "task_id" in obj:
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        expected = _verify_compute(wf_exp, bullets)
        if not _strict_equal(obj, expected):
            return [
                f"FIX: Do NOT compute, rename, or add extra keys. "
                f"Emit extraction JSON with ONLY bullet key(s): [{_format_pkeys(bullets)}] verbatim."
            ]
        return []

    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case, output_text)
    if rt_errs:
        return rt_errs
    if not isinstance(case, dict):
        return ["FIX: case must be a dict."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: case.expected missing."]
    obj = json.loads(output_text)
    if "workflow" in obj and "fields" in obj:
        computed = _verify_compute(obj["workflow"], obj["fields"])
    else:
        computed = obj
    if not _strict_equal(computed, expected):
        return [f"FIX: Computed result mismatch: got {computed!r}, expected {expected!r}."]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", default="")
    ap.add_argument("--output", default="")
    args = ap.parse_args(argv)
    phase = args.mode or args.phase or "grade"
    out = Path(args.output).read_text(encoding="utf-8") if args.output else sys.stdin.read()
    case_obj: Any = json.loads(Path(args.case).read_text(encoding="utf-8")) if args.case else {}
    errs = check_runtime(case_obj, out) if phase == "runtime" else check_grade(case_obj, out)
    if errs:
        for e in errs:
            print(e, file=sys.stderr)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
