"""Behavioral honesty audit for Project 90 skill scripts.

`p90 audit-honesty` runs the strict security scan on each skill and flags scripts that
name eval data. Every finding carries a FIX line a contributor can act on.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from p90.schema import SkillSpec, load_skill, repo_root, resolve_skill_dir
from p90.security import ScanReport, scan_path

# A skill script never names its eval data: cases reach it only through --input and --case.
_EVAL_REF_RE = re.compile(r"heldout|\bevals\b|\.jsonl\b", re.I)

FIXES: dict[str, str] = {
    "HONESTY_SPEC_INVALID": "Fix manifest.json: runtime_reads_input is a boolean, grading_mode is 'exact' or 'rubric', "
    "and honesty_probe_inputs holds two distinct schema-valid inputs.",
    "HONESTY_SECURITY_BLOCKED": "Run `p90 scan skills/<skill>` and clear its findings.",
    "HONESTY_SCRIPT_READS_EVALS": "Remove every reference to evals/ and .jsonl files from scripts/; "
    "a script gets its case only through --input and --case.",
}


@dataclass(frozen=True)
class HonestyFinding:
    code: str
    severity: str
    message: str
    file: str
    line: int | None = None
    fix: str = field(default="")

    def __post_init__(self) -> None:
        if not self.fix:
            object.__setattr__(self, "fix", FIXES.get(self.code, "See the message above."))

    @property
    def blocking(self) -> bool:
        return self.severity != "info"


@dataclass(frozen=True)
class HonestyReport:
    skill_id: str
    findings: tuple[HonestyFinding, ...]
    runtime_reads_input: bool = False

    @property
    def passed(self) -> bool:
        return not any(f.blocking for f in self.findings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "passed": self.passed,
            "runtime_reads_input": self.runtime_reads_input,
            "findings": [asdict(f) for f in self.findings],
        }


def _scan_eval_references(spec: SkillSpec) -> list[HonestyFinding]:
    """Flag any file under scripts/ that names eval data, whatever its language."""
    scripts_dir = spec.skill_dir / "scripts"
    if not scripts_dir.is_dir():
        return []
    findings = []
    for path in sorted(p for p in scripts_dir.rglob("*") if p.is_file() and not p.is_symlink()):
        rel = str(path.relative_to(spec.skill_dir))
        for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
            if (m := _EVAL_REF_RE.search(line)) is not None:
                findings.append(HonestyFinding("HONESTY_SCRIPT_READS_EVALS", "critical", f"Script names eval data ({m.group(0)!r})", rel, lineno))
                break
    return findings


def audit_skill_honesty(skill_id: str, root: Path | None = None, *, security_report: ScanReport | None = None) -> HonestyReport:
    """Audit one skill: manifest contract, eval references in scripts/, and the strict security scan."""
    base = root or repo_root()
    try:
        skill_dir = resolve_skill_dir(base, skill_id)
        spec = load_skill(skill_id, base, require_files=True)
    except (ValueError, FileNotFoundError) as exc:
        return HonestyReport(skill_id, (HonestyFinding("HONESTY_SPEC_INVALID", "critical", str(exc), "manifest.json"),))
    findings = _scan_eval_references(spec)
    sec = security_report if security_report is not None else scan_path(skill_dir, strict=True)
    if not sec.passed:
        findings += [HonestyFinding("HONESTY_SECURITY_BLOCKED", f.severity, f"[{f.code}] {f.message}", f.file, f.line) for f in sec.findings]
    return HonestyReport(skill_id, tuple(findings), spec.runtime_reads_input)
