"""Resumable family work queue.

A row's `stage` is the last stage that finished: its commit is made and pushed before the
row moves. Whatever a stage was doing when it stopped is thrown away and redone with the
same seeds, inside a git worktree that only the queue uses.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import logging
import os
import queue as stdqueue
import re
import shutil
import sqlite3
import stat
import subprocess
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cached_property
from datetime import datetime, timedelta, timezone
from pathlib import Path

from p90.factory.lanes import GIT_SAFE, ConfigError, LaneConfig, key_free_env, load_lanes
from p90.factory.ledger import Ledger, lane_status, state_dir
from p90.factory.router import BatchPending, LaneExhausted, NoOpenLane, ReplyLost, RouteError
from p90.schema import repo_root
from p90.webhook import emit_webhook_event

LOG = logging.getLogger("p90.factory")
STAGES = ("claimed", "spec", "generator", "dev_eval", "heldout", "certified", "pr")


def _resume_order(row: Mapping) -> tuple[int, int, int, str]:
    """Prioritize furthest stage, then fewer attempts, then untouched rows before rewound/parked rows."""
    stage = str(row["stage"])
    rank = -STAGES.index(stage) if stage in STAGES else 1
    return (rank, int(row["attempts"]), 1 if row.get("parked_reason") else 0, str(row["id"]))
STATUSES = ("queued", "running", "done", "failed")
DEFAULT_SEEDS = (0, 1, 2)
MAX_ATTEMPTS = 3  # tries of one stage before the family is marked failed for a person to look at
BATCH_RECHECK_SECONDS = 600
MAX_RETRIES = 2  # hand retries of one failed family, each logged in retries.jsonl
RETRY_REASON_MAX = 200
# A lost reply may be billed: the stage's try is used up, and it is not tried again sooner than this.
REPLY_LOST_RECHECK_SECONDS = 600
GATE_SLICE_SECONDS = 30.0  # a gated sleep sees a closed gate within this long
# A closed lane is not the stage's fault, so these parks do not use up a try.
LANE_WAITS = (NoOpenLane, LaneExhausted, BatchPending)
DECISION_RECHECK_SECONDS = 300  # nor is a skill's decision server that is down: the queue asks it again this often
DECISION_WAIT = "decision server down; tries again in 5 minutes"
FAMILY_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
QUEUE_REASON_MAX = 120  # a pause reason in a board note is cut to this many characters
# The live board has its own stage names; writing the spec and the generator is authoring there.
BOARD_STAGES = {
    "claimed": "claimed", "spec": "authoring", "generator": "authoring", "dev_eval": "dev_eval",
    "heldout": "heldout_eval", "certified": "certified", "pr": "pr_open",
}
SCHEMA = """CREATE TABLE IF NOT EXISTS families (
    id TEXT PRIMARY KEY, stage TEXT NOT NULL, lane_last_used TEXT NOT NULL DEFAULT '',
    attempts INTEGER NOT NULL DEFAULT 0, parked_reason TEXT NOT NULL DEFAULT '',
    branch TEXT NOT NULL, last_commit TEXT NOT NULL, seeds TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued')"""


class QueueError(RuntimeError):
    """Fixed text only: it is stored as a parked reason."""


class LeakedCredential(QueueError):
    pass


class FamilyBusy(QueueError):
    """Another factory command is working on this family."""


class HeldoutLeak(QueueError):
    pass


def failed_before_heldout(row: Mapping) -> bool:
    """A failed row records the last stage that finished, so the stage that failed is the next one. A held-out
    failure leaves the row at dev_eval."""
    if row["status"] != "failed" or row["stage"] == STAGES[-1]:
        return False
    return STAGES[STAGES.index(row["stage"]) + 1] not in QUEUE_STAGES


class AnswerKeyFault(QueueError):
    """Rule 1: the spec's answer key failed every row of one generator reply, so the key is wrong, not the rows. The
    author charges the spec's model, not the generator's, and the queue sends the family back to `claimed`, as a
    rewind does, so the spec stage runs again (`Queue._answer_key_fault`)."""


ANSWER_KEY_CAUSE = "answer key"  # the `cause` of a rewinds.jsonl line the queue wrote for an AnswerKeyFault


class OlderSpec(QueueError):
    """A spec from an older factory is refused before any model is paid, and no outcome is recorded, since no
    model failed. The queue rewinds the family to `claimed` so spec runs again on the current factory, and
    does not spend a try (PILOT-DECISION amendment item 3).

    `counted` is False when it was raised before the try was counted (the queue's floor check), so a park after a
    failed rewind leaves the try count as it was instead of giving back a try nobody took."""

    def __init__(self, reason: str, *, counted: bool = True):
        super().__init__(reason)
        self.counted = counted


OLDER_SPEC_CAUSE = "older factory"  # the `cause` of a rewinds.jsonl line the queue wrote for an OlderSpec
COVERAGE_REBUILD_CAUSE = "coverage rebuild"  # the `cause` of the rewinds.jsonl line for a family's one coverage rebuild
COVERAGE_FAILED = "coverage verdict:"  # how a coverage failure's parked_reason starts
OLDER_SPEC_REASON = "generator refused: the spec is from an older factory; rewind the family"


def floor_rewind_reason(stage: str, floor: str) -> str:
    """Why `stage` was refused for a family whose earlier stages ran before the factory floor. Without it, a hand
    retry of such a family pays for generator and dev_eval, then waits at held-out grading for a rewind anyway."""
    return f"{stage} refused: built before factory floor {floor[:12]}; rewind"


class HeldoutFailed(QueueError):
    """The blind grading failed: terminal for this attempt, so the family fails at once with no retries."""


class DecisionServerDown(QueueError):
    """The skill's decision server did not answer, before held-out grading began or in a dev_eval decision arm: no try
    is spent, and it waits."""


class DeterministicGate(QueueError):
    """A gate that fails the same way on every try of the same files, such as dev_eval's checker audit of the check.py
    the spec wrote: the queue treats the stage's tries as used up at once."""


# Rule 3 of the self-correction spec: what the queue does by itself when a family's tries are used up, counted from
# rewinds.jsonl and retries.jsonl (cause AUTO_CAUSE), so a restart keeps them and a hand rewind resets none.
AUTO_CAUSE = "auto"
AUTO_REWINDS = 2  # writer failures before held-out grading
AUTO_DEV_REWINDS = 1  # dev fix-loop misses, counted apart
AUTO_INFRA_RETRIES = 1  # held-out failures before any eval attempt began; not counted against MAX_RETRIES
INFRA_REASONS = ("protocol changed",)
WRITER_STAGES = ("claimed", "spec", "generator", "dev_eval")
DEV_COVERAGE = re.compile(r"dev coverage: (narrower|different): ")  # Author.dev_coverage's DeterministicGate
DEV_MISS = re.compile(r"dev (\d+) failures \((\d+) dev, (\d+) validation\) after (\d+) fix rounds")
# What the queue adds to a failed row's parked_reason after its budget; failure_class reads the reason without it.
AUTO_PARK_NOTE = re.compile(r"; (?:parked after \d+ automatic (?:rewinds|retries) until a person acts|needs a family file)$")


def failure_class(stage: str, reason: str, *, eval_begun: bool = True) -> str:
    """One of verdict, preheldout_infra, missing_family, writer, dev_miss or other, for a failure at `stage` (the stage
    that was trying). `eval_begun`: a held-out eval attempt was begun for the family; unknown counts as begun."""
    from p90.factory.grade import HELDOUT_FAILED_REASONS  # grade imports this module

    reason = AUTO_PARK_NOTE.sub("", reason)
    if reason.startswith(HELDOUT_FAILED_REASONS):
        return "verdict"
    if stage in QUEUE_STAGES:
        if eval_begun:
            return "verdict"
        return "preheldout_infra" if stage == HELDOUT_STAGE and reason in INFRA_REASONS else "other"
    if reason.startswith("family file ") and reason.endswith(" is missing"):
        return "missing_family"
    if DEV_MISS.fullmatch(reason):
        return "dev_miss"
    return "writer" if stage in WRITER_STAGES else "other"


def feedback_block(reason: str) -> str:
    """The block an author prompt gets after an automatic rewind: the factory-written reason and a hint for it."""
    from p90.honesty import FIXES

    miss, coverage = DEV_MISS.fullmatch(reason), DEV_COVERAGE.match(reason)
    if miss:
        hint = (f"The last skill still failed {miss[2]} dev and {miss[3]} validation rows after {miss[4]} fix rounds; "
                "make the rules in SKILL.md cover the row layouts and edge cases the dev rows show.")
    elif coverage:
        hint = ("A coverage checker from another model family read each task statement with the dev and validation "
                f"cases and judged them {coverage[1]}. Write the facts schema, the facts examples and the generators "
                "so the cases do every action the statement names, on realistic and varied work documents a worker "
                "in that occupation gets, not a narrower or easier part of it.")
    else:
        hint = " ".join(dict.fromkeys(FIXES[code] for code in re.findall(r"HONESTY_[A-Z_]+", reason) if code in FIXES))
    lines = (f"An earlier build of this family failed: {reason}.", hint, "Write this build so that does not happen again.")
    return "\n".join(line for line in lines if line)


class Stopping(BaseException):
    """Raised on SIGTERM or SIGINT mid-pass; a BaseException so no `except Exception` parks a family for it.

    The abandoned stage runs again on the next pass, and the row goes back to queued with STOPPED_REASON.
    An author stage (spec, generator, dev_eval) always gives its try back on a stop, so operator restarts
    never spend the 3-try cap or fail a family. A held-out stage (heldout, certified, pr) always keeps its
    try. At heldout the grader logs the blind attempt before the student sees a case, so a rerun of an
    unchanged skill fails the family unless the grader had already saved a pass. So the daemon never raises
    this while a held-out stage runs (`Queue.protected`): a stop waits for that stage to finish, then the
    closed gate ends the pass. A stop after the stage committed only leaves its push, and the next pass pushes
    it whatever the try count. A kill runs no handler, so a killed stage keeps its try unless it had committed."""


STOPPED_REASON = "stopped mid-stage; it runs again"


class HeldoutHold(QueueError):
    """The held-out stage is held for this family: no try is spent, and only a person lifts the hold.

    `counted` is True when the hold was seen only under the grading lock, after the try was counted, so the
    park gives that try back."""

    def __init__(self, reason: str, *, counted: bool = False):
        super().__init__(reason)
        self.counted = counted


@dataclass(frozen=True)
class StageContext:
    """What an author stage gets. It never names where the held-out cases are."""
    family_id: str
    stage: str
    seeds: tuple[int, ...]
    worktree: Path
    lane_last_used: str
    # The generator stage only: stores the blind cases outside the worktree and every commit.
    write_heldout: Callable[[Iterable[Mapping]], int] | None = None
    # After an automatic rewind: feedback_block of its reason, for the spec and generator prompts; else "".
    feedback: str = ""


@dataclass(frozen=True)
class GradeContext:
    """What the grader gets for the held-out stage and every stage after it (`stage`).

    The queue runs it; the author runner never runs once the cases are graded.
    """
    family_id: str
    seeds: tuple[int, ...]
    worktree: Path
    heldout: Path
    stage: str = "heldout"


HELDOUT_STAGE = "heldout"
# One family id per line, in the state directory beside PAUSED. When the file is there, only the families it
# lists may start the held-out stage; the rest wait at dev_eval without spending a blind attempt.
HELDOUT_ONLY_FILE = "heldout-only.txt"
HELDOUT_HOLD_REASON = f"heldout hold: {HELDOUT_ONLY_FILE}"
# The held-out floor: the merge of the stage stamp (#156), the first commit that stamps stages, which also holds all six
# pilot rules and the rule 3 date fix (#152). A family
# starts held-out grading only when every stage commit since its latest claim carries a P90-Factory commit that is
# this one or a descendant of it (PILOT-DECISION amendment rule 3); any other waits at dev_eval for a rewind, listed
# in heldout-only.txt or not. Raising the floor holds families already built, so it is a reviewed change.
# Raised 2026-12-02 to the commit that put the coverage check's rules in the author prompts (PILOT-DECISION
# amendment of that date): every family built before it had failed coverage, 7 of 7.
HELDOUT_FLOOR = "ad0578b2baa8d25740e93ca04c736ea12781315d"


def floor_reason(floor: str) -> str:
    """The parked reason of a family built before the factory floor: fixed text for each floor."""
    return f"heldout hold: built before factory floor {floor[:12]}; rewind"

# Owned by the queue: graded, certified and opened as a PR by trusted code, never an author model.
QUEUE_STAGES = STAGES[STAGES.index(HELDOUT_STAGE):]
# The stages after spec that run models before held-out grading: a family built before the floor is rewound
# before either is paid, instead of paying for both and then waiting at held-out grading.
FLOOR_REWIND_STAGES = ("generator", "dev_eval")
FLOOR_REWIND_MARK = "built before factory floor"  # in every floor rewind's logged reason
# Under <state dir>/factory/: a pruned family's gitignored runs/<family>/ files, copied back when its worktree returns.
KEPT_RUNS_DIR = "kept-runs"
HELDOUT_FILE = "heldout.jsonl"
HELDOUT_LINE_MIN = 16  # shorter lines, such as "{}", are too common to call a copied case


FACTORY_TRAILER = "P90-Factory"
UNKNOWN_FACTORY = "unknown"
COMMIT_SHA = re.compile(r"[0-9a-f]{40}")


def code_commit(folder: Path) -> str:
    """The commit of the git checkout holding `folder`, or "unknown" when it is not in one or has uncommitted changes
    to tracked files under src/. Run with git's own redirecting variables cleared, so a hook's GIT_DIR never answers."""
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}

    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *GIT_SAFE, *args], cwd=folder, capture_output=True, env=env)

    try:
        top, head = git("rev-parse", "--show-toplevel"), git("rev-parse", "--verify", "-q", "HEAD")
        if top.returncode or head.returncode:
            return UNKNOWN_FACTORY
        dirty = git("-C", top.stdout.decode().strip(), "diff", "--quiet", "HEAD", "--", "src")
    except OSError:  # no git at all
        return UNKNOWN_FACTORY
    sha = head.stdout.decode().strip()
    return sha if dirty.returncode == 0 and COMMIT_SHA.fullmatch(sha) else UNKNOWN_FACTORY


