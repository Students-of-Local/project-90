"""The dispatcher grader: the queue-owned heldout, certified and pr stages.

`p90 factory resume --runner p90.factory.author:run --grader p90.factory.grade:grade`. No author model
writes here. A held-out or coverage failure is terminal for the attempt (HeldoutFailed), and every
held-out eval and certify run is logged by `p90.attempts`.
"""
from __future__ import annotations

import csv
import hashlib
import json
import logging
import re
import shutil
import subprocess
from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timezone
from decimal import Decimal
from functools import cached_property
from pathlib import Path

from p90 import attempts
from p90.decision import DecisionError, decision_url, probe
from p90.factory.author import GATES, HELDOUT_GEN, Author, protocol, skill_paths, student_model, student_url
from p90.factory.family import (
    MIN_CASES_PER_TASK, MIN_TRIALS, SEEDS, family_path, family_sha256, load_family, validate_family,
)
from p90.factory.generate import normalized, private_dir, write_private
from p90.factory.lanes import git_env
from p90.factory.ledger import state_dir
from p90.factory.outcomes import outcomes
from p90.factory.queue import (
    GIT_SAFE, OLDER_SPEC_REASON, DecisionServerDown, GradeContext, HeldoutFailed, OlderSpec, QueueError,
)
from p90.factory.router import model_family
from p90.factory.sandbox import sandbox_executor
from p90.security import scan_path

LOG = logging.getLogger("p90.factory")
MAX_FAMILY_ATTEMPTS = 3
# Every HeldoutFailed reason starts with one of these. Only VERDICT_PREFIXES carry a student verdict: an attempt
# limit, an unchanged rerun or reused cases can follow an attempt that errored or was stopped before any verdict.
HELDOUT_PREFIX, COVERAGE_PREFIX, NOT_CERTIFIED_PREFIX = "held-out:", "coverage verdict:", "not certified:"
ATTEMPT_LIMIT, UNCHANGED_RERUN, CASES_REUSED = (
    "attempt limit", "held-out rerun of an unchanged skill", "held-out cases reused")
HELDOUT_FAILED_REASONS = (HELDOUT_PREFIX, COVERAGE_PREFIX, NOT_CERTIFIED_PREFIX, ATTEMPT_LIMIT, UNCHANGED_RERUN,
                          CASES_REUSED)
VERDICT_PREFIXES = (HELDOUT_PREFIX, COVERAGE_PREFIX, NOT_CERTIFIED_PREFIX)
PER_TASK_TRIALS = SEEDS * MIN_CASES_PER_TASK
COVERAGE_PROMPT = Path("research/frame/COVERAGE.md")
COVERAGE_DIR = Path("research/frame/coverage")
TASK_STATEMENTS = Path("research/frame/onet/task_statements.csv")
COVERAGE_BLOCK = re.compile(r"<!-- coverage:begin -->\n(.*?)<!-- coverage:end -->", re.S)
VERDICTS = ("represents", "narrower", "different")
COVERAGE_MAX_TOKENS = 1000
COVERAGE_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "task_id": {"type": "STRING"},
        "verdict": {"type": "STRING", "enum": list(VERDICTS)},
        "reason": {"type": "STRING"},
    },
    "required": ["task_id", "verdict", "reason"],
}
# RUBRIC.md item 9b: baidu/ernie-5.5-flash-preview:free when an xAI model wrote skill text, else grok-4.7-medium. (family, kind, model)
CHECKERS = (
    ("xai", "coverage_grok", "grok-4.7-medium"),
    ("baidu", "coverage_ernie", "baidu/ernie-5.5-flash-preview:free"),
)


def coverage_checker(authors: Iterable[str]) -> tuple[str, str]:
    """RUBRIC.md item 9b: baidu/ernie-5.5-flash-preview:free when any xAI model wrote skill text, else grok-4.7-medium."""
    families = {model_family(model) for model in authors}
    if "unknown" in families:
        raise QueueError("unknown author family")
    by_family = {family: (kind, model) for family, kind, model in CHECKERS}
    return by_family["baidu"] if "xai" in families else by_family["xai"]


