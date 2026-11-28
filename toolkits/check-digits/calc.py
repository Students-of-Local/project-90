#!/usr/bin/env python3
"""Deterministic calculator toolkit: check-digits (10 operations).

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

TOOLKIT_ID = "check-digits"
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


def gtin_check(args: dict[str, Any]) -> str:
    """Operation 'gtin_check' (family: gtin-check-digit). Deterministic pure-code solver."""
    return _load_op("gtin_check").solve(args)

def iban_validate(args: dict[str, Any]) -> str:
    """Operation 'iban_validate' (family: iban-normalize-validate). Deterministic pure-code solver."""
    return _load_op("iban_validate").solve(args)

def isbn_convert(args: dict[str, Any]) -> str:
    """Operation 'isbn_convert' (family: isbn-10-13-convert). Deterministic pure-code solver."""
    return _load_op("isbn_convert").solve(args)

def issn_check(args: dict[str, Any]) -> str:
    """Operation 'issn_check' (family: issn-check-digit). Deterministic pure-code solver."""
    return _load_op("issn_check").solve(args)

def isin_check(args: dict[str, Any]) -> str:
    """Operation 'isin_check' (family: isin-check-digit). Deterministic pure-code solver."""
    return _load_op("isin_check").solve(args)

def lei_validate(args: dict[str, Any]) -> str:
    """Operation 'lei_validate' (family: lei-validate-extract). Deterministic pure-code solver."""
    return _load_op("lei_validate").solve(args)

def vin_check(args: dict[str, Any]) -> str:
    """Operation 'vin_check' (family: vin-check-digit). Deterministic pure-code solver."""
    return _load_op("vin_check").solve(args)

def npi_check(args: dict[str, Any]) -> str:
    """Operation 'npi_check' (family: npi-check-digit). Deterministic pure-code solver."""
    return _load_op("npi_check").solve(args)

def pan_luhn_mask(args: dict[str, Any]) -> str:
    """Operation 'pan_luhn_mask' (family: pan-luhn-validate-mask). Deterministic pure-code solver."""
    return _load_op("pan_luhn_mask").solve(args)

def mrz_check(args: dict[str, Any]) -> str:
    """Operation 'mrz_check' (family: icao9303-mrz-check). Deterministic pure-code solver."""
    return _load_op("mrz_check").solve(args)

OPS: dict[str, Callable[[dict[str, Any]], str]] = {
    "gtin_check": gtin_check,
    "iban_validate": iban_validate,
    "isbn_convert": isbn_convert,
    "issn_check": issn_check,
    "isin_check": isin_check,
    "lei_validate": lei_validate,
    "vin_check": vin_check,
    "npi_check": npi_check,
    "pan_luhn_mask": pan_luhn_mask,
    "mrz_check": mrz_check,
}


def dispatch(op_name: str, args: dict[str, Any]) -> str:
    """Detector-first dispatch: checks required_inputs first, then runs pure-code op."""
    return dispatch_toolkit_op(TOOLKIT_ID, op_name, args, OPS)


if __name__ == "__main__":
    sys.exit(toolkit_cli(TOOLKIT_ID, OPS))
