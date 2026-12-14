"""Tests for the multi-step-runner skill: plan checker, state validator, and the real run engine.

The plan half proves valid plans pass both layers and plausible-but-wrong plans fail grade
(unknown skill, missing producer, dropped step, extra field, wrong verify, shell instruction,
cross-case plan). The run half builds a tiny fake skill directory in a temp dir and executes a
real two-step plan in-process with `runpy`, then a fail-then-resume run that must skip the
completed step and keep exactly one record per completed step.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "multi-step-runner" / "scripts"
ENGINE_PATH = ROOT / "scripts" / "p90_multi_step_runner.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECK = _load("multi_step_runner_check", SCRIPTS / "check.py")
RENDER = _load("multi_step_runner_render", SCRIPTS / "render.py")
ENGINE = _load("p90_multi_step_runner", ENGINE_PATH)

CASE = {
    "goal": "clean the sales CSV, chart revenue by region, then build the workbook",
    "inputs": {"csv": "/tmp/sales/rows.csv"},
    "workdir": "/tmp/run/sales",
    "skills": ["csv-table-normalize", "chart-builder", "spreadsheet-builder"],
    "outputs": ["clean.csv", "revenue.png", "sales.xlsx"],
}
INPUT = json.dumps(CASE)


def build_plan(case: dict) -> dict:
    """Independent construction of the plan the rules ask for (no checker call)."""
    workdir = case["workdir"].rstrip("/")
    steps = []
    for index, skill in enumerate(case["skills"]):
        upstream = (
            CASE_SOURCE if index == 0 else f"{workdir}/{case['outputs'][index - 1]}"
        )
        steps.append(
            {
                "n": index + 1,
                "skill": skill,
                "input": {"source": upstream},
                "produces": [f"{workdir}/{case['outputs'][index]}"],
            }
        )
    return {
        "steps": steps,
        "verify": ["check each step's artifact exists", "re-run the final checker"],
        "resume": f"{workdir}/state.json",
    }


CASE_SOURCE = CASE["inputs"]["csv"]
PLAN = build_plan(CASE)
TEXT = json.dumps(PLAN, indent=2)


def case(expected: dict | None = None) -> dict:
    return {
        "id": "unit",
        "input": INPUT,
        "expected": expected if expected is not None else PLAN,
    }


class PlanCheckerTest(unittest.TestCase):
    def assert_rejected(self, output: str, expected: dict | None = None) -> list[str]:
        runtime = CHECK.check_runtime(INPUT, output)
        grade = CHECK.check_grade(case(expected), output)
        self.assertTrue(runtime, f"runtime accepted: {output[:300]!r}")
        self.assertTrue(grade, f"grade accepted: {output[:300]!r}")
        return grade

    def test_expected_plan_passes_both_layers(self):
        self.assertEqual(CHECK.check_runtime(INPUT, TEXT), [])
        self.assertEqual(CHECK.check_grade(case(), TEXT), [])

    def test_empty_output_fails(self):
        self.assert_rejected("")

    def test_markdown_fence_fails(self):
        self.assert_rejected("```json\n" + TEXT + "\n```")

    def test_prose_around_json_fails(self):
        self.assert_rejected("Here is the plan:\n" + TEXT)

    def test_unknown_skill_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["steps"][1]["skill"] = "spreadsheet-wizard"
        grade = self.assert_rejected(json.dumps(bad))
        self.assertTrue(any("does not list" in line for line in grade), grade)

    def test_reordered_skills_fail(self):
        bad = copy.deepcopy(PLAN)
        bad["steps"][0]["skill"], bad["steps"][1]["skill"] = (
            bad["steps"][1]["skill"],
            bad["steps"][0]["skill"],
        )
        self.assert_rejected(json.dumps(bad))

    def test_missing_producer_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["steps"][1]["input"]["source"] = "/tmp/run/sales/not-produced.csv"
        grade = self.assert_rejected(json.dumps(bad))
        self.assertTrue(any("no producer" in line for line in grade), grade)

    def test_step_two_reads_original_input_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["steps"][1]["input"]["source"] = CASE_SOURCE
        self.assert_rejected(json.dumps(bad))

    def test_dropped_step_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["steps"] = bad["steps"][:2]
        self.assert_rejected(json.dumps(bad))

    def test_extra_top_level_field_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["run"] = "/tmp/run/sales/state.json"
        self.assert_rejected(json.dumps(bad))

    def test_extra_step_field_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["steps"][0]["timeout"] = 30
        self.assert_rejected(json.dumps(bad))

    def test_wrong_output_path_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["steps"][0]["produces"] = ["/tmp/run/sales/cleaned.csv"]
        self.assert_rejected(json.dumps(bad))

    def test_wrong_verify_text_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["verify"] = ["check each step's artifact exists", "rerun the checker"]
        self.assert_rejected(json.dumps(bad))

    def test_wrong_resume_path_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["resume"] = "/tmp/run/sales/resume.json"
        self.assert_rejected(json.dumps(bad))

    def test_shell_command_in_plan_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["steps"][0]["input"]["command"] = "python3 clean.py"
        self.assert_rejected(json.dumps(bad))

    def test_plausible_but_wrong_numbering_fails(self):
        bad = copy.deepcopy(PLAN)
        bad["steps"][1]["n"] = 3
        self.assert_rejected(json.dumps(bad))

    def test_cross_case_plan_fails_grade(self):
        """A perfect plan for a different request must not pass this case."""
        other = {
            "goal": "other",
            "inputs": {"csv": "/srv/other/rows.csv"},
            "workdir": "/srv/other/run",
            "skills": ["csv-table-normalize", "chart-builder"],
            "outputs": ["clean.csv", "chart.png"],
        }
        foreign = json.dumps(build_plan(other))
        self.assertTrue(CHECK.check_grade(case(), foreign))


class RendererTest(unittest.TestCase):
    def test_normalizes_to_the_exact_contract(self):
        card = {
            "resume": "/tmp/r/r/state.json",
            "steps": [
                {
                    "n": 2,
                    "skill": "chart-builder",
                    "input": {"source": "/tmp/in.csv", "url": "http://x"},
                    "produces": ["/tmp/r/r/r/chart.png"],
                    "timeout": 30,
                },
                {
                    "n": 1,
                    "skill": "csv-table-normalize",
                    "input": {"source": "/tmp/in.csv"},
                    "produces": ["/tmp/r/r/clean.csv"],
                },
            ],
            "verify": ["a", "b"],
            "run": 1,
        }
        out = RENDER.normalize_plan(RENDER._parse(json.dumps(card))[0])
        self.assertEqual(
            out,
            {
                "steps": [
                    {
                        "n": 1,
                        "skill": "csv-table-normalize",
                        "input": {"source": "/tmp/in.csv"},
                        "produces": ["/tmp/r/clean.csv"],
                    },
                    {
                        "n": 2,
                        "skill": "chart-builder",
                        "input": {"source": "/tmp/r/clean.csv"},
                        "produces": ["/tmp/r/chart.png"],
                    },
                ],
                "verify": [
                    "check each step's artifact exists",
                    "re-run the final checker",
                ],
                "resume": "/tmp/r/state.json",
            },
        )

    def test_output_name_may_repeat_the_workdir_folder(self):
        card = {
            "resume": "/tmp/run/q3-close/state.json",
            "steps": [
                {
                    "n": 1,
                    "skill": "deck-builder",
                    "input": {"source": "/tmp/in/q3.csv"},
                    "produces": ["/tmp/run/q3-close/q3-close/q3-close.pptx"],
                }
            ],
        }
        out = RENDER.normalize_plan(RENDER._parse(json.dumps(card))[0])
        self.assertEqual(out["steps"][0]["produces"], ["/tmp/run/q3-close/q3-close.pptx"])

    def test_list_order_wins_when_numbering_is_not_a_permutation(self):
        card = {
            "resume": "/tmp/r/state.json",
            "steps": [
                {
                    "n": 9,
                    "skill": "csv-table-normalize",
                    "input": {"source": "/tmp/in.csv"},
                    "produces": ["/tmp/r/clean.csv"],
                },
                {
                    "n": 2,
                    "skill": "chart-builder",
                    "input": {"source": "/tmp/nope.csv"},
                    "produces": ["/tmp/r/chart.png"],
                },
            ],
        }
        out = RENDER.normalize_plan(RENDER._parse(json.dumps(card))[0])
        self.assertEqual([step["skill"] for step in out["steps"]], ["csv-table-normalize", "chart-builder"])
        self.assertEqual(out["steps"][1]["input"]["source"], "/tmp/r/clean.csv")

    def test_fence_is_tolerated(self):
        plan, problems = RENDER._parse("```json\n" + TEXT + "\n```")
        self.assertEqual(problems, [])
        self.assertEqual(plan, PLAN)

    def test_incomplete_card_is_rejected(self):
        plan, problems = RENDER._parse("{}")
        self.assertEqual(problems, [])
        self.assertTrue(RENDER._shape(plan))
ECHO_RENDER = """import json
import sys
from pathlib import Path