def accepted_coverage_models(authors: Iterable[str]) -> frozenset[str]:
    """Models whose persisted `represents` verdict satisfies RUBRIC.md item 9b, including the pre-2026-12-05 pair."""
    author_list = list(authors)
    _, current = coverage_checker(author_list)
    families = {model_family(model) for model in author_list}
    legacy = "gemini-3.8-flash" if "anthropic" in families else "claude-sonnet-5-5"
    return frozenset({current, legacy})


def coverage_user_text(system: str, task_id: str, title: str, onet_soc: str, statement: str,
                       cases: Iterable[str]) -> str:
    """The coverage checker's prompt for one task: the binding check (held-out cases) and dev_eval's early check (dev
    and validation cases) both build it here, so the two cannot drift. `cases` are the committed JSONL lines."""
    return "\n".join([
        system, "", "---", "", f"Task ID: {task_id}", f"Occupation: {title} (O*NET-SOC {onet_soc})",
        f"Task statement: {statement}", "", "Held-out cases:", *cases,
    ])


def student_eval(skill_id: str, mode: str, root: Path, model: str, sandbox=None) -> dict:
    from p90.runner import evaluate_skill

    return evaluate_skill(skill_id, mode=mode, split="heldout", seeds=SEEDS, model=model, backend_name="openai",
                          base_url=student_url(), workers=1, verbose=False, root=root, executor=sandbox_executor(sandbox))


def certify_skill(skill_id: str, root: Path):
    from p90.catalog import evaluate_certification

    return evaluate_certification(skill_id, root, official=True)


def git(worktree: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *GIT_SAFE, *args], cwd=worktree, capture_output=True, env=git_env())


def base_file(worktree: Path, name: str, family_id: str) -> bytes | None:
    """A file as the base branch had it when the family was claimed: at the claim commit's parent, by sha, so
    nothing a teacher or a sandboxed script wrote on the family branch feeds into it. None if it was not there.

    The claim is this family's oldest: on first-parent history, with a `P90-Stage: claimed` trailer and a
    subject naming the family. Other families' claims reach the base branch through merge commits, and a squash
    merge's body can carry a claim line onto its first-parent history; the oldest of those predates this
    family's file (live 2026-12-03: s0194, s0211, s0231, s0326 and s0333 failed "protocol changed")."""
    found = git(worktree, "log", "--first-parent",
                "--format=%H%x00%s%x00%(trailers:key=P90-Stage,valueonly,separator=%x2C)")
    entries = (line.split("\0") for line in found.stdout.decode().splitlines()) if found.returncode == 0 else ()
    claims = [entry[0] for entry in entries if len(entry) == 3 and entry[2] == "claimed"
              and entry[1].startswith(f"factory({family_id}): ")]
    shown = git(worktree, "show", f"{claims[-1]}^:{name}") if claims else None
    return shown.stdout if shown is not None and shown.returncode == 0 else None


def base_protocol(worktree: Path, family_id: str, model: str) -> tuple[dict, str]:
    """The protocol rebuilt from the family file on the base branch, and that file's hash."""
    shown = base_file(worktree, family_path(worktree, family_id).relative_to(worktree).as_posix(), family_id)
    if shown is None:
        raise QueueError("protocol changed")
    try:
        family = validate_family(json.loads(shown), family_id)
    except (ValueError, QueueError) as exc:
        raise QueueError("protocol changed") from exc
    sha = hashlib.sha256(shown).hexdigest()
    return protocol(family, sha, model), sha


