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
from p90.factory.author import HELDOUT_GEN, Author, protocol, skill_paths, student_model, student_url
from p90.factory.family import (
    MIN_CASES_PER_TASK, MIN_TRIALS, SEEDS, family_path, family_sha256, load_family, validate_family,
)
from p90.factory.generate import private_dir, write_private
from p90.factory.ledger import state_dir
from p90.factory.outcomes import outcomes
from p90.factory.queue import GIT_SAFE, GradeContext, HeldoutFailed, QueueError
from p90.factory.router import model_family
from p90.factory.sandbox import sandbox_executor
from p90.security import scan_path

LOG = logging.getLogger("p90.factory")
MAX_FAMILY_ATTEMPTS = 3
PER_TASK_TRIALS = SEEDS * MIN_CASES_PER_TASK
COVERAGE_PROMPT = Path("research/frame/COVERAGE.md")
COVERAGE_DIR = Path("research/frame/coverage")
TASK_STATEMENTS = Path("research/frame/onet/task_statements.csv")
COVERAGE_BLOCK = re.compile(r"<!-- coverage:begin -->\n(.*?)<!-- coverage:end -->", re.S)
VERDICTS = ("represents", "narrower", "different")
COVERAGE_MAX_TOKENS = 1000
# RUBRIC.md item 9b: Sonnet, unless a Claude model wrote skill text; then Gemini. (family, kind, model)
CHECKERS = (("anthropic", "coverage_sonnet", "claude-sonnet-5-5"), ("google", "coverage_gemini", "gemini-3.8-flash"))


def coverage_checker(authors: Iterable[str]) -> tuple[str, str]:
    """The first checker from no family that wrote skill text, as (kind, model)."""
    families = {model_family(model) for model in authors}
    if "unknown" in families:
        raise QueueError("unknown author family")
    for family, kind, model in CHECKERS:
        if family not in families:
            return kind, model
    raise QueueError("no coverage checker outside the skill authors' families")


def student_eval(skill_id: str, mode: str, root: Path, model: str, sandbox=None) -> dict:
    from p90.runner import evaluate_skill

    return evaluate_skill(skill_id, mode=mode, split="heldout", seeds=SEEDS, model=model, backend_name="openai",
                          base_url=student_url(), workers=1, verbose=False, root=root, executor=sandbox_executor(sandbox))


def certify_skill(skill_id: str, root: Path):
    from p90.catalog import evaluate_certification

    return evaluate_certification(skill_id, root, official=True)


def base_protocol(worktree: Path, family_id: str, model: str) -> tuple[dict, str]:
    """The protocol rebuilt from the family file on the base branch (the parent of the claim commit), and that
    file's hash. Nothing a teacher or a sandboxed script wrote on the family branch feeds into it."""
    git = lambda *args: subprocess.run(["git", *args], cwd=worktree, capture_output=True)  # noqa: E731
    found = git("log", "--format=%H", "--grep=^P90-Stage: claimed$")
    claims = found.stdout.decode().split() if found.returncode == 0 else []
    name = family_path(worktree, family_id).relative_to(worktree).as_posix()
    shown = git("show", f"{claims[-1]}^:{name}") if claims else None
    if shown is None or shown.returncode:
        raise QueueError("protocol changed")
    try:
        family = validate_family(json.loads(shown.stdout), family_id)
    except (ValueError, QueueError) as exc:
        raise QueueError("protocol changed") from exc
    sha = hashlib.sha256(shown.stdout).hexdigest()
    return protocol(family, sha, model), sha


def check_protocol(worktree: Path, family_id: str, model: str) -> dict:
    """The pre-registration must be byte for byte what the spec commit wrote, and equal to the protocol rebuilt
    from the base branch's family file for this student; the worktree's family file must be that same file."""
    name = skill_paths(family_id)["protocol"]
    git = lambda *args: subprocess.run(["git", *args], cwd=worktree, capture_output=True)  # noqa: E731
    found = git("log", "-1", "--format=%H", "--grep=^P90-Stage: spec$")
    sha = found.stdout.decode().strip()
    committed = git("show", f"{sha}:{name}") if found.returncode == 0 and sha else None
    current = worktree / name
    if committed is None or committed.returncode or not current.is_file() or current.read_bytes() != committed.stdout:
        raise QueueError("protocol changed")
    expected, family_hash = base_protocol(worktree, family_id, model)
    try:
        registered = json.loads(committed.stdout)
        same_family = family_sha256(worktree, family_id) == family_hash
    except (ValueError, OSError):
        raise QueueError("protocol changed") from None
    if registered != expected or not same_family:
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


