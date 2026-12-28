"""Searchable P90 catalog, security-first P90 Certification gate, and static site data builder."""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from p90.decision import DECISION_MODELS
from p90.schema import (
    MAX_SKILL_LINES,
    MAX_TOASTER_DISK_GB,
    MAX_TOASTER_PARAMS_B,
    MIN_DEV_CASES,
    MIN_HELDOUT_CASES,
    discover_skills,
    load_jsonl,
    load_skill,
    repo_root,
    validate_skill,
)
from p90.security import scan_path

DEFAULT_REMOTE_CATALOG_URL = (
    "https://raw.githubusercontent.com/Students-of-Local/project-90/main/site/catalog.json"
)
MIN_CERT_SEEDS = 3
MIN_CERT_TRIALS = MIN_HELDOUT_CASES * MIN_CERT_SEEDS
REPO_URL = "https://github.com/Students-of-Local/project-90"
SITE_URL = "https://dbaney.com/p90/"

CERTIFICATION_DISCLAIMER = (
    "P90 Certified means this skill passed the Project 90 zero-failure release bar "
    "(0 failures on blind held-out gates across >=3 seeds on a <=3B local model paired with audited deterministic code). "
    "Skills merged into the Students-of-Local/project-90 monorepo ALSO pass Stage 1 deep static/AST "
    "security scanning, ClamAV virus scanning, and maintainer review before Stage 2 P vs NP verification. "
    "External third-party skills bearing a P90 Certified badge outside this monorepo are NOT safety-vetted by us."
)

TIER_UNSTRUCTURED = "unstructured_extraction"
TIER_ROUTED = "routed_tool_suite"


def classify_skill_tier(spec: Any, heldout_rows: list[dict[str, Any]]) -> str:
    """Classify a skill as messy/unstructured extraction vs deterministic routed tool suite."""
    schema = spec.manifest.get("output_schema")
    props = schema.get("properties") if isinstance(schema, dict) else None
    if isinstance(props, dict) and {"handler", "input"}.issubset(props.keys()):
        return TIER_ROUTED
    if heldout_rows:
        json_obj_inputs = 0
        for row in heldout_rows:
            raw = str(row.get("input", "")).strip()
            if raw.startswith("{") and raw.endswith("}"):
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, dict):
                        json_obj_inputs += 1
                except Exception:
                    pass
        if json_obj_inputs == len(heldout_rows):
            return TIER_ROUTED
    return TIER_UNSTRUCTURED


def bare_has_schema_parity(tier: str, *, has_bare_schema: bool, has_renderer: bool = False) -> bool:
    """Return True when bare vs distilled comparison has fair schema/contract access."""
    return has_bare_schema or (tier == TIER_UNSTRUCTURED and not has_renderer)


def compute_fair_delta(
    tier: str,
    *,
    has_renderer: bool,
    bare_pass_rate: float | None,
    bare_schema_pass_rate: float | None,
    distilled_pass_rate: float | None,
) -> tuple[bool, float | None, str]:
    """Single source of truth for fair-baseline parity and delta across catalog & scoreboard.

    Returns ``(bare_has_schema_parity, delta_pp, delta_label)``.
    - Whenever ``bare_schema_pass_rate`` exists (either tier), compare distilled vs bare+schema.
    - When ``bare_schema`` is absent and either ``tier == TIER_ROUTED`` or ``has_renderer`` is True,
      bare lacked access to the output schema/renderer so omit raw ``Bare -> Distilled`` delta.
    - Otherwise (direct non-renderer extraction skill), compare distilled vs bare directly.
    """
    has_bs = bare_schema_pass_rate is not None
    parity = bare_has_schema_parity(tier, has_bare_schema=has_bs, has_renderer=has_renderer)
    if distilled_pass_rate is None:
        return parity, None, "-"
    if bare_schema_pass_rate is not None:
        delta = round(distilled_pass_rate - bare_schema_pass_rate, 2)
        return True, delta, f"{delta:+.1f} pp (vs bare+schema)"
    if not parity:
        return False, None, "n/a (bare lacked tool/schema)"
    if bare_pass_rate is not None:
        delta = round(distilled_pass_rate - bare_pass_rate, 2)
        return True, delta, f"{delta:+.1f} pp"
    return True, None, "-"


@dataclass(frozen=True)
class CertificationReport:
    skill_id: str
    certified: bool
    security_passed: bool
    security_findings_count: int
    official: bool
    fulfills: list[str]
    safety_note: str
    model: str | None
    parameter_count_b: float | None
    disk_size_gb: float | None
    bare_passed: int | None
    bare_total: int | None
    bare_pass_rate: float | None
    distilled_passed: int | None
    distilled_total: int | None
    distilled_failures: int | None
    distilled_pass_rate: float | None
    delta_pp: float | None
    avg_attempts: float | None
    avg_latency_ms: float | None
    median_tok_per_sec: float | None
    reasons: list[str]
    badge_markdown: str
    bare_schema_passed: int | None = None
    bare_schema_total: int | None = None
    bare_schema_pass_rate: float | None = None
    sampling: dict[str, Any] | None = None
    provenance: dict[str, Any] | None = None
    decision_model: dict[str, Any] | None = None


