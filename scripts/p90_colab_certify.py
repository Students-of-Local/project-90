#!/usr/bin/env python3
"""Certify P90 skills on a rented Google Colab GPU and pull the evidence back, blind.

One command on a fresh Colab VM, from the repo checkout:

    colab run --gpu T4 --keep --timeout 0 scripts/p90_colab_certify.py --all-ready

That command runs four phases:

1. Bootstrap. Clone the repo at an explicit ref, then verify every selected skill's
   `manifest_sha256`, `skill_md_sha256`, `renderer_sha256`, `checker_sha256`, `split_sha256`
   and `skill_bundle_sha256` against the hashes `--prepare` recorded on this machine. A drifted
   skill is refused before any eval runs, so the evidence that comes back certifies the exact
   skill files that were frozen locally.
2. Serve. Install and start `ollama` with `OLLAMA_NUM_PARALLEL=4` (or `llama-server -np 4`), pull
   `hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M`, warm it, and run `p90 check-model` so an off-spec model
   fails here instead of in the middle of a certification run. A skill that ships a decision model
   needs `d1-2B` behind Liquid's `/v1/systemone` on port 8095: pass `--decision-cmd` with a server
   that speaks it, or the runner defers those skills and says why.
3. Certify. For each skill, run the blind gate exactly as the contract states it:

       p90 eval <skill> --mode both --split heldout --seeds 3 --save
       p90 certify <skill> --write-cert

   Heldout runs stay `--workers 1` (the runner refuses anything else). Throughput comes from the
   server's parallel slots and from `--skill-concurrency`, which runs independent skills side by
   side while each one keeps a single stream of provenance.
4. Pack. Copy only the result JSONs written by this run into a deterministic tar.gz plus an
   embedded `colab-manifest.json` with a SHA-256 for every member, and print the download and
   import commands. `--import` verifies the archive locally, writes `results/<skill>/`, and can
   run `p90 verify` and `tests.test_evidence_replay` straight after.

Local, network-free modes: `--prepare` writes the plan and prints the exact `colab run` command;
`--dry-run` prints every command without running any of them; `--import` verifies and installs an
archive. Standard library only.
"""

from __future__ import annotations

import argparse
import base64
import dataclasses
import gzip
import hashlib
import io
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

PLAN_SCHEMA = "p90-colab-plan/1"
EVIDENCE_SCHEMA = "p90-colab-evidence/1"
GENERATOR = "scripts/p90_colab_certify.py"

STUDENT_MODEL = "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"
STUDENT_GGUF_REPO = "LiquidAI/LFM3-1.7B-GGUF"
STUDENT_GGUF_FILE = "LFM3-1.7B-Q4_K_M.gguf"
DECISION_MODEL = "d1-2B"
DECISION_GGUF_REPO = "LiquidAI/d1-2B-GGUF"
DECISION_GGUF_FILE = "d1-2B-Q4_K_M.gguf"
DECISION_MMPROJ_FILE = "mmproj-d1-2B-Q8_0.gguf"

DEFAULT_REPO_URL = "https://github.com/Students-of-Local/project-90.git"
DEFAULT_SSH_REPO = "/content/project-90"
DEFAULT_OUT_DIR = "/content/p90-colab-out"
DEFAULT_WORK_DIR = "/content/p90-colab-work"
OLLAMA_BASE_URL = "http://127.0.0.1:11434"
LLAMA_BASE_URL = "http://127.0.0.1:8080"
DECISION_BASE_URL = "http://127.0.0.1:8095"
MIN_SEEDS = 3
OLLAMA_INSTALL = "curl -fsSL https://ollama.com/install.sh | sh"

RESULT_FILES = (
    "heldout_bare.json",
    "heldout_bare_schema.json",
    "heldout_distilled.json",
    "p90-cert.json",
)
# What `p90` recomputes and compares on every certify run (`p90.catalog.EVIDENCE_PROVENANCE_KEYS`).
HASH_KEYS = (
    "manifest_sha256",
    "skill_md_sha256",
    "renderer_sha256",
    "checker_sha256",
    "split_sha256",
    "skill_bundle_sha256",
)
MANIFEST_MEMBER = "colab-manifest.json"
MEMBER_RE = re.compile(
    r"^results/(?P<skill>[a-z0-9][a-z0-9-]*)/(?P<name>"
    + "|".join(re.escape(n) for n in RESULT_FILES)
    + r")$"
)
SKILL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


# --------------------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------------------


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def redact(text: str, secret: str | None) -> str:
    """Never print a token, even inside an error message or a URL."""
    if not secret:
        return text
    return text.replace(secret, "***") if secret in text else text


def _say(message: str = "") -> None:
    print(message, flush=True)


class PlanError(Exception):
    """A plan cannot be frozen or verified; the message says what to fix."""


# --------------------------------------------------------------------------------------------------
# shell and HTTP, injected so every mode can be proved without a VM
# --------------------------------------------------------------------------------------------------


