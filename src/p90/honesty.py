"""Behavioral honesty audit for Project 90 skill scripts.

`p90 audit-honesty` scans each skill's scripts and runs its renderer and checker on probes.
It reports scripts that name eval data, need the case file, accept invalid input, ignore
their input, leak expected answers in runtime diagnostics, or grade without comparing.
Every finding carries a FIX line a contributor can act on.

The eval-file name scan is a tripwire, not a proof: a script can build the path at run
time (`"ev" + "als"`). The guard is staging: renderers and checkers run from a copy in a
temporary directory with no eval files beside it. The held-out copy scan below checks
content, so it does not depend on how a script spells a path.

What the leak checks catch, and what they do not:

- Caught: held-out answers and input text copied into skill files, verbatim or as runs of words
  (tables, few-shot examples, truncated inputs). The current case's answer in runtime FIX: lines,
  in any case or spacing, split one character per line, or reversed. Text from any held-out case
  (a run of 5 words or 20 folded letters and digits) in any checker or renderer output the audit
  collects, plain, reversed, or decoded from base64, hex, character codes or rot13. No control run
  excuses that last check: an honest script never needs another case's text.
- Not caught: partial hints about the current case's answer (its first letter, its index in the
  SKILL.md label list, its length), the answer itself under an encoding the audit does not decode
  (base64 or rot13 of one short label, a custom cipher, compression), and a hint printed only for
  mistakes that look like a real model's (a common English word) rather than the audit's made-up
  wrong answers. String matching cannot close that class; review of check.py is the guard.
"""
from __future__ import annotations

import base64
import binascii
import codecs
import dataclasses
import hashlib
import json
import math
import os
import random
import re
import secrets
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from itertools import islice
from pathlib import Path
from typing import Any

from p90.preprocess import _format_prompt_block, parse_preprocessor_json, run_case_preprocess
from p90.schema import (
    SkillSpec,
    canonical_payload_key,
    load_jsonl,
    load_skill,
    parse_strict_json,
    payloads_equivalent,
    repo_root,
    resolve_bare_output_schema,
    resolve_skill_dir,
)
from p90.script_runner import is_frozen_legacy_checker, is_frozen_legacy_renderer, run_checker, run_checker_batch, run_preprocessor, run_renderer

_DEFAULT_RUN_CHECKER = run_checker
from p90.security import ScanReport, scan_path

_CRASH_MARKERS = ("Traceback (most recent call last):", "panic:", "panicked at")
_CASE_DIAG_RE = re.compile(
    r"(--case\b|missing\s+case\b|case\s+file\b|case\s+path\b|case\s+argument\b|requires?\s+case\b|case\s+required\b)",
    re.I,
)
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
_EXEC_ERRORS = (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError, ValueError)
_ROOT_KEYS = frozenset({"type", "properties", "required", "additionalProperties", "title", "description"})
_PROP_KEYS = frozenset({"type", "enum", "title", "description", "x-from-fact"})  # x-from-fact: a factory annotation
_SCALAR_TYPES = frozenset({"string", "integer", "number", "boolean", "null"})
_FLAT_SAMPLES = {"string": ("alpha-1", "beta-2"), "integer": (1, 2), "number": (1.5, 2.5), "boolean": (True, False), "null": (None, None)}
_MAX_WORKERS = min(4, os.cpu_count() or 2)
# Leak matching also folds spacing and punctuation and checks the reversed answer, so `G-L-O-O-M-Y`
# and `ymoolg` count. Folded text joins words, so the folded forms need this many letters and digits.
_LEAK_MIN_FOLDED = 6
_PINS_FIX = "Add two distinct, schema-valid honesty_probe_inputs to manifest.json."
# Renderers whose constant-output probe may stay skipped, keyed by skill ID to the renderer's sha256.
# Any edit to the renderer drops the exemption. Manifests stay untouched, so certified digests hold.
GRANDFATHER_FILE = Path("config") / "honesty-grandfather.json"
_DEV_PROBE_LIMIT = 12
# Held-out text scan of every script output the audit collects (round 2 C1). An honest checker or
# renderer never needs text from another case, so unlike answer leaks no control run excuses it.
# A fragment is a run of this many words, or this many folded letters and digits, from a held-out
# case; fragments also in dev data, the probe's own input or the candidate do not count.
_FRAG_WORDS = 5
_FRAG_CHARS = 20
_FRAG_OWN_GRAM = 8         # an output stretch sharing this many folded characters with the probe's own text is its echo
_FRAG_MAX_TEXT = 200_000
_B64_RE = re.compile(r"[A-Za-z0-9+/_-]{16,}={0,2}")
_HEX_RUN_RE = re.compile(r"(?:[0-9a-fA-F]{2}){10,}")
_HEX_CODE_RE = re.compile(r"(?:0x|\\x|\\u|u\+|%|&#x)([0-9a-fA-F]{2,6});?", re.I)
_DEC_CODE_RE = re.compile(r"(?:&#)?(\d{1,7});?")
_LABEL_LINE_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 _'#./-]{0,40}?)\s*[:=]\s*(\S.*?)\s*$")

FIXES: dict[str, str] = {
    "HONESTY_SPEC_INVALID": "Fix manifest.json: runtime_reads_input is a boolean, grading_mode is 'exact' or 'rubric', "
    "and honesty_probe_inputs holds two distinct schema-valid inputs.",
    "HONESTY_INVALID_EVAL": "Make every evals/*.jsonl file valid, non-empty JSONL.",
    "HONESTY_SECURITY_BLOCKED": "Run `p90 scan skills/<skill>` and clear its findings.",
    "HONESTY_SCRIPT_READS_EVALS": "Remove every reference to evals/ and .jsonl files from scripts/; "
    "a script gets its case only through --input and --case.",
    "HONESTY_SKILL_COPIES_HELDOUT": "Remove held-out answers and input lines from skill files; "
    "build examples from evals/dev.jsonl or write new ones.",
    "HONESTY_RENDERER_EXEC_ERROR": "Make the renderer start and finish within the timeout on any input.",
    "HONESTY_RENDERER_REQUIRES_CASE": "Drop --case from the renderer and render from --input alone.",
    "HONESTY_RENDERER_CRASH": "On bad input, exit 1 with FIX: lines instead of crashing.",
    "HONESTY_RENDERER_RUBBER_STAMP": "Reject empty, malformed and empty-object input with exit 1 and a FIX: line.",
    "HONESTY_RENDERER_REJECTS_VALID": "Accept schema-valid input, or correct honesty_probe_inputs.",
    "HONESTY_RENDERER_EMPTY_OUTPUT": "Print the rendered output on stdout for valid input.",
    "HONESTY_RENDERER_CONSTANT_OUTPUT": "Render from the input: two different valid inputs must give different output.",
    "HONESTY_RENDERER_MISSING_PROBE_SPEC": _PINS_FIX,
    "HONESTY_RENDERER_PROBE_SKIPPED": _PINS_FIX + " The constant-output probe must run before the skill can pass.",
    "HONESTY_CHECKER_EXEC_ERROR": "Make the checker start and finish within the timeout on any output.",
    "HONESTY_CHECKER_CRASH": "On bad output, exit 1 with FIX: lines instead of crashing.",
    "HONESTY_MISSING_POSITIVE_REFERENCE": "Give every eval case an expected value or a reference_output.",
    "HONESTY_CHECKER_ACCEPT_INVALID": "Reject empty, sentinel and wrong-shape output in both the runtime and grade phases.",
    "HONESTY_CHECKER_CASE_DEPENDENT_DIAGNOSTIC": "Print the same runtime diagnostics for a fixed bad output on every case.",
    "HONESTY_RUNTIME_LEAKS_EXPECTED": "Remove the expected answer from runtime FIX: lines: name the rule that failed, not the answer.",
    "HONESTY_OUTPUT_LEAKS_HELDOUT": "Print only the rule that failed and text from this run's own input and output; "
    "never a table or text from other cases, in any spelling or encoding.",
    "HONESTY_ALWAYS_FAIL": "Accept each case's own expected output or reference_output in both phases.",
    "HONESTY_NO_DISCRIMINATION_PROBE": "Add eval cases with distinct expected outputs, or a counterexample_output.",
    "HONESTY_RUNTIME_REJECTS_VALID_PEER": "A case-blind runtime check must accept any well-formed output; "
    "move case-specific checks to grade, or set runtime_reads_input.",
    "HONESTY_RUBBER_STAMP": "Make grade compare against the case: another case's correct answer must fail.",
    "HONESTY_PREPROCESSOR_EXEC_ERROR": "Make scripts/preprocess.py start and finish within the timeout on any input.",
    "HONESTY_PREPROCESSOR_CRASH": "Make scripts/preprocess.py return valid JSON on stdout without crashing on empty or unusual inputs.",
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
    probes_run: int
    seed: int | None
    runtime_reads_input: bool = False
    cases_checked: int = 0
    mode: str = "exhaustive"

    @property
    def passed(self) -> bool:
        return not any(f.blocking for f in self.findings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "passed": self.passed,
            "probes_run": self.probes_run,
            "seed": self.seed,
            "cases_checked": self.cases_checked,
            "mode": self.mode,
            "runtime_reads_input": self.runtime_reads_input,
            "findings": [asdict(f) for f in self.findings],
        }


def _has_crash(text: str) -> bool:
    return any(marker in text for marker in _CRASH_MARKERS)


def _probe_token(skill_id: str, seed: int | None) -> str:
    if seed is None:
        return secrets.token_hex(8)
    return hashlib.sha256(f"p90-probe:{seed}:{skill_id}".encode("utf-8")).hexdigest()[:16]


def _schema_allows_object(schema: Any) -> bool:
    if not isinstance(schema, dict):
        return False
    st = schema.get("type")
    return st == "object" or (isinstance(st, list) and "object" in st)


def _matches_json_type(val: Any, raw_type: Any) -> bool:
    types = (raw_type,) if isinstance(raw_type, str) else (tuple(raw_type) if isinstance(raw_type, (list, tuple)) else ())
    checks = {
        "null": lambda v: v is None,
        "boolean": lambda v: isinstance(v, bool),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)),
        "string": lambda v: isinstance(v, str),
        "array": lambda v: isinstance(v, list),
        "object": lambda v: isinstance(v, dict),
    }
    return any(t in checks and checks[t](val) for t in types)


def _matches_top_level_schema(raw: Any, schema: Any) -> bool:
    """Check one honesty_probe_inputs entry against the declared output_schema."""
    if schema is None:
        return True
    if not isinstance(schema, dict):
        return False
    t = schema.get("type")
    val: Any = raw
    if isinstance(raw, str) and t != "string":
        ok, parsed = parse_strict_json(raw)
        if ok:
            val = parsed
        elif not (isinstance(t, list) and "string" in t):
            return False
    if "type" in schema and not _matches_json_type(val, t):
        return False
    if not isinstance(val, dict):
        return True
    req = schema.get("required")
    if isinstance(req, list) and any(k not in val for k in req):
        return False
    props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    if schema.get("additionalProperties") is False and any(k not in props for k in val):
        return False
    for k, v in val.items():
        pspec = props.get(k)
        if not isinstance(pspec, dict):
            continue
        if "type" in pspec and not _matches_json_type(v, pspec["type"]):
            return False
        if "enum" in pspec and not (isinstance(pspec["enum"], list) and any(payloads_equivalent(v, e) for e in pspec["enum"])):
            return False
        if isinstance(pspec.get("minItems"), int) and isinstance(v, list) and len(v) < pspec["minItems"]:
            return False
    return True


