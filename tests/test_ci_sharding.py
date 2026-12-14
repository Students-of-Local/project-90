"""Regression checks for exhaustive Stage 2 sharding."""
import io
import json
import subprocess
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
                for index in range(8):
                    assigned, output = self.audit(*shard_args(index))
                    self.assertEqual(assigned, sorted(skills)[index::8])
                    self.assertIn(f"audit-honesty [shard {index}/8]:", output)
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

    def test_workflow_gates_verify_on_both_matrices(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        try:
            import yaml
        except ImportError:
            # Ubuntu runners also ship Ruby's standard YAML parser.
            jobs = json.loads(subprocess.check_output(
                ["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read)['jobs'])"],
                input=workflow, text=True,
            ))
        else:
            jobs = yaml.safe_load(workflow)["jobs"]
        commands = {
            "unit-tests": f"python3 scripts/run_tests_parallel.py --exclude {EXCLUDE}",
            "honesty-audit": "PYTHONPATH=src python3 -m p90 audit-honesty --workers 4",
        }
        for name, command in commands.items():
            job = jobs[name]
            self.assertNotIn("needs", job)
            self.assertIs(job["strategy"]["fail-fast"], False)
            self.assertEqual(job["strategy"]["matrix"], {"shard": list(range(8))})
            step = job["steps"][-1]
            self.assertEqual(step["run"], command + " --shard-index ${{ matrix.shard }} --shard-count 8")
            if name == "unit-tests":
                self.assertEqual(step["env"]["P90_REQUIRE_SDK"], "1")
        self.assertEqual(jobs["verify"]["needs"], list(commands))
        self.assertIn("verify", jobs["check"]["needs"])