def check_protocol(worktree: Path, family_id: str, model: str) -> dict:
    """The pre-registration must be byte for byte what the spec commit wrote, and equal to the protocol rebuilt
    from the base branch's family file for this student; the worktree's family file must be that same file.

    When committed and worktree bytes match, the family file matches the base branch, and `registered` differs
    from `expected` only in `gates` (e.g. a gate was added to `GATES` after the spec ran), raise `OlderSpec` so
    the queue rewinds the family without spending a try. Any other difference raises `protocol changed`.
    """
    name = skill_paths(family_id)["protocol"]
    found = git(worktree, "log", "-1", "--format=%H", "--grep=^P90-Stage: spec$")
    sha = found.stdout.decode().strip()
    committed = git(worktree, "show", f"{sha}:{name}") if found.returncode == 0 and sha else None
    current = worktree / name
    if committed is None or committed.returncode or not current.is_file() or current.read_bytes() != committed.stdout:
        raise QueueError("protocol changed")
    expected, family_hash = base_protocol(worktree, family_id, model)
    try:
        registered = json.loads(committed.stdout)
        same_family = family_sha256(worktree, family_id) == family_hash
    except (ValueError, OSError):
        raise QueueError("protocol changed") from None
    if not same_family:
        raise QueueError("protocol changed")
    if registered != expected:
        gates = registered.get("gates") if isinstance(registered, dict) else None
        if (isinstance(gates, list) and all(isinstance(g, str) for g in gates)
                and gates != list(GATES) and {**registered, "gates": list(GATES)} == expected):
            raise OlderSpec(OLDER_SPEC_REASON)
        raise QueueError("protocol changed")
    return registered

def core_sha256(skill_dir: Path) -> str:
    """The skill without its cases: a new attempt must change this, not only draw new cases."""
    lines = sorted(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(skill_dir).as_posix()}\n"
        for p in skill_dir.rglob("*")
        if p.is_file() and p.relative_to(skill_dir).parts[0] != "evals" and "__pycache__" not in p.parts
    )
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def case_hashes(rows: list[dict]) -> list[str]:
    """Sorted sha256 of each case's input, normalized as the unique-inputs and overlap gates compare them, so a
    reshuffled, re-id'd or re-spaced copy of a case has the same hash."""
    return sorted(hashlib.sha256(normalized(row["input"]).encode()).hexdigest() for row in rows)


def heldout_verdict(result: dict, family: dict, rows: list[dict]) -> str | None:
    """None on a pass, else the reason: 0 failures, at least 30 trials and 9 per task."""
    summary = result["summary"]
    if summary["failures"]:
        return f"{HELDOUT_PREFIX} {summary['failures']} failures of {summary['total']} trials"
    if summary["total"] < MIN_TRIALS:
        return f"{HELDOUT_PREFIX} {summary['total']} trials, under {MIN_TRIALS}"
    sample = {str(row["id"]): row["sample_no"] for row in rows}
    counts = Counter(sample.get(str(trial["case_id"])) for trial in result["trials"])
    short = [str(t["sample_no"]) for t in family["tasks"] if counts[t["sample_no"]] < PER_TASK_TRIALS]
    if short:
        return f"{HELDOUT_PREFIX} under {PER_TASK_TRIALS} trials for samples {', '.join(short)}"
    return None


def parse_verdict(text: str, task_id: str) -> dict:
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _end = decoder.raw_decode(text, match.start())
        except ValueError:
            continue
        if (isinstance(value, dict) and str(value.get("task_id")) == task_id and value.get("verdict") in VERDICTS
                and isinstance(value.get("reason"), str)):
            return {"verdict": value["verdict"], "reason": value["reason"][:300]}
        break
    raise QueueError("coverage reply not parseable")


def read_jsonl(path: Path) -> list[dict]:
    return jsonl_rows(path.read_bytes()) if path.is_file() else []


