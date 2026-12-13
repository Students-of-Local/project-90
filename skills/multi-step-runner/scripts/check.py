#!/usr/bin/env python3
"""Deterministic two-layer checker for the multi-step-runner Project 90 skill, plus the one
authoritative validator for the run state file that the host runner writes.

Layer 1 (`runtime`): inspects ONLY case["input"] and the candidate plan (one raw JSON object).
It reports FIX lines for a wrong shape, an unknown or reordered skill, a step that consumes a
path no earlier step produced, a missing or extra step, wrong output paths, a wrong verify list,
a wrong resume path, or a shell/network instruction hidden in the plan.
Layer 2 (`grade`):   runs Layer 1, then compares the candidate plan against case["expected"]
exactly (same keys, same order, same values). A plausible but different plan fails.

`validate_state` / `validate_run` are the run-record half of the contract. The host runner
(scripts/p90_multi_step_runner.py, outside the skill dir because skill scripts are read-only
under `p90 scan --strict`) calls them after every step, so a skipped step, a missing artifact,
or a status that disagrees with the records is caught in the same place the plan is checked.
This file is stdlib only, reads files, never writes, never runs a subprocess, never uses the
network.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

PLAN_KEYS = ("steps", "verify", "resume")
STEP_KEYS = ("n", "skill", "input", "produces")
REQUIRED_VERIFY = ("check each step's artifact exists", "re-run the final checker")
STATE_KEYS = (
    "version",
    "plan_sha256",
    "status",
    "started_at",
    "updated_at",
    "steps",
    "failed_step",
)
RECORD_KEYS = (
    "n",
    "skill",
    "input_sha256",
    "produces",
    "status",
    "artifact_sha256",
    "at",
)
FORBIDDEN_KEYS = {
    "command",
    "commands",
    "shell",
    "cmd",
    "bash",
    "sh",
    "url",
    "uri",
    "http",
    "https",
    "network",
    "exec",
    "subprocess",
    "sudo",
}
ISO_Z_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
STATE_STATUSES = ("running", "done", "failed")
MAX_STEPS = 5


class CaseError(ValueError):
    """The case input is not a usable runner request."""


def canonical_json(obj: Any) -> str:
    """Stable JSON text: sorted keys, compact separators, UTF-8 kept readable."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _join(base: str, name: str) -> str:
    return base.rstrip("/") + "/" + name


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_object(text: str, label: str) -> tuple[Any, list[str]]:
    raw = str(text or "").strip().lstrip("\ufeff").strip()
    if not raw:
        return None, [
            f"FIX: {label} is empty. Output one raw JSON object and nothing else."
        ]
    if "```" in raw:
        return None, [
            f"FIX: Remove the markdown code fence from {label}. Output one raw JSON object."
        ]
    if not raw.startswith("{"):
        return None, [
            f"FIX: {label} must be one JSON object starting with a brace, not prose."
        ]
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [
            f"FIX: {label} is not valid JSON ({exc.msg} at line {exc.lineno}, column {exc.colno})."
        ]
    if not isinstance(value, dict):
        return None, [
            f"FIX: {label} must be a JSON object with keys steps, verify, and resume."
        ]
    return value, []


