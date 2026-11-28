"""Shared toolkit registry, detector-first dispatch, and unified checker bridge for Project 90 toolkits."""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._detector import run_detector  # noqa: E402

# Canonical mapping: toolkit_id -> {op_name: family_id}
TOOLKIT_SPEC: dict[str, dict[str, str]] = {
    "check-digits": {
        "gtin_check": "gtin-check-digit",
        "iban_validate": "iban-normalize-validate",
        "isbn_convert": "isbn-10-13-convert",
        "issn_check": "issn-check-digit",
        "isin_check": "isin-check-digit",
        "lei_validate": "lei-validate-extract",
        "vin_check": "vin-check-digit",
        "npi_check": "npi-check-digit",
        "pan_luhn_mask": "pan-luhn-validate-mask",
        "mrz_check": "icao9303-mrz-check",
    },
    "datetime": {
        "iso_week_date": "iso-week-date",
        "tz_to_rfc3339_utc": "tz-to-rfc3339-utc",
        "http_date_imf_fixdate": "http-date-imf-fixdate",
        "rfc3339_validate_repair": "rfc3339-validate-repair",
        "ics_rrule_expand": "ics-rrule-expand",
    },
    "format-parse": {
        "ipv6_canonical": "ipv6-canonical-text",
        "cidr_subnet_calc": "cidr-subnet-calc",
        "url_normalize": "url-normalize",
        "url_reference_resolve": "url-reference-resolve",
        "uuid_inspect": "uuid-inspect",
        "mac_eui48_normalize": "mac-eui48-normalize",
        "idna_to_ascii": "idna-to-ascii",
        "bcp47_canonicalize": "bcp47-tag-canonicalize",
        "jwt_decode_claims": "jwt-decode-claims",
        "json_schema_validate": "json-schema-validate-report",
        "json_patch_diff": "json-patch-diff",
        "json_merge_patch": "json-merge-patch",
        "semver_sort": "semver-precedence-sort",
        "csv_rfc4180_serialize": "csv-rfc4180-serialize",
        "css_color_convert": "css-color-convert",
        "iso6709_coord_convert": "iso6709-coord-convert",
        "git_branch_slug": "branch-name-gen",
        "markdown_toc_gen": "markdown-toc-gen",
        "config_migrate": "config-migrate",
    },
    "codes-lookup": {
        "ndc_10_to_11": "ndc-10-to-11",
        "icd10cm_validate": "icd10cm-code-validate",
        "hts_format_lookup": "hts-code-format-lookup",
        "hazmat_hmt_lookup": "hazmat-hmt-lookup",
        "nutrition_label_round": "nutrition-label-rounding",
        "budget_variance": "budget-variance",
    },
}

FAMILY_TO_TOOLKIT: dict[str, tuple[str, str]] = {
    fid: (tk, op)
    for tk, ops in TOOLKIT_SPEC.items()
    for op, fid in ops.items()
}


def load_family_checker(family_id: str) -> Any:
    path = REPO_ROOT / "families" / family_id / "check.py"
    mod_name = f"p90_tk_chk_{family_id.replace('-', '_')}"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def dispatch_toolkit_op(
    toolkit_id: str,
    op_name: str,
    args: dict[str, Any],
    ops_impl: dict[str, Callable[[dict[str, Any]], str]],
) -> str:
    """Detector-first execution for any toolkit operation."""
    if op_name not in ops_impl:
        raise KeyError(f"Unknown operation {op_name!r} for toolkit {toolkit_id!r}")
    family_id = TOOLKIT_SPEC[toolkit_id][op_name]
    chk = load_family_checker(family_id)
    sb = run_detector(family_id, args, list(chk.REQUIRED_INPUTS))
    if sb is not None:
        return json.dumps(sb, ensure_ascii=False, sort_keys=True)
    return ops_impl[op_name](args)


def toolkit_cli(toolkit_id: str, ops_impl: dict[str, Callable[[dict[str, Any]], str]], argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=f"Project 90 deterministic calculator toolkit: {toolkit_id}")
    ap.add_argument("--op", choices=sorted(ops_impl.keys()), help="Operation to execute")
    ap.add_argument("--args", help="JSON string of arguments")
    ap.add_argument("--call", help="JSON string {'op': ..., 'args': {...}}")
    ap.add_argument("--list-ops", action="store_true")
    ns = ap.parse_args(argv)
    if ns.list_ops:
        print(json.dumps(sorted(ops_impl.keys())))
        return 0
    if ns.call:
        payload = json.loads(ns.call)
        op, args = payload["op"], payload["args"]
    else:
        if not ns.op or ns.args is None:
            ap.error("Provide either --call '{...}' or both --op and --args")
        op, args = ns.op, json.loads(ns.args)
    print(dispatch_toolkit_op(toolkit_id, op, args, ops_impl))
    return 0


def toolkit_check_cli(toolkit_id: str, argv: list[str] | None = None) -> int:
    """Verify toolkit output for an operation against ground truth using the family checker."""
    ap = argparse.ArgumentParser(description=f"Deterministic checker for toolkit {toolkit_id}")
    ap.add_argument("phase", choices=["runtime", "grade", "classify"])
    ap.add_argument("--op", required=True, choices=sorted(TOOLKIT_SPEC[toolkit_id].keys()))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    ns = ap.parse_args(argv)
    fid = TOOLKIT_SPEC[toolkit_id][ns.op]
    chk = load_family_checker(fid)
    case = json.loads(Path(ns.case).read_text(encoding="utf-8"))
    output = Path(ns.output).read_text(encoding="utf-8")
    if ns.phase == "classify":
        cls = chk.classify(case, output)
        print(cls)
        return 0 if cls in {"pass", "pass_sendback"} else 1
    issues = chk.check_runtime(case["input"], output) if ns.phase == "runtime" else chk.check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0