def heldout_verdict(result: dict, family: dict, rows: list[dict]) -> str | None:
    """None on a pass, else the reason: 0 failures, at least 30 trials and 9 per task."""
    summary = result["summary"]
    if summary["failures"]:
        return f"held-out: {summary['failures']} failures of {summary['total']} trials"
    if summary["total"] < MIN_TRIALS:
        return f"held-out: {summary['total']} trials, under {MIN_TRIALS}"
    sample = {str(row["id"]): row["sample_no"] for row in rows}
    counts = Counter(sample.get(str(trial["case_id"])) for trial in result["trials"])
    short = [str(t["sample_no"]) for t in family["tasks"] if counts[t["sample_no"]] < PER_TASK_TRIALS]
    if short:
        return f"held-out: under {PER_TASK_TRIALS} trials for samples {', '.join(short)}"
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
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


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
        tried = sorted(folder.glob("attempt-*.json"))
        if len(tried) >= MAX_FAMILY_ATTEMPTS:
            raise HeldoutFailed("attempt limit")
        core = core_sha256(root / "skills" / sid)
        saved = [json.loads(path.read_text(encoding="utf-8")) for path in tried]
        if any(entry["core_sha256"] == core for entry in saved):
            raise HeldoutFailed("held-out rerun of an unchanged skill")
        logged = attempts.read_log(root)
        for record in (r for entry in saved for r in entry["records"]):  # failed attempts are never committed
            if record not in logged:
                attempts._append(root, record)
        shutil.copyfile(ctx.heldout, root / "skills" / sid / "evals" / "heldout.jsonl")
        model, before = protocol["student_model"], attempts.read_log(root)
        try:
            started = attempts.begin(root, sid, "eval", model)
        except attempts.AttemptError as error:
            raise HeldoutFailed("attempt limit" if "already has" in str(error) else "held-out rerun of an unchanged skill") from None
        results: dict[str, dict] = {}
        try:
            from p90.runner import save_result

            for mode in ("bare", "distilled"):  # the bare baseline on the same split, model and settings
                results[mode] = self.evaluate(sid, mode, root, model)
                save_result(results[mode], root)
        except BaseException as exc:
            attempts.end(root, started, {"modes": {m: r["summary"] for m, r in results.items()}, "error": type(exc).__name__})
            raise
        attempts.end(root, started, {"modes": {m: r["summary"] for m, r in results.items()}})
        reason = heldout_verdict(results["distilled"], family, read_jsonl(ctx.heldout))
        if reason:
            records = [r for r in attempts.read_log(root) if r not in before]
            write_private(folder / f"attempt-{len(tried) + 1}.json", json.dumps(
                {"reason": reason, "core_sha256": core, "records": records, "eval": results["distilled"]}, indent=2))
            (folder / "seed").unlink(missing_ok=True)  # the next attempt draws fresh cases
            raise HeldoutFailed(reason)
        LOG.info("family %s: held-out passed", sid)

    def certified(self, ctx: GradeContext, protocol: dict, family: dict) -> None:
        root, sid = ctx.worktree, ctx.family_id
        missed = self.coverage(root, sid, family)
        if missed:
            raise HeldoutFailed(f"coverage verdict: samples {', '.join(missed)} not represented")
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
            raise HeldoutFailed(f"not certified: {len(report.reasons)} reasons")
        from p90.catalog import report_to_dict

        out = root / "results" / sid / "p90-cert.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report_to_dict(report), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def coverage(self, root: Path, sid: str, family: dict) -> list[str]:
        """RUBRIC.md item 9b: one verdict per (task, skill hash, prompt); the first one binds."""
        kind, checker = coverage_checker(Author(router=self.router).skill_text_authors(sid))
        system = COVERAGE_BLOCK.search((root / COVERAGE_PROMPT).read_text(encoding="utf-8")).group(1).strip()
        prompt_sha = hashlib.sha256(system.encode()).hexdigest()
        sha = attempts.skill_sha256(root / "skills" / sid)
        log, private = root / COVERAGE_DIR / f"{sid}.jsonl", self.folder(sid) / "coverage.jsonl"
        bound: dict[str, dict] = {}
        for row in read_jsonl(private) + read_jsonl(log):  # the state copy survives a failed stage
            if (row["skill_sha256"], row["prompt_sha256"]) == (sha, prompt_sha):
                bound.setdefault(row["task_id"], row)
        lines = (root / "skills" / sid / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines()
        titles = occupations(root, {t["task_id"] for t in family["tasks"]})
        for task in family["tasks"]:
            tid = task["task_id"]
            if tid in bound:
                continue
            cases = [line for line in lines if line.strip() and json.loads(line).get("sample_no") == task["sample_no"]]
            prompt = "\n".join([
                system, "", "---", "", f"Task ID: {tid}",
                f"Occupation: {titles.get(tid, 'unknown')} (O*NET-SOC {task['onet_soc']})",
                f"Task statement: {task['statement']}", "", "Held-out cases:", *cases,
            ])
            result = self.router.route(kind, prompt, COVERAGE_MAX_TOKENS, family_id=sid, stage="coverage")
            if result.model != checker:
                raise QueueError(f"coverage checker must be {checker}")
            row = {"task_id": tid, "sample_no": task["sample_no"], "skill": sid, "skill_sha256": sha,
                   "prompt_sha256": prompt_sha, "model": result.model, **parse_verdict(result.text, tid),
                   "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            append_jsonl(private, row)
            append_jsonl(log, row)
            bound[tid] = row
        return [str(t["sample_no"]) for t in family["tasks"] if bound[t["task_id"]]["verdict"] != "represents"]

    def sh(self, argv: list[str], cwd: Path, stdin: str | None = None) -> str:
        full = ["git", *GIT_SAFE, *argv[1:]] if argv[0] == "git" else argv
        done = self.run(full, cwd=cwd, capture_output=True, input=stdin.encode() if stdin is not None else None)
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
