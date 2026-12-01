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
import dataclasses
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from p90.schema import SkillSpec, load_jsonl, load_skill, parse_strict_json, repo_root, resolve_skill_dir
from p90.security import ScanReport, scan_path

# A skill script never names its eval data: cases reach it only through --input and --case.
# Tripwire only: staging, not this text match, keeps scripts away from eval files.
_EVAL_REF_RE = re.compile(r"heldout|\bevals\b|\.jsonl\b", re.I)
# Held-out copy scan (AGENTS.md rule 6). Answers match verbatim after folding case and whitespace,
# word-bounded; input text matches as runs of words, so punctuation and line breaks do not hide it;
# runtime probes catch reworded leaks in checker output. A string that also occurs in dev data is
# not held-out-specific. Short answers are vocabulary (`workflows`, a date), and a short input line
# alone carries no answer (`import json` in a diff), so those count only as a table row: held-out
# input text with that same case's answer on its line or the next two lines (the few-shot layout
# `input` then `Answer: label`). A held-out input line of six or more words counts on its own.
# Input text shared by two or more held-out cases is form text, so it never counts.
_COPY_MIN_ANSWER = 10      # letters and digits in an answer that counts alone (two or more words)
_COPY_MIN_TOKEN = 16       # letters and digits in a one-word answer that counts alone (an ID)
_COPY_MIN_ROW_INPUT = 10   # letters and digits in input text that keys a table row
_COPY_RUN_WORDS = 6        # a run of this many held-out input words keys a row; a line this long counts alone
_COPY_ROW_SPAN = 2         # lines after the key that may hold its answer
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


def _words(text: str) -> list[str]:
    """Folded words: runs of letters and digits, so punctuation, spacing and line breaks drop out."""
    return re.findall(r"[^\W_]+", text.casefold())


def _word_runs(words: list[str], n: int) -> set[tuple[str, ...]]:
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


@dataclass(frozen=True)
class _CaseNeedles:
    alone: tuple[tuple[str, str], ...]          # (kind, folded) answers that flag on their own
    keys: frozenset[tuple[str, ...]]            # held-out input word runs that key a table row
    lines: tuple[tuple[str, ...], ...]          # held-out input lines long enough to flag on their own
    answers: tuple[tuple[str, ...], ...]        # answers, as words, that complete a row


def _heldout_needles(heldout: list[dict[str, Any]], dev: list[dict[str, Any]]) -> list[_CaseNeedles]:
    dev_texts = [text for case in dev for _, text in _case_strings(case)]
    dev_blob = "\n".join(_fold_ws(text) for text in dev_texts)
    dev_words = "\n".join(" " + " ".join(_words(text)) + " " for text in dev_texts)
    dev_runs: set[tuple[str, ...]] = set()
    for text in dev_texts:
        dev_runs |= _word_runs(_words(text), _COPY_RUN_WORDS)
    out: list[_CaseNeedles] = []
    for case in heldout:
        alone: dict[str, str] = {}
        keys: set[tuple[str, ...]] = set()
        lines: dict[tuple[str, ...], None] = {}
        answers: dict[tuple[str, ...], None] = {}
        structured = any(_is_structured(case.get(k)) for k in ("expected", "reference_output"))
        for kind, text in _case_strings(case):
            folded = _fold_ws(text)
            n_alnum = len(_fold_alnum(text))
            words = _words(text)
            if not folded or n_alnum == 0 or not words:
                continue
            if kind == "expected answer":
                # A label shared with dev still completes a row keyed by held-out input. A leaf of a
                # structured answer does only when it is not dev text: `0.00` or a form name is vocabulary.
                if not structured or folded not in dev_blob:
                    answers[tuple(words)] = None
                if folded not in dev_blob and ((n_alnum >= _COPY_MIN_ANSWER and _alnum_runs(text) >= 2) or n_alnum >= _COPY_MIN_TOKEN):
                    alone.setdefault(folded, kind)
                continue
            if len(words) < _COPY_RUN_WORDS:
                # A short input line keys a row whole, as long as it is not dev text.
                if n_alnum >= _COPY_MIN_ROW_INPUT and f" {' '.join(words)} " not in dev_words:
                    keys.add(tuple(words))
                continue
            keys |= {run for run in _word_runs(words, _COPY_RUN_WORDS) if len("".join(run)) >= _COPY_MIN_ROW_INPUT} - dev_runs
            if "\n" not in text.strip() and f" {' '.join(words)} " not in dev_words:
                lines[tuple(words)] = None
        out.append(_CaseNeedles(tuple((k, f) for f, k in alone.items()), frozenset(keys), tuple(lines), tuple(answers)))
    # Input text that recurs across held-out cases is form text (a box label, a diff header), not a case.
    seen: dict[tuple[str, ...], int] = {}
    for needles in out:
        for run in needles.keys | set(needles.lines):
            seen[run] = seen.get(run, 0) + 1
    return [
        dataclasses.replace(n, keys=frozenset(k for k in n.keys if seen[k] == 1), lines=tuple(ln for ln in n.lines if seen[ln] == 1))
        for n in out
    ]


