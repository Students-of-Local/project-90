"""Data gates for generated case sets, and the held-out seed.

Gate messages name the gate and a row id or sample number (or, for variety, the split, a task id, a fact path from
facts_schema and counts), never a row's content.
"""
from __future__ import annotations

import copy
import dataclasses
import datetime
import json
import math
import os
import re
import secrets
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from p90.factory.queue import AnswerKeyFault, QueueError, _canon, _documents, _nodes, heldout_values
from p90.honesty import _COPY_MAX_FILE_BYTES, _copied_case, _fold_ws, _heldout_needles
from p90.script_runner import CHECK_DRIVER, checker_files, driver_stdin, driver_verdicts

CHECK_TIMEOUT = 300
# A dev ("d-"), held-out ("h-") or validation ("v-") row id: short and plain, so no case text can ride in it.
ROW_ID = re.compile(r"[dhv]-[A-Za-z0-9-]{1,40}")
JUNK = " }junk"
# Rule 2: a number the input states, compared by Decimal value once its commas are removed. It is negative when `-`
# or U+2212 sits right before its first digit and no letter or digit sits right before that sign, so `balance -5`
# states -5 and `2024-05` states 5. It never stops inside a longer run: `1,2345` states no 1,234.
NUMBER_TOKEN = re.compile(r"(?<![\d.])(?:(?<![^\W_])(?P<sign>[-\u2212]))?(?P<digits>\d+(?:,\d{3})*(?:\.\d+)?)(?!\.?\d|,\d{3})")
# An `x-percent` number is followed directly by `%`, or by ` percent` as a whole word (not percentile or percentage).
PERCENT_AFTER = re.compile(r"%| percent(?![^\W_])")
# Rule 3: the string formats an answer may hold without an enum, const or x-from-fact, since each is exact. A value
# must match the pattern in full, in ASCII digits only, and parse with the datetime parser beside it. Each format has
# one spelling per value, and that spelling is one the student can write: in distilled mode the output_schema becomes
# a llama.cpp decoding grammar, whose `time` needs seconds and a `Z` or offset. So there is no bare `time`, and a
# date-time is always `YYYY-MM-DDTHH:MM:SSZ` (UTC, no fraction, no offset).
DATE = r"[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])"
DATE_FORMATS = {
    "date": (re.compile(DATE), datetime.date.fromisoformat),
    "date-time": (re.compile(DATE + r"T([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]Z"), datetime.datetime.fromisoformat),
}
# Runs the spec's answer key on each row's facts and prints, behind a nonce read before answer.py loads, `[expected]`
# for each row it answered and `[]` for each it could not.
ANSWER_DRIVER = """import contextlib, importlib.util, io, json, os, sys
def main():
    nonce, jobs = sys.stdin.readline().strip(), json.loads(sys.stdin.read())
    dumps, loads, write, leave = json.dumps, json.loads, os.write, os._exit
    quiet, buffer = contextlib.redirect_stdout, io.StringIO
    spec = importlib.util.spec_from_file_location("p90_answer", "scripts/answer.py")
    module = importlib.util.module_from_spec(spec)
    try:
        with quiet(buffer()):
            spec.loader.exec_module(module)
        answer = module.answer
    except BaseException:
        answer = None
    results = []
    for facts in jobs:
        try:
            with quiet(buffer()):
                results.append([loads(dumps(answer(facts), allow_nan=False))])
        except BaseException:
            results.append([])
    data = ("\\n" + nonce + " " + dumps(results) + "\\n").encode()
    while data:
        data = data[write(1, data):]
    leave(0)
main()
"""


class GateFailed(QueueError):
    def __init__(self, gate: str, where: str):
        super().__init__(f"gate {gate}{'' if gate.endswith(' failed') else ' failed'}: {where}")  # "answer failed" once
        self.gate = gate