args = sys.argv[1:]
source = json.loads(Path(args[args.index("--input") + 1]).read_text())["source"]
log = Path(__file__).resolve().parent.parent / "calls.log"
with log.open("a") as handle:
    handle.write("run\\n")
print("copy:" + Path(source).read_text().strip())
"""

FAIL_RENDER = """import json
import sys
from pathlib import Path

args = sys.argv[1:]
source = json.loads(Path(args[args.index("--input") + 1]).read_text())["source"]
flag = Path(__file__).resolve().parent.parent / "fixed.flag"
if not flag.exists():
    sys.exit(3)
print("final:" + Path(source).read_text().strip())
"""


class RunEngineTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.skills_root = self.tmp / "skills"
        for skill_id, body in (
            ("fake-echo", ECHO_RENDER),
            ("fake-echo2", ECHO_RENDER),
            ("fake-fail", FAIL_RENDER),
        ):
            scripts = self.skills_root / skill_id / "scripts"
            scripts.mkdir(parents=True)
            (scripts / "render.py").write_text(body, encoding="utf-8")
            manifest = {
                "id": skill_id,
                "version": "0.1.0",
                "checker": "scripts/check.py",
                "renderer": "scripts/render.py",
            }
            (self.skills_root / skill_id / "manifest.json").write_text(
                json.dumps(manifest), encoding="utf-8"
            )
        self.source = self.tmp / "source.txt"
        self.source.write_text("alpha\n", encoding="utf-8")
        self.workdir = self.tmp / "run"

    def tearDown(self):
        self._tmp.cleanup()

    def _case(self, skills: list[str]) -> tuple[str, dict, dict]:
        request = {
            "goal": "run the fake chain",
            "inputs": {"txt": str(self.source)},
            "workdir": str(self.workdir),
            "skills": skills,
            "outputs": [f"{skill}.txt" for skill in skills],
        }
        input_text = json.dumps(request)
        plan = CHECK.expected_plan(CHECK.load_case(input_text))
        return input_text, plan, CHECK.load_case(input_text)

    def test_two_step_run_writes_artifacts_and_state(self):
        input_text, plan, _ = self._case(["fake-echo", "fake-echo2"])
        record = ENGINE.run_plan(
            plan, self.skills_root, case_input=input_text, check=CHECK
        )
        self.assertEqual(record, {"run": plan["resume"], "steps": 2, "status": "done"})
        self.assertEqual(CHECK.validate_run(record, plan), [])
        state = json.loads((self.workdir / "state.json").read_text())
        self.assertEqual(CHECK.validate_state(state, plan), [])
        self.assertEqual(state["status"], "done")
        self.assertEqual([r["n"] for r in state["steps"]], [1, 2])
        self.assertEqual(
            (self.workdir / "fake-echo.txt").read_text().strip(), "copy:alpha"
        )
        self.assertEqual(
            (self.workdir / "fake-echo2.txt").read_text().strip(), "copy:copy:alpha"
        )

    def test_dry_run_executes_nothing(self):
        input_text, plan, _ = self._case(["fake-echo", "fake-echo2"])
        record = ENGINE.run_plan(
            plan, self.skills_root, case_input=input_text, check=CHECK, dry_run=True
        )
        self.assertEqual(record["status"], "done")
        self.assertFalse((self.workdir / "state.json").exists())
        self.assertFalse((self.workdir / "fake-echo.txt").exists())

    def test_resume_after_failure_skips_completed_step(self):
        input_text, plan, _ = self._case(["fake-echo", "fake-fail"])
        failed = ENGINE.run_plan(
            plan, self.skills_root, case_input=input_text, check=CHECK
        )
        self.assertEqual(failed["status"], "failed")
        state = json.loads((self.workdir / "state.json").read_text())
        self.assertEqual(CHECK.validate_state(state, plan), [])
        self.assertEqual(state["status"], "failed")
        self.assertEqual(state["failed_step"]["n"], 2)
        self.assertEqual([r["n"] for r in state["steps"]], [1])
        calls = (self.skills_root / "fake-echo" / "calls.log").read_text().splitlines()
        self.assertEqual(len(calls), 1)

        (self.skills_root / "fake-fail" / "fixed.flag").write_text(
            "fixed", encoding="utf-8"
        )
        done = ENGINE.run_plan(
            plan, self.skills_root, case_input=input_text, check=CHECK
        )
        self.assertEqual(done, {"run": plan["resume"], "steps": 2, "status": "done"})
        state = json.loads((self.workdir / "state.json").read_text())
        self.assertEqual(CHECK.validate_state(state, plan), [])
        self.assertEqual(state["status"], "done")
        self.assertIsNone(state["failed_step"])
        self.assertEqual([r["n"] for r in state["steps"]], [1, 2])
        # Step 1 ran once: the resume reused its record instead of repeating it.
        calls = (self.skills_root / "fake-echo" / "calls.log").read_text().splitlines()
        self.assertEqual(len(calls), 1)
        self.assertEqual(
            (self.workdir / "fake-fail.txt").read_text().strip(), "final:copy:alpha"
        )

    def test_unknown_skill_on_disk_fails_the_run(self):
        input_text, plan, _ = self._case(["fake-echo", "fake-echo2"])
        (self.skills_root / "fake-echo" / "manifest.json").unlink()
        with self.assertRaises(ENGINE.RunError):
            ENGINE.run_plan(plan, self.skills_root, case_input=input_text, check=CHECK)

    def test_supplied_bad_plan_is_rejected_before_running(self):
        input_text, plan, _ = self._case(["fake-echo", "fake-echo2"])
        plan["steps"][1]["input"]["source"] = "/tmp/never-made.txt"
        with self.assertRaises(ENGINE.RunError):
            ENGINE.run_plan(plan, self.skills_root, case_input=input_text, check=CHECK)
        self.assertFalse((self.workdir / "state.json").exists())


class StateValidatorTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.skills_root = self.tmp / "skills"
        for skill_id in ("s1", "s2"):
            scripts = self.skills_root / skill_id / "scripts"
            scripts.mkdir(parents=True)
            (scripts / "render.py").write_text(
                "import json\nimport sys\nfrom pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "src = json.loads(Path(args[args.index('--input') + 1]).read_text())['source']\n"
                f"print('{skill_id}:' + Path(src).read_text().strip())\n",
                encoding="utf-8",
            )
            (self.skills_root / skill_id / "manifest.json").write_text(
                json.dumps({"id": skill_id, "version": "0.1.0"}), encoding="utf-8"
            )
        self.source = self.tmp / "source.txt"
        self.source.write_text("root", encoding="utf-8")
        self.workdir = self.tmp / "run"
        request = {
            "goal": "state",
            "inputs": {"txt": str(self.source)},
            "workdir": str(self.workdir),
            "skills": ["s1", "s2"],
            "outputs": ["one.txt", "two.txt"],
        }
        self.input_text = json.dumps(request)
        self.plan = CHECK.expected_plan(CHECK.load_case(self.input_text))
        ENGINE.run_plan(
            self.plan, self.skills_root, case_input=self.input_text, check=CHECK
        )
        self.state = json.loads((self.workdir / "state.json").read_text())
        self.assertEqual(CHECK.validate_state(self.state, self.plan), [])

    def tearDown(self):
        self._tmp.cleanup()

    def test_skipped_step_record_is_rejected(self):
        broken = copy.deepcopy(self.state)
        broken["steps"] = broken["steps"][:1]
        problems = CHECK.validate_state(broken, self.plan)
        self.assertTrue(problems)
        self.assertTrue(
            any("only 1 of 2 steps have a record" in line for line in problems),
            problems,
        )

    def test_gap_in_step_numbers_is_rejected(self):
        broken = copy.deepcopy(self.state)
        broken["steps"] = [broken["steps"][1]]
        broken["steps"][0]["n"] = 2
        self.assertTrue(CHECK.validate_state(broken, self.plan))

    def test_status_mismatch_is_rejected(self):
        wrong = copy.deepcopy(self.state)
        wrong["status"] = "running"
        self.assertTrue(CHECK.validate_state(wrong, self.plan))
        wrong = copy.deepcopy(self.state)
        wrong["status"] = "failed"
        self.assertTrue(CHECK.validate_state(wrong, self.plan))

    def test_failed_status_without_failed_step_is_rejected(self):
        broken = copy.deepcopy(self.state)
        broken["status"] = "failed"
        broken["steps"] = broken["steps"][:1]
        self.assertTrue(CHECK.validate_state(broken, self.plan))

    def test_missing_artifact_is_rejected(self):
        (self.workdir / "one.txt").unlink()
        problems = CHECK.validate_state(self.state, self.plan)
        self.assertTrue(problems)
        self.assertTrue(any("missing from disk" in line for line in problems), problems)

    def test_changed_artifact_is_rejected(self):
        (self.workdir / "one.txt").write_text("tampered\n", encoding="utf-8")
        self.assertTrue(CHECK.validate_state(self.state, self.plan))

    def test_plan_hash_mismatch_is_rejected(self):
        other = copy.deepcopy(self.plan)
        other["steps"][0]["produces"] = [str(self.workdir / "other.txt")]
        self.assertTrue(CHECK.validate_state(self.state, other))

    def test_run_record_shape_is_checked(self):
        good = {"run": self.plan["resume"], "steps": 2, "status": "done"}
        self.assertEqual(CHECK.validate_run(good, self.plan), [])
        self.assertTrue(CHECK.validate_run({**good, "extra": 1}, self.plan))
        self.assertTrue(CHECK.validate_run({**good, "status": "ok"}, self.plan))
        self.assertTrue(CHECK.validate_run({**good, "steps": 3}, self.plan))


if __name__ == "__main__":
    unittest.main()
