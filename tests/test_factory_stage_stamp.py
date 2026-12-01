"""Every stage commit names the factory commit it ran on (`P90-Factory`), and `p90 factory status` shows it."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
from pathlib import Path
from unittest import mock

import p90.factory.queue as queue_module
from p90.cli import main
from p90.factory.ledger import STATE_ENV
from p90.factory.queue import FACTORY_COMMIT, code_commit
from tests.test_factory_queue import QueueHarness, stage_file, write_cases
from tests.test_factory_rewind import until

STAMP = "1234567890abcdef1234567890abcdef12345678"


def build(ctx) -> None:
    stage_file(ctx, ctx.stage)
    write_cases(ctx)


class StageStampCase(QueueHarness):
    def trailers(self, ref: str) -> list[tuple[str, str]]:
        """(P90-Stage, P90-Factory) of every commit on `ref` that has a P90-Stage trailer, newest first."""
        fmt = "%(trailers:key=P90-Stage,valueonly)%x09%(trailers:key=P90-Factory,valueonly)%x00"
        out = self.git(self.repo, "log", f"--format={fmt}", ref)
        found = [tuple(part.strip() for part in entry.split("\t")) for entry in out.split("\0") if entry.strip()]
        return [entry for entry in found if entry[0]]

    def test_a1_every_stage_commit_names_the_running_factory(self) -> None:
        self.assertTrue(FACTORY_COMMIT == "unknown" or re.fullmatch(r"[0-9a-f]{40}", FACTORY_COMMIT))
        self.assertEqual(FACTORY_COMMIT, code_commit(Path(queue_module.__file__).resolve().parent))
        self.assertEqual(self.queue.factory_commit, queue_module.FACTORY_COMMIT)  # the harness sets it
        self.queue.add("f1")
        self.queue.resume(build)
        stages = self.trailers("factory/family-f1")
        self.assertEqual([s for s, _ in stages], ["pr", "certified", "heldout", "dev_eval", "generator", "spec", "claimed"])
        self.assertEqual({f for _, f in stages}, {queue_module.FACTORY_COMMIT})
        self.queue.factory_commit = STAMP
        self.queue.add("f2")
        self.queue.resume(build)
        self.assertEqual({f for _, f in self.trailers("factory/family-f2")}, {STAMP})
        body = self.git(self.repo, "log", "-1", "--format=%B", "factory/family-f2")
        # STAMP is not in this repository, so the factory floor holds f2 at dev_eval.
        self.assertTrue(body.endswith(f"P90-Stage: dev_eval\nP90-Factory: {STAMP}"), body)

    def test_a2_a_checkout_dirty_under_src_is_unknown(self) -> None:
        code = self.root / "code"
        (code / "src" / "p90").mkdir(parents=True)
        self.git(self.root, "init", "-q", str(code))
        (code / "src" / "p90" / "queue.py").write_text("one\n")
        (code / "README.md").write_text("read me\n")
        self.git(code, "add", "-A")
        self.git(code, "commit", "-q", "-m", "code")
        head = self.git(code, "rev-parse", "HEAD")
        inside = code / "src" / "p90"
        self.assertEqual(code_commit(inside), head)
        (code / "README.md").write_text("changed outside src\n")
        (inside / "new.py").write_text("untracked\n")
        self.assertEqual(code_commit(inside), head)  # only tracked files under src/ count
        (inside / "queue.py").write_text("two\n")
        self.assertEqual(code_commit(inside), "unknown")
        self.git(code, "add", "src")
        self.assertEqual(code_commit(inside), "unknown")  # staged counts too
        self.assertEqual(code_commit(self.root / "state"), "unknown")  # not a git checkout
        self.queue.factory_commit = code_commit(inside)
        self.queue.add("f1")
        self.assertEqual(self.trailers("factory/family-f1"), [("claimed", "unknown")])

    def test_a3_a_rewind_claim_commit_carries_the_factory(self) -> None:
        self.queue.add("f1")
        self.queue.resume(build, gate=until(4))
        self.assertEqual(self.family()["stage"], "dev_eval")
        self.queue.factory_commit = STAMP
        commit = self.queue.rewind("f1", "built on an older factory")
        self.assertEqual(self.trailers(commit)[0], ("claimed", STAMP))


class StatusFactoryCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        os.environ[STATE_ENV] = str(self.state)
        patcher = mock.patch("p90.factory.queue.repo_root", return_value=self.repo)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_cli(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(["factory", *argv])
        return code, out.getvalue()

    def test_a4_status_shows_the_short_factory_commit_per_family(self) -> None:
        for family_id, stamp in (("f1", STAMP), ("f2", "unknown"), ("f3", STAMP), ("f4", STAMP)):
            self.queue.factory_commit = stamp
            self.queue.add(family_id)
        bare = subprocess.run(  # a stage commit made before the stamp existed
            ["git", "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "factory(f3): claimed\n\nP90-Stage: claimed"],
            cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()
        self.queue._update("f3", last_commit=bare)
        self.queue._update("f4", last_commit="0" * 40)  # not in the repository: one git call per row instead
        code, out = self.run_cli("status")
        lines = out.splitlines()
        header = next(line for line in lines if line.startswith("FAMILY"))
        self.assertIn(" FACTORY ", header)
        column = header.index("FACTORY")
        shown = {line.split()[0]: line[column:].split()[0] for line in lines if line[:2] in ("f1", "f2", "f3", "f4")}
        self.assertEqual((code, shown), (0, {"f1": STAMP[:12], "f2": "unknown", "f3": "-", "f4": "-"}))
        code, out = self.run_cli("status", "--json")
        self.assertEqual({row["id"]: row["factory_commit"] for row in json.loads(out)},
                         {"f1": STAMP, "f2": "unknown", "f3": "", "f4": ""})
