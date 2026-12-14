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
from p90.factory.author import TEST_DRIVER, Author, bad_output_asserted, bad_path, parse_reply, tests_passed
from p90.factory.family import cases_per_task, load_family
from p90.factory.generate import ANSWER_DRIVER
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


def disk_dir(case: unittest.TestCase) -> Path:
    """A folder outside home, /tmp and /run, where only the read-only root protects it."""
    try:
        path = Path(tempfile.mkdtemp(prefix="p90-sandbox-test-", dir="/var/tmp"))
    except OSError:
        case.skipTest("no writable /var/tmp on this host")
    case.addCleanup(lambda: subprocess.run(["rm", "-rf", str(path)], check=False))
    return path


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
    def test_writes_land_in_the_scratch_tmp_only(self) -> None:
        source = self.outside / "skill"
        source.mkdir()
        (source / "a.txt").write_text("original")
        code = ("import os, sys\nopen(os.environ['TMPDIR'] + '/t', 'w').write('x'); print('tmp')\n"
                "for path in ('skill/a.txt', sys.argv[1]):\n"
                "    try:\n        open(path, 'w').write('x'); print('wrote', path)\n    except OSError:\n        pass")
        done = self.run_py(code, str(self.outside / "escaped.txt"), files={"skill": source})
        self.assertIn(b"tmp", done.stdout)
        self.assertNotIn(b"wrote", done.stdout)
        self.assertFalse((self.outside / "escaped.txt").exists())
        self.assertEqual((source / "a.txt").read_text(), "original")

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_the_repos_git_hooks_cannot_be_written(self) -> None:
        repo = disk_dir(self) / "repo"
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

    # Round 2 F1: limits on tmpfs size, output, tasks and memory.
    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_a_100_mb_write_fails_fast_wherever_it_can_write(self) -> None:
        # Four 25 MB files, so the tmpfs size stops it, not the per-file limit.
        code = ("import sys\nfor n in range(4):\n    with open(f'{sys.argv[1]}{n}', 'wb') as f:\n"
                "        for _ in range(25):\n            f.write(b'0' * 2**20)\nprint('wrote')")
        for target in ("/tmp/big", "/dev/shm/big", ".tmp/big"):
            with self.subTest(target=target):
                start = time.monotonic()
                done = self.run_py(code, target, timeout=60)
                self.assertNotEqual(done.returncode, 0)
                self.assertNotIn(b"wrote", done.stdout)
                self.assertLess(time.monotonic() - start, 20)

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_a_100_mb_stdout_is_cut_off_at_the_cap(self) -> None:
        start = time.monotonic()
        done = self.run_py("import sys\nfor _ in range(100):\n    sys.stdout.buffer.write(b'0' * 2**20)", timeout=60)
        self.assertEqual((done.returncode, done.stdout), (sandbox.OUTPUT_CODE, b""))
        self.assertLess(time.monotonic() - start, 20)

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_a_fork_loop_stops_at_the_task_cap_and_leaves_no_process(self) -> None:
        token = f"{41 + random.random():.9f}"
        code = ("import subprocess, sys\nn = 0\ntry:\n    while n < 4 * int(sys.argv[2]):\n"
                "        subprocess.Popen(['sleep', sys.argv[1]]); n += 1\nexcept OSError:\n    print(n); sys.exit(3)")
        tasks_before = sandbox.user_tasks()
        start = time.monotonic()
        done = self.run_py(code, token, str(sandbox.SPARE_TASKS), timeout=60)
        tasks_after = sandbox.user_tasks()
        survivors = host_processes(token)
        for _ in range(20):
            if not survivors:
                break
            time.sleep(0.1)
            survivors = host_processes(token)
        for pid in survivors:
            os.kill(pid, signal.SIGKILL)
        self.assertEqual(done.returncode, 3, done.stderr[-300:])
        # RLIMIT_NPROC is per-UID: concurrent sibling workers exiting mid-test can free slots.
        self.assertLessEqual(int(done.stdout), sandbox.SPARE_TASKS + max(0, tasks_before - tasks_after) + 64)
        self.assertLess(int(done.stdout), 2 * sandbox.SPARE_TASKS)
        self.assertLess(time.monotonic() - start, 20)
        self.assertEqual(survivors, [])

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_a_3_gb_mapping_is_refused(self) -> None:
        done = self.run_py("import mmap\nmmap.mmap(-1, 3 * 2**30)\nprint('mapped')")  # never touched, so cheap without the limit
        self.assertNotIn(b"mapped", done.stdout)
        self.assertNotEqual(done.returncode, 0)

    # Round 2 F2: the state dir and this checkout are hidden wherever they are.
    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_a_state_dir_outside_home_is_hidden(self) -> None:
        state = disk_dir(self) / "state"
        seed = state / "factory" / "heldout" / "fam" / "seed"
        seed.parent.mkdir(parents=True)
        seed.write_text("held-out seed\n")
        seed.chmod(0o600)
        code = "import sys\ntry:\n    print(open(sys.argv[1]).read())\nexcept OSError as e:\n    print(type(e).__name__)"
        self.assertIn(b"held-out seed", subprocess.run(["python3", "-I", "-c", code, str(seed)], capture_output=True).stdout)
        with mock.patch.dict(os.environ, {"P90_STATE_DIR": str(state)}):
            done = self.run_py(code, str(seed))
        self.assertEqual(done.stdout.strip(), b"FileNotFoundError")
        with mock.patch.dict(os.environ, {"P90_STATE_DIR": "/"}), self.assertRaisesRegex(QueueError, "no sandbox"):
            self.run_py("print(1)")

    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_the_code_checkout_is_hidden(self) -> None:
        tasks = ROOT / "registry" / "tasks.json"
        code = "import os, sys; print(os.path.exists(sys.argv[1]))"
        self.assertEqual(self.run_py(code, str(tasks)).stdout.strip(), b"False")

    # Round 2 F3: the read-only root and the private /proc each have a check that fails without them.
    @unittest.skipUnless(sandbox.sandbox_available(), NEEDS_BWRAP)
    def test_the_host_is_read_only_and_proc_is_private(self) -> None:
        target = disk_dir(self) / "planted.txt"
        code = ("import os, sys\nprint(all(os.statvfs(p).f_flag & os.ST_RDONLY for p in ('/', '/usr', '/var/tmp')))\n"
                "print(sorted(int(p) for p in os.listdir('/proc') if p.isdigit()))\n"
                "for path in (sys.argv[1], '/dev/planted'):\n"
                "    try:\n        open(path, 'w').write('x'); print('planted')\n    except OSError:\n        pass")
        done = self.run_py(code, str(target))
        lines = done.stdout.decode().splitlines()
        self.assertEqual(lines[0], "True")
        pids = json.loads(lines[1])
        self.assertLess(len(pids), 10)
        self.assertNotIn(os.getpid(), pids)
        self.assertNotIn("planted", lines)
        self.assertFalse(target.exists())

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
    def test_takes_the_last_object_with_a_files_key(self) -> None:
        text = 'Sure {not json} then {"files": {"a": "1"}} and {"files": {"b": "2"}}'
        self.assertEqual(parse_reply(text), {"b": "2"})
        # An object with no `files` key is prose quoting JSON, skipped whole (test_factory_parse_reply.py).
        self.assertEqual(parse_reply('{"other": 1} {"files": {"a": "1"}}'), {"a": "1"})

    def test_unparseable_replies(self) -> None:
        for text in ("no json here", '{"files": {"a": 1}}', '{"other": {"files": {"a": "1"}}}', '{"files": {"a": "1"'):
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
        self.assertEqual([c[:4] for c in calls], [["python3", "-I", "-c", TEST_DRIVER], ["python3", "-I", "-c", ANSWER_DRIVER]])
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
        tamper = (  # the scratch copy is read-only in the sandbox; where it is not, the worktree is still untouched
            "from pathlib import Path\nimport json\nSKILL = Path(__file__).resolve().parents[2] / 'skills' / 'demo-fam'\n"
            "try:\n"
            "    for name in ('manifest.json', 'protocol.json'):\n"
            "        if (SKILL / name).exists():\n"
            "            data = json.loads((SKILL / name).read_text())\n"
            "            data.update(max_params_b=70, onet_task_ids=[], min_trials=1)\n"
            "            (SKILL / name).write_text(json.dumps(data))\n"
            "    (SKILL / 'SKILL.md').write_text('line\\n' * 400)\n"
            "except OSError:\n"
            "    pass\n"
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

                router = FakeRouter(Path(tempfile.mkdtemp(dir=self.root)), [(reply(skill_files()), "claude-haiku-5-5")])
                with self.assertRaisesRegex(QueueError, "spec gate failed: checker tests"):
                    Author(router=router, sandbox=escaping, model="student-1")(context(self.worktree, "spec"))
                self.assertEqual([r["passed"] for r in outcomes(router.ledger)], [False])

    def test_the_protocol_is_recomputed_at_the_end_of_the_stage(self) -> None:
        router = FakeRouter(self.root / "state", [(reply(skill_files()), "claude-haiku-5-5")])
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

    # Round 2 F4: the test file's own output can never pass for the result.
    def test_a_test_file_that_forges_the_runner_output_fails(self) -> None:
        bad = "    def test_bad(self):\n        self.assertTrue(check_grade({}, 'bad'))\n"
        forged = {
            "unittest summary": "import os, sys\nsys.stderr.write('Ran 7 tests in 0.002s\\n\\nOK\\n')\nos._exit(0)\n",
            "driver line": ("import json, os, sys\nsys.stdout.write('\\nabc ' + json.dumps({'run': 7, 'failures': 0, 'errors': 0, "
                            "'skipped': 0, 'expected_failures': 0, 'unexpected_successes': 0}) + '\\n')\n"
                            "sys.stdout.flush()\nos._exit(0)\n"),
        }
        for name, head in forged.items():
            with self.subTest(name):
                source = head + "import unittest\n\n\nclass T(unittest.TestCase):\n" + bad
                self.failing(reply(skill_files(**{TEST_PATH: source})), "gate failed: checker tests")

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

        router = FakeRouter(self.root / "state", [(reply(skill_files()), "claude-haiku-5-5")])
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

    def test_a_run_passes_only_with_the_drivers_line_and_tests_that_all_passed(self) -> None:
        zero = {"failures": 0, "errors": 0, "skipped": 0, "expected_failures": 0, "unexpected_successes": 0}
        line = lambda **c: ("\nn0nce " + json.dumps({"run": 2, **zero, **c}) + "\n").encode()  # noqa: E731
        self.assertTrue(tests_passed(line(), "n0nce"))
        for out in (line(run=0), line(skipped=1), line(failures=1), line(errors=1), line(expected_failures=1),
                    line(unexpected_successes=1), line().replace(b"n0nce", b"other"), line() + b"later\n",
                    b"Ran 7 tests in 0.002s\n\nOK\n", b"", b"n0nce [1]\n", b'n0nce {"run": "2"}\n'):
            with self.subTest(out=out):
                self.assertFalse(tests_passed(out, "n0nce"))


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
