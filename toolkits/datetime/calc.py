#!/usr/bin/env python3
"""Deterministic calculator toolkit: datetime (5 operations).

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

TOOLKIT_ID = "datetime"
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


def iso_week_date(args: dict[str, Any]) -> str:
    """Operation 'iso_week_date' (family: iso-week-date). Deterministic pure-code solver."""
    return _load_op("iso_week_date").solve(args)

def tz_to_rfc3339_utc(args: dict[str, Any]) -> str:
    """Operation 'tz_to_rfc3339_utc' (family: tz-to-rfc3339-utc). Deterministic pure-code solver."""
    return _load_op("tz_to_rfc3339_utc").solve(args)

def http_date_imf_fixdate(args: dict[str, Any]) -> str:
    """Operation 'http_date_imf_fixdate' (family: http-date-imf-fixdate). Deterministic pure-code solver."""
    return _load_op("http_date_imf_fixdate").solve(args)

def rfc3339_validate_repair(args: dict[str, Any]) -> str:
    """Operation 'rfc3339_validate_repair' (family: rfc3339-validate-repair). Deterministic pure-code solver."""
    return _load_op("rfc3339_validate_repair").solve(args)

def ics_rrule_expand(args: dict[str, Any]) -> str:
    """Operation 'ics_rrule_expand' (family: ics-rrule-expand). Deterministic pure-code solver."""
    return _load_op("ics_rrule_expand").solve(args)

OPS: dict[str, Callable[[dict[str, Any]], str]] = {
    "iso_week_date": iso_week_date,
    "tz_to_rfc3339_utc": tz_to_rfc3339_utc,
    "http_date_imf_fixdate": http_date_imf_fixdate,
    "rfc3339_validate_repair": rfc3339_validate_repair,
    "ics_rrule_expand": ics_rrule_expand,
}


def dispatch(op_name: str, args: dict[str, Any]) -> str:
    """Detector-first dispatch: checks required_inputs first, then runs pure-code op."""
    return dispatch_toolkit_op(TOOLKIT_ID, op_name, args, OPS)


if __name__ == "__main__":
    sys.exit(toolkit_cli(TOOLKIT_ID, OPS))
