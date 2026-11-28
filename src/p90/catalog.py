"""Searchable P90 catalog, security-first P90 Certification gate, and static site data builder."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from p90.schema import (
    MAX_SKILL_LINES,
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
    "P90 Certified means this skill passed the strenuous Project 90 zero-failure reliability bar "
    "(0 failures on blind held-out evals across >=3 seeds on a <=3B toaster-class model). "
    "Skills merged into the Students-of-Local/project-90 monorepo ALSO pass Stage 1 deep static/AST "
    "security scanning, ClamAV virus scanning, and maintainer review before Stage 2 P vs NP verification. "
    "External third-party skills bearing a P90 Certified badge outside this monorepo are NOT safety-vetted by us."
)

CATALOG_LICENSE_NOTE = (
    "Models: Liquid AI LFM models are used under the LFM Open License v1.0 (not Apache 2.0): "
    "free for research and non-profit use, and for commercial use only below US$10M annual revenue. "
    "See the license. Repository code: MIT."
)

LFM_OPEN_LICENSE_1_0_SHA256 = "4d28ca14dedc0b3d0fcc2b3339f0e79931faa33874f3d24f522183a8fc70068c"
LFM_OPEN_LICENSE_1_0_URL = "https://www.liquid.ai/lfm-license"
LFM_OPEN_LICENSE_1_0_COMMERCIAL_TERMS = (
    "Commercial use is licensed only while the user's Legal Entity annual revenue is below US$10,000,000 "
    "(Section 5(a)-(b), Threshold defined as $10,000,000 or more). Qualified non-profit organizations may use "
    "it for non-commercial or research purposes without the threshold (Section 5(c)). Not legal advice; read the license."
)
LFM_LICENSE_VERIFIED_UTC = "2026-11-28T13:40:44Z"


def build_catalog_models() -> list[dict[str, Any]]:
    """Return structured per-model license metadata for models used in Project 90."""
    base_license = {
        "name": "LFM Open License",
        "version": "1.0",
        "url": LFM_OPEN_LICENSE_1_0_URL,
        "commercial_terms": LFM_OPEN_LICENSE_1_0_COMMERCIAL_TERMS,
    }
    return [
        {
            "id": "LiquidAI/LFM3-1.7B",
            "params_b": 1.73,
            "role": "reference_student",
            "within_toaster_cap": True,
            "id_on_hub": "LiquidAI/LFM3-1.7B",
            "canonical_url": "https://huggingface.co/LiquidAI/LFM3-1.7B",
            "license_file_sha256": LFM_OPEN_LICENSE_1_0_SHA256,
            "verified_utc": LFM_LICENSE_VERIFIED_UTC,
            "license": dict(base_license),
        },
        {
            "id": "LiquidAI/LFM2.5-8B-A1B",
            "params_b": 8.47,
            "role": "comparison",
            "within_toaster_cap": False,
            "id_on_hub": "LiquidAI/LFM2.5-8B-A1B",
            "canonical_url": "https://huggingface.co/LiquidAI/LFM2.5-8B-A1B",
            "license_file_sha256": LFM_OPEN_LICENSE_1_0_SHA256,
            "verified_utc": LFM_LICENSE_VERIFIED_UTC,
            "license": dict(base_license),
        },
        {
            "id": "LiquidAI/LFM2.5-24B-A2B",
            "params_b": 23.97,
            "role": "comparison",
            "within_toaster_cap": False,
            "id_on_hub": "LiquidAI/LFM2.5-24B-A2B",
            "canonical_url": "https://huggingface.co/LiquidAI/LFM2.5-24B-A2B",
            "license_file_sha256": LFM_OPEN_LICENSE_1_0_SHA256,
            "verified_utc": LFM_LICENSE_VERIFIED_UTC,
            "license": dict(base_license),
        },
    ]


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


def evaluate_certification(skill_id: str, root: Path | None = None, *, official: bool = True) -> CertificationReport:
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
    try:
        spec = load_skill(skill_id, base)
        raw_fulfills = spec.manifest.get("fulfills")
        if isinstance(raw_fulfills, list) and raw_fulfills:
            fulfills = [str(x) for x in raw_fulfills]
    except Exception:
        pass

    bare = _load_json_if_exists(base / "results" / skill_id / "heldout_bare.json")
    dist = _load_json_if_exists(base / "results" / skill_id / "heldout_distilled.json")

    if bare is None:
        reasons.append(f"{skill_id}: missing blind bare baseline results/{skill_id}/heldout_bare.json")
    if dist is None:
        reasons.append(f"{skill_id}: missing blind distilled results/{skill_id}/heldout_distilled.json")

    model_name: str | None = None
    params_b: float | None = None
    disk_gb: float | None = None
    bare_passed = bare_total = dist_passed = dist_total = dist_failures = None
    bare_rate = dist_rate = delta_pp = avg_attempts = avg_latency = median_tps = None

    if bare is not None:
        bs = bare.get("summary") or {}
        bare_passed = bs.get("passed")
        bare_total = bs.get("total")
        bare_rate = bs.get("pass_rate")

    if dist is not None:
        mi = dist.get("model") or {}
        model_name = mi.get("model")
        params_b = mi.get("parameter_count_b")
        disk_gb = mi.get("disk_size_gb")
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
        if isinstance(bare_rate, (int, float)) and isinstance(dist_rate, (int, float)):
            delta_pp = round(dist_rate - bare_rate, 2)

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
    )


def build_catalog(root: Path | None = None) -> dict[str, Any]:
    """Build the searchable P90 catalog JSON connecting all canonical tasks to monorepo skills."""
    base = root or repo_root()
    registry, raw_tasks = load_all_registry_tasks(base)
    built_ids = discover_skills(base)

    # First evaluate every built skill in the monorepo (supporting many-to-one fulfills!)
    skill_records: dict[str, dict[str, Any]] = {}
    task_to_skill: dict[str, str] = {}
    certified_skills_count = 0
    total_blind_trials = 0
    total_blind_failures = 0

    for sid in built_ids:
        spec = load_skill(sid, base)
        m = spec.manifest
        cert = evaluate_certification(sid, base, official=True)
        fulfills = cert.fulfills
        ev = None
        if cert.distilled_total is not None:
            ev = {
                "model": cert.model,
                "short_model": (cert.model or "").split("/")[-1],
                "parameter_count_b": cert.parameter_count_b,
                "disk_size_gb": cert.disk_size_gb,
                "bare_passed": cert.bare_passed,
                "bare_total": cert.bare_total,
                "bare_pass_rate": cert.bare_pass_rate,
                "distilled_passed": cert.distilled_passed,
                "distilled_total": cert.distilled_total,
                "distilled_failures": cert.distilled_failures,
                "distilled_pass_rate": cert.distilled_pass_rate,
                "delta_pp": cert.delta_pp,
                "avg_attempts": cert.avg_attempts,
                "avg_latency_ms": cert.avg_latency_ms,
                "median_tok_per_sec": cert.median_tok_per_sec,
                "bare_result_path": f"results/{sid}/heldout_bare.json",
                "distilled_result_path": f"results/{sid}/heldout_distilled.json",
                "cert_path": f"results/{sid}/p90-cert.json",
            }
        rec = {
            "id": sid,
            "title": m.get("title", sid),
            "domain": m.get("domain", ""),
            "version": m.get("version", "0.1.0"),
            "scope": m.get("scope", ""),
            "tags": sorted(set(m.get("tags", []))),
            "fulfills": fulfills,
            "p90_certified": cert.certified,
            "security_scanned": cert.security_passed,
            "skill_path": f"skills/{sid}/SKILL.md",
            "skill_url": f"{REPO_URL}/tree/main/skills/{sid}",
            "skill_lines": len(spec.skill_md_path.read_text(encoding="utf-8").splitlines()),
            "dev_cases": len(load_jsonl(spec.dev_path)),
            "heldout_cases": len(load_jsonl(spec.heldout_path)),
            "has_renderer": bool(m.get("renderer")),
            "badge_markdown": cert.badge_markdown,
            "safety_note": cert.safety_note,
            "evidence": ev,
        }
        skill_records[sid] = rec
        if cert.certified:
            certified_skills_count += 1
            if cert.distilled_total:
                total_blind_trials += cert.distilled_total
                total_blind_failures += cert.distilled_failures or 0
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

        entry: dict[str, Any] = {
            "id": tid,
            "title": task["title"],
            "domain": task["domain"],
            "checker": task.get("checker", ""),
            "lfm3_head": task.get("lfm3_head", "LFM3-1.7B"),
            "preferred_script_lang": task.get("preferred_script_lang", "rust"),
            "scope": task.get("scope", task["title"]),
            "tags": list(task.get("tags", [])),
            "status": "external" if is_external else "open",
            "official": not is_external,
            "p90_certified": False,
            "security_scanned": False,
            "fulfilled_by_skill": None,
            "skill_path": None,
            "skill_url": None,
            "external_repo": ext_repo,
            "evidence": None,
        }

        if linked_sid and linked_sid in skill_records:
            srec = skill_records[linked_sid]
            entry["status"] = "fulfilled"
            entry["p90_certified"] = True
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

        entries.append(entry)

    # Sort fulfilled P90 Certified tasks first, then draft, then external, then open
    order = {"fulfilled": 0, "draft": 1, "external": 2, "open": 3}
    entries.sort(key=lambda e: (order.get(e["status"], 9), e["domain"], e["id"]))

    total_tasks = len(entries)
    domains_summary: dict[str, dict[str, int]] = {}
    for e in entries:
        d = domains_summary.setdefault(e["domain"], {"total": 0, "fulfilled": 0})
        d["total"] += 1
        if e["p90_certified"]:
            d["fulfilled"] += 1

    return {
        "schema_version": "2.0",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": REPO_URL,
        "site": SITE_URL,
        "hypothesis": registry.get("hypothesis", ""),
        "reference_student": registry.get("reference_student", ""),
        "max_params_b": MAX_TOASTER_PARAMS_B,
        "license_note": CATALOG_LICENSE_NOTE,
        "models": build_catalog_models(),
        "certification_policy": {
            "stage_1_security": "Zero-execution hardened static/AST scan (p90 scan --strict) + ClamAV virus scan + human maintainer review BEFORE any skill code runs.",
            "stage_2_p_vs_np": f"Independent P vs NP verification: 0 failures across >= {MIN_CERT_TRIALS} blind held-out trials (>= {MIN_HELDOUT_CASES} cases x >= {MIN_CERT_SEEDS} seeds) on <= {MAX_TOASTER_PARAMS_B}B model, SKILL.md <= {MAX_SKILL_LINES} lines, >= {MIN_DEV_CASES} disjoint dev cases.",
            "disclaimer": CERTIFICATION_DISCLAIMER,
        },
        "stats": {
            "total_tasks": total_tasks,
            "tasks_fulfilled": fulfilled_tasks_count,
            "certified_skills": certified_skills_count,
            "coverage_pct": round((fulfilled_tasks_count / total_tasks) * 100.0, 2) if total_tasks else 0.0,
            "total_blind_trials": total_blind_trials,
            "total_blind_failures": total_blind_failures,
            "domains_count": len(domains_summary),
        },
        "domains": domains_summary,
        "monorepo_skills": list(skill_records.values()),
        "skills": entries,
    }


def fetch_remote_catalog(url: str = DEFAULT_REMOTE_CATALOG_URL, timeout: int = 15) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "project-90-cli"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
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
            if tok in id_tokens:
                score += 14.0
            if tok in tag_tokens:
                score += 12.0
            if tok in title_tokens:
                score += 9.0
            if tok in scope_tokens:
                score += 7.0
            if tok in other_tokens:
                score += 4.0
            if len(tok) >= 4:
                stem = tok[:-1] if tok.endswith("s") else tok
                if any(
                    t.startswith(stem) or stem.startswith(t)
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
    return asdict(report)