def parse_rows(stdout: bytes, answer: str = "expected") -> list[dict]:
    """JSON lines of `{"id", "sample_no", "input", answer}` and no other key. A generator writes `"facts"` (rule 1: a
    row that carries its own expected is refused); the committed splits hold `"expected"`."""
    rows = []
    for number, line in enumerate(stdout.decode("utf-8", "replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            raise GateFailed("row format", f"line {number}") from None
        if not (isinstance(row, dict) and set(row) == {"id", "sample_no", "input", answer}
                and isinstance(row["id"], str) and ROW_ID.fullmatch(row["id"]) and type(row["sample_no"]) is int):
            raise GateFailed("row format", f"line {number}")
        rows.append(row)
    return rows


def answer_rows(rows: list[dict], answer: Path, facts_schema, sandbox, answer_schema) -> list[dict]:
    """Rule 1, the spec owns the answer: each row's facts must match the manifest's facts_schema (else `row format`),
    and its expected is `answer(facts)` from the spec's scripts/answer.py, run in the sandbox (`answer failed` when it
    raises or gives no JSON value, and by rule 3 when the answer is not closed text under `answer_schema`, the
    manifest's output_schema: see closed_value). By rule 2 every leaf of the facts must be stated in the row's input
    (else `fact not in input`), and when two or more numeric facts appear they must appear as source material in a
    work artifact, not only as labeled or formula-announced figures (else `preextracted input`). When answer.py fails
    every row, the key is wrong, not the rows: AnswerKeyFault. The rows come back as the committed splits hold them,
    without their facts."""
    if not isinstance(facts_schema, dict) or answer.is_symlink() or not answer.is_file():
        raise GateFailed("answer key", "no facts_schema or scripts/answer.py")
    for number, row in enumerate(rows, 1):
        leaves = fact_leaves(row["facts"], facts_schema) if isinstance(row["facts"], dict) else None
        if leaves is None:
            raise GateFailed("row format", f"row {number}")
        texts = input_texts(row["input"])
        if not all(grounded(value, schema, texts) for value, schema in leaves):
            raise GateFailed("fact not in input", f"row {number}")
        named = named_fact_leaves(row["facts"], facts_schema)
        if named is not None and preextracted_input(row["input"], named):
            raise GateFailed("preextracted input", f"row {number}")
    if not rows:
        return []
    found = run_answer_key([row["facts"] for row in rows], answer, sandbox) or [[] for _row in rows]
    failed = [number for number, (row, result) in enumerate(zip(rows, found), 1)
              if len(result) != 1 or not closed_value(result[0], answer_schema, row["facts"])]
    if len(failed) == len(rows):
        raise AnswerKeyFault("gate answer key failed: answer.py failed every row of the reply")
    if failed:
        raise GateFailed("answer failed", f"row {failed[0]}")
    return [{"id": row["id"], "sample_no": row["sample_no"], "input": row["input"], "expected": result[0]}
            for row, result in zip(rows, found)]


def run_answer_key(facts: list, answer: Path, sandbox) -> list[list] | None:
    """answer.py's result for each facts object, in one sandboxed run: `[value]` for each it answered with a JSON
    value, `[]` for each it raised on, or None when the driver gave no result (answer.py killed it or hung)."""
    nonce, stdin = driver_stdin(facts)
    done = sandbox(["python3", "-I", "-c", ANSWER_DRIVER], {"scripts/answer.py": answer}, CHECK_TIMEOUT, stdin=stdin)
    lines = done.stdout.decode("utf-8", "replace").splitlines()
    try:
        found = json.loads(lines[-1][len(nonce) + 1:]) if lines and lines[-1].startswith(nonce + " ") else None
    except ValueError:
        found = None
    if done.returncode != 0 or not isinstance(found, list) or len(found) != len(facts) \
            or not all(isinstance(result, list) and len(result) <= 1 for result in found):
        return None
    return found


def examples_fit(manifest) -> bool:
    """The manifest's `facts_examples` is a non-empty list of facts objects that each fit its facts_schema."""
    examples = manifest.get("facts_examples") if isinstance(manifest, dict) else None
    schema = manifest.get("facts_schema") if isinstance(manifest, dict) else None
    return isinstance(examples, list) and bool(examples) and all(
        isinstance(facts, dict) and fact_leaves(facts, schema) is not None for facts in examples)


def answer_key_problem(manifest: dict, answer: Path, sandbox) -> str | None:
    """Rule 1 at the spec gate, before any generator is paid: the manifest's `facts_examples` is a non-empty list of
    facts objects that each fit its facts_schema, and answer.py gives each one a JSON value in the sandbox that is
    closed text under output_schema (closed_value). Returns what failed, else None. check_grade is not run here: it
    grades an answer against a case's input, and no input exists before a generator writes one."""
    if not examples_fit(manifest):
        return "facts_examples"
    found = run_answer_key(manifest["facts_examples"], answer, sandbox)
    if found is None:
        return "answer.py gave no result"
    failed = next((at for at, result in enumerate(found) if len(result) != 1), None)
    if failed is not None:
        return f"answer.py on facts_examples[{failed}]"
    left = next((at for at, (facts, result) in enumerate(zip(manifest["facts_examples"], found))
                 if not closed_value(result[0], manifest.get("output_schema"), facts)), None)
    if left is not None:
        return f"answer.py on facts_examples[{left}] leaves output_schema"
    return array_alignment_problem(manifest, answer, sandbox)


MAX_ALIGNMENT_PROBES = 64
MAX_ALIGNMENT_DEPTH = 32


def array_x_from_fact_mismatch(value, schema, facts: dict, where: str = "",
                               indexes: tuple[int, ...] = (), level: int = 0) -> str | None:
    """First output path carrying an array-indexed `x-from-fact` (`[]`) whose value does not equal
    `fact_at(facts, path, indexes)`, else None. Checking only array `x-from-fact` leaves avoids false refusals
    when a synthetic probe pushes an unrelated field outside its domain."""
    if level > MAX_ALIGNMENT_DEPTH or not isinstance(schema, dict):
        return None
    fact_path = schema.get("x-from-fact")
    if isinstance(fact_path, str) and "[]" in fact_path:
        fact = fact_at(facts, fact_path, indexes)
        return None if isinstance(fact, str) and isinstance(value, str) and value == fact else (where or "(answer)")
    if isinstance(value, dict) and isinstance(schema.get("properties"), dict):
        for key, sub in schema["properties"].items():
            if key in value and (hit := array_x_from_fact_mismatch(
                    value[key], sub, facts, f"{where}.{key}" if where else key, indexes, level + 1)) is not None:
                return hit
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for at, item in enumerate(value):
            if (hit := array_x_from_fact_mismatch(item, schema["items"], facts, f"{where}[]", (*indexes, at), level + 1)) is not None:
                return hit
    return None


def _array_fact_bindings(schema, level: int = 0) -> dict[tuple[str, ...], list[tuple[str, ...]]]:
    """Map each fact array prefix (`('sources[]',)`) referenced by `x-from-fact` to its copied leaf suffixes."""
    bindings: dict[tuple[str, ...], list[tuple[str, ...]]] = {}

    def walk(node, depth: int) -> None:
        if depth > MAX_ALIGNMENT_DEPTH or not isinstance(node, dict):
            return
        fact_path = node.get("x-from-fact")
        if isinstance(fact_path, str) and "[]" in fact_path:
            parts = fact_path.split(".")
            for i, part in enumerate(parts):
                if part.endswith("[]"):
                    seen = bindings.setdefault(tuple(parts[:i + 1]), [])
                    if (suffix := tuple(parts[i + 1:])) not in seen:
                        seen.append(suffix)
        for sub in (node.get("properties") or {}).values() if isinstance(node.get("properties"), dict) else ():
            walk(sub, depth + 1)
        if isinstance(node.get("items"), dict):
            walk(node["items"], depth + 1)

    walk(schema, level)
    return bindings


def _array_item_schema(facts_schema: dict, array_prefix: tuple[str, ...]) -> dict | None:
    node = facts_schema
    for part in array_prefix:
        key, props = part.removesuffix("[]"), node.get("properties") if isinstance(node, dict) else None
        if not isinstance(props, dict) or key not in props:
            return None
        node = props[key]
        if part.endswith("[]"):
            node = node.get("items") if isinstance(node, dict) and node.get("type") == "array" else None
    return node if isinstance(node, dict) else None


def _array_parent(facts: dict, array_prefix: tuple[str, ...]) -> tuple[dict, str] | None:
    node = facts
    for part in array_prefix[:-1]:
        key = part.removesuffix("[]")
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
        if part.endswith("[]"):
            if not isinstance(node, list) or not node:
                return None
            node = node[0]
    key = array_prefix[-1].removesuffix("[]")
    return (node, key) if isinstance(node, dict) and isinstance(node.get(key), list) else None


def _with_array_at(facts: dict, array_prefix: tuple[str, ...], new_items: list) -> dict | None:
    cloned = copy.deepcopy(facts)
    found = _array_parent(cloned, array_prefix)
    if found is None:
        return None
    found[0][found[1]] = new_items
    return cloned


def _synth_item(schema: dict, seed: int = 0):
    if isinstance(schema.get("enum"), list) and schema["enum"]:
        return schema["enum"][seed % len(schema["enum"])]
    kind = schema.get("type")
    if kind == "integer":
        return seed + 1
    if kind == "number":
        return float(seed + 1)
    if kind == "object" and isinstance(schema.get("properties"), dict):
        return {k: _synth_item(sub, seed) for k, sub in schema["properties"].items()}
    if kind == "array" and isinstance(schema.get("items"), dict):
        return [_synth_item(schema["items"], seed)]
    return f"ProbeItem{seed + 1}"


def _distinct_string(value: str, used: set[str]) -> str:
    """A string not in `used`, keeping ISO date/date-time or numeric-id formats when `value` uses one."""
    cands: list[str] = []
    if DATE_FORMATS["date"][0].fullmatch(value):
        try:
            base = datetime.date.fromisoformat(value)
            cands = [(base + datetime.timedelta(days=d)).isoformat() for d in range(1, 30)]
        except ValueError:
            pass
    elif DATE_FORMATS["date-time"][0].fullmatch(value):
        try:
            base_dt = datetime.datetime.fromisoformat(value[:-1] + "+00:00")
            cands = [(base_dt + datetime.timedelta(days=d)).strftime("%Y-%m-%dT%H:%M:%SZ") for d in range(1, 30)]
        except ValueError:
            pass
    elif matches := list(re.finditer(r"\d+", value)):
        last = matches[-1]
        num, width = int(last.group(0)), len(last.group(0))
        cands = [value[:last.start()] + str(num + d).zfill(width) + value[last.end():] for d in range(1, 30)]
    cands.extend([f"{value} Alt", f"{value} B", f"{value} C"])
    picked = next((c for c in cands if c not in used), None)
    if picked is None:
        n = 1
        while f"{value} {n}" in used:
            n += 1
        picked = f"{value} {n}"
    used.add(picked)
    return picked


def _walk_suffix(item, suffix: tuple[str, ...], used: set[str], mutate: bool):
    if not suffix:
        if isinstance(item, str):
            return _distinct_string(item, used) if mutate else (used.add(item), item)[1]
        return item
    head, rest = suffix[0], suffix[1:]
    key = head.removesuffix("[]")
    if not isinstance(item, dict) or key not in item:
        return item
    child = item[key]
    if head.endswith("[]") and isinstance(child, list):
        out = [_walk_suffix(elem, rest, used, mutate) for elem in child]
        if mutate:
            item[key] = out
    elif not head.endswith("[]"):
        out = _walk_suffix(child, rest, used, mutate)
        if mutate:
            item[key] = out
    return item


def _copied_strings(item, suffixes: list[tuple[str, ...]]) -> set[str]:
    found: set[str] = set()
    for suffix in suffixes:
        _walk_suffix(item, suffix, found, mutate=False)
    return found


def _clone_distinct(item, suffixes: list[tuple[str, ...]], used: set[str]):
    cloned = copy.deepcopy(item)
    for suffix in suffixes:
        cloned = _walk_suffix(cloned, suffix, used, mutate=True)
    return cloned


def _item_scalar_leaves(schema: dict, prefix: tuple[str, ...] = (), level: int = 0) -> list[tuple[tuple[str, ...], dict]]:
    if level > MAX_ALIGNMENT_DEPTH or not isinstance(schema, dict):
        return []
    if "enum" in schema or schema.get("type") in ("string", "integer", "number"):
        return [(prefix, schema)]
    if schema.get("type") == "object" and isinstance(schema.get("properties"), dict):
        return [leaf for k, sub in schema["properties"].items() for leaf in _item_scalar_leaves(sub, (*prefix, k), level + 1)]
    return []


def _subpath_value(item, subpath: tuple[str, ...], new_value=None, *, write: bool = False):
    if not subpath:
        return new_value if write else item
    node = item
    for key in subpath[:-1]:
        if not isinstance(node, dict) or key not in node:
            return item if write else None
        node = node[key]
    if not isinstance(node, dict):
        return item if write else None
    if write:
        node[subpath[-1]] = new_value
        return item
    return node.get(subpath[-1])


def _probe_number(cur, kind: str, raw: int | float):
    if kind == "integer":
        return int(raw)
    return float(cur + 100) if isinstance(raw, int) and abs(raw) > 10 ** 15 else float(raw)


def _alignment_probes(examples: list[dict], facts_schema: dict, output_schema: dict) -> list[dict]:
    """Schema-valid perturbed facts built from `examples` to test whether positional `x-from-fact` array
    alignment (`sources[i]` <-> `output[i]`) holds when items are mixed, perturbed, duplicated, or reordered."""
    bindings = _array_fact_bindings(output_schema)
    if not bindings or not isinstance(facts_schema, dict):
        return []
    probes: list[dict] = []
    seen = {json.dumps(ex, sort_keys=True, ensure_ascii=False) for ex in examples}

    def add(candidate: dict | None) -> None:
        if candidate is None or len(probes) >= MAX_ALIGNMENT_PROBES or fact_leaves(candidate, facts_schema) is None:
            return
        key = json.dumps(candidate, sort_keys=True, ensure_ascii=False)
        if key not in seen:
            seen.add(key)
            probes.append(candidate)

    for array_prefix, suffixes in bindings.items():
        example = next((ex for ex in examples if (p := _array_parent(ex, array_prefix)) and p[0][p[1]]), examples[0])
        item_schema, found = _array_item_schema(facts_schema, array_prefix), _array_parent(example, array_prefix)
        if item_schema is None or found is None:
            continue
        arr = found[0][found[1]] or [_synth_item(item_schema, 0), _synth_item(item_schema, 1)]
        used = {s for elem in arr for s in _copied_strings(elem, suffixes)}
        orig_0 = arr[0]
        scale = max((min(abs(int(v)), 10 ** 9) for v, _ in (fact_leaves(example, facts_schema) or [])
                     if isinstance(v, (int, float)) and not isinstance(v, bool)
                     and (isinstance(v, int) or math.isfinite(v))), default=0)
        leaves = _item_scalar_leaves(item_schema)
        enum_leaves = [(p, n["enum"]) for p, n in leaves if isinstance(n.get("enum"), list) and len(n["enum"]) >= 2]
        num_leaves = [(p, n["type"]) for p, n in leaves if "enum" not in n and n.get("type") in ("integer", "number")]
        str_leaves = [p for p, n in leaves if "enum" not in n and n.get("type") == "string"]

        def add_variants(alt, *, middle: bool = False) -> list:
            prepended = [alt, *copy.deepcopy(arr)]
            add(_with_array_at(example, array_prefix, prepended))
            if len(arr) >= 2:
                if middle:
                    add(_with_array_at(example, array_prefix, [copy.deepcopy(arr[0]), copy.deepcopy(alt), *copy.deepcopy(arr[1:])]))
                add(_with_array_at(example, array_prefix, [copy.deepcopy(alt), *copy.deepcopy(arr[1:])]))
            else:
                add(_with_array_at(example, array_prefix, [copy.deepcopy(orig_0), copy.deepcopy(alt)]))
            return prepended

        # 1. Reversal (ensuring every element has distinct copied strings): catches sorts and reverses.
        if len(arr) >= 2:
            rev_arr, seen_c, rev_used = list(reversed(copy.deepcopy(arr))), set(), set(used)
            for idx, elem in enumerate(rev_arr):
                strs = _copied_strings(elem, suffixes)
                if strs & seen_c:
                    rev_arr[idx] = _clone_distinct(elem, suffixes, rev_used)
                    strs = _copied_strings(rev_arr[idx], suffixes)
                seen_c |= strs
                rev_used |= strs
            add(_with_array_at(example, array_prefix, rev_arr))
        else:
            b = _clone_distinct(orig_0, suffixes, set(used))
            rev_arr = [b, copy.deepcopy(orig_0)]
            add(_with_array_at(example, array_prefix, rev_arr))
            add(_with_array_at(example, array_prefix, [copy.deepcopy(orig_0), b]))

        # 2. Prefix clone and duplicate item: catches tail-slicing ([-count:]) and dedup dropping.
        distinct_b = _clone_distinct(orig_0, suffixes, set(used))
        add(_with_array_at(example, array_prefix, [distinct_b, *copy.deepcopy(arr)]))
        third = (copy.deepcopy(arr[1]) if len(arr) >= 2 and not (_copied_strings(orig_0, suffixes) & _copied_strings(arr[1], suffixes))
                 else copy.deepcopy(distinct_b))
        add(_with_array_at(example, array_prefix, [copy.deepcopy(orig_0), copy.deepcopy(orig_0), third]))

        # 3. Combined perturbations: catches OR filters across multiple item fields.
        for low in (True, False):
            alt = _clone_distinct(orig_0, suffixes, set(used))
            for subpath, enum_values in enum_leaves:
                if (other := next((v for v in enum_values if v != _subpath_value(alt, subpath)), None)) is not None:
                    alt = _subpath_value(alt, subpath, other, write=True)
            for subpath, kind in num_leaves:
                cur = _subpath_value(alt, subpath)
                if isinstance(cur, (int, float)) and not isinstance(cur, bool):
                    raw = (0 if cur > 0 else cur - 100) if low else max(cur + 100, scale + 10)
                    alt = _subpath_value(alt, subpath, _probe_number(cur, kind, raw), write=True)
            for subpath in str_leaves:
                if subpath not in suffixes and isinstance(cur := _subpath_value(alt, subpath), str):
                    val = (("1900-01-01" if low else "2099-12-31") if DATE_FORMATS["date"][0].fullmatch(cur)
                           else ("000P90Probe" if low else "zzzP90Probe"))
                    alt = _subpath_value(alt, subpath, val, write=True)
            add(_with_array_at(example, array_prefix, [alt, *copy.deepcopy(arr)]))

        # 4. Enum perturbations (first alt per enum, then top-level mode switches, then extra alts).
        first_mixed, extra_enums = None, []
        for subpath, enum_values in enum_leaves[:6]:
            alts = [v for v in enum_values if v != _subpath_value(orig_0, subpath)]
            if alts:
                prep = add_variants(_subpath_value(_clone_distinct(orig_0, suffixes, set(used)), subpath, alts[0], write=True), middle=True)
                first_mixed = first_mixed or prep
                extra_enums.extend((subpath, v) for v in alts[1:2] + ([alts[-1]] if len(alts) > 2 else []))
        top_props = facts_schema.get("properties") if isinstance(facts_schema.get("properties"), dict) else {}
        for key, node in top_props.items():
            if isinstance(node, dict) and isinstance(node.get("enum"), list) and len(node["enum"]) >= 2:
                for alt_mode in [v for v in node["enum"] if v != example.get(key)][:2]:
                    for variant in (rev_arr, first_mixed):
                        if variant is not None and (probe := _with_array_at(example, array_prefix, copy.deepcopy(variant))) is not None:
                            probe[key] = alt_mode
                            add(probe)
        for subpath, alt_val in extra_enums:
            add_variants(_subpath_value(_clone_distinct(orig_0, suffixes, set(used)), subpath, alt_val, write=True), middle=True)

        # 5. Numeric and string perturbations: catches threshold/string filters and field sorts.
        for subpath, kind in num_leaves[:6]:
            cur = _subpath_value(orig_0, subpath)
            if isinstance(cur, (int, float)) and not isinstance(cur, bool):
                cands: list = []
                for raw in (cur - 1, 0 if cur > 0 else cur - 100, max(cur + 100, scale + 10)):
                    if (val := _probe_number(cur, kind, raw)) != cur and val not in cands:
                        cands.append(val)
                for val in cands:
                    add_variants(_subpath_value(_clone_distinct(orig_0, suffixes, set(used)), subpath, val, write=True))
        for subpath in str_leaves[:6]:
            if isinstance(cur := _subpath_value(orig_0, subpath), str):
                cands = (("1900-01-01", "2099-12-31") if DATE_FORMATS["date"][0].fullmatch(cur)
                         else ("000P90Probe", "zzzP90Probe" + "x" * max(0, len(cur) - 5)))
                for val in cands:
                    use_val = _distinct_string(val, set(used)) if val in used else val
                    add_variants(_subpath_value(_clone_distinct(orig_0, suffixes, set(used)), subpath, use_val, write=True))

    return probes


def array_alignment_problem(manifest: dict, answer: Path, sandbox) -> str | None:
    """Refuse a spec whose array-indexed `x-from-fact` paths (`sources[].author`) break positional alignment
    when the source list is mixed, perturbed, duplicated, or reordered, so an honest generator catalog cannot
    collide with Rule 3's positional `closed_value` check later."""
    examples = manifest.get("facts_examples") if isinstance(manifest, dict) else None
    facts_schema = manifest.get("facts_schema") if isinstance(manifest, dict) else None
    output_schema = manifest.get("output_schema") if isinstance(manifest, dict) else None
    if not (isinstance(examples, list) and examples and isinstance(facts_schema, dict) and isinstance(output_schema, dict)):
        return None
    probes = _alignment_probes(examples, facts_schema, output_schema)
    if not probes:
        return None
    found = run_answer_key(probes, answer, sandbox)
    if found is None:
        return "answer.py gave no result"
    for probe, result in zip(probes, found):
        if len(result) == 1 and (mismatch := array_x_from_fact_mismatch(result[0], output_schema, probe)) is not None:
            return f"x-from-fact index alignment on {mismatch}"
    return None


def input_texts(value) -> tuple[list[str], list[str]]:
    """The texts a row's facts must be stated in, as (words, numbers). A string input is both. Any other input is
    walked: its strings and keys at any depth are the words, and those plus each finite number value written out in
    plain decimal are the numbers. A boolean or null states nothing. Walking the values, not a JSON dump, keeps a
    string fact with a newline, quote or backslash stateable, and keeps an escape such as `\\n` from stating `n`."""
    if isinstance(value, str):
        return [value], [value]
    words: list[str] = []
    numbers: list[str] = []
    stack = [value]
    while stack:
        node = stack.pop()
        if isinstance(node, str):
            words.append(node)
        elif isinstance(node, dict):
            words.extend(key for key in node if isinstance(key, str))
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, (int, float)) and not isinstance(node, bool):
            number = plain_number(node)
            if number is not None:
                numbers.append(format(number, "f"))
    return words, words + numbers


def plain_number(value) -> Decimal | None:
    """A JSON number as a finite Decimal, else None. An int converts directly, so its size never meets the int to
    str digit limit."""
    try:
        number = Decimal(value) if isinstance(value, int) else Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def stated(text: str, phrase: str, ignore_case: bool = False) -> bool:
    """Whether `phrase`, not empty and not only whitespace, appears in `text` with no letter or digit directly before
    or after it."""
    pattern = r"(?<![^\W_])" + re.escape(phrase) + r"(?![^\W_])"
    return bool(phrase.strip()) and re.search(pattern, text, re.IGNORECASE if ignore_case else 0) is not None


def grounded(value, schema: dict, texts) -> bool:
    """Rule 2 for one leaf, against `input_texts` of the row's input (a plain string stands for a string input): an
    enum value by one of its `x-cues` (any case) in a word text, a string that is not blank exactly in a word text, a
    number as a NUMBER_TOKEN of the same sign and exact Decimal value in a number text (an `x-percent` one followed by
    PERCENT_AFTER). copy_abs, unlike abs, never rounds to the context's 28 digits."""
    words, numbers = input_texts(texts) if isinstance(texts, str) else texts
    if "enum" in schema:
        cues = schema.get("x-cues").get(value) if isinstance(schema.get("x-cues"), dict) else None
        return isinstance(cues, list) and any(isinstance(cue, str) and stated(text, cue, True)
                                              for cue in cues for text in words)
    if isinstance(value, str):
        return any(stated(text, value) for text in words)
    want = plain_number(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
    if want is None:
        return False
    percent = schema.get("x-percent") is True
    return any(bool(token["sign"]) == want.is_signed() and Decimal(token["digits"].replace(",", "")) == want.copy_abs()
               for text in numbers for token in NUMBER_TOKEN.finditer(text)
               if not percent or PERCENT_AFTER.match(text, token.end()))



# Words that only glue an announcement together, plus schema-role labels that name a fact instead of describing work.
_GLUE = frozenset("""
a an the and or of to for in on at by as with from into out up over than then also
is was are were be been being has have had do does did
this these that those it its their there here
please following using lists list report entry metric id ids
period current additional base approved actual specific declared
must within range stands involving status note presents
""".split())
_ROLE_WORDS = frozenset("""
numerator denominator duty tariff rate rates cost costs amount amounts
value values weight weights limit limits premium budget planned disbursed
price total coverage percent pct customs
""".split())
_AMOUNT_ROLES = frozenset("""
amount amounts cost costs value values price premium limit limits
budget total planned disbursed declared
""".split())
_QUALIFIERS = "base|additional|approved|current|declared|specific|annual|corrective|scheduled"


def named_fact_leaves(facts, schema, path: str = "") -> list[tuple[str, object, dict]] | None:
    """Each leaf of `facts` as `(path, value, schema)`, with the same fit rules as fact_leaves. An array path uses
    `[]` after the key, as in `items[].cost`. The path is empty only for a root leaf."""
    if not isinstance(schema, dict):
        return None
    kind = schema.get("type")
    if "enum" in schema:
        fits = isinstance(facts, str) and isinstance(schema["enum"], list) and facts in schema["enum"]
        return [(path, facts, schema)] if fits else None
    if kind == "object":
        properties = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        if not isinstance(facts, dict) or set(facts) != set(properties):
            return None
        found: list[tuple[str, object, dict]] = []
        for key, value in facts.items():
            child = named_fact_leaves(value, properties[key], f"{path}.{key}" if path else key)
            if child is None:
                return None
            found.extend(child)
        return found
    if kind == "array":
        if not isinstance(facts, list):
            return None
        found = []
        child_path = f"{path}[]" if path else "[]"
        for value in facts:
            child = named_fact_leaves(value, schema.get("items"), child_path)
            if child is None:
                return None
            found.extend(child)
        return found
    if kind == "string":
        fits = isinstance(facts, str)
    elif kind in ("number", "integer"):
        fits = isinstance(facts, int if kind == "integer" else (int, float)) and not isinstance(facts, bool) \
            and (isinstance(facts, int) or math.isfinite(facts))
    else:
        fits = False
    return [(path, facts, schema)] if fits else None


def _numeric_fact(schema: dict) -> bool:
    return "enum" not in schema and (schema.get("type") in ("integer", "number") or schema.get("x-percent") is True)


def _role_tokens(path: str) -> set[str]:
    name = path.rsplit(".", 1)[-1].replace("[]", "")
    return {part for part in re.split(r"[_\-]+", name.lower()) if part and part not in {"item", "items", "id"}}


def _input_haystack(row_input) -> str:
    """The texts number facts are stated in, joined so a span can be read in context."""
    _words, numbers = input_texts(row_input)
    return "\n".join(numbers)


def _number_spans(text: str, value, percent: bool) -> list[tuple[int, int]]:
    want = plain_number(value)
    if want is None:
        return []
    found: list[tuple[int, int]] = []
    for token in NUMBER_TOKEN.finditer(text):
        if bool(token["sign"]) != want.is_signed():
            continue
        if Decimal(token["digits"].replace(",", "")) != want.copy_abs():
            continue
        after = PERCENT_AFTER.match(text, token.end())
        if percent and after is None:
            continue
        found.append((token.start(), after.end() if percent and after is not None else token.end()))
    return found


def _roles_pattern(roles: set[str]) -> str:
    tokens = {token for token in roles if token}
    if not tokens:
        return r"(?!)"
    return "|".join(re.escape(token) for token in sorted(tokens, key=len, reverse=True))


def _left(text: str, start: int, width: int = 80) -> str:
    return text[max(0, start - width):start]


def _around(text: str, start: int, end: int, width: int = 60) -> str:
    return text[max(0, start - width):min(len(text), end + width)]


def _recited_formula(text: str, start: int, end: int) -> bool:
    """A figure announced as already-extracted operands: 'out of', 'divided by', 'using N and M', or named as
    numerator/denominator."""
    left, right, window = _left(text, start, 48), text[end:end + 48], _around(text, start, end, 48)
    if re.search(r"(?i)\bdivided\s+by\s*$", left) or re.search(r"(?i)^\s*divided\s+by\b", right):
        return True
    if re.search(r"(?i)\bout\s+of\s*$", left) or re.search(r"(?i)^\s*out\s+of\b", right):
        return True
    if re.search(r"(?i)\b(?:numerator|denominator)\s*(?:is|was|:)?\s*\$?$", left) or \
            re.search(r"(?i)^\s*as\s+the\s+(?:numerator|denominator)\b", right):
        return True
    # A bare number, not NUMBER_TOKEN: two copies of that pattern would redefine its named groups.
    bare = r"(?:[-\u2212]?\d+(?:,\d{3})*(?:\.\d+)?)"
    return bool(re.search(r"(?i)\busing\s+" + bare + r"\s+and\s+" + bare, window))


def _recited_copular(text: str, start: int, roles: set[str]) -> bool:
    """'The base duty rate is 10.0%', 'has a declared value of $N', 'planned amount N', 'was $1,813' for an amount."""
    left, roles_re = _left(text, start), _roles_pattern(roles)
    if re.search(
        rf"(?i)\b(?:the\s+)?(?:(?:{_QUALIFIERS})\s+)*(?:{roles_re})s?\s+(?:is|was|of|stands\s+at|:)\s*\$?$", left,
    ):
        return True
    if re.search(rf"(?i)\bhas\s+(?:a\s+)?(?:(?:{_QUALIFIERS})\s+)*(?:{roles_re})s?\s+(?:of\s+)?\$?$", left):
        return True
    # "has value 1.61 and weight 4.24" — the second figure is still a has-announcement.
    if re.search(rf"(?i)\bhas\b", left) and re.search(
        rf"(?i)\band\s+(?:{roles_re})s?\s+(?:of\s+)?\$?$", left,
    ):
        return True
    if re.search(r"(?i)\b(?:planned|disbursed)(?:\s+amount)?\s*(?::\s*)?\$?$", left):
        return True
    if roles & _AMOUNT_ROLES and re.search(r"(?i)\b(?:is|was|of)\s*\$?$", left):
        return True
    return False


def _recited_label(text: str, start: int, roles: set[str]) -> bool:
    """A bare 'Limit: $N' / 'premium $N' label immediately before the number."""
    if not roles:
        return False
    left, roles_re = _left(text, start, 48), _roles_pattern(roles)
    return bool(re.search(rf"(?i)\b(?:{roles_re})s?\s*:\s*\$?$", left) or
                re.search(rf"(?i)\b(?:{roles_re})s?\s+\$?$", left))


def _recited_bounds(text: str, start: int, end: int, roles: set[str]) -> bool:
    """'within range 2 to 68' recites a lower/upper limit pair."""
    if not (roles & {"limit", "limits", "lower", "upper", "min", "max", "minimum", "maximum"}):
        return False
    window = _around(text, start, end, 32)
    return bool(re.search(r"(?i)\b(?:range|between)\b", window))


def _clause_window(text: str, start: int, end: int) -> str:
    """The clause holding the number, not a whole run-on line of announced figures."""
    left = start
    for at, ch in enumerate(text[:start]):
        if ch in ".\n;!?":
            left = at + 1
    rights = [i for i, ch in enumerate(text[end:], start=end) if ch in ".\n;!?"]
    right = rights[0] if rights else len(text)
    return text[left:right]


def _embedded(text: str, start: int, end: int, roles: set[str]) -> bool:
    """The number sits in a document clause with enough other substance (a table cell, a form field among others)."""
    window = _clause_window(text, start, end)
    stripped = NUMBER_TOKEN.sub(" ", window)
    stripped = re.sub(r"[$%]", " ", stripped)
    stripped = re.sub(r"(?i)\bpercent\b", " ", stripped)
    words = re.findall(r"[A-Za-z][A-Za-z0-9\-]*", stripped)
    skip = _GLUE | _ROLE_WORDS | roles
    content = [word for word in words if word.lower() not in skip]
    return len(content) >= 5


def _only_recited(text: str, value, schema: dict, path: str) -> bool:
    """True when every occurrence of this numeric fact is a pre-extracted announcement, not a document cell."""
    roles = _role_tokens(path)
    spans = _number_spans(text, value, schema.get("x-percent") is True)
    if not spans:
        return False
    for start, end in spans:
        formula = _recited_formula(text, start, end)
        copular = _recited_copular(text, start, roles)
        bounds = _recited_bounds(text, start, end, roles)
        label = _recited_label(text, start, roles)
        if formula or copular or bounds:
            continue
        if label and not _embedded(text, start, end, roles):
            continue
        return False
    return True


def preextracted_input(row_input, leaves: list[tuple[str, object, dict]]) -> bool:
    """True when two or more numeric facts are stated only as labeled or formula-announced figures, so the case
    skips the occupational work the task statement names. A single numeric fact is not this gate: short grounding
    phrases still have to state that fact. A document-shaped input that still states every fact (a work-order
    packet, an invoice plus an HTS excerpt, a budget plus a register) returns False."""
    numeric = [(path, value, schema) for path, value, schema in leaves if _numeric_fact(schema)]
    if len(numeric) < 2:
        return False
    text = _input_haystack(row_input)
    if not text:
        return False
    return all(_only_recited(text, value, schema, path) for path, value, schema in numeric)


def fact_at(facts, path: str, indexes: tuple[int, ...]):
    """The fact at a path such as `customer` or `lines[].description`, each `[]` taking the next of `indexes`, the
    answer's own array positions; None when there is no such fact."""
    node, positions = facts, iter(indexes)
    for part in path.split("."):
        key = part.removesuffix("[]")
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
        if part.endswith("[]"):
            at = next(positions, None)
            if not isinstance(node, list) or at is None or at >= len(node):
                return None
            node = node[at]
    return node


def closed_value(value, schema, facts: dict, indexes: tuple[int, ...] = ()) -> bool:
    """Rule 3, the per-row authority: whether an answer is closed text under `schema` (the manifest's output_schema)
    for these facts. Every string must be a `const`, a member of its node's `enum`, or an `x-from-fact` field equal
    to the string fact at its path (arrays aligned by index), or a date or date-time in the exact form its node's `format`
    names (see formatted); a key outside `properties` is refused, since a key is text too; every value must have its
    node's JSON type, and an integer is never a boolean or a float. A missing or broken schema refuses everything."""
    if not isinstance(schema, dict):
        return False
    if "type" in schema:
        kinds = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(json_type(value, kind) for kind in kinds):
            return False
    if isinstance(value, dict) and "required" in schema and not (
            isinstance(schema["required"], list) and all(isinstance(k, str) and k in value for k in schema["required"])):
        return False
    combined = [key for key in ("anyOf", "oneOf", "allOf") if key in schema]
    for key in combined:
        branches = schema[key] if isinstance(schema[key], list) and schema[key] else [None]
        hits = [closed_value(value, branch, facts, indexes) for branch in branches]
        if not (all(hits) if key == "allOf" else any(hits)):
            return False
    if "const" in schema and not same_json(value, schema["const"]):
        return False
    if "enum" in schema and not (isinstance(schema["enum"], list) and any(same_json(value, m) for m in schema["enum"])):
        return False
    if "x-from-fact" in schema:
        fact = fact_at(facts, schema["x-from-fact"], indexes) if isinstance(schema["x-from-fact"], str) else None
        if not (isinstance(fact, str) and isinstance(value, str) and value == fact):
            return False
    if "format" in schema and not (schema.get("type") == "string" and formatted(value, schema["format"])):
        return False  # format counts only on a "type": "string" node, as at the spec gate
    if combined or {"const", "enum", "x-from-fact", "format"} & set(schema):
        return True  # the value is pinned, or a branch walked all of it
    if isinstance(value, str):
        return False
    if isinstance(value, dict):  # a key outside `properties` is free text, whatever additionalProperties says
        properties = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        return all(k in properties and closed_value(v, properties[k], facts, indexes) for k, v in value.items())
    if isinstance(value, list):
        return all(closed_value(v, schema.get("items"), facts, (*indexes, at)) for at, v in enumerate(value))
    return True


def formatted(value, fmt) -> bool:
    """Whether `value` is a str in the exact form of `fmt`, one of DATE_FORMATS: the pattern matches all of it and
    the parser accepts it (a trailing Z is read as +00:00). Any other format, or any other value, is refused."""
    if not (isinstance(fmt, str) and fmt in DATE_FORMATS and isinstance(value, str)):
        return False
    pattern, parse = DATE_FORMATS[fmt]
    if pattern.fullmatch(value) is None:
        return False
    try:
        parse(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError:
        return False
    return True


def json_type(value, kind) -> bool:
    """Whether a JSON value has a JSON Schema type: an integer is an int and never a bool, a number is an int or a
    finite float and never a bool."""
    if kind in ("integer", "number"):
        numeric = int if kind == "integer" else (int, float)
        return isinstance(value, numeric) and not isinstance(value, bool) \
            and (isinstance(value, int) or math.isfinite(value))  # isfinite on a huge int raises OverflowError
    expected = {"string": str, "boolean": bool, "null": type(None), "object": dict, "array": list}.get(kind)
    return expected is not None and isinstance(value, expected)


def same_json(a, b) -> bool:
    """JSON equality: a boolean equals only itself, numbers compare by value, and anything else needs the same type."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, (dict, list)):
        return type(a) is type(b) and json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    return type(a) is type(b) and a == b


def fact_leaves(facts, schema) -> list[tuple] | None:
    """Each leaf of `facts` paired with its facts_schema node, or None when the facts do not fit the grammar that
    facts_schema_problem allows: an `enum` value matched exactly, an object holding every listed property and no
    other, an array whose every item fits, a string, an integer, or a finite number (a boolean is neither). The one
    test of whether a row's facts fit."""
    if not isinstance(schema, dict):
        return None
    kind = schema.get("type")
    if "enum" in schema:
        fits = isinstance(facts, str) and isinstance(schema["enum"], list) and facts in schema["enum"]
    elif kind == "object":
        properties = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        if not isinstance(facts, dict) or set(facts) != set(properties):
            return None
        return _all_leaves([(value, properties[key]) for key, value in facts.items()])
    elif kind == "array":
        return _all_leaves([(value, schema.get("items")) for value in facts]) if isinstance(facts, list) else None
    elif kind == "string":
        fits = isinstance(facts, str)
    elif kind in ("number", "integer"):
        fits = isinstance(facts, int if kind == "integer" else (int, float)) and not isinstance(facts, bool) \
            and (isinstance(facts, int) or math.isfinite(facts))  # json.loads reads NaN and Infinity; an int is finite
    else:
        fits = False
    return [(facts, schema)] if fits else None


def _all_leaves(pairs: list[tuple]) -> list[tuple] | None:
    found: list[tuple] = []
    for value, schema in pairs:
        if (leaves := fact_leaves(value, schema)) is None:
            return None
        found += leaves
    return found


def facts_schema_problem(schema, tasks, where: str = "") -> str | None:
    """The path of the first fact in facts_schema that a row could not state in its input, else None. The root is an
    object; every object lists its properties, all of them `required`, with `additionalProperties: false`; every
    leaf is a string, number or integer; only a number may carry `"x-percent": true`; and an `enum` fact lists
    strings, maps each one in `"x-cues"` to a non-empty list of the phrases that signal it, and may map ids from
    `tasks`, the family's O*NET task ids, in `"x-task-values"` to the values that task uses (rule 4)."""
    name, kind = where or "facts_schema", schema.get("type") if isinstance(schema, dict) else None
    if not isinstance(schema, dict) or ("x-percent" in schema and not (schema["x-percent"] is True
                                                                       and kind in ("number", "integer"))):
        return name
    if "enum" not in schema and ("x-cues" in schema or "x-task-values" in schema):
        return name
    if "enum" in schema:  # types first: a list or object member would make set() raise
        values, cues, used = schema["enum"], schema.get("x-cues"), schema.get("x-task-values", {})
        if not (where and kind in (None, "string") and strings(values) and isinstance(cues, dict)
                and set(cues) == set(values) and isinstance(used, dict)):
            return name
        phrases = all(strings(c) and all(p.strip() for p in c) for c in cues.values())
        fits = set(used) <= {str(task) for task in tasks} and all(strings(v) and set(v) <= set(values) for v in used.values())
        return None if phrases and fits else name
    required = schema.get("required")
    if kind == "object" and isinstance(schema.get("properties"), dict) and schema["properties"] \
            and schema.get("additionalProperties") is False and isinstance(required, list) \
            and all(isinstance(key, str) for key in required) and set(required) == set(schema["properties"]):
        return next((found for key, sub in schema["properties"].items()
                     if (found := facts_schema_problem(sub, tasks, f"{where}.{key}" if where else key)) is not None), None)
    if kind == "array" and where:
        return facts_schema_problem(schema.get("items"), tasks, f"{where}[]")
    return None if kind in ("string", "number", "integer") and where else name


def enum_facts(facts, schema, path: str = "") -> list[tuple]:
    """Each `enum` leaf of facts that fit `schema` (fact_leaves), as (path, value, schema node). A path is
    dot-separated keys with `[]` after an array key, so every item of an array shares one path: `items[].kind`."""
    if "enum" in schema:
        return [(path, facts, schema)]
    if isinstance(facts, dict):
        return [found for key, value in facts.items()
                for found in enum_facts(value, schema["properties"][key], f"{path}.{key}" if path else key)]
    if isinstance(facts, list):
        return [found for value in facts for found in enum_facts(value, schema["items"], f"{path}[]")]
    return []


def input_template(value) -> str:
    """Rule 4: a row's input as a template. A string as is, anything else as a canonical JSON dump (sorted keys), then
    each run of digits as one `0` and each run of whitespace as one space."""
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True, ensure_ascii=False)
    return re.sub(r"\s+", " ", re.sub(r"\d+", "0", text))


def variety_gate(rows: list[dict], facts_schema: dict, family: dict, split: str) -> None:
    """Rule 4 on one split's facts rows (they fit facts_schema: answer_rows ran first). For each task with 2 or more
    rows: every enum fact path the rows reach, whose values for the task (its `x-task-values` entry, else its whole
    `enum`) number 2 or more, takes at least 2 distinct values pooled over the rows; and at most half the rows
    (floor) share one input_template. A row whose sample_no is not the family's is left to the coverage gate. The
    refusal names the split, the task id, the path and counts only: no input, fact value or template, since a
    held-out one must never reach a message."""
    for task in family["tasks"]:
        own = [row for row in rows if row["sample_no"] == task["sample_no"]]
        if len(own) < 2:
            continue
        where, seen = f"{split} task {task['task_id']}", {}
        for row in own:
            for path, value, node in enum_facts(row["facts"], facts_schema):
                seen.setdefault(path, (node, set()))[1].add(value)
        for path, (node, values) in seen.items():
            allowed = node.get("x-task-values", {}).get(str(task["task_id"]), node["enum"])
            # Only the task's own values count: a stray value from outside its list adds no variety.
            if len(set(allowed)) >= 2 and len(values & set(allowed)) < 2:
                raise GateFailed("variety", f"{where}: {path} has one value")
        shared = max(Counter(input_template(row["input"]) for row in own).values())
        if shared > len(own) // 2:
            raise GateFailed("variety", f"{where}: {shared} of {len(own)} rows share one template")


def strings(value) -> bool:
    """A non-empty JSON list of strings."""
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) for item in value)


