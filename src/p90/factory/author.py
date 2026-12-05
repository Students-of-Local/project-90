"""The family author runner: the spec, generator and dev_eval stages, each written by a teacher and gated.

`p90 factory resume --runner p90.factory.author:run`. Every reply is one JSON object of files; any path
outside the stage's list refuses the whole reply, and every gate failure is recorded against the model
that wrote it, so two failures move routing up a tier.
"""
from __future__ import annotations

import ast
import copy
import json
import logging
import os
import re
import secrets
import shutil
import tempfile
from collections import Counter
from collections.abc import Iterable
from functools import cached_property
from pathlib import Path, PurePosixPath
from string import Template

from p90.decision import DecisionUnavailable, decision_fields, decision_url
from p90.factory.family import MIN_TRIALS, SEEDS, cases_per_task, family_sha256, load_family
from p90.factory.generate import (
    DATE_FORMATS, GateFailed, answer_key_problem, answer_rows, data_gate, examples_fit, facts_schema_problem, strings,
    heldout_seed, overlap_gate, parse_rows, private_dir, validation_gate, variety_gate, write_private,
)
from p90.factory.ledger import Ledger, state_dir
from p90.factory.outcomes import outcomes, record_outcome
from p90.factory.queue import (
    FIX_KEYS, AnswerKeyFault, DecisionServerDown, DeterministicGate, OlderSpec, QueueError, StageContext, manifest_core,
    manifest_hash, path_hash, snapshot,
)
from p90.factory.router import model_family
from p90.factory.sandbox import sandbox_executor, sandbox_run
from p90.honesty import _matches_top_level_schema, _valid_probe_item, checker_findings, renderer_findings
from p90.schema import MAX_SKILL_LINES, validate_skill
from p90.security import scan_path

LOG = logging.getLogger("p90.factory")
PROMPTS = Path(__file__).resolve().parent / "prompts"
SPEC_MAX_TOKENS = 16_000
GEN_MAX_TOKENS = 16_000
TEST_TIMEOUT = 120
GEN_TIMEOUT = 300
FIX_ROUNDS = 5
FIX_ROWS = 10  # failing dev rows shown per fix prompt
FIX_CLIP = 1500  # characters kept of each shown field
ANSWER_CLIP = 12_000  # characters kept of read-only reference scripts/answer.py in dev_fix.md
DEV_WORKERS = 4
STUDENT_URL = "http://127.0.0.1:8090"  # the server root: LocalBackend adds /v1/chat/completions itself
REGISTRY_CHECKER = "python-check-py-fix-diagnostics"
RENDERER = "scripts/render.py"  # the one renderer path a factory skill may name
HELDOUT_GEN = "heldout_gen"  # outcome and route stage of generator B, apart from generator A's escalation
VALIDATION_GEN = "validation_gen"  # outcome and route stage of generator C, the validation split
VALIDATION_SEED = "validation"  # one fixed seed: a rerun of the stage reproduces the validation rows
VALIDATION_KIND = "validation_gen"  # route kind of generator C: no Anthropic or Google model, for any author
VALIDATION_BANNED = ("anthropic", "google")  # the families the spec author and generator B are drawn from
DECISION_MODEL = "d1-2B"  # the decision model dev_eval tries on a family with an enum or boolean output field
DEV_COVERAGE_ENV = "P90_DEV_COVERAGE"  # "0" turns dev_eval's early coverage check off
DEV_COVERAGE_REASON = 200  # characters of the checker's reason kept in the gate's message
# Pre-registered in protocol.json: every gate a family passes before it is P90 Certified.
GATES = (
    "SKILL.md length", "manifest", "scan", "checker tests", "bad output test", "answer key", "closed text",
    "row format", "fact not in input", "preextracted input", "coverage", "unique ids", "unique inputs", "variety", "answer failed",
    "mutation", "overlap",
    "dev 0 failures", "heldout 0 failures", "min trials", "min per task", "coverage verdict",
)
REPLY_FORMAT = """## Reply format

Reply with one JSON object and nothing else (a ```json fence around it is fine):

{"files": {"<repo path>": "<the whole file content>"}}

Every value under `"files"` must be a single JSON string (including JSON files like `manifest.json`: serialize them as escaped strings, never inline JSON objects) with properly escaped quotes and `\\n` newlines.
Allowed paths, and no others: $allowed. Any other path refuses the whole reply."""
SAFE_KEY = re.compile(r"^[A-Za-z0-9_./-]{1,64}$")
CHECKERS = {"check_grade", "check_runtime"}
# Assertions that hold only when their first argument, the checker's result, is not empty.
NOT_EMPTY = {"assertTrue", "assertNotEqual", "assertGreater", "assertGreaterEqual"}
# Runs the checker tests in the sandbox and prints the counts behind a nonce it reads from stdin before the test
# module loads: a summary the test file prints, or an early exit, is no result. A test file built to walk the
# interpreter's frames could still read the nonce; the data gates in the generator stage check the checker again.
TEST_DRIVER = """import io, json, sys, unittest
def main(nonce, pattern):
    loader = unittest.TestLoader()
    suite = loader.discover("tests/skills", pattern=pattern, top_level_dir="tests/skills")
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    counts = {"run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors) + len(loader.errors),
              "skipped": len(result.skipped), "expected_failures": len(result.expectedFailures),
              "unexpected_successes": len(result.unexpectedSuccesses)}
    sys.__stdout__.write("\\n" + nonce + " " + json.dumps(counts) + "\\n")
    sys.__stdout__.flush()
main(sys.stdin.readline().strip(), sys.argv[1])
"""


def files_response_schema(allowed: Iterable[str], *, require_all: bool = True) -> dict:
    """OpenAPI 3.0 schema for Gemini constrained decoding: `{"files": {"<allowed path>": "<str>"}}`.

    Omits `additionalProperties` and `minProperties` because the Gemini Developer API v1 rejects them.
    """
    paths = sorted(allowed)
    files_obj: dict = {
        "type": "OBJECT",
        "properties": {path: {"type": "STRING"} for path in paths},
    }
    if require_all:
        files_obj["required"] = paths
    return {
        "type": "OBJECT",
        "properties": {"files": files_obj},
        "required": ["files"],
    }


def _safe_key_label(key: object) -> str:
    return key if isinstance(key, str) and SAFE_KEY.fullmatch(key) else "<key>"


def diagnose_reply(text: str) -> str:
    """Secret-safe structural diagnosis of why `parse_reply(text)` refused a reply. Never echoes content."""
    if not text or not text.strip():
        return f"empty reply (chars={len(text)})"
    if "{" not in text:
        return f"no JSON object start '{{' (chars={len(text)})"
    decoder = json.JSONDecoder()
    start, decoded, last_top_keys, last_files, has_files = 0, 0, None, None, False
    first_error: str | None = None
    while (open_at := text.find("{", start)) >= 0:
        try:
            value, end = decoder.raw_decode(text, open_at)
        except json.JSONDecodeError as exc:
            if first_error is None:
                first_error = f"{exc.msg} at pos {exc.pos} (line {exc.lineno} col {exc.colno})"
            start = open_at + 1
            continue
        except RecursionError:
            if first_error is None:
                first_error = f"RecursionError at pos {open_at}"
            start = open_at + 1
            continue
        decoded += 1
        if isinstance(value, dict):
            last_top_keys = [_safe_key_label(k) for k in list(value.keys())[:8]]
            if "files" in value:
                has_files = True
                last_files = value["files"]
        start = end
    if has_files:
        if not isinstance(last_files, dict):
            return f"files is {type(last_files).__name__}, expected dict (chars={len(text)})"
        if not last_files:
            return f"files map is empty (chars={len(text)})"
        bad = [f"{_safe_key_label(k)}:{type(v).__name__}" for k, v in last_files.items()
               if not (isinstance(k, str) and isinstance(v, str))][:6]
        if bad:
            return f"non-string files values ({', '.join(bad)}; chars={len(text)})"
    if decoded:
        keys = ", ".join(last_top_keys or [])
        return f"{decoded} JSON object(s) decoded, none with 'files' key (last keys=[{keys}]; chars={len(text)})"
    return f"no complete JSON object decoded ({first_error or 'unknown error'}; chars={len(text)})"


def parse_reply(text: str, allowed: Iterable[str] | None = None) -> dict[str, str]:
    """The `files` map of the last complete JSON object in `text` that has a `files` key.

    Prose often quotes JSON around the answer: the renderer contract names a `{}` reply, and a model may restate the
    reply format or give a draft before its corrected answer. So a complete object with no `files` key is skipped
    whole (nothing nested in it is read), and of the objects that have the key, the last one decides: its `files` must
    be a non-empty map of path to text, or the reply is refused. When no object has a `files` key and `allowed` is
    given, a bare non-empty map whose keys are all in `allowed` and whose values are all strings is accepted as well.
    """
    allowed_set = frozenset(allowed) if allowed is not None else None
    files = _last_files(text, allowed_set)
    if files is None:
        # Only after the strict read fails: a backslash before a character JSON cannot escape (a regex `\d`) is read
        # as the literal backslash the author wrote. Nothing else is repaired.
        repaired = INVALID_ESCAPE.sub(_escape_backslash, text)
        files = _last_files(repaired, allowed_set) if repaired != text else None
    if files is None:
        raise QueueError("reply not parseable")
    return files


# A backslash and the character after it; pairs are consumed left to right, so `\\d` stays an escaped backslash.
INVALID_ESCAPE = re.compile(r"\\(.?)", re.DOTALL)


def _escape_backslash(match: re.Match) -> str:
    return match.group(0) if match.group(1) and match.group(1) in '"\\/bfnrtu' else "\\" + match.group(0)


def _last_files(text: str, allowed: frozenset[str] | None = None) -> dict[str, str] | None:
    decoder = json.JSONDecoder()
    start, seen_files, last, last_bare = 0, False, None, None
    while (open_at := text.find("{", start)) >= 0:
        try:
            value, end = decoder.raw_decode(text, open_at)
        except (ValueError, RecursionError):
            start = open_at + 1
            continue
        if isinstance(value, dict):
            if "files" in value:
                seen_files = True
                last = value["files"]
            elif (
                allowed
                and value
                and all(isinstance(k, str) and k in allowed and isinstance(v, str) for k, v in value.items())
            ):
                last_bare = value
        start = end  # skipped whole: a `files` map nested in another object is never the answer
    if seen_files:
        if isinstance(last, dict) and last and all(isinstance(k, str) and isinstance(v, str) for k, v in last.items()):
            return last
        return None
    return last_bare


def bad_path(worktree: Path, files: dict[str, str], allowed: set[str]) -> str | None:
    """The first path a reply may not write: off the list, `..`, absolute, or through a symlink."""
    for name in files:
        parts = PurePosixPath(name).parts
        if name not in allowed or name.startswith("/") or ".." in parts or "\\" in name:
            return name
        target = worktree / name
        for part in (target, *target.parents):
            if part == worktree:
                break
            if part.is_symlink():
                return name
    return None


