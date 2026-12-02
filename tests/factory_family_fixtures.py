"""Fixtures for the family author runner tests: a fake router, a scratch worktree and a small skill."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path

from p90.factory.family import family_sha256
from p90.factory.ledger import Ledger
from p90.factory.queue import StageContext
from p90.factory.router import Result
from p90.factory.sandbox import copy_in, sandbox_available, sandbox_run

ROOT = Path(__file__).resolve().parents[1]
FAMILY_ID = "demo-fam"
TEST_PATH = "tests/skills/test_demo_fam_check.py"


def family(task_count: int = 2) -> dict:
    return {
        "id": FAMILY_ID, "title": "Demo family", "domain": "data-extract", "notes": "",
        "tasks": [
            {"sample_no": 10 + n, "onet_soc": "43-9061.00", "task_id": str(2503 + n),
             "statement": f"Record item number {n} with its name and count in a log."}
            for n in range(task_count)
        ],
    }


MANIFEST = {
    "id": FAMILY_ID, "title": "Demo family record", "domain": "data-extract", "version": "0.1.0",
    "fulfills": [FAMILY_ID], "scope": "Turn a name and count line into JSON.", "tags": ["demo", "json"],
    "max_params_b": 3.0, "max_attempts": 3, "temperature": 0.1, "max_tokens": 256, "think": False,
    "skill_file": "SKILL.md", "checker": "scripts/check.py", "bare_prompt": "Give name and count as JSON.",
    "output_schema": {
        "type": "object", "additionalProperties": False, "required": ["name", "count"],
        "properties": {"name": {"type": "string", "x-from-fact": "name"}, "count": {"type": "integer"}},
    },
    "facts_schema": {
        "type": "object", "additionalProperties": False, "required": ["name", "count"],
        "properties": {"name": {"type": "string", "description": "The item name."},
                       "count": {"type": "integer", "description": "The item count."}},
    },
    "facts_examples": [{"name": "bolt", "count": 3}],
}
SKILL_MD = "---\nname: demo-fam\ndescription: Name and count to JSON.\n---\n\n# Demo\n\nOutput {\"name\": str, \"count\": int}.\n"
CHECK_PY = '''#!/usr/bin/env python3
"""Checker for the demo family."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def check_runtime(case_input, output):
    try:
        data = json.loads(output)
    except ValueError:
        return ["FIX: Output must be one JSON object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object."]
    fixes = []
    for key, kind in (("name", str), ("count", int)):
        if key not in data:
            fixes.append(f"FIX: Add the {key} field.")
        elif not isinstance(data[key], kind) or isinstance(data[key], bool):
            fixes.append(f"FIX: {key} must be {kind.__name__}.")
    return fixes


def check_grade(case, output):
    errors = check_runtime(case["input"], output)
    if not errors and json.loads(output) != case["expected"]:
        errors.append("FAIL: output differs from expected")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    for line in issues or ["PASS"]:
        print(line)
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
'''
ANSWER_PY = '''"""The demo family's answer key."""


def answer(facts):
    return {"name": facts["name"], "count": facts["count"]}
'''
TEST_PY = '''import importlib.util
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "skills" / "demo-fam" / "scripts" / "check.py"
SPEC = importlib.util.spec_from_file_location("demo_check", PATH)
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)
CASE = {"input": "name: a; count: 1", "expected": {"name": "a", "count": 1}}


