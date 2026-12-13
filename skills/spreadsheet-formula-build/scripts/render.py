#!/usr/bin/env python3
"""Deterministic workbook engine for the spreadsheet-formula-build P90 skill.

The <=3B student only copies the business table and names the computed columns.
This script owns everything mechanical:

1. parses the bounded JSON card (`sheet_name`, `columns`, `rows`, `formula_columns`,
   `summary_rows`, `number_formats`);
2. resolves exact Excel A1 references for every column and row;
3. builds canonical Excel formulas (`=SUM(B2:B6)`, `=IF(D2>=60,"Breach","Met")`,
   `=(C2-B2)/B2`, `=SUMIF($A$2:$A$6,"West",$C$2:$C$6)`, `=SUMPRODUCT(...)/SUM(...)`);
4. evaluates every formula with exact `Decimal` arithmetic so each cached value is
   correct to the last digit;
5. emits one workbook JSON document holding BOTH `formula` and `value` per cell.

Nothing here reads the eval files or the case input: the card is the only input.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 34

MONEY_FORMAT = "#,##0.00"
PERCENT_FORMAT = "0.00%"
ALLOWED_FORMATS = {MONEY_FORMAT, PERCENT_FORMAT, "#,##0", "0.00", "0"}
MONEY_WORDS = (
    "budget",
    "actual",
    "cost",
    "revenue",
    "sales",
    "price",
    "spend",
    "amount",
    "profit",
    "expense",
    "payroll",
    "salary",
    "fee",
    "cash",
    "booking",
    "income",
    "turnover",
    "maintenance",
    "fuel",
    "wage",
    "invoice",
    "payment",
)
PERCENT_WORDS = ("%", "percent", "pct", "rate", "margin", "share")

RECIPE_ALIASES = {
    "sum": "SUM",
    "total": "SUM",
    "totals": "SUM",
    "sumtotal": "SUM",
    "average": "AVERAGE",
    "avg": "AVERAGE",
    "mean": "AVERAGE",
    "averageof": "AVERAGE",
    "min": "MIN",
    "minimum": "MIN",
    "lowest": "MIN",
    "minof": "MIN",
    "max": "MAX",
    "maximum": "MAX",
    "highest": "MAX",
    "maxof": "MAX",
    "count": "COUNT",
    "numberof": "COUNT",
    "countof": "COUNT",
    "variance": "VARIANCE",
    "var": "VARIANCE",
    "difference": "VARIANCE",
    "delta": "VARIANCE",
    "change": "VARIANCE",
    "budgetvariance": "VARIANCE",
    "variance%": "VARIANCE_PCT",
    "var%": "VARIANCE_PCT",
    "delta%": "VARIANCE_PCT",
    "change%": "VARIANCE_PCT",
    "variancepercent": "VARIANCE_PCT",
    "percentvariance": "VARIANCE_PCT",
    "pctvariance": "VARIANCE_PCT",
    "yoy": "YOY",
    "yoy%": "YOY",
    "yoygrowth": "YOY",
    "yoygrowth%": "YOY",
    "yearoveryear": "YOY",
    "yearoveryear%": "YOY",
    "growth": "YOY",
    "growth%": "YOY",
    "margin": "MARGIN",
    "margin%": "MARGIN",
    "grossmargin": "MARGIN",
    "grossmargin%": "MARGIN",
    "grossmarginpercent": "MARGIN",
    "grossmarginpct": "MARGIN",
    "if": "IF",
    "ifstatus": "IF",
    "status": "IF",
    "conditional": "IF",
    "sumif": "SUMIF",
    "sumifs": "SUMIF",
    "countif": "COUNTIF",
    "countifs": "COUNTIF",
    "pctoftotal": "PCT_OF_TOTAL",
    "%oftotal": "PCT_OF_TOTAL",
    "percentoftotal": "PCT_OF_TOTAL",
    "share": "PCT_OF_TOTAL",
    "shareoftotal": "PCT_OF_TOTAL",
    "share%": "PCT_OF_TOTAL",
    "weightedaverage": "WEIGHTED_AVERAGE",
    "weightedavg": "WEIGHTED_AVERAGE",
    "weightedmean": "WEIGHTED_AVERAGE",
    "weightedaverageprice": "WEIGHTED_AVERAGE",
    "exact": "EXACT",
    "asgiven": "EXACT",
    "literal": "EXACT",
    "writeformula": "EXACT",
}
PER_ROW_RECIPES = {
    "VARIANCE",
    "VARIANCE_PCT",
    "YOY",
    "MARGIN",
    "PCT_OF_TOTAL",
    "IF",
    "EXACT",
}
SUMMARY_RECIPES = {
    "SUM",
    "AVERAGE",
    "MIN",
    "MAX",
    "COUNT",
    "SUMIF",
    "COUNTIF",
    "WEIGHTED_AVERAGE",
    "EXACT",
}
BASE_WORDS = (
    "budget",
    "plan",
    "target",
    "forecast",
    "prior",
    "last",
    "previous",
    "baseline",
    "opening",
    "start",
)
COMPARE_WORDS = ("actual", "current", "this", "new", "revised", "closing", "end")
REVENUE_WORDS = ("revenue", "sales", "turnover", "income", "price", "billing")
COST_WORDS = (
    "cost",
    "cogs",
    "expense",
    "spend",
    "fees",
    "materials",
    "maintenance",
    "fuel",
)
WEIGHT_WORDS = (
    "units",
    "unit",
    "qty",
    "quantity",
    "volume",
    "weight",
    "share",
    "count",
    "seats",
)


class SheetError(Exception):
    """A formula could not be built, parsed, or evaluated."""


# --------------------------------------------------------------------------- A1 helpers


def column_letters(index: int) -> str:
    letters = ""
    n = index
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def column_number(letters: str) -> int:
    number = 0
    for ch in letters.upper():
        number = number * 26 + (ord(ch) - 64)
    return number


def cell_ref(col_index: int, row: int) -> str:
    return f"{column_letters(col_index)}{row}"


def split_ref(ref: str) -> tuple[int, int]:
    match = re.fullmatch(r"\$?([A-Za-z]{1,3})\$?(\d+)", ref.strip())
    if not match:
        raise SheetError(f"`{ref}` is not an A1 cell reference")
    return column_number(match.group(1)), int(match.group(2))


# --------------------------------------------------------------------------- cell parsing


def parse_cell(raw: object) -> object:
    """Turn one raw cell into text or an exact Decimal. Keeps text verbatim otherwise."""
    if raw is None:
        return ""
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, int):
        return Decimal(raw)
    if isinstance(raw, float):
        return Decimal(str(raw))
    text = str(raw).strip()
    if text == "":
        return ""
    body = text
    negative = False
    if body.startswith("(") and body.endswith(")"):
        negative = True
        body = body[1:-1].strip()
    percent = body.endswith("%")
    if percent:
        body = body[:-1].strip()
    for token in ("$", "€", "£", "¥", "USD", "EUR", "GBP", ","):
        body = body.replace(token, "")
    body = body.strip()
    if body in ("", "-", "n/a", "N/A"):
        return ""
    try:
        value = Decimal(body)
    except InvalidOperation:
        return text
    if percent:
        value = value / Decimal(100)
    if negative:
        value = -value
    return value


def number_text(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    return text


def display_text(value: object) -> str:
    if isinstance(value, Decimal):
        return number_text(value)
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return str(value)


# --------------------------------------------------------------------------- formula parsing


class RangeVals:
    __slots__ = ("values",)

    def __init__(self, values: list) -> None:
        self.values = values


_TOKEN_RE = re.compile(
    r"(?P<num>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)"
    r'|(?P<text>"(?:[^"]|"")*")'
    r"|(?P<range>\$?[A-Za-z]{1,3}\$?\d+:\$?[A-Za-z]{1,3}\$?\d+)"
    r"|(?P<ref>\$?[A-Za-z]{1,3}\$?\d+)"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<op><=|>=|<>|[=<>+\-*/^&%(),])"
    r"|(?P<space>\s+)"
)


def _tokenize(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(text):
        match = _TOKEN_RE.match(text, pos)
        if not match:
            raise SheetError(
                f"cannot read `{text[pos : pos + 12]}` in formula `{text}`"
            )
        pos = match.end()
        kind = match.lastgroup or ""
        if kind == "space":
            continue
        tokens.append((kind, match.group(0)))
    tokens.append(("end", ""))
    return tokens


class _Parser:
    def __init__(self, text: str) -> None:
        self.text = text
        self.tokens = _tokenize(text)
        self.pos = 0

    def peek(self) -> tuple[str, str]:
        return self.tokens[self.pos]

    def take(self) -> tuple[str, str]:
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def expect(self, value: str) -> None:
        kind, text = self.take()
        if text != value:
            raise SheetError(f"expected `{value}` in formula `{self.text}`")

    def parse(self):
        node = self.compare()
        if self.peek()[0] != "end":
            raise SheetError(f"unexpected `{self.peek()[1]}` in formula `{self.text}`")
        return node

    def compare(self):
        node = self.concat()
        while self.peek()[0] == "op" and self.peek()[1] in (
            "=",
            "<>",
            "<",
            "<=",
            ">",
            ">=",
        ):
            op = self.take()[1]
            node = ("bin", op, node, self.concat())
        return node

    def concat(self):
        node = self.additive()
        while self.peek()[0] == "op" and self.peek()[1] == "&":
            self.take()
            node = ("bin", "&", node, self.additive())
        return node

    def additive(self):
        node = self.multiplicative()
        while self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            node = ("bin", op, node, self.multiplicative())
        return node

    def multiplicative(self):
        node = self.unary()
        while self.peek()[0] == "op" and self.peek()[1] in ("*", "/"):
            op = self.take()[1]
            node = ("bin", op, node, self.unary())
        return node

    def unary(self):
        if self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            operand = self.unary()
            return ("neg", operand) if op == "-" else operand
        return self.power()

    def power(self):
        node = self.primary()
        while self.peek()[0] == "op" and self.peek()[1] == "^":
            self.take()
            node = ("bin", "^", node, self.unary())
        return node

    def primary(self):
        kind, text = self.take()
        if kind == "num":
            return ("num", Decimal(text))
        if kind == "text":
            return ("str", text[1:-1].replace('""', '"'))
        if kind == "range":
            left, right = text.split(":", 1)
            return ("range", left, right)
        if kind == "ref":
            return ("ref", text)
        if kind == "name":
            upper = text.upper()
            if upper in ("TRUE", "FALSE"):
                return ("bool", upper == "TRUE")
            if self.peek()[1] == "(":
                self.take()
                args = []
                if self.peek()[1] != ")":
                    args.append(self.compare())
                    while self.peek()[1] == ",":
                        self.take()
                        args.append(self.compare())
                self.expect(")")
                return ("func", upper, args)
            raise SheetError(f"unknown name `{text}` in formula `{self.text}`")
        if kind == "op" and text == "(":
            node = self.compare()
            self.expect(")")
            return node
        raise SheetError(f"unexpected `{text}` in formula `{self.text}`")


def parse_formula(expression: str):
    text = expression.strip()
    if text.startswith("="):
        text = text[1:]
    if not text:
        raise SheetError("formula is empty")
    return _Parser(text).parse()


def _as_number(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        return Decimal(1 if value else 0)
    if isinstance(value, RangeVals):
        raise SheetError("a range cannot be used as a single number")
    text = str(value).strip()
    if text == "":
        return Decimal(0)
    try:
        return Decimal(text)
    except InvalidOperation:
        raise SheetError(f"`{text}` is not a number")


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, Decimal):
        return value != 0
    if isinstance(value, RangeVals):
        raise SheetError("a range cannot be used as a condition")
    return str(value).strip() != ""


def _flatten(values: list) -> list:
    flat: list = []
    for value in values:
        if isinstance(value, RangeVals):
            flat.extend(value.values)
        else:
            flat.append(value)
    return flat


def _numeric_list(values: list) -> list[Decimal]:
    numbers = []
    for value in _flatten(values):
        if isinstance(value, Decimal):
            numbers.append(value)
        elif isinstance(value, bool):
            numbers.append(Decimal(1 if value else 0))
        elif isinstance(value, str) and value.strip() != "":
            try:
                numbers.append(Decimal(value.strip()))
            except InvalidOperation:
                continue
    return numbers


def _compare(op: str, left: object, right: object) -> bool:
    if isinstance(left, Decimal) and isinstance(right, Decimal):
        first, second = left, right
    else:
        first = display_text(left).casefold()
        second = display_text(right).casefold()
    if op == "=":
        return first == second
    if op == "<>":
        return first != second
    if op == "<":
        return first < second
    if op == "<=":
        return first <= second
    if op == ">":
        return first > second
    if op == ">=":
        return first >= second
    raise SheetError(f"unknown comparison `{op}`")


def _criteria_match(value: object, criteria: object) -> bool:
    if isinstance(criteria, Decimal):
        return isinstance(value, Decimal) and value == criteria
    text = str(criteria).strip()
    match = re.match(r"^(<=|>=|<>|=|<|>)?\s*(.*)$", text)
    op = (match.group(1) or "=") if match else "="
    rest = (match.group(2) if match else text).strip()
    candidate = rest.replace(",", "").replace("$", "")
    try:
        number = Decimal(candidate)
    except InvalidOperation:
        number = None
    if number is not None and isinstance(value, Decimal):
        return _compare(op, value, number)
    left = display_text(value).casefold()
    right = rest.casefold()
    if op == "=":
        return left == right
    if op == "<>":
        return left != right
    return _compare(op, left, right)


def _call(name: str, args: list, sheet: "Sheet") -> object:
    if name == "SUM":
        return sum(_numeric_list([_eval(arg, sheet) for arg in args]), Decimal(0))
    if name == "AVERAGE":
        numbers = _numeric_list([_eval(arg, sheet) for arg in args])
        if not numbers:
            raise SheetError("AVERAGE over an empty range")
        return sum(numbers, Decimal(0)) / Decimal(len(numbers))
    if name == "MIN":
        numbers = _numeric_list([_eval(arg, sheet) for arg in args])
        if not numbers:
            raise SheetError("MIN over an empty range")
        return min(numbers)
    if name == "MAX":
        numbers = _numeric_list([_eval(arg, sheet) for arg in args])
        if not numbers:
            raise SheetError("MAX over an empty range")
        return max(numbers)
    if name == "COUNT":
        return Decimal(len(_numeric_list([_eval(arg, sheet) for arg in args])))
    if name == "COUNTA":
        return Decimal(
            sum(
                1
                for value in _flatten([_eval(arg, sheet) for arg in args])
                if display_text(value).strip() != ""
            )
        )
    if name == "ROUND":
        value = _as_number(_eval(args[0], sheet))
        digits = int(_as_number(_eval(args[1], sheet)))
        quantum = Decimal(1).scaleb(-digits)
        return value.quantize(quantum, rounding=ROUND_HALF_UP)
    if name == "ABS":
        return abs(_as_number(_eval(args[0], sheet)))
    if name == "IF":
        condition = _as_bool(_eval(args[0], sheet))
        if condition:
            return _eval(args[1], sheet) if len(args) > 1 else True
        return _eval(args[2], sheet) if len(args) > 2 else ""
    if name == "AND":
        return all(_as_bool(_eval(arg, sheet)) for arg in args)
    if name == "OR":
        return any(_as_bool(_eval(arg, sheet)) for arg in args)
    if name == "SUMIF":
        if len(args) < 2:
            raise SheetError("SUMIF needs a range and a criteria")
        criteria = _eval(args[1], sheet)
        values = _flatten([_eval(args[0], sheet)])
        sums = _flatten([_eval(args[2], sheet)]) if len(args) > 2 else values
        if len(sums) != len(values):
            raise SheetError("SUMIF range and sum range must be the same size")
        total = Decimal(0)
        for index, value in enumerate(values):
            if _criteria_match(value, criteria):
                target = sums[index]
                if isinstance(target, Decimal):
                    total += target
        return total
    if name == "COUNTIF":
        if len(args) < 2:
            raise SheetError("COUNTIF needs a range and a criteria")
        criteria = _eval(args[1], sheet)
        values = _flatten([_eval(args[0], sheet)])
        return Decimal(sum(1 for value in values if _criteria_match(value, criteria)))
    if name == "SUMPRODUCT":
        arrays = [_flatten([_eval(arg, sheet)]) for arg in args]
        if not arrays:
            raise SheetError("SUMPRODUCT needs at least one range")
        size = len(arrays[0])
        if any(len(array) != size for array in arrays):
            raise SheetError("SUMPRODUCT ranges must be the same size")
        total = Decimal(0)
        for index in range(size):
            product = Decimal(1)
            for array in arrays:
                item = array[index]
                product *= item if isinstance(item, Decimal) else Decimal(0)
            total += product
        return total
    raise SheetError(f"unsupported function `{name}`")


def _eval(node, sheet: "Sheet") -> object:
    kind = node[0]
    if kind == "num" or kind == "str" or kind == "bool":
        return node[1]
    if kind == "ref":
        return sheet.cell(node[1])
    if kind == "range":
        return RangeVals(sheet.range_values(node[1], node[2]))
    if kind == "neg":
        return -_as_number(_eval(node[1], sheet))
    if kind == "func":
        return _call(node[1], node[2], sheet)
    if kind == "bin":
        op = node[1]
        left = _eval(node[2], sheet)
        right = _eval(node[3], sheet)
        if op == "&":
            return display_text(left) + display_text(right)
        if op in ("=", "<>", "<", "<=", ">", ">="):
            return _compare(op, left, right)
        if op == "+":
            return _as_number(left) + _as_number(right)
        if op == "-":
            return _as_number(left) - _as_number(right)
        if op == "*":
            return _as_number(left) * _as_number(right)
        if op == "/":
            divisor = _as_number(right)
            if divisor == 0:
                raise SheetError("division by zero")
            return _as_number(left) / divisor
        if op == "^":
            return _as_number(left) ** int(_as_number(right))
    raise SheetError(f"cannot evaluate `{node[0]}`")


class Sheet:
    """Formula grid with lazy evaluation, memoisation, and circular-reference detection."""

    def __init__(self, grid: dict, last_row: int, last_col: int) -> None:
        self.grid = grid
        self.last_row = last_row
        self.last_col = last_col
        self.memo: dict[str, object] = {}
        self.active: set[str] = set()
        self.parsed: dict[str, object] = {}

    def _check(self, col: int, row: int, ref: str) -> None:
        if row < 1 or col < 1 or row > self.last_row or col > self.last_col:
            raise SheetError(f"`{ref}` is outside the used range")

    def cell(self, ref: str) -> object:
        col, row = split_ref(ref)
        key = f"{column_letters(col)}{row}"
        self._check(col, row, key)
        if key in self.memo:
            return self.memo[key]
        if key in self.active:
            raise SheetError(f"circular reference at {key}")
        item = self.grid.get(key)
        if item is None:
            value: object = ""
        elif item[0] == "v":
            value = item[1]
        else:
            self.active.add(key)
            try:
                node = self.parsed.get(key)
                if node is None:
                    node = parse_formula(item[1])
                    self.parsed[key] = node
                value = _eval(node, self)
            finally:
                self.active.discard(key)
        self.memo[key] = value
        return value

    def range_values(self, first: str, second: str) -> list:
        col1, row1 = split_ref(first)
        col2, row2 = split_ref(second)
        top, bottom = min(row1, row2), max(row1, row2)
        left, right = min(col1, col2), max(col1, col2)
        values = []
        for row in range(top, bottom + 1):
            for col in range(left, right + 1):
                values.append(self.cell(f"{column_letters(col)}{row}"))
        return values


# --------------------------------------------------------------------------- card parsing


def _strip_fences(text: str) -> str:
    if "```" in text:
        text = re.sub(r"```[A-Za-z0-9_-]*", "", text)
    return text.strip()


def _object_slice(text: str) -> str | None:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    return text[start : end + 1]


def _load_card(raw_text: str) -> tuple[dict | None, list[str]]:
    raw = _strip_fences(raw_text)
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: "
            "sheet_name, columns, rows, formula_columns, summary_rows, number_formats."
        ]
    body = _object_slice(raw)
    if body is None:
        return None, [
            "FIX: Output must be one JSON object starting with `{` and ending with `}`."
        ]
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        repaired = re.sub(r",\s*([}\]])", r"\1", body)
        repaired = repaired.replace("“", '"').replace("”", '"').replace("’", "'")
        try:
            data = json.loads(repaired)
        except json.JSONDecodeError as exc:
            return None, [
                f"FIX: Invalid JSON ({exc}). Keep every string in double quotes and "
                "remove trailing commas."
            ]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _norm_key(text: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _pick(mapping: dict, *names: str):
    normalized = {_norm_key(key): value for key, value in mapping.items()}
    for name in names:
        key = _norm_key(name)
        if key in normalized:
            return normalized[key]
    return None


def _recipe_key(text: object) -> str:
    return re.sub(r"[\s_\-]+", "", str(text).lower())


def _header_recipe(header: str) -> str | None:
    flat = _norm_key(header)
    if not flat:
        return None
    has_percent = "%" in header or "percent" in flat or "pct" in flat
    if "margin" in flat:
        return "MARGIN"
    if "yoy" in flat or "yearoveryear" in flat or "growth" in flat:
        return "YOY"
    if (
        "variance" in flat
        or "delta" in flat
        or "difference" in flat
        or "change" in flat
    ):
        return "VARIANCE_PCT" if has_percent else "VARIANCE"
    if "share" in flat or "oftotal" in flat or "pctoftotal" in flat:
        return "PCT_OF_TOTAL"
    if "weighted" in flat:
        return "WEIGHTED_AVERAGE"
    if "average" in flat or "avg" in flat or "mean" in flat:
        return "AVERAGE"
    if "count" in flat:
        return "COUNT"
    if "highest" in flat:
        return "MAX"
    if "lowest" in flat:
        return "MIN"
    if "max" in flat:
        return "MAX"
    if "min" in flat:
        return "MIN"
    if "total" in flat or "sum" in flat:
        return "SUM"
    return None


def resolve_recipe(spec: dict, header: str) -> str | None:
    raw = spec.get("formula")
    if raw is None:
        raw = spec.get("recipe")
    if raw is None:
        raw = spec.get("kind")
    if raw is not None:
        key = _recipe_key(str(raw))
        if key in RECIPE_ALIASES:
            return RECIPE_ALIASES[key]
        inferred = _header_recipe(str(raw))
        if inferred is not None:
            return inferred
    return _header_recipe(header)


def _index_of(columns: list[str], name: object) -> int | None:
    if name is None:
        return None
    text = str(name).strip()
    if not text:
        return None
    for index, column in enumerate(columns):
        if column == text:
            return index
    lowered = text.casefold()
    for index, column in enumerate(columns):
        if column.casefold() == lowered:
            return index
    flat = _norm_key(text)
    for index, column in enumerate(columns):
        if _norm_key(column) == flat:
            return index
    for index, column in enumerate(columns):
        if flat and flat in _norm_key(column):
            return index
    return None


def _find_words(
    columns: list[str], words: tuple[str, ...], skip: set[int]
) -> int | None:
    for index, column in enumerate(columns):
        if index in skip:
            continue
        flat = column.casefold()
        if any(word in flat for word in words):
            return index
    return None


def _source_list(spec: dict) -> list[str]:
    for key in ("columns", "inputs", "sources", "from", "using"):
        value = spec.get(key)
        if isinstance(value, list) and value:
            return [str(item) for item in value]
        if isinstance(value, str) and value.strip():
            return [part.strip() for part in re.split(r"[,/+]", value) if part.strip()]
    return []


def _ordered_pair(
    columns: list[str], first: int, second: int, recipe: str
) -> tuple[int, int]:
    """Put the baseline column first for variance/growth; revenue first for margin."""
    a_name = columns[first].casefold()
    b_name = columns[second].casefold()
    if recipe == "MARGIN":
        if any(word in b_name for word in REVENUE_WORDS) and not any(
            word in a_name for word in REVENUE_WORDS
        ):
            return second, first
        return first, second
    a_base = any(word in a_name for word in BASE_WORDS)
    b_base = any(word in b_name for word in BASE_WORDS)
    if b_base and not a_base:
        return second, first
    year_a = re.search(r"(19|20)\d{2}", a_name)
    year_b = re.search(r"(19|20)\d{2}", b_name)
    if year_a and year_b and int(year_b.group(0)) < int(year_a.group(0)):
        return second, first
    return first, second


def _default_format(header: str, recipe: str | None) -> str | None:
    if recipe in ("VARIANCE_PCT", "YOY", "MARGIN", "PCT_OF_TOTAL"):
        return PERCENT_FORMAT
    if recipe == "VARIANCE":
        return MONEY_FORMAT
    flat = header.casefold()
    if "%" in header or any(word in flat for word in PERCENT_WORDS):
        return PERCENT_FORMAT
    if any(word in flat for word in MONEY_WORDS):
        return MONEY_FORMAT
    return None


def _quote(text: object) -> str:
    return '"' + str(text).replace('"', '""') + '"'


def _normalize_expression(expression: str) -> str:
    text = str(expression).strip()
    if not text:
        raise SheetError("the exact formula is empty")
    if not text.startswith("="):
        text = "=" + text
    out: list[str] = []
    in_text = False
    for ch in text:
        if ch == '"':
            in_text = not in_text
            out.append(ch)
        elif in_text:
            out.append(ch)
        elif ch.isspace():
            continue
        else:
            out.append(ch.upper())
    return "".join(out)


def _fill_down(expression: str, offset: int) -> str:
    """Shift relative row references by `offset`, exactly like filling a formula down."""
    if offset == 0:
        return expression
    pattern = re.compile(r"(\$?)([A-Z]{1,3})(\$?)(\d+)")

    def shift(match: re.Match) -> str:
        col_anchor, col, row_anchor, row = match.groups()
        new_row = row if row_anchor else str(int(row) + offset)
        return f"{col_anchor}{col}{row_anchor}{new_row}"

    parts = expression.split('"')
    for index in range(0, len(parts), 2):
        parts[index] = pattern.sub(shift, parts[index])
    return '"'.join(parts)


# --------------------------------------------------------------------------- workbook build


def _matrix(rows: object, columns: list[str]) -> tuple[list[list[object]], list[str]]:
    if isinstance(rows, str):
        lines = [line for line in rows.splitlines() if line.strip()]
        rows = [[part.strip() for part in re.split(r"[|\t]", line)] for line in lines]
    if not isinstance(rows, list):
        return [], [
            "FIX: `rows` must be a JSON array of arrays, one array per DATA line."
        ]
    matrix: list[list[object]] = []
    fixes: list[str] = []
    for position, row in enumerate(rows):
        if isinstance(row, dict):
            matrix.append([row.get(column, "") for column in columns])
        elif isinstance(row, list):
            matrix.append(list(row))
        else:
            fixes.append(f"FIX: row {position + 1} of `rows` must be a JSON array.")
    return matrix, fixes


def render_card(raw_text: str) -> tuple[str | None, list[str]]:
    card, fixes = _load_card(raw_text)
    if card is None:
        return None, fixes

    sheet_name = _pick(card, "sheet_name", "sheetName", "sheet", "tab")
    columns_raw = _pick(card, "columns", "headers", "header")
    rows_raw = _pick(card, "rows", "data", "records")
    specs_raw = _pick(card, "formula_columns", "formulaColumns", "formulas", "computed")
    summary_raw = _pick(card, "summary_rows", "summaryRows", "summaries", "summary")
    formats_raw = _pick(card, "number_formats", "numberFormats", "formats")

    if not isinstance(sheet_name, str) or not sheet_name.strip():
        return None, ["FIX: `sheet_name` must be the SHEET name copied from the input."]
    sheet_name = sheet_name.strip()

    if not isinstance(columns_raw, list) or not columns_raw:
        return None, [
            "FIX: `columns` must be a non-empty JSON array of header strings."
        ]
    columns = [str(column).strip() for column in columns_raw]
    if any(column == "" for column in columns):
        return None, [
            "FIX: every entry in `columns` must be a non-empty header string."
        ]
    seen: dict[str, int] = {}
    for column in columns:
        key = column.casefold()
        if key in seen:
            return None, [
                f"FIX: header `{column}` appears twice in `columns`. Use each header once."
            ]
        seen[key] = 1

    if isinstance(specs_raw, dict):
        specs_raw = [
            {"header": key, "formula": value} for key, value in specs_raw.items()
        ]
    if specs_raw is None:
        specs_raw = []
    if not isinstance(specs_raw, list):
        return None, [
            "FIX: `formula_columns` must be a JSON array (use [] when there are none)."
        ]
    specs = [spec for spec in specs_raw if isinstance(spec, dict)]

    if isinstance(summary_raw, dict):
        summary_raw = summary_raw.get("rows", [])
    if summary_raw is None:
        summary_raw = []
    if not isinstance(summary_raw, list):
        return None, [
            "FIX: `summary_rows` must be a JSON array (use [] when there are none)."
        ]
    summaries = [item for item in summary_raw if isinstance(item, dict)]

    formats_in: dict[str, str] = {}
    if isinstance(formats_raw, dict):
        for key, value in formats_raw.items():
            formats_in[str(key)] = str(value)

    matrix, row_fixes = _matrix(rows_raw, columns)
    if row_fixes:
        return None, row_fixes
    if not matrix:
        return None, [
            "FIX: `rows` is empty. Copy one array per DATA line from the input."
        ]

    computed: dict[int, dict] = {}
    for spec in specs:
        header = spec.get("header")
        if header is None:
            header = spec.get("column")
        index = _index_of(columns, header)
        if index is None:
            return None, [
                f"FIX: computed column `{header}` is missing from `columns`. Add every column the "
                'ASK names, in the ASK order, and leave its row cells as "".'
            ]
        computed[index] = spec

    # A column whose cells are all blank and that has no spec is resolved automatically.
    width = len(columns)
    for row in matrix:
        if len(row) < width:
            while len(row) < width:
                row.append("")
        elif len(row) > width:
            extras = [str(cell).strip() for cell in row[width:]]
            if any(extras):
                return None, [
                    f"FIX: a row has {len(row)} cells but `columns` has {width}. "
                    'Give exactly one cell per column and "" for computed columns.'
                ]
            del row[width:]
    for index, column in enumerate(columns):
        if index in computed:
            continue
        if all(str(row[index]).strip() == "" for row in matrix):
            found = {"header": column}
            recipe = resolve_recipe(found, column)
            if recipe is not None:
                computed[index] = found

    data_row_count = len(matrix)
    last_data_row = data_row_count + 1
    grid: dict[str, tuple] = {}
    values: dict[str, object] = {}

    for row_index, row in enumerate(matrix):
        row_number = row_index + 2
        for col_index in range(width):
            if col_index in computed:
                continue
            value = parse_cell(row[col_index])
            ref = cell_ref(col_index + 1, row_number)
            grid[ref] = ("v", value)
            values[ref] = value

    def letters(index: int) -> str:
        return column_letters(index + 1)

    def resolve_sources(spec: dict, header: str, recipe: str) -> tuple[str, list[int]]:
        named = _source_list(spec)
        indices: list[int] = []
        for name in named:
            index = _index_of(columns, name)
            if index is None:
                raise SheetError(
                    f"FIX: column `{name}` named by `{header}` is not in `columns` "
                    f"({', '.join(columns)})."
                )
            indices.append(index)
        if indices:
            return "named", indices
        used = set(computed.keys())
        if recipe in ("VARIANCE", "VARIANCE_PCT", "YOY"):
            first = _find_words(columns, BASE_WORDS, used)
            second = _find_words(columns, COMPARE_WORDS, used)
            if first is None or second is None:
                year_cols = [
                    index
                    for index, column in enumerate(columns)
                    if re.search(r"(19|20)\d{2}", column) and index not in used
                ]
                if len(year_cols) >= 2:
                    year_cols.sort(
                        key=lambda index: int(
                            re.search(r"(19|20)\d{2}", columns[index]).group(0)
                        )
                    )
                    return "auto", [year_cols[0], year_cols[1]]
                raise SheetError(
                    f'FIX: `{header}` needs the two source columns. Set "columns" to the headers '
                    'it compares, base first (example: ["Budget", "Actual"]).'
                )
            return "auto", [first, second]
        if recipe == "MARGIN":
            revenue = _find_words(columns, REVENUE_WORDS, used)
            cost = _find_words(columns, COST_WORDS, used)
            if revenue is None or cost is None:
                raise SheetError(
                    f'FIX: `{header}` needs Revenue and Cost. Set "columns" to the two headers, '
                    'revenue first (example: ["Revenue", "Cost"]).'
                )
            return "auto", [revenue, cost]
        if recipe == "WEIGHTED_AVERAGE":
            weights = _find_words(columns, WEIGHT_WORDS, used)
            if weights is None:
                raise SheetError(
                    f'FIX: `{header}` needs a weight column. Set "columns" to [value, weight] '
                    '(example: ["Price", "Units"]).'
                )
            value_col = None
            flat_header = _norm_key(header)
            for index, column in enumerate(columns):
                if index in used or index == weights:
                    continue
                if _norm_key(column) and _norm_key(column) in flat_header:
                    value_col = index
                    break
            if value_col is None:
                for index, column in enumerate(columns):
                    if index in used or index == weights:
                        continue
                    if index != 0:
                        value_col = index
                        break
            if value_col is None:
                raise SheetError(
                    f'FIX: `{header}` needs the value column too. Set "columns" to [value, weight].'
                )
            return "auto", [value_col, weights]
        if recipe == "PCT_OF_TOTAL":
            flat_header = _norm_key(header)
            for index, column in enumerate(columns):
                if index in used:
                    continue
                flat = _norm_key(column)
                if flat and flat in flat_header:
                    return "auto", [index]
            raise SheetError(
                f'FIX: `{header}` needs the column it is a share of. Set "columns" to that header.'
            )
        if recipe == "IF":
            target = spec.get("column")
            index = _index_of(columns, target) if target is not None else None
            if index is None:
                named_list = _source_list(spec)
                index = _index_of(columns, named_list[0]) if named_list else None
            if index is None:
                raise SheetError(
                    f'FIX: `{header}` needs the tested column. Set "column" to its header.'
                )
            return "named", [index]
        return "named", []

    def per_row_formula(spec: dict, header: str, recipe: str, row_number: int) -> str:
        mode, indices = resolve_sources(spec, header, recipe)
        if recipe in ("VARIANCE", "VARIANCE_PCT", "YOY", "MARGIN"):
            if len(indices) < 2:
                raise SheetError(
                    f'FIX: `{header}` needs two source columns in "columns" (base first).'
                )
            first, second = _ordered_pair(columns, indices[0], indices[1], recipe)
            a = f"{letters(first)}{row_number}"
            b = f"{letters(second)}{row_number}"
            if recipe == "VARIANCE":
                return f"={b}-{a}"
            if recipe == "MARGIN":
                return f"=({a}-{b})/{a}"
            return f"=({b}-{a})/{a}"
        if recipe == "PCT_OF_TOTAL":
            if not indices:
                raise SheetError(
                    f'FIX: `{header}` needs one source column in "columns".'
                )
            col = letters(indices[0])
            return f"={col}{row_number}/SUM(${col}$2:${col}${last_data_row})"
        if recipe == "IF":
            if not indices:
                raise SheetError(f"FIX: `{header}` needs the tested column.")
            col = letters(indices[0])
            op = str(spec.get("op") or spec.get("operator") or ">=").strip()
            if op not in (">", ">=", "<", "<=", "=", "<>", "=="):
                raise SheetError(f"FIX: `{header}` has an unknown comparison `{op}`.")
            if op == "==":
                op = "="
            threshold = spec.get("value")
            if threshold is None:
                threshold = spec.get("threshold")
            if threshold is None:
                raise SheetError(
                    f"FIX: `{header}` needs the `value` it compares against."
                )
            try:
                threshold_text = number_text(Decimal(str(threshold).replace(",", "")))
            except InvalidOperation:
                threshold_text = (
                    _quote(threshold)
                    if not isinstance(threshold, str)
                    else _quote(threshold)
                )
            then_value = spec.get("then")
            if then_value is None:
                then_value = spec.get("when_true")
            else_value = spec.get("else")
            if else_value is None:
                else_value = spec.get("when_false", "")
            return (
                f"=IF({col}{row_number}{op}{threshold_text},"
                f"{_quote(then_value)},{_quote(else_value)})"
            )
        raise SheetError(
            f"FIX: `{header}` uses `{recipe}`, which is not a per-row formula."
        )

    computed_formulas: dict[int, dict[int, str]] = {}
    for col_index, spec in computed.items():
        header = columns[col_index]
        recipe = resolve_recipe(spec, header)
        if recipe is None:
            raise SheetError(
                f'FIX: cannot tell which formula `{header}` needs. Set "formula" to one of '
                "Variance, Variance %, YoY Growth, Gross Margin, IF, SUMIF, COUNTIF, "
                "Percent of Total, Weighted Average, SUM, AVERAGE, MIN, MAX, COUNT, or Exact."
            )
        if recipe == "EXACT":
            expression = spec.get("expression")
            if expression is None:
                expression = spec.get("formula_text", spec.get("exact"))
            if expression is None:
                raise SheetError(f"FIX: `{header}` is Exact but has no `expression`.")
            normalized = _normalize_expression(str(expression))
            for row_index in range(data_row_count):
                computed_formulas.setdefault(col_index, {})[row_index] = _fill_down(
                    normalized, row_index
                )
            continue
        if recipe in SUMMARY_RECIPES:
            raise SheetError(
                f"FIX: `{header}` uses the summary formula `{recipe}`. Per-row columns use "
                "Variance, Variance %, YoY Growth, Gross Margin, Percent of Total, or IF."
            )
        for row_index in range(data_row_count):
            row_number = row_index + 2
            computed_formulas.setdefault(col_index, {})[row_index] = per_row_formula(
                spec, header, recipe, row_number
            )

    for col_index, rows_map in computed_formulas.items():
        for row_index, expression in rows_map.items():
            grid[cell_ref(col_index + 1, row_index + 2)] = ("f", expression)

    sheet = Sheet(grid, last_row=last_data_row, last_col=width)

    out_rows: list[dict] = []
    for row_index in range(data_row_count):
        row_number = row_index + 2
        cells = []
        for col_index in range(width):
            ref = cell_ref(col_index + 1, row_number)
            item = grid.get(ref)
            if item is None:
                continue
            cell: dict[str, object] = {"ref": ref}
            if item[0] == "f":
                cell["formula"] = item[1]
                try:
                    value = sheet.cell(ref)
                except SheetError as exc:
                    return None, [f"FIX: {ref} formula `{item[1]}` failed: {exc}"]
                cell["value"] = _json_value(value)
            else:
                cell["value"] = _json_value(item[1])
            cells.append(cell)
        out_rows.append({"row": row_number, "cells": cells})

    summary_out: list[dict] = []
    summary_start = last_data_row + 1
    for position, spec in enumerate(summaries):
        row_number = summary_start + position
        label = spec.get("label")
        if label is None:
            label = spec.get("name", "Total")
        na = spec.get("column")
        na = na if na is not None else spec.get("target")
        recipe_raw = spec.get("formula")
        if recipe_raw is None:
            recipe_raw = spec.get("recipe")
        recipe = None
        if recipe_raw is not None:
            recipe = RECIPE_ALIASES.get(_recipe_key(str(recipe_raw)))
            if recipe is None:
                recipe = _header_recipe(str(recipe_raw))
        if recipe is None:
            recipe = "SUM"
        cells = [{"ref": cell_ref(1, row_number), "value": str(label)}]
        targets: list[int] = []
        if recipe == "EXACT":
            expression = spec.get("expression")
            if expression is None:
                expression = spec.get("formula_text", spec.get("exact"))
            if expression is None:
                raise SheetError(
                    f"FIX: summary `{label}` is Exact but has no `expression`."
                )
            target = _index_of(columns, na) if na is not None else None
            if target is None:
                target = 1 if width > 1 else 0
            formula = _normalize_expression(str(expression))
            grid[cell_ref(target + 1, row_number)] = ("f", formula)
            sheet.last_row = max(sheet.last_row, row_number)
            try:
                value = sheet.cell(cell_ref(target + 1, row_number))
            except SheetError as exc:
                return None, [
                    f"FIX: summary `{label}` formula `{formula}` failed: {exc}"
                ]
            cells.append(
                {
                    "ref": cell_ref(target + 1, row_number),
                    "formula": formula,
                    "value": _json_value(value),
                }
            )
            summary_out.append({"row": row_number, "label": str(label), "cells": cells})
            continue
        named = _source_list(spec)
        if recipe in ("SUMIF", "COUNTIF"):
            criteria_index = _index_of(columns, spec.get("criteria_column"))
            if criteria_index is None:
                criteria_index = _index_of(columns, spec.get("where"))
            if criteria_index is None:
                criteria_index = _index_of(columns, na)
            criteria = spec.get("criteria")
            if criteria is None:
                criteria = spec.get("match")
            if criteria_index is None or criteria is None:
                raise SheetError(
                    f"FIX: summary `{label}` needs `criteria_column` and `criteria`."
                )
            crit_col = letters(criteria_index)
            if recipe == "COUNTIF":
                formula = (
                    f"=COUNTIF(${crit_col}$2:${crit_col}${last_data_row},"
                    f"{_quote(criteria)})"
                )
                target = (
                    _index_of(columns, na) if na is not None else criteria_index + 1
                )
            else:
                sum_index = _index_of(columns, spec.get("sum_column"))
                if sum_index is None:
                    sum_index = _index_of(columns, spec.get("column"))
                if sum_index is None:
                    sum_index = criteria_index + 1
                sum_col = letters(sum_index)
                formula = (
                    f"=SUMIF(${crit_col}$2:${crit_col}${last_data_row},"
                    f"{_quote(criteria)},${sum_col}$2:${sum_col}${last_data_row})"
                )
                target = sum_index
            if target is None or target >= width:
                raise SheetError(
                    f"FIX: summary `{label}` needs a valid `column` to hold the result."
                )
            targets = [target]
            formulas = {target: formula}
        elif recipe in ("WEIGHTED_AVERAGE",):
            indices = [_index_of(columns, name) for name in named]
            indices = [index for index in indices if index is not None]
            if len(indices) < 2:
                weights = _find_words(columns, WEIGHT_WORDS, set(computed.keys()))
                value_col = _index_of(columns, na) if na is not None else None
                if (
                    value_col is not None
                    and weights is not None
                    and value_col != weights
                ):
                    indices = [value_col, weights]
            if len(indices) < 2:
                raise SheetError(
                    f"FIX: summary `{label}` needs `columns` = [value column, weight column]."
                )
            value_col = letters(indices[0])
            weight_col = letters(indices[1])
            formula = (
                f"=SUMPRODUCT({value_col}2:{value_col}{last_data_row},"
                f"{weight_col}2:{weight_col}{last_data_row})"
                f"/SUM({weight_col}2:{weight_col}{last_data_row})"
            )
            targets = [indices[0]]
            formulas = {indices[0]: formula}
        else:
            if not named or named == ["*"] or named == ["all"]:
                indices = [index for index in range(width) if index != 0]
            else:
                indices = []
                for name in named:
                    index = _index_of(columns, name)
                    if index is None:
                        raise SheetError(
                            f"FIX: summary `{label}` names `{name}`, which is not in `columns`."
                        )
                    indices.append(index)
            if recipe not in ("SUM", "AVERAGE", "MIN", "MAX", "COUNT"):
                raise SheetError(f"FIX: summary `{label}` cannot use `{recipe}`.")
            formulas = {}
            for index in indices:
                col = letters(index)
                formulas[index] = f"={recipe}({col}2:{col}{last_data_row})"
            targets = indices
        for index in targets:
            ref = cell_ref(index + 1, row_number)
            formula = formulas[index]
            grid[ref] = ("f", formula)
        sheet.last_row = max(sheet.last_row, row_number)
        for index in targets:
            ref = cell_ref(index + 1, row_number)
            try:
                value = sheet.cell(ref)
            except SheetError as exc:
                return None, [
                    f"FIX: summary `{label}` formula `{formulas[index]}` failed: {exc}"
                ]
            cells.append(
                {"ref": ref, "formula": formulas[index], "value": _json_value(value)}
            )
        summary_out.append({"row": row_number, "label": str(label), "cells": cells})

    formats: dict[str, str] = {}
    for index, column in enumerate(columns):
        recipe = None
        if index in computed:
            recipe = resolve_recipe(computed[index], column)
        default = _default_format(column, recipe)
        supplied = None
        for key, value in formats_in.items():
            if _index_of([column], key) == 0:
                supplied = value
        if default is not None:
            formats[column] = default
        elif supplied in ALLOWED_FORMATS:
            formats[column] = supplied

    workbook = {
        "sheet_name": sheet_name,
        "columns": columns,
        "rows": out_rows,
        "summary_rows": summary_out,
        "number_formats": formats,
    }
    return json.dumps(workbook, indent=2), []


def _json_value(value: object) -> object:
    if isinstance(value, Decimal):
        try:
            rounded = value.quantize(Decimal("1.0000000000"), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            return float(value)
        return float(rounded)
    if isinstance(value, bool):
        return value
    return value


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_card(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