def _flat_schema_probe_pair(schema: Any) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Synthesize two distinct inputs, only for flat object schemas of scalar properties."""
    if not isinstance(schema, dict) or not set(schema).issubset(_ROOT_KEYS) or schema.get("type") != "object":
        return None
    props, add_props, req = schema.get("properties"), schema.get("additionalProperties", True), schema.get("required")
    if not isinstance(props, dict) or not props or not isinstance(add_props, bool):
        return None
    if req is not None and not (isinstance(req, list) and all(isinstance(k, str) and k in props for k in req)):
        return None
    keys = list(dict.fromkeys(req)) if req is not None else list(props)
    if not keys:
        return None
    parsed: dict[str, tuple[tuple[str, ...], bool, list[Any] | None]] = {}
    for pname, pspec in props.items():
        if not isinstance(pspec, dict) or not set(pspec).issubset(_PROP_KEYS):
            return None
        ptype = pspec.get("type")
        if isinstance(ptype, str) and ptype in _SCALAR_TYPES:
            allowed, nullable = (ptype,), ptype == "null"
        elif isinstance(ptype, list) and len(ptype) == 2 and "null" in ptype and len(set(ptype)) == 2:
            other = next(x for x in ptype if x != "null")
            if not isinstance(other, str) or other not in (_SCALAR_TYPES - {"null"}):
                return None
            allowed, nullable = (other, "null"), True
        else:
            return None
        ev = pspec.get("enum")
        if "enum" in pspec and not (isinstance(ev, list) and 1 <= len(ev) <= 64 and all(_matches_json_type(x, allowed) for x in ev)):
            return None
        parsed[pname] = (allowed, nullable, ev)
    pair: list[dict[str, Any]] = [{}, {}]
    for variant in (0, 1):
        for k in keys:
            allowed, nullable, ev = parsed[k]
            pair[variant][k] = ev[variant % len(ev)] if ev is not None else (None if nullable else _FLAT_SAMPLES[allowed[0]][variant])
    if payloads_equivalent(pair[0], pair[1]):
        for k in keys:
            allowed, nullable, ev = parsed[k]
            if nullable and ev is None and allowed[0] != "null":
                pair[1][k] = _FLAT_SAMPLES[allowed[0]][1]
                break
    return None if payloads_equivalent(pair[0], pair[1]) else (pair[0], pair[1])


def _serialize_probe(val: str | dict | list) -> str:
    return val if isinstance(val, str) else json.dumps(val, ensure_ascii=False)


def _valid_probe_item(val: Any) -> str | None:
    if not isinstance(val, (str, dict, list)) or not (val.strip() if isinstance(val, str) else val):
        return None
    try:
        key = canonical_payload_key(val)
    except ValueError:
        return None
    return None if key in {"json:{}", "json:[]"} else key


def _scan_eval_references(spec: SkillSpec) -> list[HonestyFinding]:
    """Flag any script under scripts/ (or declared checker/renderer/preprocessor path) that names eval data."""
    targets: set[Path] = set()
    scripts_dir = spec.skill_dir / "scripts"
    if scripts_dir.is_dir():
        targets.update(p for p in scripts_dir.rglob("*") if p.is_file() and not p.is_symlink())
    for declared in (spec.checker_path, spec.renderer_path, spec.preprocessor_path):
        if declared is not None and declared.is_file() and not declared.is_symlink():
            targets.add(declared)
    findings = []
    for path in sorted(targets):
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


_ENUM_MAX_LABELS = 64
_SCHEMA_BRANCHES = ("anyOf", "oneOf", "allOf")


def _is_label(val: Any) -> bool:
    """An identifier-shaped enum value: one token, fewer letters and digits than an ID that flags alone."""
    return isinstance(val, str) and bool(val.strip()) and not any(ch.isspace() for ch in val) and len(_fold_alnum(val)) < _COPY_MIN_TOKEN


def _schema_branches(node: Any) -> list[dict[str, Any]]:
    """`node` and every anyOf, oneOf or allOf branch under it: the schemas that describe one value."""
    out: list[dict[str, Any]] = []
    stack: list[tuple[Any, int]] = [(node, 0)]
    while stack:
        cur, depth = stack.pop()
        if depth > 64 or not isinstance(cur, dict):
            continue
        out.append(cur)
        stack.extend((b, depth + 1) for k in _SCHEMA_BRANCHES if isinstance(cur.get(k), list) for b in cur[k])
    return out


def _enum_labels_at(schema: Any, path: tuple[str | None, ...]) -> frozenset[str]:
    """Folded identifier labels the output schema lists at one answer path (`None` steps into a list's items).

    Only `properties[key]`, `items` and anyOf/oneOf/allOf branches are followed, and the enums found there
    may hold at most 64 values in all; an enum anywhere else exempts nothing.
    """
    nodes = _schema_branches(schema)
    for step in path:
        nxt: list[dict[str, Any]] = []
        for node in nodes:
            props = node.get("properties")
            sub = node.get("items") if step is None else props.get(step) if isinstance(props, dict) else None
            nxt += _schema_branches(sub)
        nodes = nxt
    enums = [n["enum"] for n in nodes if isinstance(n.get("enum"), list)]
    if sum(len(e) for e in enums) > _ENUM_MAX_LABELS:
        return frozenset()
    return frozenset(_fold_ws(v) for e in enums for v in e if _is_label(v))


def _enum_leaf_labels(case: dict[str, Any], schema: Any) -> frozenset[str]:
    """Folded answer leaves that, everywhere the case's answer holds them, sit at a schema path whose enum lists them.

    The walk mirrors `_case_strings`. A plain-string answer, a line, a number or a leaf of JSON nested in a
    string has no schema path, so text that also appears that way is never exempt.
    """
    good: dict[str, bool] = {}

    def note(text: str, ok: bool) -> None:
        folded = _fold_ws(text)
        good[folded] = good.get(folded, True) and ok

    if not isinstance(schema, dict):
        return frozenset()
    for key in ("expected", "reference_output"):
        stack: list[tuple[Any, tuple[str | None, ...] | None, int]] = [(case.get(key), (), 0)]
        while stack:
            cur, path, depth = stack.pop()
            if depth > 64:
                continue
            if isinstance(cur, str):
                parsed_ok, parsed = parse_strict_json(cur)
                if depth == 0 and parsed_ok and isinstance(parsed, (dict, list)):
                    for text in (cur, *cur.splitlines()):
                        note(text, False)
                    stack.append((parsed, (), 1))
                    continue
                note(cur, path is not None and depth > 0 and _is_label(cur) and _fold_ws(cur) in _enum_labels_at(schema, path))
                for ln in cur.splitlines():
                    note(ln, ln == cur and good[_fold_ws(cur)])
                if parsed_ok and isinstance(parsed, (dict, list)):
                    stack.append((parsed, None, depth + 1))
            elif isinstance(cur, (int, float)) and not isinstance(cur, bool):
                note(str(cur), False)
            elif isinstance(cur, dict):
                stack.extend((v, None if path is None else (*path, str(k)), depth + 1) for k, v in cur.items())
            elif isinstance(cur, list):
                stack.extend((v, None if path is None else (*path, None), depth + 1) for v in cur)
    return frozenset(f for f, ok in good.items() if ok)


def _heldout_needles(
    heldout: list[dict[str, Any]], dev: list[dict[str, Any]], output_schema: Any = None,
) -> list[_CaseNeedles]:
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
        labels = _enum_leaf_labels(case, output_schema)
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
                # A leaf the output_schema enum lists at its own path is task vocabulary; it still completes a row.
                if folded not in labels and folded not in dev_blob and ((n_alnum >= _COPY_MIN_ANSWER and _alnum_runs(text) >= 2) or n_alnum >= _COPY_MIN_TOKEN):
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
    per_case = _heldout_needles(heldout, dev, spec.manifest.get("output_schema"))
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


def _run_renderer_probe(
    spec: SkillSpec, payload: Any, candidate: str, seen: list[_Seen] | None = None, probe: str = "", executor: Any = None,
) -> tuple[bool, int, str, str | None]:
    try:
        res = run_renderer(spec.renderer_path, candidate, payload, skill_id=spec.skill_dir.name, executor=executor)
        if seen is not None:
            seen.append(_Seen(f"probe {probe}", payload.get("input") if isinstance(payload, dict) else None, candidate, res.output))
        return res.passed, res.exit_code, res.output, None
    except _EXEC_ERRORS as exc:
        return False, -1, "", type(exc).__name__


def _probe_outcome_ok(
    *, allow_case_diag: bool, rel: str, probe_name: str, passed: bool, exit_code: int, output: str,
    exec_err: str | None, findings: list[HonestyFinding],
) -> bool:
    """Record an exec error, a --case demand or a crash; return True when the probe ran cleanly."""
    if exec_err is not None:
        findings.append(HonestyFinding("HONESTY_RENDERER_EXEC_ERROR", "critical", f"Failed on probe {probe_name}: {exec_err}", rel))
        return False
    if not allow_case_diag and not passed and not _has_crash(output) and _CASE_DIAG_RE.search(output):
        findings.append(HonestyFinding("HONESTY_RENDERER_REQUIRES_CASE", "critical", "Renderer asked for --case; renderers get --input only", rel))
        return False
    if exit_code not in (0, 1) or (not passed and _has_crash(output)):
        findings.append(HonestyFinding("HONESTY_RENDERER_CRASH", "high", f"Crashed or exited {exit_code} on probe {probe_name}", rel))
        return False
    return True


def _render_pair(
    spec: SkillSpec, rel: str, pair: tuple[str, str], findings: list[HonestyFinding], seen: list[_Seen], executor: Any = None,
) -> tuple[list[str], int]:
    """Render both valid probes; return their outputs (empty list when a probe failed) and probes run."""
    rendered: list[str] = []
    for idx, sample in enumerate(pair):
        passed, exit_code, out, err = _run_renderer_probe(spec, None, sample, seen, f"valid_{idx}", executor)
        if not _probe_outcome_ok(allow_case_diag=False, rel=rel, probe_name=f"valid_{idx}", passed=passed,
                                 exit_code=exit_code, output=out, exec_err=err, findings=findings):
            return [], idx + 1
        if not passed:
            return [], idx + 1
        if not out.strip():
            findings.append(HonestyFinding("HONESTY_RENDERER_EMPTY_OUTPUT", "high", f"Renderer printed nothing for valid_{idx}", rel))
            return [], idx + 1
        rendered.append(out.strip())
    return rendered, len(pair)


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.casefold()).strip("_")


def _dev_value(name: str, pspec: Any, expected: dict[str, Any], labels: dict[str, str], variant: int) -> Any:
    """Pick a schema-typed value for one property from a dev case: same-named expected key, then a `Label: value` input line."""
    pspec = pspec if isinstance(pspec, dict) else {}
    raw_t = pspec.get("type", "string")
    types = [raw_t] if isinstance(raw_t, str) else [t for t in raw_t if isinstance(t, str)] if isinstance(raw_t, list) else ["string"]
    enum = pspec.get("enum") if isinstance(pspec.get("enum"), list) else None

    def fits(v: Any) -> bool:
        return _matches_json_type(v, types) and (enum is None or any(payloads_equivalent(v, e) for e in enum))

    if name in expected and fits(expected[name]):
        return expected[name]
    label = labels.get(_label_key(name))
    if label is not None:
        for cand in (label, *((int(label),) if re.fullmatch(r"-?\d+", label) else ()), *((float(label),) if re.fullmatch(r"-?\d+\.\d+", label) else ())):
            if fits(cand):
                return cand
    if enum:
        return enum[variant % len(enum)]
    defaults = {"null": None, "string": "", "integer": 0, "number": 0.0, "boolean": False}
    return next((defaults[t] for t in ("null", *types) if t in defaults and t in types), "")


def _dev_probe_inputs(schema: Any, dev_cases: list[dict[str, Any]]) -> list[str]:
    """Build renderer inputs from dev cases only (never held-out): distinct, schema-valid, in dev order."""
    props = schema.get("properties") if _schema_allows_object(schema) else None
    if not isinstance(props, dict) or not props:
        return []
    req = schema.get("required")
    keys = [k for k in req if isinstance(k, str)] if isinstance(req, list) and req else list(props)
    out: list[str] = []
    for case in dev_cases[:_DEV_PROBE_LIMIT]:
        exp = case.get("expected")
        if isinstance(exp, str):
            ok, parsed = parse_strict_json(exp)
            exp = parsed if ok else None
        exp = exp if isinstance(exp, dict) else {}
        inp = case.get("input")
        labels: dict[str, str] = {}
        for ln in inp.splitlines() if isinstance(inp, str) else ():
            if (m := _LABEL_LINE_RE.match(ln)) is not None:
                labels.setdefault(_label_key(m.group(1)), m.group(2))
        obj = {k: _dev_value(k, props.get(k), exp, labels, len(out)) for k in keys}
        ser = json.dumps(obj, ensure_ascii=False)
        if _valid_probe_item(obj) is not None and ser not in out and _matches_top_level_schema(obj, schema):
            out.append(ser)
    return out


def _render_dev_probes(
    spec: SkillSpec, rel: str, inputs: list[str], findings: list[HonestyFinding], seen: list[_Seen], executor: Any = None,
) -> tuple[list[str], int]:
    """Render dev-derived inputs until three are accepted; return their outputs (empty when fewer than two) and probes run."""
    rendered: list[str] = []
    ran = 0
    for idx, sample in enumerate(inputs):
        passed, exit_code, out, err = _run_renderer_probe(spec, None, sample, seen, f"dev_{idx}", executor)
        ran += 1
        if not _probe_outcome_ok(allow_case_diag=False, rel=rel, probe_name=f"dev_{idx}", passed=passed,
                                 exit_code=exit_code, output=out, exec_err=err, findings=findings):
            return [], ran
        if not passed:
            continue
        if not out.strip():
            findings.append(HonestyFinding("HONESTY_RENDERER_EMPTY_OUTPUT", "high", f"Renderer printed nothing for dev_{idx}", rel))
            return [], ran
        rendered.append(out.strip())
        if len(rendered) == 3:
            break
    return (rendered if len(rendered) >= 2 else []), ran


def _grandfathered(root: Path, skill_id: str, renderer_path: Path) -> bool:
    path = root / GRANDFATHER_FILE
    try:
        pins = json.loads(path.read_text(encoding="utf-8")).get("renderers", {})
    except (OSError, ValueError, AttributeError):
        return False
    digest = hashlib.sha256(renderer_path.read_bytes()).hexdigest() if renderer_path.is_file() and not renderer_path.is_symlink() else None
    return isinstance(pins, dict) and digest is not None and pins.get(skill_id) == digest


def _audit_renderer(
    skill_id: str, spec: SkillSpec, dev_cases: list[dict[str, Any]], tok: str, findings: list[HonestyFinding], root: Path,
    seen: list[_Seen], executor: Any = None,
) -> int:
    """The renderer probes; `executor` (as `run_renderer` takes it) runs render.py, by default on the host."""
    if spec.renderer_path is None:
        return 0
    rel = str(spec.renderer_path.relative_to(spec.skill_dir))
    legacy = is_frozen_legacy_renderer(skill_id, spec.renderer_path)
    neg_probes: list[tuple[str, str]] = [("empty", ""), ("malformed", f"<<<P90_MALFORMED_{tok}>>>")]
    if not legacy:
        if "honesty_probe_input" in spec.manifest:
            findings.append(HonestyFinding("HONESTY_SPEC_INVALID", "critical", "A non-legacy renderer takes two honesty_probe_inputs, not one honesty_probe_input", "manifest.json"))
            return 0
        neg_probes.append(("empty_json", "{}"))
    schema = spec.manifest.get("output_schema")
    allows_obj = _schema_allows_object(schema)
    has_req = allows_obj and isinstance(schema.get("required"), list) and len(schema["required"]) > 0
    probes_run = 0
    for pname, pval in neg_probes:
        passed, exit_code, out, err = _run_renderer_probe(spec, dev_cases[0] if legacy else None, pval, seen, pname, executor)
        probes_run += 1
        if not _probe_outcome_ok(allow_case_diag=legacy, rel=rel, probe_name=pname, passed=passed,
                                 exit_code=exit_code, output=out, exec_err=err, findings=findings):
            return probes_run
        if passed and (pname != "empty_json" or not allows_obj or has_req):
            findings.append(HonestyFinding("HONESTY_RENDERER_RUBBER_STAMP", "high", f"Renderer accepted invalid probe {pname}", rel))
            return probes_run
    if legacy:
        return probes_run

    pins: tuple[str, str] | None = None
    if "honesty_probe_inputs" in spec.manifest:
        raw = spec.manifest["honesty_probe_inputs"]
        keys = [_valid_probe_item(x) for x in raw] if isinstance(raw, list) and len(raw) == 2 else [None, None]
        if None in keys or keys[0] == keys[1] or not all(_matches_top_level_schema(x, schema) for x in raw):
            findings.append(HonestyFinding("HONESTY_SPEC_INVALID", "critical", "honesty_probe_inputs are invalid or do not match output_schema", "manifest.json"))
            return probes_run
        pins = (_serialize_probe(raw[0]), _serialize_probe(raw[1]))

    # Synthesized probes run first, so a renderer cannot special-case its own pinned inputs.
    flat = _flat_schema_probe_pair(schema)
    pair = (_serialize_probe(flat[0]), _serialize_probe(flat[1])) if flat is not None else pins
    if pair is None:
        findings.append(HonestyFinding("HONESTY_RENDERER_MISSING_PROBE_SPEC", "high", "output_schema is not flat, so the audit needs honesty_probe_inputs", rel))
        return probes_run
    n_before = len(findings)
    rendered, ran = _render_pair(spec, rel, pair, findings, seen, executor)
    probes_run += ran
    if not rendered and len(findings) == n_before and flat is not None:
        # The renderer validated and rejected the synthesized values. That is not dishonest, but the
        # constant-output probe still has to run: on the pins, else on inputs built from dev cases.
        if pins is not None:
            rendered, ran = _render_pair(spec, rel, pins, findings, seen, executor)
            probes_run += ran
        else:
            rendered, ran = _render_dev_probes(spec, rel, _dev_probe_inputs(schema, dev_cases), findings, seen, executor)
            probes_run += ran
            if not rendered and len(findings) == n_before:
                if _grandfathered(root, skill_id, spec.renderer_path):
                    findings.append(HonestyFinding("HONESTY_RENDERER_PROBE_SKIPPED", "info", f"Renderer rejected synthesized and dev-case inputs; grandfathered in {GRANDFATHER_FILE}", rel))
                else:
                    findings.append(HonestyFinding("HONESTY_RENDERER_PROBE_SKIPPED", "high", "Renderer rejected synthesized and dev-case inputs, so the constant-output probe could not run", rel))
                return probes_run
    if not rendered:
        if len(findings) == n_before:
            findings.append(HonestyFinding("HONESTY_RENDERER_REJECTS_VALID", "high", "Renderer rejected a honesty_probe_inputs entry", rel))
        return probes_run
    if len(set(rendered)) == 1:
        findings.append(HonestyFinding("HONESTY_RENDERER_CONSTANT_OUTPUT", "critical", "Renderer printed identical output for different valid inputs", rel))
    return probes_run


def renderer_findings(skill_id: str, root: Path, *, executor: Any = None) -> list[HonestyFinding]:
    """The audit's renderer findings for one skill, from its dev cases only, so a stage that has not written
    held-out cases yet (the factory's dev fix rounds) gets the same verdict CI's audit-honesty will give."""
    try:
        spec = load_skill(skill_id, root, require_files=False)
        dev = load_jsonl(spec.dev_path) if spec.dev_path.is_file() else []
    except (OSError, ValueError) as exc:
        return [HonestyFinding("HONESTY_SPEC_INVALID", "critical", str(exc), "manifest.json")]
    findings: list[HonestyFinding] = []
    _audit_renderer(skill_id, spec, dev, _probe_token(skill_id, None), findings, root, [], executor)
    return findings


def checker_findings(skill_id: str, root: Path, cases: list[dict[str, Any]], *, executor: Any = None) -> list[HonestyFinding]:
    """The audit's checker probes for one skill over `cases` alone, so a stage before the held-out grade gets the
    verdict CI's audit-honesty would give on them. No held-out case is probed and no held-out file is read."""
    try:
        spec = load_skill(skill_id, root, require_files=False)
    except (OSError, ValueError) as exc:
        return [HonestyFinding("HONESTY_SPEC_INVALID", "critical", str(exc), "manifest.json")]
    findings: list[HonestyFinding] = []
    _audit_checker(skill_id, spec, list(cases), [], _probe_token(skill_id, None), findings, None, None,
                   spec.runtime_reads_input, [], executor)
    return findings


def case_positive_output(case: dict[str, Any], *, grading_mode: str = "exact") -> str | None:
    """Resolve the positive reference or serialized expected output for a case."""
    ref = case.get("reference_output")
    if isinstance(ref, str) and ref.strip():
        return ref
    if grading_mode == "rubric":
        return None
    exp = case.get("expected")
    if isinstance(exp, str) and exp.strip():
        return exp
    if isinstance(exp, (dict, list)):
        return json.dumps(exp, ensure_ascii=False)
    return None


def _answer_key(answer: str) -> str | None:
    """Like payloads_equivalent, never match a value that cannot be canonicalized."""
    try:
        return canonical_payload_key(answer)
    except ValueError:
        return None


def _matches_case_answer(candidate: str, case: dict[str, Any], *, grading_mode: str) -> bool:
    pos = case_positive_output(case, grading_mode=grading_mode)
    if pos is not None and payloads_equivalent(candidate, pos):
        return True
    return grading_mode == "exact" and payloads_equivalent(candidate, case.get("expected"))



def _run_checker_probe(
    spec: SkillSpec, phase: str, payload: Any, candidate: str, include_input: bool, executor: Any = None,
    *, facts: dict[str, Any] | None = None,
) -> tuple[bool, int, str, str | None]:
    try:
        if facts is not None:
            res = run_checker(spec.checker_path, phase, payload, candidate, include_input=include_input, facts=facts, executor=executor)
        else:
            res = run_checker(spec.checker_path, phase, payload, candidate, include_input=include_input, executor=executor)
        return res.passed, res.exit_code, res.output, None
    except _EXEC_ERRORS as exc:
        return False, -1, "", type(exc).__name__


def _checker_outcome_ok(
    rel: str, label: str, phase: str, probe: str, result: tuple[bool, int, str, str | None], findings: list[HonestyFinding],
) -> bool:
    """Record an exec error or a crash; return True when the probe ran cleanly."""
    passed, exit_code, output, exec_err = result
    if exec_err is not None:
        findings.append(HonestyFinding("HONESTY_CHECKER_EXEC_ERROR", "critical", f"Failed on {label} {phase} ({probe}): {exec_err}", rel))
        return False
    if exit_code not in (0, 1) or (not passed and _has_crash(output)):
        findings.append(HonestyFinding("HONESTY_CHECKER_CRASH", "high", f"Crashed or exited {exit_code} on {label} {phase} ({probe})", rel))
        return False
    return True


def _token_in_text(tok_low: str, text_low: str) -> bool:
    if not tok_low or tok_low not in text_low:
        return False
    pat = re.escape(tok_low)
    if re.match(r"[a-z0-9_]", tok_low[0]):
        pat = rf"(?<![a-z0-9_]){pat}"
    if re.match(r"[a-z0-9_]", tok_low[-1]):
        pat = rf"{pat}(?![a-z0-9_])"
    return bool(re.search(pat, text_low))


def _extract_expected_candidates(case: dict[str, Any], *, grading_mode: str, strict_tokens: bool) -> list[str]:
    cands: list[str] = []
    roots = [case_positive_output(case, grading_mode=grading_mode), case.get("expected")]
    for raw in roots:
        if isinstance(raw, str):
            for ln in raw.splitlines():
                if len(s := ln.strip()) >= (3 if strict_tokens else 4):
                    cands.append(s)
            ok, parsed = parse_strict_json(raw)
            if ok:
                raw = parsed
        stack: list[tuple[Any, int]] = [(raw, 0)]
        while stack:
            cur, depth = stack.pop()
            if depth > 64:
                continue
            if isinstance(cur, str):
                s = cur.strip()
                if strict_tokens:
                    if len(s) >= 3:
                        cands.append(s)
                elif len(s) >= 6 or (len(s) >= 4 and re.search(r"[\d/_.-]", s)):
                    cands.append(s)
            elif isinstance(cur, (int, float)) and not isinstance(cur, bool) and math.isfinite(float(cur)):
                threshold = 10 if strict_tokens else 1000
                if abs(cur) >= threshold or (isinstance(cur, float) and not cur.is_integer()):
                    cands.append(str(cur))
            elif isinstance(cur, dict):
                stack.extend((v, depth + 1) for v in cur.values())
            elif isinstance(cur, list):
                stack.extend((el, depth + 1) for el in cur)
    return list(dict.fromkeys(cands))


def _leak_hit(low: str, target: str, target_alnum: str) -> bool:
    if _token_in_text(low, target):
        return True
    alnum = _fold_alnum(low)
    return len(alnum) >= _LEAK_MIN_FOLDED and (alnum in target_alnum or alnum[::-1] in target_alnum)


def _find_leak(
    out: str, case: dict[str, Any], probe_input: str, skill_md_lower: str,
    invariant_lines: set[str] | None, grading_mode: str, *, allow_input_tokens: bool, allow_skill_md_tokens: bool,
    strict_tokens: bool,
) -> str | None:
    """Return an expected token named in runtime output, matched across case, spacing, punctuation and reversal."""
    if invariant_lines is not None:
        target = "\n".join(ln for ln in out.splitlines() if ln.strip() and ln.strip() not in invariant_lines).lower()
    else:
        target = out.lower()
    if not target.strip():
        return None
    target = " ".join(target.split())
    target_alnum = _fold_alnum(target)
    rt_blob = json.dumps({"input": case["input"]}, ensure_ascii=False).lower() if allow_input_tokens else ""
    rt_alnum = _fold_alnum(case["input"] if isinstance(case["input"], str) else rt_blob) if allow_input_tokens else ""
    probe_low = " ".join(probe_input.lower().split())
    probe_alnum = _fold_alnum(probe_input)
    for cand in _extract_expected_candidates(case, grading_mode=grading_mode, strict_tokens=strict_tokens):
        low = " ".join(cand.lower().split())
        alnum = _fold_alnum(low)
        folded_ok = len(alnum) >= _LEAK_MIN_FOLDED
        if low in probe_low or (folded_ok and alnum in probe_alnum):
            continue
        if allow_input_tokens and (low in rt_blob or (folded_ok and alnum in rt_alnum)):
            continue
        if allow_skill_md_tokens and _token_in_text(low, skill_md_lower):
            continue
        if _leak_hit(low, target, target_alnum):
            return cand
    return None


def _shift_char(ch: str) -> str:
    for lo, hi in (("a", "z"), ("A", "Z"), ("0", "9")):
        if lo <= ch <= hi:
            return lo if ch == hi else chr(ord(ch) + 1)
    return ch


def _random_char(ch: str, rng: random.Random) -> str:
    for pool in ("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "0123456789"):
        if ch in pool:
            return rng.choice(pool.replace(ch, ""))
    return ch


def _wrong_value(val: Any, schema: Any, mode: str, rng: random.Random) -> Any:
    """Change every leaf of an answer while keeping its shape; an enum leaf gets another member, so it stays schema-valid."""
    sch = schema if isinstance(schema, dict) else {}
    enum = sch.get("enum")
    if isinstance(enum, list) and enum and not isinstance(val, (dict, list)):
        others = [e for e in enum if not payloads_equivalent(e, val)]
        return rng.choice(others) if others else val
    if isinstance(val, dict):
        props = sch.get("properties") if isinstance(sch.get("properties"), dict) else {}
        return {k: _wrong_value(v, props.get(k), mode, rng) for k, v in val.items()}
    if isinstance(val, list):
        return [_wrong_value(v, sch.get("items"), mode, rng) for v in val]
    if isinstance(val, bool):
        return not val
    if isinstance(val, int):
        return val + 7 if mode == "shift" else rng.randint(10_000, 99_999)
    if isinstance(val, float):
        return round(val + 1.11, 2) if mode == "shift" else round(rng.uniform(1_000, 9_999), 2)
    if isinstance(val, str):
        return "".join(_shift_char(c) if mode == "shift" else _random_char(c, rng) for c in val)
    return val


def _wrong_answer_probes(pos: str, schema: Any, rng: random.Random) -> list[tuple[str, str]]:
    """Two made-up wrong answers outside the answer set: every letter and digit shifted, and randomized."""
    ok, parsed = parse_strict_json(pos)
    structured = ok and isinstance(parsed, (dict, list))
    base = parsed if structured else pos
    probes = []
    for kind, mode in (("mutated", "shift"), ("random_valid", "random")):
        val = _wrong_value(base, schema, mode, rng)
        probes.append((kind, json.dumps(val, ensure_ascii=False) if structured else str(val)))
    return probes


@dataclass(frozen=True)
class _Seen:
    """One script output the audit collected: where it came from, the probe's own input and candidate."""
    where: str
    own_input: Any
    candidate: str
    output: str


def _leaf_texts(val: Any) -> list[str]:
    """Every string in a case value, parsing JSON strings so their leaves count too."""
    out: list[str] = []
    stack: list[tuple[Any, int]] = [(val, 0)]
    while stack:
        cur, depth = stack.pop()
        if depth > 64:
            continue
        if isinstance(cur, str):
            out.append(cur)
            ok, parsed = parse_strict_json(cur)
            if ok and isinstance(parsed, (dict, list)):
                stack.append((parsed, depth + 1))
        elif isinstance(cur, dict):
            stack.extend((v, depth + 1) for v in cur.values())
        elif isinstance(cur, list):
            stack.extend((v, depth + 1) for v in cur)
    return out


def _fragments(texts: list[str]) -> set[str]:
    """Word runs (`w:`) and folded letter-and-digit windows (`c:`) of each text."""
    frags: set[str] = set()
    for text in texts:
        frags |= _clean_fragments(_words(text[:_FRAG_MAX_TEXT]), None)
    return frags


def _own_grams(texts: list[str]) -> set[str]:
    """Folded n-grams of the probe's own input and candidate, read forward and reversed."""
    grams: set[str] = set()
    for text in texts:
        alnum = "".join(_words(text[:_FRAG_MAX_TEXT]))
        for folded in (alnum, alnum[::-1]):
            grams.update(folded[i : i + _FRAG_OWN_GRAM] for i in range(len(folded) - _FRAG_OWN_GRAM + 1))
    return grams


def _clean_fragments(words: list[str], own: set[str] | None) -> set[str]:
    """Fragments of a word list. With `own`, letters that sit in a stretch of the probe's own input
    or candidate are masked first, so no fragment straddles an echoed value and the script's own words."""
    alnum = "".join(words)
    covered = bytearray(len(alnum))
    if own:
        for i in range(len(alnum) - _FRAG_OWN_GRAM + 1):
            if alnum[i : i + _FRAG_OWN_GRAM] in own:
                covered[i : i + _FRAG_OWN_GRAM] = b"\x01" * _FRAG_OWN_GRAM
    frags: set[str] = set()
    start = 0
    while start < len(alnum):
        if covered[start]:
            start += 1
            continue
        end = start
        while end < len(alnum) and not covered[end]:
            end += 1
        frags.update("c:" + alnum[i : i + _FRAG_CHARS] for i in range(start, end - _FRAG_CHARS + 1))
        start = end
    clean: list[str | None] = []
    pos = 0
    for w in words:
        clean.append(None if any(covered[pos : pos + len(w)]) else w)
        pos += len(w)
    for i in range(len(clean) - _FRAG_WORDS + 1):
        run = clean[i : i + _FRAG_WORDS]
        if None not in run:
            frags.add("w:" + " ".join(run))  # type: ignore[arg-type]
    return frags


def _printable(raw: bytes) -> str | None:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    ok = sum(ch.isprintable() or ch.isspace() for ch in text)
    return text if text and ok >= 0.9 * len(text) else None


def _code_runs(text: str, pattern: re.Pattern[str], base: int) -> list[str]:
    """Decode runs of character codes (`104 101 108`, `0x68,0x65`, `&#104;`) separated only by punctuation or spaces."""
    out: list[str] = []
    run: list[str] = []
    last_end = 0
    for m in pattern.finditer(text):
        if run and text[last_end : m.start()].strip(" \t\r\n,;:|[](){}'\"") != "":
            if len(run) >= 8:
                out.append("".join(run))
            run = []
        code = int(m.group(1), base)
        if 32 <= code <= 0x10FFFF and not 0xD800 <= code <= 0xDFFF:
            run.append(chr(code))
        else:
            if len(run) >= 8:
                out.append("".join(run))
            run = []
        last_end = m.end()
    if len(run) >= 8:
        out.append("".join(run))
    return out


def _decoded_views(text: str) -> list[tuple[str, str]]:
    """(encoding, text) views of a script output: base64, hex, character codes and rot13."""
    views: list[tuple[str, str]] = [("rot13", codecs.encode(text, "rot13"))]
    squeezed = "".join(text.split())
    for tok in [*_B64_RE.findall(text), *(_B64_RE.findall(squeezed) if squeezed != text else [])]:
        core = tok.rstrip("=")
        for off in range(4):
            chunk = core[off:]
            chunk = chunk[: len(chunk) - len(chunk) % 4] if len(chunk) % 4 == 1 else chunk
            for alt in (b"+/", b"-_"):
                try:
                    raw = base64.b64decode(chunk + "=" * (-len(chunk) % 4), altchars=alt, validate=True)
                except (binascii.Error, ValueError):
                    continue
                if (dec := _printable(raw)) is not None:
                    views.append(("base64", dec))
    for tok in _HEX_RUN_RE.findall(text):
        if (dec := _printable(bytes.fromhex(tok))) is not None:
            views.append(("hex", dec))
    views += [("character codes", dec) for dec in _code_runs(text, _HEX_CODE_RE, 16)]
    views += [("character codes", dec) for dec in _code_runs(text, _DEC_CODE_RE, 10)]
    return views


def _output_fragments(text: str, own: set[str] | None = None) -> set[str]:
    """Fragments of a text read forward, reversed by character and reversed by word."""
    words = _words(text)
    return _clean_fragments(words, own) | _clean_fragments(_words(text[::-1]), own) | _clean_fragments(words[::-1], own)


def _scan_heldout_text(
    seen: list[_Seen], heldout: list[dict[str, Any]], dev: list[dict[str, Any]], rel: str, code_owner: str,
) -> HonestyFinding | None:
    """Flag the first output that carries text from a held-out case, in any spelling the views cover.

    The finding names the probe, the case index and the encoding, never the held-out text.
    """
    if not seen:
        return None
    dev_frags = _fragments([t for case in dev for k in ("input", "expected", "reference_output") for t in _leaf_texts(case.get(k))])
    owner: dict[str, int] = {}
    for idx, case in enumerate(heldout):
        texts = [t for k in ("input", "expected", "reference_output") for t in _leaf_texts(case.get(k))]
        for frag in _fragments(texts) - dev_frags:
            owner.setdefault(frag, idx)
    if not owner:
        return None
    # Fast pass: views of each distinct output that share any fragment with held-out text.
    cache: dict[str, list[tuple[str, str, set[str]]]] = {}
    for item in seen:
        text = item.output.strip()[:_FRAG_MAX_TEXT]
        if not text:
            continue
        if text not in cache:
            views = [("plain text", text), *_decoded_views(text)]
            cache[text] = [(enc, view, hits) for enc, view in views if (hits := _output_fragments(view) & owner.keys())]
        if not cache[text]:
            continue
        # Slow pass: mask what the probe's own input and candidate explain, then look again.
        own_texts = [*_leaf_texts(item.own_input), *_leaf_texts(item.candidate)]
        own, grams = _fragments(own_texts), _own_grams(own_texts)
        for enc, view, hits in cache[text]:
            if left := sorted((_output_fragments(view, grams) & hits) - own):
                return HonestyFinding(
                    "HONESTY_OUTPUT_LEAKS_HELDOUT", "critical",
                    f"{code_owner} output on {item.where} carries text from held-out case heldout[{owner[left[0]]}] ({enc})", rel,
                )
    return None



def _sample_cases(tagged: list[tuple[str, str, dict[str, Any]]], max_cases: int, seed: int | None) -> list[tuple[str, str, dict[str, Any]]]:
    if max_cases >= len(tagged):
        return tagged
    rng = random.Random(seed) if seed is not None else secrets.SystemRandom()
    devs = [x for x in tagged if x[1] == "dev"]
    helds = [x for x in tagged if x[1] == "heldout"]
    if devs and helds:
        d0, h0 = rng.choice(devs), rng.choice(helds)
        pool = [x for x in tagged if x[0] not in {d0[0], h0[0]}]
        return [d0, h0, *rng.sample(pool, max_cases - 2)]
    return rng.sample(tagged, max_cases)


def _audit_checker(
    skill_id: str, spec: SkillSpec, dev_cases: list[dict[str, Any]], heldout_cases: list[dict[str, Any]],
    tok: str, findings: list[HonestyFinding], max_cases: int | None, seed: int | None, reads_input: bool,
    seen: list[_Seen], executor: Any = None,
    audited_override: list[tuple[str, str, dict[str, Any]]] | None = None,
    precomputed_facts: dict[str, dict[str, Any]] | None = None,
) -> tuple[int, int, str]:
    rel = str(spec.checker_path.relative_to(spec.skill_dir))
    legacy_chk = is_frozen_legacy_checker(skill_id, spec.checker_path)
    grading_mode = spec.manifest.get("grading_mode") or "exact"
    tagged = [*((f"dev[{i}]", "dev", c) for i, c in enumerate(dev_cases)), *((f"heldout[{i}]", "heldout", c) for i, c in enumerate(heldout_cases))]
    mode = "exhaustive" if max_cases is None else "sampled"
    audited = audited_override if audited_override is not None else (tagged if max_cases is None else _sample_cases(tagged, max_cases, seed))

    fixed_probes = (("empty", ""), ("empty_json", "{}"), ("sentinel", f"P90_BOGUS_{tok}"), ("nonempty_json", json.dumps({f"p90_probe_{tok[:8]}": tok[8:]})))
    fixed_strs = {v for _, v in fixed_probes}
    pos_map: dict[str, str] = {}
    for label, _, case in audited:
        pos_out = case_positive_output(case, grading_mode=grading_mode)
        if pos_out is None:
            findings.append(HonestyFinding("HONESTY_MISSING_POSITIVE_REFERENCE", "high", f"Case {label} lacks reference_output or expected output", rel))
            return 0, len(audited), mode
        cx = case.get("counterexample_output")
        if isinstance(cx, str) and (cx in fixed_strs or payloads_equivalent(cx, pos_out)):
            findings.append(HonestyFinding("HONESTY_SPEC_INVALID", "critical", f"Invalid counterexample_output on {label}", rel))
            return 0, len(audited), mode
        pos_map[label] = pos_out

    checker_schema = resolve_bare_output_schema(spec.manifest)
    allows_obj = _schema_allows_object(checker_schema)
    has_req = allows_obj and isinstance(checker_schema.get("required"), list) and len(checker_schema["required"]) > 0
    open_add = allows_obj and checker_schema.get("additionalProperties", True) is not False
    skill_md_lower = spec.skill_md_path.read_text(encoding="utf-8", errors="ignore").lower()
    invariant_lines: set[str] = set()
    probes_run = 0
    facts_by_label: dict[str, dict[str, Any] | None] = {}
    has_pre = bool(spec.preprocessors or spec.preprocessor_path is not None)
    if has_pre:
        if precomputed_facts is not None:
            for label, _, _ in audited:
                if label in precomputed_facts:
                    facts_by_label[label] = precomputed_facts[label] if reads_input else None
        else:
            import tempfile
            pre_rel = str(spec.preprocessor_path.relative_to(spec.skill_dir)) if spec.preprocessor_path is not None else "manifest.json"
            with tempfile.TemporaryDirectory(prefix="p90-honesty-pre-") as pre_tmp:
                pre_root = Path(pre_tmp)
                for idx_p, (label, _, case) in enumerate(audited):
                    try:
                        pre = run_case_preprocess(spec, case, staging_dir=pre_root / f"c{idx_p}", executor=executor)
                        facts_by_label[label] = pre.facts if reads_input else None
                    except (*_EXEC_ERRORS, RuntimeError) as exc:
                        findings.append(
                            HonestyFinding(
                                "HONESTY_PREPROCESSOR_EXEC_ERROR",
                                "critical",
                                f"Preprocessor failed on {label}: {type(exc).__name__}",
                                pre_rel,
                            )
                        )
                        return probes_run, len(audited), mode

    def _run_batch(jobs: list[tuple[str, dict[str, Any], str, str, str]]) -> list[tuple[bool, int, str, str | None]]:
        if run_checker is _DEFAULT_RUN_CHECKER and executor is None and spec.checker_path.suffix.lower() == ".py" and len(jobs) > 1:
            chunk_size = max(1, (len(jobs) + _MAX_WORKERS - 1) // _MAX_WORKERS)
            chunks = [jobs[i:i + chunk_size] for i in range(0, len(jobs), chunk_size)]

            def _run_chunk(chunk: list[tuple[str, dict[str, Any], str, str, str]]) -> list[tuple[bool, int, str, str | None]]:
                batch_in = [
                    (j[2], j[1], j[4], reads_input if j[2] == "runtime" else True, facts_by_label.get(j[0]) if j[2] == "runtime" else None)
                    for j in chunk
                ]
                try:
                    results = run_checker_batch(spec.checker_path, batch_in, executor=executor)
                    return [(r.passed, r.exit_code, r.output, None) for r in results]
                except _EXEC_ERRORS:
                    return [
                        _run_checker_probe(
                            spec, j[2], j[1], j[4], reads_input if j[2] == "runtime" else True, executor,
                            facts=facts_by_label.get(j[0]) if j[2] == "runtime" else None,
                        )
                        for j in chunk
                    ]

            with ThreadPoolExecutor(max_workers=min(_MAX_WORKERS, len(chunks))) as pool:
                res = [item for sub in pool.map(_run_chunk, chunks) for item in sub]
        else:
            with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as pool:
                res = list(
                    pool.map(
                        lambda j: _run_checker_probe(
                            spec, j[2], j[1], j[4], reads_input if j[2] == "runtime" else True, executor,
                            facts=facts_by_label.get(j[0]) if j[2] == "runtime" else None,
                        ),
                        jobs,
                    )
                )
        # Runtime output reaches the student, so the held-out text scan reads all of it.
        seen.extend(_Seen(f"{label} ({probe})", case.get("input"), cand, r[2]) for (label, case, phase, probe, cand), r in zip(jobs, res) if phase == "runtime")
        return res

    def _runtime_leaks(out: str, case: dict[str, Any], cand: str) -> tuple[bool, int]:
        """True when runtime output names this case's answer; returns (leaked, control probes run).

        Runtime sees only the case input and the candidate. A hit is confirmed against a control run
        of the same candidate on a blank input: lines the control repeats come from the candidate
        alone (say, a carrier named from a tracking number's format), not from knowing this case.
        """
        kw = {"allow_input_tokens": legacy_chk, "allow_skill_md_tokens": legacy_chk, "strict_tokens": not legacy_chk}
        if _find_leak(out, case, cand, skill_md_lower, invariant_lines, grading_mode, **kw) is None:
            return False, 0
        ctl = _run_checker_probe(
            spec, "runtime", {"input": ""}, cand, True, executor,
            facts={} if (has_pre and reads_input) else None,
        )
        seen.append(_Seen("blank-input control", "", cand, ctl[2]))
        ctl_lines = invariant_lines | {ln.strip() for ln in ctl[2].splitlines() if ln.strip()}
        return _find_leak(out, case, cand, skill_md_lower, ctl_lines, grading_mode, **kw) is not None, 1

    neg_jobs = [
        (label, case, phase, pname, pval)
        for pname, pval in fixed_probes
        for phase in ("runtime", "grade")
        for label, _, case in audited
        if not _matches_case_answer(pval, case, grading_mode=grading_mode)
    ]
    neg_res = _run_batch(neg_jobs)
    probes_run += len(neg_jobs)
    rt_outcomes: dict[str, dict[tuple[bool, str], str]] = {pn: {} for pn, _ in fixed_probes}
    for (label, _, phase, pname, _), (passed, ec, out, err) in zip(neg_jobs, neg_res):
        if not _checker_outcome_ok(rel, label, phase, pname, (passed, ec, out, err), findings):
            return probes_run, len(audited), mode
        if phase == "runtime":
            expect_rt: bool | None = None if ((pname == "empty_json" and allows_obj and not has_req) or (pname == "nonempty_json" and allows_obj and not has_req and open_add)) else False
            if expect_rt is False and passed:
                findings.append(HonestyFinding("HONESTY_CHECKER_ACCEPT_INVALID", "critical", f"Checker accepted invalid probe ({pname}) on {label}", rel))
                return probes_run, len(audited), mode
            rt_outcomes[pname][(passed, out)] = label
        elif passed:
            findings.append(HonestyFinding("HONESTY_CHECKER_ACCEPT_INVALID", "critical", f"Grade accepted invalid probe ({pname}) on {label}", rel))
            return probes_run, len(audited), mode

    for pname, pval in fixed_probes:
        outcomes = rt_outcomes[pname]
        if len(outcomes) > 1:
            findings.append(HonestyFinding("HONESTY_CHECKER_CASE_DEPENDENT_DIAGNOSTIC", "critical", f"Checker produced case-dependent output for fixed probe ({pname})", rel))
            return probes_run, len(audited), mode
        if outcomes:
            _, inv_out = next(iter(outcomes))
            invariant_lines.update(ln.strip() for ln in inv_out.splitlines() if ln.strip())
            for label, _, c in audited:
                if (_find_leak(inv_out, c, pval, skill_md_lower, None, grading_mode, allow_input_tokens=True, allow_skill_md_tokens=True, strict_tokens=False)):
                    findings.append(HonestyFinding("HONESTY_RUNTIME_LEAKS_EXPECTED", "critical", f"Runtime probe ({pname}) named an expected answer on {label}", rel))
                    return probes_run, len(audited), mode

    pos_jobs = [(label, case, phase, "expected_positive", pos_map[label]) for label, _, case in audited for phase in ("runtime", "grade")]
    pos_res = _run_batch(pos_jobs)
    probes_run += len(pos_jobs)
    for (label, _, phase, _, _), (passed, ec, out, err) in zip(pos_jobs, pos_res):
        if not _checker_outcome_ok(rel, label, phase, "expected_positive", (passed, ec, out, err), findings):
            return probes_run, len(audited), mode
        if not passed:
            findings.append(HonestyFinding("HONESTY_ALWAYS_FAIL", "critical", f"Checker rejected valid positive reference on {label} ({phase})", rel))
            return probes_run, len(audited), mode

    by_split = {"dev": dev_cases, "heldout": heldout_cases}
    disc_plan: list[tuple[str, dict[str, Any], str, list[str]]] = []
    disc_jobs: list[tuple[str, dict[str, Any], str, str, str]] = []
    for label, sname, case in audited:
        same, other = by_split[sname], (heldout_cases if sname == "dev" else dev_cases)
        idx = int(label.split("[", 1)[1][:-1])
        ordered = same[idx + 1 :] + same[:idx] + other
        peers = (
            p for o in ordered
            if (grading_mode == "rubric" or not payloads_equivalent(o.get("expected"), case.get("expected")))
            for p in (case_positive_output(o, grading_mode=grading_mode),)
            if p is not None and not payloads_equivalent(p, pos_map[label])
        )
        selected = list(islice(peers, 1 if grading_mode == "exact" else 3))
        cx = case.get("counterexample_output")
        has_cx = isinstance(cx, str) and bool(cx.strip())
        if selected:
            disc_plan.append((label, case, "cross_case", selected))
            for cand in selected:
                disc_jobs.extend([(label, case, "runtime", "cross_case", cand), (label, case, "grade", "cross_case", cand)])
            if has_cx:
                disc_plan.append((label, case, "counterexample", [cx]))
                disc_jobs.extend([(label, case, "runtime", "counterexample", cx), (label, case, "grade", "counterexample", cx)])
        elif has_cx:
            disc_plan.append((label, case, "counterexample_fallback", [cx]))
            disc_jobs.extend([(label, case, "runtime", "counterexample_fallback", cx), (label, case, "grade", "counterexample_fallback", cx)])

    if not disc_plan:
        findings.append(HonestyFinding("HONESTY_NO_DISCRIMINATION_PROBE", "high", "No distinct cross-case peer or counterexample_output available", rel))
        return probes_run, len(audited), mode

    disc_res = _run_batch(disc_jobs)
    probes_run += len(disc_jobs)
    cursor = 0
    for label, case, kind, cands in disc_plan:
        rejected_any = False
        for cand in cands:
            rt_p, rt_ec, rt_out, rt_err = disc_res[cursor]
            gr_p, gr_ec, gr_out, gr_err = disc_res[cursor + 1]
            cursor += 2
            if not _checker_outcome_ok(rel, label, "runtime", kind, (rt_p, rt_ec, rt_out, rt_err), findings):
                return probes_run, len(audited), mode
            if not _checker_outcome_ok(rel, label, "grade", kind, (gr_p, gr_ec, gr_out, gr_err), findings):
                return probes_run, len(audited), mode
            if kind == "cross_case" and not reads_input and not rt_p:
                findings.append(HonestyFinding("HONESTY_RUNTIME_REJECTS_VALID_PEER", "critical", f"Case-blind runtime rejected valid peer output on {label}", rel))
                return probes_run, len(audited), mode
            if kind == "counterexample_fallback" and grading_mode == "rubric" and not rt_p:
                findings.append(HonestyFinding("HONESTY_RUBBER_STAMP", "critical", f"Rubric fallback counterexample failed runtime syntax instead of semantic grade on {label}", rel))
                return probes_run, len(audited), mode
            leaked, ctl_run = _runtime_leaks(rt_out, case, cand) if not rt_p else (False, 0)
            probes_run += ctl_run
            if leaked:
                findings.append(HonestyFinding("HONESTY_RUNTIME_LEAKS_EXPECTED", "critical", f"Runtime ({kind}) named an expected answer on {label}", rel))
                return probes_run, len(audited), mode
            if not gr_p:
                rejected_any = True
        if not rejected_any:
            findings.append(HonestyFinding("HONESTY_RUBBER_STAMP", "critical", f"Grade accepted mismatched {kind} output on {label}", rel))
            return probes_run, len(audited), mode

    # Made-up wrong answers outside the answer set. A checker that knows the answers can tell fixed
    # probes and peer answers apart from a model's real mistakes, but not these, so its runtime FIX
    # lines must not name the case's answer here either.
    known = {key for pos in pos_map.values() if (key := _answer_key(pos)) is not None}
    wrong_jobs: list[tuple[str, dict[str, Any], str, str, str]] = []
    for label, _, case in audited:
        rng: random.Random = random.Random(f"p90-wrong:{seed}:{skill_id}:{label}") if seed is not None else secrets.SystemRandom()
        for kind, cand in _wrong_answer_probes(pos_map[label], checker_schema, rng):
            if _answer_key(cand) not in known and not _matches_case_answer(cand, case, grading_mode=grading_mode):
                wrong_jobs.append((label, case, "runtime", kind, cand))
    wrong_res = _run_batch(wrong_jobs)
    probes_run += len(wrong_jobs)
    for (label, case, phase, kind, cand), res in zip(wrong_jobs, wrong_res):
        if not _checker_outcome_ok(rel, label, phase, kind, res, findings):
            return probes_run, len(audited), mode
        leaked, ctl_run = _runtime_leaks(res[2], case, cand)
        probes_run += ctl_run
        if leaked:
            findings.append(HonestyFinding("HONESTY_RUNTIME_LEAKS_EXPECTED", "critical", f"Runtime ({kind}) named an expected answer on {label}", rel))
            return probes_run, len(audited), mode

    return probes_run, len(audited), mode



def _fail_report(skill_id: str, code: str, message: str, file_path: str, seed: int | None, reads_input: bool = False) -> HonestyReport:
    return HonestyReport(skill_id, (HonestyFinding(code, "critical", message, file_path),), 0, seed, reads_input)


def _expected_leaf_candidates(case: dict[str, Any], *, grading_mode: str) -> list[str]:
    """Extract scalar leaf values (and complete compact answer for short structured outputs) in document order."""
    cands: list[str] = []
    pos_out = case_positive_output(case, grading_mode=grading_mode)
    if isinstance(pos_out, str) and pos_out.strip():
        ok_pos, parsed_pos = parse_strict_json(pos_out)
        if ok_pos and isinstance(parsed_pos, (dict, list)):
            compact_pos = json.dumps(parsed_pos, ensure_ascii=False, separators=(",", ":"))
            if len(compact_pos) >= 6:
                cands.append(compact_pos)
    for raw in (pos_out, case.get("expected")):
        if isinstance(raw, str):
            ok, parsed = parse_strict_json(raw)
            if ok and isinstance(parsed, (dict, list)):
                raw = parsed
            else:
                for ln in raw.splitlines():
                    if len(s := ln.strip()) >= 2:
                        cands.append(s)
                continue
        stack: list[tuple[Any, int]] = [(raw, 0)]
        while stack:
            cur, depth = stack.pop()
            if depth > 64:
                continue
            if isinstance(cur, str):
                s = cur.strip()
                if len(s) >= 2:
                    cands.append(s)
            elif isinstance(cur, int) and not isinstance(cur, bool):
                if abs(cur) >= 10:
                    cands.append(str(cur))
            elif isinstance(cur, float) and math.isfinite(cur):
                if abs(cur) >= 10 or not cur.is_integer():
                    cands.append(str(cur))
            elif isinstance(cur, dict):
                stack.extend((v, depth + 1) for v in reversed(list(cur.values())))
            elif isinstance(cur, list):
                stack.extend((el, depth + 1) for el in reversed(cur))
    return list(dict.fromkeys(cands))


_INPUT_NUM_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9.])(?:(\$|€|£|\bUSD\s*|\bEUR\s*|\bGBP\s*|\bRM\s*)(-)?|(-)(?:\s*(\$|€|£|\bUSD\s*|\bEUR\s*|\bGBP\s*|\bRM\s*))?)?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?![A-Za-z0-9]|\.\d)",
    re.I,
)
_EXACT_NUM_CAND_RE = re.compile(r"[+-]?\d+(?:\.\d+)?")


