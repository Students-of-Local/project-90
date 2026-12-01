"""Data gates for generated case sets, and the held-out seed.

Gate messages name the gate and a row id or sample number, never a row's content.
"""
from __future__ import annotations

import json
import os
import re
import secrets
from collections import Counter
from pathlib import Path

from p90.factory.queue import QueueError, _canon, _documents, _nodes, heldout_values
from p90.script_runner import CHECK_DRIVER, checker_files, driver_stdin, driver_verdicts

CHECK_TIMEOUT = 300
# A dev ("d-"), held-out ("h-") or validation ("v-") row id: short and plain, so no case text can ride in it.
ROW_ID = re.compile(r"[dhv]-[A-Za-z0-9-]{1,40}")
JUNK = " }junk"


class GateFailed(QueueError):
    def __init__(self, gate: str, where: str):
        super().__init__(f"gate {gate} failed: {where}")
        self.gate = gate


def parse_rows(stdout: bytes) -> list[dict]:
    rows = []
    for number, line in enumerate(stdout.decode("utf-8", "replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            raise GateFailed("row format", f"line {number}") from None
        if not (isinstance(row, dict) and set(row) == {"id", "sample_no", "input", "expected"}
                and isinstance(row["id"], str) and ROW_ID.fullmatch(row["id"]) and type(row["sample_no"]) is int):
            raise GateFailed("row format", f"line {number}")
        rows.append(row)
    return rows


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


def rejected(sandbox, check: Path, pairs: list[tuple[dict, str]]) -> list[bool]:
    """Whether the checker rejects each (case, output), in one sandboxed run of the driver and files the evals use."""
    if not pairs:
        return []
    nonce, stdin = driver_stdin([["grade", case, output] for case, output in pairs])
    done = sandbox(["python3", "-I", "-c", CHECK_DRIVER], checker_files(check), CHECK_TIMEOUT, stdin=stdin)
    found = driver_verdicts(done.stdout.decode("utf-8", "replace"), done.returncode, nonce, len(pairs))
    if found is None:
        raise GateFailed("expected passes check", "the checker did not run")
    return [bool(problems) for problems in found]


def data_gate(rows: list[dict], family: dict, per_task: int, check: Path, schema: dict | None, sandbox) -> None:
    """Rule 10: coverage, unique ids, unique inputs, expected passes check, and the mutation gate, which needs an
    output schema and a checker that rejects every wrong answer made from each row. Rows are named by position."""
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
    for number, no in enumerate(rejected(sandbox, check, [(case, as_output(case["expected"])) for case in cases]), 1):
        if no:
            raise GateFailed("expected passes check", f"row {number}")
    wrong = [(number, kind, (case, as_output(bad))) for number, (row, case) in enumerate(zip(rows, cases), 1)
             for kind, bad in mutations(row["expected"], schema)]
    for (number, kind, _pair), no in zip(wrong, rejected(sandbox, check, [w[2] for w in wrong])):
        if not no:
            raise GateFailed("mutation", f"row {number} ({kind})")


def overlap_gate(heldout: list[dict], dev: list[dict]) -> None:
    """No held-out input equals a dev input, no ids are shared, and no dev value is, or holds as text, a held-out
    value the queue's leak check would refuse at commit. `dev` is every committed row: dev and validation."""
    dev_inputs, dev_ids = {normalized(row["input"]) for row in dev}, {row["id"] for row in dev}
    for number, row in enumerate(heldout, 1):
        if normalized(row["input"]) in dev_inputs or row["id"] in dev_ids:
            raise GateFailed("overlap", f"row {number}")
    needles, texts = heldout_values(json.dumps(row) for row in heldout)
    for number, row in enumerate(dev, 1):
        if any(_canon(node) in needles for doc in _documents(json.dumps(row)) for node in _nodes(doc)):
            raise GateFailed("overlap", f"dev row {number}")
        flat = [" ".join(json.dumps(row, ensure_ascii=escaped).split()) for escaped in (False, True)]
        if any(form in text for form in texts for text in flat):  # a held-out text inside a value, as the queue refuses
            raise GateFailed("overlap", f"dev row {number}")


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
