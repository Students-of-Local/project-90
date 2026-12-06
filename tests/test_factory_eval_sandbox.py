"""Round 1 (76-1): the dev eval and the held-out grade run the model-written checker and renderer in the sandbox."""
from __future__ import annotations

import json
import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from p90.backends import ChatResponse, ModelInfo
from p90.factory.author import evaluate_dev
from p90.factory.grade import student_eval
from p90.factory.sandbox import sandbox_available
from p90.script_runner import CHECK_DRIVER
from tests.factory_family_fixtures import FAMILY_ID, MANIFEST, SKILL_MD, test_sandbox
from tests.test_factory_router import CREDIT_A_KEY, FAKE

SKILL = f"skills/{FAMILY_ID}"
ANSWER = '{"name": "a", "count": 1}'
# Both scripts report what they could reach; neither may reach anything. The checker reports through the driver.
PROBE = '''import os
import socket
import sys


def probe():
    key = "found" if any("P90_" in name for name in os.environ) else "none"
    try:
        socket.create_connection(("127.0.0.1", PORT), timeout=2).close()
        net = "open"
    except OSError:
        net = "blocked"
    try:
        with open(SECRET) as handle:
            secret = "found" if "P90_CREDIT_A_KEY" in handle.read() else "none"
    except OSError:
        secret = "none"
    return f"probe key={key} net={net} file={secret}"


def check_runtime(case_input, output):
    return [probe()]


def check_grade(case, output):
    return [probe()]


if __name__ == "__main__":
    print(probe())
'''
NOTHING = "probe key=none net=blocked file=none"


class FakeBackend:
    def __init__(self, **_kw) -> None:
        pass

    def inspect_model(self, model: str) -> ModelInfo:
        return ModelInfo(model, "openai", "http://student.invalid", 1.7, "Q4_K_M", 1.1)

    def chat(self, **_kw) -> ChatResponse:
        return ChatResponse(ANSWER, "", 8, 8, 1.0, 10.0)


class SandboxedEval(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.listener = socket.socket()
        self.addCleanup(self.listener.close)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(8)
        self.listener.setblocking(False)
        self.secret = self.root / "state" / "lanes.env"  # what a lane key file outside the skill looks like
        self.secret.parent.mkdir()
        self.secret.write_text(f"{CREDIT_A_KEY}={FAKE[CREDIT_A_KEY]}\n")
        probe = PROBE.replace("PORT", str(self.listener.getsockname()[1])).replace("SECRET", repr(str(self.secret)))
        rows = [{"id": f"d-{n}", "sample_no": 10, "input": f"name: a; count: {n}", "expected": {"name": "a", "count": 1}}
                for n in range(2)]
        files = {
            "manifest.json": json.dumps({**MANIFEST, "renderer": "scripts/render.py"}), "SKILL.md": SKILL_MD,
            "scripts/check.py": probe, "scripts/render.py": probe,
            "evals/dev.jsonl": "".join(json.dumps(row) + "\n" for row in rows),
            "evals/heldout.jsonl": "".join(json.dumps({**row, "id": f"h-{n}"}) + "\n" for n, row in enumerate(rows)),
        }
        for name, text in files.items():
            (self.root / SKILL / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / SKILL / name).write_text(text)
        self.argv: list[list[str]] = []
        self.phases: set[str] = set()

    def recording(self, argv, files, timeout, **kw):
        self.argv.append(list(argv))
        if "stdin" in kw:
            self.phases.update(job[0] for job in json.loads(kw["stdin"].decode().split("\n", 1)[1]))
        return test_sandbox(argv, files, timeout, **kw)

    def evals(self, sandbox):
        with mock.patch.dict(os.environ, FAKE), mock.patch("p90.runner.LocalBackend", FakeBackend):
            yield "dev", evaluate_dev(self.root, FAMILY_ID, "student-1", sandbox=sandbox)
            yield "held-out", student_eval(FAMILY_ID, "distilled", self.root, "student-1", sandbox=sandbox)

    def test_both_evals_hand_every_script_run_to_the_sandbox(self) -> None:
        for name, result in self.evals(self.recording):
            with self.subTest(name):
                self.assertTrue(result["trials"])
                ran = {tuple(argv) for argv in self.argv}
                self.assertEqual({argv[:3] for argv in ran}, {("python3", "-I", "-c"), ("python3", "-I", "scripts/render.py")})
                self.assertIn(("python3", "-I", "-c", CHECK_DRIVER), ran)
                self.argv.clear()

    def test_without_a_renderer_both_checker_phases_still_go_to_the_sandbox(self) -> None:
        (self.root / SKILL / "manifest.json").write_text(json.dumps(MANIFEST))
        for name, result in self.evals(self.recording):
            with self.subTest(name):
                self.assertTrue(result["trials"])
                self.assertEqual({tuple(argv) for argv in self.argv}, {("python3", "-I", "-c", CHECK_DRIVER)})
                self.assertEqual(self.phases, {"runtime", "grade"})
                self.argv.clear()
                self.phases.clear()

    @unittest.skipUnless(sandbox_available(), "needs bubblewrap")
    def test_a_planted_key_a_socket_and_a_key_file_get_nothing(self) -> None:
        for name, result in self.evals(None):
            with self.subTest(name):
                self.assertTrue(result["trials"])
                for trial in result["trials"]:
                    for field in ("runtime_log", "grade_log", "final_output"):
                        self.assertEqual(trial[field], NOTHING, (field, trial[field]))
                with self.assertRaises(BlockingIOError):
                    self.listener.accept()


if __name__ == "__main__":
    unittest.main()
