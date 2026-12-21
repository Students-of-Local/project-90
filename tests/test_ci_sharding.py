"""Regression checks for exhaustive Stage 2 sharding."""
import hashlib
import io
import re
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import chain, combinations
from pathlib import Path
from unittest.mock import patch

from p90 import cli
from p90.honesty import HonestyReport
from p90.schema import discover_skills
from scripts import run_tests_parallel as runner

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE = "test_every_certified_skill_passes_and_cli_exits_zero"


def shard_args(index, count=8):
    return ["--shard-index", str(index), "--shard-count", str(count)]


class CIShardingTests(unittest.TestCase):
    def assert_partition(self, shards, expected):
        self.assertTrue(expected)
        for left, right in combinations(shards, 2):
            self.assertTrue(set(left).isdisjoint(right))
        self.assertCountEqual(chain.from_iterable(shards), expected)

    def test_tests_partition_after_exclusion_before_workers(self):
        ids = runner.discover_test_ids(str(ROOT / "tests"), str(ROOT))
        kept = sorted(t for t in ids if EXCLUDE not in t)
        shards = []
        for index in range(8):
            buckets, excluded = runner.partition_tests(
                ids[::-1], 3, [EXCLUDE], shard_index=index, shard_count=8
            )
            self.assertCountEqual(excluded, [t for t in ids if EXCLUDE in t])
            expected = kept[index::8]
            self.assertEqual(buckets, [expected[i::3] for i in range(min(3, len(expected)))])
            shards.append(list(chain.from_iterable(buckets)))
        self.assert_partition(shards, kept)
        self.assertEqual(runner.partition_tests(["z", "a", "b"], 2), ([["z", "b"], ["a"]], []))

    def audit(self, *args):
        output = io.StringIO()
        with patch.object(cli, "audit_skill_honesty") as audit, redirect_stdout(output):
            audit.side_effect = lambda sid, root, **kw: HonestyReport(sid, (), 0, None)
            self.assertEqual(cli.main(["audit-honesty", "--workers", "1", *args]), 0)
        return [call.args[0] for call in audit.call_args_list], output.getvalue()

    def test_skills_partition_independent_of_discovery_order(self):
        for skills in (discover_skills(ROOT), [f"skill-{i}" for i in range(513)]):
            with self.subTest(count=len(skills)), patch.object(cli, "discover_skills", return_value=skills[::-1]):
                shards = []
                for index in range(16):
                    assigned, output = self.audit(*shard_args(index, 16))
                    self.assertEqual(assigned, sorted(skills)[index::16])
                    self.assertIn(f"audit-honesty [shard {index}/16]:", output)
                    shards.append(assigned)
                self.assert_partition(shards, skills)

    def test_explicit_order_and_empty_shard(self):
        assigned, output = self.audit("z", "a")
        self.assertEqual(assigned, ["z", "a"])
        self.assertTrue(output.endswith("audit-honesty: 2/2 skills honest\n"))
        self.assertEqual(self.audit("z", "a", *shard_args(0))[0], ["a"])
        self.assertEqual(self.audit("a", *shard_args(7)), ([], "audit-honesty [shard 7/8]: 0/0 skills honest\n"))
        with patch.object(cli, "discover_skills", return_value=[]), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["audit-honesty"]), 1)
            self.assertEqual(cli.main(["audit-honesty", *shard_args(0)]), 1)

    def test_invalid_shards(self):
        for index, count in [(-1, 8), (8, 8), (9, 8), (0, 0), (0, -1), (1, 1)]:
            args = shard_args(index, count)
            with self.subTest(args=args), redirect_stderr(io.StringIO()) as err:
                self.assertEqual(cli.main(["audit-honesty", *args]), 2)
                self.assertIn("--shard-index", err.getvalue())
                with self.assertRaises(SystemExit) as caught:
                    runner.main(args)
                self.assertEqual(caught.exception.code, 2)

    def test_runner_empty_shard_distinct_from_excluding_everything(self):
        with patch.object(runner, "discover_test_ids", return_value=["one"]), redirect_stdout(io.StringIO()):
            self.assertEqual(runner.main(shard_args(7)), 0)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(runner.main(["--exclude", "one", *shard_args(7)]), 1)

    @staticmethod
    def workflow():
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        try:
            import yaml
        except ImportError:
            # Ubuntu runners also ship Ruby's standard YAML parser.
            return json.loads(subprocess.check_output(
                ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read))"],
                input=workflow, text=True,
            ))
        return yaml.safe_load(workflow)

    def test_only_first_attempts_of_the_same_pr_can_supersede_each_other(self):
        first_pr = "github.event_name == 'pull_request' && github.run_attempt == '1'"
        self.assertEqual(self.workflow()["concurrency"], {
            "group": "p90-ci-${{ " + first_pr + " && format('pr-{0}', github.event.pull_request.number) || format('run-{0}', github.run_id) }}",
            "cancel-in-progress": "${{ " + first_pr + " }}",
        })

    def test_history_is_available_to_scope_and_lease_checks_only(self):
        jobs = self.workflow()["jobs"]
        for name in ("security-and-virus-scan", "lease-check", "verify", "unit-tests", "honesty-audit"):
            with self.subTest(job=name):
                checkout, = [s for s in jobs[name]["steps"] if s.get("uses", "").startswith("actions/checkout@")]
                expected = {"unit-tests": 2, "honesty-audit": 2}.get(name, 0)
                self.assertEqual(checkout["with"]["fetch-depth"], expected)

    def test_rollup_requires_each_gate(self):
        rollup = self.workflow()["jobs"]["check"]
        self.assertEqual(rollup["if"], "always()")
        step, = rollup["steps"]
        sources = {
            "SCAN_RESULT": "security-and-virus-scan",
            "UNIT_RESULT": "unit-tests",
            "AUDIT_RESULT": "honesty-audit",
            "VERIFY_RESULT": "verify",
            "LEASE_RESULT": "lease-check",
        }
        self.assertCountEqual(rollup["needs"], sources.values())
        self.assertEqual(step["env"], {key: "${{ needs." + name + ".result }}" for key, name in sources.items()})
        passing = dict.fromkeys(sources, "success")
        for key in sources:
            for status in ("success", "cancelled", "failure", "skipped", "", None):
                with self.subTest(job=key, status=status):
                    env = passing.copy()
                    if status is None:
                        del env[key]
                    else:
                        env[key] = status
                    result = subprocess.run(["sh", "-ec", step["run"]], env=env, capture_output=True, timeout=5)
                    allowed = status == "success" or (key == "LEASE_RESULT" and status == "skipped")
                    self.assertEqual(result.returncode, 0 if allowed else 1, result.stderr)

    def test_verification_can_start_alongside_both_matrices(self):
        jobs = self.workflow()["jobs"]
        specs = {
            "unit-tests": (f"python3 scripts/run_tests_parallel.py --exclude {EXCLUDE}", 8),
            "honesty-audit": ("PYTHONPATH=src python3 -m p90 audit-honesty --workers 4", 16),
        }
        for name, (command, count) in specs.items():
            job = jobs[name]
            self.assertNotIn("needs", job)
            self.assertIs(job["strategy"]["fail-fast"], False)
            self.assertEqual(job["strategy"]["matrix"], {"shard": list(range(count))})
            self.assertIn(f"(shard ${{{{ matrix.shard }}}}/{count})", job["name"])
            step, = [s for s in job["steps"] if s.get("run", "").startswith(command)]
            self.assertNotIn("if", step)
            self.assertNotIn("continue-on-error", step)
            self.assertNotIn("continue-on-error", job)
            self.assertEqual(step["run"], f"{command} --shard-index ${{{{ matrix.shard }}}} --shard-count {count}")
            if name == "unit-tests":
                self.assertEqual(step["env"]["P90_REQUIRE_SDK"], "1")
        self.assertNotIn("needs", jobs["verify"])
        self.assertIn("verify", jobs["check"]["needs"])

    def test_only_main_can_publish_audit_candidates(self):
        job = self.workflow()["jobs"]["honesty-audit"]
        self.assertEqual(job["permissions"], {"contents": "read", "actions": "read"})
        checkout, setup, runtime, tests, prepare, restore, audit, compute, marker = job["steps"]
        self.assertIs(checkout["with"]["persist-credentials"], False)
        ready = "steps.audit-python.outputs.ready == 'true' && "
        self.assertEqual(runtime["if"], "runner.os == 'Linux' && runner.arch == 'X64'")
        self.assertEqual(runtime["id"], "audit-python")
        self.assertEqual(tests["if"], "matrix.shard == 0")
        self.assertIn("tests/ci_audit_proofs.test.cjs", tests["with"]["script"])
        self.assertEqual(restore["uses"], "actions/github-script@ed597411d8f924073f98dfc5c65a23a2325f34cd")
        self.assertIn("scripts/ci_audit_proofs.cjs", restore["with"]["script"])
        self.assertEqual(restore["if"], ready + "github.event_name == 'pull_request' && github.base_ref == 'main' && github.event.pull_request.head.repo.full_name == github.repository")
        push = ready + "github.event_name == 'push' && github.ref == 'refs/heads/main' && github.run_attempt == '1'"
        self.assertEqual(prepare["if"], push)
        self.assertIn('P90_PROOF_OUT_DIR=$RUNNER_TEMP/p90-out', prepare["run"])
        self.assertEqual(checkout["with"]["fetch-depth"], 2)
        self.assertEqual(compute["if"], push)
        self.assertEqual(compute["id"], "receipt")
        self.assertEqual(marker["if"], "steps.receipt.outcome == 'success' && steps.receipt.outputs.sha256 != ''")
        self.assertEqual(marker["name"], "P90 audit v1 ${{ matrix.shard }} ${{ steps.receipt.outputs.sha256 }}")
        for step in (compute, marker):
            self.assertEqual(step["env"]["RECEIPT"], "${{ runner.temp }}/p90-out/audit-${{ matrix.shard }}.json")
            self.assertIn("sha256sum", step["run"])
        for step in job["steps"]:
            self.assertNotIn("continue-on-error", step)
            self.assertNotIn("upload-artifact", step.get("uses", ""))

    def test_verified_interpreter_is_private_on_download_and_cache_hit(self):
        steps = self.workflow()["jobs"]["honesty-audit"]["steps"]
        runtime, = [s for s in steps if s.get("id") == "audit-python"]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            binary = home / "python/bin/python3"
            binary.parent.mkdir(parents=True)
            binary.write_text('#!/bin/sh\ntest "$1" = -I && test "$2" = -c && echo ok > checked\n')
            binary.chmod(0o700)
            fixture = home / "fixture"
            subprocess.run(["tar", "-czf", fixture, "python"], cwd=home, check=True, timeout=5)
            digest = hashlib.sha256(fixture.read_bytes()).hexdigest()
            script = (ROOT / "scripts/ci_audit_python.sh").read_text()
            (home / "scripts").mkdir()
            (home / "scripts/ci_audit_python.sh").write_text(
                re.sub(r"(?m)^digest=[0-9a-f]{64}$", "digest=" + digest, script))
            curl = home / "curl"
            curl.write_text("""#!/bin/sh
if [ ! -e first ]; then touch first; exit 28; fi
while [ "$#" -gt 1 ] && [ "$1" != -o ]; do shift; done
cp "$RUNNER_TEMP/fixture" "$2"
""")
            curl.chmod(0o700)
            env = dict(PATH=tmp + ":/usr/bin:/bin", RUNNER_TEMP=tmp, RUNNER_ARCH="X64",
                       RUNNER_OS="Linux", XDG_CACHE_HOME=tmp, GITHUB_REF="refs/heads/main")
            bins = set()
            for event in ("push", "pull_request"):
                dest = home / event
                env.update(GITHUB_EVENT_NAME=event, GITHUB_PATH=str(dest), GITHUB_OUTPUT=str(dest) + ".out")
                subprocess.run(["bash", "-ec", runtime["run"]], cwd=home, env=env, check=True, timeout=10)
                self.assertEqual(dest.with_suffix(".out").read_text(), "ready=true\n")
                selected = Path(dest.read_text().strip())
                self.assertTrue((selected.parents[1] / "checked").is_file())
                self.assertTrue((selected / "python3").is_file())
                bins.add(selected)
                curl.write_text("#!/bin/sh\nexit 1\n")
            self.assertEqual(len(bins), 2)

    def test_failed_interpreter_setup_never_enables_evidence(self):
        steps = self.workflow()["jobs"]["honesty-audit"]["steps"]
        runtime, = [s for s in steps if s.get("id") == "audit-python"]
        audit, = [s for s in steps if " -m p90 audit-honesty " in s.get("run", "")]
        self.assertNotIn("if", audit)
        for arch, corrupt in (("ARM64", False), ("X64", False), ("X64", True)):
            with self.subTest(arch=arch, corrupt=corrupt), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                # A cold or corrupt cache cannot contact the network in this test.
                curl = home / "curl"
                requests = home / "request"
                requests.touch()
                curl.write_text("#!/bin/sh\necho attempted >> \"$RUNNER_TEMP/request\"\nexit 28\n")
                curl.chmod(0o700)
                if corrupt:
                    script = (ROOT / "scripts/ci_audit_python.sh").read_text()
                    digest = script.split("digest=", 1)[1].splitlines()[0]
                    (home / f"p90-{digest}.tar.gz").write_bytes(b"invalid")
                env = dict(PATH=tmp + ":/usr/bin:/bin", RUNNER_TEMP=tmp, RUNNER_ARCH=arch,
                           RUNNER_OS="Linux", XDG_CACHE_HOME=tmp, GITHUB_PATH=tmp + "/path",
                           GITHUB_OUTPUT=tmp + "/output")
                result = subprocess.run(["bash", "-ec", runtime["run"]], cwd=ROOT, env=env,
                                        text=True, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("full audit", result.stdout)
                self.assertEqual(len(requests.read_text().splitlines()), 2 if arch == "X64" else 0)
                for target in ("path", "output"):
                    self.assertFalse((home / target).exists())