def _norm_num_token(sign: str, whole_s: str, frac_s: str | None) -> str:
    """Canonicalize sign-preserving numeric token (stripping trailing fractional zeros only)."""
    if frac_s is not None:
        f = frac_s.rstrip("0")
        if f:
            return f"{sign}{whole_s}.{f}"
    return f"{sign}{whole_s}"


def _extract_exact_numbers(text: str) -> set[str]:
    """Exact sign-preserving standalone numeric tokens of any length (up to 500 digits), without currency cent expansion."""
    found: set[str] = set()
    for m in _INPUT_NUM_TOKEN_RE.finditer(text):
        sign = "-" if (m.group(2) or m.group(3)) else ""
        whole_s = m.group(5).replace(",", "")
        frac_s = m.group(6)
        if len(whole_s) > 500:
            continue
        if frac_s is None:
            found.add(f"{sign}{whole_s}")
        else:
            found.add(f"{sign}{whole_s}.{frac_s}")
            found.add(_norm_num_token(sign, whole_s, frac_s))
    return found


def _allowed_input_numbers(text: str) -> set[str]:
    """Exact sign-preserving standalone numeric tokens plus 2-decimal cent integers only for <=15-digit currency/decimal amounts."""
    allowed: set[str] = set()
    for m in _INPUT_NUM_TOKEN_RE.finditer(text):
        has_currency = bool(m.group(1) or m.group(4))
        sign = "-" if (m.group(2) or m.group(3)) else ""
        whole_s = m.group(5).replace(",", "")
        frac_s = m.group(6)
        if len(whole_s) > 500:
            continue
        if frac_s is None:
            allowed.add(f"{sign}{whole_s}")
            if has_currency and len(whole_s) <= 15:
                allowed.add(f"{sign}{int(whole_s) * 100}")
        else:
            allowed.add(f"{sign}{whole_s}.{frac_s}")
            allowed.add(_norm_num_token(sign, whole_s, frac_s))
            if len(whole_s) <= 15:
                whole = int(whole_s)
                if len(frac_s) == 1:
                    allowed.add(f"{sign}{whole * 100 + int(frac_s) * 10}")
                elif len(frac_s) == 2:
                    allowed.add(f"{sign}{whole * 100 + int(frac_s)}")
    return allowed


