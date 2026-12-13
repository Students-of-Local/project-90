#!/usr/bin/env python3
"""Deterministic renderer for the business-formula-calc Project 90 skill.

The model writes one JSON card: expression, bindings, round, unit, assumptions.
This renderer evaluates the expression with a small hand-written parser and evaluator
(no eval, no imports of code, no attribute access, no subscripts), applies the
requested rounding, and prints the final one-line JSON object
{"expression","value","unit","steps","assumptions"}.

It never invents a formula or a binding: a card it cannot evaluate gets FIX lines and
a non-zero exit, so the model can correct the card.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

MAX_EXPR_LEN = 320
MAX_STEPS = 8
MAX_ASSUMPTIONS = 3
FUNCTIONS = {
    "MIN",
    "MAX",
    "ROUND",
    "ABS",
    "SUM",
    "AVERAGE",
    "IF",
    "CEIL",
    "FLOOR",
    "POW",
    "SQRT",
    "DAYS",
}
NUMBER_RE = re.compile(r"^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$")

# === ENGINE START ===


class CalcError(ValueError):
    pass


TOKEN_RE = re.compile(
    r"""\s*(?:
      (?P<number>(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)
    | (?P<string>"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')
    | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
    | (?P<op>\*\*|<=|>=|!=|<>|==|[+\-*/%^(),<>=])
    )""",
    re.VERBOSE,
)

COMPARISONS = {"<", "<=", ">", ">=", "=", "==", "!=", "<>"}


def _tokenize(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(text):
        if text[pos:].strip() == "":
            break
        match = TOKEN_RE.match(text, pos)
        if match is None:
            raise CalcError("expression does not parse")
        kind = match.lastgroup or ""
        tokens.append((kind, match.group(kind)))
        pos = match.end()
    if not tokens:
        raise CalcError("expression is empty")
    return tokens


class _Parser:
    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self.tokens = tokens
        self.pos = 0

    def peek(self, offset: int = 0) -> tuple[str, str] | None:
        index = self.pos + offset
        return self.tokens[index] if index < len(self.tokens) else None

    def take(self) -> tuple[str, str]:
        token = self.peek()
        if token is None:
            raise CalcError("expression does not parse")
        self.pos += 1
        return token

    def at_op(self, *ops: str, offset: int = 0) -> bool:
        token = self.peek(offset)
        return token is not None and token[0] == "op" and token[1] in ops

    def parse(self) -> Any:
        node = self.parse_comparison()
        if self.peek() is not None:
            raise CalcError("unexpected text after the expression")
        return node

    def parse_comparison(self) -> Any:
        node = self.parse_additive()
        token = self.peek()
        if token is not None and token[0] == "op" and token[1] in COMPARISONS:
            self.pos += 1
            op = (
                "=="
                if token[1] in ("=", "==")
                else "!="
                if token[1] in ("!=", "<>")
                else token[1]
            )
            return ("cmp", op, node, self.parse_additive())
        return node

    def parse_additive(self) -> Any:
        node = self.parse_multiplicative()
        while self.at_op("+", "-"):
            op = self.take()[1]
            node = ("bin", op, node, self.parse_multiplicative())
        return node

    def parse_multiplicative(self) -> Any:
        node = self.parse_unary()
        while self.at_op("*", "/", "%"):
            op = self.take()[1]
            node = ("bin", op, node, self.parse_unary())
        return node

    def parse_unary(self) -> Any:
        if self.at_op("+", "-"):
            op = self.take()[1]
            return ("un", op, self.parse_unary())
        return self.parse_power()

    def parse_power(self) -> Any:
        node = self.parse_primary()
        if self.at_op("**", "^"):
            self.take()
            return ("bin", "**", node, self.parse_unary())
        return node

    def parse_primary(self) -> Any:
        kind, text = self.take()
        if kind == "number":
            node: Any = ("num", float(text))
        elif kind == "string":
            try:
                node = (
                    "str",
                    json.loads(text)
                    if text.startswith('"')
                    else text[1:-1].replace("\\'", "'"),
                )
            except (json.JSONDecodeError, ValueError) as exc:
                raise CalcError("expression does not parse") from exc
        elif kind == "name":
            if self.at_op("("):
                self.take()
                node = ("call", text.upper(), self.parse_args())
            else:
                node = ("name", text)
        elif kind == "op" and text == "(":
            node = self.parse_comparison()
            if not self.at_op(")"):
                raise CalcError("expression has an unclosed parenthesis")
            self.take()
        else:
            raise CalcError("expression does not parse")
        if self.at_op("%") and self._percent_is_postfix():
            self.take()
            node = ("bin", "/", node, ("num", 100.0))
        return node

    def _percent_is_postfix(self) -> bool:
        following = self.peek(1)
        if following is None:
            return True
        return following[0] == "op" and following[1] in COMPARISONS | {")", ","}

    def parse_args(self) -> list[Any]:
        args: list[Any] = []
        if self.at_op(")"):
            self.take()
            return args
        while True:
            args.append(self.parse_comparison())
            token = self.take()
            if token[0] != "op":
                raise CalcError("expression does not parse")
            if token[1] == ")":
                return args
            if token[1] != ",":
                raise CalcError("expression does not parse")


def parse_expression(expr: Any) -> Any:
    if not isinstance(expr, str):
        raise CalcError("expression must be text")
    text = expr.strip()
    if not text:
        raise CalcError("expression is empty")
    if len(text) > MAX_EXPR_LEN:
        raise CalcError("expression is too long")
    if "\n" in text or "\r" in text:
        raise CalcError("expression must be one line")
    try:
        return _Parser(_tokenize(text)).parse()
    except CalcError:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        raise CalcError("expression does not parse") from exc


def _number(value: Any) -> float:
    if isinstance(value, bool):
        raise CalcError("true/false is not a number")
    if isinstance(value, (int, float)):
        result = float(value)
        if not math.isfinite(result):
            raise CalcError("a number is not finite")
        return result
    raise CalcError("a value is not a number")


def _as_date(value: Any) -> date:
    if not isinstance(value, str):
        raise CalcError("DAYS needs two YYYY-MM-DD dates")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise CalcError("DAYS needs two YYYY-MM-DD dates") from exc


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return float(value) != 0.0
    if isinstance(value, str):
        return value.strip() != ""
    return bool(value)


def _compare(left: Any, right: Any, op: str) -> bool:
    if op == "==":
        return left == right
    if op == "!=":
        return left != right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        a, b = float(left), float(right)
    elif isinstance(left, str) and isinstance(right, str):
        a, b = left, right
    else:
        raise CalcError("cannot compare a number with text")
    if op == "<":
        return a < b
    if op == "<=":
        return a <= b
    if op == ">":
        return a > b
    if op == ">=":
        return a >= b
    raise CalcError("comparison is not allowed")


def _power(base: float, exponent: float) -> float:
    if abs(exponent) > 1_000_000:
        raise CalcError("exponent is too large")
    try:
        result = base**exponent
    except (OverflowError, ValueError, ZeroDivisionError) as exc:
        raise CalcError("power failed") from exc
    if isinstance(result, complex) or not math.isfinite(float(result)):
        raise CalcError("power failed")
    return float(result)


def _round_half_up(value: float, places: int) -> float:
    try:
        quant = Decimal(1).scaleb(-places)
        return float(Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError) as exc:
        raise CalcError("rounding failed") from exc


def _call(name: str, args: list[Any]) -> Any:
    if name in ("MIN", "MAX", "SUM", "AVERAGE"):
        if not args:
            raise CalcError(f"{name} needs at least one number")
        numbers = [_number(arg) for arg in args]
        if name == "MIN":
            return min(numbers)
        if name == "MAX":
            return max(numbers)
        if name == "SUM":
            return sum(numbers)
        return sum(numbers) / len(numbers)
    if name == "ABS":
        if len(args) != 1:
            raise CalcError("ABS takes one number")
        return abs(_number(args[0]))
    if name == "SQRT":
        if len(args) != 1:
            raise CalcError("SQRT takes one number")
        value = _number(args[0])
        if value < 0:
            raise CalcError("SQRT of a negative number")
        return math.sqrt(value)
    if name in ("CEIL", "FLOOR"):
        if len(args) != 1:
            raise CalcError(f"{name} takes one number")
        value = _number(args[0])
        return float(math.ceil(value) if name == "CEIL" else math.floor(value))
    if name == "POW":
        if len(args) != 2:
            raise CalcError("POW takes two numbers")
        return _power(_number(args[0]), _number(args[1]))
    if name == "ROUND":
        if len(args) not in (1, 2):
            raise CalcError("ROUND takes a number and optional digits")
        value = _number(args[0])
        digits = 0 if len(args) == 1 else int(_number(args[1]))
        if digits < -6 or digits > 10:
            raise CalcError("ROUND digits are out of range")
        return _round_half_up(value, digits)
    if name == "DAYS":
        if len(args) != 2:
            raise CalcError("DAYS takes two dates")
        return float((_as_date(args[0]) - _as_date(args[1])).days)
    raise CalcError(f"function {name} is not allowed")


def eval_node(node: Any, env: dict[str, Any]) -> Any:
    kind = node[0]
    if kind == "num":
        return _number(node[1])
    if kind == "str":
        return node[1]
    if kind == "name":
        if node[1] not in env:
            raise CalcError(f"variable {node[1]} is not bound")
        return env[node[1]]
    if kind == "un":
        value = _number(eval_node(node[2], env))
        return -value if node[1] == "-" else value
    if kind == "bin":
        op = node[1]
        a = _number(eval_node(node[2], env))
        b = _number(eval_node(node[3], env))
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                raise CalcError("division by zero")
            return a / b
        if op == "%":
            if b == 0:
                raise CalcError("division by zero")
            return a % b
        if op == "**":
            return _power(a, b)
        raise CalcError("operator is not allowed; use + - * / or **")
    if kind == "cmp":
        return _compare(eval_node(node[2], env), eval_node(node[3], env), node[1])
    if kind == "call":
        name = node[1]
        if name not in FUNCTIONS:
            raise CalcError(f"function {node[1]} is not allowed")
        args = node[2]
        if name == "IF":
            if len(args) != 3:
                raise CalcError("IF takes a condition, a then value, and an else value")
            branch = args[1] if _truthy(eval_node(args[0], env)) else args[2]
            return eval_node(branch, env)
        return _call(name, [eval_node(arg, env) for arg in args])
    raise CalcError("expression uses syntax the engine does not allow")


def evaluate(expr: Any, env: dict[str, Any]) -> float:
    value = eval_node(parse_expression(expr), env)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CalcError("expression must produce one number")
    return _number(value)


def normalize_round(spec: Any) -> int | None:
    if spec is None:
        return 2
    if isinstance(spec, bool):
        raise CalcError("round must be 0dp, 2dp, 4dp, or none")
    if isinstance(spec, (int, float)):
        if float(spec) != int(spec) or int(spec) < 0 or int(spec) > 8:
            raise CalcError("round must be 0dp, 2dp, 4dp, or none")
        return int(spec)
    text = str(spec).strip().lower().replace(" ", "")
    if text in ("", "none", "raw", "exact"):
        return None
    match = re.fullmatch(r"(?:(\d+)dp|dp(\d+)|(\d+))", text)
    if not match:
        raise CalcError("round must be 0dp, 2dp, 4dp, or none")
    places = int(next(group for group in match.groups() if group is not None))
    if places > 8:
        raise CalcError("round must be 0dp, 2dp, 4dp, or none")
    return places


def apply_round(value: float, spec: Any) -> float:
    places = normalize_round(spec)
    return float(value) if places is None else _round_half_up(float(value), places)


def coerce_binding(value: Any) -> Any:
    if isinstance(value, bool):
        raise CalcError("bindings must be numbers or YYYY-MM-DD dates")
    if isinstance(value, (int, float)):
        return _number(value)
    if isinstance(value, str):
        text = value.strip()
        if NUMBER_RE.match(text):
            number = float(text)
            if math.isfinite(number):
                return number
        return value
    raise CalcError("bindings must be numbers or YYYY-MM-DD dates")


def names_in(node: Any, found: set[str] | None = None) -> set[str]:
    if found is None:
        found = set()
    kind = node[0]
    if kind == "name":
        found.add(node[1])
    elif kind in ("un",):
        names_in(node[2], found)
    elif kind in ("bin", "cmp"):
        names_in(node[2], found)
        names_in(node[3], found)
    elif kind == "call":
        for arg in node[2]:
            names_in(arg, found)
    return found


def _num_text(value: float) -> str:
    number = float(value)
    if number.is_integer() and abs(number) < 1e16:
        return str(int(number))
    return repr(number)


def to_source(node: Any) -> str:
    kind = node[0]
    if kind == "num":
        return _num_text(node[1])
    if kind == "str":
        return json.dumps(node[1])
    if kind == "name":
        return node[1]
    if kind == "un":
        return f"{node[1]}{to_source(node[2])}"
    if kind == "bin":
        return f"({to_source(node[2])} {node[1]} {to_source(node[3])})"
    if kind == "cmp":
        return f"({to_source(node[2])} {node[1]} {to_source(node[3])})"
    if kind == "call":
        return f"{node[1]}({', '.join(to_source(arg) for arg in node[2])})"
    raise CalcError("expression uses syntax the engine does not allow")


def build_steps(expr: str, env: dict[str, Any]) -> list[dict[str, Any]]:
    root = parse_expression(expr)
    nodes: list[Any] = []

    def walk(node: Any) -> None:
        kind = node[0]
        if kind == "bin":
            walk(node[2])
            walk(node[3])
            nodes.append(node)
        elif kind == "un":
            walk(node[2])
            nodes.append(node)
        elif kind == "cmp":
            walk(node[2])
            walk(node[3])
            nodes.append(node)
        elif kind == "call":
            for arg in node[2]:
                walk(arg)
            nodes.append(node)

    walk(root)
    steps: list[dict[str, Any]] = []
    for node in nodes[-MAX_STEPS:]:
        try:
            value = eval_node(node, env)
        except CalcError:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        steps.append({"label": to_source(node), "value": round(float(value), 10)})
    if not steps:
        steps.append({"label": expr.strip(), "value": round(evaluate(expr, env), 10)})
    return steps


# === ENGINE END ===


# -------------------------------------------------------------------- card reading


def extract_object(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if not text:
        return None
    candidates = [text]
    fenced = re.findall(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidates.extend(part.strip() for part in fenced)
    start = text.find("{")
    if start >= 0:
        depth = 0
        in_string = False
        escaped = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidates.append(text[start : idx + 1])
                    break
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(data, dict) and any(
            key in data for key in ("expression", "formula", "expr", "bindings")
        ):
            return data
    return None


def clean_unit(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text.lower() in ("null", "none", "n/a"):
        return None
    return text


def clean_assumptions(value: Any, round_spec: Any) -> list[str]:
    items: list[str] = []
    if isinstance(value, str):
        value = [value]
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str) and item.strip():
                text = " ".join(item.split())
                if text:
                    items.append(text[:200])
            if len(items) == MAX_ASSUMPTIONS:
                break
    if not items:
        try:
            places = normalize_round(round_spec)
        except CalcError:
            places = 2
        items = [
            "Values are used exactly as given in the request."
            if places is None
            else f"Values are used as given and the result is rounded to {places} decimal places."
        ]
    return items


def render(raw: str) -> str:
    data = extract_object(raw)
    if data is None:
        raise CalcError(
            "output one raw JSON object with expression, bindings, round, unit, and assumptions"
        )

    expr = data.get("expression", data.get("formula", data.get("expr")))
    if not isinstance(expr, str) or not expr.strip():
        raise CalcError("expression must be a non-empty formula string")

    bindings = data.get("bindings")
    if bindings is None:
        bindings = {}
    if not isinstance(bindings, dict):
        raise CalcError("bindings must be a JSON object of names to values")
    env: dict[str, Any] = {}
    for name, value in bindings.items():
        if not isinstance(name, str) or not name.isidentifier():
            raise CalcError("binding names must be plain identifiers")
        env[name] = coerce_binding(value)

    value = evaluate(expr, env)
    value = apply_round(value, data.get("round"))

    unit = clean_unit(data.get("unit", data.get("currency")))
    steps = build_steps(expr, env)
    assumptions = clean_assumptions(data.get("assumptions"), data.get("round"))
    return json.dumps(
        {
            "expression": expr.strip(),
            "value": value,
            "unit": unit,
            "steps": steps,
            "assumptions": assumptions,
        },
        ensure_ascii=False,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        print(render(raw))
    except CalcError as exc:
        print(f"FIX: {exc}. Fix the card and output it again.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
