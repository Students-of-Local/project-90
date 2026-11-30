"""Schema validation and Project 90 quality/toaster gates."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAX_TOASTER_PARAMS_B = 3.0
MAX_SKILL_LINES = 250
MIN_DEV_CASES = 5
MIN_HELDOUT_CASES = 10
SUPPORTED_SCRIPT_SUFFIXES = {".py", ".rs", ".go", ".zig"}


@dataclass(frozen=True)
class SkillSpec:
    skill_dir: Path
    manifest: dict[str, Any]
    skill_md_path: Path
    checker_path: Path
    dev_path: Path
    heldout_path: Path
    renderer_path: Path | None = None


def repo_root(start: Path | None = None) -> Path:
    cur = (start or Path(__file__)).resolve()
    for parent in (cur, *cur.parents):
        if (parent / "registry" / "tasks.json").exists() and (parent / "skills").is_dir():
            return parent
    raise FileNotFoundError("Could not locate Project 90 repository root (missing registry/tasks.json).")


def resolve_skill_dir(root: Path, skill_id: str) -> Path:
    """Resolve `skills/<skill_id>` safely, rejecting traversal and symlinks."""
    if not isinstance(skill_id, str) or not skill_id or "/" in skill_id or "\\" in skill_id or skill_id in {".", ".."}:
        raise ValueError(f"Invalid skill id (path escape rejected): {skill_id!r}")
    base = root.resolve()
    skills_root = (base / "skills").resolve()
    candidate = base / "skills" / skill_id
    if candidate.is_symlink():
        raise ValueError(f"Skill directory must not be a symlink: {candidate}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(skills_root) or resolved == skills_root:
        raise ValueError(f"Invalid skill id (path escape rejected): {skill_id!r}")
    if not candidate.is_dir():
        raise FileNotFoundError(f"Skill directory not found: {candidate}")
    return resolved


def resolve_internal_file(
    skill_dir: Path,
    rel_path: Any,
    label: str,
    *,
    allow_evals: bool = False,
    allowed_suffixes: set[str] | None = None,
    require_exists: bool = True,
) -> Path:
    """Resolve a manifest-declared relative file inside `skill_dir` without `..`, symlinks, or `evals/` exposure."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError(f"{skill_dir.name}: {label} path must be a non-empty string")
    if skill_dir.is_symlink():
        raise ValueError(f"{skill_dir.name}: skill directory must not be a symlink")
    p = Path(rel_path)
    if p.is_absolute() or p.drive or ".." in p.parts or "\\" in rel_path or not p.parts:
        raise ValueError(f"{skill_dir.name}: {label} path escapes skill directory ({rel_path})")
    if not allow_evals and p.parts[0].lower() == "evals":
        raise ValueError(f"{skill_dir.name}: {label} path must not point into evals/ ({rel_path})")

    base = skill_dir.resolve()
    cur = skill_dir
    for part in p.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"{skill_dir.name}: {label} path must not traverse symlinks ({rel_path})")
    resolved = cur.resolve()
    if not resolved.is_relative_to(base):
        raise ValueError(f"{skill_dir.name}: {label} path escapes skill directory ({rel_path})")
    rel_resolved = resolved.relative_to(base)
    if not allow_evals and rel_resolved.parts and rel_resolved.parts[0].lower() == "evals":
        raise ValueError(f"{skill_dir.name}: {label} path must not point into evals/ ({rel_path})")
    if allowed_suffixes is not None and resolved.suffix.lower() not in allowed_suffixes:
        raise ValueError(f"Unsupported skill script extension: {resolved.suffix}")
    if require_exists and not resolved.is_file():
        raise FileNotFoundError(f"{skill_dir.name}: declared {label} file missing ({rel_path})")
    return resolved