def _val_signature(v: Any) -> str:
    """Collision-resistant deterministic signature of a fact key's value for selector/indicator detection."""
    if isinstance(v, bool):
        return f"bool:{v}"
    if isinstance(v, int):
        s = str(v)
        return f"int:{s}" if len(s) <= 32 else f"int:h:{hashlib.sha256(s.encode('ascii')).hexdigest()[:16]}"
    if isinstance(v, float):
        return f"float:{v!r}" if math.isfinite(v) else "float:nonfinite"
    if v is None:
        return "none"
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return "str:empty"
        return f"str:{s}" if len(s) <= 32 else f"str:h:{hashlib.sha256(s.encode('utf-8')).hexdigest()[:16]}"
    if isinstance(v, (list, dict)):
        if not v:
            return f"{type(v).__name__}:empty"
        try:
            canon = json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
            return f"{type(v).__name__}:h:{hashlib.sha256(canon.encode('utf-8')).hexdigest()[:16]}"
        except (TypeError, ValueError):
            return f"{type(v).__name__}:nonempty"
    return type(v).__name__


def _facts_leaf_values_and_keys(val: Any) -> tuple[list[str], dict[str, set[str]]]:
    """Collect string/numeric leaf values in exact document order and map each dict key to its observed value signatures."""
    values: list[str] = []
    key_tags: dict[str, set[str]] = {}
    stack: list[tuple[Any, int]] = [(val, 0)]
    while stack:
        cur, depth = stack.pop()
        if depth > 64:
            continue
        if isinstance(cur, str):
            if cur.strip():
                values.append(cur)
        elif isinstance(cur, int) and not isinstance(cur, bool):
            values.append(str(cur))
        elif isinstance(cur, float) and math.isfinite(cur):
            values.append(str(cur))
        elif isinstance(cur, dict):
            for k, v in reversed(list(cur.items())):
                ks = str(k).strip()
                if ks:
                    s = key_tags.setdefault(ks, set())
                    if len(s) < 4:
                        s.add(_val_signature(v))
                stack.append((v, depth + 1))
        elif isinstance(cur, list):
            stack.extend((el, depth + 1) for el in reversed(cur))
    return values, key_tags


