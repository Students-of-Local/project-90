import importlib.util
import json
import unittest
from pathlib import Path

SKILL_SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "formula-calc-engine" / "scripts"
)


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SKILL_SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECK = _load("formula_calc_engine_check", "check.py")
RENDER = _load("formula_calc_engine_render", "render.py")

GROSS_CASE = {
    "id": "dev-gross-margin-northwind",
    "input": (
        "Northwind Traders closed Q3 with revenue of $842,000 and cost of goods sold of "
        "$513,000.\nFORMULA_TASK: gross margin percent. Round to 2 decimals."
    ),
    "expected": {
        "formula_id": "gross_margin",
        "inputs": {"revenue": 842000, "cogs": 513000},
        "round_digits": 2,
        "result": 39.07,
    },
}
GROSS_OUTPUT = json.dumps(
    {
        "formula": "gross_margin",
        "inputs": {"revenue": 842000, "cogs": 513000},
        "round_digits": 2,
        "result": 39.07,
    }
)
GROSS_CARD = json.dumps(
    {
        "formula_id": "gross_margin",
        "expression": "",
        "inputs": {"revenue": 842000, "cogs": 513000},
        "round_digits": 2,
    }
)
GROSS_CASE_INPUT = GROSS_CASE["input"]

LOAN_CASE_INPUT = (
    "Riverside Bakery borrowed $180,000 at 6.4% APR for a 10-year equipment loan, paid monthly.\n"
    "FORMULA_TASK: monthly loan payment. Round to 2 decimals."
)
LOAN_CARD = json.dumps(
    {
        "formula_id": "loan_payment",
        "expression": "",
        "inputs": {"principal": 180000, "annual_rate": 6.4, "years": 10},
        "round_digits": 2,
    }
)


class RendererTests(unittest.TestCase):
    def test_named_formula_renders_exact_decimal_result(self):
        rendered, fixes = RENDER.render_card(GROSS_CARD)
        self.assertEqual(fixes, [])
        out = json.loads(rendered)
        self.assertEqual(out["formula"], "gross_margin")
        self.assertEqual(out["inputs"], {"revenue": 842000, "cogs": 513000})
        self.assertEqual(out["result"], 39.07)

    def test_loan_years_are_normalized_to_months(self):
        rendered, fixes = RENDER.render_card(LOAN_CARD)
        self.assertEqual(fixes, [])
        out = json.loads(rendered)
        self.assertEqual(out["inputs"]["months"], 120)
        self.assertNotIn("years", out["inputs"])
        self.assertEqual(out["result"], 2034.72)

    def test_expression_mode_uses_safe_parser(self):
        card = json.dumps(
            {
                "formula_id": "",
                "expression": "(revenue - cogs) / revenue * 100",
                "inputs": {"revenue": 980000, "cogs": 612000},
                "round_digits": 2,
            }
        )
        rendered, fixes = RENDER.render_card(card)
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["result"], 37.55)

    def test_expression_functions_render(self):
        card = json.dumps(
            {
                "formula_id": "",
                "expression": "round(avg(a, b), 1) + max(a, b) - abs(-1)",
                "inputs": {"a": 10, "b": 20},
                "round_digits": 2,
            }
        )
        rendered, fixes = RENDER.render_card(card)
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["result"], 34.0)

    def test_break_even_rounds_up_to_whole_units(self):
        card = json.dumps(
            {
                "formula_id": "break_even_units",
                "expression": "",
                "inputs": {"fixed_costs": 18500, "price": 24, "variable_cost": 9.5},
                "round_digits": 0,
            }
        )
        rendered, fixes = RENDER.render_card(card)
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["result"], 1276)

    def test_unknown_input_key_is_rejected(self):
        card = json.dumps(
            {
                "formula_id": "gross_margin",
                "expression": "",
                "inputs": {"revenue": 842000, "cogs": 513000, "rent": 12500},
                "round_digits": 2,
            }
        )
        rendered, fixes = RENDER.render_card(card)
        self.assertIsNone(rendered)
        self.assertTrue(any("Remove unexpected input keys" in fix for fix in fixes))

    def test_missing_required_input_is_rejected(self):
        card = json.dumps(
            {
                "formula_id": "gross_margin",
                "expression": "",
                "inputs": {"revenue": 842000},
                "round_digits": 2,
            }
        )
        rendered, fixes = RENDER.render_card(card)
        self.assertIsNone(rendered)
        self.assertTrue(any("needs inputs" in fix for fix in fixes))

    def test_unsafe_expression_identifier_is_rejected(self):
        card = json.dumps(
            {
                "formula_id": "",
                "expression": "__import__('os').system('true')",
                "inputs": {},
                "round_digits": 2,
            }
        )
        rendered, fixes = RENDER.render_card(card)
        self.assertIsNone(rendered)
        self.assertTrue(fixes)


