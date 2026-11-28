#!/usr/bin/env python3
"""Deterministic tool functions exposed to <=3B models in the `tool_augmented` arm for invoice-extract."""
from __future__ import annotations

import json
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from p90.runner import run_checker  # noqa: E402


def _dec(val: Any, name: str) -> Decimal:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{name} must be a number, got {val!r}")
    try:
        return Decimal(str(val))
    except InvalidOperation as exc:
        raise ValueError(f"{name} is not a valid decimal: {val!r}") from exc


def _r2(d: Decimal) -> float:
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def calculate_invoice_math(args: dict[str, Any], _context: dict[str, Any]) -> dict[str, Any]:
    """Compute exact cent-rounded line totals, subtotal, and grand total using Decimal arithmetic."""
    items = args.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("items must be a non-empty list of {qty, unit_price} objects.")
    tax = _dec(args.get("tax", 0.0), "tax")
    discount = _dec(args.get("discount", 0.0), "discount")

    computed_lines: list[float] = []
    subtotal = Decimal("0.00")
    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            raise ValueError(f"items[{idx}] must be an object.")
        qty = _dec(it.get("qty"), f"items[{idx}].qty")
        unit = _dec(it.get("unit_price"), f"items[{idx}].unit_price")
        lt = (qty * unit).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        computed_lines.append(float(lt))
        subtotal += lt

    total = subtotal + tax - discount
    return {
        "line_totals": computed_lines,
        "subtotal": _r2(subtotal),
        "tax": _r2(tax),
        "discount": _r2(discount),
        "total": _r2(total),
    }


def validate_invoice_json(args: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Validate candidate invoice JSON with Layer 1 runtime checker (zero ground-truth access)."""
    candidate = args.get("invoice")
    if not isinstance(candidate, dict):
        raise ValueError("`invoice` argument must be a JSON object.")
    runtime_payload = {"id": context.get("id", "tool"), "input": context.get("input", "")}
    checker_path = ROOT / "skills" / "invoice-extract" / "scripts" / "check.py"
    chk = run_checker(checker_path, "runtime", runtime_payload, json.dumps(candidate, ensure_ascii=False))
    return {"valid": chk.passed, "diagnostics": chk.output}


TOOLS = {
    "calculate_invoice_math": calculate_invoice_math,
    "validate_invoice_json": validate_invoice_json,
}


def dispatch(tool_name: str, args: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    if tool_name not in TOOLS:
        raise KeyError(f"Unknown tool: {tool_name!r}")
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    return TOOLS[tool_name](args, context)
