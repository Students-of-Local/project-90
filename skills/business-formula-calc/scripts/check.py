#!/usr/bin/env python3
"""Deterministic two-layer checker for the business-formula-calc Project 90 skill.

Layer 1 (`runtime`): reads the JSON request from case["input"] and the rendered output.
It enforces exactly expression/value/unit/steps/assumptions, a parseable expression
that uses the request's named inputs, steps that are expressions consistent with their
values, and a value equal to the expression evaluated on the request's own inputs with
the request's own rounding. A supplied formula must be reproduced exactly.

Layer 2 (`grade`): runs Layer 1, then compares the value against the hidden expected
value within 1e-6, the unit exactly, and, when the request supplied a formula, the
expression against the expected expression (whitespace normalized).

The evaluator is a small hand-written parser: arithmetic, `%`, `**`, parentheses, and
the functions MIN, MAX, ROUND, ABS, SUM, AVERAGE, IF, CEIL, FLOOR, POW, SQRT, DAYS.
No eval of arbitrary code, no code imports, no attribute access, no subscripts.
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
MAX_ASSUMPTIONS = 4
REQUIRED_KEYS = ("expression", "value", "unit", "steps", "assumptions")
PLACEHOLDER_MARKERS = (
    "{",
    "}",
    "...",
    "todo",
    "tbd",
    "placeholder",
    "xxx",
    "insert ",
    "<formula>",
)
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


# === ENGINE END ===# -------------------------------------------------------------------- case reading


def parse_case_input(input_text: str) -> dict[str, Any]:
    try:
        data = json.loads(str(input_text))
    except (json.JSONDecodeError, TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def env_from(case: dict[str, Any]) -> dict[str, Any] | None:
    inputs = case.get("inputs")
    if not isinstance(inputs, dict):
        return None
    env: dict[str, Any] = {}
    for name, value in inputs.items():
        if not isinstance(name, str) or not name.isidentifier():
            continue
        try:
            env[name] = coerce_binding(value)
        except CalcError:
            continue
    return env


def read_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = str(output).strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with expression, value, unit, steps, and assumptions."
        ]
    if "```" in raw:
        return None, ["FIX: Remove the code fence. Output ONLY the raw JSON object."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be exactly one JSON object starting with `{` and ending with `}`."
        ]
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, ValueError) as exc:
        return None, [
            f"FIX: Invalid JSON ({exc}). Use double quotes and no trailing commas."
        ]
    if not isinstance(data, dict):
        return None, ["FIX: The output must be a JSON object."]
    return data, []


def normalize_expr(value: Any) -> str:
    return re.sub(r"\s+", "", str(value or ""))


def _unit_key(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip().casefold()
    return value


def supplied_formula(case: dict[str, Any]) -> str | None:
    formula = case.get("formula")
    if isinstance(formula, str) and formula.strip():
        return formula.strip()
    return None


def check_runtime(input_text: str, output: str) -> list[str]:
    case = parse_case_input(input_text)
    data, fixes = read_output(output)
    if data is None:
        return fixes

    missing = [key for key in REQUIRED_KEYS if key not in data]
    extra = [key for key in data if key not in REQUIRED_KEYS]
    if missing:
        fixes.append(
            f"FIX: Missing keys: {', '.join(missing)}. Output exactly expression, value, unit, steps, assumptions."
        )
    if extra:
        fixes.append(
            f"FIX: Remove extra keys: {', '.join(extra)}. Output exactly expression, value, unit, steps, assumptions."
        )
    if missing or extra:
        return fixes

    expression = data.get("expression")
    if not isinstance(expression, str) or not expression.strip():
        return fixes + ["FIX: `expression` must be a non-empty formula string."]
    try:
        node = parse_expression(expression)
    except CalcError as exc:
        return fixes + [f"FIX: `expression` {exc}."]
    if node[0] in ("num", "str"):
        return fixes + [
            "FIX: `expression` must be a formula over the request's inputs, not a bare value."
        ]

    supplied = supplied_formula(case)
    if supplied is not None and normalize_expr(expression) != normalize_expr(supplied):
        return fixes + [
            "FIX: The request gives `formula`; copy it into `expression` exactly, without rewriting it."
        ]

    env = env_from(case)
    if env is not None and supplied is None and env and not (names_in(node) & set(env)):
        fixes.append(
            "FIX: `expression` must use the request's named inputs as variables, not bare numbers."
        )

    eval_error: CalcError | None = None
    expected_value: float | None = None
    if env is not None:
        try:
            expected_value = apply_round(evaluate(expression, env), case.get("round"))
        except CalcError as exc:
            eval_error = exc
            fixes.append(
                f"FIX: `expression` cannot be evaluated on the request's inputs ({exc})."
            )
    elif not supplied and names_in(node):
        fixes.append(
            "FIX: `expression` uses names but the request has no inputs object to bind them."
        )

    value = data.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        fixes.append("FIX: `value` must be a plain finite number.")
    elif not math.isfinite(float(value)):
        fixes.append("FIX: `value` must be a plain finite number.")
    elif expected_value is not None and abs(float(value) - expected_value) > 1e-6:
        fixes.append(
            "FIX: `value` is not this expression evaluated on the request's inputs with the request's rounding. "
            "Re-copy every binding and `round` exactly from the request; do not retype numbers."
        )

    expected_unit = None
    if isinstance(case.get("currency"), str) and case["currency"].strip():
        expected_unit = case["currency"].strip()
    elif isinstance(case.get("unit"), str) and case["unit"].strip():
        expected_unit = case["unit"].strip()
    unit = data.get("unit")
    if expected_unit is not None:
        if not isinstance(unit, str) or _unit_key(unit) != _unit_key(expected_unit):
            fixes.append(
                "FIX: `unit` must be the request's currency or unit exactly; copy it from the request."
            )
    elif unit is not None and not isinstance(unit, str):
        fixes.append("FIX: `unit` must be a string or null.")

    steps = data.get("steps")
    if not isinstance(steps, list) or not (1 <= len(steps) <= MAX_STEPS):
        fixes.append("FIX: `steps` must be a list of 1 to 8 steps.")
    else:
        for step in steps:
            if not isinstance(step, dict) or set(step.keys()) != {"label", "value"}:
                fixes.append(
                    "FIX: every step must be an object with only `label` and `value`."
                )
                break
            label = step.get("label")
            step_value = step.get("value")
            if not isinstance(label, str) or not label.strip() or len(label) > 160:
                fixes.append(
                    "FIX: every step `label` must be a short, non-empty expression."
                )
                break
            if isinstance(step_value, bool) or not isinstance(step_value, (int, float)):
                fixes.append("FIX: every step `value` must be a finite number.")
                break
            if not math.isfinite(float(step_value)):
                fixes.append("FIX: every step `value` must be a finite number.")
                break
            try:
                step_expr = parse_expression(label)
            except CalcError:
                fixes.append(
                    "FIX: every step `label` must be an expression over the request's inputs."
                )
                break
            if env is not None:
                try:
                    step_actual = eval_node(step_expr, env)
                except CalcError as exc:
                    fixes.append(
                        f"FIX: a step label cannot be evaluated on the request's inputs ({exc})."
                    )
                    break
                if isinstance(step_actual, bool) or not isinstance(
                    step_actual, (int, float)
                ):
                    fixes.append("FIX: every step `label` must produce one number.")
                    break
                if abs(float(step_actual) - float(step_value)) > 1e-6:
                    fixes.append(
                        "FIX: a step `value` does not match its own `label` on the request's inputs."
                    )
                    break
    if eval_error is not None:
        return fixes

    assumptions = data.get("assumptions")
    if not isinstance(assumptions, list) or not (
        1 <= len(assumptions) <= MAX_ASSUMPTIONS
    ):
        fixes.append("FIX: `assumptions` must be a list of 1 to 4 short sentences.")
    else:
        for item in assumptions:
            if not isinstance(item, str):
                fixes.append("FIX: every assumption must be a string.")
                break
            text = item.strip()
            if len(text) < 4 or len(text) > 240:
                fixes.append(
                    "FIX: every assumption must be a short, non-empty sentence."
                )
                break
            lowered = text.casefold()
            if any(marker in lowered for marker in PLACEHOLDER_MARKERS):
                fixes.append(
                    "FIX: Remove placeholder or template text from `assumptions`."
                )
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case.get("input", "")), output)
    if errors:
        return errors

    data, _ = read_output(output)
    if data is None:
        return ["FAIL: Output is not a JSON object."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: The case expected value must be a JSON object."]
    if "value" not in expected:
        return ["FAIL: The case expected value must include a value."]

    exp_value = expected.get("value")
    got_value = data.get("value")
    if isinstance(exp_value, bool) or not isinstance(exp_value, (int, float)):
        errors.append("FAIL: The case expected value must be a number.")
    elif (
        isinstance(got_value, bool)
        or not isinstance(got_value, (int, float))
        or abs(float(got_value) - float(exp_value)) > 1e-6
    ):
        errors.append(f"FAIL: value = {got_value!r}, expected {exp_value!r}.")

    if "unit" in expected:
        exp_unit = expected.get("unit")
        got_unit = data.get("unit")
        if _unit_key(got_unit) != _unit_key(exp_unit):
            errors.append(f"FAIL: unit = {got_unit!r}, expected {exp_unit!r}.")

    card = parse_case_input(str(case.get("input", "")))
    supplied = supplied_formula(card)
    exp_expr = expected.get("expression")
    if supplied is not None and isinstance(exp_expr, str):
        if normalize_expr(data.get("expression")) != normalize_expr(exp_expr):
            errors.append(
                f"FAIL: expression = {data.get('expression')!r}, expected the supplied formula {exp_expr!r}."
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
