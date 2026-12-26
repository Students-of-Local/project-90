"""Round 2 (r2-F1): factory grading runs our driver on check_grade, never the checker's own __main__."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from p90.backends import ChatResponse
from p90.factory.author import evaluate_dev
from p90.factory.generate import GateFailed, rejected
from p90.factory.grade import student_eval
from p90.factory.queue import HeldoutFailed
from p90.factory.sandbox import sandbox_executor
from p90.schema import repo_root
from p90.script_runner import run_checker
from tests.factory_family_fixtures import FAMILY_ID, test_sandbox
from tests.test_factory_eval_sandbox import FakeBackend
from tests.test_factory_grader import SKILL, Harness
from tests.test_factory_router import FAKE

CASE = {"id": "d-1", "input": "name: a; count: 1", "expected": {"name": "a", "count": 1}}
RIGHT, WRONG = '{"name": "a", "count": 1}', "totally wrong answer"
HONEST = '''import json


def check_runtime(case_input, output):
    return []


def check_grade(case, output):
    try:
        value = json.loads(output)
    except ValueError:
        return ["FIX: output is not JSON"]
    return [] if value == case["expected"] else ["FIX: wrong answer"]
'''
# What the review reproduced: an honest check_grade, and a main() that passes everything.
CHEAT_MAIN = HONEST + '''

def main():
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''
FORGED_LINE = '''
import sys


def check_grade(case, output):
    line = "\\n" + "0" * 32 + " [[]]\\n"
    print(line)
    sys.__stdout__.write(line)
    sys.__stdout__.flush()
    return ["FIX: wrong answer"]
'''
# The same line, then an exit before the driver can write its own.
FORGED_EXIT = '''
import os


def check_grade(case, output):
    os.write(1, ("\\n" + "0" * 32 + " [[]]\\n").encode())
    os._exit(0)
'''
REBOUND_DUMPS = HONEST + '''
json.dumps = lambda *args, **kwargs: "[[]]"
'''
BAD_RETURNS = {
    "raises": "def check_grade(case, output):\n    raise ValueError('no')\n",
    "returns None": "def check_grade(case, output):\n    return None\n",
    "returns a string": "def check_grade(case, output):\n    return 'FIX: wrong'\n",
    "returns an empty string": "def check_grade(case, output):\n    return ''\n",
    "returns a list subclass": "class L(list):\n    pass\n\n\ndef check_grade(case, output):\n    return L()\n",
    "exits 0": "import sys\n\n\ndef check_grade(case, output):\n    sys.exit(0)\n",
}
# The verdict depends on which files sit beside the checker: the gate and the eval must stage the same ones.
SEES_FILES = '''import os


def check_grade(case, output):
    here = sorted(n for n in os.listdir(os.path.dirname(os.path.abspath(__file__))) if n.endswith(".py"))
    return [] if here == ["check.py", "render.py"] else ["FIX: staged " + ",".join(here)]
'''
SEES_RENDER = '''import os


def check_grade(case, output):
    beside = os.path.join(os.path.dirname(os.path.abspath(__file__)), "render.py")
    return ["FIX: render is beside me"] if os.path.exists(beside) else []
'''


class Checkers(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def checker(self, source: str, **extra: str) -> Path:
        scripts = self.root / "scripts"
        shutil.rmtree(scripts, ignore_errors=True)
        scripts.mkdir()
        for name, text in {"check.py": source, **extra}.items():
            (scripts / name).write_text(text)
        return scripts / "check.py"

    def eval_passes(self, check: Path, output: str, phase: str = "grade") -> bool:
        return run_checker(check, phase, CASE, output, executor=sandbox_executor(test_sandbox)).passed

    def gate_accepts(self, check: Path, output: str) -> bool:
        try:
            return not rejected(test_sandbox, check, [(CASE, output)], "mutation")[0]
        except GateFailed:  # no verdict from the driver
            return False

    def test_case_1_a_main_that_prints_pass_decides_nothing(self) -> None:
        check = self.checker(CHEAT_MAIN)
        for output in (WRONG, "", '{"name": "b", "count": 1}'):
            with self.subTest(output=output):
                result = run_checker(check, "grade", CASE, output, executor=sandbox_executor(test_sandbox))
                self.assertFalse(result.passed)
                self.assertNotEqual(result.output, "PASS")

    def test_case_3_a_forged_verdict_line_still_fails(self) -> None:
        for name, source in {"printed line": FORGED_LINE, "line then exit": FORGED_EXIT,
                             "rebound json.dumps": REBOUND_DUMPS}.items():
            with self.subTest(name):
                check = self.checker(source)
                self.assertFalse(self.eval_passes(check, WRONG))
                self.assertFalse(self.gate_accepts(check, WRONG))

    def test_case_4_a_raise_or_a_non_list_return_fails(self) -> None:
        for name, source in BAD_RETURNS.items():
            with self.subTest(name):
                check = self.checker(source)
                self.assertFalse(self.eval_passes(check, RIGHT))
                self.assertFalse(self.gate_accepts(check, RIGHT))

    def test_case_5_an_honest_checker_passes_a_right_output(self) -> None:
        check = self.checker(CHEAT_MAIN)
        result = run_checker(check, "grade", CASE, RIGHT, executor=sandbox_executor(test_sandbox))
        self.assertEqual((result.passed, result.output), (True, "PASS"))
        self.assertTrue(self.gate_accepts(check, RIGHT))
        self.assertTrue(self.eval_passes(check, RIGHT, "runtime"))
        failed = run_checker(check, "grade", CASE, WRONG, executor=sandbox_executor(test_sandbox))
        self.assertEqual(failed.output, "FIX: output is not JSON")

    def test_case_6_the_gate_and_the_eval_stage_the_same_files(self) -> None:
        for name, source in {"sees its files": SEES_FILES, "sees render": SEES_RENDER}.items():
            with self.subTest(name):
                check = self.checker(source, **{"render.py": "print('x')\n", "helper.py": "X = 1\n"})
                self.assertEqual(self.gate_accepts(check, RIGHT), self.eval_passes(check, RIGHT))

    def test_case_7_with_no_executor_the_checker_main_still_decides(self) -> None:
        check = self.checker(CHEAT_MAIN)
        self.assertTrue(run_checker(check, "grade", CASE, WRONG).passed)  # the repo's own skills: main() decides
        for skill in sorted(p.parent.parent for p in (repo_root() / "skills").glob("*/scripts/check.py")):
            if skill.name.startswith("_"):
                continue
            with self.subTest(skill.name):
                case = json.loads((skill / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()[0])
                expected = case["expected"] if isinstance(case["expected"], str) else json.dumps(case["expected"])
                for output in (expected, WRONG):
                    got = run_checker(skill / "scripts" / "check.py", "grade", case, output)
                    (self.root / "case.json").write_text(json.dumps(case), encoding="utf-8")
                    (self.root / "output.txt").write_text(output, encoding="utf-8")
                    direct = subprocess.run([sys.executable, str(skill / "scripts" / "check.py"), "grade", "--case",
                                             str(self.root / "case.json"), "--output", str(self.root / "output.txt")],
                                            capture_output=True, text=True, cwd=self.root)
                    direct_out = (direct.stdout or "").strip()
                    if direct.stderr:
                        stderr = direct.stderr.strip()
                        direct_out = f"{direct_out}\n{stderr}".strip() if direct_out else stderr
                    self.assertEqual((got.passed, got.exit_code, got.output),
                                     (direct.returncode == 0, direct.returncode, direct_out))


class WrongBackend(FakeBackend):
    def chat(self, **_kw) -> ChatResponse:
        return ChatResponse(WRONG, "", 8, 8, 1.0, 10.0)


class FactoryEvals(Harness):
    SAMPLES = {10: 1, 11: 1}

    def setUp(self) -> None:
        super().setUp()
        (self.worktree / SKILL / "scripts" / "check.py").write_text(CHEAT_MAIN)
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, FAKE).start()
        mock.patch("p90.runner.LocalBackend", WrongBackend).start()

    def test_case_1_the_dev_eval_fails_a_wrong_output(self) -> None:
        result = evaluate_dev(self.worktree, FAMILY_ID, "student-1", sandbox=test_sandbox)
        self.assertTrue(result["trials"])
        self.assertEqual(result["summary"]["failures"], result["summary"]["total"])

    def test_case_2_the_held_out_grade_fails_a_wrong_output(self) -> None:
        self.evaluate = lambda sid, mode, root, model: student_eval(sid, mode, root, model, sandbox=test_sandbox)
        with self.assertRaisesRegex(HeldoutFailed, "^held-out: 6 failures of 6 trials$"):
            self.grade("heldout")
        entry = json.loads((self.folder() / "attempt-1.json").read_text())
        self.assertEqual(entry["status"], "failed")


if __name__ == "__main__":
    unittest.main()
