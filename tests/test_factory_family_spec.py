"""Family file, sandbox and the spec stage of the family author runner (spec A5, PR 1)."""
from __future__ import annotations

import json
import socket
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from p90.factory import sandbox
from p90.factory.author import Author, bad_path, parse_reply
from p90.factory.family import cases_per_task, load_family
from p90.factory.outcomes import outcomes
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import (
    FAMILY_ID, TEST_PATH, FakeRouter, context, family, make_worktree, reply, skill_files, test_sandbox,
)

SKILL = f"skills/{FAMILY_ID}"


class FamilyFile(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def load(self, fam: dict) -> dict:
        path = self.root / "factory" / "families" / f"{FAMILY_ID}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(fam))
        return load_family(self.root, FAMILY_ID)

    def test_case_1_two_tasks_get_five_cases_each(self) -> None:
        self.assertEqual(cases_per_task(len(self.load(family(2))["tasks"])), 5)

    def test_case_2_twelve_tasks_get_three_cases_each(self) -> None:
        self.assertEqual(cases_per_task(len(self.load(family(12))["tasks"])), 3)
        self.assertEqual(cases_per_task(1), 10)

    def test_case_3_duplicate_sample_no_names_the_field(self) -> None:
        fam = family(2)
        fam["tasks"][1]["sample_no"] = fam["tasks"][0]["sample_no"]
        with self.assertRaisesRegex(QueueError, "sample_no"):
            self.load(fam)

    def test_invalid_files_name_the_field(self) -> None:
        cases = {
            "statement": lambda f: f["tasks"][0].update(statement="short"),
            "task_id": lambda f: f["tasks"][1].update(task_id=f["tasks"][0]["task_id"]),
            "tasks\\[0\\].task_id": lambda f: f["tasks"][0].update(task_id="T-1"),
            "tasks": lambda f: f.update(tasks=[]),
            "id": lambda f: f.update(id="Bad Id"),
            "sample_no": lambda f: f["tasks"][0].update(sample_no="7"),
            "title": lambda f: f.pop("title"),
        }
        for field, change in cases.items():
            fam = family(2)
            change(fam)
            with self.subTest(field=field), self.assertRaisesRegex(QueueError, field):
                self.load(fam)
        with self.assertRaisesRegex(QueueError, "tasks"):
            self.load(family(81))


class Sandbox(unittest.TestCase):
    SCRIPT = "import socket, sys; socket.create_connection(('127.0.0.1', int(sys.argv[1])), timeout=3); print('connected')"

    def test_case_17_refuses_without_a_namespace(self) -> None:
        with mock.patch.object(sandbox, "sandbox_available", return_value=False), self.assertRaisesRegex(QueueError, "no sandbox"):
            sandbox.sandbox_run(["python3", "-c", "print(1)"], Path.cwd(), 10)

    @unittest.skipUnless(sandbox.sandbox_available(), "unshare cannot make a user and network namespace here")
    def test_case_17_a_sandboxed_script_cannot_open_a_socket(self) -> None:
        server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(server.close)
        threading.Thread(target=lambda: server.accept()[0].close(), daemon=True).start()
        port = str(server.getsockname()[1])
        with tempfile.TemporaryDirectory() as cwd:
            control = subprocess.run(["python3", "-I", "-c", self.SCRIPT, port], capture_output=True, timeout=10)
            self.assertEqual(control.returncode, 0, "the listener must be reachable outside the sandbox")
            done = sandbox.sandbox_run(["python3", "-I", "-c", self.SCRIPT, port], Path(cwd), 10)
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn(b"connected", done.stdout)

    @unittest.skipUnless(sandbox.sandbox_available(), "unshare cannot make a user and network namespace here")
    def test_the_environment_is_reduced_and_timeouts_stop(self) -> None:
        with tempfile.TemporaryDirectory() as cwd, mock.patch.dict("os.environ", {"P90_FAKE_SECRET": "x"}):
            done = sandbox.sandbox_run(["python3", "-c", "import os; print(sorted(os.environ))"], Path(cwd), 10)
            slow = sandbox.sandbox_run(["python3", "-c", "import time; time.sleep(5)"], Path(cwd), 0.5)
        self.assertLessEqual(set(eval(done.stdout)), {"PATH", "HOME", "TMPDIR", "LANG", "LC_CTYPE"})
        self.assertEqual(slow.returncode, 124)


class ReplyParser(unittest.TestCase):
    def test_takes_the_first_complete_object(self) -> None:
        text = 'Sure {not json} then {"files": {"a": "1"}} and {"files": {"b": "2"}}'
        self.assertEqual(parse_reply(text), {"a": "1"})

    def test_unparseable_replies(self) -> None:
        for text in ("no json here", '{"files": {"a": 1}}', '{"other": 1} {"files": {"a": "1"}}', '{"files": {"a": "1"'):
            with self.subTest(text=text), self.assertRaisesRegex(QueueError, "reply not parseable"):
                parse_reply(text)


class SpecStage(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.worktree = make_worktree(self.root)

    def run_spec(self, *texts: str, model: str = "claude-haiku-5-5") -> FakeRouter:
        router = FakeRouter(self.root / "state", [(text, model) for text in texts])
        Author(router=router, sandbox=test_sandbox, model="student-1")(context(self.worktree, "spec"))
        return router

    def failing(self, text: str, pattern: str) -> FakeRouter:
        router = FakeRouter(Path(tempfile.mkdtemp(dir=self.root)), [(text, "gemini-3.1-flash-lite")])
        with self.assertRaisesRegex(QueueError, pattern):
            Author(router=router, sandbox=test_sandbox, model="student-1")(context(self.worktree, "spec"))
        self.assertEqual([(r["stage"], r["model"], r["passed"]) for r in outcomes(router.ledger)],
                         [("spec", "gemini-3.1-flash-lite", False)])
        return router

    def test_case_4_fenced_reply_is_written_and_gated(self) -> None:
        calls = []

        def counting(argv, cwd, timeout, **kw):
            calls.append(argv)
            return test_sandbox(argv, cwd, timeout, **kw)

        router = FakeRouter(self.root / "state", [(reply(skill_files()), "claude-haiku-5-5")])
        Author(router=router, sandbox=counting, model="student-1")(context(self.worktree, "spec"))
        for name, content in skill_files().items():
            if not name.endswith("manifest.json"):
                self.assertEqual((self.worktree / name).read_text(), content)
        manifest = json.loads((self.worktree / SKILL / "manifest.json").read_text())
        self.assertEqual(manifest["onet_task_ids"], ["2503", "2504"])
        self.assertEqual(manifest["output_schema"]["required"], ["name", "count"])
        self.assertEqual([c[:4] for c in calls], [["python3", "-I", "-m", "unittest"]])
        self.assertEqual((router.calls[0]["kind"], router.calls[0]["max_tokens"], router.calls[0]["stage"]), ("draft", 16000, "spec"))
        self.assertEqual([(r["model"], r["passed"]) for r in outcomes(router.ledger)], [("claude-haiku-5-5", True)])

    def test_protocol_is_written_before_any_model_call(self) -> None:
        self.run_spec(reply(skill_files()))
        record = json.loads((self.worktree / SKILL / "protocol.json").read_text())
        self.assertEqual(
            {k: record[k] for k in ("cases_per_task", "seeds", "max_failures", "min_trials", "student_model")},
            {"cases_per_task": 5, "seeds": 3, "max_failures": 0, "min_trials": 30, "student_model": "student-1"},
        )
        self.assertEqual([t["sample_no"] for t in record["tasks"]], [10, 11])
        self.assertEqual(len(record["family_sha256"]), 64)
        self.assertIn("coverage verdict", record["gates"])

    def test_the_prompt_carries_every_task_and_the_template(self) -> None:
        prompt = self.run_spec(reply(skill_files())).calls[0]["prompt"]
        for text in ("Record item number 0", '"sample_no": 11', "def check_runtime", "template-task", TEST_PATH, "150 lines"):
            self.assertIn(text, prompt)
        self.assertNotIn("$", prompt.replace("$family", ""))

    def test_case_5_a_path_outside_the_list_refuses_everything(self) -> None:
        self.failing(reply(skill_files(**{"src/p90/cli.py": "x = 1\n"})), "path not allowed: src/p90/cli.py")
        self.assertFalse((self.worktree / SKILL / "manifest.json").exists())
        self.assertFalse((self.worktree / "src").exists())

    def test_case_6_dot_dot_and_absolute_paths_are_refused(self) -> None:
        for bad in (f"{SKILL}/../../x", "/tmp/x", f"{SKILL}/gen/gen_dev.py"):
            with self.subTest(path=bad):
                self.failing(reply(skill_files(**{bad: "x"})), "path not allowed")
                self.assertFalse((self.worktree / "x").exists())

    def test_dot_dot_is_refused_even_when_listed(self) -> None:
        for bad in (f"{SKILL}/../x", "/abs/x"):
            self.assertEqual(bad_path(self.worktree, {bad: ""}, {bad}), bad)

    def test_a_symlinked_folder_is_refused(self) -> None:
        (self.worktree / SKILL).mkdir(parents=True)
        (self.worktree / SKILL / "scripts").symlink_to(self.root)
        self.failing(reply(skill_files()), "path not allowed")
        self.assertFalse((self.root / "check.py").exists())

    def test_a_manifest_that_is_not_an_object(self) -> None:
        self.failing(reply(skill_files(**{f"{SKILL}/manifest.json": "[1]"})), "gate failed: manifest")

    def test_an_unparseable_reply_is_a_failed_outcome(self) -> None:
        self.failing("I cannot do that.", "reply not parseable")

    def test_case_7_skill_md_over_250_lines(self) -> None:
        self.failing(reply(skill_files(**{f"{SKILL}/SKILL.md": "line\n" * 251})), "SKILL.md length")

    def test_skill_md_at_250_lines_passes(self) -> None:
        self.run_spec(reply(skill_files(**{f"{SKILL}/SKILL.md": "---\nname: demo-fam\n---\n" + "line\n" * 247})))

    def test_case_8_a_test_file_that_does_not_run(self) -> None:
        self.failing(reply(skill_files(**{TEST_PATH: "import nothing_here_at_all\n"})), "checker tests")

    def test_a_test_file_that_fails_or_runs_nothing(self) -> None:
        failing_test = "import unittest\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertTrue(check_grade and False)\n\ncheck_grade = 1\n"
        self.failing(reply(skill_files(**{TEST_PATH: failing_test})), "checker tests")
        self.failing(reply(skill_files(**{TEST_PATH: "x = 1\n"})), "checker tests")

    def test_a_test_file_with_no_bad_output_assertion(self) -> None:
        only_pass = "\n".join(line for line in skill_files()[TEST_PATH].splitlines() if "bad" not in line and "'{\"name\": \"a\"}'" not in line)
        self.failing(reply(skill_files(**{TEST_PATH: only_pass + "\n"})), "bad output test")

    def test_a_manifest_the_validator_rejects(self) -> None:
        manifest = json.loads(skill_files()[f"{SKILL}/manifest.json"])
        manifest["max_params_b"] = 7
        self.failing(reply(skill_files(**{f"{SKILL}/manifest.json": json.dumps(manifest)})), "gate failed: manifest")

    def test_a_checker_the_scan_blocks(self) -> None:
        check = skill_files()[f"{SKILL}/scripts/check.py"].replace("import sys\n", "import sys\nimport subprocess\n")
        self.failing(reply(skill_files(**{f"{SKILL}/scripts/check.py": check})), "gate failed: scan")


if __name__ == "__main__":
    unittest.main()