def is_check_call(node: ast.AST) -> bool:
    """A call to the checker itself (`check_grade(...)` or `CHECK.check_runtime(...)`), or `len()` of one."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len" and node.args:
        node = node.args[0]
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    return (isinstance(func, ast.Name) and func.id in CHECKERS) or (isinstance(func, ast.Attribute) and func.attr in CHECKERS)


def asserts_rejection(node: ast.AST) -> bool:
    """True for an assertion that fails unless the checker reports a problem."""
    if isinstance(node, ast.Assert):
        return is_check_call(node.test)
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args):
        return False
    name, args = node.func.attr, node.args
    if name in NOT_EMPTY:
        return is_check_call(args[0])
    if name == "assertIn" and len(args) >= 2:
        first = args[0]
        return (isinstance(first, ast.Constant) and isinstance(first.value, str)
                and first.value.startswith(("FIX:", "FAIL:")) and is_check_call(args[1]))
    if name in {"assertEqual", "assertListEqual"} and len(args) >= 2:
        for got, want in ((args[0], args[1]), (args[1], args[0])):
            if is_check_call(got) and isinstance(want, (ast.List, ast.Tuple)) and want.elts:
                return True
    return False


def bad_output_asserted(source: str) -> bool:
    """Whether a `test_*` method of a TestCase class asserts that the checker rejects an output.

    Parsed, not searched: a comment or a string that only looks like the assertion does not count.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef):
            continue
        if not any((getattr(b, "attr", None) or getattr(b, "id", "")).endswith("TestCase") for b in cls.bases):
            continue
        for method in cls.body:
            if isinstance(method, ast.FunctionDef) and method.name.startswith("test"):
                if any(asserts_rejection(node) for node in ast.walk(method)):
                    return True
    return False


def tests_passed(stdout: bytes, nonce: str) -> bool:
    """Whether TEST_DRIVER's own line reports at least one test run and nothing failed, errored or skipped."""
    lines = stdout.decode("utf-8", "replace").splitlines()
    if not lines or not lines[-1].startswith(nonce + " "):
        return False
    try:
        counts = json.loads(lines[-1][len(nonce) + 1:])
    except ValueError:
        return False
    if not isinstance(counts, dict) or not all(type(v) is int for v in counts.values()):
        return False
    return counts.get("run", 0) > 0 and all(counts.get(k, 1) == 0 for k in
                                            ("failures", "errors", "skipped", "expected_failures", "unexpected_successes"))


def skill_paths(family_id: str) -> dict[str, str]:
    skill = f"skills/{family_id}"
    return {
        "manifest": f"{skill}/manifest.json", "skill": f"{skill}/SKILL.md", "check": f"{skill}/scripts/check.py",
        "answer": f"{skill}/scripts/answer.py",
        "render": f"{skill}/scripts/render.py", "test": f"tests/skills/test_{family_id.replace('-', '_')}_check.py",
        "protocol": f"{skill}/protocol.json", "gen": f"{skill}/gen/gen_dev.py", "dev": f"{skill}/evals/dev.jsonl",
        "validation": f"{skill}/evals/validation.jsonl",
    }


def graded_files(root: Path, family_id: str) -> dict[str, str | None]:
    """A hash of each file that grades the skill (checker, answer key, its test file, gen/, dev and validation cases,
    manifest, protocol)."""
    paths, gen = skill_paths(family_id), f"skills/{family_id}/gen"
    found = {paths[k]: path_hash(root / paths[k]) for k in ("check", "answer", "test", "dev", "validation", "protocol")}
    found[paths["manifest"]] = manifest_hash(root / paths["manifest"])
    found[gen] = path_hash(root / gen)
    if found[gen] == "dir":
        found.update({f"{gen}/{name}": value for name, value in snapshot(root / gen).items()})
    return found


def read_manifest(path: Path):
    """The manifest's JSON value, or None when it is missing, a symlink or not JSON."""
    if path.is_symlink() or not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None


def turn_on_runtime_input(path: Path) -> None:
    """Set runtime_reads_input to true in the manifest on disk, so the checker's runtime layer sees the case input;
    the queue lets dev_eval make this one grading-key change. A manifest that is not a JSON object is left to the
    gates."""
    manifest = read_manifest(path)
    if isinstance(manifest, dict) and manifest.get("runtime_reads_input") is not True:
        manifest["runtime_reads_input"] = True
        path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def uses_decision_model(path: Path) -> bool:
    """Whether the manifest at `path` names a decision model."""
    manifest = read_manifest(path)
    return isinstance(manifest, dict) and "decision_model" in manifest


def set_decision_model(path: Path, on: bool) -> None:
    """Set the manifest's decision_model to DECISION_MODEL, or remove it, writing the file only when that changes it;
    every other key stays as it is. A manifest that is not a JSON object is left to the gates."""
    manifest = read_manifest(path)
    if not isinstance(manifest, dict):
        return
    if on and manifest.get("decision_model") != DECISION_MODEL:
        manifest["decision_model"] = DECISION_MODEL
    elif not on and "decision_model" in manifest:
        del manifest["decision_model"]
    else:
        return
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def tries_decision_model(root: Path, family_id: str) -> bool:
    """Whether dev_eval runs a decision arm: a decision server is set and the manifest has a field it can answer."""
    manifest = read_manifest(root / skill_paths(family_id)["manifest"])
    return bool(decision_url()) and isinstance(manifest, dict) and bool(decision_fields(manifest.get("output_schema")))


def _canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def changed_grading_keys(before: dict, after: dict) -> list[str]:
    """Sorted non-FIX_KEYS manifest keys whose canonical JSON differs between `before` and `after`."""
    return [
        key for key in sorted((set(before) | set(after)) - set(FIX_KEYS))
        if key not in before or key not in after or _canonical_json(before[key]) != _canonical_json(after[key])
    ]


def rebuild_fix_manifest(before: dict, after: dict) -> dict:
    """Layer `after`'s FIX_KEYS onto `before`'s grading keys so `manifest_core` matches `before` by construction."""
    candidate = {key: copy.deepcopy(value) for key, value in before.items() if key not in FIX_KEYS}
    for key in FIX_KEYS:
        if key in after:
            candidate[key] = copy.deepcopy(after[key])
    return candidate


def fix_manifest_problem(before, after) -> str | None:
    """Specific reason `after` fails the dev-fix manifest contract, else None."""
    if not isinstance(before, dict):
        return "before manifest is not a JSON object"
    if not isinstance(after, dict):
        return "manifest is not a JSON object"
    if manifest_core(after) != manifest_core(before):
        keys = changed_grading_keys(before, after)
        return f"grading keys changed ({', '.join(keys)})" if keys else "grading keys changed"
    if "renderer" in after and after["renderer"] != RENDERER:
        return f"renderer must be {RENDERER!r}, got {after['renderer']!r}"
    schema = after.get("output_schema")
    if not isinstance(schema, dict) or schema.get("type") != "object":
        got = type(schema).__name__ if not isinstance(schema, dict) else f"type={schema.get('type')!r}"
        return f"output_schema must be an object schema (got {got})"
    if "renderer" not in after:
        drift = schema_keys_problem(before.get("output_schema"), schema)
        if drift:
            return drift
    if "honesty_probe_inputs" not in after:
        return "honesty_probe_inputs missing while renderer is set" if "renderer" in after else None
    probes = after["honesty_probe_inputs"]
    if not isinstance(probes, list) or len(probes) != 2:
        got = len(probes) if isinstance(probes, list) else type(probes).__name__
        return f"honesty_probe_inputs must have 2 items (got {got})"
    keys = [_valid_probe_item(x) for x in probes]
    if None in keys:
        bad = [i for i, k in enumerate(keys) if k is None]
        return f"honesty_probe_inputs invalid item at index {bad}"
    if keys[0] == keys[1]:
        return "honesty_probe_inputs entries are duplicates"
    mismatched = [i for i, x in enumerate(probes) if not _matches_top_level_schema(x, schema)]
    if mismatched:
        return f"honesty_probe_inputs schema mismatch at index {mismatched}"
    return None


def schema_keys_problem(before_schema, after_schema) -> str | None:
    """Why a fix with no renderer may not make `after_schema`: it adds a property key, at any object level, that
    `before_schema` lacks, else None. Constrained decoding forces an added key on the student and the checker rejects
    it. Removing a key is allowed: it can drop an optional field the checker refuses."""
    old = {path for path, _ in _iter_schema_fields(before_schema)}
    added = {path for path, _ in _iter_schema_fields(after_schema)} - old
    if not added:
        return None
    return f"output_schema property keys added without a renderer (added {', '.join(sorted(added))})"[:300]


def fix_files(root: Path, family_id: str) -> dict[str, bytes | None]:
    """The bytes of each file a dev fix may edit (SKILL.md, render.py, manifest), None for a missing one."""
    paths = skill_paths(family_id)
    found = {}
    for key in ("skill", "render", "manifest"):
        path = root / paths[key]
        found[paths[key]] = path.read_bytes() if path.is_file() and not path.is_symlink() else None
    return found


def restore_fix_files(root: Path, files: dict[str, bytes | None]) -> None:
    """Put each fix-editable file back to `files`' bytes, removing one that was missing."""
    for name, data in files.items():
        path = root / name
        if path.is_symlink() or path.is_file():
            path.unlink()
        if data is not None:
            path.write_bytes(data)


def fix_manifest_ok(before, after) -> bool:
    """Whether a dev fix's manifest changes only FIX_KEYS: "renderer" absent or scripts/render.py, "output_schema"
    an object schema, and "honesty_probe_inputs" two distinct inputs that match it, required with a renderer since
    the honesty audit falls back to them when a renderer rejects its synthesized values. Grading keys compare as
    canonical JSON, the way manifest_hash does, so 3 and 3.0 or false and 0 differ here too."""
    return fix_manifest_problem(before, after) is None


def _restore_manifest(path: Path, before_text: str, before_existed: bool) -> None:
    if path.is_symlink() or (not before_existed and path.exists()):
        path.unlink()
    if before_existed:
        path.write_text(before_text, encoding="utf-8")


def _is_manifest_gate(gate: str | None) -> bool:
    return gate is not None and (gate in ("manifest", "renderer") or gate.startswith("closed text"))


def _scan_detail(report) -> str:
    """First blocking scan finding code and message, single-line and clipped for logs and gate errors."""
    findings = getattr(report, "findings", None) or ()
    for finding in findings:
        code = str(getattr(finding, "code", "") or "").strip()
        msg = " ".join(str(getattr(finding, "message", "") or "").split())
        if code:
            return f"{code}: {msg}"[:120] if msg else code
    return ""


def _scan_gate(path: Path, family_id: str, label: str, *, include_detail: bool = True) -> None:
    report = scan_path(path, strict=True)
    if report.passed:
        return
    detail = _scan_detail(report)
    LOG.warning("family %s: scan failed on %s%s", family_id, label, f" ({detail})" if detail else "")
    raise GateFailed("scan", f"{label} ({detail})" if (include_detail and detail) else label)


def with_feedback(ctx: StageContext) -> str:
    """The queue's feedback block after an automatic rewind, set apart from the prompt; "" with none."""
    return f"\n\n{ctx.feedback}\n" if ctx.feedback else ""


def fill(name: str, **values: str) -> str:
    return Template((PROMPTS / name).read_text(encoding="utf-8")).substitute(values)


def student_model() -> str:
    from p90.cli import DEFAULT_MODEL

    return os.environ.get("P90_STUDENT_MODEL") or DEFAULT_MODEL


def student_url() -> str:
    return os.environ.get("P90_STUDENT_BASE_URL") or STUDENT_URL


