"""The family author runner: the spec, generator and dev_eval stages, each written by a teacher and gated.

`p90 factory resume --runner p90.factory.author:run`. Every reply is one JSON object of files; any path
outside the stage's list refuses the whole reply, and every gate failure is recorded against the model
that wrote it, so two failures move routing up a tier.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import secrets
from functools import cached_property
from pathlib import Path, PurePosixPath
from string import Template

from p90.factory.family import MIN_TRIALS, SEEDS, cases_per_task, family_sha256, load_family
from p90.factory.ledger import Ledger
from p90.factory.outcomes import record_outcome
from p90.factory.queue import QueueError, StageContext
from p90.factory.sandbox import sandbox_run
from p90.schema import MAX_SKILL_LINES, validate_skill
from p90.security import scan_path

PROMPTS = Path(__file__).resolve().parent / "prompts"
SPEC_MAX_TOKENS = 16_000
TEST_TIMEOUT = 120
# Pre-registered in protocol.json: every gate a family passes before it is P90 Certified.
GATES = (
    "SKILL.md length", "manifest", "scan", "checker tests", "bad output test",
    "coverage", "unique ids", "unique inputs", "expected passes check", "mutation", "overlap",
    "dev 0 failures", "heldout 0 failures", "min trials", "min per task", "coverage verdict",
)
REPLY_FORMAT = """## Reply format

