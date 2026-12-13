#!/usr/bin/env python3
"""Deterministic two-layer checker for the formula-advisor Project 90 skill.

Layer 1 (`runtime`): reads the JSON case card from case["input"] and the candidate
output. It enforces one raw JSON object with exactly formula/result/explanation,
a formula that starts with "=", parses, uses only supported spreadsheet functions,
and evaluates on the given grid. When the case names a user formula, the candidate
must reproduce it exactly. The candidate's result must equal the value of its own
formula on the grid, so a wrong result is caught without ground truth.

Layer 2 (`grade`): runs Layer 1, then compares the candidate formula against the
hidden expected formula (exact for a user-supplied formula, whitespace/case
normalized for a recommended one) and the result against the expected value with a
1e-6 numeric tolerance.

The spreadsheet evaluator below is stdlib only: tokenizer, recursive-descent parser,
and a small function set (SUM, SUMIF, SUMIFS, COUNT, COUNTIF, COUNTIFS, AVERAGE,
MIN, MAX, IF, IFERROR, ROUND, ABS, TEXTJOIN, CONCAT, LEFT/RIGHT/MID, LEN, VLOOKUP,
INDEX, MATCH, AND, OR, NOT) plus arithmetic, concatenation, and comparison.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

MAX_FORMULA_LEN = 320
MAX_EXPLANATION_LEN = 300
SUPPORTED_FUNCTIONS = {
    "SUM",
    "SUMIF",
    "SUMIFS",
    "COUNT",
    "COUNTIF",
    "COUNTIFS",
    "AVERAGE",
    "MIN",
    "MAX",
    "IF",
    "IFERROR",
    "ROUND",
    "ABS",
    "TEXTJOIN",
    "CONCAT",
    "LEFT",
    "RIGHT",
    "MID",
    "LEN",
    "VLOOKUP",
    "INDEX",
    "MATCH",
    "AND",
    "OR",
    "NOT",
}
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
REQUIRED_KEYS = ("formula", "result", "explanation")


class FormulaError(Exception):
    """A spreadsheet error value such as #VALUE! or #N/A, with the Excel code."""

    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__(code if not detail else f"{code} ({detail})")


# --------------------------------------------------------------------------- grid


def col_to_index(letters: str) -> int:
    total = 0
    for ch in letters.upper():
        if not ("A" <= ch <= "Z"):
            raise FormulaError("#REF!", f"bad column {letters!r}")
        total = total * 26 + (ord(ch) - ord("A") + 1)
    return total


def index_to_col(index: int) -> str:
    out = ""
    n = index
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(ord("A") + rem) + out
    return out


CELL_RE = re.compile(r"^(\$?)([A-Za-z]{1,3})(\$?)([0-9]{1,5})$")


def parse_cell_ref(text: str) -> tuple[int, int]:
    m = CELL_RE.match(text.strip())
    if m is None:
        raise FormulaError("#REF!", f"bad cell reference {text!r}")
    return int(m.group(4)), col_to_index(m.group(2))


def _blank_to_empty(value: Any) -> Any:
    return "" if value is None else value


class Grid:
    """Rows 1 is the header row; data rows start at row 2, matching the input card."""

    def __init__(self, headers: Any, rows: Any) -> None:
        if not isinstance(headers, list) or not headers:
            raise ValueError("grid.headers must be a non-empty list")
        if not isinstance(rows, list):
            raise ValueError("grid.rows must be a list")
        self.headers = [str(h) for h in headers]
        self.rows = [
            [_blank_to_empty(cell) for cell in row]
            for row in rows
            if isinstance(row, list)
        ]
        self.ncols = len(self.headers)
        self.nrows = len(self.rows)

    def cell(self, row: int, col: int) -> Any:
        if row == 1:
            return self.headers[col - 1] if 1 <= col <= self.ncols else ""
        r = row - 2
        if 0 <= r < self.nrows and 1 <= col <= self.ncols:
            return self.rows[r][col - 1]
        return ""

    def matrix(self, row1: int, col1: int, row2: int, col2: int) -> list[list[Any]]:
        top, bottom = sorted((row1, row2))
        left, right = sorted((col1, col2))
        return [
            [self.cell(r, c) for c in range(left, right + 1)]
            for r in range(top, bottom + 1)
        ]


