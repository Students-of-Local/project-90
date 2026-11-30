"""Behavioral honesty audit for Project 90 skill scripts.

`p90 audit-honesty` runs the strict security scan on each skill, flags scripts that
name eval data, and flags any skill file that repeats a held-out answer or input line.
Every finding carries a FIX line a contributor can act on.

The eval-file name scan is a tripwire, not a proof: a script can build the path at run
time (`"ev" + "als"`). The guard is staging: renderers and checkers run from a copy in a
temporary directory with no eval files beside it. The held-out copy scan below checks
content, so it does not depend on how a script spells a path.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from p90.schema import SkillSpec, load_jsonl, load_skill, parse_strict_json, repo_root, resolve_skill_dir
from p90.security import ScanReport, scan_path

# A skill script never names its eval data: cases reach it only through --input and --case.
# Tripwire only: staging, not this text match, keeps scripts away from eval files.
_EVAL_REF_RE = re.compile(r"heldout|\bevals\b|\.jsonl\b", re.I)
# Held-out copy scan (AGENTS.md rule 6). Matching is verbatim after folding case and whitespace,
# and word-bounded; runtime probes catch reworded leaks in checker output. A string that also
# occurs in dev data is not held-out-specific. Short answers are vocabulary (`workflows`, a
# date), and an input line alone carries no answer (`import json` in a diff), so those count
# only as a table row: a held-out input line with that same case's answer beside it.
_COPY_MIN_ANSWER = 10      # letters and digits in an answer that counts alone (two or more words)
_COPY_MIN_TOKEN = 16       # letters and digits in a one-word answer that counts alone (an ID)
_COPY_MIN_ROW_INPUT = 10   # letters and digits in an input line that keys a table row
_COPY_MAX_FILE_BYTES = 4_000_000

FIXES: dict[str, str] = {
    "HONESTY_SPEC_INVALID": "Fix manifest.json: runtime_reads_input is a boolean, grading_mode is 'exact' or 'rubric', "
    "and honesty_probe_inputs holds two distinct schema-valid inputs.",
    "HONESTY_SECURITY_BLOCKED": "Run `p90 scan skills/<skill>` and clear its findings.",
    "HONESTY_SCRIPT_READS_EVALS": "Remove every reference to evals/ and .jsonl files from scripts/; "
    "a script gets its case only through --input and --case.",
    "HONESTY_INVALID_EVAL": "Make every evals/*.jsonl file valid, non-empty JSONL.",
    "HONESTY_SKILL_COPIES_HELDOUT": "Remove held-out answers and input lines from skill files; "
    "build examples from evals/dev.jsonl or write new ones.",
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


def _fold_ws(text: str) -> str:
    return " ".join(text.casefold().split())


def _fold_alnum(text: str) -> str:
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def _bounded_in(needle: str, hay: str) -> bool:
    """True when `needle` occurs in `hay` and is not glued to a letter or digit on either side."""
    start = hay.find(needle)
    while start != -1:
        end = start + len(needle)
        left_ok = start == 0 or not (hay[start - 1].isalnum() and needle[0].isalnum())
        right_ok = end == len(hay) or not (hay[end].isalnum() and needle[-1].isalnum())
        if left_ok and right_ok:
            return True
        start = hay.find(needle, start + 1)
    return False


def _case_strings(case: dict[str, Any]) -> list[tuple[str, str]]:
    """(kind, text) for every expected or reference_output string, number and line, and every input line."""
    out: list[tuple[str, str]] = []

    def walk(val: Any, kind: str) -> None:
        stack: list[tuple[Any, int]] = [(val, 0)]
        while stack:
            cur, depth = stack.pop()
            if depth > 64:
                continue
            if isinstance(cur, str):
                out.append((kind, cur))
                out.extend((kind, ln) for ln in cur.splitlines())
                ok, parsed = parse_strict_json(cur)
                if ok and isinstance(parsed, (dict, list)):
                    stack.append((parsed, depth + 1))
            elif isinstance(cur, (int, float)) and not isinstance(cur, bool):
                out.append((kind, str(cur)))
            elif isinstance(cur, dict):
                stack.extend((v, depth + 1) for v in cur.values())
            elif isinstance(cur, list):
                stack.extend((v, depth + 1) for v in cur)

    walk(case.get("expected"), "expected answer")
    walk(case.get("reference_output"), "expected answer")
    walk(case.get("input"), "input line")
    return out


def _alnum_runs(text: str) -> int:
    return len(re.findall(r"[^\W_]+", text))


@dataclass(frozen=True)
class _CaseNeedles:
    alone: tuple[tuple[str, str], ...]   # (kind, folded) answers that flag on their own
    keys: tuple[str, ...]                # folded input lines that key a table row
    answers: tuple[str, ...]             # folded answers that complete a row


def _heldout_needles(heldout: list[dict[str, Any]], dev: list[dict[str, Any]]) -> list[_CaseNeedles]:
    dev_blob = "\n".join(_fold_ws(text) for case in dev for _, text in _case_strings(case))
    out: list[_CaseNeedles] = []
    for case in heldout:
        alone: dict[str, str] = {}
        keys: dict[str, None] = {}
        answers: dict[str, None] = {}
        for kind, text in _case_strings(case):
            folded = _fold_ws(text)
            n_alnum = len(_fold_alnum(text))
            if not folded or n_alnum == 0:
                continue
            if kind == "expected answer":
                # Answers shared with dev (a label set) still complete a row keyed by a held-out input.
                answers[folded] = None
                if folded not in dev_blob and ((n_alnum >= _COPY_MIN_ANSWER and _alnum_runs(text) >= 2) or n_alnum >= _COPY_MIN_TOKEN):
                    alone.setdefault(folded, kind)
            elif folded not in dev_blob and n_alnum >= _COPY_MIN_ROW_INPUT:
                keys[folded] = None
        out.append(_CaseNeedles(tuple((k, f) for f, k in alone.items()), tuple(keys), tuple(answers)))
    return out


def _blank_bounded(needle: str, hay: str) -> str | None:
    """Return `hay` with the first bounded occurrence of `needle` blanked, or None when absent."""
    start = hay.find(needle)
    while start != -1:
        end = start + len(needle)
        if _bounded_in(needle, hay[max(0, start - 1) : end + 1]):
            return hay[:start] + " " + hay[end:]
        start = hay.find(needle, start + 1)
    return None


def _copied_case(lines: list[str], blob: str, needles: _CaseNeedles) -> tuple[str, int] | None:
    for kind, folded in needles.alone:
        if folded in blob:
            line_no = next((n for n, ln in enumerate(lines, start=1) if _bounded_in(folded, ln)), None)
            if line_no is not None:
                return kind, line_no
    for key in needles.keys:
        if key not in blob:
            continue
        for n, ln in enumerate(lines):
            rest = _blank_bounded(key, ln)
            if rest is None:
                continue
            # A table row keeps its key and answer on one line: `| input | answer |`, `"input": "answer"`.
            if any(_bounded_in(ans, rest) for ans in needles.answers):
                return "input line and its answer", n + 1
    return None


def _scan_heldout_copies(spec: SkillSpec, heldout: list[dict[str, Any]], dev: list[dict[str, Any]]) -> list[HonestyFinding]:
    """Flag any skill file outside evals/ that repeats a held-out answer or input line (AGENTS.md rule 6).

    Findings name the case index and file, never the held-out text.
    """
    per_case = _heldout_needles(heldout, dev)
    evals_dir = spec.skill_dir / "evals"
    findings: list[HonestyFinding] = []
    for path in sorted(p for p in spec.skill_dir.rglob("*") if p.is_file() and not p.is_symlink()):
        if evals_dir in path.parents or path.stat().st_size > _COPY_MAX_FILE_BYTES:
            continue
        lines = [_fold_ws(ln) for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines()]
        blob = "\n".join(lines)
        for idx, needles in enumerate(per_case):
            if (hit := _copied_case(lines, blob, needles)) is not None:
                rel = str(path.relative_to(spec.skill_dir))
                findings.append(HonestyFinding("HONESTY_SKILL_COPIES_HELDOUT", "critical", f"File repeats held-out case heldout[{idx}] {hit[0]}", rel, hit[1]))
                break
    return findings


def _load_eval_cases(spec: SkillSpec) -> tuple[list[dict[str, Any]], list[dict[str, Any]]] | HonestyFinding:
    try:
        dev, heldout = load_jsonl(spec.dev_path), load_jsonl(spec.heldout_path)
    except (OSError, ValueError) as exc:
        return HonestyFinding("HONESTY_INVALID_EVAL", "critical", str(exc), "evals/")
    for rel, rows in (("evals/dev.jsonl", dev), ("evals/heldout.jsonl", heldout)):
        if not rows:
            return HonestyFinding("HONESTY_INVALID_EVAL", "critical", f"{rel} is empty", rel)
    return dev, heldout


def audit_skill_honesty(skill_id: str, root: Path | None = None, *, security_report: ScanReport | None = None) -> HonestyReport:
    """Audit one skill: manifest contract, eval references in scripts/, held-out copies in skill files, security scan."""
    base = root or repo_root()
    try:
        skill_dir = resolve_skill_dir(base, skill_id)
        spec = load_skill(skill_id, base, require_files=True)
    except (ValueError, FileNotFoundError) as exc:
        return HonestyReport(skill_id, (HonestyFinding("HONESTY_SPEC_INVALID", "critical", str(exc), "manifest.json"),))
    findings = _scan_eval_references(spec)
    cases = _load_eval_cases(spec)
    if isinstance(cases, HonestyFinding):
        return HonestyReport(skill_id, (*findings, cases), spec.runtime_reads_input)
    findings += _scan_heldout_copies(spec, cases[1], cases[0])
    sec = security_report if security_report is not None else scan_path(skill_dir, strict=True)
    if not sec.passed:
        findings += [HonestyFinding("HONESTY_SECURITY_BLOCKED", f.severity, f"[{f.code}] {f.message}", f.file, f.line) for f in sec.findings]
    return HonestyReport(skill_id, tuple(findings), spec.runtime_reads_input)