def _load_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_all_registry_tasks(root: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Load registry/tasks.json plus any optional domain shard files in registry/domains/*.json."""
    reg = json.loads((root / "registry" / "tasks.json").read_text(encoding="utf-8"))
    tasks = list(reg.get("tasks", []))
    domains_dir = root / "registry" / "domains"
    if domains_dir.is_dir():
        for shard in sorted(domains_dir.glob("*.json")):
            shard_data = json.loads(shard.read_text(encoding="utf-8"))
            tasks.extend(shard_data.get("tasks", []))
    return reg, tasks


def decision_model_reasons(skill_id: str, recorded: Any, student_disk_gb: Any) -> list[str]:
    """Why a distilled run's decision model fails the toaster: not allowlisted, over the cap, or too big beside the student.

    The cap counts parameters active at once: the decision model answers before the student, never with it, so each
    model alone must fit. Both stay loaded, so their disk sizes add up against MAX_TOASTER_DISK_GB.
    """
    if not isinstance(recorded, dict):
        return [f"{skill_id}: decision_model evidence is not an object"]
    reasons: list[str] = []
    dm_id, params, disk = recorded.get("id"), recorded.get("parameter_count_b"), recorded.get("disk_size_gb")
    allowed = DECISION_MODELS.get(dm_id) if isinstance(dm_id, str) else None
    if allowed is None:
        reasons.append(f"{skill_id}: decision_model {dm_id!r} is not in DECISION_MODELS")
    elif (params, disk) != (allowed["parameter_count_b"], allowed["disk_size_gb"]):
        reasons.append(f"{skill_id}: decision_model {dm_id} recorded params differ from DECISION_MODELS")
    if not isinstance(params, (int, float)) or params > MAX_TOASTER_PARAMS_B:
        reasons.append(
            f"{skill_id}: decision_model parameter_count_b={params!r} violates <= {MAX_TOASTER_PARAMS_B}B toaster cap"
        )
    sizes = (student_disk_gb, disk)
    if not all(isinstance(x, (int, float)) for x in sizes) or sum(sizes) > MAX_TOASTER_DISK_GB:
        reasons.append(
            f"{skill_id}: student disk {student_disk_gb!r} GB + decision_model disk {disk!r} GB "
            f"exceeds the {MAX_TOASTER_DISK_GB} GB toaster budget"
        )
    return reasons


EVIDENCE_SAMPLING_KEYS = ("temperature", "max_tokens", "think")
EVIDENCE_PROVENANCE_KEYS = (
    "manifest_sha256",
    "skill_md_sha256",
    "renderer_sha256",
    "checker_sha256",
    "split_sha256",
    "skill_bundle_sha256",
)


def _sha256_or_none(path: Path | None) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path is not None and path.is_file() else None


def _current_builtin_preprocessor_sha256() -> str | None:
    return _sha256_or_none(Path(__file__).resolve().parent / "preprocess.py")


def skill_assets_sha256(skill_dir: Path) -> str | None:
    """Return deterministic SHA-256 of evals/assets/* when present, else None."""
    from p90.runner import _sha256_json

    assets_dir = skill_dir / "evals" / "assets"
    if not assets_dir.is_dir() or assets_dir.is_symlink():
        return None
    entries: list[list[str]] = []
    for p in sorted(assets_dir.rglob("*")):
        if p.is_file() and not p.is_symlink():
            rel = p.relative_to(skill_dir).as_posix()
            entries.append([rel, hashlib.sha256(p.read_bytes()).hexdigest()])
    return _sha256_json(entries) if entries else None


_UNSET: Any = object()


def skill_evidence_hashes(spec: Any, *, builtin_preprocessor_sha256: Any = _UNSET) -> dict[str, Any]:
    """The SHA-256 values `evaluate_skill` records, recomputed from the current skill files."""
    from p90.runner import _sha256_json

    hashes = {
        "manifest_sha256": _sha256_or_none(spec.skill_dir / "manifest.json"),
        "skill_md_sha256": _sha256_or_none(spec.skill_md_path),
        "renderer_sha256": _sha256_or_none(spec.renderer_path),
        "checker_sha256": _sha256_or_none(spec.checker_path),
        "split_sha256": _sha256_or_none(spec.heldout_path),
    }
    preprocessors = list(getattr(spec, "preprocessors", ()) or ())
    if preprocessors:
        hashes["preprocessors"] = preprocessors
        hashes["builtin_preprocessor_sha256"] = (
            _current_builtin_preprocessor_sha256()
            if builtin_preprocessor_sha256 is _UNSET
            else builtin_preprocessor_sha256
        )
    bundle = sorted(
        h
        for h in (
            hashes["manifest_sha256"],
            hashes["skill_md_sha256"],
            hashes["renderer_sha256"],
            hashes["checker_sha256"],
        )
        if h
    )
    hashes["skill_bundle_sha256"] = _sha256_json(bundle)
    assets_hash = skill_assets_sha256(spec.skill_dir)
    if assets_hash is not None:
        hashes["assets_sha256"] = assets_hash
    return hashes


def provenance_reasons(
    skill_id: str,
    evidence: dict[str, Any],
    spec: Any,
    *,
    builtin_preprocessor_sha256: Any = _UNSET,
) -> list[str]:
    """Why the evidence cannot be tied to the skill files it certifies (empty when every hash matches)."""
    recorded = evidence.get("provenance")
    if not isinstance(recorded, dict):
        return [f"{skill_id}: evidence has no provenance block, so it cannot be tied to the skill it certifies"]
    expected = skill_evidence_hashes(spec, builtin_preprocessor_sha256=builtin_preprocessor_sha256)
    keys = list(EVIDENCE_PROVENANCE_KEYS)
    reasons: list[str] = []
    mode_used = evidence.get("mode")
    if isinstance(mode_used, str) and mode_used in {"bare", "bare_schema"}:
        if (
            recorded.get("preprocessors") is not None
            or recorded.get("builtin_preprocessor_sha256") is not None
        ):
            reasons.append(f"{skill_id}: {mode_used} baseline evidence must not claim preprocessing provenance")
    else:
        if mode_used is not None and not (isinstance(mode_used, str) and mode_used in {"distilled", "hybrid"}):
            reasons.append(f"{skill_id}: unrecognized evidence mode {mode_used!r}")
        if "preprocessors" in expected or recorded.get("preprocessors") is not None:
            keys.append("preprocessors")
        if "builtin_preprocessor_sha256" in expected or recorded.get("builtin_preprocessor_sha256") is not None:
            exp_sha = expected.get("builtin_preprocessor_sha256")
            if "builtin_preprocessor_sha256" in expected and not (
                isinstance(exp_sha, str) and len(exp_sha) == 64 and all(c in "0123456789abcdef" for c in exp_sha)
            ):
                reasons.append(
                    f"{skill_id}: cannot verify evidence provenance builtin_preprocessor_sha256 (current preprocess.py digest unavailable)"
                )
            else:
                keys.append("builtin_preprocessor_sha256")
    if "assets_sha256" in expected or recorded.get("assets_sha256") is not None:
        keys.append("assets_sha256")
    reasons.extend(
        f"{skill_id}: evidence provenance {key} does not match the current skill (regenerate the held-out evidence on this content)"
        for key in keys
        if recorded.get(key) != expected.get(key)
    )
    return reasons


def evidence_reasons(
    skill_id: str,
    evidence: dict[str, Any],
    *,
    mode: str,
    heldout_ids: list[str],
    spec: Any,
    builtin_preprocessor_sha256: Any = _UNSET,
) -> list[str]:
    """Why an evidence file is not a real, self-consistent blind held-out run of this skill.

    A summary is a claim; only the trials are evidence. Every number the gate reports is recomputed from the
    trials, each held-out case must appear once per seed, and the provenance hashes must still match the skill
    content the certificate is shown next to.
    """
    if not isinstance(evidence, dict):
        return [f"{skill_id}: {mode} evidence is not an object"]
    reasons: list[str] = []
    if evidence.get("skill_id") != skill_id:
        reasons.append(f"{skill_id}: {mode} evidence skill_id is {evidence.get('skill_id')!r}")
    if evidence.get("mode") != mode:
        reasons.append(f"{skill_id}: {mode} evidence mode is {evidence.get('mode')!r}")
    if evidence.get("split") != "heldout":
        reasons.append(f"{skill_id}: {mode} evidence split must be 'heldout'")
    seeds = evidence.get("seeds")
    if not isinstance(seeds, int) or isinstance(seeds, bool) or seeds < MIN_CERT_SEEDS:
        reasons.append(f"{skill_id}: {mode} evidence needs >= {MIN_CERT_SEEDS} seeds (got {seeds!r})")
        seeds = 0
    trials = evidence.get("trials")
    if not isinstance(trials, list) or not trials:
        return reasons + [f"{skill_id}: {mode} evidence has no trials array; the summary cannot be checked"]
    summary = evidence.get("summary")
    if not isinstance(summary, dict):
        return reasons + [f"{skill_id}: {mode} evidence has no summary object"]

    seen: dict[tuple[str, int], int] = {}
    passed_from_trials = 0
    for index, trial in enumerate(trials):
        where = f"{skill_id}: {mode} trial {index}"
        if not isinstance(trial, dict):
            reasons.append(f"{where} is not an object")
            continue
        case_id, seed, trial_mode = trial.get("case_id"), trial.get("seed"), trial.get("mode")
        if not isinstance(case_id, str) or case_id not in heldout_ids:
            reasons.append(f"{where} case_id {case_id!r} is not a held-out case")
        if not isinstance(seed, int) or isinstance(seed, bool) or not 1 <= seed <= seeds:
            reasons.append(f"{where} seed {seed!r} is outside 1..{seeds}")
        elif isinstance(case_id, str):
            seen[(case_id, seed)] = seen.get((case_id, seed), 0) + 1
        if trial_mode != mode:
            reasons.append(f"{where} mode is {trial_mode!r}")
        grade_passed = trial.get("grade_passed")
        if not isinstance(grade_passed, bool):
            reasons.append(f"{where} grade_passed is not a boolean")
        elif grade_passed:
            passed_from_trials += 1
        output = trial.get("final_output")
        if not isinstance(output, str) or not output.strip():
            tokens_out = trial.get("tokens_out")
            budget_exhausted_baseline = (
                mode in {"bare", "bare_schema"}
                and grade_passed is False
                and isinstance(tokens_out, int)
                and not isinstance(tokens_out, bool)
                and tokens_out > 0
            )
            if not budget_exhausted_baseline:
                reasons.append(f"{where} has an empty final_output")

    if len(trials) != len(heldout_ids) * seeds:
        reasons.append(f"{skill_id}: {mode} evidence has {len(trials)} trials, not {len(heldout_ids)} held-out cases x {seeds} seeds")
    duplicates = sorted(f"{case}@{seed}" for (case, seed), count in seen.items() if count > 1)
    if duplicates:
        reasons.append(f"{skill_id}: {mode} evidence repeats trials: {', '.join(duplicates[:5])}")
    counts: dict[str, int] = {}
    for (case, _seed), count in seen.items():
        counts[case] = counts.get(case, 0) + count
    missing = [case for case in heldout_ids if counts.get(case, 0) != seeds]
    if missing:
        reasons.append(f"{skill_id}: {mode} evidence does not cover each held-out case once per seed: {', '.join(missing[:5])}")
    if evidence.get("cases_count") != len(heldout_ids):
        reasons.append(f"{skill_id}: {mode} evidence cases_count {evidence.get('cases_count')!r} != {len(heldout_ids)} held-out cases")

    total = summary.get("total")
    passed = summary.get("passed")
    failures = summary.get("failures")
    if total != len(trials):
        reasons.append(f"{skill_id}: {mode} summary total {total!r} != {len(trials)} trials")
    if passed != passed_from_trials:
        reasons.append(f"{skill_id}: {mode} summary passed {passed!r} != {passed_from_trials} passing trials")
    if not isinstance(total, int) or not isinstance(passed, int) or failures != total - passed:
        reasons.append(f"{skill_id}: {mode} summary failures {failures!r} != total {total!r} - passed {passed!r}")
    if isinstance(total, int) and total > 0 and isinstance(passed, int):
        rate = round((passed / total) * 100.0, 2)
        if summary.get("pass_rate") != rate:
            reasons.append(f"{skill_id}: {mode} summary pass_rate {summary.get('pass_rate')!r} != {rate}")
        if summary.get("zero_failures") is not (passed == total):
            reasons.append(f"{skill_id}: {mode} summary zero_failures is not (passed == total)")
    outputs = [t.get("final_output") for t in trials if isinstance(t, dict)]
    if len(outputs) > 1 and len({o for o in outputs if isinstance(o, str)}) == 1:
        reasons.append(f"{skill_id}: {mode} evidence has one identical output for every trial")
    return reasons + provenance_reasons(
        skill_id, evidence, spec, builtin_preprocessor_sha256=builtin_preprocessor_sha256
    )


def _sampling_reasons(skill_id: str, bare: dict[str, Any], distilled: dict[str, Any]) -> list[str]:
    """Gate 3: the A/B pair must share the sampling settings that decide what the model emits."""
    bare_sampling = bare.get("sampling") if isinstance(bare.get("sampling"), dict) else {}
    dist_sampling = distilled.get("sampling") if isinstance(distilled.get("sampling"), dict) else {}
    return [
        f"{skill_id}: bare sampling {key}={bare_sampling.get(key)!r} != distilled {dist_sampling.get(key)!r}"
        for key in EVIDENCE_SAMPLING_KEYS
        if bare_sampling.get(key) != dist_sampling.get(key)
    ]


def _evidence_case_ids(evidence: dict[str, Any]) -> list[str]:
    return sorted({str(t.get("case_id")) for t in evidence.get("trials", []) if isinstance(t, dict)})


def evaluate_certification(
    skill_id: str,
    root: Path | None = None,
    *,
    official: bool = True,
    builtin_preprocessor_sha256: Any = _UNSET,
) -> CertificationReport:
    """Strictly verify Stage 1 (deep security scan) + Stage 2 (0-failure <=3B P vs NP bar)."""
    base = root or repo_root()
    reasons: list[str] = []

    skill_dir = base / "skills" / skill_id
    # Stage 1: Hardened zero-execution security scan ALWAYS runs first
    sec = scan_path(skill_dir, strict=True)
    if not sec.passed:
        for f in sec.findings[:5]:
            reasons.append(f"{skill_id}: SECURITY [{f.severity} {f.code}] {f.file}:{f.line or '-'}: {f.message}")

    val_errors = validate_skill(skill_id, base)
    reasons.extend(val_errors)

    fulfills: list[str] = [skill_id]
    manifest: dict[str, Any] = {}
    spec = None
    try:
        spec = load_skill(skill_id, base)
        manifest = spec.manifest
        raw_fulfills = spec.manifest.get("fulfills")
        if isinstance(raw_fulfills, list) and raw_fulfills:
            fulfills = [str(x) for x in raw_fulfills]
    except Exception:
        pass

    bare = _load_json_if_exists(base / "results" / skill_id / "heldout_bare.json")
    bare_schema = _load_json_if_exists(base / "results" / skill_id / "heldout_bare_schema.json")
    dist = _load_json_if_exists(base / "results" / skill_id / "heldout_distilled.json")

    if bare is None:
        reasons.append(f"{skill_id}: missing blind bare baseline results/{skill_id}/heldout_bare.json")
    if dist is None:
        reasons.append(f"{skill_id}: missing blind distilled results/{skill_id}/heldout_distilled.json")

    heldout_ids: list[str] = []
    if spec is None:
        reasons.append(f"{skill_id}: cannot load the skill, so its evidence cannot be verified")
    elif spec.heldout_path.is_file():
        heldout_ids = [str(case.get("id")) for case in load_jsonl(spec.heldout_path)]
    if spec is not None and heldout_ids:
        for evidence_mode, evidence in (("bare", bare), ("bare_schema", bare_schema), ("distilled", dist)):
            if evidence is not None:
                reasons.extend(
                    evidence_reasons(
                        skill_id,
                        evidence,
                        mode=evidence_mode,
                        heldout_ids=heldout_ids,
                        spec=spec,
                        builtin_preprocessor_sha256=builtin_preprocessor_sha256,
                    )
                )

    model_name: str | None = None
    params_b: float | None = None
    disk_gb: float | None = None
    bare_passed = bare_total = dist_passed = dist_total = dist_failures = None
    bare_schema_passed = bare_schema_total = None
    bare_rate = bare_schema_rate = dist_rate = delta_pp = avg_attempts = avg_latency = median_tps = None
    sampling_meta: dict[str, Any] | None = None
    provenance_meta: dict[str, Any] | None = None
    decision_meta: dict[str, Any] | None = None

    if bare is not None:
        bs = bare.get("summary") or {}
        bare_passed = bs.get("passed")
        bare_total = bs.get("total")
        bare_rate = bs.get("pass_rate")

    if bare_schema is not None:
        bss = bare_schema.get("summary") or {}
        bare_schema_passed = bss.get("passed")
        bare_schema_total = bss.get("total")
        bare_schema_rate = bss.get("pass_rate")

    if dist is not None:
        mi = dist.get("model") or {}
        model_name = mi.get("model")
        params_b = mi.get("parameter_count_b")
        disk_gb = mi.get("disk_size_gb")
        if isinstance(dist.get("sampling"), dict):
            sampling_meta = dist["sampling"]
        if isinstance(dist.get("provenance"), dict):
            provenance_meta = dist["provenance"]
        ds = dist.get("summary") or {}
        dist_passed = ds.get("passed")
        dist_total = ds.get("total")
        dist_failures = ds.get("failures")
        dist_rate = ds.get("pass_rate")
        avg_attempts = ds.get("avg_attempts")
        avg_latency = ds.get("avg_latency_ms")
        median_tps = ds.get("median_tok_per_sec")

        if params_b is None or params_b > MAX_TOASTER_PARAMS_B:
            reasons.append(
                f"{skill_id}: student parameter_count_b={params_b!r} violates <= {MAX_TOASTER_PARAMS_B}B toaster cap"
            )
        shipped, ran = manifest.get("decision_model"), dist.get("decision_model")
        ran = ran.get("id") if isinstance(ran, dict) else ran
        if shipped != ran:  # the evidence must be for the decision model the skill ships with, or for none
            reasons.append(f"{skill_id}: manifest decision_model {shipped!r} != distilled evidence {ran!r}")
        if "decision_model" in dist:
            recorded = dist["decision_model"]
            reasons.extend(decision_model_reasons(skill_id, recorded, disk_gb))
            if isinstance(recorded, dict):
                decision_meta = {k: recorded.get(k) for k in ("id", "parameter_count_b", "disk_size_gb")}
        if dist.get("split") != "heldout" or dist.get("mode") != "distilled":
            reasons.append(f"{skill_id}: distilled evidence must be split='heldout', mode='distilled'")
        if int(dist.get("seeds") or 0) < MIN_CERT_SEEDS:
            reasons.append(f"{skill_id}: requires >= {MIN_CERT_SEEDS} seeds on heldout (got {dist.get('seeds')})")
        if int(dist_total or 0) < MIN_CERT_TRIALS:
            reasons.append(f"{skill_id}: requires >= {MIN_CERT_TRIALS} blind trials (got {dist_total})")
        if dist_failures != 0 or not ds.get("zero_failures"):
            reasons.append(
                f"{skill_id}: P90 Certification requires 0 failures (got {dist_failures} failures out of {dist_total})"
            )

    if bare is not None and dist is not None:
        bare_model = (bare.get("model") or {}).get("model")
        if bare_model != model_name:
            reasons.append(f"{skill_id}: bare model ({bare_model}) does not match distilled model ({model_name})")
        if bare_total != dist_total:
            reasons.append(f"{skill_id}: bare trial count ({bare_total}) != distilled trial count ({dist_total})")
        if _evidence_case_ids(bare) != _evidence_case_ids(dist):
            reasons.append(f"{skill_id}: bare and distilled evidence cover different held-out cases")
        reasons.extend(_sampling_reasons(skill_id, bare, dist))
        if isinstance(bare_rate, (int, float)) and isinstance(dist_rate, (int, float)):
            delta_pp = round(dist_rate - bare_rate, 2)

    if bare_schema is not None and dist is not None:
        bs_model = (bare_schema.get("model") or {}).get("model")
        if bs_model != model_name:
            reasons.append(f"{skill_id}: bare_schema model ({bs_model}) does not match distilled model ({model_name})")
        if bare_schema_total != dist_total:
            reasons.append(
                f"{skill_id}: bare_schema trial count ({bare_schema_total}) != distilled trial count ({dist_total})"
            )

    reasons = list(dict.fromkeys(reasons))
    certified = len(reasons) == 0
    safety_note = (
        "Monorepo skill in Students-of-Local/project-90: passed Stage 1 deep security + virus scan and Stage 2 P vs NP 0-failure verification."
        if official
        else "Third-party skill outside monorepo: P90 Certified covers <=3B zero-failure reliability ONLY — NOT vetted for security/safety by Students of Local."
    )
    badge = (
        f"[![P90 Certified — 0 failures <=3B](https://img.shields.io/badge/P90-Certified%200--Fail%20%E2%89%A43B-E07A2F)]"
        f"({REPO_URL}/blob/main/CERTIFICATION.md)"
        if certified
        else ""
    )

    return CertificationReport(
        skill_id=skill_id,
        certified=certified,
        security_passed=sec.passed,
        security_findings_count=len(sec.findings),
        official=official,
        fulfills=fulfills,
        safety_note=safety_note,
        model=model_name,
        parameter_count_b=params_b,
        disk_size_gb=disk_gb,
        bare_passed=bare_passed,
        bare_total=bare_total,
        bare_pass_rate=bare_rate,
        distilled_passed=dist_passed,
        distilled_total=dist_total,
        distilled_failures=dist_failures,
        distilled_pass_rate=dist_rate,
        delta_pp=delta_pp,
        avg_attempts=avg_attempts,
        avg_latency_ms=avg_latency,
        median_tok_per_sec=median_tps,
        reasons=reasons,
        badge_markdown=badge,
        bare_schema_passed=bare_schema_passed,
        bare_schema_total=bare_schema_total,
        bare_schema_pass_rate=bare_schema_rate,
        sampling=sampling_meta,
        provenance=provenance_meta,
        decision_model=decision_meta,
    )


DEFAULT_SITE_HEADERS = """/
  Cache-Control: public, max-age=60, must-revalidate

/index.html
  Cache-Control: public, max-age=60, must-revalidate

/*.html
  Cache-Control: public, max-age=60, must-revalidate

/catalog.json
  Cache-Control: public, max-age=60, must-revalidate

/status.json
  Cache-Control: public, max-age=60, must-revalidate

/*.json
  Cache-Control: public, max-age=60, must-revalidate

/sitemap.xml
  Cache-Control: public, max-age=60, must-revalidate
"""

LATEST_RESULTS_LIMIT = 10
STAMPED_BRAND_ASSETS = ("favicon.svg", "favicon-32.png", "apple-touch-icon.png")
SITE_STATIC_ASSETS = (
    "favicon.svg",
    "favicon-32.png",
    "apple-touch-icon.png",
    "social-card.png",
)


def _resolve_git_sha(base: Path) -> str | None:
    """Return the full 40-char git HEAD SHA for `base` when it is a git checkout, else None."""
    if (base / ".git").exists():
        try:
            proc = subprocess.run(
                ["git", "-C", str(base), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            sha = (proc.stdout or "").strip()
            if proc.returncode == 0 and re.fullmatch(r"[0-9a-fA-F]{40}", sha):
                return sha.lower()
        except OSError:
            pass
    try:
        if base.resolve() == repo_root().resolve():
            env_sha = (os.environ.get("GITHUB_SHA") or "").strip()
            if re.fullmatch(r"[0-9a-fA-F]{40}", env_sha):
                return env_sha.lower()
    except OSError:
        pass
    return None


def collect_latest_results(root: Path, limit: int = LATEST_RESULTS_LIMIT) -> list[dict[str, Any]]:
    """Collect the latest N real logged eval/certify records under `results/` without fabricating missing fields."""
    results_dir = root / "results"
    if not results_dir.is_dir():
        return []

    fulfills_map: dict[str, list[str]] = {}
    skills_dir = root / "skills"
    if skills_dir.is_dir():
        for sid in discover_skills(root):
            try:
                spec = load_skill(sid, root)
                raw_fulfills = spec.manifest.get("fulfills")
                if isinstance(raw_fulfills, list) and raw_fulfills:
                    fulfills_map[sid] = [str(x) for x in raw_fulfills]
            except Exception:
                continue

    records: list[dict[str, Any]] = []
    for skill_dir in sorted(p for p in results_dir.iterdir() if p.is_dir()):
        for jf in sorted(skill_dir.glob("*.json")):
            try:
                data = json.loads(jf.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(data, dict):
                continue

            rel_path = f"results/{skill_dir.name}/{jf.name}"
            if isinstance(data.get("summary"), dict):
                summary = data["summary"]
                skill = str(data.get("skill_id") or skill_dir.name)
                fulfills = fulfills_map.get(skill)
                task = data.get("task") or data.get("task_id") or (fulfills[0] if fulfills else skill)
                model_obj = data.get("model")
                model_name = (
                    model_obj.get("model")
                    if isinstance(model_obj, dict)
                    else (model_obj if isinstance(model_obj, str) else None)
                )
                trials = data.get("trials") if isinstance(data.get("trials"), list) else []
                logged_seeds = sorted(
                    {
                        t["seed"]
                        for t in trials
                        if isinstance(t, dict)
                        and isinstance(t.get("seed"), int)
                        and not isinstance(t.get("seed"), bool)
                    }
                )
                if "seed" in data:
                    seed_val: Any = data.get("seed")
                elif len(logged_seeds) == 1:
                    seed_val = logged_seeds[0]
                elif logged_seeds:
                    seed_val = logged_seeds
                else:
                    seed_val = None
                raw_seeds = data.get("seeds")
                seeds_count = (
                    raw_seeds
                    if isinstance(raw_seeds, int) and not isinstance(raw_seeds, bool)
                    else (len(logged_seeds) if logged_seeds else None)
                )
                sha_val = data.get("git_sha") or data.get("sha") or None
                ts_val = data.get("timestamp_utc") if isinstance(data.get("timestamp_utc"), str) else None
                records.append(
                    {
                        "kind": "eval",
                        "task": task,
                        "skill": skill,
                        "mode": data.get("mode"),
                        "split": data.get("split"),
                        "model": model_name,
                        "passed": summary.get("passed"),
                        "failed": summary.get("failures"),
                        "total": summary.get("total"),
                        "seed": seed_val,
                        "seeds": seeds_count,
                        "sha": sha_val,
                        "timestamp_utc": ts_val,
                        "result_path": rel_path,
                    }
                )
            elif jf.name == "p90-cert.json" or "certified" in data:
                skill = str(data.get("skill_id") or skill_dir.name)
                raw_fulfills = data.get("fulfills")
                fulfills = (
                    [str(x) for x in raw_fulfills]
                    if isinstance(raw_fulfills, list) and raw_fulfills
                    else fulfills_map.get(skill)
                )
                task = data.get("task") or data.get("task_id") or (fulfills[0] if fulfills else skill)
                model_obj = data.get("model")
                model_name = (
                    model_obj.get("model")
                    if isinstance(model_obj, dict)
                    else (model_obj if isinstance(model_obj, str) else None)
                )
                sha_val = data.get("git_sha") or data.get("sha") or None
                ts_val = data.get("timestamp_utc") if isinstance(data.get("timestamp_utc"), str) else None
                records.append(
                    {
                        "kind": "certify",
                        "task": task,
                        "skill": skill,
                        "mode": "certify",
                        "split": data.get("split"),
                        "certified": data.get("certified"),
                        "model": model_name,
                        "passed": data.get("distilled_passed"),
                        "failed": data.get("distilled_failures"),
                        "total": data.get("distilled_total"),
                        "seed": data.get("seed"),
                        "seeds": data.get("seeds"),
                        "sha": sha_val,
                        "timestamp_utc": ts_val,
                        "result_path": rel_path,
                    }
                )

    with_ts = sorted(
        [r for r in records if r["timestamp_utc"]],
        key=lambda r: (r["timestamp_utc"], r["result_path"]),
        reverse=True,
    )
    without_ts = sorted(
        [r for r in records if not r["timestamp_utc"]],
        key=lambda r: r["result_path"],
    )
    return (with_ts + without_ts)[:limit]


def short_student_name(model: str | None) -> str:
    """Return a concise student model label such as 'LFM3-1.7B' from a model identifier."""
    raw = (model or "").strip()
    if not raw:
        return "LFM3-1.7B"
    leaf = raw.rsplit("/", 1)[-1]
    leaf = re.sub(r"(?i)-gguf(?::.*)?$", "", leaf)
    leaf = leaf.split(":", 1)[0].strip()
    return leaf or "LFM3-1.7B"


def format_headline(stats: dict[str, Any]) -> str:
    """Format the concise single-line P90 status headline from computed catalog stats."""
    fulfilled = int(stats.get("tasks_fulfilled", stats.get("tasks_tested", 0)))
    certified = int(stats.get("certified_skills", 0))
    total = int(stats.get("total_tasks", fulfilled))
    tested = int(stats.get("tasks_tested", fulfilled))
    planned = int(stats.get("tasks_planned", max(0, total - tested)))
    wf_word = "workflow" if fulfilled == 1 else "workflows"
    skill_word = "skill" if certified == 1 else "skills"
    base = f"P90 Certified: {fulfilled:,} canonical {wf_word} packaged & verified ({certified:,} {skill_word})"
    if planned > 0:
        return f"{base} · {planned:,} awaiting tests"
    return base


def format_headline_parts(
    stats: dict[str, Any],
    reference_student: str | None = None,
) -> dict[str, str]:
    """Format structured P90 site headline lines from real catalog/status stats."""
    fulfilled = int(stats.get("tasks_fulfilled", stats.get("tasks_tested", 0)))
    certified = int(stats.get("certified_skills", 0))
    total = int(stats.get("total_tasks", fulfilled))
    tested = int(stats.get("tasks_tested", fulfilled))
    planned = int(stats.get("tasks_planned", max(0, total - tested)))
    trials = int(stats.get("total_blind_trials", 0))
    unique_cases = int(stats.get("total_unique_heldout_cases", 0))
    failures = int(stats.get("total_blind_failures", 0))

    wf_word = "workflow" if fulfilled == 1 else "workflows"
    skill_word = "skill" if certified == 1 else "skills"
    run_word = "gate run" if trials == 1 else "gate runs"
    fail_word = "failure" if failures == 1 else "failures"
    candidate_word = "candidate" if total == 1 else "candidates"
    student = short_student_name(reference_student)

    primary = f"P90 Certified: {fulfilled:,} canonical {wf_word} packaged & verified"
    secondary = f"{certified:,} {skill_word} · {student} + deterministic scripts · {failures:,} {fail_word} on held-out gates"
    if unique_cases > 0:
        case_word = "case" if unique_cases == 1 else "cases"
        trials_text = f"{unique_cases:,} unique held-out {case_word} ({trials:,} {run_word}) · {failures:,} {fail_word}"
    else:
        trials_text = f"{trials:,} {run_word} · {failures:,} {fail_word}"
    if planned > 0:
        registry = f"Task registry: {total:,} {candidate_word}, {planned:,} awaiting tests"
    else:
        registry = f"Task registry: {total:,} {candidate_word}, all tested"

    return {
        "primary": primary,
        "secondary": secondary,
        "trials": trials_text,
        "registry": registry,
        "summary": format_headline(stats),
    }


def _has_verified_instances_and_selftest(
    task: dict[str, Any],
    skill_record: dict[str, Any] | None,
    base: Path,
) -> bool:
    """Return True when a non-certified task has concrete instances AND passing checker self-tests."""
    tid = task["id"]
    has_instances = False
    if skill_record is not None:
        has_instances = (skill_record.get("dev_cases", 0) > 0) and (
            skill_record.get("heldout_cases", 0) > 0
        )
    if not has_instances:
        raw_instances = task.get("instances")
        if isinstance(raw_instances, list) and len(raw_instances) > 0:
            has_instances = True
        elif isinstance(task.get("instances_count"), int) and task["instances_count"] > 0:
            has_instances = True
        else:
            inst_path = base / "tasks" / tid / "instances.jsonl"
            if inst_path.is_file() and inst_path.read_text(encoding="utf-8").strip():
                has_instances = True

    if not has_instances:
        return False

    if task.get("checker_self_test_passed") is True:
        return True
    selftest = _load_json_if_exists(base / "results" / tid / "checker_selftest.json")
    if selftest is not None and selftest.get("passed") is True:
        return True
    return False


def compute_build_id(
    catalog: dict[str, Any],
    *,
    latest_results: list[dict[str, Any]] | None = None,
    asset_paths: list[Path] | None = None,
) -> str:
    """Compute a deterministic short build ID from catalog contents, results logs, and brand assets."""
    hasher = hashlib.sha256()
    canonical = {k: v for k, v in catalog.items() if k not in {"generated_utc", "build_id", "builtin_preprocessor_sha256"}}
    hasher.update(json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    if latest_results:
        hasher.update(b"\n--latest-results--\n")
        hasher.update(
            json.dumps(latest_results, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        )
    if asset_paths:
        for asset_path in sorted(asset_paths, key=lambda p: p.name):
            if asset_path.is_file():
                hasher.update(f"\n--asset:{asset_path.name}--\n".encode("utf-8"))
                hasher.update(asset_path.read_bytes())
    return hasher.hexdigest()[:12]


def _stamp_element_text(document: str, elem_id: str, text: str) -> tuple[str, int]:
    pattern = re.compile(
        rf'(<(?P<tag>[a-zA-Z0-9]+)\b[^>]*\bid="{re.escape(elem_id)}"[^>]*>)(.*?)(</(?P=tag)>)',
        re.DOTALL,
    )
    return pattern.subn(
        lambda m: f"{m.group(1)}{html.escape(text)}{m.group(4)}",
        document,
        count=1,
    )


def _stamp_attr(document: str, elem_id: str, attr: str, value: str) -> tuple[str, int]:
    pattern = re.compile(
        rf'(<[a-zA-Z0-9]+\b[^>]*\bid="{re.escape(elem_id)}"[^>]*\b{re.escape(attr)}=")[^"]*(")'
    )
    return pattern.subn(lambda m: f"{m.group(1)}{html.escape(value, quote=True)}{m.group(2)}", document, count=1)


def data_as_of(latest_results: list[dict[str, Any]]) -> str | None:
    """The newest logged result time (ISO UTC), so the stamp changes only when results change."""
    stamps = [r["timestamp_utc"] for r in latest_results if isinstance(r.get("timestamp_utc"), str)]
    return max(stamps) if stamps else None


def format_as_of(iso_utc: str | None) -> str:
    if not iso_utc:
        return "no results yet"
    dt = datetime.strptime(iso_utc, "%Y-%m-%dT%H:%M:%SZ")
    return f"{dt:%b} {dt.day}, {dt.year}, {dt:%H:%M} UTC"


def _stamp_index_html(
    index_html: str,
    *,
    stats: dict[str, Any],
    build_id: str,
    as_of_utc: str | None,
) -> str:
    """Bake registry numbers, build ID and data-as-of into the page so it reads without JavaScript.

    Every value is replaced in place, so stamping an already stamped page gives the same page.
    """
    skills = int(stats.get("certified_skills", 0))
    trials = int(stats.get("total_blind_trials", 0))
    unique_cases = int(stats.get("total_unique_heldout_cases", 0))
    failures = int(stats.get("total_blind_failures", 0))
    tiers = stats.get("tiers") if isinstance(stats.get("tiers"), dict) else None
    texts = {
        "b-skills": f"{skills:,}",
        "b-trials": f"{trials:,}",
        "b-failures": f"{failures:,} {'failure' if failures == 1 else 'failures'} (held-out)",
        "b-build": build_id,
        "b-asof": format_as_of(as_of_utc),
    }
    stamped = index_html
    for elem_id, text in texts.items():
        stamped, count = _stamp_element_text(stamped, elem_id, text)
        if count != 1:
            raise ValueError(f"site/index.html is missing #{elem_id}")
    if unique_cases > 0:
        stamped, _ = _stamp_element_text(
            stamped,
            "b-cases",
            f"{unique_cases:,} unique held-out cases · 3 seeds at temp=0",
        )
    if tiers:
        u = tiers.get(TIER_UNSTRUCTURED) or {}
        r = tiers.get(TIER_ROUTED) or {}
        u_sk, u_wf = int(u.get("skills", 0)), int(u.get("workflows", 0))
        r_sk, r_wf = int(r.get("skills", 0)), int(r.get("workflows", 0))
        stamped, _ = _stamp_element_text(
            stamped,
            "b-tiers",
            f"Tier split: {u_sk:,} unstructured extraction skills ({u_wf:,} workflows) · "
            f"{r_sk:,} deterministic routed tool suites ({r_wf:,} workflows)",
        )
    stamped, count = _stamp_attr(stamped, "b-asof", "datetime", as_of_utc or "")
    if count != 1:
        raise ValueError("site/index.html is missing the datetime attribute on #b-asof")

    # The page script reads these when the hub feed has no repo stats (mirror copies, an empty hub).
    baked: dict[str, Any] = {
        "build_id": build_id,
        "data_as_of_utc": as_of_utc,
        "certified_skills": skills,
        "total_blind_trials": trials,
        "total_blind_failures": failures,
    }
    if unique_cases > 0:
        baked["total_unique_heldout_cases"] = unique_cases
    if tiers:
        baked["tiers"] = tiers
    payload = json.dumps(baked, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c")
    build_re = re.compile(r'(<script type="application/json" id="p90-build">)(.*?)(</script>)', re.DOTALL)
    stamped, count = build_re.subn(lambda m: f"{m.group(1)}{payload}{m.group(3)}", stamped, count=1)
    if count != 1:
        raise ValueError("site/index.html is missing the #p90-build JSON block")

    for asset in STAMPED_BRAND_ASSETS:
        asset_re = re.compile(rf'((?:href|src)="\./{re.escape(asset)})(?:\?[^"]*)?(")')
        stamped = asset_re.sub(rf"\1?v={build_id}\2", stamped)

    return stamped


def render_sitemap() -> str:
    """The P90 site serves one indexable page. Retired preview paths stay out."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{SITE_URL}</loc></url>\n"
        "</urlset>\n"
    )


def format_readme_badge_line(stats: dict[str, Any]) -> str:
    """Format the README scope badge using the shared computed headline helper."""
    headline = format_headline(stats)
    escaped_msg = headline.replace("-", "--").replace("_", "__")
    encoded_msg = urllib.parse.quote(escaped_msg, safe="")
    alt = html.escape(headline, quote=True)
    return (
        f'  <a href="registry/tasks.json">'
        f'<img src="https://img.shields.io/badge/P90%20Scope-{encoded_msg}-243142?style=flat-square" '
        f'alt="{alt}"></a>'
    )


def format_readme_summary_line(stats: dict[str, Any]) -> str:
    """Format the README proof summary line from computed catalog stats."""
    trials = int(stats["total_blind_trials"])
    failures = int(stats["total_blind_failures"])
    unique_cases = int(stats.get("total_unique_heldout_cases", 0))
    passed = trials - failures
    headline = format_headline(stats)
    domains = int(stats["domains_count"])
    domain_word = "domain" if domains == 1 else "domains"
    fail_word = "failure" if failures == 1 else "failures"
    tiers = stats.get("tiers") if isinstance(stats.get("tiers"), dict) else None
    tier_note = ""
    if tiers:
        u = tiers.get(TIER_UNSTRUCTURED) or {}
        r = tiers.get(TIER_ROUTED) or {}
        tier_note = (
            f" ({int(u.get('skills', 0)):,} unstructured extraction · "
            f"{int(r.get('skills', 0)):,} deterministic routed tool suites)"
        )
    case_prefix = f"**{unique_cases:,} unique held-out cases** ({passed:,}/{trials:,} multi-seed gate runs, 3 seeds at temp=0, {failures:,} {fail_word})" if unique_cases > 0 else f"**{passed:,}/{trials:,} held-out gate runs passed ({failures:,} {fail_word})**"
    return (
        f"{case_prefix} | {headline}{tier_note} across {domains:,} {domain_word} "
        f"on a 1.1 GB local neuro-symbolic stack (<=3B routing & extraction + audited deterministic code)."
    )


def sync_readme_counts(root: Path | None = None, catalog: dict[str, Any] | None = None) -> bool:
    """Update auto-managed count/badge lines in README.md from computed catalog stats."""
    base = root or repo_root()
    readme_path = base / "README.md"
    if not readme_path.is_file():
        return False
    cat = catalog if catalog is not None else build_catalog(base)
    stats = cat["stats"]
    text = readme_path.read_text(encoding="utf-8")
    updated = text

    badge_re = re.compile(
        r"(<!-- p90:scope-badge:start -->\n)(.*?)(\n  <!-- p90:scope-badge:end -->)",
        re.DOTALL,
    )
    updated, badge_hits = badge_re.subn(
        lambda m: f"{m.group(1)}{format_readme_badge_line(stats)}{m.group(3)}",
        updated,
        count=1,
    )

    summary_re = re.compile(
        r"(<!-- p90:status-summary:start -->\n)(.*?)(\n<!-- p90:status-summary:end -->)",
        re.DOTALL,
    )
    updated, summary_hits = summary_re.subn(
        lambda m: f"{m.group(1)}{format_readme_summary_line(stats)}{m.group(3)}",
        updated,
        count=1,
    )

    if (badge_hits or summary_hits) and updated != text:
        readme_path.write_text(updated, encoding="utf-8")
        return True
    return False


def stamp_site_assets(
    root: Path,
    site_dir: Path,
    catalog: dict[str, Any],
    *,
    as_of_utc: str | None = None,
) -> None:
    """Bake registry numbers and the build ID into index.html and write the sitemap, assets and _headers."""
    src_site = root / "site"
    build_id = catalog["build_id"]

    src_index = (site_dir / "index.html") if (site_dir / "index.html").is_file() else (src_site / "index.html")
    if src_index.is_file():
        stamped = _stamp_index_html(
            src_index.read_text(encoding="utf-8"),
            stats=catalog["stats"],
            build_id=build_id,
            as_of_utc=as_of_utc,
        )
        (site_dir / "index.html").write_text(stamped, encoding="utf-8")
    (site_dir / "sitemap.xml").write_text(render_sitemap(), encoding="utf-8")

    if site_dir.resolve() != src_site.resolve() and src_site.is_dir():
        for asset in SITE_STATIC_ASSETS:
            src_asset = src_site / asset
            if src_asset.is_file():
                shutil.copy2(src_asset, site_dir / asset)

    headers_path = site_dir / "_headers"
    if not headers_path.is_file():
        src_headers = src_site / "_headers"
        if src_headers.is_file() and src_headers.resolve() != headers_path.resolve():
            shutil.copy2(src_headers, headers_path)
        else:
            headers_path.write_text(DEFAULT_SITE_HEADERS, encoding="utf-8")


def build_status(
    root: Path | None = None,
    *,
    catalog: dict[str, Any] | None = None,
    git_sha: str | None = None,
    latest_limit: int = LATEST_RESULTS_LIMIT,
) -> dict[str, Any]:
    """Build the compact live status payload (site/status.json) from catalog stats and logged results."""
    base = root or repo_root()
    cat = catalog if catalog is not None else build_catalog(base)
    resolved_sha = git_sha if git_sha is not None else _resolve_git_sha(base)
    latest_results = collect_latest_results(base, limit=latest_limit)
    return {
        "schema_version": "1.0",
        "build_id": cat["build_id"],
        "git_sha": resolved_sha,
        "generated_utc": cat["generated_utc"],
        "stats": dict(cat["stats"]),
        "latest_results_limit": latest_limit,
        "latest_results": latest_results,
    }


def build_site(
    root: Path | None = None,
    out_dir: Path | None = None,
    *,
    git_sha: str | None = None,
) -> dict[str, Any]:
    """Generate catalog.json and status.json, stamp index.html with build_id, and emit site assets/_headers."""
    base = root or repo_root()
    site_dir = out_dir if out_dir is not None else (base / "site")
    site_dir.mkdir(parents=True, exist_ok=True)

    catalog = build_catalog(base)
    out_json = site_dir / "catalog.json"
    # Same inputs, same build: keep the earlier timestamp so a rebuild with nothing new writes identical files.
    previous = _load_json_if_exists(out_json)
    if previous is not None and previous.get("build_id") == catalog["build_id"] and previous.get("generated_utc"):
        catalog["generated_utc"] = previous["generated_utc"]
    status = build_status(base, catalog=catalog, git_sha=git_sha)
    out_json.write_text(
        json.dumps(compact_catalog_for_disk(catalog), ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    out_status = site_dir / "status.json"
    out_status.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stamp_site_assets(base, site_dir, catalog, as_of_utc=data_as_of(status["latest_results"]))
    return catalog


def _build_skill_catalog_record(
    args: tuple[str, Path, str | None],
) -> tuple[str, dict[str, Any], bool, int | None, int | None, str, list[str], int]:
    sid, base, preproc_sha = args
    spec = load_skill(sid, base)
    m = spec.manifest
    cert = evaluate_certification(sid, base, official=True, builtin_preprocessor_sha256=preproc_sha)
    fulfills = cert.fulfills
    dev_rows = load_jsonl(spec.dev_path)
    heldout_rows = load_jsonl(spec.heldout_path)
    tier = classify_skill_tier(spec, heldout_rows)
    has_renderer = bool(m.get("renderer"))
    bare_parity, fair_delta_pp, _delta_label = compute_fair_delta(
        tier,
        has_renderer=has_renderer,
        bare_pass_rate=cert.bare_pass_rate,
        bare_schema_pass_rate=cert.bare_schema_pass_rate,
        distilled_pass_rate=cert.distilled_pass_rate,
    )
    ev = None
    if cert.distilled_total is not None:
        seeds_count = (
            cert.distilled_total // len(heldout_rows)
            if heldout_rows and cert.distilled_total % len(heldout_rows) == 0
            else None
        )
        ev = {
            "model": cert.model,
            "short_model": (cert.model or "").split("/")[-1],
            "parameter_count_b": cert.parameter_count_b,
            "disk_size_gb": cert.disk_size_gb,
            "unique_heldout_cases": len(heldout_rows),
            "seeds": seeds_count,
            "bare_has_schema_parity": bare_parity,
            "bare_passed": cert.bare_passed,
            "bare_total": cert.bare_total,
            "bare_pass_rate": cert.bare_pass_rate,
            "bare_schema_passed": cert.bare_schema_passed,
            "bare_schema_total": cert.bare_schema_total,
            "bare_schema_pass_rate": cert.bare_schema_pass_rate,
            "distilled_passed": cert.distilled_passed,
            "distilled_total": cert.distilled_total,
            "distilled_failures": cert.distilled_failures,
            "distilled_pass_rate": cert.distilled_pass_rate,
            "delta_pp": fair_delta_pp,
            "avg_attempts": cert.avg_attempts,
            "avg_latency_ms": cert.avg_latency_ms,
            "median_tok_per_sec": cert.median_tok_per_sec,
            "bare_result_path": f"results/{sid}/heldout_bare.json",
            "distilled_result_path": f"results/{sid}/heldout_distilled.json",
            "cert_path": f"results/{sid}/p90-cert.json",
        }
        if cert.decision_model is not None:  # the site names both models, as in "LFM3-1.7B + d1-2B"
            ev["decision_model"] = cert.decision_model
    rec = {
        "id": sid,
        "title": m.get("title", sid),
        "domain": m.get("domain", ""),
        "tier": tier,
        "bare_has_schema_parity": bare_parity,
        "version": m.get("version", "0.1.0"),
        "scope": m.get("scope", ""),
        "tags": sorted(set(m.get("tags", []))),
        "fulfills": fulfills,
        "p90_certified": cert.certified,
        "security_scanned": cert.security_passed,
        "skill_path": f"skills/{sid}/SKILL.md",
        "skill_url": f"{REPO_URL}/tree/main/skills/{sid}",
        "skill_lines": len(spec.skill_md_path.read_text(encoding="utf-8").splitlines()),
        "dev_cases": len(dev_rows),
        "heldout_cases": len(heldout_rows),
        "has_renderer": bool(m.get("renderer")),
        "badge_markdown": cert.badge_markdown,
        "safety_note": cert.safety_note,
        "evidence": ev,
    }
    return sid, rec, cert.certified, cert.distilled_total, cert.distilled_failures, tier, fulfills, len(heldout_rows)


def build_catalog(root: Path | None = None) -> dict[str, Any]:
    """Build the searchable P90 catalog JSON connecting all canonical tasks to monorepo skills."""
    base = root or repo_root()
    preproc_sha = _current_builtin_preprocessor_sha256()
    registry, raw_tasks = load_all_registry_tasks(base)
    built_ids = discover_skills(base) if (base / "skills").is_dir() else []

    # First evaluate every built skill in the monorepo (supporting many-to-one fulfills!)
    skill_records: dict[str, dict[str, Any]] = {}
    task_to_skill: dict[str, str] = {}
    certified_skills_count = 0
    total_blind_trials = 0
    total_blind_failures = 0
    total_unique_heldout_cases = 0
    tiers_summary: dict[str, dict[str, int]] = {
        TIER_UNSTRUCTURED: {"skills": 0, "workflows": 0, "unique_heldout_cases": 0, "gate_runs": 0, "failures": 0},
        TIER_ROUTED: {"skills": 0, "workflows": 0, "unique_heldout_cases": 0, "gate_runs": 0, "failures": 0},
    }

    from p90.security import parallel_skill_map

    for sid, rec, is_cert, dist_total, dist_failures, tier, fulfills, heldout_count in parallel_skill_map(
        [(sid, base, preproc_sha) for sid in built_ids], _build_skill_catalog_record
    ):
        skill_records[sid] = rec
        if is_cert:
            certified_skills_count += 1
            total_unique_heldout_cases += heldout_count
            t_bucket = tiers_summary[tier]
            t_bucket["skills"] += 1
            t_bucket["workflows"] += len(fulfills)
            t_bucket["unique_heldout_cases"] += heldout_count
            if dist_total:
                total_blind_trials += dist_total
                total_blind_failures += dist_failures or 0
                t_bucket["gate_runs"] += dist_total
                t_bucket["failures"] += dist_failures or 0
            for tid in fulfills:
                task_to_skill[tid] = sid

    entries: list[dict[str, Any]] = []
    fulfilled_tasks_count = 0

    for task in raw_tasks:
        tid = task["id"]
        linked_sid = task_to_skill.get(tid)
        raw_fb = task.get("fulfilled_by")
        is_external = isinstance(raw_fb, str) and raw_fb.startswith("external:")
        ext_repo = raw_fb.split("external:", 1)[1] if is_external else task.get("repo")
        title = task.get("title", tid)

        entry: dict[str, Any] = {
            "id": tid,
            "title": title,
            "domain": task["domain"],
            "checker": task.get("checker", ""),
            "lfm3_head": task.get("lfm3_head", "LFM3-1.7B"),
            "preferred_script_lang": task.get("preferred_script_lang", "rust"),
            "scope": task.get("scope", title),
            "tags": list(task.get("tags", [])),
            "status": "external" if is_external else "open",
            "official": not is_external,
            "p90_certified": False,
            "tested": False,
            "security_scanned": False,
            "fulfilled_by_skill": None,
            "skill_path": None,
            "skill_url": None,
            "external_repo": ext_repo,
            "evidence": None,
        }

        srec: dict[str, Any] | None = None
        if linked_sid and linked_sid in skill_records:
            srec = skill_records[linked_sid]
            entry["status"] = "fulfilled"
            entry["p90_certified"] = True
            entry["tested"] = True
            entry["security_scanned"] = srec["security_scanned"]
            entry["fulfilled_by_skill"] = linked_sid
            entry["skill_path"] = srec["skill_path"]
            entry["skill_url"] = srec["skill_url"]
            entry["tags"] = sorted(set(entry["tags"]) | set(srec["tags"]))
            entry["evidence"] = srec["evidence"]
            entry["safety_note"] = srec["safety_note"]
            fulfilled_tasks_count += 1
        elif tid in skill_records:
            srec = skill_records[tid]
            entry["status"] = "draft"
            entry["skill_path"] = srec["skill_path"]
            entry["skill_url"] = srec["skill_url"]
            entry["security_scanned"] = srec["security_scanned"]
            entry["evidence"] = srec["evidence"]

        if not entry["tested"] and _has_verified_instances_and_selftest(task, srec, base):
            entry["tested"] = True

        entries.append(entry)

    # Sort fulfilled P90 Certified tasks first, then draft, then external, then open
    order = {"fulfilled": 0, "draft": 1, "external": 2, "open": 3}
    entries.sort(key=lambda e: (order.get(e["status"], 9), e["domain"], e["id"]))

    total_tasks = len(entries)
    tasks_tested = sum(1 for e in entries if e["tested"])
    tasks_planned = total_tasks - tasks_tested
    domains_summary: dict[str, dict[str, int]] = {}
    for e in entries:
        d = domains_summary.setdefault(e["domain"], {"total": 0, "fulfilled": 0})
        d["total"] += 1
        if e["p90_certified"]:
            d["fulfilled"] += 1

    catalog: dict[str, Any] = {
        "schema_version": "2.0",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": REPO_URL,
        "site": SITE_URL,
        "hypothesis": registry.get("hypothesis", ""),
        "reference_student": registry.get("reference_student", ""),
        "max_params_b": MAX_TOASTER_PARAMS_B,
        "builtin_preprocessor_sha256": preproc_sha,
        "certification_policy": {
            "stage_1_security": "Zero-execution hardened static/AST scan (p90 scan --strict) + ClamAV virus scan + human maintainer review BEFORE any skill code runs.",
            "stage_2_p_vs_np": f"Independent P vs NP verification: 0 failures across >= {MIN_CERT_TRIALS} blind held-out trials (>= {MIN_HELDOUT_CASES} cases x >= {MIN_CERT_SEEDS} seeds) on <= {MAX_TOASTER_PARAMS_B}B model, SKILL.md <= {MAX_SKILL_LINES} lines, >= {MIN_DEV_CASES} disjoint dev cases.",
            "disclaimer": CERTIFICATION_DISCLAIMER,
        },
        "stats": {
            "total_tasks": total_tasks,
            "tasks_tested": tasks_tested,
            "tasks_planned": tasks_planned,
            "tasks_fulfilled": fulfilled_tasks_count,
            "certified_skills": certified_skills_count,
            "coverage_pct": round((fulfilled_tasks_count / total_tasks) * 100.0, 2) if total_tasks else 0.0,
            "total_unique_heldout_cases": total_unique_heldout_cases,
            "total_blind_trials": total_blind_trials,
            "total_blind_failures": total_blind_failures,
            "domains_count": len(domains_summary),
            "tiers": tiers_summary,
        },
        "domains": domains_summary,
        "monorepo_skills": list(skill_records.values()),
        "skills": entries,
    }
    catalog["build_id"] = compute_build_id(
        catalog,
        latest_results=collect_latest_results(base),
        asset_paths=[base / "site" / name for name in STAMPED_BRAND_ASSETS],
    )
    return catalog


def compact_catalog_for_disk(catalog: dict[str, Any]) -> dict[str, Any]:
    """Deduplicate per-skill evidence/URLs/safety_note/tags/defaults on task rows already stored in monorepo_skills."""
    by_id = {s["id"]: s for s in catalog.get("monorepo_skills", []) if isinstance(s, dict) and s.get("id")}
    if not by_id:
        return catalog
    compact_skills: list[dict[str, Any]] = []
    for row in catalog.get("skills", []):
        entry = dict(row)
        sid = entry.get("fulfilled_by_skill") or (entry.get("id") if entry.get("status") == "draft" else None)
        srec = by_id.get(sid) if sid else None
        if srec is not None:
            for k in ("evidence", "safety_note", "skill_path", "skill_url"):
                entry.pop(k, None)
            if entry.get("p90_certified"):
                srec_tags = set(srec.get("tags", []))
                if srec_tags and isinstance(entry.get("tags"), list):
                    own_tags = [t for t in entry["tags"] if t not in srec_tags]
                    if own_tags:
                        entry["tags"] = own_tags
                    else:
                        entry.pop("tags", None)
                if entry.get("status") == "fulfilled":
                    entry.pop("status", None)
                if entry.get("tested") is True:
                    entry.pop("tested", None)
                if entry.get("security_scanned") == srec.get("security_scanned"):
                    entry.pop("security_scanned", None)
        if entry.get("scope") == entry.get("title"):
            entry.pop("scope", None)
        if entry.get("official") is True:
            entry.pop("official", None)
        if entry.get("lfm3_head") == "LFM3-1.7B":
            entry.pop("lfm3_head", None)
        if entry.get("preferred_script_lang") == "rust":
            entry.pop("preferred_script_lang", None)
        for k in ("external_repo", "fulfilled_by_skill", "skill_path", "skill_url", "evidence"):
            if k in entry and entry[k] is None:
                entry.pop(k, None)
        compact_skills.append(entry)
    return {**catalog, "skills": compact_skills}


def hydrate_catalog(catalog: dict[str, Any]) -> dict[str, Any]:
    """Restore deduplicated per-skill fields and defaults on task rows from monorepo_skills in O(N)."""
    by_id = {s["id"]: s for s in catalog.get("monorepo_skills", []) if isinstance(s, dict) and s.get("id")}
    for entry in catalog.get("skills", []):
        if "scope" not in entry:
            entry["scope"] = entry.get("title", entry.get("id", ""))
        if "official" not in entry:
            entry["official"] = True
        if "lfm3_head" not in entry:
            entry["lfm3_head"] = "LFM3-1.7B"
        if "preferred_script_lang" not in entry:
            entry["preferred_script_lang"] = "rust"
        if "external_repo" not in entry:
            entry["external_repo"] = None
        if "fulfilled_by_skill" not in entry:
            entry["fulfilled_by_skill"] = None
        sid = entry.get("fulfilled_by_skill") or (entry.get("id") if entry.get("status") == "draft" else None)
        srec = by_id.get(sid) if sid else None
        if entry.get("p90_certified"):
            if "status" not in entry:
                entry["status"] = "fulfilled"
            if "tested" not in entry:
                entry["tested"] = True
        if srec is not None:
            if "evidence" not in entry:
                entry["evidence"] = srec.get("evidence")
            if "skill_path" not in entry:
                entry["skill_path"] = srec.get("skill_path")
            if "skill_url" not in entry:
                entry["skill_url"] = srec.get("skill_url")
            if "security_scanned" not in entry:
                entry["security_scanned"] = srec.get("security_scanned", False)
            if entry.get("p90_certified"):
                if "safety_note" not in entry and "safety_note" in srec:
                    entry["safety_note"] = srec["safety_note"]
                srec_tags = srec.get("tags", [])
                if srec_tags:
                    entry["tags"] = sorted(set(entry.get("tags", [])) | set(srec_tags))
        else:
            for k in ("skill_path", "skill_url", "evidence"):
                if k not in entry:
                    entry[k] = None
        if "tags" not in entry:
            entry["tags"] = []
    return catalog


def _catalog_cache_fresh(root: Path, catalog_path: Path) -> bool:
    if not catalog_path.is_file():
        return False
    try:
        cat_mtime = catalog_path.stat().st_mtime
        for rel in ("registry/tasks.json", "registry/domains", "skills", "results"):
            p = root / rel
            if not p.exists():
                continue
            if p.stat().st_mtime > cat_mtime:
                return False
            if p.is_dir() and rel == "registry/domains":
                for child in p.glob("*.json"):
                    if child.stat().st_mtime > cat_mtime:
                        return False
    except OSError:
        return False
    return True


def _parse_valid_preprocessors_field(raw_obj: dict[str, Any]) -> list[str] | None:
    """Validate declared preprocessors strictly against schema rules; return None on any invalid/unsupported declaration."""
    from p90.schema import BUILTIN_PREPROCESSORS

    if "preprocessor" in raw_obj:
        return None
    if "preprocessors" not in raw_obj:
        return []
    pre = raw_obj["preprocessors"]
    if not isinstance(pre, list):
        return None
    seen: set[str] = set()
    out: list[str] = []
    for item in pre:
        if not isinstance(item, str) or item not in BUILTIN_PREPROCESSORS or item in seen:
            return None
        seen.add(item)
        out.append(item)
    return out


def _current_skill_preprocessors_map(base: Path) -> dict[str, list[str]] | None:
    """Return skill_id -> ordered preprocessors list from current disk manifests, or None on read/parse/schema error."""
    skills_dir = base / "skills"
    if not skills_dir.is_dir():
        return {}
    out: dict[str, list[str]] = {}
    for mf in skills_dir.glob("*/manifest.json"):
        try:
            raw = json.loads(mf.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(raw, dict):
            return None
        parsed = _parse_valid_preprocessors_field(raw)
        if parsed is None:
            return None
        if parsed:
            out[mf.parent.name] = parsed
    return out


def _catalog_preprocessors_match_disk(base: Path, loaded_skills: list[Any]) -> bool:
    """Verify every skill's top-level AND nested evidence preprocessors in cached catalog agree with each other and disk."""
    disk_map = _current_skill_preprocessors_map(base)
    if disk_map is None:
        return False
    cat_map: dict[str, list[str]] = {}
    for s in loaded_skills:
        if not isinstance(s, dict):
            return False
        sid = s.get("id")
        if not isinstance(sid, str):
            continue
        has_top = "preprocessors" in s
        top_parsed: list[str] | None = None
        if has_top:
            top_parsed = _parse_valid_preprocessors_field({"preprocessors": s["preprocessors"]})
            if top_parsed is None:
                return False
        ev = s.get("evidence")
        has_ev = isinstance(ev, dict) and "preprocessors" in ev
        ev_parsed: list[str] | None = None
        if has_ev:
            ev_parsed = _parse_valid_preprocessors_field({"preprocessors": ev["preprocessors"]})
            if ev_parsed is None:
                return False
        if has_top and has_ev and top_parsed != ev_parsed:
            return False
        eff = top_parsed if has_top else (ev_parsed if has_ev else [])
        if eff:
            cat_map[sid] = eff
    return cat_map == disk_map


def load_fast_catalog(root: Path | None = None, *, rebuild: bool = False) -> dict[str, Any]:
    """Load and hydrate site/catalog.json when fresh, falling back to build_catalog(root)."""
    base = root or repo_root()
    cat_path = base / "site" / "catalog.json"
    if not rebuild and _catalog_cache_fresh(base, cat_path):
        try:
            cur_preproc_sha = _current_builtin_preprocessor_sha256()
            loaded = json.loads(cat_path.read_text(encoding="utf-8"))
            if (
                isinstance(loaded, dict)
                and isinstance(loaded.get("skills"), list)
                and "stats" in loaded
            ):
                has_preproc_key = "builtin_preprocessor_sha256" in loaded
                rec_preproc_sha = loaded.get("builtin_preprocessor_sha256")
                uses_preproc = any(
                    isinstance(s, dict)
                    and (
                        s.get("preprocessors")
                        or (isinstance(s.get("evidence"), dict) and s["evidence"].get("preprocessors"))
                    )
                    for s in loaded["skills"]
                )
                preproc_ok = (
                    isinstance(cur_preproc_sha, str)
                    and len(cur_preproc_sha) == 64
                    and _catalog_preprocessors_match_disk(base, loaded["skills"])
                    and (
                        rec_preproc_sha == cur_preproc_sha
                        or (not has_preproc_key and not uses_preproc)
                    )
                )
                if preproc_ok:
                    return hydrate_catalog(loaded)
        except (OSError, ValueError):
            pass
    return build_catalog(base)


def fetch_remote_catalog(url: str = DEFAULT_REMOTE_CATALOG_URL, timeout: int = 15) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "project-90-cli"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return hydrate_catalog(json.loads(resp.read().decode("utf-8")))
    except (urllib.error.HTTPError, urllib.error.URLError) as exc:
        raise RuntimeError(f"Could not fetch remote P90 catalog from {url}: {exc}") from exc


def _tokenize(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9]+", text.lower()) if len(tok) >= 2}


def search_catalog(
    catalog: dict[str, Any],
    query: str,
    *,
    certified_only: bool = False,
    domain: str | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Rank P90 canonical tasks by relevance; fulfilled P90 Certified matches get top priority."""
    hydrate_catalog(catalog)
    q = query.strip().lower()
    q_tokens = _tokenize(q)
    scored: list[tuple[float, dict[str, Any]]] = []

    for item in catalog.get("skills", []):
        if certified_only and not item.get("p90_certified"):
            continue
        if domain and item.get("domain") != domain:
            continue

        if not q:
            base_score = 10.0 if item.get("p90_certified") else 1.0
            scored.append((base_score, item))
            continue

        id_text = item.get("id", "").lower()
        title_text = item.get("title", "").lower()
        scope_text = str(item.get("scope", "")).lower()
        domain_text = item.get("domain", "").lower()
        tags_text = " ".join(item.get("tags", [])).lower()
        checker_text = item.get("checker", "").lower()

        score = 0.0
        if q == id_text:
            score += 100.0
        elif q in id_text:
            score += 40.0
        if q in title_text:
            score += 30.0
        if q in scope_text:
            score += 25.0
        if q in tags_text:
            score += 25.0

        id_tokens = _tokenize(id_text.replace("-", " "))
        title_tokens = _tokenize(title_text)
        scope_tokens = _tokenize(scope_text)
        tag_tokens = _tokenize(tags_text)
        other_tokens = _tokenize(f"{domain_text} {checker_text}")

        for tok in q_tokens:
            stem = tok[:-1] if len(tok) >= 4 and tok.endswith("s") else tok
            if tok in id_tokens or stem in id_tokens:
                score += 14.0
            if tok in tag_tokens or stem in tag_tokens:
                score += 12.0
            if tok in title_tokens or stem in title_tokens:
                score += 9.0
            if tok in scope_tokens or stem in scope_tokens:
                score += 7.0
            if tok in other_tokens or stem in other_tokens:
                score += 4.0
            if len(tok) >= 4:
                if any(
                    t.startswith(stem) or (len(t) >= 5 and stem.startswith(t))
                    for t in (id_tokens | tag_tokens | title_tokens | scope_tokens)
                    if len(t) >= 4
                ):
                    score += 5.0

        if score > 0:
            if item.get("p90_certified"):
                score += 8.0
            scored.append((score, item))

    scored.sort(key=lambda pair: (-pair[0], 0 if pair[1].get("p90_certified") else 1, pair[1]["id"]))
    return [{**item, "_score": round(sc, 2)} for sc, item in scored[:limit]]


def report_to_dict(report: CertificationReport) -> dict[str, Any]:
    out = asdict(report)
    if out["decision_model"] is None:  # a skill without a decision model keeps its report as before
        del out["decision_model"]
    return out