def jsonl_rows(data: bytes) -> list[dict]:
    return [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def occupations(root: Path, task_ids: set[str]) -> dict[str, str]:
    path = root / TASK_STATEMENTS
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8", newline="") as handle:
        return {row["Task ID"]: row["Title"] for row in csv.DictReader(handle) if row["Task ID"] in task_ids}


class Grader:
    def __init__(self, *, router=None, evaluate=student_eval, certify=certify_skill, run=subprocess.run,
                 state: Path | None = None, model: str | None = None):
        self._router, self.evaluate, self.certify, self.run = router, evaluate, certify, run
        self.model = model or student_model()
        self.state = Path(state) if state else state_dir()

    @cached_property
    def router(self):
        from p90.factory.router import Router

        return self._router or Router()

    def __call__(self, ctx: GradeContext) -> None:
        stages = {"heldout": self.heldout, "certified": self.certified, "pr": self.pr}
        if ctx.stage not in stages:
            raise QueueError(f"the grader has no {ctx.stage} stage")
        stages[ctx.stage](ctx, check_protocol(ctx.worktree, ctx.family_id, self.model), load_family(ctx.worktree, ctx.family_id))

    def folder(self, family_id: str) -> Path:
        return private_dir(self.state / "factory" / "heldout" / family_id)

    def heldout(self, ctx: GradeContext, protocol: dict, family: dict) -> None:
        root, sid, folder = ctx.worktree, ctx.family_id, self.folder(ctx.family_id)
        if not scan_path(root / "skills" / sid, strict=True).passed:
            raise QueueError("held-out gate failed: scan")
        from p90.runner import save_result

        tried = sorted(folder.glob("attempt-*.json"))
        core, cases = core_sha256(root / "skills" / sid), hashlib.sha256(ctx.heldout.read_bytes()).hexdigest()
        hashes = case_hashes(read_jsonl(ctx.heldout))
        saved = [json.loads(path.read_text(encoding="utf-8")) for path in tried]
        logged = attempts.read_log(root)
        for record in (r for entry in saved for r in entry["records"]):  # the stage's own commit may never have landed
            if record not in logged:
                attempts._append(root, record)
        passed = next((entry for entry in saved if entry.get("status") == "passed"
                       and (entry["core_sha256"], entry["heldout_sha256"]) == (core, cases)), None)
        if passed:  # this attempt passed and was stopped before its commit: its result stands, with no rerun
            shutil.copyfile(ctx.heldout, root / "skills" / sid / "evals" / "heldout.jsonl")
            for result in passed["results"].values():
                save_result(result, root)
            return
        if len(tried) >= MAX_FAMILY_ATTEMPTS:
            raise HeldoutFailed(ATTEMPT_LIMIT)
        if any(entry["core_sha256"] == core for entry in saved):
            raise HeldoutFailed(UNCHANGED_RERUN)
        # Any case an earlier attempt saw; an attempt saved before case hashes falls back to its file hash.
        if any(set(hashes) & set(entry["case_hashes"]) if "case_hashes" in entry else entry.get("heldout_sha256") == cases
               for entry in saved):
            raise HeldoutFailed(CASES_REUSED)
        try:
            manifest = json.loads((root / "skills" / sid / "manifest.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            manifest = None
        if not isinstance(manifest, dict):
            raise QueueError("held-out gate failed: manifest.json is not a JSON object")
        if manifest.get("decision_model"):  # a down server must spend no attempt and no cases: the queue waits
            try:
                probe(decision_url())
            except DecisionError:
                raise DecisionServerDown("decision server down") from None
        shutil.copyfile(ctx.heldout, root / "skills" / sid / "evals" / "heldout.jsonl")
        model, before = protocol["student_model"], attempts.read_log(root)
        try:
            started = attempts.begin(root, sid, "eval", model)
        except attempts.AttemptError as error:
            raise HeldoutFailed(ATTEMPT_LIMIT if "already has" in str(error) else UNCHANGED_RERUN) from None
        # Counted before the student sees a case: a kill from here on still uses up this skill and these cases.
        record, entry = folder / f"attempt-{len(tried) + 1}.json", {"status": "started", "core_sha256": core,
                                                                     "heldout_sha256": cases, "case_hashes": hashes}

        def save(**fields) -> None:
            entry.update(fields, records=[r for r in attempts.read_log(root) if r not in before])
            write_private(record, json.dumps(entry, indent=2))

        save()
        results: dict[str, dict] = {}
        try:
            for mode in ("bare", "distilled"):  # the bare baseline on the same split, model and settings
                results[mode] = self.evaluate(sid, mode, root, model)
                save_result(results[mode], root)
        except BaseException as exc:
            attempts.end(root, started, {"modes": {m: r["summary"] for m, r in results.items()}, "error": type(exc).__name__})
            save(status="error")
            raise
        attempts.end(root, started, {"modes": {m: r["summary"] for m, r in results.items()}})
        reason = heldout_verdict(results["distilled"], family, read_jsonl(ctx.heldout))
        if reason:
            save(status="failed", reason=reason, eval=results["distilled"])
            (folder / "seed").unlink(missing_ok=True)  # the next attempt draws fresh cases
            raise HeldoutFailed(reason)
        save(status="passed", results=results)
        LOG.info("family %s: held-out passed", sid)

    def certified(self, ctx: GradeContext, protocol: dict, family: dict) -> None:
        root, sid = ctx.worktree, ctx.family_id
        missed = self.coverage(root, sid, family)
        if missed:
            raise HeldoutFailed(f"{COVERAGE_PREFIX} samples {', '.join(missed)} not represented")
        try:
            started = attempts.begin(root, sid, "certify", protocol["student_model"])
        except attempts.AttemptError as error:
            raise QueueError(str(error)[:300]) from None
        try:
            report = self.certify(sid, root)
        except BaseException as exc:
            attempts.end(root, started, {"error": type(exc).__name__})
            raise
        attempts.end(root, started, {"certified": report.certified, "passed": report.distilled_passed,
                                     "total": report.distilled_total, "failures": report.distilled_failures})
        if not report.certified:
            raise HeldoutFailed(f"{NOT_CERTIFIED_PREFIX} {len(report.reasons)} reasons")
        from p90.catalog import report_to_dict

        out = root / "results" / sid / "p90-cert.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report_to_dict(report), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def coverage(self, root: Path, sid: str, family: dict) -> list[str]:
        """RUBRIC.md item 9b: one verdict per (task, skill hash, prompt); the first one binds."""
        authors = Author(router=self.router).skill_text_authors(sid)
        kind, checker = coverage_checker(authors)
        accepted = accepted_coverage_models(authors)
        base, here = base_file(root, COVERAGE_PROMPT.as_posix(), family["id"]), root / COVERAGE_PROMPT
        block = COVERAGE_BLOCK.search(base.decode("utf-8")) if base is not None else None
        if block is None or here.is_symlink() or not here.is_file() or here.read_bytes() != base:
            raise QueueError("coverage prompt changed")
        system = block.group(1).strip()
        prompt_sha = hashlib.sha256(system.encode()).hexdigest()
        sha = attempts.skill_sha256(root / "skills" / sid)
        log, private = root / COVERAGE_DIR / f"{sid}.jsonl", self.folder(sid) / "coverage.jsonl"
        logged = read_jsonl(log)
        for row in read_jsonl(private):  # a rewind drops the worktree log; the PR still publishes earlier verdicts
            if row not in logged:
                append_jsonl(log, row)
                logged.append(row)
        bound: dict[str, dict] = {}
        merged = jsonl_rows(base_file(root, (COVERAGE_DIR / f"{sid}.jsonl").as_posix(), family["id"]) or b"")
        for row in read_jsonl(private) + merged:  # the state copy survives a failed stage; the worktree's binds nothing
            if (row["skill_sha256"], row["prompt_sha256"]) == (sha, prompt_sha):
                bound.setdefault(row["task_id"], row)
        lines = (root / "skills" / sid / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines()
        titles = occupations(root, {t["task_id"] for t in family["tasks"]})
        for task in family["tasks"]:
            tid = task["task_id"]
            if tid in bound:
                continue
            cases = [line for line in lines if line.strip() and json.loads(line).get("sample_no") == task["sample_no"]]
            prompt = coverage_user_text(system, tid, titles.get(tid, "unknown"), task["onet_soc"], task["statement"],
                                        cases)
            result = self.router.route(
                kind, prompt, COVERAGE_MAX_TOKENS, family_id=sid, stage="coverage",
                response_schema=COVERAGE_RESPONSE_SCHEMA,
            )
            if result.model != checker:
                raise QueueError(f"coverage checker must be {checker}")
            row = {"task_id": tid, "sample_no": task["sample_no"], "skill": sid, "skill_sha256": sha,
                   "prompt_sha256": prompt_sha, "model": result.model, **parse_verdict(result.text, tid),
                   "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            append_jsonl(private, row)
            append_jsonl(log, row)
            bound[tid] = row
        # The first logged verdict binds whatever model gave it (RUBRIC.md 9b), but only a "represents" from the
        # checker 9b names (or the pre-2026-12-05 Claude/Gemini pair for prior verdicts) counts.
        return [str(t["sample_no"]) for t in family["tasks"]
                if bound[t["task_id"]]["verdict"] != "represents" or bound[t["task_id"]].get("model") not in accepted]

    def sh(self, argv: list[str], cwd: Path, stdin: str | None = None) -> str:
        full = ["git", *GIT_SAFE, *argv[1:]] if argv[0] == "git" else argv
        done = self.run(full, cwd=cwd, capture_output=True, input=stdin.encode() if stdin is not None else None,
                        env=git_env())  # no lane key reaches git or gh; gh keeps its own token or config
        if done.returncode:
            raise QueueError(f"{argv[0]} {argv[1]} failed (exit {done.returncode})")  # output may hold a token
        return done.stdout.decode("utf-8", "replace").strip()

    def pr(self, ctx: GradeContext, protocol: dict, family: dict) -> None:
        root = ctx.worktree
        branch = self.sh(["git", "rev-parse", "--abbrev-ref", "HEAD"], root)
        self.sh(["git", "push", "-q", "origin", branch], root)
        found = self.sh(["gh", "pr", "list", "--head", branch, "--base", "main", "--state", "open",
                         "--json", "url", "--jq", ".[0].url"], root)
        if found:
            LOG.info("family %s: PR already open, reused", ctx.family_id)
            return
        title, body = self.pr_text(root, ctx.family_id, protocol, family)
        self.sh(["gh", "pr", "create", "--base", "main", "--head", branch, "--title", title, "--body-file", "-"], root, body)

    def pr_text(self, root: Path, sid: str, protocol: dict, family: dict) -> tuple[str, str]:
        results = root / "results" / sid
        bare, dist = (json.loads((results / f"heldout_{m}.json").read_text(encoding="utf-8"))["summary"]
                      for m in ("bare", "distilled"))
        dev_path = root / "runs" / sid / "dev_distilled.json"
        dev = json.loads(dev_path.read_text(encoding="utf-8"))["summary"] if dev_path.is_file() else None
        ledger = self.router.ledger
        passed = lambda stage: [r["model"] for r in outcomes(ledger)  # noqa: E731
                                if r["family_id"] == ledger.redact(sid) and r["stage"] == stage and r["passed"]]
        cost: dict[str, Decimal] = {}
        for record in ledger.records():
            if record.get("family_id") == sid:
                cost[record.get("stage") or "other"] = cost.get(record.get("stage") or "other", Decimal(0)) + Decimal(str(record["cost_usd"]))
        title = (f"results: certify {sid} family ({len(family['tasks'])} tasks, blind {dist['passed']}/{dist['total']}, "
                 f"{dist['failures']} failures)")
        body = [
            f"Certifies the `{sid}` skill for one family of O*NET tasks ({family['title']}).", "", "## Tasks", "",
            *[f"- Sample {t['sample_no']}, O*NET Task {t['task_id']} ({t['onet_soc']}): {t['statement']}" for t in family["tasks"]],
            "", "## Results", "",
            f"- Dev, distilled: {dev['passed']}/{dev['total']}" if dev else "- Dev, distilled: no saved run",
            f"- Held-out, bare: {bare['passed']}/{bare['total']} ({bare['pass_rate']}%)",
            f"- Held-out, distilled: {dist['passed']}/{dist['total']} ({dist['pass_rate']}%), {dist['failures']} failures",
            "", "## Models", "",
            f"- Student: {protocol['student_model']}",
            f"- Spec author: {', '.join(sorted(set(passed('spec')))) or 'unknown'}",
            f"- Held-out writer: {', '.join(sorted(set(passed(HELDOUT_GEN)))) or 'unknown'}",
            "", "## Cost per stage (ledger, as in `p90 lanes report`)", "",
            *[f"- {stage}: ${usd:.4f}" for stage, usd in sorted(cost.items())],
            f"- total: ${sum(cost.values(), Decimal(0)):.4f}",
            "", "SCOREBOARD.md and the site are regenerated after merge, not here.",
        ]
        return title, "\n".join(body) + "\n"


def grade(ctx: GradeContext) -> None:
    """The queue's grader entry point."""
    Grader()(ctx)