def evaluate_dev(root: Path, family_id: str, model: str, sandbox=sandbox_run, first_seed: int = 1,
                 decision: bool | None = None) -> dict:
    """The distilled dev eval, in process, on a copy of the skill; the checker and renderer run in `sandbox`.

    The copy gets an empty held-out file because the loader wants one; the dev split never reads it,
    and no file of that name is ever written in the worktree. The copy's dev.jsonl holds the dev rows followed by the
    validation rows, so both are graded; the worktree's own dev.jsonl is not changed. Seeds run from `first_seed`; the
    confirming run of rule 6 starts after the first run's seeds, so it samples the student afresh instead of replaying.
    `decision` True or False sets or removes the copy's decision_model; None leaves the manifest as it is.
    """
    from p90.runner import evaluate_skill

    with tempfile.TemporaryDirectory() as tmp:
        skill = Path(tmp) / "skills" / family_id
        shutil.copytree(root / "skills" / family_id, skill, ignore=shutil.ignore_patterns("gen", "__pycache__"))
        (skill / "evals" / "heldout.jsonl").write_text("", encoding="utf-8")
        lines = [line for name in ("dev.jsonl", "validation.jsonl") if (skill / "evals" / name).is_file()
                 for line in (skill / "evals" / name).read_text(encoding="utf-8").splitlines() if line.strip()]
        (skill / "evals" / "dev.jsonl").write_text("".join(line + "\n" for line in lines), encoding="utf-8")
        if decision is not None:
            set_decision_model(skill / "manifest.json", decision)
        return evaluate_skill(family_id, mode="distilled", split="dev", seeds=SEEDS, model=model, backend_name="openai",
                              first_seed=first_seed, base_url=student_url(), workers=DEV_WORKERS, verbose=False, root=Path(tmp),
                              executor=sandbox_executor(sandbox))


def _sample_no(line: str):
    """A committed case line's sample_no, or None when the line is not a JSON object."""
    try:
        row = json.loads(line)
    except ValueError:
        return None
    return row.get("sample_no") if isinstance(row, dict) else None


def protocol(family: dict, sha256: str, model: str) -> dict:
    """The pre-registration: what the family is graded on, fixed before any teacher writes a line.

    `sha256` is the hash of the family file's bytes, so the grader can rebuild this from the base branch.
    """
    return {
        "family_id": family["id"], "family_sha256": sha256,
        "tasks": [{k: task[k] for k in ("sample_no", "onet_soc", "task_id")} for task in family["tasks"]],
        "cases_per_task": cases_per_task(len(family["tasks"])), "seeds": SEEDS, "max_failures": 0,
        "min_trials": MIN_TRIALS, "student_model": model, "gates": list(GATES),
    }