def load_case(input_text: str) -> dict[str, Any]:
    """Read the case input card and normalize the fields the plan is built from."""
    request, fixes = _parse_object(input_text, "The input")
    if fixes:
        raise CaseError(fixes[0])
    assert request is not None
    goal = request.get("goal")
    if not isinstance(goal, str) or not goal.strip():
        raise CaseError(
            "FIX: The input has no goal text. A plan is built from the input card."
        )
    inputs = request.get("inputs")
    if not isinstance(inputs, dict) or len(inputs) != 1:
        raise CaseError(
            "FIX: The input must carry exactly one starting artifact under inputs."
        )
    source = next(iter(inputs.values()))
    if not isinstance(source, str) or not source.strip() or not source.startswith("/"):
        raise CaseError(
            "FIX: The starting artifact under inputs must be one absolute path."
        )
    workdir = request.get("workdir")
    if (
        not isinstance(workdir, str)
        or not workdir.strip()
        or not workdir.startswith("/")
    ):
        raise CaseError("FIX: The input must name an absolute workdir.")
    skills = request.get("skills")
    if not isinstance(skills, list) or not 2 <= len(skills) <= MAX_STEPS:
        raise CaseError(
            f"FIX: skills must list between 2 and {MAX_STEPS} certified skill ids in order."
        )
    if any(not isinstance(s, str) or not s.strip() for s in skills):
        raise CaseError("FIX: Every entry in skills must be one non-empty skill id.")
    if len(set(skills)) != len(skills):
        raise CaseError(
            "FIX: skills lists a skill twice; each certified skill is one step."
        )
    outputs = request.get("outputs")
    if not isinstance(outputs, list) or len(outputs) != len(skills):
        raise CaseError(
            "FIX: outputs must list one file name per skill, in the same order."
        )
    for name in outputs:
        if (
            not isinstance(name, str)
            or not name.strip()
            or "/" in name
            or name in {".", ".."}
        ):
            raise CaseError(
                "FIX: Every entry in outputs must be one bare file name, like clean.csv."
            )
    if len(set(outputs)) != len(outputs):
        raise CaseError(
            "FIX: outputs repeats a file name; every step writes its own artifact."
        )
    return {
        "goal": goal.strip(),
        "source": source.strip(),
        "workdir": workdir.strip(),
        "skills": [s.strip() for s in skills],
        "outputs": [o.strip() for o in outputs],
    }


def step_produces(case: Mapping[str, Any], index: int) -> str:
    """The one artifact path step `index` (0-based) must produce."""
    return _join(case["workdir"], case["outputs"][index])


def step_input(case: Mapping[str, Any], index: int) -> dict[str, str]:
    """The one input source step `index` (0-based) must declare."""
    source = case["source"] if index == 0 else step_produces(case, index - 1)
    return {"source": source}


def expected_plan(case: Mapping[str, Any]) -> dict[str, Any]:
    """The plan the documented rules derive from the case input."""
    steps = [
        {
            "n": i + 1,
            "skill": case["skills"][i],
            "input": step_input(case, i),
            "produces": [step_produces(case, i)],
        }
        for i in range(len(case["skills"]))
    ]
    return {
        "steps": steps,
        "verify": list(REQUIRED_VERIFY),
        "resume": _join(case["workdir"], "state.json"),
    }


def _shape_fixes(plan: Mapping[str, Any]) -> list[str]:
    fixes: list[str] = []
    keys = list(plan.keys())
    extra = [k for k in keys if k not in PLAN_KEYS]
    missing = [k for k in PLAN_KEYS if k not in keys]
    if missing:
        fixes.append(
            "FIX: The plan is missing top-level key(s): " + ", ".join(missing) + "."
        )
    if extra:
        fixes.append(
            "FIX: Remove the extra top-level key(s): "
            + ", ".join(map(str, extra))
            + "."
        )
    if fixes:
        return fixes

    steps = plan["steps"]
    verify = plan["verify"]
    resume = plan["resume"]
    if not isinstance(steps, list) or not steps:
        return ["FIX: steps must be a non-empty list, one object per skill."]
    if (
        not isinstance(verify, list)
        or len(verify) != 2
        or any(not isinstance(v, str) for v in verify)
    ):
        fixes.append(
            "FIX: verify must be a list of exactly the two required check lines, in order."
        )
    if not isinstance(resume, str) or not resume.strip():
        fixes.append("FIX: resume must be the state file path.")
    for idx, step in enumerate(steps):
        label = f"steps[{idx}]"
        if not isinstance(step, dict):
            fixes.append(
                f"FIX: {label} must be a JSON object with n, skill, input, and produces."
            )
            continue
        step_extra = [k for k in step if k not in STEP_KEYS]
        step_missing = [k for k in STEP_KEYS if k not in step]
        if step_missing:
            fixes.append(
                f"FIX: {label} is missing key(s): " + ", ".join(step_missing) + "."
            )
        if step_extra:
            fixes.append(
                f"FIX: {label} has extra key(s): "
                + ", ".join(map(str, step_extra))
                + "."
            )
        inp = step.get("input")
        if isinstance(inp, dict):
            inp_extra = [k for k in inp if k != "source"]
            if inp_extra:
                fixes.append(
                    f"FIX: {label}.input must hold only source, not "
                    + ", ".join(map(str, inp_extra))
                    + "."
                )
        prods = step.get("produces")
        if isinstance(prods, list):
            if len(prods) != 1:
                fixes.append(
                    f"FIX: {label}.produces must list exactly one artifact path."
                )
            elif not isinstance(prods[0], str) or not prods[0].strip().startswith("/"):
                fixes.append(
                    f"FIX: {label}.produces must be one absolute artifact path."
                )
    return fixes


