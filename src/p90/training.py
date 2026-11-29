"""Export dev-only SFT + RLVR training datasets without touching blind held-out splits."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from p90.catalog import evaluate_certification
from p90.runner import run_checker, run_renderer
from p90.schema import check_split_disjointness, discover_skills, load_jsonl, load_skill, repo_root, resolve_bare_output_schema


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _format_input(raw_input: Any) -> str:
    if isinstance(raw_input, str):
        return raw_input
    return json.dumps(raw_input, ensure_ascii=False, indent=2)


def _derive_verified_target(spec: Any, case: dict[str, Any]) -> str | None:
    expected = case.get("expected")
    candidate = expected if isinstance(expected, str) else json.dumps(expected, ensure_ascii=False)
    grade = run_checker(spec.checker_path, "grade", case, candidate)
    if grade.passed:
        return candidate

    renderer_rel = spec.manifest.get("renderer")
    if renderer_rel:
        renderer_path = spec.skill_dir / renderer_rel
        if renderer_path.is_file():
            runtime_payload = {"id": case["id"], "input": case["input"]}
            rendered = run_renderer(renderer_path, candidate, runtime_payload)
            if rendered.passed:
                rgrade = run_checker(spec.checker_path, "grade", case, rendered.output)
                if rgrade.passed:
                    return rendered.output
    return None


def export_training_jsonl(
    skill_ids: list[str] | None,
    out_path: Path,
    *,
    certified_only: bool = False,
    root: Path | None = None,
) -> dict[str, Any]:
    """Export dev.jsonl cases (strictly excluding heldout.jsonl) for SFT and RLVR training."""
    base = root or repo_root()
    selected = list(skill_ids) if skill_ids else discover_skills(base)
    if certified_only:
        selected = [sid for sid in selected if evaluate_certification(sid, base, official=True).certified]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    sft_ready_count = 0
    rlvr_only_count = 0

    for sid in selected:
        spec = load_skill(sid, base)
        if not spec.heldout_path.is_file():
            raise FileNotFoundError(f"{sid}: missing {spec.heldout_path} required to verify split disjointness")
        dev_cases = load_jsonl(spec.dev_path)
        heldout_cases = load_jsonl(spec.heldout_path)
        overlap_errors = check_split_disjointness(sid, dev_cases, heldout_cases)
        if overlap_errors:
            raise ValueError("; ".join(overlap_errors))
        dev_sha256 = _sha256_file(spec.dev_path)
        bare_prompt = str(spec.manifest["bare_prompt"])
        renderer_rel = spec.manifest.get("renderer")
        checker_repo_rel = str(spec.checker_path.relative_to(base))
        renderer_repo_rel = str((spec.skill_dir / renderer_rel).relative_to(base)) if renderer_rel else None
        bare_schema = resolve_bare_output_schema(spec.manifest)

        for case in dev_cases:
            bare_user_msg = f"{bare_prompt}\n\n{_format_input(case['input'])}"
            verified_target = _derive_verified_target(spec, case)
            rec: dict[str, Any] = {
                "schema_version": "1.0",
                "record_type": "sft+rlvr" if verified_target is not None else "rlvr",
                "skill_id": sid,
                "domain": spec.manifest.get("domain", "unknown"),
                "split": "dev",
                "heldout_excluded": True,
                "case_id": case["id"],
                "bare_prompt": bare_prompt,
                "input": case["input"],
                "expected": case["expected"],
                "checker": checker_repo_rel,
                "renderer": renderer_repo_rel,
                "bare_output_schema": bare_schema,
                "output_schema": spec.manifest.get("output_schema"),
                "provenance": {
                    "dev_split_sha256": dev_sha256,
                    "checker_sha256": _sha256_file(spec.checker_path),
                },
            }
            if verified_target is not None:
                rec["messages"] = [
                    {"role": "system", "content": "You are a helpful assistant. Follow the user's request carefully."},
                    {"role": "user", "content": bare_user_msg},
                    {"role": "assistant", "content": verified_target},
                ]
                sft_ready_count += 1
            else:
                rlvr_only_count += 1
            records.append(rec)

    lines = [json.dumps(r, ensure_ascii=False) for r in records]
    out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return {
        "skills_count": len(selected),
        "skills": selected,
        "records_total": len(records),
        "sft_ready_count": sft_ready_count,
        "rlvr_only_count": rlvr_only_count,
        "split": "dev",
        "heldout_excluded": True,
        "out_path": str(out_path),
    }
