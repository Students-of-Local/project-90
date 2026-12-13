#!/usr/bin/env python3
"""Execute a multi-step-runner plan in-process and keep a durable, resumable state.json.

Why this lives at the repository root and not in the skill folder: every script under
`skills/<id>/scripts/` must pass `p90 scan --strict`, which forbids `os`, `runpy`, `subprocess`,
and every file write. The plan rules and the state validation still live in the skill
(`skills/multi-step-runner/scripts/check.py`); this file is only the small imperative shell that
imports that checker and runs the steps. That split keeps one source of truth for what a valid
plan and a valid state are.

A step is executed without a shell and without the network: the sibling skill's own
`scripts/render.py` is loaded with `runpy.run_path` in this interpreter, with
`sys.argv = [render.py, "--input", <step input json>]`. Its stdout becomes the step artifact when
it does not write the artifact itself. After every step the state file is rewritten atomically, so
a crash or a failure leaves one record per completed step and nothing for the steps that did not
run. Resuming skips the completed prefix (after re-checking each artifact digest) and starts at the
first unfinished step.

Usage:
  p90_multi_step_runner.py --plan plan.json --case case.json --dry-run
  p90_multi_step_runner.py --plan plan.json --case case.json --execute
  p90_multi_step_runner.py --plan plan.json --state /tmp/run/state.json --check-state
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import runpy
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
HERE = Path(__file__).resolve().parent
CHECKER = HERE.parent / "skills" / "multi-step-runner" / "scripts" / "check.py"


class RunError(RuntimeError):
    """A step failed, or the run could not start."""


def load_checker(path: Path = CHECKER) -> Any:
    spec = importlib.util.spec_from_file_location("multi_step_runner_check", path)
    if spec is None or spec.loader is None:
        raise RunError(f"Cannot load the skill checker at {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def now_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(tmp, path)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_skill_renderer(skills_root: Path, skill_id: str) -> Path:
    """Resolve `<skills_root>/<skill_id>/scripts/render.py`, rejecting traversal and symlinks."""
    if not isinstance(skill_id, str) or not SKILL_ID_RE.match(skill_id):
        raise RunError(
            f"Refusing skill id {skill_id!r}: ids are lowercase letters, digits, and dashes."
        )
    root = skills_root.resolve()
    skill_dir = (root / skill_id).resolve()
    if skill_dir.parent != root or skill_dir.is_symlink() or not skill_dir.is_dir():
        raise RunError(f"Skill {skill_id!r} is not a directory under {root}.")
    manifest = skill_dir / "manifest.json"
    if not manifest.is_file():
        raise RunError(f"Skill {skill_id!r} is not certified: it has no manifest.json.")
    declared = _read_json(manifest)
    if not isinstance(declared, dict) or declared.get("id") != skill_id:
        raise RunError(f"Skill {skill_id!r} manifest does not declare that id.")
    for key in ("checker", "renderer"):
        rel = declared.get(key)
        if not isinstance(rel, str) or not rel:
            continue
        if Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise RunError(f"Skill {skill_id!r} declares an unsafe {key} path.")
    renderer = skill_dir / "scripts" / "render.py"
    if not renderer.is_file() or renderer.is_symlink():
        raise RunError(f"Skill {skill_id!r} has no scripts/render.py to run.")
    return renderer


def _step_input_file(workdir: Path, n: int) -> Path:
    return workdir / ".p90-run" / f"step-{n}.input.json"


def run_step(
    step: dict[str, Any], skills_root: Path, workdir: Path
) -> tuple[list[str], str]:
    """Run one step in-process and return (artifact paths, digest of the one artifact)."""
    renderer = resolve_skill_renderer(skills_root, str(step.get("skill")))
    produces = [str(p) for p in step.get("produces") or []]
    if len(produces) != 1:
        raise RunError(f"Step {step.get('n')} must produce exactly one artifact.")
    artifact = Path(produces[0])
    artifact.parent.mkdir(parents=True, exist_ok=True)
    input_path = _step_input_file(workdir, int(step["n"]))
    input_path.parent.mkdir(parents=True, exist_ok=True)
    input_path.write_text(
        json.dumps(step.get("input"), ensure_ascii=False), encoding="utf-8"
    )
    if artifact.exists():
        artifact.unlink()

    saved_argv = sys.argv[:]
    saved_path = list(sys.path)
    buffer = io.StringIO()
    sys.argv = [str(renderer), "--input", str(input_path)]
    sys.path.insert(0, str(renderer.parent))
    try:
        with contextlib.redirect_stdout(buffer):
            runpy.run_path(str(renderer), run_name="__main__")
    except SystemExit as exc:  # a renderer may end with sys.exit(0) or a nonzero code
        if exc.code not in (0, None):
            raise RunError(f"{step.get('skill')} exited with code {exc.code}") from exc
    except BaseException as exc:  # noqa: BLE001 - any step failure stops the run, with its message
        raise RunError(
            f"{step.get('skill')} raised {type(exc).__name__}: {exc}"
        ) from exc
    finally:
        sys.argv = saved_argv
        sys.path[:] = saved_path

    if not artifact.exists():
        printed = buffer.getvalue().strip()
        if not printed:
            raise RunError(
                f"{step.get('skill')} wrote no artifact and printed nothing."
            )
        text = printed if printed.endswith("\n") else printed + "\n"
        artifact.write_text(text, encoding="utf-8")
    if not artifact.is_file() or artifact.stat().st_size == 0:
        raise RunError(f"{step.get('skill')} produced an empty artifact at {artifact}.")
    return produces, _sha256_file(artifact)


def _record_prefix(
    state: Any, plan: dict[str, Any], check: Any
) -> list[dict[str, Any]]:
    """The longest run of completed records whose artifacts are still intact."""
    if not isinstance(state, dict) or state.get("plan_sha256") != check.plan_sha256(
        plan
    ):
        return []
    records = state.get("steps")
    if not isinstance(records, list):
        return []
    kept: list[dict[str, Any]] = []
    for idx, record in enumerate(records[: len(plan["steps"])]):
        if not isinstance(record, dict) or record.get("n") != idx + 1:
            break
        prefix = [*kept, record]
        problems = check.validate_state(
            {
                "version": 1,
                "plan_sha256": state.get("plan_sha256"),
                "status": "done" if len(prefix) == len(plan["steps"]) else "running",
                "started_at": state.get("started_at", record.get("at", "")),
                "updated_at": state.get("updated_at", record.get("at", "")),
                "steps": prefix,
                "failed_step": None,
            },
            plan,
            require_artifacts=True,
        )
        if problems:
            break
        kept.append(record)
    return kept


def run_plan(
    plan: dict[str, Any],
    skills_root: Path,
    *,
    case_input: str | None = None,
    check: Any | None = None,
    state_path: Path | None = None,
    dry_run: bool = False,
    restart: bool = False,
) -> dict[str, Any]:
    """Validate, then execute or dry-run one plan. Returns the `{"run","steps","status"}` record."""
    check = check or load_checker()
    if case_input is not None:
        case = check.load_case(case_input)
        problems = check.check_plan(plan, case)
        if problems:
            raise RunError("Plan rejected: " + " | ".join(problems))
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        raise RunError("Plan rejected: no steps.")
    # Preflight: every named skill must exist, be certified, and expose scripts/render.py before
    # the run writes any state, so a missing skill is a rejected plan and not a half-run.
    for step in steps:
        resolve_skill_renderer(skills_root, str(step.get("skill")))

    state_file = Path(state_path or plan.get("resume") or "state.json")
    if not isinstance(plan.get("resume"), str) and state_path is None:
        raise RunError("Plan rejected: no resume path.")
    record = {"run": str(state_file), "steps": len(steps), "status": "done"}
    if dry_run:
        return record

    workdir = state_file.parent
    workdir.mkdir(parents=True, exist_ok=True)
    existing = None
    if state_file.is_file() and not restart:
        try:
            existing = _read_json(state_file)
        except (OSError, json.JSONDecodeError) as exc:
            raise RunError(
                f"Existing state file is unreadable ({exc}); pass --restart."
            ) from exc
        if isinstance(existing, dict) and existing.get("status") == "done":
            if not check.validate_state(existing, plan):
                return record
    records = (
        _record_prefix(existing, plan, check) if isinstance(existing, dict) else []
    )
    started_at = (existing or {}).get("started_at") or now_stamp()
    if not isinstance(started_at, str) or not started_at:
        started_at = now_stamp()

    state: dict[str, Any] = {
        "version": 1,
        "plan_sha256": check.plan_sha256(plan),
        "status": "running",
        "started_at": started_at,
        "updated_at": now_stamp(),
        "steps": records,
        "failed_step": None,
    }
    _write_json_atomic(state_file, state)

    for step in steps[len(records) :]:
        try:
            produces, digest = run_step(step, skills_root, workdir)
        except RunError as exc:
            state["status"] = "failed"
            state["failed_step"] = {
                "n": step.get("n"),
                "skill": step.get("skill"),
                "error": str(exc),
            }
            state["updated_at"] = now_stamp()
            _write_json_atomic(state_file, state)
            return {"run": str(state_file), "steps": len(steps), "status": "failed"}
        state["steps"] = [
            *state["steps"],
            {
                "n": step["n"],
                "skill": step["skill"],
                "input_sha256": check.step_input_sha256(step),
                "produces": produces,
                "status": "done",
                "artifact_sha256": digest,
                "at": now_stamp(),
            },
        ]
        state["updated_at"] = now_stamp()
        _write_json_atomic(state_file, state)

    state["status"] = "done"
    state["failed_step"] = None
    state["updated_at"] = now_stamp()
    _write_json_atomic(state_file, state)
    problems = check.validate_state(state, plan)
    if problems:
        raise RunError(
            "Run finished but its state is inconsistent: " + " | ".join(problems)
        )
    return record


def _case_text(path: Path) -> str:
    raw = _read_json(path)
    if isinstance(raw, dict) and "input" in raw:
        inner = raw["input"]
        return inner if isinstance(inner, str) else json.dumps(inner)
    if isinstance(raw, str):
        return raw
    return json.dumps(raw)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Run or dry-run a multi-step P90 plan with resumable state."
    )
    ap.add_argument("--plan", required=True, help="Plan JSON file.")
    ap.add_argument("--case", help="Case input file; enables the semantic plan checks.")
    ap.add_argument(
        "--skills-root",
        default=str(HERE.parent / "skills"),
        help="Directory holding certified skills.",
    )
    ap.add_argument("--state", help="Override the plan's resume path.")
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate the plan and print the run record only.",
    )
    ap.add_argument(
        "--execute", action="store_true", help="Run the steps and write the state file."
    )
    ap.add_argument(
        "--restart",
        action="store_true",
        help="Ignore an existing state file and run from step 1.",
    )
    ap.add_argument(
        "--check-state",
        action="store_true",
        help="Validate --state (or the plan's resume path) only.",
    )
    args = ap.parse_args()

    check = load_checker()
    plan = _read_json(Path(args.plan))
    if not isinstance(plan, dict):
        print("FIX: The plan must be one JSON object.", file=sys.stderr)
        return 2
    case_input = _case_text(Path(args.case)) if args.case else None

    if args.check_state:
        state_file = Path(args.state or plan.get("resume") or "")
        state = _read_json(state_file)
        problems = check.validate_state(state, plan)
        for line in problems:
            print(line)
        if problems:
            return 1
        print("PASS")
        return 0

    try:
        record = run_plan(
            plan,
            Path(args.skills_root),
            case_input=case_input,
            check=check,
            state_path=Path(args.state) if args.state else None,
            dry_run=args.dry_run or not args.execute,
            restart=args.restart,
        )
    except RunError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    problems = check.validate_run(record, plan)
    if problems:
        for line in problems:
            print(line)
        return 1
    print(json.dumps(record, ensure_ascii=False))
    return 0 if record["status"] == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
