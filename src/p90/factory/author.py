"""The family author runner: the spec, generator and dev_eval stages, each written by a teacher and gated.

`p90 factory resume --runner p90.factory.author:run`. Every reply is one JSON object of files; any path
outside the stage's list refuses the whole reply, and every gate failure is recorded against the model
that wrote it, so two failures move routing up a tier.
"""
from __future__ import annotations

import json
import os
import re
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
# A test asserting that the checker rejects a bad output.
BAD_OUTPUT_ASSERT = re.compile(
    r"assert(?:True|NotEqual|Greater|GreaterEqual)\s*\(\s*(?:len\(\s*)?(?:\w+\.)?check_(?:runtime|grade)\s*\("
    r"|assertIn\(\s*[\"']F(?:IX|AIL):"
)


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


def protocol(root: Path, family: dict, model: str) -> dict:
    """The pre-registration: what the family is graded on, fixed before any teacher writes a line."""
    return {
        "family_id": family["id"], "family_sha256": family_sha256(root, family["id"]),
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
        record.write_text(json.dumps(protocol(ctx.worktree, family, self.model), indent=2) + "\n", encoding="utf-8")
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
        record_outcome(self.ledger, ctx.family_id, "spec", result.model, True)

    def stamp_manifest(self, ctx: StageContext, family: dict, model: str) -> None:
        """Write the family's O*NET Task IDs into the manifest, so `p90.attempts` budgets every task."""
        path = ctx.worktree / skill_paths(ctx.family_id)["manifest"]
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.fail(ctx, model, "spec gate failed: manifest")
        if not isinstance(manifest, dict):
            self.fail(ctx, model, "spec gate failed: manifest")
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
        if not scan_path(root / "skills" / family_id, strict=True).passed:
            return "scan"
        return None

    def spec_gate(self, root: Path, family_id: str) -> str | None:
        """The first spec gate that fails, else None."""
        gate = self.skill_gate(root, family_id)
        if gate:
            return gate
        test = root / skill_paths(family_id)["test"]
        if not test.is_file():
            return "checker tests"
        argv = ["python3", "-I", "-m", "unittest", "discover", "-s", "tests/skills", "-t", "tests/skills", "-p", test.name]
        if self.sandbox(argv, root, TEST_TIMEOUT).returncode != 0:
            return "checker tests"
        if not BAD_OUTPUT_ASSERT.search(test.read_text(encoding="utf-8")):
            return "bad output test"
        return None


def run(ctx: StageContext) -> None:
    """The queue's runner entry point."""
    Author()(ctx)
