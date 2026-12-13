#!/usr/bin/env python3
"""Deterministic two-layer checker for the pipeline-plan-route Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] (REQUEST + CATALOG) and the candidate
plan. It never reads case["expected"].
Layer 2 (`grade`):  runs Layer 1 + exact chain assertions against case["expected"].

Validates the plan as a single linear chain: s1 <- user_input, s2 <- s1, s3 <- s2, ...
Every skill must come from the input catalog, every step must be consumed by the next
step, and checkpoint_keys must name every output key in step order for resume.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ("steps", "checkpoint_keys")
STEP_KEYS = ("step_id", "skill", "input_from", "output_key", "params")
MAX_STEPS = 8
MIN_STEPS = 2
STEP_ID_RE = re.compile(r"^s([1-9][0-9]*)$")
CATALOG_LINE_RE = re.compile(r"^\s*-\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?::|\|)")


def parse_catalog(text: str) -> list[str]:
    """Skill ids from CATALOG lines, in order, deduplicated."""
    seen: list[str] = []
    for line in text.splitlines():
        m = CATALOG_LINE_RE.match(line)
        if m and m.group(1) not in seen:
            seen.append(m.group(1))
    return seen


def _load_plan(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON plan object with keys steps and checkpoint_keys."
        ]
    fixes: list[str] = []
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences (```). Output ONLY one raw JSON object."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single raw JSON object starting with { and ending with }."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object {...}."]
    top = set(data.keys())
    missing = [k for k in TOP_KEYS if k not in top]
    extra = sorted(top - set(TOP_KEYS))
    if missing:
        fixes.append(
            f"FIX: Missing top-level keys: {', '.join(missing)}. Use exactly steps and checkpoint_keys."
        )
    if extra:
        fixes.append(
            f"FIX: Remove extra top-level keys: {', '.join(extra)}. Use exactly steps and checkpoint_keys."
        )
    if missing:
        return None, fixes
    return data, fixes


def _validate_chain(input_text: str, plan: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    catalog = parse_catalog(input_text)
    if not catalog:
        fixes.append(
            "FIX: No CATALOG lines found in the input; the plan cannot be validated against the catalog."
        )
        return fixes

    steps = plan.get("steps")
    if not isinstance(steps, list):
        return ["FIX: steps must be a JSON array of step objects."]
    if len(steps) < MIN_STEPS:
        return [f"FIX: A pipeline needs at least {MIN_STEPS} steps. Got {len(steps)}."]
    if len(steps) > MAX_STEPS:
        return [f"FIX: A pipeline has at most {MAX_STEPS} steps. Got {len(steps)}."]

    output_keys: list[str] = []
    step_ids: list[str] = []
    for idx, step in enumerate(steps):
        n = idx + 1
        if not isinstance(step, dict):
            fixes.append(f"FIX: Step {n} must be a JSON object.")
            continue
        keys = set(step.keys())
        missing = [k for k in STEP_KEYS if k not in keys]
        extra = sorted(keys - set(STEP_KEYS))
        if missing:
            fixes.append(f"FIX: Step {n} is missing keys: {', '.join(missing)}.")
        if extra:
            fixes.append(
                f"FIX: Step {n} has extra keys: {', '.join(extra)}. Each step has exactly step_id, skill, input_from, output_key, params."
            )
        if missing:
            continue

        step_id = step.get("step_id")
        if not isinstance(step_id, str) or not STEP_ID_RE.match(step_id):
            fixes.append(f"FIX: Step {n} step_id must be 's{n}'. Got {step_id!r}.")
            step_id = f"s{n}"
        elif step_id != f"s{n}":
            fixes.append(
                f"FIX: Step {n} step_id is {step_id!r}; steps must be s1, s2, s3, ... in order, so use 's{n}'."
            )
            step_id = f"s{n}"
        if step_id in step_ids:
            fixes.append(
                f"FIX: step_id {step_id!r} is used twice. Every step_id must be unique."
            )
        step_ids.append(step_id)

        skill = step.get("skill")
        if not isinstance(skill, str) or skill not in catalog:
            fixes.append(
                f"FIX: Step {n} skill {skill!r} is not in the CATALOG. Copy one catalog id exactly."
            )

        expected_from = "user_input" if n == 1 else f"s{n - 1}"
        input_from = step.get("input_from")
        if not isinstance(input_from, str) or input_from != expected_from:
            if n == 1:
                rule = "step 1 starts the chain, so it reads the fixed start marker, not a step id"
            else:
                rule = f"step {n} reads the step_id of the step before it ({expected_from})"
            fixes.append(
                f"FIX: Step {n} input_from is wrong; {rule}. Got {input_from!r}."
            )

        expected_key = f"{step_id}_out"
        output_key = step.get("output_key")
        if not isinstance(output_key, str) or output_key != expected_key:
            fixes.append(
                f"FIX: Step {n} output_key is wrong; it is this step's step_id followed by _out. Got {output_key!r}."
            )
            output_key = expected_key
        if output_key in output_keys:
            fixes.append(
                f"FIX: output_key {output_key!r} is used twice. Every output_key must be unique."
            )
        output_keys.append(output_key)

        if not isinstance(step.get("params"), dict):
            fixes.append(f"FIX: Step {n} params must be a JSON object. Use {{}}.")

    if fixes:
        return fixes

    # No orphan outputs: every step except the last must feed a later step.
    for idx, step in enumerate(steps):
        n = idx + 1
        if n == len(steps):
            continue
        consumed = any(
            later.get("input_from") == step["step_id"] for later in steps[idx + 1 :]
        )
        if not consumed:
            fixes.append(
                f"FIX: Step {n} output is never consumed. Point the next step input_from at {step['step_id']!r}."
            )

    checkpoints = plan.get("checkpoint_keys")
    if not isinstance(checkpoints, list) or not all(
        isinstance(k, str) for k in checkpoints
    ):
        fixes.append("FIX: checkpoint_keys must be a JSON array of output key strings.")
        return fixes
    if checkpoints != output_keys:
        fixes.append(
            f"FIX: checkpoint_keys must list every output_key in step order: {json.dumps(output_keys)}."
        )
    return fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    plan, fixes = _load_plan(output)
    if plan is None:
        return fixes
    return [*fixes, *_validate_chain(input_text, plan)]


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    plan, _ = _load_plan(output)
    if plan is None:
        return errors
    if _validate_chain(str(case["input"]), plan):
        return errors

    exp = case.get("expected") or {}
    steps = plan["steps"]
    got_skills = [step["skill"] for step in steps]
    exp_skills = list(exp.get("skills") or [])
    if exp_skills and got_skills != exp_skills:
        errors.append(
            f"FAIL: skill chain {got_skills} does not match expected {exp_skills}"
        )

    got_from = [step["input_from"] for step in steps]
    exp_from = list(exp.get("input_from") or [])
    if exp_from and got_from != exp_from:
        errors.append(
            f"FAIL: input_from chain {got_from} does not match expected {exp_from}"
        )

    got_outputs = [step["output_key"] for step in steps]
    exp_outputs = list(exp.get("output_keys") or [])
    if exp_outputs and got_outputs != exp_outputs:
        errors.append(
            f"FAIL: output_key chain {got_outputs} does not match expected {exp_outputs}"
        )

    exp_checkpoints = list(exp.get("checkpoint_keys") or [])
    if exp_checkpoints and plan["checkpoint_keys"] != exp_checkpoints:
        errors.append(
            f"FAIL: checkpoint_keys {plan['checkpoint_keys']} does not match expected {exp_checkpoints}"
        )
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
        check_runtime(str(case["input"]), output)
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
