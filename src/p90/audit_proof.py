"""Reuse complete main-push audits only in the GitHub merge-ref matrix.

The workflow authenticates the artifact's repository, event, conclusion and SHA.
This module checks its contents against the first parent, then matches each skill
individually. A single incomplete receipt disables reuse for the entire matrix.
Certification, local runs and the underlying honesty auditor never use receipts.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

SHARDS = 16
LIMIT = 1 << 20
REPO = "students-of-local/project-90"
# The audit loads the entire skill, the auditor, its configuration and the
# runner. Changes outside this narrow list of outputs/tests invalidate all.
OUTPUTS = {"README.md", "docs/SCOREBOARD.md", "site/catalog.json", "site/index.html", "site/status.json"}


def _git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root, timeout=15)


def _require(ok: bool) -> None:
    if not ok:
        raise ValueError("audit evidence does not match checkout")


def _runtime() -> str:
    info = [sys.version, sys.platform, platform.machine(), platform.libc_ver(),
            hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
            os.environ.get("ImageOS"), os.environ.get("ImageVersion"),
            sys.get_int_max_str_digits(), sys.flags.optimize, sys.flags.utf8_mode]
    return hashlib.sha256(json.dumps(info).encode()).hexdigest()


@dataclass(frozen=True)
class Snapshot:
    sha: str
    shared: str
    skills: dict[str, str]

    def receipt(self, index: int) -> bytes:
        data = dict(version=1, sha=self.sha, repository=REPO, shard=index, count=SHARDS,
                    shared=self.shared, passed=True, mode="exhaustive",
                    skills={k: self.skills[k] for k in sorted(self.skills)[index::SHARDS]})
        return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _snapshot(root: Path, sha: str, *, checkout: bool = False) -> Snapshot:
    _require(bool(re.fullmatch("[0-9a-f]{40}", sha)))
    shared = hashlib.sha256(_runtime().encode())
    grouped = {}
    ids = set()
    for record in _git(root, "ls-tree", "-rz", sha).split(b"\0"):
        if not record:
            continue
        meta, path = record.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        _require(kind == "blob" and mode in ("100644", "100755"))
        if checkout and path.startswith(("skills/", "src/", "config/")):
            # Check actual bytes too, including filtered and assume-unchanged files.
            file = root / path
            _require(file.is_file() and file.resolve() == file.absolute())
            data = file.read_bytes()
            blob = b"blob %d\0" % len(data) + data
            _require(hashlib.sha1(blob, usedforsecurity=False).hexdigest() == oid)
        if path.startswith("skills/") and path.count("/") >= 2:
            _, sid, relative = path.split("/", 2)
            grouped.setdefault(sid, hashlib.sha256()).update(record + b"\0")
            if relative == "manifest.json" and not sid.startswith("_"):
                ids.add(sid)
        elif path not in OUTPUTS and not path.startswith(("results/", "tests/skills/")):
            shared.update(record + b"\0")
    for other in sorted(grouped.keys() - ids):
        shared.update(grouped[other].digest())
    _require(bool(ids))
    return Snapshot(sha, shared.hexdigest(), {k: grouped[k].hexdigest() for k in ids})


def _checkout(root: Path) -> Snapshot:
    head = _git(root, "rev-parse", "HEAD").decode().strip()
    _require(head == os.environ["GITHUB_SHA"])
    _require(not _git(root, "status", "--porcelain", "--untracked-files=all"))
    # Ignored skill files also reach the recursive scanner.
    _require(not _git(root, "ls-files", "--others", "--", "skills", "config"))
    return _snapshot(root, head, checkout=True)


def _directory(root: Path, name: str) -> Path:
    path = Path(os.environ[name])
    _require(path.is_absolute() and path.resolve() == path and not path.is_relative_to(root.resolve()))
    return path


def enabled(args) -> bool:
    return (bool(os.environ.get("P90_BASE_PROOF_DIR") or os.environ.get("P90_PROOF_OUT_DIR")) and
            os.environ.get("GITHUB_ACTIONS") == "true" and
            os.environ.get("GITHUB_REPOSITORY", "").lower() == REPO and
            args.shard_count == SHARDS and not args.skills and not args.json and
            args.max_cases is None and args.seed is None and getattr(args, "workers", 4) == 4)


def _portable(skill: Path) -> bool:
    # External packages and native toolchains are outside the Python identity.
    manifest = json.loads((skill / "manifest.json").read_bytes())
    if not isinstance(manifest, dict) or manifest.get("runtime_deps"):
        return False
    for name in ("checker", "renderer"):
        script = manifest.get(name)
        if script is not None and (not isinstance(script, str) or not script.endswith(".py")):
            return False
    return all(p.suffix == ".py" for p in (skill / "scripts").rglob("*") if p.is_file())


def reuse(root: Path, args, targets: list[str]) -> set[str]:
    if not (os.environ.get("P90_BASE_PROOF_DIR") and enabled(args) and
            os.environ.get("GITHUB_EVENT_NAME") == "pull_request" and
            re.fullmatch(r"refs/pull/[0-9]+/merge", os.environ.get("GITHUB_REF", ""))):
        return set()
    try:
        folder = _directory(root, "P90_BASE_PROOF_DIR")
        current = _checkout(root)
        base = os.environ["P90_BASE_SHA"]
        parents = _git(root, "rev-list", "--parents", "-1", "HEAD").decode().split()
        _require(len(parents) == 3 and parents[1] == base)
        prior = _snapshot(root, base)
        _require(current.shared == prior.shared and sorted(current.skills) == sorted(targets))
        # Only the workflow authenticates the source. Require a complete set in
        # one format, binding every digest to the canonical first-parent bytes.
        names = {p.name for p in folder.iterdir()}
        hashed = names == {f"audit-{i}.sha256" for i in range(SHARDS)}
        if not hashed:
            _require(names == {f"audit-{i}.json" for i in range(SHARDS)})
        for index in range(SHARDS):
            expected = prior.receipt(index)
            _require(len(expected) <= LIMIT)
            if hashed:
                expected = hashlib.sha256(expected).hexdigest().encode("ascii")
            path = folder / (f"audit-{index}.sha256" if hashed else f"audit-{index}.json")
            _require(path.is_file() and not path.is_symlink() and path.stat().st_size == len(expected))
            _require(path.read_bytes() == expected)
        return {sid for sid in targets if current.skills[sid] == prior.skills.get(sid)
                and _portable(root / "skills" / sid)}
    except (KeyError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        print("Base audit evidence unavailable or inconsistent. Running the full shard.", file=sys.stderr)
        return set()


def produce(root: Path, args, reports) -> None:
    """Only a full, successful main shard can write a receipt."""
    if not (os.environ.get("P90_PROOF_OUT_DIR") and enabled(args) and
            os.environ.get("GITHUB_EVENT_NAME") == "push" and os.environ.get("GITHUB_REF") == "refs/heads/main"):
        return
    try:
        snapshot = _checkout(root)
        _require([r.skill_id for r in reports] == sorted(snapshot.skills)[args.shard_index::SHARDS])
        # Even a grandfathered renderer with a skipped probe must run live next time.
        _require(all(r.passed and not r.findings and r.mode == "exhaustive" and r.seed is None
                     and r.probes_run > 0 and r.cases_checked > 0 for r in reports))
        folder = _directory(root, "P90_PROOF_OUT_DIR")
        folder.mkdir(parents=True, exist_ok=True)
        raw = snapshot.receipt(args.shard_index)
        _require(len(raw) <= LIMIT)
        with (folder / f"audit-{args.shard_index}.json").open("xb") as output:
            output.write(raw)
    except (KeyError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        print("Audit receipt unavailable. Downstream audits must run live.", file=sys.stderr)