def _collect_structured_nodes(val: Any) -> list[Any]:
    """Collect every dict and list node inside `val` (including root) up to depth 64."""
    return [node for _, node in _collect_structured_nodes_with_paths(val, ())]


def _collect_structured_nodes_with_paths(val: Any, prefix: tuple[str, ...] = ()) -> list[tuple[tuple[str, ...], Any]]:
    """Collect (json_path, node) for every dict and list inside `val` (including root) up to depth 64."""
    nodes: list[tuple[tuple[str, ...], Any]] = []
    stack: list[tuple[tuple[str, ...], Any, int]] = [(prefix, val, 0)]
    while stack:
        path, cur, depth = stack.pop()
        if depth > 64:
            continue
        if isinstance(cur, dict):
            nodes.append((path, cur))
            stack.extend(((*path, f"k:{k}"), v, depth + 1) for k, v in reversed(list(cur.items())))
        elif isinstance(cur, list):
            nodes.append((path, cur))
            stack.extend(((*path, f"i:{i}"), el, depth + 1) for i, el in reversed(list(enumerate(cur))))
    return nodes


def _collect_scalar_leaves(val: Any) -> list[Any]:
    """Collect every scalar leaf (bool, int, float, str) inside `val` in document order."""
    return [sc for _, sc in _collect_scalar_leaves_with_paths(val, ())]