# Read once, when the queue module is loaded: the factory code this process runs, whatever the checkout moves to later.
FACTORY_COMMIT = code_commit(Path(__file__).resolve().parent)


def stage_message(family_id: str, subject: str, stage: str, factory: str) -> str:
    """A stage commit's message: its subject, then the stage and the factory commit it ran on as trailers."""
    return f"factory({family_id}): {subject}\n\nP90-Stage: {stage}\n{FACTORY_TRAILER}: {factory}"


def short_factory(value: str) -> str:
    """A `P90-Factory` trailer value as `p90 factory status` shows it: 12 hex digits, "unknown" as is, "-" for none."""
    return value[:12] if value else "-"


# Git's own files a stage must leave alone, inside the common git dir and the worktree's private one.
GIT_PINNED = ("config", "config.worktree", "info/attributes", "info/exclude")
SAFE_PATH = re.compile(r"[^A-Za-z0-9._/-]")


def heldout_only_path(directory: Path) -> Path:
    return Path(directory) / "factory" / HELDOUT_ONLY_FILE


def read_heldout_only(directory: Path) -> frozenset[str] | None:
    """The family ids that may start the held-out stage, or None when the file is missing (then only the factory
    floor holds a family).

    Blank lines and anything after a `#` are ignored. An empty or unreadable file holds every family.
    """
    try:
        text = heldout_only_path(directory).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, ValueError):  # torn, unreadable or not UTF-8: hold, as an unreadable PAUSED still pauses
        return frozenset()
    return frozenset(item for item in (line.split("#", 1)[0].strip() for line in text.splitlines()) if item)


