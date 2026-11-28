"""Searchable P90 catalog, P90 Certification gate, and static site generator."""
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

DEFAULT_REMOTE_CATALOG_URL = (
    "https://raw.githubusercontent.com/Students-of-Local/project-90/main/site/catalog.json"
)
MIN_CERT_SEEDS = 3
MIN_CERT_TRIALS = MIN_HELDOUT_CASES * MIN_CERT_SEEDS

CERTIFICATION_DISCLAIMER = (
    "P90 Certified means this skill passed the strenuous Project 90 zero-failure reliability bar "
    "(0 failures on blind held-out evals across >=3 seeds on a <=3B toaster-class model). "
    "P90 Certification does NOT certify security or safety. Official skills hosted inside "
    "Students-of-Local/project-90 are authored and vetted by us; third-party skills bearing a "
    "P90 Certified badge are NOT vetted or audited for safety by Students of Local."
)


@dataclass(frozen=True)
class CertificationReport:
    skill_id: str
    certified: bool
    official: bool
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


def evaluate_certification(skill_id: str, root: Path | None = None, *, official: bool = True) -> CertificationReport:
    """Strictly verify whether a skill meets the P90 Certified 0-failure <=3B bar."""
    base = root or repo_root()
    reasons: list[str] = []

    val_errors = validate_skill(skill_id, base)
    reasons.extend(val_errors)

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
        "Official Students-of-Local/project-90 skill (first-party authored and vetted)."
        if official
        else "Third-party skill: P90 Certified covers <=3B zero-failure reliability ONLY — NOT vetted for security/safety by Students of Local."
    )
    badge = (
        f"[![P90 Certified — 0 failures <=3B](https://img.shields.io/badge/P90-Certified%200--Fail%20%E2%89%A43B-0d9488)]"
        f"(https://github.com/Students-of-Local/project-90/blob/main/CERTIFICATION.md)"
        if certified
        else ""
    )

    return CertificationReport(
        skill_id=skill_id,
        certified=certified,
        official=official,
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
    """Build the complete searchable P90 catalog JSON from registry + skills + verified results."""
    base = root or repo_root()
    registry = json.loads((base / "registry" / "tasks.json").read_text(encoding="utf-8"))
    built_ids = set(discover_skills(base))

    entries: list[dict[str, Any]] = []
    certified_count = 0
    total_blind_trials = 0
    total_blind_failures = 0

    for task in registry.get("tasks", []):
        tid = task["id"]
        entry: dict[str, Any] = {
            "id": tid,
            "title": task["title"],
            "domain": task["domain"],
            "priority": task["priority"],
            "checker": task.get("checker", ""),
            "status": task.get("status", "planned"),
            "official": True,
            "first_party_safe": task.get("status") != "external",
            "p90_certified": False,
            "scope": task.get("scope", task["title"]),
            "tags": task.get("tags", []),
            "external_repo": task.get("repo"),
            "skill_path": f"skills/{tid}/SKILL.md" if tid in built_ids else None,
            "evidence": None,
        }

        if tid in built_ids:
            spec = load_skill(tid, base)
            m = spec.manifest
            entry["title"] = m.get("title", entry["title"])
            entry["scope"] = m.get("scope", entry["scope"])
            entry["tags"] = sorted(set(entry["tags"]) | set(m.get("tags", [])))
            entry["version"] = m.get("version", "0.1.0")
            entry["max_params_b"] = m.get("max_params_b", MAX_TOASTER_PARAMS_B)
            entry["skill_lines"] = len(spec.skill_md_path.read_text(encoding="utf-8").splitlines())
            entry["dev_cases"] = len(load_jsonl(spec.dev_path))
            entry["heldout_cases"] = len(load_jsonl(spec.heldout_path))
            entry["has_renderer"] = bool(m.get("renderer"))

            cert = evaluate_certification(tid, base, official=True)
            entry["p90_certified"] = cert.certified
            entry["status"] = "certified" if cert.certified else "draft"
            entry["badge_markdown"] = cert.badge_markdown
            entry["safety_note"] = cert.safety_note
            if cert.distilled_total is not None:
                entry["evidence"] = {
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
                    "bare_result_path": f"results/{tid}/heldout_bare.json",
                    "distilled_result_path": f"results/{tid}/heldout_distilled.json",
                }
                if cert.certified:
                    certified_count += 1
                    total_blind_trials += cert.distilled_total
                    total_blind_failures += cert.distilled_failures or 0

        entries.append(entry)

    # Sort certified official skills first, then by priority, then id
    entries.sort(key=lambda e: (0 if e["p90_certified"] else (1 if e["status"] == "draft" else 2), e["priority"], e["id"]))

    return {
        "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": "https://github.com/Students-of-Local/project-90",
        "hypothesis": registry.get("hypothesis", ""),
        "reference_student": registry.get("reference_student", ""),
        "max_params_b": MAX_TOASTER_PARAMS_B,
        "certification_policy": {
            "bar": f"0 failures across >= {MIN_CERT_TRIALS} blind held-out trials (>= {MIN_HELDOUT_CASES} cases x >= {MIN_CERT_SEEDS} seeds) on <= {MAX_TOASTER_PARAMS_B}B model, SKILL.md <= {MAX_SKILL_LINES} lines, >= {MIN_DEV_CASES} disjoint dev cases.",
            "disclaimer": CERTIFICATION_DISCLAIMER,
            "official_repo_guarantee": "All skills hosted in Students-of-Local/project-90 are authored and vetted by us for safety and reliability.",
            "third_party_policy": "External authors may earn and display P90 Certified for reliability only; Students of Local does NOT vet external skills for safety or security.",
        },
        "stats": {
            "total_tasks": len(entries),
            "certified_official": certified_count,
            "total_blind_trials": total_blind_trials,
            "total_blind_failures": total_blind_failures,
        },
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
    """Rank P90 skills by relevance to a repetitive task query; certified matches get a strong boost."""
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
            # Prefix match (e.g. "commits" -> "commit", "invoices" -> "invoice", "receipts" -> "receipt")
            if len(tok) >= 4:
                stem = tok[:-1] if tok.endswith("s") else tok
                if any(t.startswith(stem) or stem.startswith(t) for t in (id_tokens | tag_tokens | title_tokens | scope_tokens) if len(t) >= 4):
                    score += 5.0

        if score > 0:
            if item.get("p90_certified"):
                score += 8.0
            scored.append((score, item))

    scored.sort(key=lambda pair: (-pair[0], 0 if pair[1].get("p90_certified") else 1, pair[1]["id"]))
    return [{**item, "_score": round(sc, 2)} for sc, item in scored[:limit]]


def report_to_dict(report: CertificationReport) -> dict[str, Any]:
    return asdict(report)