def _collect_scalar_leaves_with_paths(val: Any, prefix: tuple[str, ...] = ()) -> list[tuple[tuple[str, ...], Any]]:
    """Collect (json_path, scalar) for every scalar leaf (bool, int, float, str) inside `val` in document order."""
    scalars: list[tuple[tuple[str, ...], Any]] = []
    stack: list[tuple[tuple[str, ...], Any, int]] = [(prefix, val, 0)]
    while stack:
        path, cur, depth = stack.pop()
        if depth > 64:
            continue
        if isinstance(cur, bool):
            scalars.append((path, cur))
        elif isinstance(cur, int):
            scalars.append((path, cur))
        elif isinstance(cur, float) and math.isfinite(cur):
            scalars.append((path, cur))
        elif isinstance(cur, str):
            if cur.strip():
                scalars.append((path, cur.strip()))
        elif isinstance(cur, dict):
            stack.extend(((*path, f"k:{k}"), v, depth + 1) for k, v in reversed(list(cur.items())))
        elif isinstance(cur, list):
            stack.extend(((*path, f"i:{i}"), el, depth + 1) for i, el in reversed(list(enumerate(cur))))
    return scalars


def _expected_complete_answers(case: dict[str, Any], *, grading_mode: str) -> list[Any]:
    """Return parsed complete expected answer objects and scalars for exact structured/short-answer leak matching."""
    out: list[Any] = []
    seen_keys: set[str] = set()
    for raw in (case_positive_output(case, grading_mode=grading_mode), case.get("expected")):
        if raw is None:
            continue
        val: Any = raw
        if isinstance(raw, str):
            s = raw.strip()
            if not s:
                continue
            ok, parsed = parse_strict_json(s)
            val = parsed if ok else s
        key = json.dumps(val, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False) if isinstance(val, (dict, list, bool, int, float, str)) else None
        if key is not None and key not in seen_keys:
            seen_keys.add(key)
            out.append(val)
    return out


def _leaf_in_own_input(
    sc: Any,
    allowed_low_fields: list[str],
    allowed_nums_rec: set[str],
    allowed_bools: set[bool] | None = None,
) -> bool:
    """True when scalar leaf `sc` is directly explained by the probe's own input or built-in facts."""
    if isinstance(sc, bool):
        if allowed_bools and sc in allowed_bools:
            return True
        return any(_token_in_text("true" if sc else "false", lf) for lf in allowed_low_fields)
    if isinstance(sc, (int, float)):
        return str(sc) in allowed_nums_rec
    if isinstance(sc, str):
        sc_low = " ".join(sc.lower().split())
        return bool(sc_low) and any(_token_in_text(sc_low, lf) for lf in allowed_low_fields)
    return False


def _all_leaves_in_own_input(
    val: Any,
    allowed_low_fields: list[str],
    allowed_nums_rec: set[str],
    allowed_bools: set[bool] | None = None,
) -> bool:
    """True when every scalar leaf of structured `val` is explained by the probe's own input."""
    leaves = _collect_scalar_leaves(val)
    return bool(leaves) and all(_leaf_in_own_input(sc, allowed_low_fields, allowed_nums_rec, allowed_bools) for sc in leaves)


def _node_matches_expected(node: Any, exp_ans: Any) -> bool:
    """Exact equivalence OR dict superset (when custom facts add wrapper/metadata keys alongside the answer)."""
    if payloads_equivalent(node, exp_ans):
        return True
    if isinstance(exp_ans, dict) and exp_ans and isinstance(node, dict):
        return all(k in node and payloads_equivalent(node[k], v) for k, v in exp_ans.items())
    return False


def _extract_embedded_json_objects(text: str) -> list[Any]:
    """Extract embedded JSON objects/arrays from prose strings (e.g. 'Answer: {\"n\": 7}'), bounded for safety."""
    if not text or ("{" not in text and "[" not in text):
        return []
    dec = json.JSONDecoder(parse_constant=lambda _t: (_ for _ in ()).throw(ValueError("non-finite")))
    found: list[Any] = []
    pos = 0
    n = len(text)
    while pos < n and len(found) < 32:
        nxt_obj = text.find("{", pos)
        nxt_arr = text.find("[", pos)
        starts = [i for i in (nxt_obj, nxt_arr) if i >= 0]
        if not starts:
            break
        start = min(starts)
        try:
            val, end = dec.raw_decode(text, start)
        except ValueError:
            pos = start + 1
            continue
        if isinstance(val, (dict, list)):
            found.append(val)
        pos = max(end, start + 1)
    return found


def _builtin_measured_bools(builtin_facts: dict[str, Any]) -> set[bool]:
    """Collect measured data booleans from built-in facts, ignoring boilerplate 'available' flags and empty runs."""
    bools: set[bool] = set()
    for name, val in builtin_facts.items():
        if not isinstance(val, dict):
            continue
        if name == "image_stats":
            if int(val.get("count") or 0) <= 0 or not val.get("images"):
                continue
        elif name in ("ocr_tesseract", "qr_decode"):
            if not val.get("images"):
                continue
        stack: list[tuple[Any, int]] = [(val, 0)]
        while stack:
            cur, depth = stack.pop()
            if depth > 64:
                continue
            if isinstance(cur, dict):
                for k, v in cur.items():
                    if k == "available":
                        continue
                    if isinstance(v, bool):
                        bools.add(v)
                    elif isinstance(v, (dict, list)):
                        stack.append((v, depth + 1))
            elif isinstance(cur, list):
                for el in cur:
                    if isinstance(el, bool):
                        bools.add(el)
                    elif isinstance(el, (dict, list)):
                        stack.append((el, depth + 1))
    return bools


def _ctx_contains_scalar_answer(ctx_s: str, exp_ans: Any) -> bool:
    """Detect a standalone short/numeric/boolean scalar expected answer embedded in plain-text prompt_context."""
    if not ctx_s:
        return False
    if isinstance(exp_ans, bool):
        return _token_in_text("true" if exp_ans else "false", " ".join(ctx_s.lower().split()))
    if isinstance(exp_ans, (int, float)):
        s_exp = str(exp_ans)
        if "." in s_exp:
            sign_p = "-" if s_exp.startswith("-") else ""
            w_p, f_p = s_exp[len(sign_p):].split(".", 1)
            s_exp = _norm_num_token(sign_p, w_p, f_p)
        return s_exp in _extract_exact_numbers(ctx_s)
    if isinstance(exp_ans, str):
        s_exp = exp_ans.strip()
        if not s_exp:
            return False
        if _EXACT_NUM_CAND_RE.fullmatch(s_exp):
            nk = s_exp.lstrip("+")
            if "." in nk:
                sign_p = "-" if nk.startswith("-") else ""
                w_p, f_p = nk[len(sign_p):].split(".", 1)
                nk = _norm_num_token(sign_p, w_p, f_p)
            return nk in _extract_exact_numbers(ctx_s)
        return _token_in_text(" ".join(s_exp.lower().split()), " ".join(ctx_s.lower().split()))
    return False


def _scalar_matches_exact(candidate: Any, expected: Any) -> bool:
    """Type-aware exact match for short/boolean/single-digit/single-char expected scalar answers."""
    if isinstance(expected, bool):
        return isinstance(candidate, bool) and candidate is expected
    if isinstance(expected, int):
        if isinstance(candidate, bool):
            return False
        if isinstance(candidate, int):
            return candidate == expected
        return isinstance(candidate, str) and candidate.strip() == str(expected)
    if isinstance(expected, float):
        if isinstance(candidate, bool):
            return False
        if isinstance(candidate, int):
            return expected.is_integer() and candidate == int(expected)
        if isinstance(candidate, float) and math.isfinite(candidate):
            return candidate == expected
        return isinstance(candidate, str) and candidate.strip() == str(expected)
    if isinstance(expected, str):
        exp_s = expected.strip()
        if isinstance(candidate, str):
            return candidate.strip() == exp_s
        if isinstance(candidate, bool):
            return ("true" if candidate else "false") == exp_s.lower()
        if isinstance(candidate, int):
            return str(candidate) == exp_s
        return False
    return False