def write_heldout_only(directory: Path, ids: Iterable[str]) -> list[str]:
    """Replace the list atomically with these ids (blank items dropped); returns what was written."""
    kept = list(dict.fromkeys(item.strip() for item in ids if item.strip()))
    bad = [item for item in kept if not FAMILY_ID.fullmatch(item)]
    if bad:
        raise QueueError("family id must be lowercase letters, digits and hyphens")
    path = heldout_only_path(directory)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    partial = path.with_name(f".{path.name}.{os.getpid()}")
    with os.fdopen(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as handle:
        handle.write("".join(f"{item}\n" for item in kept))
    os.replace(partial, path)
    return kept


def clear_heldout_only(directory: Path) -> bool:
    """Remove the list, so only the factory floor holds a family; False when there was none."""
    try:
        heldout_only_path(directory).unlink()
    except FileNotFoundError:
        return False
    return True


def heldout_only_line(directory: Path) -> str:
    """`held-out only: a, b` while the list exists; with no list, every family built on the factory floor."""
    ids = read_heldout_only(directory)
    if ids is None:
        return f"held-out only: every family built on factory floor {HELDOUT_FLOOR[:12]} or later"
    return "held-out only: " + (", ".join(sorted(ids)) or "none (every family is held)")


def stage_paths(family_id: str, stage: str) -> tuple[str, ...]:
    """The paths a stage may change; one ending in "/" covers everything under it."""
    skill, attempts = f"skills/{family_id}", ("research/frame/attempts.jsonl", f"research/frame/attempts/{family_id}.jsonl")
    return {
        "spec": (f"{skill}/manifest.json", f"{skill}/SKILL.md", f"{skill}/scripts/check.py",
                 f"{skill}/scripts/answer.py", f"{skill}/protocol.json",
                 f"tests/skills/test_{family_id.replace('-', '_')}_check.py",
                 f"registry/domains/factory-{family_id}.json"),
        "generator": (f"{skill}/gen/gen_dev.py", f"{skill}/evals/dev.jsonl", f"{skill}/gen/gen_validation.py",
                      f"{skill}/evals/validation.jsonl"),
        # A dev fix may wire render.py in the manifest; the author's gate and _refuse_manifest_keys hold it to FIX_KEYS.
        "dev_eval": (f"{skill}/SKILL.md", f"{skill}/scripts/render.py", f"{skill}/manifest.json", f"runs/{family_id}/"),
        "heldout": (f"{skill}/evals/heldout.jsonl", f"results/{family_id}/", f"runs/{family_id}/", *attempts),
        "certified": (f"research/frame/coverage/{family_id}.jsonl", f"results/{family_id}/", f"runs/{family_id}/", *attempts),
    }.get(stage, ())


def allowed(path: str, paths: Iterable[str]) -> bool:
    return any(path == p or (p.endswith("/") and path.startswith(p)) or p.startswith(path + "/") for p in paths)


def safe_path(path: str) -> str:
    """A path as a parked reason may show it: short, and plain characters only."""
    return SAFE_PATH.sub("?", path)[:120]


def path_hash(path: Path) -> str | None:
    """A symlink by its target, a file by its bytes, None for nothing there."""
    if path.is_symlink():
        return "link:" + os.readlink(path)
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    return "dir" if path.is_dir() else "other" if os.path.lexists(path) else None


# The manifest keys a dev fix may change: they shape what the student writes and how render.py is audited, not
# how the skill is graded. Every other key grades the skill, and no stage after spec may change it.
FIX_KEYS = ("renderer", "output_schema", "honesty_probe_inputs")
# Manifest keys only dev_eval's own code writes (no fixer may): whether the skill ships with its decision model.
FACTORY_KEYS = ("decision_model",)


def manifest_core(manifest: dict) -> str:
    """A manifest object as canonical JSON, without FIX_KEYS and FACTORY_KEYS: equal exactly when every grading key
    is equal."""
    kept = {k: v for k, v in manifest.items() if k not in FIX_KEYS and k not in FACTORY_KEYS}
    return json.dumps(kept, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def manifest_digest(data: bytes | None) -> str | None:
    """The hash of a manifest's grading keys (see manifest_core); bytes that are not one JSON object hash whole."""
    if data is None:
        return None
    try:
        manifest = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        manifest = None
    if not isinstance(manifest, dict):
        return hashlib.sha256(data).hexdigest()
    return hashlib.sha256(manifest_core(manifest).encode("utf-8")).hexdigest()


def runtime_input_turned_on(before: bytes | None, path: Path) -> bool:
    """Whether the manifest at `path` differs from the `before` bytes in grading keys only by runtime_reads_input
    going from missing or false to true."""
    if before is None or path.is_symlink() or not path.is_file():
        return False
    try:
        old, new = json.loads(before.decode("utf-8")), json.loads(path.read_bytes().decode("utf-8"))
    except (ValueError, RecursionError):
        return False
    if not isinstance(old, dict) or not isinstance(new, dict) or old.get("runtime_reads_input", False) is not False:
        return False
    return manifest_core(new) == manifest_core({**old, "runtime_reads_input": True})


def manifest_hash(path: Path) -> str | None:
    """manifest_digest of a manifest file; a symlink or anything not a regular file hashes as path_hash does."""
    if path.is_symlink() or not path.is_file():
        return path_hash(path)
    return manifest_digest(path.read_bytes())


def snapshot(root: Path) -> dict[str, str]:
    """A hash of every path in the worktree but git's own, ignored files included."""
    seen = {}
    for folder, dirs, names in os.walk(root):
        here = Path(folder)
        if here == root:
            dirs[:] = [d for d in dirs if d != ".git"]
            names = [n for n in names if n != ".git"]
        for name in [*dirs, *names]:
            seen[(here / name).relative_to(root).as_posix()] = path_hash(here / name)
    return seen


def pinned_bytes(paths: Iterable[Path]) -> dict[Path, bytes | None]:
    """Each file's bytes, or for a hooks folder the names in it; None for nothing there."""
    found = {}
    for path in paths:
        if path.name == "hooks":
            found[path] = b"\0".join(sorted(p.name.encode() for p in path.iterdir())) if path.is_dir() else None
        else:
            found[path] = path.read_bytes() if path.is_file() and not path.is_symlink() else None
    return found


WEBHOOK_DEADLINE_SECONDS = 15.0
WEBHOOK_BACKLOG = 100


def _canon(value) -> str:
    """One spelling per value: whitespace runs folded in text, sorted keys in containers."""
    if isinstance(value, str):
        return " ".join(value.split())
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _nodes(value):
    """Every string, list and object inside a parsed JSON value, itself included."""
    if isinstance(value, (str, list, dict)):
        yield value
    children = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
    for child in children:
        yield from _nodes(child)


def _documents(text: str) -> list:
    """The file parsed as one JSON value, else each line that parses on its own."""
    try:
        return [json.loads(text)]
    except ValueError:
        pass
    docs = []
    for line in text.splitlines():
        try:
            docs.append(json.loads(line))
        except ValueError:
            continue
    return docs


def _text_forms(value: str) -> tuple[str, ...]:
    """How a held-out text can look inside another file: plain, or escaped as a JSON string."""
    escaped = json.dumps(value)[1:-1]
    return tuple({" ".join(form.split()) for form in (value, escaped, json.dumps(value, ensure_ascii=False)[1:-1])})


def heldout_values(lines: Iterable[str]) -> tuple[set[str], set[str]]:
    """(every whole input and expected value, how each can appear in plain text), long ones only.

    Whole values, not the texts inside them: a skill may list a label its cases also expect.
    """
    values, texts = set(), set()
    for line in lines:
        try:
            case = json.loads(line)
        except ValueError:
            continue
        for field in ("input", "expected") if isinstance(case, dict) else ():
            value = case.get(field)
            canon = _canon(value)
            if field not in case or len(canon) < HELDOUT_LINE_MIN:
                continue
            values.add(canon)
            if isinstance(value, str):
                texts |= set(_text_forms(value))
            else:  # an object or list pasted as JSON text
                texts |= {canon, " ".join(json.dumps(value).split()), " ".join(json.dumps(value, ensure_ascii=False).split())}
    return values, texts


# A lane wait's public words: what the step is for, by route kind. A kind not listed reads "do this step".
STEP_WORDS = {
    "draft": "do this step", "bulk_label": "label its cases", "validation_gen": "write its validation cases",
    "heldout_gen_not_anthropic": "write its blind test cases", "heldout_gen_not_google": "write its blind test cases",
    "coverage_sonnet": "check its coverage", "coverage_gemini": "check its coverage",
}
# Refusals that never clear by themselves: a person has to add a key, open or fund a lane, or change its models.
PERSON_CODES = frozenset({"disabled", "expired", "model", "budget", "no_key", "not_free", "exhausted"})


def wait_note(error: RouteError) -> str:
    """The live feed's plain words for a lane wait: the step and when the queue tries again. Built only from the
    route kind, lane ids, refusal codes and the reset time, so no key name, error body or case text reaches it."""
    if isinstance(error, NoOpenLane):
        step = STEP_WORDS.get(getattr(error, "task_kind", ""), "do this step")
        if error.earliest_reset is not None:
            at = error.earliest_reset.astimezone(timezone.utc)
            return f"no free model is open to {step}; tries again at {at:%Y-%m-%d %H:%M} UTC"
        if all(code in PERSON_CODES for _lane, _model, code, _why in error.refused):
            return f"no allowed model can {step}; a person needs to open a lane"
        return f"no model is open to {step} right now; tries again soon"
    if isinstance(error, LaneExhausted):
        return f"lane {error.lane} ran out; tries again on another lane"
    if isinstance(error, BatchPending):
        if error.batch_id:
            return f"a batch on lane {error.lane} is still running; tries again when it finishes"
        return f"a batch on lane {error.lane} needs a person to check it"
    return "waiting for a model lane"


def board_event(event: dict) -> dict:
    """The live board's payload for one queue event."""
    lanes = "; ".join(
        f"{lane['lane']} spent {lane['spent']} left {lane['remaining'] or 'no cap'}" for lane in event["lanes"]
    )
    if event["event"] == "factory.queue":
        counts = ", ".join(f"{count} {status}" for status, count in event["counts"].items())
        until = f"until {event['until']}" if event["until"] else "until a person acts"
        why = f" ({event['reason'][:QUEUE_REASON_MAX]})" if event.get("reason") else ""
        note = f"queue {event['status']} {until}{why}; {counts}. {lanes}"
        return {"stage": "blocked", "status": event["status"], "group_id": "factory", "note": note}
    stage = {"parked": "blocked", "failed": "failed"}.get(event["status"], BOARD_STAGES[event["stage"]])
    return {
        "stage": stage, "status": event["status"], "group_id": event["family_id"],
        "note": f"{event['family_id']} {_family_note(event)}. {lanes}",
    }


def _family_note(event: dict) -> str:
    """One family's event after its id. A park says whether the queue tries again by itself or waits for a person."""
    stage, status, reason = event["stage"], event["status"], event["reason"]
    if event.get("note"):  # the queue's own words for a self-correction, or a park after one
        return event["note"]
    if status == "parked":
        tries = event.get("attempts", 0)
        if event.get("hold"):
            return f"{stage} parked until a person acts ({reason})"
        if tries >= MAX_ATTEMPTS:
            return f"{stage} refused: {reason}; parked until a person acts ({tries} of {MAX_ATTEMPTS} tries used)"
        if not event.get("counted", True) and event.get("wait"):
            return f"{stage} waiting: {event['wait']}; no try spent ({tries} of {MAX_ATTEMPTS} used)"
        if not event.get("counted", True):
            return f"{stage} waiting: {reason}; trying again, no try spent ({tries} of {MAX_ATTEMPTS} used)"
        if tries == 0:  # refused before the try was counted, such as a worktree that would not open
            return f"{stage} refused before a try began: {reason}; no try spent (0 of {MAX_ATTEMPTS} used)"
        return f"{stage} refused: {reason}; trying again (try {tries} of {MAX_ATTEMPTS})"
    if status == "failed":
        return f"{stage} failed ({reason}); parked until a person acts"
    return f"{stage} {status}" + (f" ({reason})" if reason else "")


class WebhookProgress:
    """Posts queue events from a daemon thread, so a slow or silent hub never holds up a stage.

    The backlog is bounded: when the hub falls behind, new events are dropped and logged.
    Each post has a total deadline. Nothing is sent until a webhook is configured.
    """

    def __init__(
        self, send: Callable[..., dict] = emit_webhook_event, *, backlog: int = WEBHOOK_BACKLOG,
        deadline: float = WEBHOOK_DEADLINE_SECONDS,
    ):
        self.send, self.deadline = send, deadline
        self.events: stdqueue.Queue = stdqueue.Queue(backlog)
        self._thread: threading.Thread | None = None
        self._start = threading.Lock()

    def __call__(self, event: dict) -> None:
        try:
            self.events.put_nowait(board_event(event))
        except stdqueue.Full:
            LOG.warning("progress event dropped: the webhook is behind")
            return
        with self._start:
            if self._thread is None:
                self._thread = threading.Thread(target=self._work, name="p90-webhook", daemon=True)
                self._thread.start()

    def _work(self) -> None:
        while True:
            payload = self.events.get()
            try:
                result = self.send(payload, deadline=self.deadline)
                if not result["sent"] and result["reason"] != "unconfigured":
                    LOG.warning("progress event not sent: %s", result["reason"])
            except Exception as exc:  # the sender thread never dies
                LOG.warning("progress event not sent: %s", type(exc).__name__)
            finally:
                self.events.task_done()

    def flush(self, timeout: float) -> bool:
        """Wait up to `timeout` seconds for the backlog to go out; True when it is empty."""
        with self.events.all_tasks_done:
            return self.events.all_tasks_done.wait_for(lambda: not self.events.unfinished_tasks, timeout)


def copy_regular_files(source: Path, target: Path) -> list[str]:
    """Copy every regular file under `source` into a new `target` folder, at the same relative paths.

    Symlinks, and anything else that is not a regular file or a real folder, are never followed or copied; their
    relative paths are returned. Folders are made 0700 and files 0600, each file written whole and then renamed.
    `target` must not exist yet.
    """
    skipped = []
    target.mkdir(mode=0o700)
    for folder, dirs, names in os.walk(source):  # never follows a symlinked folder
        here = Path(folder)
        rel = here.relative_to(source)
        if rel != Path("."):
            (target / rel).mkdir(mode=0o700)
        for name in [d for d in dirs if (here / d).is_symlink()]:
            skipped.append((rel / name).as_posix())
        dirs[:] = sorted(d for d in dirs if not (here / d).is_symlink())
        for name in sorted(names):
            if not stat.S_ISREG(os.lstat(here / name).st_mode):
                skipped.append((rel / name).as_posix())
                continue
            dest = target / rel / name
            partial = dest.with_name(f".{name}.{os.getpid()}.partial")
            reader = os.open(here / name, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(reader, "rb") as src, \
                    os.fdopen(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
                shutil.copyfileobj(src, out)
            os.replace(partial, dest)
    return skipped


class Queue:
    def __init__(
        self,
        repo: Path | None = None,
        directory: Path | None = None,
        *,
        cfg: LaneConfig | None = None,
        env: Mapping[str, str] | None = None,
        progress: Callable[[dict], None] | None = None,
        grader: Callable[[GradeContext], None] | None = None,
    ):
        self.repo = Path(repo or repo_root())
        self.directory = Path(directory) if directory else state_dir()
        self._cfg, self._env = cfg, env
        self.progress = progress or WebhookProgress()
        self.grader = grader
        self.factory_commit = FACTORY_COMMIT  # stamped on every stage commit as P90-Factory
        self.heldout_floor = HELDOUT_FLOOR
        self._on_floor: set[tuple[str, str]] = set()  # (stage commit, floor) pairs that passed; ancestry never changes
        self.now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)
        self.wakes: list[datetime | None] = []
        self.not_before: dict[str, datetime] = {}  # families resting after a lost reply or a decision server outage
        self._parked_posted: tuple | None = None  # the queue state of the last queue-level parked event
        # (stage, family id) from the held-out lock until a held-out stage (QUEUE_STAGES) commits, else None: a stop
        # waits for it (Stopping)
        self.protected: tuple[str, str] | None = None

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = self.directory / "queue.db"
        os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
        db = sqlite3.connect(path, timeout=30)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(SCHEMA)
            if "status" not in {column[1] for column in db.execute("PRAGMA table_info(families)")}:
                with db:  # a queue made before families had a status
                    db.execute("ALTER TABLE families ADD COLUMN status TEXT NOT NULL DEFAULT 'queued'")
                    db.execute("UPDATE families SET status = 'done' WHERE stage = ?", (STAGES[-1],))
            with db:
                yield db
        finally:
            db.close()

    # Loaded on first use, so reading the queue never needs a valid lanes config.
    @cached_property
    def cfg(self) -> LaneConfig:
        return self._cfg or load_lanes()

    @cached_property
    def key_values(self) -> tuple[str, ...]:
        return self.cfg.secrets(os.environ if self._env is None else self._env)

    @cached_property
    def ledger(self) -> Ledger:
        return Ledger(self.directory, secrets=self.key_values)

    def rows(self) -> list[dict]:
        with self._db() as db:
            return [dict(row) for row in db.execute("SELECT * FROM families ORDER BY id")]

    def row(self, family_id: str) -> dict | None:
        return next((row for row in self.rows() if row["id"] == family_id), None)

    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(STATUSES, 0)
        for row in self.rows():
            counts[row["status"]] += 1
        return counts

    def _update(self, family_id: str, **fields) -> None:
        values = [self.ledger.redact(v) if isinstance(v, str) else v for v in fields.values()]
        with self._db() as db:
            columns = ", ".join(f"{name} = ?" for name in fields)
            db.execute(f"UPDATE families SET {columns} WHERE id = ?", (*values, family_id))

    @contextmanager
    def _lock(self, name: str, *, wait: bool) -> Iterator[None]:
        folder = self.directory / "locks"
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(folder / f"{name}.lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            except BlockingIOError:
                raise FamilyBusy(f"{name} is being worked on by another factory command") from None
            yield
        finally:
            os.close(fd)

    def _family(self, family_id: str):
        """One command per family at a time; other families and `add` are never blocked."""
        return self._lock(f"family-{family_id}", wait=False)

    def _repo_lock(self):
        """Held briefly around fetch and worktree changes, which share the main repository."""
        return self._lock("repo", wait=True)

    @cached_property
    def _git_env(self) -> dict[str, str]:
        """The process env minus every lane key, account and hub token, read literally by pathspecs."""
        return key_free_env(self.key_values)

    def _run_git(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *GIT_SAFE, *args], cwd=cwd or self.repo, capture_output=True, env=self._git_env)

    def _git(self, *args: str, cwd: Path | None = None) -> str:
        done = self._run_git(*args, cwd=cwd)
        if done.returncode:
            # git's own message can carry a remote URL with a token, so it is not repeated.
            raise QueueError(f"git {args[0]} failed (exit {done.returncode})")
        return done.stdout.decode("utf-8", "replace").strip()

    def _git_files(self, worktree: Path) -> dict[Path, bytes | None]:
        """Git's own config, attribute and hook files for this worktree, as a stage found them."""
        common, private = (Path(self._git("rev-parse", "--path-format=absolute", flag, cwd=worktree))
                           for flag in ("--git-common-dir", "--git-dir"))
        return pinned_bytes([*(folder / name for folder in (common, private) for name in GIT_PINNED),
                             common / "hooks", private / "hooks"])

    def _worktree_path(self, family_id: str) -> Path:
        return (self.directory / "worktrees" / family_id).resolve()

    def _kept_runs_path(self, family_id: str) -> Path:
        return self.directory / "factory" / KEPT_RUNS_DIR / family_id

    def _worktree(self, family_id: str, branch: str, start: str) -> Path:
        path = self._worktree_path(family_id)
        if (path / ".git").exists():
            try:
                if (self._git("rev-parse", "--show-toplevel", cwd=path) == str(path)
                        and self._git("rev-parse", "--abbrev-ref", "HEAD", cwd=path) == branch):
                    # Left by a killed git. Nothing else uses this tree while we hold the lock.
                    (path / self._git("rev-parse", "--git-path", "index.lock", cwd=path)).unlink(missing_ok=True)
                    return path
            except QueueError:
                pass
        if path.exists():
            path.rename(path.with_name(f"{family_id}.broken-{time.time_ns()}"))
        with self._repo_lock():
            # A kill during `worktree add` leaves the entry locked, which prune would skip.
            self._run_git("worktree", "unlock", str(path))
            self._git("worktree", "prune")
            if self._git("branch", "--list", branch):
                self._git("worktree", "add", "-q", str(path), branch)
            else:
                # --no-track: tracking writes the shared git config, which another family's stage pin refuses.
                self._git("worktree", "add", "-q", "--no-track", "-b", branch, str(path), start)
        self._restore_runs(family_id, path)
        return path

    def _restore_runs(self, family_id: str, worktree: Path) -> None:
        """Copy a pruned family's kept runs/<family>/ files into its new worktree. A failure is logged, not raised:
        those files are reports a later stage may show, never what grades the skill."""
        kept = self._kept_runs_path(family_id)
        if kept.is_symlink() or not kept.is_dir():
            return
        runs, dest = worktree / "runs", worktree / "runs" / family_id
        partial = runs / f".{family_id}.{os.getpid()}.partial"
        try:
            if runs.is_symlink() or os.path.lexists(dest):
                raise QueueError("runs folder already there")
            runs.mkdir(exist_ok=True)
            shutil.rmtree(partial, ignore_errors=True)
            skipped = copy_regular_files(kept, partial)
            os.replace(partial, dest)
        except Exception as error:
            if not runs.is_symlink():
                shutil.rmtree(partial, ignore_errors=True)  # a leftover would keep the worktree from every prune
            LOG.warning("family %s: kept runs not restored: %s", family_id, type(error).__name__)
            return
        if skipped:
            LOG.warning("family %s: kept runs restored without %d non-regular paths", family_id, len(skipped))

    def _keep_runs(self, family_id: str, worktree: Path) -> None:
        """Copy the worktree's runs/<family>/ regular files to the state directory, replacing an older copy whole.
        Raises on a failed copy, so the caller keeps the worktree."""
        source = worktree / "runs" / family_id
        if (worktree / "runs").is_symlink() or source.is_symlink():
            LOG.warning("family %s: runs folder is a symlink; nothing under it is kept", family_id)
            return
        if not source.is_dir():
            return
        target = self._kept_runs_path(family_id)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        partial = target.with_name(f".{family_id}.{os.getpid()}.partial")
        shutil.rmtree(partial, ignore_errors=True)
        try:
            skipped = copy_regular_files(source, partial)
        except BaseException:
            shutil.rmtree(partial, ignore_errors=True)
            raise
        if skipped:
            LOG.warning("family %s: %d symlinks or special files under runs/ were not kept", family_id, len(skipped))
        old = target.with_name(f".{family_id}.{os.getpid()}.old")
        self._remove_paths([old] if os.path.lexists(old) else [])
        if os.path.lexists(target):
            os.replace(target, old)
        os.replace(partial, target)
        self._remove_paths([old] if os.path.lexists(old) else [])

    def _prune_eligible(self, row: dict) -> str | None:
        """None when the row lets its worktree go, else the check that keeps it."""
        if row["status"] in ("done", "failed"):
            return None
        holds = (HELDOUT_HOLD_REASON, floor_reason(self.heldout_floor))
        if row["status"] == "queued" and row["parked_reason"] in holds and self._heldout_hold(row["id"], row["last_commit"]):
            return None
        return f"status {row['status']}" + (f", parked: {row['parked_reason'][:60]}" if row["parked_reason"] else "")

    def _broken_folders(self, family_id: str) -> list[Path]:
        folder = self.directory / "worktrees"
        name = re.compile(re.escape(family_id) + r"\.broken-\d+")
        return sorted(p for p in folder.iterdir() if name.fullmatch(p.name)) if folder.is_dir() else []

    def _prune(self, family_id: str, *, dry_run: bool = False) -> str:
        """Remove a family's worktree once nothing in it is needed: "pruned", "would prune", "absent" or
        "kept (<check>)". The branch is never deleted, and `_worktree` rebuilds the worktree from it. Never raises
        and never changes the family's row; a check that fails is logged and keeps the worktree."""
        try:
            return self._prune_family(family_id, dry_run)
        except Exception as error:
            LOG.warning("family %s: worktree kept: prune failed (%s)", family_id, type(error).__name__)
            return f"kept (prune failed: {type(error).__name__})"

    def _prune_family(self, family_id: str, dry_run: bool) -> str:
        row = self.row(family_id)
        if row is None:
            return "absent"
        path = self._worktree_path(family_id)
        reason = self._prune_eligible(row)
        if reason is None and os.path.lexists(path):
            if self._git("rev-parse", "HEAD", cwd=path) != row["last_commit"]:
                reason = "worktree HEAD is not last_commit"
            elif self._run_git("rev-parse", "--verify", "-q", f"origin/{row['branch']}").stdout.decode().strip() \
                    != row["last_commit"]:
                reason = f"origin/{row['branch']} is not last_commit"
            # A stage that failed before held-out leaves dead partial output, which a retry would reset anyway; only
            # its ignored files would outlive that reset, so only they keep the worktree.
            elif (stray := self._stray_file(family_id, path, ignored_only=failed_before_heldout(row))) is not None:
                reason = f"not on the branch: {stray[:80]}"
        if reason is not None:
            LOG.warning("family %s: worktree kept: %s", family_id, reason)
            return f"kept ({reason})"
        brokens = self._broken_folders(family_id) if row["status"] in ("done", "failed") else []
        if not os.path.lexists(path):
            if brokens and not dry_run:
                self._remove_paths(brokens)
            return "absent"
        if dry_run:
            return "would prune"
        try:
            self._keep_runs(family_id, path)
        except Exception as error:
            LOG.warning("family %s: worktree kept: runs/ copy failed (%s)", family_id, type(error).__name__)
            return "kept (runs/ copy failed)"
        with self._repo_lock():
            self._git("worktree", "remove", "--force", str(path))
            self._git("worktree", "prune")
        try:
            self._remove_paths(brokens)
        except Exception as error:  # the worktree is already gone; say so, and leave the rest for a later pass
            LOG.warning("family %s: broken folders not removed (%s)", family_id, type(error).__name__)
        return "pruned"

    def _stray_file(self, family_id: str, worktree: Path, *, ignored_only: bool = False) -> str | None:
        """The first file in the worktree that is not on the branch and would be lost, or None. Only the family's
        runs/ files (kept aside before the prune) and __pycache__ folders may go. A failed held-out grading leaves
        its results and attempt log here uncommitted, so such a worktree stays."""
        done = self._run_git("status", "--porcelain", "-z", "--ignored=traditional", "--untracked-files=all",
                             cwd=worktree)
        if done.returncode:
            raise QueueError(f"git status failed (exit {done.returncode})")
        entries = iter(done.stdout.decode("utf-8", "replace").split("\0"))
        for entry in entries:
            if not entry:
                continue
            code, name = entry[:2], entry[3:]
            if code[0] in "RC":
                next(entries, None)  # the source path of a rename or copy
            if name.startswith(f"runs/{family_id}/") or "__pycache__" in name.split("/"):
                continue
            if ignored_only and code != "!!":
                continue
            return name
        return None

    @staticmethod
    def _remove_paths(brokens: Iterable[Path]) -> None:
        for broken in brokens:
            if broken.is_symlink() or not broken.is_dir():
                broken.unlink()
            else:
                shutil.rmtree(broken)

    def prune_all(self, *, dry_run: bool = False) -> list[tuple[str, str]]:
        """Prune every family the queue lets go now, as (family, result). A family another command holds is kept."""
        found = []
        for row in self.rows():
            try:
                with self._family(row["id"]):
                    found.append((row["id"], self._prune(row["id"], dry_run=dry_run)))
            except FamilyBusy:
                found.append((row["id"], "kept (another factory command has it)"))
        return found

    def factory_commits(self, rows: Iterable[Mapping]) -> dict[str, str]:
        """Each family's `P90-Factory` trailer on its latest stage commit (its row's last_commit), "" when absent or
        when the commit is not in the repository. One git call for every row; one per row only if that one fails."""
        rows = list(rows)
        shas = {row["id"]: row["last_commit"] for row in rows if COMMIT_SHA.fullmatch(row["last_commit"])}
        fmt = f"--format=%H%x09%(trailers:key={FACTORY_TRAILER},valueonly,separator=%x2C)"

        try:
            env = self._git_env
        except (OSError, ConfigError):  # status needs no lanes config; with none to read, every P90_ variable goes
            env = {k: v for k, v in key_free_env(()).items() if not k.startswith("P90_")}

        def trailers(*commits: str) -> dict[str, str] | None:
            if not commits:
                return None
            done = subprocess.run(["git", *GIT_SAFE, "show", "-s", fmt, *commits, "--"], cwd=self.repo,
                                  capture_output=True, env=env)
            if done.returncode:
                return None
            lines = done.stdout.decode("utf-8", "replace").splitlines()
            return {sha: value.strip() for sha, _, value in (line.partition("\t") for line in lines)}

        found = trailers(*dict.fromkeys(shas.values()))
        if found is None:
            found = {sha: (trailers(sha) or {}).get(sha, "") for sha in set(shas.values())}
        return {row["id"]: found.get(shas.get(row["id"], ""), "") for row in rows}

    def _stage_of_head(self, worktree: Path) -> str:
        return self._git("log", "-1", "--format=%(trailers:key=P90-Stage,valueonly)", cwd=worktree)

    def _commit(self, worktree: Path, family_id: str, stage: str, parent: str) -> None:
        """Exactly one commit per stage, of the stage's own paths only, refused if it would carry a key value.

        Only the queue's own stages may add held-out cases; no stage after the grading may change a
        skill, since none has a skill path in `stage_paths`.
        """
        self._git("reset", "-q", parent, cwd=worktree)  # nothing a stage staged or committed itself is kept
        status = self._run_git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames", cwd=worktree)
        if status.returncode:
            raise QueueError(f"git status failed (exit {status.returncode})")
        changed = [entry[3:] for entry in status.stdout.decode("utf-8", "surrogateescape").split("\0") if entry]
        self._refuse_outside(worktree, family_id, stage, parent, changed)
        if stage == "dev_eval":
            self._refuse_manifest_keys(worktree, family_id, parent)
        if changed:
            self._git("add", "-A", "--", *changed, cwd=worktree)
        done = self._run_git("diff", "--cached", "--text", "--no-ext-diff", "--no-textconv", parent, cwd=worktree)
        if done.returncode:
            raise QueueError(f"git diff failed (exit {done.returncode})")
        diff, leak = done.stdout, None
        if any(value.encode() in diff for value in self.key_values):
            leak = LeakedCredential("stage output contained a credential value; it was discarded")
        elif stage not in QUEUE_STAGES and self._carries_heldout(worktree, family_id, parent, diff):
            leak = HeldoutLeak("stage output contained held-out cases; it was discarded")
        if leak:
            self._reset(worktree, parent)
            raise leak
        message = stage_message(family_id, stage, stage, self.factory_commit)
        self._git("commit", "-q", "--allow-empty", "-m", message, cwd=worktree)

    def _reset(self, worktree: Path, parent: str) -> None:
        self._git("reset", "-q", "--hard", parent, cwd=worktree)
        self._git("clean", "-qfd", cwd=worktree)  # ignored files such as runs/ stay

    def _refuse_outside(self, worktree: Path, family_id: str, stage: str, parent: str, changed: Iterable[str],
                        before: Mapping[str, str] | None = None) -> None:
        """Refuse a stage that changed a path outside its allowlist; the worktree goes back to `parent`, and
        an ignored file the stage made or changed there is removed, since reset and clean leave those."""
        outside = sorted(path for path in changed if not allowed(path, stage_paths(family_id, stage)))
        if not outside:
            return
        shown = next((path for path in outside if path_hash(worktree / path) not in ("dir", None)), outside[0])
        self._reset(worktree, parent)
        for path in outside if before is not None else ():
            target, now = worktree / path, path_hash(worktree / path)
            if now is None or now == before.get(path):
                continue
            if now != "dir":
                target.unlink()
            elif before.get(path) is None:
                shutil.rmtree(target)
        raise QueueError(f"{stage} stage changed a path it may not: {safe_path(shown)}")

    def _refuse_manifest_keys(self, worktree: Path, family_id: str, parent: str) -> None:
        """dev_eval may change the manifest's FIX_KEYS only, and turn runtime_reads_input on for a spec from before the
        factory set it; a change to any other key puts the worktree back."""
        name = f"skills/{family_id}/manifest.json"
        shown = self._run_git("show", f"{parent}:{name}", cwd=worktree)
        before = shown.stdout if shown.returncode == 0 else None
        if manifest_hash(worktree / name) != manifest_digest(before) \
                and not runtime_input_turned_on(before, worktree / name):
            self._reset(worktree, parent)
            raise QueueError("dev_eval stage changed a manifest key it may not")

    def _guard(self, worktree: Path, family_id: str, stage: str, parent: str, before: Mapping[str, str],
               pinned: Mapping[Path, bytes | None]) -> None:
        """After a stage: git's own files are as they were (else put back and refused), and no path, tracked,
        untracked or ignored, changed outside the stage's allowlist."""
        if pinned_bytes(pinned) != dict(pinned):
            hooks = any(path.name == "hooks" and data != pinned[path] for path, data in pinned_bytes(pinned).items())
            for path, data in pinned.items():
                if path.name != "hooks" and (path.is_symlink() or path.exists()):
                    path.unlink()
                if path.name != "hooks" and data is not None:
                    path.write_bytes(data)
            self._reset(worktree, parent)
            raise QueueError(f"{stage} stage changed git's own files" + (" (hooks)" if hooks else ""))
        after = snapshot(worktree)
        changed = [path for path in sorted(set(before) | set(after)) if before.get(path) != after.get(path)]
        self._refuse_outside(worktree, family_id, stage, parent, changed, before)

    def _heldout_path(self, family_id: str) -> Path:
        return self.directory / "heldout" / f"{family_id}.jsonl"

    def _heldout_writer(self, family_id: str) -> Callable[[Iterable[Mapping]], int]:
        def write_heldout(cases: Iterable[Mapping]) -> int:
            """Replace this family's held-out cases; returns how many were stored."""
            lines = [json.dumps(dict(case), ensure_ascii=False) for case in cases]
            path = self._heldout_path(family_id)
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            partial = path.with_name(f".{path.name}.{os.getpid()}")
            with os.fdopen(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as handle:
                handle.write("".join(f"{line}\n" for line in lines))
            os.replace(partial, path)
            return len(lines)

        return write_heldout

    def _changed(self, worktree: Path, parent: str) -> list[str]:
        return self._git("diff", "--cached", "--name-only", "--no-renames", parent, cwd=worktree).splitlines()

    def _carries_heldout(self, worktree: Path, family_id: str, parent: str, diff: bytes) -> bool:
        """True when the staged change copies a held-out case, by line or by value.

        Values are compared after parsing, so escaping, key order, indent and a single field
        copied into another case are all caught, in any changed file.
        """
        names = self._changed(worktree, parent)
        if any(Path(name).name == HELDOUT_FILE for name in names):
            return True
        path = self._heldout_path(family_id)
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        if any(line.strip().encode() in diff for line in lines if len(line.strip()) >= HELDOUT_LINE_MIN):
            return True
        needles, texts = heldout_values(lines)
        for name in names:
            changed = worktree / name
            if not changed.is_file():
                continue  # deleted
            text = changed.read_text(encoding="utf-8", errors="replace")
            if any(_canon(node) in needles for doc in _documents(text) for node in _nodes(doc)):
                return True
            flat = " ".join(text.split())
            if any(form in flat for form in texts):
                return True
        return False

    def _heldout_hold(self, family_id: str, commit: str) -> str | None:
        """Why the family at `commit` may not start held-out grading, or None. The factory floor first, then the
        held-out list, read from the state directory on every check, so every process on this queue sees the same
        hold, and a change applies on the next pass."""
        if not self._built_on_floor(commit):
            return floor_reason(self.heldout_floor)
        listed = read_heldout_only(self.directory)
        return HELDOUT_HOLD_REASON if listed is not None and family_id not in listed else None

    def _on_floor_now(self) -> bool:
        """True when this factory's own commit is the floor or descends from it, so a rebuild would pass the floor.
        Off the floor (a branch build, an unknown stamp) the queue never rewinds for the floor: every rebuild would
        be refused again, and the held-out hold still keeps such a family from blind grading."""
        floor, mine = self.heldout_floor, self.factory_commit
        return bool(COMMIT_SHA.fullmatch(floor) and COMMIT_SHA.fullmatch(mine or "")
                    and self._run_git("merge-base", "--is-ancestor", floor, mine).returncode == 0)

    def _stage_stamps(self, commit: str) -> set[str] | None:
        """The P90-Factory stamps of the stage commits after the newest claim on `commit`'s first-parent history
        ("" for an unstamped one), or None when the log fails or there is no claim commit."""
        log = self._run_git("log", "--first-parent", "--format=%H%x09%(trailers:key=P90-Stage,valueonly,separator=%x2C)"
                            f"%x09%(trailers:key={FACTORY_TRAILER},valueonly,separator=%x2C)", commit, "--")
        if log.returncode:
            return None
        stamps = set()
        for line in log.stdout.decode("utf-8", "replace").splitlines():
            _, stage, factory = (line.split("\t") + ["", ""])[:3]
            if stage == STAGES[0]:
                return stamps
            if stage:
                stamps.add(factory.strip())
        return None  # no claim commit

    def _built_before_floor(self, commit: str) -> bool:
        """True when some stage commit after the newest claim is stamped with a known commit that is not the floor
        and does not descend from it. A missing, unknown or unresolvable stamp is not "before": it stays a
        held-out hold, since rebuilding would not change it."""
        floor, stamps = self.heldout_floor, self._stage_stamps(commit)
        return bool(stamps) and COMMIT_SHA.fullmatch(floor) is not None and any(
            COMMIT_SHA.fullmatch(stamp) and self._run_git("merge-base", "--is-ancestor", floor, stamp).returncode == 1
            for stamp in stamps)

    def _built_on_floor(self, commit: str) -> bool:
        """True when `commit` has a claim commit on its first-parent history and every stage commit after the newest
        one carries a P90-Factory commit that is the floor or descends from it. A missing, unknown or unresolvable
        stamp fails, and so does a branch with no stage commit after its claim."""
        floor = self.heldout_floor
        if (commit, floor) in self._on_floor:
            return True
        stamps = self._stage_stamps(commit)
        if stamps is None or not COMMIT_SHA.fullmatch(floor):
            return False
        passed = bool(stamps) and all(
            COMMIT_SHA.fullmatch(stamp) and self._run_git("merge-base", "--is-ancestor", floor, stamp).returncode == 0
            for stamp in stamps)
        if passed:
            self._on_floor.add((commit, floor))
        return passed

    def _grade(self, family_id: str, seeds: tuple[int, ...], worktree: Path, stage: str = HELDOUT_STAGE) -> None:
        path = self._heldout_path(family_id)
        if self.grader is None:
            raise QueueError("no held-out grader is set")
        if not (path.exists() and path.read_text(encoding="utf-8").strip()):
            raise QueueError("the generator wrote no held-out cases")
        with self._lock("heldout", wait=True):  # one blind grading at a time
            # the list may have changed while this waited
            if stage == HELDOUT_STAGE and (hold := self._heldout_hold(family_id, self.row(family_id)["last_commit"])):
                raise HeldoutHold(hold, counted=True)
            # From here a blind attempt may be logged: a stop waits until the stage commits (cleared in the stage loop)
            self.protected = (stage, family_id)
            self.grader(GradeContext(family_id, seeds, worktree, path, stage))

    def add(self, family_id: str, *, seeds: tuple[int, ...] = DEFAULT_SEEDS, base: str = "origin/main") -> None:
        """Claim a family: its branch gets a claim commit and is pushed. Safe to repeat."""
        if not FAMILY_ID.fullmatch(family_id) or any(value in family_id for value in self.key_values):
            raise QueueError("family id must be lowercase letters, digits and hyphens")
        with self._family(family_id):
            if self.row(family_id):
                raise QueueError(f"family {family_id} is already queued")
            branch = f"factory/family-{family_id}"
            with self._repo_lock():
                self._git("fetch", "-q", "origin")
            worktree = self._worktree(family_id, branch, base)
            if self._stage_of_head(worktree) != STAGES[0]:
                self._commit(worktree, family_id, STAGES[0], self._git("rev-parse", "HEAD", cwd=worktree))
            self._git("push", "-q", "origin", branch, cwd=worktree)  # no -u, for the same reason as --no-track
            with self._db() as db:
                db.execute(
                    "INSERT INTO families (id, stage, branch, last_commit, seeds) VALUES (?, ?, ?, ?, ?)",
                    (family_id, STAGES[0], branch, self._git("rev-parse", "HEAD", cwd=worktree), json.dumps(list(seeds))),
                )
            self._emit(family_id, STAGES[0], "advanced")

    def retry(self, family_id: str, reason: str) -> tuple[int, str]:
        """Requeue a failed family at the stage that failed, with a logged reason. Returns (retry number, stage).

        A family that failed at held-out grading or at the pr stage is never retried: that would re-roll the blind
        test. One that failed at `certified` before any coverage call may be: that stage runs no trial
        (`attempts.begin` refuses a second held-out eval of an unchanged skill), `certify` only reads the committed
        held-out results, and with no coverage call on the ledger no checker has seen the cases. Once one has, a
        reply that did not parse was never logged, so a retry could draw a new verdict: refused. A certified retry
        rebuilds nothing, so it keeps the kept runs. One held-out failure may be retried: a `preheldout_infra` one
        (failure_class), such as "protocol changed" before any eval attempt was begun, so no student saw a case.
        """
        reason = self._hand_reason("retry", reason, family_id)
        with self._family(family_id):
            row = self.row(family_id)
            if row["status"] != "failed":
                raise QueueError(f"family {family_id} is {row['status']}, not failed")
            index = STAGES.index(row["stage"]) + 1
            stage = STAGES[min(index, len(STAGES) - 1)]
            if stage in QUEUE_STAGES and stage != "certified" and self._failure_class(row) != "preheldout_infra":
                raise QueueError(
                    f"family {family_id} failed at {stage}: a family that failed at held-out grading or later "
                    "is never retried, since that would re-roll the blind test"
                )
            if stage == "certified" and self._coverage_called(family_id):
                raise QueueError(f"family {family_id} failed at certified after a coverage check: a retry could draw "
                                 "a new verdict, so it is never retried")
            number = self._retries(family_id) + 1
            if number > MAX_RETRIES:
                raise QueueError(f"family {family_id} already has the limit of {MAX_RETRIES} retries")
            self._requeue(family_id, row, stage, reason, number)
            return number, stage

    def _requeue(self, family_id: str, row: Mapping, stage: str, reason: str, number: int, cause: str = "",
                 note: str = "") -> None:
        """Log a retry in retries.jsonl (with `cause` when the queue, not a person, retried) and requeue the row at the
        stage that failed. `note` becomes the row's parked_reason until the next try starts."""
        if stage != "certified":
            self._drop_kept_runs(family_id)
        record = {
            "ts": self.now().isoformat(), "family_id": family_id, "stage": stage,
            "attempts_before": row["attempts"], "parked_reason_before": row["parked_reason"],
            "reason": reason, "retry": number,
        }
        try:  # before the row moves: no retry goes unlogged
            self._append_log("retries.jsonl", json.dumps({**record, "cause": cause} if cause else record))
        except OSError as error:
            raise QueueError(f"{family_id} was not requeued: retries.jsonl was not written ({type(error).__name__})") from None
        try:
            self._update(family_id, status="queued", attempts=0, parked_reason=note)
        except Exception as error:
            raise QueueError(f"retry {number} of {family_id} was logged but the row was not requeued "
                             f"({type(error).__name__}); it counts against the limit") from None

    def _hand_reason(self, command: str, reason: str, family_id: str) -> str:
        """The stripped reason for a hand command on a queued family, refused when it or the family id is unfit."""
        reason = reason.strip()
        if not reason or len(reason) > RETRY_REASON_MAX or not reason.isprintable():
            raise QueueError(f"the {command} reason must be one line of 1 to {RETRY_REASON_MAX} characters")
        if any(value in reason for value in self.key_values):
            raise QueueError(f"the {command} reason contains a credential value; it was not recorded")
        if not FAMILY_ID.fullmatch(family_id) or any(value in family_id for value in self.key_values):
            raise QueueError("family id must be lowercase letters, digits and hyphens")
        if self.row(family_id) is None:  # checked before the lock, which would leave a lock file for any id
            raise QueueError("that family is not in the queue")
        return reason

    def _append_log(self, name: str, line: str) -> None:
        """Append one JSON line to a hand-command log in the state directory, flushed to disk before returning."""
        fd = os.open(self.directory / name, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a") as handle:
            handle.write(line + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    def _heldout_started(self, family_id: str) -> bool:
        """True when the grader has counted a held-out attempt for this family since its coverage rebuild, if any: its
        blind cases were shown to the student, or were about to be. Counts the grader's attempt files by name; it
        never reads them. The attempts a coverage rebuild started from showed none of the rebuild's fresh cases."""
        files = len(list(self._heldout_folder(family_id).glob("attempt-*.json")))
        if not files:
            return False
        rebuilds = [r for r in self._family_records("rewinds.jsonl", family_id) if r.get("cause") == COVERAGE_REBUILD_CAUSE]
        seen = rebuilds[-1].get("heldout_attempts_before") if rebuilds else 0
        if not isinstance(seen, int) or isinstance(seen, bool):
            return True  # a damaged count never lets a rewind through
        return files > seen

    def rewind(self, family_id: str, reason: str) -> str:
        """Send a family back to `claimed`, so spec, generator and dev_eval run again on the current factory, with a
        logged reason. Returns the new claim commit.

        The branch gets a new commit on top of its last one that holds the claim commit's tree, so its history stays
        and the next stage's push fast-forwards. A family whose held-out grading started, at or past held-out
        grading, or one that failed it, is never rewound: that would re-roll the blind test. Hand retries count
        again from zero after a rewind.

        One exception, a coverage rebuild: a family that passed held-out grading, then failed the coverage verdict
        (RUBRIC.md 9b), and was built before the factory floor is rewound once, while its held-out attempts are
        under MAX_FAMILY_ATTEMPTS. Its seed file is deleted so the rebuild draws fresh cases as a new attempt; its
        attempt files and coverage verdicts stay. The rewind is logged with cause "coverage rebuild" and the attempt
        count, before the row moves; held-out grading counts as started again only once a new attempt file appears.
        """
        reason = self._hand_reason("rewind", reason, family_id)
        with self._family(family_id):
            row = self.row(family_id)
            if self._coverage_rebuild(family_id, row):  # decided here, so the queue's own rewinds never take it
                return self._rewind(family_id, row, reason, cause=COVERAGE_REBUILD_CAUSE)
            self._refuse_rewind(family_id, row)
            return self._rewind(family_id, row, reason)

    def _heldout_folder(self, family_id: str) -> Path:
        return self.directory / "factory" / "heldout" / family_id

    def _coverage_rebuild(self, family_id: str, row: Mapping) -> bool:
        """True for the one coverage rebuild `rewind` allows. Counts attempt files by name; never reads them."""
        from p90.factory.grade import MAX_FAMILY_ATTEMPTS  # grade imports this module

        return (row["stage"] == HELDOUT_STAGE and row["status"] == "failed"
                and str(row["parked_reason"]).startswith(COVERAGE_FAILED)
                and self._on_floor_now() and self._built_before_floor(row["last_commit"])
                and not any(record.get("cause") == COVERAGE_REBUILD_CAUSE
                            for record in self._family_records("rewinds.jsonl", family_id))
                and len(list(self._heldout_folder(family_id).glob("attempt-*.json"))) < MAX_FAMILY_ATTEMPTS)

    def _refuse_rewind(self, family_id: str, row: Mapping) -> None:
        """Raise QueueError for a family a rewind would let re-roll its blind test."""
        if row["stage"] in QUEUE_STAGES:
            raise QueueError(f"family {family_id} is at {row['stage']}: a family at or past held-out grading "
                             "is never rewound, since that would re-roll the blind test")
        if row["status"] == "failed" and not failed_before_heldout(row):
            raise QueueError(f"family {family_id} failed held-out grading: it is never rewound, since that "
                             "would re-roll the blind test")
        if self._heldout_started(family_id):
            raise QueueError(f"family {family_id} has a held-out attempt recorded by the grader: its blind cases "
                             "were shown to the student, so it is never rewound")
        if row["stage"] == "dev_eval" and row["attempts"] > 0:  # a held-out try was counted, even if it then broke
            raise QueueError(f"family {family_id} started held-out grading ({row['attempts']} tries at "
                             f"{row['stage']}, status {row['status']}): its blind cases may have been shown to "
                             "the student, so it is never rewound")

    def _rewind(self, family_id: str, row: Mapping, reason: str, *, attempts: int = 0, cause: str = "",
                note: str = "", extra: Mapping | None = None) -> str:
        """Move the row back to `claimed` on a new commit holding the claim commit's tree, log it in rewinds.jsonl
        (with `cause` when the queue, not a person, sent it back, and any `extra` fields) and push the branch. `note`
        is the row's parked_reason until the next try starts, and the feed's words. Returns the new commit."""
        claim = self._claim_commit(row["last_commit"])
        self._drop_kept_runs(family_id)
        message = stage_message(family_id, f"rewind to {STAGES[0]}", STAGES[0], self.factory_commit)
        commit = self._git("commit-tree", f"{claim}^{{tree}}", "-p", row["last_commit"], "-m", message)
        record = {
            "ts": self.now().isoformat(), "family_id": family_id, "stage_before": row["stage"],
            "status_before": row["status"], "attempts_before": row["attempts"],
            "parked_reason_before": row["parked_reason"], "commit_before": row["last_commit"], "commit": commit,
            "retries_before": len(self._family_records("retries.jsonl", family_id)), "reason": reason, **(extra or {}),
        }
        rebuild = cause == COVERAGE_REBUILD_CAUSE
        if rebuild:  # the attempts it starts from, which `_heldout_started` no longer counts
            record["heldout_attempts_before"] = len(list(self._heldout_folder(family_id).glob("attempt-*.json")))
        line = json.dumps({**record, "cause": cause} if cause else record)
        # A rebuild's line alone allows it, and an automatic rewind's counts against its budget: both are written before
        # the row moves, so a kill between the two never leaves one unlogged.
        early = rebuild or cause == AUTO_CAUSE
        if rebuild:
            try:
                (self._heldout_folder(family_id) / "seed").unlink(missing_ok=True)
            except OSError as error:
                raise QueueError(f"the held-out seed of {family_id} was not removed ({type(error).__name__}); "
                                 "the family was not rewound") from None
        if early:
            try:
                self._append_log("rewinds.jsonl", line)
            except OSError as error:
                raise QueueError(f"{family_id} was not rewound: rewinds.jsonl was not written ({type(error).__name__})"
                                 + ("; its held-out seed was removed" if rebuild else "")) from None
        self._update(family_id, stage=STAGES[0], status="queued", attempts=attempts, parked_reason=note,
                     last_commit=commit)
        if not early:
            try:  # logged once the row has moved, as `_emit` is: no logged rewind that never happened
                self._append_log("rewinds.jsonl", line)
            except OSError as error:
                raise QueueError(f"{family_id} was rewound but rewinds.jsonl was not written "
                                 f"({type(error).__name__}); its earlier hand retries still count") from None
        self._emit(family_id, STAGES[0], "rewound", reason, **({"note": self.ledger.redact(note)} if note else {}))
        with self._repo_lock():
            self._git("update-ref", f"refs/heads/{row['branch']}", commit)
            pushed = self._run_git("push", "-q", "origin", f"{commit}:refs/heads/{row['branch']}")
        if pushed.returncode:  # the next stage's push carries the commit, since it builds on it
            raise QueueError(f"{family_id} was rewound but its branch was not pushed (exit {pushed.returncode}); "
                             "the next stage's push carries the rewind")
        return commit

    def _coverage_called(self, family_id: str) -> bool:
        """True when the ledger holds a settled call or an open hold for this family's coverage stage."""
        wanted = (self.ledger.redact(family_id), "coverage")
        rows = [*self.ledger.records(), *self.ledger.state()["holds"].values()]
        return any((row.get("family_id"), row.get("stage")) == wanted for row in rows)

    def _drop_kept_runs(self, family_id: str) -> None:
        """Delete <state>/factory/kept-runs/<family>/ and the live worktree's runs/<family>/ before a rewind or retry
        moves the row, so a rebuild never keeps or restores runs an older build wrote. A symlinked runs folder is
        left alone: a prune never keeps anything under one. A failed delete refuses the command."""
        runs = self._worktree_path(family_id) / "runs"
        paths = [self._kept_runs_path(family_id)]
        if not runs.is_symlink():
            paths.append(runs / family_id)
        try:
            self._remove_paths([path for path in paths if os.path.lexists(path)])
        except OSError as error:
            raise QueueError(f"kept runs of {family_id} were not removed ({type(error).__name__}); "
                             "nothing else changed") from None

    def _floor_rewound(self, family_id: str) -> bool:
        """True when the queue already rewound this family for the floor since its last hand rewind or retry. A
        second one means a daemon off the floor rebuilt it, so the family runs on and waits at the held-out hold
        instead of paying for a new spec on every trade between daemons."""
        rewinds = self._family_records("rewinds.jsonl", family_id)
        hand = max((n for n, record in enumerate(rewinds) if "cause" not in record), default=-1)
        retries = len(self._family_records("retries.jsonl", family_id))
        return any(record.get("cause") == OLDER_SPEC_CAUSE and FLOOR_REWIND_MARK in str(record.get("reason", ""))
                   and record.get("retries_before") == retries for record in rewinds[hand + 1:])

    def _older_spec(self, family_id: str, reason: str, counted: bool = True) -> bool:
        """Send the family back to `claimed` after an OlderSpec, as a rewind does, without spending a try: no
        model failed and no outcome was recorded. The next pass writes a new spec on the current factory.

        Returns True when the family was rewound, False when it was parked instead (e.g. held-out grading
        already started or finished, so the family is never rewound).
        """
        row = self.row(family_id)
        prior = {**row, "attempts": max(row["attempts"] - 1, 0)} if counted else row  # the refused try was never spent
        try:
            self._refuse_rewind(family_id, prior)
            self._rewind(family_id, row, reason, attempts=0, cause=OLDER_SPEC_CAUSE)
            return True
        except QueueError as error:  # not sent back, or sent back with its push left for the next stage
            LOG.warning("family %s: older spec: %s", family_id, error)
            self._park(family_id, reason, counted=not counted)  # give back a counted try, leave an uncounted one
            return False

    def _answer_key_fault(self, family_id: str, reason: str) -> None:
        """Send the family back to the spec stage after an AnswerKeyFault, as a rewind does, and park it there. The
        try counts: the spec stage starts with one try spent per answer key fault since the last hand rewind or
        retry, so a spec whose answer keys keep failing every row fails the family after MAX_ATTEMPTS faults."""
        row = self.row(family_id)
        try:
            self._refuse_rewind(family_id, row)  # a generator stage is before held-out grading; kept as the backstop
            self._rewind(family_id, row, reason, attempts=self._answer_key_faults(family_id) + 1, cause=ANSWER_KEY_CAUSE)
        except QueueError as error:  # not sent back, or sent back with its push left for the next stage
            LOG.warning("family %s: answer key fault: %s", family_id, error)
        self._park(family_id, reason)

    def _answer_key_faults(self, family_id: str) -> int:
        """Answer key faults since the family's last hand rewind or hand retry."""
        rewinds = self._family_records("rewinds.jsonl", family_id)
        hand = max((n for n, record in enumerate(rewinds) if "cause" not in record), default=-1)
        retries = len(self._family_records("retries.jsonl", family_id))
        return sum(record.get("cause") == ANSWER_KEY_CAUSE and record.get("retries_before") == retries
                   for record in rewinds[hand + 1:])

    def _eval_begun(self, family_id: str) -> bool:
        """True when a held-out eval attempt was begun for the family since its last claim: a grader attempt file
        (counted by name, as `_heldout_started` does) or an eval start in its worktree's attempt log, counted through
        `p90.attempts`. Anything that cannot be read counts as begun."""
        from p90 import attempts

        try:
            worktree = self._worktree_path(family_id)
            return self._heldout_started(family_id) or (
                (worktree / ".git").exists() and attempts.started(worktree, family_id, "eval") > 0)
        except Exception:
            return True

    def _failure_class(self, row: Mapping) -> str:
        stage = self._attempting(row)
        return failure_class(stage, row["parked_reason"], eval_begun=stage in QUEUE_STAGES and self._eval_begun(row["id"]))

    def _auto_used(self, family_id: str, kind: str) -> int:
        """The queue's own corrections of this kind so far, from the logs: retries for preheldout_infra, rewinds for
        dev_miss, every other automatic rewind for writer."""
        if kind == "preheldout_infra":
            return sum(r.get("cause") == AUTO_CAUSE for r in self._family_records("retries.jsonl", family_id))
        return sum(r.get("cause") == AUTO_CAUSE and (r.get("failure_class") == "dev_miss") == (kind == "dev_miss")
                   for r in self._family_records("rewinds.jsonl", family_id))

    def _exhausted(self, family_id: str) -> None:
        """The stage's tries are used up. A writer failure, a dev miss or a held-out failure before any eval attempt is
        corrected by the queue itself within its budget (AUTO_REWINDS, AUTO_DEV_REWINDS, AUTO_INFRA_RETRIES); every
        other family, and one past its budget, fails for a person."""
        row = self.row(family_id)
        reason = AUTO_PARK_NOTE.sub("", row["parked_reason"])
        stage, kind, note = self._attempting(row), self._failure_class(row), ""
        budget = {"writer": AUTO_REWINDS, "dev_miss": AUTO_DEV_REWINDS, "preheldout_infra": AUTO_INFRA_RETRIES}.get(kind)
        if kind == "missing_family":
            self._update(family_id, parked_reason=f"{reason}; needs a family file")
            note = f"{stage} failed: {reason}; needs a family file; parked until a person acts"
        elif budget:  # a budget of 0 parks as before this change
            try:
                used = self._auto_used(family_id, kind)
                if used < budget:
                    self._auto_correct(family_id, {**row, "parked_reason": reason}, stage, kind, used + 1, budget)
                    return
                suffix = f"; parked after {budget} automatic {'retries' if kind == 'preheldout_infra' else 'rewinds'}" \
                         " until a person acts"
                self._update(family_id, parked_reason=reason + suffix)
                note = f"{stage} failed: {reason}{suffix}"
            except QueueError as error:
                LOG.warning("family %s: not corrected automatically: %s", family_id, error)
                if self.row(family_id) != row:  # it moved, and only its push or its log line was left
                    return
        self._fail(family_id, note)

    def _auto_correct(self, family_id: str, row: Mapping, stage: str, kind: str, number: int, budget: int) -> None:
        """Rewind a writer failure or a dev miss to claimed, as `rewind` does, or requeue a held-out infrastructure
        failure, as `retry` does, logged with cause AUTO_CAUSE. The same refusals hold: no blind test is re-rolled."""
        reason = row["parked_reason"]
        logged = f"{AUTO_CAUSE}: {stage}: {reason}"[:RETRY_REASON_MAX]
        if kind == "preheldout_infra":
            if stage != HELDOUT_STAGE or self._eval_begun(family_id):
                raise QueueError("a held-out eval attempt was begun; it is never retried")
            note = f"{stage} failed: {reason}; retried automatically ({number} of {budget}), grading again"
            self._requeue(family_id, row, stage, logged, number, cause=AUTO_CAUSE, note=note)
            self._emit(family_id, stage, "requeued", logged, note=self.ledger.redact(note))
            return
        self._refuse_rewind(family_id, row)
        note = f"{stage} failed: {reason}; rewound automatically ({number} of {budget}), building again"
        self._rewind(family_id, row, logged, cause=AUTO_CAUSE, note=note,
                     extra={"failure_class": kind, "failed_stage": stage})

    def _feedback(self, family_id: str, stage: str) -> str:
        """feedback_block of the family's newest rewind when it was automatic: for the spec prompt, and for the generator
        prompt when that failure came from the generator or dev_eval stage; else "". Any later rewind, by hand or for
        another cause, clears it. Feedback is optional, so a damaged rewinds.jsonl gives none instead of failing the
        stage; the budgets still refuse on it."""
        if stage not in ("spec", "generator"):
            return ""
        try:
            rewinds = self._family_records("rewinds.jsonl", family_id)
        except QueueError as error:
            LOG.warning("family %s: no feedback for %s: %s", family_id, stage, error)
            return ""
        if not rewinds or rewinds[-1].get("cause") != AUTO_CAUSE:
            return ""
        failed, reason = str(rewinds[-1].get("failed_stage", "")), str(rewinds[-1].get("reason", ""))
        if stage == "generator" and failed not in ("generator", "dev_eval"):
            return ""
        prefix = f"{AUTO_CAUSE}: {failed}: "
        return feedback_block(reason[len(prefix):] if reason.startswith(prefix) else reason)

    def _claim_commit(self, last_commit: str) -> str:
        """The newest commit marked `P90-Stage: claimed` on the first-parent history of `last_commit`."""
        log = self._git("log", "--first-parent", "--format=%H %(trailers:key=P90-Stage,valueonly,separator=%x2C)",
                        last_commit)
        claim = next((sha for sha, _, stage in (entry.partition(" ") for entry in log.splitlines())
                      if stage == STAGES[0]), None)
        if claim is None:
            raise QueueError("the family branch has no claim commit")
        return claim

    def _retries(self, family_id: str) -> int:
        """Hand retries of one family since its latest hand rewind, which starts it over on a new factory. The queue's
        own retries (cause AUTO_CAUSE) are not counted."""
        rewinds = [r for r in self._family_records("rewinds.jsonl", family_id) if "cause" not in r]  # hand rewinds
        since = rewinds[-1].get("retries_before", 0) if rewinds else 0
        if not isinstance(since, int) or isinstance(since, bool) or since < 0:
            raise QueueError("rewinds.jsonl has a damaged retries_before; fix it before retrying")
        return sum(r.get("cause") != AUTO_CAUSE for r in self._family_records("retries.jsonl", family_id)[since:])

    def _family_records(self, name: str, family_id: str) -> list[dict]:
        """One family's records in a hand-command log, oldest first. A damaged line refuses instead of being
        skipped."""
        path = self.directory / name
        if not path.exists():
            return []
        records = []
        for number, text in enumerate(path.read_bytes().splitlines(), 1):
            try:
                record = json.loads(text)
            except ValueError:  # bad JSON or bad UTF-8
                record = None
            if not isinstance(record, dict):
                raise QueueError(f"{name} line {number} is damaged; fix it first")
            if record.get("family_id") == family_id:
                records.append(record)
        return records

    def resume(
        self, runner: Callable[[StageContext], None], family_id: str | None = None, *,
        gate: Callable[[], bool] | None = None,
    ) -> list[dict]:
        """Carry every unfinished family forward until it finishes, parks or fails.

        A `gate` that returns False starts no further family or stage (a pause, a stop, a full disk).

        `self.wakes` gets, per parked family, when trying again can help: now for a lane that
        just closed, the earliest reset when every lane is closed, None when only a person can.
        """
        if family_id is not None and not self.row(family_id):
            raise QueueError(f"family {family_id} is not queued")
        self.ledger.reconcile_orphans()
        self.wakes = []
        for row in sorted(self.rows(), key=_resume_order):
            if row["status"] in ("done", "failed") or family_id not in (None, row["id"]):
                continue
            if gate is not None and not gate():
                break
            try:
                with self._family(row["id"]):
                    self._resume_family(row["id"], runner, gate)
            except FamilyBusy:
                if family_id is not None:
                    raise
                LOG.info("family %s skipped: another factory command has it", row["id"])
        return self.rows()

    def _resume_family(
        self, family_id: str, runner: Callable[[StageContext], None], gate: Callable[[], bool] | None = None,
    ) -> None:
        row = self.row(family_id)  # read again under the lock: another command may have moved it
        if row["status"] in ("done", "failed"):
            return
        if row["status"] == "running":  # left by a killed run; nothing else has it while we hold the lock
            self._update(family_id, status="queued")
        if row["attempts"] >= MAX_ATTEMPTS and not self._committed_next(family_id, row):
            self._exhausted(family_id)  # a stage that committed before a stop or kill only needs its push
            return
        rest = self.not_before.get(family_id)
        if rest and self.now() < rest:
            self.wakes.append(rest)
            return
        try:
            self._advance_family(family_id, runner, gate)
        except ReplyLost as error:
            # A failed try whose hold stays for `p90 lanes reconcile`; never bought again at once.
            self._park(family_id, str(error))
            self.not_before[family_id] = self.now() + timedelta(seconds=REPLY_LOST_RECHECK_SECONDS)
            self.wakes.append(self.not_before[family_id])
        except LANE_WAITS as error:
            self._park(family_id, str(error), counted=False, wait=wait_note(error))
            self.wakes.append(self._wake(error))
        except DecisionServerDown as error:
            self._park(family_id, str(error), counted=False, wait=DECISION_WAIT)
            self.not_before[family_id] = self.now() + timedelta(seconds=DECISION_RECHECK_SECONDS)
            self.wakes.append(self.not_before[family_id])
        except HeldoutHold as error:
            if error.counted:  # seen under the grading lock after the try was counted: give it back
                self._park(family_id, str(error), counted=False, hold=True)
            elif row["status"] == "queued" and row["parked_reason"] == str(error):  # no try was started
                self._update(family_id, status="queued")  # parked and announced on an earlier pass
            else:
                self._park(family_id, str(error), hold=True)
            if not (row["status"] == "queued" and row["parked_reason"] == str(error)):  # a new park
                self._prune(family_id)
            self.wakes.append(None)
        except AnswerKeyFault as error:
            self._answer_key_fault(family_id, str(error))
            self.wakes.append(None if self.row(family_id)["status"] == "failed" else self.now())
        except OlderSpec as error:
            rewound = self._older_spec(family_id, str(error), error.counted)
            self.wakes.append(self.now() if rewound else None)
        except HeldoutFailed as error:
            self._update(family_id, parked_reason=str(error), status="queued")
            self._exhausted(family_id)  # a verdict: it fails, and failure_class never lets the queue correct it
            self.wakes.append(None)
        except DeterministicGate as error:  # the same files fail the same way on every try: none is spent again
            self._update(family_id, parked_reason=str(error), lane_last_used=self._last_lane(family_id), status="queued",
                         attempts=max(self.row(family_id)["attempts"], 1))  # the one try it took
            self._exhausted(family_id)
            self.wakes.append(None if self.row(family_id)["status"] == "failed" else self.now())
        except (RouteError, QueueError) as error:
            self._park(family_id, str(error))
            self.wakes.append(None)
        except Exception as exc:  # the message is not trusted to be free of secrets
            self._park(family_id, type(exc).__name__)
            self.wakes.append(None)

    def run(
        self, runner: Callable[[StageContext], None], *, sleep: Callable[[float], None] = time.sleep,
        gate: Callable[[], bool] | None = None,
    ) -> list[dict]:
        """Resume until every family is done or failed, sleeping while the lanes it needs are closed.

        Returns early, after posting a parked event, when nothing can move without a person,
        and without one when `gate` returns False.
        """
        while True:
            before = [(r["id"], r["stage"], r["status"], r["attempts"]) for r in self.rows()]
            rows = self.resume(runner, gate=gate)
            if all(row["status"] in ("done", "failed") for row in rows):
                return rows
            if gate is not None and not gate():
                return rows
            if [(r["id"], r["stage"], r["status"], r["attempts"]) for r in rows] != before:
                continue
            wake = min((w for w in self.wakes if w is not None), default=None)
            state = (tuple((r["id"], r["stage"], r["status"], r["attempts"], r["parked_reason"]) for r in rows), wake)
            if state != self._parked_posted:  # a hold that lasts days posts once, not every pass
                self._emit_queue("parked", wake)
                self._parked_posted = state
            if wake is None:
                return rows
            self._sleep(max((wake - self.now()).total_seconds(), 0), sleep, gate)

    @staticmethod
    def _sleep(seconds: float, sleep: Callable[[float], None], gate: Callable[[], bool] | None) -> None:
        """Sleep `seconds`; with a gate, in slices of at most 30 s, stopping early once it closes."""
        if gate is None:
            sleep(seconds)
            return
        while seconds > 0 and gate():
            sleep(min(seconds, GATE_SLICE_SECONDS))
            seconds -= GATE_SLICE_SECONDS

    def _wake(self, error: RouteError) -> datetime | None:
        if isinstance(error, NoOpenLane):
            return error.earliest_reset
        if isinstance(error, BatchPending):
            return self.now() + timedelta(seconds=BATCH_RECHECK_SECONDS)
        return self.now()  # LaneExhausted: the next lane may be open

    def _advance_family(
        self, family_id: str, runner: Callable[[StageContext], None], gate: Callable[[], bool] | None = None,
    ) -> None:
        self._update(family_id, status="running")
        row = self.row(family_id)
        while row["stage"] != STAGES[-1]:
            if gate is not None and not gate():
                self._update(family_id, status="queued")
                return
            stage = STAGES[STAGES.index(row["stage"]) + 1]
            parent = row["last_commit"]
            if stage == HELDOUT_STAGE and not os.path.lexists(self._worktree_path(family_id)) \
                    and (hold := self._heldout_hold(family_id, parent)):  # a pruned, held family is not rebuilt to wait
                raise HeldoutHold(hold)
            worktree = self._worktree(family_id, row["branch"], parent)
            committed = self._committed(worktree, stage, parent)
            if not committed:  # else: the stage finished and only the push or the row is missing
                self._reset(worktree, parent)  # a held worktree keeps nothing a killed grading left
                if stage == HELDOUT_STAGE and (hold := self._heldout_hold(family_id, parent)):  # before the try counts
                    raise HeldoutHold(hold)
                if stage in FLOOR_REWIND_STAGES and self._on_floor_now() and self._built_before_floor(parent) \
                        and not self._floor_rewound(family_id):  # one per hand rewind: a stale daemon can't ping-pong
                    raise OlderSpec(floor_rewind_reason(stage, self.heldout_floor), counted=False)  # nothing paid yet
                before, pinned = snapshot(worktree), self._git_files(worktree)
                try:
                    self._update(family_id, attempts=row["attempts"] + 1, parked_reason="")
                    self._emit(family_id, stage, "started")
                    seeds = tuple(json.loads(row["seeds"]))
                    try:
                        if stage in QUEUE_STAGES:
                            self._grade(family_id, seeds, worktree, stage)
                        else:
                            runner(StageContext(
                                family_id, stage, seeds, worktree, row["lane_last_used"],
                                self._heldout_writer(family_id) if stage == "generator" else None,
                                self._feedback(family_id, stage),
                            ))
                    except BaseException:  # a raising stage gets the same restore, then its own error goes on
                        try:
                            self._guard(worktree, family_id, stage, parent, before, pinned)
                        except Exception as error:  # QueueError: it put something back
                            LOG.warning("family %s: %s stage raised; guard: %s", family_id, stage, type(error).__name__)
                        raise
                    self._guard(worktree, family_id, stage, parent, before, pinned)
                    self._commit(worktree, family_id, stage, parent)
                except Stopping:  # not the stage's own failure: see Stopping for when the try is given back
                    give_back = stage not in QUEUE_STAGES
                    self._update(
                        family_id, attempts=row["attempts"] + (0 if give_back else 1),
                        parked_reason=STOPPED_REASON, status="queued",
                    )
                    self._emit(family_id, stage, "stopped", "try given back" if give_back else "try kept")
                    raise
                finally:  # set by _grade once it holds the held-out lock; kept through the guard and the commit
                    self.protected = None
            try:
                self._git("push", "-q", "origin", row["branch"], cwd=worktree)
            except Stopping:  # the stage is committed: the next pass only pushes, whatever the try count
                self._update(family_id, parked_reason=STOPPED_REASON, status="queued")
                self._emit(family_id, stage, "stopped", "stage committed; push left")
                raise
            self._update(
                family_id, stage=stage, last_commit=self._git("rev-parse", "HEAD", cwd=worktree),
                lane_last_used=self._last_lane(family_id) or row["lane_last_used"], attempts=0, parked_reason="",
            )
            self._emit(family_id, stage, "advanced")
            row = self.row(family_id)
        self._update(family_id, status="done")
        self._prune(family_id)

    def _committed(self, worktree: Path, stage: str, parent: str) -> bool:
        """Whether `stage` already committed on top of `parent` in `worktree`."""
        return (
            self._git("rev-parse", "HEAD", cwd=worktree) != parent
            and self._stage_of_head(worktree) == stage
            and self._git("rev-parse", "HEAD^", cwd=worktree) == parent
        )

    def _committed_next(self, family_id: str, row: Mapping) -> bool:
        """Whether the family's next stage committed in its existing worktree, so only its push and row are left."""
        worktree = self._worktree_path(family_id)
        if row["stage"] == STAGES[-1] or not (worktree / ".git").exists():
            return False
        try:
            return self._committed(worktree, STAGES[STAGES.index(row["stage"]) + 1], row["last_commit"])
        except QueueError:
            return False

    def _last_lane(self, family_id: str) -> str:
        used = [r["lane"] for r in self.ledger.records() if r.get("family_id") == family_id]
        return used[-1] if used else ""

    def _park(self, family_id: str, reason: str, *, counted: bool = True, hold: bool = False, wait: str = "") -> None:
        """Park after a try that did not finish. `hold`: only a person lifts it, so the queue does not try again.
        `wait`: a lane wait's plain words for the live feed (wait_note); the stored reason keeps the full detail."""
        attempts = self.row(family_id)["attempts"] - (0 if counted else 1)
        self._update(
            family_id, parked_reason=reason, lane_last_used=self._last_lane(family_id),
            attempts=max(attempts, 0), status="queued",
        )
        self._emit(
            family_id, self._attempting(self.row(family_id)), "parked", reason,
            attempts=max(attempts, 0), counted=counted, hold=hold, **({"wait": wait} if wait else {}),
        )
        if attempts >= MAX_ATTEMPTS:
            self._exhausted(family_id)

    def _fail(self, family_id: str, note: str = "") -> None:
        """Mark the family failed for a person; `note` is the feed's words when the queue has its own."""
        row = self.row(family_id)
        self._update(family_id, status="failed")
        tries = "1 try" if row["attempts"] == 1 else f"{row['attempts']} tries"
        self._emit(family_id, self._attempting(row), "failed", f"{tries}: {row['parked_reason']}",
                   **({"note": self.ledger.redact(note)} if note else {}))
        self._prune(family_id)

    @staticmethod
    def _attempting(row: Mapping) -> str:
        """The stage a parked or failed row was trying: the one after its last finished stage."""
        return STAGES[min(STAGES.index(row["stage"]) + 1, len(STAGES) - 1)]

    def _lanes(self) -> list[dict]:
        return [
            {
                "lane": r["lane"], "state": r["state"], "spent": str(r["spent"]),
                "remaining": None if r["remaining"] is None else str(r["remaining"]),
            }
            for r in lane_status(self.cfg, self.ledger, self.now())
        ]

    def _emit(self, family_id: str, stage: str, status: str, reason: str = "", **extra) -> None:
        self._send(lambda: {
            "event": "factory.stage", "family_id": family_id, "stage": stage, "status": status,
            "reason": self.ledger.redact(reason), "lanes": self._lanes(), **extra,
        })

    def _emit_queue(self, status: str, until: datetime | None, reason: str = "") -> None:
        self._send(lambda: {
            "event": "factory.queue", "status": status, "until": until.isoformat() if until else None,
            "reason": self.ledger.redact(reason), "counts": self.counts(), "lanes": self._lanes(),
        })

    def _send(self, event: Callable[[], dict]) -> None:
        try:
            self.progress(event())
        except Exception as exc:  # progress reporting never stops the work
            LOG.warning("progress hook failed: %s", type(exc).__name__)