def normalized(value) -> str:
    return " ".join((value if isinstance(value, str) else json.dumps(value, sort_keys=True)).split()).lower()


def as_output(expected) -> str:
    return expected if isinstance(expected, str) else json.dumps(expected, ensure_ascii=False)


def one_char_changed(text: str) -> str:
    """The text with its last letter or digit swapped for another one."""
    for at in range(len(text) - 1, -1, -1):
        char = text[at]
        if char.isalnum():
            new = ("2" if char == "1" else "1") if char.isdigit() else ("c" if char.lower() == "b" else "b")
            return text[:at] + new + text[at + 1:]
    return text + "x"


def mutations(expected, schema: dict | None) -> list[tuple[str, object]]:
    """Wrong answers made from a right one: three changes to any answer's text, and for an object up to three
    changes to its fields, each only where the schema makes it detectable."""
    text = as_output(expected)
    found = [("empty output", ""), ("one char changed", one_char_changed(text)), ("appended junk", text + JUNK)]
    if not isinstance(expected, dict) or not isinstance(schema, dict):
        return found
    properties = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    listed = schema.get("required") if isinstance(schema.get("required"), list) else []
    required = [k for k in listed if isinstance(k, str) and k in expected]
    # A list of types ("string" or "null") may allow the changed value, so only a single type is changed.
    typed = [k for k in expected if isinstance(properties.get(k), dict) and isinstance(properties[k].get("type"), str)]
    strings = [k for k, v in expected.items() if isinstance(v, str) and v != "x"]
    fields = []
    if required:
        fields.append(("drop field", {k: v for k, v in expected.items() if k != required[0]}))
    if strings:
        fields.append(("string to x", {**expected, strings[0]: "x"}))
    if typed:
        value = expected[typed[0]]
        other = {str: 0, bool: "true", int: "1", float: "1.5", list: {}, dict: [], type(None): 0}.get(type(value), None)
        fields.append(("change type", {**expected, typed[0]: other}))
    return [*fields, *found]


