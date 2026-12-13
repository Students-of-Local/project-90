import importlib.util
import json
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "pipeline-plan-route"


def _load():
    spec = importlib.util.spec_from_file_location(
        "pipeline_plan_route_check", SKILL / "scripts" / "check.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load()
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade

INPUT = (
    "REQUEST: Pull the labeled fields from the supplier email into a JSON card, "
    "then normalize the due date phrase into an RFC 3339 timestamp.\n"
    "CATALOG:\n"
    "- json-card-extract: extract labeled fields from free text into one JSON card\n"
    "- datetime-normalize: normalize a date or time phrase into one RFC 3339 timestamp\n"
    "- branch-name-gen: create a git branch name from a ticket or issue title\n"
    "- editorial-chart-spec: choose a chart type and encode data into a chart spec"
)
EXPECTED = {
    "skills": ["json-card-extract", "datetime-normalize"],
    "input_from": ["user_input", "s1"],
    "output_keys": ["s1_out", "s2_out"],
    "checkpoint_keys": ["s1_out", "s2_out"],
}
CASE = {"id": "t", "input": INPUT, "expected": EXPECTED}


def plan_for(skills, **overrides):
    steps = []
    for idx, skill in enumerate(skills):
        step_id = f"s{idx + 1}"
        steps.append(
            {
                "step_id": step_id,
                "skill": skill,
                "input_from": "user_input" if idx == 0 else f"s{idx}",
                "output_key": f"{step_id}_out",
                "params": {},
            }
        )
    plan = {"steps": steps, "checkpoint_keys": [s["output_key"] for s in steps]}
    plan.update(overrides)
    return plan


def dump(plan):
    return json.dumps(plan, ensure_ascii=False)


class ValidPlanTests(unittest.TestCase):
    def test_two_step_plan_passes(self):
        self.assertEqual(
            check_grade(
                CASE, dump(plan_for(["json-card-extract", "datetime-normalize"]))
            ),
            [],
        )

    def test_three_step_plan_passes(self):
        text = (
            "REQUEST: Clean the dirty CSV, evaluate the price formulas, then build the chart spec.\n"
            "CATALOG:\n"
            "- csv-table-normalize: clean a dirty CSV into canonical columns and value formats\n"
            "- formula-calc-engine: evaluate arithmetic formulas over JSON values and return results\n"
            "- editorial-chart-spec: choose a chart type and encode data into a chart spec"
        )
        case = {
            "id": "t3",
            "input": text,
            "expected": {
                "skills": [
                    "csv-table-normalize",
                    "formula-calc-engine",
                    "editorial-chart-spec",
                ],
                "input_from": ["user_input", "s1", "s2"],
                "output_keys": ["s1_out", "s2_out", "s3_out"],
                "checkpoint_keys": ["s1_out", "s2_out", "s3_out"],
            },
        }
        plan = plan_for(
            ["csv-table-normalize", "formula-calc-engine", "editorial-chart-spec"]
        )
        self.assertEqual(check_grade(case, dump(plan)), [])

    def test_five_step_plan_passes(self):
        text = (
            "REQUEST: card, repair, formulas, spreadsheet formulas, then chart spec.\n"
            "CATALOG:\n"
            "- json-card-extract: extract labeled fields from free text into one JSON card\n"
            "- json-repair-validate: repair malformed JSON and validate it against a schema\n"
            "- formula-calc-engine: evaluate arithmetic formulas over JSON values and return results\n"
            "- spreadsheet-formula-build: build spreadsheet row formulas from a header list\n"
            "- editorial-chart-spec: choose a chart type and encode data into a chart spec"
        )
        skills = [
            "json-card-extract",
            "json-repair-validate",
            "formula-calc-engine",
            "spreadsheet-formula-build",
            "editorial-chart-spec",
        ]
        case = {
            "id": "t5",
            "input": text,
            "expected": {
                "skills": skills,
                "input_from": ["user_input", "s1", "s2", "s3", "s4"],
                "output_keys": ["s1_out", "s2_out", "s3_out", "s4_out", "s5_out"],
                "checkpoint_keys": ["s1_out", "s2_out", "s3_out", "s4_out", "s5_out"],
            },
        }
        self.assertEqual(check_grade(case, dump(plan_for(skills))), [])

    def test_every_dev_case_passes_with_canonical_plan(self):
        for line in (
            (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
        ):
            case = json.loads(line)
            output = dump(plan_for(case["expected"]["skills"]))
            self.assertEqual(check_grade(case, output), [], case["id"])
            self.assertEqual(check_runtime(case["input"], output), [], case["id"])


class BrokenPlanTests(unittest.TestCase):
    def test_fenced_output_fails(self):
        self.assertTrue(
            check_runtime(
                INPUT,
                "```\n"
                + dump(plan_for(["json-card-extract", "datetime-normalize"]))
                + "\n```",
            )
        )

    def test_malformed_json_fails(self):
        self.assertTrue(check_runtime(INPUT, '{"steps": [}'))

    def test_extra_top_level_key_fails(self):
        plan = plan_for(["json-card-extract", "datetime-normalize"], notes="because")
        self.assertTrue(check_runtime(INPUT, dump(plan)))

    def test_unknown_skill_fails(self):
        plan = plan_for(["json-card-extract", "invented-skill"])
        issues = check_runtime(INPUT, dump(plan))
        self.assertTrue(any("not in the CATALOG" in line for line in issues), issues)

    def test_forward_reference_fails(self):
        plan = plan_for(["json-card-extract", "datetime-normalize"])
        plan["steps"][0]["input_from"] = "s2"
        issues = check_runtime(INPUT, dump(plan))
        self.assertTrue(any("input_from" in line for line in issues), issues)

    def test_orphan_output_fails(self):
        plan = plan_for(["json-card-extract", "datetime-normalize"])
        plan["steps"][1]["input_from"] = "user_input"
        self.assertTrue(check_runtime(INPUT, dump(plan)))

    def test_duplicate_step_id_fails(self):
        plan = plan_for(["json-card-extract", "datetime-normalize"])
        plan["steps"][1]["step_id"] = "s1"
        self.assertTrue(check_runtime(INPUT, dump(plan)))

    def test_wrong_checkpoint_keys_fails(self):
        plan = plan_for(["json-card-extract", "datetime-normalize"])
        plan["checkpoint_keys"] = ["s1_out"]
        issues = check_runtime(INPUT, dump(plan))
        self.assertTrue(any("checkpoint_keys" in line for line in issues), issues)

    def test_one_step_plan_fails(self):
        self.assertTrue(check_runtime(INPUT, dump(plan_for(["json-card-extract"]))))

    def test_wrong_skill_order_fails_grade(self):
        plan = plan_for(["datetime-normalize", "json-card-extract"])
        self.assertEqual(check_runtime(INPUT, dump(plan)), [])
        self.assertTrue(check_grade(CASE, dump(plan)))

    def test_dropped_middle_step_fails_grade(self):
        text = (
            "REQUEST: card, repair, then date.\n"
            "CATALOG:\n"
            "- json-card-extract: extract labeled fields from free text into one JSON card\n"
            "- json-repair-validate: repair malformed JSON and validate it against a schema\n"
            "- datetime-normalize: normalize a date or time phrase into one RFC 3339 timestamp"
        )
        case = {
            "id": "t3",
            "input": text,
            "expected": {
                "skills": [
                    "json-card-extract",
                    "json-repair-validate",
                    "datetime-normalize",
                ],
                "input_from": ["user_input", "s1", "s2"],
                "output_keys": ["s1_out", "s2_out", "s3_out"],
                "checkpoint_keys": ["s1_out", "s2_out", "s3_out"],
            },
        }
        plan = plan_for(["json-card-extract", "datetime-normalize"])
        self.assertEqual(check_runtime(text, dump(plan)), [])
        self.assertTrue(check_grade(case, dump(plan)))

    def test_extra_unrequested_step_fails_grade(self):
        plan = plan_for(["json-card-extract", "datetime-normalize", "branch-name-gen"])
        self.assertEqual(check_runtime(INPUT, dump(plan)), [])
        self.assertTrue(check_grade(CASE, dump(plan)))

    def test_wrong_skill_for_action_fails_grade(self):
        plan = plan_for(["invoice-extract", "datetime-normalize"])
        self.assertTrue(check_runtime(INPUT, dump(plan)))
        self.assertTrue(check_grade(CASE, dump(plan)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(INPUT, ""))


if __name__ == "__main__":
    unittest.main()
