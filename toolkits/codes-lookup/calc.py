#!/usr/bin/env python3
"""Deterministic calculator toolkit: codes-lookup (6 operations).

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

TOOLKIT_ID = "codes-lookup"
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


def ndc_10_to_11(args: dict[str, Any]) -> str:
    """Operation 'ndc_10_to_11' (family: ndc-10-to-11). Deterministic pure-code solver."""
    return _load_op("ndc_10_to_11").solve(args)

def icd10cm_validate(args: dict[str, Any]) -> str:
    """Operation 'icd10cm_validate' (family: icd10cm-code-validate). Deterministic pure-code solver."""
    return _load_op("icd10cm_validate").solve(args)

def hts_format_lookup(args: dict[str, Any]) -> str:
    """Operation 'hts_format_lookup' (family: hts-code-format-lookup). Deterministic pure-code solver."""
    return _load_op("hts_format_lookup").solve(args)

def hazmat_hmt_lookup(args: dict[str, Any]) -> str:
    """Operation 'hazmat_hmt_lookup' (family: hazmat-hmt-lookup). Deterministic pure-code solver."""
    return _load_op("hazmat_hmt_lookup").solve(args)

def nutrition_label_round(args: dict[str, Any]) -> str:
    """Operation 'nutrition_label_round' (family: nutrition-label-rounding). Deterministic pure-code solver."""
    return _load_op("nutrition_label_round").solve(args)

def budget_variance(args: dict[str, Any]) -> str:
    """Operation 'budget_variance' (family: budget-variance). Deterministic pure-code solver."""
    return _load_op("budget_variance").solve(args)

OPS: dict[str, Callable[[dict[str, Any]], str]] = {
    "ndc_10_to_11": ndc_10_to_11,
    "icd10cm_validate": icd10cm_validate,
    "hts_format_lookup": hts_format_lookup,
    "hazmat_hmt_lookup": hazmat_hmt_lookup,
    "nutrition_label_round": nutrition_label_round,
    "budget_variance": budget_variance,
}


def dispatch(op_name: str, args: dict[str, Any]) -> str:
    """Detector-first dispatch: checks required_inputs first, then runs pure-code op."""
    return dispatch_toolkit_op(TOOLKIT_ID, op_name, args, OPS)


if __name__ == "__main__":
    sys.exit(toolkit_cli(TOOLKIT_ID, OPS))