Reply with one JSON object and nothing else (a ```json fence around it is fine):

{"files": {"<repo path>": "<the whole file content>"}}

Allowed paths, and no others: $allowed. Any other path refuses the whole reply."""
CHECKERS = {"check_grade", "check_runtime"}
# Assertions that hold only when their first argument, the checker's result, is not empty.
NOT_EMPTY = {"assertTrue", "assertNotEqual", "assertGreater", "assertGreaterEqual"}
# Runs the checker tests in the sandbox and prints the counts behind a nonce it reads from stdin before the test
# module loads: a summary the test file prints, or an early exit, is no result. A test file built to walk the
# interpreter's frames could still read the nonce; the data gates in the generator stage check the checker again.
TEST_DRIVER = """import io, json, sys, unittest
def main(nonce, pattern):
    loader = unittest.TestLoader()
    suite = loader.discover("tests/skills", pattern=pattern, top_level_dir="tests/skills")
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    counts = {"run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors) + len(loader.errors),
              "skipped": len(result.skipped), "expected_failures": len(result.expectedFailures),
              "unexpected_successes": len(result.unexpectedSuccesses)}
    sys.__stdout__.write("\\n" + nonce + " " + json.dumps(counts) + "\\n")
    sys.__stdout__.flush()
main(sys.stdin.readline().strip(), sys.argv[1])
"""


def parse_reply(text: str) -> dict[str, str]:
    """The `files` map of the first complete top-level JSON object in `text`."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _end = decoder.raw_decode(text, match.start())
        except ValueError:
            continue
        files = value.get("files") if isinstance(value, dict) else None
        if isinstance(files, dict) and files and all(isinstance(k, str) and isinstance(v, str) for k, v in files.items()):
            return files
        break
    raise QueueError("reply not parseable")


def bad_path(worktree: Path, files: dict[str, str], allowed: set[str]) -> str | None:
    """The first path a reply may not write: off the list, `..`, absolute, or through a symlink."""
    for name in files:
        parts = PurePosixPath(name).parts
        if name not in allowed or name.startswith("/") or ".." in parts or "\\" in name:
            return name
        target = worktree / name
        for part in (target, *target.parents):
            if part == worktree:
                break
            if part.is_symlink():
                return name
    return None


def is_check_call(node: ast.AST) -> bool:
    """A call to the checker itself (`check_grade(...)` or `CHECK.check_runtime(...)`), or `len()` of one."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len" and node.args:
        node = node.args[0]
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    return (isinstance(func, ast.Name) and func.id in CHECKERS) or (isinstance(func, ast.Attribute) and func.attr in CHECKERS)


def asserts_rejection(node: ast.AST) -> bool:
    """True for an assertion that fails unless the checker reports a problem."""
    if isinstance(node, ast.Assert):
        return is_check_call(node.test)
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args):
        return False
    name, args = node.func.attr, node.args
    if name in NOT_EMPTY:
        return is_check_call(args[0])
    if name == "assertIn" and len(args) >= 2:
        first = args[0]
        return (isinstance(first, ast.Constant) and isinstance(first.value, str)
                and first.value.startswith(("FIX:", "FAIL:")) and is_check_call(args[1]))
    if name in {"assertEqual", "assertListEqual"} and len(args) >= 2:
        for got, want in ((args[0], args[1]), (args[1], args[0])):
            if is_check_call(got) and isinstance(want, (ast.List, ast.Tuple)) and want.elts:
                return True
    return False


def bad_output_asserted(source: str) -> bool:
    """Whether a `test_*` method of a TestCase class asserts that the checker rejects an output.

    Parsed, not searched: a comment or a string that only looks like the assertion does not count.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef):
            continue
        if not any((getattr(b, "attr", None) or getattr(b, "id", "")).endswith("TestCase") for b in cls.bases):
            continue
        for method in cls.body:
            if isinstance(method, ast.FunctionDef) and method.name.startswith("test"):
                if any(asserts_rejection(node) for node in ast.walk(method)):
                    return True
    return False


def tests_passed(stdout: bytes, nonce: str) -> bool:
    """Whether TEST_DRIVER's own line reports at least one test run and nothing failed, errored or skipped."""
    lines = stdout.decode("utf-8", "replace").splitlines()
    if not lines or not lines[-1].startswith(nonce + " "):
        return False
    try:
        counts = json.loads(lines[-1][len(nonce) + 1:])
    except ValueError:
        return False
    if not isinstance(counts, dict) or not all(type(v) is int for v in counts.values()):
        return False
    return counts.get("run", 0) > 0 and all(counts.get(k, 1) == 0 for k in
                                            ("failures", "errors", "skipped", "expected_failures", "unexpected_successes"))


def snapshot(root: Path) -> dict[str, str]:
    """A hash of every path in the worktree but git's own: a symlink by its target, a file by its bytes."""
    seen = {}
    for folder, dirs, names in os.walk(root):
        here = Path(folder)
        if here == root:
            dirs[:] = [d for d in dirs if d != ".git"]
            names = [n for n in names if n != ".git"]
        for name in [*dirs, *names]:
            path = here / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink():
                seen[rel] = "link:" + os.readlink(path)
            elif path.is_file():
                seen[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
            else:
                seen[rel] = "dir" if path.is_dir() else "other"
    return seen


def skill_paths(family_id: str) -> dict[str, str]:
    skill = f"skills/{family_id}"
    return {
        "manifest": f"{skill}/manifest.json", "skill": f"{skill}/SKILL.md", "check": f"{skill}/scripts/check.py",
        "render": f"{skill}/scripts/render.py", "test": f"tests/skills/test_{family_id.replace('-', '_')}_check.py",
        "protocol": f"{skill}/protocol.json",
    }


def fill(name: str, **values: str) -> str:
    return Template((PROMPTS / name).read_text(encoding="utf-8")).substitute(values)


def student_model() -> str:
    from p90.cli import DEFAULT_MODEL

    return os.environ.get("P90_STUDENT_MODEL") or DEFAULT_MODEL


def protocol(family: dict, sha256: str, model: str) -> dict:
    """The pre-registration: what the family is graded on, fixed before any teacher writes a line.

    `sha256` is the hash of the family file's bytes, so the grader can rebuild this from the base branch.
    """
    return {
        "family_id": family["id"], "family_sha256": sha256,
        "tasks": [{k: task[k] for k in ("sample_no", "onet_soc", "task_id")} for task in family["tasks"]],
        "cases_per_task": cases_per_task(len(family["tasks"])), "seeds": SEEDS, "max_failures": 0,
        "min_trials": MIN_TRIALS, "student_model": model, "gates": list(GATES),
    }


class Author:
    def __init__(self, *, router=None, sandbox=sandbox_run, model: str | None = None):
        self._router, self.sandbox, self._model = router, sandbox, model

    @cached_property
    def router(self):
        from p90.factory.router import Router

        return self._router or Router()

    @property
    def ledger(self) -> Ledger:
        return self.router.ledger

    @cached_property
    def model(self) -> str:
        return self._model or student_model()

    def __call__(self, ctx: StageContext) -> None:
        stages = {"spec": self.spec}
        if ctx.stage not in stages:
            raise QueueError(f"the author runner has no {ctx.stage} stage")
        stages[ctx.stage](ctx)

    def fail(self, ctx: StageContext, model: str, reason: str):
        record_outcome(self.ledger, ctx.family_id, ctx.stage, model, False)
        raise QueueError(reason)

    def take(self, ctx: StageContext, result, allowed: set[str]) -> dict[str, str]:
        """Parse a reply and write its files, or record the failure and write nothing."""
        try:
            files = parse_reply(result.text)
        except QueueError:
            self.fail(ctx, result.model, "reply not parseable")
        refused = bad_path(ctx.worktree, files, allowed)
        if refused is not None:
            self.fail(ctx, result.model, f"path not allowed: {refused[:200]}")
        for name, content in files.items():
            target = ctx.worktree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        return files

    def spec(self, ctx: StageContext) -> None:
        family, paths = load_family(ctx.worktree, ctx.family_id), skill_paths(ctx.family_id)
        record = ctx.worktree / paths["protocol"]
        record.parent.mkdir(parents=True, exist_ok=True)
        registered = json.dumps(protocol(family, family_sha256(ctx.worktree, ctx.family_id), self.model), indent=2) + "\n"
        record.write_text(registered, encoding="utf-8")
        allowed = {paths[k] for k in ("manifest", "skill", "check", "render", "test")}
        template = ctx.worktree / "skills" / "_template"
        prompt = fill(
            "spec.md", family_id=ctx.family_id, family_json=json.dumps(family, indent=2, ensure_ascii=False),
            test_path=paths["test"], template_manifest=(template / "manifest.json").read_text(encoding="utf-8").strip(),
            template_skill=(template / "SKILL.md").read_text(encoding="utf-8").strip(),
            template_check=(template / "scripts" / "check.py").read_text(encoding="utf-8").strip(),
            reply_format=Template(REPLY_FORMAT).substitute(allowed=", ".join(sorted(allowed))),
        )
        result = self.router.route("draft", prompt, SPEC_MAX_TOKENS, family_id=ctx.family_id, stage="spec")
        self.take(ctx, result, allowed)
        self.stamp_manifest(ctx, family, result.model)
        gate = self.spec_gate(ctx.worktree, ctx.family_id)
        if gate:
            self.fail(ctx, result.model, f"spec gate failed: {gate}")
        now = json.dumps(protocol(load_family(ctx.worktree, ctx.family_id), family_sha256(ctx.worktree, ctx.family_id),
                                  self.model), indent=2) + "\n"
        if record.is_symlink() or not record.is_file() or record.read_text(encoding="utf-8") != registered or now != registered:
            self.fail(ctx, result.model, "spec gate failed: protocol")
        record_outcome(self.ledger, ctx.family_id, "spec", result.model, True)

    def stamp_manifest(self, ctx: StageContext, family: dict, model: str) -> None:
        """Write the family's O*NET Task IDs into the manifest, so `p90.attempts` budgets every task, and name the
        family as the one skill it fulfills, whatever the model wrote."""
        path = ctx.worktree / skill_paths(ctx.family_id)["manifest"]
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.fail(ctx, model, "spec gate failed: manifest")
        if not isinstance(manifest, dict):
            self.fail(ctx, model, "spec gate failed: manifest")
        manifest["fulfills"] = [ctx.family_id]
        manifest["onet_task_ids"] = sorted({task["task_id"] for task in family["tasks"]}, key=int)
        path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def skill_gate(self, root: Path, family_id: str) -> str | None:
        """The gates SKILL.md and its scripts pass again after every later edit."""
        skill_md = root / skill_paths(family_id)["skill"]
        if not skill_md.is_file() or len(skill_md.read_text(encoding="utf-8").splitlines()) > MAX_SKILL_LINES:
            return "SKILL.md length"
        # The evals are written by later stages, so their absence is not a spec failure.
        later = {f"{family_id}: missing evals/dev.jsonl", f"{family_id}: missing evals/heldout.jsonl"}
        if [error for error in validate_skill(family_id, root) if error not in later]:
            return "manifest"
        manifest = json.loads((root / skill_paths(family_id)["manifest"]).read_text(encoding="utf-8"))
        if manifest.get("fulfills") != [family_id]:
            return "manifest"
        if not scan_path(root / "skills" / family_id, strict=True).passed:
            return "scan"
        return None

    def spec_gate(self, root: Path, family_id: str) -> str | None:
        """The first spec gate that fails, else None.

        The checker tests run first, in the sandbox on a scratch copy, and the worktree must come back byte for byte
        unchanged; every other gate then reads the files exactly as the queue will commit them.
        """
        paths = skill_paths(family_id)
        test = root / paths["test"]
        if test.is_symlink() or not test.is_file():
            return "checker tests"
        before = snapshot(root)
        nonce = secrets.token_hex(16)
        done = self.sandbox(["python3", "-I", "-c", TEST_DRIVER, test.name],
                            {f"skills/{family_id}": root / "skills" / family_id, paths["test"]: test}, TEST_TIMEOUT,
                            stdin=f"{nonce}\n".encode())
        if snapshot(root) != before or done.returncode != 0 or not tests_passed(done.stdout, nonce):
            return "checker tests"
        gate = self.skill_gate(root, family_id)
        if gate:
            return gate
        if not bad_output_asserted(test.read_text(encoding="utf-8")):
            return "bad output test"
        return None

def run(ctx: StageContext) -> None:
    """The queue's runner entry point."""
    Author()(ctx)