@dataclasses.dataclass
class CommandResult:
    argv: list[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""

    @property
    def ok(self) -> bool:
        return self.returncode == 0


class Shell:
    """The only place this script starts a process."""

    def run(
        self,
        argv: Sequence[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> CommandResult:
        started = time.monotonic()
        try:
            proc = subprocess.run(
                list(argv),
                cwd=str(cwd) if cwd else None,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError as exc:
            return CommandResult(list(argv), 127, "", f"{type(exc).__name__}: {exc}")
        except subprocess.TimeoutExpired as exc:
            return CommandResult(
                list(argv),
                124,
                exc.stdout if isinstance(exc.stdout, str) else "",
                f"timed out after {timeout}s",
            )
        out = proc.stdout if isinstance(proc.stdout, str) else ""
        err = proc.stderr if isinstance(proc.stderr, str) else ""
        del started
        return CommandResult(list(argv), proc.returncode, out, err)

    def popen(
        self, argv: Sequence[str], *, log_path: Path, env: dict[str, str] | None = None
    ) -> subprocess.Popen:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handle = log_path.open("ab")
        return subprocess.Popen(
            list(argv),
            stdout=handle,
            stderr=subprocess.STDOUT,
            env=env,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )


class Transport:
    """The only place this script opens a socket."""

    def get_json(self, url: str, timeout: float = 15.0) -> dict[str, Any]:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def post_json(
        self, url: str, payload: dict[str, Any], timeout: float = 180.0
    ) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def ready(self, url: str, timeout: float = 3.0) -> bool:
        try:
            self.get_json(url, timeout=timeout)
            return True
        except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError):
            return False


def wait_for_ready(
    transport: Transport,
    url: str,
    timeout_s: float,
    *,
    interval: float = 2.0,
    sleeper=time.sleep,
    clock=time.monotonic,
) -> bool:
    deadline = clock() + timeout_s
    while clock() < deadline:
        if transport.ready(url):
            return True
        sleeper(interval)
    return transport.ready(url)


# --------------------------------------------------------------------------------------------------
# repository, skills, and the frozen plan
# --------------------------------------------------------------------------------------------------


def repo_root_from_here() -> Path | None:
    """The checkout this file lives in, whether run from the repo (scripts/) or from a copy."""
    here = Path(__file__).resolve()
    for candidate in (here.parent, *here.parents):
        if (candidate / "src" / "p90" / "schema.py").is_file() and (
            candidate / "skills"
        ).is_dir():
            return candidate
    return None


def ensure_p90_on_path(root: Path) -> None:
    src = str((root / "src").resolve())
    if src not in sys.path:
        sys.path.insert(0, src)


def _p90_catalog(root: Path):
    ensure_p90_on_path(root)
    from p90 import catalog  # noqa: PLC0415  (import after the clone exists)

    return catalog


def _p90_schema(root: Path):
    ensure_p90_on_path(root)
    from p90 import schema  # noqa: PLC0415

    return schema


def skill_ids(root: Path) -> list[str]:
    skills_dir = root / "skills"
    if not skills_dir.is_dir():
        return []
    return sorted(
        p.name
        for p in skills_dir.iterdir()
        if p.is_dir() and not p.name.startswith("_") and (p / "manifest.json").is_file()
    )


def heldout_case_count(root: Path, skill: str) -> int:
    path = root / "skills" / skill / "evals" / "heldout.jsonl"
    if not path.is_file():
        return 0
    return sum(
        1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    )


def manifest_of(root: Path, skill: str) -> dict[str, Any]:
    try:
        data = json.loads(
            (root / "skills" / skill / "manifest.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def cert_on_disk(root: Path, skill: str) -> dict[str, Any] | None:
    path = root / "results" / skill / "p90-cert.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def select_ready_skills(
    root: Path, *, include_certified: bool = False, min_cases: int = 10
) -> list[str]:
    """Skills with a frozen held-out split that has not been certified yet.

    Blindness is the reason for the two gates: a skill with no `evals/heldout.jsonl` has nothing
    to certify against, and a skill that already carries a certificate is skipped unless asked for.
    """
    ready = []
    for skill in skill_ids(root):
        if heldout_case_count(root, skill) < min_cases:
            continue
        if not include_certified:
            cert = cert_on_disk(root, skill)
            if cert is not None and cert.get("certified") is True:
                continue
        ready.append(skill)
    return ready


def skill_hashes(root: Path, skill: str) -> dict[str, str | None]:
    """Exactly the hashes `p90` will recompute at certify time, read from the skill files here."""
    catalog = _p90_catalog(root)
    schema = _p90_schema(root)
    spec = schema.load_skill(skill, root)
    hashes = catalog.skill_evidence_hashes(spec)
    return {key: hashes.get(key) for key in HASH_KEYS}


def missing_hash_reasons(hashes: dict[str, str | None]) -> list[str]:
    """A null hash would make the provenance check vacuous, so a selected skill must have the ones
    `p90` compares. `renderer_sha256` is legitimately null for a skill without a renderer."""
    required = (
        "manifest_sha256",
        "skill_md_sha256",
        "checker_sha256",
        "split_sha256",
        "skill_bundle_sha256",
    )
    return [f"{key} is absent" for key in required if not hashes.get(key)]


@dataclasses.dataclass(frozen=True)
class SkillPlan:
    skill_id: str
    hashes: dict[str, str | None]
    cases: int
    decision_model: str | None
    certified_before: bool
    onet: bool = False

    @property
    def bundle(self) -> str | None:
        return self.hashes.get("skill_bundle_sha256")

    @property
    def split(self) -> str | None:
        return self.hashes.get("split_sha256")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.skill_id,
            "hashes": self.hashes,
            "cases": self.cases,
            "decision_model": self.decision_model,
            "certified_before": self.certified_before,
            "onet": self.onet,
        }

    @staticmethod
    def from_dict(raw: dict[str, Any]) -> "SkillPlan":
        skill = str(raw.get("id") or "")
        if not SKILL_ID_RE.fullmatch(skill):
            raise ValueError(f"plan lists an invalid skill id: {skill!r}")
        hashes = raw.get("hashes") or {}
        if not isinstance(hashes, dict):
            raise ValueError(f"plan skill {skill}: hashes must be an object")
        return SkillPlan(
            skill_id=skill,
            hashes={
                key: (str(hashes[key]) if hashes.get(key) else None)
                for key in HASH_KEYS
            },
            cases=int(raw.get("cases") or 0),
            decision_model=(
                str(raw["decision_model"]) if raw.get("decision_model") else None
            ),
            certified_before=bool(raw.get("certified_before")),
            onet=bool(raw.get("onet")),
        )


@dataclasses.dataclass(frozen=True)
class RunPlan:
    created_utc: str
    repo_url: str
    repo_ref: str | None
    git_sha: str | None
    model: str
    backend: str
    base_url: str
    seeds: int
    decision_model: str | None
    decision_url: str
    skills: tuple[SkillPlan, ...]
    deferred: tuple[dict[str, str], ...] = ()
    schema: str = PLAN_SCHEMA

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "created_utc": self.created_utc,
            "repo": {
                "url": self.repo_url,
                "ref": self.repo_ref,
                "git_sha": self.git_sha,
            },
            "model": self.model,
            "backend": self.backend,
            "base_url": self.base_url,
            "seeds": self.seeds,
            "decision": {"model": self.decision_model, "url": self.decision_url}
            if self.decision_model
            else None,
            "skills": [s.to_dict() for s in self.skills],
            "deferred": [dict(item) for item in self.deferred],
        }

    @staticmethod
    def from_dict(raw: dict[str, Any]) -> "RunPlan":
        if raw.get("schema") != PLAN_SCHEMA:
            raise ValueError(
                f"unsupported plan schema {raw.get('schema')!r}; expected {PLAN_SCHEMA}"
            )
        repo = raw.get("repo") or {}
        skills = raw.get("skills")
        if not isinstance(skills, list) or not skills:
            raise ValueError("plan has no skills")
        decision = raw.get("decision") or {}
        deferred = raw.get("deferred") or []
        return RunPlan(
            created_utc=str(raw.get("created_utc") or ""),
            repo_url=str(repo.get("url") or DEFAULT_REPO_URL),
            repo_ref=(str(repo["ref"]) if repo.get("ref") else None),
            git_sha=(str(repo["git_sha"]) if repo.get("git_sha") else None),
            model=str(raw.get("model") or STUDENT_MODEL),
            backend=str(raw.get("backend") or "ollama"),
            base_url=str(raw.get("base_url") or OLLAMA_BASE_URL),
            seeds=int(raw.get("seeds") or MIN_SEEDS),
            decision_model=(str(decision["model"]) if decision.get("model") else None),
            decision_url=str(decision.get("url") or DECISION_BASE_URL),
            skills=tuple(SkillPlan.from_dict(item) for item in skills),
            deferred=tuple(
                {"id": str(item.get("id")), "reason": str(item.get("reason") or "")}
                for item in deferred
                if isinstance(item, dict) and item.get("id")
            ),
        )

    def skill(self, skill_id: str) -> SkillPlan:
        for item in self.skills:
            if item.skill_id == skill_id:
                return item
        raise KeyError(skill_id)


def plan_drift(plan: RunPlan, root: Path) -> list[str]:
    """Every reason the checkout on this machine or the VM cannot reproduce the frozen evidence."""
    problems: list[str] = []
    for item in plan.skills:
        if not (root / "skills" / item.skill_id / "manifest.json").is_file():
            problems.append(
                f"{item.skill_id}: missing from the checkout at {root / 'skills' / item.skill_id}"
            )
            continue
        try:
            current = skill_hashes(root, item.skill_id)
        except Exception as exc:  # noqa: BLE001  (a broken skill dir must not crash the run)
            problems.append(
                f"{item.skill_id}: cannot hash the skill ({type(exc).__name__}: {exc})"
            )
            continue
        for key in HASH_KEYS:
            want, got = item.hashes.get(key), current.get(key)
            if want != got:
                problems.append(
                    f"{item.skill_id}: {key} is {str(got)[:12] or 'absent'} here but {str(want)[:12] or 'absent'} in the plan"
                )
    return problems


def build_plan(
    root: Path,
    skills: Sequence[str],
    *,
    repo_url: str,
    repo_ref: str | None,
    model: str,
    backend: str,
    base_url: str,
    seeds: int,
    decision_model: str | None,
    decision_url: str,
    git_sha: str | None = None,
    deferred: Sequence[dict[str, str]] = (),
) -> RunPlan:
    items = []
    for skill in skills:
        hashes = skill_hashes(root, skill)
        absent = missing_hash_reasons(hashes)
        if absent:
            raise PlanError(f"{skill}: cannot freeze provenance ({', '.join(absent)})")
        cert = cert_on_disk(root, skill)
        manifest = manifest_of(root, skill)
        items.append(
            SkillPlan(
                skill_id=skill,
                hashes=hashes,
                cases=heldout_case_count(root, skill),
                decision_model=manifest.get("decision_model"),
                certified_before=bool(cert and cert.get("certified") is True),
                onet=bool(manifest.get("onet_task_ids")),
            )
        )
    return RunPlan(
        created_utc=utc_now(),
        repo_url=repo_url,
        repo_ref=repo_ref,
        git_sha=git_sha,
        model=model,
        backend=backend,
        base_url=base_url,
        seeds=seeds,
        decision_model=decision_model,
        decision_url=decision_url,
        skills=tuple(items),
        deferred=tuple(dict(item) for item in deferred),
    )


def encode_plan(plan: RunPlan) -> str:
    raw = json.dumps(plan.to_dict(), ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_plan(text: str) -> RunPlan:
    try:
        raw = base64.urlsafe_b64decode(text.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise ValueError(f"plan is not base64: {exc}") from None
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise ValueError(f"plan is not JSON: {exc}") from None
    if not isinstance(data, dict):
        raise ValueError("plan must be a JSON object")
    return RunPlan.from_dict(data)


def local_git_state(root: Path) -> tuple[str | None, str | None]:
    """Best effort (sha, branch) read straight from the checkout, so a dry run starts no process."""
    head = root / ".git" / "HEAD"
    if not head.is_file():
        return None, None
    try:
        ref = head.read_text(encoding="utf-8").strip()
    except OSError:
        return None, None
    if not ref.startswith("ref: "):
        return (ref or None), None
    name = ref[5:].strip()
    branch = name[len("refs/heads/") :] if name.startswith("refs/heads/") else None
    try:
        sha = (root / ".git" / name).read_text(encoding="utf-8").strip()
    except OSError:
        return None, branch
    return (sha or None), branch


def local_git_sha(root: Path) -> str | None:
    return local_git_state(root)[0]


def plan_git_sha(root: Path, repo_ref: str | None) -> str | None:
    """The local HEAD only when it is the commit `repo_ref` actually names.

    Freezing a plan is about hashes, but a plan that says `ref=main` while carrying a branch's HEAD
    is misleading in the log, so an unrelated ref records no commit at all.
    """
    sha, branch = local_git_state(root)
    if not sha:
        return None
    if not repo_ref or is_git_sha(repo_ref):
        return sha
    return sha if branch == repo_ref else None


# --------------------------------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------------------------------


def p90_argv(skill: str | None, *rest: str) -> list[str]:
    return [sys.executable, "-m", "p90", *([skill] if skill else []), *rest]


def eval_argv(plan: RunPlan, skill: str) -> list[str]:
    """The blind gate, unchanged: both modes, held-out split, three seeds, one stream."""
    return p90_argv(
        "eval",
        skill,
        "--mode",
        "both",
        "--split",
        "heldout",
        "--seeds",
        str(plan.seeds),
        "--model",
        plan.model,
        "--backend",
        plan.backend,
        "--base-url",
        plan.base_url,
        "--workers",
        "1",
        "--save",
    )


def certify_argv(skill: str) -> list[str]:
    return p90_argv("certify", skill, "--write-cert")


def check_model_argv(plan: RunPlan) -> list[str]:
    return p90_argv(
        None,
        "check-model",
        "--model",
        plan.model,
        "--backend",
        plan.backend,
        "--base-url",
        plan.base_url,
        "--think",
        "false",
    )


def p90_env(
    root: Path, plan: RunPlan | None = None, base: dict[str, str] | None = None
) -> dict[str, str]:
    env = dict(base if base is not None else os.environ)
    src = str((root / "src").resolve())
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = f"{src}{os.pathsep}{existing}" if existing else src
    env["PYTHONUNBUFFERED"] = "1"
    if plan is not None and plan.decision_model:
        env["P90_DECISION_BASE_URL"] = plan.decision_url
    return env


GIT_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")


def is_git_sha(ref: str | None) -> bool:
    return bool(ref and GIT_SHA_RE.fullmatch(ref))


def clone_argv(
    repo_url: str, ref: str | None, dest: Path, token: str | None = None
) -> list[str]:
    """`--branch` takes a branch or tag; a bare commit needs a fetch of that object instead."""
    url = repo_url_with_token(repo_url, token)
    argv = ["git", "clone", "--depth", "1"]
    if ref and not is_git_sha(ref):
        argv += ["--branch", ref]
    return [*argv, url, str(dest)]


def checkout_sha_argv(dest: Path, sha: str) -> list[str]:
    return ["git", "-C", str(dest), "fetch", "--depth", "1", "origin", sha]


def repo_url_with_token(url: str, token: str | None) -> str:
    if (
        not token
        or not url.startswith("https://")
        or "@" in url.split("://", 1)[1].split("/", 1)[0]
    ):
        return url
    return url.replace("https://", f"https://x-access-token:{token}@", 1)


OLLAMA_KNOBS = {
    "OLLAMA_HOST": "127.0.0.1:11434",
    "OLLAMA_NUM_PARALLEL": "4",
    "OLLAMA_MAX_LOADED_MODELS": "2",
    "OLLAMA_KEEP_ALIVE": "2h",
    "OLLAMA_FLASH_ATTENTION": "1",
}


def ollama_serve_env(
    parallel: int, base: dict[str, str] | None = None
) -> dict[str, str]:
    """Parallel slots are the throughput lever: each slot serves one in-flight certification request.

    Only the run's own knobs and the few variables a server needs to start are passed through. The
    ambient environment is never inherited, so an unrelated API key in the operator's shell cannot
    reach the VM's model server or its logs.
    """
    source = base if base is not None else os.environ
    env = {
        key: source[key]
        for key in ("PATH", "HOME", "TMPDIR", "LD_LIBRARY_PATH")
        if source.get(key)
    }
    env.update(OLLAMA_KNOBS)
    env["OLLAMA_NUM_PARALLEL"] = str(max(1, parallel))
    return env


def llama_server_argv(
    binary: Path, gguf: Path, *, port: int, parallel: int, ctx: int = 16384
) -> list[str]:
    return [
        str(binary),
        "-m",
        str(gguf),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "-np",
        str(max(1, parallel)),
        "-c",
        str(ctx),
        "-ngl",
        "99",
        "--jinja",
        "--no-webui",
    ]


def pick_llama_assets(
    releases: Sequence[dict[str, Any]], cuda_major: int
) -> dict[str, str] | None:
    """Newest llama.cpp release that ships a Linux CUDA build matching the driver, plus its cudart.

    Linux prebuilt binaries are the fast path; a T4 driver on Colab is CUDA 12.x, so 12.8 wins
    unless the driver reports 13 or newer.
    """
    want = "cuda-12.8" if cuda_major < 13 else "cuda-13.5"
    for release in releases:
        tag = str(release.get("tag_name") or "")
        if not tag.startswith("b"):
            continue
        assets = {
            str(a.get("name") or ""): str(a.get("browser_download_url") or "")
            for a in release.get("assets") or []
        }
        main = f"llama-{tag}-bin-ubuntu-{want}-x64.tar.gz"
        if main in assets and assets[main]:
            cudart = f"cudart-llama-{tag}-bin-ubuntu-{want}-x64.tar.gz"
            found = {"tag": tag, "binary": assets[main]}
            if cudart in assets and assets[cudart]:
                found["cudart"] = assets[cudart]
            return found
    return None


def hf_resolve_url(repo: str, filename: str) -> str:
    return f"https://huggingface.co/{repo}/resolve/main/{filename}?download=true"


# --------------------------------------------------------------------------------------------------
# evidence collection and the archive
# --------------------------------------------------------------------------------------------------


def result_snapshot(root: Path, skill: str) -> dict[str, str | None]:
    """SHA-256 of every result file before a run, so only what this run wrote gets packed."""
    out: dict[str, str | None] = {}
    for name in RESULT_FILES:
        path = root / "results" / skill / name
        out[name] = sha256_file(path) if path.is_file() else None
    return out


def collect_generated(
    root: Path, skill: str, before: dict[str, str | None]
) -> list[Path]:
    generated = []
    for name in RESULT_FILES:
        path = root / "results" / skill / name
        if not path.is_file():
            continue
        if before.get(name) != sha256_file(path):
            generated.append(path)
    return generated


def read_summary(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
    return {
        "mode": data.get("mode"),
        "split": data.get("split"),
        "seeds": data.get("seeds"),
        "cases": data.get("cases_count"),
        "passed": summary.get("passed"),
        "total": summary.get("total"),
        "failures": summary.get("failures"),
        "zero_failures": summary.get("zero_failures"),
        "model": (data.get("model") or {}).get("model")
        if isinstance(data.get("model"), dict)
        else None,
        "timestamp_utc": data.get("timestamp_utc"),
    }


def read_cert(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        "certified": data.get("certified") is True,
        "security_passed": data.get("security_passed"),
        "distilled_passed": data.get("distilled_passed"),
        "distilled_total": data.get("distilled_total"),
        "distilled_failures": data.get("distilled_failures"),
        "reasons": list(data.get("reasons") or [])[:5],
    }


@dataclasses.dataclass
class SkillRun:
    skill_id: str
    skill: SkillPlan
    files: dict[str, bytes] = dataclasses.field(default_factory=dict)
    eval_rc: int | None = None
    cert_rc: int | None = None
    eval_summary: dict[str, Any] = dataclasses.field(default_factory=dict)
    cert: dict[str, Any] = dataclasses.field(default_factory=dict)
    notes: list[str] = dataclasses.field(default_factory=list)

    @property
    def certified(self) -> bool:
        return self.cert.get("certified") is True

    @property
    def status(self) -> str:
        if self.certified:
            return "certified" if self.files else "certified-unchanged"
        if self.eval_rc == 4 or self.cert_rc == 4:
            return "refused-by-attempt-budget"
        if self.eval_rc not in (0, None):
            return f"eval-exit-{self.eval_rc}"
        if self.cert_rc is not None:
            return f"not-certified-exit-{self.cert_rc}"
        return "no-cert"

    @property
    def packed_and_certified(self) -> bool:
        """Only fresh evidence in the archive counts: a certificate on older files helps nobody."""
        return self.certified and bool(self.files)

    def to_manifest(self) -> dict[str, Any]:
        return {
            "id": self.skill_id,
            "status": self.status,
            "certified": self.certified,
            "decision_model": self.skill.decision_model,
            "hashes": self.skill.hashes,
            "cases": self.skill.cases,
            "onet": self.skill.onet,
            "eval_exit": self.eval_rc,
            "certify_exit": self.cert_rc,
            "evidence": self.eval_summary,
            "cert": self.cert,
            "notes": self.notes,
            "files": [
                {
                    "path": f"results/{self.skill_id}/{name}",
                    "bytes": len(data),
                    "sha256": sha256_bytes(data),
                }
                for name, data in sorted(self.files.items())
            ],
        }


def build_manifest(
    plan: RunPlan, runs: Sequence[SkillRun], extra: dict[str, Any] | None = None
) -> dict[str, Any]:
    files = []
    for run in runs:
        for name, data in sorted(run.files.items()):
            files.append(
                {
                    "path": f"results/{run.skill_id}/{name}",
                    "bytes": len(data),
                    "sha256": sha256_bytes(data),
                }
            )
    return {
        "schema": EVIDENCE_SCHEMA,
        "created_utc": utc_now(),
        "generator": GENERATOR,
        "plan_created_utc": plan.created_utc,
        "repo": {"url": plan.repo_url, "ref": plan.repo_ref, "git_sha": plan.git_sha},
        "model": plan.model,
        "backend": plan.backend,
        "base_url": plan.base_url,
        "seeds": plan.seeds,
        "decision": {"model": plan.decision_model, "url": plan.decision_url}
        if plan.decision_model
        else None,
        "host": {
            "system": platform.system(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "node": platform.node(),
        },
        "skills": [run.to_manifest() for run in runs],
        "deferred": [dict(item) for item in plan.deferred],
        "files": files,
        "notes": (extra or {}).get("notes", []),
    }


def build_archive(manifest: dict[str, Any], runs: Sequence[SkillRun]) -> bytes:
    """A byte-for-byte reproducible tar.gz: fixed mtime, uid, gid, mode, and member order."""
    members: list[tuple[str, bytes]] = [
        (
            MANIFEST_MEMBER,
            (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        )
    ]
    for run in runs:
        for name, data in sorted(run.files.items()):
            members.append((f"results/{run.skill_id}/{name}", data))
    members.sort(key=lambda item: item[0])
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = 0
            info.mode = 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(data))
    return gzip.compress(raw.getvalue(), compresslevel=9, mtime=0)


def verify_archive_bytes(data: bytes) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Read every member, reject anything that is not a result JSON, and check every SHA-256.

    A member list is a trust boundary: an absolute path, a `..`, a symlink, or an unknown name is
    refused before a single byte reaches `results/`.
    """
    members: dict[str, bytes] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            for info in tar.getmembers():
                if not info.isfile():
                    raise ValueError(
                        f"archive member {info.name!r} is not a regular file"
                    )
                name = info.name
                if name != MANIFEST_MEMBER and not MEMBER_RE.match(name):
                    raise ValueError(
                        f"archive member {name!r} is not results/<skill>/<evidence>.json"
                    )
                handle = tar.extractfile(info)
                if handle is None:
                    raise ValueError(f"archive member {name!r} cannot be read")
                if name in members:
                    raise ValueError(f"archive holds {name!r} twice")
                members[name] = handle.read()
    except tarfile.TarError as exc:
        raise ValueError(f"archive is not a readable tar.gz: {exc}") from None
    if MANIFEST_MEMBER not in members:
        raise ValueError(f"archive has no {MANIFEST_MEMBER}")
    try:
        manifest = json.loads(members[MANIFEST_MEMBER].decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"{MANIFEST_MEMBER} is not JSON: {exc}") from None
    if not isinstance(manifest, dict) or manifest.get("schema") != EVIDENCE_SCHEMA:
        raise ValueError(f"{MANIFEST_MEMBER} is not a {EVIDENCE_SCHEMA} document")
    listed = manifest.get("files")
    if not isinstance(listed, list):
        raise ValueError(f"{MANIFEST_MEMBER} has no files array")
    errors: list[str] = []
    declared = {
        str(item.get("path")): item for item in listed if isinstance(item, dict)
    }
    for name, item in declared.items():
        if name not in members:
            errors.append(
                f"{name}: listed in the manifest but missing from the archive"
            )
            continue
        data_bytes = members[name]
        if item.get("bytes") != len(data_bytes):
            errors.append(
                f"{name}: {len(data_bytes)} bytes but the manifest says {item.get('bytes')}"
            )
        if item.get("sha256") != sha256_bytes(data_bytes):
            errors.append(f"{name}: SHA-256 does not match the manifest")
    extra = sorted(set(members) - set(declared) - {MANIFEST_MEMBER})
    if extra:
        errors.append(
            f"archive holds {len(extra)} file(s) the manifest does not list: {', '.join(extra[:5])}"
        )
    if errors:
        raise ValueError("; ".join(errors))
    return manifest, members


@dataclasses.dataclass
class ImportReport:
    ok: bool
    installed: list[str] = dataclasses.field(default_factory=list)
    identical: list[str] = dataclasses.field(default_factory=list)
    conflicts: list[str] = dataclasses.field(default_factory=list)
    errors: list[str] = dataclasses.field(default_factory=list)
    warnings: list[str] = dataclasses.field(default_factory=list)
    skills: list[dict[str, Any]] = dataclasses.field(default_factory=list)


def _write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def archive_hash_drift(manifest: dict[str, Any], root: Path) -> list[str]:
    """Why the archive's skill hashes cannot describe the skill files in this checkout.

    The archive always carries the hashes of the checkout it ran on, so this holds even when no
    `--plan` was passed: evidence for skill files that are no longer here is refused.
    """
    problems: list[str] = []
    for item in manifest.get("skills") or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        skill = str(item["id"])
        recorded = item.get("hashes") or {}
        if not (root / "skills" / skill / "manifest.json").is_file():
            problems.append(
                f"{skill}: the archive carries evidence for it but {root / 'skills' / skill} does not exist"
            )
            continue
        try:
            current = skill_hashes(root, skill)
        except Exception as exc:  # noqa: BLE001  (a broken skill dir is a refusal, not a crash)
            problems.append(
                f"{skill}: cannot hash the local skill ({type(exc).__name__}: {exc})"
            )
            continue
        for key in HASH_KEYS:
            if recorded.get(key) != current.get(key):
                problems.append(
                    f"{skill}: archive {key} is {str(recorded.get(key))[:12] or 'absent'} "
                    f"but this checkout has {str(current.get(key))[:12] or 'absent'}"
                )
    return problems


def import_archive(
    archive: Path,
    target_root: Path,
    *,
    plan: RunPlan | None = None,
    force: bool = False,
    sha256_sidecar: Path | None = None,
    allow_hash_drift: bool = False,
) -> ImportReport:
    report = ImportReport(ok=False)
    if not archive.is_file():
        report.errors.append(f"archive not found: {archive}")
        return report
    data = archive.read_bytes()
    archive_sha = sha256_bytes(data)
    if sha256_sidecar is not None:
        if not sha256_sidecar.is_file():
            report.errors.append(f"SHA-256 sidecar not found: {sha256_sidecar}")
            return report
        expected = (
            (sha256_sidecar.read_text(encoding="utf-8").split() or [""])[0]
            .strip()
            .lower()
        )
        if expected != archive_sha:
            report.errors.append(
                f"archive SHA-256 {archive_sha} does not match the sidecar {expected}"
            )
            return report
    try:
        manifest, members = verify_archive_bytes(data)
    except ValueError as exc:
        report.errors.append(str(exc))
        return report

    report.skills = list(manifest.get("skills") or [])
    drift = archive_hash_drift(manifest, target_root)
    missing: list[str] = []
    if plan is not None:
        in_archive = {
            str(item.get("id")) for item in report.skills if isinstance(item, dict)
        }
        for item in plan.skills:
            if item.skill_id not in in_archive:
                missing.append(
                    f"{item.skill_id}: in the plan but absent from the archive (it produced no new evidence)"
                )
        for item in report.skills:
            if not isinstance(item, dict):
                continue
            recorded = item.get("hashes") or {}
            wanted = next(
                (s for s in plan.skills if s.skill_id == item.get("id")), None
            )
            if wanted is None:
                continue
            for key in HASH_KEYS:
                if recorded.get(key) != wanted.hashes.get(key):
                    drift.append(
                        f"{item.get('id')}: archive {key} is {str(recorded.get(key))[:12] or 'absent'} "
                        f"but the plan says {str(wanted.hashes.get(key))[:12] or 'absent'}"
                    )
    if drift and not allow_hash_drift:
        report.errors.extend(drift)
        return report
    report.warnings.extend(drift)
    report.warnings.extend(missing)

    for name in sorted(members):
        if name == MANIFEST_MEMBER:
            continue
        match = MEMBER_RE.match(name)
        if match is None:
            report.errors.append(f"{name}: not a result file")
            continue
        dest = target_root / "results" / match.group("skill") / match.group("name")
        payload = members[name]
        if dest.is_file():
            if sha256_file(dest) == sha256_bytes(payload):
                report.identical.append(str(dest))
                continue
            if not force:
                report.conflicts.append(str(dest))
                continue
        _write_atomic(dest, payload)
        report.installed.append(str(dest))
    report.ok = not report.errors and not report.conflicts
    return report


# --------------------------------------------------------------------------------------------------
# printing
# --------------------------------------------------------------------------------------------------


def describe_plan(plan: RunPlan, root: Path | None = None) -> list[str]:
    lines = [
        f"plan:      {plan.created_utc} ({len(plan.skills)} skill(s), seeds={plan.seeds})",
        f"repo:      {plan.repo_url} ref={plan.repo_ref or '<default>'} sha={str(plan.git_sha or '<unknown>')[:12]}",
        f"student:   {plan.model} via {plan.backend} at {plan.base_url}",
        f"decision:  {plan.decision_model or 'none'}"
        + (f" at {plan.decision_url}" if plan.decision_model else ""),
    ]
    if root is not None:
        lines.append(f"checkout:  {root}")
    lines.append("skills:")
    for item in plan.skills:
        lines.append(
            f"  {item.skill_id:<28} bundle={str(item.bundle)[:12]} split={str(item.split)[:12]} "
            f"cases={item.cases} decision={item.decision_model or '-'} "
            f"certified_before={'yes' if item.certified_before else 'no'}"
        )
    if plan.deferred:
        lines.append("deferred (not run by this plan):")
        for item in plan.deferred:
            lines.append(f"  {item['id']}: {item['reason']}")
    return lines


def describe_commands(
    plan: RunPlan, config: argparse.Namespace, root: Path
) -> list[str]:
    """Every command the real run would issue, in order. `--dry-run` prints exactly this."""
    out_dir = Path(config.out_dir)
    remote_repo = Path(config.remote_repo)
    git_env = "P90_GITHUB_TOKEN" if os.environ.get("P90_GITHUB_TOKEN") else "<unset>"
    lines = ["", "commands (in order):"]
    lines.append(
        f"  [bootstrap]  git clone --depth 1 {plan.repo_url} {remote_repo}   (token env: {git_env})"
    )
    if plan.backend == "ollama":
        lines.append(f"  [install]    {OLLAMA_INSTALL}")
        knobs = dict(OLLAMA_KNOBS)
        knobs["OLLAMA_NUM_PARALLEL"] = str(max(1, config.parallel))
        lines.append(
            "  [serve]      "
            + " ".join(f"{k}={v}" for k, v in sorted(knobs.items()))
            + " ollama serve"
        )
        lines.append(f"  [pull]       ollama pull {plan.model}")
    else:
        lines.append(
            "  [install]    download llama.cpp Linux CUDA build (12.8 for a T4, 13.5 on a newer driver) "
            "plus its cudart, and the Q4_K_M GGUF from Hugging Face"
        )
        lines.append(
            "  [serve]      llama-server -m LFM3-1.7B-Q4_K_M.gguf --host 127.0.0.1 --port 8080 "
            f"-np {config.parallel} -c 16384 -ngl 99 --jinja --no-webui"
        )
    if plan.decision_model:
        if config.decision_cmd:
            lines.append(f"  [decision]   {config.decision_cmd}")
        else:
            lines.append(
                f"  [decision]   llama-server -m {DECISION_GGUF_FILE} --mmproj {DECISION_MMPROJ_FILE} "
                f"--port 8095 -np {config.parallel} -ngl 99   (needs Liquid's /v1/systemone endpoint)"
            )
    lines.append("  [gate]       " + " ".join(check_model_argv(plan)))
    for item in plan.skills:
        lines.append("  [eval]       " + " ".join(eval_argv(plan, item.skill_id)))
        lines.append("  [certify]    " + " ".join(certify_argv(item.skill_id)))
    lines.append(
        f"  [pack]       results/<skill>/{{heldout_bare,heldout_distilled,heldout_bare_schema,p90-cert}}.json -> {out_dir}"
    )
    return lines


def colab_run_command(plan: RunPlan, config: argparse.Namespace) -> str:
    """The one command to paste after `colab login`. The plan rides in an env var so the VM sees it."""
    args = [
        "colab",
        "run",
        f"--gpu={config.gpu}",
        "--keep",
        "--timeout",
        "0",
        f"--session={config.session}",
    ]
    args.append(f"--env=P90_COLAB_PLAN_B64={encode_plan(plan)}")
    args.append("scripts/p90_colab_certify.py")
    args += ["--repo-ref", shlex.quote(plan.repo_ref)] if plan.repo_ref else []
    args += ["--seeds", str(plan.seeds), "--parallel", str(config.parallel)]
    args += ["--skill-concurrency", str(config.skill_concurrency)]
    if plan.model != STUDENT_MODEL:
        args += ["--model", shlex.quote(plan.model)]
    if plan.backend != "ollama":
        args += ["--backend", plan.backend]
    default_url = OLLAMA_BASE_URL if plan.backend == "ollama" else LLAMA_BASE_URL
    if plan.base_url != default_url:
        args += ["--base-url", shlex.quote(plan.base_url)]
    if config.decision_cmd:
        # the plan can only carry a decision skill when the operator supplied this
        args += ["--decision-cmd", shlex.quote(config.decision_cmd)]
    elif plan.decision_model:
        args += ["--decision-model", plan.decision_model]
    if config.llama_binary:
        args += ["--llama-binary", shlex.quote(config.llama_binary)]
    if config.work_dir != DEFAULT_WORK_DIR:
        args += ["--work-dir", shlex.quote(config.work_dir)]
    if config.out_dir != DEFAULT_OUT_DIR:
        args += ["--out-dir", shlex.quote(config.out_dir)]
    if config.remote_repo != DEFAULT_SSH_REPO:
        args += ["--remote-repo", shlex.quote(config.remote_repo)]
    if config.include_certified:
        args.append("--include-certified")
    return " ".join(args)


def local_download_dir(config: argparse.Namespace) -> Path:
    """Where the operator saves the archive on this machine, never the VM's /content path."""
    if config.download_dir:
        return Path(config.download_dir)
    base = Path(config.repo_root or config.target_root or ".")
    return base / "colab-evidence"


def next_step_commands(archive: Path, config: argparse.Namespace) -> list[str]:
    plan: RunPlan = config.plan
    remote = f"{config.out_dir.rstrip('/')}/{archive.name}"
    sidecar = f"{remote}.sha256"
    local = local_download_dir(config) / archive.name
    lines = [
        "",
        "next: pull the evidence back on this machine (then release the VM)",
        f"  colab download --session={config.session} {remote} {local}",
        f"  colab download --session={config.session} {sidecar} {local}.sha256",
        f"  colab stop --session={config.session}",
    ]
    onet = [item.skill_id for item in plan.skills if item.onet]
    if onet:
        lines += [
            "",
            "O*NET skills also logged an attempt on the VM. That log is never packed, so pull it if",
            "you want the budget recorded in the repo (RUBRIC.md item 10):",
        ]
        for skill in onet:
            remote_log = f"{config.remote_repo.rstrip('/')}/research/frame/attempts/{skill}.jsonl"
            lines.append(
                f"  colab download --session={config.session} {remote_log} ./research/frame/attempts/{skill}.jsonl"
            )
    lines += [
        "",
        "then verify and install it here:",
        f"  PYTHONPATH=src python3 {GENERATOR} --import {local} --sha256-file {local}.sha256 --post-verify",
        "",
        "`--post-verify` runs `p90 verify` and `tests.test_evidence_replay` after the import.",
    ]
    return lines


# --------------------------------------------------------------------------------------------------
# the remote run
# --------------------------------------------------------------------------------------------------


class RunLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, line: str) -> None:
        with self._lock:
            _say(line)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")


def _tail(text: str, limit: int = 2500) -> str:
    text = text.strip()
    return text if len(text) <= limit else "..." + text[-limit:]


def start_server(
    plan: RunPlan,
    config: argparse.Namespace,
    shell: Shell,
    transport: Transport,
    log: RunLog,
) -> bool:
    work = Path(config.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    if plan.backend == "ollama":
        if shutil.which("ollama") is None:
            log.write("[serve] installing ollama")
            res = shell.run(["bash", "-lc", OLLAMA_INSTALL], timeout=900)
            if not res.ok:
                log.write(
                    f"[serve] ollama install failed (exit {res.returncode}): {_tail(res.stderr)}"
                )
                return False
        log.write(f"[serve] ollama serve with OLLAMA_NUM_PARALLEL={config.parallel}")
        shell.popen(
            ["ollama", "serve"],
            log_path=work / "ollama-serve.log",
            env=ollama_serve_env(config.parallel),
        )
        if not wait_for_ready(
            transport, f"{plan.base_url}/api/tags", config.server_wait
        ):
            log.write(
                f"[serve] ollama did not answer within {config.server_wait}s (see {work / 'ollama-serve.log'})"
            )
            return False
        log.write(f"[serve] pulling {plan.model}")
        res = shell.run(["ollama", "pull", plan.model], timeout=1800)
        if not res.ok:
            log.write(
                f"[serve] pull failed (exit {res.returncode}): {_tail(res.stderr)}"
            )
            return False
    else:
        prepared = prepare_llama_server(plan, config, shell, transport, log)
        if prepared is None:
            return False
        binary, gguf = prepared
        log.write(f"[serve] llama-server on {plan.base_url} with -np {config.parallel}")
        shell.popen(
            llama_server_argv(
                binary,
                gguf,
                port=int(plan.base_url.rsplit(":", 1)[1]),
                parallel=config.parallel,
            ),
            log_path=work / "llama-server.log",
        )
        if not wait_for_ready(transport, f"{plan.base_url}/health", config.server_wait):
            log.write(
                f"[serve] llama-server did not answer within {config.server_wait}s"
            )
            return False

    if plan.decision_model:
        if not start_decision_server(plan, config, shell, transport, log):
            return False

    log.write("[serve] model warm-up")
    try:
        transport.post_json(
            f"{plan.base_url}/api/chat"
            if plan.backend == "ollama"
            else f"{plan.base_url}/v1/chat/completions",
            {
                "model": plan.model,
                "messages": [{"role": "user", "content": "Reply with OK only."}],
                "stream": False,
            }
            if plan.backend == "ollama"
            else {
                "model": plan.model,
                "messages": [{"role": "user", "content": "Reply with OK only."}],
            },
            timeout=300,
        )
    except Exception as exc:  # noqa: BLE001  (a failed warm-up is a warning; check-model is the gate)
        log.write(
            f"[serve] warm-up call failed ({type(exc).__name__}); check-model decides"
        )

    log.write("[gate] p90 check-model (toaster ceiling)")
    res = shell.run(
        check_model_argv(plan),
        cwd=Path(config.remote_repo),
        env=p90_env(Path(config.remote_repo), plan),
        timeout=600,
    )
    log.write(_tail(res.stdout))
    if not res.ok:
        log.write(
            f"[gate] check-model failed (exit {res.returncode}): {_tail(res.stderr)}"
        )
        return False
    return True


def prepare_llama_server(
    plan: RunPlan,
    config: argparse.Namespace,
    shell: Shell,
    transport: Transport,
    log: RunLog,
) -> tuple[Path, Path] | None:
    """Fetch the newest llama.cpp Linux CUDA build and the Q4_K_M GGUF, or explain why not."""
    work = Path(config.work_dir)
    tool = work / "llama"
    tool.mkdir(parents=True, exist_ok=True)
    gguf = tool / STUDENT_GGUF_FILE
    if not gguf.is_file():
        log.write(f"[install] downloading {STUDENT_GGUF_FILE}")
        res = shell.run(
            [
                "curl",
                "-fL",
                "-o",
                str(gguf),
                hf_resolve_url(STUDENT_GGUF_REPO, STUDENT_GGUF_FILE),
            ],
            timeout=1800,
        )
        if not res.ok:
            log.write(
                f"[install] GGUF download failed (exit {res.returncode}): {_tail(res.stderr)}"
            )
            return None
    binary = tool / "llama-server"
    if binary.is_file():
        return binary, gguf
    if config.llama_binary:
        binary = Path(config.llama_binary)
        return (binary, gguf) if binary.is_file() else None

    cuda_major = 12
    try:
        smi = shell.run(["nvidia-smi"], timeout=60)
        match = re.search(r"CUDA Version:\s*(\d+)\.", smi.stdout)
        if match:
            cuda_major = int(match.group(1))
    except Exception:  # noqa: BLE001
        pass
    releases = fetch_llama_releases(transport)
    asset = pick_llama_assets(releases, cuda_major) if releases else None
    if asset is None:
        log.write(
            "[install] no Linux CUDA llama.cpp release found; pass --llama-binary PATH"
        )
        return None
    for key in ("binary", "cudart"):
        url = asset.get(key)
        if not url:
            continue
        archive = tool / Path(url).name
        log.write(f"[install] downloading {archive.name}")
        res = shell.run(["curl", "-fL", "-o", str(archive), url], timeout=1800)
        if not res.ok:
            log.write(
                f"[install] download failed (exit {res.returncode}): {_tail(res.stderr)}"
            )
            return None
        shell.run(["tar", "-xzf", str(archive), "-C", str(tool)], timeout=600)
    for candidate in sorted(tool.rglob("llama-server")):
        if candidate.is_file():
            candidate.chmod(0o755)
            return candidate, gguf
    log.write("[install] llama-server binary not found in the archive")
    return None


def fetch_llama_releases(transport: Transport, limit: int = 20) -> list[dict[str, Any]]:
    try:
        data = transport.get_json(
            f"https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page={limit}",
            timeout=60.0,
        )
    except Exception:  # noqa: BLE001  (no release list means the caller gets a clear error)
        return []
    return data if isinstance(data, list) else []


def start_decision_server(
    plan: RunPlan,
    config: argparse.Namespace,
    shell: Shell,
    transport: Transport,
    log: RunLog,
) -> bool:
    """d1-2B answers named enum/boolean questions; p90 needs Liquid's `/v1/systemone` for that."""
    work = Path(config.work_dir)
    if config.decision_cmd:
        log.write(
            f"[decision] starting a supplied decision server: {config.decision_cmd}"
        )
        shell.popen(
            ["bash", "-lc", config.decision_cmd], log_path=work / "decision-server.log"
        )
    else:
        log.write(
            "[decision] any selected skill ships a decision model, so a d1-2B server is required. "
            "Stock llama.cpp has no /v1/systemone; pass --decision-cmd with Liquid's build or none of "
            "these skills can certify on this VM."
        )
        return False
    if not wait_for_ready(transport, f"{plan.decision_url}/health", config.server_wait):
        log.write(
            f"[decision] no answer at {plan.decision_url} within {config.server_wait}s"
        )
        return False
    return True


def bootstrap_repo(
    plan: RunPlan, config: argparse.Namespace, shell: Shell, log: RunLog
) -> bool:
    root = Path(config.remote_repo)
    if (root / ".git").is_dir():
        log.write(f"[bootstrap] reusing the checkout at {root}")
    else:
        log.write(
            f"[bootstrap] cloning {plan.repo_url} ref={plan.repo_ref or '<default>'}"
        )
        root.parent.mkdir(parents=True, exist_ok=True)
        res = shell.run(
            clone_argv(
                plan.repo_url, plan.repo_ref, root, os.environ.get("P90_GITHUB_TOKEN")
            ),
            timeout=1800,
        )
        if not res.ok:
            log.write(
                "[bootstrap] clone failed (exit "
                f"{res.returncode}): {_tail(redact(res.stderr, os.environ.get('P90_GITHUB_TOKEN')))}"
            )
            return False
        if is_git_sha(plan.repo_ref):
            res = shell.run(checkout_sha_argv(root, plan.repo_ref), timeout=600)
            if not res.ok:
                log.write(
                    f"[bootstrap] cannot fetch commit {plan.repo_ref}: {_tail(res.stderr)}"
                )
                return False
            res = shell.run(
                ["git", "-C", str(root), "checkout", "--detach", plan.repo_ref],
                timeout=120,
            )
            if not res.ok:
                log.write(
                    f"[bootstrap] cannot check out {plan.repo_ref}: {_tail(res.stderr)}"
                )
                return False
    res = shell.run(["git", "-C", str(root), "rev-parse", "HEAD"], timeout=60)
    head = res.stdout.strip() if res.ok else ""
    if head:
        log.write(f"[bootstrap] HEAD {head}")
        if plan.git_sha and head != plan.git_sha:
            log.write(
                f"[bootstrap] HEAD {head[:12]} differs from the plan's {plan.git_sha[:12]}; "
                "the skill hashes below are what actually gate this run"
            )
    if not (root / "src" / "p90").is_dir():
        log.write(f"[bootstrap] {root} has no src/p90; wrong ref?")
        return False
    return True


def run_one_skill(
    plan: RunPlan,
    config: argparse.Namespace,
    shell: Shell,
    log: RunLog,
    item: SkillPlan,
    index: int,
    total: int,
) -> SkillRun:
    root = Path(config.remote_repo)
    run = SkillRun(skill_id=item.skill_id, skill=item)
    before = result_snapshot(root, item.skill_id)
    env = p90_env(root, plan)
    limit = config.skill_timeout

    log.write(
        f"[{index}/{total}] {item.skill_id}: eval (mode both, heldout, seeds {plan.seeds})"
    )
    res = shell.run(eval_argv(plan, item.skill_id), cwd=root, env=env, timeout=limit)
    run.eval_rc = res.returncode
    for line in res.stdout.splitlines():
        if (
            line.startswith("SUMMARY [")
            or line.startswith("REFUSING")
            or line.startswith("Saved evidence")
        ):
            log.write(f"    {line}")
    if not res.ok:
        run.notes.append(
            f"eval exit {res.returncode}: {_tail(res.stderr or res.stdout, 600)}"
        )
        log.write(
            f"    eval exit {res.returncode}: {_tail(res.stderr or res.stdout, 600)}"
        )
    for name in (
        "heldout_bare.json",
        "heldout_distilled.json",
        "heldout_bare_schema.json",
    ):
        path = root / "results" / item.skill_id / name
        if not path.is_file():
            continue
        if before.get(name) == sha256_file(path):
            continue
        run.eval_summary[name] = read_summary(path)

    if res.ok:
        log.write(f"[{index}/{total}] {item.skill_id}: certify --write-cert")
        res = shell.run(certify_argv(item.skill_id), cwd=root, env=env, timeout=limit)
        run.cert_rc = res.returncode
        for line in res.stdout.splitlines():
            if (
                line.startswith("Result:")
                or line.startswith("A/B:")
                or line.startswith("  - ")
            ):
                log.write(f"    {line}")
        cert_path = root / "results" / item.skill_id / "p90-cert.json"
        if cert_path.is_file():
            run.cert = read_cert(cert_path)
        if not run.certified and res.returncode != 0:
            run.notes.append(
                f"certify exit {res.returncode}: {_tail(res.stderr or res.stdout, 600)}"
            )
    else:
        run.notes.append(
            "certify skipped: this run's eval did not pass, so a certificate would rest on older evidence"
        )

    for path in collect_generated(root, item.skill_id, before):
        run.files[path.name] = path.read_bytes()
    fresh_evidence = {"heldout_bare.json", "heldout_distilled.json"} & set(run.files)
    if run.files and not fresh_evidence:
        run.files.pop("p90-cert.json", None)
        run.notes.append(
            "dropped p90-cert.json: no held-out evidence was regenerated by this run"
        )
    if not run.files:
        run.notes.append(
            "no result file changed during this run; nothing to pack for this skill"
        )
    log.write(
        f"[{index}/{total}] {item.skill_id}: {run.status} "
        f"({len(run.files)} file(s), {sum(len(v) for v in run.files.values())} bytes)"
    )
    return run


def run_certification(
    config: argparse.Namespace, shell: Shell, transport: Transport
) -> int:
    out_dir = Path(config.out_dir)
    log = RunLog(out_dir / "run.log")
    root = Path(config.remote_repo)
    log.write(
        f"p90 colab certification run {utc_now()} on {platform.platform()} python {platform.python_version()}"
    )
    if config.gpu:
        log.write(f"[preflight] requested GPU {config.gpu}")
    if Path("/usr/bin/nvidia-smi").exists() or shutil.which("nvidia-smi"):
        res = shell.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader",
            ],
            timeout=60,
        )
        if res.ok and res.stdout.strip():
            log.write(f"[preflight] {res.stdout.strip()}")

    plan: RunPlan = config.plan
    if not config.skip_bootstrap:
        if not bootstrap_repo(plan, config, shell, log):
            return 2
    drift = plan_drift(plan, root)
    if drift:
        if not config.allow_hash_drift:
            log.write(
                "[gate] REFUSING: the checkout does not reproduce the frozen plan"
            )
            for line in drift:
                log.write(f"  - {line}")
            log.write(
                "  FIX: push the branch, pass the right --repo-ref, or rerun --prepare here."
            )
            return 2
        for line in drift:
            log.write(f"  WARNING (allowed by --allow-hash-drift): {line}")

    if not config.skip_server:
        if not start_server(plan, config, shell, transport, log):
            log.write("[serve] FAILED: no usable server, so no skill was certified")
            return 3

    runs: list[SkillRun] = []
    total = len(plan.skills)
    for item in plan.deferred:
        log.write(f"[defer] {item['id']}: {item['reason']}")
    workload = min(max(1, config.skill_concurrency), total)
    if workload > 1:
        log.write(
            f"[run] {total} skill(s), {workload} in parallel, each with --workers 1"
        )
        with ThreadPoolExecutor(max_workers=workload) as pool:
            futures = [
                pool.submit(run_one_skill, plan, config, shell, log, item, index, total)
                for index, item in enumerate(plan.skills, start=1)
            ]
            runs = [future.result() for future in futures]
    else:
        log.write(f"[run] {total} skill(s), one at a time, each with --workers 1")
        for index, item in enumerate(plan.skills, start=1):
            runs.append(run_one_skill(plan, config, shell, log, item, index, total))

    packed = [run for run in runs if run.files]
    if not packed:
        log.write("[pack] nothing new to pack; no archive written")
        return 4
    manifest = build_manifest(
        plan,
        packed,
        {
            "notes": [
                "heldout split, both modes, workers=1 per skill; bare baseline shares the sampling settings",
                "every file here was written by this run, and its SHA-256 is recorded above",
            ]
        },
    )
    data = build_archive(manifest, packed)
    archive = out_dir / f"p90-evidence-{stamp()}.tar.gz"
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_bytes(data)
    archive_sha = sha256_bytes(data)
    (out_dir / f"{archive.name}.sha256").write_text(
        f"{archive_sha}  {archive.name}\n", encoding="utf-8"
    )
    (out_dir / "colab-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    log.write("")
    log.write(f"ARCHIVE     {archive}")
    log.write(f"ARCHIVE-SHA {archive_sha}")
    log.write(
        f"SKILLS      {len(packed)} packed, {sum(r.certified for r in runs)} certified"
    )
    for run in runs:
        log.write(f"  {run.skill_id:<28} {run.status}")
    log.write("")
    log.write("IMPORT-BLOCK-BEGIN")
    for line in next_step_commands(archive, config):
        log.write(line)
    log.write("IMPORT-BLOCK-END")

    return 0 if all(run.packed_and_certified for run in runs) else 1


# --------------------------------------------------------------------------------------------------
# local modes
# --------------------------------------------------------------------------------------------------


def post_verify(target_root: Path, shell: Shell) -> int:
    env = p90_env(target_root)
    _say("[verify] p90 verify")
    res = shell.run(p90_argv(None, "verify"), cwd=target_root, env=env, timeout=3600)
    _say(_tail(res.stdout, 4000))
    if not res.ok:
        _say(f"[verify] p90 verify failed (exit {res.returncode}): {_tail(res.stderr)}")
        return 1
    _say("[verify] python3 -m unittest tests.test_evidence_replay")
    res = shell.run(
        [sys.executable, "-m", "unittest", "tests.test_evidence_replay"],
        cwd=target_root,
        env=env,
        timeout=3600,
    )
    _say(_tail(res.stderr or res.stdout, 4000))
    if not res.ok:
        _say(f"[verify] evidence replay failed (exit {res.returncode})")
        return 1
    _say("[verify] evidence installs cleanly and replays through the real checkers")
    return 0


def cmd_import(config: argparse.Namespace, shell: Shell) -> int:
    plan = config.plan
    report = import_archive(
        Path(config.archive),
        Path(config.target_root),
        plan=plan,
        force=config.force,
        sha256_sidecar=Path(config.sha256_file) if config.sha256_file else None,
        allow_hash_drift=config.allow_hash_drift,
    )
    for line in report.warnings:
        _say(f"WARNING   {line}")
    for line in report.errors:
        _say(f"ERROR {line}")
    for path in report.installed:
        _say(f"INSTALLED {path}")
    for path in report.identical:
        _say(f"IDENTICAL {path}")
    for path in report.conflicts:
        _say(f"CONFLICT  {path} differs from the archive (pass --force to replace it)")
    for skill in report.skills:
        if isinstance(skill, dict):
            _say(
                f"SKILL     {skill.get('id')}: {skill.get('status')} "
                f"certified={skill.get('certified')} files={len(skill.get('files') or [])}"
            )
    if not report.ok:
        _say(
            f"IMPORT FAILED: {len(report.errors)} error(s), {len(report.conflicts)} conflict(s); nothing else was written"
        )
        return 1
    _say(
        f"IMPORT OK: {len(report.installed)} installed, {len(report.identical)} already identical"
    )
    if config.post_verify:
        return post_verify(Path(config.target_root), shell)
    return 0


def cmd_prepare(config: argparse.Namespace) -> int:
    plan: RunPlan = config.plan
    text = json.dumps(plan.to_dict(), ensure_ascii=False, indent=2) + "\n"
    if config.prepare == "-":
        print(text, end="")
    else:
        path = Path(config.prepare)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        _say(f"wrote {path}")
    for line in describe_plan(plan, Path(config.repo_root)):
        _say(line)
    _say("")
    _say(
        "paste this once `colab` is signed in (the plan rides in --env so the VM needs no upload):"
    )
    _say("  " + colab_run_command(plan, config))
    _say("")
    _say("inspect the same plan without starting anything:")
    _say(f"  python3 {GENERATOR} --dry-run --plan {config.prepare}")
    return 0


def cmd_dry_run(config: argparse.Namespace) -> int:
    plan: RunPlan = config.plan
    _say("P90 Colab certification, dry run (no process started, no socket opened)")
    for line in describe_plan(plan, Path(config.repo_root)):
        _say(line)
    for line in describe_commands(plan, config, Path(config.repo_root)):
        _say(line)
    _say("")
    _say("blindness notes:")
    _say("  heldout split only, both modes, seeds >= 3, --workers 1 per skill")
    _say("  no dev evidence is read, written, or packed by this run")
    _say(
        "  only results/<skill>/<evidence>.json and colab-manifest.json enter the archive"
    )
    _say("")
    _say("run it for real with:")
    _say("  " + colab_run_command(plan, config))
    _say("")
    _say("then, once the archive is downloaded:")
    _say(
        f"  PYTHONPATH=src python3 {GENERATOR} --import p90-evidence-<stamp>.tar.gz --sha256-file <sidecar> --post-verify"
    )
    return 0


# --------------------------------------------------------------------------------------------------
# argument parsing and selection
# --------------------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=GENERATOR,
        description="Blind P90 certification on a Google Colab GPU, with verified evidence pull-back",
    )
    ap.add_argument(
        "--skills",
        nargs="+",
        default=None,
        help="Skill ids to certify (default: --all-ready)",
    )
    ap.add_argument(
        "--all-ready",
        action="store_true",
        help="Every skill with a frozen held-out split and no certificate",
    )
    ap.add_argument(
        "--include-certified",
        action="store_true",
        help="Also re-certify skills that already have a certificate",
    )

    ap.add_argument(
        "--repo-root",
        default=None,
        help="Local checkout (default: the checkout this script lives in)",
    )
    ap.add_argument("--repo-url", default=DEFAULT_REPO_URL, help="Repo the VM clones")
    ap.add_argument(
        "--repo-ref",
        default=None,
        help="Branch or tag the VM checks out (default: the default branch)",
    )
    ap.add_argument(
        "--remote-repo",
        default=DEFAULT_SSH_REPO,
        help=f"Where the VM keeps the checkout (default {DEFAULT_SSH_REPO})",
    )
    ap.add_argument(
        "--expect-git-sha",
        default=None,
        help="Refuse a plan whose local HEAD is not this commit",
    )

    ap.add_argument(
        "--seeds", type=int, default=MIN_SEEDS, help=f"Held-out seeds (>= {MIN_SEEDS})"
    )
    ap.add_argument(
        "--model", default=STUDENT_MODEL, help="Student GGUF as an ollama tag"
    )
    ap.add_argument("--backend", default="ollama", choices=["ollama", "llama-server"])
    ap.add_argument("--base-url", default=None, help="Override the student server URL")
    ap.add_argument(
        "--parallel",
        type=int,
        default=4,
        help="Server parallel slots (-np / OLLAMA_NUM_PARALLEL)",
    )
    ap.add_argument(
        "--skill-concurrency",
        type=int,
        default=1,
        help="Independent skills run at once (each still --workers 1)",
    )
    ap.add_argument(
        "--decision-model",
        default=None,
        choices=[DECISION_MODEL, "none"],
        help="Decision model (auto when a skill ships one)",
    )
    ap.add_argument("--decision-url", default=DECISION_BASE_URL)
    ap.add_argument(
        "--decision-cmd",
        default=None,
        help="Shell command that starts the d1-2B /v1/systemone server",
    )
    ap.add_argument(
        "--llama-binary",
        default=None,
        help="Existing llama-server binary (llama-server backend)",
    )

    ap.add_argument(
        "--gpu",
        default="T4",
        help="Colab accelerator for the printed colab run command",
    )
    ap.add_argument("--session", default="p90-cert", help="Colab session name")
    ap.add_argument(
        "--download-dir",
        default=None,
        help="Where to save the pulled archive (default <repo>/colab-evidence)",
    )
    ap.add_argument(
        "--out-dir",
        default=DEFAULT_OUT_DIR,
        help=f"Multiplexed output + archive dir (default {DEFAULT_OUT_DIR})",
    )
    ap.add_argument(
        "--work-dir",
        default=DEFAULT_WORK_DIR,
        help=f"Server and log workspace (default {DEFAULT_WORK_DIR})",
    )
    ap.add_argument(
        "--server-wait",
        type=float,
        default=900.0,
        help="Seconds to wait for a server to answer",
    )
    ap.add_argument(
        "--skill-timeout",
        type=float,
        default=7200.0,
        help="Seconds per eval or certify command",
    )
    ap.add_argument(
        "--skip-bootstrap",
        action="store_true",
        help="Reuse the checkout already at --remote-repo",
    )
    ap.add_argument(
        "--skip-server",
        action="store_true",
        help="Use a server that is already running",
    )
    ap.add_argument(
        "--allow-hash-drift",
        action="store_true",
        help="Run even when the checkout differs from the plan (not for certification)",
    )
    ap.add_argument("--plan", default=None, help="Plan JSON written by --prepare")
    ap.add_argument(
        "--dry-run", action="store_true", help="Print every command and start nothing"
    )
    ap.add_argument(
        "--prepare",
        default=None,
        help="Write the plan to this path (or - for stdout) and print the colab command",
    )
    ap.add_argument(
        "--import",
        dest="archive",
        default=None,
        help="Install a downloaded evidence archive",
    )
    ap.add_argument("--sha256-file", default=None, help="Sidecar SHA-256 for --import")
    ap.add_argument(
        "--target-root",
        default=None,
        help="Checkout that receives --import (default: the local repo)",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="--import: replace a result file that differs",
    )
    ap.add_argument(
        "--post-verify",
        action="store_true",
        help="--import: run p90 verify and the evidence replay after installing",
    )
    return ap


def resolve_root(config: argparse.Namespace) -> Path:
    if config.repo_root:
        return Path(config.repo_root).resolve()
    if config.target_root:
        return Path(config.target_root).resolve()
    found = repo_root_from_here()
    if found is not None:
        return found
    raise SystemExit("error: cannot find the Project 90 checkout; pass --repo-root")


def selected_skills(config: argparse.Namespace, root: Path) -> list[str]:
    if config.skills and config.all_ready:
        raise SystemExit("error: pass --skills or --all-ready, not both")
    if config.skills:
        known = set(skill_ids(root))
        unknown = [s for s in config.skills if s not in known]
        if unknown:
            raise SystemExit(
                f"error: unknown skill id(s) under {root / 'skills'}: {', '.join(unknown)}"
            )
        return list(dict.fromkeys(config.skills))
    if config.all_ready:
        ready = select_ready_skills(root, include_certified=config.include_certified)
        if not ready:
            raise SystemExit(
                "error: no ready skill (needs evals/heldout.jsonl with >= 10 cases and no certificate)"
            )
        return ready
    raise SystemExit("error: pass --skills ID... or --all-ready")


def load_plan_for_mode(config: argparse.Namespace) -> RunPlan | None:
    if config.plan and config.plan != "-":
        try:
            raw = json.loads(Path(config.plan).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SystemExit(f"error: cannot read the plan at {config.plan}: {exc}")
        return RunPlan.from_dict(raw)
    env_plan = os.environ.get("P90_COLAB_PLAN_B64")
    if env_plan:
        try:
            return decode_plan(env_plan)
        except ValueError as exc:
            raise SystemExit(f"error: P90_COLAB_PLAN_B64 is unusable: {exc}")
    return None


def resolve_plan(config: argparse.Namespace, root: Path) -> RunPlan:
    """Every mode except --import ends up with one plan, frozen here or verified here."""
    loaded = load_plan_for_mode(config)
    if loaded is not None:
        if (
            config.expect_git_sha
            and loaded.git_sha
            and loaded.git_sha != config.expect_git_sha
        ):
            raise SystemExit(
                f"error: the plan was frozen at {loaded.git_sha[:12]}, not --expect-git-sha {config.expect_git_sha[:12]}"
            )
        require_decision_server(loaded, config)
        return loaded
    if config.seeds < MIN_SEEDS:
        raise SystemExit(
            f"error: certification needs --seeds >= {MIN_SEEDS} (got {config.seeds})"
        )
    skills = selected_skills(config, root)
    base_url = config.base_url or (
        OLLAMA_BASE_URL if config.backend == "ollama" else LLAMA_BASE_URL
    )
    declared = [s for s in skills if manifest_of(root, s).get("decision_model")]
    if config.decision_model == "none":
        decision = None
    elif config.decision_model == DECISION_MODEL:
        decision = DECISION_MODEL
    else:
        decision = DECISION_MODEL if declared else None
    can_serve_decision = bool(config.decision_cmd or config.skip_server)
    deferred: list[dict[str, str]] = []
    if declared and not can_serve_decision:
        reason = (
            "ships a d1-2B decision_model, which needs Liquid's /v1/systemone server; "
            "pass --decision-cmd '<command>' to include it"
        )
        if not config.all_ready:
            raise SystemExit(f"error: {', '.join(declared)} {reason}")
        deferred = [{"id": skill, "reason": reason} for skill in declared]
        skills = [s for s in skills if s not in declared]
        decision = None
        if not skills:
            raise SystemExit(
                "error: every ready skill needs a decision server; pass --decision-cmd '<command>'"
            )
    plan = build_plan(
        root,
        skills,
        repo_url=config.repo_url,
        repo_ref=config.repo_ref,
        model=config.model,
        backend=config.backend,
        base_url=base_url,
        seeds=config.seeds,
        decision_model=decision,
        decision_url=config.decision_url,
        git_sha=plan_git_sha(root, config.repo_ref),
        deferred=deferred,
    )
    require_decision_server(plan, config)
    return plan


def require_decision_server(plan: RunPlan, config: argparse.Namespace) -> None:
    """Fail before spending GPU time when a decision model is needed but cannot be started."""
    if not plan.decision_model or config.skip_server or config.dry_run:
        return
    if not config.decision_cmd:
        raise SystemExit(
            "error: a selected skill ships a decision model, so this VM needs a d1-2B server with "
            "Liquid's /v1/systemone. Pass --decision-cmd '<command>'."
        )


def main(
    argv: Sequence[str] | None = None,
    *,
    shell: Shell | None = None,
    transport: Transport | None = None,
) -> int:
    config = build_parser().parse_args(list(argv) if argv is not None else None)
    shell = shell or Shell()
    transport = transport or Transport()

    if config.archive:
        config.target_root = config.target_root or str(resolve_root(config))
        config.plan = load_plan_for_mode(config)
        return cmd_import(config, shell)

    root = resolve_root(config)
    config.repo_root = str(root)
    try:
        config.plan = resolve_plan(config, root)
    except PlanError as exc:
        raise SystemExit(f"error: {exc}") from None
    if config.dry_run:
        return cmd_dry_run(config)
    if config.prepare:
        return cmd_prepare(config)
    if config.seeds < MIN_SEEDS:
        raise SystemExit(
            f"error: certification needs --seeds >= {MIN_SEEDS} (got {config.seeds})"
        )
    return run_certification(config, shell, transport)


if __name__ == "__main__":
    sys.exit(main())