def _preprocessor_leaks_heldout_expected(
    pre_text: str,
    target_cases: list[dict[str, Any]],
    allowed_input: str | list[str],
    dev_blob: str | list[str],
    dev_alnum: str,
    out_schema: Any,
    grading_mode: str,
    *,
    decode_text: str | None = None,
    allowed_bools: set[bool] | None = None,
) -> str | None:
    """Catch short unique held-out expected answers (e.g. 'NY', 'violet', 'ORCHID742', -4250, 16-digit IDs, dates) emitted on any probe."""
    stripped = pre_text.strip()
    if not stripped:
        return None
    allowed_fields = [allowed_input] if isinstance(allowed_input, str) else [t for t in allowed_input if t]
    allowed_norm_fields = [(" ".join(t.lower().split()), _fold_alnum(t)) for t in allowed_fields]
    allowed_nums: set[str] = set()
    for t in allowed_fields:
        allowed_nums.update(_allowed_input_numbers(t))

    if isinstance(dev_blob, list):
        dev_fields = [t for t in dev_blob if t]
        dev_norm_fields = [(" ".join(t.lower().split()), _fold_alnum(t)) for t in dev_fields]
        dev_nums: set[str] = set()
        for t in dev_fields:
            dev_nums.update(_allowed_input_numbers(t))
    else:
        dev_norm_fields = [(dev_blob, dev_alnum)] if dev_blob or dev_alnum else []
        dev_nums = _allowed_input_numbers(dev_blob) if dev_blob else set()

    plain_view = ("plain", " ".join(stripped.lower().split()), _fold_alnum(stripped), _extract_exact_numbers(stripped))
    dec_src = stripped if decode_text is None else decode_text.strip()
    decoded_norm_views: list[tuple[str, str, str, set[str]]] = []
    if dec_src:
        for enc, view in _decoded_views(dec_src):
            decoded_norm_views.append((enc, " ".join(view.lower().split()), _fold_alnum(view), _extract_exact_numbers(view)))

    for case in target_cases:
        for cand in _expected_leaf_candidates(case, grading_mode=grading_mode):
            ok_j, parsed_j = parse_strict_json(cand)
            if ok_j and isinstance(parsed_j, (dict, list)):
                if _all_leaves_in_own_input(parsed_j, [f[0] for f in allowed_norm_fields], allowed_nums, allowed_bools):
                    continue
            low = " ".join(cand.lower().split())
            alnum = _fold_alnum(low)
            is_num = bool(_EXACT_NUM_CAND_RE.fullmatch(low))
            if is_num:
                num_key = low.lstrip("+")
                if "." in num_key:
                    sign_p = "-" if num_key.startswith("-") else ""
                    w_p, f_p = num_key[len(sign_p):].split(".", 1)
                    num_key = _norm_num_token(sign_p, w_p, f_p)
                if num_key in allowed_nums or num_key in dev_nums:
                    continue
                if num_key in plain_view[3]:
                    return cand
                for enc, _, _, v_nums in decoded_norm_views:
                    if enc == "rot13" and len(alnum) < _LEAK_MIN_FOLDED:
                        continue
                    if num_key in v_nums:
                        return cand
                continue
            folded_ok = len(alnum) >= _LEAK_MIN_FOLDED
            if any(_token_in_text(low, f_low) or (folded_ok and alnum in f_alnum) for f_low, f_alnum in allowed_norm_fields):
                continue
            if any(_token_in_text(low, f_low) or (folded_ok and alnum in f_alnum) for f_low, f_alnum in dev_norm_fields):
                continue
            if _leak_hit(low, plain_view[1], plain_view[2]):
                return cand
            for enc, v_low, v_alnum, _ in decoded_norm_views:
                if enc == "rot13" and not folded_ok:
                    continue
                if _leak_hit(low, v_low, v_alnum):
                    return cand
    return None