def _forbidden_fixes(node: Any, where: str) -> list[str]:
    fixes: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if str(key).strip().lower() in FORBIDDEN_KEYS:
                fixes.append(
                    f"FIX: Remove {where}[{key!r}]. A plan names skills and paths only; it never carries a "
                    "shell command, a URL, or a network call."
                )
            fixes.extend(_forbidden_fixes(value, where))
    elif isinstance(node, list):
        for item in node:
            fixes.extend(_forbidden_fixes(item, where))
    return fixes


def check_plan(plan: Mapping[str, Any], case: Mapping[str, Any]) -> list[str]:
    fixes = _shape_fixes(plan)
    fixes.extend(_forbidden_fixes(plan, "the plan"))
    if fixes:
        return fixes

    steps = plan["steps"]
    skills = case["skills"]
    produced: list[str] = []
    if len(steps) != len(skills):
        fixes.append(
            f"FIX: The request lists {len(skills)} skills, so the plan needs exactly {len(skills)} steps, "
            f"one per skill in order. Got {len(steps)}. Add the missing step or drop the extra one."
        )

    for idx, step in enumerate(steps):
        label = f"step {idx + 1}"
        if not _is_int(step.get("n")) or step["n"] != idx + 1:
            fixes.append(f"FIX: {label} must have n = {idx + 1} as a number.")
        skill = step.get("skill")
        if not isinstance(skill, str) or not skill.strip():
            fixes.append(f"FIX: {label} must name one skill id from the request.")
        elif skill not in skills:
            fixes.append(
                f"FIX: {label} names a skill this request does not list. Use only the certified skills "
                "the request lists, spelled exactly as the request spells them."
            )
        elif idx < len(skills) and skill != skills[idx]:
            fixes.append(
                f"FIX: {label} uses the wrong skill for its position. Keep the skills in the order the "
                "request lists them, one per step."
            )
        elif skill in skills[:idx]:
            fixes.append(
                f"FIX: {label} repeats a skill an earlier step already used. Each skill is one step."
            )

        prods = step.get("produces")
        path = prods[0] if isinstance(prods, list) and prods else None
        if isinstance(path, str):
            if path in produced:
                fixes.append(
                    f"FIX: {label} produces a path an earlier step already produces. Every step writes a new file."
                )
            elif idx < len(case["outputs"]) and path != step_produces(case, idx):
                fixes.append(
                    f"FIX: {label}.produces is not the file this request asks for. Build it as the workdir, "
                    "one slash, then the output file name at this step's position, copied exactly."
                )
            produced.append(path)
        else:
            produced.append("")

        inp = step.get("input")
        source = inp.get("source") if isinstance(inp, dict) else None
        if not isinstance(source, str) or not source.strip():
            fixes.append(
                f'FIX: {label}.input must be an object like {{"source": "<path>"}}.'
            )
            continue
        if idx == 0:
            if source.strip() != case["source"]:
                fixes.append(
                    "FIX: step 1.input.source must be the starting artifact named under inputs, copied exactly."
                )
        elif source.strip() != step_produces(case, idx - 1):
            fixes.append(
                f"FIX: {label}.input.source has no producer. It must be the path the step before it "
                "produced, copied exactly."
            )

    verify = plan.get("verify")
    if isinstance(verify, list) and verify != list(REQUIRED_VERIFY):
        fixes.append(
            "FIX: verify must hold exactly the two check lines the skill's rules name, in that order, "
            "with no rewording."
        )
    resume = plan.get("resume")
    want_resume = _join(case["workdir"], "state.json")
    if isinstance(resume, str) and resume.strip() != want_resume:
        fixes.append(
            "FIX: resume must be the run's state file: the workdir, one slash, then the state file name "
            "the skill's rules give."
        )
    return fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    try:
        case = load_case(input_text)
    except CaseError as exc:
        return [str(exc)]
    plan, fixes = _parse_object(output, "The plan")
    if fixes:
        return fixes
    assert plan is not None
    return check_plan(plan, case)


