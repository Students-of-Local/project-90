"""The `p90 factory` commands against a scratch repository."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import types
import unittest
from unittest import mock

from p90.cli import main
from p90.factory.lanes import ConfigError
from p90.factory.ledger import STATE_ENV
from p90.factory.credits import ADMIN_ENV, URL_ENV
from tests.test_factory_queue import QueueHarness, grade, write_cases
from tests.test_webhook import _RecordingServer


class FactoryCliCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        os.environ[STATE_ENV] = str(self.state)
        patcher = mock.patch("p90.factory.queue.repo_root", return_value=self.repo)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["factory", *argv])
        return code, out.getvalue(), err.getvalue()

    def test_add_resume_and_status(self) -> None:
        self.assertEqual(self.run_cli("add", "f1", "--seeds", "3,4")[0], 0)
        seen: list = []
        module = types.ModuleType("fake_runner")
        module.run = lambda ctx: (write_cases(ctx), seen.append((ctx.stage, ctx.seeds)))
        module.grade = grade
        with mock.patch.dict(sys.modules, {"fake_runner": module}):
            code, out, _ = self.run_cli("resume", "--runner", "fake_runner:run")
            self.assertEqual((code, self.family()["parked_reason"]), (0, "no held-out grader is set"))
            code, out, _ = self.run_cli("resume", "--runner", "fake_runner:run", "--grader", "fake_runner:grade")
        self.assertEqual((code, [stage for stage, _ in seen], seen[0][1]), (0, ["spec", "generator", "dev_eval", "certified", "pr"], (3, 4)))
        self.assertIn("pr", out)
        code, out, _ = self.run_cli("status", "--json")
        self.assertEqual(json.loads(out)[0]["stage"], "pr")

    def test_bad_runner_or_lanes_config_exits_2_and_status_needs_no_lanes(self) -> None:
        """A2-r1 #45 F8."""
        self.run_cli("add", "f1")
        for runner in ("p90_no_such_module:run", "json:no_such_function"):
            code, _, err = self.run_cli("resume", "--runner", runner)
            self.assertEqual((code, "cannot load runner" in err), (2, True))
            code, _, err = self.run_cli("resume", "--runner", "json:dumps", "--grader", runner)
            self.assertEqual((code, "cannot load grader" in err), (2, True))
        with mock.patch("p90.factory.queue.load_lanes", side_effect=ConfigError("Bad lanes config")):
            code, out, _ = self.run_cli("status")
            self.assertEqual((code, "f1" in out), (0, True))
            code, _, err = self.run_cli("resume", "--runner", "json:dumps")
            self.assertEqual((code, "Bad lanes config" in err), (2, True))

    def test_resume_loop_carries_every_family_to_the_end(self) -> None:
        for family in ("f1", "f2"):
            self.run_cli("add", family)
        module = types.ModuleType("fake_runner")
        module.run, module.grade = write_cases, grade
        with mock.patch.dict(sys.modules, {"fake_runner": module}):
            code, out, _ = self.run_cli("resume", "--runner", "fake_runner:run", "--grader", "fake_runner:grade", "--loop")
        self.assertEqual((code, out.count(" pr ")), (0, 2))

    def test_resume_posts_the_credits_while_it_runs(self) -> None:
        """A2-r1 #46 F2."""
        self.run_cli("add", "f1")
        module = types.ModuleType("fake_runner")
        module.run = write_cases
        with _RecordingServer() as hub, mock.patch.dict(sys.modules, {"fake_runner": module}):
            os.environ.update({ADMIN_ENV: "fixture-admin-not-real", URL_ENV: hub.url})
            self.assertEqual(self.run_cli("resume", "--runner", "fake_runner:run")[0], 0)
        [post] = [r for r in hub.requests if "as_of_utc" in r["body"]]
        self.assertEqual((post["auth"], sum(post["body"]["queue"].values())), ("Bearer fixture-admin-not-real", 1))

    def test_refusals_exit_nonzero_with_a_reason(self) -> None:
        self.assertEqual(self.run_cli("resume")[0], 2)
        self.run_cli("add", "f1")
        code, _, err = self.run_cli("add", "f1")
        self.assertEqual((code, "already queued" in err), (1, True))


if __name__ == "__main__":
    unittest.main()
