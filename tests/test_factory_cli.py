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
from p90.factory.ledger import STATE_ENV
from tests.test_factory_queue import QueueHarness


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
        module.run = lambda ctx: seen.append((ctx.stage, ctx.seeds))
        with mock.patch.dict(sys.modules, {"fake_runner": module}):
            code, out, _ = self.run_cli("resume", "--runner", "fake_runner:run")
        self.assertEqual((code, len(seen), seen[0]), (0, 6, ("spec", (3, 4))))
        self.assertIn("pr", out)
        code, out, _ = self.run_cli("status", "--json")
        self.assertEqual(json.loads(out)[0]["stage"], "pr")

    def test_refusals_exit_nonzero_with_a_reason(self) -> None:
        self.assertEqual(self.run_cli("resume")[0], 2)
        self.run_cli("add", "f1")
        code, _, err = self.run_cli("add", "f1")
        self.assertEqual((code, "already queued" in err), (1, True))


if __name__ == "__main__":
    unittest.main()