def resolve_internal_script(skill_dir: Path, rel_path: Any, label: str, *, require_exists: bool = True) -> Path:
    """Resolve a manifest-declared internal script path safely."""
    return resolve_internal_file(
        skill_dir,
        rel_path,
        label,
        allow_evals=False,
        allowed_suffixes=SUPPORTED_SCRIPT_SUFFIXES,
        require_exists=require_exists,
    )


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
        if "reference_output" in obj:
            ref_out = obj["reference_output"]
            if not isinstance(ref_out, str) or not ref_out.strip():
                raise ValueError(f"{path}:{idx}: 'reference_output' must be a non-empty string when present")
        if "counterexample_output" in obj:
            cx_out = obj["counterexample_output"]
            if not isinstance(cx_out, str) or not cx_out.strip():
                raise ValueError(f"{path}:{idx}: 'counterexample_output' must be a non-empty string when present")
        rows.append(obj)
    return rows


def load_skill(skill_id: str, root: Path | None = None, *, require_files: bool = True) -> SkillSpec:
    base = (root or repo_root()).resolve()
    skill_dir = resolve_skill_dir(base, skill_id)
    manifest_path = skill_dir / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise FileNotFoundError(f"Missing manifest.json in {skill_dir}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError(f"{skill_id}: manifest.json must be a JSON object")

    raw_skill_file = manifest.get("skill_file", "SKILL.md")
    skill_md_path = resolve_internal_file(skill_dir, raw_skill_file, "skill_file", allow_evals=False, require_exists=require_files)

    raw_checker = manifest.get("checker", "scripts/check.py")
    checker_path = resolve_internal_script(skill_dir, raw_checker, "checker", require_exists=require_files)

    raw_renderer = manifest.get("renderer")
    renderer_path = (
        resolve_internal_script(skill_dir, raw_renderer, "renderer", require_exists=require_files)
        if raw_renderer is not None
        else None
    )

    dev_path = resolve_internal_file(skill_dir, "evals/dev.jsonl", "dev_path", allow_evals=True, require_exists=require_files)
    heldout_path = resolve_internal_file(skill_dir, "evals/heldout.jsonl", "heldout_path", allow_evals=True, require_exists=require_files)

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
        spec = load_skill(skill_id, root, require_files=False)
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

    valid_probe_in: str | dict | list | None = None
    if "honesty_probe_input" in m:
        probe_in = m["honesty_probe_input"]
        is_empty_str = isinstance(probe_in, str) and not probe_in.strip()
        is_empty_coll = isinstance(probe_in, (dict, list)) and len(probe_in) == 0
        if not isinstance(probe_in, (str, dict, list)) or is_empty_str or is_empty_coll:
            errors.append(f"{skill_id}: honesty_probe_input must be a non-empty string, dict, or list")
        else:
            valid_probe_in = probe_in

    if "grading_mode" in m and m["grading_mode"] is not None:
        if not isinstance(m["grading_mode"], str) or m["grading_mode"] not in {"exact", "rubric"}:
            errors.append(f"{skill_id}: grading_mode must be 'exact' or 'rubric'")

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
    if valid_probe_in is not None:
        probe_hash = _hash_input_payload(valid_probe_in)
        split_hashes = {_hash_input_payload(v) for c in (*dev_cases, *heldout_cases) for v in (c["input"], c["expected"])}
        if probe_hash in split_hashes:
            errors.append(f"{skill_id}: honesty_probe_input must not match any dev or heldout eval input or expected payload")
    return errors


def _hash_input_payload(val: Any) -> str:
    raw = f"str:{val.strip()}" if isinstance(val, str) else f"json:{json.dumps(val, sort_keys=True)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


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

    overlap_inputs = {_hash_input_payload(c["input"]) for c in dev_cases} & {_hash_input_payload(c["input"]) for c in heldout_cases}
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
            spec = load_skill(skill_id, base, require_files=False)
            for tid in spec.manifest.get("fulfills", []):
                if tid not in reg_id_set:
                    errors.append(f"skills/{skill_id}: fulfills unknown task id '{tid}' not in registry/tasks.json")
        except Exception:
            pass

    return errors
