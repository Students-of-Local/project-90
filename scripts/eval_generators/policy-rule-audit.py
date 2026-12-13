#!/usr/bin/env python3
"""Deterministic heldout generator for the policy-rule-audit Project 90 skill.

Each case is a record set plus a list of rule specs written in a small internal DSL of
tuples. The generator renders the rule expressions as text and computes `expected` from
the same specs with its own evaluator (skip, pass, evidence, counts). It never imports or
runs the skill, its checker, or its audit engine, and it never reads a dev case.

Run: python3 scripts/eval_generators/policy-rule-audit.py
"""

from __future__ import annotations

import argparse
import datetime
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = ROOT / "skills" / "policy-rule-audit" / "evals"

MISSING = object()


# --------------------------------------------------------------------------- DSL render


def render(node: tuple) -> str:
    tag = node[0]
    if tag == "ref":
        return node[1]
    if tag == "num":
        return _format_number(node[1])
    if tag == "str":
        return "'" + str(node[1]).replace("\\", "\\\\").replace("'", "\\'") + "'"
    if tag == "bool":
        return "true" if node[1] else "false"
    if tag == "null":
        return "null"
    if tag == "list":
        return "[" + ", ".join(render(item) for item in node[1]) + "]"
    if tag == "cmp":
        return f"{render(node[2])} {node[1]} {render(node[3])}"
    if tag == "in":
        return f"{render(node[1])} in {render(node[2])}"
    if tag == "notin":
        return f"{render(node[1])} not in {render(node[2])}"
    if tag == "and":
        return f"{render(node[1])} and {render(node[2])}"
    if tag == "or":
        return f"{render(node[1])} or {render(node[2])}"
    if tag == "not":
        return f"not ({render(node[1])})"
    if tag == "absle":
        return f"abs({node[1]} - {node[2]}) <= {_format_number(node[3])}"
    if tag == "dbtw_ge":
        return f"days_between({node[1]}, {node[2]}) >= {_format_number(node[3])}"
    if tag == "len_ge":
        return f"len({node[1]}) >= {_format_number(node[2])}"
    if tag == "blank":
        return f"blank({node[1]})"
    if tag == "notblank":
        return f"not blank({node[1]})"
    if tag == "arith":
        return f"{render(node[2])} {node[1]} {render(node[3])}"
    raise ValueError(f"unknown node {tag}")


def refs(node: tuple) -> list[str]:
    found: list[str] = []

    def walk(n: tuple) -> None:
        tag = n[0]
        if tag == "ref":
            if n[1] not in found:
                found.append(n[1])
            return
        if tag in ("blank", "notblank", "len_ge"):
            if n[1] not in found:
                found.append(n[1])
            return
        if tag in ("absle", "dbtw_ge"):
            for name in (n[1], n[2]):
                if name not in found:
                    found.append(name)
            return
        if tag == "list":
            for item in n[1]:
                walk(item)
            return
        for child in n[1:]:
            if isinstance(child, tuple):
                walk(child)

    walk(node)
    return found


def rule(
    rule_id: str,
    when: tuple | None = None,
    require: tuple | None = None,
    message: str = "",
) -> dict[str, Any]:
    return {"id": rule_id, "when": when, "require": require, "message": message}


# --------------------------------------------------------------------------- DSL eval


def resolve(record: dict[str, Any], path: str) -> Any:
    current: Any = record
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return MISSING
    return current


def as_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        try:
            if text and text.lstrip("-").replace(".", "", 1).isdigit():
                return float(text)
        except ValueError:
            return None
    return None


