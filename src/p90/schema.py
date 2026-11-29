"""Schema validation and Project 90 quality/toaster gates."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from p90.script_runner import repo_root, resolve_internal_file, resolve_internal_script, resolve_skill_dir

MAX_TOASTER_PARAMS_B = 3.0
MAX_SKILL_LINES = 250
MIN_DEV_CASES = 5
MIN_HELDOUT_CASES = 10


@dataclass(frozen=True)
class SkillSpec:
    skill_dir: Path
    manifest: dict[str, Any]
    skill_md_path: Path
    checker_path: Path
    dev_path: Path
    heldout_path: Path
    renderer_path: Path | None = None


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{idx}: invalid JSON: {exc}") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"{path}:{idx}: expected JSON object")
        if "id" not in obj or "input" not in obj or "expected" not in obj:
            raise ValueError(f"{path}:{idx}: case must include 'id', 'input', and 'expected'")
        rows.append(obj)
    return rows


def load_skill(skill_id: str, root: Path | None = None) -> SkillSpec:
    base = (root or repo_root()).resolve()
    skill_dir = resolve_skill_dir(base, skill_id)
    manifest_path = skill_dir / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise FileNotFoundError(f"Missing manifest.json in {skill_dir}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError(f"{skill_id}: manifest.json must be a JSON object")

    raw_skill_file = manifest.get("skill_file", "SKILL.md")
    skill_md_path = resolve_internal_file(skill_dir, raw_skill_file, "skill_file", allow_evals=False, require_exists=False)

    raw_checker = manifest.get("checker", "scripts/check.py")
    checker_path = resolve_internal_script(skill_dir, raw_checker, "checker", require_exists=False)

    raw_renderer = manifest.get("renderer")
    renderer_path = (
        resolve_internal_script(skill_dir, raw_renderer, "renderer", require_exists=False)
        if raw_renderer is not None
        else None
    )

    dev_path = resolve_internal_file(skill_dir, "evals/dev.jsonl", "dev_path", allow_evals=True, require_exists=False)
    heldout_path = resolve_internal_file(skill_dir, "evals/heldout.jsonl", "heldout_path", allow_evals=True, require_exists=False)

    return SkillSpec(
        skill_dir=skill_dir,
        manifest=manifest,
        skill_md_path=skill_md_path,
        checker_path=checker_path,
        dev_path=dev_path,
        heldout_path=heldout_path,
        renderer_path=renderer_path,
    )


def discover_skills(root: Path | None = None) -> list[str]:
    base = root or repo_root()
    skills_dir = base / "skills"
    return sorted(
        p.name
        for p in skills_dir.iterdir()
        if p.is_dir() and not p.name.startswith("_") and (p / "manifest.json").is_file()
    )


def validate_skill(skill_id: str, root: Path | None = None) -> list[str]:
    """Return a list of validation errors (empty list means valid)."""
    errors: list[str] = []
    try:
        spec = load_skill(skill_id, root)
    except Exception as exc:
        return [f"{skill_id}: {exc}"]

    m = spec.manifest
    required = ("id", "title", "domain", "version", "max_params_b", "max_attempts", "bare_prompt")
    for field in required:
        if field not in m or m[field] in (None, ""):
            errors.append(f"{skill_id}: manifest missing required field '{field}'")

    if m.get("id") != skill_id:
        errors.append(f"{skill_id}: manifest id '{m.get('id')}' does not match folder name")

    max_params = m.get("max_params_b")
    if not isinstance(max_params, (int, float)) or max_params <= 0 or max_params > MAX_TOASTER_PARAMS_B:
        errors.append(
            f"{skill_id}: max_params_b={max_params!r} violates toaster budget (must be <= {MAX_TOASTER_PARAMS_B})"
        )

    max_attempts = m.get("max_attempts")
    if not isinstance(max_attempts, int) or max_attempts < 1 or max_attempts > 6:
        errors.append(f"{skill_id}: max_attempts={max_attempts!r} must be an integer between 1 and 6")

    for schema_key in ("output_schema", "bare_output_schema"):
        if schema_key in m and m[schema_key] is not None:
            oschema = m[schema_key]
            if not isinstance(oschema, dict) or oschema.get("type") != "object":
                errors.append(f"{skill_id}: {schema_key} must be a JSON Schema dict with type='object'")

    if not spec.skill_md_path.is_file():
        errors.append(f"{skill_id}: missing {spec.skill_md_path.name}")
    else:
        lines = spec.skill_md_path.read_text(encoding="utf-8").splitlines()
        if len(lines) == 0:
            errors.append(f"{skill_id}: SKILL.md is empty")
        elif len(lines) > MAX_SKILL_LINES:
            errors.append(
                f"{skill_id}: SKILL.md is {len(lines)} lines (hard cap {MAX_SKILL_LINES} for <=3B context budget)"
            )

    if not spec.checker_path.is_file():
        errors.append(f"{skill_id}: missing checker script {spec.checker_path}")
    if spec.renderer_path is not None and not spec.renderer_path.is_file():
        errors.append(f"{skill_id}: missing renderer script {spec.renderer_path}")

    dev_cases: list[dict[str, Any]] = []
    heldout_cases: list[dict[str, Any]] = []
    if not spec.dev_path.is_file():
        errors.append(f"{skill_id}: missing evals/dev.jsonl")
    else:
        try:
            dev_cases = load_jsonl(spec.dev_path)
            if len(dev_cases) < MIN_DEV_CASES:
                errors.append(f"{skill_id}: dev.jsonl has {len(dev_cases)} cases (min {MIN_DEV_CASES})")
        except ValueError as exc:
            errors.append(str(exc))

    if not spec.heldout_path.is_file():
        errors.append(f"{skill_id}: missing evals/heldout.jsonl")
    else:
        try:
            heldout_cases = load_jsonl(spec.heldout_path)
            if len(heldout_cases) < MIN_HELDOUT_CASES:
                errors.append(
                    f"{skill_id}: heldout.jsonl has {len(heldout_cases)} cases (min {MIN_HELDOUT_CASES})"
                )
        except ValueError as exc:
            errors.append(str(exc))

    errors.extend(check_split_disjointness(skill_id, dev_cases, heldout_cases))
    return errors


def resolve_bare_output_schema(manifest: dict[str, Any]) -> dict[str, Any] | None:
    """Return the graded-output schema for bare_schema mode without leaking renderer-input schemas."""
    if manifest.get("bare_output_schema") is not None:
        return manifest["bare_output_schema"]
    if manifest.get("renderer"):
        return None
    return manifest.get("output_schema")


def check_split_disjointness(
    skill_id: str,
    dev_cases: list[dict[str, Any]],
    heldout_cases: list[dict[str, Any]],
) -> list[str]:
    """Return errors if dev and heldout splits share IDs, duplicate IDs, or normalized input payloads."""
    errors: list[str] = []
    dev_ids = [c["id"] for c in dev_cases]
    heldout_ids = [c["id"] for c in heldout_cases]
    if len(dev_ids) != len(set(dev_ids)):
        errors.append(f"{skill_id}: duplicate case ids in dev.jsonl")
    if len(heldout_ids) != len(set(heldout_ids)):
        errors.append(f"{skill_id}: duplicate case ids in heldout.jsonl")
    overlap_ids = set(dev_ids) & set(heldout_ids)
    if overlap_ids:
        errors.append(f"{skill_id}: dev and heldout share ids: {sorted(overlap_ids)}")

    def _hash_input(val: Any) -> str:
        raw = json.dumps(val, sort_keys=True) if not isinstance(val, str) else val.strip()
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    overlap_inputs = {_hash_input(c["input"]) for c in dev_cases} & {_hash_input(c["input"]) for c in heldout_cases}
    if overlap_inputs:
        errors.append(f"{skill_id}: dev and heldout share identical input payloads")
    return errors


def validate_repo(root: Path | None = None) -> list[str]:
    base = root or repo_root()
    errors: list[str] = []
    reg_path = base / "registry" / "tasks.json"
    if not reg_path.is_file():
        return ["Missing registry/tasks.json"]
    registry = json.loads(reg_path.read_text(encoding="utf-8"))
    tasks = list(registry.get("tasks", []))
    domains_dir = base / "registry" / "domains"
    if domains_dir.is_dir():
        for shard in sorted(domains_dir.glob("*.json")):
            tasks.extend(json.loads(shard.read_text(encoding="utf-8")).get("tasks", []))
    reg_ids = [t["id"] for t in tasks]
    if len(reg_ids) != len(set(reg_ids)):
        errors.append("registry/tasks.json contains duplicate task ids")
    reg_id_set = set(reg_ids)

    for skill_id in discover_skills(base):
        if skill_id not in reg_id_set:
            errors.append(f"skills/{skill_id} is not registered in registry/tasks.json")
        errors.extend(validate_skill(skill_id, base))
        try:
            spec = load_skill(skill_id, base)
            for tid in spec.manifest.get("fulfills", []):
                if tid not in reg_id_set:
                    errors.append(f"skills/{skill_id}: fulfills unknown task id '{tid}' not in registry/tasks.json")
        except Exception:
            pass

    return errors
