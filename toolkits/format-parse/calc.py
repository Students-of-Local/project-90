#!/usr/bin/env python3
"""Deterministic calculator toolkit: format-parse (19 operations).

Single module exposing one function per operation + detector-first dispatch().
No model calls; never reads ground-truth 'expected'.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from toolkits._base import dispatch_toolkit_op, toolkit_cli  # noqa: E402

TOOLKIT_ID = "format-parse"
_OPS_DIR = Path(__file__).resolve().parent / "_ops"


def _load_op(op_name: str) -> Any:
    mod_name = f"p90_tk_op_{TOOLKIT_ID.replace('-', '_')}_{op_name}"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, _OPS_DIR / f"{op_name}.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def ipv6_canonical(args: dict[str, Any]) -> str:
    """Operation 'ipv6_canonical' (family: ipv6-canonical-text). Deterministic pure-code solver."""
    return _load_op("ipv6_canonical").solve(args)

def cidr_subnet_calc(args: dict[str, Any]) -> str:
    """Operation 'cidr_subnet_calc' (family: cidr-subnet-calc). Deterministic pure-code solver."""
    return _load_op("cidr_subnet_calc").solve(args)

def url_normalize(args: dict[str, Any]) -> str:
    """Operation 'url_normalize' (family: url-normalize). Deterministic pure-code solver."""
    return _load_op("url_normalize").solve(args)

def url_reference_resolve(args: dict[str, Any]) -> str:
    """Operation 'url_reference_resolve' (family: url-reference-resolve). Deterministic pure-code solver."""
    return _load_op("url_reference_resolve").solve(args)

def uuid_inspect(args: dict[str, Any]) -> str:
    """Operation 'uuid_inspect' (family: uuid-inspect). Deterministic pure-code solver."""
    return _load_op("uuid_inspect").solve(args)

def mac_eui48_normalize(args: dict[str, Any]) -> str:
    """Operation 'mac_eui48_normalize' (family: mac-eui48-normalize). Deterministic pure-code solver."""
    return _load_op("mac_eui48_normalize").solve(args)

def idna_to_ascii(args: dict[str, Any]) -> str:
    """Operation 'idna_to_ascii' (family: idna-to-ascii). Deterministic pure-code solver."""
    return _load_op("idna_to_ascii").solve(args)

def bcp47_canonicalize(args: dict[str, Any]) -> str:
    """Operation 'bcp47_canonicalize' (family: bcp47-tag-canonicalize). Deterministic pure-code solver."""
    return _load_op("bcp47_canonicalize").solve(args)

def jwt_decode_claims(args: dict[str, Any]) -> str:
    """Operation 'jwt_decode_claims' (family: jwt-decode-claims). Deterministic pure-code solver."""
    return _load_op("jwt_decode_claims").solve(args)

def json_schema_validate(args: dict[str, Any]) -> str:
    """Operation 'json_schema_validate' (family: json-schema-validate-report). Deterministic pure-code solver."""
    return _load_op("json_schema_validate").solve(args)

def json_patch_diff(args: dict[str, Any]) -> str:
    """Operation 'json_patch_diff' (family: json-patch-diff). Deterministic pure-code solver."""
    return _load_op("json_patch_diff").solve(args)

def json_merge_patch(args: dict[str, Any]) -> str:
    """Operation 'json_merge_patch' (family: json-merge-patch). Deterministic pure-code solver."""
    return _load_op("json_merge_patch").solve(args)

def semver_sort(args: dict[str, Any]) -> str:
    """Operation 'semver_sort' (family: semver-precedence-sort). Deterministic pure-code solver."""
    return _load_op("semver_sort").solve(args)

def csv_rfc4180_serialize(args: dict[str, Any]) -> str:
    """Operation 'csv_rfc4180_serialize' (family: csv-rfc4180-serialize). Deterministic pure-code solver."""
    return _load_op("csv_rfc4180_serialize").solve(args)

def css_color_convert(args: dict[str, Any]) -> str:
    """Operation 'css_color_convert' (family: css-color-convert). Deterministic pure-code solver."""
    return _load_op("css_color_convert").solve(args)

def iso6709_coord_convert(args: dict[str, Any]) -> str:
    """Operation 'iso6709_coord_convert' (family: iso6709-coord-convert). Deterministic pure-code solver."""
    return _load_op("iso6709_coord_convert").solve(args)

def git_branch_slug(args: dict[str, Any]) -> str:
    """Operation 'git_branch_slug' (family: branch-name-gen). Deterministic pure-code solver."""
    return _load_op("git_branch_slug").solve(args)

def markdown_toc_gen(args: dict[str, Any]) -> str:
    """Operation 'markdown_toc_gen' (family: markdown-toc-gen). Deterministic pure-code solver."""
    return _load_op("markdown_toc_gen").solve(args)

def config_migrate(args: dict[str, Any]) -> str:
    """Operation 'config_migrate' (family: config-migrate). Deterministic pure-code solver."""
    return _load_op("config_migrate").solve(args)

OPS: dict[str, Callable[[dict[str, Any]], str]] = {
    "ipv6_canonical": ipv6_canonical,
    "cidr_subnet_calc": cidr_subnet_calc,
    "url_normalize": url_normalize,
    "url_reference_resolve": url_reference_resolve,
    "uuid_inspect": uuid_inspect,
    "mac_eui48_normalize": mac_eui48_normalize,
    "idna_to_ascii": idna_to_ascii,
    "bcp47_canonicalize": bcp47_canonicalize,
    "jwt_decode_claims": jwt_decode_claims,
    "json_schema_validate": json_schema_validate,
    "json_patch_diff": json_patch_diff,
    "json_merge_patch": json_merge_patch,
    "semver_sort": semver_sort,
    "csv_rfc4180_serialize": csv_rfc4180_serialize,
    "css_color_convert": css_color_convert,
    "iso6709_coord_convert": iso6709_coord_convert,
    "git_branch_slug": git_branch_slug,
    "markdown_toc_gen": markdown_toc_gen,
    "config_migrate": config_migrate,
}


def dispatch(op_name: str, args: dict[str, Any]) -> str:
    """Detector-first dispatch: checks required_inputs first, then runs pure-code op."""
    return dispatch_toolkit_op(TOOLKIT_ID, op_name, args, OPS)


if __name__ == "__main__":
    sys.exit(toolkit_cli(TOOLKIT_ID, OPS))