def ev(node: tuple, record: dict[str, Any]) -> Any:
    tag = node[0]
    if tag == "ref":
        value = resolve(record, node[1])
        return None if value is MISSING else value
    if tag == "num":
        return node[1]
    if tag == "str":
        return node[1]
    if tag == "bool":
        return node[1]
    if tag == "null":
        return None
    if tag == "list":
        return [ev(item, record) for item in node[1]]
    if tag == "in":
        return _contains(ev(node[2], record), ev(node[1], record))
    if tag == "notin":
        return not _contains(ev(node[2], record), ev(node[1], record))
    if tag == "and":
        return _truth(ev(node[1], record)) and _truth(ev(node[2], record))
    if tag == "or":
        return _truth(ev(node[1], record)) or _truth(ev(node[2], record))
    if tag == "not":
        return not _truth(ev(node[1], record))
    if tag == "cmp":
        return _compare(node[1], ev(node[2], record), ev(node[3], record))
    if tag == "arith":
        left, right = as_number(ev(node[2], record)), as_number(ev(node[3], record))
        if left is None or right is None:
            return None
        if node[1] == "+":
            return left + right
        if node[1] == "-":
            return left - right
        if node[1] == "*":
            return left * right
        if node[1] == "/":
            return None if right == 0 else left / right
        return None if right == 0 else left % right
    if tag == "absle":
        left, right = (
            as_number(resolve_arg(node[1], record)),
            as_number(resolve_arg(node[2], record)),
        )
        if left is None or right is None:
            return False
        return abs(left - right) <= node[3]
    if tag == "dbtw_ge":
        start = _date(resolve_arg(node[1], record))
        end = _date(resolve_arg(node[2], record))
        if start is None or end is None:
            return False
        return (end - start).days >= node[3]
    if tag == "len_ge":
        value = resolve_arg(node[1], record)
        return isinstance(value, (list, str, dict)) and len(value) >= node[2]
    if tag == "blank":
        value = resolve_arg(node[1], record)
        return value is None or value == "" or value == []
    if tag == "notblank":
        value = resolve_arg(node[1], record)
        return not (value is None or value == "" or value == [])
    raise ValueError(f"unknown node {tag}")


def resolve_arg(name: str, record: dict[str, Any]) -> Any:
    value = resolve(record, name)
    return None if value is MISSING else value


def _truth(value: Any) -> bool:
    return False if value is None else bool(value)


def _contains(container: Any, item: Any) -> bool:
    if isinstance(container, list):
        return any(_equal(item, entry) for entry in container)
    if isinstance(container, str) and isinstance(item, str):
        return item in container
    if isinstance(container, dict) and isinstance(item, str):
        return item in container
    return False


def _equal(left: Any, right: Any) -> bool:
    if left is None or right is None:
        return left is None and right is None
    left_n, right_n = as_number(left), as_number(right)
    if left_n is not None and right_n is not None:
        return left_n == right_n
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    return isinstance(left, str) and isinstance(right, str) and left == right


def _compare(op: str, left: Any, right: Any) -> bool:
    if op == "==":
        return _equal(left, right)
    if op == "!=":
        return not _equal(left, right)
    if left is None or right is None:
        return False
    left_n, right_n = as_number(left), as_number(right)
    if left_n is not None and right_n is not None:
        a, b = left_n, right_n
    elif isinstance(left, str) and isinstance(right, str):
        a, b = left, right
    else:
        return False
    return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]


def _date(value: Any) -> datetime.date | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.date.fromisoformat(value.strip())
    except ValueError:
        return None


# --------------------------------------------------------------------------- expected


