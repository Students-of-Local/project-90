#!/usr/bin/env python3
"""Dry-run front end for the multi-step-runner Project 90 skill.

This script is the skill's renderer. It is read-only, stdlib only, and never executes a step:
skill scripts may not import os, runpy, or subprocess, and may not write files, under
`p90 scan --strict`. Its job is the card contract:

  * read the model's raw plan from --input or --plan;
  * reject a card that cannot be a run plan at all (no steps, no state path, a step without its
    four keys), with FIX lines and exit code 1;
  * re-serialize an accepted card in canonical key order (steps, verify, resume; n, skill, input,
    produces) WITHOUT adding, dropping, coercing, or renaming anything, so the checker still sees
    every real mistake (an extra field, a string n, a dropped step, a wrong path, bad wording);
  * --report prints the run record the plan would produce;
  * --state prints a read-only progress card from an existing state.json, so a run resumes by
    skipping the steps that already have a record.

The strict plan rules (skill catalog, wiring, paths, verify lines) live in scripts/check.py, and
real execution with runpy plus the state.json write live in scripts/p90_multi_step_runner.py at
the repository root, which the repository's read-only rule for skill scripts does not cover.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PLAN_KEYS = ("steps", "verify", "resume")
STEP_KEYS = ("n", "skill", "input", "produces")


def _parse(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = str(text or "").strip().lstrip("\ufeff").strip()
    if not raw:
        return None, [
            "FIX: The plan is empty. Output one raw JSON object with steps, verify, and resume."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove the markdown code fence. Output one raw JSON object and nothing else."
        ]
    if not raw.startswith("{"):
        return None, [
            "FIX: The plan must be one JSON object starting with a brace, not a sentence."
        ]
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [
            f"FIX: The plan is not valid JSON ({exc.msg} at line {exc.lineno}, column {exc.colno})."
        ]
    if not isinstance(value, dict):
        return None, [
            "FIX: The plan must be a JSON object with steps, verify, and resume."
        ]
    return value, []


def _shape(plan: dict[str, Any]) -> list[str]:
    """Structural only: types and required keys. The checker owns paths, catalog, and wording."""
    fixes: list[str] = []
    for key in PLAN_KEYS:
        if key not in plan:
            fixes.append(f"FIX: The plan is missing the top-level key {key!r}.")
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        fixes.append("FIX: steps must be a non-empty list with one object per skill.")
    if not isinstance(plan.get("verify"), list):
        fixes.append("FIX: verify must be a list of the two check lines.")
    if not isinstance(plan.get("resume"), str) or not str(plan.get("resume")).strip():
        fixes.append("FIX: resume must be the path of the state file the run writes.")
    if isinstance(steps, list):
        for idx, step in enumerate(steps):
            label = f"steps[{idx}]"
            if not isinstance(step, dict):
                fixes.append(
                    f"FIX: {label} must be a JSON object with n, skill, input, and produces."
                )
                continue
            for key in STEP_KEYS:
                if key not in step:
                    fixes.append(f"FIX: {label} is missing the key {key!r}.")
            if (
                not isinstance(step.get("skill"), str)
                or not str(step.get("skill")).strip()
            ):
                fixes.append(f"FIX: {label}.skill must be one skill id string.")
            inp = step.get("input")
            if not isinstance(inp, dict) or not isinstance(inp.get("source"), str):
                fixes.append(
                    f'FIX: {label}.input must be an object with a string source, like {{"source": "<path>"}}.'
                )
            prods = step.get("produces")
            if (
                not isinstance(prods, list)
                or not prods
                or not all(isinstance(p, str) for p in prods)
            ):
                fixes.append(
                    f"FIX: {label}.produces must be a list with one artifact path string."
                )
    return fixes


def _ordered(obj: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    """Known keys first in contract order, then any extra key exactly as it arrived."""
    out: dict[str, Any] = {k: obj[k] for k in keys if k in obj}
    for key, value in obj.items():
        if key not in out:
            out[key] = value
    return out


def canonical_plan(plan: dict[str, Any]) -> dict[str, Any]:
    out = _ordered(plan, PLAN_KEYS)
    steps = out.get("steps")
    if isinstance(steps, list):
        out["steps"] = [
            _ordered(s, STEP_KEYS) if isinstance(s, dict) else s for s in steps
        ]
    return out


def _report(plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "run": str(plan["resume"]).strip(),
        "steps": len(plan["steps"]),
        "status": "done",
    }


def _progress(state: dict[str, Any], run_path: str) -> dict[str, Any]:
    records = state.get("steps")
    records = records if isinstance(records, list) else []
    done = [r.get("n") for r in records if isinstance(r, dict)]
    present = []
    missing = []
    for record in records:
        if not isinstance(record, dict):
            continue
        for path in record.get("produces") or []:
            if isinstance(path, str):
                (present if Path(path).is_file() else missing).append(path)
    return {
        "run": run_path,
        "status": state.get("status"),
        "steps_done": len(records),
        "done_n": done,
        "artifacts_present": present,
        "artifacts_missing": missing,
        "failed_step": state.get("failed_step"),
        "next_step": None
        if state.get("failed_step") or state.get("status") == "done"
        else len(records) + 1,
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Validate and canonicalize a multi-step run plan (dry run)."
    )
    ap.add_argument("--input", "-i", help="File holding the model's raw plan JSON.")
    ap.add_argument("--plan", help="File holding a plan JSON (same as --input).")
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print the plan without executing (default).",
    )
    ap.add_argument(
        "--report",
        action="store_true",
        help="Print the run record the plan would produce.",
    )
    ap.add_argument(
        "--state",
        help="Read an existing state.json and print a progress card (read-only).",
    )
    args = ap.parse_args()

    if args.state:
        try:
            state = json.loads(Path(args.state).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"FIX: Cannot read the state file: {exc}")
            return 1
        if not isinstance(state, dict):
            print("FIX: The state file must be one JSON object.")
            return 1
        print(
            json.dumps(
                _progress(state, str(Path(args.state))), ensure_ascii=False, indent=2
            )
        )
        return 0

    source = args.input or args.plan
    if not source:
        print("FIX: Pass --input with the plan file.")
        return 1
    try:
        text = Path(source).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"FIX: Cannot read the plan file: {exc}")
        return 1

    plan, problems = _parse(text)
    if plan is not None:
        problems = _shape(plan)
    if problems:
        for line in problems:
            print(line)
        return 1
    assert plan is not None
    ordered = canonical_plan(plan)

    if args.report:
        print(json.dumps(_report(ordered), ensure_ascii=False))
        return 0

    print(json.dumps(ordered, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
