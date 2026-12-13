#!/usr/bin/env python3
"""Deterministic two-layer checker for the policy-rule-audit Project 90 skill.

Layer 1 (`runtime`): validates ONLY the candidate output against the case input plus
format rules: one raw JSON object, exactly four keys, typed findings, known rule ids and
record ids, unique rule/record pairs, grounded evidence, coherent counts, and complete
coverage of every rule for every record (evaluated or explicitly skipped).
Layer 2 (`grade`):   runs Layer 1, then compares the four output fields strictly against
case["expected"]: rule, record_id, pass, and evidence (evidence whitespace, quoting of a
scalar, and trailing numeric zeros are normalized; numbers and strings are otherwise
compared by value), plus passed, failed, and the exact skipped list.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import io
import json
import re
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ("findings", "passed", "failed", "skipped")
FINDING_KEYS = ("rule", "record_id", "pass", "evidence")
NUMERIC_TEXT_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")

MISSING = object()


class ExprError(Exception):
    """A rule expression or the input document is malformed."""


class InputError(Exception):
    """The case input does not follow the documented contract."""


# --------------------------------------------------------------------------- tokens


def tokenize(text: str) -> list[tuple[str, Any]]:
    tokens: list[tuple[str, Any]] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            j = i + 1
            buf: list[str] = []
            while j < n:
                c = text[j]
                if c == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                    continue
                if c == quote:
                    break
                buf.append(c)
                j += 1
            if j >= n:
                raise ExprError("unterminated string")
            tokens.append(("str", "".join(buf)))
            i = j + 1
            continue
        if ch.isdigit():
            j = i
            while j < n and (text[j].isdigit() or text[j] == "."):
                j += 1
            chunk = text[i:j]
            if chunk.count(".") > 1:
                raise ExprError(f"bad number {chunk!r}")
            tokens.append(("num", float(chunk)))
            i = j
            continue
        two = text[i : i + 2]
        if two in ("<=", ">=", "==", "!="):
            tokens.append(("op", two))
            i += 2
            continue
        if ch in "<>+-*/%()[],":
            tokens.append(("op", ch))
            i += 1
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (text[j].isalnum() or text[j] in "_."):
                j += 1
            word = text[i:j]
            if word in ("and", "or", "not", "in", "true", "false", "null"):
                tokens.append(("kw", word))
            else:
                tokens.append(("name", word))
            i = j
            continue
        raise ExprError(f"unexpected character {ch!r}")
    tokens.append(("end", ""))
    return tokens


# --------------------------------------------------------------------------- parser

KNOWN_FUNCS = {
    "abs": 1,
    "len": 1,
    "lower": 1,
    "upper": 1,
    "blank": 1,
    "days_between": 2,
}
CMP_OPS = ("==", "!=", "<", "<=", ">", ">=")


class Parser:
    def __init__(self, tokens: list[tuple[str, Any]]):
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> tuple[str, Any]:
        return self.tokens[self.pos]

    def take(self) -> tuple[str, Any]:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self) -> tuple:
        node = self.parse_or()
        if self.peek()[0] != "end":
            raise ExprError(f"unexpected token {self.peek()[1]!r}")
        return node

    def parse_or(self) -> tuple:
        node = self.parse_and()
        while self.peek() == ("kw", "or"):
            self.take()
            node = ("bool", "or", node, self.parse_and())
        return node

    def parse_and(self) -> tuple:
        node = self.parse_not()
        while self.peek() == ("kw", "and"):
            self.take()
            node = ("bool", "and", node, self.parse_not())
        return node

    def parse_not(self) -> tuple:
        if self.peek() == ("kw", "not"):
            self.take()
            return ("not", self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self) -> tuple:
        node = self.parse_sum()
        tok = self.peek()
        if tok[0] == "op" and tok[1] in CMP_OPS:
            self.take()
            return ("cmp", tok[1], node, self.parse_sum())
        if tok == ("kw", "in"):
            self.take()
            return ("cmp", "in", node, self.parse_sum())
        if tok == ("kw", "not") and self.tokens[self.pos + 1] == ("kw", "in"):
            self.take()
            self.take()
            return ("cmp", "notin", node, self.parse_sum())
        return node

    def parse_sum(self) -> tuple:
        node = self.parse_term()
        while self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            node = ("arith", op, node, self.parse_term())
        return node

    def parse_term(self) -> tuple:
        node = self.parse_unary()
        while self.peek()[0] == "op" and self.peek()[1] in ("*", "/", "%"):
            op = self.take()[1]
            node = ("arith", op, node, self.parse_unary())
        return node

    def parse_unary(self) -> tuple:
        tok = self.peek()
        if tok[0] == "op" and tok[1] in ("-", "+"):
            self.take()
            return ("neg", self.parse_unary()) if tok[1] == "-" else self.parse_unary()
        return self.parse_atom()

    def parse_atom(self) -> tuple:
        kind, value = self.take()
        if kind == "num":
            return ("lit", value)
        if kind == "str":
            return ("lit", value)
        if kind == "kw":
            if value == "true":
                return ("lit", True)
            if value == "false":
                return ("lit", False)
            if value == "null":
                return ("lit", None)
            raise ExprError(f"unexpected keyword {value!r}")
        if kind == "name":
            if self.peek() == ("op", "("):
                self.take()
                args: list[tuple] = []
                if self.peek() != ("op", ")"):
                    args.append(self.parse_or())
                    while self.peek() == ("op", ","):
                        self.take()
                        args.append(self.parse_or())
                if self.take() != ("op", ")"):
                    raise ExprError("missing )")
                if value not in KNOWN_FUNCS:
                    raise ExprError(f"unknown function {value!r}")
                if len(args) != KNOWN_FUNCS[value]:
                    raise ExprError(f"{value} takes {KNOWN_FUNCS[value]} argument(s)")
                return ("call", value, args)
            if not NAME_RE.fullmatch(value):
                raise ExprError(f"bad field name {value!r}")
            return ("ref", value)
        if kind == "op" and value == "(":
            node = self.parse_or()
            if self.take() != ("op", ")"):
                raise ExprError("missing )")
            return node
        if kind == "op" and value == "[":
            items: list[tuple] = []
            if self.peek() != ("op", "]"):
                items.append(self.parse_or())
                while self.peek() == ("op", ","):
                    self.take()
                    items.append(self.parse_or())
            if self.take() != ("op", "]"):
                raise ExprError("missing ]")
            return ("list", items)
        raise ExprError(f"unexpected token {value!r}")


def parse_expr(text: str) -> tuple:
    if not isinstance(text, str) or not text.strip():
        return ("lit", True)
    return Parser(tokenize(text)).parse()


def expr_refs(node: tuple) -> list[str]:
    found: list[str] = []

    def walk(n: tuple) -> None:
        tag = n[0]
        if tag == "ref":
            if n[1] not in found:
                found.append(n[1])
        elif tag == "call":
            for arg in n[2]:
                walk(arg)
        elif tag == "list":
            for item in n[1]:
                walk(item)
        elif tag == "not" or tag == "neg":
            walk(n[1])
        elif tag in ("bool", "cmp", "arith"):
            walk(n[2])
            walk(n[3])

    walk(node)
    return found


# --------------------------------------------------------------------------- values


def resolve(record: Any, path: str) -> Any:
    cur = record
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return MISSING
    return cur


def as_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and NUMERIC_TEXT_RE.fullmatch(value.strip()):
        return float(value.strip())
    return None


def truthy(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    return bool(value)


def values_equal(left: Any, right: Any) -> bool:
    if left is None or right is None:
        return left is None and right is None
    left_n, right_n = as_number(left), as_number(right)
    if left_n is not None and right_n is not None:
        return left_n == right_n
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if isinstance(left, str) and isinstance(right, str):
        return left == right
    return False


def compare(op: str, left: Any, right: Any) -> bool:
    if op == "==":
        return values_equal(left, right)
    if op == "!=":
        return not values_equal(left, right)
    if left is None or right is None:
        return False
    left_n, right_n = as_number(left), as_number(right)
    if left_n is not None and right_n is not None:
        a: Any = left_n
        b: Any = right_n
    elif isinstance(left, str) and isinstance(right, str):
        a = left
        b = right
    else:
        return False
    if op == "<":
        return a < b
    if op == "<=":
        return a <= b
    if op == ">":
        return a > b
    if op == ">=":
        return a >= b
    return False


def contains(container: Any, item: Any) -> bool:
    if isinstance(container, list):
        return any(values_equal(item, entry) for entry in container)
    if isinstance(container, str) and isinstance(item, str):
        return item in container
    if isinstance(container, dict) and isinstance(item, str):
        return item in container
    return False


def parse_date(value: Any) -> datetime.date | None:
    if not isinstance(value, str):
        return None
    match = DATE_RE.fullmatch(value.strip())
    if not match:
        return None
    try:
        return datetime.date(
            int(match.group(1)), int(match.group(2)), int(match.group(3))
        )
    except ValueError:
        return None


def call_func(name: str, args: list[Any]) -> Any:
    if name == "abs":
        number = as_number(args[0])
        return abs(number) if number is not None else None
    if name == "len":
        if isinstance(args[0], (list, str, dict)):
            return len(args[0])
        return None
    if name == "lower":
        return args[0].lower() if isinstance(args[0], str) else None
    if name == "upper":
        return args[0].upper() if isinstance(args[0], str) else None
    if name == "blank":
        value = args[0]
        return value is None or value == "" or value == []
    if name == "days_between":
        start, end = parse_date(args[0]), parse_date(args[1])
        if start is None or end is None:
            return None
        return (end - start).days
    return None


def evaluate(node: tuple, record: dict[str, Any]) -> Any:
    tag = node[0]
    if tag == "lit":
        return node[1]
    if tag == "ref":
        value = resolve(record, node[1])
        return value if value is not MISSING else None
    if tag == "list":
        return [evaluate(item, record) for item in node[1]]
    if tag == "not":
        return not truthy(evaluate(node[1], record))
    if tag == "neg":
        number = as_number(evaluate(node[1], record))
        return -number if number is not None else None
    if tag == "bool":
        left = truthy(evaluate(node[2], record))
        if node[1] == "and":
            return left and truthy(evaluate(node[3], record))
        return left or truthy(evaluate(node[3], record))
    if tag == "cmp":
        left = evaluate(node[2], record)
        right = evaluate(node[3], record)
        if node[1] == "in":
            return contains(right, left)
        if node[1] == "notin":
            return not contains(right, left)
        return compare(node[1], left, right)
    if tag == "arith":
        left = evaluate(node[2], record)
        right = evaluate(node[3], record)
        if node[1] == "+" and isinstance(left, str) and isinstance(right, str):
            return left + right
        left_n, right_n = as_number(left), as_number(right)
        if left_n is None or right_n is None:
            return None
        if node[1] == "+":
            return left_n + right_n
        if node[1] == "-":
            return left_n - right_n
        if node[1] == "*":
            return left_n * right_n
        if right_n == 0:
            return None
        if node[1] == "/":
            return left_n / right_n
        return left_n % right_n
    if tag == "call":
        return call_func(node[1], [evaluate(arg, record) for arg in node[2]])
    return None


# --------------------------------------------------------------------------- formatting


def format_value(value: Any) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value.is_integer() and abs(value) < 1e16:
            return str(int(value))
        return repr(value)
    if isinstance(value, list):
        return (
            "[" + ",".join(json.dumps(item, ensure_ascii=False) for item in value) + "]"
        )
    if isinstance(value, dict):
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
    return str(value)


def evidence_for(record: dict[str, Any], refs: list[str]) -> str:
    pairs: list[str] = []
    for name in sorted(set(refs)):
        value = resolve(record, name)
        if value is not MISSING:
            pairs.append(f"{name}={format_value(value)}")
    return ", ".join(pairs) if pairs else "no fields"


# --------------------------------------------------------------------------- input


def record_identifier(record: dict[str, Any]) -> str | None:
    if "id" not in record:
        return None
    value = record["id"]
    if value is None or value == "":
        return None
    return format_value(value)


def _csv_records(text: str) -> list[dict[str, Any]]:
    reader = csv.reader(io.StringIO(text.strip()))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if len(rows) < 2:
        raise InputError("records_csv needs a header line and at least one data line")
    header = [cell.strip() for cell in rows[0]]
    records: list[dict[str, Any]] = []
    for row in rows[1:]:
        padded = row + [""] * (len(header) - len(row))
        records.append({header[i]: padded[i].strip() for i in range(len(header))})
    return records


def load_input(input_text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    try:
        data = json.loads(input_text)
    except json.JSONDecodeError as exc:
        raise InputError(f"input is not JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise InputError("input JSON must be an object")

    raw_rules = data.get("rules")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise InputError("rules must be a non-empty array")
    rules: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_rules):
        if not isinstance(raw, dict):
            raise InputError(f"rules[{index}] must be an object")
        rule_id = raw.get("id")
        if not isinstance(rule_id, str) or not rule_id.strip():
            raise InputError(f"rules[{index}].id must be a non-empty string")
        if rule_id in seen_ids:
            raise InputError(f"duplicate rule id {rule_id!r}")
        seen_ids.add(rule_id)
        when_text = raw.get("when")
        require_text = raw.get("require")
        if when_text is not None and not isinstance(when_text, str):
            raise InputError(f"rules[{index}].when must be a string")
        if require_text is not None and not isinstance(require_text, str):
            raise InputError(f"rules[{index}].require must be a string")
        when_node = parse_expr(when_text) if when_text else ("lit", True)
        require_node = parse_expr(require_text) if require_text else ("lit", True)
        rules.append(
            {
                "id": rule_id,
                "when_text": when_text or "",
                "require_text": require_text or "",
                "when": when_node,
                "require": require_node,
                "when_refs": expr_refs(when_node),
                "require_refs": expr_refs(require_node),
            }
        )

    if "record" in data:
        record = data["record"]
        if not isinstance(record, dict):
            raise InputError("record must be an object")
        records = [record]
    elif "records" in data:
        raw_records = data["records"]
        if isinstance(raw_records, list):
            records = raw_records
        elif isinstance(raw_records, str) and (
            "\n" in raw_records or "," in raw_records
        ):
            records = _csv_records(raw_records)
        else:
            raise InputError("records must be an array of objects or inline CSV text")
        for index, record in enumerate(records):
            if not isinstance(record, dict):
                raise InputError(f"records[{index}] must be an object")
    elif "records_csv" in data:
        csv_text = data["records_csv"]
        if not isinstance(csv_text, str):
            raise InputError("records_csv must be a string")
        records = _csv_records(csv_text)
    else:
        raise InputError("input needs record, records, or records_csv")
    if not records:
        raise InputError("at least one record is required")

    ids = [record_identifier(record) for record in records]
    for index, rid in enumerate(ids):
        if rid is not None and ids.count(rid) > 1:
            raise InputError(f"record id {rid!r} is not unique")
    return rules, records


def pair_skipped(rule: dict[str, Any], record: dict[str, Any]) -> bool:
    if any(resolve(record, name) is MISSING for name in rule["when_refs"]):
        return True
    if truthy(evaluate(rule["when"], record)):
        return any(resolve(record, name) is MISSING for name in rule["require_refs"])
    return False


def skipped_token(rule_id: str, record_id: str | None, index: int) -> str:
    return f"{rule_id}@{record_id if record_id is not None else '#' + str(index)}"


def audit(rules: list[dict[str, Any]], records: list[dict[str, Any]]) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    skipped: list[str] = []
    for index, record in enumerate(records, 1):
        rid = record_identifier(record)
        for rule in rules:
            if pair_skipped(rule, record):
                skipped.append(skipped_token(rule["id"], rid, index))
                continue
            if not truthy(evaluate(rule["when"], record)):
                passed = True
            else:
                passed = truthy(evaluate(rule["require"], record))
            evidence = evidence_for(record, rule["when_refs"] + rule["require_refs"])
            findings.append(
                {
                    "rule": rule["id"],
                    "record_id": rid,
                    "pass": passed,
                    "evidence": evidence,
                }
            )
    return {
        "findings": findings,
        "passed": sum(1 for item in findings if item["pass"]),
        "failed": sum(1 for item in findings if not item["pass"]),
        "skipped": skipped,
    }


# --------------------------------------------------------------------------- output


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON findings object."]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY the raw JSON object starting with `{`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be exactly one JSON object starting with `{` and ending with `}`."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None, ["FIX: Invalid JSON syntax. Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _split_pairs(text: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for ch in text:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append("".join(current))
            current = []
            continue
        current.append(ch)
    parts.append("".join(current))
    return parts


def _canonical_number(text: str) -> str:
    try:
        number = float(text)
    except ValueError:
        return text
    if number.is_integer() and abs(number) < 1e16:
        return str(int(number))
    return repr(number)


def _normalize_scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        value = value[1:-1].strip()
    if NUMERIC_TEXT_RE.fullmatch(value):
        return _canonical_number(value)
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return "[]"
        items = [_normalize_scalar(item) for item in _split_pairs(inner)]
        return "[" + ",".join(items) + "]"
    return value


def normalize_evidence(text: str) -> str:
    text = re.sub(r"\s+", " ", str(text).strip())
    text = re.sub(r"\s*=\s*", "=", text)
    pairs = _split_pairs(text)
    normalized: list[str] = []
    for part in pairs:
        part = part.strip()
        if "=" in part:
            name, value = part.split("=", 1)
            normalized.append(name.strip() + "=" + _normalize_scalar(value))
        else:
            normalized.append(part)
    return ",".join(normalized)


def _evidence_pairs(text: str) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for part in _split_pairs(normalize_evidence(text)):
        if "=" in part:
            name, value = part.split("=", 1)
            pairs[name.strip()] = value.strip()
    return pairs


def _grounded(evidence: str, record: dict[str, Any], refs: list[str]) -> bool:
    pairs = _evidence_pairs(evidence)
    for name in refs:
        value = resolve(record, name)
        if value is MISSING:
            continue
        if name not in pairs:
            return False
        if pairs[name] != _normalize_scalar(format_value(value)):
            return False
    return True


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    try:
        rules, records = load_input(input_text)
    except (InputError, ExprError):
        return ["FIX: The input document is malformed; no answer can be accepted."]

    missing = [key for key in TOP_KEYS if key not in data]
    extra = sorted(set(data.keys()) - set(TOP_KEYS))
    if missing:
        fixes.append(f"FIX: Missing required top-level keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if fixes:
        return fixes

    passed = data["passed"]
    failed = data["failed"]
    if type(passed) is not int or passed < 0:
        fixes.append("FIX: `passed` must be a non-negative JSON integer.")
    if type(failed) is not int or failed < 0:
        fixes.append("FIX: `failed` must be a non-negative JSON integer.")

    skipped = data["skipped"]
    if not isinstance(skipped, list) or not all(
        isinstance(item, str) for item in skipped
    ):
        fixes.append('FIX: `skipped` must be a JSON array of strings like "R2@C-1".')
        skipped = []

    findings = data["findings"]
    if not isinstance(findings, list):
        fixes.append("FIX: `findings` must be a JSON array.")
        return fixes

    known_rules = {rule["id"] for rule in rules}
    record_ids = [record_identifier(record) for record in records]
    known_ids = {rid for rid in record_ids if rid is not None}

    seen: set[tuple[str, str | None]] = set()
    clean: list[dict[str, Any]] = []
    for item in findings:
        if not isinstance(item, dict):
            fixes.append("FIX: Every entry of `findings` must be a JSON object.")
            continue
        absent = [key for key in FINDING_KEYS if key not in item]
        extra = sorted(set(item.keys()) - set(FINDING_KEYS))
        if absent:
            fixes.append(f"FIX: A finding is missing keys: {', '.join(absent)}.")
            continue
        if extra:
            fixes.append(f"FIX: A finding has unexpected keys: {', '.join(extra)}.")
            continue

        rule_id = item["rule"]
        if not isinstance(rule_id, str) or rule_id not in known_rules:
            fixes.append(
                "FIX: Each finding's `rule` must be a rule id from the input `rules`."
            )
            continue
        record_id = item["record_id"]
        if record_id is not None and (
            not isinstance(record_id, str) or record_id not in known_ids
        ):
            fixes.append(
                "FIX: Each finding's `record_id` must be a record id from the input as a "
                "string, or null only when that record has no id."
            )
            continue
        if record_id is None and all(rid is not None for rid in record_ids):
            fixes.append(
                "FIX: Each finding's `record_id` must be a string id; every record in this "
                "input has one."
            )
            continue
        key = (rule_id, record_id)
        if key in seen:
            fixes.append(
                "FIX: Each rule/record pair appears once; remove duplicate findings."
            )
            continue
        seen.add(key)

        if type(item["pass"]) is not bool:
            fixes.append("FIX: Each finding's `pass` must be JSON true or false.")
            continue
        evidence = item["evidence"]
        if not isinstance(evidence, str) or not evidence.strip():
            fixes.append(
                "FIX: Each finding's `evidence` must be a non-empty string of field=value pairs."
            )
            continue
        if evidence.strip() == "no fields" or "=" in evidence:
            clean.append(item)
        else:
            fixes.append(
                "FIX: `evidence` must be field=value pairs or exactly `no fields`."
            )

    matched = _match_records(clean, rules, records)
    if matched is None:
        return fixes
    entries, expected_skipped = matched
    for item in clean:
        entry = entries.get(id(item))
        if entry is None:
            continue
        record = entry["record"]
        refs = entry["rule"]["when_refs"] + entry["rule"]["require_refs"]
        if not _grounded(item["evidence"], record, refs):
            fixes.append(
                "FIX: Each finding's `evidence` must show every field the rule references that "
                "the record has, as name=value (name exactly as the rule writes it), sorted by "
                "field name."
            )

    if list(skipped) != expected_skipped:
        fixes.append(
            "FIX: `skipped` must list every rule/record pair whose fields are absent as "
            '"rule@record_id" (or "rule@#n" when the record has no id), in record order then '
            "rule order."
        )

    if type(passed) is int and type(failed) is int:
        want_passed = sum(1 for item in clean if item["pass"])
        want_failed = len(clean) - want_passed
        if passed != want_passed or failed != want_failed:
            fixes.append(
                "FIX: `passed` must count the findings with pass=true and `failed` those with "
                "pass=false; recount them from your own findings list."
            )

    if not fixes:
        actual_pairs = [(item["rule"], item["record_id"]) for item in clean]
        expected_pairs = _ordered_pairs(clean, rules, records)
        if len(actual_pairs) != len(expected_pairs) or sorted(
            actual_pairs, key=repr
        ) != sorted(expected_pairs, key=repr):
            fixes.append(
                "FIX: Emit one finding for every rule that applies to every record. Leave out "
                "only pairs listed in `skipped`."
            )
        elif actual_pairs != expected_pairs:
            fixes.append(
                "FIX: Order findings by record in input order, then by rule in input order."
            )
    return fixes


def _match_records(
    findings: list[dict[str, Any]],
    rules: list[dict[str, Any]],
    records: list[dict[str, Any]],
) -> tuple[dict[int, dict[str, Any]], list[str]] | None:
    """Map each finding object to its record and rule, and compute the expected skipped list."""
    entries: dict[int, dict[str, Any]] = {}
    for item in findings:
        chosen = None
        for record in records:
            if record_identifier(record) == item["record_id"]:
                chosen = record
                break
        if chosen is None:
            return None
        rule = next(rule for rule in rules if rule["id"] == item["rule"])
        entries[id(item)] = {"record": chosen, "rule": rule}
    expected_skipped = _expected_skipped(rules, records)
    return entries, expected_skipped


def _expected_skipped(
    rules: list[dict[str, Any]], records: list[dict[str, Any]]
) -> list[str]:
    skipped: list[str] = []
    for index, record in enumerate(records, 1):
        rid = record_identifier(record)
        for rule in rules:
            if pair_skipped(rule, record):
                skipped.append(skipped_token(rule["id"], rid, index))
    return skipped


def _ordered_pairs(
    findings: list[dict[str, Any]],
    rules: list[dict[str, Any]],
    records: list[dict[str, Any]],
) -> list[tuple[str, str | None]]:
    order: list[tuple[str, str | None]] = []
    for record in records:
        rid = record_identifier(record)
        for rule in rules:
            if pair_skipped(rule, record):
                continue
            order.append((rule["id"], rid))
    return order


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    input_text = str(case.get("input", ""))
    errors = check_runtime(input_text, output)
    if errors:
        return errors

    data = json.loads(output.strip())
    expected = case["expected"]

    got_findings = data["findings"]
    exp_findings = list(expected["findings"])
    if len(got_findings) != len(exp_findings):
        errors.append(
            f"FAIL: findings has {len(got_findings)} entries, expected {len(exp_findings)}."
        )
    for index, exp in enumerate(exp_findings):
        if index >= len(got_findings):
            break
        got = got_findings[index]
        for field in ("rule", "record_id", "pass"):
            if got[field] != exp[field]:
                errors.append(
                    f"FAIL: findings[{index}].{field}={got[field]!r} expected {exp[field]!r}."
                )
        if normalize_evidence(got["evidence"]) != normalize_evidence(exp["evidence"]):
            errors.append(
                f"FAIL: findings[{index}].evidence={got['evidence']!r} expected {exp['evidence']!r}."
            )

    for field in ("passed", "failed"):
        if data[field] != expected[field]:
            errors.append(
                f"FAIL: {field}={data[field]!r} expected {expected[field]!r}."
            )

    if list(data["skipped"]) != list(expected["skipped"]):
        errors.append(
            f"FAIL: skipped={data['skipped']!r} expected {expected['skipped']!r}."
        )
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(str(case.get("input", "")), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