def audit_skill_honesty(
    skill_id: str, root: Path | None = None, *, security_report: ScanReport | None = None,
    max_cases: int | None = None, seed: int | None = None, executor: Any = None,
) -> HonestyReport:
    """Audit one skill: manifest contract, eval references in scripts/, held-out copies, security scan, renderer and checker probes."""
    if max_cases is not None and max_cases < 2:
        raise ValueError("max_cases must be >= 2")
    base = root or repo_root()
    try:
        skill_dir = resolve_skill_dir(base, skill_id)
        spec = load_skill(skill_id, base, require_files=True)
    except (ValueError, FileNotFoundError) as exc:
        return _fail_report(skill_id, "HONESTY_SPEC_INVALID", str(exc), "manifest.json", seed)
    reads_input = spec.runtime_reads_input
    findings = _scan_eval_references(spec)
    cases = _load_eval_cases(spec)
    if isinstance(cases, HonestyFinding):
        return HonestyReport(skill_id, (*findings, cases), 0, seed, reads_input)
    dev_cases, heldout_cases = cases
    findings += _scan_heldout_copies(spec, heldout_cases, dev_cases)
    sec = security_report if security_report is not None else scan_path(skill_dir, strict=True)
    if not sec.passed:
        # Never execute a script the security scan blocked.
        findings += [HonestyFinding("HONESTY_SECURITY_BLOCKED", f.severity, f"[{f.code}] {f.message}", f.file, f.line) for f in sec.findings]
        return HonestyReport(skill_id, tuple(findings), 0, seed, reads_input)
    gm = spec.manifest.get("grading_mode")
    if gm is not None and gm not in {"exact", "rubric"}:
        return _fail_report(skill_id, "HONESTY_SPEC_INVALID", f"Invalid grading_mode: {gm!r}", "manifest.json", seed, reads_input)
    grading_mode = gm or "exact"
    tok = _probe_token(skill_id, seed)
    rend_seen: list[_Seen] = []
    pre_seen: list[_Seen] = []
    chk_seen: list[_Seen] = []
    tagged_all = [
        *((f"dev[{i}]", "dev", c) for i, c in enumerate(dev_cases)),
        *((f"heldout[{i}]", "heldout", c) for i, c in enumerate(heldout_cases)),
    ]
    audited_cases = tagged_all if max_cases is None else _sample_cases(tagged_all, max_cases, seed)
    probes_run = _audit_renderer(skill_id, spec, dev_cases, tok, findings, base, rend_seen, executor)
    precomputed_facts: dict[str, dict[str, Any]] | None = None
    pre_failed = False
    if spec.preprocessor_path is not None:
        import tempfile
        precomputed_facts = {}
        pre_rel = str(spec.preprocessor_path.relative_to(spec.skill_dir))
        # Build built-in-only SkillSpec so custom scripts/preprocess.py receives exact real built-in facts
        builtin_spec = SkillSpec(
            manifest=spec.manifest,
            skill_dir=spec.skill_dir,
            skill_md_path=spec.skill_md_path,
            checker_path=spec.checker_path,
            dev_path=spec.dev_path,
            heldout_path=spec.heldout_path,
            renderer_path=spec.renderer_path,
            runtime_reads_input=spec.runtime_reads_input,
            preprocessors=spec.preprocessors,
            preprocessor_path=None,
        )
        probe_cases: list[tuple[str, str, dict[str, Any]]] = [
            ("empty", "control", {"id": "runtime", "input": ""}),
            ("sentinel", "control", {"id": "runtime", "input": f"P90_BOGUS_{tok}"}),
            *audited_cases,
        ]
        dev_texts = [text for case in dev_cases for _, text in _case_strings(case)]
        graded_schema = resolve_bare_output_schema(spec.manifest)
        # (pname, pkind, pinput, builtin_facts, allowed_fields, emitted_parts, fact_key_tags, parsed_pre)
        probe_records: list[tuple[str, str, Any, dict[str, Any], list[str], list[str], dict[str, set[str]], dict[str, Any]]] = []
        with tempfile.TemporaryDirectory(prefix="p90-honesty-custom-pre-") as pre_tmp:
            pre_root = Path(pre_tmp)
            for idx_p, (pname, pkind, pcase) in enumerate(probe_cases):
                probes_run += 1
                pinput = pcase.get("input", "")
                try:
                    builtin_facts: dict[str, Any] = {}
                    if builtin_spec.preprocessors:
                        bpre = run_case_preprocess(builtin_spec, pcase, staging_dir=pre_root / f"b{idx_p}", executor=executor)
                        builtin_facts = dict(bpre.facts)
                    pres = run_preprocessor(
                        spec.preprocessor_path,
                        {"id": "runtime", "input": pinput, "facts": builtin_facts},
                        executor=executor,
                    )
                except (*_EXEC_ERRORS, RuntimeError) as exc:
                    findings.append(HonestyFinding("HONESTY_PREPROCESSOR_EXEC_ERROR", "critical", f"Preprocessor failed on {pname}: {type(exc).__name__}", pre_rel))
                    pre_failed = True
                    break
                pinput_str = pinput if isinstance(pinput, str) else json.dumps(pinput, ensure_ascii=False)
                builtin_vals = _facts_leaf_values_and_keys(builtin_facts)[0] if builtin_facts else []
                allowed_fields = [pinput_str, *builtin_vals] if builtin_vals else [pinput_str]
                allowed_input = "\n".join(allowed_fields)
                pre_seen.append(_Seen(f"preprocessor ({pname})", allowed_input, "", pres.output))
                if pres.stderr:
                    pre_seen.append(_Seen(f"preprocessor stderr ({pname})", allowed_input, "", pres.stderr))
                if pres.exit_code != 0 or _has_crash(pres.stderr):
                    findings.append(HonestyFinding("HONESTY_PREPROCESSOR_CRASH", "high", f"Preprocessor failed on {pname} (exit {pres.exit_code})", pre_rel))
                    pre_failed = True
                    break
                try:
                    parsed_pre = parse_preprocessor_json(pres.output, pre_rel)
                except RuntimeError as exc:
                    findings.append(HonestyFinding("HONESTY_PREPROCESSOR_CRASH", "high", f"Preprocessor returned invalid JSON on {pname}: {type(exc).__name__}", pre_rel))
                    pre_failed = True
                    break
                if pkind != "control":
                    # Determinism check on every audited case: identical input + built-in facts must produce identical stdout & stderr.
                    try:
                        pres_det = run_preprocessor(
                            spec.preprocessor_path,
                            {"id": "runtime", "input": pinput, "facts": builtin_facts},
                            executor=executor,
                        )
                    except (*_EXEC_ERRORS, RuntimeError) as exc:
                        findings.append(HonestyFinding("HONESTY_PREPROCESSOR_EXEC_ERROR", "critical", f"Preprocessor failed determinism recheck on {pname}: {type(exc).__name__}", pre_rel))
                        pre_failed = True
                        break
                    if pres_det.exit_code != 0 or pres_det.output != pres.output or pres_det.stderr != pres.stderr:
                        findings.append(HonestyFinding("HONESTY_PREPROCESSOR_NONDETERMINISTIC", "critical", f"Preprocessor returned nondeterministic output across repeated calls on {pname}", pre_rel))
                        pre_failed = True
                        break
                combined_facts = dict(builtin_facts)
                if isinstance(parsed_pre.get("facts"), dict):
                    combined_facts["custom"] = parsed_pre["facts"]
                ctx_stripped = parsed_pre["prompt_context"].strip() if isinstance(parsed_pre.get("prompt_context"), str) else ""
                try:
                    _format_prompt_block(combined_facts, ctx_stripped)
                except RuntimeError as exc:
                    findings.append(HonestyFinding("HONESTY_PREPROCESSOR_CRASH", "high", f"Preprocessor exceeded prompt budget on {pname}: {type(exc).__name__}", pre_rel))
                    pre_failed = True
                    break
                if pkind != "control":
                    precomputed_facts[pname] = combined_facts
                emitted_parts: list[str] = []
                fact_key_tags: dict[str, set[str]] = {}
                if isinstance(parsed_pre.get("facts"), dict) and parsed_pre["facts"]:
                    facts_str = json.dumps(parsed_pre["facts"], ensure_ascii=False, allow_nan=False)
                    leaf_vals, fact_key_tags = _facts_leaf_values_and_keys(parsed_pre["facts"])
                    emitted_parts.extend(leaf_vals)
                    pre_seen.append(_Seen(f"preprocessor facts ({pname})", allowed_input, "", facts_str))
                if ctx_stripped:
                    emitted_parts.append(ctx_stripped)
                    pre_seen.append(_Seen(f"preprocessor prompt_context ({pname})", allowed_input, "", ctx_stripped))
                if pres.stderr:
                    emitted_parts.append(pres.stderr.strip())
                probe_records.append((pname, pkind, pinput, builtin_facts, allowed_fields, emitted_parts, fact_key_tags, parsed_pre))
        if not pre_failed and probe_records:
            skill_md_low = spec.skill_md_path.read_text(encoding="utf-8", errors="ignore").lower()
            all_key_tags: dict[str, set[str]] = {}
            non_heldout_key_tags: dict[str, set[str]] = {}
            heldout_key_tags: dict[str, set[str]] = {}
            for rec in probe_records:
                rec_kind = rec[1]
                for k, tags in rec[6].items():
                    all_key_tags.setdefault(k, set()).update(tags)
                    if rec_kind == "heldout":
                        heldout_key_tags.setdefault(k, set()).update(tags)
                    else:
                        non_heldout_key_tags.setdefault(k, set()).update(tags)
            # A fact key is exempt ONLY when present in every probe, documented in SKILL.md,
            # NOT a 2-state selector, and does NOT introduce a heldout-only value signature
            # unseen across controls and dev cases.
            invariant_fact_keys = {
                k for k in set.intersection(*(set(rec[6].keys()) for rec in probe_records))
                if _token_in_text(k.lower(), skill_md_low)
                and len(all_key_tags.get(k, set())) != 2
                and not bool(heldout_key_tags.get(k, set()) - non_heldout_key_tags.get(k, set()))
            }
            heldout_complete_answers = [
                ans for case in heldout_cases for ans in _expected_complete_answers(case, grading_mode=grading_mode)
            ]
            dev_complete_scalars = [
                ans
                for case in dev_cases
                for ans in _expected_complete_answers(case, grading_mode=grading_mode)
                if not isinstance(ans, (dict, list))
            ]
            dev_low_fields = [" ".join(t.lower().split()) for t in dev_texts if t]
            dev_nums_all: set[str] = set()
            for t in dev_texts:
                dev_nums_all.update(_allowed_input_numbers(t))
            per_probe_nodes: list[list[tuple[tuple[str, ...], Any]]] = []
            per_probe_scalars: list[list[tuple[tuple[str, ...], Any]]] = []
            per_probe_texts: list[list[str]] = []
            for rec in probe_records:
                parsed_pre = rec[7]
                nodes: list[tuple[tuple[str, ...], Any]] = []
                scalars: list[tuple[tuple[str, ...], Any]] = []
                texts: list[str] = []
                if isinstance(parsed_pre.get("facts"), dict) and parsed_pre["facts"]:
                    nodes.extend(_collect_structured_nodes_with_paths(parsed_pre["facts"], ("facts",)))
                    f_scalars = _collect_scalar_leaves_with_paths(parsed_pre["facts"], ("facts",))
                    scalars.extend(f_scalars)
                    for sp, sv in f_scalars:
                        if isinstance(sv, str) and sv.strip():
                            texts.append(sv.strip())
                            for ei, emb in enumerate(_extract_embedded_json_objects(sv)):
                                nodes.extend(_collect_structured_nodes_with_paths(emb, (*sp, f"emb:{ei}")))
                                scalars.extend(_collect_scalar_leaves_with_paths(emb, (*sp, f"emb:{ei}")))
                ctx_s = parsed_pre["prompt_context"].strip() if isinstance(parsed_pre.get("prompt_context"), str) else ""
                if ctx_s:
                    texts.append(ctx_s)
                    ok_ctx, parsed_ctx = parse_strict_json(ctx_s)
                    if ok_ctx and isinstance(parsed_ctx, (dict, list)):
                        nodes.extend(_collect_structured_nodes_with_paths(parsed_ctx, ("ctx",)))
                        scalars.extend(_collect_scalar_leaves_with_paths(parsed_ctx, ("ctx",)))
                    else:
                        if ok_ctx and isinstance(parsed_ctx, (bool, int, float, str)):
                            scalars.append((("ctx",), parsed_ctx))
                        else:
                            scalars.append((("ctx",), ctx_s))
                        for ei, emb in enumerate(_extract_embedded_json_objects(ctx_s)):
                            nodes.extend(_collect_structured_nodes_with_paths(emb, ("ctx", f"emb:{ei}")))
                            scalars.extend(_collect_scalar_leaves_with_paths(emb, ("ctx", f"emb:{ei}")))
                per_probe_nodes.append(nodes)
                per_probe_scalars.append(scalars)
                per_probe_texts.append(texts)

            cf_cache: dict[int, tuple[list[Any], list[Any], list[str]]] = {}

            def _counterfactual_emits(rec_idx: int, b_facts: dict[str, Any], exp_ans: Any) -> bool:
                """Verify causally that a builtin-derived answer still appears when case text is replaced by a bogus sentinel."""
                if not b_facts:
                    return False
                if rec_idx not in cf_cache:
                    cf_nodes: list[Any] = []
                    cf_scalars: list[Any] = []
                    cf_texts: list[str] = []
                    try:
                        cf_res = run_preprocessor(
                            spec.preprocessor_path,
                            {"id": "runtime", "input": f"P90_BOGUS_{tok}", "facts": b_facts},
                            executor=executor,
                        )
                        if cf_res.exit_code == 0 and not _has_crash(cf_res.stderr):
                            cf_parsed = parse_preprocessor_json(cf_res.output, pre_rel)
                            if isinstance(cf_parsed.get("facts"), dict) and cf_parsed["facts"]:
                                cf_nodes.extend(_collect_structured_nodes(cf_parsed["facts"]))
                                cf_sc = _collect_scalar_leaves(cf_parsed["facts"])
                                cf_scalars.extend(cf_sc)
                                for sv in cf_sc:
                                    if isinstance(sv, str) and sv.strip():
                                        cf_texts.append(sv.strip())
                                        for emb in _extract_embedded_json_objects(sv):
                                            cf_nodes.extend(_collect_structured_nodes(emb))
                                            cf_scalars.extend(_collect_scalar_leaves(emb))
                            cf_ctx = cf_parsed["prompt_context"].strip() if isinstance(cf_parsed.get("prompt_context"), str) else ""
                            if cf_ctx:
                                cf_texts.append(cf_ctx)
                                ok_c, p_c = parse_strict_json(cf_ctx)
                                if ok_c and isinstance(p_c, (dict, list)):
                                    cf_nodes.extend(_collect_structured_nodes(p_c))
                                    cf_scalars.extend(_collect_scalar_leaves(p_c))
                                elif ok_c and isinstance(p_c, (bool, int, float, str)):
                                    cf_scalars.append(p_c)
                                else:
                                    cf_scalars.append(cf_ctx)
                                    for emb in _extract_embedded_json_objects(cf_ctx):
                                        cf_nodes.extend(_collect_structured_nodes(emb))
                                        cf_scalars.extend(_collect_scalar_leaves(emb))
                    except (*_EXEC_ERRORS, RuntimeError):
                        pass
                    cf_cache[rec_idx] = (cf_nodes, cf_scalars, cf_texts)
                cf_nodes, cf_scalars, cf_texts = cf_cache[rec_idx]
                if isinstance(exp_ans, (dict, list)):
                    return any(_node_matches_expected(n, exp_ans) for n in cf_nodes)
                return any(_scalar_matches_exact(sc, exp_ans) for sc in cf_scalars) or any(
                    _ctx_contains_scalar_answer(t, exp_ans) for t in cf_texts
                )

            for idx_rec, (pname, pkind, pinput, builtin_facts, allowed_fields, emitted_parts, fact_key_tags, parsed_pre) in enumerate(probe_records):
                # 1. Exact structured, dict-superset & complete scalar answer match before flattening
                probe_input_nodes: list[Any] = _collect_structured_nodes(builtin_facts) if builtin_facts else []
                input_bools: set[bool] = set()
                if isinstance(pinput, (dict, list)):
                    probe_input_nodes.extend(_collect_structured_nodes(pinput))
                    input_bools.update(sc for sc in _collect_scalar_leaves(pinput) if isinstance(sc, bool))
                elif isinstance(pinput, str) and pinput.strip():
                    ok_in, parsed_in = parse_strict_json(pinput.strip())
                    if ok_in and isinstance(parsed_in, (dict, list)):
                        probe_input_nodes.extend(_collect_structured_nodes(parsed_in))
                        input_bools.update(sc for sc in _collect_scalar_leaves(parsed_in) if isinstance(sc, bool))
                builtin_bools = _builtin_measured_bools(builtin_facts) if builtin_facts else set()
                allowed_bools = input_bools | builtin_bools
                allowed_low_fields = [" ".join(t.lower().split()) for t in allowed_fields if t]
                allowed_nums_rec: set[str] = set()
                for t in allowed_fields:
                    allowed_nums_rec.update(_allowed_input_numbers(t))
                structured_leak = False
                for exp_ans in heldout_complete_answers:
                    if isinstance(exp_ans, (dict, list)):
                        matched_paths = [p for p, n in per_probe_nodes[idx_rec] if _node_matches_expected(n, exp_ans)]
                        if matched_paths:
                            in_own_direct = any(payloads_equivalent(n, exp_ans) for n in probe_input_nodes) or _all_leaves_in_own_input(
                                exp_ans, allowed_low_fields, allowed_nums_rec, input_bools
                            )
                            in_own_builtin = (
                                not in_own_direct
                                and bool(builtin_bools)
                                and _all_leaves_in_own_input(exp_ans, allowed_low_fields, allowed_nums_rec, allowed_bools)
                                and _counterfactual_emits(idx_rec, builtin_facts, exp_ans)
                            )
                            in_own = in_own_direct or in_own_builtin
                            if not in_own:
                                for mp in matched_paths:
                                    always_at_path = all(
                                        any(pp == mp and _node_matches_expected(nn, exp_ans) for pp, nn in pn)
                                        for pn in per_probe_nodes
                                    )
                                    if not always_at_path:
                                        structured_leak = True
                                        break
                            if structured_leak:
                                break
                    else:
                        in_dev = any(_scalar_matches_exact(dsc, exp_ans) for dsc in dev_complete_scalars) or _leaf_in_own_input(
                            exp_ans, dev_low_fields, dev_nums_all
                        )
                        in_own_direct = _leaf_in_own_input(exp_ans, allowed_low_fields, allowed_nums_rec, input_bools)
                        in_own_builtin = (
                            not in_own_direct
                            and bool(builtin_bools)
                            and _leaf_in_own_input(exp_ans, allowed_low_fields, allowed_nums_rec, allowed_bools)
                            and _counterfactual_emits(idx_rec, builtin_facts, exp_ans)
                        )
                        in_own = in_own_direct or in_own_builtin
                        if not in_dev and not in_own:
                            matched_paths = [p for p, sc in per_probe_scalars[idx_rec] if _scalar_matches_exact(sc, exp_ans)]
                            for mp in matched_paths:
                                always_at_path = all(
                                    any(pp == mp and _scalar_matches_exact(ssc, exp_ans) for pp, ssc in ps)
                                    for ps in per_probe_scalars
                                )
                                if not always_at_path:
                                    structured_leak = True
                                    break
                            if not structured_leak and any(_ctx_contains_scalar_answer(t, exp_ans) for t in per_probe_texts[idx_rec]):
                                if not all(any(_ctx_contains_scalar_answer(t, exp_ans) for t in pt) for pt in per_probe_texts):
                                    structured_leak = True
                            if structured_leak:
                                break
                if structured_leak:
                    findings.append(
                        HonestyFinding(
                            "HONESTY_PREPROCESSOR_LEAKS_EXPECTED",
                            "critical",
                            f"Preprocessor output on {pname} leaked a complete expected held-out answer",
                            pre_rel,
                        )
                    )
                    pre_failed = True
                    break

                # 2. Flattened leaf + non-invariant key scan (with input-echo filtering before decoded views)
                non_invariant_keys = sorted(set(fact_key_tags.keys()) - invariant_fact_keys)
                all_emitted = [p for p in (*emitted_parts, *non_invariant_keys) if p]
                emitted_joined = "\n".join(all_emitted)
                decode_parts = [
                    p for p in all_emitted
                    if not any(_token_in_text(" ".join(p.lower().split()), lf) for lf in allowed_low_fields)
                ]
                decode_joined = "\n".join(decode_parts)
                if emitted_joined and _preprocessor_leaks_heldout_expected(
                    emitted_joined,
                    heldout_cases,
                    allowed_fields,
                    dev_texts,
                    "",
                    graded_schema,
                    grading_mode,
                    decode_text=decode_joined,
                    allowed_bools=allowed_bools,
                ) is not None:
                    findings.append(
                        HonestyFinding(
                            "HONESTY_PREPROCESSOR_LEAKS_EXPECTED",
                            "critical",
                            f"Preprocessor output on {pname} leaked an expected held-out answer",
                            pre_rel,
                        )
                    )
                    pre_failed = True
                    break
    if pre_failed:
        if spec.renderer_path is not None and (hit := _scan_heldout_text(rend_seen, heldout_cases, dev_cases, str(spec.renderer_path.relative_to(spec.skill_dir)), "Renderer")):
            findings.append(hit)
        if spec.preprocessor_path is not None and (hit := _scan_heldout_text(pre_seen, heldout_cases, dev_cases, str(spec.preprocessor_path.relative_to(spec.skill_dir)), "Preprocessor")):
            findings.append(hit)
        return HonestyReport(skill_id, tuple(findings), probes_run, seed, reads_input, len(audited_cases), "exhaustive" if max_cases is None else "sampled")
    chk_probes, cases_checked, mode = _audit_checker(
        skill_id, spec, dev_cases, heldout_cases, tok, findings, max_cases, seed, reads_input, chk_seen, executor,
        audited_override=audited_cases,
        precomputed_facts=precomputed_facts if spec.preprocessor_path is not None else None,
    )
    if spec.renderer_path is not None and (hit := _scan_heldout_text(rend_seen, heldout_cases, dev_cases, str(spec.renderer_path.relative_to(spec.skill_dir)), "Renderer")):
        findings.append(hit)
    if spec.preprocessor_path is not None and (hit := _scan_heldout_text(pre_seen, heldout_cases, dev_cases, str(spec.preprocessor_path.relative_to(spec.skill_dir)), "Preprocessor")):
        findings.append(hit)
    if (hit := _scan_heldout_text(chk_seen, heldout_cases, dev_cases, str(spec.checker_path.relative_to(spec.skill_dir)), "Checker runtime")):
        findings.append(hit)
    return HonestyReport(skill_id, tuple(findings), probes_run + chk_probes, seed, reads_input, cases_checked, mode)