def _format_number(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    return str(value)


def format_value(value: Any) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return _format_number(value)
    if isinstance(value, list):
        return (
            "[" + ",".join(json.dumps(item, ensure_ascii=False) for item in value) + "]"
        )
    if isinstance(value, dict):
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
    return str(value)


def evidence_for(record: dict[str, Any], names: list[str]) -> str:
    pairs: list[str] = []
    for name in sorted(set(names)):
        value = resolve(record, name)
        if value is not MISSING:
            pairs.append(f"{name}={format_value(value)}")
    return ", ".join(pairs) if pairs else "no fields"


def record_id(record: dict[str, Any]) -> str | None:
    if "id" not in record or record["id"] in (None, ""):
        return None
    return format_value(record["id"])


def skipped_pair(rule_spec: dict[str, Any], record: dict[str, Any]) -> bool:
    if any(
        resolve(record, name) is MISSING
        for name in refs(rule_spec["when"] or ("bool", True))
    ):
        return True
    if _truth(ev(rule_spec["when"], record) if rule_spec["when"] else True):
        require_refs = refs(rule_spec["require"] or ("bool", True))
        return any(resolve(record, name) is MISSING for name in require_refs)
    return False


def expected_for(
    rules: list[dict[str, Any]], records: list[dict[str, Any]]
) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    skipped: list[str] = []
    for position, record in enumerate(records, 1):
        rid = record_id(record)
        for rul in rules:
            when_refs = refs(rul["when"]) if rul["when"] else []
            require_refs = refs(rul["require"]) if rul["require"] else []
            if any(resolve(record, name) is MISSING for name in when_refs):
                skipped.append(
                    f"{rul['id']}@{rid if rid is not None else '#' + str(position)}"
                )
                continue
            applies = _truth(ev(rul["when"], record)) if rul["when"] else True
            if applies and any(
                resolve(record, name) is MISSING for name in require_refs
            ):
                skipped.append(
                    f"{rul['id']}@{rid if rid is not None else '#' + str(position)}"
                )
                continue
            passed = (
                _truth(ev(rul["require"], record))
                if applies and rul["require"]
                else True
            )
            findings.append(
                {
                    "rule": rul["id"],
                    "record_id": rid,
                    "pass": passed,
                    "evidence": evidence_for(record, when_refs + require_refs),
                }
            )
    return {
        "findings": findings,
        "passed": sum(1 for item in findings if item["pass"]),
        "failed": sum(1 for item in findings if not item["pass"]),
        "skipped": skipped,
    }


# --------------------------------------------------------------------------- case helpers


def ref(name: str) -> tuple:
    return ("ref", name)


def num(value: Any) -> tuple:
    return ("num", value)


def text(value: str) -> tuple:
    return ("str", value)


def flag(value: bool) -> tuple:
    return ("bool", value)


def cmp(op: str, left: tuple, right: tuple) -> tuple:
    return ("cmp", op, left, right)


def doc_for(
    rules: list[dict[str, Any]], records: list[dict[str, Any]]
) -> dict[str, Any]:
    rendered = []
    for rul in rules:
        item: dict[str, Any] = {"id": rul["id"]}
        if rul["when"] is not None:
            item["when"] = render(rul["when"])
        if rul["require"] is not None:
            item["require"] = render(rul["require"])
        if rul["message"]:
            item["message"] = rul["message"]
        rendered.append(item)
    return {"rules": rendered, "records": records}


def build_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    # 1. T&E caps over three JSON records.
    cases.append(
        {
            "id": "held-tne-caps",
            "rules": [
                rule(
                    "R1",
                    cmp("==", ref("expense_type"), text("meal")),
                    cmp("<=", ref("amount"), num(75)),
                    "meal cap",
                ),
                rule(
                    "R2",
                    cmp("==", ref("expense_type"), text("lodging")),
                    cmp("<=", ref("amount"), num(250)),
                    "lodging cap",
                ),
                rule(
                    "R3",
                    cmp(">", ref("amount"), num(75)),
                    cmp("==", ref("receipt"), flag(True)),
                    "receipt over 75",
                ),
            ],
            "records": [
                {
                    "id": "E-11",
                    "expense_type": "meal",
                    "amount": 84.75,
                    "receipt": True,
                },
                {"id": "E-12", "expense_type": "meal", "amount": 42, "receipt": False},
                {
                    "id": "E-13",
                    "expense_type": "lodging",
                    "amount": 260,
                    "receipt": True,
                },
            ],
        }
    )

    # 2. COI gate: pass, fail, skip, and when-false.
    cases.append(
        {
            "id": "held-coi-gate",
            "rules": [
                rule(
                    "R1",
                    cmp("==", ref("requires_coi"), flag(True)),
                    cmp(">=", ref("coi_expiry"), ref("pay_date")),
                    "COI current",
                ),
                rule("R2", ("notblank", "vendor"), None, "vendor named"),
            ],
            "records": [
                {
                    "id": "V-31",
                    "vendor": "Delta Works",
                    "requires_coi": True,
                    "coi_expiry": "2027-02-01",
                    "pay_date": "2026-12-20",
                },
                {
                    "id": "V-32",
                    "vendor": "Orion Ltd",
                    "requires_coi": True,
                    "coi_expiry": "2026-09-30",
                    "pay_date": "2026-12-20",
                },
                {
                    "id": "V-33",
                    "vendor": "Pine Co",
                    "requires_coi": True,
                    "pay_date": "2026-12-20",
                },
                {
                    "id": "V-34",
                    "vendor": "",
                    "requires_coi": False,
                    "pay_date": "2026-12-20",
                },
            ],
        }
    )

    # 3. Invoice tolerance with a variance note that is absent.
    cases.append(
        {
            "id": "held-invoice-tolerance",
            "rules": [
                rule(
                    "R1",
                    None,
                    ("absle", "invoice_amount", "po_amount", 25),
                    "price tolerance",
                ),
                rule(
                    "R2",
                    None,
                    cmp("==", ref("qty_invoice"), ref("qty_po")),
                    "quantity match",
                ),
                rule(
                    "R3",
                    cmp("!=", ref("invoice_amount"), ref("po_amount")),
                    ("notblank", "variance_note"),
                    "note",
                ),
            ],
            "records": [
                {
                    "id": "INV-402",
                    "po_amount": 3200,
                    "invoice_amount": 3212.5,
                    "qty_po": 8,
                    "qty_invoice": 8,
                },
            ],
        }
    )

    # 4. Access roles with not-in and an or.
    cases.append(
        {
            "id": "held-access-roles",
            "rules": [
                rule(
                    "R1",
                    None,
                    ("notin", ref("role"), ("list", [text("guest"), text("intern")])),
                    "role barred",
                ),
                rule(
                    "R2",
                    cmp("==", ref("data_class"), text("restricted")),
                    cmp(">=", ref("clearance"), num(3)),
                    "clearance",
                ),
                rule(
                    "R3",
                    None,
                    (
                        "or",
                        cmp("==", ref("mfa"), flag(True)),
                        cmp("==", ref("sso"), flag(True)),
                    ),
                    "strong login",
                ),
            ],
            "records": [
                {
                    "id": "U-77",
                    "role": "intern",
                    "clearance": 4,
                    "data_class": "restricted",
                    "mfa": False,
                    "sso": False,
                },
                {
                    "id": "U-78",
                    "role": "analyst",
                    "clearance": 2,
                    "data_class": "internal",
                    "mfa": False,
                    "sso": True,
                },
            ],
        }
    )

    # 5. Document checklist.
    cases.append(
        {
            "id": "held-checklist",
            "rules": [
                rule(
                    "R1",
                    None,
                    cmp("==", ref("owner"), text("Ops")),
                    "owner",
                ),
                rule(
                    "R2",
                    None,
                    ("not", ("in", ref("tag"), ("list", [text("W-9"), text("NDA")]))),
                    "tag known",
                ),
                rule("R3", None, ("len_ge", "docs", 3), "three documents"),
                rule("R4", None, ("notblank", "receiver"), "receiver named"),
            ],
            "records": [
                {
                    "id": "DOC-21",
                    "owner": "Ops",
                    "tag": "COI",
                    "docs": ["COI", "W-9"],
                    "receiver": "Marta",
                },
            ],
        }
    )

    # 6. Direct date comparisons and a day count.
    cases.append(
        {
            "id": "held-date-rules",
            "rules": [
                rule(
                    "R1",
                    None,
                    cmp("<=", ref("start_date"), ref("end_date")),
                    "ordered term",
                ),
                rule(
                    "R2",
                    None,
                    cmp(">=", ref("end_date"), text("2027-01-01")),
                    "into 2027",
                ),
                rule(
                    "R3", None, ("dbtw_ge", "start_date", "end_date", 365), "full year"
                ),
            ],
            "records": [
                {"id": "T-5", "start_date": "2026-04-01", "end_date": "2027-03-15"},
            ],
        }
    )

    # 7. Numeric operators including modulo and multiplication.
    cases.append(
        {
            "id": "held-numeric-mixed",
            "rules": [
                rule(
                    "R1",
                    None,
                    cmp("==", ("arith", "%", ref("units"), num(2)), num(0)),
                    "even units",
                ),
                rule(
                    "R2",
                    None,
                    cmp(
                        "<=", ("arith", "*", ref("unit_price"), ref("units")), num(500)
                    ),
                    "line total",
                ),
                rule("R3", None, cmp("!=", ref("score"), num(0)), "score nonzero"),
                rule("R4", None, cmp(">=", ref("discount"), num(0)), "discount floor"),
            ],
            "records": [
                {
                    "id": "L-9",
                    "units": 7,
                    "unit_price": 60,
                    "score": 0,
                    "discount": 0.5,
                },
            ],
        }
    )

    # 8. Record without an id, one skipped rule.
    cases.append(
        {
            "id": "held-no-id-skip",
            "rules": [
                rule("R1", None, cmp("<=", ref("amount"), num(5000)), "cap"),
                rule("R2", None, ("notblank", "budget_code"), "budget code"),
            ],
            "records": [
                {"amount": 900, "vendor": "Cobalt"},
            ],
        }
    )

    # 9. CSV, four records, three rules.
    cases.append(
        {
            "id": "held-csv-multi",
            "csv": "id,status,amount,approved\nS-1,open,120,yes\nS-2,open,640,yes\nS-3,closed,80,yes\nS-4,hold,300,no\n",
            "rules": [
                rule(
                    "R1",
                    cmp("==", ref("status"), text("open")),
                    cmp("<=", ref("amount"), num(500)),
                    "open cap",
                ),
                rule(
                    "R2", None, cmp("==", ref("approved"), text("yes")), "approved flag"
                ),
                rule(
                    "R3",
                    cmp("!=", ref("status"), text("closed")),
                    cmp(">", ref("amount"), num(100)),
                    "small open",
                ),
            ],
        }
    )

    # 10. Everything passes, including a when-false rule.
    cases.append(
        {
            "id": "held-pass-all",
            "rules": [
                rule(
                    "R1",
                    cmp("==", ref("category"), text("travel")),
                    cmp("<=", ref("amount"), num(1000)),
                    "travel cap",
                ),
                rule("R2", None, cmp(">=", ref("amount"), num(0)), "nonnegative"),
                rule("R3", None, cmp("==", ref("approved"), flag(True)), "approved"),
                rule("R4", None, ("len_ge", "docs", 1), "one document"),
            ],
            "records": [
                {
                    "id": "P-1",
                    "category": "supplies",
                    "amount": 120,
                    "approved": True,
                    "docs": ["W-9"],
                },
                {
                    "id": "P-2",
                    "category": "travel",
                    "amount": 880,
                    "approved": True,
                    "docs": ["W-9", "COI"],
                },
            ],
        }
    )

    # 11. Everything fails.
    cases.append(
        {
            "id": "held-all-fail",
            "rules": [
                rule("R1", None, cmp("<=", ref("amount"), num(100)), "cap"),
                rule("R2", None, cmp("==", ref("approved"), flag(True)), "approved"),
                rule(
                    "R3",
                    None,
                    cmp(">=", ref("tier"), num(2)),
                    "tier",
                ),
            ],
            "records": [
                {"id": "F-1", "amount": 480, "approved": False, "tier": 1},
            ],
        }
    )

    # 12. Five rules on one record, mixed outcomes.
    cases.append(
        {
            "id": "held-many-rules",
            "rules": [
                rule("R1", None, cmp("<=", ref("amount"), num(2500)), "cap"),
                rule("R2", None, cmp(">=", ref("amount"), num(0)), "floor"),
                rule(
                    "R3",
                    cmp("==", ref("po_present"), flag(True)),
                    ("notblank", "po_number"),
                    "po number",
                ),
                rule("R4", None, cmp("!=", ref("vendor"), text("")), "vendor named"),
                rule(
                    "R5",
                    cmp("==", ref("currency"), text("USD")),
                    cmp("<=", ref("fx_rate"), num(1.0)),
                    "fx cap",
                ),
            ],
            "records": [
                {
                    "id": "M-88",
                    "amount": 2500,
                    "po_present": True,
                    "po_number": "",
                    "vendor": "Quarry",
                    "currency": "EUR",
                    "fx_rate": 1.08,
                },
            ],
        }
    )

    # 13. Four records, two rules.
    cases.append(
        {
            "id": "held-four-records",
            "rules": [
                rule("R1", None, ("len_ge", "docs", 2), "two documents"),
                rule("R2", None, cmp("<=", ref("amount"), num(1000)), "cap"),
            ],
            "records": [
                {"id": "Q-1", "docs": ["W-9", "COI"], "amount": 1000},
                {"id": "Q-2", "docs": ["COI"], "amount": 400},
                {"id": "Q-3", "docs": ["W-9", "COI", "NDA"], "amount": 1200},
                {"id": "Q-4", "docs": [], "amount": 0},
            ],
        }
    )

    # 14. The when branch never matches, so every finding passes.
    cases.append(
        {
            "id": "held-when-false",
            "rules": [
                rule(
                    "R1",
                    cmp("==", ref("region"), text("EU")),
                    cmp("<=", ref("amount"), num(10)),
                    "EU cap",
                ),
            ],
            "records": [
                {"id": "W-1", "region": "US", "amount": 900},
                {"id": "W-2", "region": "APAC", "amount": 40},
                {"id": "W-3", "region": "LATAM", "amount": 12},
            ],
        }
    )

    # 15. The same field appears in when and require; evidence lists it once.
    cases.append(
        {
            "id": "held-same-field",
            "rules": [
                rule(
                    "R1",
                    cmp(">", ref("amount"), num(0)),
                    cmp("<=", ref("amount"), num(100)),
                    "small positive",
                ),
            ],
            "records": [
                {"id": "N-1", "amount": 100},
                {"id": "N-2", "amount": 0},
            ],
        }
    )

    # 16. Nested object fields.
    cases.append(
        {
            "id": "held-nested",
            "rules": [
                rule("R1", None, cmp(">=", ref("vendor.tier"), num(2)), "tier two"),
                rule(
                    "R2", None, cmp("!=", ref("vendor.name"), text("")), "vendor named"
                ),
            ],
            "records": [
                {"id": "Z-1", "vendor": {"name": "Helix", "tier": 3}, "amount": 50},
                {"id": "Z-2", "vendor": {"name": "Ridge", "tier": 1}, "amount": 50},
            ],
        }
    )

    # 17. Numeric list membership and a tag exclusion.
    cases.append(
        {
            "id": "held-list-codes",
            "rules": [
                rule("R1", None, cmp("==", ref("code"), num(20)), "code known"),
                rule(
                    "R2",
                    None,
                    ("notin", ref("tag"), ("list", [text("hold"), text("void")])),
                    "tag live",
                ),
            ],
            "records": [
                {"id": "G-1", "code": 20, "tag": "live"},
                {"id": "G-2", "code": 44, "tag": "hold"},
            ],
        }
    )

    # 18. Negation of an or, plus a passing or.
    cases.append(
        {
            "id": "held-or-not",
            "rules": [
                rule(
                    "R1",
                    None,
                    (
                        "not",
                        (
                            "or",
                            cmp("==", ref("status"), text("closed")),
                            cmp("==", ref("status"), text("void")),
                        ),
                    ),
                    "status live",
                ),
                rule(
                    "R2",
                    None,
                    (
                        "or",
                        cmp("==", ref("channel"), text("web")),
                        cmp("==", ref("channel"), text("mail")),
                    ),
                    "known channel",
                ),
            ],
            "records": [
                {"id": "H-1", "status": "closed", "channel": "web"},
                {"id": "H-2", "status": "open", "channel": "fax"},
            ],
        }
    )
    return cases


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(EVALS_DIR / "heldout.jsonl"))
    args = ap.parse_args()

    rows = []
    for case in build_cases():
        if "csv" in case:
            document = {"rules": [], "records_csv": case["csv"]}
            for rul in case["rules"]:
                item: dict[str, Any] = {"id": rul["id"]}
                if rul["when"] is not None:
                    item["when"] = render(rul["when"])
                if rul["require"] is not None:
                    item["require"] = render(rul["require"])
                if rul["message"]:
                    item["message"] = rul["message"]
                document["rules"].append(item)
        else:
            document = doc_for(case["rules"], case["records"])
        if "csv" in case:
            records = _csv_rows(case["csv"])
        else:
            records = case["records"]
        expected = expected_for(case["rules"], records)
        rows.append(
            {
                "id": case["id"],
                "input": json.dumps(document, ensure_ascii=False),
                "expected": expected,
            }
        )

    out = Path(args.out)
    out.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(rows)} cases to {out}")
    return 0


def _csv_rows(csv_text: str) -> list[dict[str, Any]]:
    lines = [line for line in csv_text.strip().split("\n") if line.strip()]
    header = [cell.strip() for cell in lines[0].split(",")]
    rows: list[dict[str, Any]] = []
    for line in lines[1:]:
        cells = [cell.strip() for cell in line.split(",")]
        cells += [""] * (len(header) - len(cells))
        rows.append({header[i]: cells[i] for i in range(len(header))})
    return rows


if __name__ == "__main__":
    raise SystemExit(main())
