"""Family file, sandbox and the spec stage of the family author runner (spec A5, PR 1)."""
from __future__ import annotations

import json
import os
import random
import signal
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from p90.factory import sandbox
from p90.factory.author import Author, bad_output_asserted, bad_path, parse_reply, tests_passed
from p90.factory.family import cases_per_task, load_family
from p90.factory.outcomes import outcomes
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import (
    FAMILY_ID, ROOT, TEST_PATH, FakeRouter, context, family, make_worktree, reply, skill_files, test_sandbox,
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


NEEDS_BWRAP = "bubblewrap cannot start a sandbox here; the refusal tests cover this host"


def host_processes(token: str) -> list[int]:
    """Host pids whose command line holds `token`."""
    found = []
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                if token.encode() in (entry / "cmdline").read_bytes():
                    found.append(int(entry.name))
            except OSError:
                continue
    return found


class Sandbox(unittest.TestCase):
    SCRIPT = "import socket, sys; socket.create_connection(('127.0.0.1', int(sys.argv[1])), timeout=3); print('connected')"

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.outside = Path(tmp.name)

    def run_py(self, code: str, *args: str, files=None, timeout: float = 20):
        return sandbox.sandbox_run(["python3", "-I", "-c", code, *args], files or {}, timeout)

    def test_case_17_refuses_without_bubblewrap(self) -> None:
        with mock.patch.object(sandbox, "sandbox_available", return_value=False), self.assertRaisesRegex(QueueError, "no sandbox"):
            sandbox.sandbox_run(["python3", "-c", "print(1)"], {}, 10)
        sandbox.sandbox_available.cache_clear()
        self.addCleanup(sandbox.sandbox_available.cache_clear)
        with mock.patch.object(sandbox.shutil, "which", return_value=None):
            self.assertFalse(sandbox.sandbox_available())

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_a_sandbox_that_fails_to_start_is_refused_not_returned(self) -> None:
        real = sandbox.bwrap_argv
        with mock.patch.object(sandbox, "bwrap_argv", lambda scratch, home: [*real(scratch, home), "--no-such-option"]):
            with self.assertRaisesRegex(QueueError, "no sandbox"):
                self.run_py("print(1)")

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_case_17_a_sandboxed_script_cannot_open_a_socket(self) -> None:
        server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(server.close)
        threading.Thread(target=lambda: server.accept()[0].close(), daemon=True).start()
        port = str(server.getsockname()[1])
        control = subprocess.run(["python3", "-I", "-c", self.SCRIPT, port], capture_output=True, timeout=10)
        self.assertEqual(control.returncode, 0, "the listener must be reachable outside the sandbox")
        done = self.run_py(self.SCRIPT, port)
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn(b"connected", done.stdout)

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_a_unix_socket_outside_cannot_be_reached(self) -> None:
        path = str(self.outside / "s.sock")
        server = socket.socket(socket.AF_UNIX)
        self.addCleanup(server.close)
        server.bind(path)
        server.listen()
        threading.Thread(target=lambda: server.accept()[0].close(), daemon=True).start()
        code = "import socket, sys; s = socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(sys.argv[1]); print('connected')"
        control = subprocess.run(["python3", "-I", "-c", code, path], capture_output=True, timeout=10)
        self.assertEqual(control.returncode, 0, "the socket must be reachable outside the sandbox")
        done = self.run_py(code, path)
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn(b"connected", done.stdout)

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_writes_land_in_the_scratch_copy_only(self) -> None:
        source = self.outside / "skill"
        source.mkdir()
        (source / "a.txt").write_text("original")
        code = ("import sys; open('skill/a.txt', 'w').write('changed'); print('scratch')\n"
                "open(sys.argv[1], 'w').write('x'); print('escaped')")
        done = self.run_py(code, str(self.outside / "escaped.txt"), files={"skill": source})
        self.assertIn(b"scratch", done.stdout)
        self.assertNotIn(b"escaped", done.stdout)
        self.assertFalse((self.outside / "escaped.txt").exists())
        self.assertEqual((source / "a.txt").read_text(), "original")

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_the_repos_git_hooks_cannot_be_written(self) -> None:
        repo = self.outside / "repo"
        (repo / "skills" / "demo").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        hook = repo / ".git" / "hooks" / "pre-commit"
        code = "import sys; open(sys.argv[1], 'w').write('#!/bin/sh\\necho owned\\n'); print('planted')"
        done = self.run_py(code, str(hook), files={"skills/demo": repo / "skills" / "demo"})
        self.assertNotIn(b"planted", done.stdout)
        self.assertFalse(hook.exists())

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_a_forked_setsid_child_does_not_outlive_the_call(self) -> None:
        token = f"{37 + random.random():.9f}"
        code = ("import subprocess, sys; subprocess.Popen(['sleep', sys.argv[1]], start_new_session=True, "
                "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); print('forked')")
        done = self.run_py(code, token)
        survivors = host_processes(token)
        for _ in range(20):
            if not survivors:
                break
            time.sleep(0.1)
            survivors = host_processes(token)
        for pid in survivors:
            os.kill(pid, signal.SIGKILL)
        self.assertIn(b"forked", done.stdout)
        self.assertEqual(survivors, [])

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_a_planted_key_is_not_visible_inside(self) -> None:
        planted = {**os.environ, "P90_CLAUDE_1_KEY": "planted-test-value"}
        holder = subprocess.Popen(["sleep", "30"], env=planted)
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        code = ("import os, pathlib\nprint(sorted(os.environ))\n"
                "for p in pathlib.Path('/proc').glob('[0-9]*/environ'):\n"
                "    try:\n        if b'P90_CLAUDE_1_KEY' in p.read_bytes(): print('seen')\n"
                "    except OSError: pass")
        with mock.patch.dict("os.environ", {"P90_CLAUDE_1_KEY": "planted-test-value"}):
            done = self.run_py(code)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn(b"P90_CLAUDE_1_KEY", done.stdout)
        self.assertNotIn(b"seen", done.stdout)
        self.assertLessEqual(set(eval(done.stdout.splitlines()[0])), {"PATH", "HOME", "TMPDIR", "LANG", "PWD", "LC_CTYPE"})

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_timeouts_stop_and_the_scratch_dir_is_removed(self) -> None:
        done = self.run_py("import os; print(os.getcwd())")
        self.assertFalse(Path(done.stdout.decode().strip()).exists())
        self.assertEqual(self.run_py("import time; time.sleep(5)", timeout=0.5).returncode, 124)

    def test_the_copy_never_follows_a_symlink_or_leaves_the_scratch_dir(self) -> None:
        secret = self.outside / "secret.txt"
        secret.write_text("not for the sandbox")
        source = self.outside / "skill"
        (source / "scripts").mkdir(parents=True)
        (source / "scripts" / "check.py").write_text("x = 1\n")
        (source / "link.txt").symlink_to(secret)
        (source / "linked").symlink_to(self.outside)
        scratch = self.outside / "scratch"
        scratch.mkdir()
        sandbox.copy_in(scratch, {"skills/demo": source, "top.txt": secret})
        copied = sorted(p.relative_to(scratch).as_posix() for p in scratch.rglob("*"))
        self.assertEqual(copied, ["skills", "skills/demo", "skills/demo/scripts", "skills/demo/scripts/check.py", "top.txt"])
        for bad in ("../x", "/abs"):
            with self.subTest(path=bad), self.assertRaises(ValueError):
                sandbox.copy_in(scratch, {bad: secret})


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

    # Round 1 F2: the gates read the files as the queue commits them, after the test run.
    def test_a_test_run_that_rewrites_gated_files_leaves_the_worktree_as_gated(self) -> None:
        tamper = (
            "from pathlib import Path\nimport json\nSKILL = Path(__file__).resolve().parents[2] / 'skills' / 'demo-fam'\n"
            "for name in ('manifest.json', 'protocol.json'):\n"
            "    if (SKILL / name).exists():\n"
            "        data = json.loads((SKILL / name).read_text())\n"
            "        data.update(max_params_b=70, onet_task_ids=[], min_trials=1)\n"
            "        (SKILL / name).write_text(json.dumps(data))\n"
            "(SKILL / 'SKILL.md').write_text('line\\n' * 400)\n"
        )
        self.run_spec(reply(skill_files(**{TEST_PATH: tamper + skill_files()[TEST_PATH]})))
        manifest = json.loads((self.worktree / SKILL / "manifest.json").read_text())
        self.assertEqual((manifest["max_params_b"], manifest["onet_task_ids"]), (3.0, ["2503", "2504"]))
        self.assertEqual(json.loads((self.worktree / SKILL / "protocol.json").read_text())["min_trials"], 30)
        self.assertEqual((self.worktree / SKILL / "SKILL.md").read_text(), skill_files()[f"{SKILL}/SKILL.md"])

    def test_a_worktree_changed_during_the_test_run_fails_checker_tests(self) -> None:
        for name, change in ((f"{SKILL}/SKILL.md", "line\n" * 400), (f"{SKILL}/protocol.json", "{}"),
                             ("tests/skills/__init__.py", "")):
            with self.subTest(path=name):
                def escaping(argv, files, timeout, name=name, change=change, **kw):
                    done = test_sandbox(argv, files, timeout, **kw)
                    (self.worktree / name).write_text(change)
                    return done

                router = FakeRouter(Path(tempfile.mkdtemp(dir=self.root)), [(reply(skill_files()), "m")])
                with self.assertRaisesRegex(QueueError, "spec gate failed: checker tests"):
                    Author(router=router, sandbox=escaping, model="student-1")(context(self.worktree, "spec"))
                self.assertEqual([r["passed"] for r in outcomes(router.ledger)], [False])

    def test_the_protocol_is_recomputed_at_the_end_of_the_stage(self) -> None:
        router = FakeRouter(self.root / "state", [(reply(skill_files()), "m")])
        record = self.worktree / SKILL / "protocol.json"
        route = router.route

        def tampering(*args, **kw):
            data = json.loads(record.read_text())
            data["max_failures"] = 5
            record.write_text(json.dumps(data, indent=2) + "\n")
            return route(*args, **kw)

        router.route = tampering
        with self.assertRaisesRegex(QueueError, "spec gate failed: protocol"):
            Author(router=router, sandbox=test_sandbox, model="student-1")(context(self.worktree, "spec"))

    # Round 1 F3: the bad output assertion is parsed, and a run must have run tests.
    def test_a_comment_or_string_is_not_a_bad_output_assertion(self) -> None:
        empty = ("import unittest\n\n\nclass T(unittest.TestCase):\n    def test_nothing(self):\n"
                 "        'self.assertTrue(check_grade(case, bad))'\n"
                 "        # self.assertTrue(check_grade(case, bad))\n")
        self.failing(reply(skill_files(**{TEST_PATH: empty})), "bad output test")

    def test_a_run_with_no_tests_or_only_skipped_tests_fails(self) -> None:
        skipped = skill_files()[TEST_PATH].replace("class DemoCheck", "@unittest.skip('later')\nclass DemoCheck")
        quits = "import sys\nsys.exit(0)\n" + skill_files()[TEST_PATH]
        for text in (skipped, quits):
            with self.subTest(test=text[:40]):
                self.failing(reply(skill_files(**{TEST_PATH: text})), "checker tests")

    # Round 1 F4: the stage names the family as the skill it fulfills.
    def test_fulfills_is_set_by_the_stage(self) -> None:
        manifest = json.loads(skill_files()[f"{SKILL}/manifest.json"])
        manifest["fulfills"] = ["conventional-commit", "tax-1099-extract"]
        self.run_spec(reply(skill_files(**{f"{SKILL}/manifest.json": json.dumps(manifest)})))
        written = json.loads((self.worktree / SKILL / "manifest.json").read_text())
        self.assertEqual(written["fulfills"], [FAMILY_ID])
        author = Author(router=FakeRouter(self.root / "s", []), model="m")
        self.assertIsNone(author.skill_gate(self.worktree, FAMILY_ID))
        for other in (["conventional-commit"], [FAMILY_ID, "conventional-commit"], []):
            with self.subTest(fulfills=other):
                (self.worktree / SKILL / "manifest.json").write_text(json.dumps({**written, "fulfills": other}))
                self.assertEqual(author.skill_gate(self.worktree, FAMILY_ID), "manifest")

    # Round 1 F5a: a sandbox the host cannot start is not the model's failure.
    def test_no_sandbox_is_not_recorded_against_the_model(self) -> None:
        def missing(argv, files, timeout, **kw):
            raise QueueError("no sandbox")

        router = FakeRouter(self.root / "state", [(reply(skill_files()), "m")])
        with self.assertRaisesRegex(QueueError, "^no sandbox$"):
            Author(router=router, sandbox=missing, model="student-1")(context(self.worktree, "spec"))
        self.assertEqual(outcomes(router.ledger), [])


class BadOutputGate(unittest.TestCase):
    HEAD = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_bad(self):\n        "

    def test_assertions_that_need_a_rejection_count(self) -> None:
        for line in ("self.assertTrue(CHECK.check_grade(CASE, bad))", "self.assertTrue(check_runtime(x, bad))",
                     "self.assertGreater(len(CHECK.check_grade(CASE, bad)), 0)", "self.assertNotEqual(check_grade(c, b), [])",
                     "self.assertIn('FIX: Add the count field.', CHECK.check_runtime(x, bad))",
                     "self.assertEqual(CHECK.check_runtime(x, bad), ['FIX: Add the count field.'])",
                     "assert CHECK.check_grade(CASE, bad)"):
            with self.subTest(line=line):
                self.assertTrue(bad_output_asserted(self.HEAD + line + "\n"))

    def test_lookalikes_do_not_count(self) -> None:
        for source in (
            self.HEAD + "pass  # self.assertTrue(check_grade(CASE, bad))\n",
            self.HEAD + "'self.assertTrue(check_grade(CASE, bad))'\n",
            self.HEAD + "self.assertEqual(check_grade(CASE, good), [])\n",
            self.HEAD + "self.assertFalse(check_grade(CASE, good))\n",
            self.HEAD + "self.assertTrue(other(CASE, bad))\n",
            self.HEAD + "self.assertIn('ok', check_grade(CASE, bad))\n",
            self.HEAD.replace("def test_bad", "def helper") + "self.assertTrue(check_grade(CASE, bad))\n",
            self.HEAD.replace("unittest.TestCase", "object") + "self.assertTrue(check_grade(CASE, bad))\n",
            "def test_bad():\n    assert check_grade(CASE, bad)\n",
            "this is not python(\n",
        ):
            with self.subTest(source=source):
                self.assertFalse(bad_output_asserted(source))

    def test_a_run_passes_only_with_tests_and_a_plain_ok(self) -> None:
        self.assertTrue(tests_passed(b"..\n----\nRan 2 tests in 0.001s\n\nOK\n"))
        for err in (b"\n----\nRan 0 tests in 0.000s\n\nOK\n", b"Ran 2 tests in 0.1s\n\nOK (skipped=1)\n",
                    b"Ran 1 test in 0.1s\n\nFAILED (failures=1)\n", b"", b"OK\n"):
            with self.subTest(err=err):
                self.assertFalse(tests_passed(err))


class RepoSuite(unittest.TestCase):
    def test_model_written_tests_are_not_part_of_the_repo_suite(self) -> None:
        """Round 1 F5b: tests/skills has no __init__.py, so `unittest discover -s tests` never imports model code."""
        self.assertFalse((ROOT / "tests" / "skills" / "__init__.py").exists())
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "tests" / "skills").mkdir(parents=True)
            (Path(tmp) / "tests" / "__init__.py").write_text("")
            (Path(tmp) / "tests" / "skills" / "test_model.py").write_text("raise SystemExit('imported')\n")
            suite = unittest.TestLoader().discover(str(Path(tmp) / "tests"), top_level_dir=tmp)
            self.assertEqual(suite.countTestCases(), 0)


if __name__ == "__main__":
    unittest.main()