class RuntimeTests(unittest.TestCase):
    def test_canonical_output_passes(self):
        self.assertEqual(CHECK.check_runtime(GROSS_CASE_INPUT, GROSS_OUTPUT), [])

    def test_missing_field_fails(self):
        broken = json.loads(GROSS_OUTPUT)
        del broken["inputs"]
        self.assertTrue(CHECK.check_runtime(GROSS_CASE_INPUT, json.dumps(broken)))

    def test_extra_field_fails(self):
        broken = json.loads(GROSS_OUTPUT)
        broken["note"] = "computed by hand"
        self.assertTrue(CHECK.check_runtime(GROSS_CASE_INPUT, json.dumps(broken)))

    def test_malformed_artifact_fails(self):
        self.assertTrue(
            CHECK.check_runtime(GROSS_CASE_INPUT, "The gross margin is 39.07 percent.")
        )
        self.assertTrue(
            CHECK.check_runtime(GROSS_CASE_INPUT, "```json\n" + GROSS_OUTPUT + "\n```")
        )
        self.assertTrue(CHECK.check_runtime(GROSS_CASE_INPUT, "{not json}"))

    def test_string_input_value_fails(self):
        broken = json.loads(GROSS_OUTPUT)
        broken["inputs"]["revenue"] = "842000"
        self.assertTrue(CHECK.check_runtime(GROSS_CASE_INPUT, json.dumps(broken)))

    def test_unrounded_result_fails(self):
        broken = json.loads(GROSS_OUTPUT)
        broken["result"] = 39.07363420427553
        self.assertTrue(CHECK.check_runtime(GROSS_CASE_INPUT, json.dumps(broken)))


class GradeTests(unittest.TestCase):
    def test_exact_answer_passes(self):
        self.assertEqual(CHECK.check_grade(GROSS_CASE, GROSS_OUTPUT), [])

    def test_wrong_value_fails(self):
        wrong = json.loads(GROSS_OUTPUT)
        wrong["result"] = 39.08
        errors = CHECK.check_grade(GROSS_CASE, json.dumps(wrong))
        self.assertTrue(errors)
        self.assertTrue(any(err.startswith("FAIL") for err in errors))

    def test_wrong_formula_fails(self):
        wrong = json.loads(GROSS_OUTPUT)
        wrong["formula"] = "net_margin"
        self.assertTrue(CHECK.check_grade(GROSS_CASE, json.dumps(wrong)))

    def test_wrong_extracted_input_fails(self):
        wrong = json.loads(GROSS_OUTPUT)
        wrong["inputs"]["revenue"] = 842500
        self.assertTrue(CHECK.check_grade(GROSS_CASE, json.dumps(wrong)))

    def test_cross_case_answer_fails(self):
        other = {
            "formula": "net_margin",
            "inputs": {"net_income": 214000, "revenue": 1280000},
            "round_digits": 2,
            "result": 16.72,
        }
        self.assertTrue(CHECK.check_grade(GROSS_CASE, json.dumps(other)))


if __name__ == "__main__":
    unittest.main()
