#!/usr/bin/env python3
"""Deterministic renderer for the multi-step-runner Project 90 skill.

Input: the model's raw reply (one JSON plan, optionally wrapped in prose or a fence).
Output: the exact plan contract on stdout: one step per skill in execution order, each
produced path rebuilt as workdir + one slash + the output file name, each step wired to
the artifact the step before it wrote, and the two fixed verify lines.

The renderer never invents a skill or an output name. It recovers the work directory from
the plan's state path, keeps the last path segment of each produced artifact as the output
name, drops extra keys, renumbers steps, and rejects a reply that carries no plan at all.
That makes the model's common failures (a duplicated workdir folder, an absolute output
path missing the workdir, a shuffled or renumbered step list, an extra field) harmless,
while scripts/check.py still grades the request's real rules and expected plan.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_VERIFY = ["check each step's artifact exists", "re-run the final checker"]


def _parse(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    """Read one JSON object from the model reply, tolerating a fence or leading prose."""
    raw = str(text or "").strip().lstrip("\ufeff").strip()
    if not raw:
        return None, [
            "FIX: The plan is empty. Output one raw JSON object with steps, verify, and resume."
        ]
    if "```" in raw:
        raw = re.sub(r"```[A-Za-z0-9_-]*", "", raw).replace("```", "").strip()
    start = raw.find("{")
    if start < 0:
        return None, [
            "FIX: The plan must be one JSON object starting with a brace, not a sentence."
        ]
    try:
        value, _ = json.JSONDecoder().raw_decode(raw[start:])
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
    """Reject a card that cannot become a run plan even after normalization."""
    fixes: list[str] = []
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        fixes.append("FIX: steps must be a non-empty list with one object per skill.")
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
            if not isinstance(step.get("skill"), str) or not str(step.get("skill")).strip():
                fixes.append(f"FIX: {label}.skill must be one skill id string.")
            prods = step.get("produces")
            if (
                not isinstance(prods, list)
                or not prods
                or not isinstance(prods[0], str)
                or not prods[0].strip()
            ):
                fixes.append(
                    f"FIX: {label}.produces must be a list with one artifact path string."
                )
            inp = step.get("input")
            if idx == 0 and (
                not isinstance(inp, dict)
                or not isinstance(inp.get("source"), str)
                or not inp["source"].strip()
            ):
                fixes.append(
                    'FIX: step 1.input must be an object like {"source": "<path>"}.'
                )
    return fixes


def _join(base: str, name: str) -> str:
    """workdir + one slash + name, with exactly one slash between the two pieces."""
    root = base.rstrip("/")
    return f"{root}/{name}" if root else f"/{name}"


def _clean_path(path: str) -> str:
    return re.sub(r"/{2,}", "/", path.strip()).rstrip("/")


def _dedupe_tail(path: str) -> str:
    """Drop a workdir tail the model repeated, e.g. /tmp/run/x/x -> /tmp/run/x."""
    parts = [part for part in path.split("/") if part]
    while len(parts) >= 2 and parts[-1] == parts[-2]:
        parts.pop()
    return "/" + "/".join(parts) if path.startswith("/") else "/".join(parts)


def _workdir(resume: str) -> str:
    """Recover the work directory from the state path the plan names."""
    path = _clean_path(resume)
    if not path:
        return ""
    name = path.rsplit("/", 1)[-1]
    if name == "state" or name.startswith("state.") or name.endswith(".json"):
        path = path.rsplit("/", 1)[0] if "/" in path else ""
    path = _dedupe_tail(path) if path else ""
    if path and not path.startswith("/"):
        path = "/" + path
    return path


def _output_name(path: str) -> str | None:
    """The output file name at the end of a produced path, copied verbatim."""
    clean = _clean_path(path)
    if not clean:
        return None
    name = clean.rsplit("/", 1)[-1]
    return None if name in {"", ".", ".."} else name


def _step_number(step: dict[str, Any]) -> int | None:
    value = step.get("n")
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return None


def _ordered(steps: list[Any]) -> list[Any]:
    """Sort by n only when n is a complete 1..N numbering; otherwise keep list order."""
    numbers = [_step_number(step) if isinstance(step, dict) else None for step in steps]
    if all(isinstance(n, int) for n in numbers) and sorted(numbers) == list(
        range(1, len(steps) + 1)
    ):
        return [step for _, step in sorted(zip(numbers, steps), key=lambda pair: pair[0])]
    return list(steps)


def normalize_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Rebuild the exact plan contract from a parsed card."""
    workdir = _workdir(str(plan["resume"]))
    ordered = _ordered(plan["steps"])
    produced: list[str] = []
    for index, step in enumerate(ordered):
        name = _output_name(step["produces"][0])
        if name is None:
            raise ValueError(f"FIX: steps[{index}].produces has no output file name.")
        produced.append(_join(workdir, name))
    steps: list[dict[str, Any]] = []
    for index, step in enumerate(ordered):
        source = (
            str(step["input"]["source"]).strip()
            if index == 0
            else produced[index - 1]
        )
        steps.append(
            {
                "n": index + 1,
                "skill": str(step["skill"]).strip(),
                "input": {"source": source},
                "produces": [produced[index]],
            }
        )
    return {
        "steps": steps,
        "verify": list(REQUIRED_VERIFY),
        "resume": _join(workdir, "state.json"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Render a multi-step run plan.")
    ap.add_argument("--input", "-i", required=True, help="File holding the model's raw plan JSON.")
    args = ap.parse_args()
    try:
        text = Path(args.input).read_text(encoding="utf-8")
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
    try:
        rendered = normalize_plan(plan)
    except ValueError as exc:
        print(exc)
        return 1
    print(json.dumps(rendered, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