def _is_structured(val: Any) -> bool:
    if isinstance(val, str):
        ok, val = parse_strict_json(val)
        if not ok:
            return False
    return isinstance(val, (dict, list))


def _run_index(words: list[str], wanted: set[tuple[str, ...]]) -> dict[tuple[str, ...], list[int]]:
    """Start positions in `words` of every wanted word run."""
    idx: dict[tuple[str, ...], list[int]] = {}
    for n in {len(w) for w in wanted}:
        for i in range(len(words) - n + 1):
            if (run := tuple(words[i : i + n])) in wanted:
                idx.setdefault(run, []).append(i)
    return idx


def _copied_case(
    lines: list[str], blob: str, needles: _CaseNeedles, words: list[str], line_of: list[int], idx: dict[tuple[str, ...], list[int]],
) -> tuple[str, int] | None:
    for kind, folded in needles.alone:
        if folded in blob:
            line_no = next((n for n, ln in enumerate(lines, start=1) if _bounded_in(folded, ln)), None)
            if line_no is not None:
                return kind, line_no
    for line in needles.lines:
        for pos in idx.get(line[:_COPY_RUN_WORDS], ()):
            if tuple(words[pos : pos + len(line)]) == line:
                return "input line", line_of[pos]
    matches = [(pos, len(key)) for key in needles.keys for pos in idx.get(key, ())]
    if not matches or not needles.answers:
        return None
    covered = {q for pos, n in matches for q in range(pos, pos + n)}
    for pos, n in sorted(matches):
        first, last = line_of[pos], line_of[pos + n - 1] + _COPY_ROW_SPAN
        # The answer sits on the key's lines or just below them, outside the copied input words:
        # `| input | answer |`, `"input": "answer"`, or `input` then `Answer: label`.
        lo = pos
        while lo > 0 and line_of[lo - 1] >= first:
            lo -= 1
        hi = pos + n
        while hi < len(words) and line_of[hi] <= last:
            hi += 1
        for ans in needles.answers:
            k = len(ans)
            for q in range(lo, hi - k + 1):
                if tuple(words[q : q + k]) == ans and not covered.intersection(range(q, q + k)):
                    return "input line and its answer", first
    return None


def _scan_heldout_copies(spec: SkillSpec, heldout: list[dict[str, Any]], dev: list[dict[str, Any]]) -> list[HonestyFinding]:
    """Flag any skill file outside evals/ that repeats a held-out answer or held-out input text (AGENTS.md rule 6).

    Findings name the case index and file, never the held-out text.
    """
    per_case = _heldout_needles(heldout, dev)
    wanted = {run for needles in per_case for run in needles.keys} | {line[:_COPY_RUN_WORDS] for needles in per_case for line in needles.lines}
    evals_dir = spec.skill_dir / "evals"
    findings: list[HonestyFinding] = []
    for path in sorted(p for p in spec.skill_dir.rglob("*") if p.is_file() and not p.is_symlink()):
        if evals_dir in path.parents or path.stat().st_size > _COPY_MAX_FILE_BYTES:
            continue
        raw_lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        lines = [_fold_ws(ln) for ln in raw_lines]
        blob = "\n".join(lines)
        words: list[str] = []
        line_of: list[int] = []
        for n, ln in enumerate(raw_lines, start=1):
            ln_words = _words(ln)
            words += ln_words
            line_of += [n] * len(ln_words)
        index = _run_index(words, wanted)
        for idx, needles in enumerate(per_case):
            if (hit := _copied_case(lines, blob, needles, words, line_of, index)) is not None:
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