class DemoCheck(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(CHECK.check_grade(CASE, '{"name": "a", "count": 1}'), [])

    def test_bad_output_fails(self):
        self.assertTrue(CHECK.check_grade(CASE, '{"name": "a"}'))
'''


GEN_DEV = '''"""Dev cases for the demo family. GEN_DEV_MARKER"""
import argparse
import json

ap = argparse.ArgumentParser()
ap.add_argument("--seed", required=True)
ap.add_argument("--per-task", type=int, required=True)
args = ap.parse_args()
LAYOUTS = ["", "Stock line: ", "Shelf note - ", "Bin record > ", "Logged by hand, "]  # rule 4: vary each task's rows
for sample in SAMPLES:
    for k in range(args.per_task):
        name = f"item{args.seed}x{sample}x{k}"
        row = {"id": f"d-{args.seed}-{sample}-{k}", "sample_no": sample,
               "input": f"name: {name}; count: {k}", "facts": {"name": name, "count": k}}
        if isinstance(row["input"], str):
            row["input"] = LAYOUTS[k % len(LAYOUTS)] + row["input"]
        print(json.dumps(row))
'''
GEN_HELDOUT = GEN_DEV.replace("Dev cases", "Blind cases").replace('"d-', '"h-').replace("item", "zed").replace("count: {k}", "count: {k + 100}").replace('"count": k}', '"count": k + 100}')
GEN_VALIDATION = GEN_DEV.replace("Dev cases", "Validation cases").replace('"d-', '"v-').replace("item", "val").replace("count: {k}", "count: {k + 200}").replace('"count": k}', '"count": k + 200}')


def generator(source: str = GEN_DEV, samples=(10, 11)) -> str:
    return source.replace("SAMPLES", repr(list(samples)))


def skill_files(**changes: str) -> dict[str, str]:
    files = {
        f"skills/{FAMILY_ID}/manifest.json": json.dumps(MANIFEST, indent=2),
        f"skills/{FAMILY_ID}/SKILL.md": SKILL_MD,
        f"skills/{FAMILY_ID}/scripts/check.py": CHECK_PY,
        f"skills/{FAMILY_ID}/scripts/answer.py": ANSWER_PY,
        TEST_PATH: TEST_PY,
    }
    files.update(changes)
    return files


def reply(files: dict[str, str], *, fence: bool = True) -> str:
    body = json.dumps({"files": files})
    return f"Here is the skill.\n```json\n{body}\n```\n" if fence else body


def test_sandbox(argv, files, timeout, **kw):
    """The real sandbox where this host has bubblewrap; on a host without it (some CI runners) the fixture code,
    which is ours, runs on the same kind of scratch copy with the same reduced environment instead."""
    if sandbox_available():
        return sandbox_run(argv, files, timeout, **kw)
    scratch = Path(tempfile.mkdtemp(prefix="p90-test-"))
    try:
        copy_in(scratch, files)
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(scratch), "TMPDIR": str(scratch), "LANG": "C.UTF-8"}
        return subprocess.run(list(argv), cwd=scratch, env=env, input=kw.get("stdin"), capture_output=True, timeout=timeout)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


test_sandbox.__test__ = False  # not a test case


class FakeRouter:
    """Returns the queued replies in order and records every call; outcomes go to a real ledger."""

    def __init__(self, directory: Path, replies: list[tuple[str, str]]):
        self.ledger = Ledger(directory, secrets=())
        self.replies, self.calls = list(replies), []

    def route(self, kind, prompt, max_tokens, prefer=None, *, family_id="", stage="", avoid=frozenset(),
              response_schema=None):
        self.calls.append({"kind": kind, "prompt": prompt, "max_tokens": max_tokens, "family_id": family_id, "stage": stage,
                           "avoid": avoid, "response_schema": response_schema})
        text, model = self.replies.pop(0)
        return Result(text, "fake-lane", model, Decimal(0), 0, 0, 0, "req")


def make_worktree(root: Path, fam: dict | None = None) -> Path:
    """A scratch tree shaped like a family worktree on the base branch."""
    worktree = root / "worktree"
    shutil.copytree(ROOT / "skills" / "_template", worktree / "skills" / "_template")
    (worktree / "factory" / "families").mkdir(parents=True)
    (worktree / "factory" / "families" / f"{FAMILY_ID}.json").write_text(json.dumps(fam or family(), indent=2))
    (worktree / "tests" / "skills").mkdir(parents=True)
    return worktree


def spec_commit(worktree: Path) -> None:
    """Write the demo skill and its protocol.json into `worktree`, as a passing spec stage on this factory leaves them."""
    from p90.factory.author import protocol  # imported here: the author module imports the fixtures' own modules

    for name, content in skill_files().items():
        (worktree / name).parent.mkdir(parents=True, exist_ok=True)
        (worktree / name).write_text(content)
    record = worktree / "skills" / FAMILY_ID / "protocol.json"
    record.write_text(json.dumps(protocol(family(), family_sha256(worktree, FAMILY_ID), "student-1"), indent=2) + "\n")


def context(worktree: Path, stage: str, write_heldout=None) -> StageContext:
    return StageContext(FAMILY_ID, stage, (0, 1, 2), worktree, "", write_heldout)