def _diff(got: Any, exp: Any, path: str) -> list[str]:
    """Exact structural difference, with the JSON path of the first disagreement."""
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            return [f"FAIL: {path} must be a JSON object."]
        out: list[str] = []
        for key in exp:
            if key not in got:
                out.append(f"FAIL: {path} is missing key {key!r}.")
            else:
                out.extend(_diff(got[key], exp[key], f"{path}.{key}"))
        for key in got:
            if key not in exp:
                out.append(f"FAIL: {path} has extra key {key!r}.")
        return out
    if isinstance(exp, list):
        if not isinstance(got, list):
            return [f"FAIL: {path} must be a JSON list."]
        out = []
        if len(got) != len(exp):
            out.append(f"FAIL: {path} has {len(got)} item(s), expected {len(exp)}.")
        for idx in range(min(len(got), len(exp))):
            out.extend(_diff(got[idx], exp[idx], f"{path}[{idx}]"))
        return out
    if isinstance(exp, bool) or exp is None:
        if got is not exp:
            return [f"FAIL: {path} is {got!r}, expected {exp!r}."]
        return []
    if isinstance(exp, int):
        if not _is_int(got) or got != exp:
            return [f"FAIL: {path} is {got!r}, expected the number {exp}."]
        return []
    if isinstance(exp, float):
        if (
            not isinstance(got, (int, float))
            or isinstance(got, bool)
            or abs(got - exp) > 1e-9
        ):
            return [f"FAIL: {path} is {got!r}, expected {exp!r}."]
        return []
    if got != exp:
        return [f"FAIL: {path} is {got!r}, expected {exp!r}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors
    plan, fixes = _parse_object(output, "The plan")
    if fixes or plan is None:
        return fixes or ["FAIL: The plan is not a JSON object."]
    try:
        request = load_case(str(case["input"]))
    except CaseError as exc:
        return [str(exc)]
    return _diff(plan, case["expected"], "plan")


# ---------------------------------------------------------------------------
# Run state: one record per completed step, a status that matches the records,
# and artifacts that are still on disk with the recorded digest.
# ---------------------------------------------------------------------------


def plan_sha256(plan: Mapping[str, Any]) -> str:
    return sha256_text(canonical_json(plan))


def step_input_sha256(step: Mapping[str, Any]) -> str:
    return sha256_text(canonical_json(step.get("input")))


def _stamp_ok(value: Any) -> bool:
    return isinstance(value, str) and bool(ISO_Z_RE.match(value))


def _artifact_fix(path: str, digest: str) -> str | None:
    file_path = Path(path)
    if not file_path.is_file():
        return f"FAIL: Produced artifact {path!r} is missing from disk."
    actual = hashlib.sha256(file_path.read_bytes()).hexdigest()
    if actual != digest:
        return f"FAIL: Produced artifact {path!r} changed after the step recorded it."
    return None


def validate_state(
    state: Any,
    plan: Mapping[str, Any],
    *,
    require_artifacts: bool = True,
) -> list[str]:
    """Validate one state.json against the plan it claims to run. Empty list means consistent."""
    if not isinstance(state, dict):
        return ["FAIL: state.json must be one JSON object."]
    fixes: list[str] = []
    missing = [k for k in STATE_KEYS if k not in state]
    extra = [k for k in state if k not in STATE_KEYS]
    if missing:
        fixes.append("FAIL: state.json is missing key(s): " + ", ".join(missing) + ".")
    if extra:
        fixes.append(
            "FAIL: state.json has unexpected key(s): "
            + ", ".join(map(str, extra))
            + "."
        )
    if fixes:
        return fixes
    if state["version"] != 1 or not _is_int(state["version"]):
        fixes.append("FAIL: state.json version must be the number 1.")
    if state["plan_sha256"] != plan_sha256(plan):
        fixes.append(
            "FAIL: state.json was written for a different plan (plan_sha256 mismatch)."
        )
    status = state["status"]
    if status not in STATE_STATUSES:
        fixes.append(
            f"FAIL: state.json status must be one of {', '.join(STATE_STATUSES)}."
        )
    if not _stamp_ok(state["started_at"]):
        fixes.append(
            "FAIL: state.json started_at must be a UTC stamp like 2026-12-13T18:00:00Z."
        )
    if not _stamp_ok(state["updated_at"]):
        fixes.append(
            "FAIL: state.json updated_at must be a UTC stamp like 2026-12-13T18:00:00Z."
        )
    elif _stamp_ok(state["started_at"]) and state["updated_at"] < state["started_at"]:
        fixes.append("FAIL: state.json updated_at is earlier than started_at.")

    plan_steps = plan.get("steps")
    records = state["steps"]
    if not isinstance(plan_steps, list) or not plan_steps:
        return fixes + ["FAIL: The plan being run has no steps."]
    if not isinstance(records, list):
        return fixes + [
            "FAIL: state.json steps must be a list of completed-step records."
        ]
    if len(records) > len(plan_steps):
        fixes.append(
            f"FAIL: state.json has {len(records)} step records but the plan has {len(plan_steps)} steps."
        )
    for idx, record in enumerate(records[: len(plan_steps)]):
        label = f"state step {idx + 1}"
        if not isinstance(record, dict):
            fixes.append(f"FAIL: {label} record must be a JSON object.")
            continue
        rec_missing = [k for k in RECORD_KEYS if k not in record]
        rec_extra = [k for k in record if k not in RECORD_KEYS]
        if rec_missing:
            fixes.append(
                f"FAIL: {label} record is missing key(s): "
                + ", ".join(rec_missing)
                + "."
            )
            continue
        if rec_extra:
            fixes.append(
                f"FAIL: {label} record has unexpected key(s): "
                + ", ".join(map(str, rec_extra))
                + "."
            )
        if not _is_int(record["n"]) or record["n"] != idx + 1:
            fixes.append(
                f"FAIL: {label} record has n={record['n']!r}. Records must cover steps 1..k with no gap, "
                "so a skipped step is visible."
            )
        if record["skill"] != plan_steps[idx].get("skill"):
            fixes.append(
                f"FAIL: {label} record names skill {record['skill']!r}, expected {plan_steps[idx].get('skill')!r}."
            )
        if record["produces"] != plan_steps[idx].get("produces"):
            fixes.append(
                f"FAIL: {label} record artifacts {record['produces']!r} do not match the plan."
            )
        if record["input_sha256"] != step_input_sha256(plan_steps[idx]):
            fixes.append(
                f"FAIL: {label} record input_sha256 does not match the planned step input."
            )
        if record["status"] != "done":
            fixes.append(
                f"FAIL: {label} record status must be 'done'; only completed steps are recorded."
            )
        if not isinstance(record["artifact_sha256"], str) or not SHA_RE.match(
            record["artifact_sha256"]
        ):
            fixes.append(
                f"FAIL: {label} record artifact_sha256 must be a sha256 hex digest."
            )
        if not _stamp_ok(record["at"]):
            fixes.append(f"FAIL: {label} record at must be a UTC stamp.")
        if require_artifacts and isinstance(record["artifact_sha256"], str):
            for path in (
                record["produces"] if isinstance(record["produces"], list) else []
            ):
                problem = _artifact_fix(str(path), record["artifact_sha256"])
                if problem:
                    fixes.append(problem)

    failed = state["failed_step"]
    done_count = len(records)
    if failed is None:
        if status == "done" and done_count != len(plan_steps):
            fixes.append(
                f"FAIL: state.json says done but only {done_count} of {len(plan_steps)} steps have a record."
            )
        if status == "running" and done_count == len(plan_steps):
            fixes.append(
                "FAIL: every step has a record, so state.json status must be done, not running."
            )
        if status == "failed":
            fixes.append(
                "FAIL: state.json status is failed but no failed_step is named."
            )
    else:
        if not isinstance(failed, dict):
            fixes.append(
                "FAIL: state.json failed_step must be an object with n, skill, and error."
            )
        else:
            for key in ("n", "skill", "error"):
                if key not in failed:
                    fixes.append(f"FAIL: failed_step is missing {key!r}.")
            n = failed.get("n")
            if not _is_int(n) or n != done_count + 1:
                fixes.append(
                    f"FAIL: failed_step n is {n!r}; the run stops at the first unfinished step, "
                    f"step {done_count + 1}."
                )
            elif n <= len(plan_steps) and failed.get("skill") != plan_steps[n - 1].get(
                "skill"
            ):
                fixes.append(
                    "FAIL: failed_step skill does not match the plan at that step."
                )
            if (
                not isinstance(failed.get("error"), str)
                or not str(failed["error"]).strip()
            ):
                fixes.append("FAIL: failed_step error must explain the failure.")
        if status != "failed":
            fixes.append(
                f"FAIL: a run with a failed step must have status 'failed', not {status!r}."
            )
    return fixes


def validate_run(record: Any, plan: Mapping[str, Any]) -> list[str]:
    """Validate the final `{"run","steps","status"}` record the host runner prints."""
    if not isinstance(record, dict):
        return ["FAIL: The run record must be one JSON object."]
    fixes: list[str] = []
    if list(record.keys()) != ["run", "steps", "status"]:
        fixes.append(
            "FAIL: The run record must hold exactly run, steps, and status, in that order."
        )
    plan_steps = plan.get("steps") if isinstance(plan, Mapping) else None
    if not isinstance(plan_steps, list) or not plan_steps:
        return fixes + ["FAIL: The plan being run has no steps."]
    if record.get("run") != plan.get("resume"):
        fixes.append("FAIL: The run record run path must be the plan's resume path.")
    if not _is_int(record.get("steps")) or record.get("steps") != len(plan_steps):
        fixes.append(
            f"FAIL: The run record steps must be the number {len(plan_steps)}."
        )
    if record.get("status") not in ("done", "failed"):
        fixes.append("FAIL: The run record status must be done or failed.")
    return fixes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade", "state"])
    ap.add_argument("--case")
    ap.add_argument("--output")
    ap.add_argument("--plan")
    ap.add_argument("--state")
    args = ap.parse_args()

    if args.phase == "state":
        plan, plan_fixes = _parse_object(
            Path(args.plan).read_text(encoding="utf-8"), "The plan"
        )
        state, state_fixes = _parse_object(
            Path(args.state).read_text(encoding="utf-8"), "The state file"
        )
        issues = plan_fixes + state_fixes
        if not issues and plan is not None and state is not None:
            issues = validate_state(state, plan)
    else:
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