def rejected(sandbox, check: Path, pairs: list[tuple[dict, str]], gate: str) -> list[bool]:
    """Whether the checker rejects each (case, output), in one sandboxed run of the driver and files the evals use."""
    if not pairs:
        return []
    nonce, stdin = driver_stdin([["grade", case, output] for case, output in pairs])
    done = sandbox(["python3", "-I", "-c", CHECK_DRIVER], checker_files(check), CHECK_TIMEOUT, stdin=stdin)
    found = driver_verdicts(done.stdout.decode("utf-8", "replace"), done.returncode, nonce, len(pairs))
    if found is None:
        raise GateFailed(gate, "the checker did not run")
    return [bool(problems) for problems in found]


def data_gate(rows: list[dict], family: dict, per_task: int, check: Path, schema: dict | None, sandbox) -> None:
    """Rule 10: coverage, unique ids, unique inputs, answer failed (the answer key's expected passes the check), and
    the mutation gate, which needs an output schema and a checker that rejects every wrong answer made from each row.
    A checker that rejects the answer key's expected on every row is an AnswerKeyFault. Rows are named by position."""
    if not isinstance(schema, dict) or not schema:
        raise GateFailed("mutation", "no output_schema")
    counts = Counter(row["sample_no"] for row in rows)
    for task in family["tasks"]:
        if counts.get(task["sample_no"], 0) != per_task:
            raise GateFailed("coverage", f"sample_no {task['sample_no']}")
    unknown = sorted(set(counts) - {task["sample_no"] for task in family["tasks"]})
    if unknown:
        raise GateFailed("coverage", f"sample_no {unknown[0]}")
    seen_ids, seen_inputs = set(), set()
    for number, row in enumerate(rows, 1):
        if row["id"] in seen_ids:
            raise GateFailed("unique ids", f"row {number}")
        if normalized(row["input"]) in seen_inputs:
            raise GateFailed("unique inputs", f"row {number}")
        seen_ids.add(row["id"])
        seen_inputs.add(normalized(row["input"]))
    cases = [{"id": row["id"], "input": row["input"], "expected": row["expected"]} for row in rows]
    verdicts = rejected(sandbox, check, [(case, as_output(case["expected"])) for case in cases], "answer failed")
    if verdicts and all(verdicts):  # the spec's checker and its answer key disagree: the spec is wrong, not the rows
        raise AnswerKeyFault("gate answer key failed: check_grade rejected answer.py's answer on every row of the reply")
    for number, no in enumerate(verdicts, 1):
        if no:
            raise GateFailed("answer failed", f"row {number}")  # expected is answer.py's: rule 1
    wrong = [(number, kind, (case, as_output(bad))) for number, (row, case) in enumerate(zip(rows, cases), 1)
             for kind, bad in mutations(row["expected"], schema)]
    for (number, kind, _pair), no in zip(wrong, rejected(sandbox, check, [w[2] for w in wrong], "mutation")):
        if not no:
            raise GateFailed("mutation", f"row {number} ({kind})")


