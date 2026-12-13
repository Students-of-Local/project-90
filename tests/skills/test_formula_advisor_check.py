import importlib.util
import json
import unittest
from pathlib import Path

_PATH = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "formula-advisor"
    / "scripts"
    / "check.py"
)
_spec = importlib.util.spec_from_file_location("formula_advisor_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

DEV_CASES = [
    json.loads(line)
    for line in (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "formula-advisor"
        / "evals"
        / "dev.jsonl"
    )
    .read_text(encoding="utf-8")
    .splitlines()
    if line.strip()
]
BY_ID = {case["id"]: case for case in DEV_CASES}

SUMIF_CASE = BY_ID["dev-sumif-west"]
USER_CASE = BY_ID["dev-user-formula"]


def card(formula, result, explanation="Adds the revenue for the West rows."):
    return json.dumps(
        {"formula": formula, "result": result, "explanation": explanation}
    )


class TestFormulaAdvisor(unittest.TestCase):
    def test_every_dev_case_passes_its_own_expected_answer(self):
        for case in DEV_CASES:
            expected = case["expected"]
            out = card(expected["formula"], expected["result"])
            self.assertEqual(check_runtime(case["input"], out), [], case["id"])
            self.assertEqual(check_grade(case, out), [], case["id"])

    def test_recommended_formula_spacing_variation_passes(self):
        case = BY_ID["dev-sumifs-west-q1"]
        out = card(
            '=sumifs( C2:C5 , A2:A5 , "West" , B2:B5 , "Q1" )',
            160,
            "Adds West revenue in the first quarter.",
        )
        self.assertEqual(check_grade(case, out), [])

    def test_user_formula_is_copied_exactly(self):
        out = card(
            '=SUMIF(A2:A4,"West",B2:B4)',
            125,
            "Sums the West revenue with the user's formula.",
        )
        self.assertEqual(check_grade(USER_CASE, out), [])

    def test_wrong_result_fails(self):
        out = card('=SUMIF(A2:A4,"West",B2:B4)', 175)
        self.assertTrue(check_runtime(SUMIF_CASE["input"], out))
        self.assertTrue(check_grade(SUMIF_CASE, out))

    def test_missing_equals_fails(self):
        out = card('SUMIF(A2:A4,"West",B2:B4)', 125)
        self.assertTrue(check_runtime(SUMIF_CASE["input"], out))
        self.assertTrue(check_grade(SUMIF_CASE, out))

    def test_unknown_function_fails(self):
        out = card('=SUMPRODUCT((A2:A4="West")*B2:B4)', 125)
        self.assertTrue(check_runtime(SUMIF_CASE["input"], out))
        self.assertTrue(check_grade(SUMIF_CASE, out))

    def test_user_formula_replaced_fails(self):
        out = card("=SUM(B2:B4)", 175, "Adds all revenue instead of only West.")
        self.assertTrue(check_runtime(USER_CASE["input"], out))
        self.assertTrue(check_grade(USER_CASE, out))

    def test_formula_with_right_result_but_wrong_pattern_fails(self):
        # SUM(B2:B4) on the percent case is not the requested share of total.
        case = BY_ID["dev-percent-west"]
        out = card("=SUM(B2:B4)/SUM(B2:B4)", 1, "Divides the total by itself.")
        self.assertTrue(check_grade(case, out))

    def test_wrong_lookup_table_fails(self):
        case = BY_ID["dev-vlookup-west"]
        out = card(
            '=VLOOKUP("West",A2:B4,1,FALSE)', "West", "Looks up the region name."
        )
        self.assertTrue(check_grade(case, out))

    def test_placeholder_explanation_fails(self):
        out = card('=SUMIF(A2:A4,"West",B2:B4)', 125, "TODO ...")
        self.assertTrue(check_runtime(SUMIF_CASE["input"], out))

    def test_empty_explanation_fails(self):
        out = json.dumps(
            {"formula": '=SUMIF(A2:A4,"West",B2:B4)', "result": 125, "explanation": ""}
        )
        self.assertTrue(check_grade(SUMIF_CASE, out))

    def test_extra_key_fails(self):
        out = json.dumps(
            {
                "formula": '=SUMIF(A2:A4,"West",B2:B4)',
                "result": 125,
                "explanation": "Adds the West revenue.",
                "note": "extra",
            }
        )
        self.assertTrue(check_runtime(SUMIF_CASE["input"], out))

    def test_fenced_output_fails_runtime(self):
        out = "```json\n" + card('=SUMIF(A2:A4,"West",B2:B4)', 125) + "\n```"
        self.assertTrue(check_runtime(SUMIF_CASE["input"], out))

    def test_number_as_string_result_fails(self):
        out = card('=SUMIF(A2:A4,"West",B2:B4)', "125")
        self.assertTrue(check_runtime(SUMIF_CASE["input"], out))

    def test_boolean_flag_case_passes(self):
        case = {
            "id": "unit-flag",
            "input": json.dumps(
                {
                    "intent": "flag orders of at least 100 units",
                    "grid": {
                        "headers": ["order", "units"],
                        "rows": [["A-1", 150], ["A-2", 40]],
                    },
                    "range": "B2:B3",
                    "user_formula": None,
                    "cell": "C2",
                }
            ),
            "expected": {"formula": '=IF(B2>=100,"Yes","No")', "result": "Yes"},
        }
        out = card(
            '=IF(B2>=100,"Yes","No")',
            "Yes",
            "Flags the first order because it has at least 100 units.",
        )
        self.assertEqual(check_grade(case, out), [])


if __name__ == "__main__":
    unittest.main()