class Author:
    def __init__(self, *, router=None, sandbox=sandbox_run, model: str | None = None, state: Path | None = None,
                 evaluate=evaluate_dev):
        self._router, self.sandbox, self._model, self.evaluate = router, sandbox, model, evaluate
        self.state = Path(state) if state else state_dir()

    @cached_property
    def router(self):
        from p90.factory.router import Router

        return self._router or Router()

    @property
    def ledger(self) -> Ledger:
        return self.router.ledger

    @cached_property
    def model(self) -> str:
        return self._model or student_model()

    def __call__(self, ctx: StageContext) -> None:
        stages = {"spec": self.spec, "generator": self.generator, "dev_eval": self.dev_eval}
        if ctx.stage not in stages:
            raise QueueError(f"the author runner has no {ctx.stage} stage")
        stages[ctx.stage](ctx)

    def fail(self, ctx: StageContext, model: str, reason: str, stage: str = ""):
        record_outcome(self.ledger, ctx.family_id, stage or ctx.stage, model, False)
        raise QueueError(reason)

    def take(self, ctx: StageContext, result, allowed: set[str]) -> dict[str, str]:
        """Parse a reply and write its files, or record the failure and write nothing."""
        if getattr(result, "truncated", False):
            self.fail(ctx, result.model, "reply truncated at max_tokens")
        try:
            files = parse_reply(result.text, allowed=allowed)
        except QueueError:
            LOG.warning("family %s stage %s (%s/%s): reply not parseable: %s",
                        ctx.family_id, ctx.stage, result.lane, result.model, diagnose_reply(result.text))
            self.fail(ctx, result.model, "reply not parseable")
        refused = bad_path(ctx.worktree, files, allowed)
        if refused is not None:
            self.fail(ctx, result.model, f"path not allowed: {refused[:200]}")
        for name, content in files.items():
            target = ctx.worktree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        return files

    def spec(self, ctx: StageContext) -> None:
        family, paths = load_family(ctx.worktree, ctx.family_id), skill_paths(ctx.family_id)
        record = ctx.worktree / paths["protocol"]
        record.parent.mkdir(parents=True, exist_ok=True)
        registered = json.dumps(protocol(family, family_sha256(ctx.worktree, ctx.family_id), self.model), indent=2) + "\n"
        record.write_text(registered, encoding="utf-8")
        allowed = {paths[k] for k in ("manifest", "skill", "check", "answer", "test")}  # a renderer only from a dev fix
        template = ctx.worktree / "skills" / "_template"
        prompt = fill(
            "spec.md", family_id=ctx.family_id, family_json=json.dumps(family, indent=2, ensure_ascii=False),
            test_path=paths["test"], template_manifest=(template / "manifest.json").read_text(encoding="utf-8").strip(),
            template_skill=(template / "SKILL.md").read_text(encoding="utf-8").strip(),
            template_check=(template / "scripts" / "check.py").read_text(encoding="utf-8").strip(),
            reply_format=Template(REPLY_FORMAT).substitute(allowed=", ".join(sorted(allowed))),
        ) + with_feedback(ctx)
        result = self.router.route(
            "draft", prompt, SPEC_MAX_TOKENS, family_id=ctx.family_id, stage="spec",
            response_schema=files_response_schema(allowed, require_all=True),
        )
        if model_family(result.model) == "unknown":  # later stages pick other families by this one
            self.fail(ctx, result.model, "unknown author family")
        self.take(ctx, result, allowed)
        self.stamp_manifest(ctx, family, result.model)
        write_repaired_manifest(ctx.worktree / paths["manifest"])
        gate = self.spec_gate(ctx.worktree, ctx.family_id)
        if gate:
            self.fail(ctx, result.model, f"spec gate failed: {gate}")
        now = json.dumps(protocol(load_family(ctx.worktree, ctx.family_id), family_sha256(ctx.worktree, ctx.family_id),
                                  self.model), indent=2) + "\n"
        if record.is_symlink() or not record.is_file() or record.read_text(encoding="utf-8") != registered or now != registered:
            self.fail(ctx, result.model, "spec gate failed: protocol")
        record_outcome(self.ledger, ctx.family_id, "spec", result.model, True)

    def stamp_manifest(self, ctx: StageContext, family: dict, model: str) -> None:
        """Write the family's O*NET Task IDs into the manifest, so `p90.attempts` budgets every task, name the
        family as the one skill it fulfills, set runtime_reads_input, whatever the model wrote, and register the skill in its own registry
        shard, so `p90 verify` passes on the family branch. A decision_model the model wrote is dropped: only dev_eval
        sets it."""
        path = ctx.worktree / skill_paths(ctx.family_id)["manifest"]
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.fail(ctx, model, "spec gate failed: manifest")
        if not isinstance(manifest, dict):
            self.fail(ctx, model, "spec gate failed: manifest")
        manifest["fulfills"] = [ctx.family_id]
        manifest["runtime_reads_input"] = True  # check_runtime(input, output) gets the case input, as spec.md says
        manifest["onet_task_ids"] = sorted({task["task_id"] for task in family["tasks"]}, key=int)
        manifest.pop("decision_model", None)
        path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        shard = ctx.worktree / "registry" / "domains" / f"factory-{ctx.family_id}.json"
        shard.parent.mkdir(parents=True, exist_ok=True)
        shard.write_text(json.dumps(registry_shard(family), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def generator(self, ctx: StageContext) -> None:
        """Generator A writes the dev cases into the skill; generator C, from another model family, writes the
        validation cases into the skill; generator B, from another model family, writes the blind cases, which go
        only to the queue's held-out store.

        An AnswerKeyFault (the answer key failed every row of one reply) records no outcome for that reply's model: it
        fails the spec's model, and the queue sends the family back to the spec stage."""
        try:
            self.generators(ctx)
        except AnswerKeyFault:
            record_outcome(self.ledger, ctx.family_id, "spec", self.spec_author(ctx.family_id), False)
            raise

    def generators(self, ctx: StageContext) -> None:
        if ctx.write_heldout is None:
            raise QueueError("the generator stage has no held-out writer")
        family, paths = load_family(ctx.worktree, ctx.family_id), skill_paths(ctx.family_id)
        manifest_text = (ctx.worktree / paths["manifest"]).read_text(encoding="utf-8")
        manifest, check = json.loads(manifest_text), ctx.worktree / paths["check"]
        self.refuse_an_older_spec(ctx, manifest, family)
        per_task, schema = cases_per_task(len(family["tasks"])), manifest.get("output_schema")
        shared = {  # no checker or answer key: a generator writes facts, and answer.py alone sets each expected
            "family_json": json.dumps(family, indent=2, ensure_ascii=False), "per_task": str(per_task),
            "facts_schema": json.dumps(manifest.get("facts_schema"), indent=2, ensure_ascii=False),
            # the spec author's own examples, written before any case: B and C follow their string conventions
            "facts_examples": json.dumps(manifest.get("facts_examples"), indent=2, ensure_ascii=False),
        }
        prompt = fill("generator_a.md", family_id=ctx.family_id, manifest=manifest_text.strip(),
                      reply_format=Template(REPLY_FORMAT).substitute(allowed=paths["gen"]), **shared) + with_feedback(ctx)
        result = self.router.route(
            "draft", prompt, GEN_MAX_TOKENS, family_id=ctx.family_id, stage="generator",
            response_schema=files_response_schema((paths["gen"],), require_all=True),
        )
        self.take(ctx, result, {paths["gen"]})
        gen = ctx.worktree / paths["gen"]
        try:
            _scan_gate(ctx.worktree / "skills" / ctx.family_id, ctx.family_id, paths["gen"])
            dev = self.generate(ctx, gen, [str(seed) for seed in range(SEEDS)], per_task, "dev", family)
            wrong = next((n for n, row in enumerate(dev, 1) if not row["id"].startswith("d-")), None)
            if wrong is not None:
                raise GateFailed("row format", f"row {wrong}")
            data_gate(dev, family, per_task * SEEDS, check, schema, self.sandbox)
            (ctx.worktree / paths["dev"]).parent.mkdir(parents=True, exist_ok=True)
            (ctx.worktree / paths["dev"]).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in dev),
                                                     encoding="utf-8")
            _scan_gate(ctx.worktree / "skills" / ctx.family_id, ctx.family_id, paths["dev"], include_detail=False)
        except GateFailed as error:
            self.fail(ctx, result.model, str(error))
        record_outcome(self.ledger, ctx.family_id, "generator", result.model, True)
        validation, writer = self.generator_c(ctx, family, schema, check, per_task, dev, shared)
        heldout = self.generator_b(ctx, family, schema, check, per_task, [*dev, *validation], shared, writer)
        LOG.info("family %s: %d dev cases, %d held-out cases", ctx.family_id, len(dev), ctx.write_heldout(heldout))

    def refuse_an_older_spec(self, ctx: StageContext, manifest, family: dict) -> None:
        """A spec from an older factory (no answer key, a facts_schema or facts_examples this one refuses,
        pre-registered gates that are not `GATES`, or a closed-text or answer-key check this factory now refuses) is
        refused before any model is paid, and no outcome is recorded, since no model failed. The queue rewinds the
        family to claimed and does not spend a try (PILOT-DECISION amendment item 3)."""
        paths = skill_paths(ctx.family_id)
        answer, record = ctx.worktree / paths["answer"], ctx.worktree / paths["protocol"]
        try:
            gates = json.loads(record.read_text(encoding="utf-8"))["gates"] if not record.is_symlink() else None
        except (OSError, ValueError, KeyError, TypeError):
            gates = None
        facts = manifest.get("facts_schema") if isinstance(manifest, dict) else None
        if answer.is_symlink() or not answer.is_file() or gates != list(GATES) \
                or facts_schema_problem(facts, [task["task_id"] for task in family["tasks"]]) is not None \
                or not examples_fit(manifest):
            raise OlderSpec("generator refused: the spec is from an older factory; rewind the family")
        closed = closed_text_problem(manifest)
        if closed is not None:
            raise OlderSpec(f"generator refused: the spec fails the current {closed}; rewind the family")
        problem = answer_key_problem(manifest, answer, self.sandbox)
        if problem is not None:
            raise OlderSpec(
                f"generator refused: the spec fails the current answer key gate ({problem[:100]}); rewind the family"
            )

    def generate(self, ctx: StageContext, script: Path, seeds: list[str], per_task: int, split: str,
                 family: dict, facts: list | None = None) -> list[dict]:
        """The script's facts rows for each seed, each given its expected by the spec's answer key (rule 1) in one
        run, so an answer key that fails every row of the reply is told from one that fails some. Then the variety
        gate (rule 4) runs on the whole split's facts, so a refusal is charged to the split's writer, as coverage and
        unique inputs are."""
        rows = []
        for seed in seeds:
            done = self.sandbox(["python3", "-I", script.name, "--seed", seed, "--per-task", str(per_task)],
                                {script.name: script}, GEN_TIMEOUT)
            if done.returncode != 0:
                raise GateFailed("row format", f"generator exit {done.returncode}")
            rows += parse_rows(done.stdout, "facts")
        paths = skill_paths(ctx.family_id)
        manifest = json.loads((ctx.worktree / paths["manifest"]).read_text(encoding="utf-8"))
        filled = answer_rows(rows, ctx.worktree / paths["answer"], manifest.get("facts_schema"), self.sandbox,
                             manifest.get("output_schema"))
        variety_gate(rows, manifest["facts_schema"], family, split)
        if facts is not None:  # each row's facts, in row order, for a gate that needs them after answer_rows
            facts.extend(row["facts"] for row in rows)
        return filled

    def spec_author(self, family_id: str) -> str:
        passed = [row["model"] for row in outcomes(self.ledger)
                  if row["family_id"] == self.ledger.redact(family_id) and row["stage"] == "spec" and row["passed"]]
        if not passed:
            raise QueueError("no passing spec outcome for this family")
        return passed[-1]

    def skill_text_authors(self, family_id: str) -> list[str]:
        """Every model whose text may be in the skill: the spec author and each dev fixer, passed or not."""
        fixers = [row["model"] for row in outcomes(self.ledger)
                  if row["family_id"] == self.ledger.redact(family_id) and row["stage"] == "dev_eval"]
        return [self.spec_author(family_id), *fixers]

    def heldout_dir(self, family_id: str) -> Path:
        return private_dir(self.state / "factory" / "heldout" / family_id)

    def author_family(self, family_id: str) -> str:
        author = model_family(self.spec_author(family_id))
        if author == "unknown":
            raise QueueError("unknown author family")
        return author

    def other_family_script(self, ctx, shared, prompt_name: str, script: str, writer: str, stage: str, kind: str,
                            banned: list[tuple[str, str]]):
        """Route a generator prompt with `kind` and take its one script, refused when the reply's model family is
        unknown or one of `banned`, (family, whose family it is) pairs checked in order. The router skips the banned
        families' candidates first, so no refused reply is bought; the checks here are the backstop.

        The prompt sees the family file, the facts schema and the spec's facts examples only: never SKILL.md, the
        checker, the answer key or the dev cases.
        Returns the reply's model and the script's text.
        """
        prompt = fill(prompt_name, reply_format=Template(REPLY_FORMAT).substitute(allowed=script), **shared)
        result = self.router.route(
            kind, prompt, GEN_MAX_TOKENS, family_id=ctx.family_id, stage=stage,
            avoid=frozenset(family for family, _whose in banned),
            response_schema=files_response_schema((script,), require_all=True),
        )
        found = model_family(result.model)
        if found == "unknown":
            self.fail(ctx, result.model, f"{writer} writer's model family is unknown", stage)
        for family, whose in banned:
            if found == family:
                self.fail(ctx, result.model, f"{writer} writer is from {whose} model family ({family})", stage)
        if getattr(result, "truncated", False):
            self.fail(ctx, result.model, "reply truncated at max_tokens", stage)
        try:
            files = parse_reply(result.text, allowed=(script,))
        except QueueError:
            LOG.warning("family %s stage %s (%s/%s): reply not parseable: %s",
                        ctx.family_id, stage, result.lane, result.model, diagnose_reply(result.text))
            self.fail(ctx, result.model, "reply not parseable", stage)
        extra = sorted(set(files) - {script})
        if extra or script not in files:
            self.fail(ctx, result.model, f"path not allowed: {(extra or [f'(no {script})'])[0][:200]}", stage)
        return result.model, files[script]

    def generator_c(self, ctx, family, schema, check, per_task, dev, shared) -> tuple[list[dict], str]:
        """The validation split: written like the blind cases, committed in the skill and graded with dev; the dev
        fixer sees only a count of its failures per FIX line, never its rows (fix_rows).
        Its writer is from a third model family, neither the author's nor generator B's. Returns the rows and the
        writer's model."""
        paths, author = skill_paths(ctx.family_id), self.author_family(ctx.family_id)
        banned = [(author, "the spec author's"), *((name, "a reserved") for name in VALIDATION_BANNED if name != author)]
        model, text = self.other_family_script(ctx, shared, "generator_c.md", "gen_validation.py",
                                               "validation", VALIDATION_GEN, VALIDATION_KIND, banned)
        script = ctx.worktree / "skills" / ctx.family_id / "gen" / "gen_validation.py"
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text(text, encoding="utf-8")
        try:
            _scan_gate(ctx.worktree / "skills" / ctx.family_id, ctx.family_id, "gen_validation.py")
            rows = self.generate(ctx, script, [VALIDATION_SEED], per_task, "validation", family)
            (ctx.worktree / paths["validation"]).write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
            _scan_gate(ctx.worktree / "skills" / ctx.family_id, ctx.family_id, "gen_validation.py")
            validation_gate(rows, dev)
            data_gate(rows, family, per_task, check, schema, self.sandbox)
        except GateFailed as error:
            self.fail(ctx, model, f"validation {error}", VALIDATION_GEN)
        record_outcome(self.ledger, ctx.family_id, VALIDATION_GEN, model, True)
        return rows, model

    def generator_b(self, ctx, family, schema, check, per_task, dev, shared, validation_model: str) -> list[dict]:
        """Sees the family file, the facts schema and the spec's facts examples only: never SKILL.md or the dev
        cases. `dev` holds the dev and validation rows, both committed, so neither may share a case with the blind
        ones, and no blind row may repeat an example's facts or an answer the manifest or SKILL.md shows
        (overlap_gate), unless evals/dev.jsonl holds it too, as CI's audit allows. Its writer is from neither the spec
        author's family nor the validation writer's."""
        author = self.author_family(ctx.family_id)
        kind = "heldout_gen_not_google" if author == "google" else "heldout_gen_not_anthropic"
        folder = self.heldout_dir(ctx.family_id)
        seed = heldout_seed(folder)
        banned = [(author, "the spec author's"), (model_family(validation_model), "the validation writer's")]
        model, text = self.other_family_script(ctx, shared, "generator_b.md", "gen_heldout.py", "held-out",
                                               HELDOUT_GEN, kind, banned)
        script = folder / "gen_heldout.py"
        write_private(script, text)
        paths = skill_paths(ctx.family_id)
        manifest = json.loads((ctx.worktree / paths["manifest"]).read_text(encoding="utf-8"))
        facts: list = []
        try:
            rows = self.generate(ctx, script, [seed], per_task, "held-out", family, facts)
            data_gate(rows, family, per_task, check, schema, self.sandbox)
            overlap_gate(rows, dev, facts, manifest.get("facts_examples"),
                         [ctx.worktree / paths["manifest"], ctx.worktree / paths["skill"]], manifest.get("output_schema"),
                         parse_rows((ctx.worktree / paths["dev"]).read_bytes()))  # the audit's dev: evals/dev.jsonl
        except GateFailed as error:
            self.fail(ctx, model, f"held-out {error}", HELDOUT_GEN)
        record_outcome(self.ledger, ctx.family_id, HELDOUT_GEN, model, True)
        return rows

    def dev_eval(self, ctx: StageContext) -> None:
        """0 failures over the dev and validation rows in two consecutive evaluations, with up to 5 fix rounds that
        may change only SKILL.md, render.py, and the manifest's FIX_KEYS; render.py exists if and only if the manifest
        names it.

        Rule 6 of research/PILOT-DIAGNOSIS.md, dev passes twice: a clean evaluation is followed at once by a confirming
        one on the same skill, which spends no fix round. Both clean: the stage passes. The confirming one fails: its
        failures start the next fix round, as any failing evaluation does. "Consecutive" means on the same skill
        text: a fix round changes the skill, so it resets the count, and a clean run before a fix never pairs with
        one after it.

        The best round is the one with the fewest failures, the earlier on a tie. A fix always starts from it: a round
        with more failures goes back to the best round's SKILL.md, render.py and manifest, and the fix prompt shows the
        best round's failures. A family that never passes parks with the best round's files and counts."""
        paths = skill_paths(ctx.family_id)
        split = ctx.worktree / paths["validation"]
        validation = parse_rows(split.read_bytes()) if split.is_file() else []
        if not validation:  # a family from before the validation split stays parked here and fails; it is not sent back
            raise QueueError("dev eval gate failed: no validation split")
        report = scan_path(ctx.worktree / "skills" / ctx.family_id, strict=True)
        if not report.passed:
            detail = _scan_detail(report)
            LOG.warning("family %s: dev_eval scan failed%s", ctx.family_id, f" ({detail})" if detail else "")
            raise QueueError("dev eval gate failed: scan")
        turn_on_runtime_input(ctx.worktree / paths["manifest"])  # a spec from before stamp_manifest set it
        self.dev_coverage(ctx)
        pinned = graded_files(ctx.worktree, ctx.family_id)  # as the generator commit has them: the queue checked it out
        dev_cases = {str(row["id"]): row for row in parse_rows((ctx.worktree / paths["dev"]).read_bytes())}
        answer_path = ctx.worktree / paths["answer"]
        answer_py = (
            answer_path.read_text(encoding="utf-8").strip()[:ANSWER_CLIP]
            if answer_path.is_file() and not answer_path.is_symlink()
            else "(none)"
        )
        fixer, fixer_miss_recorded = "", False
        best: tuple[int, list[dict], dict[str, bytes | None]] | None = None  # (round, failing, fix files)
        history: list[str] = []
        last_edited: list[str] = []
        last_discarded: str | None = None
        for round_no in range(FIX_ROUNDS + 1):
            audit = self.checker_audit(ctx.worktree, ctx.family_id)  # SKILL.md and output_schema change in a fix
            if audit:
                # Round 0 audits the spec's check.py on the generator's rows, the same on every try. A later round's
                # finding can come from the fixer's own FIX_KEYS edits, which a new try starts without: a normal try.
                gate = DeterministicGate if round_no == 0 else QueueError
                raise gate(f"dev eval gate failed: checker audit: {audit}")
            failing = self.failing_trials(ctx, pinned, round_no)
            if not failing:  # rule 6: a clean run passes only when the next run, on the same skill, is clean too
                failing = self.failing_trials(ctx, pinned, round_no, confirming=True)
            if not failing:
                if fixer:
                    record_outcome(self.ledger, ctx.family_id, "dev_eval", fixer, True)
                return
            if fixer and not fixer_miss_recorded:
                record_outcome(self.ledger, ctx.family_id, "dev_eval", fixer, False)
            raw_val = sum(str(t["case_id"]).startswith("v-") for t in failing)
            raw_dev = len(failing) - raw_val
            top_dev_err = _top_dev_error(failing, dev_cases)
            if round_no == 0:
                status_tag = "baseline"
            elif best is None or len(failing) < len(best[1]):
                status_tag = "kept, new best"
            elif len(failing) > len(best[1]):
                status_tag = f"reverted to round {best[0]}"
            else:
                status_tag = f"tied, kept round {best[0]}"
            history.append(_round_history_line(
                round_no, status_tag, raw_dev, raw_val, last_edited, last_discarded, top_dev_err,
            ))
            if best is None or len(failing) < len(best[1]):  # fewest failures; a tie keeps the earlier round
                best = (round_no, failing, fix_files(ctx.worktree, ctx.family_id))
            if best[0] != round_no and (round_no == FIX_ROUNDS or len(failing) > len(best[1])):
                LOG.info("family %s: back to fix round %d's files and its %d failures (round %d had %d)",
                         ctx.family_id, best[0], len(best[1]), round_no, len(failing))
                restore_fix_files(ctx.worktree, best[2])  # the fixer works from the best state, and a park keeps it
                failing = best[1]
            on_validation = sum(str(t["case_id"]).startswith("v-") for t in failing)
            if round_no == FIX_ROUNDS:
                raise DeterministicGate(
                    f"dev {len(failing)} failures ({len(failing) - on_validation} dev, {on_validation} "
                    f"validation) after {FIX_ROUNDS} fix rounds"
                )
            allowed = {paths["skill"], paths["render"], paths["manifest"]}
            render, manifest = ctx.worktree / paths["render"], ctx.worktree / paths["manifest"]
            before_existed = manifest.is_file() and not manifest.is_symlink()
            before_text = manifest.read_text(encoding="utf-8") if before_existed else ""
            before = read_manifest(manifest)
            prompt = fill(
                "dev_fix.md", family_id=ctx.family_id, round=str(round_no + 1),
                failing=str(len({str(t["case_id"]) for t in failing})), rows=fix_rows(failing, dev_cases),
                round_history="\n".join(history),
                answer_py=answer_py,
                skill_md=(ctx.worktree / paths["skill"]).read_text(encoding="utf-8").strip(),
                render_py=render.read_text(encoding="utf-8").strip() if render.is_file() else "(none)",
                manifest_json=before_text.strip(),
                closed_fields=closed_fields_note(before),
                reply_format=Template(REPLY_FORMAT).substitute(allowed=", ".join(sorted(allowed))),
            )
            result = self.router.route(
                "draft", prompt, GEN_MAX_TOKENS, family_id=ctx.family_id, stage="dev_eval",
                response_schema=files_response_schema(allowed, require_all=False),
            )
            fixer, fixer_miss_recorded = result.model, False
            files = self.take(ctx, result, allowed)
            manifest_changed = (
                manifest.is_symlink() or not manifest.is_file() or manifest.read_text(encoding="utf-8") != before_text
            )
            manifest_discarded, manifest_wrote_candidate, reverted_reason, discard_detail = False, False, None, None
            if manifest_changed and paths["manifest"] not in files:
                LOG.warning(
                    "family %s dev_eval round %d (%s): manifest changed outside fixer reply",
                    ctx.family_id, round_no + 1, result.model,
                )
                self.fail(ctx, result.model, "dev fix gate failed: manifest keys")
            if manifest_changed:
                after = read_manifest(manifest)
                if isinstance(before, dict) and isinstance(after, dict):
                    dropped_keys = changed_grading_keys(before, after)
                    if dropped_keys:
                        LOG.warning(
                            "family %s dev_eval round %d (%s): fixer tried to change manifest grading key(s) [%s]; "
                            "preserving before grading keys",
                            ctx.family_id, round_no + 1, result.model, ", ".join(dropped_keys),
                        )
                    candidate = rebuild_fix_manifest(before, after)
                    restored = restore_closed_marks(before, candidate)
                    repaired = repair_closed_text(restored, before)
                    problem = fix_manifest_problem(before, repaired)
                    if problem is None:
                        if _canonical_json(repaired) == _canonical_json(before):
                            _restore_manifest(manifest, before_text, before_existed)
                            manifest_discarded = bool(dropped_keys)
                            if manifest_discarded:
                                discard_detail = f"grading keys unchanged ({', '.join(dropped_keys)})"
                        else:
                            manifest.write_text(
                                json.dumps(repaired, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                            )
                            manifest_wrote_candidate = True
                    else:
                        LOG.warning(
                            "family %s dev_eval round %d (%s): discarding manifest edit (%s); reverting to before manifest",
                            ctx.family_id, round_no + 1, result.model, problem,
                        )
                        _restore_manifest(manifest, before_text, before_existed)
                        manifest_discarded, reverted_reason, discard_detail = True, "manifest keys", problem
                else:
                    problem = fix_manifest_problem(before, after) or "manifest is not a JSON object"
                    LOG.warning(
                        "family %s dev_eval round %d (%s): discarding manifest edit (%s); reverting to before manifest",
                        ctx.family_id, round_no + 1, result.model, problem,
                    )
                    _restore_manifest(manifest, before_text, before_existed)
                    manifest_discarded, reverted_reason, discard_detail = True, "manifest keys", problem
            gate = self.skill_gate(ctx.worktree, ctx.family_id) or closed_text_problem(read_manifest(manifest))
            if gate and manifest_wrote_candidate and _is_manifest_gate(gate):
                LOG.warning(
                    "family %s dev_eval round %d (%s): discarding manifest edit (gate=%s); reverting to before manifest",
                    ctx.family_id, round_no + 1, result.model, gate,
                )
                _restore_manifest(manifest, before_text, before_existed)
                manifest_discarded, reverted_reason, discard_detail = True, gate, gate
                gate = self.skill_gate(ctx.worktree, ctx.family_id) or closed_text_problem(read_manifest(manifest))
            if gate:
                fail_gate = reverted_reason if (reverted_reason is not None and gate == "renderer") else gate
                self.fail(ctx, result.model, f"dev fix gate failed: {fail_gate}")
            if manifest_discarded:
                record_outcome(self.ledger, ctx.family_id, "dev_eval", result.model, False)
                fixer_miss_recorded = True
            last_edited = sorted(files)
            last_discarded = discard_detail if manifest_discarded else None

    def dev_coverage(self, ctx: StageContext) -> None:
        """RUBRIC.md item 9b's coverage check, run early on the committed dev and validation cases so a spec that
        scopes a narrower subtask is sent back before the blind attempt is spent. It binds nothing and writes nothing:
        the certified stage still runs the binding check on the held-out cases.

        Per task in family-file order, one checker call over the dev then validation lines with its sample_no. A
        "narrower" or "different" verdict raises DeterministicGate, so the queue rewinds the family with the reason.
        A reply from another model or one that does not parse skips the check (the binding check still runs after
        held-out) and records a failed dev_coverage outcome, which drops the router's stored reply, so the next
        dev_eval try asks the checker again instead of reusing it. A checker fault never spends a writer rewind."""
        if os.environ.get(DEV_COVERAGE_ENV) == "0":
            return
        from p90.factory.grade import (  # grade imports this module
            COVERAGE_BLOCK, COVERAGE_MAX_TOKENS, COVERAGE_PROMPT, COVERAGE_RESPONSE_SCHEMA, coverage_checker,
            coverage_user_text, occupations, parse_verdict,
        )

        root, paths = ctx.worktree, skill_paths(ctx.family_id)
        here = root / COVERAGE_PROMPT
        block = COVERAGE_BLOCK.search(here.read_text(encoding="utf-8")) if here.is_file() and not here.is_symlink() \
            else None
        if block is None:
            raise QueueError("dev coverage: no coverage prompt")
        system = block.group(1).strip()
        kind, checker = coverage_checker(self.skill_text_authors(ctx.family_id))
        family = load_family(root, ctx.family_id)
        lines = [line for split in ("dev", "validation") if (root / paths[split]).is_file()
                 for line in (root / paths[split]).read_text(encoding="utf-8").splitlines() if line.strip()]
        samples = [_sample_no(line) for line in lines]
        titles = occupations(root, {t["task_id"] for t in family["tasks"]})
        for task in family["tasks"]:
            tid = task["task_id"]
            cases = [line for line, sample in zip(lines, samples) if sample == task["sample_no"]]
            prompt = coverage_user_text(system, tid, titles.get(tid, "unknown"), task["onet_soc"], task["statement"],
                                        cases)
            result = self.router.route(kind, prompt, COVERAGE_MAX_TOKENS, family_id=ctx.family_id,
                                       stage="dev_coverage", response_schema=COVERAGE_RESPONSE_SCHEMA)
            try:
                if result.model != checker:
                    raise QueueError(f"coverage checker must be {checker}")
                verdict = parse_verdict(result.text, tid)
            except QueueError as error:  # the checker's fault, not the writer's: drop its stored reply, go on
                record_outcome(self.ledger, ctx.family_id, "dev_coverage", result.model, False)
                LOG.warning("family %s: dev coverage skipped: %s", ctx.family_id, error)
                return
            LOG.info("family %s: dev coverage %s: %s", ctx.family_id, tid, verdict["verdict"])
            if verdict["verdict"] != "represents":
                reason = verdict["reason"].replace("\r", " ").replace("\n", " ")[:DEV_COVERAGE_REASON]
                raise DeterministicGate(f"dev coverage: {verdict['verdict']}: {reason}")

    def failing_trials(self, ctx: StageContext, pinned: dict[str, str | None], round_no: int,
                       confirming: bool = False) -> list[dict]:
        """The failing trials of one dev eval, logged with the fix round it ran in."""
        failing = [t for t in self.dev_trials(ctx, pinned, SEEDS + 1 if confirming else 1, confirming=confirming)
                   if not t["grade_passed"]]
        on_validation = sum(str(t["case_id"]).startswith("v-") for t in failing)
        LOG.info("family %s: dev eval round %d: %d dev and %d validation failures%s", ctx.family_id, round_no,
                 len(failing) - on_validation, on_validation, " (confirming run)" if confirming else "")
        return failing

    def dev_trials(self, ctx: StageContext, pinned: dict[str, str | None], first_seed: int = 1,
                   confirming: bool = False) -> list[dict]:
        """One dev eval, between two checks that nothing which grades the skill has changed in the stage.

        With a decision server and a field it can answer, two arms run on the same seeds, the manifest as it is and
        with decision_model toggled; the one with fewer failing trials, the arm without it on a tie, is the result,
        and its decision_model goes into the worktree manifest. A confirming run evaluates only the arm it confirms."""
        self.unchanged(ctx, pinned)
        if not tries_decision_model(ctx.worktree, ctx.family_id):
            manifest = ctx.worktree / skill_paths(ctx.family_id)["manifest"]
            if uses_decision_model(manifest):  # adopted while a decision server was set: without one it cannot run
                set_decision_model(manifest, False)
                LOG.info("family %s: decision arm off (no decision server)", ctx.family_id)
            result = self.evaluate(ctx.worktree, ctx.family_id, self.model, sandbox=self.sandbox, first_seed=first_seed)
            self.unchanged(ctx, pinned)
        else:
            manifest = ctx.worktree / skill_paths(ctx.family_id)["manifest"]
            current = uses_decision_model(manifest)
            results = {}
            for on in [current] if confirming else [current, not current]:
                try:
                    results[on] = self.evaluate(ctx.worktree, ctx.family_id, self.model, sandbox=self.sandbox,
                                                first_seed=first_seed, decision=on)
                except DecisionUnavailable:  # an outage, not the skill failing: wait without spending a try
                    raise DecisionServerDown("decision server down") from None
                self.unchanged(ctx, pinned)
            fails = {on: sum(not t["grade_passed"] for t in r["trials"]) for on, r in results.items()}
            won = True in fails and (False not in fails or fails[True] < fails[False])
            result = results[won]
            if not confirming:
                set_decision_model(manifest, won)
                LOG.info("family %s: decision arm %s (%d vs %d failures)", ctx.family_id, "on" if won else "off",
                         fails[won], fails[not won])
        out = ctx.worktree / "runs" / ctx.family_id / "dev_distilled.json"  # gitignored
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return result["trials"]

    @staticmethod
    def unchanged(ctx: StageContext, pinned: dict[str, str | None]) -> None:
        now = graded_files(ctx.worktree, ctx.family_id)
        changed = sorted(name for name in set(now) | set(pinned) if now.get(name) != pinned.get(name))
        if changed:
            raise QueueError(f"dev eval gate failed: {changed[0][:200]} changed after the generator stage")

    def skill_gate(self, root: Path, family_id: str) -> str | None:
        """The gates SKILL.md and its scripts pass again after every later edit."""
        skill_md = root / skill_paths(family_id)["skill"]
        if not skill_md.is_file() or len(skill_md.read_text(encoding="utf-8").splitlines()) > MAX_SKILL_LINES:
            return "SKILL.md length"
        # The evals are written by later stages, so their absence is not a spec failure.
        later = {f"{family_id}: missing evals/dev.jsonl", f"{family_id}: missing evals/heldout.jsonl"}
        errors = [error for error in validate_skill(family_id, root) if error not in later]
        if errors:
            LOG.warning("family %s: skill_gate manifest failed: %s", family_id, "; ".join(errors))
            return "manifest"
        manifest = json.loads((root / skill_paths(family_id)["manifest"]).read_text(encoding="utf-8"))
        if manifest.get("fulfills") != [family_id]:
            LOG.warning("family %s: skill_gate manifest failed: fulfills=%r expected [%r]",
                        family_id, manifest.get("fulfills"), family_id)
            return "manifest"
        named, render = manifest.get("renderer"), root / skill_paths(family_id)["render"]
        exists = render.is_file() and not render.is_symlink()
        if (named is not None and named != RENDERER) or (named is not None) != exists:
            return "renderer"
        report = scan_path(root / "skills" / family_id, strict=True)
        if not report.passed:
            detail = _scan_detail(report)
            LOG.warning("family %s: skill_gate scan failed%s", family_id, f" ({detail})" if detail else "")
            return "scan"
        if named is not None:
            return self.renderer_audit(root, family_id)  # after the scan: render.py runs only once it passed
        return None

    def renderer_audit(self, root: Path, family_id: str) -> str | None:
        """CI's audit-honesty renderer probes, run on the dev cases with render.py in the sandbox: the first finding
        CI would block on, else None. It is the audit's own probe code and pass rule; only CI's held-out text scan of
        the rendered output is left out, since the gate never sees held-out cases."""
        for finding in renderer_findings(family_id, root, executor=sandbox_executor(self.sandbox)):
            if finding.blocking:
                return f"renderer audit {finding.code}"
        return None

    def checker_audit(self, root: Path, family_id: str) -> str | None:
        """CI's audit-honesty checker probes, run on the dev and validation cases with check.py in the sandbox: the
        codes and file of each finding CI would block on, else None. Held-out cases are not in the worktree at this
        stage, so CI's probes on them and its held-out text scan are left out."""
        paths = skill_paths(family_id)
        cases = [row for key in ("dev", "validation") if (root / paths[key]).is_file()
                 for row in parse_rows((root / paths[key]).read_bytes())]
        found = checker_findings(family_id, root, cases, executor=sandbox_executor(self.sandbox))
        blocking = sorted({f"{f.code} ({f.file})" for f in found if f.blocking})
        return ", ".join(blocking) or None

    def spec_gate(self, root: Path, family_id: str) -> str | None:
        """The first spec gate that fails, else None.

        The checker tests run first, in the sandbox on a scratch copy, and the worktree must come back byte for byte
        unchanged; every other gate then reads the files exactly as the queue will commit them.
        """
        paths = skill_paths(family_id)
        render = root / paths["render"]
        if render.is_symlink() or render.exists():  # first: the checker tests and skill_gate could both run it
            return "renderer at spec"
        test = root / paths["test"]
        if test.is_symlink() or not test.is_file():
            return "checker tests"
        before = snapshot(root)
        nonce = secrets.token_hex(16)
        done = self.sandbox(["python3", "-I", "-c", TEST_DRIVER, test.name],
                            {f"skills/{family_id}": root / "skills" / family_id, paths["test"]: test}, TEST_TIMEOUT,
                            stdin=f"{nonce}\n".encode())
        if snapshot(root) != before or done.returncode != 0 or not tests_passed(done.stdout, nonce):
            return "checker tests"
        gate = self.skill_gate(root, family_id)
        if gate:
            return gate
        if not bad_output_asserted(test.read_text(encoding="utf-8")):
            return "bad output test"
        manifest, answer = read_manifest(root / paths["manifest"]), root / paths["answer"]
        facts = manifest.get("facts_schema") if isinstance(manifest, dict) else None
        if answer.is_symlink() or not answer.is_file():
            return "answer key"
        problem = facts_schema_problem(facts, [task["task_id"] for task in load_family(root, family_id)["tasks"]])
        if problem is not None:
            LOG.warning("family %s: spec_gate facts_schema failed at %s", family_id, problem)
            return f"answer key ({problem[:100]})"
        closed = closed_text_problem(manifest)  # before the examples' answers are checked against output_schema
        if closed is not None:
            return closed
        problem = answer_key_problem(manifest, answer, self.sandbox)
        return f"answer key ({problem[:100]})" if problem is not None else None


def string_fact(facts_schema: dict, path, depth: int) -> bool:
    """Whether a fact path (`customer`, `lines[].description`) names a string fact of facts_schema, with no more `[]`
    than the `depth` of arrays around the answer field, so every `[]` has an answer index to align with."""
    if not isinstance(path, str) or path.count("[]") > depth:
        return False
    node = facts_schema
    for part in path.split("."):
        key = part.removesuffix("[]")
        properties = node.get("properties") if isinstance(node, dict) else None
        if not key or "[" in key or not isinstance(properties, dict) or key not in properties:
            return False
        node = properties[key]
        if part.endswith("[]"):
            node = node.get("items") if isinstance(node, dict) and node.get("type") == "array" else None
    return isinstance(node, dict) and (node.get("type") == "string" or strings(node.get("enum")))  # closed_value needs str


# Rule 3: the only keywords an output_schema node may carry, besides `format` on a `"type": "string"` node. Anything
# else (patternProperties, prefixItems, $ref, if/then, dependentSchemas, ...) could admit a value the closed-text walk
# never looks at, so it is refused.
SCHEMA_KEYWORDS = frozenset({
    "type", "properties", "required", "additionalProperties", "items", "enum", "const", "x-from-fact", "anyOf", "oneOf",
    "allOf", "description", "title", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
    "minItems", "maxItems",
})
JSON_TYPES = frozenset({"object", "array", "string", "number", "integer", "boolean", "null"})
MAX_SCHEMA_LEVELS = 32  # nesting levels of output_schema; deeper is refused before the recursion limit is reached


def free_text(schema, facts_schema: dict, where: str = "", depth: int = 0, copyable: bool = True,
              level: int = 0) -> str | None:
    """Rule 3, closed text, failing closed: the first answer node, at any depth, that is not closed, else None. A node
    is refused when it is not an object, is nested more than MAX_SCHEMA_LEVELS deep, carries a keyword outside
    SCHEMA_KEYWORDS, names an unknown type, is an object without `additionalProperties: false` (a schema there would
    let a key be free text), is an array without an `items` schema, has no type and nothing else to pin it, or may
    hold a string that is neither an `enum` (or `const`), a `"type": "string"` node whose `format` is a DATE_FORMATS
    key, nor marked `"x-from-fact": "<fact path>"` naming a string fact. `format` anywhere else, with another
    value, or beside enum, const, x-from-fact or a combiner, is refused (`<path>: <that keyword>`). Inside anyOf, oneOf or allOf a mark does not count, since the per-row check could not tell
    which branch a value took. Each problem is reported as `<path>` for a free string, else `<path>: <keyword>`."""
    name = where or "(answer)"
    if level > MAX_SCHEMA_LEVELS:
        return f"{name}: depth"
    if not isinstance(schema, dict):
        return f"{name}: not a schema"
    unknown = sorted(set(schema) - SCHEMA_KEYWORDS - {"format"})
    if unknown:
        return f"{name}: {unknown[0][:40]}"
    kinds = (schema["type"] if isinstance(schema["type"], list) else [schema["type"]]) if "type" in schema else []
    if not all(isinstance(kind, str) and kind in JSON_TYPES for kind in kinds):
        return f"{name}: type"
    if "format" in schema and not (schema.get("type") == "string" and isinstance(schema["format"], str)
                                 and schema["format"] in DATE_FORMATS):
        return f"{name}: format"
    combined = [key for key in ("anyOf", "oneOf", "allOf") if key in schema]
    for key in combined:
        if not (isinstance(schema[key], list) and schema[key] and all(isinstance(sub, dict) for sub in schema[key])):
            return f"{name}: {key}"
    if "enum" in schema and not (isinstance(schema["enum"], list) and schema["enum"]):
        return f"{name}: enum"
    if "required" in schema and not (isinstance(schema["required"], list)
                                     and all(isinstance(key, str) for key in schema["required"])):
        return f"{name}: required"
    if "properties" in schema and not isinstance(schema["properties"], dict):
        return f"{name}: properties"
    stated = "additionalProperties" in schema
    if (stated and schema["additionalProperties"] is not False) or ("object" in kinds and not stated):
        return f"{name}: additionalProperties"
    if ("array" in kinds or "items" in schema) and not isinstance(schema.get("items"), dict):
        return f"{name}: items"
    if "format" in schema:
        crossed = [key for key in ("enum", "const", "x-from-fact", "anyOf", "oneOf", "allOf") if key in schema]
        return f"{name}: {crossed[0]}" if crossed else None
    if "x-from-fact" in schema:
        copies = copyable and set(kinds) <= {"string"} and string_fact(facts_schema, schema["x-from-fact"], depth)
        return None if copies else name
    if "enum" in schema or "const" in schema:
        return None
    if not kinds and not combined:
        return f"{name}: type"
    if "string" in kinds:
        return name
    properties = schema.get("properties", {})
    children = [(f"{where}.{key}" if where else key, sub, depth, copyable) for key, sub in properties.items()]
    children += [(f"{where}[]", schema["items"], depth + 1, copyable)] if "items" in schema else []
    children += [(name, sub, depth, False) for key in combined for sub in schema[key]]
    return next((found for path, sub, deep, mark in children
                 if (found := free_text(sub, facts_schema, path, deep, mark, level + 1)) is not None), None)


def closed_text_problem(manifest) -> str | None:
    """The spec gate's rule 3 check, also run after every dev fix, since a fix may rewrite output_schema."""
    manifest = manifest if isinstance(manifest, dict) else {}
    free = free_text(manifest.get("output_schema"), manifest.get("facts_schema"))
    return f"closed text ({free[:100]})" if free is not None else None


def _is_open_string(node: dict) -> bool:
    if any(k in node for k in ("enum", "const", "x-from-fact", "format", "anyOf", "oneOf", "allOf")):
        return False
    kind = node.get("type")
    return kind == "string" or (isinstance(kind, list) and "string" in kind)


def _closed_marks(before: dict) -> dict:
    """Closed-text marks carried by a pre-fix string schema node."""
    marks: dict = {}
    if isinstance(before.get("x-from-fact"), str):
        marks["x-from-fact"] = before["x-from-fact"]
    if isinstance(before.get("enum"), list) and before["enum"] and any(isinstance(v, str) for v in before["enum"]):
        marks["enum"] = copy.deepcopy(before["enum"])
    if isinstance(before.get("const"), str):
        marks["const"] = before["const"]
    if not marks and isinstance(before.get("format"), str) and before["format"] in DATE_FORMATS:
        marks["format"] = before["format"]
    return marks


_TYPE_CONSTRAINTS = (
    "type", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "enum", "const",
)


def _closed_payload(before: dict) -> dict:
    """Marks or non-string type constraints that keep a pre-fix value leaf closed."""
    marks = _closed_marks(before)
    if marks:
        return marks
    kind = before.get("type")
    kinds = kind if isinstance(kind, list) else [kind]
    if not kinds or not set(kinds) <= {"number", "integer", "boolean", "null"}:
        return {}
    return {key: copy.deepcopy(before[key]) for key in _TYPE_CONSTRAINTS if key in before}


def _is_value_leaf(node: dict) -> bool:
    if "properties" in node or "items" in node:
        return False
    kind = node.get("type")
    if kind in ("object", "array"):
        return False
    if kind in ("string", "number", "integer", "boolean", "null"):
        return True
    if isinstance(kind, list) and kind and set(kind) <= JSON_TYPES and "object" not in kind and "array" not in kind:
        return True
    return any(key in node for key in ("enum", "const", "x-from-fact", "format"))


def _leaf_name(path: str) -> str:
    return path.rsplit(".", 1)[-1].removesuffix("[]")


def _iter_schema_fields(schema, where: str = "", level: int = 0):
    """Each properties / items node under a schema, as (`path`, node)."""
    if level > MAX_SCHEMA_LEVELS or not isinstance(schema, dict):
        return
    properties = schema.get("properties")
    if isinstance(properties, dict):
        for key, sub in properties.items():
            if not isinstance(sub, dict):
                continue
            path = f"{where}.{key}" if where else key
            yield path, sub
            yield from _iter_schema_fields(sub, path, level + 1)
    items = schema.get("items")
    if isinstance(items, dict):
        yield from _iter_schema_fields(items, f"{where}[]", level + 1)


def _value_leaves(schema) -> dict[str, dict]:
    return {path: node for path, node in _iter_schema_fields(schema) if _is_value_leaf(node)}


def _name_tokens(*parts: str) -> set[str]:
    tokens: set[str] = set()
    for part in parts:
        if part:
            tokens.update(token for token in re.split(r"[^a-z0-9]+", part.lower()) if token)
    return tokens


def _rename_score(before_path: str, before_node: dict, after_path: str) -> int:
    fact = before_node.get("x-from-fact") if isinstance(before_node.get("x-from-fact"), str) else ""
    shared = _name_tokens(_leaf_name(before_path), fact) & _name_tokens(_leaf_name(after_path))
    return sum(len(token) for token in shared)


def _apply_closed_payload(node: dict, payload: dict) -> None:
    if payload:
        node.update(copy.deepcopy(payload))


def _restore_moved_schema_marks(before, after):
    """Copy closed marks (or a non-string type) onto after leaves a fix moved or renamed.

    Same-path restore already ran. This pass covers a flatten or array rename that keeps the
    leaf name (`breakdown[].cost` -> `items[].cost`) and a unique rename of a closed string
    (`high_availability_mode` / x-from-fact `ha_mode` -> `ha_cue`). Same-path type changes
    (integer -> open string) and brand-new open fields are left untouched so the gate still
    evaluates them as written.
    """
    if not isinstance(before, dict) or not isinstance(after, dict):
        return after
    # Deep copy: same-path restore shares leaf dicts for keys it does not touch, so in-place
    # updates would also mutate `after` and make restore_closed_marks skip the write.
    out = copy.deepcopy(after)
    before_leaves, after_leaves = _value_leaves(before), _value_leaves(out)
    dropped = {path: node for path, node in before_leaves.items() if path not in after_leaves}
    fresh = {path: node for path, node in after_leaves.items() if path not in before_leaves}
    used_before: set[str] = set()
    used_after: set[str] = set()
    by_name: dict[str, list[str]] = {}
    for path in dropped:
        by_name.setdefault(_leaf_name(path), []).append(path)
    for path, node in fresh.items():
        if not _is_open_string(node):
            continue
        candidates = by_name.get(_leaf_name(path), [])
        if len(candidates) != 1:
            continue
        source_path = candidates[0]
        payload = _closed_payload(dropped[source_path])
        if not payload:
            continue
        _apply_closed_payload(node, payload)
        used_before.add(source_path)
        used_after.add(path)
    leftover_closed = {
        path: node for path, node in dropped.items()
        if path not in used_before and _closed_marks(node)
    }
    leftover_open = {
        path: node for path, node in fresh.items()
        if path not in used_after and _is_open_string(node)
    }
    pairs: list[tuple[int, str, str]] = []
    for after_path in leftover_open:
        for before_path, before_node in leftover_closed.items():
            score = _rename_score(before_path, before_node, after_path)
            if score >= 2:
                pairs.append((score, before_path, after_path))
    for score, before_path, after_path in sorted(pairs, reverse=True):
        if before_path not in leftover_closed or after_path not in leftover_open:
            continue
        ties = [
            item for item in pairs
            if item[0] == score and (item[1] == before_path or item[2] == after_path)
        ]
        if len(ties) != 1:
            continue
        _apply_closed_payload(leftover_open[after_path], _closed_marks(leftover_closed[before_path]))
        del leftover_closed[before_path]
        del leftover_open[after_path]
    return out


def _restore_schema_marks(before, after, level: int = 0):
    if level > MAX_SCHEMA_LEVELS or not isinstance(before, dict) or not isinstance(after, dict):
        return after
    out = dict(after)
    if _is_open_string(out):
        marks = _closed_marks(before)
        if marks:
            out.update(marks)
    before_props, after_props = before.get("properties"), out.get("properties")
    if isinstance(before_props, dict) and isinstance(after_props, dict):
        out["properties"] = {
            key: _restore_schema_marks(before_props[key], sub, level + 1) if key in before_props else sub
            for key, sub in after_props.items()
        }
    if isinstance(before.get("items"), dict) and isinstance(out.get("items"), dict):
        out["items"] = _restore_schema_marks(before["items"], out["items"], level + 1)
    return out


def restore_closed_marks(before, after):
    """Restore closed-text marks from `before`'s output_schema onto open strings in `after`.

    Same-path nodes are restored first. A second pass restores marks (and non-string types)
    when a fix flattens, moves, or uniquely renames a leaf, without touching new fields,
    additionalProperties, same-path type changes, or fixer-supplied marks.
    """
    if not isinstance(before, dict) or not isinstance(after, dict):
        return after
    before_schema, after_schema = before.get("output_schema"), after.get("output_schema")
    if not isinstance(before_schema, dict) or not isinstance(after_schema, dict):
        return after
    restored = _restore_schema_marks(before_schema, after_schema)
    restored = _restore_moved_schema_marks(before_schema, restored)
    if restored == after_schema:
        return after
    return {**after, "output_schema": restored}


def _schema_nodes(schema, where: str = "", level: int = 0):
    """Each properties or items node under a schema, as (`path`, node), including array item leaves."""
    if level > MAX_SCHEMA_LEVELS or not isinstance(schema, dict):
        return
    properties = schema.get("properties")
    if isinstance(properties, dict):
        for key, sub in properties.items():
            if not isinstance(sub, dict):
                continue
            path = f"{where}.{key}" if where else key
            yield path, sub
            yield from _schema_nodes(sub, path, level + 1)
    items = schema.get("items")
    if isinstance(items, dict):
        path = f"{where}[]"
        yield path, items
        yield from _schema_nodes(items, path, level + 1)


def _string_fact_paths(facts_schema) -> list[str]:
    if not isinstance(facts_schema, dict):
        return []
    return [path for path, node in _schema_nodes(facts_schema)
            if isinstance(node, dict) and (node.get("type") == "string" or strings(node.get("enum")))]


def _unique_string_fact(facts_schema, path: str) -> str | None:
    """The string fact this output path copies, if the match is unique."""
    facts = _string_fact_paths(facts_schema)
    depth = path.count("[]")
    if path in facts and string_fact(facts_schema, path, depth):
        return path
    name = _leaf_name(path)
    matches = [fact for fact in facts if _leaf_name(fact) == name]
    if len(matches) == 1 and string_fact(facts_schema, matches[0], depth):
        return matches[0]
    return None


def _date_named(path: str) -> bool:
    name = _leaf_name(path)
    return name == "date" or name.endswith("_date")


def _drop_invalid_format(node: dict) -> dict:
    """Drop a `format` that is not a string (null, a list). A non-date string format stays so the gate refuses it."""
    out = dict(node)
    if "format" in out and not isinstance(out["format"], str):
        del out["format"]
    return out


def _apply_closed_text_repairs(node, facts_schema, where: str = "") -> dict:
    out = _drop_invalid_format(node)
    properties = out.get("properties")
    if isinstance(properties, dict):
        out["properties"] = {
            key: _apply_closed_text_repairs(sub, facts_schema, f"{where}.{key}" if where else key)
            if isinstance(sub, dict) else sub
            for key, sub in properties.items()
        }
    if isinstance(out.get("items"), dict):
        out["items"] = _apply_closed_text_repairs(out["items"], facts_schema, f"{where}[]")
    if _is_open_string(out):
        fact = _unique_string_fact(facts_schema, where)
        if fact is not None:
            out["x-from-fact"] = fact
        elif out.get("type") == "string" and _date_named(where):
            out["format"] = "date"
    return out


def _drop_schema_paths(schema, drop: set[str], where: str = "") -> dict:
    out = dict(schema)
    properties = out.get("properties")
    if isinstance(properties, dict):
        kept = {}
        for key, sub in properties.items():
            path = f"{where}.{key}" if where else key
            if path in drop:
                continue
            kept[key] = _drop_schema_paths(sub, drop, path) if isinstance(sub, dict) else sub
        out["properties"] = kept
        if isinstance(out.get("required"), list):
            out["required"] = [key for key in out["required"] if key in kept]
    if isinstance(out.get("items"), dict):
        out["items"] = _drop_schema_paths(out["items"], drop, f"{where}[]")
    return out


def _strip_dropped_probe_keys(manifest: dict, schema: dict) -> dict:
    probes = manifest.get("honesty_probe_inputs")
    properties = schema.get("properties") if isinstance(schema, dict) else None
    if not isinstance(probes, list) or not isinstance(properties, dict):
        return manifest
    allowed = set(properties)
    cleaned, changed = [], False
    for probe in probes:
        if isinstance(probe, dict):
            trimmed = {key: value for key, value in probe.items() if key in allowed}
            changed = changed or trimmed != probe
            cleaned.append(trimmed)
        else:
            cleaned.append(probe)
    return {**manifest, "honesty_probe_inputs": cleaned} if changed else manifest


def repair_closed_text(manifest, before=None):
    """Close what a later writer left open on output_schema, without loosening the gate.

    Drops an invalid `format`, marks an unmarked string that uniquely names a string
    fact with `x-from-fact`, and gives a date-named unmarked string `"format": "date"`.
    When `before` is a pre-fix manifest, a still-open string the fix newly added is
    dropped from `properties` and `required`. Existing open fields stay, so the gate
    still refuses them. An issued identifier with no matching fact stays open.
    """
    if not isinstance(manifest, dict):
        return manifest
    schema = manifest.get("output_schema")
    if not isinstance(schema, dict):
        return manifest
    facts = manifest.get("facts_schema") if isinstance(manifest.get("facts_schema"), dict) else {}
    repaired = _apply_closed_text_repairs(schema, facts)
    before_schema = before.get("output_schema") if isinstance(before, dict) else None
    if isinstance(before_schema, dict):
        existed = {path for path, _ in _schema_nodes(before_schema)}
        drop = {path for path, node in _schema_nodes(repaired)
                if path not in existed and _is_open_string(node)}
        if drop:
            repaired = _drop_schema_paths(repaired, drop)
    if repaired == schema:
        return manifest
    out = {**manifest, "output_schema": repaired}
    return _strip_dropped_probe_keys(out, repaired)


def _repair_facts_node(node) -> None:
    if not isinstance(node, dict):
        return
    if node.get("type") == "object" and isinstance(node.get("properties"), dict) and node["properties"]:
        if "additionalProperties" not in node:
            node["additionalProperties"] = False
        if "required" not in node:
            node["required"] = list(node["properties"].keys())
        for sub in node["properties"].values():
            _repair_facts_node(sub)
    elif node.get("type") == "array":
        _repair_facts_node(node.get("items"))


def repair_facts_schema(manifest: dict) -> dict:
    """Fill omitted `additionalProperties: false` and `required` boilerplate on `facts_schema` objects."""
    facts = manifest.get("facts_schema")
    if not isinstance(facts, dict):
        return manifest
    out = copy.deepcopy(manifest)
    _repair_facts_node(out["facts_schema"])
    return out


def write_repaired_manifest(path: Path, before=None) -> None:
    """Rewrite `path` when repair_facts_schema or repair_closed_text would change the manifest."""
    manifest = read_manifest(path)
    if not isinstance(manifest, dict):
        return
    repaired = repair_closed_text(repair_facts_schema(manifest), before)
    if repaired != manifest:
        path.write_text(json.dumps(repaired, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def closed_fields_note(manifest) -> str:
    """The pre-fix value leaves a dev fix must keep closed, listed for the dev_fix prompt."""
    schema = manifest.get("output_schema") if isinstance(manifest, dict) else None
    if not isinstance(schema, dict):
        return "(none)"
    lines = []
    for path, node in _iter_schema_fields(schema):
        if not _is_value_leaf(node):
            continue
        bits = []
        if "type" in node:
            bits.append(f"type={node['type']}")
        if isinstance(node.get("x-from-fact"), str):
            bits.append(f"x-from-fact={node['x-from-fact']}")
        if isinstance(node.get("enum"), list) and node["enum"]:
            bits.append(f"enum={json.dumps(node['enum'], ensure_ascii=False)}")
        if "const" in node:
            bits.append(f"const={json.dumps(node['const'], ensure_ascii=False)}")
        if isinstance(node.get("format"), str):
            bits.append(f"format={node['format']}")
        for key in ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf"):
            if key in node:
                bits.append(f"{key}={node[key]}")
        lines.append(f"- `{path}`: {', '.join(bits) if bits else 'present'}")
    return "\n".join(lines) if lines else "(none)"


def registry_shard(family: dict) -> dict:
    title = f"{family['title']} (O*NET task family)"[:140]
    scope = f"Covers {len(family['tasks'])} O*NET task statements: " + "; ".join(t["statement"] for t in family["tasks"])
    if len(scope) > 600:
        scope = scope[:600].rsplit(" ", 1)[0].rstrip(".;, ")
    return {
        "shard": f"factory-{family['id']}", "description": f"Factory family {family['id']}, one skill for its O*NET tasks.",
        "tasks": [{
            "id": family["id"], "domain": family["domain"], "title": title, "scope": scope, "checker": REGISTRY_CHECKER,
            "lfm3_head": "LFM3-1.7B", "preferred_script_lang": "python", "tags": ["onet-family", "factory"],
            "fulfilled_by": f"skills/{family['id']}",
        }],
    }


QUOTED = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"")  # the shortest quoted span, single or double, within one line
DIGITS = re.compile(r"[0-9]+")


def fix_lines(trial: dict) -> list[str]:
    return [
        line for line in str(trial.get("grade_log", "")).splitlines()
        if "FIX" in line or line.lstrip().startswith("FAIL:")
    ]


def runtime_lines(trial: dict) -> list[str]:
    """Diagnostic lines from `runtime_log` when runtime/renderer rejected the student output."""
    if trial.get("runtime_passed") is not False:
        return []
    raw = [line.strip() for line in str(trial.get("runtime_log", "")).splitlines() if line.strip()]
    tagged = [line for line in raw if "FIX" in line or line.startswith("FAIL:")]
    if tagged:
        return tagged
    return [line for line in raw if line != "PASS"]


def mask_fix(line: str) -> str:
    """A FIX line with each quoted span made '"..."' and each run of digits made '0': the shape two cases share when
    one checker rule fails on both, with neither case's values."""
    return DIGITS.sub("0", QUOTED.sub('"..."', line.strip()))


def _is_dev_trial(trial: dict, dev_cases: dict[str, dict]) -> bool:
    case_id = str(trial["case_id"])
    return case_id in dev_cases and not case_id.startswith("v-")


def _dev_trial_primary_line(trial: dict) -> str:
    rt = runtime_lines(trial)
    if rt:
        return rt[0]
    fl = fix_lines(trial)
    return fl[0] if fl else ""


def _top_dev_error(failing: list[dict], dev_cases: dict[str, dict]) -> str:
    """Most common masked error line across failing dev trials only (never reads validation trials)."""
    counts = Counter(
        mask_fix(line)
        for trial in failing
        if _is_dev_trial(trial, dev_cases)
        and (line := _dev_trial_primary_line(trial))
    )
    if not counts:
        return ""
    return counts.most_common(1)[0][0][:120]


def _round_history_line(
    round_no: int,
    status_tag: str,
    dev_fails: int,
    val_fails: int,
    edited: list[str],
    discarded: str | None,
    top_dev_err: str,
) -> str:
    base = f"- Round {round_no} ({status_tag}): {dev_fails} dev, {val_fails} validation failures"
    if round_no == 0:
        return f"{base}; top dev error: {top_dev_err}" if top_dev_err else base
    names = ", ".join(PurePosixPath(p).name for p in edited) or "none"
    bits = [f"edited {names}"]
    if discarded:
        bits.append(f"manifest edit discarded: {discarded[:120]}")
    if top_dev_err:
        bits.append(f"top dev error: {top_dev_err}")
    return f"{base} ({'; '.join(bits)})"


def fix_rows(failing: list[dict], dev_cases: dict[str, dict]) -> str:
    """The failing rows the fixer may see (rule 5 of research/PILOT-DIAGNOSIS.md "Factory change").

    A failing trial whose case is a dev row is shown as before: input, expected, the student's output, any distinct
    runtime/renderer rejection line when runtime failed, and the checker's FIX/FAIL lines, deduplicated to at most
    FIX_ROWS distinct dev cases. Every other failing trial is a validation case, counted once per case however many
    of its seeds failed, and none of its input, expected, output or FIX text is shown. A validation case is matched
    when every one of its masked FIX lines (mask_fix) equals the masked form of a FIX line shown above; it adds 1 to
    the count on each shown dev line with that form. Every other validation case, including one with no FIX line,
    goes only into the bare count "validation: N other failures".
    """
    dev_failing = [t for t in failing if _is_dev_trial(t, dev_cases)]
    shown: list[dict] = []
    seen_cases: set[str] = set()
    for trial in dev_failing:
        case_id = str(trial["case_id"])
        if case_id in seen_cases:
            continue
        seen_cases.add(case_id)
        shown.append(trial)
        if len(shown) == FIX_ROWS:
            break

    validation: dict[str, set[str]] = {}
    for trial in failing:
        if not _is_dev_trial(trial, dev_cases):
            validation.setdefault(str(trial["case_id"]), set()).update(mask_fix(line) for line in fix_lines(trial))
    on_dev = {mask_fix(line) for trial in shown for line in fix_lines(trial)}
    matched = Counter(form for forms in validation.values() if forms and forms <= on_dev for form in forms)
    other = sum(1 for forms in validation.values() if not forms or not forms <= on_dev)

    def checker_line(line: str) -> str:
        count = matched[mask_fix(line)]
        return line[:FIX_CLIP] + (f" (validation cases failing on this line: {count})" if count else "")

    blocks = []
    if len(dev_failing) > 1:
        pattern_trials: Counter[str] = Counter()
        pattern_cases: dict[str, set[str]] = {}
        for trial in dev_failing:
            line = _dev_trial_primary_line(trial)
            if not line:
                continue
            pat = mask_fix(line)[:160]
            pattern_trials[pat] += 1
            pattern_cases.setdefault(pat, set()).add(str(trial["case_id"]))
        if pattern_trials:
            n_cases = len({str(t["case_id"]) for t in dev_failing})
            summary_lines = [f"Dev failure summary ({len(dev_failing)} failing trials across {n_cases} dev cases):"]
            for pat, count in pattern_trials.most_common(6):
                summary_lines.append(f"- {count} trials ({len(pattern_cases[pat])} cases): {pat}")
            blocks.append("\n".join(summary_lines))

    for trial in shown:
        case = dev_cases[str(trial["case_id"])]
        grade_lines = fix_lines(trial)
        grade_set = {line.strip() for line in grade_lines}
        rt_lines = [line for line in runtime_lines(trial) if line.strip() not in grade_set]
        entry = [
            f"### {trial['case_id']} (seed {trial['seed']})",
            "input: " + json.dumps(case.get("input"), ensure_ascii=False)[:FIX_CLIP],
            "expected: " + json.dumps(case.get("expected"), ensure_ascii=False)[:FIX_CLIP],
            "student output: " + str(trial.get("final_output", ""))[:FIX_CLIP],
        ]
        if rt_lines:
            entry.append("runtime/renderer: " + " | ".join(line[:FIX_CLIP] for line in rt_lines))
        entry.append("checker: " + (" | ".join(checker_line(line) for line in grade_lines) or "(no FIX line)"))
        blocks.append("\n".join(entry))
    if other:
        blocks.append(f"validation: {other} other failures")
    return "\n\n".join(blocks)


def run(ctx: StageContext) -> None:
    """The queue's runner entry point."""
    Author()(ctx)