def overlap_gate(heldout: list[dict], dev: list[dict], facts: list | tuple = (), examples=None,
                 skill_files: list | tuple = (), output_schema=None, exempt: list | None = None) -> None:
    """No held-out input equals a dev input, no ids are shared, and no dev value is, or holds as text, a held-out
    value the queue's leak check would refuse at commit. `dev` is every committed row: dev and validation.

    Nor does a held-out row reuse the spec's `facts_examples` (kind "example reuse"): its facts (`facts[n]`, aligned
    with `heldout`) equal to an example's, or an expected answer that CI's honesty audit would flag as copied into
    one of `skill_files` (the manifest and SKILL.md as they stand). That second test is the audit's own: its needles,
    with its length floors and its exemption for text in `exempt`, and its matcher. `exempt` is what the audit loads
    as dev, the rows of evals/dev.jsonl only (`dev` when not given); validation rows exempt nothing there. Only the
    answer needles are used, since a held-out input line is not an example's value."""
    dev_inputs, dev_ids = {normalized(row["input"]) for row in dev}, {row["id"] for row in dev}
    for number, row in enumerate(heldout, 1):
        if normalized(row["input"]) in dev_inputs or row["id"] in dev_ids:
            raise GateFailed("overlap", f"row {number}")
    taken = {_canon(example) for example in (examples if isinstance(examples, list) else [])}
    for number, own in enumerate(facts[:len(heldout)], 1):
        if _canon(own) in taken:
            raise GateFailed("example reuse", f"row {number}")
    texts = [text for text in map(audit_lines, skill_files) if text is not None]
    for number, needles in enumerate(_heldout_needles(heldout, dev if exempt is None else exempt, output_schema) if texts else (), 1):
        answers = dataclasses.replace(needles, keys=frozenset(), lines=())
        if any(_copied_case(lines, blob, answers, [], [], {}) is not None for lines, blob in texts):
            raise GateFailed("example reuse", f"row {number}")
    needles, texts = heldout_values(json.dumps(row) for row in heldout)
    for number, row in enumerate(dev, 1):
        if any(_canon(node) in needles for doc in _documents(json.dumps(row)) for node in _nodes(doc)):
            raise GateFailed("overlap", f"dev row {number}")
        flat = [" ".join(json.dumps(row, ensure_ascii=escaped).split()) for escaped in (False, True)]
        if any(form in text for form in texts for text in flat):  # a held-out text inside a value, as the queue refuses
            raise GateFailed("overlap", f"dev row {number}")


