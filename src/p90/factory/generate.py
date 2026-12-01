"""Data gates for generated case sets, and the held-out seed.

Gate messages name the gate and a row id or sample number, never a row's content.
"""
from __future__ import annotations

import json
import os
import secrets
from collections import Counter
from pathlib import Path

from p90.factory.queue import QueueError, _canon, _documents, _nodes, heldout_values

CHECK_TIMEOUT = 300
# Runs in the sandbox: loads the model-written checker and reports, per (case, output), whether it rejects.
DRIVER = """import contextlib, importlib.util, io, json, sys
spec = importlib.util.spec_from_file_location("p90_check", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(mod)
rejected = []
for case, output in json.load(sys.stdin):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            rejected.append(bool(mod.check_grade(case, output)))
    except Exception:
        rejected.append(True)
sys.stdout.write("\\n" + json.dumps(rejected))
"""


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
                and isinstance(row["id"], str) and row["id"] and type(row["sample_no"]) is int):
            raise GateFailed("row format", f"line {number}")
        rows.append(row)
    return rows


def normalized(value) -> str:
    return " ".join((value if isinstance(value, str) else json.dumps(value, sort_keys=True)).split()).lower()


def as_output(expected) -> str:
    return expected if isinstance(expected, str) else json.dumps(expected, ensure_ascii=False)


def mutations(expected, schema: dict | None) -> list[tuple[str, object]]:
    """Up to three wrong answers made from a right one, each only where the schema makes it detectable."""
    if not isinstance(expected, dict) or not isinstance(schema, dict):
        return []
    required = [k for k in schema.get("required", []) if k in expected]
    typed = [k for k in expected if isinstance(schema.get("properties", {}).get(k), dict)
             and "type" in schema["properties"][k]]
    strings = [k for k, v in expected.items() if isinstance(v, str) and v != "x"]
    found = []
    if required:
        found.append(("drop field", {k: v for k, v in expected.items() if k != required[0]}))
    if strings:
        found.append(("string to x", {**expected, strings[0]: "x"}))
    if typed:
        value = expected[typed[0]]
        other = {str: 0, bool: "true", int: "1", float: "1.5", list: {}, dict: [], type(None): 0}.get(type(value), None)
        found.append(("change type", {**expected, typed[0]: other}))
    return found


def rejected(sandbox, check: Path, pairs: list[tuple[dict, str]]) -> list[bool]:
    """Whether the checker rejects each (case, output), in one sandboxed run."""
    if not pairs:
        return []
    # A scratch copy of the scripts folder, so the checker can import its own helpers and nothing else.
    done = sandbox(["python3", "-I", "-c", DRIVER, check.name], {".": check.parent}, CHECK_TIMEOUT,
                   stdin=json.dumps(pairs).encode())
    try:
        result = json.loads(done.stdout.decode("utf-8", "replace").rsplit("\n", 1)[-1])
    except ValueError:
        result = None
    if done.returncode != 0 or not isinstance(result, list) or len(result) != len(pairs):
        raise GateFailed("expected passes check", "the checker did not run")
    return [bool(r) for r in result]


def data_gate(rows: list[dict], family: dict, per_task: int, check: Path, schema: dict | None, sandbox) -> None:
    """Rule 10: coverage, unique ids, unique inputs, expected passes check, and the mutation gate."""
    counts = Counter(row["sample_no"] for row in rows)
    for task in family["tasks"]:
        if counts.get(task["sample_no"], 0) != per_task:
            raise GateFailed("coverage", f"sample_no {task['sample_no']}")
    unknown = sorted(set(counts) - {task["sample_no"] for task in family["tasks"]})
    if unknown:
        raise GateFailed("coverage", f"sample_no {unknown[0]}")
    seen_ids, seen_inputs = set(), set()
    for row in rows:
        if row["id"] in seen_ids:
            raise GateFailed("unique ids", f"row {row['id'][:80]}")
        if normalized(row["input"]) in seen_inputs:
            raise GateFailed("unique inputs", f"row {row['id'][:80]}")
        seen_ids.add(row["id"])
        seen_inputs.add(normalized(row["input"]))
    cases = [{"id": row["id"], "input": row["input"], "expected": row["expected"]} for row in rows]
    for row, no in zip(rows, rejected(sandbox, check, [(case, as_output(case["expected"])) for case in cases])):
        if no:
            raise GateFailed("expected passes check", f"row {row['id'][:80]}")
    wrong = [(row, kind, (case, as_output(bad))) for row, case in zip(rows, cases)
             for kind, bad in mutations(row["expected"], schema)]
    for (row, kind, _pair), no in zip(wrong, rejected(sandbox, check, [w[2] for w in wrong])):
        if not no:
            raise GateFailed("mutation", f"row {row['id'][:80]} ({kind})")


def overlap_gate(heldout: list[dict], dev: list[dict]) -> None:
    """No held-out input equals a dev input, no ids are shared, and no dev value is a held-out value the
    queue's leak check would refuse at commit."""
    dev_inputs, dev_ids = {normalized(row["input"]) for row in dev}, {row["id"] for row in dev}
    for row in heldout:
        if normalized(row["input"]) in dev_inputs or row["id"] in dev_ids:
            raise GateFailed("overlap", f"row {row['id'][:80]}")
    needles, _texts = heldout_values(json.dumps(row) for row in heldout)
    for row in dev:
        if any(_canon(node) in needles for doc in _documents(json.dumps(row)) for node in _nodes(doc)):
            raise GateFailed("overlap", f"dev row {row['id'][:80]}")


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