class Range:
    def __init__(self, values: list[list[Any]]) -> None:
        self.values = values

    def flat(self) -> list[Any]:
        return [cell for row in self.values for cell in row]

    def top_left(self) -> Any:
        if self.values and self.values[0]:
            return self.values[0][0]
        return ""


# ----------------------------------------------------------------------- tokenizer


TOKEN_RE = re.compile(
    r"\s*(?:"
    r"(?P<number>[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
    r'|(?P<string>"(?:[^"]|"")*")'
    r"|(?P<ref>\$?[A-Za-z]{1,3}\$?[0-9]{1,5}(?![A-Za-z0-9_]))"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_.]*)"
    r"|(?P<op><=|>=|<>|[-+*/^&=<>(),:]))"
)


def tokenize(formula: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    text = formula
    while pos < len(text):
        if text[pos:].strip() == "":
            break
        m = TOKEN_RE.match(text, pos)
        if m is None:
            raise FormulaError("#ERROR!", f"cannot read character {text[pos]!r}")
        kind = m.lastgroup or ""
        tokens.append((kind, m.group(kind)))
        pos = m.end()
    if not tokens:
        raise FormulaError("#ERROR!", "empty formula")
    return tokens


# -------------------------------------------------------------------------- parser


class Parser:
    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> tuple[str, str] | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> tuple[str, str]:
        token = self.peek()
        if token is None:
            raise FormulaError("#ERROR!", "unexpected end of formula")
        self.pos += 1
        return token

    def expect_op(self, op: str) -> None:
        kind, text = self.take()
        if kind != "op" or text != op:
            raise FormulaError("#ERROR!", f"expected {op!r}")

    def parse(self) -> Any:
        node = self.parse_comparison()
        if self.peek() is not None:
            raise FormulaError("#ERROR!", "trailing tokens in formula")
        return node

    def parse_comparison(self) -> Any:
        node = self.parse_concat()
        while True:
            token = self.peek()
            if (
                token
                and token[0] == "op"
                and token[1] in ("=", "<>", "<", ">", "<=", ">=")
            ):
                self.pos += 1
                node = ("bin", token[1], node, self.parse_concat())
            else:
                return node

    def parse_concat(self) -> Any:
        node = self.parse_additive()
        while True:
            token = self.peek()
            if token and token[0] == "op" and token[1] == "&":
                self.pos += 1
                node = ("bin", "&", node, self.parse_additive())
            else:
                return node

    def parse_additive(self) -> Any:
        node = self.parse_multiplicative()
        while True:
            token = self.peek()
            if token and token[0] == "op" and token[1] in ("+", "-"):
                self.pos += 1
                node = ("bin", token[1], node, self.parse_multiplicative())
            else:
                return node

    def parse_multiplicative(self) -> Any:
        node = self.parse_power()
        while True:
            token = self.peek()
            if token and token[0] == "op" and token[1] in ("*", "/"):
                self.pos += 1
                node = ("bin", token[1], node, self.parse_power())
            else:
                return node

    def parse_power(self) -> Any:
        node = self.parse_unary()
        token = self.peek()
        if token and token[0] == "op" and token[1] == "^":
            self.pos += 1
            return ("bin", "^", node, self.parse_power())
        return node

    def parse_unary(self) -> Any:
        token = self.peek()
        if token and token[0] == "op" and token[1] in ("+", "-"):
            self.pos += 1
            return ("un", token[1], self.parse_unary())
        return self.parse_primary()

    def parse_primary(self) -> Any:
        kind, text = self.take()
        if kind == "number":
            return ("num", float(text))
        if kind == "string":
            return ("str", text[1:-1].replace('""', '"'))
        if kind == "ref":
            row, col = parse_cell_ref(text)
            token = self.peek()
            if token and token[0] == "op" and token[1] == ":":
                self.pos += 1
                kind2, text2 = self.take()
                if kind2 != "ref":
                    raise FormulaError("#REF!", "range must end in a cell reference")
                row2, col2 = parse_cell_ref(text2)
                return ("range", (row, col), (row2, col2))
            return ("ref", (row, col))
        if kind == "name":
            upper = text.upper()
            token = self.peek()
            if token and token[0] == "op" and token[1] == "(":
                self.pos += 1
                args = self.parse_args()
                return ("func", upper, args)
            if upper == "TRUE":
                return ("bool", True)
            if upper == "FALSE":
                return ("bool", False)
            raise FormulaError("#NAME?", f"unknown name {text!r}")
        if kind == "op" and text == "(":
            node = self.parse_comparison()
            self.expect_op(")")
            return node
        raise FormulaError("#ERROR!", f"unexpected token {text!r}")

    def parse_args(self) -> list[Any]:
        args: list[Any] = []
        token = self.peek()
        if token and token[0] == "op" and token[1] == ")":
            self.pos += 1
            return args
        while True:
            token = self.peek()
            if token and token[0] == "op" and token[1] in (",", ")"):
                args.append(("blank",))
            else:
                args.append(self.parse_comparison())
            token = self.take()
            if token[0] != "op":
                raise FormulaError("#ERROR!", "expected , or ) in argument list")
            if token[1] == ")":
                return args
            if token[1] != ",":
                raise FormulaError("#ERROR!", "expected , or ) in argument list")


def parse_formula(formula: str) -> Any:
    text = str(formula).strip()
    if not text.startswith("="):
        raise FormulaError("#ERROR!", "formula must start with =")
    return Parser(tokenize(text[1:])).parse()


# ---------------------------------------------------------------------- evaluation


def to_number(value: Any) -> float:
    if isinstance(value, Range):
        value = value.top_left()
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return 0.0
        try:
            return float(text)
        except ValueError as exc:
            raise FormulaError("#VALUE!", f"{value!r} is not a number") from exc
    return 0.0


def to_text(value: Any) -> str:
    if isinstance(value, Range):
        value = value.top_left()
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    return str(value)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def truthy(value: Any) -> bool:
    if isinstance(value, Range):
        value = value.top_left()
    if isinstance(value, bool):
        return value
    if is_number(value):
        return float(value) != 0.0
    if isinstance(value, str):
        text = value.strip().upper()
        if text == "TRUE":
            return True
        if text in ("", "FALSE"):
            return False
        return True
    return False


def comparable(value: Any) -> float | str:
    if isinstance(value, Range):
        value = value.top_left()
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if is_number(value):
        return float(value)
    text = "" if value is None else str(value)
    return text.strip().casefold()


def compare_values(left: Any, right: Any, op: str) -> bool:
    a = comparable(left)
    b = comparable(right)
    if isinstance(a, float) and isinstance(b, float):
        pass
    elif isinstance(a, str) and isinstance(b, str):
        pass
    else:
        a = str(a)
        b = str(b)
    if op == "=":
        return a == b
    if op == "<>":
        return a != b
    if op == "<":
        return a < b
    if op == ">":
        return a > b
    if op == "<=":
        return a <= b
    if op == ">=":
        return a >= b
    raise FormulaError("#ERROR!", f"bad comparison {op!r}")


def wildcard_regex(text: str) -> re.Pattern[str]:
    out = ""
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "~" and i + 1 < len(text):
            out += re.escape(text[i + 1])
            i += 2
            continue
        if ch == "*":
            out += ".*"
        elif ch == "?":
            out += "."
        else:
            out += re.escape(ch)
        i += 1
    return re.compile("^" + out + "$", re.IGNORECASE | re.DOTALL)


def criteria_match(cell: Any, criteria: Any) -> bool:
    if isinstance(criteria, Range):
        criteria = criteria.top_left()
    if isinstance(criteria, bool):
        return isinstance(cell, bool) and cell is criteria
    if is_number(criteria):
        try:
            return abs(to_number(cell) - float(criteria)) <= 1e-9
        except FormulaError:
            return False
    text = "" if criteria is None else str(criteria)
    stripped = text.strip()
    m = re.match(r"^(<=|>=|<>|<|>|=)\s*(.*)$", stripped)
    if m:
        op, operand = m.group(1), m.group(2)
        try:
            value: Any = float(operand)
        except ValueError:
            value = operand
        try:
            return compare_values(cell, value, op)
        except FormulaError:
            return False
    if isinstance(cell, bool):
        return text.strip().upper() == ("TRUE" if cell else "FALSE")
    try:
        left: Any = (
            float(str(cell).strip())
            if not isinstance(cell, str)
            else float(cell.strip())
        )
    except (TypeError, ValueError):
        left = None
    try:
        right: Any = float(stripped)
    except ValueError:
        right = None
    if left is not None and right is not None:
        return abs(left - right) <= 1e-9
    cell_text = "" if cell is None else str(cell)
    if "*" in stripped or "?" in stripped or "~" in stripped:
        return bool(wildcard_regex(stripped).match(cell_text.strip()))
    return cell_text.strip().casefold() == stripped.casefold()


def numeric_cells(values: list[Any]) -> list[float]:
    out: list[float] = []
    for cell in values:
        if isinstance(cell, bool):
            continue
        if is_number(cell):
            out.append(float(cell))
        elif isinstance(cell, str) and cell.strip() != "":
            try:
                out.append(float(cell.strip()))
            except ValueError:
                continue
    return out


def as_range(node: Any, grid: Grid) -> Range:
    value = eval_node(node, grid)
    if isinstance(value, Range):
        return value
    raise FormulaError("#VALUE!", "expected a cell range")


def ranges_of(node: Any, grid: Grid) -> list[Any]:
    value = eval_node(node, grid)
    return value.flat() if isinstance(value, Range) else [value]


def numeric_args(args: list[Any], grid: Grid) -> list[float]:
    out: list[float] = []
    for arg in args:
        out.extend(numeric_cells(ranges_of(arg, grid)))
    return out


def find_exact(table: Range, needle: Any, column: int) -> int | None:
    for idx, row in enumerate(table.values):
        if not row:
            continue
        if criteria_match(row[0], needle) and not (
            isinstance(needle, str) and needle.strip().startswith(("<", ">", "="))
        ):
            if column - 1 < len(row):
                return idx
            raise FormulaError("#REF!", "column index past the table")
    return None


def call_function(name: str, args: list[Any], grid: Grid) -> Any:
    if name not in SUPPORTED_FUNCTIONS:
        raise FormulaError("#NAME?", f"unsupported function {name}")

    if name == "IF":
        if len(args) not in (2, 3):
            raise FormulaError("#VALUE!", "IF takes 2 or 3 arguments")
        if truthy(eval_node(args[0], grid)):
            return eval_node(args[1], grid)
        return eval_node(args[2], grid) if len(args) == 3 else ""

    if name == "IFERROR":
        if len(args) != 2:
            raise FormulaError("#VALUE!", "IFERROR takes 2 arguments")
        try:
            return eval_node(args[0], grid)
        except FormulaError:
            return eval_node(args[1], grid)

    if name == "AND":
        return all(truthy(value) for arg in args for value in ranges_of(arg, grid))
    if name == "OR":
        return any(truthy(value) for arg in args for value in ranges_of(arg, grid))
    if name == "NOT":
        if len(args) != 1:
            raise FormulaError("#VALUE!", "NOT takes 1 argument")
        return not truthy(eval_node(args[0], grid))

    if name == "SUM":
        return sum(numeric_args(args, grid))
    if name == "COUNT":
        return float(len(numeric_args(args, grid)))
    if name == "AVERAGE":
        nums = numeric_args(args, grid)
        if not nums:
            raise FormulaError("#DIV/0!", "AVERAGE of no numbers")
        return sum(nums) / len(nums)
    if name == "MIN":
        nums = numeric_args(args, grid)
        return min(nums) if nums else 0.0
    if name == "MAX":
        nums = numeric_args(args, grid)
        return max(nums) if nums else 0.0

    if name == "SUMIF":
        if len(args) not in (2, 3):
            raise FormulaError("#VALUE!", "SUMIF takes 2 or 3 arguments")
        crit_range = as_range(args[0], grid)
        criteria = eval_node(args[1], grid)
        sum_range = as_range(args[2], grid) if len(args) == 3 else crit_range
        crit_flat = crit_range.flat()
        sum_flat = sum_range.flat()
        if len(crit_flat) != len(sum_flat):
            raise FormulaError("#VALUE!", "SUMIF ranges differ in size")
        total = 0.0
        for cell, amount in zip(crit_flat, sum_flat):
            if criteria_match(cell, criteria):
                total += to_number(amount)
        return total

    if name == "SUMIFS":
        if len(args) < 3 or len(args) % 2 == 0:
            raise FormulaError("#VALUE!", "SUMIFS needs a sum range and criteria pairs")
        sum_flat = as_range(args[0], grid).flat()
        total = 0.0
        pairs = []
        for i in range(1, len(args), 2):
            pairs.append((as_range(args[i], grid).flat(), eval_node(args[i + 1], grid)))
        for flat, _ in pairs:
            if len(flat) != len(sum_flat):
                raise FormulaError("#VALUE!", "SUMIFS ranges differ in size")
        for idx, amount in enumerate(sum_flat):
            if all(criteria_match(flat[idx], crit) for flat, crit in pairs):
                total += to_number(amount)
        return total

    if name == "COUNTIF":
        if len(args) != 2:
            raise FormulaError("#VALUE!", "COUNTIF takes 2 arguments")
        crit_range = as_range(args[0], grid)
        criteria = eval_node(args[1], grid)
        return float(
            sum(1 for cell in crit_range.flat() if criteria_match(cell, criteria))
        )

    if name == "COUNTIFS":
        if len(args) < 2 or len(args) % 2 != 0:
            raise FormulaError("#VALUE!", "COUNTIFS needs criteria pairs")
        pairs = []
        for i in range(0, len(args), 2):
            pairs.append((as_range(args[i], grid).flat(), eval_node(args[i + 1], grid)))
        size = len(pairs[0][0])
        for flat, _ in pairs:
            if len(flat) != size:
                raise FormulaError("#VALUE!", "COUNTIFS ranges differ in size")
        return float(
            sum(
                1
                for idx in range(size)
                if all(criteria_match(flat[idx], crit) for flat, crit in pairs)
            )
        )

    if name == "ROUND":
        if len(args) != 2:
            raise FormulaError("#VALUE!", "ROUND takes 2 arguments")
        value = to_number(eval_node(args[0], grid))
        digits = int(to_number(eval_node(args[1], grid)))
        try:
            quant = Decimal(1).scaleb(-digits)
            rounded = Decimal(str(value)).quantize(quant, rounding=ROUND_HALF_UP)
        except (InvalidOperation, ValueError) as exc:
            raise FormulaError("#NUM!", "ROUND failed") from exc
        return float(rounded)

    if name == "ABS":
        if len(args) != 1:
            raise FormulaError("#VALUE!", "ABS takes 1 argument")
        return abs(to_number(eval_node(args[0], grid)))

    if name == "TEXTJOIN":
        if len(args) < 3:
            raise FormulaError(
                "#VALUE!", "TEXTJOIN needs a delimiter, a flag, and values"
            )
        delim = to_text(eval_node(args[0], grid))
        skip_empty = truthy(eval_node(args[1], grid))
        pieces: list[str] = []
        for arg in args[2:]:
            for value in ranges_of(arg, grid):
                text = to_text(value)
                if skip_empty and text == "":
                    continue
                pieces.append(text)
        return delim.join(pieces)

    if name == "CONCAT":
        return "".join(to_text(value) for arg in args for value in ranges_of(arg, grid))

    if name in ("LEFT", "RIGHT"):
        if len(args) not in (1, 2):
            raise FormulaError("#VALUE!", f"{name} takes 1 or 2 arguments")
        text = to_text(eval_node(args[0], grid))
        count = int(to_number(eval_node(args[1], grid))) if len(args) == 2 else 1
        if count < 0:
            raise FormulaError("#VALUE!", "negative count")
        return text[:count] if name == "LEFT" else (text[-count:] if count else "")

    if name == "MID":
        if len(args) != 3:
            raise FormulaError("#VALUE!", "MID takes 3 arguments")
        text = to_text(eval_node(args[0], grid))
        start = int(to_number(eval_node(args[1], grid)))
        count = int(to_number(eval_node(args[2], grid)))
        if start < 1 or count < 0:
            raise FormulaError("#VALUE!", "bad MID arguments")
        return text[start - 1 : start - 1 + count]

    if name == "LEN":
        if len(args) != 1:
            raise FormulaError("#VALUE!", "LEN takes 1 argument")
        return float(len(to_text(eval_node(args[0], grid))))

    if name == "VLOOKUP":
        if len(args) not in (3, 4):
            raise FormulaError("#VALUE!", "VLOOKUP takes 3 or 4 arguments")
        needle = eval_node(args[0], grid)
        table = as_range(args[1], grid)
        column = int(to_number(eval_node(args[2], grid)))
        approximate = truthy(eval_node(args[3], grid)) if len(args) == 4 else True
        if column < 1:
            raise FormulaError("#VALUE!", "bad column index")
        if not approximate:
            row_index = find_exact(table, needle, column)
            if row_index is None:
                raise FormulaError("#N/A", "no exact match")
            return table.values[row_index][column - 1]
        best: list[Any] | None = None
        for row in table.values:
            if not row:
                continue
            try:
                if to_number(row[0]) <= to_number(needle):
                    best = row
            except FormulaError:
                if str(row[0]).casefold() <= str(needle).casefold():
                    best = row
        if best is None or column > len(best):
            raise FormulaError("#N/A", "no approximate match")
        return best[column - 1]

    if name == "INDEX":
        if len(args) not in (2, 3):
            raise FormulaError("#VALUE!", "INDEX takes 2 or 3 arguments")
        array = eval_node(args[0], grid)
        row_num = int(to_number(eval_node(args[1], grid)))
        col_num = int(to_number(eval_node(args[2], grid))) if len(args) == 3 else 1
        if not isinstance(array, Range):
            return array if row_num == 1 and col_num == 1 else array
        values = array.values
        if row_num < 1 or row_num > len(values):
            raise FormulaError("#REF!", "INDEX row out of range")
        row = values[row_num - 1]
        if col_num < 1 or col_num > len(row):
            raise FormulaError("#REF!", "INDEX column out of range")
        return row[col_num - 1]

    if name == "MATCH":
        if len(args) not in (2, 3):
            raise FormulaError("#VALUE!", "MATCH takes 2 or 3 arguments")
        needle = eval_node(args[0], grid)
        values = as_range(args[1], grid).flat()
        mode = int(to_number(eval_node(args[2], grid))) if len(args) == 3 else 1
        if mode == 0:
            for idx, cell in enumerate(values):
                if criteria_match(cell, needle) and not (
                    isinstance(needle, str)
                    and needle.strip().startswith(("<", ">", "="))
                ):
                    return float(idx + 1)
            raise FormulaError("#N/A", "MATCH found no exact value")
        best_index: int | None = None
        best_value: float | None = None
        for idx, cell in enumerate(values):
            try:
                number = to_number(cell)
            except FormulaError:
                continue
            if mode > 0 and number <= to_number(needle):
                best_index, best_value = idx + 1, number
            elif mode < 0 and number >= to_number(needle):
                best_index, best_value = idx + 1, number
        if best_index is None:
            raise FormulaError("#N/A", "MATCH found no approximate value")
        return float(best_index)

    raise FormulaError("#NAME?", f"unsupported function {name}")


def eval_node(node: Any, grid: Grid) -> Any:
    kind = node[0]
    if kind == "num":
        return node[1]
    if kind == "str":
        return node[1]
    if kind == "bool":
        return node[1]
    if kind == "blank":
        return ""
    if kind == "ref":
        row, col = node[1]
        return grid.cell(row, col)
    if kind == "range":
        (row1, col1), (row2, col2) = node[1], node[2]
        return Range(grid.matrix(row1, col1, row2, col2))
    if kind == "un":
        value = to_number(eval_node(node[2], grid))
        return -value if node[1] == "-" else value
    if kind == "bin":
        op = node[1]
        left = eval_node(node[2], grid)
        right = eval_node(node[3], grid)
        if op in ("=", "<>", "<", ">", "<=", ">="):
            return compare_values(left, right, op)
        if op == "&":
            return to_text(left) + to_text(right)
        a = to_number(left)
        b = to_number(right)
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                raise FormulaError("#DIV/0!", "division by zero")
            return a / b
        if op == "^":
            try:
                return a**b
            except (OverflowError, ValueError) as exc:
                raise FormulaError("#NUM!", "power failed") from exc
        raise FormulaError("#ERROR!", f"bad operator {op!r}")
    if kind == "func":
        return call_function(node[1], node[2], grid)
    raise FormulaError("#ERROR!", "bad expression node")


def evaluate(formula: str, grid: Grid) -> Any:
    """Parse and evaluate one formula against a grid; returns a scalar value."""
    if not isinstance(formula, str):
        raise FormulaError("#ERROR!", "formula must be text")
    if len(formula) > MAX_FORMULA_LEN:
        raise FormulaError("#ERROR!", "formula is too long")
    value = eval_node(parse_formula(formula), grid)
    if isinstance(value, Range):
        return value.top_left()
    return value


# ---------------------------------------------------------------------- comparison


def normalize_formula(text: Any) -> str:
    """Whitespace-free, case-folded form for comparing two written formulas."""
    s = str(text or "").strip()
    s = (
        s.replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2018", "'")
        .replace("\u2019", "'")
    )
    s = re.sub(r"\s+", "", s)
    return s.upper()


def formula_value_equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left is right
    if is_number(left) and is_number(right):
        return abs(float(left) - float(right)) <= 1e-6
    if is_number(left) or is_number(right):
        return False
    if isinstance(left, str) and isinstance(right, str):
        return left == right
    return False


# -------------------------------------------------------------------- case reading


def parse_case_input(input_text: str) -> dict[str, Any]:
    try:
        data = json.loads(str(input_text))
    except (json.JSONDecodeError, TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def grid_from(case: dict[str, Any]) -> Grid | None:
    grid = case.get("grid")
    if not isinstance(grid, dict):
        return None
    try:
        return Grid(grid.get("headers"), grid.get("rows"))
    except (TypeError, ValueError):
        return None


def read_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = str(output).strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with formula, result, and explanation."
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


def _explanation_ok(text: str) -> str | None:
    if not isinstance(text, str):
        return "FIX: `explanation` must be a JSON string."
    stripped = text.strip()
    if not stripped:
        return "FIX: `explanation` must not be empty. Write one short sentence about what the formula does."
    if len(stripped) > MAX_EXPLANATION_LEN:
        return "FIX: `explanation` is too long. Use one short sentence."
    if len(stripped.split()) < 3:
        return "FIX: `explanation` is too short. Say in one sentence what the formula sums, counts, or finds."
    lowered = stripped.casefold()
    for marker in PLACEHOLDER_MARKERS:
        if marker in lowered:
            return "FIX: Remove placeholder or template text from `explanation`; write the real reason in plain words."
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
            f"FIX: Missing keys: {', '.join(missing)}. Output exactly formula, result, explanation."
        )
    if extra:
        fixes.append(
            f"FIX: Remove extra keys: {', '.join(extra)}. Output exactly formula, result, explanation."
        )
    if missing or extra:
        return fixes

    formula = data.get("formula")
    if not isinstance(formula, str) or not formula.strip():
        fixes.append(
            "FIX: `formula` must be a non-empty JSON string that starts with `=`."
        )
        return fixes
    if not formula.startswith("="):
        fixes.append("FIX: `formula` must start with `=` as its first character.")
        return fixes
    if "\n" in formula or len(formula) > MAX_FORMULA_LEN:
        fixes.append("FIX: `formula` must be one line under 320 characters.")
        return fixes

    result = data.get("result")
    if isinstance(result, bool):
        pass
    elif isinstance(result, (int, float)):
        if isinstance(result, float) and not math.isfinite(result):
            fixes.append("FIX: `result` must be a finite number, string, or boolean.")
            return fixes
    elif isinstance(result, str):
        if not result.strip():
            fixes.append("FIX: `result` must not be an empty string.")
            return fixes
    else:
        fixes.append(
            "FIX: `result` must be a number, string, or boolean (true/false), not null, a list, or an object."
        )
        return fixes

    explanation = data.get("explanation")
    problem = (
        _explanation_ok(explanation)
        if isinstance(explanation, str)
        else _explanation_ok(explanation or "")
    )
    if problem:
        fixes.append(problem)

    user_formula = case.get("user_formula")
    if isinstance(user_formula, str) and user_formula.strip():
        if formula != user_formula.strip():
            fixes.append(
                "FIX: The input gives `user_formula`; copy that formula exactly into `formula` without changing it."
            )
            return fixes

    grid = grid_from(case)
    if grid is None:
        return fixes

    try:
        value = evaluate(formula, grid)
    except FormulaError as exc:
        fixes.append(
            f"FIX: The formula cannot be evaluated on this grid ({exc.code}). "
            "Use only supported functions, real cell references, and the grid's own values."
        )
        return fixes
    if not isinstance(value, (int, float, bool, str)):
        fixes.append("FIX: The formula does not produce a single value on this grid.")
        return fixes

    if not formula_value_equal(value, result):
        fixes.append(
            "FIX: `result` is not the value this formula returns on the grid. "
            "Apply the formula to the grid cells in order and put that value in `result`."
        )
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
    exp_formula = expected.get("formula")
    if not isinstance(exp_formula, str):
        return ["FAIL: The case expected value must name a formula."]

    got_formula = str(data.get("formula") or "")
    case_card = parse_case_input(str(case.get("input", "")))
    user_formula = case_card.get("user_formula")
    if isinstance(user_formula, str) and user_formula.strip():
        if got_formula != exp_formula:
            errors.append(
                f"FAIL: formula = {got_formula!r}, expected the user formula {exp_formula!r}."
            )
    elif normalize_formula(got_formula) != normalize_formula(exp_formula):
        errors.append(f"FAIL: formula = {got_formula!r}, expected {exp_formula!r}.")

    if "result" not in expected:
        return errors
    exp_result = expected.get("result")
    got_result = data.get("result")
    if isinstance(exp_result, bool):
        if not isinstance(got_result, bool) or got_result is not exp_result:
            errors.append(f"FAIL: result = {got_result!r}, expected {exp_result!r}.")
    elif isinstance(exp_result, (int, float)):
        if isinstance(got_result, bool) or not isinstance(got_result, (int, float)):
            errors.append(
                f"FAIL: result = {got_result!r}, expected the number {exp_result!r}."
            )
        elif abs(float(got_result) - float(exp_result)) > 1e-6:
            errors.append(f"FAIL: result = {got_result!r}, expected {exp_result!r}.")
    elif isinstance(exp_result, str):
        if not isinstance(got_result, str) or got_result != exp_result:
            errors.append(f"FAIL: result = {got_result!r}, expected {exp_result!r}.")
    else:
        errors.append("FAIL: The case expected result has an unsupported type.")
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