def audit_lines(path: Path) -> tuple[list[str], str] | None:
    """A skill file's folded lines and their blob, read as the honesty audit's copy scan reads it; None for a file the
    scan skips (missing, a symlink, or over its size cap)."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > _COPY_MAX_FILE_BYTES:
        return None
    lines = [_fold_ws(line) for line in path.read_text(encoding="utf-8", errors="ignore").splitlines()]
    return lines, "\n".join(lines)


def validation_gate(rows: list[dict], dev: list[dict]) -> None:
    """Every validation row id starts with "v-", and no validation row shares an input or an id with a dev row."""
    dev_inputs, dev_ids = {normalized(row["input"]) for row in dev}, {row["id"] for row in dev}
    for number, row in enumerate(rows, 1):
        if not row["id"].startswith("v-"):
            raise GateFailed("row format", f"row {number}")
        if normalized(row["input"]) in dev_inputs or row["id"] in dev_ids:
            raise GateFailed("overlap", f"row {number}")


def private_dir(path: Path) -> Path:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def write_private(path: Path, text: str) -> None:
    private_dir(path.parent)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as handle:
        handle.write(text)
    os.chmod(path, 0o600)


def heldout_seed(folder: Path) -> str:
    """Eight random bytes, made once per attempt and reused when the same attempt runs again."""
    path = folder / "seed"
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    seed = secrets.token_bytes(8).hex()
    write_private(path, seed + "\n")
    return seed
